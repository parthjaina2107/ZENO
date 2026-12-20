from unittest.mock import AsyncMock, Mock
from types import SimpleNamespace

import pytest
from brain.planner import ActionResult
from brain.zeno_brain import ZenoBrain
from config import config
from desktop.engine import DesktopEngine
from desktop.control import RunControl


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    engine = DesktopEngine.__new__(DesktopEngine)
    engine.brain = ZenoBrain(executor=Mock())
    engine.permissions = Mock()
    engine.awareness = None
    engine.execute = Mock(return_value=ActionResult(True, "In focus.", {"verified": True}))
    engine.brain.planner.execute_action = engine.execute
    engine.events = Mock()

    async def say(text, control=None):
        return await engine.command(text, control or RunControl(), AsyncMock(return_value=True), engine.events)
    engine.say = say
    return engine


@pytest.mark.asyncio
async def test_guidance_does_not_fall_through(desk, monkeypatch):
    monkeypatch.setattr("app_access.allowed", lambda key: False)
    inspect = Mock()
    monkeypatch.setattr("desktop.guidance.inspect_control", inspect)
    assert "App access" in await desk.say("Where is Export?")
    inspect.assert_not_called()
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_local_reply_only(desk):
    reply = await desk.say("Draft a reply, don’t send it")
    assert "Local reply preview" in reply and "Nothing saved or sent" in reply
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_natural_apps_and_number(desk):
    await desk.say("Can you pull up Note Pad and the calculator for me?")
    await desk.say("And Calculator too")
    assert [c.args[0].parameters["app_name"] for c in desk.execute.call_args_list] == [
        "notepad", "calculator", "calculator"]
    assert await desk.say("What’s 18% of 750?") == "135."
    await desk.say("Put that number in Notepad")
    opening, write = [c.args[0] for c in desk.execute.call_args_list[-2:]]
    assert opening.launch is write.launch
    assert write.parameters == {"text": "135"}
    await desk.say("18% of 750")
    await desk.say("Clear conversation")
    assert "Which number" in await desk.say("Put that number in Notepad")
    assert desk.execute.call_count == 5


@pytest.mark.asyncio
async def test_mixed_request_and_expiry(desk):
    desk.execute.return_value = ActionResult(False, "Missing app.", error="APP_NOT_FOUND")
    result = await desk.say("Open Calculator and tell me what 18% of 750 is")
    assert "135" in result and "Missing app" in result
    await desk.say("18% of 750")
    desk.dialogue.expires = 0
    assert "Which number" in await desk.say("Put that number in Notepad")
    assert desk.execute.call_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("query", ["How do I open Calculator?", "Don’t open it",
                                    "Just talk about restarting", "Open Notepad only if my report exists"])
async def test_no_prefix_execution(desk, query):
    assert await desk.say(query)
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_proposal_is_bounded_and_requires_answer(desk, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_LLM_ENABLED", True)
    model = AsyncMock(return_value=SimpleNamespace(text='{"apps":["chrome"]}'))
    monkeypatch.setattr("brain.local_llm.generate_local", model)
    await desk.say("I need calculator")
    desk.execute.assert_not_called()
    model.return_value.text = '{"apps":["calculator"]}'
    assert await desk.say("I need calculator") == "Open calculator?"
    desk.execute.assert_not_called()
    await desk.say("yes")
    assert desk.execute.call_args.args[0].parameters == {"app_name": "calculator"}


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ["once", "always", "cancel"])
async def test_native_permissions(desk, monkeypatch, decision):
    import app_access
    from executor.task_executor import TaskExecutor
    monkeypatch.setattr("server.remote_access.desktop_unlocked", lambda: True)
    (config.DATA_DIR / "app-access.json").unlink()
    control = RunControl()
    control.request_access = AsyncMock(return_value=decision)
    tool = TaskExecutor()
    tool.system.open_app = Mock(return_value=ActionResult(True, "OK", {"verified": True}))
    desk.brain.planner.execute_action = tool.execute
    await desk.say("Open Notepad and Calculator", control)
    control.request_access.assert_awaited_once()
    assert control.request_access.await_args.args[1] == ("notepad", "utilities")
    assert tool.system.open_app.call_count == (0 if decision == "cancel" else 2)
    assert app_access.allowed("notepad") == (decision == "always")
    assert app_access.allowed("utilities") == (decision == "always")
    if decision != "always":
        assert not (config.DATA_DIR / "app-access.json").exists()


@pytest.mark.asyncio
async def test_revoke_and_resume_only_missing_app(desk, monkeypatch):
    import app_access
    from executor.task_executor import TaskExecutor
    monkeypatch.setattr("server.remote_access.desktop_unlocked", lambda: True)
    control = RunControl()
    control.request_access = AsyncMock(return_value="once")
    tool = TaskExecutor()
    opened = []

    def launch(app):
        opened.append(app)
        if app == "notepad":
            app_access.set_choice("utilities", False)
        return ActionResult(True, "OK", {"verified": True})
    tool.system.open_app = launch
    desk.brain.planner.execute_action = tool.execute
    assert "Resume launches" in await desk.say("Open Notepad and Calculator", control)
    assert opened == ["notepad"]
    app_access.set_choice("utilities", True)
    await desk.say("Resume launches", control)
    assert opened == ["notepad", "calculator"]
    app_access.set_choice("notepad", False)
    await desk.say("Open Notepad", control)
    control.request_access.assert_not_called()
    assert len(opened) == 2


@pytest.mark.asyncio
async def test_permit_mutation_and_replay(monkeypatch):
    from desktop.access import prepare
    from brain.planner import PlannedAction
    monkeypatch.setattr("server.remote_access.desktop_unlocked", lambda: True)
    control = RunControl()
    control.request_access = AsyncMock(return_value="once")
    action = PlannedAction("open_app", {"app_name": "notepad"})
    grant, error = await prepare([action], control)
    assert not error
    action.parameters["app_name"] = "calculator"
    execute = Mock()
    assert not grant.execute(execute, action).success
    action.parameters["app_name"] = "notepad"
    assert not grant.execute(execute, action).success
    execute.assert_not_called()


@pytest.mark.asyncio
async def test_work_once_then_opt_in(desk):
    from executor.desktop_data import setting
    assert "What do you want" in await desk.say("Get me ready for work")
    await desk.say("Chrome and today’s tasks")
    desk.events.assert_any_call("show_today", "")
    assert desk.execute.call_count == 1
    assert not setting("work_apps")
    assert "Saved" in await desk.say("Remember that for next time")
    assert setting("work_apps") == {"apps": ["chrome"], "today": True}
    await desk.say("Today skip Chrome")
    assert desk.execute.call_count == 1
    await desk.say("start work")
    assert desk.execute.call_count == 2
    await desk.say("Forget my work preference")
    assert not setting("work_apps")


@pytest.mark.asyncio
async def test_conditional_launch_correction_and_stale_target(desk):
    check = desk.brain.planner.executor.file._resolve_and_validate_path
    path = Mock()
    check.return_value = (True, path, "")
    assert "Which file" in await desk.say("Open Notepad only if my report exists")
    assert "Downloads" in await desk.say("Actually, use Downloads")
    desk.execute.assert_not_called()
    path.is_file.side_effect = [True, False]
    assert "changed" in await desk.say("Report.txt")
    check.assert_called_with("Downloads/Report.txt")
    desk.execute.assert_not_called()
    path.is_file.side_effect = [True, True]
    await desk.say("Open Notepad only if my report exists")
    await desk.say("Documents/Report.txt")
    desk.execute.assert_called_once()


@pytest.mark.asyncio
async def test_missing_number_followup(desk):
    assert "Which number" in await desk.say("Put that number in Notepad")
    await desk.say("125")
    assert desk.execute.call_args.args[0].parameters == {"text": "125"}


@pytest.mark.asyncio
async def test_unverified_editor_stops_before_paste(desk):
    desk.execute.return_value = ActionResult(True, "Requested", {"verified": False})
    await desk.say("18% of 750")
    assert "No text" in await desk.say("Put that in Notepad")
    desk.execute.assert_called_once()


@pytest.mark.asyncio
async def test_native_controller_stale_access_answer(monkeypatch):
    from desktop.controller import DesktopController
    controller = DesktopController(None)
    controller.control = RunControl()
    monkeypatch.setattr("server.remote_access.desktop_unlocked", lambda: True)

    def respond(key, prompt):
        if key:
            controller.answer_approval("access-expired", "always")
            controller.answer_approval(key, True)
            controller.answer_approval(key, "always")
    controller.approval.connect(respond)
    assert await controller._request_access("Open Notepad", ("notepad",)) == "once"
    assert controller.pending_id is None
