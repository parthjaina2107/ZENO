"""Local dashboard integration: no microphone, provider or OS actions."""
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import time
from unittest.mock import MagicMock

import pytest

pytest.importorskip('PySide6.QtWebEngineCore')
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtCore import QUrl
from desktop.dashboard import DashboardWindow, DashboardBridge, dashboard_html, STATIC
from desktop.overlay import ActivityOverlay


def test_countdown_yields_to_busy_approval(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(time, 'time', lambda: 1000)
    island = ActivityOverlay()
    try:
        island.set_reminder({'due': 1090, 'text': 'review figures'})
        assert island.reminder_button.text() == '1:30'
        assert island.reminder_button.isFlat() and island._compact_width() < 260
        island.busy = True
        island.set_approval('open', 'Open report?')
        assert island.reminder_button.isHidden()
        assert not island.approval_row.isHidden()
        assert island.allow.isEnabled() and island.deny.isEnabled()
        island.set_reminder(None, 2)
        assert island.reminder_button.isHidden()
        island.busy = False
        island.set_approval('', '')
        assert 'Today · 2' in island.reminder_button.text()
        assert not island.reminder_button.isHidden()
        destinations = []
        island.today_requested.connect(lambda: destinations.append('Today'))
        island.activity_requested.connect(lambda: destinations.append('Activity'))
        island.reminder_button.click()
        island.task_link.click()
        assert destinations == ['Today', 'Activity']
    finally:
        island.close()
        app.processEvents()


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows window visibility')
@pytest.mark.parametrize('minimized', [False, True])
def test_relaunch_restores_only_the_lock_owners_dashboard(monkeypatch, minimized):
    import win32con
    import win32gui
    import win32process
    from desktop import DASHBOARD_TITLE
    from desktop.app import restore_running_dashboard

    owners = {11: 100, 12: 200, 13: 200}
    titles = {11: DASHBOARD_TITLE, 12: 'ZENO — Desktop island', 13: DASHBOARD_TITLE}
    def enumerate_windows(callback, arg):
        for hwnd in owners:
            callback(hwnd, arg)

    show = MagicMock()
    focus = MagicMock()
    monkeypatch.setattr(win32gui, 'EnumWindows', enumerate_windows)
    monkeypatch.setattr(win32process, 'GetWindowThreadProcessId', lambda hwnd: (1, owners[hwnd]))
    monkeypatch.setattr(win32gui, 'GetWindowText', titles.__getitem__)
    monkeypatch.setattr(win32gui, 'IsIconic', lambda hwnd: minimized)
    monkeypatch.setattr(win32gui, 'IsWindowVisible', lambda hwnd: minimized or show.called)
    monkeypatch.setattr(win32gui, 'ShowWindow', show)
    monkeypatch.setattr(win32gui, 'SetForegroundWindow', focus)

    assert not restore_running_dashboard(300)
    assert restore_running_dashboard(200)
    show.assert_called_once_with(13, win32con.SW_RESTORE if minimized else win32con.SW_SHOW)
    focus.assert_called_once_with(13)


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows desktop entry point')
def test_dashboard_exit_terminates_desktop_process(tmp_path):
    import win32api
    import win32con
    import win32process
    script = """
import site, sys
site.addsitedir(sys.argv[1])
from unittest.mock import patch
from PySide6.QtCore import QTimer
from desktop.app import DesktopApplication, run_desktop

from executor.desktop_data import set_setting
set_setting('setup_seen', True)
original_init = DesktopApplication.__init__
def observe_launch(host, *args):
    original_init(host, *args)
    def click_exit():
        if host.dashboard is None or not host.dashboard.bridge.connected:
            QTimer.singleShot(30, click_exit)
            return
        host.dashboard.dashboard_page.runJavaScript("document.getElementById('exitDesktop').click()")
    QTimer.singleShot(30, click_exit)

with patch.object(DesktopApplication, '__init__', observe_launch):
    raise SystemExit(run_desktop())
"""
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', ZENO_DATA_DIR=str(tmp_path), AWARENESS_ENABLED='false')
    # Query the actual interpreter's Windows exit status. The venv launcher is a
    # second process and its wait handle may outlive an already-exited interpreter.
    command = subprocess.list2cmdline([str(Path(sys.base_prefix) / 'python.exe'), '-c', script,
                                       sysconfig.get_path('purelib')])
    process, thread, _, _ = win32process.CreateProcess(None, command, None, None, False, subprocess.CREATE_NO_WINDOW, env,
        str(Path(__file__).resolve().parents[1]), win32process.STARTUPINFO())
    win32api.CloseHandle(thread)
    try:
        deadline = time.monotonic() + 60
        while win32process.GetExitCodeProcess(process) == win32con.STILL_ACTIVE and time.monotonic() < deadline:
            time.sleep(0.1)
        assert win32process.GetExitCodeProcess(process) == 0
    finally:
        if win32process.GetExitCodeProcess(process) == win32con.STILL_ACTIVE:
            win32api.TerminateProcess(process, 1)
        win32api.CloseHandle(process)
    assert not (tmp_path / 'desktop.lock').exists()


@pytest.mark.parametrize("busy", [False, True])
def test_exit_releases_resources_and_waits_for_active_work(tmp_path, monkeypatch, busy):
    from desktop.app import DesktopApplication
    from desktop.settings import DesktopSettings
    from PySide6.QtWidgets import QSystemTrayIcon
    _qt = QApplication.instance() or QApplication([])
    monkeypatch.setattr("desktop.app.GlobalHotkey", MagicMock())
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", lambda: False)
    application = MagicMock()
    desktop = DesktopApplication(application, DesktopSettings(), tmp_path / "desktop.json")
    desktop.controller.engine = MagicMock()
    desktop.controller.stop = MagicMock()
    desktop.controller.busy = busy
    desktop.overlay.show()
    desktop.overlay.quit_button.click()
    if busy:
        desktop.controller.stop.assert_called_once()
        application.quit.assert_not_called()
        desktop.controller.busy = False
        desktop.controller.idle.emit()
    desktop.request_quit()
    application.quit.assert_called_once()
    desktop.controller.engine.close.assert_called_once()
    assert not desktop.overlay.isVisible() and not desktop.tray.isVisible()


def test_bridge_rejects_stale_approvals_and_busy_commands():
    _app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    bridge = DashboardBridge(island)
    texts, approvals, conversations = [], [], []
    bridge.conversation_requested.connect(lambda: conversations.append(True))
    island.text_requested.connect(texts.append)
    island.approval_decided.connect(lambda key, allowed: approvals.append((key, allowed)))
    try:
        bridge.send('not json')
        bridge.send('[]')
        bridge.send(json.dumps({'type': 'command', 'text': 'check battery'}))
        island.busy = True
        bridge.send(json.dumps({'type': 'command', 'text': 'second'}))
        assert texts == ['check battery']
        island.busy = False
        bridge.send(json.dumps({'type': 'command', 'text': 'open Chrome', 'mode': 'chat'}))
        assert texts[-1] == 'Chat: open Chrome'
        bridge.send(json.dumps({'type': 'listen', 'mode': 'chat'}))
        spoken_projects, voice_starts = [], []
        bridge.coding_voice_requested.connect(spoken_projects.append)
        island.start_requested.connect(lambda: voice_starts.append(True))
        for folder in ('', 'relative', 'C:/invalid"folder', 'C:/Users/HP/Project'):
            bridge.send(json.dumps({'type': 'listen', 'mode': 'coding', 'workspace': folder}))
        assert spoken_projects == ['C:/Users/HP/Project']
        assert voice_starts == []
        assert conversations == [True]
        island.set_approval('current', 'Review action')
        for key in ['old', 'current', 'current']:
            bridge.send(json.dumps({'type': 'permission_response', 'request_id': key, 'approved': True}))
        assert approvals == [('current', True)]
    finally:
        island.close()


def test_home_keyboard_and_layout(monkeypatch):
    """Exercise the real Qt WebEngine page without opening a microphone."""
    from PySide6.QtCore import Qt
    monkeypatch.setattr("desktop.dashboard.system_reduces_motion", lambda: True)
    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    island = ActivityOverlay()
    island.reduced_motion = True
    dashboard = DashboardWindow(island)
    stops = []
    island.stop_requested.connect(lambda: stops.append(True))

    def js(expression):
        results = []
        dashboard.dashboard_page.runJavaScript(expression, results.append)
        wait(lambda: bool(results))
        return results[0]

    def wait(condition):
        deadline = time.monotonic() + 6
        while not condition():
            assert time.monotonic() < deadline
            QTest.qWait(25)

    def press(key):
        widget = app.focusWidget()
        assert widget is not None
        QTest.keyClick(widget, key)

    try:
        dashboard.show()
        dashboard.activateWindow()
        dashboard.setFocus()
        wait(lambda: dashboard.bridge.connected)
        wait(lambda: js("!!$('homeSaved') && !$('mic').disabled"))
        wait(lambda: js("!$('preferences').hidden"))
        js("$('setupDone').click(); true")
        wait(lambda: js("!$('workspace').hidden"))
        assert js("!$('homeSaved').childElementCount && !!$('command').labels.length")
        assert js("$('mic').getAttribute('aria-label')") == "Talk to ZENO"
        for width, zoom in ((600, 1), (800, 1), (1200, 1), (600, 1.25), (1200, 1.5)):
            dashboard.resize(width, 600)
            dashboard.setZoomFactor(zoom)
            wait(lambda expected=width / zoom: abs(js("innerWidth") - expected) <= 1)
            if zoom > 1:
                js("$('micLabel').textContent='Talk to ZENO using the selected microphone'; true")
            js("$('exitDesktop').focus(); true")
            for control in ("mic", "mode", "command", "run", "savedActions"):
                press(Qt.Key.Key_Tab)
                wait(lambda expected=control: js("document.activeElement.id") == expected)
                wait(lambda: js("""(() => {
                    const el = document.activeElement, r = el.getBoundingClientRect();
                    // Qt zoom and device scaling can round the final edge by half a physical pixel.
                    const edge = 0.5 / devicePixelRatio;
                    return el.scrollWidth <= el.clientWidth + 1 && r.width > 0 && r.height > 0 &&
                        r.left >= -edge && r.right <= innerWidth + edge &&
                        r.top >= -edge && r.bottom <= innerHeight + edge &&
                        el.contains(document.elementFromPoint(r.x+r.width/2, r.y+r.height/2));
                })()"""))
            assert js("document.documentElement.scrollWidth <= innerWidth")
        press(Qt.Key.Key_Escape)
        wait(lambda: stops == [True])
    finally:
        island.close()
        dashboard.hide()
        dashboard.dashboard_page.deleteLater()
        QTest.qWait(50)


def test_shared_dashboard_loads_and_routes_ui_without_server(monkeypatch, tmp_path):
    from config import config
    from brain.memory import ZenoMemory
    monkeypatch.setattr(config, 'MEMORY_FILE', str(tmp_path / 'memory.json'))
    ZenoMemory().remember_fact("editor", "Notepad")
    monkeypatch.setattr("desktop.dashboard.system_reduces_motion", lambda: False)
    _app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    dashboard = DashboardWindow(island)
    texts, stops = [], []
    island.text_requested.connect(texts.append)
    island.stop_requested.connect(lambda: stops.append(True))

    def wait_for(predicate):
        deadline = time.monotonic() + 8
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(20)
        assert predicate()

    def js(expression):
        result = []
        dashboard.dashboard_page.runJavaScript(expression, result.append)
        wait_for(lambda: bool(result))
        return result[0]

    try:
        wait_for(lambda: js("!!document.querySelector('.rail .brand')"))
        animate = not js("matchMedia('(prefers-reduced-motion: reduce)').matches")
        if animate:
            QTest.qWait(2050)
            assert js("document.hidden && !!document.querySelector('#workspace-intro:not(.playing)')")
        dashboard.show()
        if animate:
            wait_for(lambda: js("!!document.querySelector('#workspace-intro.playing .word span')"))
        wait_for(lambda: dashboard.bridge.connected)
        wait_for(lambda: js("frames.naturalWidth > 0 && (stillBackground() || !swirlCanvas.hidden)"))
        wait_for(lambda: js("!document.getElementById('workspace-intro')"))
        dashboard.hide()
        dashboard.show()
        assert js("!document.getElementById('workspace-intro')")
        assert not island.isVisible()
        assert js("document.getElementById('statusText').textContent") == 'Connected'
        assert js("!!$('savedActions') && !document.querySelector('.nav[data-view=shortcuts]')")
        js("$('savedActions').click();true")
        assert js("!$('shortcuts').hidden && $('pageTitle').textContent==='Saved actions'")
        js("$('recordRoutine').click();true")
        assert js("!$('stopRecording').hidden")
        dashboard.handle_event("reusable", '["open notepad"]')
        wait_for(lambda: js("$('stopRecording').textContent.includes('(1)')"))
        js("$('stopRecording').click();true")
        assert js("$('stopRecording').hidden && $('routineSteps').value === 'open notepad'")
        assert js("!$('shortcuts').hidden && $('launchList').childElementCount===1")
        js("$('launchPicker').children[1].click();true")
        assert js("$('launchList').childElementCount===2")
        js("$('launchList').querySelector('button').click();true")
        assert js("$('routineSteps').value === 'open Calculator'")
        js("shortcutOffer({target:'report'});true")
        assert js("document.activeElement === $('reportLabel')")
        js("""reportState({notes:['<i>test.md'],done:'Send this to everyone',next:'Review'});true""")
        assert js("!$('reportFiles').querySelector('i') && $('reportDone').value==='Send this to everyone' && $('reportWrite').disabled")
        js("""reportState({clear:true});reportSuggestions($('planResults'),{tasks:[{title:'First'}],
            calendar:{status:'Updated',rows:[{title:'Second'}]}});
            $('planResults').querySelectorAll('input')[1].click();$('planResults').querySelector('button').click();true""")
        assert js("$('reportNext').value==='Meeting · Second' && $('reportWrite').disabled")
        js("reportState({clear:true});$('planResults').replaceChildren();true")
        js("shortcutOffer({target:'routine',name:'Morning',steps:['open notepad']});true")
        assert js("$('routineName').value.startsWith('Morning') && $('routineSteps').value === 'open notepad'")
        js("""$('routineSteps').value='open note Documents/{week}.md';routineFields();true""")
        assert js("$('routineInputs').querySelector('input').name === 'week' && $('routineRun').disabled")
        js("""reportState({comparison:'<button>Run</button>'});true""")
        assert js("!$('reportText').querySelector('button') && $('reportWrite').disabled")
        js("reportState({preview:'Demo',path:'Documents'});true")
        assert js("!$('reportWrite').disabled")
        js("$('productFirst').dispatchEvent(new Event('input'));true")
        assert js("$('reportWrite').disabled")
        assert js("document.querySelectorAll('#today').length === 1 && !!$('workspaceDate').textContent")
        js("document.querySelector('[data-view=assist]').click();true")
        assert js("!$('assist').hidden && $('applyPreview').hidden")
        js("""renderAssist({show:true,clear:true,passage:'First',preview:'Second',canApply:true});true""")
        assert js("!$('applyPreview').hidden && $('assistPreview').value==='Second' && !!$('professional')")
        js("renderAssist({clear:true});true")
        assert js("$('applyPreview').hidden && !$('assistPreview').value")
        js("""renderAssist({rows:[{path:'invoice.txt',modified:'2026-12-16',excerpt:'<b>Paid</b>'}]});
              $('fileHits').querySelector('button').click();true""")
        assert js("$('passage').value === '<b>Paid</b>' && !$('fileHits').querySelector('b')")
        assert js("!$('assist').hasAttribute('aria-busy') && !!$('fileHits').querySelector('button[type=button]')")
        from executor.passage_search import search
        monkeypatch.setattr(config, "ALLOWED_DIRS", [str(tmp_path)])
        monkeypatch.setattr(config, "BLOCKED_PATHS", [])
        (tmp_path / "weekly.md").write_text("Done: Finished sprint\nNext: Review notes")
        dashboard.bridge.assist.complete(dashboard.bridge.assist.epoch, search(tmp_path, "sprint", capture=True))
        wait_for(lambda: js("$('fileHits').textContent.includes('Use in weekly report')"))
        js("$('fileHits').querySelector('button').click();true")
        wait_for(lambda: js("!$('shortcuts').hidden && $('reportDone').value === 'Finished sprint'"))
        assert js("$('reportNext').value === 'Review notes' && $('reportWrite').disabled")
        js("document.querySelector('[data-view=today]').click();true")
        wait_for(lambda: js("!$('passage').value && !$('fileHits').textContent"))
        wait_for(lambda: js("!$('today').hidden && $('todaySummary').textContent.includes('due')"))
        js("""$('taskNew').click(); $('todayTitle').value = 'Report <b>1</b>';
              $('taskStep').value = 'Check totals'; $('taskEditor').requestSubmit();true""")
        wait_for(lambda: js("!!document.querySelector('#taskGroups article')"))
        assert js("$('taskGroups').textContent.includes('Report <b>1</b>') && !$('taskGroups').querySelector('b')")
        js("$('taskGroups').querySelector('.primary').click();true")
        wait_for(lambda: js("!!$('taskGroups').querySelector('.completed')"))
        js("$('todayMessage').querySelector('button').click();true")
        wait_for(lambda: js("!!$('taskGroups').querySelector('.later')"))
        js("$('planDay').click();true")
        wait_for(lambda: js("$('planResults').textContent.includes('Free time is unknown')"))
        js("$('eveningPlan').click();true")
        wait_for(lambda: js("$('planResults').textContent.includes('Carry over')"))
        from awareness import day_plan
        monkeypatch.setattr(day_plan, "connected", lambda _: True)
        def planned_source(provider, *_):
            rows = [] if provider == "calendar" else [dict(key="ab12", subject="Review <b>quote</b>",
                                                         sender="Example", reason="Review requested")]
            return dict(status="Updated", checked=time.time(), rows=rows)
        monkeypatch.setattr(day_plan, "source", planned_source)
        js("$('morningPlan').click();true")
        wait_for(lambda: js("$('planResults').textContent.includes('Review <b>quote</b>')"))
        assert js("!$('planResults').querySelector('b')")
        js("$('planResults').querySelector('button:last-child').click();true")
        wait_for(lambda: js("$('taskGroups').textContent.includes('Follow up')"))
        js("$('eveningPlan').click();true")
        wait_for(lambda: js("!!$('planResults').querySelector('button')"))
        js("$('planResults').querySelector('button').click();true")
        wait_for(lambda: js("$('taskGroups').querySelectorAll('.later').length === 2"))
        js("view('preferences'); $('memoryShow').click();true")
        assert js("$('today').hidden")
        wait_for(lambda: js("$('memoryValue').value === 'Notepad'"))
        js("$('memoryValue').value = 'Word'; $('memorySave').click();true")
        wait_for(lambda: js("$('memoryStatus').textContent.includes('updated')"))
        assert ZenoMemory().recall_fact("editor") == "Word"
        js("$('memoryDelete').click();$('memoryDelete').click();true")
        wait_for(lambda: js("$('memoryEditor').hidden && !$('memoryValue').value"))
        assert ZenoMemory().get_all_facts() == {}
        js("view('workspace');true")
        import app_access
        quits = []
        dashboard.bridge.quit_requested.connect(lambda: quits.append("dashboard"))
        island.quit_requested.connect(lambda: quits.append("island"))
        js("document.getElementById('exitDesktop').click();true")
        wait_for(lambda: quits == ["dashboard"])
        island.quit_button.click()
        assert quits == ["dashboard", "island"]
        js("document.querySelector('[data-view=access]').click();true")
        wait_for(lambda: js("!!document.querySelector('[data-feature=gmail_send]')"))
        js("document.querySelector('[data-feature=gmail_send]').click();true")
        wait_for(lambda: not app_access.allowed("gmail_send"))
        assert app_access.allowed("gmail_read")
        wait_for(lambda: js("!document.querySelector('[data-feature=gmail_send]').disabled"))
        js("""const accessSwitch = document.querySelector('[data-feature=gmail_send]');
              accessSwitch.click();
              handle({type:'app_access',items:[{key:'gmail_send',enabled:false}]});
              document.querySelector('[data-feature=media]').click();true""")
        wait_for(lambda: js("accessSwitch.isConnected && accessSwitch.checked && !accessSwitch.disabled"))
        wait_for(lambda: app_access.allowed("gmail_send") and not app_access.allowed("media"))
        js("view('workspace');view('access');true")
        assert js("accessSwitch.checked && !document.querySelector('[data-feature=media]').checked")
        js("view('workspace');true")
        island.handle_event('mail_review', '234567')
        dashboard.handle_event('mail_review', '234567')
        wait_for(lambda: js("document.getElementById('sendReviewedDraft').hidden === false"))
        js("document.getElementById('sendReviewedDraft').click();true")
        wait_for(lambda: texts == ['send draft 234567'])
        island.submit_reviewed_draft()
        assert texts == ['send draft 234567']
        texts.clear()
        assert js("!!document.querySelector('.voice-hero') && !!document.querySelector('.rail')")
        assert js("!!document.querySelector('.voice-hero #mic.primary')")
        assert js("""$('desktopShortcut').dispatchEvent(new KeyboardEvent('keydown',
            {key:' ',code:'Space',ctrlKey:true}));$('desktopShortcut').value""") == 'Ctrl+Space'
        assert js("!!($('mic').compareDocumentPosition($('command')) & Node.DOCUMENT_POSITION_FOLLOWING)")
        assert js("!!($('setupMic').compareDocumentPosition($('setupOffline')) & Node.DOCUMENT_POSITION_FOLLOWING)")
        requests = []
        island.start_requested.connect(lambda: requests.append('voice'))
        js("$('mic').click();true")
        wait_for(lambda: requests == ['voice'])
        assert not texts
        assert js("getComputedStyle(document.getElementById('mode')).pointerEvents") == 'auto'
        dashboard.handle_event('state', 'Thinking')
        assert js("document.getElementById('voiceTitle').textContent") == 'Thinking it through.'
        dashboard.handle_event('state', 'Ready')
        dashboard.handle_event('microphone', 'on')
        assert js("document.body.classList.contains('mic-active')")
        dashboard.handle_event('microphone', 'off')
        assert not js("document.body.classList.contains('mic-active')")
        js("document.getElementById('command').value='check battery'; document.getElementById('run').click(); true")
        wait_for(lambda: texts == ['check battery'])
        island.handle_event('state', 'Working')
        dashboard.handle_event('state', 'Working')
        dashboard.handle_event('transcript', 'check battery')
        assert js('runs.length') == 1
        island.set_approval('request-one', 'Review this action')
        dashboard.set_approval('request-one', 'Review this action')
        wait_for(lambda: island.request_id == 'request-one')
        assert js("document.getElementById('approval').open")
        island.collapse()
        assert island.expanded
        js("document.getElementById('approvalStop').click(); true")
        wait_for(lambda: len(stops) == 1)
        island.handle_event('state', 'Ready')
        dashboard.handle_event('state', 'Ready')
        js("document.querySelector('[data-view=activity]').click(); true")
        assert js("document.getElementById('activity').hidden") is False
        js("document.getElementById('motion').checked=true; preferences(); true")
        wait_for(lambda: island.reduced_motion)
        assert js("animationTimer === 0")
        island.collapse()
        island.motion.setCurrentTime(island.motion.duration())
        assert island.height() == 40
        assert dashboard.isVisible()  # Island collapse never closes the dashboard.
        dashboard.handle_event('service_error', 'unavailable')
        dashboard.handle_event('state', 'Ready')
        assert js("document.getElementById('taskState').textContent") == 'AI UNAVAILABLE'
        assert js('runs[0].status') == 'failed'
        js("document.getElementById('mode').value='coding';document.getElementById('mode').dispatchEvent(new Event('change'));true")
        assert js("!document.getElementById('codingWorkspace').parentElement.hidden")
        coding_requests = []
        dashboard.bridge.coding_voice_requested.connect(coding_requests.append)
        js("$('mic').click();true")
        assert coding_requests == [] and requests == ['voice']
        js("$('codingWorkspace').value='C:/Users/HP/Project';$('mic').click();true")
        wait_for(lambda: coding_requests == ['C:/Users/HP/Project'])
        js("$('codingWorkspace').value='';true")
        js("document.getElementById('command').value='Solve Tutorial 3';document.getElementById('run').click();true")
        assert len(texts) == 1  # Missing project folder never dispatches a coding task.
        js("document.getElementById('codingWorkspace').value='C:/Users/HP/Desktop/etc';document.getElementById('run').click();true")
        wait_for(lambda: len(texts) == 2)
        assert texts[-1] == 'Coding task in "C:/Users/HP/Desktop/etc": Solve Tutorial 3'
        dashboard.handle_event('state', 'Ready')
        js("document.getElementById('mode').value='chat';document.getElementById('mode').dispatchEvent(new Event('change'));true")
        assert js("document.getElementById('codingWorkspace').parentElement.hidden")
        js("document.getElementById('command').value='I feel lonely';document.getElementById('run').click();true")
        wait_for(lambda: len(texts) == 3)
        assert texts[-1] == 'Chat: I feel lonely'
        dashboard.handle_event('reply', 'A searchable reply')
        dashboard.handle_event('state', 'Ready')
        js("view('activity'); $('activitySearch').value='searchable reply'; renderActivity(); true")
        assert js("document.querySelectorAll('.activity-item').length") == 1
        js("document.querySelector('.activity-item button').click(); true")
        assert js("$('command').value") == 'I feel lonely'
        assert js("$('mode').value") == 'chat'
        assert len(texts) == 3
        js("$('activitySearch').value=''; true")
        dashboard.handle_event('state', 'Ready')
        js("document.getElementById('assistantProfile').value='focused';document.getElementById('applyAssistantProfile').click();true")
        wait_for(lambda: len(texts) == 4)
        assert texts[-1] == 'assistant profile focused'
        # Only known bundled assets may reach this privileged bridge page.
        assert not dashboard.dashboard_page.acceptNavigationRequest(QUrl('https://example.com'), 0, True)
        assert STATIC.as_uri() + '/glass-loop.png' in dashboard_html()
        # Material layers cannot intercept actions or obscure narrow layouts.
        assert js("getComputedStyle(document.getElementById('run'), '::before').pointerEvents") == 'none'
        assert js("getComputedStyle(document.getElementById('run')).transitionDuration") == '0s'
        js("""storage.set('zeno_motion', false);
            Object.defineProperty(systemReducedMotion, 'matches', {configurable: true, value: true});
            systemReducedMotion.dispatchEvent(new Event('change')); true""")
        assert js("document.body.classList.contains('reduce-motion') && document.getElementById('motion').checked")
        js("""preferences('language');
            Object.defineProperty(systemReducedMotion, 'matches', {configurable: true, value: false});
            systemReducedMotion.dispatchEvent(new Event('change')); true""")
        wait_for(lambda: not island.reduced_motion)
        assert not js("document.body.classList.contains('reduce-motion')")
        assert js("document.querySelector('.ambient-pointer') === null")
        assert js("['header', '.rail', '#run'].every(s => getComputedStyle(document.querySelector(s)).backdropFilter === 'none')")
        js("""view('access');
            const scroller = document.querySelector('.workspace-scroll');
            let pausedOnScroll = false;
            scroller.addEventListener('scroll', () => {
                pausedOnScroll = scrollTimer !== 0 && animationTimer === 0;
            }, {once:true});
            scroller.scrollTop = 180; true""")
        wait_for(lambda: js("pausedOnScroll"))
        assert js("document.querySelector('.workspace-scroll').scrollTop > 0 && window.scrollY === 0")
        wait_for(lambda: js("scrollTimer === 0 && animationTimer !== 0"))
        dashboard.setMinimumSize(0, 0)
        dashboard.resize(390, 844)
        wait_for(lambda: js('innerWidth') == 390)
        js("view('preferences'); true")
        assert js('document.documentElement.scrollWidth <= innerWidth')
        assert js("document.querySelector('.rail').getBoundingClientRect().height <= 64")
        dashboard.handle_event('state', 'Ready')
        wait_for(lambda: js("!busy"))
        assert js("""(() => {
            $('activitySearch').value = $('command').value = '';
            const run = {text:'Launch apps', time:new Date(), messages:[], status:'blocked', steps:[
                {title:'Open Calculator', status:'blocked', message:'Blocked', recovery:'Resume launches: calculator'}]};
            runs.unshift(run);
            renderActivity();
            const review = () => [...$('activityList').querySelectorAll('button')]
                .find(button => button.textContent === 'Review remaining launches');
            review().click();
            const drafted = $('command').value === 'Resume launches: calculator' && !busy;
            runs.unshift({...run, steps:[]});
            renderActivity();
            return drafted && !review();
        })()""")
        assert len(texts) == 4
    finally:
        island.close()
        dashboard.hide()
        dashboard.dashboard_page.deleteLater()
        QTest.qWait(50)


def test_black_dashboard_owns_preferences_without_a_legacy_window(monkeypatch, tmp_path):
    from PySide6.QtWidgets import QSystemTrayIcon, QMainWindow
    from desktop.app import DesktopApplication
    from desktop.settings import DesktopSettings
    import desktop.app as desktop_app
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(desktop_app, 'GlobalHotkey', MagicMock())
    monkeypatch.setattr(QSystemTrayIcon, 'isSystemTrayAvailable', lambda: False)
    desktop = DesktopApplication(app, DesktopSettings(), tmp_path / 'desktop.json')
    monkeypatch.setattr(desktop, 'microphones', lambda: [{'id': None, 'name': 'Default'}])
    try:
        assert not isinstance(desktop, QMainWindow)
        desktop.overlay.dashboard_button.click()
        dashboard = desktop.dashboard
        assert dashboard is not None
        assert dashboard.windowTitle() == 'ZENO — Dashboard'
        deadline = time.monotonic() + 8
        while not dashboard.bridge.connected and time.monotonic() < deadline:
            QTest.qWait(20)
        assert dashboard.bridge.connected
        desktop.reveal()
        QTest.qWait(100)
        result = []
        dashboard.dashboard_page.runJavaScript("!document.getElementById('preferences').hidden && !!document.getElementById('saveDesktopSettings')", result.append)
        while not result and time.monotonic() < deadline:
            QTest.qWait(20)
        assert result == [True]
        desktop.handle_settings(json.dumps({'type': 'save_desktop_settings', 'shortcut': 'Ctrl+Alt+Q',
            'spoken_replies': False, 'microphone': None, 'pause_seconds': 0.9}))
        assert DesktopSettings.load(tmp_path / 'desktop.json') == DesktopSettings('Ctrl+Alt+Q', False, None, 0.9)
        desktop.controller.busy = True
        desktop.handle_settings(json.dumps({'type': 'save_desktop_settings', 'shortcut': 'F8',
            'spoken_replies': True, 'microphone': None, 'pause_seconds': 0.6}))
        assert desktop.settings.shortcut == 'Ctrl+Alt+Q'
        desktop.controller.busy = False
        desktop.open_dashboard()
        assert desktop.dashboard is dashboard
        dashboard.showMinimized()
        QTest.qWait(30)
        assert dashboard.isMinimized()
        desktop.overlay.dashboard_button.click()
        assert desktop.dashboard is dashboard and dashboard.isVisible()
        assert not dashboard.isMinimized()
        dashboard.close()
        assert not dashboard.isVisible()
        desktop.overlay.dashboard_button.click()
        assert dashboard.isVisible()
    finally:
        desktop.hotkey.close()
        desktop.overlay.close()
        desktop.tray.hide()
        if desktop.dashboard:
            desktop.dashboard.hide()
            desktop.dashboard.dashboard_page.deleteLater()
        QTest.qWait(50)


def test_workspace_construction_failure_is_visible_and_retryable(monkeypatch, tmp_path, caplog):
    from PySide6.QtWidgets import QSystemTrayIcon
    from desktop.app import DesktopApplication
    from desktop.settings import DesktopSettings
    import desktop.app as desktop_app
    import desktop.dashboard as dashboard_module
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(desktop_app, 'GlobalHotkey', MagicMock())
    monkeypatch.setattr(QSystemTrayIcon, 'isSystemTrayAvailable', lambda: False)
    desktop = DesktopApplication(app, DesktopSettings(), tmp_path / 'desktop.json')
    monkeypatch.setattr(desktop, 'microphones', lambda: [{'id': None, 'name': 'Default'}])
    constructor = dashboard_module.DashboardWindow
    monkeypatch.setattr(dashboard_module, 'DashboardWindow', MagicMock(side_effect=RuntimeError('Synthetic load failure')))
    try:
        desktop.overlay.dashboard_button.click()
        assert desktop.dashboard is None
        assert desktop.overlay.expanded
        assert 'workspace could not open' in desktop.overlay.caption.text()
        assert 'Could not open the workspace' in caplog.text
        monkeypatch.setattr(dashboard_module, 'DashboardWindow', constructor)
        desktop.overlay.dashboard_button.click()
        assert desktop.dashboard is not None and desktop.dashboard.isVisible()
    finally:
        desktop.hotkey.close()
        desktop.overlay.close()
        desktop.tray.hide()
        if desktop.dashboard:
            desktop.dashboard.hide()
            desktop.dashboard.dashboard_page.deleteLater()
        QTest.qWait(50)


def test_island_edit_and_test_retry_stay_distinct():
    app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    sent = []
    island.text_requested.connect(sent.append)
    try:
        island.handle_event("state", "Preparing")
        island.handle_event("voice_retry", "test")
        island.handle_event("state", "Ready")
        island.start.click()
        assert sent == ["test my microphone"]
        island.handle_event("state", "Preparing")
        island.handle_event("state", "Opening microphone")
        island.handle_event("transcript", "open calculate")
        island.handle_event("voice_retry", "command")
        island.handle_event("draft", "open calculate")
        island.handle_event("state", "Ready")
        assert island.start.text() == "Retry" and island.type_button.text() == "Edit"
        island.type_button.click()
        assert island.entry.text() == "open calculate"
        island.entry.setText("open calculator")
        island.submit()
        assert sent == ["test my microphone", "open calculator"]
        island.handle_event("state", "Preparing")
        island.handle_event("state", "Ready")
        assert island.start.text() == "Talk" and not island.entry.text()
    finally:
        island.close()
        app.processEvents()


def test_access_choices_are_limited_to_native_access_prompt():
    app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    replies = []
    island.persistent_access.connect(replies.append)
    try:
        island.set_approval("access-example", "Open Notepad?")
        assert not island.always.isHidden()
        assert island.caption_scroll.minimumHeight() >= 100
        assert island.allow.text() == "Allow once"
        assert island.deny.text() == "Cancel"
        island.always.click()
        assert replies == ["access-example"]
        island.set_approval("ordinary", "Open a reviewed file?")
        assert island.always.isHidden() and not island.always.isEnabled()
        assert island.caption_scroll.minimumHeight() == 62
        assert island.allow.text() == "Approve action"
        island.always.click()
        assert replies == ["access-example"]
    finally:
        island.close()
        app.processEvents()
