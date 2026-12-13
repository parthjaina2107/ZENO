"""Windows shortcut standby. No speech, agent or account services run here."""
from pathlib import Path
import subprocess
import sys

import psutil
from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

from config import config
from .hotkey import GlobalHotkey
from .settings import DesktopSettings

ROOT = Path(__file__).resolve().parents[1]


class Standby:
    def __init__(self, app):
        self.hotkey = GlobalHotkey(app, self.launch)
        self.child = None
        self.failed = ''
        self.desktop = QLockFile(str(config.DATA_DIR / 'desktop.lock'))
        self.tray = QSystemTrayIcon(app.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
        self.menu = QMenu()
        self.menu.addAction('Open ZENO without listening', lambda: self.launch(False))
        self.menu.addAction('Exit shortcut helper', app.quit)
        self.tray.setContextMenu(self.menu)
        self.timer = QTimer()
        self.timer.timeout.connect(self.sync)
        self.timer.start(450)
        self.sync()

    def sync(self):
        # On manual starts, yield the binding to the desktop. Reclaim it after
        # Quit, including when the user chose a different key in Preferences.
        pid, _, _ = self.desktop.getLockInfo()
        if pid > 0 and psutil.pid_exists(pid):
            self.hotkey.unregister()
            self.tray.hide()
            self.child = None
            self.failed = ''
            return
        if self.child is not None:
            if self.child.poll() is None:
                return
            self.child = None
            self.tray.showMessage('ZENO', 'Launch failed. Check the desktop setup.')
        shortcut = DesktopSettings.load(config.DATA_DIR / 'desktop.json').shortcut
        if shortcut == self.hotkey.binding and self.tray.isVisible():
            return
        self.hotkey.unregister()
        self.tray.show()
        self.tray.setToolTip('ZENO shortcut disabled')
        if shortcut:
            try:
                self.hotkey.register(shortcut)
            except ValueError as exc:
                if self.failed != shortcut:
                    self.tray.showMessage('ZENO shortcut', str(exc))
                self.failed = shortcut
            else:
                self.failed = ''
                self.tray.setToolTip(f'ZENO — {shortcut} to talk')

    def launch(self, listen=True):
        if self.child is not None or (listen and not self.hotkey.binding):
            return
        self.hotkey.unregister()
        args = [sys.executable, str(ROOT / 'main.py'), '--desktop']
        if listen:
            args.append('--listen')
        self.tray.setToolTip('ZENO is starting…')
        try:
            self.child = subprocess.Popen(args, cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            self.tray.showMessage('ZENO', 'Could not start ZENO. Check the desktop setup.')


def main():
    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(config.DATA_DIR / 'shortcut.lock'))
    if not lock.tryLock(0):
        return 0
    helper = Standby(app)
    try:
        return app.exec()
    finally:
        helper.hotkey.close()
        helper.tray.hide()
        lock.unlock()


if __name__ == '__main__':
    sys.exit(main())
