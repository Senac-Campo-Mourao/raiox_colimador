"""Testes dos nomes de arquivos e do laudo."""

from datetime import datetime

import pytest

from raiox import armazenamento, config

MOMENTO = datetime(2026, 11, 26, 21, 56, 18)


@pytest.fixture(autouse=True)
def pasta_base(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PASTA_BASE", tmp_path / "exames")
    return tmp_path / "exames"


def test_caminhos_sem_fratura(pasta_base):
    arquivos = armazenamento.caminhos_do_exame("João Silva", "1", False, MOMENTO)
    pasta = pasta_base / "Joao_Silva" / "2026-11-26"
    assert arquivos.pasta == pasta
    assert arquivos.corte == pasta / "RX_Joao_Silva_INC1_215618_CORTE.png"
    assert arquivos.rx == pasta / "RX_Joao_Silva_INC1_215618_RX.png"
    assert arquivos.laudo == pasta / "RX_Joao_Silva_INC1_215618_LAUDO.txt"


def test_caminhos_com_fratura_e_nome_vazio(pasta_base):
    arquivos = armazenamento.caminhos_do_exame("", "3", True, MOMENTO)
    assert arquivos.corte == (
        pasta_base / "paciente" / "2026-11-26" / "RX_paciente_INC3_FRATURA_215618_CORTE.png"
    )


def test_caminhos_nao_criam_nada_no_disco(pasta_base):
    armazenamento.caminhos_do_exame("Ana", "1", False, MOMENTO)
    assert not pasta_base.exists()


@pytest.mark.parametrize(("com_fratura", "texto"), [(False, "NAO"), (True, "SIM")])
def test_laudo_tem_cabecalho_e_analise(com_fratura, texto):
    laudo = armazenamento.montar_laudo(com_fratura, "ANALISE", MOMENTO)
    assert laudo == f"FRATURA: {texto}\nGerado em: 26/11/2026 21:56:18\n{'-' * 50}\nANALISE"


def test_laudo_sem_analise_fica_so_com_cabecalho():
    assert armazenamento.montar_laudo(False, None, MOMENTO).endswith("-" * 50 + "\n")


def test_caminho_da_foto_inteira_comeca_pela_data():
    caminho = armazenamento.caminho_foto_inteira("João Silva", MOMENTO)
    assert caminho == config.PASTA_FOTOS_INTEIRAS / "2026-11-26_215618_Joao_Silva.jpg"


def test_limitar_fotos_inteiras_apaga_so_as_mais_antigas():
    pasta = config.PASTA_FOTOS_INTEIRAS
    pasta.mkdir(parents=True)
    nomes = [f"2026-12-0{dia}_100000_paciente.jpg" for dia in range(1, 6)]
    for nome in nomes:
        (pasta / nome).write_bytes(b"x")
    (pasta / "anotacoes.txt").write_text("não é foto", encoding="utf-8")

    assert armazenamento.limitar_fotos_inteiras(3) == 2
    assert sorted(p.name for p in pasta.iterdir()) == [*nomes[2:], "anotacoes.txt"]


def test_limitar_fotos_inteiras_sem_pasta_nao_falha():
    assert armazenamento.limitar_fotos_inteiras(3) == 0
