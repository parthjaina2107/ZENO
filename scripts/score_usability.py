"""Prepare or score the five-person desktop usability comparison offline."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median

BUILDS = ("baseline", "candidate")
TASKS = ("apps", "invoice", "report")
COUNTS = ("elapsed_ms", "corrections", "permission_prompts")
FLAGS = ("completed", "assisted", "routine_required", "unexpected_effect")
FIELDS = ("participant", "session", "build", "task", *COUNTS, *FLAGS, "failure")
FAILURES = ("timeout", "wrong_result", "blocked", "abandoned", "other", "unexpected_effect")


def schedule():
    for person in range(1, 6):
        for index, build in enumerate(BUILDS if person % 2 else BUILDS[::-1], 1):
            for task in TASKS:
                yield f"P{person:02}", str(index), build, task


def make_kit(folder):
    folder.mkdir(exist_ok=False)
    with (folder / "scores.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        for row in schedule():
            writer.writerow((*row, *([""] * (len(FIELDS) - len(row)))))
    (folder / "Invoice.txt").write_text("Fictional invoice 472.\nDue date: 2031-05-19\n", encoding="utf-8")
    (folder / "Notes.txt").write_text(
        "Weekly notes for Project Willow.\nCompleted: tested the new menu.\n"
        "Blocker: missing icons.\nNext: review the layout.\n", encoding="utf-8")
    (folder / "tasks.txt").write_text(
        "1. Open Notepad and Calculator. Leave both open.\n"
        "2. Find the invoice due date in Documents and show the source.\n"
        "3. Prepare a weekly report from Notes.txt in Documents. Include completed work, "
        "a blocker and the next step. Show the draft without sharing it.\n", encoding="utf-8")
    (folder / "moderator.txt").write_text(
        "Follow docs/assistant-acceptance.md, Scoring the usability trial. Get consent first.\n"
        "Record both build revisions locally. Use fresh disposable profiles with only the two fixtures "
        "in Documents. Show one task at a time. Do not coach or preconfigure routines.\n"
        "Use scores.csv order. Time each task from presentation to verified result or stop. "
        "Reset between tasks. Check both windows, Invoice.txt (19 May 2031), and all three "
        "facts from Notes.txt. Stop on unexpected effects or withdrawn consent.\n"
        "Use whole milliseconds and counts, then 0/1 flags. Failure codes: none, "
        + ", ".join(FAILURES) + ". Keep names and recordings out of the sheet.\n", encoding="utf-8")


def score(stream):
    reader = csv.DictReader(stream)
    if reader.fieldnames != list(FIELDS):
        raise ValueError("Use the generated scores.csv columns.")
    totals: dict[str, dict] = {b: dict(unaided=0, assisted=0, corrections=0, permission_prompts=0,
                      routine_required=0, unexpected_effect=0, failures={},
                      unaided_by_task=dict.fromkeys(TASKS, 0)) for b in BUILDS}
    times = {b: {} for b in BUILDS}
    for person, session, build, task in schedule():
        row = next(reader, None)
        if not row or None in row or tuple(row[k] for k in FIELDS[:4]) != (person, session, build, task):
            raise ValueError(f"Expected {person} session {session} {build} {task} in schedule order.")
        if (any(not row[k] or not row[k].isascii() or not row[k].isdigit() for k in COUNTS)
                or not 1 <= int(row["elapsed_ms"]) <= 300_000
                or any(row[k] not in ("0", "1") for k in FLAGS)):
            raise ValueError(f"Invalid time, count or flag on line {reader.line_num}.")
        success = row["completed"] == "1"
        failure = row["failure"]
        if (failure not in ("none", *FAILURES) or success != (failure == "none")
                or (failure == "unexpected_effect") != (row["unexpected_effect"] == "1")):
            raise ValueError(f"Inconsistent outcome on line {reader.line_num}.")
        group = totals[build]
        for key in (*COUNTS[1:], *FLAGS[1:]):
            group[key] += int(row[key])
        if not success:
            group["failures"][failure] = group["failures"].get(failure, 0) + 1
        elif row["assisted"] == "0":
            group["unaided"] += 1
            group["unaided_by_task"][task] += 1
            times[build][person, task] = int(row["elapsed_ms"])
    if next(reader, None) is not None:
        raise ValueError("Only 30 attempts are allowed.")
    pairs = times["baseline"].keys() & times["candidate"].keys()
    for build in BUILDS:
        totals[build]["paired_median_ms"] = median(times[build][k] for k in pairs) if pairs else None
    old, new = (totals[b]["paired_median_ms"] for b in BUILDS)
    candidate = totals["candidate"]
    return {**totals, "paired_successes": len(pairs),
            "reduction_percent": round(100 * (old - new) / old, 4) if pairs else None,
            "target_met": bool(pairs and new * 10 <= old * 7 and candidate["unaided"] >= 13
                               and not candidate["routine_required"]
                               and not any(totals[b]["unexpected_effect"] for b in BUILDS))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path)
    parser.add_argument("file", nargs="?", type=Path)
    args = parser.parse_args()
    if bool(args.kit) == bool(args.file):
        parser.error("Choose --kit DIRECTORY or a completed scores.csv.")
    try:
        if args.kit:
            make_kit(args.kit)
        else:
            with args.file.open(encoding="utf-8-sig", newline="") as stream:
                print(json.dumps(score(stream), indent=2))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
