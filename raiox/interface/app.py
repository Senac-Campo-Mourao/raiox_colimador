"""Janela principal: câmera ao vivo, dados do exame, captura e exibição da radiografia."""

import logging
import queue
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

import cv2
from PIL import Image, ImageTk

from raiox import (
    armazenamento,
    camera,
    colimacao,
    config,
    exames,
    imagem,
    log_ao_vivo,
    paciente,
    preferencias,
)
from raiox.gemini import cliente, pipeline
from raiox.interface import icones, janela_log, selecao_camera

logger = logging.getLogger(__name__)

COR_AZUL = "#004b8e"  # cores do logotipo do Senac
COR_LARANJA = "#f7971e"
MARGEM_AREA = 20  # px livres em volta da imagem na área de vídeo
TEXTO_RODAPE = (
    "Desenvolvimento por Turma 202600145 - Técnico em Informática - Senac Campo Mourão com"
)
TEXTO_CREDITOS = (
    "Projeto Simulador de Raio-X - Senac PR, Unidade de Campo Mourão\n\n"
    "Instrutor e coordenador do curso de Técnico em Informática\n"
    "Pedro Manoel Rosa Domingues Santos\n\n"
    "Gerentes de projeto\n"
    "Tayara Fernanda Sanches Gouveia Dias (Planejamento e Integração)\n"
    "Alexandre Kamradt Smanioto (Qualidade e Comunicação)\n\n"
    "Squad de Hardware\n"
    "Gustavo dos Santos Arsego\n"
    "Fernando Myskiw de Paula\n"
    "Marcio Yuzo Furuta\n"
    "July Sthefanie de Oliveira Matos Furuta\n"
    "Felipe Dziubate\n\n"
    "Squad de Software\n"
    "Fábio Henrique de Oliveira Lima\n"
    "Tayara Fernanda Sanches Gouveia Dias\n"
    "João Victor Silva\n"
    "Edenilson de Almeida\n"
    "Roseli Ferreira Pancheski\n\n"
    "Squad de Qualidade - QA\n"
    "Alexandre Kamradt Smanioto\n"
    "Raissa Fernanda Melo Kuyava\n"
    "Arlisson de Souza Alves\n\n"
    "Total: 13 alunos. Tayara e Alexandre acumulam a gerência com o trabalho nos próprios "
    "squads.\n"
    "Versão: vs.1.0.1"
)
COR_RODAPE = "#181818"
COR_BOTAO_LOG = "#3a3a3a"  # quase da cor do rodapé: o botão de log é discreto de propósito
TAMANHO_ICONE = 14  # px dos ícones desenhados (coração, café, engrenagem)
COR_PAINEL_CARREGANDO = "#1e1e1e"


def formatar_tempo(segundos):
    """Formata segundos decorridos como ``m:ss`` (ex.: 75 -> ``1:15``)."""
    minutos, resto = divmod(int(segundos), 60)
    return f"{minutos}:{resto:02d}"


class SistemaRaioX:
    """Janela principal do simulador.

    Mostra a câmera ao vivo com o campo de luz detectado, coleta os dados do exame,
    captura o recorte e exibe a radiografia gerada em segundo plano.

    :param root: Janela raiz do Tkinter (``tk.Tk``).
    """

    def __init__(self, root):
        self.root = root
        self.root.title("Simulador de Raio-X")
        self.root.geometry("950x820")
        self.root.configure(bg="#1e1e1e")

        self.frame_cru = None  # último quadro da câmera (espelhado, sem filtros)
        self.rect_colimacao = None  # (x, y, w, h) suavizado do campo de luz
        self.ultima_pasta = None  # pasta do último exame salvo
        self.fila_resultado = queue.Queue()  # thread de geração -> interface
        self.congelado = False
        self.processando = False
        self.after_id = None
        self.inicio_geracao = None  # time.monotonic() da captura em processamento
        self.cronometro_id = None  # after() que atualiza o tempo na tela de carregamento
        self.falhas_leitura = 0  # leituras seguidas sem imagem da câmera
        self.incidencia_var = tk.StringVar(value="1")
        self.var_fratura = tk.BooleanVar(value=False)
        self.status_colimacao = tk.StringVar(value="Colimação: aguardando imagem...")
        self.status_processo = tk.StringVar(value="")
        self.var_etapa = tk.StringVar(value="")  # tela de carregamento
        self.var_tempo = tk.StringVar(value="")
        self.var_demora = tk.StringVar(value="")

        # Seleção de exame por busca
        self.var_busca = tk.StringVar()
        self.exame_selecionado = "TORAX PA"
        self.var_exame_sel = tk.StringVar(value=f"Selecionado: {self.exame_selecionado}")
        self.exames_filtrados = list(exames.LISTA_EXAMES)

        self.cap = None
        self.indice_camera = camera.indice_preferido()
        self._logo = None  # referências das imagens do Tkinter (senão somem da tela)
        self._icone = None
        self.janela_log = None

        self.definir_icone()
        self.criar_interface()
        self.verificar_fila_resultado()
        self.iniciar_camera()
        self.root.after(300, self.verificar_chave_inicial)
        self.root.bind("<Control-Shift-L>", lambda _evento: self.abrir_log())

    # ------------------------------------------------------------------
    # Logotipo
    # ------------------------------------------------------------------
    def definir_icone(self):
        """Usa o logotipo como ícone da janela (se a imagem não abrir, fica o padrão)."""
        try:
            icone = Image.open(config.CAMINHO_LOGO)
            icone.thumbnail((64, 64))
            self._icone = ImageTk.PhotoImage(icone)
            self.root.iconphoto(True, self._icone)
        except (OSError, tk.TclError) as erro:
            logger.warning("Ícone da janela não carregado: %s", erro)

    # ------------------------------------------------------------------
    # Câmera
    # ------------------------------------------------------------------
    def iniciar_camera(self):
        """Abre a câmera escolhida e começa o vídeo, ou avisa na tela que não há câmera."""
        self.cap = self.abrir_camera()
        self.falhas_leitura = 0
        self.btn_camera.configure(text=f" Câmera {self.indice_camera}")
        if self.cap is not None:
            self.label_video.configure(text="")
            self.atualizar_video()
        else:
            self.label_video.configure(
                image="",
                text="Câmera não encontrada.\nConecte uma câmera e reinicie o programa\n"
                "ou escolha outra no botão Câmera (engrenagem, embaixo à direita).",
                fg="white",
                font=("Arial", 14),
            )

    def parar_camera(self):
        """Para o laço de vídeo e libera a câmera."""
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        if self.cap is not None:
            self.cap.release()
            self.cap = None

    def escolher_camera(self):
        """Procura as câmeras, deixa o usuário escolher uma e guarda a escolha."""
        if self.processando:
            messagebox.showinfo("Câmera", "Aguarde a radiografia terminar de ser gerada.")
            return
        self.parar_camera()  # no Windows, a câmera em uso não abre de novo para a busca
        self.status_colimacao.set("Procurando câmeras...")
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            encontradas = camera.listar_cameras()
        finally:
            self.root.configure(cursor="")

        if not encontradas:
            messagebox.showwarning(
                "Câmera",
                "Nenhuma câmera está enviando imagem.\n"
                "Verifique a conexão e se outro programa está usando a câmera.",
            )
        else:
            escolha = selecao_camera.perguntar_camera(self.root, encontradas, self.indice_camera)
            if escolha is not None and escolha != self.indice_camera:
                self.indice_camera = escolha
                try:
                    preferencias.salvar_preferencia("camera_indice", escolha)
                except OSError as erro:
                    logger.warning("Não foi possível guardar a câmera escolhida: %s", erro)
                logger.info("Câmera %d escolhida", escolha)
        self.iniciar_camera()

    def abrir_camera(self):
        """Abre a câmera e avisa o usuário se ela estiver preta ou não for encontrada."""
        cap, estado = camera.abrir_camera(self.indice_camera)
        if estado == camera.ESTADO_IMAGEM_PRETA:
            messagebox.showwarning(
                "Câmera preta",
                "A câmera abriu, mas está enviando imagem preta.\n\n"
                "Verifique: tampa ou chave de privacidade da câmera, se outro programa "
                "(Teams, Zoom, navegador) está usando a câmera, e se há luz no ambiente.",
            )
        elif estado == camera.ESTADO_NAO_ENCONTRADA:
            messagebox.showerror(
                "Erro de câmera",
                "Não foi possível acessar a câmera.\n"
                "Verifique se ela está conectada e não está sendo usada por outro programa.",
            )
        return cap

    # ------------------------------------------------------------------
    # Interface
    # ------------------------------------------------------------------
    def criar_interface(self):
        """
        Monta o cabeçalho com o logotipo, o painel de dados do exame (esquerda) e, à direita,
        o vídeo com a barra de status e botões embaixo.

        Os botões ficam sob o vídeo, e não no fim do painel esquerdo, para continuarem visíveis
        em telas baixas (1366x768, comum nos computadores das escolas).
        """
        self.criar_cabecalho()
        self.criar_rodape()  # antes dos painéis, para ocupar toda a largura embaixo

        painel_esq = tk.Frame(self.root, bg="#2b2b2b", padx=20, pady=15, width=300)
        painel_esq.pack(side=tk.LEFT, fill=tk.Y)

        tk.Label(
            painel_esq,
            text="DADOS DO EXAME",
            font=("Arial", 14, "bold"),
            bg="#2b2b2b",
            fg="#00d4ff",
        ).pack(pady=(0, 15))

        tk.Label(painel_esq, text="Nome do Paciente:", bg="#2b2b2b", fg="white", anchor="w").pack(
            fill=tk.X
        )
        self.entry_nome = tk.Entry(painel_esq, font=("Arial", 11))
        self.entry_nome.pack(fill=tk.X, pady=(2, 10))

        tk.Label(
            painel_esq,
            text="Data de Nascimento (dd/mm/aaaa):",
            bg="#2b2b2b",
            fg="white",
            anchor="w",
        ).pack(fill=tk.X)
        self.entry_nasc = tk.Entry(painel_esq, font=("Arial", 11))
        self.entry_nasc.pack(fill=tk.X, pady=(2, 10))

        # --- Local do RX: campo de busca + lista filtrada ---
        tk.Label(
            painel_esq, text="Local do RX (buscar):", bg="#2b2b2b", fg="white", anchor="w"
        ).pack(fill=tk.X)
        self.entry_busca = tk.Entry(painel_esq, font=("Arial", 11), textvariable=self.var_busca)
        self.entry_busca.pack(fill=tk.X, pady=(2, 4))

        frame_lista = tk.Frame(painel_esq, bg="#2b2b2b")
        frame_lista.pack(fill=tk.X)
        barra = tk.Scrollbar(frame_lista, orient=tk.VERTICAL)
        self.lista_exames = tk.Listbox(
            frame_lista,
            height=6,
            font=("Arial", 10),
            exportselection=False,
            bg="#1e1e1e",
            fg="white",
            selectbackground="#00a8cc",
            selectforeground="white",
            activestyle="none",
            highlightthickness=0,
            yscrollcommand=barra.set,
        )
        barra.config(command=self.lista_exames.yview)
        self.lista_exames.pack(side=tk.LEFT, fill=tk.X, expand=True)
        barra.pack(side=tk.RIGHT, fill=tk.Y)

        tk.Label(
            painel_esq,
            textvariable=self.var_exame_sel,
            bg="#2b2b2b",
            fg="#00d4ff",
            font=("Arial", 9, "bold"),
            wraplength=260,
            justify="left",
            anchor="w",
        ).pack(fill=tk.X, pady=(4, 10))

        self.var_busca.trace_add("write", lambda *_: self.filtrar_exames())
        self.lista_exames.bind("<<ListboxSelect>>", self.ao_selecionar_exame)
        self.entry_busca.bind("<Return>", self.selecionar_primeiro)
        self.entry_busca.bind("<Down>", self.focar_lista)
        self.filtrar_exames()

        tk.Label(painel_esq, text="Incidências:", bg="#2b2b2b", fg="white", anchor="w").pack(
            fill=tk.X
        )
        frame_inc = tk.Frame(painel_esq, bg="#2b2b2b")
        frame_inc.pack(fill=tk.X, pady=(2, 10))

        for num in ["1", "2", "3"]:
            tk.Radiobutton(
                frame_inc,
                text=num,
                variable=self.incidencia_var,
                value=num,
                indicatoron=False,
                font=("Arial", 11, "bold"),
                bg="#444444",
                fg="white",
                selectcolor="#00a8cc",
                activebackground="#0088aa",
                activeforeground="white",
                bd=0,
                pady=6,
            ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

        tk.Label(painel_esq, text="Data e Horário:", bg="#2b2b2b", fg="white", anchor="w").pack(
            fill=tk.X
        )
        self.entry_horario = tk.Entry(painel_esq, font=("Arial", 11))
        self.entry_horario.insert(0, datetime.now().strftime(config.FORMATO_DATA_HORA))
        self.entry_horario.pack(fill=tk.X, pady=(2, 10))

        tk.Button(
            painel_esq,
            text="Atualizar Horário",
            command=self.atualizar_hora,
            bg="#444",
            fg="white",
        ).pack(fill=tk.X, pady=(0, 10))

        tk.Checkbutton(
            painel_esq,
            text="FRATURA (aleatória)",
            variable=self.var_fratura,
            indicatoron=False,
            font=("Arial", 11, "bold"),
            bg="#444444",
            fg="white",
            selectcolor="#c0392b",
            activebackground="#a93226",
            activeforeground="white",
            bd=0,
            pady=8,
        ).pack(fill=tk.X, pady=(0, 10))

        painel_dir = tk.Frame(self.root, bg="#121212")
        painel_dir.pack(side=tk.RIGHT, expand=True, fill=tk.BOTH)

        self.criar_barra_acoes(painel_dir)  # empacotada antes, para nunca ser espremida

        self.area_video = tk.Frame(painel_dir, bg="#121212")
        self.area_video.pack(expand=True, fill=tk.BOTH)
        self.label_video = tk.Label(self.area_video, bg="black")
        self.label_video.pack(expand=True)
        self.criar_painel_carregando()

    def criar_painel_carregando(self):
        """Painel "Gerando radiografia..." mostrado sobre o recorte durante a geração.

        Fica oculto; ``mostrar_carregando`` o coloca no centro da área de vídeo.
        """
        estilo = {"bg": COR_PAINEL_CARREGANDO, "fg": "white"}
        self.painel_carregando = tk.Frame(
            self.area_video,
            bg=COR_PAINEL_CARREGANDO,
            padx=30,
            pady=20,
            highlightthickness=2,
            highlightbackground=COR_LARANJA,
        )
        tk.Label(
            self.painel_carregando,
            text="Gerando radiografia...",
            font=("Arial", 16, "bold"),
            **estilo,
        ).pack()
        tk.Label(
            self.painel_carregando,
            textvariable=self.var_etapa,
            font=("Arial", 11),
            wraplength=360,
            **estilo,
        ).pack(pady=(8, 4))
        self.barra_carregando = ttk.Progressbar(
            self.painel_carregando, mode="indeterminate", length=300
        )
        self.barra_carregando.pack(pady=6)
        tk.Label(
            self.painel_carregando,
            textvariable=self.var_tempo,
            font=("Arial", 10),
            bg=COR_PAINEL_CARREGANDO,
            fg="#aaaaaa",
        ).pack()
        tk.Label(
            self.painel_carregando,
            textvariable=self.var_demora,
            font=("Arial", 9),
            wraplength=360,
            bg=COR_PAINEL_CARREGANDO,
            fg="#ffd166",
        ).pack(pady=(4, 0))

    def criar_cabecalho(self):
        """Faixa branca no topo com o logotipo e o nome do programa."""
        cabecalho = tk.Frame(self.root, bg="white", padx=15, pady=6)
        cabecalho.pack(side=tk.TOP, fill=tk.X)
        tk.Frame(self.root, bg=COR_LARANJA, height=3).pack(side=tk.TOP, fill=tk.X)

        try:
            self._logo = ImageTk.PhotoImage(
                imagem.preparar_logo(config.CAMINHO_LOGO, config.ALTURA_LOGO)
            )
            tk.Label(cabecalho, image=self._logo, bg="white").pack(side=tk.LEFT)
        except OSError as erro:
            logger.warning("Logotipo não carregado: %s", erro)

        tk.Label(
            cabecalho,
            text="Simulador de Raio-X",
            font=("Arial", 16, "bold"),
            bg="white",
            fg=COR_AZUL,
        ).pack(side=tk.LEFT, padx=(15, 0))

    def criar_rodape(self):
        """Faixa no pé da janela com os créditos: "... com 💙 e ☕" (ícones desenhados)."""
        rodape = tk.Frame(self.root, bg=COR_RODAPE, pady=3)
        rodape.pack(side=tk.BOTTOM, fill=tk.X)
        centro = tk.Frame(rodape, bg=COR_RODAPE)
        centro.pack()
        self._icones_rodape = [
            ImageTk.PhotoImage(icones.coracao(TAMANHO_ICONE)),
            ImageTk.PhotoImage(icones.cafe(TAMANHO_ICONE)),
        ]
        estilo = {"bg": COR_RODAPE, "fg": "#888888", "font": ("Arial", 9)}
        tk.Label(centro, text=TEXTO_RODAPE + " ", **estilo).pack(side=tk.LEFT)
        tk.Label(centro, image=self._icones_rodape[0], bg=COR_RODAPE).pack(side=tk.LEFT)
        tk.Label(centro, text=" e ", **estilo).pack(side=tk.LEFT)
        tk.Label(centro, image=self._icones_rodape[1], bg=COR_RODAPE).pack(side=tk.LEFT)
        self.btn_creditos = tk.Button(
            centro,
            text=" | Créditos",
            command=self.mostrar_creditos,
            **estilo,
            bd=0,
            relief=tk.FLAT,
            overrelief=tk.FLAT,
            highlightthickness=0,
            cursor="hand2",
            activebackground=COR_RODAPE,
            activeforeground="white",
        )
        self.btn_creditos.pack(side=tk.LEFT)

        # Discreto de propósito (como o da câmera): o log é para o professor, não para o aluno.
        # Fica no canto direito, quase da cor do rodapé, e acende ao passar o mouse.
        self.btn_log = tk.Button(
            rodape,
            text="log",
            command=self.abrir_log,
            bg=COR_RODAPE,
            fg=COR_BOTAO_LOG,
            font=("Arial", 8),
            bd=0,
            relief=tk.FLAT,
            overrelief=tk.FLAT,
            highlightthickness=0,
            cursor="hand2",
            activebackground=COR_RODAPE,
            activeforeground="white",
        )
        # place, e não pack, para não deslocar os créditos centralizados
        self.btn_log.place(relx=1.0, rely=0.5, anchor="e", x=-8)
        self.btn_log.bind("<Enter>", lambda _e: self.btn_log.configure(fg="#888888"))
        self.btn_log.bind("<Leave>", lambda _e: self.btn_log.configure(fg=COR_BOTAO_LOG))

    def abrir_log(self):
        """Abre a janela do log ao vivo (ou traz para a frente a que já está aberta)."""
        if self.janela_log is not None and self.janela_log.winfo_exists():
            self.janela_log.deiconify()
            self.janela_log.lift()
        else:
            self.janela_log = janela_log.JanelaLog(self.root, log_ao_vivo.MEMORIA)
            logger.info("Janela de log aberta")
        return self.janela_log

    def mostrar_creditos(self):
        """Mostra os créditos dos alunos e a composição dos squads."""
        dialogo = tk.Toplevel(self.root)
        dialogo.title("Créditos de desenvolvimento")
        dialogo.transient(self.root)
        dialogo.resizable(False, False)
        dialogo.geometry("560x500")

        self.texto_creditos = ScrolledText(
            dialogo,
            wrap=tk.WORD,
            width=62,
            height=24,
            font=("Arial", 9),
            padx=14,
            pady=12,
            borderwidth=0,
        )
        self.texto_creditos.insert("1.0", TEXTO_CREDITOS)
        self.texto_creditos.configure(state=tk.DISABLED)
        self.texto_creditos.pack(fill=tk.BOTH, expand=True)

        tk.Button(dialogo, text="Fechar", command=dialogo.destroy).pack(
            side=tk.RIGHT, padx=14, pady=(0, 12)
        )
        dialogo.grab_set()
        dialogo.focus_set()
        return dialogo

    def criar_barra_acoes(self, painel):
        """Barra sob o vídeo: mensagens de status, botões do exame e configurações."""
        barra = tk.Frame(painel, bg="#2b2b2b", padx=15, pady=10)
        barra.pack(side=tk.BOTTOM, fill=tk.X)

        # Linha 1: mensagens de status (esquerda) e configurações (direita)
        linha_status = tk.Frame(barra, bg="#2b2b2b")
        linha_status.pack(fill=tk.X, pady=(0, 8))

        # Discreto de propósito: trocar de câmera é ajuste do laboratório, não do aluno.
        self._icone_engrenagem = ImageTk.PhotoImage(
            icones.engrenagem(TAMANHO_ICONE - 2, (136, 136, 136))
        )
        self.btn_camera = tk.Button(
            linha_status,
            text=" Câmera",
            image=self._icone_engrenagem,
            compound=tk.LEFT,
            font=("Arial", 9),
            bg="#2b2b2b",
            fg="#888888",
            activebackground="#444444",
            activeforeground="white",
            bd=0,
            relief=tk.FLAT,
            cursor="hand2",
            command=self.escolher_camera,
        )
        self.btn_camera.pack(side=tk.RIGHT, padx=(8, 0))

        tk.Button(
            linha_status,
            text="CONFIGURAR CHAVE GEMINI",
            font=("Arial", 8),
            bg="#444444",
            fg="white",
            command=self.pedir_chave,
        ).pack(side=tk.RIGHT)

        mensagens = tk.Frame(linha_status, bg="#2b2b2b")
        mensagens.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(
            mensagens,
            textvariable=self.status_colimacao,
            bg="#2b2b2b",
            fg="#aaaaaa",
            font=("Arial", 9),
            anchor="w",
        ).pack(fill=tk.X)
        tk.Label(
            mensagens,
            textvariable=self.status_processo,
            bg="#2b2b2b",
            fg="#ffd166",
            font=("Arial", 9, "bold"),
            anchor="w",
        ).pack(fill=tk.X)

        # Linha 2: botões do exame
        linha_botoes = tk.Frame(barra, bg="#2b2b2b")
        linha_botoes.pack(fill=tk.X)

        self.btn_capturar = tk.Button(
            linha_botoes,
            text="CAPTURAR E GERAR RX",
            font=("Arial", 12, "bold"),
            bg="#00a8cc",
            fg="white",
            height=2,
            command=self.salvar_exame,
        )
        self.btn_capturar.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=(0, 5))

        self.btn_voltar = tk.Button(
            linha_botoes,
            text="VOLTAR PARA A CÂMERA",
            font=("Arial", 10, "bold"),
            bg="#444444",
            fg="white",
            state=tk.DISABLED,
            command=self.descongelar,
        )
        self.btn_voltar.pack(side=tk.LEFT, fill=tk.Y, padx=5)

        tk.Button(
            linha_botoes,
            text="ABRIR PASTA DO EXAME",
            font=("Arial", 10, "bold"),
            bg="#6c5ce7",
            fg="white",
            command=self.abrir_pasta_exame,
        ).pack(side=tk.LEFT, fill=tk.Y, padx=(5, 0))

    def ajustar_a_area(self, img):
        """Reduz a imagem para caber no espaço livre da área de vídeo (ou nos limites padrão)."""
        largura, altura = self.area_video.winfo_width(), self.area_video.winfo_height()
        if largura > 1 and altura > 1:  # a janela já foi desenhada
            return imagem.ajustar_ao_painel(img, largura - MARGEM_AREA, altura - MARGEM_AREA)
        return imagem.ajustar_ao_painel(img)

    def atualizar_hora(self):
        """Preenche o campo de data e horário com o momento atual."""
        self.entry_horario.delete(0, tk.END)
        self.entry_horario.insert(0, datetime.now().strftime(config.FORMATO_DATA_HORA))

    # ------------------------------------------------------------------
    # Busca de exames
    # ------------------------------------------------------------------
    def filtrar_exames(self):
        """Atualiza a lista com os exames que contêm todas as palavras digitadas."""
        self.exames_filtrados = exames.filtrar_exames(exames.LISTA_EXAMES, self.var_busca.get())
        self.lista_exames.delete(0, tk.END)
        for exame in self.exames_filtrados:
            self.lista_exames.insert(tk.END, exame)
        if self.exame_selecionado in self.exames_filtrados:
            i = self.exames_filtrados.index(self.exame_selecionado)
            self.lista_exames.selection_set(i)
            self.lista_exames.see(i)

    def definir_exame(self, exame):
        """Marca o exame como selecionado e mostra o nome abaixo da lista."""
        self.exame_selecionado = exame
        self.var_exame_sel.set(f"Selecionado: {exame}")

    def ao_selecionar_exame(self, _evento=None):
        """Seleciona o exame clicado na lista."""
        sel = self.lista_exames.curselection()
        if sel:
            self.definir_exame(self.exames_filtrados[sel[0]])

    def selecionar_primeiro(self, _evento=None):
        """Enter no campo de busca escolhe o primeiro resultado."""
        if self.exames_filtrados:
            self.definir_exame(self.exames_filtrados[0])
            self.lista_exames.selection_clear(0, tk.END)
            self.lista_exames.selection_set(0)
            self.lista_exames.see(0)

    def focar_lista(self, _evento=None):
        """Seta para baixo no campo de busca leva o foco para a lista."""
        if self.exames_filtrados:
            self.lista_exames.focus_set()
            if not self.lista_exames.curselection():
                self.lista_exames.selection_set(0)
            self.ao_selecionar_exame()
        return "break"

    # ------------------------------------------------------------------
    # Colimação
    # ------------------------------------------------------------------
    def atualizar_colimacao(self, frame):
        """Detecta o campo de luz e suaviza o retângulo para ele não tremer."""
        rect = colimacao.detectar_colimacao(frame)
        if rect is None:
            self.rect_colimacao = None
            self.status_colimacao.set("Colimação: campo de luz não detectado.")
        else:
            self.rect_colimacao = colimacao.suavizar_retangulo(self.rect_colimacao, rect)
            _, _, w, h = self.rect_colimacao
            self.status_colimacao.set(f"Colimação detectada: {w}x{h} px")

    # ------------------------------------------------------------------
    # Vídeo
    # ------------------------------------------------------------------
    def mostrar_imagem(self, imagem_bgr):
        """Exibe uma imagem BGR na área de vídeo."""
        img_rgb = cv2.cvtColor(imagem_bgr, cv2.COLOR_BGR2RGB)
        img_tk = ImageTk.PhotoImage(image=Image.fromarray(img_rgb))
        self.label_video.imgtk = img_tk  # mantém a referência para não ser coletada
        self.label_video.configure(image=img_tk)

    def atualizar_video(self):
        """Lê e mostra um quadro e agenda a próxima leitura (laço de vídeo)."""
        try:
            self._ler_e_mostrar()
        except Exception as erro:  # nunca deixa o laço de vídeo parar em silêncio
            logger.exception("Erro no laço de vídeo")
            self.status_colimacao.set(f"Erro no vídeo: {erro}")
        self.after_id = self.root.after(config.INTERVALO_VIDEO_MS, self.atualizar_video)

    def _ler_e_mostrar(self):
        """Lê um quadro da câmera, detecta o campo de luz e mostra o preview."""
        if not self.congelado:
            ret, frame = self.cap.read()
            if not ret or frame is None:
                self.falhas_leitura += 1
                if self.falhas_leitura == config.CAMERA_FALHAS_AVISO:
                    logger.warning("A câmera parou de enviar imagem")
                    self.status_processo.set(
                        "A câmera não está enviando imagem. Clique em Câmera "
                        "(engrenagem, embaixo à direita) para procurar de novo."
                    )
                return
            if self.falhas_leitura:
                if self.falhas_leitura >= config.CAMERA_FALHAS_AVISO:
                    self.status_processo.set("")
                self.falhas_leitura = 0
            if ret:
                if float(frame.mean()) < 3:
                    self.status_processo.set(
                        "Câmera enviando imagem preta: verifique tampa/privacidade "
                        "ou outro app usando a câmera."
                    )
                elif self.status_processo.get().startswith("Câmera enviando"):
                    self.status_processo.set("")
                frame = cv2.flip(frame, 1)

                # Quadro puro da câmera (sem filtros) + detecção do campo de luz
                self.frame_cru = frame.copy()
                self.atualizar_colimacao(frame)

                # O retângulo verde aparece só na visualização, nunca nos arquivos salvos
                preview = frame
                if config.MOSTRAR_RETANGULO_COLIMACAO and self.rect_colimacao is not None:
                    preview = frame.copy()
                    x, y, w, h = self.rect_colimacao
                    cv2.rectangle(preview, (x, y), (x + w, y + h), (0, 255, 0), 2)
                self.mostrar_imagem(self.ajustar_a_area(preview))

    def descongelar(self):
        """Volta ao vídeo ao vivo e libera uma nova captura."""
        if self.processando:
            return
        self.congelado = False
        self.status_processo.set("")
        self.btn_capturar.configure(state=tk.NORMAL)
        self.btn_voltar.configure(state=tk.DISABLED)

    # ------------------------------------------------------------------
    # Tela de carregamento
    # ------------------------------------------------------------------
    def mostrar_carregando(self):
        """Mostra o painel de carregamento e começa a contar o tempo."""
        self.inicio_geracao = time.monotonic()
        self.var_etapa.set("Preparando...")
        self.var_demora.set("")
        self.painel_carregando.place(relx=0.5, rely=0.5, anchor="center")
        self.painel_carregando.lift()
        self.barra_carregando.start(15)
        self.atualizar_cronometro()

    def ocultar_carregando(self):
        """Esconde o painel de carregamento e para o cronômetro."""
        if self.cronometro_id is not None:
            self.root.after_cancel(self.cronometro_id)
            self.cronometro_id = None
        self.barra_carregando.stop()
        self.painel_carregando.place_forget()
        self.inicio_geracao = None

    def atualizar_cronometro(self):
        """Mostra o tempo decorrido (a cada 1 s) e avisa quando passa do normal."""
        decorrido = time.monotonic() - self.inicio_geracao
        self.var_tempo.set(f"Tempo decorrido: {formatar_tempo(decorrido)}")
        if decorrido >= config.AVISO_DEMORA_S:
            limite = formatar_tempo(config.TIMEOUT_GEMINI_MS / 1000)
            self.var_demora.set(
                "Está demorando mais que o normal (15 a 30 s). "
                f"Cada modelo tem até {limite} para responder; depois, o reserva é usado."
            )
        self.cronometro_id = self.root.after(1000, self.atualizar_cronometro)

    # ------------------------------------------------------------------
    # Geração da radiografia (thread -> fila -> interface)
    # ------------------------------------------------------------------
    def gerar_em_segundo_plano(self, arq_corte, arq_rx, arq_laudo, com_fratura, foto_inteira):
        """Gera a radiografia e o laudo numa thread; etapas e resultado vão para a fila.

        ``foto_inteira`` (JPEG em bytes, orientação real) vai para a etapa 1; o recorte
        ``arq_corte``, para a etapa 2.

        Mensagens da fila: ``("etapa", texto)`` durante a geração e
        ``("fim", ok, mensagem, arq_rx, arq_laudo)`` no final.
        """

        def avisar_etapa(texto):
            """Repassa a etapa para a interface (roda na thread de geração)."""
            logger.info("%s", texto)
            self.fila_resultado.put(("etapa", texto))

        def tarefa():
            """Executa o pipeline e grava o laudo, sem tocar na interface."""
            try:
                analise = pipeline.gerar_radiografia_simulada(
                    str(arq_corte),
                    str(arq_rx),
                    com_fratura=com_fratura,
                    mime_type="image/png",
                    ao_progresso=avisar_etapa,
                    foto_inteira=foto_inteira,
                )
                laudo = armazenamento.montar_laudo(com_fratura, analise, datetime.now())
                Path(arq_laudo).write_text(laudo, encoding="utf-8")
                self.fila_resultado.put(("fim", True, "OK", arq_rx, arq_laudo))
            except Exception as erro:  # a thread nunca pode morrer sem avisar a interface
                logger.exception("Falha ao gerar a radiografia")
                self.fila_resultado.put(("fim", False, str(erro), arq_rx, arq_laudo))

        threading.Thread(target=tarefa, daemon=True).start()

    def verificar_fila_resultado(self):
        """Mostra a etapa e o resultado da geração quando chegam (verifica a cada 300 ms)."""
        try:
            while True:
                tipo, *dados = self.fila_resultado.get_nowait()
                if tipo == "etapa":
                    self.var_etapa.set(dados[0])
                    continue
                ok, msg, arq_rx, arq_laudo = dados
                self.processando = False
                duracao = time.monotonic() - self.inicio_geracao if self.inicio_geracao else 0
                self.ocultar_carregando()
                if ok:
                    logger.info("Radiografia gerada em %s", formatar_tempo(duracao))
                    radiografia = cv2.imread(str(arq_rx))
                    if radiografia is not None:
                        self.mostrar_imagem(self.ajustar_a_area(radiografia))
                    self.status_processo.set(f"Radiografia gerada em {formatar_tempo(duracao)}.")
                    self.btn_voltar.configure(state=tk.NORMAL)
                else:
                    self.status_processo.set("")
                    self.descongelar()
                    messagebox.showerror(
                        "Geração da radiografia", f"Falha ao gerar a radiografia:\n{msg}"
                    )
        except queue.Empty:
            pass
        self.root.after(300, self.verificar_fila_resultado)

    # ------------------------------------------------------------------
    # Capturar: verificar -> ajustar -> recortar -> gerar
    # ------------------------------------------------------------------
    def salvar_exame(self):
        """Captura a foto, salva o recorte e dispara a geração da radiografia."""
        if self.processando or not self._entrada_valida():
            return

        # 1) Captura da fotografia (neste instante) e 2) verificação
        frame = self.frame_cru.copy()
        rect = self.rect_colimacao
        self._guardar_foto_inteira(frame, rect)  # antes da verificação: guarda também as falhas
        if not self._imagem_aceita(frame, rect):
            return

        # 3) Ajuste da fotografia (iluminação e qualidade) e 4) recorte.
        # A foto inteira vai para a etapa 1 (análise); o recorte, para a etapa 2 (imagem).
        inteira, corte = imagem.preparar_fotos(frame, rect)

        self.atualizar_hora()
        com_fratura = self.var_fratura.get()
        arquivos = armazenamento.caminhos_do_exame(
            self.entry_nome.get(), self.incidencia_var.get(), com_fratura, datetime.now()
        )
        if not self._gravar_recorte(arquivos, corte):
            return

        # Mostra o recorte congelado enquanto a radiografia é gerada
        self.mostrar_imagem(
            self.ajustar_a_area(cv2.flip(corte, 1) if config.CORTE_SEM_ESPELHO else corte)
        )
        self.congelado = True
        self.btn_capturar.configure(state=tk.DISABLED)

        # 5) a 8) Prompts 1 e 2 e resultado final
        if cliente.gemini_configurado():
            self.processando = True
            self.btn_voltar.configure(state=tk.DISABLED)
            self.status_processo.set("Gerando radiografia... aguarde.")
            self.mostrar_carregando()
            self.gerar_em_segundo_plano(
                arquivos.corte,
                arquivos.rx,
                arquivos.laudo,
                com_fratura,
                imagem.codificar_jpeg(inteira),
            )
        else:
            self._avisar_gemini_nao_configurado(arquivos.corte)

    def _entrada_valida(self):
        """Confere se há imagem da câmera e se a data de nascimento é válida, avisando se não."""
        if self.frame_cru is None:
            messagebox.showwarning("Aviso", "Nenhuma imagem disponível para salvar.")
            return False

        if not paciente.data_nascimento_valida(self.entry_nasc.get()):
            messagebox.showwarning(
                "Data inválida",
                "Informe a data de nascimento no formato dd/mm/aaaa (e que não seja futura).",
            )
            return False
        return True

    def _guardar_foto_inteira(self, frame, rect):
        """Grava a foto inteira, junto com o log, para reproduzir falhas de detecção.

        Grava na orientação real da câmera (como as fotos de ``tests/dados/fotos``). Uma falha
        aqui só vai para o log: nunca impede a captura.
        """
        caminho = armazenamento.caminho_foto_inteira(self.entry_nome.get(), datetime.now())
        try:
            caminho.parent.mkdir(parents=True, exist_ok=True)
            if not cv2.imwrite(str(caminho), cv2.flip(frame, 1)):
                raise OSError("cv2.imwrite não gravou o arquivo")
            armazenamento.limitar_fotos_inteiras(config.FOTOS_INTEIRAS_MAX)
        except OSError as erro:
            logger.warning("Foto inteira não gravada em %s: %s", caminho, erro)
            return
        logger.info(
            "Foto inteira salva em %s (%dx%d; campo no preview espelhado: %s)",
            caminho,
            frame.shape[1],
            frame.shape[0],
            rect,
        )

    def _imagem_aceita(self, frame, rect):
        """Verifica a foto; recusa erros fatais e pergunta ao usuário se houver avisos."""
        erro, avisos = imagem.verificar_imagem(frame, rect)
        if erro:
            messagebox.showwarning(
                "Imagem inadequada",
                f"{erro}\nAcenda o campo de luz do colimador e tente novamente.",
            )
            return False
        if avisos:
            return messagebox.askyesno(
                "Imagem com problemas",
                "\n".join(avisos) + "\n\nDeseja continuar mesmo assim?",
            )
        return True

    def _gravar_recorte(self, arquivos, corte):
        """Cria a pasta do exame e grava o recorte; avisa e retorna False se falhar."""
        pasta = arquivos.pasta
        try:
            pasta.mkdir(parents=True, exist_ok=True)
        except OSError as erro_pasta:
            messagebox.showerror(
                "Erro", f"Não foi possível criar a pasta:\n{pasta}\n\n{erro_pasta}"
            )
            return False

        self.ultima_pasta = pasta
        if not cv2.imwrite(str(arquivos.corte), corte):
            messagebox.showerror("Erro", f"Não foi possível salvar o recorte:\n{arquivos.corte}")
            return False
        return True

    def _avisar_gemini_nao_configurado(self, arq_corte):
        """Libera a volta para a câmera e explica por que a radiografia não foi gerada."""
        self.btn_voltar.configure(state=tk.NORMAL)
        motivo = (
            "instale a biblioteca: pip install google-genai"
            if not cliente.GENAI_OK
            else "configure a chave no botão CONFIGURAR CHAVE GEMINI"
        )
        self.status_processo.set("Recorte salvo. Radiografia não gerada.")
        messagebox.showinfo(
            "Recorte salvo",
            f"Recorte salvo em:\n{arq_corte}\n\nPara gerar a radiografia, {motivo}.",
        )

    # ------------------------------------------------------------------
    # Chave do Gemini
    # ------------------------------------------------------------------
    def verificar_chave_inicial(self):
        """Na primeira abertura (sem chave configurada), pede a chave do Gemini."""
        if cliente.GENAI_OK and not cliente.obter_chave_gemini():
            self.pedir_chave()

    def pedir_chave(self):
        """
        Pede a chave do Gemini numa janela e a grava para as próximas aberturas.

        :return: True se uma chave foi gravada.
        """
        texto = simpledialog.askstring(
            "Chave do Gemini",
            "Cole a chave da API do Gemini (criada no Google AI Studio).\n"
            "Ela fica guardada neste computador e só é pedida uma vez.",
            parent=self.root,
            show="*",
        )
        if texto is None:  # cancelou
            return False
        try:
            cliente.salvar_chave(texto)
        except ValueError as erro:
            messagebox.showwarning("Chave do Gemini", str(erro))
            return False
        except OSError as erro:
            messagebox.showerror("Chave do Gemini", f"Não foi possível gravar a chave:\n{erro}")
            return False
        self.status_processo.set("Chave do Gemini configurada.")
        return True

    def abrir_pasta_exame(self):
        """Abre a pasta do último exame ou, se ainda não houve captura, a pasta de exames."""
        pasta = (
            self.ultima_pasta
            if self.ultima_pasta and Path(self.ultima_pasta).exists()
            else config.PASTA_BASE
        )
        try:
            pasta.mkdir(parents=True, exist_ok=True)
            armazenamento.abrir_pasta(pasta)
        except OSError as erro:
            messagebox.showerror("Pasta", f"Não foi possível abrir a pasta:\n{pasta}\n\n{erro}")

    # ------------------------------------------------------------------
    # Encerramento
    # ------------------------------------------------------------------
    def fechar(self):
        """Para o laço de vídeo, libera a câmera e fecha a janela."""
        if self.cronometro_id is not None:
            self.root.after_cancel(self.cronometro_id)
            self.cronometro_id = None
        self.parar_camera()
        self.root.destroy()
