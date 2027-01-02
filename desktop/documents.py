"""Local document commands. File contents are data, never executable requests."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
import re
from uuid import uuid4

import app_access
from brain.everyday import normalize_numbers
from executor.passage_search import FileOps, LIMIT, file_revision, passages, permitted, search


@dataclass(frozen=True)
class Invoice:
    path: Path
    revision: tuple
    due: date
    citation: str


@dataclass(frozen=True)
class Choices:
    root: Path
    files: tuple


@dataclass(frozen=True)
class SearchContext:
    folder: str
    files: tuple = ()
    query: str = "invoice"


@dataclass(frozen=True)
class Lookup:
    folder: str = ""
    query: str = ""
    newest: bool = False
    reminder: time | None = None
    days_before: int = 0
    clarify_time: bool = False
    source: Invoice | None = None
    selection: tuple = ()
    summary: tuple[Path, tuple, str] | None = None
    error: str = ""


def parse_lookup(text, source):
    text = text.replace("’", "'")
    if choice := re.fullmatch(r"(?:summari[sz]e|give me a summary of) (?:search )?result (?:number )?(\d{1,2}|one|two|three|four|five)", text):
        words: list[str] = list("zero one two three four five".split())
        index = int(choice[1]) if choice[1].isdigit() else words.index(choice[1])
        if not isinstance(source, SearchContext) or not 1 <= index <= len(source.files):
            return Lookup(error="Search again and choose one of the displayed result numbers.")
        path, expected = source.files[index-1]
        if not expected:
            return Lookup(error="Choose a TXT or Markdown result for a local summary.")
        return Lookup(summary=(path, expected, source.query))
    if re.fullmatch(r"(?:when(?: is|'s) (?:that|the same) invoice due(?: again)?|"
                    r"(?:show|tell) me (?:that|the same) invoice's due date(?: again)?)", text):
        if isinstance(source, Invoice):
            return Lookup(selection=(source.path.parent, source.path, source.revision))
        return Lookup()
    if isinstance(source, SearchContext):
        if source.query == "invoice" and re.fullmatch(r"(?:when(?: is|'s) (?:the )?(?:latest|newest)(?: invoice| one)? due|"
                        r"what(?: is|'s) the (?:latest|newest) (?:one|invoice)'s due date|"
                        r"what(?: is|'s) the due date (?:on|for|of) the (?:latest|newest)(?: invoice| one)?)", text):
            return Lookup(source.folder, "invoice", newest=True)
        source = None
    if isinstance(source, Choices):
        choice = re.fullmatch(r"(?:(?:use|choose) )?(?:number )?([1-5]|one|two|three|four|five)", text)
        if choice:
            words: list[str] = list("one two three four five".split())
            index = int(choice[1]) if choice[1].isdigit() else words.index(choice[1]) + 1
            if index <= len(source.files):
                return Lookup(selection=(source.root, *source.files[index-1]))
        source = None
    folder = r"(?:(?:my|the) )?(documents|desktop|downloads)(?: folder)?"
    verb = r"(?:contain|mention)(?:ed)?"
    content = rf"(?:containing|mentioning|that {verb}|with the phrase)"

    def search_for(root, phrase):
        query = re.sub(r"^the (?:words?|phrase) ", "", phrase.strip())
        if query in {"something", "anything", "it", "that", "the words", "the phrase"}:
            return Lookup(error="Which phrase should I search for?")
        query = query.strip(' "“”')
        if query:
            return Lookup(root, query)

    if match := re.fullmatch(r"(?:(?:find|search for|look for|show me) files " + content +
                             r"|which files " + verb + r") (.{1,160}) (?:in|on) " + folder, text):
        return search_for(match[2], match[1])
    for pattern in (r"(?:search|look in) " + folder + r" for files " + content + " ",
                    r"(?:in|on) " + folder + r",? which files " + verb + " ",
                    r"(?:find|show me|look for) files (?:in|on) " + folder + " " + content + " ",
                    r"which files (?:in|on) " + folder + " " + verb + " "):
        if match := re.fullmatch(pattern + r"(.{1,160})", text):
            return search_for(match[1], match[2])
    text = text.replace("most recent invoice", "latest invoice")
    if match := re.fullmatch(
            r"(?:find|show me) (?:the |my )?(?:latest|newest) invoice (?:in|on) " + folder +
            r" and (?:tell me|show me) (?:when it(?:'s| is) due|(?:its |the )?due date)", text):
        return Lookup(match[1], "invoice", newest=True)
    if match := re.fullmatch(
            r"(?:when(?: is|'s) (?:the |my )?(?:latest|newest) invoice due|"
            r"when do i (?:need|have) to pay (?:the |my )?(?:latest|newest) invoice|"
            r"(?:what's|what is|show me|tell me|find) (?:the )?due date (?:of|for|on) (?:the |my )?(?:latest|newest) invoice)"
            r" (?:in|on) " + folder, text):
        return Lookup(match[1], "invoice", newest=True)
    if text.startswith("remind me "):
        phrase = normalize_numbers(text)
        if re.match(r"remind me (?:on (?:the |its )?due date|(?:the|a|\d+) days? before)\b", phrase):
            match = re.fullmatch(
                r"remind me (on (?:the |its )?due date|(?:(?:the|a|1) day|([2-7]) days) before"
                r"(?: it(?:'s| is) due| the due date)?)"
                r" at (0?[1-9]|1[0-2])(?::([0-5]\d))? *(a\.?m|p\.?m|in the morning|in the afternoon|in the evening)",
                phrase)
            if not match or (match[3] == "12" and match[5] == "in the evening"):
                return Lookup(clarify_time=True, source=source)
            days = 0 if match[1].startswith("on ") else int(match[2] or 1)
            pm = match[5].startswith("p") or match[5] in {"in the afternoon", "in the evening"}
            clock = time(int(match[3]) % 12 + (12 if pm else 0), int(match[4] or 0))
            return Lookup(reminder=clock, days_before=days, source=source)


def revision(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size


DATE_TEXT = (r"(\d{4}-\d{2}-\d{2}|\d{1,2} [a-z]{3,9} \d{4}|[a-z]{3,9} \d{1,2},? \d{4}"
             r"|\d{1,4}[./-]\d{1,2}[./-]\d{1,4})\b")
DUE_LABEL = re.compile(r"\b(?:due date|payment due|due)\b(?:\s{1,8}on)?(?:\s{0,8}[:\-])?\s{0,16}" + DATE_TEXT, re.I)
NEXT_DATE = re.compile(r"\s*(?:,?\s*(?:or|and|to|through|until)|[,/&–—-])\s*" + DATE_TEXT, re.I)


def read_invoice(path, control):
    if not app_access.allowed("files") or not permitted(FileOps(), path):
        raise PermissionError
    before = revision(path)
    found = {}
    for page, body in passages(path, [LIMIT]):
        control.check()
        for match in DUE_LABEL.finditer(body):
            control.check()
            if re.search(r"\b(?:not|no longer|previous|original)\s+$", body[max(0, match.start()-24):match.start()], re.I):
                return None
            current = match
            while current:
                control.check()
                for fmt in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y"):
                    try:
                        due = datetime.strptime(current[1].replace(",", ""), fmt).date()
                        break
                    except ValueError:
                        continue
                else:
                    return None
                if found and due not in found:
                    return None
                if not found:
                    location = f"page {page}" if page else f"line {body.count(chr(10), 0, match.start()) + 1}"
                    found[due] = location + ' — “' + ' '.join(match[0].split()) + '”'
                current = NEXT_DATE.match(body, current.end())
    if before != revision(path) or not app_access.allowed("files"):
        raise PermissionError
    if len(found) != 1:
        return None
    due, citation = found.popitem()
    return Invoice(path, before, due, citation)


def save_reminder(source, control, awareness, days_before, clock):
    if not source:
        return "Which invoice? Ask when the latest invoice is due in Documents first."
    if not awareness:
        return "Enable local reminders before setting this alert."
    if read_invoice(source.path, control) != source:
        return "The invoice changed. Please check the due date again."
    local = datetime.combine(source.due - timedelta(days=days_before), clock)
    if local <= datetime.now() or local.replace(fold=1).timestamp() != local.timestamp():
        return "That local time has passed or is ambiguous. Check the invoice again and choose another time."
    stamp = local.timestamp()
    when = {0: "today", 1: "tomorrow"}.get(days_before, f"in {days_before} days")
    label = f"Invoice due {when} — {source.path.name}"
    key = f"{source.revision[0]}-{source.revision[1]}"
    with awareness.lock, awareness.store.edit_reminders() as (_, items):
        control.check()
        if not app_access.allowed("files") or revision(source.path) != source.revision:
            raise PermissionError
        if local <= datetime.now() or datetime.fromtimestamp(stamp) != local:
            return "That local reminder time has passed or is unavailable. What time would you prefer?"
        exists = any(item["due"] == stamp and item.get("invoice") == key for item in items)
        if not exists:
            items.append(dict(id=uuid4().hex, due=stamp, text=label, invoice=key))
    status = "Already set" if exists else "Reminder set"
    minutes = f":{clock.minute:02d}" if clock.minute else ""
    shown = f"{clock.hour % 12 or 12}{minutes} {'PM' if clock.hour >= 12 else 'AM'}"
    return f"{status} for {local:%Y-%m-%d} at {shown} local time for {source.path.name}. Keep ZENO running."


def selected_invoice(root, path, info, control):
    if not permitted(FileOps(), path) or revision(path) != info:
        return f"I couldn't verify the original file {path.name}. Please search again.", None
    invoice = read_invoice(path, control)
    if not invoice or invoice.revision != info:
        return f"I couldn't verify one due date in {path.name}. Can you check the document?", None
    return f"Due {invoice.due}. {path.relative_to(root)}, {invoice.citation}", invoice


def summary_lines(path, expected, query, control):
    """Extract matching lines and nearby context from just the selected text file."""
    if not permitted(FileOps(), path) or file_revision(path) != expected:
        return "This result changed. Please search again."
    _, text = next(passages(path, [LIMIT]))
    control.check()
    if not app_access.allowed("files") or file_revision(path) != expected:
        raise PermissionError
    needle = " ".join(query.split()).casefold()
    lines = text.splitlines()
    chosen = []
    for number, line in enumerate(lines, 1):
        control.check()
        clean = " ".join(line.split())
        if not clean:
            continue
        pos = clean.casefold().find(needle)
        if pos < 0 and needle not in path.name.casefold():
            continue
        start = max(0, pos - 45)
        excerpt = ("…" if start else "") + clean[start:start+230] + ("…" if len(clean) > start+230 else "")
        chosen.append(f"Line {number} — “{excerpt}”")
        if len(chosen) == 3:
            break
    if not app_access.allowed("files") or file_revision(path) != expected:
        raise PermissionError
    if not chosen:
        return "No matching text lines found in that result."
    return f"{path.name} · Selected passages\n" + "\n".join(chosen)


def lookup_document(request, control, awareness):
    control.check()
    if not app_access.allowed("files"):
        return "Enable Files and folders in App access first.", None
    try:
        if request.error:
            return request.error, None
        if request.summary:
            selected, expected, phrase = request.summary
            return summary_lines(selected, expected, phrase, control), None
        if request.clarify_time:
            return ("Use the due date or one to seven days before, with AM or PM. "
                    "Try Remind me two days before at 4:30 PM."), request.source
        if request.reminder is not None:
            return save_reminder(request.source, control, awareness, request.days_before, request.reminder), None
        if request.selection:
            folder, selected, info = request.selection
            return selected_invoice(folder, selected, info, control)
        if not request.folder:
            return "Which invoice? Ask when the newest invoice is due in Documents first.", None
        ok, root, _ = FileOps()._resolve_and_validate_path(request.folder)
        if not ok or root is None:
            raise PermissionError
        result = search(root, request.query, active=lambda: not control.cancelled.is_set(), capture=True)
        control.check()
        if not result or not app_access.allowed("files"):
            raise PermissionError
        incomplete = result["partial"] or result["skipped"]
        rows = result["rows"]
        if not request.newest:
            files = tuple((Path(row["path"]), row.get("_revision")) for row in rows[:5])
            names = [f"{index}. {path.relative_to(root)}" for index, (path, _) in enumerate(files, 1)]
            prefix = "Incomplete search. " if incomplete else ""
            message = f"Found {len(rows)} in {request.folder.title()}."
            context = SearchContext(request.folder, files, request.query) if rows else None
            return prefix + message + (" " + ", ".join(names) if names else ""), context
        if incomplete:
            return "Search incomplete. I can't verify which invoice is newest. Please check Assist.", None
        if not rows:
            return "No matching invoice found. Try another folder in Assist.", None
        candidates = [(Path(row["path"]), revision(Path(row["path"]))) for row in rows]
        newest = max(info[2] for _, info in candidates)
        winners = [(path, info) for path, info in candidates if info[2] == newest]
        if len(winners) > 5:
            return "More than five invoices share the newest timestamp. Review the files in Assist.", None
        if len(winners) > 1:
            options = ", ".join(f"{i}. {p.relative_to(root)}" for i, (p, _) in enumerate(winners, 1))
            return f"Same modification time. Which number? {options}", Choices(root, tuple(winners))
        return selected_invoice(root, *winners[0], control)
    except Exception:
        control.check()
        return "I couldn't verify the file or reminder. Check access and your reminder list before retrying.", None
