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
    monkeypatch.setattr(config, "CAMINHO_CHAVE", tmp_path / "dados" / "gemini_key.txt")
    respostas_chave = []  # o que o "usuário" digita na janela da chave (None = cancelar)
    pedidos_chave = []
    monkeypatch.setattr(
        app.simpledialog,
        "askstring",
        lambda *_a, **_k: (
            pedidos_chave.append(_k) or (respostas_chave.pop(0) if respostas_chave else None)
        ),
    )

    camera = CameraFalsa(cv2.imread(str(PASTA_FOTOS / "mao.jpeg")))
    monkeypatch.setattr(app.SistemaRaioX, "abrir_camera", lambda self: camera)

    sistema = app.SistemaRaioX(root)
    yield SimpleNamespace(
        sistema=sistema,
        root=root,
        dialogos=dialogos,
        camera=camera,
        respostas_chave=respostas_chave,
        pedidos_chave=pedidos_chave,
    )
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


# ----------------------------------------------------------------------
# Chave do Gemini
# ----------------------------------------------------------------------
def test_primeira_abertura_sem_chave_pede_e_grava_a_chave(janela):
    janela.respostas_chave.append("  chave-digitada  ")
    janela.sistema.verificar_chave_inicial()
    assert len(janela.pedidos_chave) == 1
    assert janela.pedidos_chave[0]["show"] == "*"  # a chave não aparece na tela
    assert config.CAMINHO_CHAVE.read_text(encoding="utf-8") == "chave-digitada\n"
    assert cliente.obter_chave_gemini() == "chave-digitada"


def test_cancelar_a_janela_da_chave_nao_grava_nada(janela):
    janela.sistema.verificar_chave_inicial()
    assert len(janela.pedidos_chave) == 1
    assert not config.CAMINHO_CHAVE.exists()


def test_com_chave_configurada_nao_pede_de_novo(janela):
    config.CAMINHO_CHAVE.parent.mkdir(parents=True)
    config.CAMINHO_CHAVE.write_text("chave-existente\n", encoding="utf-8")
    janela.sistema.verificar_chave_inicial()
    assert janela.pedidos_chave == []


def test_chave_com_espacos_e_recusada_com_aviso(janela):
    janela.respostas_chave.append("minha chave")
    assert janela.sistema.pedir_chave() is False
    assert not config.CAMINHO_CHAVE.exists()
    assert janela.dialogos[-1][0] == "showwarning"


# ----------------------------------------------------------------------
# Logotipo e escolha da câmera
# ----------------------------------------------------------------------
def test_logo_aparece_no_cabecalho(janela):
    assert janela.sistema._logo is not None
    assert janela.sistema._logo.height() == config.ALTURA_LOGO


def test_sem_logo_a_janela_abre_mesmo_assim(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CAMINHO_LOGO", tmp_path / "nao_existe.png")
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display para o Tkinter")
    root.withdraw()
    monkeypatch.setattr(app.SistemaRaioX, "abrir_camera", lambda self: None)
    sistema = app.SistemaRaioX(root)
    try:
        assert sistema._logo is None
        assert sistema._icone is None
    finally:
        sistema.fechar()


def test_imagem_se_ajusta_ao_espaco_livre(janela):
    janela.sistema.area_video.winfo_width = lambda: 520
    janela.sistema.area_video.winfo_height = lambda: 420
    radiografia = np.zeros((1248, 864, 3), dtype=np.uint8)
    ajustada = janela.sistema.ajustar_a_area(radiografia)
    assert ajustada.shape[0] == 420 - app.MARGEM_AREA


def test_botao_da_camera_mostra_o_indice_em_uso(janela):
    assert janela.sistema.btn_camera.cget("text") == " Câmera 0"


def test_escolher_camera_troca_guarda_e_reabre(monkeypatch, janela):
    from raiox import preferencias
    from raiox.interface import selecao_camera

    quadro = np.full((48, 64, 3), 120, dtype=np.uint8)
    monkeypatch.setattr(app.camera, "listar_cameras", lambda: [(0, quadro), (1, quadro)])
    perguntas = []
    monkeypatch.setattr(
        selecao_camera,
        "perguntar_camera",
        lambda _pai, cameras, atual: perguntas.append(([i for i, _ in cameras], atual)) or 1,
    )
    janela.sistema.escolher_camera()

    assert perguntas == [([0, 1], 0)]
    assert janela.camera.liberada  # a câmera anterior foi liberada para a busca
    assert janela.sistema.indice_camera == 1
    assert preferencias.ler_preferencias() == {"camera_indice": 1}
    assert janela.sistema.btn_camera.cget("text") == " Câmera 1"
    assert janela.sistema.cap is not None and janela.sistema.after_id is not None


def test_cancelar_a_escolha_mantem_a_camera(monkeypatch, janela):
    from raiox import preferencias
    from raiox.interface import selecao_camera

    quadro = np.full((48, 64, 3), 120, dtype=np.uint8)
    monkeypatch.setattr(app.camera, "listar_cameras", lambda: [(0, quadro), (1, quadro)])
    monkeypatch.setattr(selecao_camera, "perguntar_camera", lambda *_: None)
    janela.sistema.escolher_camera()

    assert janela.sistema.indice_camera == 0
    assert preferencias.ler_preferencias() == {}
    assert janela.sistema.cap is not None  # o vídeo volta


def test_escolher_camera_sem_nenhuma_avisa(monkeypatch, janela):
    monkeypatch.setattr(app.camera, "listar_cameras", lambda: [])
    janela.sistema.escolher_camera()
    assert janela.dialogos[-1][:2] == ("showwarning", "Câmera")
    assert janela.sistema.cap is not None


def test_janela_de_escolha_marca_a_atual_e_devolve_a_escolhida(janela):
    from raiox.interface import selecao_camera

    quadro = np.full((48, 64, 3), 120, dtype=np.uint8)
    dialogo = selecao_camera.JanelaCamera(janela.root, [(0, quadro), (2, quadro)], 2)
    assert dialogo.var_indice.get() == 2
    dialogo.var_indice.set(0)
    dialogo.confirmar()
    assert dialogo.resultado == 0


def test_janela_de_escolha_cancelada_devolve_none(janela):
    from raiox.interface import selecao_camera

    quadro = np.full((48, 64, 3), 120, dtype=np.uint8)
    dialogo = selecao_camera.JanelaCamera(janela.root, [(1, quadro)], 0)
    assert dialogo.var_indice.get() == 1  # a câmera em uso sumiu: marca a primeira
    dialogo.cancelar()
    assert dialogo.resultado is None


def test_rodape_com_os_creditos_e_os_icones(janela):
    assert "Turma 202600145" in app.TEXTO_RODAPE
    assert len(janela.sistema._icones_rodape) == 2  # coração e café
    assert all(i.width() == app.TAMANHO_ICONE for i in janela.sistema._icones_rodape)
    assert str(janela.sistema.btn_creditos.cget("relief")) == "flat"
    assert janela.sistema.btn_creditos.cget("highlightthickness") == 0


def test_botao_creditos_exibe_composicao_dos_squads(janela):
    janela.sistema.btn_creditos.invoke()
    texto = janela.sistema.texto_creditos
    dialogo = texto.winfo_toplevel()
    conteudo = texto.get("1.0", "end-1c")

    try:
        assert texto.cget("font") == "Arial 9"
        assert "Pedro Manoel Rosa Domingues Santos" in conteudo
        assert "Instrutor e coordenador do curso de Técnico em Informática" in conteudo
        assert "Tayara Fernanda Sanches Gouveia Dias (Planejamento e Integração)" in conteudo
        assert "Alexandre Kamradt Smanioto (Qualidade e Comunicação)" in conteudo
        assert "Gustavo dos Santos Arsego" in conteudo
        assert "Fernando Myskiw de Paula" in conteudo
        assert "Marcio Yuzo Furuta" in conteudo
        assert "July Sthefanie de Oliveira Matos Furuta" in conteudo
        assert "Felipe Dziubate" in conteudo
        assert "Fábio Henrique de Oliveira Lima" in conteudo
        assert "João Victor Silva" in conteudo
        assert "Edenilson de Almeida" in conteudo
        assert "Roseli Ferreira Pancheski" in conteudo
        assert "Raissa Fernanda Melo Kuyava" in conteudo
        assert "Arlisson de Souza Alves" in conteudo
        assert "Squad de Hardware (5)" not in conteudo
        assert "Squad de Software (5)" not in conteudo
        assert "Squad de Qualidade - QA (3)" not in conteudo
        assert "Total: 13 alunos" in conteudo
        assert "Versão: vs.1.0.1" in conteudo
    finally:
        dialogo.destroy()


def test_avisa_quando_a_camera_para_de_enviar_imagem(janela, monkeypatch):
    monkeypatch.setattr(config, "CAMERA_FALHAS_AVISO", 3)
    janela.camera.read = lambda: (False, None)
    for _ in range(3):
        janela.sistema._ler_e_mostrar()
    assert "não está enviando imagem" in janela.sistema.status_processo.get()

    quadro = cv2.imread(str(PASTA_FOTOS / "mao.jpeg"))
    janela.camera.read = lambda: (True, quadro.copy())
    janela.sistema._ler_e_mostrar()
    assert janela.sistema.status_processo.get() == ""  # a imagem voltou
    assert janela.sistema.falhas_leitura == 0
