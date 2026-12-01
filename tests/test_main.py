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


def test_testar_camera_mostra_o_resultado(monkeypatch, capsys):
    class Cap:
        liberada = False

        def release(self):
            Cap.liberada = True

    monkeypatch.setattr(principal.camera, "abrir_camera", lambda indice: (Cap(), "ok"))
    monkeypatch.setattr(principal.camera, "listar_cameras", lambda: [(1, None)])
    principal.testar_camera()
    saida = capsys.readouterr().out
    assert "Resultado: ok" in saida
    assert "[1]" in saida
    assert Cap.liberada
