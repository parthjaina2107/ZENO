"""Desktop-only previews, cancellation and single-use report approvals."""
from threading import Thread
from PySide6.QtCore import QObject, Signal, Slot

from executor.agent_runner import TaskRun, coordinator
from executor.report_routine import prepare, publish


class Reports(QObject):
    finished = Signal(object, object)

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge = bridge
        self.run = None
        self.preview = None
        self.sources = ()
        self.finished.connect(self.receive)

    def send(self, **data):
        self.bridge.publish(dict(type="report_state", **data))

    def reset(self):
        if self.run:
            self.run.cancelled.set()
            self.run = None
        self.preview = None
        self.sources = ()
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
        if self.run:
            return
        preview, self.preview = self.preview, None
        try:
            report = prepare(data.get("label"), data.get("done"), data.get("next"), self.sources)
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
            else:
                self.send(**result)
