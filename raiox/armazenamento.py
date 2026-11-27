"""Gravação e abertura das pastas de exames."""

import os
import subprocess
import sys


def abrir_pasta(caminho):
    """Abre a pasta no explorador de arquivos do sistema."""
    caminho = str(caminho)
    if sys.platform.startswith("win"):
        os.startfile(caminho)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", caminho])
    else:
        subprocess.Popen(["xdg-open", caminho])
