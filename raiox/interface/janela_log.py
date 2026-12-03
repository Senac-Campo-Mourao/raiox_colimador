"""Janela que mostra o log do programa ao vivo, com botões para copiar e abrir a pasta."""

import collections
import logging
import tkinter as tk
from tkinter import messagebox
from tkinter.scrolledtext import ScrolledText

from raiox import armazenamento, config

logger = logging.getLogger(__name__)

COR_FUNDO = "#1e1e1e"
CORES_NIVEL = {  # cor do texto por nível; INFO e DEBUG ficam na cor padrão
    logging.WARNING: "#ffd166",
    logging.ERROR: "#ff6b6b",
    logging.CRITICAL: "#ff6b6b",
}


def visivel(nivel, mostrar_tudo):
    """Diz se uma linha do nível dado aparece na tela.

    Por padrão, só erros e avisos (``config.NIVEL_LOG_TELA`` para cima); com ``mostrar_tudo``,
    também as mensagens informativas.
    """
    return mostrar_tudo or nivel >= config.NIVEL_LOG_TELA


class JanelaLog(tk.Toplevel):
    """
    Janela (não modal) que mostra as linhas do log e busca as novas a cada
    ``config.INTERVALO_LOG_MS``.

    Mostra principalmente erros e avisos; a caixa "Mostrar tudo" inclui as mensagens
    informativas (etapas da geração, câmera escolhida etc.). As linhas escondidas continuam
    guardadas: marcar a caixa mostra também as que chegaram antes.

    Rola sozinha para o fim só se o usuário já estiver no fim: quem subiu para ler uma linha
    antiga não perde o lugar.

    :param pai: Janela principal.
    :param memoria: ``log_ao_vivo.MemoriaLog`` de onde vêm as linhas.
    """

    def __init__(self, pai, memoria):
        super().__init__(pai)
        self.title("Log do programa")
        self.geometry("900x450")
        self.configure(bg=COR_FUNDO)

        self.memoria = memoria
        self.lidas = 0  # total já lido da memória (veja MemoriaLog.linhas_desde)
        self.recebidas = collections.deque(maxlen=config.LINHAS_LOG_TELA)  # (nível, texto)
        self.contagem = {"erros": 0, "avisos": 0}
        self.var_mostrar_tudo = tk.BooleanVar(value=False)
        self.var_contagem = tk.StringVar()
        self.after_id = None

        self.texto = ScrolledText(
            self,
            wrap=tk.NONE,
            font=("Courier", 9),
            bg="#121212",
            fg="#dddddd",
            insertbackground="white",
            borderwidth=0,
        )
        for nivel, cor in CORES_NIVEL.items():
            self.texto.tag_configure(logging.getLevelName(nivel), foreground=cor)
        self.texto.configure(state=tk.DISABLED)

        barra = tk.Frame(self, bg=COR_FUNDO, padx=10, pady=8)
        barra.pack(side=tk.BOTTOM, fill=tk.X)
        self.texto.pack(fill=tk.BOTH, expand=True)

        estilo = {"bg": "#444444", "fg": "white", "font": ("Arial", 9)}
        tk.Button(barra, text="Copiar tudo", command=self.copiar, **estilo).pack(side=tk.LEFT)
        self.btn_pasta = tk.Button(
            barra, text="Abrir pasta do log", command=self.abrir_pasta, **estilo
        )
        self.btn_pasta.pack(side=tk.LEFT, padx=8)
        if not config.INSTALADO:  # fora do instalado, o log só vai para o terminal
            self.btn_pasta.configure(state=tk.DISABLED)
        tk.Label(
            barra,
            text=f"Arquivo: {config.CAMINHO_LOG}"
            if config.INSTALADO
            else "Arquivo: só no programa instalado",
            bg=COR_FUNDO,
            fg="#888888",
            font=("Arial", 8),
        ).pack(side=tk.LEFT, padx=8)
        tk.Button(barra, text="Fechar", command=self.destroy, **estilo).pack(side=tk.RIGHT)
        self.caixa_tudo = tk.Checkbutton(
            barra,
            text="Mostrar tudo",
            variable=self.var_mostrar_tudo,
            command=self.redesenhar,
            bg=COR_FUNDO,
            fg="white",
            selectcolor="#444444",
            activebackground=COR_FUNDO,
            activeforeground="white",
            font=("Arial", 9),
        )
        self.caixa_tudo.pack(side=tk.RIGHT, padx=8)
        tk.Label(
            barra,
            textvariable=self.var_contagem,
            bg=COR_FUNDO,
            fg="#ffd166",
            font=("Arial", 9, "bold"),
        ).pack(side=tk.RIGHT, padx=8)
        self._mostrar_contagem()

        self.atualizar()

    def atualizar(self):
        """Acrescenta as linhas novas e agenda a próxima busca."""
        linhas, self.lidas = self.memoria.linhas_desde(self.lidas)
        if linhas:
            self.recebidas.extend(linhas)
            self._contar(linhas)
            mostrar_tudo = self.var_mostrar_tudo.get()
            self._inserir([linha for linha in linhas if visivel(linha[0], mostrar_tudo)])
        self.after_id = self.after(config.INTERVALO_LOG_MS, self.atualizar)

    def redesenhar(self):
        """Mostra de novo todas as linhas guardadas, com o filtro atual ("Mostrar tudo")."""
        mostrar_tudo = self.var_mostrar_tudo.get()
        self.texto.configure(state=tk.NORMAL)
        self.texto.delete("1.0", tk.END)
        self.texto.configure(state=tk.DISABLED)
        self._inserir([linha for linha in self.recebidas if visivel(linha[0], mostrar_tudo)])
        self.texto.see(tk.END)

    def _inserir(self, linhas):
        """Acrescenta as linhas no fim, colorindo avisos e erros."""
        if not linhas:
            return
        no_fim = self.texto.yview()[1] >= 0.999
        self.texto.configure(state=tk.NORMAL)
        for nivel, linha in linhas:
            tag = logging.getLevelName(nivel) if nivel in CORES_NIVEL else ()
            self.texto.insert(tk.END, linha + "\n", tag)
        self._cortar_excesso()
        self.texto.configure(state=tk.DISABLED)
        if no_fim:
            self.texto.see(tk.END)

    def _contar(self, linhas):
        """Soma erros e avisos recebidos (mesmo os que já saíram da memória)."""
        for nivel, _ in linhas:
            if nivel >= logging.ERROR:
                self.contagem["erros"] += 1
            elif nivel >= logging.WARNING:
                self.contagem["avisos"] += 1
        self._mostrar_contagem()

    def _mostrar_contagem(self):
        """Atualiza o texto "Erros: N  Avisos: M" da barra."""
        self.var_contagem.set(
            f"Erros: {self.contagem['erros']}   Avisos: {self.contagem['avisos']}"
        )

    def _cortar_excesso(self):
        """Mantém na tela no máximo ``config.LINHAS_LOG_TELA`` linhas (apaga as antigas)."""
        total = int(self.texto.index("end-1c").split(".")[0]) - 1  # a última linha é vazia
        excesso = total - config.LINHAS_LOG_TELA
        if excesso > 0:
            self.texto.delete("1.0", f"{excesso + 1}.0")

    def conteudo(self):
        """Texto mostrado na janela, sem a quebra de linha da última linha."""
        return self.texto.get("1.0", "end-1c").removesuffix("\n")

    def copiar(self):
        """Copia todo o log mostrado para a área de transferência."""
        self.clipboard_clear()
        self.clipboard_append(self.conteudo())

    def abrir_pasta(self):
        """Abre a pasta onde fica o ``raiox.log``."""
        pasta = config.CAMINHO_LOG.parent
        try:
            armazenamento.abrir_pasta(pasta)
        except OSError as erro:
            messagebox.showerror(
                "Log", f"Não foi possível abrir a pasta:\n{pasta}\n\n{erro}", parent=self
            )

    def destroy(self):
        """Para a busca de linhas novas e fecha a janela."""
        if self.after_id is not None:
            self.after_cancel(self.after_id)
            self.after_id = None
        super().destroy()
