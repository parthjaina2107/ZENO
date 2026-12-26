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


FIELD = re.compile(r"\{([a-z][a-z0-9_]{0,29})\}")


def shortcut_request(text):
    """Offer a review only. Never dispatch a schedule or a model-generated command."""
    value = text.strip().rstrip(".!?")
    if re.fullmatch(r"(?:(?:prepare|make|create|write) )?(?:my |a )?weekly report"
                    r"(?: from (?:these |my |the )?notes)?(?: and save it)?", value, re.I):
        return {"target": "report"}
    find = re.fullmatch(r"(?:find|search) (?:my )?files (?:for|containing) (.{1,160})", value, re.I)
    if find:
        return {"target": "search", "query": find[1]}
    match = re.fullmatch(r"(?:every (morning|evening|day),?\s+(?:i (?:want|need) to )?|"
                         r"(?:create|make|save) (?:a )?routine (?:to|that will) )open (.+)", value, re.I)
    if not match:
        return None
    from brain.workflows import controls
    steps = controls("open " + re.sub(r",\s*and\s+", " and ", match[2], flags=re.I))
    if not steps or len(steps) > 12 or any(item["action"] not in ("open_app", "open_url") for item in steps):
        raise ValueError("Name supported apps or sites, for example “Every morning open Notepad and Gmail”.")
    lines = ["open " + (item["parameters"].get("app_name") or item["parameters"]["url"]) for item in steps]
    expand_steps(lines)
    return {"target": "routine", "name": { "morning": "Morning", "evening": "Evening",
            "day": "Daily"}.get((match[1] or "").lower(), "My routine"), "steps": lines}


def expand_steps(steps, values=None):
    """Bind literal path components only. Inputs cannot change the verb or origin."""
    expanded = []
    if not isinstance(steps, list) or not 1 <= len(steps) <= 12:
        raise ValueError("Enter 1 to 12 commands, one per line.")
    for line in steps:
        if not isinstance(line, str) or len(line) > 1000 or "\n" in line or "\r" in line:
            raise ValueError("Use one command per line, up to 1000 characters.")
        if "{" in line or "}" in line:
            if not re.match(r"open (folder|note) (?:Desktop|Documents|Downloads)[\\/]", line, re.I):
                raise ValueError("Use {inputs} inside a Desktop, Documents or Downloads path.")

            def replace(match):
                value = "sample" if values is None else values.get(match[1])
                if not isinstance(value, str) or not re.fullmatch(r"[\w][\w -]{0,79}", value):
                    raise ValueError(f"Enter {match[1]} using letters, digits, spaces, underscores or hyphens.")
                return value
            line = FIELD.sub(replace, line)
            if "{" in line or "}" in line or len(line) > 1000:
                raise ValueError("Use short lowercase input names like {project}.")
        routine_step(line)
        expanded.append(line)
    return expanded


def reusable_step(action):
    """Only capture known launch targets. Never record arbitrary paths or URLs."""
    kind, params = action.action_type, action.parameters
    if kind == "open_app" and params.get("app_name") in APP_EXECUTABLE_MAP:
        return "open " + params["app_name"]
    if kind == "open_url" and params.get("url") in KNOWN_WEBSITES.values():
        return "open " + params["url"]
    if kind == "open_work_folder" and params.get("path") in ("Desktop", "Documents", "Downloads"):
        return "open folder " + params["path"]


def save_routine(name, steps):
    if not isinstance(name, str) or not re.fullmatch(r"[\w][\w -]{0,59}", name):
        raise ValueError("Choose a name of 1 to 60 letters, numbers, spaces, underscores or hyphens.")
    expand_steps(steps)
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


def workflow_actions(text, brain, reviewed=None):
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
        raise ValueError("This routine is unavailable. Open Saved actions on Home to create or edit it.")
    if reviewed:
        saved, steps = reviewed
        if routines().get(name) != saved:
            raise ValueError("The routine changed. Review it again.")
    elif any("{" in line for line in steps):
        raise ValueError("Open Saved actions on Home to fill in the inputs and review this routine.")
    actions = []
    for line in steps:
        step = routine_step(line)
        actions.extend([step] if isinstance(step, PlannedAction) else brain.planner.plan(step))
    return actions
