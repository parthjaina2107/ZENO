"""Qt-to-worker boundary: one request at a time, no UI work on worker threads."""
import asyncio
from dataclasses import replace
import logging
import threading
import time
import uuid
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal, Slot

from brain.planner import describe_action
from .control import RunControl
from .engine import DesktopEngine


class DesktopController(QObject):
    notification = Signal(str, str)
    approval = Signal(str, str)
    finished = Signal()
    idle = Signal()

    def __init__(self, settings, engine_factory=DesktopEngine):
        super().__init__()
        self.settings = settings
        self.engine_factory: Callable[[], DesktopEngine] = engine_factory
        self.engine = None
        self.control = None
        self.busy = False
        self.pending_id = None
        self.answer = None
        self.pending_moves = None
        self.screen_window: tuple[int, ...] | None = None
        self.selected_moves = None
        self.answer_lock = threading.Lock()
        self.finished.connect(self._finished)

    def activate(self, text=None, *, chat_only=False, coding_workspace='', reviewed=None):
        if self.busy:
            self.stop()
            return
        self.busy = True
        self.control = RunControl()
        self.control.screen_window = getattr(self, "screen_window", None)
        self.screen_window = None
        self.control.request_access = self._request_access
        self.control.reviewed = reviewed
        self.control.chat_only = bool(chat_only)
        self.control.coding_workspace = coding_workspace
        settings = replace(self.settings)
        self.notification.emit("state", "Preparing")
        threading.Thread(target=self._work, args=(text, self.control, settings),
                         daemon=True, name="Zeno-Desktop-Request").start()

    def stop(self):
        if self.busy and self.control is not None:
            self.control.cancel()
            if self.engine:
                self.engine.speaker.interrupt()
            self.notification.emit("state", "Stopping")
            self.notification.emit("detail", "Stopping remaining steps. An action already started may finish; completed changes are not undone.")

    def answer_approval(self, request_id, approved, selected=None):
        with self.answer_lock:
            if self.control is not None and request_id == self.pending_id and self.answer is None and not self.control.cancelled.is_set():
                if selected is not None:
                    if (not self.pending_moves or not isinstance(selected, list) or not selected
                            or any(type(i) is not int or not 0 <= i < len(self.pending_moves) for i in selected)):
                        return
                    self.selected_moves = set(selected)
                if request_id.startswith("access-"):
                    self.answer = "always" if approved == "always" else "once" if approved is True else "cancel"
                elif type(approved) is bool:
                    self.answer = approved

    async def _request_access(self, prompt, groups):
        from server.remote_access import desktop_unlocked
        request_id = "access-" + uuid.uuid4().hex
        with self.answer_lock:
            self.pending_id, self.answer = request_id, None
        try:
            self.notification.emit("state", "Approval needed")
            self.approval.emit(request_id, prompt)
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                if self.control is None:
                    return "cancel"
                self.control.check()
                with self.answer_lock:
                    answer = self.answer
                if answer is not None:
                    return answer if desktop_unlocked() else "cancel"
                await asyncio.sleep(0.05)
            return "cancel"
        finally:
            with self.answer_lock:
                self.pending_id, self.answer = None, None
            self.approval.emit("", "")

    async def _approve(self, action, control):
        approved = False
        try:
            # Preserve the existing high-risk double confirmation, without voice/input().
            for stage in range(2 if action.risk_level == "high" else 1):
                control.check()
                request_id = uuid.uuid4().hex
                with self.answer_lock:
                    self.pending_id, self.answer = request_id, None
                    self.pending_moves = action.parameters["moves"] if action.action_type == "organize_desktop" else None
                    self.selected_moves = None
                self.notification.emit("state", "Approval needed")
                prompt = describe_action(action)
                if stage:
                    prompt = "Final confirmation — this is a high-risk action.\n" + prompt
                self.approval.emit(request_id, prompt)
                deadline = time.monotonic() + 60
                answer = None
                while time.monotonic() < deadline:
                    control.check()
                    with self.answer_lock:
                        answer = self.answer
                    if answer is not None:
                        break
                    await asyncio.sleep(0.05)
                if answer is not True:
                    return False
                if self.selected_moves is not None:
                    from brain.planner import compute_action_id
                    if self.pending_moves is None:
                        return False
                    action.parameters["moves"] = [m for i, m in enumerate(self.pending_moves) if i in self.selected_moves]
                    action.action_id = compute_action_id(action.action_type, action.parameters)
                    action.description = "Move selected files: " + ", ".join(m["source"] for m in action.parameters["moves"])
            control.check()
            approved = True
            return True
        finally:
            with self.answer_lock:
                self.pending_id, self.answer = None, None
                self.pending_moves = self.selected_moves = None
            self.approval.emit("", "")
            if self.engine is not None:
                self.engine.permissions.log_decision(action, approved, source="desktop")

    def _work(self, text, control, settings):
        stage, began = "Preparing", time.monotonic()
        def emit(kind, value):
            nonlocal stage, began
            if not control.cancelled.is_set():
                if kind == "state":
                    now = time.monotonic()
                    logging.getLogger("VoiceAgent.Desktop.Latency").info(
                        "%s took %.3fs", stage, now - began)
                    stage, began = value, now
                self.notification.emit(kind, value)
        try:
            if self.engine is None:
                self.engine = self.engine_factory()
            engine = self.engine
            control.check()
            async def run():
                return await engine.run(text, control, lambda action: self._approve(action, control), emit, settings)
            # asyncio.run drains worker calls before the UI allows another request.
            reply = asyncio.run(run())
            control.check()
            if reply:
                emit("reply", reply)
        except asyncio.CancelledError:
            self.notification.emit("outcome", "cancelled")
            self.notification.emit("detail", "No remaining steps will run. Any already-started operation has been allowed to finish.")
            self.notification.emit("reply", "Stopped. Completed actions have not been undone.")
        except Exception as exc:
            self.notification.emit("outcome", "failed")
            logging.getLogger("VoiceAgent.Desktop").exception("Desktop request failed")
            self.notification.emit("reply", "Something went wrong (" + type(exc).__name__ + "). Check your microphone and connection, then try again. Details are in the local log.")
        finally:
            logging.getLogger("VoiceAgent.Desktop.Latency").info(
                "%s took %.3fs", stage, time.monotonic() - began)
            self.finished.emit()

    @Slot()
    def _finished(self):
        self.busy = False
        self.control = None
        self.notification.emit("state", "Ready")
        self.idle.emit()
