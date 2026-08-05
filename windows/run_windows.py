#!/usr/bin/env python3
"""
run_windows.py — Entry point para Windows (empaquetado con PyInstaller).
Abre el navegador automáticamente al arrancar y levanta el servidor local.

Ejecutable generado por GitHub Actions (windows-latest + Inno Setup).
"""
import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

# Asegurar que las librerías de WeasyPrint (GTK) estén en el PATH de Windows
_gtk_dirs = [
    r"C:\Program Files\GTK3-Runtime Win64\bin",
    r"C:\GTK3-Runtime Win64\bin",
    os.path.join(Path(sys.executable).parent, "GTK3-Runtime", "bin"),
]
for _d in _gtk_dirs:
    if os.path.isdir(_d):
        os.environ["PATH"] = _d + os.pathsep + os.environ.get("PATH", "")
        os.environ["DYLD_LIBRARY_PATH"] = ""  # no-op en Windows, por seguridad

HOST = "127.0.0.1"
PORT = 5051
URL = f"http://{HOST}:{PORT}/login"


def _abrir_navegador():
    """Espera a que el servidor esté listo y abre el navegador."""
    import urllib.request
    for _ in range(30):
        try:
            urllib.request.urlopen(URL, timeout=2)
            break
        except Exception:
            time.sleep(0.5)
    webbrowser.open(URL)


if __name__ == "__main__":
    # En un EXE onefile, __file__ apunta a _MEIPASS (temporal, se borra al
    # cerrar). Los datos deben vivir junto al ejecutable (sys.executable).
    if getattr(sys, "frozen", False):
        BASE = Path(sys.executable).resolve().parent
    else:
        BASE = Path(__file__).resolve().parent
    os.chdir(BASE)
    sys.path.insert(0, str(BASE))

    # Crear carpetas necesarias (equivalente a lo que hace app.py en macOS)
    INSTANCE = BASE / "instance"
    WOUND_PHOTOS = INSTANCE / "wound_photos"
    WOUND_PHOTOS.mkdir(parents=True, exist_ok=True)
    (INSTANCE / "lab_pdfs").mkdir(parents=True, exist_ok=True)
    (INSTANCE / "instrucciones").mkdir(parents=True, exist_ok=True)
    (BASE / "logs").mkdir(exist_ok=True)

    # Aviso en consola
    print("=" * 50)
    print("  Integral Health — Servidor local")
    print(f"  Abriendo: {URL}")
    print("  Presiona Ctrl+C para detener.")
    print("=" * 50)

    # Abrir navegador en segundo plano
    threading.Thread(target=_abrir_navegador, daemon=True).start()

    # Importar app (después de setear rutas) y correr
    import app as app_module

    # app.py ya define app; forzar modo servidor local sin debug
    app_module.app.run(host=HOST, port=PORT, debug=False)
