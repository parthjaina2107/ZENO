"""Simulated foreground windows and clipboard. Never start an application."""
from unittest.mock import AsyncMock, Mock

import pytest

from brain.interaction import action_record, outcome_reply
from brain.planner import ActionPlanner, ActionResult, PlannedAction
from brain.task_runner import TaskRunner
from executor import system_ops
from executor.notepad_input import NotepadInput
from executor.task_executor import TaskExecutor


@pytest.mark.parametrize("name", ["CalculatorApp.exe", "calc.exe", "Win32Calc.exe"])
def test_delayed_calculator(monkeypatch, name):
    monkeypatch.setattr(system_ops, "foreground_target", Mock(side_effect=[None, (21, 42)]))
    monkeypatch.setattr("win32gui.IsWindowVisible", lambda hwnd: True)
    monkeypatch.setattr("win32gui.IsIconic", lambda hwnd: False)
    process = Mock()
    process.name.return_value = name
    monkeypatch.setattr(system_ops.psutil, "Process", Mock(return_value=process))
    assert system_ops.wait_for_opened_window("Calculator") == (21, 42)


@pytest.mark.asyncio
@pytest.mark.parametrize("window", [None, (21, 42)])
async def test_launch_result(monkeypatch, window):
    monkeypatch.setattr(system_ops, "foreground_target", lambda: (21, 42))
    monkeypatch.setattr(system_ops, "installed_application", lambda _: "calc.exe")
    launch = Mock()
    monkeypatch.setattr(system_ops.os, "startfile", launch, raising=False)
    monkeypatch.setattr(system_ops, "wait_for_opened_window", lambda _: window)
    result = system_ops.SystemOps.__new__(system_ops.SystemOps).open_app("calculator")
    launch.assert_called_once()
    action = PlannedAction("open_app", {"app_name": "calculator"})
    assert TaskRunner(Mock(), Mock()).verify(action, result)[0] == bool(window)
    reply = await outcome_reply(Mock(), "open calculator", [action_record(action, result)])
    assert ("already in focus" if window else "couldn") in reply


@pytest.mark.asyncio
async def test_typing_uses_task_local_editor(monkeypatch, tmp_path):
    executor = TaskExecutor()
    executor.system.open_app = Mock(return_value=ActionResult(
        True, "Focused", {"verified": True, "window": (10, 20)}))
    executor.system.type_text = Mock(return_value=ActionResult(True, "Typed", {"verified": True}))
    monkeypatch.setattr("executor.task_executor.check_input_target", Mock())
    monkeypatch.setattr(system_ops, "foreground_target", lambda: (10, 20))
    monkeypatch.setattr(NotepadInput, "current_id", lambda *_: ((1,), (2,)))
    brain = Mock()
    brain.planner = ActionPlanner(executor)
    runner = TaskRunner(brain, Mock())
    runner.decide = AsyncMock(side_effect=[
        {"action": "open_app", "parameters": {"app_name": "notepad"}},
        {"action": "type_text", "parameters": {"text": "buy milk"}},
        {"finish": True}])
    report = await runner.run("Use Notepad", AsyncMock(return_value=True), AsyncMock())
    assert report.status == "completed", report.message
    executor.system.type_text.assert_called_once_with("buy milk", (10, 20), editor_id=((1,), (2,)))
    with pytest.raises(ValueError):
        runner.preflight(PlannedAction("type_text"))


def test_tab_change_no_paste():
    helper = NotepadInput()
    helper.find_editor = Mock(return_value=(Mock(), Mock()))
    helper.identity = Mock(return_value=((1,), (3,)))
    clipboard, keyboard = Mock(), Mock()
    with pytest.raises(ValueError, match="document changed"):
        helper.paste("text", clipboard, keyboard, target=(10, 20), editor_id=((1,), (2,)))
    assert not clipboard.mock_calls and not keyboard.mock_calls


def test_tab_identity_requires_unique_selection():
    window, editor, a, b = Mock(), Mock(), Mock(), Mock()
    window.descendants.return_value = [a, b]
    editor.element_info.runtime_id = [11]
    a.element_info.runtime_id = [12]
    b.element_info.runtime_id = [13]
    a.iface_selection_item.CurrentIsSelected = True
    b.iface_selection_item.CurrentIsSelected = False
    assert NotepadInput.identity(window, editor) == ((11,), (12,))
    b.iface_selection_item.CurrentIsSelected = True
    with pytest.raises(ValueError):
        NotepadInput.identity(window, editor)


def test_direct_plan_shares_target_only_inside_one_launch():
    source = {"understood": True, "action": "multi_step", "parameters": {"steps": [
        {"action": "open_app", "parameters": {"app_name": "notepad"}},
        {"action": "type_text", "parameters": {"text": "hello"}}]}}
    opening, typing = ActionPlanner().plan(source)
    assert opening.launch is typing.launch and opening.launch["bind_editor"]
    assert ActionPlanner().plan(source)[0].launch is not opening.launch
