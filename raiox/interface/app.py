"""Janela principal: câmera ao vivo, dados do exame, captura e exibição da radiografia."""

import logging
import queue
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox

import cv2
from PIL import Image, ImageTk

from raiox import armazenamento, camera, colimacao, config, exames, imagem, paciente
from raiox.gemini import cliente, pipeline

logger = logging.getLogger(__name__)


class SistemaRaioX:
    """Janela principal do simulador.

    Mostra a câmera ao vivo com o campo de luz detectado, coleta os dados do exame,
    captura o recorte e exibe a radiografia gerada em segundo plano.

    :param root: Janela raiz do Tkinter (``tk.Tk``).
    """

    def __init__(self, root):
        self.root = root
        self.root.title("Captura de Colimador")
        self.root.geometry("950x820")
        self.root.configure(bg="#1e1e1e")

        self.frame_cru = None  # último quadro da câmera (espelhado, sem filtros)
        self.rect_colimacao = None  # (x, y, w, h) suavizado do campo de luz
        self.ultima_pasta = None  # pasta do último exame salvo
        self.fila_resultado = queue.Queue()  # thread de geração -> interface
        self.congelado = False
        self.processando = False
        self.after_id = None
        self.incidencia_var = tk.StringVar(value="1")
        self.var_fratura = tk.BooleanVar(value=False)
        self.status_colimacao = tk.StringVar(value="Colimação: aguardando imagem...")
        self.status_processo = tk.StringVar(value="")

        # Seleção de exame por busca
        self.var_busca = tk.StringVar()
        self.exame_selecionado = "TORAX PA"
        self.var_exame_sel = tk.StringVar(value=f"Selecionado: {self.exame_selecionado}")
        self.exames_filtrados = list(exames.LISTA_EXAMES)

        self.cap = self.abrir_camera()

        self.criar_interface()
        self.verificar_fila_resultado()

        if self.cap is not None:
            self.atualizar_video()
        else:
            self.label_video.configure(
                text="Câmera não encontrada.\nConecte uma câmera e reinicie o programa.",
                fg="white",
                font=("Arial", 14),
            )

    # ------------------------------------------------------------------
    # Câmera
    # ------------------------------------------------------------------
    def abrir_camera(self):
        """Abre a câmera e avisa o usuário se ela estiver preta ou não for encontrada."""
        cap, estado = camera.abrir_camera()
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
        """Monta o painel de dados do exame (esquerda) e a área de vídeo (direita)."""
        painel_esq = tk.Frame(self.root, bg="#2b2b2b", padx=20, pady=20, width=300)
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

        tk.Label(
            painel_esq,
            textvariable=self.status_colimacao,
            bg="#2b2b2b",
            fg="#aaaaaa",
            font=("Arial", 9),
            wraplength=260,
            justify="left",
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 4))

        tk.Label(
            painel_esq,
            textvariable=self.status_processo,
            bg="#2b2b2b",
            fg="#ffd166",
            font=("Arial", 9, "bold"),
            wraplength=260,
            justify="left",
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 10))

        self.btn_capturar = tk.Button(
            painel_esq,
            text="CAPTURAR E GERAR RX",
            font=("Arial", 12, "bold"),
            bg="#00a8cc",
            fg="white",
            height=2,
            command=self.salvar_exame,
        )
        self.btn_capturar.pack(fill=tk.X, pady=5)

        self.btn_voltar = tk.Button(
            painel_esq,
            text="VOLTAR PARA A CÂMERA",
            font=("Arial", 10, "bold"),
            bg="#444444",
            fg="white",
            state=tk.DISABLED,
            command=self.descongelar,
        )
        self.btn_voltar.pack(fill=tk.X, pady=5)

        tk.Button(
            painel_esq,
            text="ABRIR PASTA DO EXAME",
            font=("Arial", 10, "bold"),
            bg="#6c5ce7",
            fg="white",
            command=self.abrir_pasta_exame,
        ).pack(fill=tk.X, pady=5)

        painel_dir = tk.Frame(self.root, bg="#121212")
        painel_dir.pack(side=tk.RIGHT, expand=True, fill=tk.BOTH)

        self.label_video = tk.Label(painel_dir, bg="black")
        self.label_video.pack(expand=True)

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
                self.mostrar_imagem(preview)

    def descongelar(self):
        """Volta ao vídeo ao vivo e libera uma nova captura."""
        if self.processando:
            return
        self.congelado = False
        self.status_processo.set("")
        self.btn_capturar.configure(state=tk.NORMAL)
        self.btn_voltar.configure(state=tk.DISABLED)

    # ------------------------------------------------------------------
    # Geração da radiografia (thread -> fila -> interface)
    # ------------------------------------------------------------------
    def gerar_em_segundo_plano(self, arq_corte, arq_rx, arq_laudo, com_fratura):
        """Gera a radiografia e o laudo numa thread; o resultado vai para a fila."""

        def tarefa():
            """Executa o pipeline e grava o laudo, sem tocar na interface."""
            try:
                analise = pipeline.gerar_radiografia_simulada(
                    str(arq_corte), str(arq_rx), com_fratura=com_fratura, mime_type="image/png"
                )
                laudo = armazenamento.montar_laudo(com_fratura, analise, datetime.now())
                Path(arq_laudo).write_text(laudo, encoding="utf-8")
                self.fila_resultado.put((True, "OK", arq_rx, arq_laudo))
            except Exception as erro:  # a thread nunca pode morrer sem avisar a interface
                logger.exception("Falha ao gerar a radiografia")
                self.fila_resultado.put((False, str(erro), arq_rx, arq_laudo))

        threading.Thread(target=tarefa, daemon=True).start()

    def verificar_fila_resultado(self):
        """Mostra o resultado da geração quando ele chega (verifica a cada 300 ms)."""
        try:
            while True:
                ok, msg, arq_rx, arq_laudo = self.fila_resultado.get_nowait()
                self.processando = False
                if ok:
                    radiografia = cv2.imread(str(arq_rx))
                    if radiografia is not None:
                        self.mostrar_imagem(imagem.ajustar_ao_painel(radiografia))
                    self.status_processo.set("Radiografia gerada.")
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
        if not self._imagem_aceita(frame, rect):
            return

        # 3) Ajuste da fotografia (iluminação e qualidade) e 4) recorte
        corte = imagem.preparar_recorte(frame, rect)

        self.atualizar_hora()
        com_fratura = self.var_fratura.get()
        arquivos = armazenamento.caminhos_do_exame(
            self.entry_nome.get(), self.incidencia_var.get(), com_fratura, datetime.now()
        )
        if not self._gravar_recorte(arquivos, corte):
            return

        # Mostra o recorte congelado enquanto a radiografia é gerada
        self.mostrar_imagem(
            imagem.ajustar_ao_painel(cv2.flip(corte, 1) if config.CORTE_SEM_ESPELHO else corte)
        )
        self.congelado = True
        self.btn_capturar.configure(state=tk.DISABLED)

        # 5) a 8) Prompts 1 e 2 e resultado final
        if cliente.gemini_configurado():
            self.processando = True
            self.btn_voltar.configure(state=tk.DISABLED)
            self.status_processo.set("Gerando radiografia... (pode levar alguns segundos)")
            self.gerar_em_segundo_plano(arquivos.corte, arquivos.rx, arquivos.laudo, com_fratura)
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
            else "crie o arquivo gemini_key.txt (com a chave) ao lado do programa"
        )
        self.status_processo.set("Recorte salvo. Radiografia não gerada.")
        messagebox.showinfo(
            "Recorte salvo",
            f"Recorte salvo em:\n{arq_corte}\n\nPara gerar a radiografia, {motivo}.",
        )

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
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
        if self.cap is not None:
            self.cap.release()
        self.root.destroy()
