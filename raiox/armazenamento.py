"""Pastas e nomes dos arquivos de cada exame, texto do laudo e abertura de pastas."""

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from raiox import config, paciente


@dataclass(frozen=True)
class ArquivosExame:
    """Caminhos dos arquivos gravados em uma captura.

    :param pasta: Pasta do exame (``<PASTA_BASE>/<nome>/<AAAA-MM-DD>``).
    :param corte: Foto recortada do campo de luz (``..._CORTE.png``).
    :param rx: Radiografia simulada (``..._RX.png``).
    :param laudo: Análise da etapa 1, usada como gabarito (``..._LAUDO.txt``).
    """

    pasta: Path
    corte: Path
    rx: Path
    laudo: Path


def caminhos_do_exame(nome_paciente, incidencia, com_fratura, momento):
    """Monta os caminhos dos arquivos de uma captura, sem criar nada no disco.

    :param nome_paciente: Nome digitado; é limpo com ``paciente.limpar_nome``.
    :param incidencia: Número da incidência (``"1"``, ``"2"`` ou ``"3"``).
    :param com_fratura: Se a radiografia terá fratura (acrescenta ``_FRATURA`` ao nome).
    :param momento: ``datetime`` da captura (define a pasta do dia e o horário no nome).
    :return: Um :class:`ArquivosExame`.
    """
    nome = paciente.limpar_nome(nome_paciente)
    pasta = config.PASTA_BASE / nome / momento.strftime("%Y-%m-%d")
    sufixo = "_FRATURA" if com_fratura else ""
    base_nome = f"RX_{nome}_INC{incidencia}{sufixo}_{momento:%H%M%S}"
    return ArquivosExame(
        pasta=pasta,
        corte=pasta / f"{base_nome}_CORTE.png",
        rx=pasta / f"{base_nome}_RX.png",
        laudo=pasta / f"{base_nome}_LAUDO.txt",
    )


def montar_laudo(com_fratura, analise, gerado_em):
    """Retorna o texto do laudo: cabeçalho (fratura e data) seguido da análise da etapa 1."""
    cabecalho = (
        f"FRATURA: {'SIM' if com_fratura else 'NAO'}\n"
        f"Gerado em: {gerado_em:%d/%m/%Y %H:%M:%S}\n"
        + "-" * 50 + "\n"
    )
    return cabecalho + (analise or "")


def abrir_pasta(caminho):
    """Abre a pasta no explorador de arquivos do sistema."""
    caminho = str(caminho)
    if sys.platform.startswith("win"):
        os.startfile(caminho)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", caminho])
    else:
        subprocess.Popen(["xdg-open", caminho])
