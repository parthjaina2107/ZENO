from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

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
