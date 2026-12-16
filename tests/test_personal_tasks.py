import sqlite3
import pytest

from awareness.store import EventStore
from awareness.tasks import Tasks


def test_tasks_upgrade_restart_and_stale_edit(tmp_path):
    store = EventStore(tmp_path / 'awareness.sqlite3')
    store.set('reminders', [{'id': 'old', 'text': 'Coffee', 'due': 100}])
    tasks = Tasks(store)
    one = tasks.add('Report', '2026-12-15', 'Check figures')
    two = tasks.add('Report')
    restarted = Tasks(EventStore(store.path))
    assert restarted.items() == [one, two]
    assert restarted.store.get('reminders') == store.get('reminders')
    completed = restarted.change(one['id'], 1, 'done')
    with pytest.raises(ValueError, match='changed'):
        tasks.change(one['id'], 1, 'edit', title='Stale')
    assert tasks.items() == [two]
    assert tasks.items(True) == [completed]
    reopened = tasks.change(one['id'], 2, 'reopen')
    assert reopened['step'] == 'Check figures'
    tasks.change(one['id'], 3, 'delete')
    assert tasks.add('New task')['id'] > two['id']
    assert store.get('reminders')[0]['text'] == 'Coffee'


def test_rollback_on_failed_write_and_invalid_date():
    tasks = Tasks()
    item = tasks.add("Notes")
    with pytest.raises(ValueError):
        tasks.add("Notes", "2026-02-30")
    with tasks.store.connect() as db:
        db.execute("""CREATE TRIGGER stop_update BEFORE UPDATE ON personal_tasks
            BEGIN SELECT RAISE(ABORT,'write failed'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        tasks.change(item['id'], 1, "done")
    assert tasks.items() == [item]


def test_locked_database_and_future_version(monkeypatch):
    tasks = Tasks()
    connect = sqlite3.connect
    with tasks.write():
        monkeypatch.setattr(sqlite3, "connect", lambda path, timeout: connect(path, timeout=0))
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            tasks.add('Blocked')
    assert not tasks.items()
    tasks.store.set('personal_tasks_version', 2)
    with pytest.raises(ValueError, match="Update"):
        Tasks()


@pytest.mark.asyncio
async def test_desktop_task_requests_are_local_and_unambiguous(monkeypatch):
    from datetime import date, timedelta
    from unittest.mock import AsyncMock
    from brain.zeno_brain import ZenoBrain
    from desktop.engine import DesktopEngine
    from desktop.control import RunControl

    engine = DesktopEngine.__new__(DesktopEngine)
    engine.brain = ZenoBrain()
    reply = AsyncMock(return_value="Only chatting")
    monkeypatch.setattr(engine.brain, "_generate_conversational_reply", reply)

    async def command(text):
        return await engine.command(text, RunControl(), None, lambda *_: None)

    text = "Add a task to finish the project report tomorrow. Next step is to check the figures."
    saved = await command(text)
    assert "Saved #1 finish the project report" in saved
    assert str(date.today() + timedelta(days=1)) in saved
    assert Tasks().items()[0]['step'] == "check the figures"
    assert "Renamed" in await command("rename task 1 to Report")
    assert "Saved" in await command("add a task called Report")
    assert "Which task" in await command("Mark the report done")
    assert "Which task" in await command("Mark it done")
    assert "Completed #1" in await command("complete task 1")
    assert "Reopened #1" in await command("reopen task 1")
    assert "Completed #1" in await command("mark it done")
    assert "When is it due" in await command("add a task to proofread by Monday")
    assert "#2" in await command("list tasks")
    assert "native desktop" in (await engine.brain.think("list tasks")).message
    assert "native desktop" in (await engine.brain.think("complete task 2")).message
    assert not engine.brain.memory.get_recent_history()
    reply.assert_not_called()
    assert await command("Chat: add a task to order coffee") == "Only chatting"
    assert len(Tasks().items()) == 1


def test_task_commands_preserve_agent_and_checklist():
    from awareness.task_commands import parse
    for value in ("task: open Notepad", "create a checklist called Trip", "set an alarm at 7 AM"):
        assert parse(value) is None
