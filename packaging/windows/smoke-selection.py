"""Exercise real UI Automation against disposable native edit controls only."""
import os
import subprocess
import sys
from tempfile import TemporaryDirectory

if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted" or os.environ.get("GITHUB_ACTIONS") != "true":
    raise SystemExit("Requires the disposable hosted Windows runner.")

import win32gui

fixture = """
import win32gui as gui, win32con as c
import ctypes
library = ctypes.WinDLL('Msftedit.dll')
def route(hwnd, msg, wparam, lparam):
    if msg == c.WM_DESTROY:
        gui.PostQuitMessage(0)
        return 0
    if msg == c.WM_APP:
        gui.SetFocus(password if wparam else editor)
        return 1
    return gui.DefWindowProc(hwnd, msg, wparam, lparam)

wc = gui.WNDCLASS()
wc.lpszClassName = 'ZenoSelectionTrial'
wc.lpfnWndProc = route
wc.hInstance = gui.GetModuleHandle(None)
gui.RegisterClass(wc)
root = gui.CreateWindowEx(0, wc.lpszClassName, 'Selection trial', c.WS_OVERLAPPEDWINDOW,
                          100, 100, 500, 300, 0, 0, wc.hInstance, None)
def field(style, y):
    return gui.CreateWindowEx(0, 'EDIT', 'First Second', c.WS_CHILD | c.WS_VISIBLE | style,
                              20, y, 400, 50, root, y, wc.hInstance, None)
classic = field(c.ES_MULTILINE, 20)
password = field(c.ES_PASSWORD, 100)
gui.SetWindowText(password, 'Z9secretProbe')
editor = gui.CreateWindowEx(0, 'RICHEDIT50W', '', c.WS_CHILD | c.WS_VISIBLE | c.ES_MULTILINE,
                            20, 170, 400, 50, root, 170, wc.hInstance, None)
assert gui.SendMessage(editor, c.WM_USER + 89, 1, 0) == 0  # EM_SETTEXTMODE, TM_PLAINTEXT
gui.SetWindowText(editor, 'First Second')
gui.ShowWindow(root, c.SW_SHOW)
gui.SetForegroundWindow(root)
gui.SetFocus(classic)
gui.SendMessage(classic, c.EM_SETSEL, 0, 5)
print(root, classic, editor, password, flush=True)
gui.PumpMessages()
"""


def trial():
    import app_access
    import win32con
    import win32process
    from executor.ui_inspector import selected_passage, replace_passage

    with subprocess.Popen([sys.executable, "-c", fixture], stdout=subprocess.PIPE, text=True) as child:
        root = 0
        try:
            assert child.stdout
            root, classic, editor, password = map(int, child.stdout.readline().split())
            assert win32gui.GetForegroundWindow() == root
            try:
                selected_passage()
            except PermissionError:
                pass
            else:
                raise AssertionError("Selection read without permission")
            app_access.set_choice("screen", True)
            from pywinauto.uia_defines import IUIA
            focused = IUIA().get_focused_element()
            assert focused.CurrentNativeWindowHandle == classic
            from desktop.assist import read_passage
            if not focused.GetCurrentPropertyValue(30040):
                assert "paste text" in read_passage()["error"]
                print("Verified paste guidance for classic Edit without TextPattern.")
            else:
                assert selected_passage()["text"] == "First"
            assert win32gui.SendMessage(root, win32con.WM_APP, 0, 0) == 1
            win32gui.SendMessage(editor, win32con.EM_SETSEL, 0, 5)
            focused = IUIA().get_focused_element()
            assert focused.CurrentNativeWindowHandle == editor
            assert win32gui.SendMessage(editor, win32con.EM_GETSEL, 0, 0) == 5 << 16
            try:
                source = selected_passage()
            except subprocess.CalledProcessError as error:
                print("Native Edit TextPattern available:", focused.GetCurrentPropertyValue(30040))
                print("Selection probe error:", error.stderr.decode("utf-8", "replace")[:700])
                raise
            # The Windows venv redirector can start a separate interpreter.
            # Compare against the owner of the fixture window, not the launcher.
            _, owner = win32process.GetWindowThreadProcessId(root)
            assert source["handle"] == editor and source["pid"] == owner
            assert source["text"] == "First" and source["range"]
            assert not replace_passage(source, "Updated")
            app_access.set_choice("input", True)
            assert not replace_passage(source, "Updated", active=lambda: False)
            win32gui.SendMessage(editor, win32con.EM_SETSEL, 6, 12)
            assert not replace_passage(source, "Updated")
            assert selected_passage()["text"] == "Second"
            win32gui.SendMessage(editor, win32con.EM_SETSEL, 0, 5)
            assert selected_passage()["text"] == "First"
            assert replace_passage(source, "Updated")
            win32gui.SendMessage(editor, win32con.EM_SETSEL, 0, -1)
            assert selected_passage()["text"] == "Updated Second"
            assert win32gui.SendMessage(root, win32con.WM_APP, 1, 0) == 1
            win32gui.SendMessage(password, win32con.EM_SETSEL, 0, -1)
            assert win32gui.GetForegroundWindow() == root
            focused = IUIA().get_focused_element()
            assert focused.CurrentIsPassword and focused.CurrentNativeWindowHandle == password
            try:
                selected_passage()
            except subprocess.CalledProcessError as exc:
                # UIA providers may report an access error on stderr. No
                # selection or password value may escape on either stream.
                assert exc.returncode == 1 and not exc.stdout.decode("utf-8-sig").strip()
                for encoding in ("utf-8", "utf-16-le"):
                    assert "Z9secretProbe".encode(encoding) not in exc.stderr
            else:
                raise AssertionError("Read a password field")
            print("Verified native selection, cancellation, changed range, targeted replacement and password refusal.")
        finally:
            if root and win32gui.IsWindow(root):
                win32gui.PostMessage(root, win32con.WM_CLOSE, 0, 0)
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.terminate()


with TemporaryDirectory() as profile:
    os.environ["ZENO_DATA_DIR"] = profile
    trial()
