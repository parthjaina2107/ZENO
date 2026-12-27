"""Bounded, on-demand desktop search. No index or result cache."""
from datetime import date
from io import BytesIO
from pathlib import Path
import stat

import app_access
from .file_ops import FileOps, _verified_read_handle

LIMIT = 4 * 1024 * 1024


def permitted(ops, path):
    info = path.lstat()
    if path.is_symlink() or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    ok, resolved, _ = ops._resolve_and_validate_path(str(path))
    return ok and resolved == path


def passages(path, budget):
    if path.suffix.lower() not in {".txt", ".md", ".csv", ".pdf"}:
        return
    with path.open("rb") as stream:
        if not _verified_read_handle(stream, path):
            raise PermissionError("Could not verify the opened document.")
        raw = stream.read(min(LIMIT, budget[0]) + 1)
    budget[0] -= len(raw)
    if len(raw) > LIMIT or budget[0] < 0:
        raise ValueError
    if path.suffix.lower() != ".pdf":
        yield None, raw.decode("utf-8-sig")
        return
    from pypdf import PdfReader
    reader = PdfReader(BytesIO(raw), strict=True)
    if reader.is_encrypted:
        raise ValueError
    for index, page in enumerate(reader.pages):
        if index >= 20:
            raise ValueError
        yield index + 1, page.extract_text()


def file_revision(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def search(folder, query, since="", until="", active=lambda: True, *, capture=False):
    ops = FileOps()
    root = Path(folder)
    needle = " ".join(query.split()).lower()
    start = date.fromisoformat(since) if since else date.min
    end = date.fromisoformat(until) if until else date.max
    if start > end or not (needle or since or until) or len(needle) > 160:
        raise ValueError("Enter a phrase or valid date range.")
    if not app_access.allowed("files") or not permitted(ops, root) or not root.is_dir():
        raise PermissionError
    pending, hits, budget = [root], [], [32 * 1024 * 1024]
    visited = skipped = 0
    while pending:
        directory = pending.pop()
        try:
            if not active() or not permitted(ops, directory):
                continue
            for path in directory.iterdir():
                if not active() or not app_access.allowed("files"):
                    return {}
                visited += 1
                if visited > 1500 or len(hits) >= 40 or budget[0] <= 0:
                    return dict(rows=hits, partial=True, skipped=skipped)
                try:
                    if not permitted(ops, path):
                        continue
                    if path.is_dir():
                        pending.append(path)
                        continue
                    before = file_revision(path)
                    modified = date.fromtimestamp(path.stat().st_mtime)
                    if not path.is_file() or not start <= modified <= end:
                        continue
                    hit: dict = dict(path=str(path), modified=modified.isoformat(), excerpt="")
                    if needle:
                        try:
                            for page, body in passages(path, budget):
                                if not active():
                                    return {}
                                body = " ".join(body.split())
                                pos = body.lower().find(needle)
                                if pos >= 0:
                                    hit.update(page=page, excerpt=body[max(0, pos-70):pos+len(needle)+90])
                                    break
                        except Exception:
                            # A corrupt or unreadable document can still match by name.
                            skipped += 1
                    if hit["excerpt"] or needle in path.name.lower():
                        if capture and path.suffix.lower() in {".txt", ".md"}:
                            if before != file_revision(path):
                                skipped += 1
                                continue
                            hit["_revision"] = before
                        hits.append(hit)
                except OSError:
                    skipped += 1
        except OSError:
            skipped += 1
    return dict(rows=hits, partial=budget[0] <= 0, skipped=skipped)
