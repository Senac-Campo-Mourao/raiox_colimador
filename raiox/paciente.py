"""Dados do paciente: limpeza do nome e validação da data de nascimento.

Esses dados servem só para nomear e organizar os arquivos salvos; nunca entram no
processamento da imagem nem são enviados ao Gemini.
"""

import re
import unicodedata
from datetime import datetime

from raiox import config


def remover_acentos(texto):
    """Retorna o texto sem acentos (só caracteres ASCII)."""
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


def limpar_nome(texto):
    """Gera um nome seguro para usar em pasta/arquivo."""
    texto = remover_acentos(texto)
    texto = re.sub(r"[^\w\- ]", "", texto).strip().replace(" ", "_")
    return texto or "paciente"


def data_nascimento_valida(texto):
    """Campo vazio é aceito; se preenchido, precisa estar em dd/mm/aaaa."""
    if not texto.strip():
        return True
    try:
        data = datetime.strptime(texto.strip(), config.FORMATO_NASCIMENTO)
        return data <= datetime.now()
    except ValueError:
        return False
