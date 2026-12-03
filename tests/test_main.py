"""Testes da configuração do log em ``raiox.__main__``."""

import logging
from logging.handlers import RotatingFileHandler

from raiox import __main__ as principal
from raiox import config


def test_desenvolvimento_registra_so_no_terminal(monkeypatch):
    monkeypatch.setattr(config, "INSTALADO", False)
    handlers = principal.criar_handlers()
    assert [type(h) for h in handlers] == [logging.StreamHandler]


def test_programa_instalado_tambem_registra_em_arquivo(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "INSTALADO", True)
    monkeypatch.setattr(config, "CAMINHO_LOG", tmp_path / "AppData" / "RaioX" / "raiox.log")
    handlers = principal.criar_handlers()
    try:
        arquivos = [h for h in handlers if isinstance(h, RotatingFileHandler)]
        assert len(arquivos) == 1
        assert config.CAMINHO_LOG.parent.is_dir()
    finally:
        for h in handlers:
            h.close()


def test_executavel_sem_terminal_nao_usa_stderr(monkeypatch, tmp_path):
    monkeypatch.setattr(principal.sys, "stderr", None)
    monkeypatch.setattr(config, "INSTALADO", True)
    monkeypatch.setattr(config, "CAMINHO_LOG", tmp_path / "raiox.log")
    handlers = principal.criar_handlers()
    try:
        assert [type(h) for h in handlers] == [RotatingFileHandler]
    finally:
        for h in handlers:
            h.close()


def test_testar_camera_mostra_cada_tentativa(monkeypatch, capsys):
    respostas = {
        0: ({"abriu": True, "imagem": True, "largura": 1280, "altura": 720, "segundos": 1.2}, ""),
        1: (None, "INFO raiox.camera: Câmera 1 (padrão): aberta; lendo a primeira imagem..."),
    }
    monkeypatch.setattr(principal.sys, "platform", "linux")
    monkeypatch.setattr(principal.config, "CAMERAS_MAX_BUSCA", 3)
    monkeypatch.setattr(
        principal,
        "_executar_sonda",
        lambda indice, _b, _r: respostas.get(indice, ({"abriu": False}, "")),
    )
    principal.testar_camera()
    saida = capsys.readouterr().out
    assert "OK, imagem 1280x720 em 1.2 s" in saida
    assert "TRAVOU" in saida and "lendo a primeira imagem" in saida
    assert "Câmera 2 | padrao | resolução do driver: não abriu" in saida


class ProcessoTravado:
    """Imita um ``Popen`` cuja sondagem trava até ser encerrada."""

    pid = 4321

    def __init__(self, comando, **opcoes):
        self.comando = comando
        self.opcoes = opcoes
        self.encerrado = False

    def communicate(self, timeout=None):
        if not self.encerrado:
            raise principal.subprocess.TimeoutExpired(self.comando, timeout)
        return "", "INFO raiox.camera: Câmera 0 (DirectShow): aberta; lendo a primeira imagem..."

    def kill(self):
        self.encerrado = True


def test_sonda_travada_e_encerrada_com_o_tempo_limite(monkeypatch):
    criados = []

    def popen(comando, **opcoes):
        criados.append(ProcessoTravado(comando, **opcoes))
        return criados[-1]

    monkeypatch.setattr(principal.subprocess, "Popen", popen)
    monkeypatch.setattr(principal.sys, "platform", "linux")
    monkeypatch.setattr(principal.config, "INSTALADO", False)
    resultado, ultima = principal._executar_sonda(0, "dshow", (640, 480))
    assert resultado is None
    assert ultima.endswith("lendo a primeira imagem...")
    assert criados[0].comando[1:] == ["-m", "raiox", "--sonda-camera", "0", "dshow", "640x480"]
    assert criados[0].encerrado


def test_no_windows_encerra_o_lancador_e_o_processo_filho(monkeypatch):
    """O python.exe do .venv no Windows é um lançador: o filho também precisa morrer."""
    comandos = []
    processo = ProcessoTravado(["python"])

    def run(comando, **_opcoes):
        comandos.append(comando)
        processo.encerrado = True

    monkeypatch.setattr(principal.sys, "platform", "win32")
    monkeypatch.setattr(principal.subprocess, "run", run)
    principal._encerrar_arvore(processo)
    assert comandos == [["taskkill", "/F", "/T", "/PID", "4321"]]


def test_no_executavel_a_sonda_chama_o_proprio_exe(monkeypatch):
    monkeypatch.setattr(principal.config, "INSTALADO", True)
    assert principal._comando_sonda(1, "msmf", None) == [
        principal.sys.executable,
        "--sonda-camera",
        "1",
        "msmf",
    ]


def test_configurar_logging_liga_a_tela_de_log(monkeypatch):
    from raiox import log_ao_vivo

    chamadas = []
    monkeypatch.setattr(config, "INSTALADO", False)
    monkeypatch.setattr(principal.logging, "basicConfig", lambda **k: chamadas.append(k))
    principal.configurar_logging()
    assert chamadas[0]["handlers"][-1] is log_ao_vivo.MEMORIA
