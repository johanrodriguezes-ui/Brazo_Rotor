"""Clasificación de colores. Es la misma lógica que el detector de color y que la página de control,
para que los valores guardados en cualquiera de las dos herramientas signifiquen lo mismo.

Un color de referencia es un dict: {"c": "ROJO", "r": .., "g": .., "b": .., "l": ..}
donde r, g, b, l son las lecturas guardadas (l = luz total).
"""
import math
from collections import Counter

COLORES = ("BLANCO", "ROJO", "AZUL", "VERDE", "NULO")
LUZ_MINIMA = 30       # por debajo de esta luz no hay bloque: NULO
DIFERENCIA_MAXIMA = 0.08
FACTOR_LUZ = 4        # la luz puede variar hasta 4 veces respecto a la referencia


def clasificar(r, g, b, c, referencias):
    """Devuelve el nombre del color de la lectura (r, g, b, c), o 'NULO' si no coincide con ninguno."""
    if c < LUZ_MINIMA:
        return "NULO"
    mejor, puntaje_mejor = "NULO", math.inf
    for ref in referencias:
        l = ref.get("l", 0)
        if l <= 0:
            continue
        veces = c / l
        dr = r / c - ref["r"] / l
        dg = g / c - ref["g"] / l
        db = b / c - ref["b"] / l
        diferencia = math.sqrt(dr * dr + dg * dg + db * db)
        puntaje = diferencia + 0.02 * abs(math.log(veces))
        dentro_de_luz = 1 / FACTOR_LUZ <= veces <= FACTOR_LUZ
        if diferencia <= DIFERENCIA_MAXIMA and dentro_de_luz and puntaje < puntaje_mejor:
            puntaje_mejor = puntaje
            mejor = ref["c"]
    return mejor


def bloque(lecturas, referencias):
    """Color del bloque a partir de varias lecturas: gana el color que más veces aparece."""
    if not lecturas:
        return "NULO"
    cuenta = Counter(clasificar(s.r, s.g, s.b, s.c, referencias) for s in lecturas)
    return cuenta.most_common(1)[0][0]
