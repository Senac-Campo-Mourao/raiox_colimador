# AGENTS.md

Instruções para agentes de LLM que trabalham neste repositório.

## Objetivo do projeto

Simular um exame de raio-X para o ensino de posicionamento radiológico. Uma webcam filma a mesa de exame. O programa detecta o campo de luz do colimador, recorta essa área e usa o Google Gemini para gerar uma radiografia digital simulada. A radiografia **preserva os erros de posicionamento** do aluno e pode incluir uma fratura aleatória. Nenhuma radiação é usada.

## Contexto

Antes de alterar o código, leia os arquivos da pasta [`context/`](context/):

- [`context/fluxograma.md`](context/fluxograma.md): fluxo completo do programa, da câmera ao RX gerado, com as funções envolvidas, os arquivos de saída e o modelo de threads.
- [`context/boas_praticas_python.md`](context/boas_praticas_python.md): regras de estilo, nomenclatura, imports, documentação, erros/logs e testes que todo código novo ou alterado deve seguir.
- [`context/plano_refatoracao.md`](context/plano_refatoracao.md): tarefas da refatoração em andamento, com regras, estrutura alvo e critérios de aceite. Marque `[x]` ao concluir cada tarefa.

Ao adicionar documentação de contexto (decisões, requisitos, protocolos radiológicos, prompts), crie o arquivo em `context/` e liste-o acima.

## Estrutura

| Caminho | Descrição |
|---|---|
| `raiox_colimador.py` | Aplicação inteira: interface Tkinter, captura OpenCV, detecção do colimador, pipeline Gemini |
| `context/` | Documentação de contexto para agentes |
| `exames/` | Saída gerada em tempo de execução (`<paciente>/<data>/`). Não editar manualmente |
| `gemini_key.txt` | Chave da API Gemini. **Segredo: nunca ler, exibir, copiar ou versionar** |

## Como executar

O ambiente virtual fica em `.venv/` e é criado com o [uv](https://docs.astral.sh/uv/), usando um Python gerenciado pelo próprio uv. O Python do sistema não tem `tkinter` nem `venv` instalados.

```bash
uv venv --python 3.14 --python-preference only-managed .venv   # só na primeira vez
uv pip install -r requirements.txt
source .venv/bin/activate

python raiox_colimador.py            # abre a interface (exige câmera)
python raiox_colimador.py --testar   # testa a biblioteca, a chave e os modelos, sem câmera
```

Ao adicionar ou atualizar uma dependência, fixe a versão em `requirements.txt`.

A chave vem da variável `GEMINI_API_KEY` ou de `gemini_key.txt`, ao lado do script.

## Convenções

- Código, comentários, mensagens e nomes de funções/variáveis em **português** (sem acentos nos identificadores). Os prompts enviados ao Gemini ficam em inglês.
- Parâmetros ajustáveis ficam como constantes no topo do script (seção "Configurações"). Prefira ajustar ali a espalhar números mágicos.
- A interface Tkinter só pode ser alterada na thread principal. Trabalho demorado (chamadas ao Gemini) roda em thread e devolve o resultado por `fila_resultado`.
- O retângulo verde de colimação aparece só no preview e nunca entra nos arquivos salvos.
- O preview é espelhado. O recorte salvo e enviado ao Gemini volta à orientação real (`CORTE_SEM_ESPELHO`). Preserve isso: a lateralidade (marcador R/L) depende dela.
- Os modelos Gemini ficam em listas com fallback (`MODELOS_VISAO`, `MODELOS_IMAGEM`). Ao trocar um modelo, mantenha pelo menos uma alternativa.

## Cuidados

- Não exponha nem registre em log o conteúdo de `gemini_key.txt`.
- Nome e data de nascimento do paciente servem só para nomear e organizar os arquivos salvos. Nunca os use no processamento nem os envie ao Gemini.
- Não apague nem sobrescreva arquivos em `exames/`: são resultados de exames.
- Não há testes automatizados. Valide mudanças de lógica pura (detecção, ajuste de imagem) com imagens de `exames/*/*_CORTE.png` e a conexão com `--testar`.
