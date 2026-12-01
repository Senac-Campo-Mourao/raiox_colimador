"""Testes dos ícones desenhados (``raiox.interface.icones``)."""

import pytest

from raiox.interface import icones


@pytest.mark.parametrize(
    "desenhar",
    [icones.coracao, icones.cafe, lambda t: icones.engrenagem(t, (136, 136, 136))],
)
def test_icone_tem_o_tamanho_pedido_e_fundo_transparente(desenhar):
    icone = desenhar(14)
    assert icone.size == (14, 14)
    assert icone.mode == "RGBA"
    assert icone.getpixel((0, 0))[3] == 0  # canto transparente
    assert icone.getchannel("A").getextrema()[1] >= 250  # tem desenho opaco


def test_coracao_e_azul():
    r, g, b, a = icones.coracao(28).getpixel((14, 14))
    assert a >= 250 and b > r and b > g


def test_engrenagem_tem_furo_no_meio():
    assert icones.engrenagem(28, (136, 136, 136)).getpixel((14, 14))[3] == 0
