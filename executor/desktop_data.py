"""Per-user desktop workflow state, separate from request history."""
import json
import sqlite3
from contextlib import contextmanager

from config import config


@contextmanager
def database():
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(config.DATA_DIR / "desktop-workflows.sqlite3", timeout=3)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS routines (name TEXT PRIMARY KEY COLLATE NOCASE, steps TEXT NOT NULL)")
            db.execute("""CREATE TABLE IF NOT EXISTS moves (
                id INTEGER PRIMARY KEY, batch TEXT NOT NULL, source TEXT NOT NULL,
                destination TEXT NOT NULL, stamp TEXT NOT NULL)""")
            yield db
    finally:
        db.close()


def setting(key, default=None):
    with database() as db:
        row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default


def set_setting(key, value):
    with database() as db:
        db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))


def routines():
    with database() as db:
        return {row["name"]: json.loads(row["steps"]) for row in db.execute("SELECT * FROM routines ORDER BY name")}
