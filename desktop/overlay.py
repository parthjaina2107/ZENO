"""Persistent desktop island; forwards intent to the existing desktop controller."""
import math
import time

from PySide6.QtCore import Qt, QTimer, QRectF, Signal, QVariantAnimation, QEasingCurve, QPointF
from PySide6.QtGui import QColor, QCursor, QPainter, QRadialGradient, QPen
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget, QHBoxLayout, QPushButton, QLineEdit, QScrollArea, QGraphicsOpacityEffect, QSizePolicy
from .light_engine import MicrophoneLights
from .music_island import MusicIsland
from . import startup
from .island_components import ActivityBars, BrandMark, GlassButton, dashboard_hue, island_outline, paint_metal_shell


class ActivityOverlay(QWidget):
    idle_size = (204, 40)
    music_size = (256, 52)
    start_requested = Signal()
    stop_requested = Signal()
    text_requested = Signal(str)
    settings_requested = Signal()
    dashboard_requested = Signal()
    intro_finished = Signal()
    activity_requested = Signal()
    today_requested = Signal()
    quit_requested = Signal()
    approval_decided = Signal(str, bool)
    persistent_access = Signal(str)

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.reusable = ""
        self.shortcut_offer: str | None = None
        self.show_today = False
        self.show_activity = False
        self.recent_events: list[dict] = []
        self.cleanup_choices: list | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAccessibleName("ZENO desktop island")
        self.setWindowTitle("ZENO — Desktop island")
        self.busy = False
        self.next_reminder = None
        self.today_count = 0
        self.request_id = ""
        self.typing = False
        self.expanded = False
        self._reveal = 0.0
        self.expanded_size = (480, 400)
        self._glow = 0.0
        self._pointer = QPointF(150, 34)
        self._spotlight_hue = 266
        self._phase = 0.0
        self._pointer_inside = False
        self.reduced_motion = False
        self.intro = None
        self.intro_clock = QVariantAnimation(self)
        self.intro_clock.setDuration(startup.DURATION)
        self.intro_clock.setStartValue(0)
        self.intro_clock.setEndValue(startup.DURATION)
        self.intro_clock.valueChanged.connect(self._intro_frame)
        self.intro_clock.finished.connect(self.finish_intro)
        self.service_error = False
        self.voice_turn = False
        self.mail_code = ''
        self.microphone_active = False
        self.lights = MicrophoneLights()
        self.setMouseTracking(True)
        self.motion = QVariantAnimation(self)
        self.motion.setDuration(380)
        self.motion.setEasingCurve(QEasingCurve.Type.OutQuint)
        self.motion.valueChanged.connect(self._animate_reveal)
        self.motion.finished.connect(self._finish_reveal)
        self.ambient = QTimer(self)
        self.ambient.setInterval(33)
        self.ambient.timeout.connect(self._track_pointer)
        self.setStyleSheet("""
            * { font-family: 'Segoe UI'; }
            QLabel { color: #f2f2f4; background: transparent; border: none; font-size: 12px; }
            QLineEdit { color: #f5f5f7; background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #282a35,stop:1 #15161e); border: 1px solid #616574;
                        border-radius: 16px; padding: 12px 14px; font-size: 12px; }
            QLineEdit:focus { border-color: #a5c9ff; }
            QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
            QScrollBar:vertical { background: transparent; width: 4px; }
            QScrollBar::handle:vertical { background: #3f516e; border-radius: 2px; min-height: 24px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
        """)
        self.header = QWidget(self)
        header = QHBoxLayout(self.header)
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        self.mark = BrandMark()
        self.title = QLabel("zeno")
        self.title.setStyleSheet("font-weight: 600; font-size: 16px; letter-spacing: -0.6px;")
        # Center the lowercase wordmark's ink beside the smaller status text.
        self.title.setContentsMargins(0, 0, 0, 4)
        self.status = QLabel("Ready")
        self.status.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.start = GlassButton('Talk', 'mic', primary=True)
        self.start.setFixedWidth(78)
        self.start.setAccessibleName('Talk')
        self.start.clicked.connect(self.activate)
        header.addWidget(self.mark)
        header.addWidget(self.title)
        header.addWidget(self.status, 1)
        self.reminder_button = QPushButton()
        self.reminder_button.setFlat(True)
        self.reminder_button.setStyleSheet(
            "QPushButton { background: transparent; border: none; padding: 0 2px;"
            "color: #c4c9db; font: 600 12px 'Segoe UI'; }"
            "QPushButton:hover, QPushButton:focus { color: white; text-decoration: underline; }")
        self.reminder_button.setAccessibleName("Open reminder in Activity")
        self.reminder_button.clicked.connect(self.review_reminder)
        header.addWidget(self.reminder_button)
        self.reminder_button.hide()
        self.playback = None
        self.assistant_selected = False
        self.player = MusicIsland(self)
        self.player.hide()
        self.player.exit.connect(self.quit_requested.emit)
        self.player.assistant.connect(self.open_assistant)
        self.media_card = QWidget()
        media_layout = QHBoxLayout(self.media_card)
        media_layout.setContentsMargins(0, 0, 0, 0)
        self.activity_icon = icon = QLabel("♫")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setFixedSize(30, 30)
        icon.setStyleSheet("background:#343044;color:#e5d6ff;border-radius:8px;font-size:19px")
        media_layout.addWidget(icon)
        lines = QVBoxLayout()
        lines.setSpacing(1)
        self.track = QLabel()
        self.track.setTextFormat(Qt.TextFormat.PlainText)
        self.track.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lines.addWidget(self.track)
        self.task_detail = QLabel()
        lines.addWidget(self.task_detail)
        media_layout.addLayout(lines, 1)
        header.addWidget(self.media_card, 1)
        self.media_card.hide()
        self.task_link = QPushButton("View task")
        self.task_link.clicked.connect(self.activity_requested.emit)
        header.addWidget(self.task_link)
        self.task_link.hide()
        header.addWidget(self.start)
        self.quit_button = GlassButton('Exit', quiet=True)
        self.quit_button.setFixedWidth(54)
        self.quit_button.setAccessibleName('Exit ZENO')
        self.quit_button.setToolTip('Exit ZENO')
        self.quit_button.clicked.connect(self.quit_requested.emit)
        self.quit_button.setParent(self)
        self.quick_mic = QPushButton('\ue720', self)
        self.quick_mic.setStyleSheet("QPushButton{font:14px 'Segoe MDL2 Assets'; color:#dadade;"
                                     "background:transparent;border:none;border-radius:12px}"
                                     "QPushButton:hover{background:#303033}")
        self.quick_mic.clicked.connect(self.activate)
        self.body = QWidget(self)
        self.body_scroll = QScrollArea(self)
        self.body_scroll.setWidgetResizable(True)
        self.body_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.body_scroll.setWidget(self.body)
        self.body_scroll.hide()
        self.body_opacity = QGraphicsOpacityEffect(self.body)
        self.body.setGraphicsEffect(self.body_opacity)
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)
        self.bars = ActivityBars(self)
        body.addWidget(self.bars)
        self.eyebrow = QLabel('ASK ZENO')
        self.heard = ""
        self.retry_mode = ""
        self.voice_draft = False
        self.eyebrow.setTextFormat(Qt.TextFormat.PlainText)
        self.eyebrow.setStyleSheet('color: #a1a1aa; font-size: 9px; letter-spacing: 1.8px; padding-top: 4px;')
        body.addWidget(self.eyebrow)
        self.caption = QLabel('Tap Talk, wait for Listening, then say what you need.')
        self.caption.setStyleSheet('font-size: 19px; font-weight: 500; color: #efeff2; padding: 0px 1px;')
        self.caption.setTextFormat(Qt.TextFormat.PlainText)
        self.caption.setWordWrap(True)
        self.caption.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.caption.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.caption_scroll = scroll
        scroll.setWidget(self.caption)
        scroll.setMinimumHeight(62)
        body.addWidget(scroll, 1)
        self.send_draft = GlassButton('Send reviewed draft', primary=True)
        self.send_draft.hide()
        self.send_draft.clicked.connect(self.submit_reviewed_draft)
        body.addWidget(self.send_draft)
        self.entry = QLineEdit()
        self.entry.setPlaceholderText('Chat or ask ZENO to do something…')
        self.entry.setAccessibleName('Message or command')
        self.entry.returnPressed.connect(self.submit)
        self.entry.hide()
        body.addWidget(self.entry)
        self.approval_row = QWidget()
        approval_layout = QHBoxLayout(self.approval_row)
        approval_layout.setContentsMargins(0, 0, 0, 0)
        approval_layout.setSpacing(10)
        self.deny = GlassButton('Deny')
        self.allow = GlassButton('Approve action', 'shield-check', primary=True)
        self.deny.clicked.connect(lambda: self.decide(False))
        self.allow.clicked.connect(lambda: self.decide(True))
        approval_layout.addWidget(self.deny)
        approval_layout.addWidget(self.allow)
        self.always = GlassButton("Always allow")
        self.always.clicked.connect(lambda: self.persistent_access.emit(self.request_id))
        self.always.hide()
        approval_layout.addWidget(self.always)
        body.addWidget(self.approval_row)
        self.approval_row.hide()
        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.type_button = GlassButton('Type a request', 'keyboard', 'Use the keyboard instead')
        self.type_button.clicked.connect(self.enable_typing)
        self.dashboard_button = GlassButton('Open workspace', 'layout-dashboard', 'The bigger picture')
        self.dashboard_button.clicked.connect(self.dashboard_requested.emit)
        actions.addWidget(self.type_button, 1)
        actions.addWidget(self.dashboard_button, 1)
        body.addLayout(actions)
        footer = QHBoxLayout()
        footer.setSpacing(10)
        self.settings_button = GlassButton('Preferences', 'sliders-horizontal', quiet=True)
        self.settings_button.clicked.connect(self.settings_requested.emit)
        self.collapse_button = GlassButton('Minimize', 'chevron-up', quiet=True)
        self.collapse_button.clicked.connect(self.collapse)
        self.privacy = QLabel('Mic off')
        self.privacy.setStyleSheet('color: #a1a1aa; font-size: 10px;')
        footer.addWidget(self.settings_button)
        footer.addStretch()
        footer.addWidget(self.privacy)
        footer.addWidget(self.collapse_button)
        body.addLayout(footer)
        self.dismiss = QTimer(self)
        self.dismiss.setSingleShot(True)
        self.dismiss.timeout.connect(self._auto_collapse)
        self.body.hide()
        self.setFixedSize(*self.idle_size)
        self._layout_contents()
        self.position_at_top()
        app = QApplication.instance()
        if not isinstance(app, QApplication):
            raise RuntimeError("The island requires a QApplication.")
        app.primaryScreenChanged.connect(self.position_at_top)
        app.screenAdded.connect(self._watch_screen)
        for screen in app.screens():
            self._watch_screen(screen)

    def show_at_launch(self):
        # Only the process entry point calls this. Tray restores use ordinary show().
        if not (self.reduced_motion or startup.system_reduces_motion() or self.expanded
                or self.busy or self.next_reminder or self.microphone_active):
            self.intro = startup.IslandIntro(self)
            self.header.hide()
            self.quick_mic.hide()
            self.intro_clock.start()
            self._intro_frame(0)
        self.show()

    def _intro_frame(self, elapsed):
        if self.intro is None:
            return
        if self.reduced_motion:
            self.finish_intro()
            return
        # Keep transparent pixels outside the animated notch available to other apps.
        width, height = startup.dimensions(elapsed)
        self.setFixedSize(2 * math.ceil(width / 2 + 5), math.ceil(height + 5))
        self.position_at_top()
        self.update()

    def finish_intro(self):
        if self.intro is None:
            return
        self.intro_clock.stop()
        self.intro = None
        self.setFixedSize(*(self.music_size if self.showing_music() else self.idle_size))
        self.position_at_top()
        self._layout_contents()
        self.update()
        self.intro_finished.emit()

    def _watch_screen(self, screen):
        screen.geometryChanged.connect(self.position_at_top)

    def position_at_top(self):
        screen = QApplication.primaryScreen()
        if screen:
            area = screen.geometry()
            self.move(area.left() + (area.width() - self.width()) // 2, area.top())

    def showing_music(self):
        return bool(self.playback and not (self.assistant_selected or self.busy or self.request_id
                    or self.microphone_active or self.typing or self.mail_code or self.service_error or self.next_reminder
                    or self.today_count))

    def open_assistant(self):
        self.assistant_selected = True
        self.expand()

    def expand(self):
        self.finish_intro()
        self.dismiss.stop()
        layout = self.body.layout()
        if layout is not None:
            layout.activate()
        self.body.setMinimumHeight(self.body.minimumSizeHint().height())
        target_height = max(400, 94 + self.body.minimumHeight())
        target = (348, 151) if self.showing_music() else (480, target_height)
        resized_content = self.expanded_size != target
        self.expanded_size = target
        if not self.expanded or resized_content:
            self.expanded = True
            self.body_scroll.show()
            self.body.show()
            self._transition(1.0)
        self.show()

    def collapse(self):
        if self.request_id:
            return  # Keep a pending approval visible until answered or expired.
        self.dismiss.stop()
        self.expanded = False
        self.assistant_selected = False
        self.entry.hide()
        if self.typing:
            self.typing = False
            self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
        self._transition(0.0)
        self.show()

    def _transition(self, target):
        self.finish_intro()
        # Reverse from the current frame instead of snapping on rapid hover changes.
        self.motion.stop()
        screen = self.screen() or QApplication.primaryScreen()
        self._expanded_width = min(self.expanded_size[0], screen.availableGeometry().width() - 24)
        self._expanded_height = min(self.expanded_size[1], screen.availableGeometry().height() - 48)
        self._animation_start = (self.width(), self.height(), self._reveal)
        self._animation_target = target
        self.motion.setStartValue(0.0)
        self.motion.setEndValue(1.0)
        duration_ms = 460 if target < self._reveal else 380
        self.motion.setDuration(max(120, int(duration_ms * abs(target - self._reveal))))
        self.motion.start()
        if self.reduced_motion:
            self.motion.setCurrentTime(self.motion.duration())

    def _animate_reveal(self, value):
        start_width, start_height, start_reveal = self._animation_start
        self._reveal = start_reveal + (self._animation_target - start_reveal) * float(value)
        end_width = self._expanded_width if self._animation_target else self._compact_width()
        end_height = self._expanded_height if self._animation_target else (
            self.music_size[1] if self.showing_music() else 68 if self.microphone_active or self.busy else self.idle_size[1])
        width = round(start_width + (end_width - start_width) * float(value))
        height = round(start_height + (end_height - start_height) * float(value))
        self.setFixedSize(width, height)
        self.position_at_top()
        self._layout_contents()
        self.body_opacity.setOpacity(max(0.0, (self._reveal - 0.25) / 0.75))
        self.update()

    def _layout_contents(self):
        if self.intro is not None:
            return
        reminder = bool((self.next_reminder or self.today_count) and not self.busy
                        and not self.request_id and not self.microphone_active)
        self.reminder_button.setVisible(reminder)
        self.task_link.setVisible(self.busy and not self.microphone_active)
        music = self.showing_music()
        compact = not self.expanded and not self.microphone_active and not music
        self.player.setVisible(music)
        self.quick_mic.setVisible(compact)
        self.start.setVisible(not compact)
        self.quit_button.setVisible(self.expanded and not music)
        # The transparent drop shadow below the shell is outside the header row.
        row_center = round(self._shell_surface().intersected(QRectF(self.rect())).center().y())
        self.quick_mic.setGeometry(self.width() - 44, row_center - 14, 28, 28)
        self.quick_mic.setText('\ue71a' if self.busy else '\ue720')
        self.quick_mic.setAccessibleName('Stop' if self.busy else 'Talk')
        self.quick_mic.setToolTip(self.quick_mic.accessibleName())
        self.body_scroll.setVisible(self.expanded and not music)
        if music:
            self.header.hide()
            self.player.setGeometry(5, 4, self.width()-10, self.height()-9)
            self.player.configure(self.playback, self.expanded)
            return
        task = self.busy and not self.microphone_active and not self.expanded
        self.media_card.setVisible(task)
        if task:
            self.activity_icon.setText("●")
            self.track.setText(self.status.text())
            self.track.setToolTip(self.caption.text())
            self.task_detail.setText(self.task_detail.fontMetrics().elidedText(
                self.caption.text().split('\n')[0], Qt.TextElideMode.ElideRight, max(55, self.width() - 160)))
            self.media_card.setAccessibleName(self.status.text())
        for label in (self.mark, self.title, self.status):
            label.setVisible(not task and not (reminder and label is self.status))
        self.header.setVisible(not self.microphone_active or self.expanded)
        if compact:
            self.header.setGeometry(12, row_center - 18, self.width() - 57, 36)
        else:
            self.header.setGeometry(24, 16, self.width() - 110, 36)
        self.quit_button.setGeometry(self.width() - 78, 17, 54, 34)
        # Fixed-height content is clipped by the growing window, never squashed.
        self.body_scroll.setGeometry(24, 72, self.width() - 48, getattr(self, '_expanded_height', 400) - 94)

    def _compact_width(self):
        screen = self.screen() or QApplication.primaryScreen()
        width = 360 if self.microphone_active or self.busy else self.idle_size[0]
        if not self.busy and not self.microphone_active and (self.next_reminder or self.today_count):
            width = max(width, 150 + self.reminder_button.sizeHint().width())
        if self.showing_music():
            width = self.music_size[0]
        return min(width, screen.availableGeometry().width() - 24)

    def review_reminder(self):
        if self.today_count or (self.next_reminder or {}).get("task"):
            self.today_requested.emit()
        else:
            self.activity_requested.emit()

    def set_reminder(self, reminder, count=None):
        import time
        previous = bool(self.next_reminder or self.today_count)
        if count is not None:
            self.today_count = count
        changed = previous != bool(reminder or self.today_count)
        self.next_reminder = reminder
        label = f"Today · {self.today_count}" if self.today_count else ""
        if reminder:
            seconds = max(0, int(reminder['due'] - time.time()))
            label = f"{seconds // 60}:{seconds % 60:02d}"
        self.reminder_button.setText(label)
        self.reminder_button.setAccessibleName("Open Today" if self.today_count or (reminder or {}).get("task")
                                               else "Open reminder in Activity")
        self.reminder_button.setToolTip(reminder['text'] if reminder else "Review tasks due today")
        if changed:
            self._layout_contents()
            if self.expanded:
                self.expand()
            else:
                self._transition(0.0)

    def set_playback(self, playback):
        changed_layout = bool(playback) != bool(self.playback)
        self.playback = playback
        if self.intro is not None:
            return  # Show the latest media session as soon as the intro settles.
        self._layout_contents()
        if self.expanded and changed_layout:
            self.expand()
        elif changed_layout:
            self._transition(0.0)

    def _finish_reveal(self):
        if not self.expanded:
            self.body.hide()
            self.body_scroll.hide()

    def _track_pointer(self):
        local = self.mapFromGlobal(QCursor.pos())
        inside = self.rect().contains(local)
        # Child controls and focus changes can swallow QWidget leave events.
        # Use the actual pointer position for hover state across the whole island.
        if inside != self._pointer_inside:
            self._pointer_inside = inside
            if inside and not self.microphone_active:
                self.expand()
            elif not inside:
                self._collapse_on_leave()
        if not inside and self.expanded and not self.request_id and not self.dismiss.isActive():
            if not self.typing:
                self.dismiss.start(550)  # Auto-opened without a hover, e.g. task feedback.
        self._glow += ((1.0 if inside and not self.reduced_motion else 0.0) - self._glow) * 0.16
        if inside:
            self._pointer += (QPointF(local) - self._pointer) * 0.18
        self._spotlight_hue = 266 if self.reduced_motion else dashboard_hue(time.time())
        direction = QPointF()
        if not self.reduced_motion:
            offset = QPointF(local - self.mark.mapTo(self, self.mark.rect().center()))
            direction = offset / max(50.0, math.hypot(offset.x(), offset.y()))
            difference = direction - self.mark.direction
            if difference.manhattanLength() > .005:
                direction = self.mark.direction + difference * .18
        if self.mark.hue != self._spotlight_hue or self.mark.direction != direction:
            self.mark.hue = self._spotlight_hue
            self.mark.direction = direction
            self.mark.update()
        self.bars.orb_direction = direction
        if not self.reduced_motion:
            self._phase += 0.018
        self.bars.pointer = QPointF(self.bars.mapFrom(self, self._pointer.toPoint()))
        self.bars.presence = self._glow if not self.reduced_motion else 0
        self.bars.spotlight_hue = self._spotlight_hue
        self.bars.reduced_motion = self.reduced_motion
        if self.expanded and not self.reduced_motion:
            self.bars.phase += .018
        for button in (self.start, self.quit_button, self.type_button, self.dashboard_button,
                       self.settings_button, self.collapse_button, self.allow, self.deny, self.always):
            button.reduced_motion = self.reduced_motion
            button.pointer = QPointF(button.mapFrom(self, self._pointer.toPoint()))
            button.presence = self._glow if not self.reduced_motion else 0
            button.spotlight_hue = self._spotlight_hue
            if self.expanded or self._glow > .01:
                button.update()
        if self.expanded:
            self.bars.update()
        if self.showing_music() and not self.reduced_motion:
            self.player.update()
        if not self.reduced_motion and (self.microphone_active or (self.expanded and not self.showing_music())):
            self.update()

    def _collapse_on_leave(self):
        if self.expanded and not self.typing and not self.request_id:
            self.collapse()

    def _auto_collapse(self):
        if not self.typing and not self.rect().contains(self.mapFromGlobal(QCursor.pos())):
            self.collapse()

    def activate(self):
        if self.busy:
            self.stop_requested.emit()
        elif self.retry_mode == "test":
            self.text_requested.emit("test my microphone")
        else:
            self.start_requested.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            if self.busy or self.request_id:
                self.stop_requested.emit()
            else:
                self.collapse()
            event.accept()
            return
        super().keyPressEvent(event)

    def enable_typing(self):
        if self.busy and self.status.text() == 'Speaking':
            self.stop_requested.emit()
        elif self.busy:
            return
        from .guidance import foreground
        self.original_window = foreground()
        self.typing = True
        self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, False)
        self.entry.show()
        self.expand()
        self.activateWindow()
        self.entry.setFocus()

    def submit(self):
        text = self.entry.text().strip()
        if text and not self.busy:
            self.entry.clear()
            self.entry.hide()
            self.typing = False
            self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
            self.show()
            self.text_requested.emit(text)

    def submit_reviewed_draft(self):
        if self.mail_code and not self.busy:
            code, self.mail_code = self.mail_code, ''
            self.send_draft.hide()
            self.text_requested.emit('send draft ' + code)

    def set_approval(self, request_id, prompt):
        self.request_id = request_id
        self._layout_contents()
        access = bool(request_id and request_id.startswith("access-"))
        self.caption_scroll.setMinimumHeight(122 if access else 62)
        self.caption_scroll.verticalScrollBar().setValue(0)
        self.always.setVisible(access)
        self.always.setEnabled(access)
        self.allow.setText("Allow once" if access else "Approve action")
        self.deny.setText("Cancel" if access else "Deny")
        for button in (self.allow, self.deny, self.always):
            button.setAccessibleName(button.text())
        self.approval_row.setVisible(bool(request_id))
        if request_id:
            self.allow.setEnabled(True)
            self.deny.setEnabled(True)
            self.caption.setText(prompt)
            self.expand()

    def decide(self, approved):
        if self.request_id:
            self.allow.setEnabled(False)
            self.deny.setEnabled(False)
            self.approval_decided.emit(self.request_id, approved)

    def _shell_surface(self):
        # Extend the top stroke past the window edge when docked so no seam shows.
        docked = self.y() == self.screen().geometry().top()
        return QRectF(self.rect()).adjusted(5, -2 if docked else 4, -5, -5)

    def paintEvent(self, event):
        if self.intro is not None:
            frame = self.intro.draw(self.intro_clock.currentTime())
            with QPainter(self) as painter:
                painter.drawImage(QPointF((self.width() - startup.W) / 2, 0), frame)
            return
        if self.microphone_active and not self.expanded:
            self._paint_listening_island()
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        surface = self._shell_surface()
        radius = 29 + 7 * self._reveal
        # A tight, layered shadow stays inside the transparent native window.
        for spread, alpha in [(4, 12), (2, 24)]:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawPath(island_outline(surface.adjusted(-spread, 0, spread, spread), radius))
        shape = island_outline(surface, radius)
        p.setClipPath(shape)
        if self.showing_music() or not self.expanded:
            p.fillPath(shape, QColor('#050505'))
            p.setClipping(False)
            p.setPen(QPen(QColor(255, 255, 255, 42), .65))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(shape)
            return
        paint_metal_shell(p, surface, radius, 0 if self.reduced_motion else self._phase,
                         self._pointer, 0 if self.reduced_motion else self._glow)
        if self._reveal > .5:
            p.setPen(QPen(QColor(255, 255, 255, round(16 * self._reveal)), 1))
            p.drawLine(QPointF(28, 64), QPointF(self.width() - 28, 64))
            # Familiar home indicator at the foot of the expanded surface.
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 44))
            p.drawRoundedRect(QRectF(self.width() / 2 - 22, self.height() - 13, 44, 3), 1.5, 1.5)
        p.setClipping(False)
        if self.microphone_active:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#75e5b2'))
            p.drawEllipse(QPointF(self.width() - 20, 22), 3, 3)

    def _paint_listening_island(self):
        """Compact live activity; only an open capture stream enables this view."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        surface = self._shell_surface()
        shape = island_outline(surface, 29)
        p.setClipPath(shape)
        paint_metal_shell(p, surface, 29, 0 if self.reduced_motion else self._phase,
                         self._pointer, 0 if self.reduced_motion else self._glow)
        phase = 0 if self.reduced_motion else self._phase
        glow = QRadialGradient(QPointF(self.width() - 55, 34), 80)
        glow.setColorAt(0, QColor(66, 216, 191, 38))
        glow.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillPath(shape, glow)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#75e5b2'))
        p.drawEllipse(QPointF(29, 33), 3, 3)
        font = p.font()
        font.setFamily('Segoe UI')
        font.setPixelSize(14)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor('#f5f5f7'))
        p.drawText(QRectF(43, 4, self.width() - 145, 59), Qt.AlignmentFlag.AlignVCenter, 'Listening')
        p.setPen(Qt.PenStyle.NoPen)
        for index in range(9):
            envelope = math.sin((index + 1) * math.pi / 10)
            motion = .5 + .5 * math.sin(phase * 8 + index * .8)
            height = 5 if self.reduced_motion else 4 + self.bars.level * envelope * (12 + 18 * motion)
            p.setBrush(QColor('#8cf0d5' if index < 5 else '#9eb7ff'))
            p.drawRoundedRect(QRectF(self.width() - 151 + index * 7, 33 - height / 2, 3, height), 1.5, 1.5)
        p.setClipping(False)

    def handle_event(self, kind, value):
        self.finish_intro()
        if kind == "state":
            if value in {'Ready', 'Stopping'}:
                self.handle_event('microphone', 'off')
            self.dismiss.stop()
            self.busy = value != "Ready"
            self.bars.state = 'AI unavailable' if value == 'Ready' and self.service_error else value
            self.bars.level = 0
            if value == 'Preparing':
                self.service_error = False
                self.retry_mode = ""
                if self.voice_draft:
                    self.entry.clear()
                    self.voice_draft = False
                self.type_button.setText("Type a request")
                self.type_button.setAccessibleName("Type a request")
                self.type_button.subtitle = "Use the keyboard instead"
                self.voice_turn = False
                self.heard = ""
                self.eyebrow.setText("ASK ZENO")
                self.eyebrow.setToolTip("")
            if value == 'Opening microphone':
                self.voice_turn = True
            if value in {'Preparing', 'Stopping'}:
                self.mail_code = ''
                self.send_draft.hide()
            self.send_draft.setEnabled(not self.busy)
            self.status.setText('AI unavailable' if value == 'Ready' and self.service_error else value)
            self.set_playback(self.playback)
            self.start.setText("Stop" if self.busy else "Retry" if self.retry_mode else "Talk")
            self.start.setAccessibleName(self.start.text())
            self.start.glyph = "square" if self.busy else "mic"
            self.start.setEnabled(value != "Stopping")
            self.type_button.setEnabled(not self.busy or value == 'Speaking')
            if value == "Preparing":
                self.caption.setText("Getting ready. Use Stop or your shortcut to cancel.")
                self.expand()
            if value == "Ready":
                self.bars.timer.stop()
                self.set_approval("", "")
                if self.expanded:
                    self.expand()
                    self.dismiss.start(6000)
            else:
                self.bars.timer.start()
            if value == "Stopping":
                self.set_approval("", "")
            self.show()
            self.bars.update()
        elif kind == 'microphone':
            self.microphone_active = value == 'on'
            self.bars.capture_active = self.microphone_active
            if not self.microphone_active:
                self.bars.level = 0
            self.bars.update()
            if self.microphone_active or not self.heard:
                self.eyebrow.setText('LIVE CAPTURE' if self.microphone_active else 'ASK ZENO')
            self.privacy.setText('● Mic on' if self.microphone_active else 'Mic off')
            self.privacy.setStyleSheet('color: #75e5b2; font-size: 10px;' if self.microphone_active else 'color: #a1a1aa; font-size: 10px;')
            self.lights.set_active(False)
            if self.microphone_active:
                self.position_at_top()
                self.collapse()
                self.raise_()
            elif not self.expanded:
                self._transition(0.0)
            self._layout_contents()
            self.update()
        elif kind == 'service_error':
            self.service_error = True
            self.bars.state = 'AI unavailable'
            self.bars.update()
            self.status.setText('AI unavailable')
        elif kind == "level" and self.bars.state == "Listening":
            self.bars.level = max(0.0, min(1.0, float(value)))
            self.lights.level = self.bars.level
        elif kind in {"transcript", "reply", "detail"}:
            if kind == "transcript" and self.voice_turn:
                self.heard = " ".join(value.split())
                self.eyebrow.setToolTip(self.heard)
                self.eyebrow.setText(self.eyebrow.fontMetrics().elidedText(
                    "Heard  ·  " + self.heard, Qt.TextElideMode.ElideRight, self.expanded_size[0] - 80))
            if not self.request_id:
                self.caption.setText(value)
                if kind == 'reply' and self.voice_turn and not self.microphone_active:
                    self.open_assistant()
                self._layout_contents()
        elif kind == "mail_review":
            self.mail_code = value
            self.send_draft.setVisible(bool(value))
            self.send_draft.setEnabled(not self.busy)
            self.expand()
        elif kind == "voice_retry":
            self.retry_mode = value
        elif kind == "draft":
            self.voice_draft = True
            self.entry.setText(value)
            self.type_button.setText("Edit")
            self.type_button.setAccessibleName("Edit transcript")
            self.type_button.subtitle = "Review what I heard"
            self.caption.setText("Edit the transcript and press Enter to submit.")

    def enterEvent(self, event):
        if not self.microphone_active:
            self.expand()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self.rect().contains(self.mapFromGlobal(QCursor.pos())):
            self._pointer_inside = False
            self._collapse_on_leave()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if self.microphone_active and not self.expanded and event.button() == Qt.MouseButton.LeftButton:
            self.expand()
            return
        super().mousePressEvent(event)

    def showEvent(self, event):
        self.ambient.start()
        if self.busy:
            self.bars.timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.finish_intro()
        self.lights.set_active(False)
        self.bars.timer.stop()
        self.ambient.stop()
        super().hideEvent(event)
