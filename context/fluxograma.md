# Fluxograma de funcionamento

Descreve o fluxo atual de `raiox_colimador.py`. Os nomes entre parênteses são funções/métodos do script.

## Visão geral

```
                    ┌──────────────────────────┐
                    │ python raiox_colimador.py│
                    └────────────┬─────────────┘
                                 │
                    ┌────────────▼─────────────┐
                    │  argumento --testar ?    │
                    └──────┬────────────┬──────┘
                       sim │            │ não
          ┌────────────────▼───┐   ┌────▼──────────────────────┐
          │ testar_conexao():  │   │ Abre janela Tkinter       │
          │ checa lib, chave e │   │ (SistemaRaioX)            │
          │ modelos Gemini     │   │ abrir_camera(): tenta     │
          │ e encerra          │   │ índices 0-3 / backends    │
          └────────────────────┘   └────┬──────────────────────┘
                                        │
             ┌──────────────────────────▼──────────────────────────┐
             │ LOOP DE VÍDEO a cada 20 ms (atualizar_video)        │
             │  lê quadro → espelha (flip) → guarda frame_cru      │
             │  detectar_colimacao(): limiar no percentil 99,      │
             │  fechamento/abertura morfológica, maior contorno,   │
             │  filtro de área 2%–85%, margem de 1,5%              │
             │  atualizar_colimacao(): suaviza o retângulo         │
             │  (0,7 anterior + 0,3 novo) e desenha em verde       │
             │  apenas no preview                                  │
             └──────────────────────────┬──────────────────────────┘
                                        │
             ┌──────────────────────────▼──────────────────────────┐
             │ Usuário preenche: nome, nascimento, exame (busca    │
             │ na LISTA_EXAMES), incidência 1/2/3, botão FRATURA   │
             │ e clica "CAPTURAR E GERAR RX" (salvar_exame)        │
             └──────────────────────────┬──────────────────────────┘
                                        │
                         ┌──────────────▼──────────────┐
                         │ data_nascimento_valida()?   │──não──► aviso, volta ao loop
                         └──────────────┬──────────────┘
                                        │ sim
                         ┌──────────────▼──────────────┐
                         │ verificar_imagem():         │
                         │ campo de luz detectado?     │──não──► erro, volta ao loop
                         └──────────────┬──────────────┘
                                        │ sim
                         ┌──────────────▼──────────────┐
                         │ brilho 40–225 e nitidez     │──não──► "Continuar mesmo assim?"
                         │ (var. Laplaciano) ≥ 25?     │            │ não → volta ao loop
                         └──────────────┬──────────────┘            │
                                        │ sim / continuar ◄─────────┘
                         ┌──────────────▼──────────────┐
                         │ ajustar_foto(): gama + CLAHE│
                         │ (canal L) + denoise         │
                         │ recortar() no retângulo     │
                         │ desfaz espelho (flip)       │
                         │ salva _CORTE.png            │
                         │ congela a tela no recorte   │
                         └──────────────┬──────────────┘
                                        │
                         ┌──────────────▼──────────────┐
                         │ gemini_configurado()?       │──não──► só o recorte fica salvo
                         │ (lib + chave)               │         (botão Voltar liberado)
                         └──────────────┬──────────────┘
                                        │ sim → thread em 2º plano
                                        │ (gerar_em_segundo_plano)
             ┌──────────────────────────▼──────────────────────────┐
             │ gerar_radiografia_simulada()                        │
             │                                                     │
             │ ETAPA 1: MODELOS_VISAO (gemini-2.5-flash, texto)    │
             │  foto → análise estruturada:                        │
             │  BODY_PART_AND_SIDE, ACTUAL_PROJECTION_AND_ROTATION,│
             │  BONE_OVERLAP_AND_GEOMETRY, COLLIMATION_CUTOFFS,    │
             │  MARKER, PATHOLOGY_MODE (+ osso/tipo de fratura)    │
             │                                                     │
             │ ETAPA 2: MODELOS_IMAGEM (gemini-2.5-flash-image)    │
             │  foto + análise → radiografia DR: fundo preto,      │
             │  ossos brancos, partes moles cinza-escuro, mesma    │
             │  pose e erros de posicionamento, marcador R/L,      │
             │  fratura opcional                                   │
             │                                                     │
             │ _com_reserva(): tenta cada modelo da lista, com     │
             │ 1 repetição após 4 s em caso de 503/sobrecarga      │
             └──────────────────────────┬──────────────────────────┘
                                        │
                         ┌──────────────▼──────────────┐
                         │ sucesso?                    │──não──► messagebox com erro
                         └──────────────┬──────────────┘         (traduzir_erro), descongela
                                        │ sim
                         ┌──────────────▼──────────────┐
                         │ salva _RX.png (PNG) e       │
                         │ _LAUDO.txt (cabeçalho +     │
                         │ análise da etapa 1)         │
                         │ fila_resultado → interface  │
                         │ (verificar_fila_resultado,  │
                         │ a cada 300 ms) mostra o RX  │
                         └──────────────┬──────────────┘
                                        │
                     "VOLTAR PARA A CÂMERA" (descongelar) → volta ao loop de vídeo
```

## Arquivos de saída

Cada captura grava em `exames/<nome_paciente>/<AAAA-MM-DD>/`:

| Arquivo | Conteúdo |
|---|---|
| `RX_<nome>_INC<n>[_FRATURA]_<hhmmss>_CORTE.png` | Foto ajustada e recortada do campo de luz, na orientação real da câmera |
| `..._RX.png` | Radiografia simulada gerada pelo Gemini |
| `..._LAUDO.txt` | `FRATURA: SIM/NAO`, data/hora e a análise da etapa 1 (gabarito) |

## Threads e concorrência

- A interface Tkinter roda na thread principal.
- A chamada ao Gemini roda em uma thread `daemon`. Ela não toca na interface: devolve o resultado por `queue.Queue` (`fila_resultado`), que a thread principal consome com `root.after(300, ...)`.
- `self.processando` impede uma segunda captura enquanto a geração está em andamento.

## Dados do paciente

**Decisão do projeto:** o nome e a data de nascimento do paciente servem apenas para identificar e organizar os arquivos salvos. Eles **não** devem ser usados no processamento da imagem nem enviados ao Gemini.

Situação atual do código:

- **Nome:** passa por `limpar_nome()` e vira a pasta (`exames/<nome>/`) e parte do nome dos arquivos.
- **Data de nascimento:** só é validada (`data_nascimento_valida()`). Hoje não aparece em nenhum arquivo salvo.
- **Exame selecionado na lista:** não entra no prompt nem no nome do arquivo. A anatomia é deduzida pelo Gemini apenas a partir da foto.
