# AGENTS.md

Instruções para agentes de LLM que trabalham neste repositório.

## Objetivo do projeto

Simular um exame de raio-X para o ensino de posicionamento radiológico. Uma webcam filma a mesa de exame. O programa detecta o campo de luz do colimador, recorta essa área e usa o Google Gemini para gerar uma radiografia digital simulada. A radiografia **preserva os erros de posicionamento** do aluno e pode incluir uma fratura aleatória. Nenhuma radiação é usada.

## Contexto

Antes de alterar o código, leia os arquivos da pasta [`context/`](context/):

- [`context/fluxograma.md`](context/fluxograma.md): módulos, fluxo completo do programa (da câmera ao RX gerado) com as funções envolvidas, arquivos de saída, threads, logging e limitações conhecidas.
- [`context/boas_praticas_python.md`](context/boas_praticas_python.md): regras de estilo, nomenclatura, imports, documentação, erros/logs e testes que todo código novo ou alterado deve seguir.
- [`context/plano_refatoracao.md`](context/plano_refatoracao.md): histórico da refatoração para o pacote `raiox/` e a lista de mudanças de funcionalidade pendentes (seção "Fora do escopo").
- [`context/p4_colimacao.md`](context/p4_colimacao.md): diagnóstico da detecção do campo de luz, a câmera usada (Aitek 720p presa ao colimador, distâncias por exame), o que foi feito na P4 e as tarefas que faltam (gabarito, resolução, `ANATOMY_VISIBLE`).
- [`context/instalador.md`](context/instalador.md): instalador do Windows (PyInstaller + Inno Setup + GitHub Actions), pastas do programa instalado, chave digitada na primeira abertura e como gerar uma versão.

Ao adicionar documentação de contexto (decisões, requisitos, protocolos radiológicos, prompts), crie o arquivo em `context/` e liste-o acima.

## Estrutura

| Caminho | Descrição |
|---|---|
| `raiox_colimador.py` | Ponto de entrada; só chama `raiox.__main__.main()` |
| `raiox/` | Pacote da aplicação. Um módulo por responsabilidade; veja a tabela em [`context/fluxograma.md`](context/fluxograma.md#módulos) |
| `raiox/config.py` | Constantes ajustáveis (caminhos, modelos, limiares de detecção e verificação) |
| `raiox/gemini/prompts.py` | Textos dos prompts do Gemini |
| `raiox/interface/app.py` | Janela Tkinter; só interface e orquestração, sem regra de negócio |
| `raiox/pastas.py` | Pastas do usuário (Documentos, `%APPDATA%`) usadas pelo programa instalado |
| `raiox/log_ao_vivo.py` | Últimas linhas do log em memória, para a janela de log ao vivo (`raiox/interface/janela_log.py`) |
| `raiox/preferencias.py` | Preferências guardadas entre aberturas (câmera escolhida) |
| `raiox/recursos/` | Imagens do programa (logotipo do Senac PR). Copiadas para o executável pelo `instalador/raiox.spec` |
| `instalador/` | Configuração do PyInstaller (`raiox.spec`) e do Inno Setup (`raiox.iss`); veja [`context/instalador.md`](context/instalador.md) |
| `.github/workflows/` | Workflow que gera o instalador do Windows |
| `tests/` | Testes (`pytest`). `tests/dados/fotos/` tem fotos reais do colimador; `tests/dados/esperado/` tem as referências, inclusive o gabarito do campo de luz (`gabarito_colimacao.json`, medido por IoU em `tests/gabarito.py`) |
| `tests/ferramentas/` | Ferramentas manuais (não são testes): marcar o gabarito com o mouse e gerar o relatório de acerto da detecção; veja [`context/p4_colimacao.md`](context/p4_colimacao.md) |
| `context/` | Documentação de contexto para agentes |
| `exames/` | Saída gerada em tempo de execução (`<paciente>/<data>/`). Não editar manualmente. No programa instalado fica em `Documentos\RaioX\exames` |
| `gemini_key.txt` | Chave da API Gemini. **Segredo: nunca ler, exibir, copiar ou versionar**. No programa instalado fica em `%APPDATA%\RaioX` |

## Como executar

O ambiente virtual fica em `.venv/` e é criado com o [uv](https://docs.astral.sh/uv/), usando um Python gerenciado pelo próprio uv. O Python do sistema não tem `tkinter` nem `venv` instalados.

```bash
uv venv --python 3.14 --python-preference only-managed .venv   # só na primeira vez
uv pip install -r requirements-dev.txt   # dependências do programa + pytest e ruff
source .venv/bin/activate

python raiox_colimador.py            # abre a interface (exige câmera); o mesmo que python -m raiox
python raiox_colimador.py --testar   # testa a biblioteca, a chave e os modelos, sem câmera
python raiox_colimador.py --testar-camera   # mostra cada tentativa de abrir a câmera (índice e backend)

pytest                               # testes (não usam câmera, rede nem a chave real)
ruff check . && ruff format --check .  # lint e formatação
```

Ao adicionar ou atualizar uma dependência, fixe a versão em `requirements.txt` (programa) ou `requirements-dev.txt` (desenvolvimento).

A chave vem da variável `GEMINI_API_KEY` ou de `gemini_key.txt`, ao lado do script. No programa instalado, ela é digitada na primeira abertura.

O instalador do Windows é gerado pelo GitHub Actions ao publicar uma tag `v*`; veja [`context/instalador.md`](context/instalador.md). Os caminhos de dados mudam só quando `config.INSTALADO` é verdadeiro: não use `PASTA_RAIZ` para gravar dados, use `PASTA_BASE`, `CAMINHO_CHAVE` e `CAMINHO_LOG`.

## Convenções

- Código, comentários, mensagens e nomes de funções/variáveis em **português** (sem acentos nos identificadores). Os prompts enviados ao Gemini ficam em inglês.
- Parâmetros ajustáveis ficam em `raiox/config.py`. Prefira ajustar ali a espalhar números mágicos. Nos módulos, use `config.NOME` (não importe a constante solta), para que os testes possam alterá-la com `monkeypatch`.
- Regra de negócio fica fora de `raiox/interface/`, em funções puras testáveis. A interface só lê campos, mostra diálogos e chama essas funções.
- A interface Tkinter só pode ser alterada na thread principal. Trabalho demorado (chamadas ao Gemini) roda em thread e devolve o resultado por `fila_resultado`.
- O retângulo verde de colimação aparece só no preview e nunca entra nos arquivos salvos.
- O preview é espelhado. As fotos salvas e enviadas ao Gemini voltam à orientação real (`CORTE_SEM_ESPELHO`). Preserve isso: a lateralidade (marcador R/L) depende dela.
- A etapa 1 do Gemini (análise) recebe a **foto inteira** da câmera, para ver o campo no contexto. A etapa 2 (imagem) recebe **só o recorte** do campo de luz (`imagem.preparar_fotos`). A análise descreve posições em relação às bordas do campo, que na etapa 2 são as bordas da imagem.
- Os modelos Gemini ficam em listas com fallback (`MODELOS_VISAO`, `MODELOS_IMAGEM`). Ao trocar um modelo, mantenha pelo menos uma alternativa.
- Use `logging` (`logger = logging.getLogger(__name__)`), não `print`. A exceção é o `--testar`, cuja saída é o próprio relatório.

## Cuidados

- Não exponha nem registre em log o conteúdo de `gemini_key.txt`.
- Câmera no Windows: mantenha o Media Foundation antes do DirectShow e não volte a pedir resolução ou MJPG por padrão. O DirectShow trava a webcam do laboratório (veja "Limitações conhecidas" em [`context/fluxograma.md`](context/fluxograma.md)). Não use `--testar-camera` como teste automatizado: ele abre a câmera real.
- Nome e data de nascimento do paciente servem só para nomear e organizar os arquivos salvos. Nunca os use no processamento nem os envie ao Gemini.
- Não apague nem sobrescreva arquivos em `exames/`: são resultados de exames.
- Rode `pytest` e `ruff check .` antes de concluir qualquer mudança. Testes novos não podem usar câmera, rede nem a chave real: use os falsos de `tests/conftest.py`.
- `tests/dados/esperado/` guarda referências do comportamento atual: detecção nas fotos reais, recorte final e o texto **exato** dos prompts. Se uma mudança intencional alterar algo disso, regenere a referência e explique no commit. Para os prompts: `ATUALIZAR_PROMPTS=1 pytest tests/test_gemini_pipeline.py -k prompts`.
- `tests/dados/fotos/` contém fotos de pessoas reais. Não as publique fora do repositório.
