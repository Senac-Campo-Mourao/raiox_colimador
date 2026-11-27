"""Verificação e ajuste da fotografia do campo de luz."""

import cv2
import numpy as np

from raiox import colimacao, config


def ajustar_ao_painel(imagem):
    """Reduz a imagem (se necessário) para caber no painel de exibição."""
    h, w = imagem.shape[:2]
    escala = min(config.LARGURA_MAX_PAINEL / w, config.ALTURA_MAX_PAINEL / h, 1.0)
    if escala < 1.0:
        imagem = cv2.resize(
            imagem, (int(w * escala), int(h * escala)), interpolation=cv2.INTER_AREA
        )
    return imagem


def verificar_imagem(frame, rect):
    """
    Verifica se a fotografia está adequada.
    Retorna (erro_fatal, avisos): erro_fatal impede o prosseguimento;
    avisos permitem continuar se o usuário quiser.
    """
    if rect is None:
        return "O campo de luz do colimador não foi detectado.", []

    avisos = []
    corte = colimacao.recortar(frame, rect)
    cinza = cv2.cvtColor(corte, cv2.COLOR_BGR2GRAY)

    brilho = float(cinza.mean())
    if brilho < config.BRILHO_MIN:
        avisos.append(f"Imagem muito escura (brilho {brilho:.0f}).")
    elif brilho > config.BRILHO_MAX:
        avisos.append(f"Imagem muito clara/estourada (brilho {brilho:.0f}).")

    nitidez = float(cv2.Laplacian(cinza, cv2.CV_64F).var())
    if nitidez < config.NITIDEZ_MIN:
        avisos.append(f"Imagem possivelmente desfocada (nitidez {nitidez:.0f}).")

    return None, avisos


def ajustar_foto(frame):
    """Ajusta iluminação e qualidade da foto.

    Aplica gama para equilibrar o brilho, CLAHE na luminância e leve redução de ruído.
    """
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    luminancia, a, b = cv2.split(lab)

    media = float(np.clip(luminancia.mean(), 1.0, 254.0)) / 255.0
    gama = float(np.clip(np.log(0.5) / np.log(media), 0.6, 1.6))
    lut = np.array([((i / 255.0) ** gama) * 255.0 for i in range(256)]).astype(np.uint8)
    luminancia = cv2.LUT(luminancia, lut)

    luminancia = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(luminancia)
    ajustada = cv2.cvtColor(cv2.merge((luminancia, a, b)), cv2.COLOR_LAB2BGR)
    return cv2.fastNlMeansDenoisingColored(ajustada, None, 3, 3, 7, 21)


def preparar_recorte(frame, rect):
    """Ajusta a foto, recorta o campo de luz e desfaz o espelhamento da tela.

    :param frame: Quadro da câmera como aparece na tela (espelhado).
    :param rect: Retângulo ``(x, y, w, h)`` do campo de luz.
    :return: Recorte na orientação real da câmera (se ``config.CORTE_SEM_ESPELHO``).
    """
    ajustada = ajustar_foto(frame)
    corte = colimacao.recortar(ajustada, rect)
    if config.CORTE_SEM_ESPELHO:
        corte = cv2.flip(corte, 1)  # desfaz o espelhamento da tela
    return corte
