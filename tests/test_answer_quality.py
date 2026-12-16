"""Regression tests for question routing, format constraints and in-app alarms."""
import asyncio
from datetime import datetime
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from awareness.reminders import parse
from awareness.sources import WorkAndSystem
from awareness.service import AwarenessService
from awareness.store import EventStore
from brain.answers import local_answer, guidance
from brain.companion import answer_format, format_reply
from brain.zeno_brain import ZenoBrain
from config import config


@pytest.mark.parametrize("request_text,expected", [
    ("Which comes first in the dictionary, anteater or ant?", "ant comes before anteater"),
    ("Which word goes first alphabetically, Mango or Apple?", "Apple comes before Mango"),
    ("Sort these alphabetically: tea, coffee, bread.", "bread, coffee, tea"),
    ("How can I undo a change in Windows?", "Ctrl+Z"),
    ("How do I paste in most Windows applications?", "Ctrl+V"),
    ('Rewrite "Give me a minute" so it sounds respectful?', "Could you please give me a minute?"),
    ("Write a one-sentence apology for forgetting the receipt. Text only.", "I'm sorry for forgetting the receipt."),
    ("Write two bullet points summarizing this note: Dev ordered plates. Mira ordered cups. Both arrive Monday.", "Both arrive Monday."),
])
def test_local_language(request_text, expected):
    assert expected in local_answer(request_text)


@pytest.mark.parametrize("query", ["Undo my edits in Windows", "Who comes first in the race?",
                                    "Rewrite this on my screen", "Sort these files and save them"])
def test_no_unrequested_actions(query):
    assert local_answer(query) is None


@pytest.mark.parametrize("query,expected", [
    ("Compare linen and cotton in three bullet points.", 3),
    ("Suggest three indoor games.", 3), ("Give me five alternatives to fast", 5),
    ("List six ideas for a gift", 6),
])
def test_lists(query, expected):
    _, fields, schema = answer_format(query)
    assert schema["required"] == fields and len(fields) == expected
    assert format_reply({f: f for f in fields}, fields).count("- ") == expected
    with pytest.raises(ValueError):
        format_reply(dict.fromkeys(fields, "duplicate"), fields)


def test_source_and_solution():
    fields = answer_format("Write a JavaScript example. Code only.")[1]
    assert format_reply({"code": "```js\nconst a = 2;\n```"}, fields) == "const a = 2;"
    fields = answer_format("Tell me a riddle with the solution.")[1]
    assert format_reply({"riddle": "Q", "answer": "A"}, fields) == "Q\nA"


@pytest.mark.parametrize("query,phrase", [
    ("Tell me about passkeys", "public key"), ("Does basil need cold storage?", "chilling"),
    ("Why do ice cubes float?", "denser"),
    ("How does elevation affect temperature?", "pressure"), ("Explain induction hobs", "magnetic"),
])
def test_only_relevant_note(query, phrase):
    assert phrase in guidance(query)
    assert phrase not in guidance("Tell me about pandas.")


def test_decision_stays_tool_free(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    model = AsyncMock(return_value=SimpleNamespace(text=json.dumps({"reply": "Consider travel costs."})))
    monkeypatch.setattr("brain.zeno_brain.reasoning_available", lambda _: True)
    monkeypatch.setattr("brain.zeno_brain.call_gemini_with_fallback", model)
    brain = ZenoBrain()
    response = asyncio.run(brain.think("Help me decide whether to take a taxi or walk."))
    assert not response.actions and response.message == "Consider travel costs."
    assert "conditional recommendation" in model.await_args.kwargs["generation_config"]["system_instruction"]
    model.assert_awaited_once()


@pytest.mark.parametrize("words,hour,minute", [
    ("Set an alarm for seven tomorrow morning", 7, 0),
    ("Wake me up at 8:35 PM tomorrow", 20, 35),
    ("Set an alarm for tomorrow at 12 AM", 0, 0),
    ("Set alarm tomorrow afternoon at three", 15, 0),
    ("Set an alarm at 21:25 tomorrow", 21, 25),
])
def test_clock(words, hour, minute):
    now = datetime(2026, 12, 31, 15).timestamp()
    due, label = parse(words, now)
    assert datetime.fromtimestamp(due) == datetime(2027, 1, 1, hour, minute)
    assert label == "Alarm"


@pytest.mark.parametrize("query", [
    "Set an alarm for 8", "Set an alarm for 26:30", "Set alarm for 8 PM tomorrow morning",
    "Wake me at 12:60 am", "Set alarm for 9 AM and delete a file",
])
def test_alarm_rejects_ambiguous_requests(query):
    with pytest.raises(ValueError):
        parse(query, datetime(2026, 9, 15, 14).timestamp())


def test_alarm_delivery(monkeypatch, tmp_path):
    store = EventStore(tmp_path / "events.db")
    service = AwarenessService(store, [])
    now = datetime(2026, 1, 3, 23, 50).timestamp()
    monkeypatch.setattr("awareness.service.time.time", lambda: now)
    monkeypatch.setattr(config, "QUIET_HOURS", "")
    service.last_spoken = -10000
    assert "07:00" in service.handle_command("Set an alarm for seven tomorrow morning")
    source = WorkAndSystem(store, [])
    assert not source.collect_reminders()
    now = datetime(2026, 1, 4, 7, 0).timestamp()
    for event in source.collect_reminders():
        store.add(event)
    assert not source.collect_reminders()
    assert "Alarm" in service.next_announcement(desktop=True)
    assert not store.get("reminders", [])


@pytest.mark.parametrize("query,expected", [
    ("Write a one-sentence apology for arriving late. Text only.", "I'm sorry for arriving late."),
    ("Summarize this note in two bullet points: Arun ordered chairs. Noor reserved the hall. Both are due by noon.",
     "- Arun ordered chairs.\n- Noor reserved the hall. Both are due by noon."),
    ("What's a polite way to decline an invitation without giving a reason?",
     "Thank you for inviting me. I’m sorry I can’t make it, and I hope you have a lovely time."),
])
def test_writing_constraints_without_a_provider(query, expected, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    model = AsyncMock(side_effect=AssertionError("Unexpected provider"))
    monkeypatch.setattr("brain.zeno_brain.call_gemini_with_fallback", model)
    response = asyncio.run(ZenoBrain().think(query))
    assert response.message == expected and not response.actions
    model.assert_not_awaited()


def test_short_drafts_and_plural_bullets(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    brain = ZenoBrain()
    brain.awareness = AwarenessService(EventStore(tmp_path/"events.db"), [])
    result = asyncio.run(brain.think("Write a reminder to a teammate to submit slides by noon."))
    assert "submit slides by noon" in result.message and not result.actions
    assert not brain.awareness.store.get("reminders")
    assert "decline a weekend shift" in local_answer("Give me a polite refusal for a weekend shift without excuses.")
    assert len(answer_format("Compare walking and cycling in two bullets.")[1]) == 2
    assert len(answer_format("Suggest three low-cost ways to organize a desk.")[1]) == 3
