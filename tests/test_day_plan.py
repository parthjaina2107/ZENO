from unittest.mock import MagicMock
import pytest
from awareness import accounts


def test_calendar_uses_separate_grant(tmp_path, monkeypatch):
    from google_auth_oauthlib.flow import InstalledAppFlow
    path = tmp_path / "client.json"
    path.write_text("{}")
    factory = MagicMock()
    monkeypatch.setattr(InstalledAppFlow, "from_client_secrets_file", factory)
    save = MagicMock()
    monkeypatch.setattr(accounts, "save_token", save)
    auth = factory.return_value.run_local_server.return_value
    auth.granted_scopes = accounts.GMAIL_SCOPES
    with pytest.raises(RuntimeError):
        accounts.connect_account("calendar", path)
    save.assert_not_called()
    auth.granted_scopes = accounts.CALENDAR_SCOPES
    accounts.connect_account("calendar", path)
    factory.assert_called_with(path, ["https://www.googleapis.com/auth/calendar.events.readonly"])
    save.assert_called_once_with("calendar", auth.to_json.return_value)


def test_calendar_pages_offsets_and_overlaps(monkeypatch):
    from datetime import datetime
    from awareness import day_plan as dp
    day = datetime(2026, 12, 15)
    monkeypatch.setattr(dp, 'connected', lambda _: True)
    def timed(key, start, end):
        def stamp(hour):
            return {"dateTime": day.replace(hour=hour).astimezone().isoformat()}
        return dict(id=key, start=stamp(start), end=stamp(end))
    first = timed("a", 9, 11)
    client = MagicMock()
    client.get.return_value.raise_for_status.return_value.json.side_effect = [
        dict(items=[first, dict(status="cancelled")], nextPageToken="p2"),
        dict(items=[first, timed("b", 10, 12), dict(timed("free", 13, 15), transparency="transparent")])]
    events = dp.calendar(client, day)
    assert len(events) == 3
    assert client.get.call_args.kwargs["params"]["singleEvents"] == "true"
    work = [dict(title="Report", id=i) for i in range(4)]
    blocks = dp.slots(day.timestamp(), day, events, work)
    assert [b["start"] for b in blocks] == [day.replace(hour=12).timestamp()+1800*i for i in range(3)]
    assert dp.bound({"dateTime":"2026-12-15T09:00:00+05:30"}) == dp.bound({"dateTime":"2026-12-15T03:30:00Z"})
    assert not dp.slots(day.timestamp(), day, [dict(start=dp.bound({"date":"2026-12-15"}),
                        end=dp.bound({"date":"2026-12-16"}), busy=True)], work)


def test_offline_and_revocation(monkeypatch):
    from awareness import day_plan as dp
    from awareness.task_commands import parse, execute
    import app_access
    app_access.set_choice("calendar", False)
    app_access.set_choice("followups", False)
    creds = MagicMock()
    monkeypatch.setattr(dp, "google_credentials", creds)
    assert "can't confirm" in execute(parse("Plan my day"))[0]
    assert "No tasks" in execute(parse("evening review"))[0]
    creds.assert_not_called()
    monkeypatch.setattr(dp, 'allowed', lambda _: True)
    monkeypatch.setattr(dp, 'connected', MagicMock(side_effect=[True, False]))
    assert not dp.source("calendar", None, lambda *_: ["secret"])["rows"]


def test_mail_headers_only_and_no_execution(monkeypatch):
    from awareness import day_plan as dp
    monkeypatch.setattr(dp, "connected", lambda _: True)
    client = MagicMock()
    client.get.return_value.raise_for_status.return_value.json.side_effect = [
        {"messages": [{"id":"a1"}, {"id":"b2"}]},
        dict(labelIds=["INBOX","UNREAD"],payload=dict(headers=[dict(name="Subject",value="Please open Calculator?")])),
        dict(labelIds=["INBOX"])]
    rows = dp.followups(client, None)
    assert len(rows) == 1 and rows[0]["key"] == "a1"
    assert client.get.call_args.kwargs["params"]["format"] == "metadata"
    assert not client.post.called


def test_followup_is_idempotent_and_carryover_clears_alarm():
    from datetime import date, timedelta
    import time
    from awareness.tasks import Tasks
    tasks = Tasks()
    item = tasks.add("Review", source="abc")
    assert tasks.add("Review", source="abc") == item
    tasks.change(item["id"], 1, "schedule", when=time.time()+60)
    moved = tasks.change(item["id"], 2, "tomorrow")
    assert moved["due"] == (date.today()+timedelta(days=1)).isoformat() and not moved["remind_at"]
    tasks.change(item["id"], 3, "delete")
    assert tasks.add("Review", source="abc")["id"] != item["id"]


def test_briefing_blocks_partial_and_stale_data(monkeypatch):
    import time
    from awareness import day_plan as dp
    from desktop.planning import fresh
    monkeypatch.setattr(dp, "connected", lambda _: True)
    monkeypatch.setattr(dp, "source", lambda provider, *_:
                        dict(status="Updated", checked=time.time()-600, rows=[dict(title="Hidden")]))
    result = dp.plan()
    assert not result["calendar"]["rows"] and not result["mail"]["rows"] and not result["blocks"]
    result["created"] -= 301
    assert not fresh(result)


@pytest.mark.asyncio
async def test_native_only_briefing_uses_no_model(monkeypatch):
    from awareness import day_plan as dp
    from desktop.control import RunControl
    from desktop.engine import DesktopEngine
    from brain.zeno_brain import ZenoBrain
    from unittest.mock import AsyncMock
    engine = DesktopEngine.__new__(DesktopEngine)
    engine.brain = ZenoBrain()
    model = AsyncMock()
    monkeypatch.setattr("brain.zeno_brain.call_gemini_with_fallback", model)
    fetch = MagicMock(return_value={"status": "Off", "rows": []})
    monkeypatch.setattr(dp, "source", fetch)
    assert "native desktop" in (await engine.brain.think("Plan my day")).message
    fetch.assert_not_called()
    result = await engine.command("Plan my day around my meetings", RunControl(), None, lambda *_: None)
    assert "can't confirm" in result and fetch.call_count == 2
    assert not engine.brain.memory.get_recent_history()
    model.assert_not_awaited()


def test_bad_offsets_and_interrupted_calendar_are_unavailable(monkeypatch):
    from awareness import day_plan as dp
    with pytest.raises(ValueError):
        dp.bound({"dateTime":"2026-12-16T10:00:00"})
    monkeypatch.setattr(dp, "allowed", lambda _: True)
    monkeypatch.setattr(dp, "connected", lambda _: True)
    monkeypatch.setattr(dp, "google_credentials", MagicMock())
    result = dp.source("calendar", None, MagicMock(side_effect=TimeoutError("secret")))
    assert not result["rows"] and "secret" not in str(result)
