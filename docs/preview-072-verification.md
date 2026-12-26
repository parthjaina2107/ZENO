# ZENO 0.7.2 Windows preview

The unsigned [Windows x64 installer](https://raw.githubusercontent.com/parthjaina2107/ZENO/679895e160805610b8b68fe22c374358b2f96ccc/installers/ZENO-Setup-x64.exe)
was compiled with Inno Setup 6.4.3 from `6f59d44` and committed in
`679895e`. The downloaded copy matched the local build and its checksum.

SHA-256 `3b041f9ff6cf2b06a7ad0ba4bfd375ddd2e0344049df9763eac50fe9cfaaf834`

## Retest on Windows

Quit ZENO from the tray before upgrading. Keep the same microphone and
language setting for the first comparison. Use only a disposable Notepad
document with fictional text and close any other Notepad windows first.
See [access settings](setup.md#072-voice-and-app-verification).

1. Choose **Preferences → Getting started → Test microphone**. Say
   “one two three one two three” twice in separate tests. Check the digit
   order. A microphone test must never run a command. If offered, **Retry**
   should repeat the test.
2. In command mode, say “Open calculate”. If that exact phrase appears
   in **Heard**, expect review before execution. Select **Edit**, correct
   it to “Open Calculator” and press Enter. Check the window yourself.
3. Say “Open Notepad and Calculator”. Check both windows. With the
   required access enabled, neither launch should require a routine.
   If a launch is unverified, inspect the window before trying again.
4. Ask “What is 18 percent of 750?” and “Convert five kilometres to
   miles”. Expect 135 and about 3.11 miles without any new launch.
5. With a disposable document, try “Open Notepad and type buy milk”.
   Check that the phrase appears once and earlier text is preserved.
   In a separate test, change the targeted tab before typing. A detected
   target change should stop the paste. Never retry an uncertain paste
   without inspecting the document.
6. Stop a request during listening, recognition and spoken playback in
   separate trials. The microphone should close and no later step should
   start. A Windows operation already in progress can finish.

If a request fails, note the intended phrase, what ZENO heard and what
actually happened. Type the intended request once with the same permissions
to separate recognition problems from command handling. Avoid posting
personal details, logs or recordings.

## Local checks

- 742 tests passed in 50.73 seconds with two existing SpeechRecognition
  deprecation warnings for aifc and audioop. The documentation check,
  dependency check and syntax checks for both first-party web scripts passed.
- [Launch tests](../tests/test_launch_evidence.py) exercise delayed Calculator
  windows, unknown launch outcomes, task-scoped Notepad targets, changed tabs
  and separate plans. [Desktop](../tests/test_desktop.py) and
  [island](../tests/test_dashboard_island.py) tests cover uncertain or cut-off
  speech, test-mode retry and submitting an edited transcript.
- Replayed ten synthetic English clips through the cached local faster-whisper
  base model with automatic detection and again with English selected.
  The automatic run also passed the transcripts through the desktop engine
  with simulated execution. The expected app requests, calculations,
  conversions, checklist action and digit sequence were observed.
  No real files were created by the checklist command.

## Clean Windows runner

Both [GitHub Actions jobs](https://github.com/parthjaina2107/ZENO/actions/runs/50366427114)
passed at `679895e`. Python 3.11 passed 742 tests in 79.39 seconds with
two warnings. GitHub flagged pinned Node 20 actions running on Node 24.

The [installer test](../packaging/windows/test-installer.ps1) verified the
checksum, installed files against Git, pywinauto and av versions, offline
speech model loading, a local Qwen response and the installed dashboard.
It exercised a failed dependency update, a successful upgrade, rollback
to 0.7.1 and reinstall of 0.7.2. A saved task and routine survived.
Uninstall preserved the personal task database and a user-created file.

## Remaining manual checks

The [acceptance cases](assistant-acceptance.md) still need physical microphone,
real application focus, multiple Notepad tab and interruption tests. Synthetic
speech cannot establish an accuracy improvement for a particular speaker.
The recognition model and default language are unchanged. The broader
natural-language changes remain [planned](assistant-implementation-plan.md).
