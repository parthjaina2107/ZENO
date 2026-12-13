import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import app_access
from awareness.service import AwarenessService
from awareness.store import EventStore
from brain import live
from brain.companion import format_reply
from brain.zeno_brain import ZenoBrain
from config import config


@pytest.fixture
def brain(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    return ZenoBrain()


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "QUIET_HOURS", "")
    return AwarenessService(EventStore(tmp_path / "events.db"), [])


@pytest.mark.parametrize("query,expected", [
    ("Write a polite two-sentence email asking for Friday off. Just show me the text.", "Friday off? Thank"),
    ("Draft a 2-sentence message requesting a meeting.", "a meeting? Thank"),
    ("Can you suggest a short indoor workout without equipment?", "5-minute indoor"),
    ("Suggest a 12 minute workout with no equipment", "12-minute indoor"),
])
def test_local_replies(brain, query, expected):
    reply = asyncio.run(brain.think(query))
    assert expected in reply.message
    assert reply.kind == "chat" and not reply.actions and not brain.gmail_mailbox


def test_recipe_and_explicit_chat(brain, service, monkeypatch):
    brain.awareness = service
    model = AsyncMock(side_effect=[SimpleNamespace(text=json.dumps(result)) for result in [
        {"ingredients": "1 cup flour", "directions": "Bake for 25 minutes at 175 C."},
        {"reply": "Talk only."}]])
    monkeypatch.setattr("brain.zeno_brain.reasoning_available", lambda client: True)
    monkeypatch.setattr("brain.zeno_brain.call_gemini_with_fallback", model)
    monkeypatch.setattr(live, "read", AsyncMock())
    reply = asyncio.run(brain.think("Remind me how to bake a cake, without setting a reminder."))
    assert "1 cup flour" in reply.message and "Bake for 25" in reply.message
    assert not reply.actions and not service.store.get("reminders", [])
    assert asyncio.run(brain.think("Chat: Weather in Delhi")).message == "Talk only."
    live.read.assert_not_awaited()


def test_structure():
    assert format_reply({"sentence_1": "Hello Tina, Thanks!", "sentence_2": "See you soon"},
                        ["sentence_1", "sentence_2"]) == "Thanks! See you soon."
    with pytest.raises(ValueError):
        format_reply({"reply": "  "}, ["reply"])


@pytest.mark.parametrize("text", [
    "Don't check weather in Delhi", "draft a message about NBA scores", "weather in Pune and open a file",
    "Watch NFL scores", "Remind me to check NBA scores", "write about weather in Tokyo",
])
def test_not_lookup(text):
    assert live.request(text) is None


def test_permissions_and_invalid_places(monkeypatch, brain):
    monkeypatch.setattr(live, "read", AsyncMock())
    for text in ["Weather", "Weather at my address", "Weather near me", "Weather in https://example.com"]:
        assert "city" in asyncio.run(live.lookup(text))
    for key, text in [("weather", "Weather in Cairo"), ("sports", "cricket scores")]:
        app_access.set_choice(key, False)
        assert asyncio.run(brain.think(text)).message == app_access.denial(key)
    live.read.assert_not_awaited()


def weather_data(offset=0):
    now = datetime.now(timezone.utc) + timedelta(hours=offset)
    return [json.dumps({"results": [{"name": "Delhi", "country": "India", "latitude": 28, "longitude": 77}]}),
            json.dumps({"utc_offset_seconds": 0, "current": {
                "time": now.replace(tzinfo=None).isoformat(), "temperature_2m": 17, "weather_code": 0,
                "relative_humidity_2m": 40, "wind_speed_10m": 8},
                "daily": {"time": [(now.date() + timedelta(days=d)).isoformat() for d in range(2)],
                          "temperature_2m_max": [24, 81], "temperature_2m_min": [12, 61],
                          "precipitation_probability_max": [90, 25], "weather_code": [61, 2]}})]


def test_conditions_and_forecast(monkeypatch, brain):
    read = AsyncMock(side_effect=weather_data() + weather_data() + weather_data())
    monkeypatch.setattr(live, "read", read)
    result = asyncio.run(brain.think("Hey Zeno, what is the weather right now in Delhi?"))
    assert "17°C" in result.message and "Open-Meteo" in result.message and not result.actions
    assert read.await_args_list[0].args[2]["name"] == "delhi"
    answer = asyncio.run(live.lookup("Can you give me a forecast for Delhi, India tomorrow in Fahrenheit?"))
    assert "81°F" in answer and "25%" in answer and "17°" not in answer
    assert read.await_args.args[2]["temperature_unit"] == "fahrenheit"
    assert "take an umbrella" in asyncio.run(live.lookup("Do I need an umbrella in Delhi today?"))


@pytest.mark.parametrize("text,results", [
    ("Weather in Delhi", weather_data(-3)), ("NBA scores", ["{}"]),
    ("Cricket scores", [b"<!DOCTYPE rss><rss/>"]), ("IPL cricket scores", [b"<rss>"]),
    ("What is the temperature in Bonn?", [TimeoutError()]),
])
def test_bad_source(monkeypatch, text, results):
    monkeypatch.setattr(live, "read", AsyncMock(side_effect=results))
    assert "couldn't verify" in asyncio.run(live.lookup(text))


def test_cricket(monkeypatch, brain):
    stamp = format_datetime(datetime.now(timezone.utc))
    raw = (f"<rss><channel><pubDate>{stamp}</pubDate>"
           "<item><title>Australia Women 90/3 v India Women 67/2</title></item>"
           "<item><title>India v Sri Lanka</title></item></channel></rss>").encode()
    monkeypatch.setattr(live, "read", AsyncMock(return_value=raw))
    result = asyncio.run(brain.think("Please tell me the live score of the India cricket match."))
    assert result.message.startswith("India v Sri Lanka (no score posted)")
    assert "India Women 67/2" in result.message and not result.actions
    with pytest.raises(ValueError):
        live.cricket(raw.replace(stamp.encode(), b"Sun, 01 Jan 2023 00:00:00 GMT"), "")


@pytest.mark.parametrize("query", ["How are the NBA games going?", "Any updates on the NFL games?",
                                   "EPL results", "Show me Hawks NHL scores"])
def test_sports(query, monkeypatch):
    def event(state, detail):
        return {"status": {"type": {"state": state, "shortDetail": detail}},
                "date": datetime.now(timezone.utc).isoformat(),
                "competitions": [{"competitors": [{"team": {"displayName": name}, "score": score}
                                                   for name, score in [("Hawks", "13"), ("Bears", "17")]]}]}
    monkeypatch.setattr(live, "read", AsyncMock(return_value=json.dumps(
        {"events": [event("pre", "Scheduled"), event("post", "Final"), event("in", "Q2")]})))
    reply = asyncio.run(live.lookup(query))
    assert "Hawks vs Bears (Scheduled)" in reply
    assert reply.index("Bears 17 (Q2)") < reply.index("Bears 17 (Final)")
    assert "No matching game" in asyncio.run(live.lookup("Lions NBA scores"))


def test_watch_changes_focus_stop_and_revocation(brain, service, monkeypatch):
    mock = AsyncMock(side_effect=["A. ESPN, checked 11 Dec 10:20 UTC.", "A. ESPN, checked 11 Dec 10:23 UTC.",
                                  "B. ESPN, checked 11 Dec 10:26 UTC."])
    assert "Enable awareness" in asyncio.run(brain.think("watch NBA scores")).message
    brain.awareness = service
    assert "3 minutes" in asyncio.run(brain.think("watch NBA scores")).message
    monkeypatch.setattr(live, "lookup", mock)
    service.handle_command("focus mode")
    service.poll()
    service.poll()
    assert mock.await_count == 1
    service.last_spoken = -100000
    assert service.next_announcement(desktop=True) is None
    service.handle_command("resume updates")
    assert service.next_announcement(desktop=True).startswith("A.")
    watch = service.live_updates.watches["sports"]
    watch.due = 0
    service.poll()
    assert service.live_updates.take() is None
    watch.due = 0
    service.poll()
    assert service.live_updates.take().startswith("B.")
    app_access.set_choice("sports", False)
    service.poll()
    assert not service.live_updates.watches
    assert "15 minutes" in service.handle_command("watch weather in London")
    assert "London" in service.handle_command("list live updates")
    service.handle_command("stop live updates")
    assert not service.live_updates.watches


def test_second_timer(brain, service, monkeypatch):
    brain.awareness = service
    monkeypatch.setattr("awareness.service.time.time", lambda: 1800000000)
    reply = asyncio.run(brain.think("Start a 90 second timer"))
    assert "polling" in reply.message
    assert service.store.get("reminders", [])[0]["due"] == 1800000090
