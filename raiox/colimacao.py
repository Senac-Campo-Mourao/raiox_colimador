"""Detecção e recorte do campo de luz do colimador."""

import cv2
import numpy as np

from raiox import config


def detectar_colimacao(frame):
    """Retorna (x, y, w, h) do campo de luz do colimador ou None se não achar."""
    h, w = frame.shape[:2]
    cinza = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    cinza = cv2.GaussianBlur(cinza, (0, 0), 3)

    p99 = float(np.percentile(cinza, 99))
    if p99 < 90:  # sem luz de campo acesa
        return None

    _, binaria = cv2.threshold(
        cinza, int(p99 * config.FATOR_LIMIAR_COLIMACAO), 255, cv2.THRESH_BINARY
    )

    # fecha buracos escuros dentro do campo (cabelo, sombra da janela, etc.)
    k = max(15, int(min(h, w) * 0.06)) | 1
    binaria = cv2.morphologyEx(
        binaria, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (k, k))
    )
    # remove manchas pequenas
    binaria = cv2.morphologyEx(
        binaria, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    )

    contornos, _ = cv2.findContours(binaria, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contornos:
        return None

    maior = max(contornos, key=cv2.contourArea)
    fracao = cv2.contourArea(maior) / float(h * w)
    if not (config.AREA_MIN_COLIMACAO <= fracao <= config.AREA_MAX_COLIMACAO):
        return None

    x, y, cw, ch = cv2.boundingRect(maior)
    m = int(min(cw, ch) * config.MARGEM_COLIMACAO)
    return (x + m, y + m, max(1, cw - 2 * m), max(1, ch - 2 * m))


def recortar(frame, rect):
    """Retorna uma cópia da região ``(x, y, w, h)`` do quadro."""
    x, y, w, h = rect
    return frame[y : y + h, x : x + w].copy()


def suavizar_retangulo(anterior, novo):
    """Retorna a média ponderada entre o retângulo anterior e o novo, para ele não tremer.

    :param anterior: Retângulo ``(x, y, w, h)`` suavizado até agora, ou ``None``.
    :param novo: Retângulo detectado no quadro atual.
    """
    if anterior is None:
        return novo
    return tuple(
        int(config.SUAVIZACAO_PESO_ANTERIOR * a + config.SUAVIZACAO_PESO_NOVO * b)
        for a, b in zip(anterior, novo, strict=True)
    )
