"""Testes da abertura da câmera com ``cv2.VideoCapture`` falso."""

import numpy as np
import pytest

from raiox import camera, config
from raiox.interface import app

QUADRO_BOM = np.full((4, 4, 3), 120, dtype=np.uint8)
QUADRO_PRETO = np.zeros((4, 4, 3), dtype=np.uint8)


class CapturaFalsa:
    """Imita ``cv2.VideoCapture`` para um índice de câmera."""

    def __init__(self, indice, abre, quadros):
        self.indice = indice
        self.abre = abre
        self.quadros = list(quadros)
        self.liberada = False

    def isOpened(self):  # noqa: N802 - mesmo nome da API do OpenCV
        return self.abre

    def set(self, *_args):
        return True

    def read(self):
        quadro = self.quadros.pop(0) if len(self.quadros) > 1 else self.quadros[0]
        return True, quadro

    def release(self):
        self.liberada = True


@pytest.fixture
def cameras(monkeypatch):
    """Configura as câmeras falsas por índice e retorna as capturas criadas."""
    criadas = []
    comportamento = {}

    def video_capture(indice, *_backend):
        abre, quadros = comportamento.get(indice, (False, [QUADRO_PRETO]))
        captura = CapturaFalsa(indice, abre, quadros)
        criadas.append(captura)
        return captura

    monkeypatch.setattr(camera.cv2, "VideoCapture", video_capture)
    monkeypatch.setattr(camera.sys, "platform", "linux")
    monkeypatch.setattr(config, "CAMERA_INDICE", 0)
    return comportamento, criadas


def test_usa_a_camera_configurada_quando_envia_imagem(cameras):
    comportamento, _ = cameras
    comportamento[0] = (True, [QUADRO_BOM])
    cap, estado = camera.abrir_camera()
    assert (cap.indice, estado) == (0, camera.ESTADO_OK)


def test_espera_a_camera_acordar(cameras):
    comportamento, _ = cameras
    comportamento[0] = (True, [QUADRO_PRETO] * 5 + [QUADRO_BOM])
    cap, estado = camera.abrir_camera()
    assert (cap.indice, estado) == (0, camera.ESTADO_OK)


def test_tenta_os_outros_indices_quando_a_configurada_nao_abre(cameras):
    comportamento, criadas = cameras
    comportamento[2] = (True, [QUADRO_BOM])
    cap, estado = camera.abrir_camera()
    assert (cap.indice, estado) == (2, camera.ESTADO_OK)
    assert all(c.liberada for c in criadas if c is not cap)


def test_comeca_pelo_indice_configurado(cameras, monkeypatch):
    comportamento, criadas = cameras
    monkeypatch.setattr(config, "CAMERA_INDICE", 1)
    comportamento[1] = (True, [QUADRO_BOM])
    comportamento[0] = (True, [QUADRO_BOM])
    cap, _ = camera.abrir_camera()
    assert cap.indice == 1
    assert [c.indice for c in criadas] == [1]


def test_camera_preta_e_devolvida_como_reserva(cameras):
    comportamento, criadas = cameras
    comportamento[0] = (True, [QUADRO_PRETO])
    comportamento[3] = (True, [QUADRO_PRETO])
    cap, estado = camera.abrir_camera()
    assert (cap.indice, estado) == (0, camera.ESTADO_IMAGEM_PRETA)
    assert not cap.liberada
    assert [c.liberada for c in criadas if c.indice == 3] == [True]


def test_camera_boa_tem_preferencia_sobre_a_preta(cameras):
    comportamento, criadas = cameras
    comportamento[0] = (True, [QUADRO_PRETO])
    comportamento[1] = (True, [QUADRO_BOM])
    cap, estado = camera.abrir_camera()
    assert (cap.indice, estado) == (1, camera.ESTADO_OK)
    assert criadas[0].liberada


def test_nenhuma_camera_encontrada(cameras):
    assert camera.abrir_camera() == (None, camera.ESTADO_NAO_ENCONTRADA)


@pytest.mark.parametrize(
    ("estado", "dialogo_esperado"),
    [
        (camera.ESTADO_OK, None),
        (camera.ESTADO_IMAGEM_PRETA, ("showwarning", "Câmera preta")),
        (camera.ESTADO_NAO_ENCONTRADA, ("showerror", "Erro de câmera")),
    ],
)
def test_interface_avisa_conforme_o_estado(monkeypatch, estado, dialogo_esperado):
    dialogos = []
    for nome in ("showwarning", "showerror"):
        monkeypatch.setattr(
            app.messagebox, nome, lambda titulo, _texto, _n=nome: dialogos.append((_n, titulo))
        )
    monkeypatch.setattr(camera, "abrir_camera", lambda: ("cap", estado))
    assert app.SistemaRaioX.abrir_camera(None) == "cap"
    assert dialogos == ([dialogo_esperado] if dialogo_esperado else [])
