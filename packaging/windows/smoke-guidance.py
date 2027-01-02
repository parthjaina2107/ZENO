"""Disposable Windows runner only. Inspect a test-owned button without reading the user's desktop."""
import ctypes
import subprocess
import sys

import win32gui
from desktop.guidance import Choices, named_control

ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
fixture = """
import ctypes, sys, win32gui as gui, win32con as c
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
hwnd = gui.CreateWindowEx(0, 'STATIC', 'ZENO test fixture', c.WS_OVERLAPPEDWINDOW,
                          100, 100, 440, 300, 0, 0, 0, None)
button = gui.CreateWindowEx(0, 'BUTTON', 'Export', c.WS_CHILD | c.WS_VISIBLE,
                            20, 40, 140, 40, hwnd, 222, 0, None)
second = gui.CreateWindowEx(0, 'BUTTON', 'Export', c.WS_CHILD,
                            260, 185, 120, 40, hwnd, 223, 0, None)
gui.ShowWindow(hwnd, c.SW_SHOWNOACTIVATE)
gui.UpdateWindow(hwnd)
print(hwnd, button, second, flush=True)
gui.PumpMessages()
"""
with subprocess.Popen([sys.executable, "-c", fixture], stdout=subprocess.PIPE, text=True) as child:
    try:
        assert child.stdout is not None
        hwnd, button, second = map(int, child.stdout.readline().split())
        window = (hwnd, child.pid, 0, *win32gui.GetWindowRect(hwnd))
        target = named_control(window, "export")
        assert isinstance(target, tuple) and target[2] == win32gui.GetWindowRect(button), target
        assert named_control(window, "Export") == target
        assert named_control(window, "Missing") is None
        win32gui.ShowWindow(second, 4)  # SW_SHOWNOACTIVATE
        pair = named_control(window, "Export")
        assert isinstance(pair, Choices) and pair.targets[0] == target, pair
        assert pair.targets[1][2] == win32gui.GetWindowRect(second)
        win32gui.MoveWindow(second, 260, 155, 120, 40, True)
        moved = named_control(window, "Export")
        assert isinstance(moved, Choices) and moved != pair
        assert moved.targets[1][2] == win32gui.GetWindowRect(second)
        win32gui.ShowWindow(second, 0)
        assert named_control(window, "Export") == target
        print("Verified native control identity, duplicates, changed bounds and hidden controls.")
    finally:
        child.terminate()
