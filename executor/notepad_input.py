"""Target Notepad's editable document and verify pasted text through accessibility."""
import time
import sys
from contextlib import contextmanager


@contextmanager
def automation_thread():
    """Initialize COM on each executor thread, including reused pool workers."""
    if sys.platform != "win32":
        yield
        return
    import pythoncom
    try:
        pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
    except pythoncom.com_error as error:
        if getattr(error, "hresult", None) != -2147417850:  # RPC_E_CHANGED_MODE, already initialized as STA
            raise
        yield
        return
    try:
        yield
    finally:
        pythoncom.CoUninitialize()


class NotepadInput:
    def find_editor(self, timeout=8):
        from pywinauto import Desktop
        import psutil
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            candidates = []
            for window in Desktop(backend="uia").windows():
                try:
                    if psutil.Process(window.element_info.process_id).name().lower() == "notepad.exe" and window.is_visible():
                        candidates.append(window)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            active = [window for window in candidates if window.is_active()]
            windows = active if len(active) == 1 else candidates
            if len(windows) == 1:
                window = windows[0]
                editors = [c for c in window.descendants() if c.element_info.control_type in ("Document", "Edit") and c.is_visible() and c.is_enabled()]
                documents = [c for c in editors if c.element_info.control_type == "Document"]
                editors = documents or editors
                if len(editors) == 1:
                    return window, editors[0]
            elif len(windows) > 1:
                raise RuntimeError("Several Notepad windows are open. Focus the intended window before typing.")
            time.sleep(0.2)
        raise RuntimeError("Notepad's editable document did not become ready.")

    @staticmethod
    def read(editor):
        try:
            return editor.iface_value.CurrentValue
        except Exception:
            return editor.iface_text.DocumentRange.GetText(-1)

    @staticmethod
    def normalized(text):
        return text.replace("\r\n", "\n").rstrip("\r")

    @staticmethod
    def identity(window, editor):
        # UIA runtime IDs distinguish documents that share a top-level HWND.
        ids = tuple(editor.element_info.runtime_id or ())
        items = window.descendants(control_type="TabItem")
        tabs = [tab for tab in items if tab.iface_selection_item.CurrentIsSelected]
        if items and not tabs:
            raise ValueError("Cannot identify the selected Notepad tab.")
        if not ids or len(tabs) > 1:
            raise ValueError("Cannot identify the active Notepad document.")
        if tabs:
            tab_id = tuple(tabs[0].element_info.runtime_id or ())
            if not tab_id:
                raise ValueError("Cannot identify the selected tab.")
            return ids, tab_id
        return ids, ()

    @automation_thread()
    def current_id(self, target):
        window, editor = self.find_editor(timeout=2)
        if window.handle != target[0]:
            raise ValueError("The selected Notepad window changed.")
        return self.identity(window, editor)

    @automation_thread()
    def paste(self, text, clipboard, keyboard, target=None, editor_id=None):
        from .system_ops import check_input_target
        window, editor = self.find_editor()
        if editor_id and self.identity(window, editor) != editor_id:
            raise ValueError("The selected Notepad document changed.")
        before = self.normalized(self.read(editor))
        if target:
            check_input_target(target)
            if window.handle != target[0]:
                raise ValueError("The selected Notepad window changed.")
        window.set_focus()
        editor.set_focus()
        # Append explicitly instead of replacing an existing selection or document.
        if target:
            check_input_target(target)
        if editor_id and self.current_id(target) != editor_id:
            raise ValueError("The selected Notepad document changed.")
        keyboard.hotkey("ctrl", "end")
        old_clipboard = clipboard.paste()
        try:
            clipboard.copy(text)
            if target:
                check_input_target(target)
            if editor_id and self.current_id(target) != editor_id:
                raise ValueError("The selected Notepad document changed.")
            if target:
                check_input_target(target)
            keyboard.hotkey("ctrl", "v")
            deadline = time.monotonic() + 4
            expected = self.normalized(before + text)
            while time.monotonic() < deadline:
                after = self.normalized(self.read(editor))
                if after == expected:
                    return {"verified": True, "application": "notepad", "window_handle": window.handle, "characters": len(text)}
                time.sleep(0.1)
            raise RuntimeError("Notepad did not contain the expected text after paste. Clipboard was restored; no retry was sent.")
        finally:
            clipboard.copy(old_clipboard)
