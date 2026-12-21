"""Desktop coordinator: one black dashboard and one compact island."""
import sys
import logging
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Qt, QLockFile, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from config import config
from . import DASHBOARD_TITLE
from .controller import DesktopController
from .hotkey import GlobalHotkey
from .settings import DesktopSettings
from .overlay import ActivityOverlay


def show_native_dashboard(hwnd):
    """Recover a Windows window that Qt considers shown after a hidden launch."""
    import win32con
    import win32gui

    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
    elif not win32gui.IsWindowVisible(hwnd):
        win32gui.ShowWindow(hwnd, win32con.SW_SHOW)


def restore_running_dashboard(pid):
    import pywintypes
    import win32gui
    import win32process

    windows = []

    def find_dashboard(hwnd, _):
        if (win32process.GetWindowThreadProcessId(hwnd)[1] == pid
                and win32gui.GetWindowText(hwnd) == DASHBOARD_TITLE):
            windows.append(hwnd)
        return True

    try:
        win32gui.EnumWindows(find_dashboard, None)
        if not windows:
            return False
        hwnd = windows[0]
        show_native_dashboard(hwnd)
        visible = bool(win32gui.IsWindowVisible(hwnd))
    except pywintypes.error:
        return False  # The other process may have exited during discovery.
    if visible:
        try:
            win32gui.SetForegroundWindow(hwnd)
        except pywintypes.error:
            pass  # Windows may restrict focus changes from a second process.
    return visible


def app_icon():
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor('#202020'))
    painter.drawRoundedRect(2, 2, 60, 60, 18, 18)
    painter.setPen(QColor('white'))
    font = painter.font()
    font.setPixelSize(34)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, 'Z')
    painter.end()
    return QIcon(pixmap)

if TYPE_CHECKING:
    from awareness.service import AwarenessService


class DesktopApplication(QObject):
    def __init__(self, application, settings, settings_path, controller=None):
        super().__init__()
        self.proactive: "AwarenessService | None" = None
        self.application, self.settings, self.settings_path = application, settings, settings_path
        self.controller = controller or DesktopController(settings)
        self.overlay = ActivityOverlay()
        from .marker import Marker
        self.marker = Marker()
        self.dashboard = None
        self.closing = False
        self.capturing_shortcut = False
        self.approval_id = ''
        self.hotkey = GlobalHotkey(application, self.toggle)
        self.overlay.dashboard_requested.connect(self.open_dashboard)
        self.overlay.activity_requested.connect(self.open_activity)
        self.overlay.today_requested.connect(self.open_today)
        self.reminder_timer = QTimer(self)
        self.reminder_timer.setInterval(1000)
        self.reminder_refresh_at = 0.0
        from .today import TodayWorker
        self.today_worker = TodayWorker(self)
        self.today_worker.finished.connect(self.apply_snapshot)
        self.refresh_pending = False
        self.reminder_timer.timeout.connect(self.refresh_reminder)
        self.reminder_timer.start()
        self.overlay.quit_requested.connect(self.request_quit)
        self.overlay.settings_requested.connect(self.reveal)
        self.overlay.start_requested.connect(self.toggle)
        self.overlay.stop_requested.connect(self.controller.stop)
        self.overlay.text_requested.connect(self.send_island_text)
        self.overlay.approval_decided.connect(self.decide_island)
        self.overlay.persistent_access.connect(lambda key: self.decide_island(key, "always"))
        self.reminder_timer.timeout.connect(self.check_session)
        self.controller.notification.connect(self.on_event)
        self.controller.approval.connect(self.on_approval)
        self.controller.idle.connect(self.on_idle)
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip('ZENO - microphone off')
        menu = QMenu()
        menu.setStyleSheet("""
            QMenu { color: #f0f1f7; font: 12px 'Segoe UI'; padding: 7px;
                    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #30323e,stop:0.5 #171820,stop:1 #252733);
                    border: 1px solid #626675; border-radius: 12px; }
            QMenu::item { padding: 9px 24px 9px 14px; border-radius: 7px; border: 1px solid transparent; }
            QMenu::item:selected { background: #ffffff18; border-color: #8b94ad; }
            QMenu::item:disabled { color: #757985; }
            QMenu::separator { height: 1px; background: #ffffff24; margin: 5px 10px; }
        """)
        menu.addAction('Open dashboard', self.open_dashboard)
        menu.addAction('Preferences', self.reveal)
        menu.addAction('Show island', self.overlay.show)
        menu.addAction('Start / stop', self.toggle)
        menu.addSeparator()
        menu.addAction('Quit ZENO', self.request_quit)
        self.tray_menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.open_dashboard() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.settings_message = ''
        if settings.shortcut:
            self.register_shortcut()

    def register_shortcut(self, retry=True):
        if self.closing or self.hotkey.binding or not self.settings.shortcut:
            return
        try:
            self.hotkey.register(self.settings.shortcut)
        except ValueError as exc:
            # On a manual launch the sign-in helper may still be releasing the key.
            if retry and (self.settings_path.parent / 'shortcut.lock').exists():
                QTimer.singleShot(1200, lambda: self.register_shortcut(False))
                return
            self.settings_message = str(exc)
            if self.tray.isVisible():
                self.tray.showMessage('ZENO shortcut', self.settings_message)

    def check_session(self):
        from server.remote_access import desktop_unlocked
        engine = self.controller.engine
        dialogue = getattr(engine, "dialogue", None)
        assist = self.dashboard.bridge.assist if self.dashboard else None
        if sys.platform == "win32" and (dialogue or self.controller.busy or assist) and not desktop_unlocked():
            if assist and (assist.busy or assist.pending or assist.source or assist.preview or assist.image):
                assist.request({"op": "clear"})
            if dialogue:
                dialogue.clear()
            mailbox = getattr(getattr(engine, "brain", None), "gmail_mailbox", None)
            if mailbox:
                mailbox.reply_hint = None
                mailbox.pending = None
            if self.controller.busy and self.controller.control and not self.controller.control.cancelled.is_set():
                self.controller.stop()

    def toggle(self):
        if not self.closing and not (self.capturing_shortcut and not self.controller.busy):
            if not self.controller.busy:
                from .guidance import foreground
                self.controller.screen_window = foreground()
            self.controller.activate()

    def send_island_text(self, text):
        if text.strip() and not self.controller.busy and not self.closing:
            self.controller.screen_window = getattr(self.overlay, "original_window", None)
            self.overlay.original_window = None
            self.controller.activate(text)

    def listen_conversation(self):
        if not self.closing and not self.controller.busy:
            self.controller.activate(chat_only=True)

    def listen_coding(self, workspace):
        if not self.closing and not self.controller.busy:
            self.controller.activate(coding_workspace=workspace)

    def decide_island(self, request_id, approved):
        if request_id == self.approval_id:
            self.controller.answer_approval(request_id, approved)
            self.overlay.always.setEnabled(False)
            self.overlay.allow.setEnabled(False)
            self.overlay.deny.setEnabled(False)

    def on_event(self, kind, value):
        if kind == "assist_offer":
            control = self.controller.control
            result = getattr(control, "assist_result", None)
            if control and result and not control.cancelled.is_set():
                control.assist_result = None
                self.open_dashboard()
                if self.dashboard:
                    self.dashboard.bridge.assist.offer(result)
            return
        if kind == "guide":
            control = self.controller.control
            guide_id, _, frame = value.partition(":")
            if not control or control.guide_id != guide_id:
                return
            if not frame or control.cancelled.is_set():
                self.marker.clear()
                return
            if not self.marker.isVisible():
                self.overlay.collapse()
            self.marker.present(frame)
            if self.marker.isVisible():
                control.guide_shown.set()
            return
        if kind == "state" and value in {"Stopping", "Ready", "Preparing"}:
            self.marker.clear()
        if kind == 'state' and self.controller.control and self.controller.control.cancelled.is_set() and value not in {'Ready', 'Stopping'}:
            return
        self.overlay.handle_event(kind, value)
        if kind == 'reusable':
            self.overlay.reusable = value
        if kind == "show_today":
            self.open_today()
            return
        if kind == "shortcut_offer":
            self.overlay.shortcut_offer = value
            self.open_dashboard()
            if self.dashboard and self.dashboard.bridge.connected:
                self.dashboard.bridge.show_offer()
            return
        if kind == 'state' and value == 'Preparing':
            self.overlay.recent_events = []
        if kind in {'transcript', 'step', 'outcome', 'reply'} or (kind == 'state' and value == 'Ready'):
            packet = {'type': 'desktop_' + kind, 'state' if kind == 'state' else 'text': value}
            self.overlay.recent_events = (getattr(self.overlay, 'recent_events', []) + [packet])[-100:]
        if self.dashboard:
            self.dashboard.handle_event(kind, value)
        if kind == 'state':
            self.tray.setToolTip('ZENO - ' + value.lower())

    def on_approval(self, request_id, prompt):
        if self.controller.control and self.controller.control.cancelled.is_set():
            request_id = ''
        self.approval_id = request_id
        self.overlay.set_approval(request_id, prompt)
        self.overlay.cleanup_choices = getattr(self.controller, 'pending_moves', None) if request_id else None
        if self.dashboard and not request_id.startswith("access-"):
            self.dashboard.set_approval(request_id, prompt)

    def open_dashboard(self):
        if self.closing:
            return
        if self.dashboard is None:
            try:
                from .dashboard import DashboardWindow
                dashboard = DashboardWindow(self.overlay)
                dashboard.bridge.conversation_requested.connect(self.listen_conversation)
                dashboard.bridge.coding_voice_requested.connect(self.listen_coding)
                dashboard.bridge.selected_approval.connect(self.controller.answer_approval)
                dashboard.bridge.settings_request.connect(self.handle_settings)
                dashboard.bridge.quit_requested.connect(self.request_quit)
                dashboard.bridge.capture_changed.connect(self.set_capture)
                dashboard.bridge.task_changed.connect(self.update_today)
                dashboard.bridge.controller = self.controller
                dashboard.setWindowIcon(app_icon())
                self.dashboard = dashboard
            except Exception:
                logging.getLogger('VoiceAgent.Desktop').exception('Could not open the workspace')
                if not self.overlay.request_id:
                    self.overlay.caption.setText('The workspace could not open. Restart ZENO; if this continues, check the desktop dependencies and application log.')
                self.overlay.expand()
                return
        # show() leaves an existing minimized window minimized on Windows.
        if self.dashboard.isMinimized():
            self.dashboard.showNormal()
        else:
            self.dashboard.show()
        if sys.platform == 'win32' and self.application.platformName() == 'windows':
            show_native_dashboard(int(self.dashboard.winId()))
        self.dashboard.raise_()
        self.dashboard.activateWindow()

    def refresh_reminder(self):
        reminder = self.overlay.next_reminder
        if reminder:
            self.overlay.set_reminder(reminder)
        if not self.refresh_pending and time.monotonic() >= self.reminder_refresh_at:
            self.refresh_pending = True
            self.reminder_refresh_at = time.monotonic() + 5
            self.today_worker.submit(None)

    def update_today(self):
        self.reminder_refresh_at = 0
        self.refresh_reminder()

    def apply_snapshot(self, result):
        self.refresh_pending = False
        if not self.closing and "error" not in result:
            self.overlay.set_reminder(result.get('reminder'), result.get('count', 0))

    def open_today(self):
        self.overlay.show_today = True
        self.open_activity()

    def open_activity(self):
        self.overlay.show_activity = not getattr(self.overlay, "show_today", False)
        self.open_dashboard()
        if self.dashboard and self.dashboard.bridge.connected:
            self.dashboard.bridge.workflow_state()

    def reveal(self):
        self.open_dashboard()
        if self.dashboard:
            self.dashboard.show_preferences()

    def set_capture(self, capturing):
        self.capturing_shortcut = capturing

    def microphones(self):
        import app_access
        devices = [{'id': None, 'name': 'Windows default microphone'}]
        if not app_access.allowed("microphone"):
            return devices
        try:
            import pyaudio
            audio = pyaudio.PyAudio()
            try:
                for index in range(audio.get_device_count()):
                    info = audio.get_device_info_by_index(index)
                    if int(info.get("maxInputChannels", 0)) > 0:
                        devices.append({'id': index, 'name': str(info['name']) + ' - ' + str(index)})
            finally:
                audio.terminate()
        except Exception:
            pass
        if self.settings.microphone not in [item['id'] for item in devices]:
            devices.append({'id': self.settings.microphone, 'name': 'Previously selected device (unavailable)'})
        return devices

    def handle_settings(self, raw):
        import json
        data = json.loads(raw)
        message = self.settings_message
        if data.get('type') == 'save_desktop_settings':
            if self.controller.busy:
                self.publish_settings('Stop or finish the current task before changing settings.')
                return
            shortcut = data.get('shortcut')
            spoken = data.get('spoken_replies')
            microphone = data.get('microphone')
            pause = data.get('pause_seconds')
            language = data.get("speech_language", self.settings.speech_language)
            if (not isinstance(shortcut, str) or len(shortcut) > 64 or type(spoken) is not bool
                    or (microphone is not None and type(microphone) is not int)
                    or language not in ("", "en", "hi") or pause not in (0.6, 0.9, 1.4)):
                self.publish_settings('Invalid settings. Please review your choices.')
                return
            if microphone not in [item['id'] for item in self.microphones()]:
                self.publish_settings('That microphone is unavailable. Choose another input.')
                return
            try:
                if shortcut:
                    self.hotkey.register(shortcut)
                else:
                    self.hotkey.unregister()
            except ValueError as exc:
                self.publish_settings(str(exc))
                return
            self.settings.shortcut = shortcut
            self.settings.spoken_replies = spoken
            self.settings.microphone = microphone
            self.settings.pause_seconds = pause
            self.settings.speech_language = language
            try:
                self.settings.save(self.settings_path)
                message = 'Saved. Changes apply to your next request.'
            except OSError:
                message = 'Applied for this session, but could not save to your data folder.'
            self.settings_message = message
        self.publish_settings(message)

    def publish_settings(self, message=''):
        if self.dashboard:
            self.dashboard.bridge.publish({
                'type': 'desktop_settings', 'shortcut': self.settings.shortcut,
                'spoken_replies': self.settings.spoken_replies,
                'microphone': self.settings.microphone, 'pause_seconds': self.settings.pause_seconds,
                'speech_language': self.settings.speech_language,
                'microphones': self.microphones(), 'message': message,
            })

    def on_idle(self):
        self.reminder_refresh_at = 0
        if self.closing:
            self.finish_quit()

    def show_proactive_update(self):
        if self.closing or self.controller.busy or self.capturing_shortcut:
            return
        if self.proactive is None:
            return
        message = self.proactive.next_announcement(desktop=True)
        if message:
            self.on_event('reply', message)
            if self.tray.isVisible():
                self.tray.showMessage('ZENO update', message)

    def request_quit(self):
        if self.closing:
            return
        self.closing = True
        self.hotkey.close()
        if self.controller.busy:
            self.controller.stop()
        else:
            self.finish_quit()

    def finish_quit(self):
        self.marker.clear()
        self.overlay.close()
        if self.controller.engine:
            self.controller.engine.close()
        elif self.proactive:
            self.proactive.stop()
        self.tray.hide()
        if self.dashboard:
            self.dashboard.shutdown(self.application.quit)
        else:
            self.application.quit()


def run_desktop(*, listen=False):
    if sys.platform != 'win32':
        print('ZENO desktop currently supports Windows only.')
        return 1
    application = QApplication(sys.argv[:1])
    application.setApplicationName('ZENO')
    application.setQuitOnLastWindowClosed(False)
    application.setStyle('Fusion')
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(config.DATA_DIR / 'desktop.lock'))
    if not lock.tryLock(0):
        pid, _, _ = lock.getLockInfo()
        if pid > 0 and restore_running_dashboard(pid):
            return 0
        QMessageBox.information(None, 'ZENO is already running', 'Open ZENO from its system-tray icon. Only one desktop instance can own the shortcut.')
        return 1
    settings_path = config.DATA_DIR / 'desktop.json'
    desktop = DesktopApplication(application, DesktopSettings.load(settings_path), settings_path)
    if config.AWARENESS_ENABLED and config.PROACTIVE_DESKTOP:
        from awareness.service import AwarenessService
        from .engine import DesktopEngine
        desktop.proactive = AwarenessService()
        desktop.controller.engine_factory = lambda: DesktopEngine(awareness=desktop.proactive)
        desktop.proactive.start()
        updates = QTimer(desktop)
        updates.timeout.connect(desktop.show_proactive_update)
        updates.start(15000)
    from .live_media import MediaMonitor
    media = MediaMonitor(desktop)
    media.changed.connect(desktop.overlay.set_playback)
    player = desktop.overlay.player

    def media_command(action):
        playback = player.playback
        if playback:
            media.commands.put((playback[-1], action))

    player.command.connect(media_command)
    media.worker.start()
    from executor.desktop_data import setting
    first_run = not setting('setup_seen', False)
    desktop.overlay.show_at_launch()
    if listen or first_run:
        def after_intro():
            # A second shortcut press can already have started a request.
            # Toggling again would cancel it.
            if desktop.closing or desktop.controller.busy:
                return
            if listen:
                desktop.toggle()
            elif desktop.dashboard is None:
                desktop.open_dashboard()

        if desktop.overlay.intro is None:
            QTimer.singleShot(0, after_intro)
        else:
            desktop.overlay.intro_finished.connect(after_intro, Qt.ConnectionType.QueuedConnection)
    try:
        return application.exec()
    finally:
        media.stopped.set()
        media.worker.join(timeout=4)
        desktop.hotkey.close()
        lock.unlock()
        application.shutdown()
