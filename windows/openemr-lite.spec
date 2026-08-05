# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec para Integral Health (Windows).
Uso: pyinstaller --clean --noconfirm windows/openemr-lite.spec
"""
import os

block_cipher = None

# Raíz del proyecto (la carpeta que contiene app.py)
# SPEC = ruta completa al .spec; su dirname es la carpeta windows/; padre = raíz
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(SPEC)), ".."))

datas = [
    # Carpetas de la aplicación (blueprints, static)
    (os.path.join(ROOT, "app"), "app"),
    (os.path.join(ROOT, "static"), "static"),
    # Configs y seeds
    (os.path.join(ROOT, "config.py"), "."),
    (os.path.join(ROOT, "seeds.py"), "."),
    (os.path.join(ROOT, "modules_config.json"), "."),
    (os.path.join(ROOT, "models.py"), "."),
    # NOTA: instance/ NO se incluye (está en .gitignore y no existe en el
    # runner). run_windows.py crea instance/ y subcarpetas al primer arranque.
]

a = Analysis(
    [os.path.join(ROOT, "windows", "run_windows.py")],
    pathex=[ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "app.extensions",
        "app.module_loader",
        "app.cedula_validator",
        "app.routes.auth",
        "app.routes.admin",
        "app.routes.api",
        "app.routes.appointments",
        "app.routes.bariatria",
        "app.routes.clinical_history",
        "app.routes.clinical_notes",
        "app.routes.consents",
        "app.routes.dashboard",
        "app.routes.formatos",
        "app.routes.imaging",
        "app.routes.invoices",
        "app.routes.lab",
        "app.routes.lab_pdf",
        "app.routes.norma",
        "app.routes.nursing",
        "app.routes.pacientes",
        "app.routes.pendientes",
        "app.routes.pharmacy",
        "app.routes.prescriptions",
        "app.routes.reportes",
        "app.routes.vaccines",
        "app.routes.wounds",
        "models",
        "seeds",
        "weasyprint",
        "matplotlib",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="IntegralHealth",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,          # consola visible (muestra "servidor local" y Ctrl+C)
    disable_windowed_traceback=False,
    icon=os.path.join(ROOT, "windows", "icono.ico") if os.path.exists(os.path.join(ROOT, "windows", "icono.ico")) else None,
)
