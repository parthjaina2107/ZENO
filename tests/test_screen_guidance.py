import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from desktop import guidance
from desktop.control import RunControl

WINDOW = (10, 20, 30, -1920, 0, 0, 1080)
BOUNDS = (-1500, 300, -1200, 360)
TARGET = ((8, 2), "export", BOUNDS)


def test_distinct_locations_only():
    def find(*boxes):
        def element(i):
            lft, top, right, bottom = boxes[i]
            return SimpleNamespace(control_type="Button", element=SimpleNamespace(CurrentIsPassword=False),
                                   rectangle=SimpleNamespace(left=lft, top=top, right=right, bottom=bottom),
                                   runtime_id=[8, i], automation_id="export", enabled=True, visible=True)
        return guidance.unique_control(WINDOW, SimpleNamespace(Length=len(boxes), GetElement=element), lambda x: x)

    other = (-200, 900, -100, 960)
    choices = find(other, BOUNDS)
    assert choices.locations == ("top left", "bottom right")
    assert choices.targets[1][2] == other
    assert find(BOUNDS, (-1900, 100, -1800, 160)) is None
    assert find(BOUNDS, (-1400, 330, -10, 1000)) is None
    assert find(BOUNDS, other, BOUNDS, other, BOUNDS, other) is None


def test_selected_control_stops_if_other_match_moves(monkeypatch):
    monkeypatch.setattr(guidance.time, "sleep", lambda _: None)
    other = ((8, 3), "export", (-200, 900, -100, 960))
    choices = guidance.Choices((TARGET, other), ("top left", "bottom right"))
    changed = guidance.Choices(((*TARGET[:2], (-1500, 301, -1200, 361)), other), choices.locations)
    update = Mock()
    guidance.watch(WINDOW, "Export", Mock(side_effect=[choices, choices, changed]), lambda: True,
                   update, time.monotonic()+1, (choices, 1))
    update.assert_called_once_with(other[2])


@pytest.mark.parametrize("words", ["Where is Export?", "Where do I click to export this?",
                                   "Where is the Export button?", "Show me where to click to export this file"])
def test_explicit_guidance(words):
    assert guidance.target_label(words).lower() == "export"
    assert guidance.target_label("Where is London?") is None
    assert guidance.target_label("Click Export") is None


def test_monitor_scaling():
    assert guidance.logical_rect(BOUNDS, WINDOW[3:], (-1920, 0), 1.5) == (-1640, 200, 200, 40)
    assert guidance.logical_rect((100, 100, 200, 150), (0, 0, 1920, 1080), (0, 0), 1) == (100, 100, 100, 50)
    with pytest.raises(ValueError):
        guidance.logical_rect((-10, 5, 20, 50), WINDOW[3:], (-1920, 0), 1)


def test_unique_visible_non_password():
    rect = SimpleNamespace(left=-1500, top=300, right=-1200, bottom=360)
    info = SimpleNamespace(control_type="Button", element=SimpleNamespace(CurrentIsPassword=False),
                           rectangle=rect, runtime_id=[8, 2], automation_id="export", enabled=True, visible=True)
    def find(count):
        elements = SimpleNamespace(Length=count, GetElement=lambda i:info)
        return guidance.unique_control(WINDOW, elements, lambda x:x)
    assert find(1) == TARGET
    assert find(2) is None
    assert find(33) is None
    info.visible = False
    assert find(1) is None
    info.visible = True
    info.element.CurrentIsPassword = True
    assert find(1) is None


@pytest.mark.parametrize("changed", [None, ((8, 3), "export", BOUNDS),
                                     ((8, 2), "export", (-1500, 301, -1200, 361))])
def test_no_stale_marker(changed):
    update = Mock()
    guidance.watch(WINDOW, "Export", Mock(side_effect=[TARGET, changed]), lambda:True, update, time.monotonic()+1)
    update.assert_not_called()


def test_stops_after_scroll(monkeypatch):
    monkeypatch.setattr(guidance.time, "sleep", lambda _:None)
    update = Mock()
    guidance.watch(WINDOW, "Export", Mock(side_effect=[TARGET, TARGET, None]), lambda:True, update, time.monotonic()+1)
    update.assert_called_once_with(BOUNDS)


@pytest.mark.asyncio
async def test_original_window_required(monkeypatch):
    monkeypatch.setattr(guidance, "foreground", lambda: WINDOW)
    inspect = Mock()
    monkeypatch.setattr(guidance, "inspect_control", inspect)
    for window in (None, (11, *WINDOW[1:]), (*WINDOW[:-1], 1000)):
        assert "focused" in await guidance.point(window, "Export", RunControl(), Mock())
    inspect.assert_not_called()


def test_late_frames_cannot_replace_a_new_guide():
    from desktop.app import DesktopApplication
    current = RunControl()
    host = SimpleNamespace(controller=SimpleNamespace(control=current), marker=Mock(), overlay=Mock())
    host.marker.isVisible.return_value = False
    for frame in ["old:frame", "old:"]:
        DesktopApplication.on_event(host, "guide", frame)
    assert not host.marker.mock_calls
    DesktopApplication.on_event(host, "guide", current.guide_id + ":frame")
    host.marker.present.assert_called_once_with("frame")
    assert not current.guide_shown.is_set()
    host.marker.isVisible.return_value = True
    DesktopApplication.on_event(host, "guide", current.guide_id + ":visible")
    assert current.guide_shown.is_set()
    current.cancel()
    DesktopApplication.on_event(host, "guide", current.guide_id + ":late")
    host.marker.clear.assert_called_once()
    assert host.marker.present.call_count == 2
