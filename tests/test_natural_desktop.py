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
