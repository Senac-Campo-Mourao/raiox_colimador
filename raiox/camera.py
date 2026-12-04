"""Abertura da câmera, independente da interface."""

import logging
import sys
import time

import cv2

from raiox import config, preferencias

logger = logging.getLogger(__name__)

ESTADO_OK = "ok"
ESTADO_IMAGEM_PRETA = "imagem_preta"
ESTADO_NAO_ENCONTRADA = "nao_encontrada"

BRILHO_MIN_IMAGEM = 5  # brilho médio abaixo disso conta como imagem preta


# Nomes usados no diagnóstico (--testar-camera) para passar o backend a outro processo.
BACKENDS_POR_NOME = {"msmf": cv2.CAP_MSMF, "dshow": cv2.CAP_DSHOW, "padrao": None}


def _nome_backend(backend):
    """Nome legível do backend do OpenCV, para o log."""
    nomes = {cv2.CAP_DSHOW: "DirectShow", cv2.CAP_MSMF: "Media Foundation"}
    return "padrão" if backend is None else nomes.get(backend, str(backend))


def _criar_captura(indice, backend, resolucao=None):
    """
    Abre a câmera e aplica as configurações.

    :param resolucao: ``(largura, altura)`` a pedir à câmera. ``None`` usa
        ``config.CAMERA_RESOLUCAO``; se esta também for ``None``, fica a resolução do driver
        (pedir outra reinicia a transmissão e, com alguns drivers no Windows, trava a leitura).
    :return: O ``VideoCapture`` aberto, ou ``None``.
    """
    nome = f"Câmera {indice} ({_nome_backend(backend)})"
    logger.info("%s: abrindo...", nome)
    cap = cv2.VideoCapture(indice, backend) if backend is not None else cv2.VideoCapture(indice)
    if not cap.isOpened():
        cap.release()
        return None
    if not sys.platform.startswith("win"):
        cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, config.CAMERA_LIMITE_LEITURA_MS)
    if config.CAMERA_FORCAR_MJPG:
        logger.info("%s: pedindo o formato MJPG...", nome)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    resolucao = resolucao or config.CAMERA_RESOLUCAO
    if resolucao:
        logger.info("%s: pedindo a resolução %dx%d...", nome, *resolucao)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, resolucao[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, resolucao[1])
    logger.info("%s: aberta; lendo a primeira imagem...", nome)
    return cap


def _tentar_abrir(indice, backend, resolucao=None):
    """
    Abre a câmera e espera ela 'acordar' (as primeiras imagens costumam vir pretas ou falhar).

    Espera até ``config.CAMERA_LEITURAS_ESPERA`` leituras, com
    ``config.CAMERA_INTERVALO_ESPERA_S`` segundos entre elas (cerca de 3 s no total): no
    Windows, várias webcams demoram mais de 1 s para mandar a primeira imagem. A espera
    nunca passa de ``config.CAMERA_ESPERA_MAX_S``, mesmo que cada leitura demore.

    :return: Tupla ``(cap, enviando_imagem)``; ``cap`` é ``None`` se a câmera não abriu.
    """
    nome = f"Câmera {indice} ({_nome_backend(backend)})"
    cap = _criar_captura(indice, backend, resolucao)
    if cap is None:
        logger.info("%s: não abriu", nome)
        return None, False

    falhas = 0
    brilho = None
    limite = time.monotonic() + config.CAMERA_ESPERA_MAX_S
    for _ in range(config.CAMERA_LEITURAS_ESPERA):
        if time.monotonic() > limite:
            logger.info("%s: passou de %.0f s sem imagem", nome, config.CAMERA_ESPERA_MAX_S)
            break
        ret, frame = cap.read()
        if ret and frame is not None:
            brilho = float(frame.mean())
            if brilho > BRILHO_MIN_IMAGEM:
                altura, largura = frame.shape[:2]
                logger.info("%s: enviando imagem (%dx%d)", nome, largura, altura)
                return cap, True
        else:
            falhas += 1
        time.sleep(config.CAMERA_INTERVALO_ESPERA_S)

    if brilho is None:
        logger.info("%s: abriu, mas nenhuma leitura deu certo", nome)
    else:
        logger.info(
            "%s: abriu, mas só imagem preta (brilho %.1f; %d leituras falharam)",
            nome,
            brilho,
            falhas,
        )
    return cap, False


def _backends():
    """
    Backends do OpenCV a tentar, em ordem.

    No Windows, primeiro o Media Foundation (o padrão do Windows 10 e 11) e depois o
    DirectShow, que trava com alguns drivers.
    """
    return [cv2.CAP_MSMF, cv2.CAP_DSHOW] if sys.platform.startswith("win") else [None]


def indice_preferido():
    """
    Retorna o índice da câmera escolhida pelo usuário (guardado nas preferências) ou, se não
    houver escolha válida, ``config.CAMERA_INDICE``.
    """
    indice = preferencias.ler_preferencias().get("camera_indice")
    if isinstance(indice, int) and not isinstance(indice, bool) and indice >= 0:
        return indice
    return config.CAMERA_INDICE


def abrir_camera(indice=None):
    """Procura uma câmera que esteja enviando imagem.

    Tenta primeiro ``indice`` (ou ``config.CAMERA_INDICE``) e depois os outros índices até
    ``config.CAMERAS_MAX_BUSCA``. No Windows, tenta também os backends DirectShow e Media
    Foundation.

    Uma câmera que abre mas só manda imagem preta é liberada na hora, porque no Windows a
    mesma câmera não abre duas vezes e prendê-la impediria as outras tentativas. Nela, não se
    tenta outro backend: o DirectShow trava com alguns drivers (visto no Windows 10 com o
    ``--testar-camera``). Se nenhuma câmera mandar imagem, a primeira dessas é reaberta e
    devolvida.

    :param indice: Índice da câmera a tentar primeiro.
    :return: Tupla ``(cap, estado)``. ``estado`` é ``ESTADO_OK``; ``ESTADO_IMAGEM_PRETA``
        quando a câmera abriu mas só envia imagem preta (``cap`` é essa câmera); ou
        ``ESTADO_NAO_ENCONTRADA`` (``cap`` é ``None``).
    """
    primeiro = config.CAMERA_INDICE if indice is None else indice
    indices = [primeiro] + [i for i in range(config.CAMERAS_MAX_BUSCA) if i != primeiro]

    reserva = None  # (indice, backend) da primeira câmera que abriu mas só mandou imagem preta
    for indice_atual in indices:
        for backend in _backends():
            cap, enviando = _tentar_abrir(indice_atual, backend)
            if cap is None:
                continue
            if enviando:
                return cap, ESTADO_OK
            cap.release()
            if reserva is None:
                reserva = (indice_atual, backend)
            # A câmera existe e abriu: a imagem preta vem da cena (tampa, sala escura), não do
            # backend. Não tenta outro backend nela, porque o DirectShow trava com alguns drivers.
            break

    if reserva is not None:
        cap = _criar_captura(*reserva)
        if cap is not None:
            logger.warning(
                "Nenhuma câmera enviou imagem; usando a câmera %d mesmo assim", reserva[0]
            )
            return cap, ESTADO_IMAGEM_PRETA
    logger.warning("Nenhuma câmera encontrada")
    return None, ESTADO_NAO_ENCONTRADA


def listar_cameras():
    """
    Procura as câmeras que estão enviando imagem, para o usuário escolher uma.

    A câmera em uso deve ser liberada antes: no Windows, a mesma câmera não abre duas vezes.

    :return: Lista de ``(indice, quadro)``, com um quadro de cada câmera encontrada.
    """
    encontradas = []
    for indice in range(config.CAMERAS_MAX_BUSCA):
        for backend in _backends():
            cap, enviando = _tentar_abrir(indice, backend)
            if cap is None:
                continue
            ok, quadro = cap.read() if enviando else (False, None)
            cap.release()
            if ok and quadro is not None:
                encontradas.append((indice, quadro))
            break  # abriu por este backend: não tenta outro (o DirectShow pode travar)
    return encontradas


def sondar(indice, nome_backend, resolucao=None):
    """
    Tenta uma combinação de câmera, backend e resolução e descreve o resultado.

    Usada pelo ``--testar-camera``, que roda cada sondagem num processo separado com tempo
    limite: se o OpenCV travar, só esse processo é encerrado.

    :param indice: Índice da câmera.
    :param nome_backend: Chave de ``BACKENDS_POR_NOME``.
    :param resolucao: ``(largura, altura)`` a pedir, ou ``None`` para a do driver.
    :return: Dicionário com ``abriu``, ``imagem``, ``largura``, ``altura`` e ``segundos``.
    """
    inicio = time.monotonic()
    cap, enviando = _tentar_abrir(indice, BACKENDS_POR_NOME[nome_backend], resolucao)
    resultado = {"abriu": cap is not None, "imagem": enviando, "largura": 0, "altura": 0}
    if cap is not None:
        resultado["largura"] = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        resultado["altura"] = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
    resultado["segundos"] = round(time.monotonic() - inicio, 1)
    return resultado
