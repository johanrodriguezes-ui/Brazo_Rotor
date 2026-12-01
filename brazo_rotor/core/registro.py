"""Registro de bloques clasificados: hora y color de cada bloque.

Los bloques NULO no se registran. Si un bloque falló, se puede borrar a mano de la pestaña 4.
Se guarda en el mismo archivo de datos que la configuración.
"""
import json
import os
from pathlib import Path

from .color import COLORES

NOMBRE_ARCHIVO = "registro_bloques.json"


def cargar(ruta):
    """Lista de {'hora', 'color'}. Si el archivo no existe o está dañado, devuelve una lista vacía."""
    ruta = Path(ruta)
    if not ruta.exists():
        return []
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        return [{"hora": str(r["hora"]), "color": str(r["color"])}
                for r in datos if r["color"] in COLORES and r["color"] != "NULO"]
    except (ValueError, KeyError, TypeError, OSError):
        return []


def guardar(lista, ruta):
    """Guarda de forma segura: primero en un archivo temporal y luego lo reemplaza."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(lista, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporal, ruta)


def contar(lista):
    """Cuántos bloques hay de cada color (sin NULO)."""
    return {c: sum(1 for r in lista if r["color"] == c) for c in COLORES if c != "NULO"}
