"""Short-lived Windows control guidance. No mouse input or pixel capture."""
import asyncio
import ctypes
import json
import os
import re
import sys
import time
from threading import Event, Lock, Thread
from typing import Protocol, cast

import app_access

_inspection = Lock()


def target_label(text):
    text = text.strip().rstrip("?! .")
    # Keep ordinary location questions out of the screen reader.
    match = re.fullmatch(
        r"(?:where(?: is|['’]s) (?:the )?(export|save as|save|print|share|settings|download|upload|undo|redo|search)"
        r"|where(?: is|'s) (?:the )?(.{1,60}?) (?:button|tab|menu|link)"
        r"|(?:where (?:do|can|should) i click to|show me where to click to|point to the) (.{1,60}?))", text, re.I)
    if not match:
        return None
    label = next(value for value in match.groups() if value)
    return re.sub(r" (?:this|the file|this file|button|tab|menu|link)$", "", label, flags=re.I).strip()


def foreground():
    if sys.platform != "win32" or not app_access.allowed("screen"):
        return None
    try:
        import win32gui
        import win32process
        hwnd = win32gui.GetForegroundWindow()
        thread, pid = win32process.GetWindowThreadProcessId(hwnd)
        if hwnd and pid != os.getpid() and not win32gui.IsIconic(hwnd):
            return (hwnd, pid, thread, *win32gui.GetWindowRect(hwnd))
    except Exception:
        pass
    return None


def logical_rect(bounds, monitor, origin, scale):
    left, top, right, bottom = bounds
    x, y, end_x, end_y = monitor
    if not (scale > 0 and x <= left < right <= end_x and y <= top < bottom <= end_y):
        raise ValueError("Off-screen or spanning monitors")
    return (origin[0] + round((left-x)/scale), origin[1] + round((top-y)/scale),
            max(1, round((right-left)/scale)), max(1, round((bottom-top)/scale)))


def inspect_control(window, label):
    """Only return a unique, enabled UIA action with a stable runtime ID."""
    from pywinauto.uia_defines import IUIA
    if foreground() != window or IUIA().get_focused_element().CurrentIsPassword:
        return None
    match = named_control(window, label)
    return match if foreground() == window else None



class _Automation(Protocol):
    def CreatePropertyConditionEx(self, prop: int, value: str, flags: int) -> object: ...
    def CreateOrCondition(self, left: object, right: object) -> object: ...


def named_control(window, label):
    from pywinauto.uia_defines import IUIA
    from pywinauto.uia_element_info import UIAElementInfo
    root = UIAElementInfo(window[0])
    ui = IUIA()
    automation = cast(_Automation, ui.iuia)
    # UIA NameProperty and IgnoreCase. Filter in the provider, not by reading every label.
    condition = automation.CreatePropertyConditionEx(30005, label, 1)
    for suffix in ("...", "…"):
        other = automation.CreatePropertyConditionEx(30005, label + suffix, 1)
        condition = automation.CreateOrCondition(condition, other)
    elements = root.element.FindAll(ui.tree_scope["descendants"], condition)
    return unique_control(window, elements, UIAElementInfo)


def unique_control(window, elements, wrap):
    if elements.Length > 32:
        return None
    matches = []
    for index in range(elements.Length):
        info = wrap(elements.GetElement(index))
        if (info.control_type not in {"Button", "MenuItem", "TabItem", "Hyperlink", "SplitButton"}
                or info.element.CurrentIsPassword or not info.visible or not info.enabled):
            continue
        rect = info.rectangle
        bounds = rect.left, rect.top, rect.right, rect.bottom
        runtime = tuple(info.runtime_id)
        if not runtime or not (window[3] <= rect.left < rect.right <= window[5]
                               and window[4] <= rect.top < rect.bottom <= window[6]):
            return None
        matches.append((runtime, info.automation_id, bounds))
    if len(matches) != 1:
        return None
    return matches[0]


def watch(window, label, inspect, active, update, deadline):
    first = inspect(window, label)
    if not first or not active():
        return
    until = min(deadline, time.monotonic()+4)
    while active() and time.monotonic() < until:
        if inspect(window, label) != first or not active() or time.monotonic() >= until:
            return
        update(first[2])
        time.sleep(.12)


async def point(window, label, control, emit):
    """A hung accessibility provider cannot hold the desktop request open."""
    if not window or foreground() != window:
        return "Keep the target app focused and use the voice shortcut. You can also paste text in Assist."
    stopped, finished = Event(), Event()
    deadline = time.monotonic()+8

    def active():
        return (not stopped.is_set() and not control.cancelled.is_set() and time.monotonic() < deadline
                and foreground() == window and not ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000)

    def update(bounds):
        if active():
            emit("guide", control.guide_id + ":" + json.dumps([window, bounds, time.monotonic()]))

    def worker():
        if not _inspection.acquire(blocking=False):
            finished.set()
            return
        try:
            import pythoncom
            pythoncom.CoInitialize()
            try:
                if active():
                    watch(window, label, inspect_control, active, update, deadline)
            finally:
                pythoncom.CoUninitialize()
        except Exception:
            pass
        finally:
            _inspection.release()
            finished.set()

    emit("detail", "Looking for one visible control. Escape dismisses the outline.")
    Thread(target=worker, daemon=True, name="ZENO control lookup").start()
    try:
        while not finished.is_set() and active():
            control.check()
            await asyncio.sleep(.04)
        control.check()
    finally:
        stopped.set()
        emit("guide", control.guide_id + ":")
    if control.guide_shown.is_set():
        return "Guidance ended. Nothing was clicked."
    return "I couldn't verify one visible control. Open the relevant menu or paste the labels in Assist."
