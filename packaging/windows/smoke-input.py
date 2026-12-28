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
from executor.system_ops import wait_for_opened_window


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
            finally:
                if child.poll() is None:
                    child.terminate()


shortcut_conflict()
editor_trial()
