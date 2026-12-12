from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

import app_access
from awareness import research
from awareness.service import AwarenessService
from awareness.sources import event
from awareness.store import EventStore
from config import config
from desktop.app import DesktopApplication


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'QUIET_HOURS', '')
    return AwarenessService(EventStore(tmp_path / 'events.db'), [])


def test_session_restart_dedup_and_delivery(service, monkeypatch):
    lookup = Mock(return_value={'10.1234/example': 'Reusing batteries'})
    monkeypatch.setattr(research, 'publications', lookup)
    service.handle_command('Research batteries every 2 hours')
    service = AwarenessService(EventStore(service.store.path), [])
    service.poll()
    service.poll()
    lookup.assert_called_once_with('batteries')
    assert 'every 2h' in service.handle_command('list research watches')
    assert 'https://doi.org/10.1234/example' in service.handle_command('show research results')
    service.handle_command('focus mode')
    service.last_spoken = -1000000
    assert service.next_announcement(desktop=True) is None
    service.handle_command('resume updates')
    assert 'Reusing batteries' in service.next_announcement(desktop=True)
    service.handle_command('research batteries every 6 hours')
    service.poll()
    assert lookup.call_count == 2 and not service.store.events(pending=True)


def test_revocation_removal_and_failed_retry(service, monkeypatch):
    lookup = Mock(side_effect=httpx.ConnectError('offline'))
    monkeypatch.setattr(research, 'publications', lookup)
    service.handle_command('research heat pumps every 4 hours')
    app_access.set_choice('research', False)
    service.poll()
    lookup.assert_not_called()
    app_access.set_choice('research', True)
    service.poll()
    assert 'retry in 15 minutes' in service.handle_command('list research watches')
    service.poll()
    lookup.assert_called_once()
    def stop_during_lookup(topic):
        service.handle_command('stop researching heat pumps')
        return {'10.1234/late': 'Late result'}
    monkeypatch.setattr(research, 'publications', stop_during_lookup)
    service.handle_command('research heat pumps every 4 hours')
    service.poll()
    assert service.handle_command('list research watches') == 'No research watches.'
    assert not service.store.events()


def test_desktop_alert_waits_until_idle_and_leaves_inbox_alone(service):
    service.store.add(event('Gmail', '1', 'Personal message'), feature='gmail_read')
    service.store.add(event('Projects', '2', 'Notes: 2 changed files.'), feature='monitor')
    service.last_spoken = -1000000
    desktop = SimpleNamespace(proactive=service, controller=SimpleNamespace(busy=True),
                              closing=False, capturing_shortcut=False, tray=Mock(), on_event=Mock())
    DesktopApplication.show_proactive_update(desktop)
    desktop.on_event.assert_not_called()
    desktop.controller.busy = False
    DesktopApplication.show_proactive_update(desktop)
    assert 'Review the changes' in desktop.on_event.call_args.args[1]
    desktop.tray.showMessage.assert_called_once()
    assert [e['source'] for e in service.store.events(pending=True)] == ['Gmail']
