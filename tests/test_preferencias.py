"""Testes das preferências guardadas entre aberturas (``raiox.preferencias``)."""

import json

from raiox import config, preferencias


def test_sem_arquivo_devolve_vazio():
    assert preferencias.ler_preferencias() == {}


def test_salvar_cria_a_pasta_e_mantem_as_outras_preferencias():
    preferencias.salvar_preferencia("camera_indice", 1)
    preferencias.salvar_preferencia("outra", "x")
    assert preferencias.ler_preferencias() == {"camera_indice": 1, "outra": "x"}
    assert (
        json.loads(config.CAMINHO_PREFERENCIAS.read_text(encoding="utf-8"))["camera_indice"] == 1
    )


def test_arquivo_invalido_devolve_vazio():
    config.CAMINHO_PREFERENCIAS.parent.mkdir(parents=True)
    config.CAMINHO_PREFERENCIAS.write_text("{não é json", encoding="utf-8")
    assert preferencias.ler_preferencias() == {}


def test_json_que_nao_e_dicionario_devolve_vazio():
    config.CAMINHO_PREFERENCIAS.parent.mkdir(parents=True)
    config.CAMINHO_PREFERENCIAS.write_text("[1, 2]", encoding="utf-8")
    assert preferencias.ler_preferencias() == {}
