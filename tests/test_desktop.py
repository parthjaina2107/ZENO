import asyncio
import json
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from desktop.control import RunControl
from desktop.settings import DesktopSettings
from desktop.engine import DesktopEngine
from brain.planner import ActionPlanner, ActionResult
from brain.task_runner import TaskRunner


def test_settings_round_trip_and_corrupt_file(tmp_path):
    path = tmp_path / "desktop.json"
    settings = DesktopSettings("Ctrl+Alt+Z", False, 3)
    settings.save(path)
    assert DesktopSettings.load(path) == settings
    assert not path.with_suffix(".tmp").exists()
    for content in ("oops", "[]", '{"shortcut":7,"microphone":true}'):
        path.write_text(content)
        assert DesktopSettings.load(path) == DesktopSettings()


def test_desktop_listener_never_opens_mic_at_init(monkeypatch):
    import speech_recognition as sr
    from voice.listener import VoiceListener
    microphone = MagicMock(side_effect=AssertionError("Microphone must stay closed"))
    monkeypatch.setattr(sr, "Microphone", microphone)
    listener = VoiceListener(initialize_microphone=False)
    assert listener._recognizer is not None
    microphone.assert_not_called()


@pytest.mark.asyncio
async def test_cancel_reasoning_does_not_return_late_result():
    token = RunControl()
    cleanup = []
    async def reasoning():
        try:
            await asyncio.sleep(60)
            return "execute something"
        finally:
            cleanup.append(True)
    task = asyncio.create_task(token.wait(reasoning()))
    await asyncio.sleep(0.01)
    token.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 1)
    assert cleanup == [True]


@pytest.mark.asyncio
async def test_cancel_drains_started_os_action():
    token = RunControl()
    entered, release = threading.Event(), threading.Event()
    calls = []
    def first():
        entered.set()
        release.wait(2)
        calls.append("first")
    async def execute():
        await token.call(first)
        token.check()
        await token.call(lambda: calls.append("second"))
    task = asyncio.create_task(execute())
    assert await asyncio.to_thread(entered.wait, 2)
    token.cancel()
    await asyncio.sleep(0.06)
    assert not task.done()  # No new request while the OS thread can still mutate.
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert calls == ["first"]


@pytest.mark.asyncio
async def test_cancel_before_thread_call_never_executes():
    token = RunControl()
    token.cancel()
    action = MagicMock()
    with pytest.raises(asyncio.CancelledError):
        await token.call(action)
    with pytest.raises(asyncio.CancelledError):
        token.immediate(action)
    action.assert_not_called()


class MockDesktopEngine(DesktopEngine):
    """Run the desktop pipeline with no real speaker, recognizer or tools."""

    def __init__(self):
        self.brain = MagicMock()
        self.brain.client = None
        self.brain.strip_wake_prefix.side_effect = lambda text: text
        self.brain.think = AsyncMock()
        self.permissions = MagicMock()
        self.speaker = MagicMock()
        self.speaker.is_busy = False
        self.listener = MagicMock()
        self.awareness = None


def fake_engine():
    return MockDesktopEngine()


@pytest.mark.asyncio
async def test_direct_actions_stop_before_next_step():
    token = RunControl()
    engine = fake_engine()
    actions = [SimpleNamespace(action_type="open_app", requires_permission=False,
               description="Open Notepad", parameters={"app_name": "notepad"})] * 2
    engine.brain.think.return_value = SimpleNamespace(kind="action", actions=actions)
    def execute(action):
        token.cancel()
        return ActionResult(True, "Opened")
    engine.brain.planner.execute_action.side_effect = execute
    with pytest.raises(asyncio.CancelledError):
        await engine.command("open notepad twice", token, AsyncMock(), MagicMock())
    assert engine.brain.planner.execute_action.call_count == 1


@pytest.mark.asyncio
async def test_cancel_pending_approval_never_executes():
    token = RunControl()
    engine = fake_engine()
    engine.brain.think.return_value = SimpleNamespace(kind="action", actions=[
        SimpleNamespace(action_type="file_delete", requires_permission=True)])
    async def approve(action):
        token.cancel()
        return True
    with pytest.raises(asyncio.CancelledError):
        await engine.command("delete", token, approve, MagicMock())
    engine.brain.planner.execute_action.assert_not_called()


@pytest.mark.asyncio
async def test_task_runner_cancellation_saves_report_no_next_step(tmp_path, monkeypatch):
    from config import config
    token = RunControl()
    brain = MagicMock()
    brain.planner = ActionPlanner(MagicMock())
    runner = TaskRunner(brain, MagicMock())
    runner.decide = AsyncMock(return_value={"action": "system_info", "parameters": {"info_type": "battery"}})
    runner.preflight = MagicMock(return_value=None)
    runner.verify = MagicMock(return_value=(True, "Observed"))
    def execute(action):
        token.cancel()
        return ActionResult(True, "Battery available")
    brain.planner.execute_action = MagicMock(side_effect=execute)
    with pytest.raises(asyncio.CancelledError):
        await runner.run("battery", AsyncMock(), AsyncMock(), control=token)
    assert brain.planner.execute_action.call_count == 1
    report = json.loads(next((config.DATA_DIR / "task_reports").glob("*.json")).read_text())
    assert report["status"] == "cancelled" and len(report["steps"]) == 1


@pytest.mark.asyncio
async def test_uncertain_audio_requires_typed_review(monkeypatch):
    from desktop import audio
    monkeypatch.setattr(audio, "capture", MagicMock(return_value=object()))
    engine = fake_engine()
    engine.listener._transcribe_audio.return_value = "delete something"
    engine.listener.last_uncertain = True
    emit = MagicMock()
    result = await engine.run(None, RunControl(), AsyncMock(), emit, DesktopSettings())
    assert "not confident" in result
    engine.brain.think.assert_not_awaited()
    emit.assert_any_call("draft", "delete something")


def test_capture_closes_stream_on_cancel(monkeypatch):
    import speech_recognition as sr
    from desktop.audio import capture
    token = RunControl()
    source = MagicMock()
    source.CHUNK = 512
    source.SAMPLE_RATE = 16000
    source.SAMPLE_WIDTH = 2
    def read(size):
        token.cancel()
        return b"\x00" * 1024
    source.stream.read.side_effect = read
    microphone = MagicMock()
    microphone.__enter__.return_value = source
    monkeypatch.setattr(sr, "Microphone", MagicMock(return_value=microphone))
    events = []
    microphone.__enter__.side_effect = lambda *args: (events.append('stream opened'), source)[1]
    microphone.__exit__.side_effect = lambda *args: events.append('stream closed')
    with pytest.raises(asyncio.CancelledError):
        capture(token, on_open=lambda: events.append('light on'), on_close=lambda: events.append('light off'))
    microphone.__exit__.assert_called_once()
    assert events == ['stream opened', 'light on', 'stream closed', 'light off']


def test_capture_denied_never_signals_active_microphone(monkeypatch):
    import speech_recognition as sr
    from desktop.audio import capture
    microphone = MagicMock()
    microphone.__enter__.side_effect = OSError('Microphone unavailable')
    monkeypatch.setattr(sr, 'Microphone', MagicMock(return_value=microphone))
    opened, closed = MagicMock(), MagicMock()
    with pytest.raises(OSError):
        capture(RunControl(), on_open=opened, on_close=closed)
    opened.assert_not_called()
    closed.assert_called_once()


def test_capture_cancelled_before_open_never_touches_mic(monkeypatch):
    import speech_recognition as sr
    from desktop.audio import capture
    microphone = MagicMock()
    monkeypatch.setattr(sr, "Microphone", microphone)
    token = RunControl()
    token.cancel()
    with pytest.raises(asyncio.CancelledError):
        capture(token)
    microphone.assert_not_called()


def test_pause_preferences_validate_and_preserve_old_settings(tmp_path):
    path = tmp_path / "desktop.json"
    path.write_text('{"shortcut":"F8"}')
    assert DesktopSettings.load(path).pause_seconds == 0.6
    for value in (None, [], "fast", -1, 120):
        path.write_text(json.dumps({"pause_seconds": value}))
        assert DesktopSettings.load(path).pause_seconds == 0.6
    settings = DesktopSettings(pause_seconds=1.4)
    settings.save(path)
    assert DesktopSettings.load(path).pause_seconds == 1.4


def test_capture_endpoint_and_meter(monkeypatch):
    import speech_recognition as sr
    import struct
    from desktop import audio
    def record(pause):
        clock = iter(i * 0.1 for i in range(100))
        monkeypatch.setattr(audio.time, "monotonic", lambda: next(clock))
        source = MagicMock(CHUNK=512, SAMPLE_RATE=16000, SAMPLE_WIDTH=2)
        source.stream.read.side_effect = [struct.pack("<512h", *([1000] * 512))] + [b"\x00" * 1024] * 50
        microphone = MagicMock()
        microphone.__enter__.return_value = source
        monkeypatch.setattr(sr, "Microphone", MagicMock(return_value=microphone))
        levels = []
        result = audio.capture(RunControl(), pause_seconds=pause, on_level=levels.append)
        microphone.__exit__.assert_called_once()
        assert levels[0] > 0 and levels[-1] == 0
        assert result is not None and result.sample_rate == 16000
        return source.stream.read.call_count
    assert record(0.6) < record(1.4)


@pytest.mark.asyncio
async def test_model_load_overlaps_capture_before_transcription(monkeypatch):
    from desktop import audio
    engine = fake_engine()
    entered, loaded = threading.Event(), threading.Event()
    def capture(*args, **kwargs):
        entered.set()
        assert loaded.wait(2), "Model load must overlap microphone capture"
        kwargs["on_level"](0.5)
        return "audio"
    def load():
        assert entered.wait(2)
        loaded.set()
    monkeypatch.setattr(audio, "capture", capture)
    engine.listener._get_whisper_model.side_effect = load
    engine.listener._transcribe_audio.return_value = "hello"
    engine.listener.last_uncertain = False
    engine.brain.think.return_value = SimpleNamespace(kind="chat", message="Hi")
    emit = MagicMock()
    await engine.run(None, RunControl(), AsyncMock(), emit, DesktopSettings(spoken_replies=False))
    engine.listener._transcribe_audio.assert_called_once_with("audio")
    emit.assert_any_call("level", "0.5")


def test_overlay_lifecycle_and_no_focus():
    pytest.importorskip("PySide6")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from desktop.overlay import ActivityOverlay
    app = QApplication.instance() or QApplication([])
    overlay = ActivityOverlay()
    try:
        assert overlay.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
        assert not overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput
        overlay.handle_event("state", "Preparing")
        assert overlay.isVisible()
        overlay.handle_event("state", "Listening")
        overlay.handle_event("level", "0.8")
        assert overlay.bars.level == 0.8
        overlay.handle_event("state", "Thinking")
        assert overlay.bars.level == 0
        overlay.handle_event("reply", "Opened Notepad.")
        overlay.handle_event("state", "Ready")
        assert overlay.dismiss.isActive() and not overlay.bars.timer.isActive()
        overlay.handle_event("state", "Preparing")
        assert not overlay.dismiss.isActive()
        assert "shortcut" in overlay.caption.text()
        overlay.handle_event("state", "Ready")
        overlay.collapse()
        assert overlay.isVisible() and not overlay.expanded
        app.processEvents()
    finally:
        overlay.close()


def test_shortcut_validation_and_conflict_preserves_old():
    pytest.importorskip("PySide6")
    from desktop.hotkey import GlobalHotkey, parse_shortcut
    assert parse_shortcut("Ctrl+Alt+Z") == (0x4003, ord("Z"))
    assert parse_shortcut("F8") == (0x4000, 0x77)
    assert parse_shortcut("Ctrl+Space") == (0x4002, 0x20)
    for text in ("Space", "Shift+Space", "Alt+Space", "Z", "Shift+X", "F12", "Win+Z", "Ctrl+C", "Alt+F4", "Ctrl+Ctrl+Q", ""):
        with pytest.raises(ValueError):
            parse_shortcut(text)
    application, api = MagicMock(), MagicMock()
    api.RegisterHotKey.side_effect = [True, False, True]
    binding = GlobalHotkey(application, MagicMock(), api=api)
    binding.register("Ctrl+Alt+Z")
    with pytest.raises(ValueError):
        binding.register("Ctrl+Alt+X")
    assert binding.binding == "Ctrl+Alt+Z"
    api.UnregisterHotKey.assert_not_called()
    binding.register("Ctrl+Alt+A")
    api.UnregisterHotKey.assert_called_once_with(None, 0x5A01)
    binding.close()
    assert binding.active_id is None


@pytest.mark.asyncio
async def test_speech_stop_interrupts_without_listening():
    engine = fake_engine()
    engine.brain.think.return_value = SimpleNamespace(kind="chat", message="Hello")
    token = RunControl()
    engine.speaker.is_busy = True
    def interrupt():
        engine.speaker.is_busy = False
    engine.speaker.interrupt.side_effect = interrupt
    engine.speaker.speak.side_effect = lambda text: asyncio.get_running_loop().call_soon(token.cancel)
    with pytest.raises(asyncio.CancelledError):
        await engine.run("hi", token, AsyncMock(), MagicMock(), DesktopSettings())
    engine.speaker.interrupt.assert_called()
    engine.listener._transcribe_audio.assert_not_called()


@pytest.mark.asyncio
async def test_controller_same_activation_stops_and_never_spawns_twice(monkeypatch):
    pytest.importorskip("PySide6")
    from desktop.controller import DesktopController
    threads = MagicMock()
    monkeypatch.setattr("desktop.controller.threading.Thread", threads)
    controller = DesktopController(DesktopSettings())
    controller.activate()
    first = controller.control
    controller.activate()
    controller.activate()
    assert controller.busy and first is not None and first.cancelled.is_set()
    assert threads.call_count == 1
    controller._finished()
    controller.activate()
    assert controller.control is not None and controller.control is not first
    assert not controller.control.cancelled.is_set()
    assert threads.call_count == 2


@pytest.mark.asyncio
async def test_high_risk_approval_needs_two_unique_responses():
    pytest.importorskip("PySide6")
    from desktop.controller import DesktopController
    controller = DesktopController(DesktopSettings())
    controller.engine = fake_engine()
    controller.control = token = RunControl()
    action = SimpleNamespace(action_type="power_control", parameters={"action": "restart"},
                             risk_level="high", description="Restart")
    task = asyncio.create_task(controller._approve(action, token))
    await asyncio.sleep(0)
    first_id = controller.pending_id
    controller.answer_approval(first_id, True)
    await asyncio.sleep(0.08)
    second_id = controller.pending_id
    assert first_id and second_id and first_id != second_id
    controller.answer_approval(first_id, True)  # Stale first approval is ignored.
    await asyncio.sleep(0.06)
    assert not task.done()
    controller.answer_approval(second_id, True)
    assert await asyncio.wait_for(task, 1) is True
    assert controller.pending_id is None
    controller.engine.permissions.log_decision.assert_called_once_with(action, True, source="desktop")


@pytest.mark.asyncio
async def test_controller_cancellation_invalidates_pending_approval():
    pytest.importorskip("PySide6")
    from desktop.controller import DesktopController
    controller = DesktopController(DesktopSettings())
    controller.engine = fake_engine()
    controller.control = token = RunControl()
    action = SimpleNamespace(action_type="file_delete", parameters={"path": "example.txt"},
                             risk_level="high", description="Delete example")
    task = asyncio.create_task(controller._approve(action, token))
    await asyncio.sleep(0)
    pending_id = controller.pending_id
    token.cancel()
    controller.answer_approval(pending_id, True)
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 1)
    assert controller.pending_id is None
    controller.engine.permissions.log_decision.assert_called_once_with(action, False, source="desktop")


def test_island_routes_commands_and_request_bound_approvals():
    pytest.importorskip("PySide6")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from desktop.overlay import ActivityOverlay
    app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    starts, stops, texts, approvals = [], [], [], []
    island.start_requested.connect(lambda: starts.append(True))
    island.stop_requested.connect(lambda: stops.append(True))
    island.text_requested.connect(texts.append)
    island.approval_decided.connect(lambda request, approved: approvals.append((request, approved)))
    try:
        island.start.click()
        assert starts == [True]
        island.handle_event("state", "Listening")
        island.start.click()
        assert stops == [True]
        island.set_approval("first", "Delete the selected test file?")
        island.collapse()
        assert island.expanded  # Pending approvals must remain visible.
        island.allow.click()
        island.allow.click()
        assert approvals == [("first", True)]
        island.set_approval("second", "Final confirmation")
        island.deny.click()
        assert approvals[-1] == ("second", False)
        island.set_approval("", "")
        island.handle_event("state", "Ready")
        island.enable_typing()
        assert not island.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
        island.entry.setText("check battery")
        island.submit()
        assert texts == ["check battery"]
        assert island.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
        island.handle_event("draft", "uncertain request")
        assert texts == ["check battery"]  # A draft never executes by itself.
        assert island.entry.text() == "uncertain request"
        app.processEvents()
    finally:
        island.close()


def test_island_hover_animation_reverses_without_jumping():
    pytest.importorskip("PySide6")
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QCursor
    from PySide6.QtWidgets import QApplication
    from desktop.overlay import ActivityOverlay
    _app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    try:
        island.show()
        center = island.x() + island.width() / 2
        island.expand()
        island.motion.setCurrentTime(island.motion.duration() // 2)
        midway = island.size()
        assert 68 < midway.height() < island.expanded_size[1]
        assert abs(island.x() + island.width() / 2 - center) <= 1
        island.collapse()
        assert island.size() == midway
        island.motion.setCurrentTime(island.motion.duration())
        assert island.height() == 40 and island.body.isHidden()
        island.expand()
        island.motion.setCurrentTime(island.motion.duration())
        assert island.height() == island.expanded_size[1] and not island.body.isHidden()
        assert island.body_opacity.opacity() == 1
        assert island.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
        island.set_approval("pending", "Review this action")
        island.collapse()
        assert island.expanded
        # Sample cursor position without moving the user's actual pointer.
        with patch.object(
            QCursor, "pos", return_value=island.mapToGlobal(QPoint(80, 40))
        ):
            island._track_pointer()
        assert island._glow > 0
        island.hide()
        assert not island.ambient.isActive()
    finally:
        island.close()


def test_island_pointer_tracking_collapses_after_leaving_child_controls():
    pytest.importorskip("PySide6")
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QCursor
    from PySide6.QtWidgets import QApplication
    from desktop.overlay import ActivityOverlay
    _app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    try:
        island.show()
        with patch.object(QCursor, 'pos', return_value=island.mapToGlobal(QPoint(50, 30))):
            island._track_pointer()
        island.motion.setCurrentTime(island.motion.duration())
        assert island.expanded
        old = island._pointer.x()
        with patch.object(QCursor, 'pos', return_value=island.start.mapToGlobal(QPoint(10, 10))):
            island._track_pointer()
        assert island._pointer.x() > old and island._glow > 0
        with patch.object(QCursor, 'pos', return_value=island.mapToGlobal(QPoint(-100, -100))):
            island._track_pointer()
        assert not island.expanded and not island.dismiss.isActive()
        assert island.motion.state() == island.motion.State.Running
        island.motion.setCurrentTime(island.motion.duration() // 2)
        assert 40 < island.height() < island.expanded_size[1]
        island.motion.setCurrentTime(island.motion.duration())
        assert island.height() == 40
        with patch.object(QCursor, 'pos', return_value=island.mapToGlobal(QPoint(50, 30))):
            island._track_pointer()
        # Keep a draft open across pointer movement until explicit submission/collapse.
        island.typing = True
        island.busy = True
        island.entry.setText('keep this draft')
        with patch.object(QCursor, 'pos', return_value=island.mapToGlobal(QPoint(-100, -100))):
            island._track_pointer()  # No native leave event required.
            island._auto_collapse()
        assert island.expanded
        island.collapse()
        assert not island.expanded
        assert island.entry.text() == 'keep this draft'
        island.set_approval('review', 'Review action')
        with patch.object(QCursor, 'pos', return_value=island.mapToGlobal(QPoint(-100, -100))):
            island._track_pointer()
            island._auto_collapse()
        assert island.expanded  # Pending approvals are the deliberate exception.
    finally:
        island.close()


@pytest.mark.asyncio
async def test_provider_outage_finishes_without_speaking_or_running_actions():
    engine = fake_engine()
    engine.brain.think.return_value = SimpleNamespace(kind='chat',
        message='Google Gemini is unavailable. No actions were run.',
        data={'service_error': 'unavailable'})
    emit = MagicMock()
    await engine.run('Explain this', RunControl(), AsyncMock(), emit, DesktopSettings(spoken_replies=True))
    emit.assert_any_call('service_error', 'unavailable')
    engine.speaker.speak.assert_not_called()
    engine.brain.planner.execute_action.assert_not_called()


def test_live_island_switches_between_media_and_work():
    from PySide6.QtWidgets import QApplication
    from desktop.overlay import ActivityOverlay
    _app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    try:
        island.reduced_motion = True
        island.set_playback(('Test track', 'Singer', True, 65, 185))
        assert not island.player.isHidden()
        assert island.header.isHidden()
        assert island.player.buttons['Exit ZENO'].isHidden()
        island.expand()
        assert not island.player.buttons['Exit ZENO'].isHidden()
        assert island.height() == 151 and island.body_scroll.isHidden()
        commands = []
        island.player.command.connect(commands.append)
        island.player.buttons['Pause'].click()
        assert commands == ['pause']
        island.player.buttons['Assistant'].click()
        assert island.player.isHidden() and not island.body_scroll.isHidden()
        island.collapse()
        island.handle_event('state', 'Working')
        island.handle_event('detail', 'Saving a draft')
        assert island.track.text() == 'Working'
        island.handle_event('state', 'Ready')
        assert not island.player.isHidden()
        island.set_playback(('Radio', '', True, 0, 0))
        assert island.player.accessibleName() == 'Playing Radio, '
        island.set_playback(None)
        assert island.player.isHidden()
        assert island.quit_button.isHidden()
        island.expand()
        assert not island.quit_button.isHidden()
    finally:
        island.close()


def test_mic_island_stays_compact_and_stops_on_ready():
    pytest.importorskip('PySide6')
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from desktop.overlay import ActivityOverlay
    _app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    try:
        island.show()
        island.handle_event('state', 'Opening microphone')
        assert not island.microphone_active and not island.lights.isVisible()
        island.handle_event('microphone', 'on')
        island.handle_event('state', 'Listening')
        island.motion.setCurrentTime(island.motion.duration())
        assert not island.expanded and island.header.isHidden()
        assert island.width() == island._compact_width()
        assert not island.lights.isVisible() and not island.lights.timer.isActive()
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QEnterEvent
        island.enterEvent(QEnterEvent(QPointF(40, 30), QPointF(40, 30), QPointF(40, 30)))
        assert not island.expanded
        island.expand()
        island.motion.setCurrentTime(island.motion.duration())
        assert island.start.isVisible()
        island.set_approval('pending', 'Review action')
        island.collapse()
        assert island.expanded
        island.set_approval('', '')
        assert island.lights.windowFlags() & Qt.WindowType.WindowTransparentForInput
        assert island.lights.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
        island.handle_event('level', '.8')
        assert island.lights.level == .8
        island.handle_event('microphone', 'off')
        assert not island.lights.timer.isActive() and not island.lights.isVisible()
        island.reduced_motion = True
        island.handle_event('microphone', 'on')
        assert not island.expanded and not island.lights.isVisible()
        island.handle_event('state', 'Stopping')
        assert not island.microphone_active and not island.lights.isVisible()
        island.handle_event('state', 'Ready')
        assert not island.lights.timer.isActive()
    finally:
        island.close()


def test_island_composer_and_approval_controls_fit_adaptive_panel():
    pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from desktop.overlay import ActivityOverlay
    app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    try:
        island.show()
        island.enable_typing()
        island.motion.setCurrentTime(island.motion.duration())
        app.processEvents()
        assert island.entry.isVisible()
        assert island.body.height() >= island.body.minimumSizeHint().height()
        island.set_approval('review', 'Review this request before continuing. ' * 30)
        island.motion.setCurrentTime(island.motion.duration())
        app.processEvents()
        assert island.body.height() >= island.body.minimumSizeHint().height()
        assert island.allow.isVisible() and island.deny.isVisible()
        assert island.settings_button.mapTo(island, island.settings_button.rect().bottomRight()).y() < island.height()
    finally:
        island.close()


def test_island_unifies_chat_commands_and_voice_and_preserves_escape():
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication
    from desktop.overlay import ActivityOverlay
    _app = QApplication.instance() or QApplication([])
    island = ActivityOverlay()
    starts, texts, stops = [], [], []
    island.start_requested.connect(lambda: starts.append(True))
    island.text_requested.connect(texts.append)
    island.stop_requested.connect(lambda: stops.append(True))
    try:
        assert not hasattr(island, 'mode_button')
        island.quick_mic.click()
        island.start.click()
        assert starts == [True, True]
        messages = ['Can we talk about my day?', 'Open Chrome', 'Chat: open Chrome']
        for message in messages:
            island.entry.setText(message)
            island.submit()
        assert texts == messages
        island.handle_event('transcript', messages[-1])
        island.handle_event('service_error', 'unavailable')
        island.handle_event('state', 'Ready')
        assert island.start.text() == "Talk"
        island.quick_mic.click()
        island.start.click()
        assert starts == [True] * 4
        assert texts == messages  # Neither microphone control resends the previous request.
        island.handle_event("state", "Preparing")
        island.handle_event("state", "Opening microphone")
        island.handle_event("microphone", "on")
        island.handle_event("microphone", "off")
        island.handle_event("reply", "I didn't hear a command.")
        island.handle_event("state", "Ready")
        assert island.expanded and "didn't hear" in island.caption.text()
        island.handle_event('state', 'Thinking')
        island.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
        assert stops == [True]
        island.handle_event('microphone', 'on')
        assert island.bars.capture_active
        island.handle_event('microphone', 'off')
        assert not island.bars.capture_active and island.bars.level == 0
        island.handle_event('state', 'Ready')
        assert island.eyebrow.text() == 'ASK ZENO'
    finally:
        island.lights.close()
        island.close()


def test_short_display_keeps_approval_controls_reachable_at_the_edge(monkeypatch):
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QApplication
    from desktop.overlay import ActivityOverlay
    app = QApplication.instance() or QApplication([])
    area = QRect(20, 25, 600, 360)
    screen = MagicMock()
    screen.geometry.return_value = QRect(20, 0, 600, 385)
    screen.availableGeometry.return_value = area
    island = ActivityOverlay()
    monkeypatch.setattr(island, "screen", lambda: screen)
    monkeypatch.setattr(QApplication, "primaryScreen", lambda: screen)
    try:
        island.show()
        island.move(area.right() - 80, area.bottom() - 70)
        island.enable_typing()
        island.set_approval("review", "Review this request. " * 45)
        island.motion.setCurrentTime(island.motion.duration())
        app.processEvents()
        assert screen.geometry().contains(island.geometry())
        assert island.y() == screen.geometry().top()
        assert island.geometry().center().x() == screen.geometry().center().x()
        assert island.body_scroll.verticalScrollBar().maximum() > 0
        assert island.body.height() >= island.body.minimumSizeHint().height()
        decisions = []
        island.approval_decided.connect(lambda key, approved: decisions.append((key, approved)))
        island.body_scroll.ensureWidgetVisible(island.deny)
        viewport = island.body_scroll.viewport()
        assert viewport.rect().contains(island.deny.mapTo(viewport, island.deny.rect().center()))
        island.deny.click()
        assert decisions == [("review", False)]
    finally:
        island.close()


def test_constant_background_noise_does_not_start_phrase(monkeypatch):
    from desktop import audio
    import struct
    import speech_recognition as sr
    clock = iter(range(100))
    source = MagicMock(CHUNK=512, SAMPLE_RATE=16000, SAMPLE_WIDTH=2)
    source.stream.read.return_value = struct.pack("<512h", *([600, -600] * 256))
    mic = MagicMock()
    mic.__enter__.return_value = source
    monkeypatch.setattr(sr, "Microphone", lambda **kw: mic)
    monkeypatch.setattr(audio.time, "monotonic", lambda: next(clock))
    assert audio.capture(RunControl(), wait_seconds=3) is None


def test_quiet_voice_after_silence_and_native_rate_fallback(monkeypatch):
    import struct
    import speech_recognition as sr
    from desktop import audio

    clock = iter(i * 0.032 for i in range(150))
    monkeypatch.setattr(audio, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    failed = MagicMock()
    failed.__enter__.return_value.stream = None
    source = MagicMock(SAMPLE_RATE=48000, SAMPLE_WIDTH=2)
    source.__enter__.return_value = source
    levels = [10] * 18 + [130, 185, 75, 95, 170, 150] + [10] * 80
    source.stream.read.side_effect = lambda n: struct.pack("<h", levels.pop(0)) * n
    microphone = MagicMock(side_effect=[failed, source])
    monkeypatch.setattr(sr, "Microphone", microphone)
    opened, closed = MagicMock(), MagicMock()
    result = audio.capture(RunControl(), device=4, on_open=opened, on_close=closed)
    assert result is not None and result.sample_rate == 48000
    assert struct.pack("<h", 185) * 1536 in result.frame_data
    assert [call.kwargs["device_index"] for call in microphone.call_args_list] == [4, 4]
    assert [call.kwargs["sample_rate"] for call in microphone.call_args_list] == [16000, None]
    opened.assert_called_once()
    closed.assert_called_once()
    source.__exit__.assert_called_once()


@pytest.mark.asyncio
async def test_missing_stream_never_claims_listening(monkeypatch):
    import speech_recognition as sr
    mic = MagicMock()
    mic.__enter__.return_value.stream = None
    monkeypatch.setattr(sr, "Microphone", MagicMock(return_value=mic))
    engine = fake_engine()
    events = []
    result = await engine.run(None, RunControl(), AsyncMock(), lambda *e: events.append(e), DesktopSettings())
    assert "Test microphone" in result
    assert ("state", "Listening") not in events
    assert ("microphone", "off") in events
    engine.listener._transcribe_audio.assert_not_called()
    engine.brain.think.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("mode,expected", [
    ("agent", "open calculator"),
    ("chat", "Chat: open calculator"),
    ("coding", 'Coding task in "C:/Example": open calculator'),
])
async def test_voice_respects_selected_mode_without_running_tools(monkeypatch, mode, expected):
    from desktop import audio
    monkeypatch.setattr(audio, 'capture', MagicMock(return_value=object()))
    engine = fake_engine()
    engine.listener._transcribe_audio.return_value = "open calculator"
    engine.listener.last_uncertain = False
    engine.command = AsyncMock(return_value="received")
    control = RunControl()
    control.chat_only = mode == 'chat'
    control.coding_workspace = 'C:/Example' if mode == 'coding' else ''
    emit, approve = MagicMock(), AsyncMock()
    await engine.run(None, control, approve, emit, DesktopSettings(spoken_replies=False))
    engine.command.assert_awaited_once_with(expected, control, approve, emit)
    emit.assert_any_call('transcript', expected)


@pytest.mark.asyncio
@pytest.mark.parametrize("words,cut", [("open calculate", False), ("open Notepad", True)])
async def test_review_required_for_ambiguous_or_cut_speech(monkeypatch, words, cut):
    from desktop import audio
    monkeypatch.setattr(audio, "capture", lambda *a, **kw: SimpleNamespace(capture_truncated=cut))
    engine = fake_engine()
    engine.listener.last_uncertain = False
    engine.listener._transcribe_audio.return_value = words
    emit = MagicMock()
    await engine.run(None, RunControl(), AsyncMock(), emit, DesktopSettings())
    emit.assert_any_call("draft", words)
    emit.assert_any_call("voice_retry", "command")
    engine.brain.think.assert_not_awaited()


@pytest.mark.asyncio
async def test_mic_test_repeated_sequence_never_dispatches(monkeypatch):
    from desktop import audio
    engine = fake_engine()
    engine.command = AsyncMock()
    engine.listener.last_uncertain = False
    words = "one two three one two three"
    transcribe = MagicMock(return_value=words)
    monkeypatch.setattr(engine.listener, "_transcribe_audio", transcribe)
    monkeypatch.setattr(audio, "capture", lambda *args, **kwargs: object())
    for _ in range(2):
        reply = await engine.run("test my microphone", RunControl(), AsyncMock(), MagicMock(), DesktopSettings())
        assert reply == f"Microphone test heard “{words}”."
    assert transcribe.call_count == 2
    engine.command.assert_not_awaited()


@pytest.mark.asyncio
async def test_stop_during_transcription_discards_old_command(monkeypatch):
    from desktop import audio
    engine = fake_engine()
    engine.command = AsyncMock(return_value="135.")
    engine.listener.last_uncertain = False
    started, release = threading.Event(), threading.Event()

    def delayed(_):
        started.set()
        assert release.wait(5)
        return "open Notepad"

    monkeypatch.setattr(audio, "capture", lambda *args, **kwargs: object())
    transcribe = MagicMock(side_effect=delayed)
    monkeypatch.setattr(engine.listener, "_transcribe_audio", transcribe)
    emit, approve = MagicMock(), AsyncMock()
    control = RunControl()
    settings = DesktopSettings(spoken_replies=False)
    task = asyncio.create_task(engine.run(None, control, approve, emit, settings))
    try:
        assert await asyncio.to_thread(started.wait, 3)
        control.cancel()
    finally:
        release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not any(call.args[0] in {"transcript", "reply", "draft"} for call in emit.call_args_list)
    engine.command.assert_not_awaited()
    transcribe.side_effect = None
    transcribe.return_value = "What is 18% of 750?"
    fresh = RunControl()
    await engine.run(None, fresh, approve, emit, settings)
    engine.command.assert_awaited_once_with("What is 18% of 750?", fresh, approve, emit)
    emit.assert_any_call("reply", "135.")


@pytest.mark.asyncio
async def test_retry_silence_in_test_mode(monkeypatch):
    from desktop import audio
    monkeypatch.setattr(audio, "capture", lambda *a, **kw: None)
    engine = fake_engine()
    emit = MagicMock()
    await engine.run("test my microphone", RunControl(), AsyncMock(), emit, DesktopSettings())
    emit.assert_any_call("voice_retry", "test")
    engine.listener._transcribe_audio.assert_not_called()
    engine.brain.think.assert_not_awaited()
