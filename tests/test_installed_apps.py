"""Native app lookup with synthetic registrations. No installed inventory or launches."""
import asyncio
from contextlib import nullcontext
import ctypes
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

import app_access
from brain.zeno_brain import ZenoBrain
from config import config
from desktop import installed_apps as apps
from desktop.control import RunControl
from desktop.engine import DesktopEngine
from desktop.requests import Dialogue, Request


@pytest.fixture
def catalog(monkeypatch):
    monkeypatch.setattr("server.remote_access.desktop_unlocked", lambda: True)
    entries = [
        apps.RegisteredApp(Path("tools/audio.exe"), "Studio Editor"),
        apps.RegisteredApp(Path("private/fx.exe"), "Studio", "Sound Suite", "2.0"),
        apps.RegisteredApp(Path("second/fx.exe"), "Studio", "Sound Suite", "2.0"),
        apps.RegisteredApp(Path("third/fx.exe"), "Studio", "Sound Suite", "1.0"),
        apps.RegisteredApp(Path("fallback/sketch.exe")),
    ]
    paths = {entry.path: entry for entry in entries}
    monkeypatch.setattr(apps, "registrations", Mock(side_effect=lambda: iter([*paths, entries[1].path])))
    monkeypatch.setattr(apps, "local_executable", lambda value: value)
    monkeypatch.setattr(apps, "describe", Mock(side_effect=paths.__getitem__))


@pytest.fixture
def command(tmp_path, monkeypatch, catalog):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    engine = DesktopEngine.__new__(DesktopEngine)
    engine.brain = ZenoBrain(executor=Mock())
    engine.brain.think = AsyncMock(side_effect=AssertionError("Unexpected general dispatch"))
    engine.brain.planner.execute_action = Mock(side_effect=AssertionError("Unexpected launch"))
    engine.awareness = None
    engine.permissions = Mock()

    async def say(text, control=None):
        return await engine.command(text, control or RunControl(), AsyncMock(), Mock())

    return say


@pytest.mark.asyncio
@pytest.mark.parametrize("voice", [False, True])
async def test_rank_display_names_and_collapse_duplicate_paths(command, voice):
    control = RunControl()
    control.from_microphone = voice
    reply = await command("Can you find installed apps named Studio?", control)
    assert "found: 4" in reply
    assert reply.index("version 1.0") < reply.index("Studio Editor")
    assert "version 2.0) in 2 locations" in reply and "private" not in reply
    assert apps.describe.call_count == 5
    assert "fx.exe" in await command("Is Sound Suite installed on my PC?")
    assert "sketch.exe" in await command("Search installed apps for sketch")
    assert "No matching Windows registration" in await command("Is Moon Studio installed?")


@pytest.mark.asyncio
@pytest.mark.parametrize("query", ["Find installed apps", "Search installed apps for", "Find installed app named",
                                    r"Find installed apps named C:\Tools\App.exe", "Find installed apps " + "x" * 1000])
async def test_invalid_query_stays_local(command, query):
    assert "short app name" in await command(query)
    apps.registrations.assert_not_called()


@pytest.mark.asyncio
async def test_denial_and_locked_desktop_prevent_reads(command, monkeypatch):
    control = RunControl()
    control.request_access = AsyncMock(return_value="always")
    app_access.set_choice(apps.FEATURE, False)
    assert "is off" in await command("Is Studio installed?", control)
    control.request_access.assert_not_called()
    app_access.set_choice(apps.FEATURE, True)
    monkeypatch.setattr("server.remote_access.desktop_unlocked", lambda: False)
    assert "stopped" in await command("Is Studio installed?", control)
    apps.registrations.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("choice", ["cancel", "once", "always"])
async def test_fresh_profile_lookup_never_grants_launch_access(command, tmp_path, monkeypatch, choice):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "fresh")
    control = RunControl()
    control.request_access = AsyncMock(return_value=choice)
    reply = await command("Is Studio installed?", control)
    assert control.request_access.await_args.args[1] == (apps.FEATURE,)
    assert ("Studio Editor" in reply) == (choice != "cancel")
    assert apps.registrations.call_count == int(choice != "cancel")
    assert app_access.choices() == ({apps.FEATURE: True} if choice == "always" else {})
    assert not app_access.allowed("other_apps")
    if choice == "once":
        assert "is off" in await command("Is Studio installed?")


@pytest.mark.asyncio
async def test_lock_during_prompt_prevents_persistent_grant(command, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "fresh")
    monkeypatch.setattr("server.remote_access.desktop_unlocked", Mock(side_effect=[True, False]))
    control = RunControl()
    control.request_access = AsyncMock(return_value="always")
    assert "stopped" in await command("Is Studio installed?", control)
    assert app_access.choices() == {}
    apps.registrations.assert_not_called()


@pytest.mark.asyncio
async def test_revocation_drops_results_and_stop_interrupts_scan(command, monkeypatch):
    def revoke():
        yield Path("tools/audio.exe")
        app_access.set_choice(apps.FEATURE, False)

    monkeypatch.setattr(apps, "registrations", revoke)
    reply = await command("Is Studio installed?")
    assert "stopped" in reply and "Studio Editor" not in reply
    app_access.set_choice(apps.FEATURE, True)
    control = RunControl()

    def stop():
        yield Path("tools/audio.exe")
        control.cancel()
        yield Path("private/fx.exe")

    monkeypatch.setattr(apps, "registrations", stop)
    with pytest.raises(asyncio.CancelledError):
        await command("Is Studio installed?", control)


@pytest.mark.asyncio
async def test_partial_and_display_limits(command, monkeypatch):
    monkeypatch.setattr(apps, "MAX_RESULTS", 1)
    monkeypatch.setattr(apps, "MAX_ENTRIES", 2)
    reply = await command("Is Studio installed?")
    assert "Partial search" in reply and "specific name" in reply
    assert "fx.exe" in reply and "audio.exe" not in reply
    monkeypatch.setattr(apps, "registrations", lambda: iter([None]))
    assert "Partial search" in await command("Is Studio installed?")


@pytest.mark.asyncio
async def test_only_final_desktop_commands_can_request_lookup():
    text = "Find installed apps named Studio"
    for request in (Request(text, mode="chat"), Request(text, mode="coding"), Request(text, speech="uncertain")):
        assert await Dialogue().resolve(request, text) is None
    denied = "Don't find installed apps named Studio"
    plan = await Dialogue().resolve(Request(denied), denied)
    assert plan and not plan.installed_query


@pytest.mark.parametrize("value", [r"\\server\share\tool.exe", r"\\?\C:\app.exe", "tool.exe", r"C:\app.cmd",
                                   r"C:\app.exe /run", r'"C:\app.exe" --silent', r"C:\..\app.exe", r"C:\a:tool.exe"])
def test_unsafe_registration_rejected_before_touching_path(value, monkeypatch):
    monkeypatch.setattr(Path, "lstat", Mock(side_effect=AssertionError("Unexpected path access")))
    assert apps.local_executable(value) is None


@pytest.mark.skipif(os.name != "nt", reason="Windows drive and reparse checks")
def test_local_executable_checks_drive_and_all_parents(monkeypatch):
    path = Path(r"C:\Mock Tools\studio.exe")
    drive = Mock(return_value=4)
    monkeypatch.setattr(ctypes.windll.kernel32, "GetDriveTypeW", drive)
    flags = {}
    reads = []

    def inspect(node):
        reads.append(node)
        return SimpleNamespace(st_file_attributes=flags.get(node, 0))

    monkeypatch.setattr(Path, "lstat", inspect)
    monkeypatch.setattr(Path, "is_file", lambda node: node == path)
    assert apps.local_executable(str(path)) is None
    assert not reads
    drive.return_value = 3
    flags[path.parent] = 1024
    assert apps.local_executable(str(path)) is None
    assert path not in reads
    flags.clear()
    assert apps.local_executable(f'"{path}"') == path


def test_windows_registration_views_and_expandable_values(monkeypatch):
    winreg = pytest.importorskip("winreg")
    calls = []

    def key(parent, name, reserved, access):
        if name == apps.APP_PATHS:
            calls.append((parent, access))
            if len(calls) == 1:
                raise FileNotFoundError
            if len(calls) == 2:
                raise PermissionError
        return nullcontext(name)

    monkeypatch.setenv("ZENO_FAKE_ROOT", r"C:\Mock Tools")
    monkeypatch.setattr(winreg, "OpenKey", key)
    monkeypatch.setattr(winreg, "QueryInfoKey", lambda root: (1, 0, 0))
    monkeypatch.setattr(winreg, "EnumKey", lambda root, index: "test.exe")
    monkeypatch.setattr(winreg, "QueryValueEx", lambda *_: (r"%ZENO_FAKE_ROOT%\test.exe", winreg.REG_EXPAND_SZ))
    assert list(apps.registrations()) == [None, r"C:\Mock Tools\test.exe", r"C:\Mock Tools\test.exe"]
    assert len(set(calls)) == 4


def test_resource_display_name_and_fallback(monkeypatch):
    api = pytest.importorskip("win32api")
    path = Path("studio.exe")
    monkeypatch.setattr(api, "GetFileVersionInfo", lambda *_: None)
    assert apps.describe(path).rank("studio") == 0
    fields = {"Translation": ((0, 1200),), "FileDescription": "Audio Studio", "ProductVersion": "bad\nname"}
    monkeypatch.setattr(api, "GetFileVersionInfo", lambda _, key: fields.get(key.split("\\")[-1]))
    assert apps.describe(path).display() == "Audio Studio (studio.exe)"
