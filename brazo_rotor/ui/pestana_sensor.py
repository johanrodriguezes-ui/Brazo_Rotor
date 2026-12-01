"""Pestaña 1: configurar el sensor y guardar los colores de referencia."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
                               QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from ..core import csv_colores
from ..core.color import COLORES, clasificar
from .widgets import TarjetaColor


class PestanaSensor(QWidget):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self._ultima = None

        self.tarjeta = TarjetaColor()
        self.combo = QComboBox()
        self.combo.addItems(COLORES)
        self.btn_guardar = QPushButton("Guardar lectura con este color")
        self.btn_guardar.setStyleSheet("background:#22c55e; color:#052e16; font-weight:700; padding:8px;")
        self.btn_guardar.clicked.connect(self.guardar_lectura)

        self.btn_exportar = QPushButton("Exportar CSV")
        self.btn_importar = QPushButton("Importar CSV")
        self.btn_borrar = QPushButton("Borrar todos")
        self.btn_borrar.setStyleSheet("background:#dc2626; color:white; padding:6px;")
        self.btn_exportar.clicked.connect(self.exportar)
        self.btn_importar.clicked.connect(self.importar)
        self.btn_borrar.clicked.connect(self.borrar_todos)

        self.nota = QLabel(
            "1. Pon un bloque blanco frente al sensor y espera a que la tarjeta lo muestre.\n"
            "2. Elige el color y pulsa «Guardar lectura». Repite con rojo, azul y verde.\n"
            "3. Para NULO deja el sensor sin bloque, elige NULO y guarda.")
        self.nota.setWordWrap(True)
        self.estado = QLabel("")
        self.estado.setWordWrap(True)

        self.tabla = QTableWidget(0, 6)
        self.tabla.setHorizontalHeaderLabels(["Color", "Rojo", "Verde", "Azul", "Luz", ""])
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)

        izquierda = QVBoxLayout()
        izquierda.addWidget(QLabel("<b>Lectura en vivo</b>"))
        izquierda.addWidget(self.tarjeta)
        fila = QHBoxLayout()
        fila.addWidget(QLabel("Color:"))
        fila.addWidget(self.combo)
        fila.addWidget(self.btn_guardar)
        izquierda.addLayout(fila)
        izquierda.addWidget(self.nota)
        izquierda.addWidget(self.estado)
        izquierda.addStretch(1)

        derecha = QVBoxLayout()
        derecha.addWidget(QLabel("<b>Colores guardados</b>"))
        derecha.addWidget(self.tabla)
        botones = QHBoxLayout()
        for b in (self.btn_exportar, self.btn_importar, self.btn_borrar):
            botones.addWidget(b)
        derecha.addLayout(botones)

        principal = QHBoxLayout(self)
        principal.addLayout(izquierda, 1)
        principal.addLayout(derecha, 1)

        self.app.lectura.connect(self._al_leer)
        self.refrescar_tabla()

    # ----- sensor en vivo -----
    def _al_leer(self, lectura):
        self._ultima = lectura
        detalle = f"R {lectura.r}   G {lectura.g}   B {lectura.b}   Luz {lectura.c}"
        if not self.app.cfg["colores"]:
            self.tarjeta.mostrar("SIN COLORES", "Guarda los colores abajo para que el sensor los reconozca.\n" + detalle)
            return
        color = clasificar(lectura.r, lectura.g, lectura.b, lectura.c, self.app.cfg["colores"])
        self.tarjeta.mostrar(color, detalle)

    # ----- guardar -----
    def guardar_lectura(self):
        if self._ultima is None:
            self.mostrar_estado("Todavía no llega ninguna lectura del sensor. Revisa la conexión.", error=True)
            return
        l = self._ultima
        self.app.cfg["colores"].append({"c": self.combo.currentText(), "r": l.r, "g": l.g, "b": l.b, "l": l.c})
        self.app.guardar()
        self.refrescar_tabla()
        self.mostrar_estado(f"Guardado: {self.combo.currentText()}.")

    def borrar_fila(self, indice):
        del self.app.cfg["colores"][indice]
        self.app.guardar()
        self.refrescar_tabla()

    def borrar_todos(self):
        if not self.app.cfg["colores"]:
            return
        if QMessageBox.question(self, "Borrar", "¿Borrar todos los colores guardados?") == QMessageBox.Yes:
            self.app.cfg["colores"] = []
            self.app.guardar()
            self.refrescar_tabla()

    def refrescar_tabla(self):
        refs = self.app.cfg["colores"]
        self.tabla.setRowCount(len(refs))
        for fila, r in enumerate(refs):
            valores = [r["c"], str(r["r"]), str(r["g"]), str(r["b"]), str(r["l"])]
            for col, texto in enumerate(valores):
                item = QTableWidgetItem(texto)
                item.setTextAlignment(Qt.AlignCenter)
                self.tabla.setItem(fila, col, item)
            boton = QPushButton("Quitar")
            boton.clicked.connect(lambda _=False, i=fila: self.borrar_fila(i))
            self.tabla.setCellWidget(fila, 5, boton)

    # ----- CSV -----
    def exportar(self):
        if not self.app.cfg["colores"]:
            self.mostrar_estado("No hay colores para exportar.", error=True)
            return
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar colores", "Valores de color.csv", "CSV (*.csv)")
        if not ruta:
            return
        with open(ruta, "w", encoding="utf-8", newline="") as f:
            f.write(csv_colores.exportar(self.app.cfg["colores"]))
        self.mostrar_estado(f"Exportado a {ruta}")

    def importar(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Importar colores", "", "CSV (*.csv)")
        if not ruta:
            return
        with open(ruta, encoding="utf-8-sig") as f:
            validas, ignoradas = csv_colores.importar(f.read())
        if not validas:
            self.mostrar_estado("El archivo no tiene colores válidos.", error=True)
            return
        if self.app.cfg["colores"] and QMessageBox.question(
                self, "Importar", f"¿Reemplazar los {len(self.app.cfg['colores'])} colores actuales "
                                  f"por los {len(validas)} del archivo?") != QMessageBox.Yes:
            return
        self.app.cfg["colores"] = validas
        self.app.guardar()
        self.refrescar_tabla()
        texto = f"Importados {len(validas)} colores."
        if ignoradas:
            texto += " Líneas ignoradas: " + ", ".join(str(n) for n in ignoradas)
        self.mostrar_estado(texto)

    def mostrar_estado(self, texto, error=False):
        self.estado.setStyleSheet("color:#b91c1c;" if error else "color:#166534;")
        self.estado.setText(texto)

    def actualizar_botones(self):
        pass
