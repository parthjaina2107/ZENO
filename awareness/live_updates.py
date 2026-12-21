"""Session-only subscriptions. Keep only the newest changed result per source."""
from dataclasses import dataclass
import asyncio
import re
from threading import Lock
import time

import app_access
from brain import live
from config import config


@dataclass
class Watch:
    query: str
    due: float = 0
    previous: str = ""
    pending: str = ""
    checked: float = 0


def fingerprint(message):
    # Timestamps change even if the observations don't.
    message = re.sub(r"\d{2} [A-Za-z]+ \d{2}:\d{2} local time, ", "", message)
    return re.sub(r"\. ESPN(?:cricinfo)?, (?:checked )?.+ UTC\.$", "", message)


class LiveUpdates:
    def __init__(self):
        self.lock = Lock()
        self.watches = {}

    def command(self, text):
        text = text.strip().rstrip(".!?")
        with self.lock:
            if text.lower() in ("list live updates", "show live watches"):
                names = [w.query for key, w in self.watches.items() if app_access.allowed(key)]
                return "Watching " + " and ".join(names) + "." if names else "No live updates active."
            stop = re.fullmatch(r"stop (weather|sports|live) updates", text, re.I)
            if stop:
                key = stop[1].lower()
                if key == "live":
                    self.watches.clear()
                else:
                    self.watches.pop(key, None)
                return f"Stopped {key} updates."
            start = re.fullmatch(r"(?:watch|follow) (.+)", text, re.I)
            if not start:
                return None
            request = live.request(start[1])
            if request is None:
                return None
            key, args = request
            if not app_access.allowed(key):
                return app_access.denial(key)
            if not args[0] or args[0] == "unsupported_date" or (key == "weather" and (len(args) < 3 or args[2])):
                return "Choose current weather in a city or one scoreboard, like “watch NBA scores”."
            self.watches[key] = Watch(start[1])
            minutes = 15 if key == "weather" else 3
            note = "" if config.PROACTIVE_DESKTOP else " Enable proactive desktop updates for automatic desktop alerts."
            return (f"Watching {start[1]} about every {minutes} minutes until you quit. "
                    f"Say “stop {key} updates” to cancel.{note}")

    def poll(self, stopping):
        """Run on the awareness worker. Never hold a lock during a network request."""
        with self.lock:
            entries = list(self.watches.items())
        for feature, watch in entries:
            if stopping.is_set():
                return
            with self.lock:
                if self.watches.get(feature) is not watch:
                    continue
                if not app_access.allowed(feature):
                    del self.watches[feature]
                    continue
                if watch.due > time.monotonic():
                    continue
                watch.due = time.monotonic() + (900 if feature == "weather" else 180)
            message = asyncio.run(live.lookup(watch.query))
            with self.lock:
                if (stopping.is_set() or self.watches.get(feature) is not watch
                        or not app_access.allowed(feature) or not message):
                    continue
                watch.checked = time.monotonic()
                key = fingerprint(message)
                if key != watch.previous:
                    watch.pending = message
                    watch.previous = key
                elif watch.pending:
                    watch.pending = message

    def take(self):
        with self.lock:
            for feature, watch in list(self.watches.items()):
                if not app_access.allowed(feature):
                    del self.watches[feature]
                elif watch.pending and time.monotonic() - watch.checked <= (1800 if feature == "weather" else 360):
                    message, watch.pending = watch.pending, ""
                    return message
        return None
