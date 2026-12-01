"""Pestaña 2: armar la secuencia de movimientos de cada color y mover el brazo a mano.

Cada color tiene su propia secuencia, independiente de las demás. La primera fila es el reposo
y después vienen los movimientos. «Leer color» es la pausa donde el sensor decide el color.
Cualquier fila se puede copiar (⧉ Clonar a…) a la secuencia de otro color.
"""
import copy

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QHeaderView, QInputDialog,
                               QLabel, QLineEdit, QMenu, QMessageBox, QPushButton, QSlider, QSpinBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..core.ciclo import lista_de_color, reposo_de
from ..core.color import COLORES
from ..core.config import fila_leer, fila_mover, secuencias_por_defecto
from ..core.protocolo import LIMITES

NOMBRES_SERVOS = ["Base (D3)", "Hombro (D5)", "Codo (D6)", "Garra (D9)"]
CLAVES = ("b", "h", "c", "g")
TIPO_TEXTO = {"mover": "Movimiento", "leer": "Leer color"}


def _boton(texto, fondo, texto_color, accion, activo=True, ancho=96):
    b = QPushButton(texto)
    b.setEnabled(activo)
    b.setMinimumSize(ancho, 38)
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet(
        f"QPushButton {{ background:{fondo}; color:{texto_color}; font-weight:700; font-size:13px;"
        "  border:none; border-radius:8px; padding:6px 12px; }"
        "QPushButton:disabled { background:#cbd5e1; color:#64748b; }"
        f"QPushButton:hover {{ border:2px solid #0f172a; }}")
    b.clicked.connect(accion)
    return b


class PestanaMovimientos(QWidget):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self._actualizando = False
        self._pendiente = False  # hay valores escritos que aún no se han aplicado

        # --- deslizadores para mover a mano ---
        self.sliders, self.spins = [], []
        grid = QGridLayout()
        for j in range(4):
            lo, hi = LIMITES[j]
            etiqueta = QLabel(NOMBRES_SERVOS[j])
            slider = QSlider(Qt.Horizontal)
            slider.setRange(lo, hi)
            spin = QSpinBox()
            spin.setRange(lo, hi)
            menos = QPushButton("−5")
            mas = QPushButton("+5")
            slider.valueChanged.connect(lambda v, k=j: self._slider_cambio(k, v))
            spin.valueChanged.connect(lambda v, k=j: self._slider_cambio(k, v, desde_spin=True))
            menos.clicked.connect(lambda _=False, k=j: self._paso(k, -5))
            mas.clicked.connect(lambda _=False, k=j: self._paso(k, 5))
            grid.addWidget(etiqueta, j, 0)
            grid.addWidget(slider, j, 1)
            grid.addWidget(spin, j, 2)
            grid.addWidget(menos, j, 3)
            grid.addWidget(mas, j, 4)
            self.sliders.append(slider)
            self.spins.append(spin)

        self.btn_aplicar = _boton("✔ Aplicar ángulos", "#22c55e", "#052e16", self._aplicar, ancho=170)
        self.btn_abrir = _boton("Abrir garra", "#f59e0b", "#1c1917", lambda: self._garra(20))
        self.btn_cerrar = _boton("Cerrar garra", "#f97316", "#1c1917", lambda: self._garra(60))
        self.btn_reposo = _boton("Ir a reposo", "#0ea5e9", "#ffffff", self._ir_reposo)
        self.btn_soltar = _boton("Soltar servos", "#64748b", "#ffffff", self.app.soltar_servos)

        garra = QHBoxLayout()
        for b in (self.btn_abrir, self.btn_cerrar, self.btn_reposo, self.btn_soltar):
            garra.addWidget(b)
        garra.addStretch(1)
        garra.addWidget(self.btn_aplicar)

        # --- secuencia del color ---
        self.combo = QComboBox()
        self.combo.setMinimumWidth(200)
        self.combo.addItems(COLORES)
        self.combo.currentIndexChanged.connect(lambda _=0: self.refrescar_tabla())
        self.btn_add_mov = _boton("＋ Movimiento", "#22c55e", "#052e16", lambda: self._agregar("mover"), ancho=160)
        self.btn_add_leer = _boton("＋ Leer color", "#facc15", "#1c1917", lambda: self._agregar("leer"), ancho=160)
        self.btn_add_vaso = _boton("＋ Posición de vaso", "#0ea5e9", "#ffffff", lambda: self._agregar("vaso"), ancho=200)
        self.btn_copiar = _boton("⧉ Copiar de otro color", "#8b5cf6", "#ffffff", self._copiar_secuencia, ancho=210)
        self.restaurar = _boton("↺ Restablecer ejemplo", "#64748b", "#ffffff", self._restablecer, ancho=200)

        barra = QHBoxLayout()
        barra.addWidget(QLabel("<b>Secuencia del color:</b>"))
        barra.addWidget(self.combo)
        barra.addWidget(self.btn_add_mov)
        barra.addWidget(self.btn_add_leer)
        barra.addWidget(self.btn_add_vaso)
        barra.addStretch(1)
        barra.addWidget(self.btn_copiar)
        barra.addWidget(self.restaurar)

        self.tabla = QTableWidget(0, 9)
        self.tabla.setHorizontalHeaderLabels(["#", "Tipo", "Nombre", "Base", "Hombro", "Codo", "Garra",
                                              "Espera", "Acciones"])
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.setSelectionMode(QTableWidget.NoSelection)
        cabecera = self.tabla.horizontalHeader()
        cabecera.setSectionResizeMode(QHeaderView.ResizeToContents)
        cabecera.setSectionResizeMode(1, QHeaderView.Stretch)
        cabecera.setSectionResizeMode(2, QHeaderView.Stretch)
        cabecera.setSectionResizeMode(8, QHeaderView.Fixed)
        self.tabla.setColumnWidth(8, 620)
        self.tabla.setColumnWidth(7, 120)
        self.celdas = {}   # (fila, clave) -> QSpinBox
        self.nombres = {}  # fila -> QLineEdit

        self.nota = QLabel(
            "Cada color tiene su propia secuencia. La primera fila es el reposo y siempre va primero. "
            "«Leer color» es la pausa donde el sensor decide el color; después de esa fila van los movimientos "
            "de ese color, y al final el brazo vuelve al reposo. Para usar un movimiento en otro color, "
            "pulsa «⧉ Clonar a…» en esa fila: se copia como nuevo movimiento al final de la secuencia de ese color.")
        self.nota.setWordWrap(True)
        self.estado = QLabel("")

        principal = QVBoxLayout(self)
        principal.addWidget(QLabel("<b>Mover el brazo a mano</b>"))
        principal.addLayout(grid)
        principal.addLayout(garra)
        principal.addWidget(QLabel("<b>Secuencia de movimientos por color</b>"))
        principal.addLayout(barra)
        principal.addWidget(self.tabla, 1)
        principal.addWidget(self.nota)
        principal.addWidget(self.estado)

        self.app.brazo.connect(self._al_mover_brazo)
        self.refrescar_tabla()
        self._sincronizar_sliders(self.app.posicion)

    def mostrar_estado(self, texto, error=False):
        self.estado.setStyleSheet("color:#b91c1c;" if error else "color:#166534;")
        self.estado.setText(texto)

    # ----- datos -----
    def _color(self):
        return self.combo.currentText()

    @property
    def _seq(self):
        return self.app.cfg["secuencias"][self._color()]

    def _guardar(self):
        self.app.guardar()
        self.refrescar_tabla()

    # ----- deslizadores -----
    def _sincronizar_sliders(self, valores):
        self._actualizando = True
        for j, v in enumerate(valores):
            self.sliders[j].setValue(int(v))
            self.spins[j].setValue(int(v))
        self._actualizando = False

    def _slider_cambio(self, j, valor, desde_spin=False):
        if self._actualizando:
            return
        self._actualizando = True
        if desde_spin:
            self.sliders[j].setValue(valor)
        else:
            self.spins[j].setValue(valor)
        self._actualizando = False
        self._pendiente = True

    def _aplicar(self):
        if not self.app.conectado:
            self.mostrar_estado("Conecta el brazo primero (botón Conectar en el encabezado).", error=True)
            return
        pose = {k: self.spins[j].value() for j, k in enumerate(CLAVES)}
        if self.app.mover_manual(pose):
            self._pendiente = False
            self.mostrar_estado("Ángulos aplicados.")
        else:
            self.mostrar_estado("No se aplicó: hay un ciclo en marcha. Usa EMERGENCIA si necesitas parar.", error=True)

    def _garra(self, valor):
        if not self.app.conectado:
            self.mostrar_estado("Conecta el brazo primero (botón Conectar en el encabezado).", error=True)
            return
        base = self.app.posicion  # base, hombro y codo se quedan en su posición real
        pose = {"b": base[0], "h": base[1], "c": base[2], "g": valor}
        if self.app.mover_manual(pose):
            self._actualizando = True
            self.sliders[3].setValue(valor)
            self.spins[3].setValue(valor)
            self._actualizando = False
            self.mostrar_estado("Garra abierta." if valor == 20 else "Garra cerrada.")
        else:
            self.mostrar_estado("No se movió la garra: hay un ciclo en marcha.", error=True)

    def _paso(self, j, delta):
        self.spins[j].setValue(max(LIMITES[j][0], min(LIMITES[j][1], self.spins[j].value() + delta)))

    def _al_mover_brazo(self, valores):
        if not self._pendiente:
            self._sincronizar_sliders(valores)

    def _ir_reposo(self):
        reposo = reposo_de(self.app.cfg)
        self._pendiente = False
        if self.app.mover_manual({k: reposo[k] for k in CLAVES}):
            self.mostrar_estado("Brazo en reposo.")

    # ----- filas -----
    def _pose_actual(self):
        if self.app.conectado:
            return dict(zip(CLAVES, self.app.posicion))
        seq = self._seq
        return dict(seq[-1]["pose"]) if seq else reposo_de(self.app.cfg)

    def _agregar(self, tipo):
        seq = self._seq
        n = len(seq) + 1
        conectado = self.app.conectado
        pose = self._pose_actual()
        if tipo == "leer":
            if any(f["tipo"] == "leer" for f in seq):
                self.mostrar_estado("Esta secuencia ya tiene su «Leer color».", error=True)
                return
            fila = fila_leer("Leer color", pose)
        elif tipo == "vaso":
            fila = fila_mover(f"Posición de vaso {n}", pose)
        else:
            fila = fila_mover(f"Movimiento {n}", pose)
        seq.append(fila)
        self._guardar()
        if conectado:
            self.mostrar_estado(f"Agregada la fila {n} con la posición actual del brazo.")
        else:
            self.mostrar_estado(f"Agregada la fila {n}, pero sin conexión: copié la última posición. "
                                "Conecta el brazo y usa «Tomar actual» en esa fila.", error=True)

    def _tomar(self, i):
        if not self.app.conectado:
            self.mostrar_estado("Conecta el brazo para tomar su posición actual.", error=True)
            return
        self._seq[i]["pose"] = dict(zip(CLAVES, self.app.posicion))
        self._guardar()
        self.mostrar_estado(f"Posición guardada en la fila {i + 1}.")

    def _probar(self, i):
        if self.app.mover_manual(dict(self._seq[i]["pose"])):
            self.mostrar_estado(f"Probando la fila {i + 1}.")
            self._pendiente = False

    def _mover_fila(self, i, destino):
        seq = self._seq
        if not (0 <= i < len(seq) and 1 <= destino < len(seq)):
            return
        seq[i], seq[destino] = seq[destino], seq[i]
        self._guardar()

    def _quitar(self, i):
        if i == 0:
            return
        nombre = self._seq[i]["nombre"] or f"fila {i + 1}"
        if QMessageBox.question(self, "Quitar fila", f"¿Quitar «{nombre}» de la secuencia de {self._color()}?") \
                != QMessageBox.Yes:
            return
        del self._seq[i]
        self._guardar()

    def _clonar(self, i, destino):
        """Copia UNA fila a la secuencia de otro color, como fila nueva al final. La copia es independiente."""
        fila = copy.deepcopy(self._seq[i])
        self.app.cfg["secuencias"][destino].append(fila)
        self.app.guardar()
        self.refrescar_tabla()
        self.mostrar_estado(f"«{fila['nombre'] or 'Fila'}» copiada a la secuencia de {destino} (al final).")

    def _menu_clonar(self, i, boton):
        menu = QMenu(boton)
        for c in COLORES:
            if c != self._color():
                menu.addAction(f"Copiar a {c}", lambda c=c: self._clonar(i, c))
        menu.exec(boton.mapToGlobal(QPoint(0, boton.height())))

    # ----- secuencias completas -----
    def _copiar_secuencia(self):
        destino = self._color()
        opciones = [c for c in COLORES if c != destino]
        origen, ok = QInputDialog.getItem(self, "Copiar secuencia",
                                          f"Copiar TODA la secuencia de… (a {destino}):", opciones, 0, False)
        if not ok:
            return
        if self._seq and QMessageBox.question(
                self, "Reemplazar", f"La secuencia de {destino} tiene {len(self._seq)} filas. "
                                    f"¿Reemplazarla por una copia de {origen}?") != QMessageBox.Yes:
            return
        self.app.cfg["secuencias"][destino] = copy.deepcopy(self.app.cfg["secuencias"][origen])
        self._guardar()
        self.mostrar_estado(f"Secuencia de {origen} copiada a {destino}.")

    def _restablecer(self):
        if QMessageBox.question(self, "Restablecer", "¿Volver a las secuencias de ejemplo de todos los colores? "
                                "Se perderán tus cambios.") != QMessageBox.Yes:
            return
        self.app.cfg["secuencias"] = secuencias_por_defecto()
        self._guardar()

    # ----- tabla -----
    def _celda_cambio(self, fila, clave, valor):
        if self._actualizando:
            return
        self._seq[fila]["pose"][clave] = int(valor)
        self.app.guardar()

    def _espera_cambio(self, fila, valor):
        if self._actualizando:
            return
        self._seq[fila]["espera_s"] = round(float(valor), 1)
        self.app.guardar()
        self.mostrar_estado(f"Fila {fila + 1}: espera de {valor:.1f} s. Se aplica en el siguiente ciclo.")

    def _nombre_cambio(self, fila):
        caja = self.nombres.get(fila)
        if caja is None or fila >= len(self._seq):
            return
        self._seq[fila]["nombre"] = caja.text()[:60]
        self.app.guardar()

    def refrescar_tabla(self):
        self._actualizando = True
        seq = self._seq
        n = len(seq)
        self.tabla.setRowCount(n)
        self.celdas = {}
        self.nombres = {}
        for i, fila in enumerate(seq):
            self.tabla.setItem(i, 0, self._item(str(i + 1)))
            tipo = "Reposo" if i == 0 else TIPO_TEXTO[fila["tipo"]]
            self.tabla.setItem(i, 1, self._item(tipo))
            nombre = QLineEdit(fila["nombre"])
            nombre.setMinimumHeight(30)
            nombre.editingFinished.connect(lambda f=i: self._nombre_cambio(f))
            self.nombres[i] = nombre
            self.tabla.setCellWidget(i, 2, nombre)
            for col, clave in enumerate(CLAVES, start=3):
                spin = QSpinBox()
                spin.setMinimumHeight(30)
                lo, hi = LIMITES[col - 3]
                spin.setRange(lo, hi)
                spin.setValue(int(fila["pose"][clave]))
                spin.valueChanged.connect(lambda v, f=i, k=clave: self._celda_cambio(f, k, v))
                self.tabla.setCellWidget(i, col, spin)
                self.celdas[(i, clave)] = spin
            espera = QDoubleSpinBox()
            espera.setMinimumHeight(30)
            espera.setRange(0.0, 60.0)
            espera.setDecimals(1)
            espera.setSingleStep(0.5)
            espera.setSuffix(" s")
            espera.setValue(float(fila.get("espera_s", self.app.cfg.get("pausa_movimiento_s", 3))))
            espera.valueChanged.connect(lambda v, f=i: self._espera_cambio(f, v))
            self.tabla.setCellWidget(i, 7, espera)
            caja = QWidget()
            fila_botones = QHBoxLayout(caja)
            fila_botones.setContentsMargins(4, 4, 4, 4)
            fila_botones.setSpacing(6)
            fila_botones.addWidget(_boton("▶ Probar", "#0ea5e9", "#ffffff", lambda _=False, f=i: self._probar(f), ancho=96))
            fila_botones.addWidget(_boton("✋ Tomar", "#22c55e", "#052e16", lambda _=False, f=i: self._tomar(f), ancho=96))
            fila_botones.addWidget(_boton("▲", "#e2e8f0", "#1e293b", lambda _=False, f=i: self._mover_fila(f, f - 1),
                                          activo=i >= 2, ancho=44))
            fila_botones.addWidget(_boton("▼", "#e2e8f0", "#1e293b", lambda _=False, f=i: self._mover_fila(f, f + 1),
                                          activo=0 < i < n - 1, ancho=44))
            clonar = _boton("⧉ Clonar a…", "#8b5cf6", "#ffffff", lambda: None, ancho=120)
            clonar.clicked.disconnect()
            clonar.clicked.connect(lambda _=False, f=i, b=clonar: self._menu_clonar(f, b))
            fila_botones.addWidget(clonar)
            fila_botones.addWidget(_boton("✖ Quitar", "#dc2626", "#ffffff", lambda _=False, f=i: self._quitar(f),
                                          activo=i > 0, ancho=96))
            self.tabla.setCellWidget(i, 8, caja)
            self.tabla.setRowHeight(i, 56)
        self._actualizando = False

    @staticmethod
    def _item(texto):
        it = QTableWidgetItem(texto)
        it.setFlags(Qt.ItemIsEnabled)
        return it
