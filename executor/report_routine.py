"""Reviewed report writes. Only fingerprints and verification state survive a run."""
from dataclasses import dataclass
from hashlib import sha256
import re

import app_access
from executor.desktop_data import database
from executor.file_ops import FileOps, _verified_read_handle
from user_paths import user_folder


@dataclass(frozen=True)
class Report:
    path: str
    text: str
    sources: tuple = ()
    notes: tuple = ()


def prepare(label, done, next_steps, sources=(), notes=()):
    if not app_access.allowed("files"):
        raise ValueError(app_access.denial("files"))
    if not isinstance(label, str) or not re.fullmatch(r"[\w][\w -]{0,59}", label):
        raise ValueError("Use a short week or project name with letters, digits, spaces or hyphens.")
    if not all(isinstance(v, str) and v.strip() and len(v) <= 4000 and "\0" not in v
               for v in (done, next_steps)):
        raise ValueError("Complete both report sections, up to 4,000 characters each.")
    path = user_folder("documents") / f"Weekly report - {label}.txt"
    ok, target, _ = FileOps()._resolve_and_validate_path(str(path))
    if not ok or target != path:
        raise ValueError("Choose an accessible Documents location without links.")
    text = f"Weekly report — {label}\n\nHighlights\n{done.strip()}\n\nNext steps\n{next_steps.strip()}\n"
    if notes:
        sections = [set(line.strip() for line in value.splitlines()) for value in (done, next_steps)]
        citations = []
        for note in notes:
            numbers = [str(num) for num, line, todo in note.lines if line in sections[int(todo)]]
            if numbers:
                citations.append(f"{note.path.name} — lines " + ", ".join(numbers))
        if citations:
            text += "\nSources for unchanged lines\n" + "\n".join(citations) + "\n"
    if sources:
        text += "\nProduct comparison\n" + "\n".join(item.summary for item in sources) + "\n"
    return Report(str(target), text, sources, notes)


def publish(report, cancelled):
    def check():
        if cancelled.is_set():
            raise ValueError("Stopped. Check Documents before retrying the same report.")
        if not app_access.allowed("files"):
            raise ValueError(app_access.denial("files"))

    check()
    if report.sources:
        from .product_pages import compare
        if compare([item.url for item in report.sources], cancelled) != report.sources:
            raise ValueError("Product page changed. Compare the pages again before saving.")
        check()
    ops = FileOps()
    valid, target, _ = ops._resolve_and_validate_path(report.path)
    if not valid or target is None or str(target) != report.path:
        raise ValueError("Destination changed. Review the report again.")
    raw = report.text.encode("utf-8")
    digest = sha256(raw).hexdigest()
    key = sha256(str(target).casefold().encode("utf-8")).hexdigest()
    if report.notes:
        from .report_notes import read_notes
        current, _, _ = read_notes([note.path for note in report.notes], cancelled)
        if current != report.notes:
            raise ValueError("Notes changed. Clear the form and select the notes again.")
        check()
    with database() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS report_runs
                   (destination TEXT PRIMARY KEY, digest TEXT NOT NULL, verified INTEGER NOT NULL)""")
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT digest, verified FROM report_runs WHERE destination=?", (key,)).fetchone()
        if not row:
            if target.exists():
                raise ValueError("A file already exists. Choose a different report name.")
            db.execute("INSERT INTO report_runs VALUES (?, ?, 0)", (key, digest))
        elif row["digest"] != digest or (row["verified"] and not target.exists()):
            raise ValueError("Previous report changed or is missing. Choose another name.")
    check()
    if report.notes:
        from .passage_search import file_revision, permitted
        if any(not permitted(ops, note.path) or file_revision(note.path) != note.revision for note in report.notes):
            raise ValueError("Notes changed. Review the source before saving.")
        check()
    if not target.exists():
        result = ops.file_create(report.path, report.text)
        if not result.success or not isinstance(result.output, dict) or result.output.get("verified") is not True:
            raise ValueError("Write outcome uncertain. Inspect Documents before retrying.")
    check()
    with target.open("rb") as stream:
        if not _verified_read_handle(stream, target) or stream.read(len(raw)+1) != raw:
            raise ValueError("File verification failed. Inspect the file before continuing.")
    check()
    with database() as db:
        db.execute("UPDATE report_runs SET verified=1 WHERE destination=? AND digest=?", (key, digest))
    check()
    return dict(path=report.path, draft=report.text)
