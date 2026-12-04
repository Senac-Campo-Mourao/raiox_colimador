# P4: melhorar a captura da colimação

Registro da conversa de 03/12/2026 sobre a tarefa P4 do [plano_refatoracao.md](plano_refatoracao.md): diagnóstico da detecção do campo de luz, a câmera que será usada, o que já foi feito e as tarefas que faltam. Leia antes de mexer em `raiox/colimacao.py`, na verificação da imagem (`raiox/imagem.py`) ou na abertura da câmera.

## Problema

Casos do log do laboratório em 02/12/2026 em que o recorte não pegou o campo de luz certo:

| Hora | O que a etapa 1 do Gemini descreveu |
|---|---|
| 20:54 | "no collimated x-ray light field visible": o recorte pegou a sala e a pessoa |
| 20:55 | Campo de luz acima da cabeça, na parede |
| 21:26 | "severe photographic overexposure": recorte estourado (branco), sem anatomia |
| 21:55 | Campo vazio, sem paciente |

Além desses casos, há as três fotos de teste que não detectam nada (`cranio_ap`, `cranio_pa`, `cervical_ap`) e o aviso de "desfocada" nas quatro fotos de lombar.

## Como a detecção funciona (`colimacao.detectar_colimacao`)

Roda a cada quadro do vídeo (20 ms), sobre o quadro espelhado do preview:

1. Converte para tons de cinza e aplica desfoque gaussiano (σ=3).
2. Considera a luz acesa só se o percentil 99 do brilho for ≥ 90.
3. Faz o limiar em `FATOR_LIMIAR_COLIMACAO` (80%) do percentil 99. A premissa é que **o campo é a região mais clara da imagem**.
4. Aplica um fechamento com um quadrado de 6% do lado menor, para tapar o cabelo, as sombras e a cruz do colimador. Depois, uma abertura 7×7 remove as manchas pequenas.
5. Monta os candidatos: cada mancha com pelo menos `AREA_PEDACO_COLIMACAO` (0,3%) e cada grupo de manchas vizinhas (vão até `DISTANCIA_PEDACOS_COLIMACAO` = 0,75 vez o maior lado do pedaço menor). Escolhe o candidato com mais área clara cujo contorno convexo tenha área entre `AREA_MIN_COLIMACAO` (1%) e `AREA_MAX_COLIMACAO` (85%) e **forma de campo** (`forma_de_campo`). Os grupos e o contorno convexo vieram na T2, em 04/12.
6. Devolve o retângulo envolvente, tirando uma margem de 1,5% de cada lado.
7. No vídeo, `suavizar_retangulo` combina 0,7 do retângulo anterior com 0,3 do novo.

Na captura, `imagem.verificar_imagem` dá erro quando não há retângulo. Dá aviso (o aluno pode continuar) nestes casos:

- brilho médio fora de 40–225;
- nitidez abaixo de 25;
- mais de 20% do recorte estourado (cinza ≥ 250), acrescentado em 03/12.

### Por que falha

- **Crânio e cervical (fotos de teste):** a máscara isola bem o campo, mas ele ocupa só 1,8% da foto, abaixo do mínimo de 2%. No `cranio_ap`, o rosto, mais escuro, ainda parte o campo em dois pedaços de 0,9%. **Não é fundo claro**, como dizia a documentação antiga.
- **Sala, parede, campo fora do paciente:** como a detecção supõe que o campo é a região mais clara, uma janela ou parede iluminada compete com ele. O filtro de forma impede que uma mancha irregular vire "campo", mas não recupera um campo mais escuro que o fundo.
- **Estourado:** a exposição automática da webcam estoura o campo. Antes de 03/12, só o brilho médio acima de 225 gerava aviso.
- **Campo vazio:** é um retângulo de luz válido. Só a análise do Gemini percebe que não há anatomia.

### Medidas nas 16 fotos de teste

Os campos verdadeiros preenchem de 73% a 93% do menor retângulo que os contém, e a proporção entre os lados vai até 1,95 (pé). Daí os limites `PREENCHIMENTO_MIN_COLIMACAO = 0.60` e `PROPORCAO_MAX_COLIMACAO = 3.0`. O `joelho_perfil` tem 34% do recorte estourado com brilho médio de 220, o que antes não gerava aviso nenhum.

**As fotos de teste não representam a montagem real:** foram tiradas de pé, com celular na vertical (964×1280), e não da posição do colimador.

## A câmera

- **Modelo:** Aitek Webcam Intuitive, 720p, foco fixo, com tampa de privacidade. O ângulo de visão não foi encontrado; webcams 720p parecidas ficam entre 65° e 78° na diagonal.
- **Montagem:** presa **ao colimador** da máquina de raio-X. A distância do vidro do colimador até a placa varia com o exame: **tórax a 1,8 m**, **crânio e cervical a cerca de 1 m**.
- **Resolução usada hoje:** no log de 02/12, todas as 32 aberturas entregaram **640×480**. O programa não pede resolução (`CAMERA_RESOLUCAO = None`), porque pedir reinicia a transmissão e o DirectShow travava. Então o driver entrega o padrão dele.

### Consequências da câmera no colimador

- **A câmera vê a mesma projeção que o tubo.** Ela e o feixe partem praticamente do mesmo ponto, então a rotação, a angulação e a ampliação aparecem na foto como apareceriam no raio-X. É isso que deixa a simulação realista. Monte a câmera o mais perto possível do eixo da luz.
- **A fração do campo na imagem não depende da distância.** O campo e a área vista pela câmera crescem juntos com a distância. A fração depende só da abertura das lâminas: estimativa de cerca de 4% no tórax e cerca de 6% no crânio.
- **O campo fica perto do centro da imagem,** deslocado só pela distância entre a câmera e o eixo da luz. É uma pista para rejeitar a sala e a parede, mas só pode ser usada com fotos reais (nas de teste, o campo está fora do centro).
- **No tórax, a luz é mais fraca:** a 1,8 m chega cerca de 3× menos luz que a 1 m, e a sala compete mais com o campo.

### Tamanho estimado do recorte (campo de luz em pixels)

| Exame | Distância | Campo | 640×480 (hoje) | 1280×720 | 1920×1080 |
|---|---|---|---|---|---|
| Crânio | 1,0 m | 24×30 cm | ~145×180 | ~220×275 | ~330×410 |
| Cervical | 1,0 m | 18×24 cm | ~110×145 | ~165×220 | ~245×330 |
| Tórax | 1,8 m | 35×43 cm | ~115×145 | ~180×220 | ~265×325 |

Conta feita com ângulo de 78° na diagonal; com 65°, os valores sobem cerca de 25%. Passar de 640×480 para 720p dá cerca de 2,3× mais pixels no recorte enviado ao Gemini. É o maior ganho possível sem trocar de câmera.

### Impacto de oferecer a escolha da resolução

- O OpenCV não lista as resoluções suportadas: é preciso pedir cada uma e conferir o que volta. Cada tentativa leva 1–2 s e, no DirectShow, pode travar. A busca deve rodar em processo separado com tempo limite, como no `--testar-camera`.
- Pedir resolução ao abrir acrescenta cerca de 1 s. Deve valer só quando houver uma escolha e só no Media Foundation.
- Em 720p, a detecção processa 3× mais pixels a cada 20 ms. Ela deve rodar numa cópia reduzida do quadro.
- A redução de ruído (`ajustar_foto`) na foto inteira fica mais lenta. Ela deve ser aplicada só no recorte.

## Feito em 03/12/2026

- **Forma de campo** (`colimacao.forma_de_campo`): o contorno precisa preencher ≥ 60% do menor retângulo que o contém (aceita campo girado), com lados até 3:1. Os contornos são testados do maior para o menor, então um campo menor é encontrado mesmo com a sala iluminada maior. Nenhum retângulo das 16 fotos mudou.
- **Aviso de campo estourado:** aparece quando mais de 20% do recorte tem cinza ≥ 250 (`NIVEL_ESTOURADO`, `ESTOURADO_MAX`). Decisão do usuário: **aviso, não erro**. A referência do `joelho_perfil` foi regenerada.
- **Foto inteira de cada captura:** vai para `config.PASTA_FOTOS_INTEIRAS`, junto com o log (`%APPDATA%\RaioX\fotos_inteiras`), "para esconder" do aluno. Detalhes:
  - é gravada antes da verificação, inclusive quando o campo não é detectado;
  - fica na orientação real da câmera, como as fotos de `tests/dados/fotos/`;
  - só as `FOTOS_INTEIRAS_MAX` (300) mais recentes são guardadas;
  - o log registra o caminho, a resolução e o retângulo detectado.
- **Documentação:** corrigida a causa da falha de crânio e cervical em [fluxograma.md](fluxograma.md).

### Foto enviada a cada etapa (decisão de 03/12/2026)

A etapa 1 recebe a **foto inteira** da câmera, ajustada, sem espelho, em JPEG (`QUALIDADE_JPEG_ETAPA_1`). A etapa 2 recebe **só o recorte** (`_CORTE.png`). Com a foto inteira, a análise pode avaliar a centralização e se o campo está aberto ou fechado demais (`COLLIMATION_CUTOFFS`). Também fica mais fácil perceber que o recorte pegou a sala ou a parede, o que prepara a T4. O prompt da etapa 1 explica que o campo é o retângulo de luz e pede as posições em relação às bordas do campo, que na etapa 2 são as bordas da imagem.

## Tarefas que faltam

### T1. Gabarito do campo de luz

**Situação (03/12/2026):** implementada, aguardando a conferência do usuário.

- Gabarito em `tests/dados/esperado/gabarito_colimacao.json`, com `"conferido": false`.
- Medida (IoU, espelhamento) em `tests/gabarito.py`; teste em `tests/test_gabarito_colimacao.py`.
- Ferramentas: `python -m tests.ferramentas.marcar_gabarito`, que abre uma janela e marca com o mouse; ao passar por todas as fotos, grava `"conferido": true`. E `python -m tests.ferramentas.relatorio_gabarito [--imagens PASTA]`, que mostra o IoU de cada foto e gera imagens com o gabarito em verde e a detecção em vermelho.
- **Rascunho:** nas 13 fotos que acertam, o retângulo veio da máscara de detecção, sem a margem de 1,5%. Nas 3 que falham, veio da união dos pedaços da máscara em volta do campo. Tórax e lombar foram conferidos num mapa de contraste. **Como o rascunho das 13 vem da própria detecção, o IoU de 0,94–0,96 delas está inflado até a conferência humana.**
- Resultado atual (após a T2): 16/16 com IoU ≥ 0,8.


**Objetivo:** medir se a detecção acerta o campo, e não só se ela repete o comportamento de antes. Hoje [`tests/dados/esperado/colimacao.json`](../tests/dados/esperado/colimacao.json) guarda o que a detecção **faz**, inclusive as três falhas. Qualquer mudança na detecção quebra esse teste, mesmo uma melhora, e ele não diz se ficou melhor ou pior.

**O que é o gabarito:** para cada foto, o retângulo do campo de luz marcado por uma pessoa. Ele fica num arquivo próprio (`tests/dados/esperado/gabarito_colimacao.json`), em coordenadas da foto como está no disco (orientação real, sem espelho). O teste espelha o retângulo ao comparar, porque a detecção roda sobre o quadro espelhado (`conftest.ler_foto`).

**Como marcar:**

- **Ferramenta de marcação:** um script em `tests/ferramentas/`, que não faz parte do programa, abre cada foto numa janela do OpenCV (`cv2.selectROI`; o `opencv-python` instalado tem interface gráfica). A pessoa arrasta o mouse sobre o campo de luz e confirma com Enter; se a foto já estiver marcada, o retângulo anterior aparece. Serve também para as fotos novas que vierem de `fotos_inteiras`.
- **Rascunho do agente:** para começar, o agente pode propor os retângulos, usando a detecção atual como ponto de partida nas 13 fotos que acertam e marcando à mão as 3 que falham. Depois gera uma imagem de conferência com o gabarito em verde e a detecção em vermelho. **O gabarito só vale depois que o usuário conferir.**

**Como medir: IoU (interseção sobre união).** É a área em comum entre a detecção e o gabarito, dividida pela área total coberta pelos dois:

- 1,0 = coincidem; 0 = não se tocam;
- um retângulo deslocado em 10% da largura dá cerca de 0,82;
- um retângulo que pega só a metade do campo dá 0,5.

O teste exige **IoU ≥ 0,8** em cada foto. As três fotos que falham hoje entram como `xfail` (falha conhecida), para o teste já existir antes da T2 corrigi-las. A T2 tira o `xfail`.

**O que muda com isso:**

- o `colimacao.json` continua existindo como referência do comportamento, mas deixa de ser o critério de acerto;
- toda mudança na detecção (T2, T3c, pista do centro) passa a ser julgada pelo IoU;
- um relatório (`pytest -k gabarito -v`, ou um script que imprime o IoU de cada foto) mostra quais fotos melhoraram ou pioraram.

### T2. Crânio e cervical

**Situação (04/12/2026):** feita. As 16 fotos acertam o gabarito (IoU 0,94–0,96) e os 13 retângulos que já acertavam não mudaram. O `colimacao.json` foi regenerado só para `cervical_ap`, `cranio_ap` e `cranio_pa`; o `cranio_pa` passa a ter o aviso de campo estourado (21%). Como foi feito:

- **Área mínima** de 2% para 1%, medida no contorno convexo. O campo de cervical de teste ocupa 2,4%; com a câmera no colimador, a estimativa é de 4% a 6%.
- **Pedaços vizinhos** são avaliados juntos. O vão é medido em relação ao tamanho dos pedaços, e não da imagem, porque no crânio o rosto pode tomar boa parte da largura do campo. Manchas menores que 0,3% são ignoradas.
- **Forma de campo** passou a usar o contorno convexo: ele preenche ≥ 72% do menor retângulo (`PREENCHIMENTO_MIN_COLIMACAO`) e a parte clara cobre ≥ 40% dele (`SOLIDEZ_MIN_COLIMACAO`). Nas fotos, o convexo preenche 76% a 98%; uma mancha em L, cerca de 68%. **A folga é pequena dos dois lados**: se uma foto real de crânio com o cabelo tapando um canto falhar, este é o primeiro número a olhar.
- Testes novos: campo partido pelo rosto (sintético) e manchas distantes que não se juntam. Tempo da detecção num quadro de 640×480: cerca de 6 ms.

Plano original: baixar `AREA_MIN_COLIMACAO` para cerca de 0,5% e juntar à mancha principal os pedaços vizinhos, desde que o conjunto mantenha a forma de campo. Meta: IoU ≥ 0,8 nas 16 fotos. Regenerar o `colimacao.json` e explicar no commit.

### T3. Resolução da câmera

- **a.** `--testar-camera --resolucao 1280x720`: pede a resolução só pelo Media Foundation e registra a resolução recebida e o tempo da primeira imagem. Para rodar no laboratório com a Aitek.
- **b.** Escolha da resolução na janela ⚙ Câmera:
  - testa 640×480, 1280×720 e 1920×1080 em processo separado, com tempo limite;
  - mostra só as que funcionaram;
  - guarda a escolha em `preferencias.json`.
  
  Sem escolha, o programa continua sem pedir resolução. Se a resolução escolhida falhar, volta ao padrão com aviso no log.
- **c.** Detecção numa cópia reduzida do quadro (até 640 px de largura), com o retângulo convertido de volta. Redução de ruído só no recorte. O recorte enviado ao Gemini continua na resolução cheia.

### T4. Campo vazio ou fora do paciente (`ANATOMY_VISIBLE`)

A etapa 1 passa a devolver `ANATOMY_VISIBLE: YES/NO`. Com `NO`, a etapa 2 não é chamada: o aluno vê "Nenhuma parte do corpo dentro do campo de luz. Posicione o paciente e capture de novo." e o laudo é salvo com a análise e o motivo. É uma mudança intencional dos prompts: regenerar as referências com `ATUALIZAR_PROMPTS=1 pytest tests/test_gemini_pipeline.py -k prompts`.

### T5. Documentação e commits

Atualizar [fluxograma.md](fluxograma.md), [plano_refatoracao.md](plano_refatoracao.md) e [instalador.md](instalador.md). Um commit por tarefa (T1+T2, T3, T4), com `pytest` e `ruff` passando.

### Fora da P4 por enquanto (precisa de fotos reais da Aitek)

- Usar a proximidade do centro da imagem como pista para escolher o campo.
- Recalibrar a nitidez (aviso das lombares) e a área mínima com a câmera real.
- Medir o ângulo de visão real: fotografar uma trena a uma distância conhecida.

### Decisões pendentes (em 03/12/2026)

1. T3b agora (desligada até haver escolha) ou só depois do teste no laboratório? Recomendação: agora.
2. T4: salvar o laudo quando não houver anatomia? Recomendação: salvar.
