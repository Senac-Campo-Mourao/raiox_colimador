"""Preferências do usuário guardadas entre uma abertura e outra (ex.: câmera escolhida)."""

import json
import logging

from raiox import config

logger = logging.getLogger(__name__)


def ler_preferencias():
    """
    Lê as preferências de ``config.CAMINHO_PREFERENCIAS``.

    :return: Dicionário com as preferências; vazio se o arquivo não existe ou é inválido.
    """
    try:
        dados = json.loads(config.CAMINHO_PREFERENCIAS.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        logger.warning(
            "Preferências ilegíveis em %s; usando o padrão", config.CAMINHO_PREFERENCIAS
        )
        return {}
    return dados if isinstance(dados, dict) else {}


def salvar_preferencia(nome, valor):
    """
    Grava uma preferência, mantendo as demais.

    :param nome: Nome da preferência (ex.: ``"camera_indice"``).
    :param valor: Valor que possa ser gravado em JSON.
    :raises OSError: Se o arquivo não puder ser gravado.
    """
    dados = ler_preferencias()
    dados[nome] = valor
    config.CAMINHO_PREFERENCIAS.parent.mkdir(parents=True, exist_ok=True)
    config.CAMINHO_PREFERENCIAS.write_text(
        json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8"
    )
