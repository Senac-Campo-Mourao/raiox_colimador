"""Testes das funções auxiliares do cliente Gemini."""

import base64
from types import SimpleNamespace

import pytest

import raiox_colimador as rc
from tests.conftest import resposta_imagem, resposta_texto


# ----------------------------------------------------------------------
# obter_chave_gemini
# ----------------------------------------------------------------------
@pytest.fixture
def pasta_chave(tmp_path, monkeypatch):
    """Faz o programa procurar a chave numa pasta temporária vazia."""
    monkeypatch.setattr(rc, "__file__", str(tmp_path / "raiox_colimador.py"))
    monkeypatch.setattr(rc, "CAMINHO_CHAVE", tmp_path / "gemini_key.txt")
    return tmp_path


def test_chave_vem_da_variavel_de_ambiente(pasta_chave, monkeypatch):
    (pasta_chave / "gemini_key.txt").write_text("chave-do-arquivo")
    monkeypatch.setenv("GEMINI_API_KEY", "  chave-do-ambiente  ")
    assert rc.obter_chave_gemini() == "chave-do-ambiente"


def test_chave_vem_do_arquivo_padrao(pasta_chave):
    (pasta_chave / "gemini_key.txt").write_text("\n\nchave-do-arquivo\n")
    assert rc.obter_chave_gemini() == "chave-do-arquivo"


def test_chave_usa_so_a_primeira_palavra(pasta_chave):
    (pasta_chave / "gemini_key.txt").write_text("chave-abc minha chave do AI Studio\noutra")
    assert rc.obter_chave_gemini() == "chave-abc"


def test_chave_aceita_nomes_alternativos_de_arquivo(pasta_chave):
    (pasta_chave / "gemini-key.txt.txt").write_text("chave-alternativa")
    assert rc.obter_chave_gemini() == "chave-alternativa"


def test_chave_ignora_bom_do_utf8(pasta_chave):
    (pasta_chave / "gemini_key.txt").write_bytes("﻿chave-bom".encode())
    assert rc.obter_chave_gemini() == "chave-bom"


def test_sem_chave_retorna_texto_vazio(pasta_chave):
    assert rc.obter_chave_gemini() == ""
    assert not rc.gemini_configurado()


# ----------------------------------------------------------------------
# traduzir_erro
# ----------------------------------------------------------------------
@pytest.mark.parametrize(
    ("mensagem", "trecho_da_dica"),
    [
        ("400 API key not valid. Please pass a valid API key.", "A chave é inválida"),
        ("403 PERMISSION_DENIED", "Sem permissão"),
        ("429 RESOURCE_EXHAUSTED quota exceeded", "Limite de uso"),
        ("404 NOT_FOUND models/x", "Modelo não encontrado"),
        ("503 UNAVAILABLE The model is overloaded", "Serviço sobrecarregado"),
    ],
)
def test_traduzir_erro_explica_erros_conhecidos(mensagem, trecho_da_dica):
    texto = rc.traduzir_erro(RuntimeError(mensagem))
    primeira_linha, resto = texto.split("\n", 1)
    assert trecho_da_dica in primeira_linha
    assert resto == mensagem


def test_traduzir_erro_desconhecido_devolve_so_a_mensagem():
    assert rc.traduzir_erro(RuntimeError("falha qualquer")) == "falha qualquer"


def test_traduzir_erro_limita_a_mensagem_a_400_caracteres():
    assert rc.traduzir_erro(RuntimeError("x" * 1000)) == "x" * 400


# ----------------------------------------------------------------------
# Leitura das respostas
# ----------------------------------------------------------------------
def test_bytes_da_imagem_devolve_os_dados_binarios():
    assert rc._bytes_da_imagem(resposta_imagem(b"\x89PNG")) == b"\x89PNG"


def test_bytes_da_imagem_decodifica_base64():
    codificado = base64.b64encode(b"\x89PNG").decode()
    assert rc._bytes_da_imagem(resposta_imagem(codificado)) == b"\x89PNG"


def test_bytes_da_imagem_sem_imagem_retorna_none():
    assert rc._bytes_da_imagem(resposta_texto("só texto")) is None
    assert rc._bytes_da_imagem(SimpleNamespace(candidates=None)) is None


def test_texto_da_resposta_remove_espacos():
    assert rc._texto_da_resposta(resposta_texto("  análise  ")) == "análise"


def test_texto_da_resposta_vazio_quando_text_e_none():
    assert rc._texto_da_resposta(resposta_texto(None)) == ""


def test_texto_da_resposta_vazio_quando_text_lanca_erro():
    class RespostaQuebrada:
        @property
        def text(self):
            raise ValueError("sem texto")

    assert rc._texto_da_resposta(RespostaQuebrada()) == ""
