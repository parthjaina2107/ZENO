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
