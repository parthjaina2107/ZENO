"""Best-effort semantic desktop inspection with a safe, dependency-free fallback."""

import ctypes
from typing import Any, Dict

from brain.planner import ActionResult


class UIInspector:
    def active_window(self) -> ActionResult:
        """Report the focused window and, when available, accessibility controls.

        pywinauto is intentionally optional: ZENO remains usable without it while
        installations that add it receive richer control labels and roles.
        """
        title = "Desktop"
        try:
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
            buffer = ctypes.create_unicode_buffer(length + 1)
            ctypes.windll.user32.GetWindowTextW(hwnd, buffer, length + 1)
            title = buffer.value or title
        except Exception:
            hwnd = 0

        output: Dict[str, Any] = {"window_title": title, "window_handle": int(hwnd or 0), "controls": []}
        try:
            from pywinauto import Desktop  # optional extra
            window = Desktop(backend="uia").window(handle=hwnd)
            controls = []
            for control in window.descendants()[:80]:
                info = control.element_info
                if info.name or info.control_type:
                    controls.append({"name": info.name or "", "role": info.control_type or ""})
            output["controls"] = controls
            output["accessibility_available"] = True
        except Exception:
            output["accessibility_available"] = False

        suffix = f" I found {len(output['controls'])} accessible controls." if output["accessibility_available"] else " Install pywinauto for named control discovery."
        return ActionResult(True, f"Focused window: {title}.{suffix}", output=output)


# Fixed UI Automation query. Never pass user text to the shell or read the clipboard.
_SELECTION = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$e = [Windows.Automation.AutomationElement]::FocusedElement
if (!$e.Current.HasKeyboardFocus -or $e.Current.IsPassword) { exit 1 }
$p = $e.GetCurrentPattern([Windows.Automation.TextPattern]::Pattern)
$r = $p.GetSelection()
if ($r.Count -ne 1) { exit 1 }
$text = $r[0].GetText(4001)
if (!$text.Trim() -or $text.Length -gt 4000 -or !$e.Current.HasKeyboardFocus -or $e.Current.IsPassword) { exit 1 }
@{text=$text; handle=$e.Current.NativeWindowHandle; pid=$e.Current.ProcessId;
  runtime=($e.GetRuntimeId() -join ',')} | ConvertTo-Json -Compress
"""


def _edit_range(hwnd, pid):
    import win32gui
    import win32process
    from ctypes import wintypes as w

    class Info(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("active", w.HWND),
                    ("focus", w.HWND), ("rest", w.HWND * 4), ("caret", w.RECT)]

    if not hwnd:
        return None
    kind = (win32gui.GetClassName(hwnd) or "").lower()
    if kind not in {"edit", "richedit50w"}:
        return None
    tid, actual = win32process.GetWindowThreadProcessId(hwnd)
    info = Info()
    info.size = ctypes.sizeof(info)
    if (pid != actual or not ctypes.windll.user32.GetGUIThreadInfo(tid, ctypes.byref(info))
            or info.focus != hwnd or info.active != win32gui.GetForegroundWindow()
            or win32gui.GetWindowLong(hwnd, -16) & (0x20 | 0x800)  # password or read-only
            or not win32gui.IsWindowEnabled(hwnd)):
        return None
    if _message(hwnd, 0xD2):  # EM_GETPASSWORDCHAR
        return None
    # Avoid overwriting formatted runs or embedded objects. EM_GETTEXTMODE
    # returns TM_PLAINTEXT (1) or TM_RICHTEXT (2) plus unrelated mode bits.
    if kind == "richedit50w" and (_message(hwnd, 0x400 + 90) & 3) != 1:
        return None
    packed = _message(hwnd, 0xB0)  # EM_GETSEL
    if packed & 0xffffffff == 0xffffffff or (packed & 65535) >= (packed >> 16):
        return None
    return packed


def _message(hwnd, code, value=0, pointer=None):
    result = ctypes.c_size_t()
    if not ctypes.windll.user32.SendMessageTimeoutW(
            ctypes.c_void_p(hwnd), code, value, pointer, 2, 800, ctypes.byref(result)):
        raise RuntimeError("Control unavailable")
    return result.value


def selected_passage():
    import json
    import os
    import subprocess
    import win32gui
    import app_access
    from pathlib import Path

    if not app_access.allowed("screen"):
        raise PermissionError
    foreground = win32gui.GetForegroundWindow()
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    raw = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", _SELECTION],
                         creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True,
                         timeout=8, check=True)
    source = json.loads(raw.stdout.decode("utf-8-sig"))
    if (not foreground or foreground != win32gui.GetForegroundWindow()
            or not app_access.allowed("screen") or source["pid"] == os.getpid()):
        raise PermissionError
    source["window"] = foreground
    source["range"] = _edit_range(source["handle"], source["pid"])
    return source


def replace_passage(source, preview, active=lambda: True):
    import win32gui
    import app_access
    if (not source or not source["range"] or not preview.strip() or "\0" in preview
            or not app_access.allowed("input") or selected_passage() != source):
        return False
    hwnd = source["handle"]
    if (not app_access.allowed("screen") or not app_access.allowed("input")
            or _edit_range(hwnd, source["pid"]) != source["range"]
            or win32gui.GetForegroundWindow() != source["window"] or not active()):
        return False
    # Address the verified Edit directly. No global key events or clipboard changes.
    _message(hwnd, 0xC2, 1, ctypes.c_wchar_p(preview))  # EM_REPLACESEL, allow undo
    return True
