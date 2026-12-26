# ZENO 0.7.0 preview verification

The unsigned [Windows x64 installer](https://raw.githubusercontent.com/parthjaina2107/ZENO/ba763a90cb0cc4f7b0247b99d013ff0554acbb42/installers/ZENO-Setup-x64.exe)
was built from `dee1546` and pushed in [ba763a9](https://github.com/parthjaina2107/ZENO/commit/ba763a9).
The downloaded copy matched SHA-256
`7c1a03568792eccc6f5e3c3d24f700e1c6bcd31f499ba38898414970eb69c666`.
See [setup and rollback](setup.md#07-reviewed-routines).

## Local results

- The full suite passed 725 tests in 64.90 seconds. SpeechRecognition
  produced two existing deprecation warnings about aifc and audioop.
  Documentation and JavaScript syntax checks passed. The dependency
  check found no conflicts among 112 installed packages.
- [Routine tests](../tests/test_reviewed_routines.py) exercise path
  substitution, stale approvals, launch filtering, interrupted writes,
  unrelated files, permission revocation and changed pages.
  The [engine test](../tests/test_folder_requests.py) stops an explicitly
  unverified routine before its next action. The [dashboard test](../tests/test_dashboard_island.py)
  checks visible recording controls and plain-text rendering.
- In a separate offscreen dashboard exercise the reviewed command
  expanded to `open note Documents/W07.md` and reached a mock controller.
  A temporary Documents folder held exactly one verified file after
  two save attempts. A second run simulated ten HTTPS reads. A price
  change from USD 25 to USD 30 blocked the write. Comparing again and
  saving twice left one file.
- A separate temporary-folder check interrupted each of the five
  cancellation checks in the report writer in turn. Retrying each case
  recovered the expected UTF-8 contents without creating a duplicate.

## Windows installer

Both [Windows jobs](https://github.com/parthjaina2107/ZENO/actions/runs/49965761467)
passed on 17 December 2026 at `ba763a9`. Windows Python 3.11 passed
725 tests with two warnings in 69.45 seconds. The
[installer job](https://github.com/parthjaina2107/ZENO/actions/runs/49965761467/job/154011688996)
verified the EXE checksum and installed files against Git, loaded the
speech model, obtained a local Qwen response, launched the dashboard and
checked the routine controls. It tested failed and successful dependency
updates, rollback to 0.6.0 and reinstallation of 0.7.0. The task and
routine were readable after each transition. The test note and task
database survived uninstall. GitHub flagged Node 20 deprecations in the
pinned workflow actions.

## Remaining checks

The product tests used synthetic HTML and simulated connections.
Real merchant compatibility, changing page layouts and price accuracy
remain unverified. Only direct pages with supported metadata work.
Review the two source prices before using a report. The desktop tests
used simulated launches. Real applications, redirected Documents folders
and physical controls still need manual checks. Recording recognizes
eligible ZENO launch commands only. It cannot confirm that an application
finished loading. The report stops at a local draft and has no send step.
