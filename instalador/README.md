# Simulador de Raio-X: instalação e uso no Windows

Guia para instalar o Simulador de Raio-X num computador Windows e usá-lo nas aulas de posicionamento radiológico.

O simulador filma a mesa de exame com uma webcam, recorta o campo de luz do colimador e usa uma inteligência artificial (Google Gemini) para gerar uma radiografia simulada. A radiografia **mantém os erros de posicionamento** do aluno. **Nenhuma radiação é usada.**

---

## 1. O que é preciso

- Computador com **Windows 10 ou 11 (64 bits)**.
- **Webcam** presa perto da saída do colimador, filmando a mesa de exame.
- **Internet** durante o uso: a radiografia é gerada pela IA, on-line.
- **Chave da API do Gemini.** Veja o passo 2. A mesma chave pode ser usada em vários computadores.

## 2. Conseguir a chave do Gemini (uma vez só)

Normalmente o professor responsável faz este passo e repassa a chave para quem vai instalar.

1. Entre em [aistudio.google.com](https://aistudio.google.com) com uma conta Google.
2. Clique em **Get API key** e depois em **Create API key**.
3. Copie a chave gerada e guarde-a num lugar seguro.
4. **Ative o faturamento (billing)** do projeto da chave. Sem faturamento, o plano gratuito não permite gerar imagens: o programa analisa a foto, mas não gera a radiografia.

> **A chave é secreta.** Com ela, qualquer pessoa pode usar a conta, e o uso é cobrado. Não envie a chave por grupos, não a escreva em cartazes e não a deixe salva em computadores públicos.

## 3. Instalar

1. Baixe o arquivo **`Instalar_RaioX_<versão>.exe`** mais recente na página [Releases](https://github.com/Senac-Campo-Mourao/raiox_colimador/releases) do projeto.
2. Clique duas vezes no arquivo baixado.
3. Se aparecer a tela azul **"O Windows protegeu o computador"**, clique em **Mais informações** e depois em **Executar assim mesmo**. O aviso aparece porque o instalador não tem assinatura digital paga; isso não indica problema.
4. Na primeira tela, o instalador pergunta para quem instalar:
   - **só para o usuário atual** (recomendado): não pede senha de administrador;
   - **para todos os usuários do computador**: exige senha de administrador.
5. Avance pelas telas. Deixe marcada a opção de **criar um atalho na Área de Trabalho**.
6. Na última tela, deixe marcada a opção de **executar o Simulador de Raio-X** e clique em **Concluir**.

## 4. Primeira abertura: informar a chave

Na primeira vez que o programa abre, aparece a janela **"Chave do Gemini"**:

1. Cole a chave (**Ctrl+V**). Ela aparece como asteriscos (`****`).
2. Clique em **OK**.

A chave fica guardada no computador e não é pedida de novo. Para trocá-la depois, use o botão **CONFIGURAR CHAVE GEMINI**, embaixo da imagem, à direita.

Se clicar em **Cancelar**, o programa abre do mesmo jeito. Ele salva o recorte da foto, mas não gera a radiografia enquanto a chave não for informada.

## 5. Usar o simulador

Abra pelo atalho **Simulador de Raio-X**, na Área de Trabalho ou no menu Iniciar.

A janela abre maximizada e tem três partes:
- **no topo**, o cabeçalho com o logotipo do Senac;
- **à esquerda**, o painel **DADOS DO EXAME**;
- **à direita**, a imagem da câmera ao vivo, espelhada como num espelho. Um **retângulo verde** marca o campo de luz detectado. Embaixo da imagem ficam as mensagens do programa e os botões **CAPTURAR E GERAR RX**, **VOLTAR PARA A CÂMERA** e **ABRIR PASTA DO EXAME**.

### Passo a passo de um exame

1. **Posicione o paciente** na mesa e **acenda o campo de luz** do colimador. Confira na tela se o retângulo verde envolve o campo de luz. Embaixo da imagem, a mensagem deve ser **"Colimação detectada"**.
2. Preencha **Nome do Paciente**.
3. Preencha **Data de Nascimento** no formato `dd/mm/aaaa`. Pode ficar em branco; se preenchida, não pode ser uma data futura.
4. Em **Local do RX (buscar)**, digite parte do nome do exame (por exemplo, `mao dir` ou `torax`) e clique no exame da lista. Acentos e maiúsculas não importam, e **Enter** escolhe o primeiro da lista.
5. Escolha a **Incidência**: **1**, **2** ou **3**.
6. Se quiser que a radiografia tenha uma fratura, clique em **FRATURA (aleatória)**. O botão fica vermelho quando ligado. O osso fraturado é sorteado pela IA.
7. Clique em **CAPTURAR E GERAR RX**.
   - A foto é tirada no momento do clique. A imagem congela mostrando o recorte do campo de luz.
   - Se a foto estiver escura, clara demais ou desfocada, o programa avisa e pergunta se você quer continuar.
   - A mensagem **"Gerando radiografia..."** aparece em amarelo. A geração leva de **30 segundos a 1 minuto e meio**.
8. A **radiografia simulada** aparece na tela, com a mensagem **"Radiografia gerada."**.
9. Clique em **VOLTAR PARA A CÂMERA** para o próximo exame.

> **Para o professor:** a radiografia mostra o que a câmera viu. Se o aluno posicionou com rotação, cortou parte da anatomia com o colimador ou trocou o lado, a radiografia mostra o mesmo erro. Use isso na correção.

### Outros botões

| Botão | Para que serve |
|---|---|
| **Atualizar Horário** | Atualiza a data e hora mostradas no painel |
| **ABRIR PASTA DO EXAME** | Abre a pasta do último exame (ou a pasta geral de exames) no Windows Explorer |
| **CONFIGURAR CHAVE GEMINI** | Troca a chave do Gemini guardada no computador |
| **⚙ Câmera** (pequeno, no canto direito, embaixo da imagem) | Escolhe qual webcam o programa usa. Veja abaixo |

### Escolher a webcam

Se o computador tiver mais de uma câmera (por exemplo, a do notebook e a da mesa de exame), o programa pode abrir a errada. Para escolher:

1. Clique no botão discreto **⚙ Câmera** no canto direito, embaixo da imagem. O número no botão é o da câmera em uso.
2. O programa procura as câmeras conectadas (leva alguns segundos) e mostra uma miniatura da imagem de cada uma.
3. Clique na miniatura da câmera que filma a mesa e em **USAR ESTA CÂMERA**.

A escolha fica guardada: nas próximas aberturas, o programa já usa essa câmera. Só aparecem câmeras que estão enviando imagem. Se uma não aparecer, confira se ela está conectada e se outro programa (Teams, Zoom, navegador) não está usando a câmera.

## 6. Onde ficam os exames

Cada exame é salvo em:

```
Documentos\RaioX\exames\<nome do paciente>\<AAAA-MM-DD>\
```

São três arquivos por exame:

| Arquivo | Conteúdo |
|---|---|
| `..._CORTE.png` | Foto do campo de luz que foi enviada à IA |
| `..._RX.png` | Radiografia simulada |
| `..._LAUDO.txt` | Gabarito: indica se há fratura, onde ela está e como a IA descreveu o posicionamento (parte do corpo, lado, projeção, rotação, cortes de colimação, marcador R/L) |

> **Atenção, professor:** quando a fratura está ligada, o nome dos arquivos contém `_FRATURA`, e o `_LAUDO.txt` traz a resposta. Não deixe a pasta aberta para o aluno se a fratura for parte da avaliação.

O nome e a data de nascimento do paciente servem só para nomear as pastas e os arquivos. Eles **não** são enviados à IA. Só a foto do campo de luz é enviada.

## 7. Problemas comuns

| O que aparece | O que fazer |
|---|---|
| **"Câmera não encontrada"** ou **"Erro de câmera"** | Confira se a webcam está conectada. Feche Teams, Zoom, navegador ou outro programa que use a câmera e abra o simulador de novo. |
| A luz da webcam **acende e apaga** ao abrir o programa, e a imagem não aparece | Feche o programa, confira se nenhum outro programa está usando a câmera e abra de novo. A busca pela câmera leva alguns segundos. Se continuar, clique em **⚙ Câmera** para procurar de novo e envie o arquivo de log (abaixo) ao responsável técnico: ele registra cada tentativa de abrir a câmera. |
| **"Câmera preta"** | Confira a tampa ou a chave de privacidade da webcam e se outro programa está usando a câmera. |
| O programa abre **a câmera errada** (por exemplo, a do notebook) | Clique em **⚙ Câmera** e escolha a câmera da mesa (veja "Escolher a webcam", no passo 5). |
| **"Campo de luz não detectado"** / **"Imagem inadequada"** | Acenda o campo de luz e diminua a luz da sala. Fundo e roupas muito claros (camiseta branca, parede clara) atrapalham, principalmente com campo pequeno, como crânio e cervical. |
| **"Imagem possivelmente desfocada"** | Confira o foco da webcam. Em roupas lisas (coluna lombar), o aviso pode aparecer mesmo com a foto boa: pode continuar. |
| **"A chave é inválida"** | Clique em **CONFIGURAR CHAVE GEMINI** e cole a chave de novo, sem espaços. |
| **"Limite de uso ou cota atingido"** | Confira se o faturamento está ativo no AI Studio (passo 2) ou aguarde alguns minutos. |
| **"Serviço sobrecarregado"** | Os servidores do Google estão ocupados. Aguarde um pouco e clique em **CAPTURAR E GERAR RX** de novo. |
| **"Modelo não encontrado"** | O Google desativou um dos modelos de IA usados pelo programa. Avise o responsável técnico: é preciso gerar uma versão atualizada. |
| Sem internet | A radiografia não é gerada, mas o recorte da foto fica salvo. |

Se o problema continuar, envie ao responsável técnico o arquivo de registro (log) do programa:

```
%APPDATA%\RaioX\raiox.log
```

Para abrir essa pasta, aperte **Win+R**, digite `%APPDATA%\RaioX` e tecle **Enter**.

## 8. Atualizar e desinstalar

- **Atualizar:** baixe e execute o instalador da versão nova. Os exames, a chave e a câmera escolhida são mantidos.
- **Desinstalar:** vá em **Configurações → Aplicativos → Aplicativos instalados → Simulador de Raio-X → Desinstalar**. Os exames (`Documentos\RaioX`), a chave e a câmera escolhida (`%APPDATA%\RaioX`) **não** são apagados. Para remover tudo, apague essas duas pastas manualmente.

---

Para gerar uma nova versão do instalador, veja [`context/instalador.md`](../context/instalador.md).
