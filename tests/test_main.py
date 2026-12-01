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


def test_sonda_roda_em_outro_processo_com_tempo_limite(monkeypatch):
    chamadas = []

    def run(comando, **opcoes):
        chamadas.append((comando, opcoes))
        raise principal.subprocess.TimeoutExpired(
            comando,
            opcoes["timeout"],
            stderr="INFO raiox.camera: Câmera 0 (DirectShow): abrindo...",
        )

    monkeypatch.setattr(principal.subprocess, "run", run)
    monkeypatch.setattr(principal.config, "INSTALADO", False)
    resultado, ultima = principal._executar_sonda(0, "dshow", (640, 480))
    assert resultado is None
    assert ultima.endswith("abrindo...")
    comando, opcoes = chamadas[0]
    assert comando[1:] == ["-m", "raiox", "--sonda-camera", "0", "dshow", "640x480"]
    assert opcoes["timeout"] == principal.config.CAMERA_LIMITE_SONDA_S


def test_no_executavel_a_sonda_chama_o_proprio_exe(monkeypatch):
    monkeypatch.setattr(principal.config, "INSTALADO", True)
    assert principal._comando_sonda(1, "msmf", None) == [
        principal.sys.executable,
        "--sonda-camera",
        "1",
        "msmf",
    ]
