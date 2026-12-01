"""Testes do diagnóstico ``--testar``."""

from types import SimpleNamespace

import pytest

import raiox_colimador
from raiox import __main__ as entrada
from raiox import config
from raiox.gemini import cliente, diagnostico
from tests.conftest import ClienteFalso, resposta_texto


def test_sem_chave_avisa_e_nao_chama_a_api(monkeypatch, capsys):
    monkeypatch.setattr(cliente, "obter_chave_gemini", lambda: "")
    monkeypatch.setattr(cliente, "criar_cliente", lambda: (_ for _ in ()).throw(AssertionError))
    diagnostico.testar_conexao()
    saida = capsys.readouterr().out
    assert "Chave encontrada: NÃO" in saida


def test_com_chave_testa_todos_os_modelos_sem_exibir_a_chave(monkeypatch, capsys):
    falso = ClienteFalso([resposta_texto("ok")])
    falso.models.get = lambda model: SimpleNamespace(name=model)
    monkeypatch.setattr(cliente, "obter_chave_gemini", lambda: "chave-secreta-123")
    monkeypatch.setattr(cliente, "criar_cliente", lambda: falso)
    diagnostico.testar_conexao()
    saida = capsys.readouterr().out
    assert "chave-secreta-123" not in saida
    assert "sim (17 caracteres)" in saida
    for modelo in config.MODELOS_VISAO + config.MODELOS_IMAGEM:
        assert modelo in saida
    assert "Chamada de teste: ok" in saida


def test_opcao_testar_roda_o_diagnostico_e_encerra(monkeypatch):
    chamado = []
    monkeypatch.setattr("sys.argv", ["raiox_colimador.py", "--testar"])
    monkeypatch.setattr(diagnostico, "testar_conexao", lambda: chamado.append(True))
    with pytest.raises(SystemExit) as saida:
        entrada.main()
    assert saida.value.code == 0
    assert chamado == [True]


def test_script_raiz_usa_o_mesmo_ponto_de_entrada():
    assert raiox_colimador.main is entrada.main
