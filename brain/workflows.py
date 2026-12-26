"""Compile complete everyday requests into the existing validated desktop tools.

Only resolve references within this request. Unknown destinations, unrecognized
clauses and constraints must never silently execute a recognized prefix.
"""
import re

from .folder_intent import folder_name, folder_request
from .nlu import KNOWN_WEBSITES, excludes_execution

LOCATION = r"(?:(?:in|on) (?:my |the )?(desktop|documents|downloads)|there)"
TITLE = r'("[^"\n]+"|[\w][\w .-]{0,100}?)'
SEP = re.compile(r",?\s+(?:and then|then|and)\s+(?=(?:please )?(?:open|launch|start|check|show|tell|set|turn|mute|unmute|pause|resume|search|look up|create|make|save|take|copy|back up|write|type|run|close|send|delete|restart|shutdown|shut down|email)\b)", re.I)
LIST = re.compile(r"\s*,\s*(?:and\s+)?|\s+and\s+", re.I)
METRICS = {
    "battery": "battery", "charge": "battery", "battery life": "battery", "battery status": "battery",
    "battery level": "battery", "battery percentage": "battery", "cpu": "cpu", "cpu usage": "cpu",
    "processor usage": "cpu", "ram": "ram", "ram usage": "ram", "memory usage": "ram",
    "memory": "ram", "disk space": "disk", "disk": "disk", "storage": "disk", "storage space": "disk",
    "free space": "disk", "ip": "ip", "ip address": "ip", "time": "time", "current time": "time",
}
MEDIA = {
    "pause the music": "pause", "pause the song": "pause", "pause music": "pause",
    "play music": "play", "resume music": "play", "resume the music": "play", "stop music": "stop",
    "next track": "next", "next song": "next", "skip this song": "next", "skip to the next track": "next",
    "skip this track": "next", "skip song": "next", "previous track": "previous", "previous song": "previous",
}


def step(action, **parameters):
    return {"action": action, "parameters": parameters, "risk_level": "low"}


def controls(part, *, prefer_apps=False):
    from executor.system_ops import APP_EXECUTABLE_MAP
    text = part.lower().rstrip(" .?!")
    text = re.sub(r",? please$", "", text)
    m = re.fullmatch(r"(?:open(?: up)?|launch|start|pull up|bring up|go to|visit) (.+)", text)
    if m:
        steps = []
        for name in LIST.split(m[1].replace(" & ", " and ")):
            name = re.sub(r"^(?:the |windows )+", "", name)
            name = re.sub(r"^(note ?pad|calculator) app$", r"\1", name)
            name = {"note pad": "notepad"}.get(name, name)
            name = {"vs code": "vscode", "visual studio code": "vscode",
                    "google maps": "maps", "google drive": "drive", "google docs": "docs"}.get(name, name)
            if name in KNOWN_WEBSITES and not (prefer_apps and name in APP_EXECUTABLE_MAP):
                steps.append(step("open_url", url=KNOWN_WEBSITES[name]))
            elif name in APP_EXECUTABLE_MAP:
                steps.append(step("open_app", app_name=name))
            else:
                return None
        return steps
    if re.fullmatch(r"(?:(?:give me|show me|run) (?:a |my )?)?(?:system report|system status|pc health check|system overview)", text):
        return [step("system_info", type=t) for t in ("battery", "cpu", "ram", "disk")]
    if text in ("what time is it", "tell me the time", "what's the time now", "what is the time now"):
        return [step("system_info", type="time")]
    m = re.fullmatch(r"(?:check|get|show(?: me)?|tell me|what is|what's|how much) (.+?)(?: do i have left| do i have| is left| remaining| left)?", text)
    if m:
        kinds = [METRICS.get(re.sub(r"^(?:my|the|current) ", "", name)) for name in LIST.split(m[1])]
        if all(kinds):
            return [step("system_info", type=t) for t in kinds]
    from .everyday import normalize_numbers
    m = re.fullmatch(r"(?:set |change |turn )?(?:my |the )?(?:volume|sound) (?:(?:up |down )?to )?(\d{1,3})(?: percent|%)?", normalize_numbers(text))
    if m:
        return [step("volume_set", level=int(m[1]))]
    if text in MEDIA:
        return [step("media_control", command=MEDIA[text])]
    if re.fullmatch(r"(?:un)?mute(?: (?:the |my )?(?:sound|audio|volume|speakers))?", text):
        return [step("volume_mute", muted=text.startswith("mute"))]
    if re.fullmatch(r"(?:take|capture|grab) (?:a )?(?:screenshot|screen shot)", text):
        return [step("screenshot")]
    return None


def file_steps(part, context):
    # Split the label and content before handling location aliases. Never treat
    # the contents of a note as another command.
    m = re.fullmatch(rf"(?:make|create|save|write|take) (?:a |an )?(note|checklist|shopping list|to-do list|list) (?:called |named )?{TITLE}(?: ({LOCATION}))? (?:saying|containing|with|that says) (.+)", part, re.I | re.S)
    if m:
        kind, raw, where, location, content = m.groups()
        name = folder_name(raw)
        if not name or re.search(r"\b(?:in|on|there|then)\b", name, re.I):
            return None
        if not name.lower().endswith((".txt", ".md")):
            name += ".txt"
        root = (location.title() if location else context.get("folder")) if where else "Documents"
        if not root:
            return None
        if len(content) >= 2 and content[0] == content[-1] and content[0] in "\"'":
            content = content[1:-1]
        if kind.lower() != "note":
            items = LIST.split(content.rstrip(".!?"))
            if not all(items):
                return None
            content = "\n".join("[ ] " + item.strip() for item in items)
        context["file"] = root + "/" + name
        return [step("file_create", path=context["file"], content=content)]
    m = re.fullmatch(r"(?:copy|back up) (?:it|the note|the file|that note) to (?:my )?(desktop|documents|downloads)[.!?]?", part, re.I)
    if m and context.get("file"):
        source = context["file"]
        dest = m[1].title() + "/" + source.rsplit("/", 1)[-1]
        if source != dest:
            return [step("file_copy", source=source, destination=dest)]
        return None

    text = part.rstrip(" .?!")
    m = re.fullmatch(rf"(?:set up|create|make|start) (?:a |the )?(?:new )?project (?:called |named )?{TITLE}(?: (?:in|on) (?:my |the )?(desktop|documents|downloads))?", text, re.I)
    if m:
        name = folder_name(m[1])
        if not name or re.search(r"\b(?:in|on|then|with|and|using|for|to)\b", name, re.I):
            return None
        root = (m[2] or "Documents").title() + "/" + name
        children = ["Notes", "Resources", "Deliverables"]
    else:
        parts = re.split(r" with (?:the )?(?:subfolders called|subfolders|folders) ", text, maxsplit=1, flags=re.I)
        folder = folder_request(parts[0])
        if not folder or not folder["name"]:
            return None
        root = folder["location"] + "/" + folder["name"]
        children = [folder_name(n) or "" for n in LIST.split(parts[1])] if len(parts) == 2 else []
        if not all(children) or len({c.casefold() for c in children}) != len(children):
            return None
    context["folder"] = root
    return [step("folder_create", path=p) for p in [root] + [root + "/" + c for c in children]]


def clauses(text):
    quoted = [(m.start(), m.end()) for m in re.finditer(r'"[^"\n]*"', text)]
    start = 0
    for m in SEP.finditer(text):
        if any(a <= m.start() < b for a, b in quoted):
            continue
        prefix = text[start:m.start()]
        if re.match(r"^(?:search|google|look up|type|run command|terminal)\b", prefix, re.I):
            break
        # Only an explicitly closed quotation can end dictation.
        if re.search(r"\b(?:note|checklist|list)\b.*\b(?:saying|containing|with|that says)\b", prefix, re.I):
            if not prefix.endswith('"'):
                break
        yield prefix
        start = m.end()
    yield text[start:]


def compile_request(text):
    if len(text) > 4096 or text.count('"') % 2 or excludes_execution(text):
        return None
    context, steps = {}, []
    parts = list(clauses(text))
    for part in parts:
        value = re.sub(r"^please ", "", part.strip(), flags=re.I)
        if excludes_execution(value):
            return None
        # Preserve the established single-folder clarification and mail routes.
        if len(parts) == 1 and folder_request(value):
            return None
        actions = controls(value) or file_steps(value, context)
        if not actions and steps:
            search = re.fullmatch(r"(?:search|google|look up) (?:for )?(.+)", value, re.I)
            if search:
                actions = [step("web_search", query=search[1])]
        if not actions:
            return None
        steps.extend(actions)
    return {"understood": True, **(steps[0] if len(steps) == 1 else step("multi_step", steps=steps))}
