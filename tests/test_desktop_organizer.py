import os
import time
import pytest
from executor import desktop_organizer as organizer
from executor.file_ops import FileOps


def test_review_and_apply(tmp_path, monkeypatch):
    from brain.planner import describe_action
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    documents = tmp_path / "Documents"
    monkeypatch.setattr(organizer, "user_folder", lambda name: desktop if name == "desktop" else documents)
    files = FileOps([str(desktop), str(documents)])
    for name in ("Screenshot (1).png", "receipt-April.pdf", "Active.docx", "Browser.lnk"):
        (desktop / name).write_bytes(b"sample")
    old = time.time() - 35 * 86400
    os.utime(desktop / "receipt-April.pdf", (old, old))
    action, prompt = organizer.plan_desktop(files)
    assert action.requires_permission and "Invoices and receipts" in describe_action(action)
    assert "Active.docx" not in prompt and len(list(desktop.iterdir())) == 4
    assert organizer.apply_desktop(files, action.parameters["moves"]).success
    assert (documents / "Desktop files/Invoices and receipts/receipt-April.pdf").is_file()
    assert (desktop / "Screenshots/Screenshot (1).png").is_file()
    assert (desktop / "Browser.lnk").exists() and (desktop / "Active.docx").exists()


def test_changed_file_stays_put(tmp_path, monkeypatch):
    monkeypatch.setattr(organizer, "user_folder", lambda name: tmp_path)
    files = FileOps([str(tmp_path)])
    shot = tmp_path / "Screenshot 1.png"
    shot.write_bytes(b"original")
    action, _ = organizer.plan_desktop(files)
    shot.write_bytes(b"new")
    assert not organizer.apply_desktop(files, action.parameters["moves"]).success
    assert shot.read_bytes() == b"new"

@pytest.mark.asyncio
async def test_spoken_command_routes_to_review(tmp_path, monkeypatch):
    from brain.zeno_brain import ZenoBrain
    from config import config
    monkeypatch.setattr(config, "ALLOWED_DIRS", [str(tmp_path)])
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    monkeypatch.setattr(organizer, "user_folder", lambda name: tmp_path)
    (tmp_path / "Screenshot 3.png").touch()
    response = await ZenoBrain().think("Hey Zeno, organise my desktop")
    assert response.kind == "action" and response.actions[0].requires_permission
    assert response.actions[0].action_type == "organize_desktop"
    assert (tmp_path / "Screenshot 3.png").exists()

def test_cleanup_undo_checks_each_file_and_keeps_conflicts(tmp_path, monkeypatch):
    from executor.desktop_data import set_setting
    desktop = tmp_path / "Desktop"
    pictures = tmp_path / "Pictures"
    desktop.mkdir()
    monkeypatch.setattr(organizer, "user_folder", lambda name: pictures if name == "pictures" else desktop)
    files = FileOps([str(desktop)])
    set_setting("screenshots", "Pictures")
    for name in ["one", "two", "three"]:
        (desktop / f"Screenshot {name}.png").write_text(name)
    action, _ = organizer.plan_desktop(files)
    assert organizer.apply_desktop(files, action.parameters["moves"]).success
    batch = organizer.cleanup_batches()[0]["batch"]
    (desktop / "Screenshot two.png").write_text("occupied")
    (pictures / "Screenshots/Screenshot three.png").write_text("edited")
    result = organizer.undo_cleanup(files, batch)
    assert not result.success and "Restored 1" in result.message
    assert (desktop / "Screenshot one.png").read_text() == "one"
    assert (desktop / "Screenshot two.png").read_text() == "occupied"
    assert organizer.cleanup_batches()[0]["count"] == 2
    assert (pictures / "Screenshots/Screenshot three.png").read_text() == "edited"


def test_partial_cleanup_remains_undoable(tmp_path, monkeypatch):
    monkeypatch.setattr(organizer, "user_folder", lambda key: tmp_path)
    files = FileOps([str(tmp_path)])
    for name in ["Screenshot A.png", "Screenshot B.png"]:
        (tmp_path / name).touch()
    action, _ = organizer.plan_desktop(files)
    (tmp_path / "Screenshot B.png").write_text("changed")
    assert not organizer.apply_desktop(files, action.parameters["moves"]).success
    assert organizer.undo_cleanup(files, organizer.cleanup_batches()[0]["batch"]).success
    assert (tmp_path / "Screenshot A.png").exists()


def test_undo_does_not_consume_a_move_still_in_progress(tmp_path, monkeypatch):
    import json
    from executor.desktop_data import database
    monkeypatch.setattr(organizer, "user_folder", lambda key: tmp_path)
    files = FileOps([str(tmp_path)])
    shot = tmp_path / "Screenshot A.png"
    shot.touch()
    action, _ = organizer.plan_desktop(files)
    move = action.parameters["moves"][0]
    with database() as db:
        db.execute("INSERT INTO moves(batch,source,destination,stamp) VALUES (?,?,?,?)",
                   ("recorded", move["source"], move["destination"], json.dumps(move["stamp"])))
    assert not organizer.undo_cleanup(files, "recorded").success
    assert organizer.cleanup_batches()[0]["count"] == 1
    (tmp_path / "Screenshots").mkdir()
    os.rename(shot, move["destination"])
    assert organizer.undo_cleanup(files, "recorded").success
    assert shot.is_file()
