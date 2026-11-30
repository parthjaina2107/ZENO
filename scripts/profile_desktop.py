"""Measure a scrolling native dashboard while the island expands and collapses on Windows."""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def sample():
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from desktop.dashboard import DashboardWindow
    from desktop.overlay import ActivityOverlay
    from executor.desktop_data import set_setting

    app = QApplication([])
    set_setting("setup_seen", True)
    island = ActivityOverlay()
    window = DashboardWindow(island)
    window.resize(840, 580)
    window.show()
    island.show()
    page = window.dashboard_page

    def js(script):
        results = []
        page.runJavaScript(script, 0, results.append)
        until = time.monotonic() + 4
        while not results and time.monotonic() < until:
            QTest.qWait(10)
        if not results:
            raise RuntimeError("Dashboard did not answer")
        return results[0]

    until = time.monotonic() + 20
    while not window.bridge.connected and time.monotonic() < until:
        QTest.qWait(30)
    if not window.bridge.connected:
        raise RuntimeError("Dashboard did not connect")
    js("""view('preferences');
      window.frameReport = {deltas: [], distance: 0};
      const scroll = document.querySelector('.workspace-scroll');
      let last = 0, direction = 1;
      function frame(now) {
        if (last) frameReport.deltas.push(now-last);
        last = now;
        const before = scroll.scrollTop;
        scroll.scrollTop += direction * 10;
        frameReport.distance += Math.abs(scroll.scrollTop-before);
        if (scroll.scrollTop === before) direction *= -1;
        if (frameReport.deltas.length < 500 && !frameReport.done) requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame); true""")
    for _ in range(4):
        island.expand()
        QTest.qWait(700)
        island.collapse()
        QTest.qWait(700)
    report = json.loads(js("frameReport.done=true; JSON.stringify(frameReport)"))
    frames = sorted(report["deltas"])
    if len(frames) < 10 or not report["distance"]:
        raise RuntimeError("Insufficient scrolling samples")
    print(json.dumps(dict(scale=js("devicePixelRatio"), samples=len(frames), pixels=report["distance"],
                          median_ms=round(statistics.median(frames), 1), p95_ms=round(frames[int(.95*len(frames))], 1),
                          over_50ms=sum(t > 50 for t in frames))))
    island.close()
    window.shutdown(app.quit)
    app.exec()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true")
    args = parser.parse_args()
    if args.sample:
        sample()
    else:
        from PySide6.QtWidgets import QApplication
        application = QApplication([])
        native_scale = application.primaryScreen().devicePixelRatio()
        for scale in (1.25, 1.5):
            with tempfile.TemporaryDirectory() as profile:
                env = dict(os.environ, QT_SCALE_FACTOR=str(scale / native_scale), ZENO_DATA_DIR=profile)
                subprocess.run([sys.executable, __file__, "--sample"], env=env, check=True)
