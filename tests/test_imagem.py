"""Testes da detecção do colimador e do processamento da foto."""

import json

import cv2
import numpy as np
import pytest

from raiox import colimacao, config, imagem
from tests.conftest import PASTA_DADOS, fotos_de_teste, ler_foto, quadro_sintetico

ESPERADO_COLIMACAO = json.loads(
    (PASTA_DADOS / "esperado" / "colimacao.json").read_text(encoding="utf-8")
)


# ----------------------------------------------------------------------
# detectar_colimacao
# ----------------------------------------------------------------------
def test_detecta_retangulo_claro_descontando_a_margem():
    """O desfoque antes do limiar encolhe cada borda em alguns pixels."""
    x, y, w, h = 100, 80, 200, 150
    margem = int(min(w, h) * config.MARGEM_COLIMACAO)
    esperado = np.array([x + margem, y + margem, w - 2 * margem, h - 2 * margem])
    detectado = np.array(colimacao.detectar_colimacao(quadro_sintetico((x, y, w, h))))
    assert np.abs(detectado - esperado).max() <= 4


def test_sem_luz_acesa_nao_detecta_nada():
    assert colimacao.detectar_colimacao(quadro_sintetico(None, fundo=60)) is None


def test_campo_pequeno_demais_nao_e_aceito():
    assert colimacao.detectar_colimacao(quadro_sintetico((10, 10, 40, 40))) is None


def test_campo_grande_demais_nao_e_aceito():
    assert colimacao.detectar_colimacao(quadro_sintetico((0, 0, 640, 470))) is None


def _desenhar_l(quadro, luz=230):
    """Desenha uma mancha clara em forma de L (como uma pessoa ou parede iluminada)."""
    quadro[40:440, 380:440] = luz
    quadro[380:440, 380:620] = luz
    return quadro


def test_mancha_que_nao_e_retangulo_e_ignorada():
    quadro = _desenhar_l(quadro_sintetico(None))
    assert colimacao.detectar_colimacao(quadro) is None


def test_faixa_alongada_e_ignorada():
    """Uma faixa clara (borda de janela, rodapé iluminado) não é campo de luz."""
    assert colimacao.detectar_colimacao(quadro_sintetico((20, 200, 600, 60))) is None


def test_acha_o_campo_mesmo_com_mancha_maior_de_outra_forma():
    """A sala iluminada é maior, mas o campo retangular menor é o escolhido."""
    quadro = _desenhar_l(quadro_sintetico((60, 80, 200, 150)))
    x, y, w, h = colimacao.detectar_colimacao(quadro)
    assert abs(x - 60) < 10 and abs(y - 80) < 10
    assert abs(w - 200) < 15 and abs(h - 150) < 15


def test_campo_girado_e_aceito():
    quadro = quadro_sintetico(None)
    caixa = cv2.boxPoints(((320, 240), (220, 150), 20)).astype(np.int32)
    cv2.fillPoly(quadro, [caixa], (230, 230, 230))
    assert colimacao.detectar_colimacao(quadro) is not None


def test_campo_partido_pelo_paciente_e_juntado():
    """O rosto, mais escuro, divide o campo em duas faixas claras: o retângulo é o todo."""
    quadro = quadro_sintetico((100, 80, 240, 200))
    quadro[80:280, 180:260] = 40  # rosto no meio do campo
    x, y, w, h = colimacao.detectar_colimacao(quadro)
    assert abs(x - 100) < 10 and abs(y - 80) < 10
    assert abs(w - 240) < 15 and abs(h - 200) < 15


def test_manchas_distantes_nao_sao_juntadas():
    """Duas lâmpadas longe uma da outra não viram um campo só."""
    quadro = quadro_sintetico(None)
    quadro[40:120, 20:100] = 230
    quadro[360:440, 540:620] = 230
    retangulo = colimacao.detectar_colimacao(quadro)
    assert retangulo is None or retangulo[2] < 120


@pytest.mark.parametrize("nome", fotos_de_teste())
def test_deteccao_nas_fotos_reais_igual_a_referencia(nome):
    esperado = ESPERADO_COLIMACAO[nome]
    retangulo = colimacao.detectar_colimacao(ler_foto(nome))
    assert (list(retangulo) if retangulo else None) == esperado["retangulo"]


# ----------------------------------------------------------------------
# verificar_imagem
# ----------------------------------------------------------------------
def test_sem_retangulo_e_erro_fatal():
    erro, avisos = imagem.verificar_imagem(quadro_sintetico(), None)
    assert erro == "O campo de luz do colimador não foi detectado."
    assert avisos == []


def _quadro_texturizado(media):
    """Retorna um quadro nítido (xadrez) com o brilho médio aproximado."""
    xadrez = (np.indices((200, 200)).sum(axis=0) % 2) * 40 - 20
    cinza = np.clip(media + xadrez, 0, 255).astype(np.uint8)
    return cv2.cvtColor(cinza, cv2.COLOR_GRAY2BGR)


def test_imagem_boa_nao_gera_avisos():
    assert imagem.verificar_imagem(_quadro_texturizado(128), (0, 0, 200, 200)) == (None, [])


def test_imagem_escura_gera_aviso():
    _, avisos = imagem.verificar_imagem(_quadro_texturizado(25), (0, 0, 200, 200))
    assert avisos == ["Imagem muito escura (brilho 25)."]


def test_imagem_muito_clara_gera_aviso():
    _, avisos = imagem.verificar_imagem(_quadro_texturizado(228), (0, 0, 200, 200))
    assert avisos == ["Imagem muito clara/estourada (brilho 228)."]


def test_campo_estourado_gera_aviso():
    """Metade do recorte branco (sem detalhe), mesmo com brilho médio aceitável."""
    quadro = _quadro_texturizado(128)
    quadro[:100] = 255
    _, avisos = imagem.verificar_imagem(quadro, (0, 0, 200, 200))
    assert avisos == [
        "Campo de luz estourado: 50% do recorte está branco, sem detalhe. "
        "Diminua a luz da sala ou a intensidade da luz do colimador."
    ]


def test_poucos_pixels_brancos_nao_geram_aviso():
    quadro = _quadro_texturizado(128)
    quadro[:30] = 255  # 15%, abaixo de config.ESTOURADO_MAX
    assert imagem.verificar_imagem(quadro, (0, 0, 200, 200)) == (None, [])


def test_imagem_lisa_gera_aviso_de_desfoque():
    lisa = np.full((200, 200, 3), 128, dtype=np.uint8)
    _, avisos = imagem.verificar_imagem(lisa, (0, 0, 200, 200))
    assert avisos == ["Imagem possivelmente desfocada (nitidez 0)."]


@pytest.mark.parametrize("nome", fotos_de_teste())
def test_verificacao_nas_fotos_reais_igual_a_referencia(nome):
    esperado = ESPERADO_COLIMACAO[nome]
    quadro = ler_foto(nome)
    erro, avisos = imagem.verificar_imagem(quadro, colimacao.detectar_colimacao(quadro))
    assert erro == esperado["erro"]
    assert avisos == esperado["avisos"]


# ----------------------------------------------------------------------
# ajustar_foto, recortar e ajustar_ao_painel
# ----------------------------------------------------------------------
def test_ajustar_foto_mantem_formato_e_clareia_imagem_escura():
    quadro = ler_foto("lombar.jpeg")
    ajustada = imagem.ajustar_foto(quadro)
    assert ajustada.shape == quadro.shape
    assert ajustada.dtype == np.uint8
    assert ajustada.mean() > quadro.mean()


def test_recorte_final_igual_a_referencia():
    """Ajuste + recorte + desfazer espelho, como em salvar_exame."""
    quadro = ler_foto("mao.jpeg")
    retangulo = colimacao.detectar_colimacao(quadro)
    corte = cv2.flip(colimacao.recortar(imagem.ajustar_foto(quadro), retangulo), 1)
    referencia = cv2.imread(str(PASTA_DADOS / "esperado" / "recorte_mao.png"))
    assert corte.shape == referencia.shape
    assert np.abs(corte.astype(int) - referencia.astype(int)).max() <= 1


def test_recortar_devolve_copia_com_o_tamanho_do_retangulo():
    quadro = quadro_sintetico()
    corte = colimacao.recortar(quadro, (10, 20, 30, 40))
    assert corte.shape == (40, 30, 3)
    corte[:] = 0
    assert quadro[20:60, 10:40].mean() > 0


def test_ajustar_ao_painel_reduz_imagem_grande_mantendo_proporcao():
    grande = np.zeros((1440, 1240, 3), dtype=np.uint8)
    reduzida = imagem.ajustar_ao_painel(grande)
    assert reduzida.shape[0] <= config.ALTURA_MAX_PAINEL
    assert reduzida.shape[1] <= config.LARGURA_MAX_PAINEL
    assert reduzida.shape[:2] == (720, 620)


def test_ajustar_ao_painel_nao_amplia_imagem_pequena():
    pequena = np.zeros((100, 50, 3), dtype=np.uint8)
    assert imagem.ajustar_ao_painel(pequena).shape == pequena.shape


# ----------------------------------------------------------------------
# suavizar_retangulo
# ----------------------------------------------------------------------
def test_suavizar_sem_anterior_devolve_o_novo():
    assert colimacao.suavizar_retangulo(None, (1, 2, 3, 4)) == (1, 2, 3, 4)


def test_suavizar_igual_a_formula_original_para_todos_os_pixels():
    """A fórmula original era ``int(0.7 * a + 0.3 * b)``; o arredondamento deve ser idêntico."""
    valores = range(0, 1300, 7)
    for a in valores:
        anterior = (a, a, a, a)
        for b in valores:
            esperado = int(0.7 * a + 0.3 * b)
            assert colimacao.suavizar_retangulo(anterior, (b, b, b, b)) == (esperado,) * 4


# ----------------------------------------------------------------------
# preparar_recorte
# ----------------------------------------------------------------------
def test_preparar_recorte_igual_a_referencia():
    quadro = ler_foto("mao.jpeg")
    corte = imagem.preparar_recorte(quadro, colimacao.detectar_colimacao(quadro))
    referencia = cv2.imread(str(PASTA_DADOS / "esperado" / "recorte_mao.png"))
    assert corte.shape == referencia.shape
    assert np.abs(corte.astype(int) - referencia.astype(int)).max() <= 1


def test_preparar_recorte_sem_desfazer_espelho(monkeypatch):
    quadro = ler_foto("mao.jpeg")
    retangulo = colimacao.detectar_colimacao(quadro)
    com_espelho_desfeito = imagem.preparar_recorte(quadro, retangulo)
    monkeypatch.setattr(config, "CORTE_SEM_ESPELHO", False)
    assert np.array_equal(
        imagem.preparar_recorte(quadro, retangulo), cv2.flip(com_espelho_desfeito, 1)
    )


# ----------------------------------------------------------------------
# Logotipo e miniatura da câmera
# ----------------------------------------------------------------------
def test_logo_existe_e_corta_a_margem_branca():
    from PIL import Image

    original = Image.open(config.CAMINHO_LOGO)
    logo = imagem.preparar_logo(config.CAMINHO_LOGO, 44)
    assert logo.height == 44
    # o logotipo é quadrado com margem branca; sem a margem, fica mais largo que alto
    assert original.width == original.height
    assert logo.height < logo.width


def test_logo_corta_exatamente_o_desenho(tmp_path):
    from PIL import Image

    caminho = tmp_path / "logo.png"
    desenho = Image.new("RGB", (100, 100), "white")
    desenho.paste((0, 0, 255), (20, 40, 80, 60))  # retângulo azul 60x20
    desenho.save(caminho)
    logo = imagem.preparar_logo(caminho, 40)
    assert logo.size == (120, 40)


def test_logo_inexistente_lanca_oserror(tmp_path):
    with pytest.raises(OSError):
        imagem.preparar_logo(tmp_path / "nao_existe.png", 100)


def test_miniatura_camera_cabe_no_tamanho_e_espelha():
    quadro = np.zeros((480, 640, 3), dtype=np.uint8)
    quadro[:, :320] = (255, 0, 0)  # metade esquerda azul (BGR)
    miniatura = imagem.miniatura_camera(quadro, (200, 150))
    assert miniatura.size == (200, 150)
    assert miniatura.getpixel((190, 75)) == (0, 0, 255)  # azul foi para a direita (RGB)


def test_ajustar_ao_painel_com_limites_dados():
    radiografia = np.zeros((1248, 864, 3), dtype=np.uint8)
    ajustada = imagem.ajustar_ao_painel(radiografia, 1000, 500)
    assert ajustada.shape[0] == 500
    assert ajustada.shape[1] == int(864 * 500 / 1248)


def test_ajustar_ao_painel_nao_amplia():
    pequena = np.zeros((100, 80, 3), dtype=np.uint8)
    assert imagem.ajustar_ao_painel(pequena, 1000, 1000).shape == (100, 80, 3)


def test_preparar_fotos_devolve_a_inteira_e_o_recorte_sem_espelho():
    quadro = ler_foto("mao.jpeg")  # espelhado, como na interface
    retangulo = colimacao.detectar_colimacao(quadro)
    inteira, corte = imagem.preparar_fotos(quadro, retangulo)

    assert inteira.shape == quadro.shape
    assert np.array_equal(inteira, cv2.flip(imagem.ajustar_foto(quadro), 1))
    assert np.array_equal(corte, imagem.preparar_recorte(quadro, retangulo))
    # O recorte é o pedaço da foto inteira onde está o campo (com x espelhado)
    x, y, w, h = retangulo
    x = quadro.shape[1] - x - w
    assert np.array_equal(inteira[y : y + h, x : x + w], corte)


def test_codificar_jpeg_volta_a_mesma_imagem():
    original = ler_foto("mao.jpeg")
    dados = imagem.codificar_jpeg(original)
    assert dados[:2] == b"\xff\xd8"  # assinatura do JPEG
    decodificada = cv2.imdecode(np.frombuffer(dados, np.uint8), cv2.IMREAD_COLOR)
    assert decodificada.shape == original.shape
    assert np.abs(decodificada.astype(int) - original.astype(int)).mean() < 3
