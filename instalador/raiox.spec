# Configuração do PyInstaller: gera dist/RaioX/RaioX.exe (pasta com o Python embutido).
# Uso (na raiz do repositório): pyinstaller instalador/raiox.spec --noconfirm
# Veja context/instalador.md.
import os

from PyInstaller.utils.hooks import collect_submodules

RAIZ = os.path.abspath(os.path.join(SPECPATH, ".."))

a = Analysis(
    [os.path.join(RAIZ, "raiox_colimador.py")],
    pathex=[RAIZ],
    # Imagens do programa (logotipo), lidas de raiox/recursos/ (config.PASTA_RECURSOS).
    datas=[(os.path.join(RAIZ, "raiox", "recursos"), os.path.join("raiox", "recursos"))],
    # A biblioteca do Gemini importa partes de si mesma sob demanda.
    hiddenimports=collect_submodules("google.genai"),
    excludes=["pytest", "ruff"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RaioX",
    console=False,  # sem janela de terminal; o log vai para %APPDATA%\RaioX\raiox.log
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="RaioX", upx=False)
