"""Explicit installed-app trial on a disposable GitHub-hosted Windows VM only."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import Mock

if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted" or os.environ.get("GITHUB_ACTIONS") != "true":
    raise SystemExit("Requires the disposable hosted Windows runner.")

import psutil
import pyautogui
import pyperclip
from PySide6.QtCore import QCoreApplication

from desktop.hotkey import GlobalHotkey, parse_shortcut
from executor.notepad_input import NotepadInput
from executor.system_ops import SystemOps, foreground_target, wait_for_opened_window


def shortcut_conflict():
    app = QCoreApplication.instance() or QCoreApplication([])
    shortcut = GlobalHotkey(app, lambda: None)
    occupied = "Ctrl+Alt+Shift+F10"
    try:
        shortcut.register("Ctrl+Alt+Shift+F9")
        old = shortcut.active_id
        assert shortcut.api.RegisterHotKey(None, 100, *parse_shortcut(occupied))
        try:
            try:
                shortcut.register(occupied)
            except ValueError as error:
                assert "unavailable" in str(error)
            else:
                raise AssertionError("Accepted an occupied shortcut")
            assert shortcut.active_id == old and shortcut.binding == "Ctrl+Alt+Shift+F9"
            assert not shortcut.api.RegisterHotKey(None, 101, *parse_shortcut(shortcut.binding))
        finally:
            shortcut.api.UnregisterHotKey(None, 100)
        shortcut.register(occupied)
    finally:
        shortcut.close()
    print("Windows shortcut conflict retained the old binding and recovery succeeded.")


def focus_change(handler, target, identity, editor):
    """Move focus away from the bound document without sending keys."""
    import time
    exe = Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"
    with subprocess.Popen([str(exe)]) as other:
        try:
            deadline = time.monotonic() + 6
            while time.monotonic() < deadline:
                focused = foreground_target()
                if focused and focused[1] == other.pid:
                    break
                time.sleep(.05)
            else:
                raise AssertionError("Second Notepad failed to take focus")
            blocked = Mock()
            try:
                handler.paste("wrong", blocked, blocked, target, identity)
            except ValueError as error:
                assert "changed" in str(error)
            else:
                raise AssertionError("Accepted wrong window")
            assert not blocked.mock_calls
            assert handler.normalized(handler.read(editor)) == "Existing: buy milk"
            assert pyperclip.paste() == "fixture clipboard"
            print("Second Notepad took focus and ZENO rejected insertion before clipboard access.")
        finally:
            if other.poll() is None:
                other.terminate()


def editor_trial():
    assert not any(p.name().lower() == "notepad.exe" for p in psutil.process_iter(["name"]))
    with TemporaryDirectory() as folder:
        note = Path(folder) / "fixture.txt"
        note.write_text("Existing: ", encoding="ascii")
        exe = Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"
        with subprocess.Popen([str(exe), str(note)]) as child:
            try:
                target = wait_for_opened_window("notepad")
                assert target and target[1] == child.pid, "Test Notepad did not take focus"
                handler = NotepadInput()
                identity = handler.current_id(target)
                _, editor = handler.find_editor()
                assert handler.normalized(handler.read(editor)) == "Existing: "
                # A stale identity must stop before clipboard or keyboard access.
                blocked = Mock()
                try:
                    handler.paste("wrong", blocked, blocked, target, ((-1,), ()))
                except ValueError as error:
                    assert "changed" in str(error)
                else:
                    raise AssertionError("Accepted a stale editor")
                assert not blocked.mock_calls
                pyperclip.copy("fixture clipboard")
                result = handler.paste("buy milk", pyperclip, pyautogui, target, identity)
                assert result["verified"] and pyperclip.paste() == "fixture clipboard"
                assert handler.normalized(handler.read(editor)) == "Existing: buy milk"
                assert note.read_text(encoding="ascii") == "Existing: "
                print("Notepad retained prior text, appended once, restored clipboard and rejected stale identity.")
                focus_change(handler, target, identity, editor)
            finally:
                if child.poll() is None:
                    child.terminate()


shortcut_conflict()
editor_trial()

calculator = Path(os.environ["SystemRoot"]) / "System32" / "calc.exe"
if calculator.is_file():
    import win32con
    import win32gui
    result = SystemOps().open_app("calculator")
    assert result.success and result.output and result.output["verified"], result.message
    target = result.output["window"]
    assert foreground_target() == target
    print("Verified Calculator foreground application:", psutil.Process(target[1]).name())
    win32gui.PostMessage(target[0], win32con.WM_CLOSE, 0, 0)
else:
    print("No Calculator installed on this runner. A1 remains manual.")
