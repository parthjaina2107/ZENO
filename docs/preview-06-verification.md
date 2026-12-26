# ZENO 0.6.0 preview verification

The unsigned [Windows x64 installer](https://raw.githubusercontent.com/parthjaina2107/ZENO/6cdfb372b912bef180e3155f8e924a0694f570ed/installers/ZENO-Setup-x64.exe)
was built from `d4d4b54` and pushed in [6cdfb37](https://github.com/parthjaina2107/ZENO/commit/6cdfb37).
The downloaded copy matched SHA-256
`3cc32d192d72ac589312ecdf142c1e7b090e0d15cac20c06ecdc8e43535d6f2d`.
See [Assist setup and limits](setup.md#06-desktop-assist).

## Local results

- The final application source passed 706 tests in 58.74 seconds with two
  existing SpeechRecognition deprecation warnings for aifc and audioop.
  Documentation, JavaScript syntax and dependency checks passed.
- [Assist tests](../tests/test_assist.py) found a synthetic invoice on page
  two among similarly named files, checked dates and protected locations,
  and discarded results after revocation. Tests simulated changes to the
  foreground window, control handle, process, UI Automation identity,
  selected text and selection range. Each prevented the replacement call.
- An offscreen dashboard exercise found a second search firing when
  **Use excerpt** was clicked. After the fix, choosing a test folder,
  finding a phrase, using the excerpt, rewriting it through a simulated
  Ollama response and clearing the session passed in sequence.
  The [dashboard regression test](../tests/test_dashboard_island.py)
  checks that excerpt selection leaves Assist available.
- A separate offscreen picker exercise cancelled with Esc, dragged a
  rectangle in reverse, restored the dashboard and cleared the crop.
  Screen capture was simulated. The Windows selection script parsed and
  the UI Automation assemblies loaded without reading a real selection.
  With a synthetic focused element in Windows PowerShell, the query
  accepted 4 and 4,000 characters and rejected a password field, an
  empty selection and a 4,001-character selection.

## Windows installer

Both [Windows jobs](https://github.com/parthjaina2107/ZENO/actions/runs/49948403316)
passed on 17 December 2026 at `6cdfb37`. Windows Python 3.11 passed 706
tests with two warnings in 80.37 seconds. The
[installer job](https://github.com/parthjaina2107/ZENO/actions/runs/49948403316/job/153953896094)
verified the checksum and Git payload, loaded the speech model, received
a local Qwen response, opened the dashboard and checked Assist markup.
It exercised failed and successful dependency updates, rollback to 0.5.0,
reinstallation of 0.6.0 and uninstall. The saved task was readable after
rollback and reinstall. The test note and task database survived uninstall.
GitHub reported a Node 20 deprecation warning for pinned workflow actions.

## Manual checks still open

Use disposable sample documents for physical multi-monitor and DPI
testing. Check selection and password handling with real editors, including
a focus change just before replacement. Check model quality with actual
translations and region transcription. The final focus check and the
Windows edit message are separate operations. Verify the edit in the
target app. Review untrusted PDF handling and resource usage before
broader distribution. No semantic index was added because the planned
search benchmark has yet to demonstrate a benefit.
