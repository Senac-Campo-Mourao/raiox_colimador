"""Ponto de entrada do simulador.

Uso::

    python raiox_colimador.py            # abre a interface (exige câmera)
    python raiox_colimador.py --testar   # testa a conexão com o Gemini, sem câmera
    python -m raiox                      # o mesmo que raiox_colimador.py

A chave do Gemini fica no arquivo gemini_key.txt (ou na variável GEMINI_API_KEY).
"""

import logging
import sys
import tkinter as tk

from raiox.gemini import diagnostico
from raiox.interface import app


def main():
    """Executa o diagnóstico (``--testar``) ou abre a janela principal."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if "--testar" in sys.argv:
        diagnostico.testar_conexao()
        sys.exit(0)
    root = tk.Tk()
    sistema = app.SistemaRaioX(root)
    root.protocol("WM_DELETE_WINDOW", sistema.fechar)
    root.mainloop()


if __name__ == "__main__":
    main()
