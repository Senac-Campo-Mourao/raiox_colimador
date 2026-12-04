# Plano de refatoração

Tarefas para transformar `raiox_colimador.py`, um arquivo único de cerca de 1000 linhas, em um pacote organizado, testado e de acordo com [boas_praticas_python.md](boas_praticas_python.md).

## Regras

1. **O comportamento não muda.** A refatoração reorganiza o código. Para o usuário, o programa deve funcionar exatamente igual: mesma interface, mesmos arquivos, mesmos nomes, mesmos prompts. Mudanças de funcionalidade ficam na seção [Fora do escopo](#fora-do-escopo).
2. **Testes primeiro.** Nenhum código é movido antes da Fase 0 terminar. Os testes da Fase 0 descrevem o comportamento atual e devem continuar passando até o fim.
3. **Uma tarefa por vez, um commit por tarefa.** Ao final de cada tarefa, `pytest` e `ruff check` passam e o programa abre.
4. **Os prompts do Gemini não mudam.** O texto deve chegar ao modelo idêntico, caractere por caractere. Um teste verifica isso.
5. **Marque o progresso** neste arquivo, trocando `[ ]` por `[x]` ao concluir cada tarefa.

## Estrutura alvo

```
raiox_colimador/                  (raiz do repositório)
├── raiox_colimador.py            ponto de entrada; só chama raiox.__main__.main()
├── raiox/
│   ├── __init__.py
│   ├── __main__.py               main(): logging, --testar, janela Tk
│   ├── config.py                 constantes da seção "Configurações"
│   ├── exames.py                 LISTA_EXAMES e filtrar_exames()
│   ├── paciente.py               remover_acentos, limpar_nome, data_nascimento_valida
│   ├── colimacao.py              detectar_colimacao, recortar, suavizar_retangulo
│   ├── imagem.py                 verificar_imagem, ajustar_foto, ajustar_ao_painel
│   ├── camera.py                 abertura e leitura da câmera (sem Tkinter)
│   ├── armazenamento.py          caminhos dos arquivos do exame, laudo, abrir_pasta
│   ├── gemini/
│   │   ├── __init__.py
│   │   ├── cliente.py            chave, cliente, _com_reserva, traduzir_erro, leitura de respostas
│   │   ├── prompts.py            textos e montagem dos prompts das etapas 1 e 2
│   │   ├── pipeline.py           gerar_radiografia_simulada (etapas 1 e 2)
│   │   └── diagnostico.py        testar_conexao (--testar)
│   └── interface/
│       ├── __init__.py
│       └── app.py                SistemaRaioX (só Tkinter e orquestração)
├── tests/
│   ├── dados/                    quadros brutos da câmera usados nos testes
│   └── test_*.py
├── pyproject.toml                configuração do ruff e do pytest
├── requirements.txt
└── requirements-dev.txt          pytest, ruff
```

`raiox_colimador.py` continua existindo, para que `python raiox_colimador.py` siga funcionando. O pacote se chama `raiox` para não colidir com o nome do script.

**Atenção a caminhos:** hoje `PASTA_BASE` e `CAMINHO_CHAVE` usam `Path(__file__).parent`. Dentro de `raiox/config.py`, isso apontaria para `raiox/`. É preciso apontar para a raiz do repositório (`Path(__file__).resolve().parent.parent`), senão os exames e a chave mudam de lugar.

---

## Fase 0: Preparação e rede de segurança

### [x] T0.1 Inicializar o git
- `git init`, conferir com `git status` que `gemini_key.txt`, `exames/` e `.venv/` estão ignorados, e fazer o commit inicial com o código atual.
- **Aceite:** `git ls-files` não lista nenhum segredo nem exame.
- **Depende de:** autorização do usuário para o commit.

### [x] T0.2 Configurar as ferramentas
- Criar `requirements-dev.txt` (`-r requirements.txt`, `pytest`, `ruff`, com versões fixadas).
- Criar `pyproject.toml` com:
  - ruff: `line-length = 99`, regras `E`, `F`, `W`, `I` (imports), `N` (nomes), `B`, `UP`;
  - pytest: `testpaths = ["tests"]`.
- Rodar `ruff check` no código atual **só para registrar** a quantidade de avisos. Não corrigir nada ainda.
- **Aceite:** `ruff check` e `pytest` rodam (o pytest sem testes ainda).

### [x] T0.3 Capturar imagens de teste (usuário)
- Salvar em `tests/dados/` de 3 a 5 quadros **brutos** da câmera (antes do recorte):
  - campo de luz aceso com uma mão ou pé posicionado;
  - campo de luz apagado;
  - imagem escura ou desfocada.
- Os `_CORTE.png` de `exames/` não servem: já estão recortados.
- **Depende de:** o usuário, com a câmera e o colimador reais.
- Enquanto as imagens não chegam, os testes da T0.5 usam imagens sintéticas geradas com numpy.

### [x] T0.4 Testes das funções puras (código atual)
Importar `raiox_colimador.py` como está e testar:
- `remover_acentos`, `limpar_nome` (acentos, símbolos, vazio vira `"paciente"`);
- `data_nascimento_valida` (vazio, formato válido, inválido, data futura);
- `traduzir_erro` (cada tipo de erro conhecido gera a dica certa);
- `obter_chave_gemini` (variável de ambiente, arquivo, nomes alternativos, linha com texto extra). Usar `tmp_path` e `monkeypatch`, **nunca** a chave real;
- `_bytes_da_imagem` e `_texto_da_resposta` com respostas falsas.
- **Aceite:** todos passam sem câmera e sem rede.

### [x] T0.5 Testes de processamento de imagem (código atual)
- `detectar_colimacao`: retângulo claro sobre fundo escuro devolve o retângulo esperado (com margem); imagem escura devolve `None`; área fora do intervalo 2%–85% devolve `None`.
- `verificar_imagem`: sem retângulo dá erro fatal; imagem escura, clara ou borrada gera os avisos certos.
- `ajustar_foto`: mantém forma e tipo da imagem e aproxima o brilho médio do meio da escala.
- `recortar` e `ajustar_ao_painel`: dimensões corretas.
- Depois da T0.3, acrescentar testes com os quadros reais.

### [x] T0.6 Testes do pipeline Gemini (código atual)
Com um cliente falso (mock de `genai.Client`):
- caminho feliz: a etapa 1 recebe o prompt e a foto, a etapa 2 recebe a análise, o PNG é salvo e a análise é devolvida;
- com e sem fratura: as instruções e a temperatura corretas;
- troca de modelo quando o primeiro falha; uma repetição após erro 503;
- etapa 2 sem imagem gera erro com a mensagem do modelo;
- **instantâneo dos prompts:** salvar em `tests/dados/prompts/` o texto exato dos prompts das etapas 1 e 2 (com e sem fratura) e comparar. Este teste garante a regra 4.

---

## Fase 1: Mover para o pacote (sem alterar a lógica)

Em cada tarefa, o código é **recortado e colado**, só com os imports ajustados. Os testes da Fase 0 passam a importar do novo módulo.

### [x] T1.1 `config.py` e `exames.py`
- Mover as constantes de "Configurações" para `raiox/config.py`, corrigindo `PASTA_BASE` e `CAMINHO_CHAVE` para a raiz (ver "Atenção a caminhos").
- Mover `LISTA_EXAMES` para `raiox/exames.py`.
- **Aceite:** um teste confirma que `PASTA_BASE` é `<raiz>/exames`.

### [x] T1.2 `paciente.py`
- `remover_acentos`, `limpar_nome`, `data_nascimento_valida`.

### [x] T1.3 `colimacao.py` e `imagem.py`
- `detectar_colimacao`, `recortar` em `colimacao.py`.
- `verificar_imagem`, `ajustar_foto`, `ajustar_ao_painel` em `imagem.py`.

### [x] T1.4 Pacote `gemini/`
- `cliente.py`: `obter_chave_gemini`, `gemini_configurado`, `_criar_cliente`, `traduzir_erro`, `_com_reserva`, `_bytes_da_imagem`, `_texto_da_resposta`.
- `pipeline.py`: `gerar_radiografia_simulada`.
- `diagnostico.py`: `testar_conexao`.

### [x] T1.5 `interface/app.py` e ponto de entrada
- Mover a classe `SistemaRaioX` para `raiox/interface/app.py`.
- Criar `raiox/__main__.py` com `main()`, contendo o bloco `if __name__ == "__main__":` atual.
- `raiox_colimador.py` passa a ter só o import e a chamada de `main()`.
- **Aceite:** `python raiox_colimador.py`, `python -m raiox` e `python raiox_colimador.py --testar` funcionam.

---

## Fase 2: Separar a lógica da interface

### [x] T2.1 `camera.py`
- Tirar `_tentar_abrir` e `abrir_camera` da classe da interface.
- A função de abertura **não** mostra `messagebox`: devolve a câmera e um estado (`ok`, `imagem_preta`, `nao_encontrada`). A interface decide qual mensagem mostrar.
- **Aceite:** testes com `cv2.VideoCapture` falso cobrem os três estados.

### [x] T2.2 `armazenamento.py`
- Função pura que, a partir do nome, incidência, fratura e data/hora, devolve a pasta e os caminhos `_CORTE.png`, `_RX.png` e `_LAUDO.txt`.
- Função que monta o texto do laudo (cabeçalho + análise).
- Mover `abrir_pasta`.
- **Aceite:** testes confirmam que os nomes gerados são idênticos aos atuais (`RX_<nome>_INC<n>[_FRATURA]_<hhmmss>_...`).

### [x] T2.3 Busca de exames
- Extrair a filtragem de `SistemaRaioX.filtrar_exames` para a função pura `exames.filtrar_exames(lista, termo)`.
- **Aceite:** testes com acentos, maiúsculas e várias palavras.

### [x] T2.4 Suavização da colimação
- Extrair a média ponderada (0,7 anterior + 0,3 novo) de `atualizar_colimacao` para `colimacao.suavizar_retangulo(anterior, novo)`, com o peso em `config.py`.

### [x] T2.5 Preparação da captura
- Extrair de `salvar_exame` a sequência verificar → ajustar → recortar → desfazer espelho para uma função `preparar_recorte(frame, rect)` fora da interface.
- `salvar_exame` fica só com: ler os campos, mostrar diálogos, chamar as funções, atualizar a tela.
- **Aceite:** `salvar_exame` com menos de 50 linhas; `preparar_recorte` testada.

### [x] T2.6 Dividir o pipeline Gemini
- `prompts.py`: constantes e funções `montar_prompt_etapa_1(com_fratura)`, `montar_prompt_etapa_2(analise, com_fratura)`, `sistema_etapa_1()`.
- `pipeline.py`: `analisar_posicionamento()` (etapa 1), `gerar_imagem()` (etapa 2) e `gerar_radiografia_simulada()` chamando as duas e salvando o PNG.
- **Aceite:** o teste de instantâneo dos prompts (T0.6) continua passando sem alterar os arquivos de referência.

---

## Fase 3: Qualidade

### [x] T3.1 Logging
- Trocar todos os `print()` por `logging` (`logger = logging.getLogger(__name__)` em cada módulo).
- Configurar o logging em `main()`. `testar_conexao` pode continuar usando `print`, porque a saída dele é para o terminal.
- Garantir que a chave nunca aparece no log.

### [x] T3.2 Exceções específicas
- Revisar cada `except Exception`:
  - `_com_reserva`: capturar os erros da biblioteca (`google.genai.errors.APIError` e erros de rede). Confirmar os nomes na versão instalada antes de usar.
  - `_texto_da_resposta`: capturar só o que `resposta.text` pode lançar.
  - Manter amplo, com `logger.exception`, apenas no laço de vídeo e na thread de geração.
- **Feito de outro jeito:** `com_reserva` continuou com `except Exception` (comentado). A biblioteca lança erros de vários pacotes (`google.genai.errors`, `httpx2`, `pydantic`) além dos `RuntimeError` das próprias etapas; restringir a captura faria algumas falhas deixarem de tentar o modelo reserva, o que mudaria o comportamento. `texto_da_resposta` passou a capturar só `AttributeError`, `TypeError` e `ValueError`, e `abrir_pasta_exame` só `OSError`.

### [x] T3.3 Estilo e documentação
- Rodar `ruff format` e corrigir o `ruff check`.
- Docstrings no padrão PEP 257 em todas as funções públicas.
- Imports no padrão do guia (padrão / terceiros / locais).
- **Aceite:** `ruff check` sem avisos.

---

## Fase 4: Validação e documentação

### [x] T4.1 Validação final
- **Parte automática concluída:** `pytest` (197 testes em 30/11/2026), `ruff check .` e `ruff format --check .` passam.
- **`--testar` real concluído (30/11/2026):** chave e modelos funcionam, depois da troca de modelos (veja "Depois da refatoração") e da ativação do faturamento.
- **Teste manual no Windows 10 do laboratório (30/11/2026), pelo código-fonte:** a câmera abre pelo Media Foundation, a captura com fratura gerou o RX e o laudo (`exames\paciente\2026-11-30\RX_paciente_INC3_FRATURA_221350_*`).
- **Validação final no Windows concluída em 02/12/2026**, conforme informado pelo usuário.
- `pytest` e `ruff check` passam.
- `python raiox_colimador.py --testar` funciona.

### [x] T4.2 Atualizar o contexto
- Atualizar [fluxograma.md](fluxograma.md) com os novos módulos.
- Atualizar a tabela de estrutura e os comandos (`pytest`, `ruff`) no [AGENTS.md](../AGENTS.md).
- Remover de [boas_praticas_python.md](boas_praticas_python.md) as divergências que deixaram de existir.

---

## Depois da refatoração (feito em 30/11/2026)

Mudanças de funcionalidade feitas depois da Fase 3, a pedido do usuário:

- **Modelos Gemini:** chaves novas não podem mais usar o `gemini-2.5-flash`. Agora `MODELOS_VISAO = ["gemini-3.8-flash", "gemini-3.5-flash"]` e `MODELOS_IMAGEM = ["gemini-3.1-flash-image", "gemini-3-pro-image"]`. A geração de imagem exige faturamento ativo (no plano gratuito, a cota é zero).
- **Instalador do Windows:** PyInstaller + Inno Setup, gerado pelo GitHub Actions ao publicar uma tag `v*`. Pastas do programa instalado, chave digitada na primeira abertura, log em arquivo. Veja [instalador.md](instalador.md) e o guia do usuário em [`instalador/README.md`](../instalador/README.md).
- **Interface:** cabeçalho com o logotipo do Senac PR, botões sob o vídeo (cabe em 1366x768), janela maximizada, imagens ajustadas ao espaço livre, rodapé com os créditos da turma, ícones desenhados (`interface/icones.py`).
- **Câmera:** botão ⚙ Câmera com miniaturas para escolher a webcam (guardada em `preferencias.json`); Media Foundation antes do DirectShow, que trava no Windows 10 do laboratório; sem pedir resolução nem MJPG; espera de até 3 s; aviso quando a câmera para; `--testar-camera` com cada tentativa num processo separado. Veja "Limitações conhecidas" em [fluxograma.md](fluxograma.md).

## Próximos passos

1. Gerar o instalador: `git tag v1.0.1 && git push origin v1.0.1` (o repositório é público, então a Release também será). Se o workflow falhar ao criar a Release, liberar **Settings → Actions → General → Workflow permissions → Read and write**.
2. Instalar no Windows do laboratório e repetir o teste manual com o programa instalado (chave em `%APPDATA%\RaioX`, exames em `Documentos\RaioX\exames`).
3. Fazer o merge de `refatoracao` em `main` (hoje o `main` não tem nada do pacote `raiox/`).
4. Opcional: ícone `.ico` do executável a partir do logotipo.

## Tarefas pendentes (pedidas em 02/12/2026)

Levantadas depois do uso no laboratório em 02/12/2026, a partir do `raiox.log` do programa instalado (Windows 10). Cada uma é uma mudança de funcionalidade, com tarefa e commit próprios.

### [ ] P1 Descobrir se o travamento depois da foto é da câmera ou do programa
O que o log de 02/12 mostra:
- "A câmera parou de enviar imagem" apareceu 17 vezes. Em 8 delas, foi de 35 s a 2 min depois de um RX salvo (ex.: RX às 20:16:29, parada às 20:17:29). Nas outras, aconteceu sem nenhuma captura, de 10 a 30 s depois de abrir o programa (20:57:14 → 20:57:42; 21:30:32 → 21:30:43). Então a parada **não depende só da foto**.
- Depois da parada, procurar de novo dá "não abriu" em todas as câmeras e backends: a webcam continua presa. Só volta ao fechar e abrir o programa.
- Duas cópias do programa abertas ao mesmo tempo (21:23:31/21:23:32, 21:47:58/21:47:58, 20:12:14 duplicado): a segunda dá "abriu, mas nenhuma leitura deu certo". Provável clique duplo no atalho.
- Às 21:37:42, o `gemini-3.8-flash` ficou 3 min sem responder até o timeout (`TIMEOUT_GEMINI_MS = 180000`). O reserva respondeu, mas o programa foi reaberto às 21:41:03, antes de salvar o RX. Para o usuário, isso também parece um travamento.

Passos:
- Registrar no log o momento da foto, o fim do processamento e o tempo de cada leitura da câmera (`read()` lento ou falho), para separar "a janela congelou" de "a câmera parou".
- Testar a webcam sozinha por 10 min com outro programa (Câmera do Windows) e com um script só de leitura, sem Gemini.
- Verificar economia de energia do USB (Gerenciador de Dispositivos → Hubs USB → "Permitir que o computador desligue este dispositivo").
- Impedir duas cópias abertas ao mesmo tempo (mutex no Windows) ou avisar quando a câmera já está em uso.
- Avaliar um timeout menor para a etapa 1 (3 min é muito tempo parado).

### [x] P2 Tela de carregamento depois da foto
- Depois de clicar em capturar, mostrar uma tela ou um painel de "Gerando radiografia..." até o RX aparecer. Hoje a geração leva de 15 a 30 s, e até 3 min quando um modelo trava.
- Mostrar a etapa atual (analisando posicionamento → gerando imagem) e o tempo decorrido. Bloquear nova captura enquanto isso.
- Continua na thread de trabalho com `fila_resultado`; a interface só é alterada na thread principal.

Feito em 03/12/2026: painel sobre o recorte congelado (`app.mostrar_carregando`) com a etapa, uma barra indeterminada, o tempo decorrido e um aviso depois de `config.AVISO_DEMORA_S`. O pipeline avisa as etapas por `ao_progresso`, inclusive quando passa para o modelo reserva. O tempo total da geração vai para o log, o que ajuda na P1. Veja "Threads e concorrência" em [fluxograma.md](fluxograma.md).

### [x] P3 Tela de log ao vivo
- Janela ou aba que mostra o log enquanto o programa roda (um `logging.Handler` que manda as linhas para uma fila lida pela interface com `after`).
- Botões para copiar o log e abrir a pasta do `raiox.log`.
- No programa instalado não existe terminal: é a única forma de ver o log sem procurar o arquivo em `%APPDATA%\RaioX`.
- Não pode mostrar a chave (o log já não a registra).

Feito em 03/12/2026: `log_ao_vivo.MemoriaLog` guarda as últimas linhas, e `interface/janela_log.py` as mostra ao vivo, com copiar e abrir a pasta. Por padrão, mostra só erros e avisos, com a contagem de cada um; "Mostrar tudo" inclui as mensagens informativas. Ela abre pelo botão "log", discreto, no canto direito do rodapé ou pelo Ctrl+Shift+L. Veja "Logging" em [fluxograma.md](fluxograma.md).

### [ ] P4 Melhorar a captura da colimação
Casos do log de 02/12 em que a análise não encontrou o campo de luz certo:
- 20:54: "no collimated x-ray light field visible": o recorte pegou a sala e a pessoa.
- 20:55: campo de luz acima da cabeça, na parede.
- 21:26: "severe photographic overexposure": o recorte saiu estourado (branco), sem anatomia visível.
- 21:55: campo vazio, sem paciente.

Somar a isso as falhas conhecidas com fundo claro (`cranio_ap`, `cranio_pa`, `cervical_ap`) e o aviso de nitidez nas fotos de lombar (veja "Fora do escopo"). Ideias: ajustar a exposição da foto antes do recorte, recusar a captura quando o recorte está estourado ou sem campo de luz, e usar as fotos de 02/12 como novos casos de teste.

Câmera: Aitek Webcam Intuitive (720p, foco fixo), presa ao colimador. A distância até a placa varia com o exame: tórax a 1,8 m, crânio e cervical a cerca de 1 m. Em 02/12 a câmera entregou 640×480 (o programa não pede resolução).

Feito em 03/12/2026:
- [x] Forma de campo: `colimacao.forma_de_campo` só aceita manchas que preenchem ≥60% do menor retângulo que as contém, com lados até 3:1. Testa da maior para a menor, então um campo menor é achado mesmo com a sala iluminada maior. Nenhum retângulo das 16 fotos de teste mudou.
- [x] Campo estourado: `verificar_imagem` avisa quando mais de 20% do recorte tem cinza ≥250. O `joelho_perfil` passou a receber o aviso (34%); referência regenerada.
- [x] Foto inteira de cada captura em `PASTA_FOTOS_INTEIRAS`, junto com o log (as 300 mais recentes).
- [x] Corrigida a causa documentada da falha em crânio e cervical: campo pequeno demais (1,8% < 2%), não fundo claro.

Falta:
- [ ] Com a câmera: testar 1280×720 pelo Media Foundation e, se funcionar, oferecer a escolha da resolução.
- [x] Gabarito das 16 fotos de teste medido por IoU (T1 em [p4_colimacao.md](p4_colimacao.md)); falta a conferência do usuário e acrescentar fotos reais da Aitek (de `fotos_inteiras`).
- [x] Área mínima (1%) e junção de pedaços vizinhos (crânio e cervical): 16/16 fotos de teste acertam o gabarito (T2 em [p4_colimacao.md](p4_colimacao.md), 04/12/2026).
- [ ] Recalibrar a área mínima e a forma de campo com as fotos reais da Aitek.
- [ ] Etapa 1 devolver `ANATOMY_VISIBLE: NO` para campo vazio ou fora do paciente, sem gerar a imagem.

### [x] P5 Prompt de geração: anéis e outros objetos de metal
- Na etapa 2, objetos de metal visíveis na foto (anéis, relógios, pulseiras, brincos, colares, zíperes, botões de metal, piercings) devem aparecer no RX como imagens radiopacas (brancas, de bordas nítidas), na posição em que estão.
- É um erro de preparo do paciente que o aluno precisa ver. A etapa 1 precisa listar esses objetos para a etapa 2.
- Mudança intencional dos prompts: regenerar as referências com `ATUALIZAR_PROMPTS=1 pytest tests/test_gemini_pipeline.py -k prompts` e explicar no commit.

Feito em 03/12/2026: a etapa 1 devolve `METAL_OBJECTS` (forma e posição de cada objeto, ou "none"), e a etapa 2 desenha cada um em branco puro (#FFFFFF), de bordas nítidas, mais claro que osso. O fecho do prompt agora diz para apagar unhas e reflexos, mas manter o metal. Referências dos prompts regeneradas.

### [x] P6 Prompt de geração: outras partes do corpo no campo
- Qualquer parte do corpo dentro do campo de luz deve aparecer no RX, mesmo que não seja a região do exame: dedos ou a mão de quem segura o paciente, a outra mão, o outro pé.
- Exemplo do log, às 21:40: "right hand placed directly over the dorsal aspect of the left hand": as duas mãos sobrepostas devem aparecer.
- Mesma regra de regenerar as referências dos prompts (P5).

Feito em 03/12/2026: a etapa 1 devolve `OTHER_BODY_PARTS_IN_FIELD` (posição e o que cada parte sobrepõe), e a etapa 2 desenha cada parte com ossos e partes moles próprios, sobrepondo os ossos onde há sobreposição. As frases que falavam de "the limb" no fundo preto e no fecho passaram a falar de "the body parts", para o modelo não apagar a outra mão. Referências dos prompts regeneradas.

### [ ] P7 Etapa 2 fiel à foto (trava de geometria)
Caso de 03/12/2026 às 18:04: a foto (recorte) mostrava um rosto **de frente**, cortado no canto inferior esquerdo, com a parede ocupando o resto. A etapa 1 analisou certo ("frontal view", "light field absent"), mas a etapa 2 gerou um crânio **de perfil**, inteiro e centralizado, com outro modelo de óculos. O modelo de imagem desenhou a radiografia típica em vez de converter a foto.

Feito em 03/12/2026: as regras da etapa 2 começam com uma "GEOMETRY LOCK". Ela pede uma conversão imagem a imagem, com o mesmo enquadramento, posição, tamanho e cortes nas bordas, e a mesma projeção vista pela câmera, nunca a projeção de livro. Pede também só a anatomia visível, sem completar nem recentralizar. A análise passa a servir só para identificar a anatomia, o metal e as outras partes do corpo; a geometria vem da foto. O termo "limb" foi trocado por "body part", porque o prompt vale para qualquer região. Referências dos prompts regeneradas.

Falta validar com o Gemini real, recapturando o mesmo caso. Se o modelo ainda trocar a projeção, as próximas opções são: enviar a imagem antes do texto, encurtar o prompt ou preferir o `gemini-3-pro-image`, que segue melhor a imagem de entrada, porém é mais caro. Desta captura também vem um exemplo para a T4: sem campo de luz, a detecção aceitou a parede, e a etapa 1 percebeu ("light field absent").

## Fora do escopo

Mudanças de funcionalidade, para depois da refatoração e em tarefas próprias:

- Gravar a data de nascimento (no nome da pasta ou no laudo). Decisão pendente do usuário.
- Incluir o exame selecionado no nome do arquivo. Decisão pendente do usuário.
- Remover `_FRATURA` do nome do arquivo, porque ele entrega o gabarito ao aluno.
- Mover os prompts para arquivos de texto editáveis sem mexer no código.
- Melhorar a detecção do campo de luz pequeno com fundo claro: falha nas fotos `cranio_ap`, `cranio_pa` e `cervical_ap` (veja "Limitações conhecidas" em [fluxograma.md](fluxograma.md)).
- Rever `NITIDEZ_MIN`: as quatro fotos de coluna lombar geram aviso de desfoque (nitidez 4–10, limite 25).
