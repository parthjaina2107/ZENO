"""Short-lived Windows control guidance. No mouse input or pixel capture."""
import asyncio
import ctypes
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from itertools import combinations
from threading import Event, Lock, Thread
from typing import Protocol, cast

import app_access

_inspection = Lock()


@dataclass(frozen=True)
class Choices:
    targets: tuple
    locations: tuple[str, ...]

    def prompt(self):
        options = ", ".join(f"{i} {place}" for i, place in enumerate(self.locations, 1))
        return f"Which control in this window? {options}. Say “Show control two” for the second."


def choice_number(text):
    match = re.fullmatch(r"show control (one|two|three|four|five|[0-9]{1,2})[.!? ]*", text.strip(), re.I)
    if match:
        word = match[1].lower()
        words: list[str] = ["zero", "one", "two", "three", "four", "five"]
        return int(word) if word.isdigit() else words.index(word)
    return None


def location(window, bounds):
    x, y, right, bottom = window[3:]
    left, top, end_x, end_y = bounds
    column = 3 * (left + end_x - 2*x) // (2 * (right-x))
    row = 3 * (top + end_y - 2*y) // (2 * (bottom-y))
    return ("top left", "top center", "top right", "middle left", "center",
            "middle right", "bottom left", "bottom center", "bottom right")[3*row + column]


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
    """Return a verified action or spatially distinct choices."""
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
    if len(matches) == 1:
        return matches[0]
    if not 2 <= len(matches) <= 5 or len({m[0] for m in matches}) != len(matches):
        return None
    matches.sort(key=lambda m: (m[2][1], m[2][0]))
    locations = tuple(location(window, m[2]) for m in matches)
    if len(set(locations)) != len(matches):
        return None
    for a, b in combinations((m[2] for m in matches), 2):
        if max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3]):
            return None
    return Choices(tuple(matches), locations)


def watch(window, label, inspect, active, update, deadline, selection=None):
    first = inspect(window, label)
    if not first or not active():
        return
    if selection is not None:
        expected, index = selection
        if first != expected:
            return
        target = expected.targets[index]
    elif isinstance(first, Choices):
        return first
    else:
        target = first
    until = min(deadline, time.monotonic()+4)
    while active() and time.monotonic() < until:
        if inspect(window, label) != first or not active() or time.monotonic() >= until:
            return
        update(target[2])
        time.sleep(.12)


async def point(window, label, control, emit, dialogue=None, selection=None):
    """A hung accessibility provider cannot hold the desktop request open."""
    if not window or foreground() != window:
        return "Keep the target app focused and use the voice shortcut. In Assist, paste labels or choose Capture region."
    stopped, finished = Event(), Event()
    choices = None
    deadline = time.monotonic()+8

    def active():
        return (not stopped.is_set() and not control.cancelled.is_set() and time.monotonic() < deadline
                and foreground() == window and not ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000)

    def update(bounds):
        if active():
            emit("guide", control.guide_id + ":" + json.dumps([window, bounds, time.monotonic()]))

    def worker():
        nonlocal choices
        if not _inspection.acquire(blocking=False):
            finished.set()
            return
        try:
            import pythoncom
            pythoncom.CoInitialize()
            try:
                if active():
                    choices = watch(window, label, inspect_control, active, update, deadline, selection)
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
        if finished.is_set() and choices and dialogue is not None and active():
            dialogue.remember(screen_choices=(window, label, choices))
            return choices.prompt()
    finally:
        stopped.set()
        emit("guide", control.guide_id + ":")
    if control.guide_shown.is_set():
        return "Guidance ended. Nothing was clicked."
    return ("I couldn't verify the target. Ask again with the menu open, or in Assist paste "
            "non-sensitive labels or choose Capture region and review the crop.")
