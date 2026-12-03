"""Pipeline de geração da radiografia simulada em duas etapas (análise e imagem)."""

import io
import logging

from PIL import Image

from raiox import config
from raiox.gemini import cliente, prompts

try:
    from google.genai import types as genai_types
except ImportError:
    genai_types = None

logger = logging.getLogger(__name__)

ETAPA_ANALISE = "Etapa 1 de 2: analisando o posicionamento"
ETAPA_IMAGEM = "Etapa 2 de 2: gerando a imagem"


def _avisar(ao_progresso, etapa, modelo, modelos):
    """Avisa a etapa atual, indicando quando um modelo reserva está em uso.

    :param ao_progresso: Função que recebe o texto da etapa, ou None.
    :param etapa: Texto da etapa (``ETAPA_ANALISE`` ou ``ETAPA_IMAGEM``).
    :param modelo: Modelo que vai ser chamado agora.
    :param modelos: Lista de modelos da etapa; o primeiro é o principal.
    """
    if ao_progresso is None:
        return
    texto = etapa if modelo == modelos[0] else f"{etapa} (modelo reserva: {modelo})"
    ao_progresso(texto)


def analisar_posicionamento(client, foto, com_fratura, ao_progresso=None):
    """Etapa 1: descreve o posicionamento visto na foto (e escolhe a fratura, se ativada).

    :param client: Cliente Gemini.
    :param foto: ``Part`` com a foto inteira da câmera (ou o recorte, se não houver a inteira).
    :param com_fratura: Se o modelo deve planejar uma fratura aleatória.
    :param ao_progresso: Função chamada com o texto da etapa antes de cada modelo.
    :return: Texto da análise, usado na etapa 2 e gravado como gabarito.
    """
    prompt_etapa_1 = prompts.montar_prompt_etapa_1(com_fratura)

    def etapa_1(modelo):
        """Chama um modelo de texto e devolve a análise; falha se vier vazia."""
        _avisar(ao_progresso, ETAPA_ANALISE, modelo, config.MODELOS_VISAO)
        resposta = client.models.generate_content(
            model=modelo,
            contents=[prompt_etapa_1, foto],
            config=genai_types.GenerateContentConfig(
                system_instruction=prompts.SISTEMA_ETAPA_1,
                max_output_tokens=8192,
                temperature=0.4,
            ),
        )
        texto = cliente.texto_da_resposta(resposta)
        if not texto:
            raise RuntimeError("O modelo não devolveu a análise da etapa 1.")
        return texto

    return cliente.com_reserva(config.MODELOS_VISAO, etapa_1)


def gerar_imagem(client, foto, analise_anatomica, com_fratura, ao_progresso=None):
    """Etapa 2: converte a foto em radiografia seguindo a análise da etapa 1.

    :param ao_progresso: Função chamada com o texto da etapa antes de cada modelo.
    :return: Bytes da imagem devolvida pelo modelo (PNG ou JPEG).
    """
    prompt_etapa_2 = prompts.montar_prompt_etapa_2(analise_anatomica, com_fratura)

    def etapa_2(modelo):
        """Chama um modelo de imagem e devolve os bytes; falha se não vier imagem."""
        _avisar(ao_progresso, ETAPA_IMAGEM, modelo, config.MODELOS_IMAGEM)
        resposta = client.models.generate_content(
            model=modelo,
            contents=[prompt_etapa_2, foto],
            config=genai_types.GenerateContentConfig(
                temperature=0.45 if com_fratura else 0.35,
                top_p=0.95,
                response_modalities=["TEXT", "IMAGE"],
            ),
        )
        dados = cliente.bytes_da_imagem(resposta)
        if not dados:
            motivo = cliente.texto_da_resposta(resposta)
            raise RuntimeError(
                "O modelo não devolveu imagem." + (f" Resposta: {motivo[:300]}" if motivo else "")
            )
        return dados

    return cliente.com_reserva(config.MODELOS_IMAGEM, etapa_2)


def gerar_radiografia_simulada(
    caminho_foto,
    caminho_saida,
    com_fratura=False,
    mime_type="image/png",
    ao_progresso=None,
    foto_inteira=None,
):
    """
    Gera uma radiografia digital a partir das fotos do colimador.

    A etapa 1 (análise) recebe ``foto_inteira``: a foto inteira da câmera, para ver o campo de
    luz no contexto (centralização, colimação, o que está fora). A etapa 2 (imagem) recebe só o
    recorte do campo (``caminho_foto``). Sem ``foto_inteira``, as duas etapas usam o recorte.

    - com_fratura=False: anatomia óssea íntegra (mantendo erros de posicionamento do aluno).
    - com_fratura=True: fratura aleatória clinicamente plausível em um dos ossos visíveis.

    Salva a imagem em caminho_saida e devolve o texto da análise (gabarito).
    Lança exceção em caso de falha.

    ``ao_progresso(texto)``, se informado, é chamado na thread de geração a cada etapa
    (e a cada troca de modelo). Não pode tocar na interface: deve só repassar o texto.
    """
    client = cliente.criar_cliente()

    with open(caminho_foto, "rb") as f:
        foto = genai_types.Part.from_bytes(data=f.read(), mime_type=mime_type)
    foto_etapa_1 = foto
    if foto_inteira is not None:
        foto_etapa_1 = genai_types.Part.from_bytes(data=foto_inteira, mime_type="image/jpeg")
    logger.info(
        "Etapa 1 com a %s", "foto inteira" if foto_inteira is not None else "foto recortada"
    )

    analise_anatomica = analisar_posicionamento(client, foto_etapa_1, com_fratura, ao_progresso)
    logger.info("Análise (fratura=%s):\n%s", com_fratura, analise_anatomica)

    dados_imagem = gerar_imagem(client, foto, analise_anatomica, com_fratura, ao_progresso)

    # Converte para PNG (o modelo pode devolver JPEG) e salva
    Image.open(io.BytesIO(dados_imagem)).convert("RGB").save(caminho_saida, "PNG")
    logger.info("Radiografia salva em: %s", caminho_saida)
    return analise_anatomica
