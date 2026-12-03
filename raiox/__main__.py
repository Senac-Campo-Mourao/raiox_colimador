"""Ponto de entrada do simulador.

Uso::

    python raiox_colimador.py            # abre a interface (exige câmera)
    python raiox_colimador.py --testar   # testa a conexão com o Gemini, sem câmera
    python raiox_colimador.py --testar-camera   # mostra cada tentativa de abrir a câmera
    python -m raiox                      # o mesmo que raiox_colimador.py

A chave do Gemini fica no arquivo gemini_key.txt (ou na variável GEMINI_API_KEY). No programa
instalado, ela é pedida na primeira abertura.
"""

import json
import logging
import subprocess
import sys
import tkinter as tk
from logging.handlers import RotatingFileHandler
from tkinter import messagebox

from raiox import camera, config, log_ao_vivo
from raiox.gemini import diagnostico
from raiox.interface import app

logger = logging.getLogger(__name__)

TAMANHO_MAX_LOG = 1_000_000  # bytes por arquivo de log
COPIAS_LOG = 3  # arquivos antigos guardados (raiox.log.1, .2, .3)


def criar_handlers():
    """
    Cria os destinos do log: o terminal (se houver) e, no programa instalado, o arquivo
    ``config.CAMINHO_LOG``, com rotação.

    O executável do Windows não tem terminal (``sys.stderr`` é None), então o arquivo é a
    única forma de ver os erros depois.

    :return: Lista de ``logging.Handler``.
    """
    handlers = []
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    if config.INSTALADO:
        try:
            config.CAMINHO_LOG.parent.mkdir(parents=True, exist_ok=True)
            handlers.append(
                RotatingFileHandler(
                    config.CAMINHO_LOG,
                    maxBytes=TAMANHO_MAX_LOG,
                    backupCount=COPIAS_LOG,
                    encoding="utf-8",
                )
            )
        except OSError:
            pass  # sem log em arquivo; o programa funciona mesmo assim
    return handlers


def configurar_logging():
    """Configura o logging com os destinos de ``criar_handlers`` e a tela de log ao vivo."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[*criar_handlers(), log_ao_vivo.MEMORIA],
    )


def erro_na_interface(tipo, valor, rastreio):
    """Registra no log um erro não tratado da interface e avisa o usuário."""
    logger.error("Erro não tratado na interface", exc_info=(tipo, valor, rastreio))
    messagebox.showerror("Erro", f"Ocorreu um erro inesperado:\n{valor}")


def maximizar(root):
    """Abre a janela maximizada, para aproveitar telas pequenas (no Windows e no Linux)."""
    try:
        root.state("zoomed")  # Windows
    except tk.TclError:
        try:
            root.attributes("-zoomed", True)  # Linux (X11)
        except tk.TclError:
            pass  # fica no tamanho padrão


def _comando_sonda(indice, nome_backend, resolucao):
    """Linha de comando que roda uma sondagem de câmera num processo novo."""
    if config.INSTALADO:
        base = [sys.executable]  # o próprio RaioX.exe
    else:
        base = [sys.executable, "-m", "raiox"]
    extra = [f"{resolucao[0]}x{resolucao[1]}"] if resolucao else []
    return [*base, "--sonda-camera", str(indice), nome_backend, *extra]


def _encerrar_arvore(processo):
    """
    Encerra o processo e os filhos dele.

    No Windows, o ``python.exe`` do ``.venv`` é um lançador que inicia outro processo do
    Python. Encerrar só o lançador deixa o filho vivo, segurando a câmera travada, e aí
    nenhum outro programa consegue abri-la (visto no Windows 10 do laboratório).
    """
    if sys.platform.startswith("win"):
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(processo.pid)], capture_output=True, check=False
        )
    else:
        processo.kill()


def _executar_sonda(indice, nome_backend, resolucao):
    """
    Roda uma sondagem num processo separado, encerrando-o (com os filhos) se passar do
    tempo limite.

    :return: ``(resultado, ultima_linha_do_log)``; ``resultado`` é ``None`` se travou.
    """
    processo = subprocess.Popen(
        _comando_sonda(indice, nome_backend, resolucao),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=config.PASTA_RAIZ,
    )
    try:
        saida, log = processo.communicate(timeout=config.CAMERA_LIMITE_SONDA_S)
    except subprocess.TimeoutExpired:
        _encerrar_arvore(processo)
        try:
            _, log = processo.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            log = ""
        linhas = [linha for linha in (log or "").splitlines() if "raiox.camera" in linha]
        return None, (linhas[-1] if linhas else "")
    for linha in reversed(saida.splitlines()):
        if linha.startswith("{"):
            return json.loads(linha), ""
    return {"erro": (log or "").strip().splitlines()[-1:]}, ""


def testar_camera():
    """
    Diagnóstico pelo terminal: testa cada câmera com cada backend, com e sem pedir a
    resolução 640x480, cada tentativa num processo separado com tempo limite.
    """
    print(f"Testando as câmeras (até {config.CAMERA_LIMITE_SONDA_S} s por tentativa)...\n")
    nomes = ["msmf", "dshow"] if sys.platform.startswith("win") else ["padrao"]
    for indice in range(config.CAMERAS_MAX_BUSCA):
        for nome_backend in nomes:
            for resolucao in (None, (640, 480)):
                rotulo = (
                    f"Câmera {indice} | {nome_backend:6} | "
                    f"{'640x480' if resolucao else 'resolução do driver'}"
                )
                print(f"{rotulo}: testando...", end="", flush=True)
                resultado, ultima = _executar_sonda(indice, nome_backend, resolucao)
                if resultado is None:
                    print(f"\r{rotulo}: TRAVOU (encerrado). Último passo: {ultima}")
                    break  # este backend trava nesta câmera; não adianta outra resolução
                elif "erro" in resultado:
                    print(f"\r{rotulo}: ERRO {resultado['erro']}")
                elif not resultado["abriu"]:
                    print(f"\r{rotulo}: não abriu                ")
                    break  # sem câmera neste índice; não adianta testar outra resolução
                elif resultado["imagem"]:
                    print(
                        f"\r{rotulo}: OK, imagem {resultado['largura']}x{resultado['altura']} "
                        f"em {resultado['segundos']} s"
                    )
                else:
                    print(f"\r{rotulo}: abriu, mas sem imagem ({resultado['segundos']} s)")


def sonda_camera(argumentos):
    """Executa uma sondagem (processo filho do ``--testar-camera``) e imprime o JSON."""
    indice, nome_backend = int(argumentos[0]), argumentos[1]
    resolucao = tuple(int(v) for v in argumentos[2].split("x")) if len(argumentos) > 2 else None
    print(json.dumps(camera.sondar(indice, nome_backend, resolucao)), flush=True)


def main():
    """Executa o diagnóstico (``--testar``) ou abre a janela principal."""
    configurar_logging()
    if "--sonda-camera" in sys.argv:
        sonda_camera(sys.argv[sys.argv.index("--sonda-camera") + 1 :])
        sys.exit(0)
    if "--testar-camera" in sys.argv:
        testar_camera()
        sys.exit(0)
    if "--testar" in sys.argv:
        diagnostico.testar_conexao()
        sys.exit(0)
    logger.info("Exames em %s", config.PASTA_BASE)
    root = tk.Tk()
    root.report_callback_exception = erro_na_interface
    maximizar(root)
    sistema = app.SistemaRaioX(root)
    root.protocol("WM_DELETE_WINDOW", sistema.fechar)
    root.mainloop()


if __name__ == "__main__":
    main()
