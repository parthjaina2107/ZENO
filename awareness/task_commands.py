"""Explicit personal task commands, separate from 'task:' agent requests."""
from datetime import datetime, timedelta
import time
import re
import sqlite3

from .tasks import Tasks
from .reminders import NUMBERS, parse as parse_time
from config import config

TODAY = {"show today", "what should i work on today", "what's due today", "what is due today",
         "what do i need to do today", "show today's tasks", "what are my tasks for today",
         "show my tasks for today", "list today's tasks"}
LIST = TODAY | {"show my tasks", "list tasks", "list my tasks", "what are my tasks", "show tasks",
                "show completed tasks", "show my to-do list", "show my to do list"}
ADD = r"(?:add|create) (?:a |a new |new )?(?:task|to[- ]do)\b\s*(?:to |called |named |: *)?(.*)"
SPOKEN_ID = re.compile(r"^((?:resume|rename|complete|reopen|mark|snooze|remind me about|dismiss reminder for) "
                       r"(?:the |my )?task )(?:number )?(" +
                       "|".join(sorted((key for key in NUMBERS if key not in {"a", "an"}),
                                       key=len, reverse=True)).replace(" ", "[- ]") + r")\b", re.I)
COMMANDS = {
    "resume": r"resume (?:the |my )?task (.+)",
    "schedule": r"remind me about task #?(\d+) (.+)",
    "snooze": r"snooze task #?(\d+)",
    "dismiss": r"dismiss (?:the )?reminder for task #?(\d+)",
    "add": ADD,
    "done": r"(?:complete (?:the |my )?task (.+)|mark (.+?) (?:as )?(?:done|complete))",
    "reopen": r"reopen (?:the |my )?task (.+)",
    "edit": r"rename (?:the |my )?task (.+?) to (.+)",
}


def parse(text):
    text = text.strip().rstrip(".!?")
    query = text.casefold().replace("’", "'")
    modes = {"plan my day": "plan", "plan my day around my meetings": "plan",
             "morning briefing": "morning", "give me my morning briefing": "morning",
             "evening review": "evening", "what's left today": "evening"}
    if query in modes:
        return "brief", [modes[query]]
    if query in LIST:
        return "list", [query]
    # Convert only an explicit spoken task ID. Preserve numbers in titles.
    text = SPOKEN_ID.sub(lambda m: m[1] + str(NUMBERS[m[2].casefold().replace("-", " ")]), text)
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
        today = datetime.fromtimestamp(time.time()).date()
        due = {"today": today.isoformat(),
               "tomorrow": (today + timedelta(days=1)).isoformat()}.get(when, when)
        title = title[:match.start()].strip()
    elif re.search(r"\b(?:due |by (?:next |\d)|tomorrow at |today at |next (?:week|month)|"
                   r"(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|\d{1,2}/\d{1,2})", title, re.I):
        raise ValueError("When is it due? Repeat with today, tomorrow or a date like 2026-12-18.")
    return title, due, parts[1] if len(parts) > 1 else ""


def describe(item):
    due = f" due {item['due']}" if item["due"] else ""
    if item["remind_at"]:
        due += f", reminder {datetime.fromtimestamp(item['remind_at']):%d %b %H:%M}"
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
        if op == "brief":
            from .day_plan import briefing
            return briefing(args[0]), None
        tasks = Tasks()
        if op == "list":
            snapshot = tasks.today()
            groups = snapshot["groups"]
            today = args[0] in TODAY
            items = groups["Overdue"] + groups["Today"]
            if not today:
                items += groups["Later"]
            if args[0] == "show completed tasks":
                items = groups["Completed"]
            lines = [describe(item) for item in items]
            if today:
                lines.extend(f"{r['text']} at {datetime.fromtimestamp(r['due']):%H:%M}"
                             for r in snapshot["reminders"] if datetime.fromtimestamp(r["due"]).date()
                             == datetime.fromtimestamp(time.time()).date())
            if not lines:
                return "There are no matching tasks.", None
            reply = ". ".join(lines[:3])
            if len(lines) > 3:
                reply += f". And {len(lines)-3} more."
            item = items[0] if len(items) == len(lines) == 1 else None
            return reply, (item['id'], item['revision']) if item else None
        if op == "add":
            item = tasks.add(*details(args[0]))
        else:
            item = select(tasks.items(done=op == 'reopen'), args[0], selected)
            if op == "resume":
                from executor.task_notes import resume_action
                result = resume_action(item) if item["note"] else describe(item)
                return result, (item["id"], item["revision"])
            changes = dict(title=args[1], due=item['due'], step=item['step']) if op == 'edit' else {}
            if op == "schedule":
                result = parse_time(f"remind me {args[1]} to Review", time.time())
                if not result or result[1] != "Review":
                    raise ValueError("Try 'Remind me about task 1 tomorrow at 9 AM'.")
                changes["when"] = result[0]
            item = tasks.change(item['id'], item['revision'], op, **changes)
        if item is None:
            raise ValueError("Task no longer available.")
        verb = dict(add="Saved", done="Completed", reopen="Reopened", edit="Renamed",
                    schedule="Scheduled", snooze="Snoozed for 10 minutes", dismiss="Dismissed reminder for")[op]
        hint = ""
        if op in ("schedule", "snooze"):
            hint = (" Keep ZENO running and the PC awake." if config.AWARENESS_ENABLED and config.PROACTIVE_DESKTOP
                    else " Desktop alerts are off. Check Today for overdue tasks.")
        return f"{verb} {describe(item)}.{hint}", (item["id"], item["revision"])
    except ValueError as exc:
        return str(exc), None
    except (OSError, sqlite3.Error):
        return "Couldn't access your task list. Check the data folder and try again.", None
