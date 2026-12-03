# Instalador do Windows

Como o programa é empacotado e distribuído para os computadores Windows da escola.

## Decisões

- **Uso:** o usuário instala com um `Instalar_RaioX_<versão>.exe` comum (avançar, avançar, concluir) e abre pelo atalho "Simulador de Raio-X" da área de trabalho ou do menu Iniciar. Não aparece janela de terminal.
- **Chave do Gemini:** cada computador digita a chave na primeira abertura (janela com a chave oculta). Ela é gravada em `%APPDATA%\RaioX\gemini_key.txt` e pode ser trocada no botão **CONFIGURAR CHAVE GEMINI**. A chave **nunca** vai dentro do instalador: quem tivesse o `.exe` conseguiria extraí-la e usar a conta, que tem faturamento ativo.
- **Exames:** gravados em `Documentos\RaioX\exames\<paciente>\<AAAA-MM-DD>\`. A pasta Documentos é pedida ao Windows (`SHGetFolderPathW`), então funciona mesmo quando ela foi movida para o OneDrive.
- **Câmera:** o botão discreto **⚙ Câmera** (sob o vídeo) procura as câmeras (`camera.listar_cameras`), mostra uma miniatura de cada uma (`interface/selecao_camera.py`) e grava a escolha em `%APPDATA%\RaioX\preferencias.json` (`raiox/preferencias.py`). `config.CAMERA_INDICE` só vale enquanto não há escolha.
- **Logotipo:** `raiox/recursos/logo_senac_pr.png`, mostrado no cabeçalho da janela e como ícone da janela. O `raiox.spec` copia `raiox/recursos/` para dentro do pacote (`datas`).
- **Log:** `%APPDATA%\RaioX\raiox.log` (até 1 MB, com 3 cópias antigas). É o lugar para procurar erros, já que não há terminal.
- **Fotos inteiras:** `%APPDATA%\RaioX\fotos_inteiras\`, a foto da câmera sem recorte a cada captura (as 300 mais recentes). Ficam junto com o log, escondidas do aluno, para reproduzir falhas de detecção. Têm a imagem do aluno.
- **Instalação sem administrador:** o instalador instala para o usuário atual (`%LOCALAPPDATA%\Programs\RaioX`) sem pedir senha. Na primeira tela, dá para escolher instalar para todos os usuários (`C:\Program Files\RaioX`, exige administrador).
- **Desinstalação:** remove o programa, mas mantém os exames e a chave, que são dados do usuário.

As pastas só mudam no programa empacotado (`config.INSTALADO`, que vem de `sys.frozen`). Rodando pelo código-fonte, exames, chave e log continuam no repositório, como antes.

## Arquivos

| Caminho | Função |
|---|---|
| `raiox/pastas.py` | Descobre Documentos e `%APPDATA%` e se o programa está empacotado |
| `instalador/raiox.spec` | Configuração do PyInstaller: gera `dist/RaioX/RaioX.exe` com o Python embutido (modo pasta, que abre mais rápido que o arquivo único) |
| `instalador/raiox.iss` | Script do Inno Setup: gera `dist/Instalar_RaioX_<versão>.exe` com os atalhos |
| `.github/workflows/instalador-windows.yml` | Gera o instalador numa máquina Windows do GitHub |
| `requirements-build.txt` | PyInstaller, com versão fixada |

## Como gerar uma versão

O PyInstaller não gera `.exe` do Windows a partir do Linux. Por isso o instalador é montado pelo GitHub Actions:

1. Atualize `__version__` em `raiox/__init__.py` (ex.: `1.0.1`).
2. Faça o commit e crie a tag com o mesmo número: `git tag v1.0.1 && git push origin v1.0.1`.
3. O workflow roda os testes no Windows, gera o executável e o instalador e cria a Release da tag com o `Instalar_RaioX_1.0.1.exe` anexado.

Para testar sem criar uma versão, rode o workflow pela aba **Actions → Instalador Windows → Run workflow**. O instalador fica nos artefatos da execução.

Para gerar num Windows local (com o uv e o Inno Setup 6 instalados):

```powershell
uv venv --python 3.14 --python-preference only-managed .venv
uv pip install --python .venv -r requirements-build.txt
.venv\Scripts\pyinstaller instalador\raiox.spec --noconfirm --distpath dist --workpath build
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" /DAppVersion=1.0.1 instalador\raiox.iss
```

## Limitações

- **Sem assinatura digital:** na primeira execução do instalador, o Windows SmartScreen mostra "O Windows protegeu o computador". É preciso clicar em **Mais informações → Executar assim mesmo**. Tirar o aviso exige um certificado de assinatura de código (pago).
- **Ícone do executável:** a janela usa o logotipo como ícone, mas o `RaioX.exe` e o atalho usam o ícone padrão do PyInstaller. Para trocar, adicione um `.ico` e o parâmetro `icon=` no `EXE` do `raiox.spec`.
- **Validação:** o executável foi testado só no Linux (o diagnóstico e a abertura da janela funcionaram). No Windows 10 do laboratório, o programa rodou pelo código-fonte em 30/11/2026: câmera pelo Media Foundation, chave digitada na janela e RX gerado. O instalador ainda não foi gerado nem testado no Windows (veja "Próximos passos" em [plano_refatoracao.md](plano_refatoracao.md)).
