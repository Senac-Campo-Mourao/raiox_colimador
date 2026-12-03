"""Verificação e ajuste da fotografia do campo de luz."""

import cv2
import numpy as np
from PIL import Image, ImageChops

from raiox import colimacao, config

LIMIAR_FUNDO_LOGO = 20  # diferença do branco a partir da qual o pixel é do desenho


def ajustar_ao_painel(imagem, largura_max=None, altura_max=None):
    """
    Reduz a imagem (se necessário) para caber no painel de exibição.

    :param imagem: Imagem BGR.
    :param largura_max: Largura máxima; ``config.LARGURA_MAX_PAINEL`` se omitida.
    :param altura_max: Altura máxima; ``config.ALTURA_MAX_PAINEL`` se omitida.
    :return: A imagem, reduzida se não couber (nunca é ampliada).
    """
    largura_max = config.LARGURA_MAX_PAINEL if largura_max is None else largura_max
    altura_max = config.ALTURA_MAX_PAINEL if altura_max is None else altura_max
    h, w = imagem.shape[:2]
    escala = min(largura_max / w, altura_max / h, 1.0)
    if escala < 1.0:
        imagem = cv2.resize(
            imagem,
            (max(1, int(w * escala)), max(1, int(h * escala))),
            interpolation=cv2.INTER_AREA,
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

    estourado = float((cinza >= config.NIVEL_ESTOURADO).mean())
    if estourado > config.ESTOURADO_MAX:
        avisos.append(
            f"Campo de luz estourado: {estourado:.0%} do recorte está branco, sem detalhe. "
            "Diminua a luz da sala ou a intensidade da luz do colimador."
        )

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


def preparar_fotos(frame, rect):
    """Ajusta a foto uma vez e devolve a foto inteira e o recorte do campo de luz.

    A foto inteira vai para a etapa 1 do Gemini (análise); o recorte, para a etapa 2 (imagem).

    :param frame: Quadro da câmera como aparece na tela (espelhado).
    :param rect: Retângulo ``(x, y, w, h)`` do campo de luz, nas coordenadas da tela.
    :return: ``(inteira, corte)``, os dois na orientação real da câmera
        (se ``config.CORTE_SEM_ESPELHO``).
    """
    ajustada = ajustar_foto(frame)
    corte = colimacao.recortar(ajustada, rect)
    if config.CORTE_SEM_ESPELHO:  # desfaz o espelhamento da tela
        ajustada = cv2.flip(ajustada, 1)
        corte = cv2.flip(corte, 1)
    return ajustada, corte


def preparar_recorte(frame, rect):
    """Ajusta a foto, recorta o campo de luz e desfaz o espelhamento (veja ``preparar_fotos``)."""
    return preparar_fotos(frame, rect)[1]


def codificar_jpeg(imagem, qualidade=None):
    """Codifica uma imagem BGR em JPEG.

    :param qualidade: 0 a 100; ``config.QUALIDADE_JPEG_ETAPA_1`` se omitida.
    :return: Bytes do JPEG.
    :raises ValueError: Se o OpenCV não conseguir codificar.
    """
    qualidade = config.QUALIDADE_JPEG_ETAPA_1 if qualidade is None else qualidade
    ok, dados = cv2.imencode(".jpg", imagem, [cv2.IMWRITE_JPEG_QUALITY, qualidade])
    if not ok:
        raise ValueError("Não foi possível codificar a foto em JPEG.")
    return dados.tobytes()


def preparar_logo(caminho, altura):
    """
    Abre o logotipo, corta a margem branca em volta e redimensiona para a altura dada.

    :param caminho: Arquivo da imagem do logotipo.
    :param altura: Altura final em pixels (a largura segue a proporção).
    :return: ``PIL.Image`` em RGB.
    :raises OSError: Se o arquivo não existir ou não for uma imagem.
    """
    logo = Image.open(caminho).convert("RGB")
    branco = Image.new("RGB", logo.size, (255, 255, 255))
    diferenca = ImageChops.difference(logo, branco).convert("L")
    caixa = diferenca.point(lambda v: 255 if v > LIMIAR_FUNDO_LOGO else 0).getbbox()
    if caixa:
        logo = logo.crop(caixa)
    largura = max(1, round(logo.width * altura / logo.height))
    return logo.resize((largura, altura), Image.Resampling.LANCZOS)


def miniatura_camera(quadro, tamanho):
    """
    Reduz um quadro da câmera para a janela de escolha, espelhado como o preview.

    :param quadro: Quadro BGR da câmera (orientação real).
    :param tamanho: ``(largura, altura)`` máximos.
    :return: ``PIL.Image`` em RGB.
    """
    rgb = cv2.cvtColor(cv2.flip(quadro, 1), cv2.COLOR_BGR2RGB)
    miniatura = Image.fromarray(rgb)
    miniatura.thumbnail(tamanho)
    return miniatura
