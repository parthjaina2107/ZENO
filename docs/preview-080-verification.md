# ZENO 0.8.0 Windows preview

Quit ZENO from the tray before running the unsigned [Windows x64 installer](https://raw.githubusercontent.com/parthjaina2107/ZENO/143106c1f63ca187afb4c586f73b3778309221af/installers/ZENO-Setup-x64.exe).
This build uses source `f67a6e8`. The downloaded installer at `143106c`
matched the local build.

SHA-256 `a5ac1650a25fa88c9e216e6a62dd4d8a5fe80fff5c32788d15aa3a5da02194f5`

## Retest on your PC

Use desktop command mode. Try each request by typing first, then repeat
by voice. Check **Heard** when the results differ. Give each follow-up
within 90 seconds. Use a blank, disposable Notepad document and close
other Notepad tabs and windows before testing input.

1. **Check speech.** Under Preferences → Getting started → Test microphone,
   say “one two three one two three”. Check the digit order. Nothing
   should launch. Say “Convert five kilometres to miles” in command mode.
   Expect about 3.11 miles.
2. **Check permission scope.** On a fresh profile ask “Can you pull up
   Note Pad and the calculator for me?” Choose Cancel. Neither app should
   open. Repeat and choose Allow once. Verify both windows. Repeat the
   request and check that permission is requested again. Existing grants
   and explicit denials carry over on upgrade. See [App access](setup.md#080-natural-desktop-requests).
3. **Check follow-ups.** Say “Open Notepad”, then “And Calculator too”.
   Only Calculator should be requested on the second turn. “How do I open
   Calculator?” should give instructions without launching anything.
4. **Check context.** Ask “What is 18% of 750?” Expect just 135.
   Say “Put that number in Notepad”. Check that 135 appears once in the
   intended editor. Clear the conversation and repeat the second request.
   ZENO should ask which number. Try “Open Calculator and tell me what
   18% of 750 is” and check both results.
5. **Correct a file location.** With Files and folders enabled, say
   “Open Notepad only if my report exists”, then “Actually, use Downloads”.
   Supply a missing filename such as `MissingTest080.txt`. Nothing should
   open. Repeat with a disposable TXT file directly in Downloads and check
   that Notepad opens after permission is granted.
6. **Try a work preference.** If you have no saved work preference, say
   “Get me ready for work”, then “Chrome and today’s tasks”. After success,
   say “Remember that for next time”. Check “Show my work preference”,
   then “Today skip Chrome”. Only Today should open on that turn. Remove
   the test preference with “Forget my work preference”.
7. **Review saved actions.** Say “Every morning open Notepad and Calculator”.
   Expect a question before anything runs. Say “Save for later”, review
   the steps and save under a new name. Check Home → Saved actions for the
   routine and any routines from the previous version. Run it manually.
   Saving a routine does not schedule automatic launches.

## Verification

- All 760 tests passed locally and on [GitHub Windows CI](https://github.com/parthjaina2107/ZENO/actions/runs/50656211094).
  SpeechRecognition emitted two deprecation
  warnings. Documentation, dependency and JavaScript checks passed.
- The clean Windows runner verified the installer checksum and installed
  program files against Git. It opened the dashboard, loaded the offline
  speech model and received a local Qwen reply. It tested failed and
  successful dependency updates, rollback to 0.7.2, reinstall and uninstall.
  A test task, a routine with an input, the work preference and an explicit
  permission denial survived rollback and reinstall.
- Ten synthetic recordings went through the local Whisper base model and
  desktop routing. Both conversions and both percentages were correct.
  App and file calls used test doubles.
- Seven offscreen dashboard views at 600, 800 and 1200 pixels showed no
  page-level horizontal overflow. The expanded island displayed the
  permission groups and all three choices.

Real microphone accuracy, live app and tab targeting, lock and resume,
display scaling, keyboard navigation, high contrast and unfamiliar model
requests still need human testing. See the [acceptance cases](assistant-acceptance.md).
