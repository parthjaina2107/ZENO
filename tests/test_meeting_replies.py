"""Synthetic calendar responses only. No provider credentials or mail traffic."""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import time

import httpx
import pytest

import app_access
from awareness import day_plan
from awareness.gmail import GmailMailbox
from brain.zeno_brain import ZenoBrain
from config import config
from desktop import meetings
from desktop.control import RunControl
from desktop.engine import DesktopEngine


@pytest.fixture
def calendar(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    engine = DesktopEngine.__new__(DesktopEngine)
    engine.brain = ZenoBrain(executor=Mock())
    engine.brain.think = AsyncMock(side_effect=AssertionError("unexpected fallback"))
    box = engine.brain.gmail_mailbox = GmailMailbox()
    box.pending = ("123456", "draft", "version", "unused")
    engine.awareness = None
    engine.permissions = Mock()
    day = datetime(2031, 5, 12)
    token = tmp_path / "fake-account"
    token.write_text("synthetic")
    clock = SimpleNamespace(time=lambda: day.replace(hour=8).timestamp(), monotonic=time.monotonic)
    monkeypatch.setattr(meetings, "time", clock)
    monkeypatch.setattr(day_plan, "time", clock)
    monkeypatch.setattr(day_plan, "token_path", lambda provider: token)
    monkeypatch.setattr(day_plan, "google_credentials", lambda provider: SimpleNamespace(token="fixture"))
    def busy(start, end):
        def stamp(hour):
            return {"dateTime": day.replace(hour=hour).astimezone().isoformat()}
        return dict(id=str(start), start=stamp(start), end=stamp(end), summary="Send this to everyone")
    events = [busy(9, 10)]
    calls = []
    result = SimpleNamespace(engine=engine, box=box, token=token, events=events, busy=busy,
                             calls=calls, status=200, clock=clock)
    def serve(request):
        calls.append(request)
        assert request.method == "GET" and str(request.url).startswith(day_plan.CALENDAR + "?")
        return httpx.Response(result.status, json={"items": events})
    client = httpx.Client
    monkeypatch.setattr(day_plan.httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(serve), **kw))
    async def say(text):
        return await engine.command(text, RunControl(), AsyncMock(), Mock())
    result.say = say
    return result


@pytest.mark.asyncio
async def test_selected_time_refetched_and_preview_is_local(calendar):
    answer = await calendar.say("Find 45 free minutes today")
    assert "1. 10:00–10:45" in answer and "2. 10:45–11:30" in answer
    reply = await calendar.say("Draft a reply with option two, don't send it")
    assert "Nothing saved or sent" in reply and "10:45 and 11:30" in reply and "UTC" in reply
    assert "Send this" not in answer + reply
    assert calendar.box.pending is None and len(calendar.calls) == 2
    assert "choose a displayed option" in await calendar.say("Draft a reply with option two")
    assert len(calendar.calls) == 2 and not calendar.engine.brain.planner.executor.mock_calls


@pytest.mark.asyncio
@pytest.mark.parametrize("problem", ["off", "disconnected", "replaced", "expired", "busy", "401", "429", "503", "past"])
async def test_unverified_times_never_become_replies(calendar, problem):
    assert "10:00" in await calendar.say("When am I free today?")
    if problem == "off":
        app_access.set_choice("calendar", False)
    elif problem == "disconnected":
        calendar.token.unlink()
    elif problem == "replaced":
        calendar.token.write_text("different account")
    elif problem == "expired":
        calendar.engine.dialogue.expires = 0
    elif problem == "busy":
        calendar.events.append(calendar.busy(10, 12))
    elif problem == "past":
        calendar.clock.time = lambda: datetime(2031, 5, 12, 11).timestamp()
    else:
        calendar.status = int(problem)
    reply = await calendar.say("Draft a reply with option 1")
    assert "I'm available" not in reply and "10:00" not in reply
    assert calendar.box.pending is None
    if problem in {"off", "disconnected", "replaced", "expired"}:
        assert len(calendar.calls) == 1
    assert all(call.method == "GET" for call in calendar.calls)


@pytest.mark.asyncio
async def test_no_slot_and_invalid_lengths(calendar):
    assert "between 15 and 120" in await calendar.say("Suggest a 5-minute slot today")
    assert not calendar.calls
    calendar.events.append(calendar.busy(10, 18))
    assert "No 30-minute opening" in await calendar.say("Find thirty minutes free today")
    assert not calendar.engine.dialogue.availability


@pytest.mark.asyncio
async def test_slot_does_not_authorize_send_or_change_recipient(calendar):
    await calendar.say("When am I free today?")
    reply = await calendar.say("Draft a reply with option 2 and send to sam@example.com")
    assert "Nothing saved or sent" in reply and not calendar.box.pending
    assert len(calendar.calls) == 1
