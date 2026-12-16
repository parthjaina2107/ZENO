from pathlib import Path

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
