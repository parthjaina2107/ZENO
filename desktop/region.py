"""One visible, cancellable rectangle on the dashboard monitor."""
from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget


class RegionPicker(QWidget):
    picked = Signal(QRect)

    def __init__(self, screen):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.origin = None
        self.area = QRect()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(14, 11, 35, 95))
        painter.setPen(Qt.GlobalColor.white)
        painter.drawText(24, 38, "ZENO   ·   Drag over text to capture   ·   Esc to cancel")
        if self.area.isValid():
            painter.fillRect(self.area, QColor(180, 155, 255, 80))
            painter.drawRect(self.area)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.origin = event.position().toPoint()

    def mouseMoveEvent(self, event):
        if self.origin is not None:
            self.area = QRect(self.origin, event.position().toPoint()).normalized().intersected(self.rect())
            self.update()

    def mouseReleaseEvent(self, event):
        self.mouseMoveEvent(event)
        self.picked.emit(self.area if event.button() == Qt.MouseButton.LeftButton else QRect())

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.picked.emit(QRect())

    def closeEvent(self, event):
        self.picked.emit(QRect())
        event.accept()
