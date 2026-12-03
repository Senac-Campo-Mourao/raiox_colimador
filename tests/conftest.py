"""Fixtures compartilhadas pelos testes."""

from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

PASTA_DADOS = Path(__file__).resolve().parent / "dados"
PASTA_FOTOS = PASTA_DADOS / "fotos"


@pytest.fixture(autouse=True)
def sem_chave_real(monkeypatch):
    """Garante que nenhum teste use a chave real do Gemini."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


@pytest.fixture(autouse=True)
def sem_preferencias_reais(monkeypatch, tmp_path):
    """Grava as preferências (câmera escolhida etc.) numa pasta temporária."""
    from raiox import config

    monkeypatch.setattr(config, "CAMINHO_PREFERENCIAS", tmp_path / "prefs" / "preferencias.json")


@pytest.fixture(autouse=True)
def sem_fotos_inteiras_reais(monkeypatch, tmp_path):
    """Grava as fotos inteiras das capturas numa pasta temporária."""
    from raiox import config

    monkeypatch.setattr(config, "PASTA_FOTOS_INTEIRAS", tmp_path / "fotos_inteiras")


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    """Elimina as pausas de repetição do pipeline Gemini."""
    monkeypatch.setattr("time.sleep", lambda _segundos: None)


def ler_foto(nome):
    """Retorna a foto de teste como a interface a recebe (quadro espelhado)."""
    return cv2.flip(cv2.imread(str(PASTA_FOTOS / nome)), 1)


def fotos_de_teste():
    """Retorna os nomes de todas as fotos reais de teste."""
    return sorted(caminho.name for caminho in PASTA_FOTOS.glob("*.jpeg"))


def quadro_sintetico(retangulo=(100, 80, 200, 150), tamanho=(480, 640), fundo=20, luz=230):
    """Retorna um quadro BGR escuro com um retângulo claro (campo de luz)."""
    altura, largura = tamanho
    quadro = np.full((altura, largura, 3), fundo, dtype=np.uint8)
    if retangulo is not None:
        x, y, w, h = retangulo
        quadro[y : y + h, x : x + w] = luz
    return quadro


# ----------------------------------------------------------------------
# Cliente Gemini falso
# ----------------------------------------------------------------------
def resposta_texto(texto):
    """Retorna uma resposta falsa do Gemini contendo apenas texto."""
    return SimpleNamespace(text=texto, candidates=[])


def resposta_imagem(dados, texto=""):
    """Retorna uma resposta falsa do Gemini contendo uma imagem."""
    parte = SimpleNamespace(inline_data=SimpleNamespace(data=dados))
    candidato = SimpleNamespace(content=SimpleNamespace(parts=[parte]))
    return SimpleNamespace(text=texto, candidates=[candidato])


def png_falso(largura=40, altura=30):
    """Retorna os bytes de um PNG pequeno."""
    ok, buffer = cv2.imencode(".png", np.zeros((altura, largura, 3), dtype=np.uint8))
    assert ok
    return buffer.tobytes()


class ClienteFalso:
    """Imita ``genai.Client``: devolve respostas programadas e registra as chamadas.

    :param respostas: Lista de respostas ou exceções, consumidas na ordem das chamadas.
    """

    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas = []
        self.models = SimpleNamespace(generate_content=self._generate_content)

    def _generate_content(self, model, contents, config=None):
        self.chamadas.append(SimpleNamespace(model=model, contents=contents, config=config))
        resposta = self.respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta
