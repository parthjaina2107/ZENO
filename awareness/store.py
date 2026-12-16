"""Bounded, persistent event inbox. Notifications are data, never executable tasks."""
import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


class EventStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, source TEXT, title TEXT, body TEXT, priority INTEGER, created REAL, announced INTEGER)')
            if 'feature' not in {row['name'] for row in db.execute('PRAGMA table_info(events)')}:
                db.execute('ALTER TABLE events ADD COLUMN feature TEXT')
            db.execute('CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT)')
            db.execute("""CREATE TABLE IF NOT EXISTS research (
                topic TEXT PRIMARY KEY COLLATE NOCASE, hours INTEGER NOT NULL,
                due REAL NOT NULL, claim TEXT, seen TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'Awaiting first check')""")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def contains(self, event_id):
        with self.connect() as db:
            return db.execute('SELECT 1 FROM events WHERE id=?', (event_id,)).fetchone() is not None

    def get(self, key, default=None):
        with self.connect() as db:
            row = db.execute('SELECT value FROM state WHERE key=?', (key,)).fetchone()
        return json.loads(row['value']) if row else default

    def set(self, key, value):
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO state VALUES (?,?)', (key, json.dumps(value)))

    @staticmethod
    def reminders(db):
        row = db.execute("SELECT value FROM state WHERE key='reminders'").fetchone()
        return json.loads(row[0]) if row else []

    @contextmanager
    def edit_reminders(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            items = self.reminders(db)
            yield db, items
            db.execute("INSERT OR REPLACE INTO state VALUES ('reminders',?)", (json.dumps(items),))

    def collect_due(self, now):
        """Transfer legacy alarms and reminders to the event inbox in one transaction."""
        with self.edit_reminders() as (db, items):
            due = [item for item in items if item['due'] <= now]
            items[:] = [item for item in items if item['due'] > now]
            db.executemany("""INSERT OR IGNORE INTO events
                (id,source,title,body,priority,created,announced)
                VALUES (?,'Reminders',?,'',1,?,0)""",
                [('Reminders:' + r['id'], r['text'][:300], now) for r in due])
            return due

    def claim_task_alert(self, now):
        """Private desktop-only occurrence. Never publish the title in the shared inbox."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute("SELECT 1 FROM state WHERE key='personal_tasks_version' AND value='1'").fetchone():
                return
            row = db.execute("""SELECT occurrence,title FROM personal_tasks
                WHERE done=0 AND remind_at<=? AND announced IS NULL ORDER BY remind_at,id LIMIT 1""",
                (now,)).fetchone()
            if row:
                db.execute("UPDATE personal_tasks SET announced=? WHERE occurrence=?", (now, row[0]))
                return row[1]

    def add(self, event, announced=False, feature=None):
        with self.connect() as db:
            db.execute('INSERT OR IGNORE INTO events (id,source,title,body,priority,created,announced,feature) VALUES (?,?,?,?,?,?,?,?)', (
                event['id'], event['source'][:120], event['title'][:300], event.get('body', '')[:1500],
                event.get('priority', 0), event.get('created', time.time()), int(announced), feature))

    def events(self, pending=False, limit=100):
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                'SELECT * FROM events WHERE created>? ' + ('AND announced=0 ' if pending else '')
                + 'ORDER BY priority DESC, created DESC LIMIT ?', (time.time() - 86400, limit))]

    def acknowledge(self, ids):
        with self.connect() as db:
            db.executemany('UPDATE events SET announced=1 WHERE id=?', [(value,) for value in ids])

    def prune(self):
        with self.connect() as db:
            db.execute('DELETE FROM events WHERE created<?', (time.time() - 7 * 86400,))
            db.execute('DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY created DESC LIMIT 1000)')
