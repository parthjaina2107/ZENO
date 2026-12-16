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
