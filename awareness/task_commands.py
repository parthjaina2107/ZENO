"""Explicit personal task commands, separate from 'task:' agent requests."""
from datetime import date, timedelta
import re
import sqlite3

from .tasks import Tasks

LIST = {"show my tasks", "list tasks", "list my tasks", "what are my tasks", "show tasks",
        "show completed tasks", "show today", "what should i work on today", "what's due today"}
ADD = r"(?:add|create) (?:a |an? new )?(?:task|to-do)\b\s*(?:to |called |named |: *)?(.*)"
COMMANDS = {
    "add": ADD,
    "done": r"(?:complete (?:the |my )?task (.+)|mark (.+?) (?:as )?(?:done|complete))",
    "reopen": r"reopen (?:the |my )?task (.+)",
    "edit": r"rename (?:the |my )?task (.+?) to (.+)",
}


def parse(text):
    text = text.strip().rstrip(".!?")
    if text.casefold() in LIST:
        return "list", [text.casefold()]
    for op, pattern in COMMANDS.items():
        match = re.fullmatch(pattern, text, re.I | re.S)
        if match:
            return op, [arg for arg in match.groups() if arg is not None]


def details(value):
    parts = re.split(r"[.,]?\s+next step(?: is)?(?: to|:)?\s+", value, maxsplit=1, flags=re.I)
    title = parts[0].strip()
    match = re.search(r"(?:^| )(?:due |by )?(today|tomorrow|\d{4}-\d{2}-\d{2})$", title, re.I)
    due = None
    if match:
        when = match[1].lower()
        due = {"today": date.today().isoformat(),
               "tomorrow": (date.today() + timedelta(days=1)).isoformat()}.get(when, when)
        title = title[:match.start()].strip()
    elif re.search(r"\b(?:due |by (?:next |\d)|tomorrow at |today at |next (?:week|month)|"
                   r"(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|\d{1,2}/\d{1,2})", title, re.I):
        raise ValueError("When is it due? Repeat with today, tomorrow or a date like 2026-12-18.")
    return title, due, parts[1] if len(parts) > 1 else ""


def describe(item):
    due = f" due {item['due']}" if item["due"] else ""
    step = f". Next step — {item['step']}" if item['step'] else ""
    return f"#{item['id']} {item['title']}{due}{step}"


def select(items, value, selected):
    key = value.strip().casefold()
    if key in {"it", "that task"}:
        if selected:
            for item in items:
                if selected == (item['id'], item['revision']):
                    return item
        raise ValueError("Which task? Give its number from 'list tasks'.")
    number = re.fullmatch(r"(?:task )?#?(\d+)", key)
    if number:
        matches = [r for r in items if str(r['id']) == number[1]]
    else:
        matches = [r for r in items if r['title'].casefold() == key]
        if not matches:
            key = re.sub(r"^(?:the |my )?(?:task )?", "", key)
            matches = [r for r in items if key and key in r['title'].casefold()]
    if len(matches) > 1:
        raise ValueError("Which task? Give its number. " + ". ".join(map(describe, matches[:3])))
    if not matches:
        raise ValueError("I couldn't find that task. Try 'list tasks' or 'show completed tasks'.")
    return matches[0]


def execute(command, selected=None):
    op, args = command
    try:
        tasks = Tasks()
        if op == "list":
            items = tasks.items(done=args[0] == "show completed tasks")
            if not items:
                return "There are no matching tasks.", None
            reply = ". ".join(map(describe, items[:3]))
            if len(items) > 3:
                reply += f". And {len(items)-3} more."
            item = items[0] if len(items) == 1 else None
            return reply, (item['id'], item['revision']) if item else None
        if op == "add":
            item = tasks.add(*details(args[0]))
        else:
            item = select(tasks.items(done=op == 'reopen'), args[0], selected)
            changes = dict(title=args[1], due=item['due'], step=item['step']) if op == 'edit' else {}
            item = tasks.change(item['id'], item['revision'], op, **changes)
        verb = dict(add="Saved", done="Completed", reopen="Reopened", edit="Renamed")[op]
        return f"{verb} {describe(item)}.", (item["id"], item["revision"])
    except ValueError as exc:
        return str(exc), None
    except (OSError, sqlite3.Error):
        return "Couldn't access your task list. Check the data folder and try again.", None
