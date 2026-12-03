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
    campo = _maior_campo_valido(contornos, h * w)
    if campo is None:
        return None

    x, y, cw, ch = cv2.boundingRect(campo)
    m = int(min(cw, ch) * config.MARGEM_COLIMACAO)
    return (x + m, y + m, max(1, cw - 2 * m), max(1, ch - 2 * m))


def _maior_campo_valido(contornos, area_quadro):
    """Devolve o maior contorno com tamanho e forma de campo de luz, ou None.

    Testa do maior para o menor: se a maior mancha clara for a sala ou uma pessoa
    iluminada, um campo de luz menor e retangular ainda pode ser encontrado.
    """
    for contorno in sorted(contornos, key=cv2.contourArea, reverse=True):
        area = cv2.contourArea(contorno)
        fracao = area / float(area_quadro)
        if fracao > config.AREA_MAX_COLIMACAO:
            continue
        if fracao < config.AREA_MIN_COLIMACAO:
            return None  # os seguintes são ainda menores
        if forma_de_campo(contorno):
            return contorno
    return None


def forma_de_campo(contorno):
    """Diz se o contorno tem forma de campo de luz: um retângulo cheio, não alongado demais.

    Usa o menor retângulo que contém o contorno (aceita campo girado):
    ``config.PREENCHIMENTO_MIN_COLIMACAO`` e ``config.PROPORCAO_MAX_COLIMACAO``.
    """
    _, (largura, altura), _ = cv2.minAreaRect(contorno)
    if min(largura, altura) < 1:
        return False
    preenchimento = cv2.contourArea(contorno) / (largura * altura)
    proporcao = max(largura, altura) / min(largura, altura)
    return (
        preenchimento >= config.PREENCHIMENTO_MIN_COLIMACAO
        and proporcao <= config.PROPORCAO_MAX_COLIMACAO
    )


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
