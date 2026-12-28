"""Real native command routing in an isolated, disposable hosted Windows profile."""
import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory

if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted" or os.environ.get("GITHUB_ACTIONS") != "true":
    raise SystemExit("Hosted Windows trial only.")


async def run():
    import app_access
    import win32con
    import win32gui
    from brain.zeno_brain import ZenoBrain
    from desktop.control import RunControl
    from desktop.engine import DesktopEngine
    from executor.permissions import PermissionManager
    from executor.task_executor import TaskExecutor
    from executor.system_ops import foreground_target

    engine = DesktopEngine.__new__(DesktopEngine)
    executor = TaskExecutor()
    engine.brain = ZenoBrain(executor=executor)
    engine.permissions = PermissionManager()
    engine.awareness = None
    launches, requests = [], []
    revoke = False

    def dispatch(action):
        assert action.action_type == "open_app"
        name = action.parameters["app_name"]
        assert name in {"notepad", "calculator"}
        result = executor.execute(action)
        if result.success:
            assert result.output and result.output["verified"], result.message
            window = result.output["window"]
            assert foreground_target() == window
            launches.append(name)
            if revoke and name == "notepad":
                app_access.set_choice("utilities", False)
            # Only these empty, test-created windows are closed.
            win32gui.PostMessage(window[0], win32con.WM_CLOSE, 0, 0)
        else:
            assert revoke and name == "calculator" and result.error == "ACCESS_DISABLED", result.message
        return result

    engine.brain.planner.execute_action = dispatch

    async def approve(action):
        raise AssertionError("Unexpected action approval")

    async def once(prompt, groups):
        requests.append(groups)
        return "once"

    async def say(text, expected=()):
        control = RunControl()
        control.request_access = once
        launches.clear()
        reply = await engine.command(text, control, approve, lambda *_: None)
        assert tuple(launches) == expected, (text, launches, reply)
        return reply

    assert not app_access.choices()
    await say("Can you pull up Note Pad and the calculator for me?", ("notepad", "calculator"))
    assert requests == [("notepad", "utilities")] and not app_access.choices()
    assert await say("What's 18% of 750?") == "135."
    assert "3.106" in await say("Convert five kilometres to miles")
    await say("Open Notepad", ("notepad",))
    await say("And Calculator too", ("calculator",))
    assert requests[1:] == [("notepad",), ("utilities",)]
    assert "Windows key" in await say("How do I open Calculator?")
    assert "No actions" in await say("Don't open it")
    assert "Which file" in await say("Open Notepad only if my report exists")
    assert "one-time reminder" in await say("Every morning open Notepad and Calculator")
    assert len(requests) == 3
    print("Verified native paired and follow-up launches, arithmetic, conversion, one-time grants and clarification.")

    app_access.set_choice("notepad", True)
    app_access.set_choice("utilities", True)
    revoke = True
    assert "Resume launches" in await say("Open Notepad and Calculator", ("notepad",))
    revoke = False
    app_access.set_choice("utilities", True)
    await say("Resume launches", ("calculator",))
    assert len(requests) == 3
    print("Verified access revocation after Notepad and Calculator-only recovery.")


with TemporaryDirectory() as profile:
    os.environ.update(ZENO_DATA_DIR=profile, MEMORY_FILE=str(Path(profile) / "memory.json"),
                      LOG_FILE=str(Path(profile) / "app.log"), AWARENESS_ENABLED="false",
                      GEMINI_API_KEY="", GOOGLE_API_KEY="", LOCAL_LLM_ENABLED="false")
    asyncio.run(run())
