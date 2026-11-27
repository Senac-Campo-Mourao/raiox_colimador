"""Abertura da câmera, independente da interface."""

import sys
import time

import cv2

from raiox import config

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


def abrir_camera():
    """Procura uma câmera que esteja enviando imagem.

    Tenta primeiro ``config.CAMERA_INDICE`` e depois os índices 0 a 3. No Windows, tenta
    também os backends DirectShow e Media Foundation.

    :return: Tupla ``(cap, estado)``. ``estado`` é ``ESTADO_OK``; ``ESTADO_IMAGEM_PRETA``
        quando a câmera abriu mas só envia imagem preta (``cap`` é essa câmera); ou
        ``ESTADO_NAO_ENCONTRADA`` (``cap`` é ``None``).
    """
    backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, None] if sys.platform.startswith("win") else [None]
    indices = [config.CAMERA_INDICE] + [i for i in range(4) if i != config.CAMERA_INDICE]

    reserva = None  # câmera que abriu mas só mandou imagem preta
    for indice in indices:
        for backend in backends:
            cap, enviando = _tentar_abrir(indice, backend)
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
