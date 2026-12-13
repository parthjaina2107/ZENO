"""Simulate a Windows hotkey without launching a real command or using audio."""
import ctypes
from ctypes import wintypes
import os
import subprocess
import sys
from unittest.mock import MagicMock

import pytest

pytest.importorskip("PySide6")
from desktop import standby
from desktop.hotkey import GlobalHotkey
from desktop.settings import DesktopSettings


def test_shortcut_launch_handoff_and_disable(monkeypatch, tmp_path):
    monkeypatch.setattr(standby.config, 'DATA_DIR', tmp_path)
    settings = tmp_path / 'desktop.json'
    DesktopSettings('Ctrl+Space').save(settings)
    api = MagicMock()
    launch = MagicMock()
    launch.return_value.poll.return_value = None
    monkeypatch.setattr(standby, 'GlobalHotkey', lambda app, cb: GlobalHotkey(app, cb, api))
    for name in ('QMenu', 'QTimer', 'QSystemTrayIcon', 'QLockFile'):
        monkeypatch.setattr(standby, name, MagicMock())
    standby.QLockFile.return_value.getLockInfo.return_value = (0, '', '')
    monkeypatch.setattr(subprocess, 'Popen', launch)
    monkeypatch.setattr(subprocess, 'CREATE_NO_WINDOW', 0, raising=False)
    helper = standby.Standby(MagicMock())
    launch.assert_not_called()
    api.RegisterHotKey.assert_called_once_with(None, 0x5A01, 0x4002, 32)
    msg = wintypes.MSG(message=0x312, wParam=0x5A01)
    assert helper.hotkey.nativeEventFilter(b'windows_dispatcher_MSG', ctypes.addressof(msg))[0]
    helper.launch()
    helper.sync()
    assert launch.call_count == 1
    assert launch.call_args.args[0][-2:] == ['--desktop', '--listen']
    assert not helper.hotkey.binding
    helper.desktop.getLockInfo.return_value = (os.getpid(), '', '')
    helper.sync()
    assert not helper.hotkey.binding
    helper.desktop.getLockInfo.return_value = (0, '', '')
    helper.sync()
    assert helper.hotkey.binding == 'Ctrl+Space'
    DesktopSettings('').save(settings)
    helper.sync()
    assert not helper.hotkey.binding


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows desktop')
def test_native_message_reaches_qt_once():
    # Post to this test's private event loop. No keyboard input or global binding.
    code = """
import ctypes
from unittest.mock import MagicMock
from PySide6.QtCore import QCoreApplication, QTimer
from desktop.hotkey import GlobalHotkey
app = QCoreApplication([])
seen = []
def hit():
    seen.append(True)
    app.quit()
key = GlobalHotkey(app, hit, api=MagicMock())
key.register('Ctrl+Space')
def post():
    thread = ctypes.windll.kernel32.GetCurrentThreadId()
    ctypes.windll.user32.PostThreadMessageW(thread, 0x312, key.active_id, 0x200002)
QTimer.singleShot(0, post)
QTimer.singleShot(2000, app.quit)
app.exec()
key.close()
assert seen == [True]
"""
    subprocess.run([sys.executable, '-c', code], cwd=standby.ROOT, check=True, timeout=15)


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows desktop')
@pytest.mark.parametrize('reduced', [False, True])
def test_voice_launch_plays_intro_before_activating_once(tmp_path, reduced):
    code = """
from unittest.mock import patch
from desktop.app import DesktopApplication
from desktop.overlay import ActivityOverlay
import main
calls = []
show = ActivityOverlay.show_at_launch
def launch(island):
    calls.append('launch')
    island.intro_finished.connect(lambda: calls.append('finished'))
    show(island)
    if island.intro is not None:
        calls.append('intro')
def activate(host):
    calls.append('voice')
    host.request_quit()
with patch.object(DesktopApplication, 'toggle', activate), \\
     patch.object(DesktopApplication, 'open_dashboard') as dashboard, \\
     patch('desktop.live_media.MediaMonitor'), patch('desktop.app.GlobalHotkey'):
    with (patch('brain.ollama_runtime.start_local_runtime'), patch('executor.history.prune_history'),
          patch.object(ActivityOverlay, 'show_at_launch', launch),
          patch('desktop.startup.system_reduces_motion', return_value=reduced)):
        assert main.main() == 0
    dashboard.assert_not_called()
    assert calls == (['launch', 'voice'] if reduced else ['launch', 'intro', 'finished', 'voice'])
"""
    code = f'reduced = {reduced!r}\n' + code
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', ZENO_DATA_DIR=str(tmp_path),
               LOG_FILE=str(tmp_path / 'launch.log'), AWARENESS_ENABLED='false')
    pythonw = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
    subprocess.run([pythonw, '-c', code, '--desktop', '--listen'],
                   cwd=standby.ROOT, env=env, check=True, timeout=30)
