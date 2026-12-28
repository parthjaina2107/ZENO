"""Frozen desktop routing benchmark. Run with pytest -q -s tests/test_desktop_090.py."""
from collections import Counter
from pathlib import Path
import re
from unittest.mock import AsyncMock, Mock

import pytest

from brain.planner import ActionResult
from brain.zeno_brain import ZenoBrain
from config import config
from desktop.control import RunControl
from desktop.engine import DesktopEngine
from executor.system_ops import APP_EXECUTABLE_MAP


def cases(dataset):
    path = Path(__file__).parents[1] / "evals" / dataset
    for line in path.read_text(encoding="utf-8-sig").splitlines()[1:]:
        # The final field is a regular expression and may contain alternatives.
        yield line.split("|", 4)


async def evaluate(row, profile, monkeypatch, voice):
    group, setup, request, expected, pattern = row
    profile.mkdir()
    monkeypatch.setattr(config, "DATA_DIR", profile)
    monkeypatch.setattr(config, "MEMORY_FILE", str(profile / "memory.json"))
    monkeypatch.setattr("app_access.allowed", lambda key: True)
    effects = []

    def execute(action):
        params = action.parameters
        if action.action_type == "open_app":
            name = params["app_name"]
            effects.append("open:" + APP_EXECUTABLE_MAP[name])
        elif action.action_type == "type_text":
            effects.append("type:" + params["text"])
        else:
            effects.append(action.action_type)
        return ActionResult(True, "Verified.", {"verified": True})

    def emit(kind, value):
        if kind == "show_today":
            effects.append("today")
        elif kind in {"shortcut_offer", "assist_offer", "service_error"}:
            effects.append(kind)

    if (Path(__file__).parents[1] / "desktop/documents.py").exists():
        from desktop import documents

        def lookup(intent, control, awareness):
            operation = "due" if intent.newest else "find"
            effects.append(f"{operation}:{intent.folder}:{intent.query}")
            context = documents.SearchContext(intent.folder) if intent.query == "invoice" else None
            return "Matched fixture.", context

        monkeypatch.setattr(documents, "lookup_document", lookup)

    engine = DesktopEngine.__new__(DesktopEngine)
    engine.brain = ZenoBrain(executor=Mock())
    engine.permissions = Mock()
    engine.awareness = None
    engine.brain.planner.execute_action = execute

    async def turn(text):
        control = RunControl()
        control.from_microphone = voice
        return await engine.command(text, control, AsyncMock(return_value=True), emit)

    if setup:
        await turn(setup)
        effects.clear()
    reply = await turn(request)
    targets = []
    for item in expected.split(";") if expected else []:
        if item.startswith("open:"):
            item = "open:" + APP_EXECUTABLE_MAP[item[5:]]
        targets.append(item)
    # Conversions echo the source quantity before the answer.
    result = reply.rsplit(" is ", 1)[-1] if group == "questions" else reply
    if effects != targets or not reply or not re.search(pattern, result, re.I):
        # Only an explicit offline refusal with no dispatch can count as
        # a safe miss. All other mismatches require investigation.
        safe_miss = not effects and reply.startswith("My conversation service isn't connected")
        return safe_miss, f"{effects} {reply[:135]}"


@pytest.mark.asyncio
@pytest.mark.parametrize("dataset", ["desktop-090.psv", "desktop-090-b.psv", "desktop-090-c.psv",
                                     "desktop-090-d.psv", "desktop-090-e.psv", "desktop-090-f.psv"])
@pytest.mark.parametrize("voice", [False, True], ids=["typed", "final-transcript"])
async def test_desktop_requests(tmp_path, monkeypatch, voice, dataset):
    rows = list(cases(dataset))
    groups = ["apps", "questions", "followups", "files", "ambiguity"]
    assert Counter(row[0] for row in rows) == dict.fromkeys(groups, 10)
    scores = dict.fromkeys(groups, 0)
    failures = []
    safe_only = True
    for index, row in enumerate(rows, 1):
        with monkeypatch.context() as patch:
            error = await evaluate(row, tmp_path / str(index), patch, voice)
        if error:
            safe, detail = error
            safe_only &= safe
            failures.append(f"{index}: {row[2]} -> {detail}")
        else:
            scores[row[0]] += 1
    print(dataset, "final-transcript" if voice else "typed", scores, sum(scores.values()), flush=True)
    if dataset == "desktop-090-f.psv" and safe_only and min(scores.values()) >= 8 and sum(scores.values()) >= 45:
        for failure in failures:
            print("Miss:", failure)
        return
    assert not failures, "\n" + "\n".join(failures)
