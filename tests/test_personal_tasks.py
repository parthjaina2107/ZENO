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


def test_private_alarm_restart_snooze_and_done(monkeypatch):
    import time
    from datetime import datetime
    from awareness.service import AwarenessService
    from config import config
    from awareness.task_commands import parse, execute

    now = datetime(2026, 12, 14, 16).timestamp()
    monkeypatch.setattr(time, 'time', lambda: now)
    monkeypatch.setattr(config, "QUIET_HOURS", "")
    monkeypatch.setattr(config, "PROACTIVE_DESKTOP", False)
    tasks = Tasks()
    tasks.add("Report", "2026-12-15")
    assert "alerts are off" in execute(parse("remind me about task 1 tomorrow at 9 AM"))[0]
    first = tasks.today()["next"]
    assert first['task'] == 1
    now = first["due"] + 3600
    tasks = Tasks()
    service = AwarenessService(tasks.store, [])
    service.last_spoken = -1000
    due = tasks.today()['groups']['Overdue']
    assert len(due) == 1 and not tasks.store.events()
    assert "Report" in execute(parse("what should I work on today?"))[0]
    service.handle_command('focus mode')
    assert not service.next_announcement(desktop=True)
    service.handle_command('resume updates')
    assert not service.next_announcement()
    assert "Report" in service.next_announcement(desktop=True)
    service.last_spoken = -1000
    assert not service.next_announcement(desktop=True)
    assert "Snoozed" in execute(parse("snooze task 1"))[0]
    snoozed = tasks.items()[0]
    assert snoozed['occurrence'] != due[0]['occurrence']
    assert snoozed['remind_at'] == now + 600
    now += 700
    tasks.change(1, snoozed['revision'], "done")
    assert not service.next_announcement(desktop=True)
    assert tasks.change(1, snoozed['revision']+1, "reopen")["remind_at"] is None


def test_reminder_transactions_and_passive_review(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from awareness.service import AwarenessService
    from config import config
    monkeypatch.setattr(config, "AWARENESS_ENABLED", True)
    tasks = Tasks()
    def schedule(n):
        AwarenessService(tasks.store, []).handle_command(f"remind me in 5 minutes to check {n}")
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(schedule, range(12)))
    assert len(tasks.today()['reminders']) == 12
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(tasks.store.collect_due, [10**10, 10**10]))
    assert not tasks.today()['reminders']
    assert len(tasks.store.events(pending=True)) == 12


def test_island_matches_today_after_sleep(monkeypatch):
    from desktop.today import island_snapshot, request
    import time
    from datetime import datetime
    now = datetime(2026, 12, 14, 23).timestamp()
    monkeypatch.setattr(time, "time", lambda: now)
    assert island_snapshot() == {}
    tasks = Tasks()
    tasks.add("Report", "2026-12-15")
    tasks.add("Second", "2026-12-14")
    tasks.change(1, 1, 'schedule', when=now + 7200)
    assert island_snapshot() == dict(count=1, reminder=tasks.today()['next'])
    now += 7400
    assert island_snapshot() == dict(count=2, reminder=None)
    assert len(request({})["groups"]["Overdue"]) == 2
    assert "error" in request(dict(op="done", id=1, revision=1))
    assert request(dict(op="done", id=1, revision=2))["changed"] == 1
    assert island_snapshot()["count"] == 1


@pytest.mark.asyncio
async def test_resume_note_rechecks_access_identity_and_approval(tmp_path, monkeypatch):
    from unittest.mock import AsyncMock, MagicMock
    from brain.zeno_brain import ZenoBrain
    from desktop.engine import DesktopEngine
    from desktop.control import RunControl
    from executor.task_executor import TaskExecutor
    from config import config
    import app_access

    monkeypatch.setattr(config, "ALLOWED_DIRS", [str(tmp_path)])
    monkeypatch.setattr("executor.system_ops.installed_application", lambda name: "fake-notepad")
    launch = MagicMock()
    monkeypatch.setattr("subprocess.Popen", launch)
    engine = DesktopEngine.__new__(DesktopEngine)
    engine.brain = ZenoBrain(executor=TaskExecutor())
    engine.permissions = MagicMock()
    tasks = Tasks()
    tasks.add("Report", step="Check totals")
    note = tmp_path / "report.md"
    note.write_text("Private")
    tasks.change(1, 1, 'attach', path=str(note))

    async def resume(approve):
        return await engine.command('resume task 1', RunControl(), approve, lambda *_: None)
    assert "Cancelled" in await resume(AsyncMock(return_value=False))
    launch.assert_not_called()
    approve = AsyncMock(return_value=True)
    assert 'Asked Notepad' in await resume(approve)
    assert str(note) in approve.await_args.args[0].description
    launch.assert_called_once_with(["fake-notepad", str(note)])
    assert not engine.brain.memory.get_recent_history()
    launch.reset_mock()
    app_access.set_choice("files", False)
    assert "App access" in await resume(approve)
    app_access.set_choice("files", True)

    async def swap(action):
        note.rename(tmp_path / 'old.md')
        note.write_text("Replacement")
        return True
    assert "changed" in await resume(swap)
    note.unlink()
    assert "Attach" in await resume(approve)
    launch.assert_not_called()
    tasks.change(1, 2, "detach")
    assert "Check totals" in await resume(approve)
    assert (tmp_path / 'old.md').read_text() == 'Private'
    assert not tasks.items()[0]['done']


@pytest.mark.asyncio
async def test_report_across_two_desktop_sessions(monkeypatch, tmp_path):
    from datetime import datetime
    import time
    from unittest.mock import AsyncMock, MagicMock
    from brain.zeno_brain import ZenoBrain
    from config import config
    from desktop.engine import DesktopEngine
    from desktop.control import RunControl
    from desktop.today import request
    from executor.task_executor import TaskExecutor

    clock = datetime(2026, 12, 14, 16).timestamp()
    monkeypatch.setattr(time, "time", lambda: clock)
    monkeypatch.setattr(config, "ALLOWED_DIRS", [str(tmp_path)])
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "mem.json"))
    monkeypatch.setattr("executor.system_ops.installed_application", lambda name: "fake-notepad")
    opened = MagicMock()
    monkeypatch.setattr("subprocess.Popen", opened)
    model = AsyncMock(side_effect=AssertionError("No provider needed"))
    monkeypatch.setattr("brain.zeno_brain.call_gemini_with_fallback", model)

    def launch():
        engine = DesktopEngine.__new__(DesktopEngine)
        engine.brain = ZenoBrain(executor=TaskExecutor())
        engine.permissions = MagicMock()
        return engine

    async def ask(text):
        return await engine.command(text, RunControl(), AsyncMock(return_value=True), lambda *_: None)

    engine = launch()
    reply = await ask("Add a task to finish the project report tomorrow. Next step is to check the figures.")
    assert "2026-12-15" in reply and "check the figures" in reply
    note = tmp_path / "Report.txt"
    note.write_text("Figures")
    assert request(dict(op="attach", id=1, revision=1, path=str(note)))["changed"] == 1
    assert "09:00" in await ask("Remind me about task one tomorrow at 9 AM")
    clock = datetime(2026, 12, 15, 10).timestamp()
    engine = launch()
    assert (await ask("What do I need to do today?")).count("project report") == 1
    assert len(request({})["groups"]["Overdue"]) == 1
    assert "Asked Notepad" in await ask("Resume task number one")
    opened.assert_called_once()
    assert "Completed" in await ask("Mark the project report done")
    assert not Tasks().items()
    assert request(dict(op="reopen", id=1, revision=4))["groups"]["Today"][0]["remind_at"] is None
    assert note.read_text() == "Figures"
    model.assert_not_awaited()
