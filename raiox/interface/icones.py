"""Ícones pequenos desenhados com o Pillow (coração, café, engrenagem).

Emojis e símbolos como ⚙ dependem das fontes do sistema e o Tkinter nem sempre os mostra
(em muitos computadores aparece um quadrado vazio). Desenhados, ficam iguais em qualquer lugar.
"""

import math

from PIL import Image, ImageDraw

SUPERAMOSTRA = 4  # desenha maior e reduz, para suavizar as bordas

AZUL_CORACAO = (59, 130, 246)
MARROM_CAFE = (146, 94, 54)
CINZA_VAPOR = (170, 170, 170)


def _reduzir(imagem, tamanho):
    """Reduz o desenho superamostrado para o tamanho final, com suavização."""
    return imagem.resize((tamanho, tamanho), Image.Resampling.LANCZOS)


def coracao(tamanho, cor=AZUL_CORACAO):
    """
    Desenha um coração.

    :param tamanho: Lado do ícone em pixels.
    :param cor: Cor RGB.
    :return: ``PIL.Image`` RGBA com fundo transparente.
    """
    t = tamanho * SUPERAMOSTRA
    img = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = t * 0.235  # os dois círculos de cima ocupam de 3% a 97% da largura
    cy = t * 0.36
    d.ellipse((t * 0.5 - 2 * r, cy - r, t * 0.5, cy + r), fill=cor)
    d.ellipse((t * 0.5, cy - r, t * 0.5 + 2 * r, cy + r), fill=cor)
    d.polygon(
        [
            (t * 0.5 - 2 * r + t * 0.015, cy + r * 0.35),
            (t * 0.5 + 2 * r - t * 0.015, cy + r * 0.35),
            (t * 0.5, t * 0.92),
        ],
        fill=cor,
    )
    return _reduzir(img, tamanho)


def cafe(tamanho, cor=MARROM_CAFE, cor_vapor=CINZA_VAPOR):
    """
    Desenha uma xícara de café com vapor.

    :param tamanho: Lado do ícone em pixels.
    :param cor: Cor RGB da xícara.
    :param cor_vapor: Cor RGB do vapor.
    :return: ``PIL.Image`` RGBA com fundo transparente.
    """
    t = tamanho * SUPERAMOSTRA
    img = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    linha = max(1, round(t * 0.07))
    # vapor
    for x in (0.32, 0.5):
        d.arc(
            (t * (x - 0.06), t * 0.05, t * (x + 0.06), t * 0.2),
            90,
            270,
            fill=cor_vapor,
            width=linha,
        )
        d.arc(
            (t * (x - 0.06), t * 0.18, t * (x + 0.06), t * 0.33),
            270,
            90,
            fill=cor_vapor,
            width=linha,
        )
    # xícara, alça e pires
    d.rounded_rectangle((t * 0.12, t * 0.4, t * 0.7, t * 0.85), radius=t * 0.12, fill=cor)
    d.ellipse((t * 0.6, t * 0.48, t * 0.88, t * 0.74), outline=cor, width=linha)
    d.rounded_rectangle((t * 0.05, t * 0.86, t * 0.82, t * 0.94), radius=t * 0.04, fill=cor)
    return _reduzir(img, tamanho)


def engrenagem(tamanho, cor, dentes=8):
    """
    Desenha uma engrenagem (ícone de configurações).

    :param tamanho: Lado do ícone em pixels.
    :param cor: Cor RGB.
    :param dentes: Quantidade de dentes.
    :return: ``PIL.Image`` RGBA com fundo transparente.
    """
    t = tamanho * SUPERAMOSTRA
    img = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = t / 2
    raio_corpo = t * 0.32
    raio_dente = t * 0.47
    meia_largura = math.pi / dentes * 0.45  # metade da largura angular de cada dente
    for i in range(dentes):
        a = 2 * math.pi * i / dentes
        pontos = [
            (
                c + raio_corpo * math.cos(a - meia_largura * 1.3),
                c + raio_corpo * math.sin(a - meia_largura * 1.3),
            ),
            (
                c + raio_dente * math.cos(a - meia_largura),
                c + raio_dente * math.sin(a - meia_largura),
            ),
            (
                c + raio_dente * math.cos(a + meia_largura),
                c + raio_dente * math.sin(a + meia_largura),
            ),
            (
                c + raio_corpo * math.cos(a + meia_largura * 1.3),
                c + raio_corpo * math.sin(a + meia_largura * 1.3),
            ),
        ]
        d.polygon(pontos, fill=cor)
    d.ellipse((c - raio_corpo, c - raio_corpo, c + raio_corpo, c + raio_corpo), fill=cor)
    furo = t * 0.13
    d.ellipse((c - furo, c - furo, c + furo, c + furo), fill=(0, 0, 0, 0))
    return _reduzir(img, tamanho)
