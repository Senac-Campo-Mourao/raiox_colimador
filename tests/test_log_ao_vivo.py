"""Testes do handler que guarda o log em memória para a tela de log ao vivo."""

import logging
import threading

import pytest

from raiox import log_ao_vivo


@pytest.fixture
def memoria():
    """Liga uma ``MemoriaLog`` pequena a um logger próprio do teste."""
    handler = log_ao_vivo.MemoriaLog(max_linhas=3)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    registro = logging.getLogger("teste.log_ao_vivo")
    registro.setLevel(logging.INFO)
    registro.propagate = False
    registro.addHandler(handler)
    yield handler, registro
    registro.removeHandler(handler)


def test_devolve_so_as_linhas_novas(memoria):
    handler, registro = memoria
    registro.info("primeira")
    linhas, total = handler.linhas_desde(0)
    assert linhas == [(logging.INFO, "INFO primeira")]

    registro.warning("segunda")
    linhas, total = handler.linhas_desde(total)
    assert linhas == [(logging.WARNING, "WARNING segunda")]
    assert handler.linhas_desde(total) == ([], total)


def test_guarda_so_as_ultimas_linhas(memoria):
    handler, registro = memoria
    for numero in range(5):
        registro.info("linha %d", numero)
    linhas, total = handler.linhas_desde(0)
    assert [texto for _, texto in linhas] == ["INFO linha 2", "INFO linha 3", "INFO linha 4"]
    assert total == 5


def test_recebe_linhas_de_outras_threads(memoria):
    handler, registro = memoria
    thread = threading.Thread(target=lambda: registro.error("da thread"))
    thread.start()
    thread.join()
    assert handler.linhas_desde(0)[0] == [(logging.ERROR, "ERROR da thread")]


def test_instancia_unica_usa_o_limite_do_config():
    from raiox import config

    assert log_ao_vivo.MEMORIA._linhas.maxlen == config.LINHAS_LOG_TELA
