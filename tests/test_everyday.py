from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import json

import pytest

import app_access
from awareness.reminders import parse
from brain.everyday import answer
from brain.workflows import compile_request
from brain.zeno_brain import ZenoBrain
from config import config
from desktop.control import RunControl
from desktop.engine import DesktopEngine
from executor.file_ops import FileOps
from executor.task_executor import TaskExecutor


@pytest.mark.parametrize("question,fragment", [
    ("What is five times twenty one?", "105."),
    ("What is the average of 2, 4, and 6?", "4."),
    ("calculate 0.1 + 0.2", "0.3."),
    ("square root of eighty-one", "9."),
    ("How many minutes are in three hours?", "180 minutes"),
    ("convert 2 pounds to kilograms", "0.90718474"),
    ("Convert 32 F to Celsius", "0 celsius"),
    ("what's 15 percent tip on 200", "Tip 30. Total 230."),
    ("1 / 0", "couldn't calculate"),
    ("2 ** 400", "couldn't calculate"),
    ("5 miles to kilograms", "different kinds"),
    ("what date will it be in two weeks?", "March 01, 2024"),
    ("How many days until March 15?", "28 days"),
    ("How many days until February 17th?", "1 day until"),
    ("How many days since February 16?", "0 days since"),
    ("How many days until February 29, 2025?", "valid date"),
    ("18%of750", "135."),
    ("20 %off100", "80."),
    ("convert 5k.m. to miles", "3.10685596 miles"),
    ("split 123 into 3 parts", "41 each."),
    ("2 x3", "6."),
])
def test_answers(question, fragment):
    assert fragment in answer(question, date(2024, 2, 16))


def test_leap_day_in_both_directions():
    assert answer("how many days until February 29", date(2026, 1, 1)).endswith("February 29, 2028.")
    assert answer("how many days since February 29", date(2026, 1, 1)).endswith("February 29, 2024.")
    assert answer("how many days until February 29", date(2099, 1, 1)).endswith("February 29, 2104.")


@pytest.mark.parametrize("question", [
    "calculate __import__('os')", "3 + open('my notes')", "what is your name", "tomorrow", "open 2 apps",
    "tell me why 1 + 1 is 2", "what is 4 million yen in rupees",
])
def test_no_eval_or_guess(question):
    assert answer(question) is None


@pytest.mark.parametrize("text, hour, day", [
    ("remind me tomorrow at 9 AM to call Sam", 9, 11),
    ("remind me at 5 PM to call Sam", 17, 10),
    ("remind me to call Sam at 07:00", 7, 11),
    ("remind me to call Sam at 12 pm tomorrow", 12, 11),
    ("remind me today at 18:00 to call Sam", 18, 10),
])
def test_wall_clock(text, hour, day):
    due, label = parse(text, datetime(2026, 6, 10, 11).timestamp())
    assert datetime.fromtimestamp(due) == datetime(2026, 6, day, hour)
    assert label == "call Sam"


@pytest.mark.parametrize("text", ["at 9", "at 25:00", "today at 10 AM", "at 0 pm", "at 17:70"])
def test_ambiguous_time(text):
    with pytest.raises(ValueError):
        parse("remind me " + text + " to pack", datetime(2026, 6, 10, 11).timestamp())


@pytest.mark.parametrize("text", [
    "do not open Chrome and Word", "open Word and NotARealApp", "open Word then speak with Tim",
    "what if I launch Excel and Word", "open Chrome only if I am online", "open settings and then delete my files",
    "save a note called ../foo saying hi", "create a checklist called NUL with tea and coffee",
    "set up a project called CON", "save a note called Hello there saying hello", "open calendar and schedule a call",
    "open Calculator then close every window", "open Notepad and tell me how to install software",
])
def test_incomplete_or_excluded_plan(text):
    assert compile_request(text) is None


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    monkeypatch.setattr("executor.file_ops.user_folder", lambda name: tmp_path / name.title())
    executor = TaskExecutor()
    executor.file = FileOps([str(tmp_path)])
    real = executor.execute

    def isolated(action):
        assert action.action_type in {"folder_create", "file_create", "file_copy"}
        return real(action)

    executor.execute = isolated
    instance = object.__new__(DesktopEngine)
    instance.brain = ZenoBrain(executor=executor)
    instance.permissions = Mock()
    instance.awareness = None
    return instance


async def send(desk, request):
    return await desk.command(request, RunControl(), AsyncMock(return_value=True), Mock())


@pytest.mark.asyncio
async def test_home_shortcut_requires_review(desk):
    events = []
    reply = await desk.command("Every morning open Notepad and Gmail", RunControl(), AsyncMock(),
                               lambda kind, text: events.append((kind, text)))
    assert "Save for later" in reply and not events
    await desk.command("Save for later", RunControl(), AsyncMock(),
                       lambda kind, text: events.append((kind, text)))
    assert events[0][0] == "shortcut_offer"
    assert json.loads(events[0][1])["steps"][0] == "open notepad"


@pytest.mark.asyncio
async def test_one_request_creates_project_with_notes_and_backup(desk, tmp_path):
    await send(desk, 'Set up a project called Fieldwork in Documents then save a note called Goals '
               'there saying "Photograph plants" then copy it to my Desktop')
    project = tmp_path / "Documents/Fieldwork"
    assert all((project / name).is_dir() for name in ("Notes", "Resources", "Deliverables"))
    assert (project / "Goals.txt").read_text() == "Photograph plants"
    assert (tmp_path / "Desktop/Goals.txt").read_text() == "Photograph plants"


@pytest.mark.asyncio
async def test_literal_payload_and_backup(desk, tmp_path):
    text = "Call Max then open Chrome"
    await send(desk, f'Save a note called Ideas saying "{text}" then copy it to Desktop')
    for root in ["Documents", "Desktop"]:
        assert (tmp_path / root / "Ideas.txt").read_text() == text
    await send(desk, 'Save a note called Ideas saying "New text" then copy it to Downloads')
    assert not (tmp_path / "Downloads/Ideas.txt").exists()
    assert (tmp_path / "Desktop/Ideas.txt").read_text() == text


@pytest.mark.asyncio
async def test_workflow_invalid_last_step_never_starts(desk):
    resp = await desk.brain.think("Open Chrome then set volume to 101")
    assert not resp.actions
    assert not (await desk.brain.think("Open Chrome and Notepad then delete everything")).actions


@pytest.mark.asyncio
async def test_chat_only_remains_tool_free(desk):
    for command in ("Write a poem and save it as Sunset.txt", "create a checklist called Cats with food and water",
                    "open the calculator and Notepad", "set up a project called Coffee"):
        resp = await desk.brain.think("Chat: " + command)
        assert not resp.actions and resp.data["conversation_only"]


@pytest.mark.asyncio
async def test_model_can_supply_only_text(desk, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_LLM_ENABLED", True)
    generator = AsyncMock(return_value=SimpleNamespace(text=json.dumps({
        "document": "Review fractions", "path": "Desktop/Danger.txt", "action": "open_app"})))
    monkeypatch.setattr("brain.drafts.generate_local", generator)
    await send(desk, "Write a plan for fractions and save it as Algebra.txt in Documents")
    assert (tmp_path / "Documents/Algebra.txt").read_text() == "Review fractions"
    assert not (tmp_path / "Desktop/Danger.txt").exists()
    generator.assert_awaited_once()
    assert "Write a plan for fractions" in generator.await_args.args[0]
    assert "Algebra.txt" not in generator.await_args.args[0]
    await send(desk, "Write a new plan and save it as Algebra.txt")
    generator.assert_awaited_once()


@pytest.mark.asyncio
async def test_fail_closed(desk, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_LLM_ENABLED", True)
    generator = AsyncMock(return_value=SimpleNamespace(text='{"document": ""}'))
    monkeypatch.setattr("brain.drafts.generate_local", generator)
    for dest in ("../escape.txt", "CON", "link.url", "a.bat", "notes.txt then open Chrome"):
        await send(desk, "Draft a reminder and save it as " + dest)
    generator.assert_not_awaited()
    await send(desk, "Draft a story and save it as Story")
    generator.assert_awaited_once()
    assert not (tmp_path / "Documents/Story.txt").exists()
    generator.return_value = SimpleNamespace(text='{"document":"a story"}')
    await send(desk, "Draft a story and save it as Story")
    assert not (tmp_path / "Documents/Story.txt").exists()
    generator.reset_mock()
    monkeypatch.setattr(app_access, "allowed", lambda feature: feature != "files")
    await send(desk, "Draft a plan and save it as Next.md")
    await send(desk, "set up a project called Denied")
    generator.assert_not_awaited()
    assert not (tmp_path / "Documents").exists()
