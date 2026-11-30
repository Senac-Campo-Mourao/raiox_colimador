"""Testes dos caminhos definidos em ``raiox.config``."""

from pathlib import Path

from raiox import config

RAIZ = Path(__file__).resolve().parent.parent


def test_pasta_raiz_e_a_raiz_do_repositorio():
    assert config.PASTA_RAIZ == RAIZ


def test_no_desenvolvimento_exames_e_chave_ficam_na_raiz_do_repositorio():
    assert config.INSTALADO is False
    assert config.PASTA_BASE == RAIZ / "exames"
    assert config.CAMINHO_CHAVE == RAIZ / "gemini_key.txt"
