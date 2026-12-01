"""Componentes visuales reutilizables: tarjeta de color y panel de fase."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

FONDOS = {
    "BLANCO": ("#f8fafc", "#0f172a"),
    "ROJO": ("#dc2626", "#ffffff"),
    "AZUL": ("#2563eb", "#ffffff"),
    "VERDE": ("#16a34a", "#ffffff"),
    "NULO": ("#334155", "#cbd5e1"),
}
FONDO_NEUTRO = ("#e2e8f0", "#0f172a")

TEXTO_FASE = {
    "tomando": "TOMANDO EL BLOQUE",
    "leer": "DETECTANDO COLOR",
    "color": "COLOR DETECTADO",
    "proceso": "EN PROCESO",
    "clasificado": "CLASIFICADO",
    "regresa": "REGRESANDO AL PUNTO ORIGINAL",
    "parado": "DETENIDO",
    "fin": "CICLO TERMINADO",
    "perdida": "SE PERDIÓ LA CONEXIÓN",
    "emergencia": "EMERGENCIA",
}


class TarjetaColor(QFrame):
    """Muestra un color en grande y un texto de detalle debajo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("tarjeta")
        self._titulo = QLabel("---")
        self._titulo.setAlignment(Qt.AlignCenter)
        self._detalle = QLabel("Sin lectura del sensor")
        self._detalle.setAlignment(Qt.AlignCenter)
        capa = QVBoxLayout(self)
        capa.addWidget(self._titulo)
        capa.addWidget(self._detalle)
        self.setMinimumHeight(150)
        self.mostrar("---", "Sin lectura del sensor")

    def mostrar(self, color, detalle=""):
        fondo, texto = FONDOS.get(color, FONDO_NEUTRO)
        self.setStyleSheet(
            f"#tarjeta {{ background: {fondo}; border: 3px solid #cbd5e1; border-radius: 14px; }}"
            f"QLabel {{ color: {texto}; background: transparent; }}")
        self._titulo.setStyleSheet("font-size: 44px; font-weight: 800; letter-spacing: 2px;")
        self._detalle.setStyleSheet("font-size: 13px;")
        self._titulo.setText(color)
        self._detalle.setText(detalle)


class PanelFase(QFrame):
    """Panel grande: color arriba y la fase del proceso abajo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("panel")
        self._color = QLabel("---")
        self._color.setAlignment(Qt.AlignCenter)
        self._fase = QLabel("En espera")
        self._fase.setAlignment(Qt.AlignCenter)
        self._fase.setWordWrap(True)
        capa = QVBoxLayout(self)
        capa.addStretch(1)
        capa.addWidget(self._color)
        capa.addWidget(self._fase)
        capa.addStretch(1)
        self.setMinimumHeight(190)
        self.mostrar("", "En espera")

    def mostrar(self, color, fase):
        fondo, texto = FONDOS.get(color, ("#0f172a", "#e2e8f0"))
        self.setStyleSheet(
            f"#panel {{ background: {fondo}; border-radius: 16px; }}"
            f"QLabel {{ background: transparent; color: {texto}; }}")
        self._color.setStyleSheet("font-size: 60px; font-weight: 800; letter-spacing: 3px;")
        self._fase.setStyleSheet("font-size: 26px; font-weight: 700;")
        self._color.setText(color or "---")
        self._fase.setText(fase)


def texto_fase(evento):
    return TEXTO_FASE.get(evento, "")
