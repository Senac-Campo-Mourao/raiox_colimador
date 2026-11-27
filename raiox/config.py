"""Configurações ajustáveis do simulador."""

from pathlib import Path

# Raiz do repositório (a pasta acima do pacote ``raiox``).
PASTA_RAIZ = Path(__file__).resolve().parent.parent

PASTA_BASE = PASTA_RAIZ / "exames"
FORMATO_DATA_HORA = "%d/%m/%Y %H:%M"
FORMATO_NASCIMENTO = "%d/%m/%Y"
INTERVALO_VIDEO_MS = 20
CAMERA_INDICE = 0   # troque para 1 ou 2 se o programa abrir a câmera errada

# A chave do Gemini é lida da variável GEMINI_API_KEY ou, se não existir,
# do arquivo gemini_key.txt (só a chave, numa linha) na pasta do programa.
CAMINHO_CHAVE = PASTA_RAIZ / "gemini_key.txt"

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
# Suavização do retângulo entre quadros (os dois pesos devem somar 1).
# Mais peso no anterior = retângulo mais estável, porém mais lento para acompanhar.
SUAVIZACAO_PESO_ANTERIOR = 0.7
SUAVIZACAO_PESO_NOVO = 0.3

# Verificação da imagem (ajuste conforme a sua câmera/iluminação)
BRILHO_MIN = 40       # média de cinza do recorte (0-255)
BRILHO_MAX = 225
NITIDEZ_MIN = 25.0    # variância do Laplaciano (menor = mais borrado)

# Área máxima de exibição do resultado
LARGURA_MAX_PAINEL = 620
ALTURA_MAX_PAINEL = 720
