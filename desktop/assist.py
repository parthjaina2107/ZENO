"""Session-only desktop tools. Discard late worker replies on reset."""
from threading import Thread
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtWidgets import QFileDialog

import app_access
from executor.passage_search import FileOps, permitted, search


class Assist(QObject):
    finished = Signal(int, dict)

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge = bridge
        self.finished.connect(self.complete)
        self.epoch = 0
        self.reset()

    def publish(self, **values):
        self.bridge.publish(dict(type="assist", **values))

    def reset(self):
        self.epoch += 1
        self.busy = False
        self.folder = None

    def run(self, work):
        epoch = self.epoch
        self.busy = True

        def worker():
            try:
                result = work()
            except Exception:
                result = dict(error="Could not complete this request. Check the source and App access.")
            if self.epoch == epoch:
                self.finished.emit(epoch, result)
        Thread(target=worker, daemon=True).start()

    @Slot(int, dict)
    def complete(self, epoch, result):
        if self.epoch != epoch:
            return
        self.busy = False
        if "rows" in result or not result:
            if not app_access.allowed("files") or not result:
                self.reset()
                self.publish(clear=True)
                return
        self.publish(**result)

    def request(self, data):
        op = data.get("op")
        if op == "clear":
            self.reset()
            self.publish(clear=True)
            return
        if self.busy:
            return
        if not app_access.allowed("files"):
            self.reset()
            self.publish(clear=True, error=app_access.denial("files"))
            return
        if op == "folder":
            epoch = self.epoch
            chosen = QFileDialog.getExistingDirectory(None, "Search a permitted folder")
            if epoch != self.epoch:
                return
            if chosen:
                try:
                    if not permitted(FileOps(), Path(chosen)):
                        raise PermissionError
                except OSError:
                    self.publish(error="Choose a permitted local folder under Desktop, Documents or Downloads.")
                    return
                self.folder = chosen
            self.publish(folder=self.folder or "")
        elif op == "search" and self.folder:
            folder, epoch = self.folder, self.epoch
            self.run(lambda: search(folder, data["query"], data["since"], data["until"],
                                    lambda: epoch == self.epoch))
        else:
            self.publish(error="Choose a folder first.")
