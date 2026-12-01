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


def analisar_posicionamento(client, foto, com_fratura):
    """Etapa 1: descreve o posicionamento visto na foto (e escolhe a fratura, se ativada).

    :param client: Cliente Gemini.
    :param foto: ``Part`` com a foto recortada.
    :param com_fratura: Se o modelo deve planejar uma fratura aleatória.
    :return: Texto da análise, usado na etapa 2 e gravado como gabarito.
    """
    prompt_etapa_1 = prompts.montar_prompt_etapa_1(com_fratura)

    def etapa_1(modelo):
        """Chama um modelo de texto e devolve a análise; falha se vier vazia."""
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


def gerar_imagem(client, foto, analise_anatomica, com_fratura):
    """Etapa 2: converte a foto em radiografia seguindo a análise da etapa 1.

    :return: Bytes da imagem devolvida pelo modelo (PNG ou JPEG).
    """
    prompt_etapa_2 = prompts.montar_prompt_etapa_2(analise_anatomica, com_fratura)

    def etapa_2(modelo):
        """Chama um modelo de imagem e devolve os bytes; falha se não vier imagem."""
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
    caminho_foto, caminho_saida, com_fratura=False, mime_type="image/png"
):
    """
    Gera uma radiografia digital a partir da foto recortada do colimador.

    - com_fratura=False: anatomia óssea íntegra (mantendo erros de posicionamento do aluno).
    - com_fratura=True: fratura aleatória clinicamente plausível em um dos ossos visíveis.

    Salva a imagem em caminho_saida e devolve o texto da análise (gabarito).
    Lança exceção em caso de falha.
    """
    client = cliente.criar_cliente()

    with open(caminho_foto, "rb") as f:
        foto = genai_types.Part.from_bytes(data=f.read(), mime_type=mime_type)

    analise_anatomica = analisar_posicionamento(client, foto, com_fratura)
    logger.info("Análise (fratura=%s):\n%s", com_fratura, analise_anatomica)

    dados_imagem = gerar_imagem(client, foto, analise_anatomica, com_fratura)

    # Converte para PNG (o modelo pode devolver JPEG) e salva
    Image.open(io.BytesIO(dados_imagem)).convert("RGB").save(caminho_saida, "PNG")
    logger.info("Radiografia salva em: %s", caminho_saida)
    return analise_anatomica
