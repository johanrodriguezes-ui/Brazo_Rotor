"""Importar y exportar los colores guardados en CSV.

Formato (igual que el detector de color):  Numero;Color;Rojo;Verde;Azul;Luz
El archivo se guarda con BOM para que Excel lo abra con tildes correctamente.
"""
from .color import COLORES

ENCABEZADO = "Numero;Color;Rojo;Verde;Azul;Luz"


def exportar(referencias):
    filas = [ENCABEZADO]
    for i, r in enumerate(referencias, start=1):
        filas.append(f"{i};{r['c']};{r['r']};{r['g']};{r['b']};{r['l']}")
    return "﻿" + "\r\n".join(filas) + "\r\n"


def importar(texto):
    """Devuelve (referencias_validas, numeros_de_linea_ignorados)."""
    validas, ignoradas = [], []
    texto = texto.lstrip("﻿")
    for n, linea in enumerate(texto.splitlines(), start=1):
        if not linea.strip():
            continue
        separador = ";" if ";" in linea else ","
        partes = [p.strip() for p in linea.split(separador)]
        if n == 1 and partes and partes[0].lower().startswith("numero"):
            continue  # encabezado
        try:
            if len(partes) < 6:
                raise ValueError
            color = partes[1].upper()
            r, g, b, l = (int(round(float(x))) for x in partes[2:6])
            if color not in COLORES or l <= 0:
                raise ValueError
            validas.append({"c": color, "r": r, "g": g, "b": b, "l": l})
        except ValueError:
            ignoradas.append(n)
    return validas, ignoradas
