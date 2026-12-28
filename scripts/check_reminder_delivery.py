"""Time an isolated desktop reminder through the real polling and dispatch path."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from typing import cast


def run():
    from PySide6.QtCore import QCoreApplication, QTimer
    from awareness.service import AwarenessService
    from awareness.sources import WorkAndSystem
    from desktop.app import DesktopApplication
    import app_access

    if app_access.choices():
        raise RuntimeError("A fresh test profile is required.")
    app = QCoreApplication([])
    service = AwarenessService(sources=[])
    service.sources.append(WorkAndSystem(service.store, []))
    observed = []
    host = SimpleNamespace(closing=False, capturing_shortcut=False,
                           controller=SimpleNamespace(busy=False), proactive=service,
                           tray=SimpleNamespace(isVisible=lambda: False),
                           on_event=lambda kind, text: observed.append((kind, text, time.time())))
    due = time.time() + 10
    with service.store.edit_reminders() as (_, reminders):
        reminders.append(dict(id="trial", text="Check test invoice", due=due))

    def check():
        DesktopApplication.show_proactive_update(cast(DesktopApplication, host))
        if observed and time.time() - observed[0][2] > 10:
            app.quit()

    timer = QTimer()
    timer.timeout.connect(check)
    timer.start(15000)
    QTimer.singleShot(110000, app.quit)
    service.start()
    try:
        app.exec()
    finally:
        timer.stop()
        service.stop()
    if len(observed) != 1 or observed[0][:2] != ("reply", "Check test invoice"):
        raise RuntimeError("Expected exactly one desktop reminder.")
    delay = observed[0][2] - due
    if delay < 0 or delay > 80 or service.store.get("reminders") or service.store.events(pending=True):
        raise RuntimeError("Unexpected reminder timing or unacknowledged event.")
    print(f"One desktop reply {delay:.2f} seconds after due time. No pending duplicate. Tray disabled.")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    with TemporaryDirectory() as folder:
        os.environ.update(ZENO_DATA_DIR=folder, LOG_FILE=str(Path(folder) / "trial.log"),
                          QUIET_HOURS="", AWARENESS_POLL_SECONDS="60")
        run()
