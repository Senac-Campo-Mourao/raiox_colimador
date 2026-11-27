"""Testes de ponta a ponta da janela principal, com câmera e Gemini falsos."""

import time
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from raiox import config
from raiox.gemini import cliente, pipeline
from raiox.interface import app
from tests.conftest import PASTA_DADOS, PASTA_FOTOS, png_falso


class CameraFalsa:
    """Imita ``cv2.VideoCapture`` devolvendo sempre o mesmo quadro (sem espelho)."""

    def __init__(self, quadro):
        self.quadro = quadro
        self.liberada = False

    def read(self):
        return True, self.quadro.copy()

    def release(self):
        self.liberada = True


@pytest.fixture
def janela(monkeypatch, tmp_path):
    """Cria a janela principal com câmera falsa, exames em pasta temporária e diálogos falsos."""
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display para o Tkinter")
    root.withdraw()

    dialogos = []
    for nome in ("showwarning", "showerror", "showinfo"):
        monkeypatch.setattr(
            app.messagebox,
            nome,
            lambda titulo, texto, _n=nome: dialogos.append((_n, titulo, texto)),
        )
    monkeypatch.setattr(app.messagebox, "askyesno", lambda *_: True)
    monkeypatch.setattr(config, "PASTA_BASE", tmp_path / "exames")

    camera = CameraFalsa(cv2.imread(str(PASTA_FOTOS / "mao.jpeg")))
    monkeypatch.setattr(app.SistemaRaioX, "abrir_camera", lambda self: camera)

    sistema = app.SistemaRaioX(root)
    yield SimpleNamespace(sistema=sistema, root=root, dialogos=dialogos, camera=camera)
    sistema.fechar()


def esperar_geracao(janela, limite=10.0):
    """Processa eventos do Tkinter até a thread de geração terminar."""
    fim = time.monotonic() + limite
    while janela.sistema.processando and time.monotonic() < fim:
        janela.root.update()
    janela.root.update()
    assert not janela.sistema.processando


def arquivos_gerados(pasta_exames):
    return sorted(p.name for p in pasta_exames.rglob("*") if p.is_file())


def test_janela_detecta_o_campo_de_luz_ao_abrir(janela):
    assert janela.sistema.rect_colimacao is not None
    assert janela.sistema.status_colimacao.get().startswith("Colimação detectada")


def test_busca_de_exames_ignora_acentos_e_maiusculas(janela):
    janela.sistema.var_busca.set("mão dir")
    assert janela.sistema.exames_filtrados == ["MAO DIR", "DEDOS DA MAO DIR"]


def test_captura_sem_gemini_salva_so_o_recorte(janela, monkeypatch):
    monkeypatch.setattr(cliente, "gemini_configurado", lambda: False)
    janela.sistema.entry_nome.insert(0, "João Silva")
    janela.sistema.incidencia_var.set("2")

    janela.sistema.salvar_exame()

    pasta_dia = config.PASTA_BASE / "Joao_Silva" / datetime.now().strftime("%Y-%m-%d")
    (corte,) = pasta_dia.glob("*")
    assert corte.name.startswith("RX_Joao_Silva_INC2_")
    assert corte.name.endswith("_CORTE.png")
    referencia = cv2.imread(str(PASTA_DADOS / "esperado" / "recorte_mao.png"))
    assert np.abs(cv2.imread(str(corte)).astype(int) - referencia.astype(int)).max() <= 1
    assert janela.dialogos[-1][1] == "Recorte salvo"
    assert janela.sistema.congelado


def test_captura_com_gemini_gera_rx_e_laudo(janela, monkeypatch):
    def gerar_falso(caminho_foto, caminho_saida, com_fratura=False, mime_type="image/png"):
        with open(caminho_saida, "wb") as arquivo:
            arquivo.write(png_falso())
        return "ANALISE FALSA"

    monkeypatch.setattr(cliente, "gemini_configurado", lambda: True)
    monkeypatch.setattr(pipeline, "gerar_radiografia_simulada", gerar_falso)
    janela.sistema.var_fratura.set(True)

    janela.sistema.salvar_exame()
    esperar_geracao(janela)

    nomes = arquivos_gerados(config.PASTA_BASE)
    assert len(nomes) == 3
    assert all(n.startswith("RX_paciente_INC1_FRATURA_") for n in nomes)
    assert [n.rsplit("_", 1)[1] for n in nomes] == ["CORTE.png", "LAUDO.txt", "RX.png"]
    (laudo,) = config.PASTA_BASE.rglob("*_LAUDO.txt")
    linhas = laudo.read_text(encoding="utf-8").splitlines()
    assert linhas[0] == "FRATURA: SIM"
    assert linhas[1].startswith("Gerado em: ")
    assert linhas[2:] == ["-" * 50, "ANALISE FALSA"]
    assert janela.sistema.status_processo.get() == "Radiografia gerada."


def test_falha_na_geracao_mostra_erro_e_volta_para_a_camera(janela, monkeypatch):
    def gerar_com_erro(*_args, **_kwargs):
        raise RuntimeError("Limite de uso")

    monkeypatch.setattr(cliente, "gemini_configurado", lambda: True)
    monkeypatch.setattr(pipeline, "gerar_radiografia_simulada", gerar_com_erro)

    janela.sistema.salvar_exame()
    esperar_geracao(janela)

    tipo, titulo, texto = janela.dialogos[-1]
    assert (tipo, titulo) == ("showerror", "Geração da radiografia")
    assert "Limite de uso" in texto
    assert not janela.sistema.congelado


def test_data_de_nascimento_invalida_impede_a_captura(janela):
    janela.sistema.entry_nasc.insert(0, "31/02/1990")
    janela.sistema.salvar_exame()
    assert janela.dialogos[-1][1] == "Data inválida"
    assert not config.PASTA_BASE.exists()


def test_sem_campo_de_luz_impede_a_captura(janela):
    janela.sistema.rect_colimacao = None
    janela.sistema.salvar_exame()
    assert janela.dialogos[-1][1] == "Imagem inadequada"
    assert not config.PASTA_BASE.exists()


def test_fechar_libera_a_camera(janela):
    janela.sistema.fechar()
    assert janela.camera.liberada
    janela.sistema.fechar = lambda: None  # a fixture não fecha de novo


def test_falha_ao_abrir_a_pasta_mostra_erro(janela, monkeypatch):
    def abrir_com_erro(_pasta):
        raise FileNotFoundError("xdg-open não encontrado")

    monkeypatch.setattr(app.armazenamento, "abrir_pasta", abrir_com_erro)
    janela.sistema.abrir_pasta_exame()
    tipo, titulo, texto = janela.dialogos[-1]
    assert (tipo, titulo) == ("showerror", "Pasta")
    assert "xdg-open não encontrado" in texto


def test_falha_na_geracao_vai_para_o_log(janela, monkeypatch, caplog):
    def gerar_com_erro(*_args, **_kwargs):
        raise RuntimeError("Limite de uso")

    monkeypatch.setattr(cliente, "gemini_configurado", lambda: True)
    monkeypatch.setattr(pipeline, "gerar_radiografia_simulada", gerar_com_erro)
    janela.sistema.salvar_exame()
    esperar_geracao(janela)
    assert any(
        r.levelname == "ERROR" and r.getMessage() == "Falha ao gerar a radiografia"
        for r in caplog.records
    )
