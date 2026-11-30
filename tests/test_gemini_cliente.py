"""Testes das funções auxiliares do cliente Gemini."""

import base64
from types import SimpleNamespace

import pytest

from raiox import config
from raiox.gemini import cliente
from tests.conftest import resposta_imagem, resposta_texto


# ----------------------------------------------------------------------
# obter_chave_gemini
# ----------------------------------------------------------------------
@pytest.fixture
def pasta_chave(tmp_path, monkeypatch):
    """Faz o programa procurar a chave numa pasta temporária vazia."""
    monkeypatch.setattr(config, "PASTA_RAIZ", tmp_path)
    monkeypatch.setattr(config, "CAMINHO_CHAVE", tmp_path / "gemini_key.txt")
    return tmp_path


def test_chave_vem_da_variavel_de_ambiente(pasta_chave, monkeypatch):
    (pasta_chave / "gemini_key.txt").write_text("chave-do-arquivo")
    monkeypatch.setenv("GEMINI_API_KEY", "  chave-do-ambiente  ")
    assert cliente.obter_chave_gemini() == "chave-do-ambiente"


def test_chave_vem_do_arquivo_padrao(pasta_chave):
    (pasta_chave / "gemini_key.txt").write_text("\n\nchave-do-arquivo\n")
    assert cliente.obter_chave_gemini() == "chave-do-arquivo"


def test_chave_usa_so_a_primeira_palavra(pasta_chave):
    (pasta_chave / "gemini_key.txt").write_text("chave-abc minha chave do AI Studio\noutra")
    assert cliente.obter_chave_gemini() == "chave-abc"


def test_chave_aceita_nomes_alternativos_de_arquivo(pasta_chave):
    (pasta_chave / "gemini-key.txt.txt").write_text("chave-alternativa")
    assert cliente.obter_chave_gemini() == "chave-alternativa"


def test_chave_ignora_bom_do_utf8(pasta_chave):
    (pasta_chave / "gemini_key.txt").write_bytes("﻿chave-bom".encode())
    assert cliente.obter_chave_gemini() == "chave-bom"


def test_sem_chave_retorna_texto_vazio(pasta_chave):
    assert cliente.obter_chave_gemini() == ""
    assert not cliente.gemini_configurado()


def test_salvar_chave_cria_a_pasta_e_grava_so_a_chave(tmp_path, monkeypatch):
    destino = tmp_path / "AppData" / "RaioX" / "gemini_key.txt"
    monkeypatch.setattr(config, "CAMINHO_CHAVE", destino)
    assert cliente.salvar_chave("  chave-nova \n") == "chave-nova"
    assert destino.read_text(encoding="utf-8") == "chave-nova\n"
    assert cliente.obter_chave_gemini() == "chave-nova"


@pytest.mark.parametrize("texto", ["", "   ", None, "duas palavras"])
def test_salvar_chave_recusa_texto_vazio_ou_com_espacos(pasta_chave, texto):
    with pytest.raises(ValueError):
        cliente.salvar_chave(texto)
    assert not config.CAMINHO_CHAVE.exists()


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
    texto = cliente.traduzir_erro(RuntimeError(mensagem))
    primeira_linha, resto = texto.split("\n", 1)
    assert trecho_da_dica in primeira_linha
    assert resto == mensagem


def test_traduzir_erro_desconhecido_devolve_so_a_mensagem():
    assert cliente.traduzir_erro(RuntimeError("falha qualquer")) == "falha qualquer"


def test_traduzir_erro_limita_a_mensagem_a_400_caracteres():
    assert cliente.traduzir_erro(RuntimeError("x" * 1000)) == "x" * 400


# ----------------------------------------------------------------------
# Leitura das respostas
# ----------------------------------------------------------------------
def test_bytes_da_imagem_devolve_os_dados_binarios():
    assert cliente.bytes_da_imagem(resposta_imagem(b"\x89PNG")) == b"\x89PNG"


def test_bytes_da_imagem_decodifica_base64():
    codificado = base64.b64encode(b"\x89PNG").decode()
    assert cliente.bytes_da_imagem(resposta_imagem(codificado)) == b"\x89PNG"


def test_bytes_da_imagem_sem_imagem_retorna_none():
    assert cliente.bytes_da_imagem(resposta_texto("só texto")) is None
    assert cliente.bytes_da_imagem(SimpleNamespace(candidates=None)) is None


def test_texto_da_resposta_remove_espacos():
    assert cliente.texto_da_resposta(resposta_texto("  análise  ")) == "análise"


def test_texto_da_resposta_vazio_quando_text_e_none():
    assert cliente.texto_da_resposta(resposta_texto(None)) == ""


def test_texto_da_resposta_vazio_quando_text_lanca_erro():
    class RespostaQuebrada:
        @property
        def text(self):
            raise ValueError("sem texto")

    assert cliente.texto_da_resposta(RespostaQuebrada()) == ""


def test_texto_da_resposta_vazio_quando_a_estrutura_e_invalida():
    class RespostaSemConteudo:
        @property
        def text(self):
            return None.parts  # AttributeError, como numa resposta malformada

    assert cliente.texto_da_resposta(RespostaSemConteudo()) == ""


def test_texto_da_resposta_nao_esconde_erros_inesperados():
    class RespostaComErroDeRede:
        @property
        def text(self):
            raise ConnectionError("rede")

    with pytest.raises(ConnectionError):
        cliente.texto_da_resposta(RespostaComErroDeRede())
