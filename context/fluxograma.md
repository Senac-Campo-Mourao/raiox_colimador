# Fluxograma de funcionamento

Fluxo do simulador, da câmera até a radiografia gerada. Os nomes entre parênteses são `módulo.função` dentro do pacote `raiox/` (métodos da janela aparecem como `app.método`).

## Módulos

| Módulo | Responsabilidade |
|---|---|
| `raiox_colimador.py` | Ponto de entrada; só chama `raiox.__main__.main()` |
| `raiox/__main__.py` | `main()`: configura o logging, trata `--testar` e abre a janela |
| `raiox/config.py` | Constantes ajustáveis (caminhos, modelos, limiares) |
| `raiox/pastas.py` | Pastas do usuário para o programa instalado (Documentos, `%APPDATA%`) |
| `raiox/preferencias.py` | Preferências guardadas entre aberturas (câmera escolhida), em `preferencias.json` |
| `raiox/exames.py` | `LISTA_EXAMES` e `filtrar_exames()` |
| `raiox/paciente.py` | Limpeza do nome e validação da data de nascimento |
| `raiox/camera.py` | Abertura da câmera, busca das câmeras disponíveis e câmera preferida, sem Tkinter |
| `raiox/colimacao.py` | Detecção, suavização e recorte do campo de luz |
| `raiox/imagem.py` | Verificação, ajuste e preparação do recorte da foto |
| `raiox/log_ao_vivo.py` | `MemoriaLog`: handler que guarda as últimas linhas do log para a tela de log ao vivo |
| `raiox/armazenamento.py` | Caminhos dos arquivos do exame, texto do laudo, abrir pasta |
| `raiox/gemini/cliente.py` | Chave, cliente, troca de modelo e leitura das respostas |
| `raiox/gemini/prompts.py` | Textos dos prompts das etapas 1 e 2 |
| `raiox/gemini/pipeline.py` | Geração da radiografia em duas etapas |
| `raiox/gemini/diagnostico.py` | `--testar` |
| `raiox/interface/app.py` | `SistemaRaioX`: janela Tkinter (cabeçalho com logotipo, painel de dados, vídeo com barra de botões, rodapé com créditos e composição dos squads); só interface e orquestração |
| `raiox/interface/selecao_camera.py` | Janela de escolha da câmera, com miniaturas (botão ⚙ Câmera) |
| `raiox/interface/janela_log.py` | Janela do log ao vivo (botão discreto "log" no rodapé ou Ctrl+Shift+L) |
| `raiox/interface/icones.py` | Ícones desenhados com o Pillow (coração e café do rodapé, engrenagem do botão Câmera), porque emojis e ⚙ não aparecem em todas as fontes |
| `raiox/recursos/` | Imagens do programa (`logo_senac_pr.png`) |

## Visão geral

```
                    ┌──────────────────────────┐
                    │ python raiox_colimador.py│
                    │ (ou python -m raiox)     │
                    └────────────┬─────────────┘
                                 │ __main__.main(): configura o logging
                    ┌────────────▼─────────────┐
                    │  argumento --testar ?    │
                    └──────┬────────────┬──────┘
                       sim │            │ não
       ┌───────────────────▼───┐   ┌────▼──────────────────────────┐
       │ diagnostico.          │   │ app.SistemaRaioX              │
       │ testar_conexao():     │   │ camera.abrir_camera(): tenta  │
       │ checa lib, chave e    │   │ índices 0-3 / backends e      │
       │ modelos; encerra      │   │ devolve (cap, estado)         │
       └───────────────────────┘   │ app.abrir_camera() avisa se   │
                                   │ "imagem_preta"/"nao_encontrada"│
                                   └────┬──────────────────────────┘
                                        │
             ┌──────────────────────────▼──────────────────────────┐
             │ LOOP DE VÍDEO a cada 20 ms (app.atualizar_video)    │
             │  lê quadro → espelha (flip) → guarda frame_cru      │
             │  colimacao.detectar_colimacao(): limiar no          │
             │  percentil 99, morfologia, junta pedaços vizinhos   │
             │  (rosto partindo o campo); maior candidato com área │
             │  1%–85% e forma de campo (forma_de_campo: convexo   │
             │  ≥72% do retângulo, parte clara ≥40% do convexo,    │
             │  lados até 3:1), margem de 1,5%                     │
             │  colimacao.suavizar_retangulo(): 0,7 anterior +     │
             │  0,3 novo; retângulo verde só no preview            │
             └──────────────────────────┬──────────────────────────┘
                                        │
             ┌──────────────────────────▼──────────────────────────┐
             │ Usuário preenche: nome, nascimento, exame (busca:   │
             │ exames.filtrar_exames), incidência 1/2/3, FRATURA   │
             │ e clica "CAPTURAR E GERAR RX" (app.salvar_exame)    │
             └──────────────────────────┬──────────────────────────┘
                                        │
                         ┌──────────────▼──────────────┐
                         │ app._entrada_valida():      │──não──► aviso, volta ao loop
                         │ há quadro? nascimento       │
                         │ (paciente.data_nascimento_  │
                         │ valida) ok?                 │
                         └──────────────┬──────────────┘
                                        │ sim
                         ┌──────────────▼──────────────┐
                         │ app._guardar_foto_inteira():│
                         │ foto inteira, sem espelho,  │
                         │ em PASTA_FOTOS_INTEIRAS     │
                         └──────────────┬──────────────┘
                         ┌──────────────▼──────────────┐
                         │ app._imagem_aceita():       │
                         │ imagem.verificar_imagem()   │
                         │ campo de luz detectado?     │──não──► erro, volta ao loop
                         │ brilho 40–225, nitidez ≥25, │──não──► "Continuar mesmo assim?"
                         │ estourado (≥250) ≤ 20%?     │
                         └──────────────┬──────────────┘            │ não → volta ao loop
                                        │ sim / continuar ◄─────────┘
                         ┌──────────────▼──────────────┐
                         │ imagem.preparar_fotos():    │
                         │ ajustar_foto (gama + CLAHE  │
                         │ + denoise) uma vez → foto   │
                         │ inteira e recorte, os dois  │
                         │ sem espelho                 │
                         │ armazenamento.caminhos_do_  │
                         │ exame() → app._gravar_      │
                         │ recorte(): _CORTE.png       │
                         │ congela a tela no recorte   │
                         └──────────────┬──────────────┘
                                        │
                         ┌──────────────▼──────────────┐
                         │ cliente.gemini_configurado()│──não──► só o recorte fica salvo
                         │ (lib + chave)               │         (app._avisar_gemini_nao_
                         └──────────────┬──────────────┘          configurado)
                                        │ sim → thread em 2º plano
                                        │ (app.gerar_em_segundo_plano)
                                        │ app.mostrar_carregando(): painel
                                        │ "Gerando radiografia..." sobre o
                                        │ recorte, com etapa, barra e tempo
             ┌──────────────────────────▼──────────────────────────┐
             │ pipeline.gerar_radiografia_simulada()               │
             │                                                     │
             │ ETAPA 1: pipeline.analisar_posicionamento()         │
             │  MODELOS_VISAO (gemini-3.8-flash, texto)            │
             │  prompts.montar_prompt_etapa_1 + SISTEMA_ETAPA_1    │
             │  FOTO INTEIRA (JPEG, imagem.codificar_jpeg): vê o   │
             │  campo no contexto (centralização, colimação)       │
             │  foto → BODY_PART_AND_SIDE, ACTUAL_PROJECTION_AND_  │
             │  ROTATION, BONE_OVERLAP_AND_GEOMETRY, COLLIMATION_  │
             │  CUTOFFS, METAL_OBJECTS, OTHER_BODY_PARTS_IN_FIELD, │
             │  MARKER, PATHOLOGY_MODE (+ fratura)                 │
             │                                                     │
             │ ETAPA 2: pipeline.gerar_imagem()                    │
             │  MODELOS_IMAGEM (gemini-3.1-flash-image)            │
             │  prompts.montar_prompt_etapa_2(análise, fratura)    │
             │  RECORTE (_CORTE.png) + análise → radiografia DR:   │
             │  fundo preto,                                       │
             │  ossos brancos, mesma pose e erros, marcador R/L,   │
             │  metal em branco puro e todas as partes do corpo    │
             │  que estão no campo (erros de preparo do paciente)  │
             │                                                     │
             │ cliente.com_reserva(): tenta cada modelo da lista,  │
             │ com 1 repetição após 4 s em caso de 503             │
             └──────────────────────────┬──────────────────────────┘
                                        │
                         ┌──────────────▼──────────────┐
                         │ sucesso?                    │──não──► log + messagebox com erro
                         └──────────────┬──────────────┘         (cliente.traduzir_erro),
                                        │ sim                     descongela
                         ┌──────────────▼──────────────┐
                         │ salva _RX.png (PNG) e       │
                         │ _LAUDO.txt (armazenamento.  │
                         │ montar_laudo)               │
                         │ fila_resultado → interface  │
                         │ (app.verificar_fila_        │
                         │ resultado, a cada 300 ms)   │
                         └──────────────┬──────────────┘
                                        │
                     "VOLTAR PARA A CÂMERA" (app.descongelar) → volta ao loop de vídeo
```

## Arquivos de saída

Cada captura grava em `<PASTA_BASE>/<nome_paciente>/<AAAA-MM-DD>/` (`armazenamento.caminhos_do_exame`). `PASTA_BASE` é `exames/` no repositório e `Documentos\RaioX\exames` no programa instalado ([instalador.md](instalador.md)):

| Arquivo | Conteúdo |
|---|---|
| `RX_<nome>_INC<n>[_FRATURA]_<hhmmss>_CORTE.png` | Foto ajustada e recortada do campo de luz, na orientação real da câmera |
| `..._RX.png` | Radiografia simulada gerada pelo Gemini |
| `..._LAUDO.txt` | `FRATURA: SIM/NAO`, data/hora e a análise da etapa 1 (gabarito) |

Fora da pasta de exames, junto com o log (`config.PASTA_FOTOS_INTEIRAS`: `%APPDATA%\RaioX\fotos_inteiras` no programa instalado, `fotos_inteiras/` no repositório, ignorada pelo git), cada clique em capturar grava a foto inteira da câmera: `<AAAA-MM-DD>_<hhmmss>_<nome>.jpg`. Ela fica na orientação real (sem espelho), como as fotos de `tests/dados/fotos/`, e é gravada antes da verificação, inclusive quando o campo não é detectado. O log registra o caminho, a resolução e o retângulo detectado. Servem para reproduzir falhas de detecção e montar novos casos de teste. Só as `config.FOTOS_INTEIRAS_MAX` mais recentes são guardadas (`armazenamento.limitar_fotos_inteiras`). Elas têm a imagem do aluno: não publique.

## Threads e concorrência

- A interface Tkinter roda na thread principal.
- A chamada ao Gemini roda em uma thread `daemon`. Ela não toca na interface: devolve o resultado por `queue.Queue` (`fila_resultado`), que a thread principal consome com `root.after(300, ...)`.
- A fila leva dois tipos de mensagem: `("etapa", texto)`, enviada pelo `ao_progresso` de `pipeline.gerar_radiografia_simulada` no início de cada etapa e a cada troca para um modelo reserva, e `("fim", ok, mensagem, arq_rx, arq_laudo)` no final.
- Tela de carregamento: `app.mostrar_carregando()` coloca um painel sobre o recorte congelado, com a etapa atual (`pipeline.ETAPA_ANALISE`, `pipeline.ETAPA_IMAGEM`), uma barra indeterminada e o tempo decorrido (`app.atualizar_cronometro`, a cada 1 s). Depois de `config.AVISO_DEMORA_S` (60 s), avisa que está demorando mais que o normal. O painel some quando chega o `"fim"` (`app.ocultar_carregando`), com sucesso ou erro. O tempo total vai para o log e para a barra de status.
- `self.processando` impede uma segunda captura (e a troca de câmera) enquanto a geração está em andamento.

## Logging

`main()` configura o `logging` (nível INFO, saída no terminal; no programa instalado, também em `%APPDATA%\RaioX\raiox.log`, com rotação). Erros não tratados em callbacks do Tkinter vão para o log e aparecem num aviso (`erro_na_interface`). Ficam registrados: falhas de cada modelo Gemini (WARNING), a análise da etapa 1 e o caminho do RX salvo (INFO), erros no laço de vídeo e na geração (ERROR, com traceback). A chave nunca é registrada. O `--testar` continua usando `print`, porque a saída dele é o próprio relatório.

**Log ao vivo:** `configurar_logging()` também liga `log_ao_vivo.MEMORIA`, que guarda as últimas `config.LINHAS_LOG_TELA` linhas de qualquer thread. A janela `janela_log.JanelaLog` busca as linhas novas a cada `config.INTERVALO_LOG_MS`, na thread principal, colorindo avisos (amarelo) e erros (vermelho). Por padrão, mostra só erros e avisos (`config.NIVEL_LOG_TELA`) e conta quantos chegaram. A caixa "Mostrar tudo" inclui as mensagens informativas, inclusive as que chegaram antes de ser marcada, porque a janela guarda todas as linhas recebidas. Ela rola sozinha só se o usuário já estiver no fim. Também tem os botões "Copiar tudo" e "Abrir pasta do log"; o segundo funciona só no programa instalado, onde existe o `raiox.log`. A janela abre por um botão "log" quase invisível no canto direito do rodapé (acende ao passar o mouse) ou pelo atalho Ctrl+Shift+L. É discreto de propósito: o log é para o professor, não para o aluno. Já existindo, a janela é trazida para a frente em vez de abrir outra.

## Dados do paciente

**Decisão do projeto:** o nome e a data de nascimento do paciente servem apenas para identificar e organizar os arquivos salvos. Eles **não** devem ser usados no processamento da imagem nem enviados ao Gemini.

Situação atual do código:

- **Nome:** passa por `paciente.limpar_nome()` e vira a pasta (`exames/<nome>/`) e parte do nome dos arquivos.
- **Data de nascimento:** só é validada (`paciente.data_nascimento_valida()`). Hoje não aparece em nenhum arquivo salvo.
- **Exame selecionado na lista:** não entra no prompt nem no nome do arquivo. A anatomia é deduzida pelo Gemini apenas a partir da foto.

## Limitações conhecidas

- **Campo de luz pequeno ou partido (crânio e cervical):** corrigido em 04/12/2026 (T2 de [p4_colimacao.md](p4_colimacao.md)). A área mínima caiu para 1% e manchas vizinhas são avaliadas juntas, então o rosto que parte o campo em dois (`cranio_ap`) ou o recorta (`cranio_pa`) não impede a detecção. As 16 fotos de teste acertam o gabarito. A área mínima ainda precisa ser conferida com fotos reais da câmera no colimador (`fotos_inteiras`).
- **O campo precisa ser a região mais clara:** o limiar é relativo ao percentil 99. Se uma janela ou parede for mais clara que o campo, o campo pode sumir do limiar. O filtro de forma (`colimacao.forma_de_campo`) impede que uma mancha irregular vire "campo", mas não recupera um campo mais escuro que o fundo.
- **Câmera do colimador no teste real (04/12/2026, Linux):** a webcam do colimador (chip Jieli, `4c4a:4a55`) tem conexão USB instável: o kernel registra "error -71" e ela se desconecta ao iniciar a transmissão, voltando com outro índice. A busca de câmeras (⚙ Câmera) travava a janela por minutos, porque no Linux cada leitura espera 10 s; agora a espera por câmera tem limite (`CAMERA_ESPERA_MAX_S`, `CAMERA_LIMITE_LEITURA_MS`). A câmera ignora contraste, ganho e exposição, e na sala escura entrega imagem muito escura (brilho médio ~8, percentil 99 ~75): o portão de "luz acesa" (percentil 99 ≥ 90) barra o campo, e o limiar de 80% do pico pega só o miolo, porque a luz é desigual. Pendente: portão relativo ao fundo e limiar que pegue o campo inteiro, conferidos com um gabarito real (luz acesa × apagada).
- **Nitidez nas fotos de coluna lombar:** as quatro fotos de lombar geram o aviso "possivelmente desfocada" (nitidez 4–10, limite 25). O campo de luz sobre a roupa lisa tem pouca textura; o limite pode precisar de ajuste.
- **Câmera no Windows (DirectShow trava):** num Windows 10 do laboratório, o `--testar-camera` mostrou que a webcam funciona pelo Media Foundation (imagem em ~1,4 s) e que o DirectShow trava na leitura da primeira imagem, desligando a câmera. Por isso `camera._backends()` tenta o Media Foundation primeiro, e uma câmera que abriu por um backend nunca é tentada por outro, nem quando a imagem vem preta. A resolução não é mais pedida por padrão (`config.CAMERA_RESOLUCAO = None`), porque pedir outra reinicia a transmissão. No `--testar-camera`, uma sondagem travada é encerrada com `taskkill /T` (árvore de processos): o `python.exe` do `.venv` no Windows é um lançador, e matar só ele deixava o filho travado segurando a câmera, o que fazia todas as aberturas seguintes darem "não abriu".
