"""Local startup checks without a controller, audio devices or network access."""
import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from desktop.overlay import ActivityOverlay


@pytest.fixture
def island(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("desktop.startup.system_reduces_motion", lambda: False)
    widget = ActivityOverlay()
    try:
        yield widget
    finally:
        widget.hide()
        widget.deleteLater()
        app.processEvents()


def test_launch_settles_into_real_controls_and_tray_restore_skips_intro(island):
    island.show_at_launch()
    island.intro_clock.setCurrentTime(850)
    assert island.width() > island.idle_size[0] and island.header.isHidden()
    assert not island.grab().isNull()
    assert not island.microphone_active
    island.intro_clock.setCurrentTime(island.intro_clock.duration())
    assert island.intro is None
    assert island.size().toTuple() == island.idle_size
    assert island.quick_mic.isVisible() and island.header.isVisible()
    island.hide()
    island.show()
    assert island.intro is None


def test_media_updates_settle_into_latest_playback_after_intro(island):
    island.show_at_launch()
    island.set_playback(('First', 'Artist', True, 1, 120))
    island.set_playback(None)
    latest = ('Latest', 'Artist', True, 2, 180)
    island.set_playback(latest)
    island.intro_clock.setCurrentTime(850)
    assert island.intro is not None and island.header.isHidden()
    island.intro_clock.setCurrentTime(island.intro_clock.duration())
    assert island.player.isVisible() and island.player.playback == latest
    assert island.size().toTuple() == island.music_size


def test_windows_reduced_motion_skips_both(monkeypatch, island):
    pytest.importorskip("PySide6.QtWebEngineWidgets")
    from desktop import dashboard
    monkeypatch.setattr("desktop.startup.system_reduces_motion", lambda: True)
    monkeypatch.setattr(dashboard, "system_reduces_motion", lambda: True)
    island.show_at_launch()
    assert island.intro is None and island.quick_mic.isVisible()
    assert 'id="workspace-intro"' not in dashboard.dashboard_html()
    monkeypatch.setattr(dashboard, "system_reduces_motion", lambda: False)
    assert 'id="workspace-intro"' not in dashboard.dashboard_html(intro=False)
    html = dashboard.dashboard_html()
    assert 'id="workspace-intro"' in html and 'data:image/webp;base64,UklG' in html


@pytest.mark.parametrize("interrupt", ["hover", "task", "approval", "reminder", "hide", "motion"])
def test_live_ui_preempts_intro(island, interrupt):
    island.show_at_launch()
    island.intro_clock.setCurrentTime(650)
    assert island.intro is not None
    if interrupt == "hover":
        island.expand()
        assert island.expanded
    elif interrupt == "task":
        island.handle_event("state", "Preparing")
        assert island.busy and island.expanded
    elif interrupt == "approval":
        island.set_approval("request", "Review this action")
        assert island.expanded and not island.approval_row.isHidden()
    elif interrupt == "reminder":
        island.set_reminder({"due": 1, "text": "Review"})
        assert not island.reminder_button.isHidden()
    elif interrupt == "motion":
        island.reduced_motion = True
        island.intro_clock.setCurrentTime(700)
    else:
        island.hide()
    assert island.intro is None
    assert not island.header.isHidden()
