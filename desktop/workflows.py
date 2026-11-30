"""Local, user-authored routines and first-run checks."""
import json
import re

import httpx
import app_access
from brain.planner import PlannedAction
from brain.nlu import KNOWN_WEBSITES
from config import config
from executor.desktop_data import database, routines
from executor.system_ops import APP_EXECUTABLE_MAP


def routine_step(line):
    from urllib.parse import urlsplit
    text = line.strip()
    match = re.fullmatch(r'open (folder|note) (.+)', text, re.I)
    if match:
        path = match[2].strip().strip('"')
        kind = match[1].lower()
        return PlannedAction("open_work_" + kind, {"path": path}, description=f"Open {kind} {path}")
    match = re.fullmatch(r'(open|close) (.+)', text, re.I)
    if match:
        verb, target = match[1].lower(), match[2].strip()
        name = target.lower()
        if name in APP_EXECUTABLE_MAP:
            return {"understood": True, "action": verb + "_app",
                    "parameters": {"app_name" if verb == "open" else "process_name": name}}
        if verb == "open":
            url = KNOWN_WEBSITES.get(name, target)
            parsed = urlsplit(url)
            if parsed.scheme in {"http", "https"} and parsed.hostname and not re.search(r"\s", url):
                return {"understood": True, "action": "open_url", "parameters": {"url": url}}
    raise ValueError(f"Unsupported routine step: {line}. Use open or close with a supported app, open https://…, or open folder PATH.")


def save_routine(name, steps):
    if not isinstance(name, str) or not re.fullmatch(r"[\w][\w -]{0,59}", name):
        raise ValueError("Choose a name of 1 to 60 letters, numbers, spaces, underscores or hyphens.")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 12:
        raise ValueError("Enter 1 to 12 commands, one per line.")
    for step in steps:
        if not isinstance(step, str) or len(step) > 1000:
            raise ValueError("Each command must be text of up to 1000 characters.")
        routine_step(step)
    with database() as db:
        db.execute("INSERT OR REPLACE INTO routines VALUES (?,?)", (name.lower(), json.dumps(steps)))


async def model_check():
    if not app_access.allowed("local_ai"):
        return "Enable Local Ollama in App access to check the installed model."
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=3) as client:
            response = await client.get("http://127.0.0.1:11434/api/tags")
            response.raise_for_status()
            names = {item["name"] for item in response.json()["models"]}
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return "Ollama is unavailable. Start Ollama or rerun setup with the local AI option."
    if config.OLLAMA_MODEL in names or config.OLLAMA_MODEL + ":latest" in names:
        return f"Ollama is reachable and {config.OLLAMA_MODEL} is installed."
    return f"Ollama is running. Download the configured model with ollama pull {config.OLLAMA_MODEL}."


def workflow_actions(text, brain):
    """Return a list of real planned actions, or None for ordinary routing."""
    from executor.desktop_organizer import cleanup_batches
    value = text.strip().lower().rstrip(".!?")
    undo = re.fullmatch(r"undo (?:desktop )?cleanup(?: ([a-f0-9]{32}))?", value)
    if undo:
        batches = cleanup_batches()
        batch = next((b for b in batches if not undo[1] or b["batch"] == undo[1]), None)
        if not batch:
            raise ValueError("No cleanup to undo. Check Files and folders in App access.")
        return [PlannedAction("undo_cleanup", {"batch": batch["batch"]},
                              description=f"Restore up to {batch['count']} files to their original Desktop locations?")]
    match = re.fullmatch(r"run routine (.+)", value)
    if not match and value != "start work":
        return None
    name = match[1] if match else value
    steps = routines().get(name)
    if not steps:
        if not match:
            return None
        raise ValueError("This routine is unavailable. Open Preferences to create or edit it.")
    actions = []
    for line in steps:
        step = routine_step(line)
        actions.extend([step] if isinstance(step, PlannedAction) else brain.planner.plan(step))
    return actions
