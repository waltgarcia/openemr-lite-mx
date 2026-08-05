; Integral Health — Instalador para Windows (Inno Setup)
; Compilado por GitHub Actions. Instala todo en automático:
;  1. Copia la app (IntegralHealth.exe + datos)
;  2. Crea acceso directo en Escritorio + Menú Inicio
;  3. Registra desinstalador
;
; NOTA: GTK3-Runtime (para PDFs con WeasyPrint) NO se descarga aquí por
; simplicidad. Ver windows/README.md — se instala manualmente si se
; necesitan PDFs en Windows.
;
; Compilar (desde GitHub Actions):
;   iscc.exe windows/instalador.iss

#define MyAppName "Integral Health"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "Dr. Walter Garcia Ortiz"
#define MyAppExeName "IntegralHealth.exe"

[Setup]
AppId={{8E1F6A2C-4B3D-4E9A-9C7D-2F0A6B5C8D1E}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Integral Health
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist-instalador
OutputBaseFilename=Integral-Health-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
UsePreviousAppDir=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
; Aplicación compilada (PyInstaller onefile) — vive en dist/ de la RAÍZ
Source: "..\dist\IntegralHealth.exe"; DestDir: "{app}"; Flags: ignoreversion
; Documentación (raíz del repo)
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Iniciar {#MyAppName} ahora"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\instance"
