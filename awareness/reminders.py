"""Parse relative timers and local wall-clock reminders without a provider."""
from datetime import datetime, timedelta
import re

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
NUMBERS = {key: n for n, key in enumerate(ONES)}
for base, name in enumerate(("twenty", "thirty", "forty", "fifty", "sixty"), 2):
    NUMBERS[name] = base * 10
    NUMBERS.update({name + " " + ONES[n]: base * 10 + n for n in range(1, 10)})
NUMBERS.update({"a": 1, "an": 1})
DURATION = r"(?P<number>\d{1,5}|" + "|".join(NUMBERS) + r")[ -]?(?P<unit>seconds?|secs?|minutes?|mins?|hours?|hrs?)"
CLOCK = r"(?:(?P<day>today|tomorrow) )?at (?P<hour>\d{1,2})(?::(?P<minute>\d{2}))? *(?P<period>am|pm)?"
LABEL = r"(?P<label>.+?)"


def parse(text, now):
    text = re.sub(r'^(?:(?:can|could|would) you |please )+', '', text.strip(), flags=re.I)
    if not re.match(r'^(?:remind me |set |start |timer )', text, re.I):
        return None
    text = text.rstrip("?! .")
    for pattern in (
        rf"remind me in {DURATION} to {LABEL}",
        rf"remind me to {LABEL} in {DURATION}",
        rf"(?:set |start )?(?:a |the )?timer (?:for )?{DURATION}(?: (?:called|named|for) {LABEL})?",
        rf"(?:set |start )(?:a |the )?{DURATION} timer(?: (?:called|named|for) {LABEL})?",
    ):
        m = re.fullmatch(pattern, text, re.I)
        if m:
            token = m["number"].lower()
            count = int(token) if token.isdecimal() else NUMBERS[token]
            if not 1 <= count <= 1440:
                raise ValueError("Choose a reminder between 1 and 1440 seconds, minutes or hours.")
            seconds = {"s": 1, "m": 60, "h": 3600}[m["unit"][0].lower()]
            return now + seconds * count, m["label"] or "Timer"

    text = re.sub(r" at (\d{1,2}(?::\d{2})? *(?:am|pm)?) (tomorrow|today)(?= to |$)",
                  r" \2 at \1", text, flags=re.I)
    for pattern in (rf"remind me {CLOCK} to {LABEL}", rf"remind me to {LABEL} {CLOCK}"):
        m = re.fullmatch(pattern, text, re.I)
        if not m:
            continue
        hour, minute = int(m["hour"]), int(m["minute"] or 0)
        period, day = (m["period"] or "").lower(), (m["day"] or "").lower()
        if minute > 59 or hour > 23 or (period and not 1 <= hour <= 12) or (
                not period and not m["minute"] and 1 <= hour <= 12):
            raise ValueError("Give a time like 6 PM or 18:00.")
        if period:
            hour = hour % 12 + (12 if period == "pm" else 0)
        due = datetime.fromtimestamp(now).replace(hour=hour, minute=minute, second=0, microsecond=0)
        if day == "today" and due.timestamp() <= now:
            raise ValueError("That time has passed today. Try tomorrow or a later time.")
        if day == "tomorrow" or due.timestamp() <= now:
            due += timedelta(days=1)
        if datetime.fromtimestamp(due.timestamp()) != due:
            raise ValueError("That local time does not exist on this date. Choose another time.")
        return due.timestamp(), m["label"]
    return None
