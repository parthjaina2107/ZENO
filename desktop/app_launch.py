"""Desktop-only launch of a reviewed local executable. Never execute a shortcut."""
from dataclasses import dataclass
from itertools import islice
from pathlib import Path
import stat
import subprocess
import time
from typing import Any

import psutil
import app_access
from brain.planner import ActionResult, PlannedAction, compute_action_id
from executor.system_ops import foreground_target
from server.remote_access import desktop_unlocked
from .installed_apps import FEATURE, MAX_ENTRIES, MAX_RESULTS, describe, local_executable, registrations


@dataclass(frozen=True)
class Target:
    path: Path
    revision: tuple
    label: str
    shortcut: Path | None = None


def revision(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def folders():
    from win32com.shell import shell, shellcon  # pyright: ignore[reportMissingModuleSource]
    def folder(key):
        return Path(shell.SHGetFolderPath(0, key, 0, 0))
    return folder(shellcon.CSIDL_COMMON_PROGRAMS), (folder(shellcon.CSIDL_PROGRAM_FILES),
                                                  folder(shellcon.CSIDL_PROGRAM_FILESX86))


def shortcuts(root, query, control):
    pending = [root]
    remaining = MAX_ENTRIES
    while pending:
        folder = pending.pop()
        if folder.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            continue
        for path in folder.iterdir():
            control.check()
            remaining -= 1
            if remaining < 0:
                raise ValueError
            info = path.lstat()
            if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                continue
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
            elif path.suffix.lower() == ".lnk" and query in path.stem.casefold():
                yield path


def shortcut_target(path):
    import pythoncom
    from win32com.shell import shell  # pyright: ignore[reportMissingModuleSource]
    initialized = False
    try:
        try:
            pythoncom.CoInitializeEx(pythoncom.COINIT_APARTMENTTHREADED)
            initialized = True
        except pythoncom.com_error as exc:
            if exc.args[0] != -2147417850:  # RPC_E_CHANGED_MODE, already initialized
                raise
        link: Any = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER,
                                          shell.IID_IShellLink)
        link.QueryInterface(pythoncom.IID_IPersistFile).Load(str(path))
        if link.GetArguments():
            return None
        return link.GetPath(4)[0]  # SLGP_RAWPATH, never Resolve or invoke the link
    except pythoncom.com_error:
        return None
    finally:
        if initialized:
            pythoncom.CoUninitialize()


def candidates(query, control):
    """Each result is local, under Program Files and identified by actual file metadata."""
    def check():
        control.check()
        if not desktop_unlocked() or not app_access.allowed(FEATURE):
            raise PermissionError
        if time.monotonic() > deadline:
            raise ValueError

    deadline = time.monotonic() + 6
    check()
    menu, roots = folders()
    found = {}

    def consider(value, link=None):
        if not value:
            return
        try:
            path = local_executable(value)
            if (not path or not any(path.is_relative_to(root) for root in roots)
                    or not str(path).isprintable() or len(str(path)) > 200 or path in found):
                return
            before = revision(path)
            app = describe(path)
            if link is None and app.rank(query) == 2:
                return
            if before == revision(path):
                found[path] = Target(path, before, app.display(), link)
        except (OSError, ValueError):
            return

    for index, raw in enumerate(islice(registrations(), MAX_ENTRIES + 1)):
        if index == MAX_ENTRIES:
            raise ValueError
        if index % 16 == 0:
            check()
        consider(raw)
    for shortcut in shortcuts(menu, query, control):
        check()
        consider(shortcut_target(shortcut), shortcut)
    check()
    return tuple(sorted(found.values(), key=lambda item: str(item.path).casefold()))


def focused(path):
    import win32gui
    target = foreground_target()
    if not target:
        return False
    try:
        return (Path(psutil.Process(target[1]).exe()) == path and win32gui.IsWindowVisible(target[0])
                and not win32gui.IsIconic(target[0]) and foreground_target() == target)
    except (psutil.Error, OSError):
        return False


def dispatch(target, feature, deadline, control):
    path = target.path
    try:
        control.check()
        if (time.monotonic() >= deadline or not desktop_unlocked() or not app_access.allowed(feature)
                or not app_access.allowed(FEATURE) or local_executable(str(path)) != path or revision(path) != target.revision):
            return ActionResult(False, "App, access or approval changed. Nothing opened.")
        control.check()
        subprocess.Popen([str(path)], executable=str(path), cwd=str(path.parent), shell=False)
    except (OSError, ValueError):
        return ActionResult(False, "Windows could not start this application.")
    until = time.monotonic() + 3
    while time.monotonic() < until:
        control.check()
        if not desktop_unlocked() or not app_access.allowed(feature):
            break
        if focused(path):
            return ActionResult(True, f"Confirmed {path.name} in focus.", {"verified": True})
        time.sleep(0.08)
    return ActionResult(True, "Launch requested. I couldn't verify the foreground window.", {"verified": False})


async def launch(engine, intent, control, approve, emit):
    from .installed_apps import find_installed

    query = intent.launch_query
    response = await find_installed(query, control, launch=True)
    if isinstance(response, str):
        return response
    options, lookup_once = response
    if intent.selection:
        target = intent.selection
        if target not in options:
            return "That application changed. Ask again. Nothing opened."
    elif not options:
        return "No eligible match in Program Files. Check the Start menu. Nothing opened."
    elif len(options) > MAX_RESULTS:
        return "Too many matches. Give a more specific app name. Nothing opened."
    elif len(options) > 1:
        engine.dialogue.remember(app_choices=(query, options))
        names = " · ".join(f"{i}. {item.label} in {item.path.parent.name}" for i, item in enumerate(options, 1))
        return f"Which app? {names}. Say Choose 1 or another number within 90 seconds. Check the path before approving."
    else:
        target = options[0]
    action = PlannedAction("open_app", {"app_name": str(target.path)})
    feature = app_access.action_feature(PlannedAction("open_app", {"app_name": target.path.name})) or "other_apps"
    once = frozenset()
    try:
        enabled = app_access.choices().get(feature)
        if enabled is False or (enabled is None and not control.request_access):
            return app_access.denial(feature)
        if enabled is None:
            prompt = f"Open {target.path.name}. Always allow enables {app_access.LABELS[feature]}."
            choice = await control.wait(control.request_access(prompt, (feature,)))
            control.check()
            if not desktop_unlocked():
                return "Desktop locked. Nothing opened."
            if choice == "always":
                app_access.enable_unset((feature,))
            elif choice == "once":
                once = frozenset({feature})
            else:
                return "Cancelled. Nothing opened."
    except (OSError, ValueError):
        return "Cannot read or change App access. Nothing opened."
    deadline = time.monotonic() + 60
    if not await control.wait(approve(action)):
        return "Cancelled. Nothing opened."
    if (action.parameters != {"app_name": str(target.path)} or action.action_type != "open_app"
            or action.action_id != compute_action_id(action.action_type, action.parameters)):
        return "Approval changed. Nothing opened."
    # Re-scan under the original access choice. Never follow a replacement shortcut.
    with app_access.for_step(once | lookup_once):
        try:
            current = await control.call(candidates, query, control)
        except (OSError, ValueError):
            return "Cannot verify the selected application. Nothing opened."
        if target not in current:
            return "That application changed. Nothing opened."
        result = await control.call(dispatch, target, feature, deadline, control)
    engine.permissions.log_result(action, result, source="desktop")
    verified = result.success and result.output["verified"]
    status = "verified" if verified else "unverified" if result.success else "failed"
    engine.report_step(emit, f"Open {target.path.name}", result.message, result.success, verified, status=status)
    if not verified:
        emit("outcome", status)
    else:
        engine.dialogue.remember(launched=True)
    return result.message
