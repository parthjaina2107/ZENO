# ZENO 0.8.2 Windows preview

Quit ZENO from the tray before upgrading. The unsigned
[Windows x64 installer](https://raw.githubusercontent.com/parthjaina2107/ZENO/ea549db43b343a1cf8020528105c3a8772c33bb2/installers/ZENO-Setup-x64.exe)
was built from `fb99697` and committed in `ea549db`. The GitHub download
matched the local file.

SHA-256 `c275a152c76ba89345f8adb576d13e25007c00c539c773a20c129bb546788a35`

## Startup retest

With setup complete, quit the app and launch ZENO Desktop normally. The
island should animate first, then the dashboard should open automatically
and reveal the workspace. With Windows animation effects disabled, the
dashboard should open directly. The 64 local desktop, dashboard, startup
and shortcut tests passed for this change.

## Retest the fixes

1. Type “What is 18% of 750?” after opening Notepad. Expect just **135**.
   Try “Convert five kilometers to miles” by voice and by typing.
   Expect about 3.11 miles. Compare the Heard text with the request.
2. Interrupt a spoken reply. Ask another question and check for old speech.
3. Save a fictional fact, forget it, then list saved memories from another
   updated session. The fact must stay deleted. Clear old chat separately.
4. In a test folder with fictional invoices, use a newest invoice with
   “Due 2040-02-01 or 2040-03-02”. Ask when it is due and then request a
   reminder. Expect a request to check the date and no new reminder.

The [previous 0.8.2 installer](https://raw.githubusercontent.com/parthjaina2107/ZENO/2cb55839d35aecabf2de76e44970e9f665939cd7/installers/ZENO-Setup-x64.exe)
remains available. Its SHA-256 is
`7aa6eb8e7438add2244604cdae47cf6f03af5871881e4a2412822dc55a731c0e`.

## Try screen help

1. **Prepare.** In Preferences, set and save a voice shortcut if you
   haven't already. Enable Microphone and Screen reading and capture in
   App access. Open the [offline practice page](examples-082/screen-help.html)
   in your browser. Keep the page in front and use the shortcut to talk.
2. **Find Export.** Say “Where do I click to export this?” Expect one
   temporary outline around Export. The button counter should stay at
   zero. An app may not expose a usable control to Windows accessibility.
   If ZENO cannot identify a single target, it should stop without guessing.
3. **Test interruptions.** Repeat and press Escape during the outline.
   Repeat with a scroll, moving the window and switching apps. Check
   that guidance disappears. If you have two displays at different
   scales, try again on each with the window entirely on that display.
4. **Test ambiguity.** Ask “Where is the Review button?” There are two.
   Neither should be highlighted. Turn off screen access, try Export
   again and check that ZENO explains which permission is missing.
5. **Preview text.** Re-enable screen access and enable Local Ollama.
   Select the practice sentence and say “Make this more professional”.
   Check the preview for the number 3 and Friday. Choose Clear session
   and verify the original is unchanged. If the browser cannot expose
   the selection, paste the sentence into Assist and choose Make professional.
6. **Check replacement.** In a disposable standard Windows Edit control
   with Keyboard and mouse enabled, preview the selection again. Choose
   Replace original selection in 4s and return to the original app.
   A different selection must block replacement. Try an unchanged
   selection with a fresh preview and verify the edit yourself. Other
   controls may only support copying. Avoid real passwords and private text.
7. **Check crop review.** Ask “Read my screen”. Assist should open with
   no screenshot. Choose Capture region and press Escape to cancel.
   Repeat with a small non-sensitive region. Review it before choosing
   Read region with local Ollama. If the local vision model is unavailable,
   expect an explanation. See [model setup](setup.md#06-desktop-assist).
8. **Check previous workflows.** Follow the [0.8.1 checklist](preview-081-verification.md)
   to verify reports, reminders, local replies and saved actions.

For issues, note what you said, the **Heard** text, the active app,
display scale, expected behavior and actual outcome.

## Verification

- All 845 tests passed locally and on [GitHub Windows CI](https://github.com/parthjaina2107/ZENO/actions/runs/50803693401)
  with two SpeechRecognition deprecation
  warnings. Documentation, JavaScript syntax and dependency checks passed.
- The Windows runner verified a native test button's identity and bounds
  and rejected a missing control. It checked the installer checksum,
  installed program files against Git, dashboard, local speech model,
  Qwen reply, failed and successful dependency updates, rollback to
  0.8.1, reinstall and uninstall. A separate direct 0.7.1 upgrade
  retained a task, a variable routine, a saved fact and denied access.
- [Pyright and Ruff](082-fix-plan.md#maintenance-checks) both passed.
  The installer download matched the local build and published SHA-256.

### Earlier speech and screen checks

- Offline Whisper correctly transcribed all 18 synthetic samples across
  three model loads. Each pass included conversion, percentage and app
  launch requests, then repeated them on the warm model. The conversion
  and percentage transcripts returned 3.10685596 miles and 135. No apps
  were launched by these audio checks.

- The offscreen Assist preview displayed at 600, 800 and 1200 pixels
  without horizontal overflow. Clearing the preview removed the replacement
  action. The practice page click counter was checked separately.
- Local Whisper replay covered ten existing synthetic recordings and five
  new screen requests. “Where is Export?” was transcribed as “Where is
  X-Sport?” ZENO now asks for clarification. The longer Export phrase was
  recognized. These checks used simulated actions and no live microphone.

Physical mixed-DPI displays, real microphone accuracy, application-specific
editor behavior, live providers and user trials remain manual checks.
