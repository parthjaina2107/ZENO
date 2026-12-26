"""Isolate on-demand provider reads from the island countdown and local task edits."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hashlib
import time

from PySide6.QtCore import QObject, Signal, Slot, QUrl
from PySide6.QtGui import QDesktopServices

import app_access
from awareness import day_plan
from awareness.tasks import Tasks

_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="day-plan")


def fresh(data):
    return (data["day"] == date.today().isoformat() and 0 <= time.time()-data["created"] < 300
            and all(not section or section["status"] != "Updated" or
                    (day_plan.connected(provider) and 0 <= time.time()-section["checked"] < 300)
                    for provider, section in (("calendar", data["calendar"]), ("gmail", data["mail"]))))


class Planning(QObject):
    finished = Signal(object)

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge = bridge
        self.current = None
        self.pending = False
        self.generation = 0
        self.finished.connect(self.receive)

    def reset(self):
        self.current = None
        self.generation += 1

    def request(self, data):
        mode = data.get("mode")
        if mode == "clear":
            self.reset()
            return
        if self.pending:
            self.bridge.publish(dict(type="day_error", text="A review is in progress. Try again shortly."))
            return
        if mode in ("plan", "morning", "evening"):
            self.reset()
            self.submit(lambda: day_plan.plan(mode))
            return
        if not self.current or not fresh(self.current) or not self.current["mail"]:
            self.bridge.publish(dict(type="day_error", text="Refresh your plan first."))
            return
        item = next((r for r in self.current["mail"]["rows"] if r["key"] == data.get("key")), None)
        if not item:
            return
        if mode == "open":
            if not app_access.allowed("browser"):
                self.bridge.publish(dict(type="day_error", text=app_access.denial("browser")))
                return
            QDesktopServices.openUrl(QUrl("https://mail.google.com/mail/#all/" + item["key"]))
        elif mode == "save":
            def save():
                if not day_plan.connected("gmail"):
                    raise ValueError
                task = Tasks().add("Follow up — " + item["subject"], date.today().isoformat(),
                                   source=hashlib.sha256(("gmail:" + item["key"]).encode()).hexdigest())
                return {"saved": task["id"]}
            self.submit(save)

    def submit(self, operation):
        self.pending = True
        generation = self.generation

        def work():
            try:
                result = operation()
            except Exception:
                result = None
            try:
                self.finished.emit((generation, result))
            except RuntimeError:
                pass
        _pool.submit(work)

    @Slot(object)
    def receive(self, payload):
        self.pending = False
        generation, result = payload
        if generation != self.generation:
            return
        if result and "saved" in result:
            self.bridge.task_changed.emit()
            self.bridge.publish(dict(type="day_saved", id=result["saved"]))
        elif result and fresh(result):
            self.current = result
            self.bridge.publish(dict(type="day_result", **result))
        else:
            self.bridge.publish(dict(type="day_error", text="Plan unavailable. Check access and retry."))
