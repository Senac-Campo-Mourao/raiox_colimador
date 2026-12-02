; Script do Inno Setup: gera dist\Instalar_RaioX_<versão>.exe a partir de dist\RaioX\.
; Uso (no Windows, depois do PyInstaller): iscc /DAppVersion=1.0.1 instalador\raiox.iss
; Veja context/instalador.md.

#ifndef AppVersion
  #define AppVersion "1.0.1"
#endif
#define AppName "Simulador de Raio-X"
#define AppExe "RaioX.exe"

[Setup]
; O AppId identifica o programa nas atualizações. Não mude.
AppId={{6F1C2E7A-4B3D-4C8E-9A51-2D7E0B9F3A64}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
DefaultDirName={autopf}\RaioX
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Instala só para o usuário atual, sem pedir senha de administrador
; (o usuário pode escolher instalar para todos no início).
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Instalar_RaioX_{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\RaioX\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

; Os exames (Documentos\RaioX\exames) e a chave (%APPDATA%\RaioX) não são apagados
; na desinstalação: são dados do usuário.
