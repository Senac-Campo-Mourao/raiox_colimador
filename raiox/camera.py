"""Abertura da câmera, independente da interface."""

import sys
import time

import cv2

from raiox import config, preferencias

ESTADO_OK = "ok"
ESTADO_IMAGEM_PRETA = "imagem_preta"
ESTADO_NAO_ENCONTRADA = "nao_encontrada"


def _tentar_abrir(indice, backend):
    """Abre a câmera e espera ela 'acordar'. Retorna (cap, enviando_imagem)."""
    cap = cv2.VideoCapture(indice, backend) if backend is not None else cv2.VideoCapture(indice)
    if not cap.isOpened():
        cap.release()
        return None, False

    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    for _ in range(30):  # as primeiras imagens costumam vir pretas
        ret, frame = cap.read()
        if ret and frame is not None and float(frame.mean()) > 5:
            return cap, True
        time.sleep(0.03)
    return cap, False


def _backends():
    """Backends do OpenCV a tentar, em ordem (no Windows, DirectShow e Media Foundation)."""
    return [cv2.CAP_DSHOW, cv2.CAP_MSMF, None] if sys.platform.startswith("win") else [None]


def indice_preferido():
    """
    Retorna o índice da câmera escolhida pelo usuário (guardado nas preferências) ou, se não
    houver escolha válida, ``config.CAMERA_INDICE``.
    """
    indice = preferencias.ler_preferencias().get("camera_indice")
    if isinstance(indice, int) and not isinstance(indice, bool) and indice >= 0:
        return indice
    return config.CAMERA_INDICE


def abrir_camera(indice=None):
    """Procura uma câmera que esteja enviando imagem.

    Tenta primeiro ``indice`` (ou ``config.CAMERA_INDICE``) e depois os outros índices até
    ``config.CAMERAS_MAX_BUSCA``. No Windows, tenta também os backends DirectShow e Media
    Foundation.

    :param indice: Índice da câmera a tentar primeiro.
    :return: Tupla ``(cap, estado)``. ``estado`` é ``ESTADO_OK``; ``ESTADO_IMAGEM_PRETA``
        quando a câmera abriu mas só envia imagem preta (``cap`` é essa câmera); ou
        ``ESTADO_NAO_ENCONTRADA`` (``cap`` é ``None``).
    """
    primeiro = config.CAMERA_INDICE if indice is None else indice
    indices = [primeiro] + [i for i in range(config.CAMERAS_MAX_BUSCA) if i != primeiro]

    reserva = None  # câmera que abriu mas só mandou imagem preta
    for indice_atual in indices:
        for backend in _backends():
            cap, enviando = _tentar_abrir(indice_atual, backend)
            if cap is None:
                continue
            if enviando:
                if reserva is not None:
                    reserva.release()
                return cap, ESTADO_OK
            if reserva is None:
                reserva = cap
            else:
                cap.release()

    if reserva is not None:
        return reserva, ESTADO_IMAGEM_PRETA
    return None, ESTADO_NAO_ENCONTRADA


def listar_cameras():
    """
    Procura as câmeras que estão enviando imagem, para o usuário escolher uma.

    A câmera em uso deve ser liberada antes: no Windows, a mesma câmera não abre duas vezes.

    :return: Lista de ``(indice, quadro)``, com um quadro de cada câmera encontrada.
    """
    encontradas = []
    for indice in range(config.CAMERAS_MAX_BUSCA):
        for backend in _backends():
            cap, enviando = _tentar_abrir(indice, backend)
            if cap is None:
                continue
            ok, quadro = cap.read() if enviando else (False, None)
            cap.release()
            if ok and quadro is not None:
                encontradas.append((indice, quadro))
                break
    return encontradas
