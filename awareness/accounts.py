"""Explicit account connection with optional Gmail compose access. OAuth tokens use Windows user encryption."""
import json
import os
from pathlib import Path
import sys

from config import config

GMAIL_SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
CALENDAR_SCOPES = ['https://www.googleapis.com/auth/calendar.events.readonly']
GMAIL_COMPOSE_SCOPE = 'https://www.googleapis.com/auth/gmail.compose'
OUTLOOK_SCOPES = ['Mail.ReadBasic']


def token_path(provider):
    return config.DATA_DIR / 'accounts' / (provider + '.token')


def save_token(provider, value):
    path = token_path(provider)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value.encode('utf-8')
    if sys.platform == 'win32':
        import win32crypt
        data = win32crypt.CryptProtectData(data, 'ZENO account', None, None, None, 0)
    temp = path.with_suffix('.tmp')
    temp.write_bytes(data)
    if sys.platform != 'win32':
        os.chmod(temp, 0o600)
    temp.replace(path)


def load_token(provider):
    data = token_path(provider).read_bytes()
    if sys.platform == 'win32':
        import win32crypt
        data = win32crypt.CryptUnprotectData(data, None, None, None, 0)[1]
    return data.decode('utf-8')


def gmail_credentials():
    return google_credentials('gmail')


def google_credentials(provider):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    saved = json.loads(load_token(provider))
    scopes = CALENDAR_SCOPES if provider == 'calendar' else saved.get('scopes') or GMAIL_SCOPES
    credentials = Credentials.from_authorized_user_info(saved, scopes)
    if not credentials.valid:
        transport = Request()
        def bounded_request(*args, **kwargs):
            kwargs['timeout'] = 15
            return transport(*args, **kwargs)
        credentials.refresh(bounded_request)
        save_token(provider, credentials.to_json())
    return credentials


def outlook_app():
    import msal
    if not config.OUTLOOK_CLIENT_ID:
        raise RuntimeError('Set OUTLOOK_CLIENT_ID before connecting Outlook.')
    cache = msal.SerializableTokenCache()
    if token_path('outlook').exists():
        cache.deserialize(load_token('outlook'))
    return msal.PublicClientApplication(config.OUTLOOK_CLIENT_ID,
        authority='https://login.microsoftonline.com/common', token_cache=cache), cache


def connect_account(provider, credentials_path=None, *, compose=False):
    if provider in {'gmail', 'calendar'}:
        from google_auth_oauthlib.flow import InstalledAppFlow
        credentials_path = credentials_path or config.DATA_DIR / 'accounts' / 'google-client.json'
        if not credentials_path or not Path(credentials_path).is_file():
            raise ValueError('Provide your Google Desktop OAuth client JSON with --credentials. See docs/awareness.md.')
        scopes = CALENDAR_SCOPES if provider == 'calendar' else GMAIL_SCOPES + ([GMAIL_COMPOSE_SCOPE] if compose else [])
        flow = InstalledAppFlow.from_client_secrets_file(credentials_path, scopes)
        print('Complete Google sign-in in your browser within 10 minutes. Keep ZENO running until it confirms connection.', flush=True)
        try:
            credentials = flow.run_local_server(host='127.0.0.1', port=0,
                timeout_seconds=600, access_type='offline', prompt='consent')
        except TimeoutError as exc:
            raise RuntimeError(f'Google sign-in timed out. Run python main.py --connect {provider} again and use the new browser tab.') from exc
        if compose or provider == 'calendar':
            granted = getattr(credentials, "granted_scopes", None) or credentials.scopes or []
            if isinstance(granted, str):
                granted = granted.split()
            if not set(scopes).issubset(granted):
                raise RuntimeError('Google did not grant the requested permissions. The previous connection was kept.')
        save_token(provider, credentials.to_json())
    else:
        app, cache = outlook_app()
        flow = app.initiate_device_flow(scopes=OUTLOOK_SCOPES)
        if 'user_code' not in flow:
            raise RuntimeError('Microsoft could not start sign-in. Check the app registration.')
        print(flow['message'], flush=True)
        result = app.acquire_token_by_device_flow(flow)
        if 'access_token' not in result:
            raise RuntimeError('Microsoft sign-in was not completed.')
        save_token('outlook', cache.serialize())
    print('Gmail connected for reading, drafting and sending.' if compose else provider.title() + ' connected with read-only access.')
