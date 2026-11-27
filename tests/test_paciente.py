"""Testes das funções de dados do paciente e de texto."""

from datetime import datetime, timedelta

from raiox import paciente


def test_remover_acentos_troca_letras_acentuadas_por_ascii():
    assert paciente.remover_acentos("Coração Íntegro ção") == "Coracao Integro cao"


def test_limpar_nome_troca_espacos_por_sublinhado_e_remove_simbolos():
    assert paciente.limpar_nome("  João da Silva! ") == "Joao_da_Silva"


def test_limpar_nome_mantem_hifen():
    assert paciente.limpar_nome("Ana-Maria") == "Ana-Maria"


def test_limpar_nome_vazio_vira_paciente():
    assert paciente.limpar_nome("") == "paciente"
    assert paciente.limpar_nome("!!!") == "paciente"


def test_data_nascimento_vazia_e_aceita():
    assert paciente.data_nascimento_valida("")
    assert paciente.data_nascimento_valida("   ")


def test_data_nascimento_no_formato_correto_e_aceita():
    assert paciente.data_nascimento_valida("14/05/1990")
    assert paciente.data_nascimento_valida(" 14/05/1990 ")


def test_data_nascimento_em_formato_errado_e_recusada():
    assert not paciente.data_nascimento_valida("1990-05-14")
    assert not paciente.data_nascimento_valida("31/02/1990")
    assert not paciente.data_nascimento_valida("abc")


def test_data_nascimento_futura_e_recusada():
    amanha = datetime.now() + timedelta(days=1)
    assert not paciente.data_nascimento_valida(amanha.strftime("%d/%m/%Y"))
