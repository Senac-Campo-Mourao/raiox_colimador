"""Configurações ajustáveis do simulador."""

import logging
from pathlib import Path

from raiox import pastas

# Raiz do repositório (a pasta acima do pacote ``raiox``).
PASTA_RAIZ = Path(__file__).resolve().parent.parent

# No desenvolvimento, exames, chave e log ficam no repositório. No programa instalado no
# Windows, a pasta do programa não aceita gravação: os exames vão para Documentos\RaioX\exames
# e a chave e o log para %APPDATA%\RaioX.
INSTALADO = pastas.programa_instalado()
NOME_PASTA_PROGRAMA = "RaioX"
if INSTALADO:
    PASTA_DADOS = pastas.pasta_configuracao(NOME_PASTA_PROGRAMA)
    PASTA_BASE = pastas.pasta_documentos() / NOME_PASTA_PROGRAMA / "exames"
else:
    PASTA_DADOS = PASTA_RAIZ
    PASTA_BASE = PASTA_RAIZ / "exames"
CAMINHO_LOG = PASTA_DADOS / "raiox.log"  # usado só no programa instalado
CAMINHO_PREFERENCIAS = PASTA_DADOS / "preferencias.json"  # câmera escolhida etc.
# Foto inteira de cada captura (sem recorte), junto com o log e fora da pasta de exames:
# serve para reproduzir falhas de detecção e montar fotos de teste. Tem a imagem do aluno.
PASTA_FOTOS_INTEIRAS = PASTA_DADOS / "fotos_inteiras"
FOTOS_INTEIRAS_MAX = 300  # guarda só as mais recentes (~100 MB em 720p)

# Imagens que acompanham o programa (o PyInstaller as copia junto; veja instalador/raiox.spec)
PASTA_RECURSOS = Path(__file__).resolve().parent / "recursos"
CAMINHO_LOGO = PASTA_RECURSOS / "logo_senac_pr.png"
ALTURA_LOGO = 44  # px no cabeçalho da janela
FORMATO_DATA_HORA = "%d/%m/%Y %H:%M"
FORMATO_NASCIMENTO = "%d/%m/%Y"
INTERVALO_VIDEO_MS = 20
CAMERA_INDICE = 0  # câmera padrão; o botão "⚙ Câmera" da tela escolhe outra e a guarda
CAMERAS_MAX_BUSCA = 4  # índices de câmera procurados (0 a CAMERAS_MAX_BUSCA - 1)
# Espera pela primeira imagem ao abrir a câmera: 60 leituras x 0,05 s = 3 s. No Windows,
# várias webcams demoram mais de 1 s para "acordar".
CAMERA_LEITURAS_ESPERA = 60
CAMERA_INTERVALO_ESPERA_S = 0.05
# Tempo máximo dessa espera. Uma câmera com defeito pode prender cada leitura: no Linux, o
# V4L2 espera 10 s por leitura, e a busca de câmeras travava a janela por minutos.
CAMERA_ESPERA_MAX_S = 5.0
# Tempo máximo de cada leitura (só fora do Windows; lá não se mexe nas propriedades da câmera
# além do necessário, porque o DirectShow trava com alguns drivers).
CAMERA_LIMITE_LEITURA_MS = 1000
# Forçar o formato MJPG. Desligado: com o DirectShow, alguns drivers param de mandar imagem.
CAMERA_FORCAR_MJPG = False
# Resolução pedida à câmera, ex.: (640, 480). None usa a do driver: pedir outra reinicia a
# transmissão e, com alguns drivers no Windows, a câmera desliga e a leitura trava.
CAMERA_RESOLUCAO = None
CAMERA_LIMITE_SONDA_S = 20  # tempo máximo de cada tentativa no --testar-camera
# Leituras seguidas sem imagem (a ~50 por segundo) até avisar que a câmera parou.
CAMERA_FALHAS_AVISO = 100
MINIATURA_CAMERA = (200, 150)  # tamanho das miniaturas na janela de escolha da câmera

# A chave do Gemini é lida da variável GEMINI_API_KEY ou, se não existir,
# do arquivo gemini_key.txt (só a chave, numa linha) em PASTA_DADOS. No programa
# instalado, a chave é digitada na primeira abertura e gravada nesse arquivo.
CAMINHO_CHAVE = PASTA_DADOS / "gemini_key.txt"

# Modelos usados no pipeline. Se o primeiro falhar, tenta o seguinte.
MODELOS_VISAO = ["gemini-3.8-flash", "gemini-3.5-flash"]  # etapa 1: análise (texto)
MODELOS_IMAGEM = ["gemini-3.1-flash-image", "gemini-3-pro-image"]  # etapa 2: gera a imagem
TIMEOUT_GEMINI_MS = 180000
# Qualidade do JPEG da foto inteira enviada à etapa 1 (o recorte vai em PNG para a etapa 2)
QUALIDADE_JPEG_ETAPA_1 = 90
# Tela de carregamento: depois deste tempo, avisa que a geração está demorando mais que o normal
AVISO_DEMORA_S = 60

# Tela de log ao vivo (botão discreto no rodapé ou Ctrl+Shift+L)
LINHAS_LOG_TELA = 2000  # linhas guardadas em memória e mostradas na tela
INTERVALO_LOG_MS = 500  # a tela busca linhas novas a cada intervalo
NIVEL_LOG_TELA = logging.WARNING  # a tela mostra erros e avisos; o resto só em "Mostrar tudo"

# Colimação (campo de luz)
FATOR_LIMIAR_COLIMACAO = 0.80  # aumente se o recorte pegar coisas além do campo
# Fração mínima da imagem. Com a câmera no colimador, a estimativa é ~4% no tórax e ~6% no
# crânio; nas fotos de teste, o campo de cervical ocupa 2,4%.
AREA_MIN_COLIMACAO = 0.01
AREA_MAX_COLIMACAO = 0.85  # fração máxima da imagem
MARGEM_COLIMACAO = 0.015  # corta um pouco da borda difusa da luz
# Pedaços do campo: o paciente, mais escuro, pode partir o campo em manchas separadas (o
# rosto no crânio AP). Manchas vizinhas são avaliadas juntas.
AREA_PEDACO_COLIMACAO = 0.003  # manchas menores que isto (fração da imagem) são ignoradas
# Vão máximo entre pedaços, em vezes o maior lado do pedaço menor. No crânio AP de teste, o
# rosto deixa um vão de 0,46 vez a altura das faixas claras.
DISTANCIA_PEDACOS_COLIMACAO = 0.75
# Forma: o campo de luz é um retângulo cheio. Manchas claras de outra forma (pessoa, sala,
# janela, faixa de parede) são ignoradas. Nas fotos de teste, o contorno convexo dos campos
# preenche 76% a 98% do retângulo (uma mancha em L, ~68%), a parte clara cobre 45% a 97% do
# contorno convexo e os lados têm proporção de até 1,95.
PREENCHIMENTO_MIN_COLIMACAO = 0.72  # área convexa / área do menor retângulo que a contém
SOLIDEZ_MIN_COLIMACAO = 0.40  # área clara / área convexa
PROPORCAO_MAX_COLIMACAO = 3.0  # lado maior / lado menor
CORTE_SEM_ESPELHO = True  # a tela é espelhada; o recorte enviado sai na orientação real da câmera
MOSTRAR_RETANGULO_COLIMACAO = True
# Suavização do retângulo entre quadros (os dois pesos devem somar 1).
# Mais peso no anterior = retângulo mais estável, porém mais lento para acompanhar.
SUAVIZACAO_PESO_ANTERIOR = 0.7
SUAVIZACAO_PESO_NOVO = 0.3

# Verificação da imagem (ajuste conforme a sua câmera/iluminação)
BRILHO_MIN = 40  # média de cinza do recorte (0-255)
BRILHO_MAX = 225
NITIDEZ_MIN = 25.0  # variância do Laplaciano (menor = mais borrado)
# Campo estourado: fração do recorte com pixels quase brancos (sem detalhe nenhum)
NIVEL_ESTOURADO = 250  # cinza a partir do qual o pixel é considerado estourado
ESTOURADO_MAX = 0.20  # acima desta fração, avisa que o campo está estourado

# Área máxima de exibição do resultado
LARGURA_MAX_PAINEL = 620
ALTURA_MAX_PAINEL = 720
