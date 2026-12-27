"""Extract editable suggestions from an explicit desktop file selection."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re

import app_access
from .file_ops import FileOps, _verified_read_handle
from .passage_search import file_revision, permitted


@dataclass(frozen=True)
class Note:
    path: Path
    digest: str
    revision: tuple
    lines: tuple


def read_result(record, cancelled):
    path, expected = record
    if not app_access.allowed("files") or cancelled.is_set():
        raise ValueError("Stopped or file access changed.")
    if not permitted(FileOps(), path) or file_revision(path) != expected:
        raise ValueError("The selected result changed. Search again.")
    notes, done, todo = read_notes([path], cancelled)
    if notes[0].revision != expected:
        raise ValueError("The selected result changed. Search again.")
    return notes, done, todo


def read_notes(paths, cancelled):
    if not 1 <= len(paths) <= 5:
        raise ValueError("Choose one to five text or Markdown notes.")
    ops = FileOps()
    notes, done, todo = [], [], []
    for path in dict.fromkeys(map(Path, paths)):
        if cancelled.is_set():
            raise ValueError("Stopped.")
        if not app_access.allowed("files"):
            raise ValueError(app_access.denial("files"))
        try:
            if path.suffix.lower() not in {".md", ".txt"} or not permitted(ops, path):
                raise PermissionError
            before = file_revision(path)
            with path.open("rb") as stream:
                if not _verified_read_handle(stream, path):
                    raise PermissionError
                raw = stream.read(131073)
            if len(raw) > 131072 or b"\0" in raw:
                raise ValueError("Choose UTF-8 notes up to 128 KB each.")
            text = raw.decode("utf-8-sig")
        except (OSError, UnicodeError) as exc:
            raise ValueError("Choose accessible UTF-8 text or Markdown notes again.") from exc
        if before != file_revision(path):
            raise ValueError("Notes changed during import. Select the notes again.")
        lines = []
        section = done
        for number, line in enumerate(text.splitlines(), 1):
            line = line.strip().lstrip("#-* ").strip()
            if not line:
                continue
            marker = re.match(r"^(done|completed|highlights?|next(?: steps?)?|todo|to do)(?:\s*:\s*|$)", line, re.I)
            if marker:
                section = todo if marker[1].lower().startswith(("next", "to")) else done
                line = line[marker.end():].strip()
            checkbox = re.match(r"^\[([xX ])\]\s*", line)
            target = section
            if checkbox:
                target = todo if checkbox[1] == " " else done
                line = line[checkbox.end():].strip()
            if line and line not in target:
                target.append(line)
                lines.append((number, line, target is todo))
                if len(target) > 100:
                    raise ValueError("Select shorter notes with at most 100 lines per section.")
        notes.append(Note(path, sha256(raw).hexdigest(), before, tuple(lines)))
    if not app_access.allowed("files") or cancelled.is_set():
        raise ValueError("Stopped or file access changed.")
    sections = ["\n".join(items) for items in (done, todo)]
    if any(len(section) > 4000 for section in sections):
        raise ValueError("Select shorter notes with up to 4,000 characters per section.")
    return tuple(notes), *sections
