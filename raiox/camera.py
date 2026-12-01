"""Abertura da câmera, independente da interface."""

import logging
import sys
import time

import cv2

from raiox import config, preferencias

logger = logging.getLogger(__name__)

ESTADO_OK = "ok"
ESTADO_IMAGEM_PRETA = "imagem_preta"
ESTADO_NAO_ENCONTRADA = "nao_encontrada"

BRILHO_MIN_IMAGEM = 5  # brilho médio abaixo disso conta como imagem preta


def _nome_backend(backend):
    """Nome legível do backend do OpenCV, para o log."""
    nomes = {cv2.CAP_DSHOW: "DirectShow", cv2.CAP_MSMF: "Media Foundation"}
    return "padrão" if backend is None else nomes.get(backend, str(backend))


def _criar_captura(indice, backend):
    """Abre a câmera e aplica as configurações. Retorna o ``VideoCapture`` ou ``None``."""
    cap = cv2.VideoCapture(indice, backend) if backend is not None else cv2.VideoCapture(indice)
    if not cap.isOpened():
        cap.release()
        return None
    if config.CAMERA_FORCAR_MJPG:
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    return cap


def _tentar_abrir(indice, backend):
    """
    Abre a câmera e espera ela 'acordar' (as primeiras imagens costumam vir pretas ou falhar).

    Espera até ``config.CAMERA_LEITURAS_ESPERA`` leituras, com
    ``config.CAMERA_INTERVALO_ESPERA_S`` segundos entre elas (cerca de 3 s no total): no
    Windows, várias webcams demoram mais de 1 s para mandar a primeira imagem.

    :return: Tupla ``(cap, enviando_imagem)``; ``cap`` é ``None`` se a câmera não abriu.
    """
    nome = f"Câmera {indice} ({_nome_backend(backend)})"
    cap = _criar_captura(indice, backend)
    if cap is None:
        logger.info("%s: não abriu", nome)
        return None, False

    falhas = 0
    brilho = None
    for _ in range(config.CAMERA_LEITURAS_ESPERA):
        ret, frame = cap.read()
        if ret and frame is not None:
            brilho = float(frame.mean())
            if brilho > BRILHO_MIN_IMAGEM:
                logger.info("%s: enviando imagem", nome)
                return cap, True
        else:
            falhas += 1
        time.sleep(config.CAMERA_INTERVALO_ESPERA_S)

    if brilho is None:
        logger.info("%s: abriu, mas nenhuma leitura deu certo", nome)
    else:
        logger.info(
            "%s: abriu, mas só imagem preta (brilho %.1f; %d leituras falharam)",
            nome,
            brilho,
            falhas,
        )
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

    Uma câmera que abre mas só manda imagem preta é liberada na hora, porque no Windows a
    mesma câmera não abre duas vezes e prendê-la impediria as outras tentativas. Se nenhuma
    câmera mandar imagem, a primeira dessas é reaberta e devolvida.

    :param indice: Índice da câmera a tentar primeiro.
    :return: Tupla ``(cap, estado)``. ``estado`` é ``ESTADO_OK``; ``ESTADO_IMAGEM_PRETA``
        quando a câmera abriu mas só envia imagem preta (``cap`` é essa câmera); ou
        ``ESTADO_NAO_ENCONTRADA`` (``cap`` é ``None``).
    """
    primeiro = config.CAMERA_INDICE if indice is None else indice
    indices = [primeiro] + [i for i in range(config.CAMERAS_MAX_BUSCA) if i != primeiro]

    reserva = None  # (indice, backend) da primeira câmera que abriu mas só mandou imagem preta
    for indice_atual in indices:
        for backend in _backends():
            cap, enviando = _tentar_abrir(indice_atual, backend)
            if cap is None:
                continue
            if enviando:
                return cap, ESTADO_OK
            cap.release()
            if reserva is None:
                reserva = (indice_atual, backend)

    if reserva is not None:
        cap = _criar_captura(*reserva)
        if cap is not None:
            logger.warning(
                "Nenhuma câmera enviou imagem; usando a câmera %d mesmo assim", reserva[0]
            )
            return cap, ESTADO_IMAGEM_PRETA
    logger.warning("Nenhuma câmera encontrada")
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
