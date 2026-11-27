import base64
import io
import os
import queue
import re
import subprocess
import sys
import threading
import time
import traceback
import unicodedata
import tkinter as tk
from tkinter import messagebox
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageTk

# Requisitos: pip install opencv-python numpy pillow google-genai
# A chave do Gemini fica no arquivo gemini_key.txt (ou na variável GEMINI_API_KEY).
# Para testar a conexão sem abrir a câmera:  python raiox_colimador.py --testar
try:
    from google import genai
    from google.genai import types as genai_types
    GENAI_OK = True
except ImportError:
    GENAI_OK = False

# ----------------------------------------------------------------------
# Configurações
# ----------------------------------------------------------------------
PASTA_BASE = Path(__file__).resolve().parent / "exames"
FORMATO_DATA_HORA = "%d/%m/%Y %H:%M"
FORMATO_NASCIMENTO = "%d/%m/%Y"
INTERVALO_VIDEO_MS = 20
CAMERA_INDICE = 0   # troque para 1 ou 2 se o programa abrir a câmera errada

# A chave do Gemini é lida da variável GEMINI_API_KEY ou, se não existir,
# do arquivo gemini_key.txt (só a chave, numa linha) na pasta do programa.
CAMINHO_CHAVE = Path(__file__).resolve().parent / "gemini_key.txt"

# Modelos usados no pipeline. Se o primeiro falhar, tenta o seguinte.
MODELOS_VISAO = ["gemini-2.5-flash", "gemini-flash-latest"]            # etapa 1: análise (texto)
MODELOS_IMAGEM = ["gemini-2.5-flash-image", "gemini-3-pro-image-preview"]  # etapa 2: gera a imagem
TIMEOUT_GEMINI_MS = 180000

# Colimação (campo de luz)
FATOR_LIMIAR_COLIMACAO = 0.80   # aumente se o recorte pegar coisas além do campo
AREA_MIN_COLIMACAO = 0.02       # fração mínima da imagem
AREA_MAX_COLIMACAO = 0.85       # fração máxima da imagem
MARGEM_COLIMACAO = 0.015        # corta um pouco da borda difusa da luz
CORTE_SEM_ESPELHO = True        # a tela é espelhada; o recorte enviado sai na orientação real da câmera
MOSTRAR_RETANGULO_COLIMACAO = True

# Verificação da imagem (ajuste conforme a sua câmera/iluminação)
BRILHO_MIN = 40       # média de cinza do recorte (0-255)
BRILHO_MAX = 225
NITIDEZ_MIN = 25.0    # variância do Laplaciano (menor = mais borrado)

# Área máxima de exibição do resultado
LARGURA_MAX_PAINEL = 620
ALTURA_MAX_PAINEL = 720

LISTA_EXAMES = [
    # Torax e Aparelho Respiratorio
    "TORAX PA",
    "TORAX PERFIL",
    "COSTELAS / HEMITORAX",
    "ESTERNO",
    "CORACAO E GRANDES VASOS",

    # Coluna Vertebral
    "COLUNA CERVICAL",
    "COLUNA CERVICAL DINAMICA",
    "COLUNA DORSAL (TORACICA)",
    "COLUNA LOMBAR",
    "COLUNA LOMBO-SACRA",
    "COLUNA LOMBAR DINAMICA",
    "REGIAO SACRO-COXIGEA",
    "COLUNA TOTAL (ESCOLIOSE)",

    # Cranio e Face
    "CRANIO",
    "SEIOS DA FACE",
    "CAVUM / ADENOIDES",
    "OSSOS DA FACE",
    "MAXILAR",
    "MANDIBULA",
    "ARCADA ZIGOMATICA",
    "ARTICULACAO TEMPOROMANDIBULAR (ATM)",
    "SELA TURCICA",
    "ORBITAS",
    "MASTOIDES",

    # Membros Superiores
    "MEMBRO SUPERIOR ESQ",
    "MEMBRO SUPERIOR DIR",
    "OMBRO ESQ",
    "OMBRO DIR",
    "ARTICULACAO ACROMIOCLAVICULAR ESQ",
    "ARTICULACAO ACROMIOCLAVICULAR DIR",
    "ESCAPULA ESQ",
    "ESCAPULA DIR",
    "CLAVICULA ESQ",
    "CLAVICULA DIR",
    "BRACO ESQ",
    "BRACO DIR",
    "COTOVELO ESQ",
    "COTOVELO DIR",
    "ANTEBRACO ESQ",
    "ANTEBRACO DIR",
    "PUNHO ESQ",
    "PUNHO DIR",
    "MAO ESQ",
    "MAO DIR",
    "DEDOS DA MAO ESQ",
    "DEDOS DA MAO DIR",
    "MAOS E PUNHOS (IDADE OSSEA)",

    # Membros Inferiores
    "MEMBRO INFERIOR ESQ",
    "MEMBRO INFERIOR DIR",
    "BACIA",
    "ARTICULACAO COXOFEMORAL (QUADRIL) ESQ",
    "ARTICULACAO COXOFEMORAL (QUADRIL) DIR",
    "ARTICULACOES SACROILIACAS",
    "COXA (FEMUR) ESQ",
    "COXA (FEMUR) DIR",
    "JOELHO ESQ",
    "JOELHO DIR",
    "PATELA ESQ",
    "PATELA DIR",
    "PERNA (TIBIA E FIBULA) ESQ",
    "PERNA (TIBIA E FIBULA) DIR",
    "TORNOZELO ESQ",
    "TORNOZELO DIR",
    "PE ESQ",
    "PE DIR",
    "CALCANEO ESQ",
    "CALCANEO DIR",
    "ESCANOMETRIA MMII",

    # Abdomen e Pelve
    "ABDOMEN SIMPLES",
    "ABDOMEN AGUDO",
    "VIAS URINARIAS / RENAL",
]


# ----------------------------------------------------------------------
# Funções auxiliares
# ----------------------------------------------------------------------
def remover_acentos(texto):
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


def limpar_nome(texto):
    """Gera um nome seguro para usar em pasta/arquivo."""
    texto = remover_acentos(texto)
    texto = re.sub(r"[^\w\- ]", "", texto).strip().replace(" ", "_")
    return texto or "paciente"


def data_nascimento_valida(texto):
    """Campo vazio é aceito; se preenchido, precisa estar em dd/mm/aaaa."""
    if not texto.strip():
        return True
    try:
        data = datetime.strptime(texto.strip(), FORMATO_NASCIMENTO)
        return data <= datetime.now()
    except ValueError:
        return False


def abrir_pasta(caminho):
    """Abre a pasta no explorador de arquivos do sistema."""
    caminho = str(caminho)
    if sys.platform.startswith("win"):
        os.startfile(caminho)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", caminho])
    else:
        subprocess.Popen(["xdg-open", caminho])


def ajustar_ao_painel(imagem):
    """Reduz a imagem (se necessário) para caber no painel de exibição."""
    h, w = imagem.shape[:2]
    escala = min(LARGURA_MAX_PAINEL / w, ALTURA_MAX_PAINEL / h, 1.0)
    if escala < 1.0:
        imagem = cv2.resize(imagem, (int(w * escala), int(h * escala)), interpolation=cv2.INTER_AREA)
    return imagem


# ----------------------------------------------------------------------
# Colimação: detecta e recorta o campo de luz do colimador
# ----------------------------------------------------------------------
def detectar_colimacao(frame):
    """Retorna (x, y, w, h) do campo de luz do colimador ou None se não achar."""
    h, w = frame.shape[:2]
    cinza = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    cinza = cv2.GaussianBlur(cinza, (0, 0), 3)

    p99 = float(np.percentile(cinza, 99))
    if p99 < 90:  # sem luz de campo acesa
        return None

    _, binaria = cv2.threshold(cinza, int(p99 * FATOR_LIMIAR_COLIMACAO), 255, cv2.THRESH_BINARY)

    # fecha buracos escuros dentro do campo (cabelo, sombra da janela, etc.)
    k = max(15, int(min(h, w) * 0.06)) | 1
    binaria = cv2.morphologyEx(binaria, cv2.MORPH_CLOSE,
                               cv2.getStructuringElement(cv2.MORPH_RECT, (k, k)))
    # remove manchas pequenas
    binaria = cv2.morphologyEx(binaria, cv2.MORPH_OPEN,
                               cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7)))

    contornos, _ = cv2.findContours(binaria, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contornos:
        return None

    maior = max(contornos, key=cv2.contourArea)
    fracao = cv2.contourArea(maior) / float(h * w)
    if not (AREA_MIN_COLIMACAO <= fracao <= AREA_MAX_COLIMACAO):
        return None

    x, y, cw, ch = cv2.boundingRect(maior)
    m = int(min(cw, ch) * MARGEM_COLIMACAO)
    return (x + m, y + m, max(1, cw - 2 * m), max(1, ch - 2 * m))


def recortar(frame, rect):
    x, y, w, h = rect
    return frame[y:y + h, x:x + w].copy()


# ----------------------------------------------------------------------
# Etapas do pipeline: verificação e ajuste da fotografia
# ----------------------------------------------------------------------
def verificar_imagem(frame, rect):
    """
    Verifica se a fotografia está adequada.
    Retorna (erro_fatal, avisos): erro_fatal impede o prosseguimento;
    avisos permitem continuar se o usuário quiser.
    """
    if rect is None:
        return "O campo de luz do colimador não foi detectado.", []

    avisos = []
    corte = recortar(frame, rect)
    cinza = cv2.cvtColor(corte, cv2.COLOR_BGR2GRAY)

    brilho = float(cinza.mean())
    if brilho < BRILHO_MIN:
        avisos.append(f"Imagem muito escura (brilho {brilho:.0f}).")
    elif brilho > BRILHO_MAX:
        avisos.append(f"Imagem muito clara/estourada (brilho {brilho:.0f}).")

    nitidez = float(cv2.Laplacian(cinza, cv2.CV_64F).var())
    if nitidez < NITIDEZ_MIN:
        avisos.append(f"Imagem possivelmente desfocada (nitidez {nitidez:.0f}).")

    return None, avisos


def ajustar_foto(frame):
    """Ajusta iluminação e qualidade: gama para equilibrar o brilho, CLAHE na luminância e leve redução de ruído."""
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)

    media = float(np.clip(l.mean(), 1.0, 254.0)) / 255.0
    gama = float(np.clip(np.log(0.5) / np.log(media), 0.6, 1.6))
    lut = np.array([((i / 255.0) ** gama) * 255.0 for i in range(256)]).astype(np.uint8)
    l = cv2.LUT(l, lut)

    l = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
    ajustada = cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)
    return cv2.fastNlMeansDenoisingColored(ajustada, None, 3, 3, 7, 21)


# ----------------------------------------------------------------------
# Geração da radiografia (2 etapas, Gemini)
# ----------------------------------------------------------------------
def obter_chave_gemini():
    """
    Retorna a chave da variável GEMINI_API_KEY ou de um arquivo de texto da pasta do programa
    (aceita gemini_key.txt, gemini-key.txt, gemini-key.txt.txt etc.). Só a primeira palavra da
    primeira linha não vazia é usada, então textos extras no arquivo não atrapalham.
    """
    chave = os.environ.get("GEMINI_API_KEY", "").strip()
    if chave:
        return chave
    try:
        pasta = Path(__file__).resolve().parent
        candidatos = [CAMINHO_CHAVE] + sorted(pasta.glob("gemini*key*.txt*"))
        for arquivo in candidatos:
            if arquivo.is_file():
                for linha in arquivo.read_text(encoding="utf-8-sig").splitlines():
                    if linha.strip():
                        return linha.split()[0]
    except (OSError, UnicodeDecodeError):
        pass
    return ""


def gemini_configurado():
    return GENAI_OK and bool(obter_chave_gemini())


def _criar_cliente():
    return genai.Client(
        api_key=obter_chave_gemini(),
        http_options=genai_types.HttpOptions(timeout=TIMEOUT_GEMINI_MS),
    )


def traduzir_erro(erro):
    """Transforma o erro técnico do Gemini em uma explicação curta."""
    t = str(erro)
    tl = t.lower()
    if "api key not valid" in tl or "api_key_invalid" in tl or "invalid api key" in tl:
        dica = "A chave é inválida. Confira o arquivo gemini_key.txt (só a chave, sem texto extra)."
    elif "permission_denied" in tl or "403" in t:
        dica = "Sem permissão. A chave pode estar desativada, restrita ou apagada: crie outra no AI Studio."
    elif "resource_exhausted" in tl or "429" in t or "quota" in tl:
        dica = "Limite de uso ou cota atingido. Aguarde um pouco ou verifique o plano/faturamento no AI Studio."
    elif "not_found" in tl or "404" in t:
        dica = "Modelo não encontrado para esta chave."
    elif "unavailable" in tl or "503" in t or "overloaded" in tl:
        dica = "Serviço sobrecarregado no momento. Tente de novo em instantes."
    else:
        dica = ""
    return (dica + "\n" if dica else "") + t[:400]


def _com_reserva(modelos, chamada):
    """Executa chamada(modelo) para cada modelo da lista até um funcionar (1 repetição em caso de sobrecarga)."""
    ultimo = None
    for modelo in modelos:
        for tentativa in range(2):
            try:
                return chamada(modelo)
            except Exception as erro:
                ultimo = erro
                texto = str(erro).lower()
                print(f"[Gemini] {modelo} falhou: {erro}")
                if tentativa == 0 and ("503" in texto or "unavailable" in texto or "overloaded" in texto):
                    time.sleep(4)
                    continue
                break
    raise RuntimeError(traduzir_erro(ultimo))


def _bytes_da_imagem(resposta):
    """Procura a imagem devolvida pelo modelo; retorna bytes ou None."""
    for candidato in (resposta.candidates or []):
        conteudo = getattr(candidato, "content", None)
        for parte in (getattr(conteudo, "parts", None) or []):
            inline = getattr(parte, "inline_data", None)
            if inline is not None and inline.data:
                dados = inline.data
                return base64.b64decode(dados) if isinstance(dados, str) else dados
    return None


def _texto_da_resposta(resposta):
    try:
        return (resposta.text or "").strip()
    except Exception:
        return ""


def gerar_radiografia_simulada(caminho_foto, caminho_saida, com_fratura=False, mime_type="image/png"):
    """
    Gera uma radiografia digital a partir da foto recortada do colimador.

    - com_fratura=False: anatomia óssea íntegra (mantendo erros de posicionamento do aluno).
    - com_fratura=True: fratura aleatória clinicamente plausível em um dos ossos visíveis.

    Salva a imagem em caminho_saida e devolve o texto da análise (gabarito).
    Lança exceção em caso de falha.
    """
    client = _criar_cliente()

    with open(caminho_foto, "rb") as f:
        foto = genai_types.Part.from_bytes(data=f.read(), mime_type=mime_type)

    # ==================================================================
    # ETAPA 1: Análise anatômica + planejamento de fratura (se ativado)
    # ==================================================================
    if com_fratura:
        instrucao_fratura_etapa1 = """
PATHOLOGY_MODE: RANDOM_FRACTURE
TARGET_FRACTURE_BONE: [pick ONE specific bone visible in the light field, e.g., "shaft of the 5th metatarsal" or "distal radius"]
FRACTURE_TYPE_AND_APPEARANCE: [choose a realistic clinical fracture type for that bone—e.g., transverse, oblique, spiral, comminuted, or hairline fracture—and describe exact cortical bone disruption, dark radiolucent fracture line, and slight fragment displacement/angulation]"""
    else:
        instrucao_fratura_etapa1 = """
PATHOLOGY_MODE: NORMAL_INTACT_BONES
FRACTURE_TYPE_AND_APPEARANCE: none (all bones completely intact with continuous smooth cortical borders)"""

    prompt_etapa_1 = f"""Analyze the exact positioning inside this collimated field and output strictly in this format:

BODY_PART_AND_SIDE: [exact anatomy and side, e.g., right foot dorsal view, left wrist]
ACTUAL_PROJECTION_AND_ROTATION: [exact angle/rotation visible—e.g., "medial oblique rotation (~30 degrees), NOT true AP", or "tilted laterally"]
BONE_OVERLAP_AND_GEOMETRY: [describe how bones overlap due to this angle—e.g., "3rd to 5th metatarsals partially superimposed, lateral border lifted, big toe on the left side of the frame"]
COLLIMATION_CUTOFFS: [exact borders where anatomy is clipped or centered]
MARKER: [R or L]{instrucao_fratura_etapa1}"""

    sistema_etapa_1 = (
        "You are a strict radiologic positioning evaluator and trauma"
        " radiologist. Analyze the exact geometric orientation, rotation,"
        " and alignment of the body part inside the collimated light field."
        " Do NOT normalize or correct positioning errors—describe the exact"
        " tilt, obliquity, bone overlap, and anatomical orientation visible"
        " in the photo. If PATHOLOGY_MODE is RANDOM_FRACTURE, select a"
        " plausible, specific bone fracture for the visible anatomy."
        " Output strictly the requested keys."
    )

    def etapa_1(modelo):
        resposta = client.models.generate_content(
            model=modelo,
            contents=[prompt_etapa_1, foto],
            config=genai_types.GenerateContentConfig(
                system_instruction=sistema_etapa_1,
                max_output_tokens=8192,
                temperature=0.4,
            ),
        )
        texto = _texto_da_resposta(resposta)
        if not texto:
            raise RuntimeError("O modelo não devolveu a análise da etapa 1.")
        return texto

    analise_anatomica = _com_reserva(MODELOS_VISAO, etapa_1)
    print(f"=== ANÁLISE (Fratura={com_fratura}) ===")
    print(analise_anatomica)

    # ==================================================================
    # ETAPA 2: Geração da radiografia digital
    # ==================================================================
    if com_fratura:
        instrucao_fratura_etapa2 = (
            "- CLINICAL FRACTURE RENDERING: Render the exact fracture"
            " described in TARGET_FRACTURE_BONE and"
            " FRACTURE_TYPE_AND_APPEARANCE. Show a clear, sharp dark"
            " radiolucent fracture line breaking through the bright white"
            " cortical bone wall, realistic trabecular disruption, and slight"
            " anatomical step-off or angulation at the break site. Do NOT draw"
            " circles or arrows pointing to the fracture."
        )
    else:
        instrucao_fratura_etapa2 = (
            "- INTACT SKELETON: Render all bones completely healthy and"
            " intact with smooth, continuous white cortical borders and no"
            " breaks."
        )

    # Os modelos de imagem nem sempre aceitam "system instruction": as regras vão no próprio prompt.
    regras_sistema = """You are a hospital Digital Radiography (DR) flat-panel sensor engine. Convert the input positioning photo into a true, high-contrast diagnostic X-ray radiograph while preserving the EXACT angle, oblique tilt, and left-to-right orientation of the limb.

CRITICAL X-RAY EXPOSURE & CONTRAST RULES:
- PURE BLACK AIR BACKGROUND: Everything outside the outer contour of the human body part MUST be converted to 100% solid pitch-black (#000000). Completely erase the lit beige background, wall, table, and the dark collimator crosshair lines.
- SOLID, HIGH-DENSITY BONES: Render the internal skeleton as opaque, high-contrast bright white and light-gray radiographic bone structures (NOT faint or transparent outlines). Clearly show bright white cortical bone walls, dense trabecular interior mesh, and dark joint spaces.
- SOFT TISSUE ATTENUATION: Convert the skin and flesh around the bones into a uniform, dark charcoal-gray soft-tissue shadow (#1A1A1A to #2E2E2E). Completely erase surface details such as toenails, skin pores, light glare, and shadows.

STRICT POSE & ERROR PRESERVATION:
- Match the EXACT silhouette, oblique rotation, tilt, and left-to-right orientation of the limb in the input photo.
- Do NOT straighten, correct, or mirror the limb. If the foot/hand is rotated obliquely, render the exact radiographic bone superimposition caused by that rotation.
- Place a single crisp white radiographic marker ("R" or "L") in the black background corner. Never add arrows, circles, or text annotations."""

    prompt_etapa_2 = f"""{regras_sistema}

TASK: Convert this collimated positioning photo into a high-contrast, clinical digital radiograph (DR), keeping the EXACT oblique angle, silhouette, and left-to-right orientation of the limb without straightening or mirroring it:

{analise_anatomica}

{instrucao_fratura_etapa2}

CRITICAL: Turn the entire background outside the limb into solid pitch-black (#000000), completely removing the collimator crosshair shadow and lit background. Erase all toenails/fingernails and surface skin lighting, and render the bones inside the limb silhouette as bright, solid, high-contrast white/light-gray X-ray bone structures with authentic cortical borders, trabecular texture, and flat-panel detector grain. Output the image."""

    def etapa_2(modelo):
        resposta = client.models.generate_content(
            model=modelo,
            contents=[prompt_etapa_2, foto],
            config=genai_types.GenerateContentConfig(
                temperature=0.45 if com_fratura else 0.35,
                top_p=0.95,
                response_modalities=["TEXT", "IMAGE"],
            ),
        )
        dados = _bytes_da_imagem(resposta)
        if not dados:
            motivo = _texto_da_resposta(resposta)
            raise RuntimeError("O modelo não devolveu imagem." + (f" Resposta: {motivo[:300]}" if motivo else ""))
        return dados

    dados_imagem = _com_reserva(MODELOS_IMAGEM, etapa_2)

    # Converte para PNG (o modelo pode devolver JPEG) e salva
    Image.open(io.BytesIO(dados_imagem)).convert("RGB").save(caminho_saida, "PNG")
    print(f"Radiografia salva em: {caminho_saida}")
    return analise_anatomica


def testar_conexao():
    """Teste rápido pelo terminal: python raiox_colimador.py --testar"""
    print("Biblioteca google-genai:", "ok" if GENAI_OK else "NÃO INSTALADA (pip install google-genai)")
    chave = obter_chave_gemini()
    print("Chave encontrada:", f"sim ({len(chave)} caracteres)" if chave else "NÃO (crie o gemini_key.txt ao lado do programa)")
    if not (GENAI_OK and chave):
        return
    client = _criar_cliente()
    for rotulo, modelos in (("texto (etapa 1)", MODELOS_VISAO), ("imagem (etapa 2)", MODELOS_IMAGEM)):
        for modelo in modelos:
            try:
                client.models.get(model=modelo)
                print(f"[OK]     {rotulo}: {modelo}")
            except Exception as erro:
                print(f"[FALHOU] {rotulo}: {modelo} -> {traduzir_erro(erro)}")
    try:
        r = client.models.generate_content(model=MODELOS_VISAO[0], contents="Responda apenas com a palavra: ok")
        print("Chamada de teste:", _texto_da_resposta(r)[:40] or "(sem texto)")
    except Exception as erro:
        print("Chamada de teste FALHOU ->", traduzir_erro(erro))


# ----------------------------------------------------------------------
# Aplicação
# ----------------------------------------------------------------------
class SistemaRaioX:
    def __init__(self, root):
        self.root = root
        self.root.title("Captura de Colimador")
        self.root.geometry("950x820")
        self.root.configure(bg="#1e1e1e")

        self.frame_cru = None          # último quadro da câmera (espelhado, sem filtros)
        self.rect_colimacao = None     # (x, y, w, h) suavizado do campo de luz
        self.ultima_pasta = None       # pasta do último exame salvo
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
        self.exames_filtrados = list(LISTA_EXAMES)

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
    def _tentar_abrir(self, indice, backend):
        """Abre a câmera e espera ela 'acordar'. Retorna (cap, enviando_imagem)."""
        cap = cv2.VideoCapture(indice, backend) if backend is not None else cv2.VideoCapture(indice)
        if not cap.isOpened():
            cap.release()
            return None, False

        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        for _ in range(30):  # as primeiras imagens costumam vir pretas
            ret, frame = cap.read()
            if ret and frame is not None and float(frame.mean()) > 5:
                return cap, True
            time.sleep(0.03)
        return cap, False

    def abrir_camera(self):
        backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, None] if sys.platform.startswith("win") else [None]
        indices = [CAMERA_INDICE] + [i for i in range(4) if i != CAMERA_INDICE]

        reserva = None  # câmera que abriu mas só mandou imagem preta
        for indice in indices:
            for backend in backends:
                cap, enviando = self._tentar_abrir(indice, backend)
                if cap is None:
                    continue
                if enviando:
                    if reserva is not None:
                        reserva.release()
                    return cap
                if reserva is None:
                    reserva = cap
                else:
                    cap.release()

        if reserva is not None:
            messagebox.showwarning(
                "Câmera preta",
                "A câmera abriu, mas está enviando imagem preta.\n\n"
                "Verifique: tampa ou chave de privacidade da câmera, se outro programa "
                "(Teams, Zoom, navegador) está usando a câmera, e se há luz no ambiente.",
            )
            return reserva

        messagebox.showerror(
            "Erro de câmera",
            "Não foi possível acessar a câmera.\n"
            "Verifique se ela está conectada e não está sendo usada por outro programa.",
        )
        return None

    # ------------------------------------------------------------------
    # Interface
    # ------------------------------------------------------------------
    def criar_interface(self):
        painel_esq = tk.Frame(self.root, bg="#2b2b2b", padx=20, pady=20, width=300)
        painel_esq.pack(side=tk.LEFT, fill=tk.Y)

        tk.Label(
            painel_esq, text="DADOS DO EXAME", font=("Arial", 14, "bold"),
            bg="#2b2b2b", fg="#00d4ff",
        ).pack(pady=(0, 15))

        tk.Label(painel_esq, text="Nome do Paciente:", bg="#2b2b2b", fg="white", anchor="w").pack(fill=tk.X)
        self.entry_nome = tk.Entry(painel_esq, font=("Arial", 11))
        self.entry_nome.pack(fill=tk.X, pady=(2, 10))

        tk.Label(painel_esq, text="Data de Nascimento (dd/mm/aaaa):", bg="#2b2b2b", fg="white", anchor="w").pack(fill=tk.X)
        self.entry_nasc = tk.Entry(painel_esq, font=("Arial", 11))
        self.entry_nasc.pack(fill=tk.X, pady=(2, 10))

        # --- Local do RX: campo de busca + lista filtrada ---
        tk.Label(painel_esq, text="Local do RX (buscar):", bg="#2b2b2b", fg="white", anchor="w").pack(fill=tk.X)
        self.entry_busca = tk.Entry(painel_esq, font=("Arial", 11), textvariable=self.var_busca)
        self.entry_busca.pack(fill=tk.X, pady=(2, 4))

        frame_lista = tk.Frame(painel_esq, bg="#2b2b2b")
        frame_lista.pack(fill=tk.X)
        barra = tk.Scrollbar(frame_lista, orient=tk.VERTICAL)
        self.lista_exames = tk.Listbox(
            frame_lista, height=6, font=("Arial", 10), exportselection=False,
            bg="#1e1e1e", fg="white", selectbackground="#00a8cc", selectforeground="white",
            activestyle="none", highlightthickness=0, yscrollcommand=barra.set,
        )
        barra.config(command=self.lista_exames.yview)
        self.lista_exames.pack(side=tk.LEFT, fill=tk.X, expand=True)
        barra.pack(side=tk.RIGHT, fill=tk.Y)

        tk.Label(
            painel_esq, textvariable=self.var_exame_sel, bg="#2b2b2b", fg="#00d4ff",
            font=("Arial", 9, "bold"), wraplength=260, justify="left", anchor="w",
        ).pack(fill=tk.X, pady=(4, 10))

        self.var_busca.trace_add("write", lambda *_: self.filtrar_exames())
        self.lista_exames.bind("<<ListboxSelect>>", self.ao_selecionar_exame)
        self.entry_busca.bind("<Return>", self.selecionar_primeiro)
        self.entry_busca.bind("<Down>", self.focar_lista)
        self.filtrar_exames()

        tk.Label(painel_esq, text="Incidências:", bg="#2b2b2b", fg="white", anchor="w").pack(fill=tk.X)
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

        tk.Label(painel_esq, text="Data e Horário:", bg="#2b2b2b", fg="white", anchor="w").pack(fill=tk.X)
        self.entry_horario = tk.Entry(painel_esq, font=("Arial", 11))
        self.entry_horario.insert(0, datetime.now().strftime(FORMATO_DATA_HORA))
        self.entry_horario.pack(fill=tk.X, pady=(2, 10))

        tk.Button(
            painel_esq, text="Atualizar Horário", command=self.atualizar_hora,
            bg="#444", fg="white",
        ).pack(fill=tk.X, pady=(0, 10))

        tk.Checkbutton(
            painel_esq, text="FRATURA (aleatória)", variable=self.var_fratura, indicatoron=False,
            font=("Arial", 11, "bold"), bg="#444444", fg="white", selectcolor="#c0392b",
            activebackground="#a93226", activeforeground="white", bd=0, pady=8,
        ).pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            painel_esq, textvariable=self.status_colimacao, bg="#2b2b2b", fg="#aaaaaa",
            font=("Arial", 9), wraplength=260, justify="left", anchor="w",
        ).pack(fill=tk.X, pady=(0, 4))

        tk.Label(
            painel_esq, textvariable=self.status_processo, bg="#2b2b2b", fg="#ffd166",
            font=("Arial", 9, "bold"), wraplength=260, justify="left", anchor="w",
        ).pack(fill=tk.X, pady=(0, 10))

        self.btn_capturar = tk.Button(
            painel_esq, text="CAPTURAR E GERAR RX", font=("Arial", 12, "bold"),
            bg="#00a8cc", fg="white", height=2, command=self.salvar_exame,
        )
        self.btn_capturar.pack(fill=tk.X, pady=5)

        self.btn_voltar = tk.Button(
            painel_esq, text="VOLTAR PARA A CÂMERA", font=("Arial", 10, "bold"),
            bg="#444444", fg="white", state=tk.DISABLED, command=self.descongelar,
        )
        self.btn_voltar.pack(fill=tk.X, pady=5)

        tk.Button(
            painel_esq, text="ABRIR PASTA DO EXAME", font=("Arial", 10, "bold"),
            bg="#6c5ce7", fg="white", command=self.abrir_pasta_exame,
        ).pack(fill=tk.X, pady=5)

        painel_dir = tk.Frame(self.root, bg="#121212")
        painel_dir.pack(side=tk.RIGHT, expand=True, fill=tk.BOTH)

        self.label_video = tk.Label(painel_dir, bg="black")
        self.label_video.pack(expand=True)

    def atualizar_hora(self):
        self.entry_horario.delete(0, tk.END)
        self.entry_horario.insert(0, datetime.now().strftime(FORMATO_DATA_HORA))

    # ------------------------------------------------------------------
    # Busca de exames
    # ------------------------------------------------------------------
    def filtrar_exames(self):
        """Filtra a lista ignorando acentos/maiúsculas; todas as palavras digitadas devem aparecer."""
        termos = remover_acentos(self.var_busca.get()).upper().split()
        self.exames_filtrados = [
            e for e in LISTA_EXAMES
            if all(t in remover_acentos(e).upper() for t in termos)
        ]
        self.lista_exames.delete(0, tk.END)
        for exame in self.exames_filtrados:
            self.lista_exames.insert(tk.END, exame)
        if self.exame_selecionado in self.exames_filtrados:
            i = self.exames_filtrados.index(self.exame_selecionado)
            self.lista_exames.selection_set(i)
            self.lista_exames.see(i)

    def definir_exame(self, exame):
        self.exame_selecionado = exame
        self.var_exame_sel.set(f"Selecionado: {exame}")

    def ao_selecionar_exame(self, _evento=None):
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
        rect = detectar_colimacao(frame)
        if rect is None:
            self.rect_colimacao = None
            self.status_colimacao.set("Colimação: campo de luz não detectado.")
        else:
            if self.rect_colimacao is None:
                self.rect_colimacao = rect
            else:
                self.rect_colimacao = tuple(
                    int(0.7 * a + 0.3 * b) for a, b in zip(self.rect_colimacao, rect))
            _, _, w, h = self.rect_colimacao
            self.status_colimacao.set(f"Colimação detectada: {w}x{h} px")

    # ------------------------------------------------------------------
    # Vídeo
    # ------------------------------------------------------------------
    def mostrar_imagem(self, imagem_bgr):
        img_rgb = cv2.cvtColor(imagem_bgr, cv2.COLOR_BGR2RGB)
        img_tk = ImageTk.PhotoImage(image=Image.fromarray(img_rgb))
        self.label_video.imgtk = img_tk  # mantém a referência para não ser coletada
        self.label_video.configure(image=img_tk)

    def atualizar_video(self):
        try:
            self._ler_e_mostrar()
        except Exception as erro:  # nunca deixa o laço de vídeo parar em silêncio
            traceback.print_exc()
            self.status_colimacao.set(f"Erro no vídeo: {erro}")
        self.after_id = self.root.after(INTERVALO_VIDEO_MS, self.atualizar_video)

    def _ler_e_mostrar(self):
        if not self.congelado:
            ret, frame = self.cap.read()
            if ret:
                if float(frame.mean()) < 3:
                    self.status_processo.set("Câmera enviando imagem preta: verifique tampa/privacidade ou outro app usando a câmera.")
                elif self.status_processo.get().startswith("Câmera enviando"):
                    self.status_processo.set("")
                frame = cv2.flip(frame, 1)

                # Quadro puro da câmera (sem filtros) + detecção do campo de luz
                self.frame_cru = frame.copy()
                self.atualizar_colimacao(frame)

                # O retângulo verde aparece só na visualização, nunca nos arquivos salvos
                preview = frame
                if MOSTRAR_RETANGULO_COLIMACAO and self.rect_colimacao is not None:
                    preview = frame.copy()
                    x, y, w, h = self.rect_colimacao
                    cv2.rectangle(preview, (x, y), (x + w, y + h), (0, 255, 0), 2)
                self.mostrar_imagem(preview)

    def descongelar(self):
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
        def tarefa():
            try:
                analise = gerar_radiografia_simulada(
                    str(arq_corte), str(arq_rx), com_fratura=com_fratura, mime_type="image/png")
                cabecalho = (
                    f"FRATURA: {'SIM' if com_fratura else 'NAO'}\n"
                    f"Gerado em: {datetime.now():%d/%m/%Y %H:%M:%S}\n"
                    + "-" * 50 + "\n"
                )
                Path(arq_laudo).write_text(cabecalho + (analise or ""), encoding="utf-8")
                self.fila_resultado.put((True, "OK", arq_rx, arq_laudo))
            except Exception as erro:
                self.fila_resultado.put((False, str(erro), arq_rx, arq_laudo))

        threading.Thread(target=tarefa, daemon=True).start()

    def verificar_fila_resultado(self):
        try:
            while True:
                ok, msg, arq_rx, arq_laudo = self.fila_resultado.get_nowait()
                self.processando = False
                if ok:
                    imagem = cv2.imread(str(arq_rx))
                    if imagem is not None:
                        self.mostrar_imagem(ajustar_ao_painel(imagem))
                    self.status_processo.set("Radiografia gerada.")
                    self.btn_voltar.configure(state=tk.NORMAL)
                else:
                    self.status_processo.set("")
                    self.descongelar()
                    messagebox.showerror("Geração da radiografia", f"Falha ao gerar a radiografia:\n{msg}")
        except queue.Empty:
            pass
        self.root.after(300, self.verificar_fila_resultado)

    # ------------------------------------------------------------------
    # Capturar: verificar -> ajustar -> recortar -> gerar
    # ------------------------------------------------------------------
    def salvar_exame(self):
        if self.processando:
            return

        if self.frame_cru is None:
            messagebox.showwarning("Aviso", "Nenhuma imagem disponível para salvar.")
            return

        if not data_nascimento_valida(self.entry_nasc.get()):
            messagebox.showwarning(
                "Data inválida",
                "Informe a data de nascimento no formato dd/mm/aaaa (e que não seja futura).",
            )
            return

        # 1) Captura da fotografia (neste instante)
        frame = self.frame_cru.copy()
        rect = self.rect_colimacao

        # 2) Verificação da imagem
        erro, avisos = verificar_imagem(frame, rect)
        if erro:
            messagebox.showwarning(
                "Imagem inadequada",
                f"{erro}\nAcenda o campo de luz do colimador e tente novamente.",
            )
            return
        if avisos:
            continuar = messagebox.askyesno(
                "Imagem com problemas",
                "\n".join(avisos) + "\n\nDeseja continuar mesmo assim?",
            )
            if not continuar:
                return

        # 3) Ajuste da fotografia (iluminação e qualidade) e 4) recorte
        ajustada = ajustar_foto(frame)
        corte = recortar(ajustada, rect)
        if CORTE_SEM_ESPELHO:
            corte = cv2.flip(corte, 1)  # desfaz o espelhamento da tela

        self.atualizar_hora()
        agora = datetime.now()
        nome = limpar_nome(self.entry_nome.get())
        incidencia = self.incidencia_var.get()
        com_fratura = self.var_fratura.get()

        pasta = PASTA_BASE / nome / agora.strftime("%Y-%m-%d")
        try:
            pasta.mkdir(parents=True, exist_ok=True)
        except OSError as erro_pasta:
            messagebox.showerror("Erro", f"Não foi possível criar a pasta:\n{pasta}\n\n{erro_pasta}")
            return

        self.ultima_pasta = pasta
        sufixo = "_FRATURA" if com_fratura else ""
        base_nome = f"RX_{nome}_INC{incidencia}{sufixo}_{agora:%H%M%S}"
        arq_corte = pasta / f"{base_nome}_CORTE.png"
        arq_rx = pasta / f"{base_nome}_RX.png"
        arq_laudo = pasta / f"{base_nome}_LAUDO.txt"

        if not cv2.imwrite(str(arq_corte), corte):
            messagebox.showerror("Erro", f"Não foi possível salvar o recorte:\n{arq_corte}")
            return

        # Mostra o recorte congelado enquanto a radiografia é gerada
        self.mostrar_imagem(ajustar_ao_painel(cv2.flip(corte, 1) if CORTE_SEM_ESPELHO else corte))
        self.congelado = True
        self.btn_capturar.configure(state=tk.DISABLED)

        # 5) a 8) Prompts 1 e 2 e resultado final
        if gemini_configurado():
            self.processando = True
            self.btn_voltar.configure(state=tk.DISABLED)
            self.status_processo.set("Gerando radiografia... (pode levar alguns segundos)")
            self.gerar_em_segundo_plano(arq_corte, arq_rx, arq_laudo, com_fratura)
        else:
            self.btn_voltar.configure(state=tk.NORMAL)
            motivo = ("instale a biblioteca: pip install google-genai" if not GENAI_OK
                      else "crie o arquivo gemini_key.txt (com a chave) ao lado do programa")
            self.status_processo.set("Recorte salvo. Radiografia não gerada.")
            messagebox.showinfo(
                "Recorte salvo",
                f"Recorte salvo em:\n{arq_corte}\n\nPara gerar a radiografia, {motivo}.",
            )

    def abrir_pasta_exame(self):
        """Abre a pasta do último exame; se ainda não houve captura, abre a pasta geral de exames."""
        pasta = self.ultima_pasta if self.ultima_pasta and Path(self.ultima_pasta).exists() else PASTA_BASE
        try:
            pasta.mkdir(parents=True, exist_ok=True)
            abrir_pasta(pasta)
        except Exception as erro:
            messagebox.showerror("Pasta", f"Não foi possível abrir a pasta:\n{pasta}\n\n{erro}")

    # ------------------------------------------------------------------
    # Encerramento
    # ------------------------------------------------------------------
    def fechar(self):
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
        if self.cap is not None:
            self.cap.release()
        self.root.destroy()


if __name__ == "__main__":
    if "--testar" in sys.argv:
        testar_conexao()
        sys.exit(0)
    root = tk.Tk()
    app = SistemaRaioX(root)
    root.protocol("WM_DELETE_WINDOW", app.fechar)
    root.mainloop()
