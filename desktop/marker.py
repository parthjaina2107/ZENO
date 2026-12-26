"""A non-activating, click-through outline in Qt logical display coordinates."""
import ctypes
import json
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QRegion
from PySide6.QtWidgets import QWidget

from .guidance import foreground, logical_rect


class Marker(QWidget):
    def __init__(self):
        flags = Qt.WindowType
        super().__init__(None, flags.Tool | flags.FramelessWindowHint | flags.WindowStaysOnTopHint
                         | flags.WindowDoesNotAcceptFocus | flags.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.guard)
        self.frame = None

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter, QColor
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#101821"))
        painter.fillRect(self.rect().adjusted(1, 1, -1, -1), QColor("#4dffda"))
        painter.end()

    def clear(self):
        self.timer.stop()
        self.frame = None
        self.hide()

    def guard(self):
        if (not self.frame or time.monotonic()-self.frame[2] > .45 or foreground() != self.frame[0]
                or ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000):
            self.clear()
            return False
        return True

    def present(self, value):
        if not value:
            self.clear()
            return
        try:
            import win32api
            import win32gui
            window, bounds, stamp = json.loads(value)
            self.frame = tuple(window), bounds, stamp
            if not self.guard():
                return
            left, top, right, bottom = bounds
            center = ((left+right)//2, (top+bottom)//2)
            hit = win32gui.WindowFromPoint(center)
            if hit != window[0] and not win32gui.IsChild(window[0], hit):
                return self.clear()
            monitor = win32api.GetMonitorInfo(win32api.MonitorFromPoint(center, 0))
            device = monitor["Device"].split("\\")[-1].casefold()
            screen, = [s for s in QGuiApplication.screens() if s.name().split("\\")[-1].casefold() == device]
            geo = screen.geometry()
            x, y, width, height = logical_rect(bounds, monitor["Monitor"], (geo.x(), geo.y()),
                                               screen.devicePixelRatio())
            self.setScreen(screen)
            self.setGeometry(x-5, y-5, width+10, height+10)
            self.setMask(QRegion(self.rect()).subtracted(QRegion(self.rect().adjusted(5, 5, -5, -5))))
            if not self.isVisible():
                self.show()
            self.timer.start(50)
        except Exception:
            self.clear()
