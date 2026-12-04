"""Testes da abertura da câmera com ``cv2.VideoCapture`` falso."""

from types import SimpleNamespace

import numpy as np
import pytest

from raiox import camera, config, preferencias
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
        self.ajustes = {}

    def isOpened(self):  # noqa: N802 - mesmo nome da API do OpenCV
        return self.abre

    def set(self, propriedade, valor):
        self.ajustes[propriedade] = valor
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


def test_nao_forca_mjpg_por_padrao(cameras):
    comportamento, _ = cameras
    comportamento[0] = (True, [QUADRO_BOM])
    cap, _ = camera.abrir_camera()
    assert camera.cv2.CAP_PROP_FOURCC not in cap.ajustes
    # não pede resolução: com alguns drivers no Windows isso desliga a câmera e trava a leitura
    assert camera.cv2.CAP_PROP_FRAME_WIDTH not in cap.ajustes


def test_pede_a_resolucao_quando_configurada(cameras, monkeypatch):
    comportamento, _ = cameras
    comportamento[0] = (True, [QUADRO_BOM])
    monkeypatch.setattr(config, "CAMERA_RESOLUCAO", (640, 480))
    cap, _ = camera.abrir_camera()
    assert cap.ajustes[camera.cv2.CAP_PROP_FRAME_WIDTH] == 640
    assert cap.ajustes[camera.cv2.CAP_PROP_FRAME_HEIGHT] == 480


def test_no_windows_tenta_primeiro_o_media_foundation(monkeypatch):
    monkeypatch.setattr(camera.sys, "platform", "win32")
    assert camera._backends() == [camera.cv2.CAP_MSMF, camera.cv2.CAP_DSHOW]


def test_forca_mjpg_quando_configurado(cameras, monkeypatch):
    comportamento, _ = cameras
    comportamento[0] = (True, [QUADRO_BOM])
    monkeypatch.setattr(config, "CAMERA_FORCAR_MJPG", True)
    cap, _ = camera.abrir_camera()
    assert camera.cv2.CAP_PROP_FOURCC in cap.ajustes


def test_espera_ate_3_segundos_pela_primeira_imagem(cameras):
    """Webcams no Windows podem levar mais de 1 s para mandar a primeira imagem."""
    comportamento, _ = cameras
    leituras_ate_acordar = config.CAMERA_LEITURAS_ESPERA - 1
    comportamento[0] = (True, [QUADRO_PRETO] * leituras_ate_acordar + [QUADRO_BOM])
    cap, estado = camera.abrir_camera()
    assert (cap.indice, estado) == (0, camera.ESTADO_OK)
    assert config.CAMERA_LEITURAS_ESPERA * config.CAMERA_INTERVALO_ESPERA_S >= 3


def test_desiste_da_camera_cuja_leitura_demora(cameras, monkeypatch):
    """Uma câmera com defeito prende cada leitura: a espera tem limite de tempo total."""
    comportamento, criadas = cameras
    comportamento[0] = (True, [QUADRO_PRETO])
    relogio = [0.0]
    monkeypatch.setattr(camera.time, "monotonic", lambda: relogio[0])
    monkeypatch.setattr(camera.time, "sleep", lambda _s: None)

    def leitura_lenta(*_args):
        relogio[0] += 1.0  # cada leitura leva 1 s
        return False, None

    monkeypatch.setattr(CapturaFalsa, "read", leitura_lenta)
    camera.abrir_camera()
    assert relogio[0] <= config.CAMERA_ESPERA_MAX_S + 1


def test_fora_do_windows_limita_o_tempo_de_cada_leitura(cameras):
    comportamento, _ = cameras
    comportamento[0] = (True, [QUADRO_BOM])
    cap, _ = camera.abrir_camera()
    assert cap.ajustes[camera.cv2.CAP_PROP_READ_TIMEOUT_MSEC] == config.CAMERA_LIMITE_LEITURA_MS


def test_no_windows_usa_o_media_foundation_e_nunca_tenta_o_directshow(monkeypatch):
    """Visto no Windows 10: o Media Foundation funciona e o DirectShow trava na leitura."""
    backends_tentados = []

    def video_capture(indice, backend=None):
        backends_tentados.append(backend)
        if backend == camera.cv2.CAP_DSHOW:
            raise AssertionError("o DirectShow não deveria ser tentado: ele trava")
        return CapturaFalsa(indice, indice == 0, [QUADRO_BOM])

    monkeypatch.setattr(camera.cv2, "VideoCapture", video_capture)
    monkeypatch.setattr(camera.sys, "platform", "win32")
    monkeypatch.setattr(config, "CAMERA_INDICE", 0)
    cap, estado = camera.abrir_camera()
    assert (cap.indice, estado) == (0, camera.ESTADO_OK)
    assert backends_tentados == [camera.cv2.CAP_MSMF]


def test_camera_escura_no_media_foundation_nao_tenta_o_directshow(monkeypatch):
    """Sala escura ou tampa fechada: usa a câmera mesmo assim, sem cair no DirectShow."""
    backends_tentados = []

    def video_capture(indice, backend=None):
        backends_tentados.append((indice, backend))
        if backend == camera.cv2.CAP_DSHOW and indice == 0:
            raise AssertionError("o DirectShow não deveria ser tentado na câmera que já abriu")
        return CapturaFalsa(indice, indice == 0, [QUADRO_PRETO])

    monkeypatch.setattr(camera.cv2, "VideoCapture", video_capture)
    monkeypatch.setattr(camera.sys, "platform", "win32")
    monkeypatch.setattr(config, "CAMERA_INDICE", 0)
    monkeypatch.setattr(config, "CAMERAS_MAX_BUSCA", 2)
    cap, estado = camera.abrir_camera()
    assert (cap.indice, estado) == (0, camera.ESTADO_IMAGEM_PRETA)
    assert (0, camera.cv2.CAP_DSHOW) not in backends_tentados


def test_listar_no_windows_nao_tenta_o_directshow_na_camera_que_abriu(monkeypatch):
    backends_tentados = []

    def video_capture(indice, backend=None):
        backends_tentados.append((indice, backend))
        return CapturaFalsa(indice, indice == 0, [QUADRO_BOM])

    monkeypatch.setattr(camera.cv2, "VideoCapture", video_capture)
    monkeypatch.setattr(camera.sys, "platform", "win32")
    monkeypatch.setattr(config, "CAMERAS_MAX_BUSCA", 2)
    assert [i for i, _ in camera.listar_cameras()] == [0]
    assert (0, camera.cv2.CAP_DSHOW) not in backends_tentados


def test_camera_preta_e_liberada_e_reaberta_no_fim(cameras):
    comportamento, criadas = cameras
    comportamento[1] = (True, [QUADRO_PRETO])
    cap, estado = camera.abrir_camera()
    assert (cap.indice, estado) == (1, camera.ESTADO_IMAGEM_PRETA)
    primeira = next(c for c in criadas if c.indice == 1)
    assert primeira.liberada and primeira is not cap
    assert not cap.liberada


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
    pedidos = []
    monkeypatch.setattr(
        camera, "abrir_camera", lambda indice: pedidos.append(indice) or ("cap", estado)
    )
    assert app.SistemaRaioX.abrir_camera(SimpleNamespace(indice_camera=2)) == "cap"
    assert pedidos == [2]  # abre a câmera escolhida pelo usuário
    assert dialogos == ([dialogo_esperado] if dialogo_esperado else [])


def test_abre_primeiro_o_indice_pedido(cameras):
    comportamento, criadas = cameras
    comportamento[0] = (True, [QUADRO_BOM])
    comportamento[3] = (True, [QUADRO_BOM])
    cap, estado = camera.abrir_camera(3)
    assert (cap.indice, estado) == (3, camera.ESTADO_OK)
    assert criadas[0].indice == 3


# ----------------------------------------------------------------------
# Escolha da câmera
# ----------------------------------------------------------------------
def test_listar_cameras_devolve_so_as_que_enviam_imagem(cameras):
    comportamento, criadas = cameras
    comportamento[0] = (True, [QUADRO_BOM])
    comportamento[1] = (True, [QUADRO_PRETO])  # abre, mas só imagem preta
    comportamento[2] = (True, [QUADRO_BOM])
    encontradas = camera.listar_cameras()
    assert [indice for indice, _ in encontradas] == [0, 2]
    assert all(quadro is not None for _, quadro in encontradas)
    assert all(c.liberada for c in criadas)  # nenhuma fica presa


def test_listar_cameras_sem_nenhuma(cameras):
    assert camera.listar_cameras() == []


def test_indice_preferido_sem_escolha_usa_o_padrao(monkeypatch):
    monkeypatch.setattr(config, "CAMERA_INDICE", 0)
    assert camera.indice_preferido() == 0


def test_indice_preferido_usa_a_camera_escolhida(monkeypatch):
    preferencias.salvar_preferencia("camera_indice", 2)
    assert camera.indice_preferido() == 2


@pytest.mark.parametrize("valor", [-1, "2", True, None, 1.5])
def test_indice_preferido_ignora_valor_invalido(monkeypatch, valor):
    monkeypatch.setattr(config, "CAMERA_INDICE", 0)
    preferencias.salvar_preferencia("camera_indice", valor)
    assert camera.indice_preferido() == 0
