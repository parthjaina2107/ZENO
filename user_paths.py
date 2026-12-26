"""Resolve Windows user folders and coordinate updates to local profiles."""
from contextlib import contextmanager
import os
from pathlib import Path
from threading import RLock


_profile_lock = RLock()


@contextmanager
def profile_update(path):
    """Hold a stable lock across read, edit and atomic file replacement."""
    with _profile_lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.with_name(path.name + ".lock").open("a+b") as stream:
            stream.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == "nt":
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(stream, fcntl.LOCK_UN)


def user_folder(name):
    names = {'desktop': ('Desktop', 'Desktop'), 'documents': ('Personal', 'Documents'), 'pictures': ('My Pictures', 'Pictures'),
             'downloads': ('{374DE290-123F-4565-9164-39C4925E467B}', 'Downloads')}
    value_name, fallback = names[name.lower()]
    if os.name == 'nt':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as key:
                value, _ = winreg.QueryValueEx(key, value_name)
            path = Path(os.path.expandvars(value)).expanduser()
            if path.is_absolute():
                return path
        except (OSError, TypeError, ValueError):
            pass
    return Path.home() / fallback
