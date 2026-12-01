"""Protocolo entre Brazo Final y el firmware "Firmware MeArm con sensor.ino".

Órdenes que se envían al Arduino (una por línea, terminadas en \\n):
    S1:valor ... S4:valor   mueve base, hombro, codo y garra (sin respuesta)
    POS?                    pide la posición actual -> POS,b,h,c,g
    ID?                     pide el identificador  -> ID <id>  (también sirve de latido)
    X                       suelta todos los servos (EMERGENCIA)

Líneas que llegan desde el Arduino:
    D,r,g,b,c               lectura cruda del sensor cada 400 ms
    HB:ALIVE                latido cada 2 s
    WARN:LINK:LOST          el brazo no recibe órdenes hace 7 s
    INFO:...                avisos (paro, enlace restaurado)
    E,mensaje               error (por ejemplo sensor no responde)
"""
from dataclasses import dataclass

# Límites de cada servo: base, hombro, codo (0-180) y garra (10-90).
LIMITES = ((0, 180), (0, 180), (0, 180), (10, 90))

ORDEN_POS = "POS?"
ORDEN_ID = "ID?"
ORDEN_PARO = "X"


@dataclass(frozen=True)
class Lectura:
    """Una lectura cruda del sensor TCS3472."""
    r: int
    g: int
    b: int
    c: int  # luz total (clear)


def limitar(indice, valor):
    """Ajusta un ángulo a los límites del servo `indice` (0=base ... 3=garra)."""
    lo, hi = LIMITES[indice]
    return max(lo, min(hi, int(round(float(valor)))))


def orden_servo(indice, valor):
    """Texto de la orden para mover el servo `indice` (0..3) al ángulo `valor`."""
    return f"S{indice + 1}:{limitar(indice, valor)}"


def ordenes_pose(pose):
    """Las cuatro órdenes S1..S4 para una pose {'b','h','c','g'}. Siempre se envían las cuatro."""
    claves = ("b", "h", "c", "g")
    return [orden_servo(i, pose[k]) for i, k in enumerate(claves)]


def interpretar(linea):
    """Clasifica una línea recibida. Devuelve (tipo, dato).

    tipo: 'sensor' (dato = Lectura), 'pos' (dato = [b,h,c,g]), 'id', 'latido',
          'aviso', 'info', 'error', 'listo' o 'otro'. Nunca lanza excepciones.
    """
    linea = (linea or "").strip()
    if not linea:
        return ("vacio", None)
    try:
        if linea.startswith("D,"):
            partes = linea.split(",")
            if len(partes) == 5:
                r, g, b, c = (int(x) for x in partes[1:5])
            elif len(partes) == 6:  # D,ETIQUETA,r,g,b,c
                r, g, b, c = (int(x) for x in partes[2:6])
            else:
                return ("error", linea)
            return ("sensor", Lectura(r, g, b, c))
        if linea.startswith("POS,"):
            partes = [int(x) for x in linea.split(",")[1:]]
            if len(partes) != 4:
                return ("error", linea)
            return ("pos", partes)
    except ValueError:
        return ("error", linea)
    if linea.startswith("ID "):
        return ("id", linea[3:].strip())
    if linea.startswith("HB:"):
        return ("latido", None)
    if linea.startswith("WARN:"):
        return ("aviso", linea)
    if linea.startswith("INFO:"):
        return ("info", linea)
    if linea.startswith("E,"):
        return ("error", linea[2:])
    if linea == "READY":
        return ("listo", None)
    return ("otro", linea)
