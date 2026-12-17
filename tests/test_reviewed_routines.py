from types import SimpleNamespace
from threading import Event

import pytest
import app_access
from executor import report_routine as reports

from config import config
from desktop.workflows import expand_steps, reusable_step, save_routine, workflow_actions


@pytest.fixture
def profile(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "profile")
    return tmp_path


def test_review_and_bind(profile):
    saved = ["open note Documents/{project}/{week}.md"]
    save_routine("Notes", saved)
    concrete = expand_steps(saved, dict(project="Team A", week="W14"))
    assert concrete == ["open note Documents/Team A/W14.md"]
    actions = workflow_actions("run routine notes", None, (saved, concrete))
    assert actions[0].parameters["path"] == "Documents/Team A/W14.md"
    with pytest.raises(ValueError):
        workflow_actions("run routine notes", None)
    save_routine("notes", ["open notepad"])
    with pytest.raises(ValueError):
        workflow_actions("run routine notes", None, (saved, concrete))


@pytest.mark.parametrize("value", ["../escape", "ok\nclose notepad", "a:b", "", "{more}", "X"*81])
def test_bad_input(value):
    with pytest.raises(ValueError):
        expand_steps(["open folder Documents/{project}"], dict(project=value))
    with pytest.raises(ValueError):
        expand_steps(["open https://{project}.example"], dict(project=value))


def test_capture_allowlist():
    def step(kind, **params):
        return reusable_step(SimpleNamespace(action_type=kind, parameters=params))
    assert step("open_app", app_name="notepad") == "open notepad"
    assert step("open_work_folder", path="Documents") == "open folder Documents"
    assert not step("open_work_folder", path="Documents/Private")
    assert not step("open_url", url="https://example.org/?key=secret")
    assert not step("type_text", text="secret")
    assert not step("close_app", process_name="notepad")


@pytest.fixture
def documents(profile, monkeypatch):
    path = profile / "Documents"
    path.mkdir()
    monkeypatch.setattr(config, "ALLOWED_DIRS", [str(path)])
    monkeypatch.setattr(config, "BLOCKED_PATHS", [])
    monkeypatch.setattr(reports, "user_folder", lambda _: path)
    monkeypatch.setattr(app_access, "allowed", lambda _: True)
    return path


def test_resume_after_publishing(documents, monkeypatch):
    stop = Event()
    report = reports.prepare("W20", "Finished", "Present")
    assert not list(documents.iterdir())
    create = reports.FileOps.file_create
    calls = []

    def interrupted(*args):
        calls.append(1)
        result = create(*args)
        stop.set()
        return result
    monkeypatch.setattr(reports.FileOps, "file_create", interrupted)
    with pytest.raises(ValueError, match="Stopped"):
        reports.publish(report, stop)
    result = reports.publish(reports.prepare("W20", "Finished", "Present"), Event())
    assert result["draft"] == report.text
    assert len(list(documents.iterdir())) == len(calls) == 1
    assert reports.publish(report, Event()) == result
    path = next(documents.iterdir())
    path.write_text("Changed")
    with pytest.raises(ValueError, match="verification"):
        reports.publish(report, Event())
    assert path.read_text() == "Changed"
    path.unlink()
    with pytest.raises(ValueError, match="missing"):
        reports.publish(report, Event())


def test_existing_report_and_revoked_access(documents, monkeypatch):
    from pathlib import Path
    report = reports.prepare("W01", "Highlights", "Actions")
    Path(report.path).write_text(report.text, encoding="utf8")
    with pytest.raises(ValueError, match="already exists"):
        reports.publish(report, Event())
    with pytest.raises(ValueError):
        reports.prepare("../W01", "Highlights", "Actions")
    monkeypatch.setattr(app_access, "allowed", lambda _: False)
    with pytest.raises(ValueError):
        reports.publish(report, Event())


def test_dry_run_approval_bound_to_contents(documents):
    from desktop.reports import Reports
    from PySide6.QtCore import QObject
    bridge = QObject()
    events = []
    bridge.publish = events.append
    controller = Reports(bridge)
    data = dict(label="Monday", done="Invoice", next="Call")
    controller.request(dict(op="preview", **data))
    assert "Invoice" in events[-1]["preview"]
    controller.request(dict(data, op="write", done="Other"))
    assert "error" in events[-1]
    controller.request(dict(op="write", **data))
    assert "error" in events[-1] and not list(documents.iterdir())
