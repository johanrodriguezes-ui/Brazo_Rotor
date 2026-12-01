"""Pestaña 3: el sensor dice el color y el brazo ejecuta la secuencia de ese color (un ciclo)."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..core.ciclo import secuencia_mostrada
from .widgets import PanelFase, texto_fase


class PestanaClasificar(QWidget):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.color = "NULO"
        self.paso = -1

        self.panel = PanelFase()
        self.btn_ciclo = QPushButton("▶ Ejecutar un ciclo")
        self.btn_ciclo.setStyleSheet("background:#22c55e; color:#052e16; font-weight:700; padding:10px;")
        self.btn_ciclo.clicked.connect(lambda: self.app.ejecutar(False))
        self.estado = QLabel("Pon un bloque en la torre y pulsa el botón.")
        self.estado.setWordWrap(True)

        self.tabla = QTableWidget(0, 6)
        self.tabla.setHorizontalHeaderLabels(["#", "Movimiento", "Base", "Hombro", "Codo", "Garra"])
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.setSelectionMode(QTableWidget.NoSelection)
        self._dibujar_secuencia()

        arriba = QHBoxLayout()
        arriba.addWidget(self.btn_ciclo, 1)

        principal = QVBoxLayout(self)
        principal.addWidget(QLabel("<b>Detectar el color y ejecutar su secuencia</b>"))
        principal.addWidget(self.panel)
        principal.addLayout(arriba)
        principal.addWidget(self.estado)
        principal.addWidget(QLabel("<b>Secuencia para el color detectado</b>"))
        principal.addWidget(self.tabla, 1)

        app.fase_cambio.connect(self._fase)
        app.ciclo_fin.connect(self._fin)

    @staticmethod
    def _item(texto):
        it = QTableWidgetItem(texto)
        it.setFlags(Qt.ItemIsEnabled)
        return it

    def _dibujar_secuencia(self):
        seq = secuencia_mostrada(self.app.cfg, self.color)
        self.tabla.setRowCount(len(seq))
        for i, fila in enumerate(seq):
            self.tabla.setItem(i, 0, self._item(str(i + 1)))
            nombre = fila["nombre"] or ("Leer color" if fila["tipo"] == "leer" else "Movimiento")
            self.tabla.setItem(i, 1, self._item(nombre))
            pose = fila["pose"]
            for col, clave in enumerate(("b", "h", "c", "g"), start=2):
                it = QTableWidgetItem(str(int(pose[clave])))
                it.setTextAlignment(Qt.AlignCenter)
                it.setFlags(Qt.ItemIsEnabled)
                self.tabla.setItem(i, col, it)
            marcada = i == self.paso
            for col in range(6):
                celda = self.tabla.item(i, col)
                if celda is not None:
                    celda.setBackground(_violeta() if marcada else _blanco())

    def _fase(self, evento, color):
        if evento == "paso":
            self.paso = int(color)
            self._dibujar_secuencia()
            return
        if evento == "tomando":
            self.panel.mostrar("", texto_fase(evento))
        elif evento == "leer":
            self.panel.mostrar("", texto_fase(evento))
        elif color:
            self.color = color
            self.panel.mostrar(color, texto_fase(evento))
            self._dibujar_secuencia()
        else:
            self.panel.mostrar(self.color, texto_fase(evento))

    def _fin(self, motivo, bloques):
        self.paso = -1
        self._dibujar_secuencia()
        mensajes = {
            "fin": "Ciclo terminado. El brazo volvió al reposo.",
            "emergencia": "Ciclo cancelado por EMERGENCIA. Revisa el brazo antes de seguir.",
            "perdida": "Se perdió la conexión durante el ciclo. Revisa el cable y el Arduino.",
        }
        self.estado.setText(mensajes.get(motivo, "Ciclo detenido."))
        self.panel.mostrar(self.color, texto_fase("fin" if motivo == "fin" else motivo))

    def refrescar_estado(self):
        libre = self.app.conectado and not self.app.corriendo
        self.btn_ciclo.setEnabled(libre)


def _violeta():
    from PySide6.QtGui import QBrush, QColor
    return QBrush(QColor("#ede9fe"))


def _blanco():
    from PySide6.QtGui import QBrush, QColor
    return QBrush(QColor("#ffffff"))
