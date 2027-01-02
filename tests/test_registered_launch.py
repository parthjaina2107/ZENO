from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

import app_access
from brain.zeno_brain import ZenoBrain
from config import config
from desktop import app_launch as launch
from desktop.control import RunControl
from desktop.engine import DesktopEngine
from desktop.installed_apps import RegisteredApp
from desktop.requests import Dialogue, Request


@pytest.fixture
def rig(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    monkeypatch.setattr("server.remote_access.desktop_unlocked", lambda: True)
    monkeypatch.setattr(launch, "desktop_unlocked", lambda: True)
    root = tmp_path / "Program Files"
    root.mkdir()
    menu = tmp_path / "Programs"
    menu.mkdir()
    path = root / "mix.exe"
    path.write_bytes(b"fixture")
    records = [path]
    monkeypatch.setattr(launch, "folders", lambda: (menu, (root,)))
    monkeypatch.setattr(launch, "registrations", lambda: iter(records))
    monkeypatch.setattr(launch, "local_executable", Path)
    monkeypatch.setattr(launch, "describe", lambda path: RegisteredApp(path, "Studio"))
    process = Mock()
    monkeypatch.setattr(launch, "subprocess", SimpleNamespace(Popen=process))
    monkeypatch.setattr(launch, "focused", Mock(return_value=True))
    engine = DesktopEngine.__new__(DesktopEngine)
    engine.brain = ZenoBrain(executor=Mock())
    engine.brain.think = AsyncMock(side_effect=AssertionError("unexpected fallback"))
    engine.permissions = Mock()
    engine.awareness = None
    approve = AsyncMock(return_value=True)
    control = RunControl()

    async def say(text="Open installed app Studio"):
        return await engine.command(text, control, approve, Mock())

    return SimpleNamespace(say=say, approve=approve, process=process, control=control,
                           records=records, path=path, menu=menu, engine=engine)


@pytest.mark.asyncio
async def test_ambiguous_choice_and_delayed_focus(rig):
    alternative = rig.path.with_name("other.exe")
    alternative.write_bytes(b"other")
    rig.records.append(alternative)
    assert "Which app" in await rig.say()
    rig.approve.assert_not_awaited()
    launch.focused.side_effect = [False, True]
    assert "Confirmed" in await rig.say("Choose two")
    assert rig.approve.await_args.args[0].parameters == {"app_name": str(alternative)}
    rig.process.assert_called_once_with([str(alternative)], executable=str(alternative),
                                        cwd=str(alternative.parent), shell=False)
    assert not rig.engine.dialogue.app_choices


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["cancel", "replace", "revoke", "lock", "missing", "changed", "redirect", "expiry"])
async def test_no_dispatch_if_approval_or_target_invalid(rig, case, monkeypatch):
    async def approve(action):
        if case == "replace":
            rig.path.write_bytes(b"replacement")
        elif case == "revoke":
            app_access.set_choice("other_apps", False)
        elif case == "lock":
            monkeypatch.setattr(launch, "desktop_unlocked", lambda: False)
        elif case == "missing":
            rig.path.unlink()
        elif case == "changed":
            action.parameters["app_name"] = "other.exe"
        elif case == "redirect":
            rig.records.clear()
        elif case == "expiry":
            import time
            monkeypatch.setattr(launch, "time", SimpleNamespace(monotonic=lambda: time.monotonic() + 100))
        return case != "cancel"
    rig.approve.side_effect = approve
    assert "Nothing opened" in await rig.say()
    rig.process.assert_not_called()


@pytest.mark.asyncio
async def test_app_specific_denial_and_per_request_access(rig):
    chrome = rig.path.with_name("chrome.exe")
    chrome.write_bytes(b"fixture")
    rig.records[:] = [chrome]
    app_access.set_choice("chrome", False)
    assert "Chrome is off" in await rig.say()
    rig.approve.assert_not_awaited()
    rig.process.assert_not_called()
    config.DATA_DIR.joinpath("app-access.json").write_text("{}")
    rig.control.request_access = AsyncMock(return_value="once")
    assert "Confirmed" in await rig.say()
    assert [call.args[1] for call in rig.control.request_access.await_args_list] == [("installed_apps",), ("chrome",)]
    assert not app_access.choices()


@pytest.mark.asyncio
async def test_shortcut_must_still_point_to_reviewed_executable(rig, monkeypatch):
    rig.records.clear()
    (rig.menu / "Studio.lnk").write_bytes(b"fixture")
    monkeypatch.setattr(launch, "shortcut_target", Mock(side_effect=[rig.path, None]))
    assert "changed" in await rig.say()
    rig.process.assert_not_called()


@pytest.mark.asyncio
async def test_unverified_launch_is_not_replayed(rig, monkeypatch):
    clock = [0]
    monkeypatch.setattr(launch, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda _: clock.append(1)))
    def wrong_window(path):
        clock[0] += 4
        return False
    monkeypatch.setattr(launch, "focused", wrong_window)
    assert "couldn't verify" in await rig.say()
    assert "No pending" in await rig.say("Resume launches")
    rig.process.assert_called_once()


@pytest.mark.asyncio
async def test_missing_outside_root_and_bad_input(rig):
    rig.records[:] = [rig.menu / "outside.exe"]
    rig.records[0].write_bytes(b"fixture")
    assert "No eligible" in await rig.say()
    for name in (r"C:\tools\app.exe", "Studio and Paint", "Studio --run", "Studio if ready"):
        assert "Nothing opened" in await rig.say("Launch installed app " + name)
    rig.process.assert_not_called()
    rig.approve.assert_not_awaited()


@pytest.mark.asyncio
async def test_existing_alias_and_expired_choice():
    dialogue = Dialogue()
    query = "Open installed app Calculator"
    plan = await dialogue.resolve(Request(query), query)
    assert plan.apps == ("calculator",) and not plan.launch_query
    dialogue.remember(app_choices=("studio", (object(),)))
    dialogue.expires = 0
    plan = await dialogue.resolve(Request("Choose 1"), "Choose 1")
    assert not plan or not plan.launch_query


def test_window_verification_requires_exact_executable_and_stable_focus(monkeypatch):
    gui = pytest.importorskip("win32gui")
    monkeypatch.setattr(gui, "IsWindowVisible", lambda _: True)
    monkeypatch.setattr(gui, "IsIconic", lambda _: False)
    monkeypatch.setattr(launch.psutil, "Process", lambda _: SimpleNamespace(exe=lambda: "tools/mix.exe"))
    monkeypatch.setattr(launch, "foreground_target", lambda: (1, 2))
    assert launch.focused(Path("tools/mix.exe"))
    assert not launch.focused(Path("other/mix.exe"))
    monkeypatch.setattr(launch, "foreground_target", Mock(side_effect=[(1, 2), (2, 3)]))
    assert not launch.focused(Path("tools/mix.exe"))


@pytest.mark.parametrize("args", ["", "--run"])
def test_real_shortcut_format_in_temporary_folder(tmp_path, args, request):
    pythoncom = pytest.importorskip("pythoncom")
    shell = pytest.importorskip("win32com.shell.shell")
    pythoncom.CoInitializeEx(pythoncom.COINIT_APARTMENTTHREADED)
    request.addfinalizer(pythoncom.CoUninitialize)
    path = tmp_path / "Studio.lnk"
    target = tmp_path / "example.exe"
    target.write_bytes(b"fixture")
    link = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER,
                                      shell.IID_IShellLink)
    link.SetPath(str(target))
    link.SetArguments(args)
    link.QueryInterface(pythoncom.IID_IPersistFile).Save(str(path), 1)
    assert launch.shortcut_target(path) == (None if args else str(target))
