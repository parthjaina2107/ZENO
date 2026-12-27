"""The single desktop dashboard, with a local-only bridge."""
import base64
import json
import re
import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING

import app_access
import psutil
from PySide6.QtCore import QObject, Signal, Slot, QUrl, Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings, QWebEngineUrlRequestInterceptor
from PySide6.QtWebEngineWidgets import QWebEngineView

from . import DASHBOARD_TITLE
from .startup import system_reduces_motion

if TYPE_CHECKING:
    from .controller import DesktopController


ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "server" / "static"


def dashboard_html(*, intro=True):
    """Reuse the real dashboard markup, styles, scripts and artwork without a server."""
    html = (ROOT / "server/templates/index.html").read_text(encoding="utf-8")
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    css = re.sub(r'@import\s+url\([^;]+;', '', css)
    css = css.replace('/static/', STATIC.as_uri() + '/')
    html = html.replace('<link rel="stylesheet" href="/static/app.css" />', '<!-- shared-style -->')
    html = html.replace('/static/', STATIC.as_uri() + '/')
    html = html.replace('<!-- shared-style -->', '<style>' + css + '</style>')
    html = html.replace('<body>', '<body class="desktop-island">')
    # Deferred scripts retain their order; app.js receives qt.webChannelTransport.
    html = html.replace('<script defer', '<script defer src="qrc:///qtwebchannel/qwebchannel.js"></script><script defer', 1)
    extra = (STATIC / "island.css").read_text(encoding="utf-8")
    layout = (ROOT / "desktop/dashboard.css").read_text(encoding="utf-8")
    liquid = (STATIC / "liquid-glass.css").read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="' + STATIC.as_uri() + '/liquid-glass.css" />', '')
    preferences = (ROOT / 'desktop/preferences.html').read_text(encoding='utf-8')
    preferences += (ROOT / 'desktop/workflow-settings.html').read_text(encoding='utf-8')
    html = html.replace('<div class="settings glass">', preferences + '<div class="settings glass">', 1)
    today = (ROOT / 'desktop/today.html').read_text(encoding='utf-8')
    assist = (ROOT / 'desktop/assist.html').read_text(encoding='utf-8')
    shortcuts = (ROOT / 'desktop/shortcuts.html').read_text(encoding='utf-8')
    html = html.replace('</main>', today + assist + shortcuts + '</main>', 1)
    html = html.replace('>Workspace<', '>Home<')
    html = html.replace('<button class="nav" data-view="activity">',
                        '<button class="nav" data-view="today"><i data-lucide="calendar-check"></i>Today</button>'
                        '<button class="nav" data-view="assist"><i data-lucide="scan-text"></i>Assist</button>'
                        '<button class="nav" data-view="activity">', 1)
    html = html.replace('</nav>', '<button class="nav" data-view="access"><i data-lucide="shield-check"></i>App access</button></nav>', 1)
    html = html.replace('</main>', """
        <section class="view" id="access" hidden>
          <div class="page-heading"><div><h1>App access</h1>
          <p>Choose which tools ZENO can use on this computer.</p></div></div>
          <p role="status" id="accessStatus"></p><div id="accessGroups"></div>
        </section></main>""", 1)
    if intro and not system_reduces_motion():
        opening = (ROOT / 'desktop/dashboard-intro.html').read_text(encoding='utf-8')
        ribbon = base64.b64encode((ROOT / 'desktop/assets/startup-ribbon.webp').read_bytes()).decode('ascii')
        html = html.replace('</body>', opening.replace('RIBBON_DATA', ribbon) + '</body>')
    return html.replace('</head>', '<style>' + extra + '\n' + liquid + '\n' + layout + '</style></head>')


class LocalAssetsOnly(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        url = info.requestUrl()
        allowed = {STATIC / 'app.js', STATIC / 'glass-loop.png', STATIC / 'vendor/lucide.min.js',
                   STATIC / 'violet-swirl-frames.webp', STATIC / 'violet-swirl.webp'}
        local = url.isLocalFile() and Path(url.toLocalFile()).resolve() in allowed
        internal = url.scheme() in {'data', 'about'} or url.toString() == 'qrc:///qtwebchannel/qwebchannel.js'
        info.block(not (local or internal))


class DashboardPage(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, main_frame):
        # The bridge belongs only to bundled UI, never an external page.
        return url.scheme() in {'data', 'about'}


class DashboardBridge(QObject):
    task_changed = Signal()
    notification = Signal(str)
    settings_request = Signal(str)
    quit_requested = Signal()
    capture_changed = Signal(bool)
    conversation_requested = Signal()
    coding_voice_requested = Signal(str)
    selected_approval = Signal(str, bool, list)

    def __init__(self, island):
        super().__init__(island)
        self.island = island
        self.connected = False
        self.controller: "DesktopController | None" = None
        from .today import TodayWorker
        self.today_worker = TodayWorker(self)
        self.today_worker.finished.connect(self.today_result)
        from .planning import Planning
        self.planning = Planning(self)
        from .assist import Assist
        self.assist = Assist(self)
        self.reviewed = None
        from .reports import Reports
        self.reports = Reports(self)

    @Slot(dict)
    def today_result(self, result):
        self.publish(result)
        if "changed" in result:
            self.task_changed.emit()

    def publish(self, payload):
        if self.connected:
            self.notification.emit(json.dumps(payload))

    def show_offer(self):
        if offer := getattr(self.island, "shortcut_offer", None):
            self.island.shortcut_offer = None
            self.publish(dict(type="shortcut_offer", **json.loads(offer)))

    def workflow_state(self):
        from executor.desktop_data import setting, routines
        from executor.desktop_organizer import cleanup_batches
        self.publish(dict(type="workflow_state", routines=routines(), batches=cleanup_batches(),
                          reusable=getattr(self.island, "reusable", ""),
                          screenshots=setting("screenshots", "Desktop"), setup_seen=setting("setup_seen", False),
                          access={key: app_access.allowed(key) for key in ("microphone", "system", "local_ai")},
                          reminder=getattr(self.island, "next_reminder", None),
                          show_today=getattr(self.island, "show_today", False),
                          show_activity=getattr(self.island, "show_activity", False)))
        self.island.show_activity = False
        self.island.show_today = False

    @Slot(str)
    def send(self, raw):
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            return
        if not isinstance(data, dict):
            return
        kind = data.get('type')
        island = self.island
        if kind == 'hello':
            self.connected = True
            self.publish({'type': 'auth_ok'})
            # An idle AI error is display text, not an active desktop task.
            self.publish({'type': 'desktop_state', 'state': island.status.text() if island.busy else 'Ready'})
            self.publish({'type': 'desktop_microphone', 'text': 'on' if island.microphone_active else 'off'})
            if island.mail_code:
                self.publish({'type': 'desktop_reply', 'text': island.caption.text()})
                self.publish({'type': 'desktop_mail_review', 'text': island.mail_code})
            if island.request_id and not island.request_id.startswith("access-"):
                self.publish({'type': 'permission_request', 'request_id': island.request_id, 'message': island.caption.text(),
                              'moves': getattr(island, 'cleanup_choices', None)})
            self.workflow_state()
            for event in getattr(island, 'recent_events', []):
                self.publish(event)
            self.show_offer()
            self.assist.show_offer()
        elif kind == "report" and self.connected:
            self.reports.request(data)
        elif kind == "assist" and self.connected:
            self.assist.request(data)
        elif kind == "day_plan" and self.connected:
            self.planning.request(data)
        elif kind == "review_memory" and self.connected:
            from brain.memory import ZenoMemory
            if island.busy or (self.controller and self.controller.busy):
                self.publish(dict(type="memory_review", error="Wait for the current request to finish."))
                return
            try:
                profile = ZenoMemory()
                items = profile.review(data)
                if self.controller and self.controller.engine:
                    self.controller.engine.brain.memory.long_term_data = profile.long_term_data
                self.publish(dict(type="memory_review", items=items, op=data.get("op", "list")))
            except (ValueError, OSError) as exc:
                self.publish(dict(type="memory_review", error=str(exc)))
        elif kind == 'today' and self.connected:
            if data.get("op") == "attach":
                from PySide6.QtWidgets import QFileDialog
                if not app_access.allowed("files"):
                    self.publish(dict(type="today", op="attach", error=app_access.denial("files")))
                    return
                path, _ = QFileDialog.getOpenFileName(island, "Attach task note", "", "Notes (*.txt *.md)")
                if not path:
                    self.publish(dict(type="today", op="attach", error="No changes made."))
                    return
                data["path"] = path
            self.today_worker.submit(data)
        elif kind in {'dry_run', 'run_reviewed'} and self.connected:
            from executor.desktop_data import routines
            from .workflows import expand_steps
            try:
                previous, self.reviewed = self.reviewed, None
                name = data["name"]
                saved = routines()[name]
                values = data.get("values", {})
                if not isinstance(values, dict) or saved != data["steps"]:
                    raise ValueError("Save the edited routine before reviewing it.")
                lines = expand_steps(saved, values)
                if kind == 'dry_run':
                    self.reviewed = (name, saved, lines)
                    self.publish(dict(type="routine_preview", lines=lines))
                elif previous != (name, saved, lines) or not self.controller or self.controller.busy:
                    raise ValueError("Wait for ZENO to be ready and review these steps again.")
                else:
                    self.controller.activate("run routine " + name, reviewed=(saved, lines))
                    self.publish(dict(type="routine_started"))
            except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
                self.publish(dict(type="workflow_error", text=str(exc)))
        elif kind in {'workflows', 'save_routine', 'delete_routine', 'screenshot_rule', 'finish_setup'}:
            from executor.desktop_data import database, set_setting
            from .workflows import save_routine
            try:
                if kind == 'save_routine':
                    save_routine(data.get('name'), data.get('steps'))
                    self.publish(dict(type="routine_saved", name=data["name"].lower()))
                elif kind == 'delete_routine':
                    with database() as db:
                        db.execute('DELETE FROM routines WHERE name=?', (data['name'],))
                elif kind == 'screenshot_rule':
                    if data.get('value') not in {'Desktop', 'Pictures', 'Leave on Desktop'}:
                        raise ValueError("Choose a screenshot destination.")
                    set_setting('screenshots', data['value'])
                elif kind == 'finish_setup':
                    set_setting('setup_seen', True)
                self.workflow_state()
            except (ValueError, KeyError, TypeError, OSError, sqlite3.Error) as exc:
                self.publish({'type': 'workflow_error', 'text': str(exc)})
        elif kind == 'command' and not island.busy:
            text = data.get('text')
            if isinstance(text, str) and text.strip() and len(text) <= 16000:
                if data.get('mode') == 'chat':
                    from brain.companion import conversation_text
                    if conversation_text(text) is None:
                        text = 'Chat: ' + text
                island.text_requested.emit(text.strip())
        elif kind == 'listen' and not island.busy:
            if data.get('mode') == 'chat':
                self.conversation_requested.emit()
            elif data.get('mode') == 'coding':
                folder = data.get('workspace')
                if isinstance(folder, str) and re.fullmatch(r'[A-Za-z]:[\\/][^"\r\n]+', folder.strip()):
                    self.coding_voice_requested.emit(folder.strip())
                else:
                    self.publish({'type': 'workflow_error', 'text': 'Choose a full project folder before speaking.'})
            elif data.get('mode') in (None, 'agent'):
                island.start_requested.emit()
        elif kind == 'abort':
            island.stop_requested.emit()
        elif kind == 'send_reviewed_draft' and data.get('code') == island.mail_code:
            island.submit_reviewed_draft()
        elif kind == 'permission_response':
            if (data.get('request_id') == island.request_id and not island.request_id.startswith("access-")
                    and isinstance(data.get('approved'), bool) and island.allow.isEnabled()):
                if data['approved'] and 'selected' in data:
                    if isinstance(data['selected'], list):
                        self.selected_approval.emit(island.request_id, True, data['selected'])
                else:
                    island.decide(data['approved'])
        elif kind == 'settings':
            island.settings_requested.emit()
        elif kind in {'get_desktop_settings', 'save_desktop_settings'}:
            self.settings_request.emit(raw)
        elif kind == 'shortcut_capture':
            self.capture_changed.emit(data.get('active') is True)
        elif kind in {'app_access', 'set_app_access'}:
            try:
                if kind == 'set_app_access':
                    app_access.set_choice(data.get('feature'), data.get('enabled'))
                    if not data['enabled'] and self.controller and self.controller.engine:
                        dialogue = getattr(self.controller.engine, "dialogue", None)
                        if dialogue and data["feature"] in {"input", "notepad", "files", "installed_apps", "calendar", "screen"}:
                            dialogue.clear()
                    self.planning.reset()
                    self.reports.reset()
                    self.assist.request({"op": "clear"})
                    if data.get('feature') == 'local_ai' and data.get('enabled'):
                        from brain.ollama_runtime import start_local_runtime
                        start_local_runtime()
                    self.publish({'type': 'app_access_saved', 'feature': data['feature'], 'enabled': data['enabled']})
                    return
                choices = app_access.choices()
                from awareness.accounts import token_path
                items = []
                for key, group, label, description in app_access.FEATURES:
                    provider = {'gmail_read': 'gmail', 'gmail_send': 'gmail', 'outlook': 'outlook', 'calendar': 'calendar'}.get(key)
                    account = ''
                    if provider:
                        command = f"python main.py --connect {provider}" + (" --gmail-compose" if key == "gmail_send" else "")
                        account = "Account saved." if token_path(provider).exists() else "Connect using " + command
                        if key == "gmail_send" and token_path(provider).exists():
                            from awareness.accounts import load_token, GMAIL_COMPOSE_SCOPE
                            try:
                                scopes = json.loads(load_token(provider)).get("scopes") or []
                                if GMAIL_COMPOSE_SCOPE not in scopes:
                                    account = "Sending requires " + command
                            except Exception:
                                # Includes unreadable Windows DPAPI tokens and older token formats.
                                account = "Reconnect using " + command
                    items.append({'key': key, 'group': group, 'label': label, 'description': description,
                                  'enabled': choices.get(key, False),
                                  'account': account})
                self.publish({'type': 'app_access', 'items': items})
            except (OSError, ValueError, TypeError):
                self.publish({'type': 'access_error', 'feature': data.get('feature'),
                              'message': 'Could not load or save App access settings.'})
        elif kind == 'quit':
            self.quit_requested.emit()
        elif kind == 'motion':
            island.reduced_motion = bool(data.get('reduced'))
        elif kind == 'get_telemetry':
            if not app_access.allowed("system"):
                self.publish({'type': 'telemetry', 'cpu': None, 'ram': None, 'battery': None})
                return
            battery = psutil.sensors_battery()
            self.publish({'type': 'telemetry', 'cpu': psutil.cpu_percent(),
                          'ram': psutil.virtual_memory().percent,
                          'battery': battery.percent if battery else None})


class DashboardWindow(QWebEngineView):
    """Explicitly opened dashboard; never controlled by island hover."""
    def __init__(self, island):
        super().__init__()
        self.island = island
        self.setWindowTitle(DASHBOARD_TITLE)
        self.resize(1200, 820)
        self.setMinimumSize(600, 480)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.bridge = DashboardBridge(island)
        self.bridge.setParent(self)
        self.profile = QWebEngineProfile(self)
        self.interceptor = LocalAssetsOnly(self.profile)
        self.profile.setUrlRequestInterceptor(self.interceptor)
        self.dashboard_page = DashboardPage(self.profile, self)
        self.setPage(self.dashboard_page)
        self.dashboard_page.setBackgroundColor(QColor('#040405'))
        self.dashboard_page.settings().setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)
        self.dashboard_page.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        self.dashboard_page.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        self.channel = QWebChannel(self.dashboard_page)
        self.channel.registerObject('zeno', self.bridge)
        self.dashboard_page.setWebChannel(self.channel)
        self.dashboard_page.setHtml(dashboard_html(intro=not island.reduced_motion),
                                    QUrl.fromLocalFile(str(ROOT / 'server/templates/index.html')))
        self.pending_preferences = False
        self.loadFinished.connect(self._loaded)
        self.escape = QShortcut(QKeySequence('Esc'), self)
        self.escape.activated.connect(island.stop_requested.emit)

    def _loaded(self, okay):
        if okay and self.pending_preferences:
            self.show_preferences()

    def show_preferences(self):
        self.pending_preferences = True
        self.dashboard_page.runJavaScript("if(typeof view === 'function') view('preferences');")

    def handle_event(self, kind, value):
        if kind == 'reusable':
            self.bridge.publish(dict(type="routine_capture", steps=json.loads(value)))
        elif kind == 'state':
            self.bridge.publish({'type': 'desktop_state', 'state': value})
        elif kind in {'transcript', 'reply', 'detail', 'draft', 'mail_review', 'service_error', 'microphone', 'level', 'step', 'outcome'}:
            self.bridge.publish({'type': 'desktop_' + kind, 'text': value})

    def set_approval(self, request_id, prompt):
        if request_id:
            self.bridge.publish({'type': 'permission_request', 'request_id': request_id,
                                 'message': prompt, 'risk_level': 'Review', 'moves': getattr(self.bridge.island, 'cleanup_choices', None)})
        else:
            self.bridge.publish({'type': 'desktop_clear_approval'})

    def closeEvent(self, event):
        self.bridge.reports.reset()
        self.bridge.publish(dict(type="routine_stop"))
        self.bridge.reviewed = None
        self.bridge.assist.request({"op": "clear"})
        self.bridge.capture_changed.emit(False)
        self.hide()
        event.ignore()

    def shutdown(self, finished):
        self.bridge.reports.reset()
        self.bridge.assist.reset()
        self.hide()
        # WebEngine needs its event loop while destroying the page and its profile.
        # Defer destruction until the Exit button's WebChannel callback returns.
        self.destroyed.connect(finished)
        self.dashboard_page.destroyed.connect(self.deleteLater)
        self.dashboard_page.deleteLater()
