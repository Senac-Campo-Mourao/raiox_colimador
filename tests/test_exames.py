"""Testes da busca de exames."""

from raiox import exames


def test_termo_vazio_devolve_todos():
    assert exames.filtrar_exames(exames.LISTA_EXAMES, "  ") == exames.LISTA_EXAMES


def test_busca_ignora_acentos_e_maiusculas():
    assert exames.filtrar_exames(exames.LISTA_EXAMES, "crânio") == ["CRANIO"]


def test_todas_as_palavras_precisam_aparecer_em_qualquer_ordem():
    assert exames.filtrar_exames(exames.LISTA_EXAMES, "dir mão") == ["MAO DIR", "DEDOS DA MAO DIR"]


def test_busca_por_parte_da_palavra():
    assert exames.filtrar_exames(["TORAX PA", "TORAX PERFIL", "BACIA"], "tor") == [
        "TORAX PA",
        "TORAX PERFIL",
    ]


def test_sem_resultado_devolve_lista_vazia():
    assert exames.filtrar_exames(exames.LISTA_EXAMES, "xyz") == []


def test_lista_de_exames_nao_tem_repetidos():
    assert len(exames.LISTA_EXAMES) == len(set(exames.LISTA_EXAMES))
