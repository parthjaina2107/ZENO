"""Use only reviewed time ranges in local replies. Never forward event contents."""
from dataclasses import dataclass
from datetime import datetime
import re
import time

from awareness import day_plan
from brain.everyday import normalize_numbers


@dataclass(frozen=True)
class Availability:
    options: tuple
    account: tuple
    expires: float
    local_day: float


@dataclass(frozen=True)
class MeetingRequest:
    minutes: int = 0
    prior: Availability | None = None
    option: int = 0
    error: str = ""


def parse_meeting(text, prior):
    if text in {"when am i free today", "find a free slot today", "show my availability today"}:
        return MeetingRequest(30)
    if not text.startswith(("find ", "suggest ", "draft ", "write ", "prepare ")):
        return None
    text = normalize_numbers(text)
    duration = re.fullmatch(
        r"(?:find|suggest) (?:me )?(?:a )?(\d{1,3})(?: |-)(?:free )?minutes?"
        r"(?: free| (?:free |meeting )?slots?| for a meeting)? today", text)
    if duration:
        minutes = int(duration[1])
        if 15 <= minutes <= 120:
            return MeetingRequest(minutes)
        return MeetingRequest(error="Choose a meeting length between 15 and 120 minutes.")
    choice = re.fullmatch(r"(?:draft|write|prepare) (?:a )?(?:reply|response) (?:with|using|for) "
                          r"(?:option|slot) (\d{1,2})(?:,? (?:but )?(?:do not|don't) send(?: it)?)?", text)
    if choice:
        index = int(choice[1])
        if not prior or not 1 <= index <= len(prior.options):
            return MeetingRequest(error="Ask when you're free today, then choose a displayed option.")
        return MeetingRequest(prior=prior, option=index)
    if re.match(r"(?:draft|write|prepare) (?:a )?(?:reply|response) (?:with|using|for) (?:option|slot)\b", text):
        return MeetingRequest(error="Choose one displayed time for a local reply. Nothing saved or sent.")


def account_revision():
    info = day_plan.token_path("calendar").stat()
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size


def shown(window):
    start, end = map(datetime.fromtimestamp, window)
    return f"{start:%H:%M}–{end:%H:%M}"


def availability(request, control):
    """Return a status, optional follow-up context, and optional local reply text."""
    if request.error:
        return request.error, None, None
    control.check()
    prior = request.prior
    stale = "Availability changed or expired. Ask for fresh times. Nothing saved or sent."
    try:
        if not day_plan.allowed("calendar"):
            return "Enable Google Calendar in App access to check availability.", None, None
        if not day_plan.connected("calendar"):
            return "Connect Google Calendar first. I couldn't check availability.", None, None
        before = account_revision()
        if prior and (time.monotonic() >= prior.expires or before != prior.account):
            return stale, None, None
        day = datetime.fromtimestamp(time.time()).replace(hour=0, minute=0, second=0, microsecond=0)
        if prior and day.timestamp() != prior.local_day:
            return stale, None, None
        data = day_plan.source("calendar", day, day_plan.calendar)
        control.check()
        now = time.time()
        if (data["status"] != "Updated" or not day_plan.connected("calendar")
                or now - data.get("checked", 0) > 300 or datetime.fromtimestamp(now).date() != day.date()):
            return "Calendar unavailable. I couldn't verify free time. Refresh and try again.", None, None
        current = account_revision()
        if current != before:
            return stale, None, None
        events = data["rows"]
        if prior:
            window = prior.options[request.option-1]
            start, end = window
            if (time.monotonic() >= prior.expires or current != prior.account or start <= now
                    or datetime.fromtimestamp(start).date() != day.date()
                    or any(row["busy"] and row["start"] < end and row["end"] > start for row in events)):
                return stale, None, None
            zone = datetime.fromtimestamp(start).astimezone().strftime("UTC%z")
            return "", None, f"I'm available on {day:%d %b %Y} between {shown(window).replace('–', ' and ')} ({zone}). Would that work for you?"
        options = tuple(day_plan.free_windows(now + 1, day, events, request.minutes * 60))
        if not options:
            return f"No {request.minutes}-minute opening left today between 09:00 and 18:00.", None, None
        lines = " · ".join(f"{i}. {shown(window)}" for i, window in enumerate(options, 1))
        return (f"Primary calendar today, local time: {lines}. Nothing booked. "
                "Say Draft a reply with option one.", Availability(options, current, time.monotonic()+90, day.timestamp()), None)
    except (OSError, ValueError, KeyError):
        return "Calendar unavailable. No time confirmed.", None, None
