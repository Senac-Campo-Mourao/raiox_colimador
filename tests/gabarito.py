"""Gabarito do campo de luz nas fotos de teste e a medida de acerto (IoU).

Usado pelos testes e pelas ferramentas de ``tests/ferramentas/``. O gabarito guarda o
retângulo do campo marcado por uma pessoa, na orientação da foto no disco. A detecção roda
sobre o quadro espelhado (como o preview), então o retângulo é espelhado antes de comparar.
"""

import json

from tests.conftest import PASTA_DADOS

CAMINHO_GABARITO = PASTA_DADOS / "esperado" / "gabarito_colimacao.json"
IOU_MIN = 0.8  # acerto mínimo exigido em cada foto


def ler_gabarito():
    """Devolve o conteúdo do gabarito: ``{"conferido": bool, "fotos": {nome: [x, y, w, h]}}``."""
    return json.loads(CAMINHO_GABARITO.read_text(encoding="utf-8"))


def gravar_gabarito(dados):
    """Grava o gabarito (o mesmo formato de ``ler_gabarito``)."""
    texto = json.dumps(dados, ensure_ascii=False, indent=2) + "\n"
    CAMINHO_GABARITO.write_text(texto, encoding="utf-8")


def espelhar(retangulo, largura_quadro):
    """Converte ``(x, y, w, h)`` entre a foto no disco e o quadro espelhado (e vice-versa)."""
    x, y, w, h = retangulo
    return (largura_quadro - x - w, y, w, h)


def iou(a, b):
    """Interseção sobre união de dois retângulos ``(x, y, w, h)``: 1 = iguais, 0 = separados.

    Retângulo ``None`` (nada detectado) dá 0.
    """
    if a is None or b is None:
        return 0.0
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    largura = min(ax + aw, bx + bw) - max(ax, bx)
    altura = min(ay + ah, by + bh) - max(ay, by)
    intersecao = max(0, largura) * max(0, altura)
    uniao = aw * ah + bw * bh - intersecao
    return intersecao / uniao if uniao else 0.0
