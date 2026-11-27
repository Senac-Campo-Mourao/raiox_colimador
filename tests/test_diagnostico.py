"""Testes do diagnóstico ``--testar``."""

from types import SimpleNamespace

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
