"""Real native command routing in an isolated, disposable hosted Windows profile."""
import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory

if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted" or os.environ.get("GITHUB_ACTIONS") != "true":
    raise SystemExit("Hosted Windows trial only.")


async def run():
    import app_access
    import psutil
    import win32con
    import win32gui
    from brain.zeno_brain import ZenoBrain
    from desktop.control import RunControl
    from desktop.engine import DesktopEngine
    from executor.permissions import PermissionManager
    from executor.task_executor import TaskExecutor
    from executor.system_ops import foreground_target, wait_for_opened_window
    from executor.desktop_data import setting
    from uuid import uuid4

    engine = DesktopEngine.__new__(DesktopEngine)
    executor = TaskExecutor()
    engine.brain = ZenoBrain(executor=executor)
    engine.permissions = PermissionManager()
    engine.awareness = None
    missing = "ZenoMissing" + uuid4().hex
    absent = executor.system.open_app(missing)
    assert not absent.success and absent.error == "APP_NOT_FOUND"
    assert wait_for_opened_window(missing) is None
    print("Verified missing executable result and foreground lookup timeout.")
    launches, requests, windows = [], [], []
    revoke = False

    def dispatch(action):
        if action.action_type == "type_text":
            assert action.input_app == "notepad" and action.parameters == {"text": "135"}
            assert windows and action.launch["window"] == windows[-1] == foreground_target()
            result = executor.execute(action)
            assert result.success and result.output and result.output["verified"], result.message
            launches.append("type:135")
            return result
        assert action.action_type == "open_app"
        name = action.parameters["app_name"]
        assert name in {"notepad", "calculator"}
        result = executor.execute(action)
        if result.success:
            assert result.output and result.output["verified"], result.message
            window = result.output["window"]
            assert foreground_target() == window
            launches.append(name)
            windows.append(window)
            if revoke and name == "notepad":
                app_access.set_choice("utilities", False)
        else:
            assert revoke and name == "calculator" and result.error == "ACCESS_DISABLED", result.message
        return result

    engine.brain.planner.execute_action = dispatch

    async def approve(action):
        assert action.action_type == "type_text" and action.parameters == {"text": "135"}
        return True

    async def once(prompt, groups):
        requests.append(groups)
        return "once"

    async def say(text, expected=(), today=False):
        control = RunControl()
        control.request_access = once
        launches.clear()
        events = []
        reply = await engine.command(text, control, approve, lambda kind, _: events.append(kind))
        assert tuple(launches) == expected, (text, launches, reply)
        assert events.count("show_today") == int(today)
        return reply

    def close_windows():
        for hwnd, _ in windows:
            if win32gui.IsWindow(hwnd):
                win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
        windows.clear()

    assert not app_access.choices()
    await say("Can you pull up Note Pad and the calculator for me?", ("notepad", "calculator"))
    assert requests == [("notepad", "utilities")] and not app_access.choices()
    assert await say("What's 18% of 750?") == "135."
    assert "3.106" in await say("Convert five kilometres to miles")
    assert len(windows) == 2 and all(win32gui.IsWindowVisible(hwnd) for hwnd, _ in windows)
    close_windows()
    await say("Open Notepad", ("notepad",))
    await say("And Calculator too", ("calculator",))
    assert requests[1:] == [("notepad",), ("utilities",)]
    assert "Windows key" in await say("How do I open Calculator?")
    assert "No actions" in await say("Don't open it")
    assert "Which file" in await say("Open Notepad only if my report exists")
    correction = await say("Actually use Downloads")
    assert "Which file in Downloads" in correction and "notepad" in correction.lower()
    engine.dialogue.clear()  # End the unfinished file condition before the recurrence scenario.
    assert "one-time reminder" in await say("Every morning open Notepad and Calculator")
    assert len(requests) == 3
    close_windows()
    print("Verified native paired and follow-up launches, arithmetic, conversion, one-time grants and clarification.")

    app_access.set_choice("notepad", True)
    app_access.set_choice("utilities", True)
    revoke = True
    assert "Resume launches" in await say("Open Notepad and Calculator", ("notepad",))
    revoke = False
    app_access.set_choice("utilities", True)
    await say("Resume launches", ("calculator",))
    assert len(requests) == 3
    close_windows()
    print("Verified access revocation after Notepad and Calculator-only recovery.")

    await asyncio.sleep(.5)
    assert not any(p.name().lower() == "notepad.exe" for p in psutil.process_iter(["name"]))
    assert await say("What's 18% of 750?") == "135."
    await say("Put that number in Notepad", ("notepad", "type:135"))
    assert requests[-1] == ("input",) and not app_access.allowed("input")
    # Discard only the unsaved scratch document in this disposable VM.
    scratch = psutil.Process(windows[-1][1])
    assert scratch.name().lower() == "notepad.exe" and foreground_target() == windows[-1]
    scratch.terminate()
    scratch.wait(timeout=5)
    engine.dialogue.clear()
    assert "Which number" in await say("Put that number in Notepad")
    print("Verified one arithmetic append in Notepad and no reuse after clearing context.")

    assert "What do you want" in await say("Get me ready for work")
    await say("Calculator and today's tasks", ("calculator",), today=True)
    close_windows()
    assert not setting("work_apps")
    assert "Saved" in await say("Remember that for next time")
    assert setting("work_apps") == {"apps": ["calculator"], "today": True}
    await say("Today skip Calculator", today=True)
    await say("Start work", ("calculator",), today=True)
    close_windows()
    await say("Forget my work preference")
    assert not setting("work_apps")
    print("Verified opt-in work preference, one-time exclusion and removal.")

    before = len(requests)
    result = await say("Find installed apps matching exe")
    assert "Windows registrations found:" in result and ".exe" in result.lower(), result[:65]
    assert requests[before:] == [("installed_apps",)]
    assert not app_access.allowed("installed_apps")
    app_access.set_choice("installed_apps", False)
    assert await say("Find installed apps matching exe") == app_access.denial("installed_apps")
    assert len(requests) == before + 1
    print("Verified conditional correction and read-only App Paths lookup with temporary and denied access.")

    assert await say("What's 18% of 750?") == "135."
    assert engine.dialogue.number
    await asyncio.sleep(91)
    assert "Which number" in await say("Put that number in Notepad")
    assert not engine.dialogue.number and len(requests) == before + 1
    print("Verified expired numeric reference with real elapsed time and no input request.")


with TemporaryDirectory() as profile:
    os.environ.update(ZENO_DATA_DIR=profile, MEMORY_FILE=str(Path(profile) / "memory.json"),
                      LOG_FILE=str(Path(profile) / "app.log"), AWARENESS_ENABLED="false",
                      GEMINI_API_KEY="", GOOGLE_API_KEY="", LOCAL_LLM_ENABLED="false")
    asyncio.run(run())
