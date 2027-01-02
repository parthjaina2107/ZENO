"""Desktop-only previews, cancellation and single-use report approvals."""
from threading import Thread
from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtWidgets import QFileDialog
import app_access
from executor.report_notes import read_notes, read_result

from executor.agent_runner import TaskRun, coordinator
from executor.report_routine import prepare, publish
from executor.product_pages import compare


class Reports(QObject):
    finished = Signal(object, object)

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge = bridge
        self.run = None
        self.preview = None
        self.sources = ()
        self.notes = ()
        self.picker = None
        self.finished.connect(self.receive)

    def send(self, **data):
        self.bridge.publish(dict(type="report_state", **data))

    def reset(self):
        if self.picker:
            self.picker.reject()
        if self.run:
            self.run.cancelled.set()
            self.run = None
        self.preview = None
        self.sources = ()
        self.notes = ()
        self.send(clear=True)

    def request(self, data):
        op = data.get("op")
        if op == "clear":
            self.reset()
            return
        if op == "stop":
            if self.run:
                self.run.cancelled.set()
            return
        if self.run or self.picker:
            return
        preview, self.preview = self.preview, None
        try:
            if op in {"notes", "result"}:
                if not app_access.allowed("files"):
                    raise ValueError(app_access.denial("files"))
                if self.notes or data.get("done") or data.get("next"):
                    raise ValueError("Clear the form before importing notes so edits are preserved.")
                if op == "result":
                    record = self.bridge.assist.take_result(data.get("id"))
                    if not record:
                        raise ValueError("That result expired. Search again in Assist.")
                    self.submit(lambda cancel: dict(imported=read_result(record, cancel)))
                    return
                picker = QFileDialog(self.bridge.parent(), "Choose report notes")
                picker.setFileMode(QFileDialog.FileMode.ExistingFiles)
                picker.setNameFilter("Notes (*.txt *.md)")
                self.picker = picker

                def picked(result):
                    self.picker = None
                    paths = picker.selectedFiles() if result else []
                    picker.deleteLater()
                    if paths:
                        self.submit(lambda cancel: dict(imported=read_notes(paths, cancel)))
                    else:
                        self.send(error="No notes selected.")

                picker.finished.connect(picked)
                picker.open()
                return
            urls = data.get("urls", ["", ""])
            if op == "compare":
                self.sources = ()
                self.submit(lambda cancel: dict(products=compare(urls, cancel)))
                return
            if urls == ["", ""]:
                self.sources = ()
            elif urls != [item.url for item in self.sources] or not self.sources:
                raise ValueError("Compare both product pages first or remove both links.")
            report = prepare(data.get("label"), data.get("done"), data.get("next"), self.sources, self.notes)
            if op == "preview":
                self.preview = report
                self.send(path=report.path, preview=report.text)
            elif op == "write" and preview == report:
                self.submit(lambda cancel: publish(report, cancel))
            else:
                self.send(error="Review the report before saving.")
        except (ValueError, OSError) as exc:
            self.send(error=str(exc))

    def submit(self, work):
        run = TaskRun("Reviewed report", "desktop")
        if not coordinator.begin(run):
            self.send(error="Another task is running. Try again when it finishes.")
            return
        self.run = run

        def worker():
            try:
                result = work(run.cancelled)
            except ValueError as exc:
                result = dict(error=str(exc))
            except Exception:
                result = dict(error="Could not verify the result. Inspect Documents before retrying.")
            finally:
                coordinator.finish(run)
            try:
                self.finished.emit(run, result)
            except RuntimeError:
                pass

        Thread(target=worker, daemon=True, name="report-routine").start()

    @Slot(object, object)
    def receive(self, run, result):
        if self.run is run:
            self.run = None
            if run.cancelled.is_set():
                self.send(error="Stopped. A write already started may finish. Retry with identical inputs.")
            elif "imported" in result:
                if not app_access.allowed("files"):
                    self.reset()
                    return
                self.notes, done, todo = result["imported"]
                self.send(notes=[note.path.name for note in self.notes], done=done, next=todo)
            elif "products" in result:
                self.sources = result["products"]
                self.send(comparison="\n\n".join(item.summary for item in self.sources))
            else:
                if "error" in result:
                    self.sources = ()
                self.send(**result)
