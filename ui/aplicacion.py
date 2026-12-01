"""Aplicación: une el enlace con el Arduino, el ciclo de movimientos y la interfaz.

Las pestañas hablan solo con esta clase. Los hilos que trabajan en segundo plano avisan a la
interfaz con señales de Qt, así la pantalla nunca se bloquea.
"""
import collections
import copy
import threading
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ..core import config, registro
from ..core.ciclo import Ciclo, colores_sin_secuencia, reposo_de, tiempo_movimiento_ms
from ..core.enlace import Enlace
from ..core.protocolo import LIMITES, interpretar, limitar, ordenes_pose, ORDEN_PARO, Lectura


class Aplicacion(QObject):
    estado_enlace = Signal(str)     # texto de estado del enlace
    enlace_cambio = Signal(bool)    # True cuando el brazo está listo para recibir órdenes
    lectura = Signal(object)        # Lectura del sensor
    brazo = Signal(list)            # posición actual [b, h, c, g]
    fase_cambio = Signal(str, str)  # (evento, color)
    aviso = Signal(str)
    ciclo_fin = Signal(str, int)    # (motivo, bloques completados)
    registro_cambio = Signal()      # cambió la lista de bloques clasificados

    def __init__(self, cfg, ruta=None):
        super().__init__()
        self.cfg = cfg
        self.ruta = ruta
        primera = reposo_de(cfg)
        self.posicion = [primera["b"], primera["h"], primera["c"], primera["g"]]
        self._bloqueo = threading.Lock()
        self._muestras = collections.deque(maxlen=500)
        self._cancelar = threading.Event()
        self._parar_auto = threading.Event()
        self._hilo = None
        self.corriendo = False
        self.enlace = Enlace(self._al_recibir, self._al_estado, cfg.get("puerto", "Auto"))
        # registro de bloques clasificados (sin NULO)
        self._bloqueo_registro = threading.Lock()
        carpeta = Path(ruta).parent if ruta else config.carpeta_datos()
        self.ruta_registro = carpeta / registro.NOMBRE_ARCHIVO
        self.registro = registro.cargar(self.ruta_registro)

    # ----- conexión -----
    def iniciar(self):
        self.enlace.iniciar()

    def cerrar(self):
        self._cancelar.set()
        self.enlace.detener()

    @property
    def conectado(self):
        return self.enlace.conectado

    @property
    def pausado(self):
        return self.enlace.pausado

    def desconectar(self):
        """Corta el ciclo en marcha y cierra el puerto. El brazo queda sosteniendo su última posición."""
        self._cancelar.set()
        self._parar_auto.set()
        self.enlace.pausar()
        self.aviso.emit("Desconectando… espera el mensaje «Desconectado» antes de retirar el cable.")

    def conectar(self):
        self.enlace.reanudar()
        self.aviso.emit("Conectando el brazo…")

    def cambiar_puerto(self, puerto):
        self.cfg["puerto"] = puerto
        self.guardar()
        self.enlace.cambiar_puerto(puerto)

    def _al_estado(self, texto):
        self.estado_enlace.emit(texto)
        self.enlace_cambio.emit(self.enlace.conectado)

    def _al_recibir(self, linea):
        tipo, dato = interpretar(linea)
        if tipo == "sensor":
            with self._bloqueo:
                self._muestras.append((time.monotonic(), dato))
            self.lectura.emit(dato)
        elif tipo == "pos":
            with self._bloqueo:
                self.posicion = list(dato)
            self.brazo.emit(list(dato))
        elif tipo == "aviso":
            self.aviso.emit("El brazo no recibe órdenes desde hace unos segundos.")
        elif tipo == "error":
            self.aviso.emit("Aviso del Arduino: " + str(dato))
        elif tipo == "listo":
            self.enlace_cambio.emit(self.enlace.conectado)

    # ----- movimiento -----
    def _mover(self, pose):
        """Envía una pose al brazo. Devuelve los ms a esperar, o None si no hay conexión."""
        if not self.enlace.conectado:
            return None
        nueva = {k: limitar(i, pose[k]) for i, k in enumerate(("b", "h", "c", "g"))}
        with self._bloqueo:
            anterior = dict(zip(("b", "h", "c", "g"), self.posicion))
            self.posicion = [nueva["b"], nueva["h"], nueva["c"], nueva["g"]]
        for orden in ordenes_pose(nueva):
            self.enlace.enviar(orden)
        self.brazo.emit(list(self.posicion))
        return tiempo_movimiento_ms(anterior, nueva)

    def mover_manual(self, pose):
        """Movimiento desde la interfaz: no espera, solo envía la pose."""
        if self.corriendo:
            self.aviso.emit("Hay un ciclo en marcha. Usa EMERGENCIA si necesitas parar ya.")
            return False
        return self._mover(pose) is not None

    def soltar_servos(self):
        self.enlace.urgente(ORDEN_PARO)
        self.aviso.emit("Servos sueltos. El brazo puede caer si no lo sujetas.")

    def parada_emergencia(self):
        self._cancelar.set()
        self._parar_auto.set()
        self.enlace.urgente(ORDEN_PARO)
        self.aviso.emit("PARADA DE EMERGENCIA: servos sueltos.")

    # ----- sensor -----
    def leer_muestras(self, segundos):
        inicio = time.monotonic()
        self._cancelar.wait(segundos)
        with self._bloqueo:
            return [lectura for t, lectura in self._muestras if t >= inicio]

    # ----- ciclos -----
    def ejecutar(self, automatico):
        """Inicia un ciclo (automatico=False) o el modo automático (True) en segundo plano."""
        if self.corriendo:
            return False
        if not self.enlace.conectado:
            self.aviso.emit("Conecta el brazo primero.")
            return False
        if not self.cfg["colores"]:
            self.aviso.emit("Primero guarda los colores en la pestaña 1 (sensor).")
            return False
        faltan = colores_sin_secuencia(self.cfg)
        if faltan:
            self.aviso.emit("Falta la fila «Leer color» en la secuencia de: " + ", ".join(faltan)
                            + ". Créala en la pestaña 2.")
            return False
        self._cancelar.clear()
        self._parar_auto.clear()
        self.corriendo = True
        cfg = copy.deepcopy(self.cfg)

        ciclo = Ciclo(cfg, self._mover, self.leer_muestras, self._fase_ciclo, self._cancelar)

        def correr():
            bloques = 0
            motivo = "fin"
            try:
                while True:
                    if not ciclo.ejecutar(automatico):
                        motivo = "emergencia" if self._cancelar.is_set() else "perdida"
                        break
                    bloques += 1
                    if not automatico or self._parar_auto.is_set():
                        break
                if motivo == "fin" and automatico and self._parar_auto.is_set():
                    motivo = "parado"
            finally:
                self.corriendo = False
                self.ciclo_fin.emit(motivo, bloques)

        self._hilo = threading.Thread(target=correr, name="ciclo", daemon=True)
        self._hilo.start()
        return True

    def _fase_ciclo(self, evento, color):
        self.fase_cambio.emit(evento, color or "")
        if evento == "clasificado" and color and color != "NULO":
            self._registrar(color)

    # ----- registro de bloques -----
    def _registrar(self, color):
        with self._bloqueo_registro:
            self.registro.append({"hora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "color": color})
            self._guardar_registro()
        self.registro_cambio.emit()

    def _guardar_registro(self):
        try:
            registro.guardar(self.registro, self.ruta_registro)
        except OSError as e:
            self.aviso.emit(f"No se pudo guardar el registro de bloques: {e}")

    def lista_registro(self):
        with self._bloqueo_registro:
            return list(self.registro)

    def borrar_bloque(self, indice):
        """Quita un bloque del registro (por ejemplo, si el cubo falló). Devuelve True si se borró."""
        with self._bloqueo_registro:
            if not 0 <= indice < len(self.registro):
                return False
            del self.registro[indice]
            self._guardar_registro()
        self.registro_cambio.emit()
        return True

    def borrar_registro_completo(self):
        with self._bloqueo_registro:
            self.registro.clear()
            self._guardar_registro()
        self.registro_cambio.emit()

    def parar_automatico(self):
        self._parar_auto.set()
        self.aviso.emit("Se detendrá al terminar el bloque actual.")

    # ----- configuración -----
    def guardar(self):
        try:
            config.guardar(self.cfg, self.ruta)
        except OSError as e:
            self.aviso.emit(f"No se pudo guardar la configuración: {e}")
