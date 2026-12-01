"""Rutas a los archivos del proyecto, tanto en desarrollo como dentro del .exe (PyInstaller)."""
import os
import sys
from pathlib import Path


def ruta_recurso(*partes):
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)))
    else:
        base = Path(__file__).resolve().parent.parent
    return str(base.joinpath(*partes))
