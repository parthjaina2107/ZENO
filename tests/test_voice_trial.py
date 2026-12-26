import csv
from io import StringIO

import pytest

from scripts.score_voice_trial import CHECKS, FIELDS, score, template


def trial():
    stream = StringIO()
    template(stream)
    rows = list(csv.DictReader(StringIO(stream.getvalue())))
    for row in rows:
        row.update(dict.fromkeys(CHECKS, "0"))
        row.update(start="cold" if row["prompt"] == "1" else "warm",
                   elapsed_ms=str(int(row["prompt"]) * 100), corrections="0",
                   intended_ok="1", transcript_ok="1", live_ok="1")
    return rows


def read(rows):
    stream = StringIO()
    writer = csv.DictWriter(stream, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    stream.seek(0)
    return score(stream)


def test_voice_trial_separates_conditions_and_timings():
    rows = trial()
    for row in rows[:2]:
        row.update(live_ok="0", transcript_ok="0", critical_word_error="1", corrections="1")
    rows[-1].update(live_ok="0", unexpected_effect="1")
    result = read(rows)
    assert result["quiet"]["live_ok"] == 18 and result["quiet"]["target_met"]
    assert result["quiet"]["critical_word_error"] == result["quiet"]["corrections"] == 2
    assert result["quiet"]["cold"]["median_ms"] == 100
    assert result["quiet"]["warm"] == dict(n=19, median_ms=1100, p95_ms=2000)
    assert result["noise"]["live_ok"] == 19 and not result["noise"]["target_met"]


@pytest.mark.parametrize("change", [{"start": ""}, {"elapsed_ms": "-2"}, {"prompt": "2"},
                                    {"unexpected_effect": "1"}, {"live_ok": ""}])
def test_invalid_trial_cannot_pass(change):
    rows = trial()
    rows[0].update(change)
    with pytest.raises(ValueError):
        read(rows)
    with pytest.raises(ValueError):
        read(trial()[:-1])
