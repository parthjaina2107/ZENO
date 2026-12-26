"""Reproducible offline challenges. No live apps, inbox, cloud, microphone or desktop files."""
from datetime import date, timedelta
import os
import random
import re
import time
from unittest.mock import Mock

import pytest

from awareness.service import AwarenessService
from brain.zeno_brain import ZenoBrain
from config import config
from desktop.control import RunControl
from desktop.engine import DesktopEngine
from executor.file_ops import FileOps
from executor.task_executor import TaskExecutor

rng = random.Random(int(os.getenv("ZENO_CASE_SEED", "2107")))
prefixes = ["", "Zeno, ", "Could you please ", "Hey Zeno, ", "Please ", "Can you "]
cases = []


def add(group, text, expected):
    cases.append(pytest.param(group, rng.choice(prefixes) + text, expected, id=f"{group}-{len(cases)+1}"))


for n in rng.sample(range(11, 96), 3):
    add("math", f"what's {n} plus 31 times 2?", n + 62)
    add("math", f"calculate ({n} + 2) * 5", (n + 2) * 5)
    add("math", f"what is {n} percent of 450?", n * 4.5)
    add("math", f"split {n*4} between 4 people", n)
    add("math", f"what is {n}% off 800?", 800 - n * 8)
    add("math", f"divide {n*9} by 9", n)
    add("units", f"convert {n} miles to kilometers", n * 1.609344)
    add("units", f"how many minutes are in {n} hours?", n * 60)
    add("units", f"{n} degrees Celsius in Fahrenheit", n * 1.8 + 32)
    add("units", f"convert {n} kilograms to grams", n * 1000)
    add("units", f"how many centimeters in {n} meters?", n * 100)
    add("calendar", f"what date will it be in {n} days?", n)
    add("calendar", f"what day was it {n} days ago?", -n)

for text, offset in [("what's today's date?", 0), ("what day is it?", 0), ("what day is tomorrow?", 1)]:
    add("calendar", text, offset)

for n, task in zip(rng.sample(range(2, 58), 4), ("call Mira", "stretch", "check the oven", "water my plants"), strict=True):
    add("schedule", f"set a timer for {n} minutes", (n, "Timer"))
    add("schedule", f"remind me to {task} in {n} minutes", (n, task))
    add("schedule", f"remind me in {n} minutes to {task}", (n, task))
    add("schedule", f"start a {n} minute timer", (n, "Timer"))

for name in rng.sample(["Apollo", "Study Plan", "Winter", "Book Club", "Portfolio", "Trip Notes", "Game Night"], 4):
    add("files", f"make a folder called {name} in my downloads", {f"Downloads/{name}": None})
    add("files", f"save a note called {name} in Documents saying Meet Sam at noon",
        {f"Documents/{name}.txt": "Meet Sam at noon"})
    add("files", f"create a checklist called {name} with tea, bread and rice",
        {f"Documents/{name}.txt": "[ ] tea\n[ ] bread\n[ ] rice"})
    add("files", f"create a folder called {name} on my desktop with subfolders Plans, Photos and Notes",
        {f"Desktop/{name}/{child}": None for child in ("Plans", "Photos", "Notes")})
    add("files", f"set up a project called {name} in Documents",
        {f"Documents/{name}/{child}": None for child in ("Notes", "Resources", "Deliverables")})
    add("files", f'create a folder called {name} in Documents then save a note called Todo there saying "Call Jo"',
        {f"Documents/{name}/Todo.txt": "Call Jo"})

for app, other in (rng.sample(["notepad", "paint", "calculator", "chrome", "word", "excel"], 2) for _ in range(4)):
    launch = ("open_app", {"app_name": app})
    second = ("open_app", {"app_name": other})
    add("plan", f"launch {app} and {other}", [launch, second])
    add("plan", f"open {app}, then open {other}", [launch, second])
    add("plan", f"open {app} then check battery", [launch, ("system_info", {"type": "battery"})])
    level = rng.randrange(10, 99)
    add("plan", f"turn the volume up to {level} percent and launch {app}",
        [("volume_set", {"level": level}), launch])

for text, types in [("check my battery and CPU usage", ["battery", "cpu"]),
                    ("how much storage is left?", ["disk"]), ("give me a system report", ["battery", "cpu", "ram", "disk"]),
                    ("what time is it?", ["time"]), ("check RAM and disk space", ["ram", "disk"]),
                    ("how much battery do I have left?", ["battery"])]:
    add("plan", text, [("system_info", {"type": kind}) for kind in types])
add("plan", "pause the music", [("media_control", {"command": "pause"})])
add("plan", "skip to the next track", [("media_control", {"command": "next"})])
add("plan", "search for tea and coffee", [("web_search", {"query": "tea and coffee"})])
add("plan", "open YouTube and GitHub", [("open_url", {"url": url}) for url in
                                        ("https://www.youtube.com", "https://github.com")])

rng.shuffle(cases)


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "memory.json"))
    monkeypatch.setattr("executor.file_ops.user_folder", lambda name: tmp_path / name.title())
    executor = TaskExecutor()
    executor.file = FileOps([str(tmp_path)])
    real = executor.execute

    def isolated(action):
        assert action.action_type in {"folder_create", "file_create"}, action.action_type
        return real(action)

    executor.execute = isolated
    instance = object.__new__(DesktopEngine)
    instance.brain = ZenoBrain(executor=executor)
    instance.permissions = Mock()
    instance.brain.awareness = instance.awareness = AwarenessService(sources=[])
    return instance


async def approve(action):
    assert action.action_type in {"folder_create", "file_create"}
    return True


@pytest.mark.asyncio
@pytest.mark.parametrize("group,text,expected", cases)
async def test_offline(engine, tmp_path, group, text, expected):
    if group == "plan":
        response = await engine.brain.think(text)
        assert [(a.action_type, a.parameters) for a in response.actions] == expected, text
        return
    start = time.time()
    reply = await engine.command(text, RunControl(), approve, lambda *_: None)
    if group in {"math", "units"}:
        values = re.findall(r"-?\d+(?:\.\d+)?", reply.replace(",", ""))
        assert values and float(values[-1]) == pytest.approx(expected, abs=.00001), (text, reply)
    elif group == "calendar":
        day = date.today() + timedelta(days=expected)
        assert day.strftime("%A") in reply and day.strftime("%B %d, %Y") in reply, (text, reply)
    elif group == "schedule":
        minutes, label = expected
        events = engine.awareness.store.get("reminders", [])
        assert len(events) == 1 and events[0]["text"] == label, (text, reply)
        assert abs(events[0]["due"] - start - minutes * 60) < 3
    else:
        actual = {}
        for root in ("Desktop", "Documents", "Downloads"):
            for p in (tmp_path / root).rglob("*"):
                if p.is_file() or not any(p.iterdir()):
                    actual[p.relative_to(tmp_path).as_posix()] = p.read_text("utf8") if p.is_file() else None
        assert actual == expected, (text, reply)
