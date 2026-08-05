# Integral Health — Instalador para Windows

Este directorio contiene la configuración para generar el **instalador de
Windows** (`Integral-Health-Setup-2.0.0.exe`) que instala todo en automático.

## ¿Cómo se genera el EXE?

El EXE **no se compila en macOS** (PyInstaller no hace cross-compile).
Se compila automáticamente en **GitHub Actions** con un runner de Windows:

1. Al publicar un release (`v*`) o manualmente desde
   *Actions → Build Windows Installer → Run workflow*
2. El runner instala Python 3.11 + dependencias
3. `PyInstaller` compila `IntegralHealth.exe` (onefile)
4. `Inno Setup` arma el instalador
5. El instalador se sube como **asset del release**

## Qué hace el instalador (todo automático)

| Paso | Qué instala |
|---|---|
| 1 | Copia la app (IntegralHealth.exe + instance/) en `C:\Program Files\Integral Health` |
| 2 | (Opcional) Descarga e instala **GTK3-Runtime** — necesario para generar PDFs con WeasyPrint |
| 3 | Crea accesos directos (Escritorio + Menú Inicio) |
| 4 | Al primer arranque crea la base de datos y los datos iniciales |
| 5 | Abre el navegador en `http://127.0.0.1:5051/login` |

## Usuarios por defecto

- **Doctor:** `doctor` / `doctor123`
- **Admin:** `admin` / `admin`
- Nuevos médicos: pueden **registrarse solos** desde la pantalla de login
  (con validación de cédula contra el Registro Nacional de Profesionistas SEP).
- Cada médico puede **crear asistentes** desde su cuenta (Menú → Personal).

## Archivos

| Archivo | Propósito |
|---|---|
| `run_windows.py` | Entry point para Windows (abre navegador + corre la app) |
| `openemr-lite.spec` | Spec de PyInstaller |
| `instalador.iss` | Script de Inno Setup (instalador) |
| `icono.ico` | Ícono de la app |

## Desarrollar en Windows (sin instalador)

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python windows\run_windows.py
```

## Notas

- Los **datos clínicos** se guardan en `instance/` dentro de la carpeta de
  instalación. Al desinstalar se pregunta si conservarlos (backup manual
  recomendado: copiar la carpeta `instance`).
- WeasyPrint en Windows requiere el GTK3-Runtime (se ofrece como opción en
  el instalador). Sin él, la app funciona pero los PDFs no se generan.
