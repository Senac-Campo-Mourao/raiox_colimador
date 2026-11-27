# Boas práticas de programação em Python

Regras que todo código novo ou alterado neste repositório deve seguir. Baseadas na PEP 8, na PEP 20 (Zen of Python), na PEP 257 e no guia *Best of the Best Practices (BOBP) for Python*.

## Valores

- "Explícito é melhor que implícito." "Legibilidade conta." (PEP 20)
- Simplicidade vale mais que funcionalidade. Atenda bem os 90% dos casos de uso.
- Escreva código como se fosse open source: outra pessoa vai ler e manter.
- Conserte cada "janela quebrada" (design ruim, decisão errada, código ruim) assim que for descoberta.
- Teste com rigor. Documente funcionalidades novas.

## Estilo (PEP 8)

- **Indentação:** sempre 4 espaços por nível. Nunca tabulações, nunca misturar.
- **Tamanho de linha:** até 99 caracteres. Para quebrar linhas, use parênteses, não `\`:

  ```python
  mensagem = (
      "A câmera abriu, mas está enviando imagem preta. "
      "Verifique a tampa ou a chave de privacidade."
  )
  ```

- **Espaços:** ao redor de operadores (`x + y`) e depois de vírgulas.
- **Strings:** prefira f-strings para interpolar e formatar valores (`f"brilho {brilho:.0f}"`).

## Nomenclatura

| Elemento | Padrão | Exemplo |
|---|---|---|
| Variáveis, funções, métodos, módulos, pacotes | `snake_case` | `detectar_colimacao`, `rect_colimacao` |
| Classes e exceções | `PascalCase` (CapWords) | `SistemaRaioX` |
| Constantes | `UPPER_CASE` | `BRILHO_MIN`, `MODELOS_VISAO` |
| Métodos protegidos e funções internas | `_um_sublinhado` | `_com_reserva`, `_ler_e_mostrar` |
| Métodos privados | `__dois_sublinhados` | (raro; só para evitar conflito em subclasses) |

- **Nomes descritivos.** Evite variáveis de uma letra (principalmente `l`, `O`, `I`). Exceção: blocos muito curtos em que o significado é óbvio pelo contexto (`for e in elementos:`).
- **Sem rótulos redundantes.** Se o módulo já diz o contexto, o nome não repete:

  ```python
  # Sim
  import audio
  core = audio.Core()

  # Não
  core = audio.AudioCore()
  ```

- **Notação reversa** para variações de um mesmo conceito: o substantivo vem primeiro.

  ```python
  # Sim
  exames = ...
  exames_filtrados = ...

  # Não
  filtrados_exames = ...
  ```

- **Sem getters e setters.** Use atributos (ou `@property`, se precisar de lógica): `pessoa.idade = 42`, não `pessoa.set_idade(42)`.
- Neste projeto, os identificadores são em **português, sem acentos** (ver [AGENTS.md](../AGENTS.md)).

## Imports

- Todos os imports no topo do arquivo, em três blocos separados por uma linha em branco, nesta ordem:
  1. biblioteca padrão (`os`, `threading`, `pathlib`...)
  2. terceiros (`cv2`, `numpy`, `PIL`, `google.genai`...)
  3. módulos locais do projeto
- Prefira importar o módulo inteiro em vez de símbolos soltos (`import modulo` ou `from pacote import modulo`). Isso evita imports circulares e deixa claro de onde vem cada nome.
- Exceção: bibliotecas de terceiros cuja documentação manda importar símbolos individuais (por exemplo, `from PIL import Image`, `from google import genai`).

## Funções e organização

- **Responsabilidade única:** cada função faz uma tarefa específica e bem definida. Isso facilita testar e reaproveitar.
- **Modularidade:** divida programas grandes em funções e módulos menores, em vez de concentrar tudo num único bloco.
- **Nada de lógica solta na importação:** no nível do módulo ficam só definições (constantes, funções, classes). A execução fica protegida por `if __name__ == "__main__":`.
- Funções pequenas com bons nomes valem mais do que comentários:

  ```python
  # Não
  # se o campo de luz está aceso
  if p99 >= 90:
      ...

  # Sim
  def campo_de_luz_aceso(cinza):
      return np.percentile(cinza, 99) >= 90

  if campo_de_luz_aceso(cinza):
      ...
  ```

## Documentação (PEP 257)

- Docstring de uma linha para funções óbvias, no imperativo: `"""Retorna o caminho da pasta do exame."""`.
- Docstring de várias linhas deve ter:
  - linha de resumo;
  - caso de uso ou exemplo, se fizer sentido;
  - parâmetros;
  - tipo e significado do retorno (a menos que retorne `None`).

  ```python
  def detectar_colimacao(frame):
      """Detecta o campo de luz do colimador no quadro da câmera.

      :param frame: Imagem BGR (numpy.ndarray) vinda da câmera.
      :return: Tupla ``(x, y, w, h)`` do campo de luz, ou ``None`` se não for encontrado.
      """
  ```

- Use verbos de ação ("Retorna", "Detecta"), não descrições ("Esta função retorna...").
- Documente os parâmetros de `__init__` na docstring da classe.
- **Comentários com moderação.** Explique o *porquê*, não o *o quê*. Se o comentário só repete o código, reescreva o código.

## Erros e logs

- **Capture só as exceções esperadas** (`ValueError`, `KeyError`, `OSError`...). Nunca use `except:` vazio. `except Exception` só em fronteiras que não podem cair (por exemplo, o laço de vídeo ou a thread de geração), e sempre registrando o erro.
- **Use o módulo `logging`** em vez de `print()` para mensagens de diagnóstico:

  ```python
  import logging

  logger = logging.getLogger(__name__)
  logger.warning("Modelo %s falhou: %s", modelo, erro)
  ```

- Nunca registre segredos (chave da API) em logs ou mensagens.

## Ambiente

- Isole as dependências com ambiente virtual (`python -m venv .venv`).
- Registre os pacotes em `requirements.txt` (ou `pyproject.toml`), com versões.

## Testes

- Busque boa cobertura, sem ficar obcecado pelo número.
- Nomes de teste longos e descritivos, que dispensem docstring.
- Testes isolados: sem rede, sem câmera, sem API real. Use *mocks* (por exemplo, para o cliente Gemini e o `cv2.VideoCapture`).
- Prefira *factories* (funções que criam os dados de teste) a fixtures fixas.
- Nunca deixe teste incompleto passar. Use `assert False, "TODO: terminar"`.
- **Testes unitários:** uma pequena funcionalidade por teste, rápidos. Uma classe de teste por classe ou módulo testado.
- **Testes funcionais:** escritos como cenários, e o nome da classe e do método deve ser lido como uma frase:

  ```python
  class TestUmAluno(unittest.TestCase):
      def test_captura_e_recebe_radiografia(self):
          # Acende o campo de luz do colimador
          # Clica em "CAPTURAR E GERAR RX"
          # Vê a radiografia simulada na tela
          ...
  ```

## Verificação automática

O `ruff` (configurado em `pyproject.toml`) verifica boa parte destas regras: tamanho de linha (99), ordem dos imports, nomes (PEP 8), erros comuns (`B`) e sintaxe moderna (`UP`). Rode antes de concluir qualquer mudança:

```bash
ruff check . && ruff format --check . && pytest
```

## Situação atual do código

Depois da refatoração (veja [plano_refatoracao.md](plano_refatoracao.md)), o código segue estas regras, com estas exceções deliberadas:

- **`except Exception` amplo** só em fronteiras que não podem parar, sempre com comentário explicando o motivo:
  - `cliente.com_reserva`: qualquer falha de um modelo (API, rede, timeout, resposta inválida) deve levar ao próximo modelo;
  - a thread de geração e o laço de vídeo em `interface/app.py`, com `logger.exception`;
  - `gemini/diagnostico.py`, que precisa relatar qualquer falha.
- **`print`** só em `gemini/diagnostico.py` (`--testar`), cuja saída é o próprio relatório.
- **`prompts.py`** desliga o limite de linha (`# ruff: noqa: E501`): os textos dos prompts não podem ser quebrados sem mudar o conteúdo.
- **`SistemaRaioX.criar_interface`** é longa porque monta todos os widgets da janela. Dividi-la é opcional.
