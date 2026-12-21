"""Serialize dashboard changes and island snapshots off the Qt thread."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import time
import sqlite3
import app_access

from PySide6.QtCore import QObject, Signal, Slot

from awareness.tasks import Tasks
from awareness.store import EventStore
from config import config

_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="today")


def request(data):
    op = data.get("op", "list")
    result = {"type": "today", "op": op}
    try:
        tasks = Tasks()
        if op != "list":
            values = {}
            if op == "attach":
                values["path"] = data["path"]
            if op in {"add", "edit"}:
                values = dict(title=data["title"], due=data.get("due") or None, step=data.get("step", ""))
            if op == "schedule":
                local = datetime.strptime(data["time"], "%Y-%m-%dT%H:%M")
                if datetime.fromtimestamp(local.timestamp()) != local:
                    raise ValueError("This time does not exist on your PC. Choose another time.")
                values["when"] = local.timestamp()
            if op == "add":
                item = tasks.add(data["title"], data.get("due") or None, data.get("step", ""))
            else:
                if type(data["id"]) is not int or type(data["revision"]) is not int:
                    raise ValueError("Refresh Today before changing this task.")
                item = tasks.change(data["id"], data["revision"], op, **values)
            result["changed"] = item and item["id"]
        result.update(tasks.today())
        files = app_access.allowed("files")
        for group in result["groups"].values():
            for task in group:
                task.pop("identity")
                task["attached"] = bool(task["note"])
                if not files:
                    task["note"] = None
    except ValueError as exc:
        result["error"] = str(exc)
    except (KeyError, TypeError, OverflowError, OSError, sqlite3.Error):
        result["error"] = "Couldn't load or update tasks. Refresh Today and check the saved list."
    return result


def island_snapshot():
    path = config.DATA_DIR / "awareness.sqlite3"
    now = time.time()
    day = datetime.fromtimestamp(now).date().isoformat()
    try:
        if not path.is_file():
            return {}
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.1)
        try:
            db.execute("BEGIN")
            reminders = EventStore.reminders(db) if config.AWARENESS_ENABLED else []
            count = 0
            if db.execute("SELECT 1 FROM state WHERE key='personal_tasks_version' AND value='1'").fetchone():
                count = db.execute("""SELECT count(*) FROM personal_tasks WHERE done=0
                    AND (due<=? OR date(remind_at,'unixepoch','localtime')<=?)""", (day, day)).fetchone()[0]
                row = db.execute("""SELECT remind_at,title,id FROM personal_tasks
                    WHERE done=0 AND remind_at>? ORDER BY remind_at,id LIMIT 1""", (now,)).fetchone()
                if row:
                    reminders.append(dict(due=row[0], text=row[1], task=row[2]))
            return dict(count=count, reminder=min((r for r in reminders if r["due"] > now),
                                                   key=lambda r: r["due"], default=None))
        finally:
            db.close()
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
        return {"error": "Today unavailable"}


class TodayWorker(QObject):
    finished = Signal(dict)

    @Slot(object)
    def submit(self, data):
        def run():
            result = island_snapshot() if data is None else request(data)
            try:
                self.finished.emit(result)
            except RuntimeError:
                pass  # The owning window closed while SQLite was busy.
        _worker.submit(run)
