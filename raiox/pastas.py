"""Pastas do usuário onde o programa instalado guarda os exames, a chave e o log."""

import ctypes
import os
import sys
from pathlib import Path

CSIDL_PERSONAL = 5  # pasta "Documentos" do usuário no Windows


def programa_instalado():
    """Retorna True quando o programa roda empacotado (executável do PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def pasta_documentos():
    """
    Retorna a pasta Documentos do usuário.

    No Windows, pergunta ao sistema, porque a pasta pode ter sido movida (por exemplo, para o
    OneDrive) ou ter outro nome conforme o idioma. Nos outros sistemas, usa ``~/Documents``.
    """
    if sys.platform.startswith("win"):
        buffer = ctypes.create_unicode_buffer(260)
        resultado = ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_PERSONAL, None, 0, buffer)
        if resultado == 0 and buffer.value:
            return Path(buffer.value)
    return Path.home() / "Documents"


def pasta_configuracao(nome_programa):
    """
    Retorna a pasta de configuração do programa para o usuário atual.

    No Windows é ``%APPDATA%\\<nome_programa>``; nos outros sistemas,
    ``~/.config/<nome_programa>``.

    :param nome_programa: Nome da subpasta do programa.
    """
    appdata = os.environ.get("APPDATA")
    if sys.platform.startswith("win") and appdata:
        return Path(appdata) / nome_programa
    return Path.home() / ".config" / nome_programa
