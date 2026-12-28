
import pytest
from PySide6.QtCore import QObject

import app_access
from config import config
from desktop.assist import Assist
from executor.passage_search import search


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ALLOWED_DIRS", [str(tmp_path)])
    monkeypatch.setattr(config, "BLOCKED_PATHS", [])
    monkeypatch.setattr(app_access, "allowed", lambda key: True)
    return tmp_path


def test_invoice(folder):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    writer.add_blank_page(300, 300)
    page = writer.add_blank_page(300, 300)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 10 50 Td (Invoice A42 Paid by Alice) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    pdf = folder / "invoice-2.pdf"
    writer.write(str(pdf))
    (folder / "invoice-1.txt").write_text("A41 Paid by Bob")
    (folder / "invoice-3.pdf").write_bytes(b"broken")
    result = search(folder, "paid BY alice")
    assert len(result["rows"]) == 1
    hit = result["rows"][0]
    assert hit["path"] == str(pdf) and hit["page"] == 2 and "A42" in hit["excerpt"]
    assert len(search(folder, "invoice")["rows"]) == 3
    assert not search(folder, "", until="1999-01-01")["rows"]


def test_search_scope(folder, monkeypatch):
    (folder / ".env.txt").write_text("secret")
    (folder / "token.json").write_text("secret")
    sub = folder / "receipts"
    sub.mkdir()
    (sub / "one.md").write_text("paid\n in full")
    assert search(folder, "paid in")["rows"][0]["excerpt"] == "paid in full"
    assert not search(folder, "token")["rows"]
    assert not search(folder, "secret")["rows"]
    with pytest.raises(PermissionError):
        search(folder.parent, "anything")
    monkeypatch.setattr(app_access, "allowed", lambda key: False)
    with pytest.raises(PermissionError):
        search(folder, "anything")


class Bridge(QObject):
    def __init__(self):
        super().__init__()
        self.messages = []

    def publish(self, data):
        self.messages.append(data)


def test_discard_after_revoke(folder, monkeypatch):
    bridge = Bridge()
    assist = Assist(bridge)
    assist.folder = str(folder)
    epoch = assist.epoch
    assist.request({"op": "clear"})
    assist.complete(epoch, {"rows": ["private"]})
    assert bridge.messages == [{"type": "assist", "clear": True}]
    monkeypatch.setattr(app_access, "allowed", lambda key: False)
    assist.complete(assist.epoch, {"rows": ["private"]})
    assert assist.folder is None and "rows" not in bridge.messages[-1]


def test_review_cancel_and_expiry(folder, monkeypatch):
    bridge = Bridge()
    bridge.connected = False
    assist = Assist(bridge)
    source = dict(text="original", range=1)
    request = dict(op="apply", text="original")
    result = dict(source=source, preview="revised")
    assist.offer(result)
    assert not bridge.messages
    bridge.connected = True
    assist.show_offer()
    assert bridge.messages[-1]["canApply"] and bridge.messages[-1]["show"]
    assert "source" not in bridge.messages[-1]
    timers = []
    monkeypatch.setattr("desktop.assist.QTimer.singleShot", lambda delay, fn: timers.append(fn))
    monkeypatch.setattr(assist, "run", lambda fn: pytest.fail("cancelled edit"))
    assist.request(request)
    assist.request(dict(op="clear"))
    timers.pop()()
    for changed in (True, False):
        assist.offer(result)
        if not changed:
            assist.expires = 0
        assist.request(dict(request, text="edited" if changed else "original"))
        assert "expired" in bridge.messages[-1]["error"]
        assert not timers


@pytest.mark.parametrize("changed", ["window", "range", "text", "handle", "pid", "runtime", None])
def test_replace_only_same_selection(folder, monkeypatch, changed):
    import win32gui
    from executor import ui_inspector as ui
    source = dict(window=42, range=65536, text="a", handle=3, pid=4, runtime="control")
    current = source.copy()
    if changed:
        current[changed] = 99
    monkeypatch.setattr(ui, "selected_passage", lambda: current)
    monkeypatch.setattr(win32gui, "GetForegroundWindow", lambda: 42)
    monkeypatch.setattr(ui, "_edit_range", lambda *args: 65536)
    calls = []
    monkeypatch.setattr(ui, "_message", lambda *args: calls.append(args))
    assert not ui.replace_passage(source, "b", lambda: False)
    assert ui.replace_passage(source, "b") == (changed is None)
    assert len(calls) == int(changed is None)


@pytest.mark.parametrize("mode,accepted", [(0, False), (2, False), (3, False), (1, True), (0x15, True)])
def test_richedit_requires_explicit_plain_text(monkeypatch, mode, accepted):
    import win32gui
    import win32process
    from executor import ui_inspector as ui

    def focus(_, info):
        info._obj.focus = 22
        info._obj.active = 11
        return True

    monkeypatch.setattr(win32gui, "GetClassName", lambda _: "RichEdit50W")
    monkeypatch.setattr(win32process, "GetWindowThreadProcessId", lambda _: (77, 33))
    monkeypatch.setattr(ui.ctypes.windll.user32, "GetGUIThreadInfo", focus)
    monkeypatch.setattr(win32gui, "GetForegroundWindow", lambda: 11)
    monkeypatch.setattr(win32gui, "GetWindowLong", lambda *_: 0)
    monkeypatch.setattr(win32gui, "IsWindowEnabled", lambda _: True)
    monkeypatch.setattr(ui, "_message", lambda _, code: {0xD2: 0, 0x45A: mode, 0xB0: 65536}[code])
    assert ui._edit_range(22, 33) == (65536 if accepted else None)


def test_local_assist(folder, monkeypatch):
    from types import SimpleNamespace
    from brain import local_llm
    from desktop.assist import transform

    async def fake(text, options):
        assert text == "sample"
        return SimpleNamespace(text=options["system_instruction"])
    monkeypatch.setattr(local_llm, "generate_local", fake)
    for op in ("rewrite", "explain", "translate"):
        result = transform(op, "sample", "Hindi")
        assert op in result["preview"].lower()
    assert "error" in transform("translate", "sample", "")
    monkeypatch.setattr(app_access, "allowed", lambda key: False)
    assert "error" in transform("explain", "sample", "")


def test_region_never_grabs_full_desktop(folder, monkeypatch):
    from PySide6.QtCore import QRect, QSize
    from PySide6.QtGui import QImage
    from brain.vision import capture_region
    calls = []

    class Monitor:
        def size(self):
            return QSize(800, 600)

        def grabWindow(self, *args):
            calls.append(args)
            image = QImage(50, 30, QImage.Format_RGB32)
            image.fill(0)
            return image

    for area in (QRect(), QRect(-1, 0, 10, 20), QRect(790, 500, 50, 30)):
        with pytest.raises(ValueError):
            capture_region(Monitor(), area)
    area = QRect(100, 90, 50, 30)
    assert capture_region(Monitor(), area).startswith(b"\x89PNG")
    monkeypatch.setattr(app_access, "allowed", lambda key: False)
    with pytest.raises(ValueError):
        capture_region(Monitor(), area)
    assert calls == [(0, 100, 90, 50, 30)]


def test_region_requires_local_vision(folder, monkeypatch):
    from types import SimpleNamespace
    from brain import local_llm
    from desktop.assist import transcribe

    async def fake(prompt, image_bytes):
        assert image_bytes == b"region"
        return SimpleNamespace(text="Receipt")
    monkeypatch.setattr(local_llm, "generate_local", fake)
    assert transcribe(b"region") == {"passage": "Receipt"}
    monkeypatch.setattr(app_access, "allowed", lambda key: key == "screen")
    assert "error" in transcribe(b"region")
