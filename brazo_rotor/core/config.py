"""Configuración de Brazo Final: secuencias de movimientos por color, colores y tiempos.

Se guarda en un archivo JSON dentro de la carpeta de datos del usuario:
    Windows: %APPDATA%\\Brazo Final\\configuracion.json
Si el archivo está dañado, se guarda una copia (configuracion.danado.json) y se usan los valores de ejemplo.

Versión 3: cada color tiene su propia secuencia, independiente de las demás. Cada fila es de un tipo:
    mover  -> una posición del brazo (pose b, h, c, g)
    leer   -> posición en la que el sensor lee el color del bloque
La primera fila de cada secuencia es el reposo. Puedes copiar cualquier fila a otro color.
Los archivos de la versión 2 (una sola secuencia con filas de vaso) y de la versión 1 se convierten solos.
"""
import copy
import json
import os
import shutil
from pathlib import Path

from .color import COLORES

VERSION = 3
TIPOS = ("mover", "leer")
TIPOS_V2 = ("mover", "leer", "vaso")
COLOR_DE_LECTURA = COLORES[0]   # el reposo y la fila «Leer color» salen de la secuencia de este color

# ----- ejemplo de la versión 1 (15 movimientos). Solo sirve de punto de partida y para convertir archivos viejos.
# Garra: 20 = abierta, 60 = cerrada (montaje probado).
_V1_MOVIMIENTOS = [
    {"b": 90, "h": 90, "c": 90, "g": 10},    # 1 reposo
    {"b": 120, "h": 70, "c": 100, "g": 20},  # 2 sobre la torre
    {"b": 120, "h": 40, "c": 120, "g": 20},  # 3 bajar al bloque
    {"b": 120, "h": 40, "c": 120, "g": 20},  # 4 abrir garra
    {"b": 120, "h": 40, "c": 120, "g": 60},  # 5 cerrar garra (agarrar)
    {"b": 120, "h": 70, "c": 100, "g": 60},  # 6 subir de la torre
    {"b": 90, "h": 100, "c": 80, "g": 60},   # 7 sobre el sensor
    {"b": 90, "h": 80, "c": 110, "g": 60},   # 8 bajar al sensor
    {"b": 90, "h": 80, "c": 110, "g": 60},   # 9 pausa: leer color
    {"b": 90, "h": 100, "c": 80, "g": 60},   # 10 subir del sensor
    {"b": 0, "h": 0, "c": 0, "g": 60},       # 11 sobre el vaso (posición del vaso)
    {"b": 0, "h": 0, "c": 0, "g": 60},       # 12 bajar al vaso (posición del vaso)
    {"b": 0, "h": 0, "c": 0, "g": 20},       # 13 abrir garra: soltar
    {"b": 0, "h": 0, "c": 0, "g": 20},       # 14 subir del vaso (posición del vaso)
    {"b": 90, "h": 90, "c": 90, "g": 10},    # 15 volver al reposo
]


def _vaso_v1(base):
    return {"sobre": {"b": base, "h": 80, "c": 100}, "bajar": {"b": base, "h": 95, "c": 115}}


_V1_VASOS = {"BLANCO": _vaso_v1(40), "ROJO": _vaso_v1(55), "AZUL": _vaso_v1(70),
             "VERDE": _vaso_v1(85), "NULO": _vaso_v1(125)}


def _pose(p):
    return {k: int(p[k]) for k in ("b", "h", "c", "g")}


def fila_mover(nombre, pose):
    return {"tipo": "mover", "nombre": str(nombre)[:60], "pose": _pose(pose)}


def fila_leer(nombre, pose):
    return {"tipo": "leer", "nombre": str(nombre)[:60], "pose": _pose(pose)}


def _filas_v2_por_color(filas):
    """Filas de la versión 2 (con filas de vaso) -> una lista de filas por color."""
    salida = {}
    for c in COLORES:
        lista = []
        for f in filas:
            if f["tipo"] == "vaso":
                lista.append(fila_mover(f["nombre"], f["poses"][c]))
            elif f["tipo"] == "leer":
                lista.append(fila_leer(f["nombre"], f["pose"]))
            else:
                lista.append(fila_mover(f["nombre"], f["pose"]))
        salida[c] = lista
    return salida


def _filas_v1(movs, vasos):
    """Los 15 movimientos fijos de la versión 1 -> filas de la versión 2 (con filas de vaso)."""
    def vaso(parte, i):
        return {c: {"b": vasos[c][parte]["b"], "h": vasos[c][parte]["h"], "c": vasos[c][parte]["c"],
                    "g": movs[i]["g"]} for c in COLORES}
    def fv(nombre, poses):
        return {"tipo": "vaso", "nombre": nombre, "poses": {c: _pose(poses[c]) for c in COLORES}}
    return [
        fila_mover("Reposo", movs[0]),
        fila_mover("Sobre la torre", movs[1]),
        fila_mover("Bajar al bloque", movs[2]),
        fila_mover("Abrir garra", movs[3]),
        fila_mover("Cerrar garra (agarrar)", movs[4]),
        fila_mover("Subir de la torre", movs[5]),
        fila_mover("Sobre el sensor", movs[6]),
        fila_mover("Bajar al sensor", movs[7]),
        fila_leer("Leer color", movs[8]),
        fila_mover("Subir del sensor", movs[9]),
        fv("Sobre el vaso", vaso("sobre", 10)),
        fv("Bajar al vaso", vaso("bajar", 11)),
        fv("Soltar en el vaso", vaso("bajar", 12)),
        fv("Subir del vaso", vaso("sobre", 13)),
    ]


def secuencias_por_defecto():
    """Una secuencia completa e independiente para cada color."""
    return _filas_v2_por_color(_filas_v1(_V1_MOVIMIENTOS, _V1_VASOS))


def configuracion_por_defecto():
    return {
        "version": VERSION,
        "secuencias": secuencias_por_defecto(),
        "colores": [],          # referencias guardadas en la pestaña 1
        "min_ciclo_s": 30,      # tiempo mínimo de cada bloque en automático
        "pausa_movimiento_s": 3,  # pausa mínima entre un movimiento y el siguiente
        "puerto": "Auto",
    }


def carpeta_datos():
    """Carpeta de datos de Brazo Final. Si existe la de la versión anterior (Brazo Rotor), se copia una vez."""
    base = Path(os.environ.get("APPDATA") or str(Path.home() / ".config"))
    carpeta = base / "Brazo Final"
    anterior = base / "Brazo Rotor"
    if not carpeta.exists() and anterior.exists():
        shutil.copytree(anterior, carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def ruta_configuracion():
    return carpeta_datos() / "configuracion.json"


def _validar_pose(p):
    if not isinstance(p, dict):
        raise ValueError("pose: se espera un objeto")
    return _pose(p)


def normalizar_lista(filas, nombre):
    """Una secuencia de un color. Puede estar vacía o incompleta mientras la armas;
    lo que sí se revisa es que cada fila tenga un tipo y una posición válidos,
    que la primera sea el reposo y que haya como máximo una fila «Leer color»."""
    if not isinstance(filas, list):
        raise ValueError(f"{nombre}: se espera una lista de filas")
    salida = []
    for i, fila in enumerate(filas):
        if not isinstance(fila, dict) or fila.get("tipo") not in TIPOS:
            raise ValueError(f"{nombre}, fila {i + 1}: tipo desconocido")
        salida.append({"tipo": fila["tipo"], "nombre": str(fila.get("nombre", ""))[:60],
                       "pose": _validar_pose(fila.get("pose"))})
        if "espera_s" in fila:   # tiempo de espera propio de esta fila (opcional)
            espera = float(fila["espera_s"])
            if not 0 <= espera <= 60:
                raise ValueError(f"{nombre}, fila {i + 1}: la espera debe estar entre 0 y 60 s")
            salida[-1]["espera_s"] = round(espera, 1)
    if salida and salida[0]["tipo"] != "mover":
        raise ValueError(f"{nombre}: la primera fila debe ser el reposo (movimiento)")
    if sum(f["tipo"] == "leer" for f in salida) > 1:
        raise ValueError(f"{nombre}: solo puede haber una fila «Leer color»")
    return salida


def normalizar(datos):
    """Valida un diccionario de configuración. Lanza ValueError si algo no cuadra."""
    if not isinstance(datos, dict):
        raise ValueError("la configuración no es un objeto")
    if "secuencias" in datos:
        sec = datos["secuencias"]
        if not isinstance(sec, dict):
            raise ValueError("secuencias: se espera un objeto por color")
        secuencias = {c: normalizar_lista(sec.get(c, []), f"secuencia {c}") for c in COLORES}
    elif "secuencia" in datos:  # versión 2: una sola secuencia con filas de vaso
        filas = datos["secuencia"]
        if not isinstance(filas, list) or len(filas) < 2:
            raise ValueError("secuencia: se necesita el reposo y al menos un movimiento más")
        for i, f in enumerate(filas):
            if not isinstance(f, dict) or f.get("tipo") not in TIPOS_V2:
                raise ValueError(f"fila {i + 1}: tipo desconocido")
            if f["tipo"] == "vaso":
                if not isinstance(f.get("poses"), dict):
                    raise ValueError(f"fila {i + 1}: faltan las posiciones de los vasos")
                for c in COLORES:
                    _validar_pose(f["poses"][c])
            else:
                _validar_pose(f.get("pose"))
        secuencias = {c: normalizar_lista(lista, f"secuencia {c}")
                      for c, lista in _filas_v2_por_color(filas).items()}
    elif "movimientos" in datos:  # archivo de la versión 1
        movs = datos["movimientos"]
        if not isinstance(movs, list) or len(movs) != 15:
            raise ValueError("movimientos: se esperan 15")
        movs = [_validar_pose(m) for m in movs]
        vasos = datos.get("vasos", _V1_VASOS)
        for c in COLORES:
            for parte in ("sobre", "bajar"):
                for k in ("b", "h", "c"):
                    int(vasos[c][parte][k])
        secuencias = {c: normalizar_lista(lista, f"secuencia {c}")
                      for c, lista in _filas_v2_por_color(_filas_v1(movs, vasos)).items()}
    else:
        secuencias = secuencias_por_defecto()
    colores = datos.get("colores", [])
    if not isinstance(colores, list):
        raise ValueError("colores: se espera una lista")
    for ref in colores:
        if ref["c"] not in COLORES:
            raise ValueError("color desconocido: " + str(ref["c"]))
        for k in ("r", "g", "b", "l"):
            int(ref[k])
    minimo = int(datos.get("min_ciclo_s", 30))
    if not 1 <= minimo <= 600:
        raise ValueError("min_ciclo_s fuera de rango")
    pausa = int(datos.get("pausa_movimiento_s", 3))
    if not 0 <= pausa <= 60:
        raise ValueError("pausa_movimiento_s fuera de rango")
    return {
        "version": VERSION,
        "secuencias": secuencias,
        "colores": [{"c": r["c"], "r": int(r["r"]), "g": int(r["g"]), "b": int(r["b"]), "l": int(r["l"])}
                    for r in colores],
        "min_ciclo_s": minimo,
        "pausa_movimiento_s": pausa,
        "puerto": str(datos.get("puerto", "Auto")),
    }


def cargar(ruta=None):
    ruta = Path(ruta) if ruta else ruta_configuracion()
    if not ruta.exists():
        return configuracion_por_defecto()
    try:
        return normalizar(json.loads(ruta.read_text(encoding="utf-8")))
    except (ValueError, KeyError, TypeError, OSError):
        try:
            os.replace(ruta, ruta.with_name(ruta.stem + ".danado.json"))
        except OSError:
            pass
        return configuracion_por_defecto()


def leer_archivo(ruta):
    """Lee una configuración elegida por el usuario. Lanza ValueError/OSError si no es válida.
    A diferencia de cargar(), no modifica ni renombra el archivo."""
    try:
        return normalizar(json.loads(Path(ruta).read_text(encoding="utf-8")))
    except (KeyError, TypeError, json.JSONDecodeError) as e:
        raise ValueError(str(e)) from e


def guardar(cfg, ruta=None):
    """Guarda de forma segura: primero en un archivo temporal y luego lo reemplaza."""
    ruta = Path(ruta) if ruta else ruta_configuracion()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(normalizar(cfg), indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporal, ruta)
