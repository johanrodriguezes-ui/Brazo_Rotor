"""Enlace estable con el Arduino por USB.

Todo el acceso al puerto ocurre en UN solo hilo, así no hay dos hilos escribiendo a la vez.
- Si el puerto se pierde (cable movido, Arduino reiniciado, suspensión), se reconecta solo.
- Cada 3 s manda ID? como latido; si en 6 s no llega ningún dato, da el enlace por muerto y reconecta.
- Las órdenes normales se encolan. La orden de paro (X) va en una cola aparte y sale primero.
- Al abrir el puerto el Arduino se reinicia: se espera 2.2 s antes de considerarlo listo.
"""
import collections
import queue
import threading
import time

import serial
from serial.tools import list_ports

BAUDIOS = 115200
TIEMPO_SIN_DATOS = 6.0
PAUSA_REINICIO = 2.2
REINTENTO = 1.5
LATIDO_CADA = 3.0
IDENTIFICADORES_ARDUINO = (0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4)  # Arduino, CH340, FTDI, CP210x


def detectar_puerto(preferido="Auto"):
    """Devuelve el nombre del puerto a usar o None si no hay ninguno disponible."""
    puertos = list(list_ports.comports())
    if preferido and preferido != "Auto":
        for p in puertos:
            if p.device == preferido:
                return p.device
        return None
    for p in puertos:
        descripcion = (p.description or "").lower()
        if p.vid in IDENTIFICADORES_ARDUINO or "arduino" in descripcion or "ch340" in descripcion:
            return p.device
    return None


def puertos_disponibles():
    return [p.device for p in list_ports.comports()]


class Enlace:
    def __init__(self, al_recibir, al_estado, puerto="Auto"):
        self._al_recibir = al_recibir      # función(linea: str)
        self._al_estado = al_estado        # función(texto: str)
        self.puerto_preferido = puerto
        self._cola = queue.Queue()
        self._urgente = collections.deque()
        self._parar = threading.Event()
        self._hilo = None
        self._ser = None
        self.listo = False
        self.puerto_actual = None
        self._t_abre = 0.0
        self._t_dato = 0.0
        self._t_tx = 0.0
        self._reabrir = False
        self._pausado = False
        self._aviso_pausa = False

    # ----- control desde la interfaz -----
    def iniciar(self):
        if self._hilo and self._hilo.is_alive():
            return
        self._parar.clear()
        self._hilo = threading.Thread(target=self._bucle, name="enlace-serie", daemon=True)
        self._hilo.start()

    def detener(self):
        self._parar.set()
        if self._hilo:
            self._hilo.join(timeout=3)

    def cambiar_puerto(self, puerto):
        """Cambia el puerto preferido; si ya hay uno abierto, se cierra y se abre el nuevo."""
        self.puerto_preferido = puerto
        self._reabrir = True

    def pausar(self):
        """Desconexión manual: cierra el puerto y deja de reconectar hasta reanudar."""
        self._pausado = True

    def reanudar(self):
        self._pausado = False

    @property
    def pausado(self):
        return self._pausado

    def enviar(self, texto):
        self._cola.put(texto)

    def urgente(self, texto):
        self._urgente.append(texto)

    @property
    def conectado(self):
        return self.listo and self._ser is not None

    @property
    def segundos_sin_datos(self):
        return time.monotonic() - self._t_dato if self._t_dato else float("inf")

    # ----- hilo de E/S -----
    def _estado(self, texto):
        try:
            self._al_estado(texto)
        except Exception:
            pass

    def _recibir(self, linea):
        try:
            self._al_recibir(linea)
        except Exception:
            pass  # un error en la interfaz no debe tumbar el enlace

    def _abrir(self):
        nombre = detectar_puerto(self.puerto_preferido)
        if not nombre:
            self._estado("Buscando el Arduino…")
            return False
        try:
            self._ser = serial.Serial(nombre, BAUDIOS, timeout=0.05, write_timeout=1)
        except (serial.SerialException, OSError):
            self._ser = None
            self._estado(f"No se pudo abrir {nombre}. ¿Lo está usando otro programa?")
            return False
        self.puerto_actual = nombre
        self.listo = False
        self._t_abre = time.monotonic()
        self._t_dato = time.monotonic()
        self._estado(f"Conectando a {nombre}…")
        return True

    def _cerrar(self, motivo):
        try:
            if self._ser is not None:
                self._ser.close()
        except Exception:
            pass
        self._ser = None
        self.listo = False
        self.puerto_actual = None
        self._estado(motivo)

    def _vaciar_pendientes(self):
        self._urgente.clear()
        while True:
            try:
                self._cola.get_nowait()
            except queue.Empty:
                break

    def _escribir(self, texto):
        if self._ser is None:
            return
        self._ser.write((texto + "\n").encode("ascii", "replace"))
        self._t_tx = time.monotonic()

    def _bucle(self):
        buffer = b""
        while not self._parar.is_set():
            if self._pausado:
                if not self._aviso_pausa:
                    self._urgente.clear()
                    mensaje = "Desconectado. Ya puedes retirar el cable USB."
                    if self._ser is not None:
                        self._cerrar(mensaje)
                    else:
                        self._estado(mensaje)
                    self._aviso_pausa = True
                self._parar.wait(0.2)
                continue
            self._aviso_pausa = False
            if self._reabrir:
                self._reabrir = False
                if self._ser is not None:
                    self._cerrar("Cambiando de puerto…")
            if self._ser is None:
                if not self._abrir():
                    self._parar.wait(REINTENTO)
                    continue
            try:
                ahora = time.monotonic()
                if not self.listo:
                    # Mientras el Arduino arranca se descarta lo pendiente: no se manda nada a ciegas.
                    self._vaciar_pendientes()
                    if ahora - self._t_abre >= PAUSA_REINICIO:
                        self.listo = True
                        self._escribir("ID?")
                        self._escribir("POS?")
                        self._estado("Conectado")
                else:
                    while self._urgente:
                        self._escribir(self._urgente.popleft())
                    while True:
                        try:
                            texto = self._cola.get_nowait()
                        except queue.Empty:
                            break
                        self._escribir(texto)
                    if ahora - self._t_tx > LATIDO_CADA:
                        self._escribir("ID?")

                trozo = self._ser.read(256)
                if trozo:
                    self._t_dato = time.monotonic()
                    buffer += trozo
                    while b"\n" in buffer:
                        linea, buffer = buffer.split(b"\n", 1)
                        self._recibir(linea.decode("utf-8", "replace").strip())
                if self.listo and time.monotonic() - self._t_dato > TIEMPO_SIN_DATOS:
                    raise serial.SerialException("el brazo dejó de responder")
            except (serial.SerialException, OSError):
                buffer = b""
                self._cerrar("Se perdió la conexión. Reconectando…")
                self._parar.wait(REINTENTO)
        self._cerrar("Desconectado")
