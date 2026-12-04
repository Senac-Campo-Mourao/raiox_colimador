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
    campo = _maior_campo_valido(contornos, h, w)
    if campo is None:
        return None

    x, y, cw, ch = cv2.boundingRect(campo)
    m = int(min(cw, ch) * config.MARGEM_COLIMACAO)
    return (x + m, y + m, max(1, cw - 2 * m), max(1, ch - 2 * m))


def _maior_campo_valido(contornos, altura, largura):
    """Devolve os pontos do maior candidato com tamanho e forma de campo de luz, ou None.

    Os candidatos são cada mancha clara sozinha e cada grupo de manchas vizinhas: o
    paciente, mais escuro, pode partir o campo em pedaços (rosto no crânio AP). Vence o
    candidato com mais área clara; assim, se a maior mancha for a sala ou uma pessoa
    iluminada, um campo de luz menor e retangular ainda pode ser encontrado.
    """
    area_quadro = float(altura * largura)
    pedacos = [
        c for c in contornos if cv2.contourArea(c) >= config.AREA_PEDACO_COLIMACAO * area_quadro
    ]
    candidatos = [[p] for p in pedacos]
    candidatos += [g for g in _agrupar_vizinhos(pedacos) if len(g) > 1]

    melhor, melhor_area = None, 0.0
    for grupo in candidatos:
        pontos = np.vstack(grupo)
        area_clara = sum(cv2.contourArea(c) for c in grupo)
        area_convexa = cv2.contourArea(cv2.convexHull(pontos))
        fracao = area_convexa / area_quadro
        if not config.AREA_MIN_COLIMACAO <= fracao <= config.AREA_MAX_COLIMACAO:
            continue
        if area_clara > melhor_area and forma_de_campo(pontos, area_clara):
            melhor, melhor_area = pontos, area_clara
    return melhor


def _agrupar_vizinhos(contornos):
    """Junta os contornos vizinhos em grupos.

    Dois contornos são vizinhos se o vão entre os retângulos envolventes for até
    ``config.DISTANCIA_PEDACOS_COLIMACAO`` vezes o maior lado do menor dos dois. A
    vizinhança é transitiva: se A é vizinho de B e B de C, os três ficam no mesmo grupo.
    """
    caixas = [cv2.boundingRect(c) for c in contornos]
    grupo_de = list(range(len(contornos)))

    def raiz(i):
        while grupo_de[i] != i:
            i = grupo_de[i]
        return i

    for i, (xa, ya, wa, ha) in enumerate(caixas):
        for j in range(i + 1, len(caixas)):
            xb, yb, wb, hb = caixas[j]
            folga_x = max(xa, xb) - min(xa + wa, xb + wb)
            folga_y = max(ya, yb) - min(ya + ha, yb + hb)
            distancia = config.DISTANCIA_PEDACOS_COLIMACAO * min(max(wa, ha), max(wb, hb))
            if max(folga_x, folga_y) <= distancia:
                grupo_de[raiz(j)] = raiz(i)

    grupos = {}
    for i, contorno in enumerate(contornos):
        grupos.setdefault(raiz(i), []).append(contorno)
    return list(grupos.values())


def forma_de_campo(pontos, area_clara=None):
    """Diz se a mancha (ou grupo de manchas) tem forma de campo de luz.

    O campo é um retângulo cheio, não alongado demais, que pode estar parcialmente
    coberto pelo paciente. Usa o contorno convexo dos pontos e o menor retângulo que o
    contém (aceita campo girado):

    - o contorno convexo preenche ``config.PREENCHIMENTO_MIN_COLIMACAO`` do retângulo
      (uma mancha em L ou triangular não preenche);
    - a parte clara cobre ``config.SOLIDEZ_MIN_COLIMACAO`` do contorno convexo (o
      paciente pode tapar o meio do campo, mas não quase tudo);
    - os lados têm proporção até ``config.PROPORCAO_MAX_COLIMACAO``.

    :param pontos: Pontos de um contorno ou de vários contornos empilhados.
    :param area_clara: Área clara da mancha; se omitida, a área do próprio contorno.
    """
    convexo = cv2.convexHull(pontos)
    area_convexa = cv2.contourArea(convexo)
    _, (lado_a, lado_b), _ = cv2.minAreaRect(convexo)
    if min(lado_a, lado_b) < 1 or area_convexa <= 0:
        return False
    if area_clara is None:
        area_clara = cv2.contourArea(pontos)
    preenchimento = area_convexa / (lado_a * lado_b)
    solidez = area_clara / area_convexa
    proporcao = max(lado_a, lado_b) / min(lado_a, lado_b)
    return (
        preenchimento >= config.PREENCHIMENTO_MIN_COLIMACAO
        and solidez >= config.SOLIDEZ_MIN_COLIMACAO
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
