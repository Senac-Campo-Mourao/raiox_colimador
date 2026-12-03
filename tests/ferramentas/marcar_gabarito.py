"""Marca com o mouse o campo de luz de cada foto de teste e grava o gabarito.

Uso::

    python -m tests.ferramentas.marcar_gabarito              # todas as fotos
    python -m tests.ferramentas.marcar_gabarito mao.jpeg     # só algumas

Para cada foto abre uma janela com o retângulo atual em verde. Arraste o mouse sobre o campo
de luz e tecle Enter (ou Espaço) para gravar; Enter sem arrastar mantém o retângulo atual;
Esc encerra sem marcar as fotos que faltam. Fotos novas (por exemplo, de fotos_inteiras) vão
primeiro para tests/dados/fotos/; depois é só marcá-las aqui.

Exige tela: não é usada pelos testes automáticos.
"""

import sys

import cv2

from tests import gabarito
from tests.conftest import PASTA_FOTOS, fotos_de_teste

ALTURA_JANELA = 900  # px; fotos maiores são reduzidas só para exibir
JANELA = "Marque o campo de luz (Enter grava, Esc sai)"
TECLA_ESC = 27


def escala_para_tela(altura, altura_max=ALTURA_JANELA):
    """Fator para a foto caber na janela (nunca amplia)."""
    return min(1.0, altura_max / altura)


def marcar(nome, atual):
    """Mostra a foto e devolve o retângulo marcado (ou ``atual`` se nada for arrastado).

    :return: ``(x, y, w, h)`` na orientação da foto, ou None se o usuário teclou Esc.
    """
    foto = cv2.imread(str(PASTA_FOTOS / nome))
    escala = escala_para_tela(foto.shape[0])
    tela = cv2.resize(foto, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
    if atual:
        x, y, w, h = (round(v * escala) for v in atual)
        cv2.rectangle(tela, (x, y), (x + w, y + h), (0, 255, 0), 2)
    cv2.putText(tela, nome, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

    cv2.imshow(JANELA, tela)
    if cv2.waitKey(1) == TECLA_ESC:
        return None
    x, y, w, h = cv2.selectROI(JANELA, tela, showCrosshair=False)
    if w == 0 or h == 0:
        return list(atual) if atual else None
    return [round(v / escala) for v in (x, y, w, h)]


def main(nomes):
    """Marca as fotos pedidas (ou todas) e grava o gabarito a cada foto."""
    dados = gabarito.ler_gabarito()
    todas = fotos_de_teste()
    for nome in nomes or todas:
        retangulo = marcar(nome, dados["fotos"].get(nome))
        if retangulo is None:
            break
        dados["fotos"][nome] = retangulo
        dados["fotos"] = dict(sorted(dados["fotos"].items()))
        gabarito.gravar_gabarito(dados)
        print(f"{nome}: {retangulo}")
    else:
        if not nomes or sorted(nomes) == todas:
            dados["conferido"] = True  # todas as fotos passaram pela pessoa
            gabarito.gravar_gabarito(dados)
            print("Gabarito conferido.")
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main(sys.argv[1:])
