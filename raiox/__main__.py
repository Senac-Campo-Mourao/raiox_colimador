"""Ponto de entrada do simulador.

Uso::

    python raiox_colimador.py            # abre a interface (exige câmera)
    python raiox_colimador.py --testar   # testa a conexão com o Gemini, sem câmera
    python raiox_colimador.py --testar-camera   # mostra cada tentativa de abrir a câmera
    python -m raiox                      # o mesmo que raiox_colimador.py

A chave do Gemini fica no arquivo gemini_key.txt (ou na variável GEMINI_API_KEY). No programa
instalado, ela é pedida na primeira abertura.
"""

import logging
import sys
import tkinter as tk
from logging.handlers import RotatingFileHandler
from tkinter import messagebox

from raiox import camera, config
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
    """Configura o logging do programa com os destinos de ``criar_handlers``."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=criar_handlers() or [logging.NullHandler()],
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


def testar_camera():
    """Diagnóstico pelo terminal: tenta abrir a câmera e lista as que enviam imagem."""
    print("Abrindo a câmera (cada tentativa aparece no log acima do resultado)...")
    cap, estado = camera.abrir_camera(camera.indice_preferido())
    print("Resultado:", estado)
    if cap is not None:
        cap.release()
    encontradas = camera.listar_cameras()
    print("Câmeras enviando imagem:", [indice for indice, _ in encontradas] or "nenhuma")


def main():
    """Executa o diagnóstico (``--testar``) ou abre a janela principal."""
    configurar_logging()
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
