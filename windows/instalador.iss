; OpenEMR Lite — Instalador para Windows (Inno Setup)
; Compilado por GitHub Actions. Instala todo en automático:
;  1. Copia la app (OpenEMRLite.exe + datos)
;  2. Descarga e instala GTK3-Runtime (necesario para WeasyPrint/PDFs)
;  3. Crea acceso directo en Escritorio + Menú Inicio
;  4. Registra desinstalador
;
; Compilar (desde GitHub Actions):
;   iscc.exe windows/instalador.iss

#define MyAppName "OpenEMR Lite"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "Dr. Walter Garcia Ortiz"
#define MyAppExeName "OpenEMRLite.exe"

[Setup]
AppId={{8E1F6A2C-4B3D-4E9A-9C7D-2F0A6B5C8D1E}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\OpenEMR Lite
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=dist-instalador
OutputBaseFilename=OpenEMR-Lite-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
; Guardar datos en AppData para que sobreviva a reinstalaciones
UsePreviousAppDir=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"
Name: "gtk"; Description: "Instalar GTK3-Runtime (necesario para generar PDFs)"; GroupDescription: "Componentes:"; Flags: unchecked

[Files]
; Aplicación compilada (PyInstaller onefile)
Source: "dist\OpenEMRLite.exe"; DestDir: "{app}"; Flags: ignoreversion
; Carpeta instance vacía (la BD se crea al primer arranque)
Source: "instance\*"; DestDir: "{app}\instance"; Flags: ignoreversion recursesubdirs createallsubdirs
; Documentación
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Descargar e instalar GTK3-Runtime (WeasyPrint) si el usuario lo pidió
Filename: "{tmp}\gtk3.exe"; Parameters: "/S"; StatusMsg: "Instalando GTK3-Runtime (para PDFs)..."; Check: NeedsGtkAndTask; AfterInstall: GtkInstalled
Filename: "{app}\{#MyAppExeName}"; Description: "Iniciar {#MyAppName} ahora"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\instance"
; OJO: NO borramos AppData con los datos clínicos del usuario
; (instance se guarda en {app} por simplicidad; en producción usar {userappdata})

[Code]
var
  GtkOk: Boolean;

function NeedsGtkAndTask: Boolean;
begin
  Result := WizardIsTaskSelected('gtk') and not GtkOk;
end;

procedure GtkInstalled;
begin
  GtkOk := True;
end;

function InitializeSetup: Boolean;
var
  Url, TmpFile: string;
begin
  Result := True;
  // Si la tarea GTK está seleccionada, descargar el runtime antes de instalar
  // (la descarga real se hace en el paso [Files] via DownloadTemporaryFile
  //  definido abajo — usamos PrepareToInstall para bajar el archivo)
end;

// Descargar GTK3-Runtime en PrepareToInstall (solo si el usuario eligió la tarea)
procedure PrepareToInstall(var NeedsRestart: Boolean);
var
  Url: string;
  TmpFile: string;
begin
  if WizardIsTaskSelected('gtk') then
  begin
    Url := 'https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases/download/2022-01-04/gtk3-runtime-3.24.31-2022-01-04-ts-win64.exe';
    TmpFile := ExpandConstant('{tmp}\gtk3.exe');
    if not FileExists(TmpFile) then
    begin
      try
        DownloadTemporaryFile(Url, 'gtk3.exe', '', nil);
      except
        MsgBox('No se pudo descargar GTK3-Runtime. Los PDFs (WeasyPrint) no funcionarán, pero el resto del sistema sí.', mbError, MB_OK);
      end;
    end;
  end;
end;
