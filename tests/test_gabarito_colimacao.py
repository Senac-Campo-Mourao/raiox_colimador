"""A detecção acerta o campo de luz marcado à mão nas fotos reais (IoU >= IOU_MIN)?"""

import pytest

from raiox import colimacao
from tests import gabarito
from tests.conftest import fotos_de_teste, ler_foto

GABARITO = gabarito.ler_gabarito()

# Falhas conhecidas: o campo ocupa só 1,8% da foto (abaixo de AREA_MIN_COLIMACAO) e, no
# cranio_ap, o rosto parte o campo em dois. Corrigir é a tarefa T2 de context/p4_colimacao.md;
# strict=True faz o teste avisar quando passarem a acertar, para tirar daqui.
FALHAS_CONHECIDAS = {"cervical_ap.jpeg", "cranio_ap.jpeg", "cranio_pa.jpeg"}


def _caso(nome):
    marca = (
        pytest.mark.xfail(strict=True, reason="T2: campo pequeno")
        if nome in FALHAS_CONHECIDAS
        else ()
    )
    return pytest.param(nome, marks=marca)


def test_gabarito_cobre_todas_as_fotos():
    assert sorted(GABARITO["fotos"]) == fotos_de_teste()


@pytest.mark.parametrize("nome", [_caso(n) for n in fotos_de_teste()])
def test_deteccao_acerta_o_campo_marcado(nome):
    quadro = ler_foto(nome)  # espelhado, como na interface
    esperado = gabarito.espelhar(GABARITO["fotos"][nome], quadro.shape[1])
    detectado = colimacao.detectar_colimacao(quadro)
    acerto = gabarito.iou(detectado, esperado)
    assert acerto >= gabarito.IOU_MIN, f"IoU {acerto:.2f} (detectado {detectado})"


@pytest.mark.parametrize(
    ("a", "b", "esperado"),
    [
        ((0, 0, 10, 10), (0, 0, 10, 10), 1.0),
        ((0, 0, 10, 10), (20, 20, 5, 5), 0.0),
        ((0, 0, 10, 10), (0, 0, 10, 5), 0.5),
        ((0, 0, 10, 10), (5, 0, 10, 10), 50 / 150),
        ((0, 0, 10, 10), None, 0.0),
    ],
)
def test_iou(a, b, esperado):
    assert gabarito.iou(a, b) == pytest.approx(esperado)


def test_espelhar_ida_e_volta():
    assert gabarito.espelhar((10, 5, 30, 20), 100) == (60, 5, 30, 20)
    assert gabarito.espelhar(gabarito.espelhar((10, 5, 30, 20), 100), 100) == (10, 5, 30, 20)


# ----------------------------------------------------------------------
# Ferramentas (sem abrir janelas)
# ----------------------------------------------------------------------
def test_relatorio_mede_e_grava_as_imagens(tmp_path, capsys):
    from tests.ferramentas import relatorio_gabarito

    relatorio_gabarito.main(["--imagens", str(tmp_path)])
    saida = capsys.readouterr().out
    assert "mao.jpeg" in saida
    assert f"/{len(fotos_de_teste())} fotos com IoU" in saida
    assert (tmp_path / "grade.jpg").exists()
    assert len(list(tmp_path.glob("*.jpg"))) == len(fotos_de_teste()) + 1


def test_marcacao_reduz_foto_grande_e_nao_amplia_pequena():
    from tests.ferramentas import marcar_gabarito

    assert marcar_gabarito.escala_para_tela(1800, 900) == 0.5
    assert marcar_gabarito.escala_para_tela(600, 900) == 1.0
