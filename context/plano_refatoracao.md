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

### [ ] T4.1 Validação final
- **Parte automática concluída:** `pytest` (197 testes em 30/11/2026), `ruff check .` e `ruff format --check .` passam.
- **`--testar` real concluído (30/11/2026):** chave e modelos funcionam, depois da troca de modelos (veja "Depois da refatoração") e da ativação do faturamento.
- **Teste manual no Windows 10 do laboratório (30/11/2026), pelo código-fonte:** a câmera abre pelo Media Foundation, a captura com fratura gerou o RX e o laudo (`exames\paciente\2026-11-30\RX_paciente_INC3_FRATURA_221350_*`).
- **Pendente (usuário):** capturar **sem** fratura e com o nome preenchido; conferir o laudo e os nomes dos arquivos; conferir se o marcador R/L do RX corresponde ao lado real do paciente.
- `pytest` e `ruff check` passam.
- `python raiox_colimador.py --testar` funciona.
- **Teste manual (usuário):** abrir com a câmera, capturar com e sem fratura, conferir o RX, o laudo e os nomes dos arquivos em `exames/`.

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

1. Terminar a T4.1 (itens pendentes acima) e marcá-la como concluída.
2. Gerar o instalador: `git tag v1.0.0 && git push origin v1.0.0` (o repositório é público, então a Release também será). Se o workflow falhar ao criar a Release, liberar **Settings → Actions → General → Workflow permissions → Read and write**.
3. Instalar no Windows do laboratório e repetir o teste manual com o programa instalado (chave em `%APPDATA%\RaioX`, exames em `Documentos\RaioX\exames`).
4. Fazer o merge de `refatoracao` em `main` (hoje o `main` não tem nada do pacote `raiox/`).
5. Opcional: ícone `.ico` do executável a partir do logotipo.

## Fora do escopo

Mudanças de funcionalidade, para depois da refatoração e em tarefas próprias:

- Gravar a data de nascimento (no nome da pasta ou no laudo). Decisão pendente do usuário.
- Incluir o exame selecionado no nome do arquivo. Decisão pendente do usuário.
- Remover `_FRATURA` do nome do arquivo, porque ele entrega o gabarito ao aluno.
- Mover os prompts para arquivos de texto editáveis sem mexer no código.
- Melhorar a detecção do campo de luz pequeno com fundo claro: falha nas fotos `cranio_ap`, `cranio_pa` e `cervical_ap` (veja "Limitações conhecidas" em [fluxograma.md](fluxograma.md)).
- Rever `NITIDEZ_MIN`: as quatro fotos de coluna lombar geram aviso de desfoque (nitidez 4–10, limite 25).
