"""Janela para escolher qual câmera o programa usa, com uma miniatura de cada uma."""

import tkinter as tk

from PIL import ImageTk

from raiox import config, imagem

COLUNAS = 2  # miniaturas por linha


class JanelaCamera(tk.Toplevel):
    """
    Janela modal que mostra as câmeras encontradas e devolve o índice escolhido.

    :param pai: Janela principal.
    :param cameras: Lista de ``(indice, quadro)`` de ``camera.listar_cameras()``.
    :param indice_atual: Índice da câmera em uso (vem marcado).
    """

    def __init__(self, pai, cameras, indice_atual):
        super().__init__(pai)
        self.title("Escolher câmera")
        self.configure(bg="#2b2b2b", padx=15, pady=15)
        self.resizable(False, False)
        self.transient(pai)

        self.resultado = None  # índice escolhido; None se cancelou
        indices = [indice for indice, _ in cameras]
        inicial = indice_atual if indice_atual in indices else indices[0]
        self.var_indice = tk.IntVar(value=inicial)
        self._miniaturas = []  # mantém as referências das imagens

        tk.Label(
            self,
            text="Clique na câmera que filma a mesa de exame:",
            bg="#2b2b2b",
            fg="white",
            font=("Arial", 11, "bold"),
        ).grid(row=0, column=0, columnspan=COLUNAS, pady=(0, 10))

        for posicao, (indice, quadro) in enumerate(cameras):
            foto = ImageTk.PhotoImage(imagem.miniatura_camera(quadro, config.MINIATURA_CAMERA))
            self._miniaturas.append(foto)
            texto = f"Câmera {indice}" + (" (em uso)" if indice == indice_atual else "")
            tk.Radiobutton(
                self,
                text=texto,
                image=foto,
                compound=tk.TOP,
                variable=self.var_indice,
                value=indice,
                indicatoron=False,
                bg="#444444",
                fg="white",
                selectcolor="#00a8cc",
                activebackground="#0088aa",
                activeforeground="white",
                font=("Arial", 10, "bold"),
                bd=0,
                padx=6,
                pady=6,
            ).grid(row=1 + posicao // COLUNAS, column=posicao % COLUNAS, padx=5, pady=5)

        botoes = tk.Frame(self, bg="#2b2b2b")
        botoes.grid(row=99, column=0, columnspan=COLUNAS, pady=(10, 0), sticky="ew")
        tk.Button(
            botoes,
            text="USAR ESTA CÂMERA",
            font=("Arial", 10, "bold"),
            bg="#00a8cc",
            fg="white",
            command=self.confirmar,
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 5))
        tk.Button(botoes, text="Cancelar", bg="#444444", fg="white", command=self.cancelar).pack(
            side=tk.LEFT, expand=True, fill=tk.X
        )

        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        self.bind("<Return>", lambda _e: self.confirmar())
        self.bind("<Escape>", lambda _e: self.cancelar())

    def confirmar(self):
        """Guarda a câmera marcada e fecha a janela."""
        self.resultado = self.var_indice.get()
        self.destroy()

    def cancelar(self):
        """Fecha a janela sem trocar de câmera."""
        self.resultado = None
        self.destroy()


def perguntar_camera(pai, cameras, indice_atual):
    """
    Mostra a janela de escolha e espera o usuário decidir.

    :param pai: Janela principal.
    :param cameras: Lista de ``(indice, quadro)`` de ``camera.listar_cameras()``.
    :param indice_atual: Índice da câmera em uso.
    :return: Índice escolhido, ou ``None`` se o usuário cancelou.
    """
    janela = JanelaCamera(pai, cameras, indice_atual)
    janela.grab_set()
    janela.wait_window()
    return janela.resultado
