"""Pestaña 4: modo automático. El panel solo muestra el color, la fase y el regreso al punto original."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
                               QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..core import config, registro
from .widgets import PanelFase, texto_fase


class PestanaAutomatico(QWidget):
    configuracion_cargada = Signal()

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app

        self.panel = PanelFase()
        self.panel.mostrar("", "En espera")

        self.btn_iniciar = QPushButton("▶ Iniciar automático")
        self.btn_iniciar.setStyleSheet("background:#22c55e; color:#052e16; font-weight:700; padding:10px;")
        self.btn_parar = QPushButton("⏸ Parar al terminar el bloque")
        self.btn_parar.setStyleSheet("background:#f59e0b; color:#451a03; font-weight:700; padding:10px;")
        self.minimo = QSpinBox()
        self.minimo.setRange(1, 600)
        self.minimo.setValue(int(app.cfg.get("min_ciclo_s", 30)))
        self.minimo.setSuffix(" s")
        self.minimo.valueChanged.connect(self._cambiar_minimo)
        self.pausa = QSpinBox()
        self.pausa.setRange(3, 60)
        self.pausa.setValue(max(3, int(app.cfg.get("pausa_movimiento_s", 3))))
        self.pausa.setSuffix(" s")
        self.pausa.valueChanged.connect(self._cambiar_pausa)
        self.btn_guardar = QPushButton("Guardar configuración en archivo")
        self.btn_cargar = QPushButton("Cargar configuración de archivo")
        self.estado = QLabel("Cada bloque tarda al menos el tiempo mínimo indicado.")
        self.estado.setWordWrap(True)

        self.btn_iniciar.clicked.connect(lambda: self.app.ejecutar(True))
        self.btn_parar.clicked.connect(self.app.parar_automatico)
        self.btn_guardar.clicked.connect(self.guardar_archivo)
        self.btn_cargar.clicked.connect(self.cargar_archivo)

        controles = QHBoxLayout()
        controles.addWidget(self.btn_iniciar, 2)
        controles.addWidget(self.btn_parar, 2)
        minimo = QHBoxLayout()
        minimo.addWidget(QLabel("Tiempo mínimo por bloque:"))
        minimo.addWidget(self.minimo)
        minimo.addSpacing(20)
        minimo.addWidget(QLabel("Pausa entre movimientos (mínimo 3 s):"))
        minimo.addWidget(self.pausa)
        minimo.addStretch(1)
        archivo = QHBoxLayout()
        archivo.addWidget(self.btn_guardar)
        archivo.addWidget(self.btn_cargar)

        # --- registro de bloques: hora y color; se puede borrar un bloque que falló ---
        self.contadores = QLabel()
        self.contadores.setStyleSheet("font-weight:700; font-size:13px;")
        self.tabla = QTableWidget(0, 4)
        self.tabla.setHorizontalHeaderLabels(["#", "Hora", "Color", "Borrar"])
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.setSelectionMode(QTableWidget.NoSelection)
        cabecera = self.tabla.horizontalHeader()
        cabecera.setSectionResizeMode(QHeaderView.ResizeToContents)
        cabecera.setSectionResizeMode(1, QHeaderView.Stretch)
        cabecera.setSectionResizeMode(3, QHeaderView.Fixed)
        self.tabla.setColumnWidth(3, 120)
        self.tabla.setMinimumHeight(160)
        self.btn_borrar_todo = QPushButton("Borrar todo el registro")
        self.btn_borrar_todo.clicked.connect(self._borrar_todo)
        app.registro_cambio.connect(self._refrescar_registro)

        principal = QVBoxLayout(self)
        principal.addStretch(1)
        principal.addWidget(self.panel)
        principal.addLayout(controles)
        principal.addLayout(minimo)
        principal.addWidget(self.estado)
        principal.addLayout(archivo)
        principal.addWidget(QLabel("<b>Bloques clasificados</b> (los NULO no se registran)"))
        principal.addWidget(self.contadores)
        principal.addWidget(self.tabla, 1)
        principal.addWidget(self.btn_borrar_todo)
        principal.addStretch(1)
        self._refrescar_registro()

        app.fase_cambio.connect(self._fase)
        app.ciclo_fin.connect(self._fin)
        self._color = ""

    def _cambiar_minimo(self, valor):
        self.app.cfg["min_ciclo_s"] = valor
        self.app.guardar()

    def _refrescar_registro(self):
        lista = self.app.lista_registro()
        cuenta = registro.contar(lista)
        self.contadores.setText("   ".join(f"{c}: {n}" for c, n in cuenta.items())
                                + f"   ·   Total: {len(lista)}")
        self.tabla.setRowCount(len(lista))
        for i, r in enumerate(lista):
            self.tabla.setItem(i, 0, self._item(str(i + 1)))
            self.tabla.setItem(i, 1, self._item(r["hora"]))
            self.tabla.setItem(i, 2, self._item(r["color"]))
            boton = QPushButton("✖ Borrar")
            boton.setStyleSheet("background:#dc2626; color:#ffffff; font-weight:700; padding:6px;")
            boton.clicked.connect(lambda _=False, f=i: self.app.borrar_bloque(f))
            self.tabla.setCellWidget(i, 3, boton)

    @staticmethod
    def _item(texto):
        it = QTableWidgetItem(texto)
        it.setFlags(Qt.ItemIsEnabled)
        return it

    def _borrar_todo(self):
        if not self.app.lista_registro():
            return
        if QMessageBox.question(self, "Borrar registro", "¿Borrar todos los bloques del registro?") \
                == QMessageBox.Yes:
            self.app.borrar_registro_completo()

    def _cambiar_pausa(self, valor):
        self.app.cfg["pausa_movimiento_s"] = valor
        self.app.guardar()

    def _fase(self, evento, color):
        if evento in ("paso",):
            return
        if evento in ("tomando", "leer"):
            self._color = ""
        elif color:
            self._color = color
        self.panel.mostrar(self._color, texto_fase(evento))

    def _fin(self, motivo, bloques):
        mensajes = {
            "parado": f"Automático detenido. Bloques clasificados: {bloques}.",
            "emergencia": "EMERGENCIA: revisa el brazo antes de volver a iniciar.",
            "perdida": "Se perdió la conexión. El automático se detuvo.",
            "fin": f"Bloques clasificados: {bloques}.",
        }
        self.estado.setText(mensajes.get(motivo, "Detenido."))
        self.panel.mostrar(self._color, texto_fase(motivo))

    def guardar_archivo(self):
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar configuración", "Configuracion Brazo Final.json",
                                              "Configuración (*.json)")
        if not ruta:
            return
        try:
            config.guardar(self.app.cfg, ruta)
            self.estado.setText("Configuración guardada en " + ruta)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Error", f"No se pudo guardar: {e}")

    def cargar_archivo(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Cargar configuración", "", "Configuración (*.json)")
        if not ruta:
            return
        try:
            nueva = config.leer_archivo(ruta)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Error", f"El archivo no es una configuración válida.\n{e}")
            return
        self.app.cfg.clear()
        self.app.cfg.update(nueva)   # mismo diccionario: las demás pestañas lo siguen usando
        self.app.guardar()
        self.minimo.setValue(int(self.app.cfg.get("min_ciclo_s", 30)))
        self.pausa.setValue(max(3, int(self.app.cfg.get("pausa_movimiento_s", 3))))
        self.estado.setText("Configuración cargada.")
        self.configuracion_cargada.emit()

    def refrescar_estado(self):
        libre = self.app.conectado and not self.app.corriendo
        self.btn_iniciar.setEnabled(libre)
        self.btn_cargar.setEnabled(not self.app.corriendo)
        self.btn_parar.setEnabled(self.app.corriendo)
        self.minimo.setEnabled(not self.app.corriendo)
        self.pausa.setEnabled(not self.app.corriendo)
