"""Mostra o acerto (IoU) da detecção em cada foto de teste e, se pedido, imagens de conferência.

Uso::

    python -m tests.ferramentas.relatorio_gabarito
    python -m tests.ferramentas.relatorio_gabarito --imagens /tmp/conferencia

Com ``--imagens``, grava uma imagem por foto e uma grade com todas: o gabarito em verde e a
detecção em vermelho. As fotos são de pessoas reais: grave fora do repositório e não publique.
"""

import argparse
from pathlib import Path

import cv2
import numpy as np

from raiox import colimacao
from tests import gabarito
from tests.conftest import fotos_de_teste, ler_foto

LARGURA_MINIATURA = 320


def medir(nomes=None):
    """Detecta o campo em cada foto e compara com o gabarito.

    :return: Lista de ``(nome, quadro_espelhado, esperado, detectado, iou)``.
    """
    dados = gabarito.ler_gabarito()["fotos"]
    resultado = []
    for nome in nomes or fotos_de_teste():
        quadro = ler_foto(nome)
        esperado = gabarito.espelhar(dados[nome], quadro.shape[1])
        detectado = colimacao.detectar_colimacao(quadro)
        resultado.append((nome, quadro, esperado, detectado, gabarito.iou(detectado, esperado)))
    return resultado


def desenhar(quadro, esperado, detectado, legenda):
    """Desenha o gabarito (verde), a detecção (vermelho) e a legenda; volta à orientação real."""
    imagem = quadro.copy()
    espessura = max(2, quadro.shape[1] // 300)
    for retangulo, cor in ((esperado, (0, 255, 0)), (detectado, (0, 0, 255))):
        if retangulo:
            x, y, w, h = retangulo
            cv2.rectangle(imagem, (x, y), (x + w, y + h), cor, espessura)
    imagem = cv2.flip(imagem, 1)  # como a foto no disco
    cv2.putText(imagem, legenda, (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
    return imagem


def gravar_imagens(resultado, pasta):
    """Grava uma imagem por foto e a grade ``grade.jpg`` em ``pasta``."""
    pasta.mkdir(parents=True, exist_ok=True)
    miniaturas = []
    for nome, quadro, esperado, detectado, acerto in resultado:
        imagem = desenhar(quadro, esperado, detectado, f"{nome} IoU {acerto:.2f}")
        cv2.imwrite(str(pasta / f"{Path(nome).stem}.jpg"), imagem)
        escala = LARGURA_MINIATURA / imagem.shape[1]
        miniaturas.append(cv2.resize(imagem, None, fx=escala, fy=escala))
    altura = max(m.shape[0] for m in miniaturas)
    miniaturas = [
        cv2.copyMakeBorder(m, 0, altura - m.shape[0], 0, 0, cv2.BORDER_CONSTANT)
        for m in miniaturas
    ]
    miniaturas += [np.zeros_like(miniaturas[0])] * (-len(miniaturas) % 4)
    linhas = [np.hstack(miniaturas[i : i + 4]) for i in range(0, len(miniaturas), 4)]
    cv2.imwrite(str(pasta / "grade.jpg"), np.vstack(linhas))


def main(argv=None):
    """Imprime o IoU de cada foto e, com ``--imagens``, grava as imagens de conferência."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--imagens", type=Path, help="pasta para as imagens de conferência")
    args = parser.parse_args(argv)

    resultado = medir()
    for nome, _, _, detectado, acerto in resultado:
        marca = "ok " if acerto >= gabarito.IOU_MIN else "ERR"
        print(f"{marca} {nome:20s} IoU {acerto:.2f}  detectado {detectado}")
    acertos = sum(r[4] >= gabarito.IOU_MIN for r in resultado)
    print(f"{acertos}/{len(resultado)} fotos com IoU >= {gabarito.IOU_MIN}")
    if not gabarito.ler_gabarito()["conferido"]:
        print("Atenção: o gabarito ainda não foi conferido por uma pessoa.")
    if args.imagens:
        gravar_imagens(resultado, args.imagens)
        print(f"Imagens em {args.imagens} (gabarito em verde, detecção em vermelho)")


if __name__ == "__main__":
    main()
