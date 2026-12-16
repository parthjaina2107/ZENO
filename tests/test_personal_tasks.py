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
