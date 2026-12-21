"""Personal work items. No background polling, planner context or account needed."""
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import TypedDict
import math
import uuid
import time

from config import config
from .store import EventStore


class TodaySnapshot(TypedDict):
    groups: dict[str, list[dict]]
    reminders: list[dict]
    next: dict | None
    alerts: bool


def clean(value, size, label):
    if not isinstance(value, str) or len(value.strip()) > size or '\x00' in value:
        raise ValueError(f"Use up to {size} characters for {label}.")
    return " ".join(value.split())


def fields(title, due=None, step=""):
    title = clean(title, 200, "the title")
    if not title:
        raise ValueError("Give the task a title.")
    if due is not None:
        try:
            due = date.fromisoformat(due).isoformat()
        except (TypeError, ValueError):
            raise ValueError("Use a valid date like 2026-12-18.") from None
    return dict(title=title, due=due, step=clean(step, 500, "the next step"))


class Tasks:
    def __init__(self, store=None):
        self.store = store or EventStore(config.DATA_DIR / "awareness.sqlite3")
        with self.write() as db:
            version = db.execute("SELECT value FROM state WHERE key='personal_tasks_version'").fetchone()
            if not version:
                db.execute("""CREATE TABLE personal_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, due TEXT,
                    step TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0,
                    revision INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL, updated REAL NOT NULL,
                    note TEXT, identity TEXT, remind_at REAL, occurrence TEXT UNIQUE, announced REAL)""")
                db.execute("INSERT INTO state VALUES ('personal_tasks_version', '1')")
            elif version[0] != '1':
                raise ValueError("Update ZENO to open this task list.")

    @contextmanager
    def write(self):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def add(self, title, due=None, step="", *, source=None):
        data = fields(title, due, step)
        data['now'] = time.time()
        with self.write() as db:
            if source:
                db.execute("CREATE TABLE IF NOT EXISTS task_sources (source TEXT PRIMARY KEY, task INTEGER UNIQUE)")
                db.execute("""CREATE TRIGGER IF NOT EXISTS remove_task_source AFTER DELETE ON personal_tasks
                              BEGIN DELETE FROM task_sources WHERE task=OLD.id; END""")
                existing = db.execute("SELECT task FROM task_sources WHERE source=?", (source,)).fetchone()
                if existing:
                    return self.read(db, existing[0])
            task_id = db.execute("""INSERT INTO personal_tasks(title,due,step,created,updated)
                VALUES (:title,:due,:step,:now,:now)""", data).lastrowid
            if source:
                db.execute("INSERT INTO task_sources VALUES (?,?)", (source, task_id))
            return self.read(db, task_id)

    @staticmethod
    def read(db, task_id, revision=None):
        row = db.execute("SELECT * FROM personal_tasks WHERE id=?", (task_id,)).fetchone()
        if not row or (revision is not None and revision != row['revision']):
            raise ValueError("This task changed or is unavailable. Refresh the list and try again.")
        return dict(row)

    def items(self, done=False):
        with self.store.connect() as db:
            rows = db.execute("""SELECT * FROM personal_tasks WHERE done=?
                ORDER BY due IS NULL, due, remind_at IS NULL, remind_at, id""", (done,))
            return [dict(r) for r in rows]

    def change(self, task_id, revision, operation, **data):
        note = identity = None
        if operation == "attach":
            from executor.task_notes import reference
            note, identity = reference(data["path"])
        with self.write() as db:
            task = self.read(db, task_id, revision)
            if operation == "delete":
                db.execute("DELETE FROM personal_tasks WHERE id=?", (task_id,))
                return None
            if operation in ("done", "reopen"):
                task.update(done=int(operation == "done"), remind_at=None, occurrence=None, announced=None)
            elif operation == "edit":
                task.update(fields(data['title'], data.get('due'), data.get('step', '')))
            elif operation == "attach":
                task.update(note=note, identity=identity)
            elif operation == "detach":
                task.update(note=None, identity=None)
            elif operation == "tomorrow" and not task["done"]:
                task.update(due=(date.today() + timedelta(days=1)).isoformat(),
                            remind_at=None, occurrence=None, announced=None)
            elif not task['done'] and operation in ('schedule', 'snooze', 'dismiss'):
                when = None
                if operation == 'schedule':
                    when = data['when']
                    if not isinstance(when, (int, float)) or not math.isfinite(when) or when <= time.time():
                        raise ValueError("Choose a future reminder time.")
                    datetime.fromtimestamp(when)
                elif not task['occurrence']:
                    raise ValueError("There is no reminder for this task.")
                elif operation == 'snooze':
                    when = time.time() + 600
                task.update(remind_at=when, occurrence=uuid.uuid4().hex if when else None, announced=None)
            else:
                raise ValueError("Unknown task operation.")
            task["updated"] = time.time()
            db.execute("""UPDATE personal_tasks SET title=:title, due=:due, step=:step,
                done=:done, updated=:updated, revision=revision+1, note=:note, identity=:identity,
                remind_at=:remind_at, occurrence=:occurrence, announced=:announced WHERE id=:id""", task)
            return self.read(db, task_id)

    def today(self) -> TodaySnapshot:
        now = time.time()
        today = datetime.fromtimestamp(now).date().isoformat()
        with self.store.connect() as db:
            db.execute("BEGIN")
            tasks = [dict(r) for r in db.execute("SELECT * FROM personal_tasks ORDER BY id")]
            reminders = self.store.reminders(db) if config.AWARENESS_ENABLED else []
        groups = {label: [] for label in ("Overdue", "Today", "Later", "Completed")}
        upcoming = [r for r in reminders if r['due'] > now]
        for task in tasks:
            alert = task["remind_at"]
            alert_day = datetime.fromtimestamp(alert).date().isoformat() if alert else None
            day = min(filter(None, [alert_day, task["due"]]), default=None)
            if task["done"]:
                group = "Completed"
            elif (day and day < today) or (alert and alert <= now):
                group = "Overdue"
            else:
                group = "Today" if day == today else "Later"
            groups[group].append(task)
            if alert and alert > now:
                upcoming.append(dict(due=alert, text=task["title"], task=task["id"]))
        for items in groups.values():
            items.sort(key=lambda r: (r["remind_at"] or float("inf"), r["due"] or "9999-12-31", r["id"]))
        return TodaySnapshot(groups=groups, reminders=sorted(reminders, key=lambda r: r["due"]),
                    next=min(upcoming, key=lambda r: r["due"], default=None),
                    alerts=config.AWARENESS_ENABLED and config.PROACTIVE_DESKTOP)
