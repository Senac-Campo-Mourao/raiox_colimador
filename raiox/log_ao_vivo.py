"""Guarda as últimas linhas do log em memória, para a tela de log ao vivo.

O handler recebe registros de qualquer thread (inclusive a de geração do Gemini). A interface
lê as linhas novas com ``linhas_desde``, na thread principal, sem tocar no handler por fora
da trava.
"""

import collections
import logging

from raiox import config


class MemoriaLog(logging.Handler):
    """Handler que guarda as últimas linhas formatadas do log.

    :param max_linhas: Quantas linhas guardar; as mais antigas são descartadas.
    """

    def __init__(self, max_linhas):
        super().__init__()
        self._linhas = collections.deque(maxlen=max_linhas)
        self._total = 0  # linhas recebidas desde o início (inclusive as descartadas)

    def emit(self, record):
        """Formata o registro e guarda ``(nível, texto)``."""
        try:
            texto = self.format(record)
        except Exception:  # padrão do logging: um registro ruim não derruba o programa
            self.handleError(record)
            return
        with self.lock:
            self._linhas.append((record.levelno, texto))
            self._total += 1

    def linhas_desde(self, total_lido):
        """Devolve as linhas que chegaram depois da leitura anterior.

        :param total_lido: O ``total`` devolvido pela leitura anterior (0 na primeira).
        :return: ``(linhas, total)``: lista de ``(nível, texto)`` e o total para a próxima
            leitura. Se mais linhas chegaram do que cabem na memória, vêm só as guardadas.
        """
        with self.lock:
            novas = min(self._total - total_lido, len(self._linhas))
            linhas = list(self._linhas)[-novas:] if novas > 0 else []
            return linhas, self._total


# Única instância, ligada ao logging em ``__main__.configurar_logging``
MEMORIA = MemoriaLog(config.LINHAS_LOG_TELA)
