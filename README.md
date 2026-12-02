# Raio-X Colimador: simulador de raio-X para o ensino

Projeto de simulação de exames de raio-X do **Senac PR, Unidade de Campo Mourão**, desenvolvido em conjunto pelas turmas **202600145 - Técnico em Informática** e **Técnico em Radiologia**.

Uma webcam fica próxima à saída do colimador e filma a mesa de exame. O sistema detecta o campo de luz do colimador, recorta essa área e usa uma IA (Google Gemini) para gerar uma radiografia digital simulada. O objetivo é deixar a experiência o mais próxima possível da realidade:

- a radiografia **mantém os erros de posicionamento** do aluno (rotação, corte de colimação, sobreposição óssea, marcador R/L);
- com a opção **FRATURA** marcada, a imagem gerada inclui uma fratura;
- **nenhuma radiação é usada**: o equipamento serve só como cenário, e a imagem vem da câmera.

## Como funciona

1. A webcam mostra a mesa de exame em tempo real. Um retângulo verde marca o campo de luz detectado.
2. O aluno preenche o nome do paciente, a data de nascimento, o exame e a incidência, e marca se o exame terá fratura.
3. Ao clicar em **CAPTURAR E GERAR RX**, o sistema verifica a foto (brilho, nitidez e campo de luz), ajusta a imagem e recorta o campo.
4. A IA trabalha em duas etapas:
   - **Análise:** descreve a parte do corpo, a lateralidade, a projeção, a rotação e os cortes de colimação vistos na foto.
   - **Geração:** cria a radiografia na mesma pose, com os mesmos erros e o marcador R/L.
5. O resultado aparece na tela e fica salvo junto com um laudo, que serve de gabarito para a correção.

O fluxo detalhado está em [`context/fluxograma.md`](context/fluxograma.md).

## Instalar no Windows

1. Baixe o `Instalar_RaioX_<versão>.exe` mais recente na página [Releases](https://github.com/Senac-Campo-Mourao/raiox_colimador/releases) do repositório.
2. Execute o instalador. Se o Windows mostrar "O Windows protegeu o computador", clique em **Mais informações → Executar assim mesmo** (o instalador não tem assinatura digital paga).
3. Abra o **Simulador de Raio-X** pelo atalho da área de trabalho ou do menu Iniciar.
4. Na primeira vez, cole a chave da API do Gemini quando o programa pedir. Ela fica guardada no computador e pode ser trocada no botão **CONFIGURAR CHAVE GEMINI**.

Os exames ficam em `Documentos\RaioX\exames`. O passo a passo completo de instalação e uso, com a solução de problemas comuns, está em [`instalador/README.md`](instalador/README.md). Para gerar uma nova versão do instalador, veja [`context/instalador.md`](context/instalador.md).

## Rodar pelo código-fonte

### Requisitos

- Webcam posicionada perto da saída do colimador
- [uv](https://docs.astral.sh/uv/) (ele instala o Python 3.14 com `tkinter`)
- Chave da API do Google Gemini

### Instalação no Linux

```bash
uv venv --python 3.14 --python-preference only-managed .venv
uv pip install -r requirements.txt        # ou requirements-dev.txt para desenvolver
source .venv/bin/activate
```

### Instalação no Windows (PowerShell)

Instale o [Git para Windows](https://git-scm.com/download/win) e o uv (só na primeira vez; depois feche e abra o PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Baixe o projeto e crie o ambiente:

```powershell
git clone -b refatoracao https://github.com/Senac-Campo-Mourao/raiox_colimador.git
cd raiox_colimador
uv venv --python 3.14 --python-preference only-managed .venv
uv pip install -r requirements.txt
.venv\Scripts\activate
```

Se o `activate` der erro de permissão, rode antes `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. Para atualizar depois, rode `git pull` na pasta do projeto. Não edite arquivos do projeto nessa máquina, para o `git pull` não dar conflito.

Configure a chave do Gemini de uma das formas abaixo:

- variável de ambiente `GEMINI_API_KEY`; ou
- arquivo `gemini_key.txt` na pasta do projeto, contendo só a chave.

> O arquivo `gemini_key.txt` é secreto. Ele está no `.gitignore` e nunca deve ser enviado ao repositório.

### Uso

```bash
python raiox_colimador.py            # abre o simulador (precisa da câmera)
python raiox_colimador.py --testar   # testa a biblioteca, a chave e os modelos, sem câmera
python raiox_colimador.py --testar-camera   # mostra cada tentativa de abrir a câmera
```

Pelo código-fonte, a chave fica em `gemini_key.txt` e os exames em `exames/`, na pasta do projeto. Sem a chave, a janela pede para digitá-la na primeira abertura.

Se o programa abrir a câmera errada, clique no botão discreto **⚙ Câmera**, embaixo da imagem, e escolha a câmera certa; a escolha fica guardada.

Se aparecer "Câmera não encontrada" no Windows com a webcam funcionando no aplicativo Câmera do Windows, outro processo está segurando a câmera. Feche o aplicativo Câmera e o simulador, rode `taskkill /F /IM python.exe` (ou desconecte e reconecte a webcam) e abra o programa de novo. Confira também **Configurações → Privacidade → Câmera → Permitir que aplicativos da área de trabalho acessem sua câmera**. Os limiares de detecção do campo de luz, de brilho e de nitidez ficam em [`raiox/config.py`](raiox/config.py).

## Arquivos gerados

Cada exame é salvo em `exames/<paciente>/<AAAA-MM-DD>/` (no programa instalado, em `Documentos\RaioX\exames\<paciente>\<AAAA-MM-DD>\`):

| Arquivo | Conteúdo |
|---|---|
| `..._CORTE.png` | Foto recortada do campo de luz |
| `..._RX.png` | Radiografia simulada |
| `..._LAUDO.txt` | Indica se há fratura e traz a análise do posicionamento (gabarito) |

O nome e a data de nascimento do paciente servem só para organizar esses arquivos. Eles **não** são enviados à IA.

## Estrutura do projeto

| Caminho | Descrição |
|---|---|
| `raiox_colimador.py` | Ponto de entrada |
| `raiox/` | Código da aplicação (câmera, colimação, imagem, Gemini, interface) |
| `raiox/config.py` | Parâmetros ajustáveis |
| `raiox/gemini/prompts.py` | Prompts enviados à IA |
| `instalador/` | Configuração do instalador do Windows |
| `tests/` | Testes automatizados |
| `context/` | Documentação técnica do projeto |

## Créditos de desenvolvimento

Projeto Simulador de Raio-X — **Senac PR, Unidade de Campo Mourão**.

- **Instrutor e coordenador do curso de Técnico em Informática:** Pedro Manoel Rosa Domingues Santos.
- **Gerentes de projeto:**
  - Tayara Fernanda Sanches Gouveia Dias (Planejamento e Integração).
  - Alexandre Kamradt Smanioto (Qualidade e Comunicação).
- **Squad de Hardware (5):** Gustavo dos Santos Arsego, Fernando Myskiw de Paula, Marcio Yuzo Furuta, July Sthefanie de Oliveira Matos Furuta e Felipe Dziubate.
- **Squad de Software (5):** Fábio Henrique de Oliveira Lima, Tayara Fernanda Sanches Gouveia Dias, João Victor Silva, Edenilson de Almeida e Roseli Ferreira Pancheski.
- **Squad de Qualidade — QA (3):** Alexandre Kamradt Smanioto, Raissa Fernanda Melo Kuyava e Arlisson de Souza Alves.

São 13 alunos. Tayara integra o squad de Software e Alexandre integra o squad de QA; ambos acumulam essas funções com a gerência de projeto. Os créditos também estão disponíveis no rodapé do programa, com a versão **vs.1.0.1**.

## Licença

O código original do programa é distribuído sob a licença [MIT](LICENSE). Ela não concede direitos sobre o logotipo do Senac PR, as fotos de pessoas reais em `tests/dados/fotos/` nem as bibliotecas de terceiros; esses materiais podem ter direitos e licenças próprios.

## Desenvolvimento

```bash
uv pip install -r requirements-dev.txt
pytest                                  # testes (sem câmera, rede ou chave real)
ruff check . && ruff format --check .   # lint e formatação
```

As convenções de código estão em [`context/boas_praticas_python.md`](context/boas_praticas_python.md) e em [`AGENTS.md`](AGENTS.md).
