"""Testes do pipeline de geração da radiografia (Gemini simulado)."""

import os

import pytest
from PIL import Image

from raiox import config
from raiox.gemini import cliente, pipeline, prompts
from tests.conftest import (
    PASTA_DADOS,
    ClienteFalso,
    png_falso,
    resposta_imagem,
    resposta_texto,
)

PASTA_PROMPTS = PASTA_DADOS / "esperado" / "prompts"
ANALISE_FALSA = "BODY_PART_AND_SIDE: right hand\nMARKER: R"


@pytest.fixture
def foto(tmp_path):
    """Retorna o caminho de um recorte PNG de entrada."""
    caminho = tmp_path / "corte.png"
    caminho.write_bytes(png_falso())
    return caminho


def usar_cliente(monkeypatch, respostas):
    """Substitui o cliente Gemini por um falso e o retorna."""
    falso = ClienteFalso(respostas)
    monkeypatch.setattr(cliente, "criar_cliente", lambda: falso)
    return falso


def gerar(foto, com_fratura=False):
    """Executa o pipeline e retorna (análise, caminho da radiografia)."""
    saida = foto.with_name("rx.png")
    analise = pipeline.gerar_radiografia_simulada(str(foto), str(saida), com_fratura=com_fratura)
    return analise, saida


def comparar_com_referencia(nome, texto):
    """Compara o texto com o arquivo de referência.

    Com ``ATUALIZAR_PROMPTS=1`` no ambiente, grava o arquivo em vez de comparar.
    """
    arquivo = PASTA_PROMPTS / nome
    if os.environ.get("ATUALIZAR_PROMPTS") == "1":
        PASTA_PROMPTS.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(texto, encoding="utf-8")
    assert texto == arquivo.read_text(encoding="utf-8")


# ----------------------------------------------------------------------
# Caminho feliz
# ----------------------------------------------------------------------
def test_gera_radiografia_em_duas_etapas(monkeypatch, foto):
    falso = usar_cliente(
        monkeypatch, [resposta_texto(ANALISE_FALSA), resposta_imagem(png_falso(50, 60))]
    )
    analise, saida = gerar(foto)

    assert analise == ANALISE_FALSA
    assert [c.model for c in falso.chamadas] == [config.MODELOS_VISAO[0], config.MODELOS_IMAGEM[0]]
    for chamada in falso.chamadas:
        assert chamada.contents[1].inline_data.data == foto.read_bytes()
        assert chamada.contents[1].inline_data.mime_type == "image/png"
    assert ANALISE_FALSA in falso.chamadas[1].contents[0]
    with Image.open(saida) as imagem:
        assert imagem.format == "PNG"
        assert imagem.size == (50, 60)


def test_converte_jpeg_devolvido_pelo_modelo_para_png(monkeypatch, foto, tmp_path):
    jpeg = tmp_path / "x.jpg"
    Image.new("RGB", (20, 10)).save(jpeg, "JPEG")
    usar_cliente(monkeypatch, [resposta_texto(ANALISE_FALSA), resposta_imagem(jpeg.read_bytes())])
    _, saida = gerar(foto)
    with Image.open(saida) as imagem:
        assert imagem.format == "PNG"


@pytest.mark.parametrize(("com_fratura", "temperatura_etapa_2"), [(False, 0.35), (True, 0.45)])
def test_configuracao_das_chamadas(monkeypatch, foto, com_fratura, temperatura_etapa_2):
    falso = usar_cliente(
        monkeypatch, [resposta_texto(ANALISE_FALSA), resposta_imagem(png_falso())]
    )
    gerar(foto, com_fratura)
    etapa_1, etapa_2 = (c.config for c in falso.chamadas)
    assert etapa_1.temperature == 0.4
    assert etapa_1.max_output_tokens == 8192
    assert etapa_2.temperature == temperatura_etapa_2
    assert etapa_2.top_p == 0.95
    assert etapa_2.response_modalities == ["TEXT", "IMAGE"]


def test_avisa_cada_etapa_na_ordem(monkeypatch, foto):
    usar_cliente(monkeypatch, [resposta_texto(ANALISE_FALSA), resposta_imagem(png_falso())])
    etapas = []
    saida = foto.with_name("rx.png")
    pipeline.gerar_radiografia_simulada(str(foto), str(saida), ao_progresso=etapas.append)
    assert etapas == [pipeline.ETAPA_ANALISE, pipeline.ETAPA_IMAGEM]


def test_avisa_quando_usa_o_modelo_reserva(monkeypatch, foto):
    usar_cliente(
        monkeypatch,
        [
            RuntimeError("timeout"),
            resposta_texto(ANALISE_FALSA),
            resposta_imagem(png_falso()),
        ],
    )
    etapas = []
    saida = foto.with_name("rx.png")
    pipeline.gerar_radiografia_simulada(str(foto), str(saida), ao_progresso=etapas.append)
    assert etapas == [
        pipeline.ETAPA_ANALISE,
        f"{pipeline.ETAPA_ANALISE} (modelo reserva: {config.MODELOS_VISAO[1]})",
        pipeline.ETAPA_IMAGEM,
    ]


# ----------------------------------------------------------------------
# Prompts: devem chegar ao modelo idênticos, caractere por caractere
# ----------------------------------------------------------------------
@pytest.mark.parametrize(("com_fratura", "modo"), [(False, "normal"), (True, "fratura")])
def test_prompts_identicos_a_referencia(monkeypatch, foto, com_fratura, modo):
    falso = usar_cliente(
        monkeypatch, [resposta_texto(ANALISE_FALSA), resposta_imagem(png_falso())]
    )
    gerar(foto, com_fratura)
    etapa_1, etapa_2 = falso.chamadas
    comparar_com_referencia(f"etapa1_{modo}.txt", etapa_1.contents[0])
    comparar_com_referencia(f"etapa1_sistema_{modo}.txt", etapa_1.config.system_instruction)
    comparar_com_referencia(f"etapa2_{modo}.txt", etapa_2.contents[0])


def test_etapa_1_recebe_a_foto_inteira_e_etapa_2_o_recorte(monkeypatch, foto):
    falso = usar_cliente(
        monkeypatch, [resposta_texto(ANALISE_FALSA), resposta_imagem(png_falso())]
    )
    inteira = b"jpeg da foto inteira"
    saida = foto.with_name("rx.png")
    pipeline.gerar_radiografia_simulada(str(foto), str(saida), foto_inteira=inteira)

    etapa_1, etapa_2 = falso.chamadas
    assert etapa_1.contents[1].inline_data.data == inteira
    assert etapa_1.contents[1].inline_data.mime_type == "image/jpeg"
    assert etapa_2.contents[1].inline_data.data == foto.read_bytes()
    assert etapa_2.contents[1].inline_data.mime_type == "image/png"


@pytest.mark.parametrize("com_fratura", [False, True])
def test_etapa_2_trava_a_geometria_da_foto(com_fratura):
    """O RX deve ser a foto convertida, não uma radiografia típica do livro."""
    prompt = prompts.montar_prompt_etapa_2(ANALISE_FALSA, com_fratura)
    assert "IMAGE-TO-IMAGE conversion, not a new drawing" in prompt
    assert "GEOMETRY LOCK" in prompt
    assert "NEVER switch to the standard textbook projection" in prompt
    assert "Render ONLY the anatomy visible in the photo" in prompt
    assert "the limb" not in prompt  # o prompt vale para qualquer parte do corpo


def test_prompt_da_etapa_1_explica_o_campo_na_foto_inteira():
    prompt = prompts.montar_prompt_etapa_1(False)
    assert prompt.startswith("This is the full photo from the camera mounted on the X-ray")
    assert "relative to the light field edges" in prompt
    assert "full photo" in prompts.SISTEMA_ETAPA_1
    etapa_2 = prompts.montar_prompt_etapa_2(ANALISE_FALSA, False)
    assert "This image is exactly the collimated light field" in etapa_2


@pytest.mark.parametrize("com_fratura", [False, True])
def test_etapa_1_lista_metal_e_outras_partes_do_corpo(com_fratura):
    """P5 e P6: a análise precisa listar o que a etapa 2 deve desenhar."""
    prompt = prompts.montar_prompt_etapa_1(com_fratura)
    assert "\nMETAL_OBJECTS: [" in prompt
    assert "\nOTHER_BODY_PARTS_IN_FIELD: [" in prompt
    assert "metallic object" in prompts.SISTEMA_ETAPA_1
    assert "holding the patient" in prompts.SISTEMA_ETAPA_1


@pytest.mark.parametrize("com_fratura", [False, True])
def test_etapa_2_desenha_metal_e_outras_partes_do_corpo(com_fratura):
    prompt = prompts.montar_prompt_etapa_2(ANALISE_FALSA, com_fratura)
    assert "Render every object listed in METAL_OBJECTS" in prompt
    assert "pure-white (#FFFFFF) radiopaque" in prompt
    assert "Render every body part listed in OTHER_BODY_PARTS_IN_FIELD" in prompt
    assert "outside the limb" not in prompt  # o fundo preto não pode apagar a outra mão


# ----------------------------------------------------------------------
# Falhas, troca de modelo e repetição
# ----------------------------------------------------------------------
def test_troca_de_modelo_quando_o_primeiro_falha(monkeypatch, foto):
    falso = usar_cliente(
        monkeypatch,
        [
            RuntimeError("404 NOT_FOUND"),
            resposta_texto(ANALISE_FALSA),
            resposta_imagem(png_falso()),
        ],
    )
    gerar(foto)
    assert [c.model for c in falso.chamadas] == [
        config.MODELOS_VISAO[0],
        config.MODELOS_VISAO[1],
        config.MODELOS_IMAGEM[0],
    ]


def test_repete_o_mesmo_modelo_uma_vez_quando_sobrecarregado(monkeypatch, foto):
    falso = usar_cliente(
        monkeypatch,
        [
            RuntimeError("503 UNAVAILABLE"),
            resposta_texto(ANALISE_FALSA),
            resposta_imagem(png_falso()),
        ],
    )
    gerar(foto)
    assert [c.model for c in falso.chamadas][:2] == [config.MODELOS_VISAO[0]] * 2


def test_todos_os_modelos_falhando_gera_erro_traduzido(monkeypatch, foto):
    usar_cliente(monkeypatch, [RuntimeError("429 RESOURCE_EXHAUSTED")] * 2)
    with pytest.raises(RuntimeError, match="Limite de uso"):
        gerar(foto)


def test_etapa_1_sem_texto_tenta_o_proximo_modelo(monkeypatch, foto):
    falso = usar_cliente(
        monkeypatch,
        [resposta_texto(""), resposta_texto(ANALISE_FALSA), resposta_imagem(png_falso())],
    )
    analise, _ = gerar(foto)
    assert analise == ANALISE_FALSA
    assert falso.chamadas[1].model == config.MODELOS_VISAO[1]


def test_etapa_2_sem_imagem_gera_erro_com_a_resposta_do_modelo(monkeypatch, foto):
    usar_cliente(
        monkeypatch,
        [resposta_texto(ANALISE_FALSA)] + [resposta_texto("não posso gerar")] * 2,
    )
    with pytest.raises(RuntimeError, match="O modelo não devolveu imagem. Resposta: não posso"):
        gerar(foto)


# ----------------------------------------------------------------------
# Montagem dos prompts, sem passar pelo pipeline
# ----------------------------------------------------------------------
@pytest.mark.parametrize(("com_fratura", "modo"), [(False, "normal"), (True, "fratura")])
def test_montar_prompts_diretamente(com_fratura, modo):
    assert prompts.montar_prompt_etapa_1(com_fratura) == (
        PASTA_PROMPTS / f"etapa1_{modo}.txt"
    ).read_text(encoding="utf-8")
    assert prompts.SISTEMA_ETAPA_1 == (PASTA_PROMPTS / f"etapa1_sistema_{modo}.txt").read_text(
        encoding="utf-8"
    )
    assert prompts.montar_prompt_etapa_2(ANALISE_FALSA, com_fratura) == (
        PASTA_PROMPTS / f"etapa2_{modo}.txt"
    ).read_text(encoding="utf-8")


# ----------------------------------------------------------------------
# Logging
# ----------------------------------------------------------------------
def test_falhas_e_resultado_vao_para_o_log(monkeypatch, foto, caplog):
    caplog.set_level("INFO")
    usar_cliente(
        monkeypatch,
        [
            RuntimeError("404 NOT_FOUND"),
            resposta_texto(ANALISE_FALSA),
            resposta_imagem(png_falso()),
        ],
    )
    gerar(foto)
    mensagens = [(r.name, r.levelname, r.getMessage()) for r in caplog.records]
    assert (
        "raiox.gemini.cliente",
        "WARNING",
        f"Gemini {config.MODELOS_VISAO[0]} falhou: 404 NOT_FOUND",
    ) in mensagens
    assert any(n == "raiox.gemini.pipeline" and ANALISE_FALSA in m for n, _, m in mensagens)
