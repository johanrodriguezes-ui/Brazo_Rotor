"""Ciclo: toma el bloque, lo lee, ejecuta los movimientos de su color y regresa al reposo.

Orden del ciclo:
  1. Se recorre la secuencia de COLOR_DE_LECTURA (BLANCO) desde el reposo hasta su fila «Leer color».
  2. En «Leer color» el brazo se queda quieto y el sensor decide el color.
  3. Se ejecutan, en orden, las filas que siguen a «Leer color» en la secuencia de ESE color.
  4. Al terminar, el brazo vuelve al reposo (primera fila de la secuencia de BLANCO).

La clase Ciclo no sabe nada de la interfaz ni del puerto: recibe funciones para
mover el brazo, leer el sensor y avisar la fase. Así se puede probar sola.
"""
import time

from .color import COLORES, bloque
from .config import COLOR_DE_LECTURA

MS_POR_GRADO = 8      # tiempo estimado por grado: el movimiento va en rampa de 2° cada 15 ms (el brazo no informa cuándo termina)
ESPERA_BASE_MS = 150  # margen fijo por movimiento
LECTURA_S = 1.6       # tiempo que el sensor mira el bloque en la fila «leer»


def tiempo_movimiento_ms(anterior, nuevo):
    """Milisegundos a esperar para pasar de la pose `anterior` a `nuevo` (dicts b,h,c,g)."""
    mayor = max(abs(nuevo[k] - anterior[k]) for k in ("b", "h", "c", "g"))
    return mayor * MS_POR_GRADO + ESPERA_BASE_MS


def lista_de_color(cfg, color):
    return cfg["secuencias"].get(color, [])


def posicion_leer(lista):
    """Índice de la fila «Leer color», o None si la secuencia no la tiene."""
    return next((i for i, f in enumerate(lista) if f["tipo"] == "leer"), None)


def colores_sin_secuencia(cfg):
    """Colores que se usan y no tienen fila «Leer color»."""
    usados = {ref["c"] for ref in cfg["colores"]} | {COLOR_DE_LECTURA}
    return sorted(c for c in usados if posicion_leer(lista_de_color(cfg, c)) is None)


def reposo_de(cfg):
    """Posición de reposo: primera fila de la secuencia de lectura."""
    lista = lista_de_color(cfg, COLOR_DE_LECTURA)
    if lista:
        return dict(lista[0]["pose"])
    return {"b": 90, "h": 90, "c": 90, "g": 10}


def secuencia_mostrada(cfg, color):
    """Todas las filas de la secuencia de ese color, en orden."""
    return lista_de_color(cfg, color)


class Ciclo:
    """Ejecuta una vuelta completa.

    mover(pose)     -> envía la pose al brazo; devuelve el tiempo a esperar en ms, o None si no se pudo enviar
    leer(segundos)  -> lista de lecturas del sensor durante ese tiempo
    fase(evento, color) -> avisa la fase actual a la interfaz
    cancelar        -> threading.Event; si se activa, el ciclo se detiene de inmediato
    escala          -> 1.0 en uso real; las pruebas usan un valor pequeño para ir más rápido
    """

    def __init__(self, cfg, mover, leer, fase, cancelar, escala=1.0):
        self.cfg = cfg
        self.mover = mover
        self.leer = leer
        self.fase = fase
        self.cancelar = cancelar
        self.escala = escala

    def _esperar(self, segundos):
        """True si se canceló mientras esperaba."""
        return self.cancelar.wait(max(0.0, segundos * self.escala))

    def _mover_fila(self, fila):
        espera_ms = self.mover(dict(fila["pose"]))
        if espera_ms is None:
            return False
        # Cada fila puede tener su propia espera («espera_s»); si no, se usa la pausa general.
        # Así el brazo termina cada movimiento (y agarra bien el bloque) antes del siguiente.
        pausa_s = fila.get("espera_s", self.cfg.get("pausa_movimiento_s", 3))
        return not self._esperar(max(espera_ms + 30, float(pausa_s) * 1000) / 1000)

    def ejecutar(self, automatico):
        """Devuelve True si el ciclo terminó, False si se canceló o no se pudo enviar."""
        inicio = time.monotonic()
        lectura = lista_de_color(self.cfg, COLOR_DE_LECTURA)
        k = posicion_leer(lectura)
        if k is None:
            raise ValueError(f"la secuencia de {COLOR_DE_LECTURA} no tiene «Leer color»")
        reposo = lectura[0]
        self.fase("tomando", None)
        color = "NULO"
        for i, fila in enumerate(lectura[:k + 1]):
            if self.cancelar.is_set():
                return False
            if fila["tipo"] == "leer":
                self.fase("proceso", color)
            self.fase("paso", str(i))
            if not self._mover_fila(fila):
                return False
            if fila["tipo"] == "leer":
                self.fase("leer", None)
                lecturas = self.leer(LECTURA_S * self.escala)
                color = bloque(lecturas, self.cfg["colores"])
                self.fase("color", color)

        lista = lista_de_color(self.cfg, color)
        kc = posicion_leer(lista)
        siguientes = lista[kc + 1:] if kc is not None else []
        for j, fila in enumerate(siguientes):
            if self.cancelar.is_set():
                return False
            self.fase("paso", str(kc + 1 + j))
            if not self._mover_fila(fila):
                return False
        self.fase("clasificado", color)

        if self.cancelar.is_set():
            return False
        self.fase("regresa", color)
        self.fase("paso", "0")
        if not self._mover_fila(reposo):
            return False

        if automatico:
            minimo = self.cfg["min_ciclo_s"]
            falta = minimo - (time.monotonic() - inicio) / self.escala
            if falta > 0 and self._esperar(falta):
                return False
        return True
