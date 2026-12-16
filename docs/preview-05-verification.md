# ZENO 0.5.0 preview verification

The unsigned Windows x64 installer was built from `696a5bb` and pushed
in [491ee02](https://github.com/parthjaina2107/ZENO/commit/491ee02).
The copy downloaded from that commit matched the local SHA-256
`72996fb1d86509ccdd90d8124a38ab0473d4098402bab82ea5b466df2a3620fa`.
There is no public 0.5 release. See [setup](setup.md#05-day-planner-accounts).

## Local results on 16 December 2026

- The project environment passed 693 tests in 81.48 seconds. Qt ran
  offscreen with temporary profiles. SpeechRecognition raised two existing
  deprecation warnings about aifc and audioop. The dependency check found
  no conflicts among 112 installed packages. Documentation and JavaScript
  syntax checks passed.
- [Planner tests](../tests/test_day_plan.py) cover Google grant isolation,
  paginated calendar responses, duplicate and cancelled entries, all-day
  events, UTC offsets, overlapping appointments, stale data, revoked access,
  repeated follow-ups and desktop-only commands. The [dashboard test](../tests/test_dashboard_island.py)
  saves a synthetic message subject as plain text and moves the resulting
  task to tomorrow.
- A separate check with seed 504 compared 5,000 randomized appointment
  schedules with an independent search of five-minute start times. All
  proposed blocks matched the earliest available 30-minute windows in the
  09:00–18:00 PC-local planning day.
- Six synthetic English Windows speech samples passed local faster-whisper
  base transcription and command routing. The phrases included “Morning
  briefing”, “Give me my morning briefing”, “Plan my day”, “Plan my day
  around my meetings”, “Evening review” and “What's left today?”.
- Both disconnect commands removed the selected synthetic token. Removing
  Calendar left the Gmail test token in place.

## Windows installer

Both [Windows jobs](https://github.com/parthjaina2107/ZENO/actions/runs/49857244940)
passed at `491ee02`. The [installer job](https://github.com/parthjaina2107/ZENO/actions/runs/49857244940/job/153632188819)
checked the checksum and Git payload, loaded the speech model, obtained
a local Qwen response and launched the installed dashboard. It checked
that no schedule was proposed without access. It also tested a failed
dependency update, a successful upgrade, rollback to 0.4.0, reinstallation
of 0.5.0 and uninstall. The synthetic task was readable after rollback
and reinstall. The user note and task database survived uninstall.
The workflow reported a Node runtime deprecation warning for existing
GitHub actions. The Windows tests completed successfully.

## Remaining manual checks

Google sign-in and real Calendar and Gmail data were not used. Before
claiming live account support has been verified, use a consented test
account with recurring event exceptions, a cancellation, different time
zones and a second browser account. Check that Open Gmail selects the
expected message. Verify account revocation, expiry and browser behavior.
Test physical microphones and sleep/wake separately. Calendar suggestions
cover the primary calendar only and cannot reserve time.
