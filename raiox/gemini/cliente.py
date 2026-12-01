"""Cliente Gemini: chave, criação do cliente, modelos reserva e leitura das respostas."""

import base64
import logging
import os
import time

from raiox import config

try:
    from google import genai
    from google.genai import types as genai_types

    GENAI_OK = True
except ImportError:
    GENAI_OK = False

logger = logging.getLogger(__name__)


def obter_chave_gemini():
    """
    Retorna a chave da variável GEMINI_API_KEY ou de um arquivo de texto da pasta da chave
    (aceita gemini_key.txt, gemini-key.txt, gemini-key.txt.txt etc.). Só a primeira palavra da
    primeira linha não vazia é usada, então textos extras no arquivo não atrapalham.
    """
    chave = os.environ.get("GEMINI_API_KEY", "").strip()
    if chave:
        return chave
    try:
        pasta = config.CAMINHO_CHAVE.parent
        candidatos = [config.CAMINHO_CHAVE] + sorted(pasta.glob("gemini*key*.txt*"))
        for arquivo in candidatos:
            if arquivo.is_file():
                for linha in arquivo.read_text(encoding="utf-8-sig").splitlines():
                    if linha.strip():
                        return linha.split()[0]
    except (OSError, UnicodeDecodeError):
        pass
    return ""


def salvar_chave(texto):
    """
    Grava a chave do Gemini em ``config.CAMINHO_CHAVE``, criando a pasta se preciso.

    :param texto: Texto digitado pelo usuário. Espaços nas pontas são ignorados.
    :return: A chave gravada.
    :raises ValueError: Se o texto estiver vazio ou tiver espaços no meio.
    :raises OSError: Se o arquivo não puder ser gravado.
    """
    chave = (texto or "").strip()
    if not chave:
        raise ValueError("A chave está vazia.")
    if len(chave.split()) > 1:
        raise ValueError("A chave não pode ter espaços. Cole só a chave copiada do AI Studio.")
    config.CAMINHO_CHAVE.parent.mkdir(parents=True, exist_ok=True)
    config.CAMINHO_CHAVE.write_text(chave + "\n", encoding="utf-8")
    logger.info("Chave do Gemini gravada em %s", config.CAMINHO_CHAVE)
    return chave


def gemini_configurado():
    """Retorna True se a biblioteca está instalada e há uma chave configurada."""
    return GENAI_OK and bool(obter_chave_gemini())


def criar_cliente():
    """Cria o cliente Gemini com a chave configurada e o timeout de ``config``."""
    return genai.Client(
        api_key=obter_chave_gemini(),
        http_options=genai_types.HttpOptions(timeout=config.TIMEOUT_GEMINI_MS),
    )


def traduzir_erro(erro):
    """Transforma o erro técnico do Gemini em uma explicação curta."""
    t = str(erro)
    tl = t.lower()
    if "api key not valid" in tl or "api_key_invalid" in tl or "invalid api key" in tl:
        dica = "A chave é inválida. Use o botão CONFIGURAR CHAVE GEMINI para digitá-la de novo."
    elif "permission_denied" in tl or "403" in t:
        dica = (
            "Sem permissão. A chave pode estar desativada, restrita ou apagada: "
            "crie outra no AI Studio."
        )
    elif "resource_exhausted" in tl or "429" in t or "quota" in tl:
        dica = (
            "Limite de uso ou cota atingido. Aguarde um pouco ou verifique o "
            "plano/faturamento no AI Studio."
        )
    elif "not_found" in tl or "404" in t:
        dica = "Modelo não encontrado para esta chave."
    elif "unavailable" in tl or "503" in t or "overloaded" in tl:
        dica = "Serviço sobrecarregado no momento. Tente de novo em instantes."
    else:
        dica = ""
    return (dica + "\n" if dica else "") + t[:400]


def com_reserva(modelos, chamada):
    """Executa ``chamada(modelo)`` para cada modelo da lista até um funcionar.

    Em caso de sobrecarga (503), repete o mesmo modelo uma vez após 4 segundos.

    :param modelos: Nomes dos modelos, em ordem de preferência.
    :param chamada: Função que recebe o nome do modelo e retorna o resultado.
    :return: O resultado da primeira chamada bem-sucedida.
    :raises RuntimeError: Se todos falharem, com o último erro traduzido.
    """
    ultimo = None
    for modelo in modelos:
        for tentativa in range(2):
            try:
                return chamada(modelo)
            # Amplo de propósito: qualquer falha de um modelo (erro da API, rede, timeout,
            # resposta inválida) deve levar ao próximo modelo da lista.
            except Exception as erro:
                ultimo = erro
                texto = str(erro).lower()
                logger.warning("Gemini %s falhou: %s", modelo, erro)
                if tentativa == 0 and (
                    "503" in texto or "unavailable" in texto or "overloaded" in texto
                ):
                    time.sleep(4)
                    continue
                break
    raise RuntimeError(traduzir_erro(ultimo))


def bytes_da_imagem(resposta):
    """Procura a imagem devolvida pelo modelo; retorna bytes ou None."""
    for candidato in resposta.candidates or []:
        conteudo = getattr(candidato, "content", None)
        for parte in getattr(conteudo, "parts", None) or []:
            inline = getattr(parte, "inline_data", None)
            if inline is not None and inline.data:
                dados = inline.data
                return base64.b64decode(dados) if isinstance(dados, str) else dados
    return None


def texto_da_resposta(resposta):
    """Retorna o texto da resposta, ou texto vazio se ela não tiver texto legível."""
    try:
        return (resposta.text or "").strip()
    except (AttributeError, TypeError, ValueError):
        return ""
