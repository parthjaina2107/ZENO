import csv
from io import StringIO

import pytest

from scripts.score_usability import FIELDS, make_kit, schedule, score


def data() -> list[dict[str, str]]:
    return [dict(zip(FIELDS, (*key, "1000" if key[2] == "baseline" else "700",
                              "2", "1", "1", "0", "0", "0", "none"), strict=True))
            for key in schedule()]


def report(rows):
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    buf.seek(0)
    return score(buf)


def test_kit(tmp_path):
    folder = tmp_path / "trial"
    make_kit(folder)
    with (folder / "scores.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 30
    assert [r["build"] for r in rows[::6]] == ["baseline", "candidate"] * 2 + ["baseline"]
    assert "2031-05-19" in (folder / "Invoice.txt").read_text()
    assert "missing icons" in (folder / "Notes.txt").read_text()
    with pytest.raises(ValueError):
        report(rows)
    with pytest.raises(FileExistsError):
        make_kit(folder)


def test_threshold_and_paired_timings():
    rows = data()
    rows[3].update(assisted="1")
    rows[4].update(completed="0", failure="blocked")
    rows[0].update(elapsed_ms="1")
    rows[1].update(elapsed_ms="1")
    result = report(rows)
    assert result["target_met"] and result["paired_successes"] == 13
    assert result["reduction_percent"] == 30
    assert result["candidate"]["failures"] == {"blocked": 1}
    assert result["candidate"]["corrections"] == 30
    assert result["candidate"]["permission_prompts"] == 15
    assert result["candidate"]["unaided_by_task"] == {"apps": 4, "invoice": 4, "report": 5}
    rows[5].update(assisted="1")
    assert not report(rows)["target_met"]


def test_no_matched_successes():
    rows = data()
    for row in rows:
        if row["build"] == "baseline":
            row.update(assisted="1")
    result = report(rows)
    assert result["reduction_percent"] is None and not result["target_met"]


@pytest.mark.parametrize("changes", [dict(routine_required="1"), dict(elapsed_ms="701"),
                                    dict(completed="0", failure="unexpected_effect", unexpected_effect="1")])
def test_failed_gate(changes):
    rows = data()
    for row in rows:
        if row["build"] == "candidate":
            row.update(changes)
    assert not report(rows)["target_met"]


@pytest.mark.parametrize("change", [dict(session="2"), dict(participant="P02"), dict(task="report"),
                                    dict(elapsed_ms="0"), dict(elapsed_ms="300001"), dict(assisted="yes"),
                                    dict(failure="blocked"), dict(corrections="-1"), dict(unexpected_effect="1")])
def test_invalid_rows(change):
    rows = data()
    rows[0].update(change)
    with pytest.raises(ValueError):
        report(rows)
    with pytest.raises(ValueError):
        report(data()[:-1])
    with pytest.raises(ValueError):
        report(data() + data()[:1])
