"""Read-only, on-demand Windows App Paths lookup for the native desktop."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import stat
import time

import app_access


FEATURE = "installed_apps"
APP_PATHS = r"Software\Microsoft\Windows\CurrentVersion\App Paths"
MAX_ENTRIES = 1024
MAX_RESULTS = 5


def app_query(text):
    """Return None for other intents and an empty string for an incomplete lookup."""
    prefix = re.match(r"^(?:find|search for|look for|show me|search|list) installed (?:apps?|applications?)\b", text)
    if prefix:
        name = re.sub(r"^(?:named|called|matching|for) ", "", text[prefix.end():].strip())
    elif match := re.fullmatch(r"is (.+) installed(?: on (?:this|my) (?:pc|computer))?", text):
        name = match[1]
    else:
        return None
    name = name.strip(' "“”')
    if name in {"named", "called", "matching", "for", "it", "that", "this"}:
        return ""
    return name if re.fullmatch(r"[\w][\w .+#&'()-]{0,79}", name) else ""


@dataclass(frozen=True)
class RegisteredApp:
    path: Path
    description: str = ""
    product: str = ""
    version: str = ""

    def rank(self, query):
        names = (self.description, self.product, self.path.stem, self.path.name)
        return min((0 if query == name.casefold() else 1 for name in names
                    if query in name.casefold()), default=2)

    def display(self):
        name = self.description or self.product or self.path.stem
        detail = self.path.name + (f", version {self.version}" if self.version else "")
        return f"{name} ({detail})"


def registrations():
    """Yield default values only. A missing view is normal, an unreadable view is partial."""
    import winreg
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            access = winreg.KEY_READ | view
            try:
                root = winreg.OpenKey(hive, APP_PATHS, 0, access)
            except FileNotFoundError:
                continue
            except OSError:
                yield None
                continue
            with root:
                try:
                    count = winreg.QueryInfoKey(root)[0]
                except OSError:
                    yield None
                    continue
                for index in range(count):
                    try:
                        name = winreg.EnumKey(root, index)
                        with winreg.OpenKey(root, name, 0, access) as key:
                            value, kind = winreg.QueryValueEx(key, "")
                        if kind == winreg.REG_EXPAND_SZ and len(value) <= 1024:
                            value = os.path.expandvars(value)
                        yield value if kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ) else None
                    except OSError:
                        yield None


def local_executable(value):
    """Reject arguments, devices, remote paths and redirections before reading metadata."""
    import ctypes
    value = value.strip()
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]
    if not re.fullmatch(r'[A-Za-z]:\\[^"/:<>|?*\x00-\x1f]{1,512}\.exe', value, re.I):
        return None
    path = Path(value)
    if (".." in path.parts or not path.name.isprintable() or len(path.name) > 100
            or any(part.endswith((" ", ".")) for part in path.parts)):
        return None
    if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) != 3:  # DRIVE_FIXED
        return None
    for node in (*reversed(path.parents), path):
        if node.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return None
    return path if path.is_file() else None


def describe(path):
    """Read version resources without starting the program or importing its code."""
    import pywintypes
    import win32api

    def resource(key) -> object:
        try:
            return win32api.GetFileVersionInfo(str(path), key)
        except (pywintypes.error, OSError, ValueError):
            return None

    translations = resource(r"\VarFileInfo\Translation")
    if not isinstance(translations, (tuple, list)) or not translations:
        return RegisteredApp(path)
    translation = translations[0]
    if not isinstance(translation, tuple) or len(translation) != 2 or not all(isinstance(x, int) for x in translation):
        return RegisteredApp(path)
    prefix = r"\StringFileInfo\%04x%04x" % translation

    def field(name):
        value = resource(prefix + "\\" + name)
        if not isinstance(value, str) or not value.isprintable() or len(value) > 100:
            return ""
        return " ".join(value.split())

    return RegisteredApp(path, field("FileDescription"), field("ProductName"), field("ProductVersion"))


def lookup(query, control):
    from server.remote_access import desktop_unlocked

    def check():
        control.check()
        if not app_access.allowed(FEATURE) or not desktop_unlocked():
            raise PermissionError

    deadline = time.monotonic() + 4
    seen = set()
    matches = []
    partial = False
    check()
    for index, value in enumerate(registrations()):
        control.check()
        if index >= MAX_ENTRIES or time.monotonic() >= deadline:
            partial = True
            break
        if index % 16 == 0:
            check()
        if not value:
            partial = True
            continue
        try:
            path = local_executable(value)
            if path is None:
                partial = True
                continue
            if path in seen:
                continue
            seen.add(path)
            app = describe(path)
        except (OSError, ValueError):
            partial = True
            continue
        rank = app.rank(query)
        if rank < 2:
            matches.append((rank, app.display()))
    check()
    prefix = "Partial search. " if partial else ""
    if not matches:
        return prefix + "No matching Windows registration found. Some apps aren't registered in App Paths."
    matches.sort(key=lambda item: (item[0], item[1].casefold()))
    counts = {}
    for _, label in matches:
        counts[label] = counts.get(label, 0) + 1
    labels = [label if count == 1 else f"{label} in {count} locations" for label, count in counts.items()]
    results = " · ".join(f"{i}. {label}" for i, label in enumerate(labels[:MAX_RESULTS], 1))
    more = " Try a more specific name." if len(labels) > MAX_RESULTS else ""
    return f"{prefix}Windows registrations found: {len(matches)}. {results}.{more}"


async def find_installed(query, control, *, launch=False):
    """Consent for this lookup never grants permission to open any application."""
    from server.remote_access import desktop_unlocked

    once = frozenset()
    try:
        control.check()
        if not desktop_unlocked():
            raise PermissionError
        choice = app_access.choices().get(FEATURE)
        if choice is False or (choice is None and not control.request_access):
            return app_access.denial(FEATURE)
        if choice is None:
            sources = "Windows registrations and shared Start menu shortcuts" if launch else "Windows registrations"
            prompt = (f"Look up installed apps matching “{query}” in {sources}. "
                      "Always allow keeps Installed app lookup on. This lookup cannot launch an app.")
            decision = await control.wait(control.request_access(prompt, (FEATURE,)))
            control.check()
            if not desktop_unlocked():
                raise PermissionError
            if decision == "always":
                app_access.enable_unset((FEATURE,))
            elif decision == "once":
                once = frozenset({FEATURE})
            else:
                return "Cancelled. No apps checked."
        with app_access.for_step(once):
            if launch:
                from .app_launch import candidates
                return await control.call(candidates, query, control), once
            return await control.call(lookup, query, control)
    except PermissionError:
        return "App lookup stopped. Check Installed app lookup and unlock the desktop."
    except (OSError, ValueError, ImportError):
        return "I couldn't read Windows app registrations. Try the Start menu."
