"""Testes das pastas do usuário usadas pelo programa instalado (``raiox.pastas``)."""

import importlib
import sys
from pathlib import Path

from raiox import config, pastas


def test_programa_instalado_depende_de_sys_frozen(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert pastas.programa_instalado() is False
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert pastas.programa_instalado() is True


def test_pasta_configuracao_no_windows_usa_appdata(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    assert pastas.pasta_configuracao("RaioX") == tmp_path / "Roaming" / "RaioX"


def test_pasta_configuracao_fora_do_windows_usa_config(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert pastas.pasta_configuracao("RaioX") == Path.home() / ".config" / "RaioX"


def test_pasta_documentos_fora_do_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert pastas.pasta_documentos() == Path.home() / "Documents"


def test_programa_instalado_grava_em_documentos_e_appdata(monkeypatch, tmp_path):
    """Com o executável, exames vão para Documentos\\RaioX\\exames e chave/log para AppData."""
    try:
        with monkeypatch.context() as m:
            m.setattr(sys, "frozen", True, raising=False)
            m.setattr(pastas, "pasta_documentos", lambda: tmp_path / "Documentos")
            m.setattr(pastas, "pasta_configuracao", lambda nome: tmp_path / "AppData" / nome)
            importlib.reload(config)
            assert config.INSTALADO is True
            assert config.PASTA_BASE == tmp_path / "Documentos" / "RaioX" / "exames"
            assert config.CAMINHO_CHAVE == tmp_path / "AppData" / "RaioX" / "gemini_key.txt"
            assert config.CAMINHO_LOG == tmp_path / "AppData" / "RaioX" / "raiox.log"
    finally:
        importlib.reload(config)  # volta à configuração de desenvolvimento
    assert config.INSTALADO is False
