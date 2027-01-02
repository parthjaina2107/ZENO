import csv
from io import StringIO

import pytest

from scripts.score_voice_trial import CHECKS, FIELDS, make_kit, score, template
from scripts.check_voice_recognition import ordered_digits, words


def test_synthetic_comparison_keeps_critical_numbers_and_order():
    assert words("What's 1,250.5?") == words("what’s 1250.5")
    assert words("-9") != words("9")
    assert words("1.75") != words("175")
    assert words("22%") != words("22")
    assert ordered_digits("One two three, 1 2 3.")
    assert not ordered_digits("one two three")
    assert not ordered_digits("one two three one three two")
    assert not ordered_digits(None)


def test_english_kit_is_paired_and_never_overwrites(tmp_path):
    kit = tmp_path / "trial"
    make_kit(kit)
    with (kit / "prompts.csv").open(encoding="utf-8-sig") as stream:
        prompts = list(csv.DictReader(stream))
    assert [p["prompt"] for p in prompts] == [str(i) for i in range(1, 21)]
    assert prompts[8]["setup_before_each_attempt"] == "Open Chrome"
    assert prompts[11]["speak"] == "Put the result in Note Pad."
    assert len(list((kit / "fixtures").rglob("*.txt"))) == 4
    for number, name in enumerate(("Documents", "Desktop", "Downloads", "Documents"), 13):
        path = kit / "fixtures" / name / f"Trial-{number}.txt"
        assert path.read_text(encoding="utf-8").split("about ")[1].strip(".\n") in prompts[number-1]["speak"]
    sheet = kit / "scores.csv"
    with sheet.open(encoding="utf-8-sig") as stream, pytest.raises(ValueError):
        score(stream)
    sheet.write_text("existing data", encoding="utf-8")
    with pytest.raises(FileExistsError):
        make_kit(kit)
    assert sheet.read_text(encoding="utf-8") == "existing data"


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
