"""On-demand desktop planning. Remote content never becomes an executable request."""
from datetime import datetime, timedelta
from math import ceil
import re
import time
from typing import TypedDict, NotRequired

import httpx

import app_access
from .accounts import google_credentials, token_path
from .tasks import Tasks

CALENDAR = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
MAIL = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
WINDOW = 30 * 60


class Source(TypedDict):
    status: str
    rows: list[dict]
    checked: NotRequired[float]


class DayPlan(TypedDict):
    mode: str
    day: str
    count: int
    overdue: int
    tasks: list[dict]
    blocks: list[dict]
    calendar: Source | None
    mail: Source | None
    created: float


def allowed(provider):
    if provider == "calendar":
        return app_access.allowed("calendar")
    return app_access.allowed("gmail_read") and app_access.allowed("followups")


def connected(provider):
    return allowed(provider) and token_path(provider).is_file()


def bound(value):
    if "dateTime" in value:
        stamp = datetime.fromisoformat(value["dateTime"])
        if stamp.tzinfo is None:
            raise ValueError("Missing calendar offset")
        return stamp.timestamp()
    return datetime.strptime(value["date"], "%Y-%m-%d").timestamp()


def calendar(client, day):
    params = dict(timeMin=day.astimezone().isoformat(),
                  timeMax=(day + timedelta(days=1)).astimezone().isoformat(),
                  singleEvents="true", orderBy="startTime", showDeleted="false",
                  fields="nextPageToken,items(id,status,summary,start,end,transparency)")
    events = {}
    for _ in range(10):
        if not connected("calendar"):
            raise PermissionError
        data = client.get(CALENDAR, params=params).raise_for_status().json()
        for item in data["items"]:
            if item.get("status") == "cancelled":
                continue
            start, end = bound(item["start"]), bound(item["end"])
            if end <= start:
                raise ValueError("Invalid event range")
            events[item["id"]] = dict(title=item.get("summary", "Busy")[:160], start=start, end=end,
                                      all_day="date" in item["start"], busy=item.get("transparency") != "transparent")
        if not data.get("nextPageToken"):
            return sorted(events.values(), key=lambda e: e["start"])
        params["pageToken"] = data["nextPageToken"]
    raise ValueError("Incomplete calendar")


def followups(client, day):
    listing = client.get(MAIL, params={"q": "in:inbox is:unread newer_than:7d -category:promotions",
                                      "maxResults": 8, "fields": "messages(id)"}).raise_for_status().json()
    rows = []
    for ref in listing.get("messages", []):
        key = ref["id"]
        if not connected("gmail") or not re.fullmatch("[a-fA-F0-9]{1,64}", key):
            raise PermissionError
        data = client.get(MAIL + "/" + key, params={"format": "metadata", "metadataHeaders": ["Subject", "From"],
                                                   "fields": "payload(headers),labelIds"}).raise_for_status().json()
        if not {"INBOX", "UNREAD"}.issubset(data["labelIds"]):
            continue
        headers = {h["name"].lower(): h["value"] for h in data["payload"]["headers"]}
        subject = " ".join(headers.get("subject", "").split())[:150]
        cue = re.search(r"\?|\b(?:please|request|review|confirm|approval|reply|feedback|deadline|action required)\b",
                        subject, re.I)
        if cue:
            rows.append(dict(key=key, subject=subject, sender=headers.get("from", "")[:100],
                             reason="Unread question" if cue[0] == "?" else f'Unread · subject mentions “{cue[0]}”'))
    return rows


def source(provider, day, fetch) -> Source:
    if not allowed(provider):
        return {"status": "Off", "rows": []}
    try:
        if not connected(provider):
            return {"status": "Connect in App access", "rows": []}
        credentials = google_credentials(provider)
        with httpx.Client(headers={"Authorization": "Bearer " + credentials.token}, timeout=8) as client:
            rows = fetch(client, day)
        if connected(provider):
            return {"status": "Updated", "rows": rows, "checked": time.time()}
    except Exception:
        # Provider exceptions can contain tokens, request parameters or personal data.
        pass
    return {"status": "Unavailable · refresh to retry", "rows": []}


def free_windows(now, day, events, duration=WINDOW, count=3):
    """Find up to three non-overlapping openings in today's local workday."""
    if duration <= 0 or not 0 <= count <= 3:
        raise ValueError("Invalid meeting duration or count.")
    cursor = max(ceil(now / 300) * 300, day.replace(hour=9).timestamp())
    close = day.replace(hour=18).timestamp()
    result = []
    for event in events + [dict(start=close, end=close, busy=True)]:
        if not event["busy"]:
            continue
        while cursor + duration <= min(close, event["start"]) and len(result) < count:
            result.append((cursor, cursor + duration))
            cursor += duration
        cursor = max(cursor, ceil(event["end"] / 300) * 300)
    return result


def slots(now, day, events, tasks):
    windows = free_windows(now, day, events, count=min(3, len(tasks)))
    return [dict(start=start, end=end, title=task["title"], id=task["id"])
            for (start, end), task in zip(windows, tasks, strict=False)]


def plan(mode="plan") -> DayPlan:
    day = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    cal = source("calendar", day, calendar) if mode != "evening" else None
    mail = source("gmail", day, followups) if mode != "evening" else None
    now = time.time()
    if datetime.fromtimestamp(now).date() != day.date():
        raise ValueError("A new day started. Refresh your plan.")
    snapshot = Tasks().today()
    groups = snapshot["groups"]
    work = groups["Overdue"] + groups["Today"]
    result = DayPlan(mode=mode, day=day.date().isoformat(), count=len(work), overdue=len(groups["Overdue"]),
                  tasks=[dict(id=t["id"], title=t["title"], revision=t["revision"]) for t in work],
                  blocks=[], calendar=cal, mail=mail, created=now)
    if cal and mail:
        for name, section in (("calendar", cal), ("gmail", mail)):
            if section["status"] == "Updated" and (not connected(name) or now-section.get("checked", 0) > 300):
                section.update(status="Unavailable · refresh to retry", rows=[])
        if cal["status"] == "Updated":
            result["blocks"] = slots(now, day, cal["rows"], work)
    return result


def briefing(mode):
    data = plan(mode)
    count = data["count"]
    titles = ", ".join(t["title"] for t in data["tasks"][:3])
    parts = [f"{count} due or overdue."] if count else ["No tasks due today."]
    if titles:
        parts.append(titles + ".")
    if mode == "evening":
        if count:
            parts.append("Open Today to move unfinished work to tomorrow.")
        return " ".join(parts)
    cal = data["calendar"]
    if not cal or cal["status"] != "Updated":
        parts.append("Calendar unavailable. I can't confirm free time.")
    else:
        upcoming = [e for e in cal["rows"] if e["end"] > data["created"]]
        parts.append(f"{len(upcoming)} ongoing or upcoming calendar events.")
        next_meeting = next((e for e in upcoming if not e["all_day"] and e["start"] >= data["created"]), None)
        if next_meeting:
            parts.append(f"Next event at {datetime.fromtimestamp(next_meeting['start']):%H:%M}.")
        for block in data["blocks"]:
            parts.append(f"Suggested at {datetime.fromtimestamp(block['start']):%H:%M} — {block['title']}.")
        if count and not data["blocks"]:
            parts.append("No 30-minute opening left between 9 AM and 6 PM.")
    mail = data["mail"]
    if mail and mail["status"] == "Updated":
        parts.append(f"{len(mail['rows'])} possible Gmail follow-ups.")
    elif mail and mail["status"] != "Off":
        parts.append("Mail unavailable.")
    return " ".join(parts)
