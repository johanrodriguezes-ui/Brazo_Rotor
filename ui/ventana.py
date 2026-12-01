"""Ventana principal de Brazo Final: encabezado con logo, conexión, EMERGENCIA y las cuatro pestañas."""
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLabel, QMainWindow,
                               QPushButton, QTabWidget, QVBoxLayout, QWidget)

from ..core import config
from ..core.enlace import puertos_disponibles
from ..recursos import ruta_recurso
from .aplicacion import Aplicacion
from .pestana_automatico import PestanaAutomatico
from .pestana_clasificar import PestanaClasificar
from .pestana_movimientos import PestanaMovimientos
from .pestana_sensor import PestanaSensor


class VentanaPrincipal(QMainWindow):
    def __init__(self, app: Aplicacion):
        super().__init__()
        self.app = app
        self.setWindowTitle("Brazo Final")
        self.setWindowIcon(QIcon(ruta_recurso("assets", "icono.png")))
        self.resize(1180, 780)

        # ----- encabezado -----
        logo = QLabel()
        pixmap = QPixmap(ruta_recurso("assets", "logo.png"))
        logo.setPixmap(pixmap.scaledToHeight(56, Qt.SmoothTransformation))
        self.estado = QLabel("Conectando…")
        self.estado.setStyleSheet("font-weight:700;")
        self.puerto = QComboBox()
        self.puerto.setMinimumWidth(150)
        self.btn_buscar = QPushButton("Buscar puertos")
        self.btn_buscar.clicked.connect(self._buscar_puertos)
        self.btn_aplicar = QPushButton("Usar este puerto")
        self.btn_aplicar.clicked.connect(self._aplicar_puerto)
        self.btn_conexion = QPushButton("Desconectar")
        self.btn_conexion.setToolTip("Cierra la conexión para poder retirar el cable USB con seguridad.")
        self.btn_conexion.clicked.connect(self._alternar_conexion)
        self.btn_emergencia = QPushButton("⛔ EMERGENCIA")
        self.btn_emergencia.setStyleSheet(
            "background:#dc2626; color:white; font-weight:800; font-size:15px; padding:10px 16px; border-radius:10px;")
        self.btn_emergencia.clicked.connect(self.app.parada_emergencia)
        atajo_esc = QShortcut(QKeySequence("Esc"), self)
        atajo_esc.activated.connect(self.app.parada_emergencia)

        encabezado = QHBoxLayout()
        encabezado.addWidget(logo)
        encabezado.addStretch(1)
        encabezado.addWidget(QLabel("Puerto:"))
        encabezado.addWidget(self.puerto)
        encabezado.addWidget(self.btn_buscar)
        encabezado.addWidget(self.btn_aplicar)
        encabezado.addWidget(self.btn_conexion)
        encabezado.addSpacing(12)
        encabezado.addWidget(self.btn_emergencia)

        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        self.aviso.setStyleSheet("color:#b45309; font-weight:600; padding:2px;")
        self._limpiar_aviso = QTimer(self)
        self._limpiar_aviso.setSingleShot(True)
        self._limpiar_aviso.timeout.connect(lambda: self.aviso.setText(""))

        # ----- pestañas -----
        self.pestanas = QTabWidget()
        self.sensor = PestanaSensor(app)
        self.movimientos = PestanaMovimientos(app)
        self.clasificar = PestanaClasificar(app)
        self.automatico = PestanaAutomatico(app)
        self.pestanas.addTab(self.sensor, "1 · Sensor y colores")
        self.pestanas.addTab(self.movimientos, "2 · Movimientos")
        self.pestanas.addTab(self.clasificar, "3 · Detectar y ejecutar")
        self.pestanas.addTab(self.automatico, "4 · Automático")
        self.automatico.configuracion_cargada.connect(self.sensor.refrescar_tabla)
        self.automatico.configuracion_cargada.connect(self.movimientos.refrescar_tabla)

        central = QWidget()
        capa = QVBoxLayout(central)
        capa.addLayout(encabezado)
        capa.addWidget(self.aviso)
        capa.addWidget(self.pestanas, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Brazo Final listo.")

        # ----- señales -----
        app.estado_enlace.connect(self._estado_enlace)
        app.aviso.connect(self._mostrar_aviso)
        app.ciclo_fin.connect(lambda *_: self._refrescar())
        self._buscar_puertos()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refrescar)
        self._timer.start(250)

    # ----- conexión -----
    def _buscar_puertos(self):
        actual = self.app.cfg.get("puerto", "Auto")
        self.puerto.clear()
        self.puerto.addItem("Auto")
        for p in puertos_disponibles():
            self.puerto.addItem(p)
        indice = self.puerto.findText(actual)
        self.puerto.setCurrentIndex(max(0, indice))

    def _aplicar_puerto(self):
        self.app.cambiar_puerto(self.puerto.currentText())
        self._mostrar_aviso("Puerto actualizado: " + self.puerto.currentText())

    def _alternar_conexion(self):
        if self.app.pausado:
            self.app.conectar()
        else:
            self.app.desconectar()
        self._refrescar()

    def _estado_enlace(self, texto):
        self.estado.setText(texto)
        self._refrescar()

    def _mostrar_aviso(self, texto):
        self.aviso.setText(texto)
        self.statusBar().showMessage(texto, 6000)
        self._limpiar_aviso.start(8000)

    def _refrescar(self):
        for pestana in (self.sensor, self.movimientos, self.clasificar, self.automatico):
            if hasattr(pestana, "refrescar_estado"):
                pestana.refrescar_estado()
        if self.app.conectado and not self.app.corriendo:
            self.estado.setStyleSheet("font-weight:700; color:#166534;")
        else:
            self.estado.setStyleSheet("font-weight:700; color:#b45309;")
        self.btn_conexion.setText("Conectar" if self.app.pausado else "Desconectar")
        self.btn_emergencia.setEnabled(True)

    def closeEvent(self, evento):
        self.app.cerrar()
        super().closeEvent(evento)


def main():
    qt = QApplication(sys.argv)
    qt.setApplicationName("Brazo Final")
    qt.setWindowIcon(QIcon(ruta_recurso("assets", "icono.png")))
    cfg = config.cargar()
    app = Aplicacion(cfg, config.ruta_configuracion())
    ventana = VentanaPrincipal(app)
    ventana.show()
    app.iniciar()
    return qt.exec()
