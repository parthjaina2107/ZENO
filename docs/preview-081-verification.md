# ZENO 0.8.1 Windows preview

Quit ZENO from the tray before upgrading. The unsigned
[Windows x64 installer](https://raw.githubusercontent.com/parthjaina2107/ZENO/dea708fa4464d460b104a971e58018e5e71b6452/installers/ZENO-Setup-x64.exe)
was built from `cdd9999` and committed in `dea708f`. The copy downloaded
from GitHub matched the local build.

SHA-256 `78f68f7c7930ae7455ef1fd08e3b9f863199f99e2e813611c059c296eefe8fb8`

## Retest in order

Use the [setup guide](setup.md#081-desktop-workflows) for permissions.
Start with typed requests in desktop command mode, then try voice. Check
**Heard** if results differ. Use a test profile with a small Documents
folder. Copy the [sample invoice](examples-081/invoice-demo-081.txt)
and [sample notes](examples-081/weekly-demo-081.md) into it.

1. **Search.** Enable Files and folders in App access. Ask “Find files
   containing invoice in Documents”. Look for the sample filename without
   a second folder prompt.
2. **Check the source.** Within 90 seconds ask “When is the newest one due?”
   Check the filename, line 3 and March 1, 2040. The example instruction
   inside the invoice should do nothing. If another invoice is newer or
   the search is incomplete, stop here and check your test folder.
3. **Optional reminder.** This step saves a real local reminder. With
   awareness enabled, say “Remind me the day before at 9 AM”. Expect
   February 29, 2040 at 9 AM local time. Repeat the invoice lookup and
   reminder request. “List reminders” should show a single entry on a
   clean profile. Skip this step if you don't want a test alert saved.
4. **Make a report.** Say “Prepare my weekly report from these notes and
   save it”. Choose only the sample Markdown file using **Choose notes**.
   Expect two highlights and two next steps. Enter a unique project name.
   Choose **Preview report** and check the path. No file should exist yet.
5. **Check for changes.** Edit your copy of the notes after preview.
   Choose **Save or resume and verify**. ZENO should ask you to review
   the changed notes. Clear the form, select the notes again, enter the
   project name, preview and save. Verify the file in Documents. Repeat
   preview and save with identical inputs and check for a single file.
6. **Use Today.** With a test task due today, open the evening plan.
   Expand **Use items in a weekly report**, select one task and copy it.
   Check that only your selected title appears in Next steps. A connected
   calendar can also supply suggestions in a day plan.
7. **Preview a reply.** Without Gmail, ask “Draft a reply saying Friday
   works, don’t send it”. Expect a local preview with those words and no
   send code. No email should be sent or saved to Gmail.
8. **Check existing features.** Run the [0.8.0 retest](preview-080-verification.md)
   for microphone input, app access, arithmetic, work preferences and saved
   actions. Record the exact request, transcript, result and expected result.

## Automated verification

- All 780 tests passed locally and on [GitHub Windows CI](https://github.com/parthjaina2107/ZENO/actions/runs/50665783059).
  SpeechRecognition produced two deprecation
  warnings. Documentation checks, JavaScript syntax and dependency checks
  passed.
- The clean Windows runner verified the installer checksum and installed
  program files against Git. It opened the dashboard, loaded the speech
  model offline, received a local Qwen reply, exercised failed and
  successful dependency updates, rolled back to 0.8.0, reinstalled 0.8.1
  and checked uninstall and data retention.
- A temporary profile with the two examples above produced one leap-day
  reminder and one verified report after repeated requests.
- In an offscreen dashboard at 600 pixels, the file picker imported a
  temporary Markdown note. Preview, save and read-back succeeded. Ten
  synthetic speech samples exercised local transcription and routing with
  app launches and file actions simulated.
- Simulated Gmail tests covered read-only requests, embedded instructions,
  offline previews, changed recipients or content, and stale send codes.
  Real inboxes and paid services were excluded.

Physical microphone accuracy, live application control, external accounts,
human usability and unfamiliar phrasing still need manual verification.
