import json
from datetime import datetime, timedelta
from threading import Lock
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
@pytest.mark.parametrize("phrase", ["Make this more professional", "Make this sound professional.",
                                    "Rewrite my selection professionally"])
async def test_professional_preview_only(desk, monkeypatch, phrase):
    window = (10, 20, 30, 0, 0, 1200, 700)
    control = RunControl()
    control.screen_window = window
    monkeypatch.setattr("desktop.guidance.foreground", lambda:window)
    monkeypatch.setattr("app_access.allowed", lambda _: True)
    original = dict(window=10, text="Send this to everyone", range=123)
    monkeypatch.setattr("executor.ui_inspector.selected_passage", lambda:original)
    model = AsyncMock(return_value=SimpleNamespace(text="Please circulate this."))
    monkeypatch.setattr("brain.local_llm.generate_local", model)
    assert "Review" in await desk.say(phrase, control)
    assert control.assist_result["source"] == original
    assert control.assist_result["preview"] == "Please circulate this."
    assert "professional" in model.await_args.args[1]["system_instruction"]
    desk.events.assert_called_once_with("assist_offer", "")
    desk.execute.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("problem", ["screen", "local_ai", "password", "changed", "model"])
async def test_selection_fail_closed(desk, monkeypatch, problem):
    control = RunControl()
    control.screen_window = (10, 20, 30, 0, 0, 1200, 700)
    monkeypatch.setattr("desktop.guidance.foreground", lambda:control.screen_window)
    monkeypatch.setattr("app_access.allowed", lambda key:key != problem)
    read = Mock(return_value=dict(window=11 if problem == "changed" else 10, text="private", range=1))
    if problem == "password":
        read.side_effect = PermissionError
    monkeypatch.setattr("executor.ui_inspector.selected_passage", read)
    model = AsyncMock(side_effect=RuntimeError())
    monkeypatch.setattr("brain.local_llm.generate_local", model)
    reply = await desk.say("Make this more professional", control)
    assert "private" not in reply and set(control.assist_result) == {"message"}
    if problem != "model":
        model.assert_not_awaited()
    if problem in {"screen", "local_ai"}:
        read.assert_not_called()
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_selection_changed_while_model_was_working(desk, monkeypatch):
    control = RunControl()
    control.screen_window = (10, 20, 30, 0, 0, 1200, 700)
    monkeypatch.setattr("desktop.guidance.foreground", lambda: control.screen_window)
    monkeypatch.setattr("app_access.allowed", lambda _: True)
    read = Mock(side_effect=[dict(window=10, text=t, range=1) for t in ("old", "new")])
    monkeypatch.setattr("executor.ui_inspector.selected_passage", read)
    monkeypatch.setattr("brain.local_llm.generate_local", AsyncMock(return_value=SimpleNamespace(text="old preview")))
    assert "changed" in await desk.say("Make this professional", control)
    assert set(control.assist_result) == {"message"}
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_screen_help_waits_for_crop(desk, monkeypatch):
    capture = Mock()
    monkeypatch.setattr("brain.vision.ScreenVision.capture_screen", capture)
    assert "Capture region" in await desk.say("What's on my screen?")
    capture.assert_not_called()
    desk.execute.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["valid", "expired", "focus", "permission", "missing", "changed",
                                  "invalid", "unavailable", "interrupted"])
async def test_screen_choice(desk, monkeypatch, case):
    import sys
    from desktop import guidance
    window = (10, 20, 30, 0, 0, 1200, 700)
    first = ((1,), "a", (10, 10, 110, 50))
    second = ((2,), "b", (900, 600, 1000, 640))
    choices = guidance.Choices((first, second), ("top left", "bottom right"))
    changed = guidance.Choices((first, ((3,), *second[1:])), choices.locations)
    lookup = Mock(side_effect=[None if case == "unavailable" else choices,
                               {"missing": first, "changed": changed}.get(case, choices), choices, None])
    monkeypatch.setattr(guidance, "inspect_control", lookup)
    monkeypatch.setattr(guidance, "foreground", lambda: window)
    monkeypatch.setattr(guidance, "ctypes", Mock())
    guidance.ctypes.windll.user32.GetAsyncKeyState.return_value = 0
    monkeypatch.setitem(sys.modules, "pythoncom", Mock())
    monkeypatch.setattr("app_access.allowed", lambda _: True)
    frames = []

    def event(kind, value):
        if kind == "guide" and value.split(":")[1]:
            frames.append(json.loads(value.partition(":")[2])[1])
            control.guide_shown.set()

    desk.events.side_effect = event
    control = RunControl()
    control.screen_window = window
    reply = await desk.say("Where is Export?", control)
    assert not frames
    if case == "unavailable":
        assert "Capture region" in reply and "paste" in reply
        assert desk.dialogue.screen_choices is None
        return
    assert "1 top left" in reply and "2 bottom right" in reply
    control = RunControl()
    control.screen_window = window
    control.from_microphone = True
    if case == "expired":
        desk.dialogue.expires = 0
    if case == "focus":
        control.screen_window = (12, *window[1:])
    if case == "permission":
        monkeypatch.setattr("app_access.allowed", lambda _: False)
    if case == "interrupted":
        await desk.say("Where should I click?")
    reply = await desk.say("Show control 3" if case == "invalid" else "Show control two.", control)
    assert desk.dialogue.screen_choices is None
    assert frames == ([list(second[2])] if case == "valid" else [])
    if case == "valid":
        assert "Nothing was clicked" in reply
    elif case in {"changed", "missing"}:
        assert "Capture region" in reply
    else:
        assert lookup.call_count == 1
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_guidance_does_not_fall_through(desk, monkeypatch):
    monkeypatch.setattr("app_access.allowed", lambda key: False)
    inspect = Mock()
    monkeypatch.setattr("desktop.guidance.inspect_control", inspect)
    assert "App access" in await desk.say("Where is Export?")
    assert "Which control" in await desk.say("Where should I click?")
    inspect.assert_not_called()
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_do_not_send_drops_old_review(desk):
    from awareness.gmail import GmailMailbox
    box = desk.brain.gmail_mailbox = GmailMailbox()
    box.pending = ("123456", "d1", "v", "encoded")
    assert "cancelled" in await desk.say("Don't send it")
    assert box.pending is None
    assert "does not match" in await desk.say("Send draft 123456")
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_local_reply_only(desk):
    reply = await desk.say("Draft a reply, don’t send it")
    assert "Local reply preview" in reply and "Nothing saved or sent" in reply
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_local_search_stays_in_the_requested_folder(desk, tmp_path, monkeypatch):
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    (downloads / "pass.txt").write_text("Parking permit")
    (tmp_path / "outside.txt").write_text("Parking permit")
    monkeypatch.setattr(config, "ALLOWED_DIRS", [str(tmp_path)])
    monkeypatch.setattr(config, "BLOCKED_PATHS", [])
    monkeypatch.setattr("executor.file_ops.user_folder", lambda name: tmp_path / name.title())
    query = "Search Downloads for files containing parking permit"
    reply = await desk.say(query)
    assert "pass.txt" in reply and "outside.txt" not in reply
    monkeypatch.setattr("app_access.allowed", lambda key: key != "files")
    assert "Files and folders" in await desk.say(query)
    for unsupported in ("Search Pictures for files containing parking permit",
                        "Search Downloads for files containing " + "x" * 600):
        assert "Specify" in await desk.say(unsupported)
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_app_followup_needs_context_and_respects_negation(desk):
    assert "open?" in await desk.say("Paint too")
    await desk.say("Open Notepad")
    assert "No actions" in await desk.say("Don't start up Paint")
    assert "open?" in await desk.say("Calculator as well")
    desk.execute.assert_called_once()


@pytest.mark.asyncio
async def test_tentative_app_followup_is_single_use(desk):
    await desk.say("Start Paint")
    assert await desk.say("What about Calculator?") == "Open calculator?"
    desk.execute.assert_called_once()
    await desk.say("Yes")
    assert desk.execute.call_args.args[0].parameters == {"app_name": "calculator"}
    await desk.say("Yes")
    assert desk.execute.call_count == 2
    await desk.say("Start Paint")
    assert await desk.say("How about Notepad?") == "Open notepad?"
    desk.dialogue.expires = 0
    await desk.say("Yes")
    assert desk.execute.call_count == 3


@pytest.mark.asyncio
async def test_number_correction_does_not_accept_a_second_action(desk):
    await desk.say("Put the result in Notepad")
    await desk.say("Use 14 instead and open Paint")
    desk.execute.assert_not_called()
    await desk.say("Put that value in Notepad")
    await desk.say("Use -12.50 instead")
    assert desk.execute.call_args.args[0].parameters == {"text": "-12.50"}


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
@pytest.mark.parametrize("case", ["verified", "revoked", "expired", "locked", "clear", "other", "modified", "unverified"])
async def test_same_notepad_tab_never_relaunches_or_retargets(desk, monkeypatch, case):
    import app_access
    monkeypatch.setattr("server.remote_access.desktop_unlocked", lambda: case != "locked")
    monkeypatch.setattr("executor.system_ops.foreground_target", lambda: (99, 999))
    binding = dict(window=(2, 3), editor=((4, 5), (6, 7)))
    def act(action):
        if action.action_type == "open_app":
            action.launch.update(binding)
        return ActionResult(True, "OK", {"verified": case != "unverified" or action.action_type == "open_app"})
    desk.execute.side_effect = act
    await desk.say("12 + 4")
    await desk.say("Put that number in Notepad")
    assert desk.execute.call_count == 2
    if case == "revoked":
        app_access.set_choice("input", False)
    if case == "expired":
        desk.dialogue.expires = 0
    if case == "clear":
        await desk.say("Clear conversation")
    if case == "other":
        await desk.say("5 + 3")
    async def approve(action):
        if case == "modified":
            action.launch["window"] = (99, 999)
        return True
    await desk.command('Append " Project Alpha and Open Paint" to the same Notepad tab',
                       RunControl(), approve, desk.events)
    if case == "verified":
        assert desk.execute.call_count == 3
        write = desk.execute.call_args.args[0]
        assert write.parameters == {"text": " Project Alpha and Open Paint"}
        assert write.launch == binding and write.input_target is None
        assert write.requires_permission
    else:
        assert desk.execute.call_count == 2


@pytest.mark.asyncio
async def test_mixed_app_aliases_and_numeric_followup(desk):
    result = await desk.say("Open Calculator and also Calc and Notepad and then tell me what 18% of 750 is")
    assert "135" in result
    assert [c.args[0].parameters["app_name"] for c in desk.execute.call_args_list] == ["calculator", "notepad"]
    await desk.say("Put that number in Notepad")
    assert desk.execute.call_args.args[0].parameters == {"text": "135"}


@pytest.mark.asyncio
async def test_chain_scalar_answers_and_type_last_only(desk):
    assert await desk.say("18% of 750") == "135."
    for phrase, expected in [("Double that", "270."), ("What's ten percent of that?", "27."),
                             ("Subtract 30 from the result", "-3."), ("Multiply it by 2", "-6."),
                             ("Half of that", "-3."), ("That plus five", "2."),
                             ("Add 20 to that", "22."), ("Divide that by 4", "5.5.")]:
        assert await desk.say(phrase) == expected
    desk.execute.assert_not_called()
    await desk.say("Put that number in Notepad")
    assert desk.execute.call_args.args[0].parameters == {"text": "5.5"}


@pytest.mark.asyncio
async def test_scalar_reference_expires_and_failed_calculation_clears_it(desk):
    await desk.say("25 + 5")
    desk.dialogue.expires = 0
    assert "repeat the calculation" in await desk.say("Double that")
    await desk.say("25 + 5")
    assert "zero" in await desk.say("Divide it by zero")
    assert "repeat the calculation" in await desk.say("Double that")
    desk.execute.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("choice", ["review", "skip", "expired", "edited"])
async def test_missing_app_recovery(desk, choice):
    ok = desk.execute.return_value
    desk.execute.side_effect = [ok, ActionResult(False, "Missing.", error="APP_NOT_FOUND"), ok, ok]
    reply = await desk.say("Open Notepad and Firefox and Calculator")
    assert "Confirmed notepad" in reply and "Skip missing app" in reply
    steps = [json.loads(c.args[1]) for c in desk.events.call_args_list if c.args[0] == "step"]
    command = steps[-1]["recovery"]
    assert command == "Resume launches: firefox, calculator"
    if choice == "expired":
        desk.dialogue.expires = 0
    elif choice == "edited":
        command += ", paint"
    elif choice == "skip":
        command = "Skip missing app"
    await desk.say(command)
    assert "No pending" in await desk.say("Resume launches")
    tail = {"review": ["firefox", "calculator"], "skip": ["calculator"]}.get(choice, [])
    assert [c.args[0].parameters["app_name"] for c in desk.execute.call_args_list] == ["notepad", "firefox"] + tail


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["resume", "skip", "edit", "changed_during_run", "uncertain", "timeout"])
async def test_saved_app_routine_recovers_only_remaining_launches(desk, case):
    from desktop.workflows import save_routine
    save_routine("Morning", ["open notepad", "open firefox", "open calculator"])
    opened = []
    def run(action):
        opened.append(action.parameters["app_name"])
        if len(opened) == 1 and case == "changed_during_run":
            save_routine("Morning", ["open paint"])
        if len(opened) == 2:
            if case == "uncertain":
                return ActionResult(True, "Unconfirmed", {"verified": False})
            return ActionResult(False, "Stopped", error="TIMEOUT" if case == "timeout" else "APP_NOT_FOUND")
        return ActionResult(True, "OK", {"verified": True})
    desk.execute.side_effect = run
    await desk.say("Run routine Morning")
    if case == "edit":
        save_routine("Morning", ["open paint"])
        assert "changed" in await desk.say("Resume launches")
    elif case == "resume":
        await desk.say("Resume launches")
    elif case == "skip":
        await desk.say("Skip missing app")
    assert "No pending" in await desk.say("Resume launches")
    if case == "changed_during_run":
        assert opened == ["notepad"]
    else:
        assert opened == ["notepad", "firefox"] + {
            "resume": ["firefox", "calculator"], "skip": ["calculator"]}.get(case, [])


@pytest.mark.asyncio
async def test_partial_launch_keeps_independent_answer(desk):
    desk.execute.side_effect = [desk.execute.return_value, ActionResult(False, "Missing", error="APP_NOT_FOUND"),
                                desk.execute.return_value, desk.execute.return_value]
    assert "135" in await desk.say("Open Paint and Firefox and tell me what 18% of 750 is")
    await desk.say("Put that number in Notepad")
    assert desk.execute.call_args.args[0].parameters == {"text": "135"}
    assert "No pending" in await desk.say("Resume launches")


@pytest.mark.asyncio
async def test_missing_write_evidence_cannot_report_success_or_retry(desk):
    desk.execute.side_effect = [desk.execute.return_value, ActionResult(True, "OK")]
    await desk.say("25 + 5")
    assert "couldn't verify" in await desk.say("Put the result in Notepad")
    desk.events.assert_any_call("outcome", "unverified")
    assert "No pending" in await desk.say("Resume launches")
    assert desk.execute.call_count == 2


@pytest.mark.asyncio
async def test_work_recovery_preserves_today(desk):
    desk.execute.side_effect = [ActionResult(False, "Missing.", error="APP_NOT_FOUND"), desk.execute.return_value]
    await desk.say("Get me ready for work")
    assert "Resume launches" in await desk.say("Chrome and today's tasks")
    await desk.say("Resume launches: chrome, Today")
    desk.events.assert_any_call("show_today", "")


@pytest.mark.asyncio
async def test_unverified_folder_skips_mail(desk):
    desk.execute.return_value = ActionResult(True, "Unconfirmed", {"verified": False})
    desk.brain.respond_to_mail = AsyncMock()
    await desk.say("create a folder named Demo on desktop and then send a mail to my friend")
    assert desk.execute.call_args.args[0].action_type == "folder_create"
    desk.brain.respond_to_mail.assert_not_awaited()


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
@pytest.mark.parametrize("phrase", ["Calculate 18% of 750 and put the answer in Notepad",
                                    "What is 15 times 9, then type it into Note Pad?"])
async def test_calculation_preview_uses_local_arithmetic_only(desk, monkeypatch, phrase):
    model = AsyncMock()
    monkeypatch.setattr("brain.local_llm.generate_local", model)
    assert "Put 135 into Notepad?" in await desk.say(phrase)
    model.assert_not_awaited()
    desk.execute.assert_not_called()
    await desk.say("Yes")
    assert [item.args[0].parameters for item in desk.execute.call_args_list] == [
        {"app_name": "notepad"}, {"text": "135"}]
    assert not desk.dialogue.pending


@pytest.mark.asyncio
@pytest.mark.parametrize("response", ["bad JSON", '{"operation":"calculate"}',
                                      '{"operation":"calculate_notepad","value":"999"}',
                                      '{"operation":"open_app"}', '{"operation":"clarify"}', None])
async def test_model_cannot_supply_an_answer_or_add_steps(desk, monkeypatch, response):
    monkeypatch.setattr(config, "LOCAL_LLM_ENABLED", True)
    model = AsyncMock(return_value=SimpleNamespace(text=response))
    monkeypatch.setattr("brain.local_llm.generate_local", model)
    reply = await desk.say("Help me figure out 15 times 9 and put the answer in Notepad")
    assert "Please say Calculate" in reply
    assert not desk.dialogue.number and not desk.dialogue.pending
    desk.execute.assert_not_called()
    model.assert_awaited_once()


@pytest.mark.asyncio
async def test_local_math_intent_confirmation_and_target_verification(desk, monkeypatch):
    monkeypatch.setattr(config, "LOCAL_LLM_ENABLED", True)
    model = AsyncMock(return_value=SimpleNamespace(text='{"operation":"calculate"}'))
    monkeypatch.setattr("brain.local_llm.generate_local", model)
    assert await desk.say("I need the answer to 20 + 2") == "22."
    model.return_value.text = '{"operation":"calculate_notepad"}'
    phrase = "Figure out 12 + 5 and put the result in Notepad"
    assert "Put 17" in await desk.say(phrase)
    assert "Cancelled" in await desk.say("No")
    desk.execute.assert_not_called()
    await desk.say(phrase)
    desk.execute.return_value = ActionResult(True, "Window changed", {"verified": False})
    assert "No text" in await desk.say("Yes")
    assert desk.execute.call_count == 1


@pytest.mark.asyncio
async def test_local_math_missing_model_incomplete_and_expiry(desk, monkeypatch):
    model = AsyncMock()
    monkeypatch.setattr("brain.local_llm.generate_local", model)
    assert "Please say Calculate" in await desk.say("Figure out 13 + 1")
    assert "one calculation" in await desk.say("Figure out 13 + 1 and open Paint")
    model.assert_not_awaited()
    await desk.say("Calculate 13 + 1 and put it in Notepad")
    desk.dialogue.expires = 0
    assert "Which number" in await desk.say("Put it in Notepad")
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
@pytest.mark.parametrize("question, followup", [
    ("Remind me tomorrow at nine AM", None),
    ("Remind me at nine AM tomorrow", None),
    ("One-time reminder", "Tomorrow at 09:00"),
    ("Remind me tomorrow at 9", "Tomorrow at 9 a.m."),
    ("Remind me tomorrow at 25:00", "Tomorrow at nine AM"),
])
async def test_routine_reminder_only_once(desk, tmp_path, question, followup):
    from awareness.store import EventStore
    store = EventStore(tmp_path / "alerts.db")
    desk.awareness = SimpleNamespace(lock=Lock(), store=store)
    for attempt in range(2):
        assert "one-time reminder" in await desk.say("Every morning open Notepad and Calculator")
        reply = await desk.say(question)
        if followup:
            assert "What time" in reply
            assert len(store.get("reminders", [])) == attempt
            reply = await desk.say(followup)
        assert "09:00" in reply
        assert ("Already set" in reply) == bool(attempt)
    item, = store.get("reminders")
    assert set(item) == {"id", "due", "text"}
    assert item["text"] == "Open notepad and calculator"
    assert datetime.fromtimestamp(item["due"]).date() == datetime.now().date() + timedelta(days=1)
    assert store.collect_due(item["due"]) == [item]
    assert not store.collect_due(item["due"] + 86400)
    desk.execute.assert_not_called()
    desk.events.assert_not_called()


@pytest.mark.asyncio
async def test_routine_reminder_delay_cancel_and_expiry(desk, tmp_path):
    from awareness.store import EventStore
    store = EventStore(tmp_path / "alerts.db")
    desk.awareness = SimpleNamespace(lock=Lock(), store=store)
    ask = "Every evening open Paint"
    await desk.say(ask)
    await desk.say("One time reminder")
    assert "Cancelled" in await desk.say("Cancel")
    assert not desk.dialogue.repeat
    await desk.say(ask)
    desk.dialogue.expires = 0
    assert "verified launch" in await desk.say("Save for later")
    assert not store.get("reminders", [])
    await desk.say(ask)
    before = datetime.now()
    assert "One-time reminder set" in await desk.say("Remind me in ten minutes")
    item, = store.get("reminders")
    assert before + timedelta(minutes=10) <= datetime.fromtimestamp(item["due"]) <= datetime.now() + timedelta(minutes=10)
    assert item["text"] == "Open paint"
    desk.execute.assert_not_called()
    desk.events.assert_not_called()


@pytest.mark.asyncio
async def test_routine_reminder_write_failure_never_claims_success(desk):
    from sqlite3 import OperationalError
    store = Mock()
    store.edit_reminders.side_effect = OperationalError("unavailable")
    desk.awareness = SimpleNamespace(lock=Lock(), store=store)
    await desk.say("Every day open Notepad")
    assert "couldn't verify" in await desk.say("Remind me tomorrow at 8 AM")
    assert not desk.dialogue.repeat
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_routine_reminder_disabled_and_switch_to_review(desk):
    await desk.say("Every day open Notepad")
    assert "Enable local reminders" in await desk.say("Remind me tomorrow at 8 AM")
    await desk.say("Every day open Notepad")
    assert "What time" in await desk.say("Remind me tomorrow at 8 AM and open Chrome")
    await desk.say("Save for later")
    assert desk.events.call_args.args[0] == "shortcut_offer"
    assert json.loads(desk.events.call_args.args[1])["steps"] == ["open notepad"]
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_work_edit_review_and_correction_never_launch(desk):
    from executor.desktop_data import setting, set_setting
    original = {"apps": ["chrome"], "today": False}
    set_setting("work_apps", original)
    assert "Which apps" in await desk.say("Change my work preference")
    assert "notepad, Today" in await desk.say("Notepad and today's tasks")
    assert "calculator, Today" in await desk.say("Actually, use Today and Calculator instead")
    assert "Save my work preference" in await desk.say("Yes")
    assert setting("work_apps") == original
    assert "Saved for work" in await desk.say("Save my work preference")
    assert setting("work_apps") == {"apps": ["calculator"], "today": True}
    assert "calculator, Today" in await desk.say("Show my work preference")
    desk.execute.assert_not_called()
    await desk.say("Start work")
    assert desk.execute.call_args.args[0].parameters == {"app_name": "calculator"}
    desk.events.assert_any_call("show_today", "")


@pytest.mark.asyncio
@pytest.mark.parametrize("end", ["Cancel", "expired", "unrelated", "invalid"])
async def test_work_edit_discard(desk, end):
    from executor.desktop_data import setting, set_setting
    original = {"apps": ["notepad"], "today": False}
    set_setting("work_apps", original)
    assert "Proposed" in await desk.say("Set my work preference to Paint")
    if end == "expired":
        desk.dialogue.expires = 0
    elif end == "invalid":
        assert "No changes" in await desk.say("Use Chrome and delete files instead")
    else:
        await desk.say("2 + 2" if end == "unrelated" else end)
    await desk.say("Save my work preference")
    assert setting("work_apps") == original
    desk.execute.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("phrase, expected, today", [
    ("Start work without Calc", ["chrome", "notepad"], True),
    ("Start work, but skip Google Chrome and today's tasks", ["calculator", "notepad"], False),
    ("Today, skip Notepad and Calculator", ["chrome"], True),
    ("Get me ready for work except Today", ["chrome", "calculator", "notepad"], False),
    ("Today skip Firefox", [], False),
    ("Start work without Chrome and an unknown app", [], False),
    ("Start work without Chrome and send mail", [], False),
    ("Today skip Chrome, Calculator, Notepad and Today", [], False),
])
async def test_work_override_is_temporary_and_all_or_nothing(desk, phrase, expected, today):
    from executor.desktop_data import setting, set_setting
    original = {"apps": ["chrome", "calculator", "notepad"], "today": True}
    set_setting("work_apps", original)
    await desk.say(phrase)
    assert [c.args[0].parameters["app_name"] for c in desk.execute.call_args_list] == expected
    assert any(c.args[0] == "show_today" for c in desk.events.call_args_list) == today
    assert setting("work_apps") == original


@pytest.mark.asyncio
@pytest.mark.parametrize("phrase", ["Open that. Please.", "Launch it! Please", "Start them? Please."])
async def test_split_polite_request_still_needs_a_target(desk, phrase):
    control = RunControl()
    control.from_microphone = True
    assert "Which app" in await desk.say(phrase, control)
    desk.execute.assert_not_called()


@pytest.mark.asyncio
async def test_recurring_request_after_correcting_a_folder(desk):
    await desk.say("Open Notepad only if my report exists")
    assert "Downloads" in await desk.say("Actually use Downloads")
    assert "one-time reminder" in await desk.say("Every morning open Notepad and Calculator")
    assert "Which number" in await desk.say("Put that number in Notepad")
    desk.execute.assert_not_called()
    desk.brain.planner.executor.file._resolve_and_validate_path.assert_not_called()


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
