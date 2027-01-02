# Changelog

## 0.9.0 preview

- Fixed an extra Gemini retry when the Windows timer expired before
  the next clock tick. Reviewed setup. Existing cloud permissions and
  model settings are unchanged. Restart after updating.

- The hosted installer check now compares installed Python packages
  against the Windows lock and reports versions and notice coverage.
  Reviewed setup. This CI check adds no end-user configuration.

- Updated Pillow to 13.1.0 and refreshed its Windows package hashes.
  The ImageMath block remains enabled. Quit ZENO before reinstalling.
  Source users should reinstall requirements.txt and restart.
  No data migration is needed.

- A new recurring app request after a folder correction now reaches
  routine review instead of a file path error. Restart to apply the fix.
  No data migration is needed.

- Added an optional source-only usability kit and scorer for comparing
  two builds. No new packages or changes to desktop setup are needed.

- ZENO asks which app to open when transcription separates “Open that”
  and “Please” with punctuation. Restart after updating. No migration
  or settings changes are needed.

- Extended hosted Windows checks to cover App Paths, a corrected
  folder and expiry after 91 seconds. Reviewed setup. No desktop
  changes or new permissions are required for these CI checks.

- Added an optional offline Windows speech recognition diagnostic for
  the source checkout. It uses a cached speech model and a US English
  SAPI voice. Normal desktop setup is unchanged.

- Assist now permits replacement in writable RichEdit50W controls that
  explicitly report plain-text mode and expose a verified selection.
  Formatted controls remain preview-only. File searches also understand
  “mentioned” and “contained”. Restart after updating. Existing screen,
  keyboard and file permissions apply. No migration required.

- Added hosted Windows checks for selected text and password fields.
  Reviewed setup. These checks use a disposable profile and require no
  changes to installed permissions or configuration.

- The source voice trial scorer now accepts `--kit DIRECTORY` to create
  English prompt cards, fictional file samples and a 40-row score sheet.
  The optional reminder check measures local dispatch. Neither opens the
  microphone or requires new dependencies. Existing CSV sheets still work.

- Expanded hosted Windows checks for paired launches, follow-ups and
  permission recovery. Reviewed setup. These checks run in a disposable
  profile and do not change user installation or configuration.

- Fixed Calculator detection when Windows hands off to Win32Calc.exe.
  ZENO still checks that the window is visible and in front. Restart
  after updating. No new permissions or configuration required.

- Gmail now discards a pending send code if an attempted send encounters
  a disconnected account, failed credential refresh or missing compose
  permission. Disabled sending blocks draft verification requests. Check
  Sent and Drafts before starting a fresh review. No migration required.

- Added Windows verification for shortcut conflicts, Notepad and keyboard
  navigation. Reviewed setup. The hosted tests require no changes to user
  configuration, dependencies, installation or data.

- Desktop commands understand more ways to list apps in order, correct
  a number, ask about fractions and search a named folder. Ambiguous
  file searches ask for a phrase. Asking how to launch an app yourself
  returns instructions. Explicit launch requests prefer known desktop
  apps over same-name websites. Restart after updating. No changes to
  permissions, provider setup, dependencies or saved data.

- When several controls share a label, ZENO can list their positions.
  Say “Show control two” on the next turn to highlight the second match.
  ZENO rechecks the window and all matches first. If it cannot verify a
  target, use Assist to paste labels or select a crop. Restart to update.
  Existing screen permission applies. No new dependencies or migration.

- Request meeting times from today's primary Google Calendar and preview
  a local reply using a numbered slot. ZENO rechecks availability before
  drafting. Restart after updating. Existing read-only Calendar access
  is sufficient. No Gmail grant, new packages or data migration required.

- Summarize a numbered search result with quoted lines or use a selected
  Assist result in a weekly report. The preview and saved file include
  citations for unchanged suggestions. ZENO checks source revisions
  before import and saving. Restart after updating. Existing Files and
  folders access applies. No new packages or data migration are required.

- Resume unfinished launches in saved app-only routines. Editing the
  saved list cancels recovery. An unverified Notepad write now asks
  you to check the tab. Existing routines and permissions need no
  migration. Restart the updated preview.

- Append quoted text to the same verified Notepad tab with fresh
  approval or recheck the same invoice without selecting a newer one.
  Restart after updating. Existing permissions apply without migration.

- Review an arithmetic result and confirm its entry in Notepad in one
  conversation. Direct calculations stay offline. Optional Local Ollama
  classification supports additional wording. Restart after updating.
  No new permissions or migration are required for this change.

- “Open installed app Studio” can offer a choice of registered programs
  and shared Start menu targets under Program Files. Check the path before
  approving. Uses Installed app lookup and the relevant app access group.
  Restart after updating. No migration or new packages are required.

- Ask “Find installed apps named Studio” to check Windows App Paths by
  display name or executable name. The new **Installed app lookup**
  permission is off by default and can be granted once. This read-only
  feature does not open applications. Restart the updated preview.
  No new dependencies or data migration are required.

- After “Every morning open Notepad and Calculator”, choose a one-time
  reminder or review a saved routine. Alerts never launch apps. Restart
  the updated desktop and enable local awareness for reminders. Existing
  routines and reminders need no migration.

- Review and edit work preferences without launching apps. Skip one or
  more saved apps or Today for a single work session. Existing preferences
  and app permissions still apply. Restart the updated preview to use
  these phrases. No migration is required.

- Choose a local invoice alert on the due date or one to seven days
  earlier, including minutes. ZENO asks for a clear time before saving.
  Existing Files and folders access and local reminders are sufficient.
  No reminder migration is needed.

- Resume interrupted app launches from Activity or skip a missing app
  without reopening earlier apps. Chain calculations such as “Double
  that” and send the latest number to Notepad. Restart after updating.
  No new permissions, dependencies or data migration are required.

- A second 50-request pass added tentative app follow-ups with confirmation,
  number corrections, more arithmetic and folder searches. The same desktop
  permissions apply. Restart the updated app to use these phrases.

- Added support for more ways to open several apps, follow up on a number,
  split a bill, convert units and ask for an invoice date.
- Fixed a desktop routing error that could turn a Downloads file request into
  a web search. Incomplete local searches now ask for a folder and phrase.
- Added a [50-request regression benchmark](docs/assistant-acceptance.md#090-desktop-benchmark).
  No new dependencies or migration. The rollback shortcut restores 0.8.2.

## 0.8.2 maintenance preview

- Update the PDF reader to pypdf 7.4.2 for the CMap memory issue.
  Reinstall from the updated preview or refresh requirements-coding.txt.
  The launcher blocks Pillow ImageMath while a fixed wheel is unavailable.
  No changes to permissions or saved data.

- Product comparisons require TLS 1.2 or newer. The bundled Python runtime
  supports this requirement without additional setup.

- Regular desktop launches now open the dashboard after the island intro even
  after setup is complete. Voice launches go straight from the island to
  listening. Restart the updated app to see both intros. No migration is needed.

- Cleared the [static analysis findings](docs/082-fix-plan.md#maintenance-checks)
  and added tests for unavailable desktop tools and delayed remote approvals.
  These checks require no change to Windows setup.

- Ignore stale media commands and unavailable selections when a desktop
  session changes. Reviewed setup. Existing desktop controls still apply.

- Report unavailable system tools and missing destinations before acting.
  Reviewed setup. The desktop dependencies and permissions are unchanged.

- Remote approval deadlines now include delivery time. Invalid inputs and
  incomplete responses stop earlier. Setup and pairing settings are unchanged.
  Reviewed the setup guide. No new packages or migration are required.

## 0.8.2 preview refresh

- Rebuilt the unsigned [Windows preview](docs/preview-082-verification.md) from `c58b068`.

- Cancelled or disconnected remote reviews discard their pending approval.
  No changes to pairing or setup are required.

- Load remote control and audit pages without blocking the server event loop.
  Missing pages return HTTP 404. Setup, endpoints and permissions are unchanged.

- Invoice lookup stops on conflicting dates and incomplete verified reads.
  Existing file permissions and reminder settings still apply.

- Coding approvals now cover the complete ordered file list and contents.
  Reviewed setup. The existing coding service and approval controls are unchanged.

- Cancel a pending Gmail send with “Don't send it”. Interrupted reviews
  invalidate the old confirmation. Folder and email requests wait for
  verified folder creation before starting the email step.
- Updated saved memories and App access to coordinate writes between
  sessions. Fresh, exact memory lookups avoid unrelated matches. Failed preference
  saves are reported. Reviewed [setup](docs/setup.md) and documented the
  adjacent lock files. Close older versions first. No migration is required.
- Stop playback cleanly on exit, discard stale guidance and check that
  the selection still matches before showing a rewrite preview.
- Handle compact calculations, unit conversions, ordinal dates, leap days
  and duplicate app names. Keep the numeric result for follow-up requests.

## 0.8.2 preview candidate

- Added the [retest checklist](docs/preview-082-verification.md) and a
  standalone offline practice page. Setup covers shortcut configuration.

- Screen questions clear pending coding and folder prompts. An ambiguous
  spoken “X-Sport” now asks for clarification before any screen lookup.

- Updated the Windows installer and rollback target to restore 0.8.1.
  The test installer checks legacy profiles and a Windows test control.
  Assist keeps the translation field and action together at narrow widths.

- Preview professional rewrites and explanations of selected text in
  Assist. Replacement requires explicit approval and a matching selection.
  Desktop screen questions now open Assist for a user-selected crop.
  Uses existing local models and access settings.

- Ask where a visible control is using the desktop voice shortcut.
  A temporary click-through outline uses existing screen access and
  Windows UI Automation. No new dependencies or data migration.

## 0.8.1 preview candidate

- Added [retest instructions and fictional samples](docs/preview-081-verification.md).
  Reviewed setup. The examples use existing controls and permissions.

- Updated Windows setup and installer checks. Restore previous preview
  returns to 0.8.0 and keeps the existing local data.

- Added local reply previews without an account and invalidated pending
  send reviews on a new local reply or desktop lock. No new OAuth scopes.

- Prepare weekly reports from chosen notes or copy selected task and
  calendar titles from Today. Check note contents again before saving.
  Uses existing file access, plan connections and report receipts.

- Follow up an invoice search by asking when the newest match is due.
  Choose tied results by spoken number. Reviewed setup and added an example.

- Desktop commands can search a named folder, cite an invoice due date
  and set a local reminder on request. Uses existing file permissions
  and awareness storage. No migration or additional provider is required.

- Added a [proposed plan for natural requests](docs/assistant-implementation-plan.md)
  and [acceptance cases](docs/assistant-acceptance.md). Reviewed the setup
  guide. This planning change leaves installation, controls, permissions,
  storage and upgrade behavior unchanged.

## 0.8.0 preview candidate

- Added the [Windows retest checklist](docs/preview-080-verification.md).
  Reviewed setup. The checklist uses the existing preview upgrade steps.

- Expanded the island access prompt to show persistent permission groups.
  Reviewed setup. The choices and their scope are unchanged.

- Updated Windows setup. Restore previous preview returns to 0.7.2.
  The older preview ignores the work preference but retains its data.

- Clarify a missing number or conditional launch target, then check a
  supported file before launching. Setup lists the permitted locations.

- Moved shortcuts under Home → Saved actions and added an optional work
  preference in the existing workflow database. Previous versions ignore
  this setting. Existing routines and variables remain compatible.

- Request access inside the native island for named app launches and linked
  Notepad input. One-time access leaves saved permissions unchanged.
  Explicit denials remain in effect. Setup covers the choices and retry.

- Added desktop follow-ups for app launches, numerical answers and
  verified Notepad input. Combined questions retain their calculation
  when a launch fails. Conditional app launches no longer run a prefix.
  Setup includes examples. Existing settings remain compatible.

## 0.7.2 preview candidate

- Added [verification results and a Windows retest](docs/preview-072-verification.md).
  Reviewed setup. Recording these checks adds no installation steps.
- Updated the Windows installer and pinned Restore previous preview to 0.7.1.

- Added Edit and Retry for uncertain desktop voice commands and a
  review step when recording reaches the time limit. Retrying a microphone
  test stays in test mode. No speech model download is required to upgrade.
- Verify app launches against the foreground window, including Calculator.
  Bind planned Notepad typing to the observed editor and tab. Desktop
  installs include pywinauto and the installer updates av to 18.1.1.
  Existing settings and data require no migration.

## 0.7.1 preview candidate

- Recorded [verification and remaining manual checks](docs/preview-071-verification.md).
  Reviewed setup. The report changes no installation steps.

- Updated Windows setup. Restore previous preview returns to 0.7.0.

- Added Home actions and Shortcuts for routine proposals, saved launches
  and weekly reports. Updated text alignment and navigation across all
  seven desktop views. The island shows what it heard. Blocked launches
  can offer a permission group directly on Home. Setup covers these moves.

- Removed application and send-command hints from local speech decoding.
  Added a desktop recognition language choice, stricter review of uncertain
  speech, compact reminder times and direct handling of more spoken numbers,
  units and application names. Existing profiles keep their language default.

## 0.7.0 preview candidate

- Recorded [verification and remaining manual checks](docs/preview-07-verification.md).
  Reviewed setup. The test report changes no installation steps.

- Updated Windows setup to 0.7.0. Quit ZENO and its shortcut helper
  before upgrading. Restore previous preview targets 0.6.0. It retains
  saved commands but cannot expand routine inputs.

- Added optional read-only product comparisons with source links and
  change detection before report creation. Setup documents the Web
  browser permission and supported page metadata.

- Added a weekly report with explicit preview, verified creation, a
  stop control and safe retries. The workflow database now stores report
  fingerprints. Setup covers retry behavior and the new table.

- Added [reviewed routines](docs/setup.md#07-reviewed-routines) with
  reusable launch steps, opt-in recording, path inputs and dry runs.
  Existing launch routines remain usable. No migration or new dependency.

## 0.6.0 preview candidate

- Recorded [Assist verification](docs/preview-06-verification.md) and
  outstanding manual checks. Reviewed setup. No new steps are required
  for the rebuilt preview.

- Fixed **Use excerpt** submitting a second search and blocking an
  immediate rewrite. Reviewed setup. No installation steps changed.

- Updated Windows preview setup to 0.6.0. Quit ZENO and its shortcut
  helper before installing. Restore previous preview targets 0.5.0,
  which uses the same profile and has no Assist panel.

- Added optional region capture and a separate local transcription step.
  Setup describes the vision model, limits and cancellation.

- Added local Explain, Rewrite and Translate for pasted text, excerpts
  and Windows selections. Direct edits require a preview and matching
  selection. Setup covers Ollama, permissions and copy fallback.

- Added desktop Assist folder search with date filters, paths, matching
  excerpts and PDF page numbers. See [setup](docs/setup.md#06-desktop-assist)
  for optional PDF support and limits. No data migration.

## 0.5.0 preview candidate

- [Windows validation](docs/preview-05-verification.md#windows-installer)
  passed for the unsigned 0.5.0 installer including rollback to 0.4.0.
  No additional setup changes were required.

- Recorded [local verification and manual checks](docs/preview-05-verification.md).
  Reviewed setup. The test report changes no installation steps.

- Updated Windows setup and rollback. Quit ZENO and its shortcut helper
  first. Restore previous preview installs 0.4.0, which can read saved tasks
  but has no day planner. No manual database migration is needed.

- Briefings include the next event time when available. Suggested plans
  expire at midnight even when under five minutes old. No setup change.

- Added the Today schedule, optional Gmail follow-up tasks and evening
  carry-over. [Setup](docs/setup.md#05-day-planner-accounts) explains
  retained tasks and how to replace reminders after moving a task.

- Added on-demand desktop day plans, morning briefings and evening reviews.
  [Planner setup](docs/setup.md#05-day-planner-accounts) explains optional sources.

- Added [separate Calendar consent and optional Gmail follow-ups](docs/setup.md#05-day-planner-accounts)
  and local Google disconnection. Existing credentials and switches are preserved.

## 0.4.0 preview candidate

- Verified the unsigned installer built from `f721693` on a fresh Windows
  runner, including rollback and task retention. The test report adds no
  configuration or migration steps.

- Recorded [preview checks](docs/preview-04-verification.md) and open manual
  trials. The verification report requires no setup change.

- Improved text-only reminder drafts, polite refusals and bullet list
  formatting. Reviewed setup. These changes use existing language helpers.

- Updated Windows setup to 0.4.0. Quit the desktop and shortcut helper
  before upgrading. Restore previous preview reinstalls 0.3.1 after verifying
  its SHA-256. Tasks are retained but unavailable there. Reinstall 0.4 to
  resume them. No new account, dependency or manual migration is needed.

- Kept the island's View task shortcut linked to Activity when Today has
  due items. Opening the count shows Today. No setup changes are needed.

- Added spoken task numbers, more ways to ask for today's work and short
  [writing helpers](docs/answer-quality.md). Existing model settings apply.

- Added a saved-memory editor under desktop Preferences. Forget requests now
  require an exact key. The memory file format and setup are unchanged.

- Added [Resume](docs/setup.md#today-tasks-in-the-04-source-preview) for
  pinned text and Markdown notes. Uses existing file and Notepad permissions.

- Added the native [Today dashboard](docs/setup.md#today-tasks-in-the-04-source-preview)
  and an island count for due tasks. No additional permissions are needed.

- Added overdue review, snooze and desktop-only task reminders. Ordinary
  reminder updates now use transactions and preserve the previous format.
  [Existing desktop alert settings](docs/awareness.md) still apply.

- Added desktop voice and text commands to save, list, rename, complete and
  reopen tasks. [Examples](docs/setup.md#today-tasks-in-the-04-source-preview)
  use the existing speech settings.

- Added local, versioned [task storage](docs/setup.md#today-tasks-in-the-04-source-preview)
  alongside existing reminders. No manual migration or new dependency is needed.

- Added an [implementation plan](docs/implementation-plan.md) for everyday
  assistance. Reviewed the setup guide. This proposal changes no runtime
  behavior, dependencies, permissions or stored data, so setup stays the same.

## 0.3.1-preview

- Updated the Windows installer and download links. Restore previous preview
  returns to 0.3.0. Exit the optional shortcut helper before upgrading.

- Restored the island intro for fresh desktop launches through Ctrl+Space
  and `--desktop --listen`. Voice starts after the animation. Windows reduced
  motion and shortcuts while ZENO is already open skip the animation.

- Added Ctrl+Space support and an optional Windows sign-in helper for Windows
  installations. The helper waits with the microphone off. The new
  `--desktop --listen` launch option starts one voice request on a new desktop
  instance. [Setup and removal](docs/setup.md#start-zeno-by-voice-shortcut)
  require no new dependencies. Existing shortcuts are preserved.

- Made Talk the primary desktop workspace control and put the microphone
  test first among setup checks. Fixed the island mic replaying a previous
  request after an AI error. Voice requests respect the selected chat or
  coding mode. Improved detection of quiet speech and added a fallback to
  the selected input’s native sample rate. See [voice setup](docs/setup.md#5-start-the-desktop-and-choose-your-shortcut).
  Existing permissions and shortcuts are preserved. No migration or new
  dependencies are required. Microphone capture still requires activation.

- Improved tool-free answers, structured lists and code-only replies.
  Added local language helpers, topic guidance and handling for local Qwen3
  templates that leave reasoning open when producing JSON. See [answer
  quality](docs/answer-quality.md) for limits and references.
- Added spoken clock times for ZENO alarms. The existing reminder queue,
  awareness permissions, quiet hours and polling apply. No new configuration
  or migration is needed. [Setup and delivery](docs/setup.md#answer-formats-and-in-app-alarms)

- Added opt-in weather and sports lookups and session-only watches. Existing
  profiles start with both new permissions off. See [setup](docs/setup.md#live-answers-from-source)
  for desktop alert settings. No migration or new dependency is needed.
- Added local short request drafts and timed movement suggestions. Improved
  sentence constraints, recipe answers and routing for text-only requests.
  Timers accept seconds, with delivery still subject to awareness polling.
- Recorded [first attempts on 120 new requests](docs/live-evaluation.md)
  separately from earlier prompt replays and automated tests.

## 0.3.0-preview

- Update by quitting ZENO and running the newer unsigned Windows preview.
  Restore previous preview now downloads the verified 0.2.1 installer.
  No new dependencies, environment variables or profile migration.
  See [evaluation results and limits](docs/everyday-evaluation.md).

- Ask local Ollama to draft a document and save it as a new text or Markdown
  file in one request. Existing Local Ollama and Files and folders permissions
  are required. The model cannot choose a different path or issue actions here.

- Combine supported apps, system checks and project setup in one ordinary
  request. Create named notes, checklists and subfolders without AI. Existing
  access settings apply. Earlier steps can remain if a later step fails.

- Added minute/hour timers and clock reminders using the existing reminder store.
  No migration is needed. Delivery depends on ZENO running.

- Answer arithmetic, percentages, bill splits, unit conversions and calendar
  questions locally without a reasoning provider. No new dependency or account.

- Added a standalone ZENO website with everyday command examples, an interactive
  cleanup walkthrough and a roadmap. Reviewed `docs/setup.md`. The website links
  to the existing preview and changes no installation steps or desktop settings.

## 0.2.1-preview

- Chat and commands now share the island's microphone, shortcut and text field.
  The Assistant / Just talk switch has been removed. Use `Chat:` for an explicitly
  conversational turn or choose **Just talk** in the dashboard. Restart the source
  app or install the updated Windows preview. No settings migration is needed.

- Centered the compact island's wordmark and status with the orb and microphone.
  Setup review found no changes to the controls, settings or installation steps.

## 0.2.0-preview

- The source desktop can monitor configured sources from startup and suggest a
  next step when idle. Scheduled Crossref watches persist across restarts and
  include publication links. Enable proactive desktop delivery in .env and
  select sources in App access. Existing profiles gain a research schedule
  table automatically.

- ZENO handles advice and brainstorming in conversation and can suggest example
  commands using the current app access settings. Conversational openings such
  as “I'd like you to” also work for desktop commands. Reviewed setup: existing
  model, permissions and launch steps apply with no migration.
- Wake mode recognizes two merged transcriptions of “Hey ZENO”, and voice
  preference commands accept speech-recognizer hyphens. Coding proposals
  include a bounded selection of approved snapshot text so the provider can
  edit existing files when shell reads are unavailable. No migration required.

- The island now finishes its startup animation when music is playing. On
  first setup, the dashboard follows the island and starts its wordmark intro
  when visible. These timing fixes require no settings change or migration.

- On Windows, **Open workspace** recovers a dashboard hidden by the launcher's
  window settings. Running the updated launcher again restores an existing
  dashboard in the same session. No new dependencies or migration.

- ZENO Desktop now plays a silent 1.8-second island intro at launch and a
  1.6-second wordmark animation the first time the dashboard opens. Restoring
  either window skips the intro. Turn off Windows animation effects to skip
  both at startup. Quit ZENO and run the updated Windows preview installer,
  or restart from the updated source. No new dependencies or data migration.

- Windows setup respects the Windows `ZENO_DATA_DIR` variable for speech downloads and includes the local-AI verification script. The rollback shortcut restores the preceding preview.
- Setup diagnostics and voice previews no longer prune history. The voice preview uses a neutral greeting. The source checkout's optional login task now requests standard user privileges.

- The collapsed island gives the exit button's space to track details and status. Hover over the idle or music island to reveal Exit.
- Desktop voice now explains when its local recognizer cannot load. The setup guide includes the recovery command and restart step.

- Reduced the collapsed island footprint for idle and music playback. Hover still opens the full controls. This visual adjustment needs no setup changes.

### Windows preview 0.2.0

- Added selectable Desktop cleanup moves, persistent screenshot rules, cleanup undo, step outcomes, email-step recovery, first-launch checks, island reminder countdowns and local routines. The Windows installer includes a rollback shortcut. See the setup guide for permissions, storage and upgrade details.

- Updated the Windows x64 preview download to include command corrections, voice feedback, file verification and searchable Activity. The installation steps are the same.

- Activity searches session requests and replies. Edit request restores a typed request, its mode and its coding project for review before resubmission. These dashboard controls require no setup changes.

- File creation verifies the published file and its size. Folder creation distinguishes an existing folder from one created by the request, including simultaneous requests. No setup changes are required.

- Improved follow-up handling during folder naming and email composition. Desktop voice now shows when recording finishes and how to interrupt playback. These changes use existing controls and require no setup changes.

- Reduced transparency on the dashboard's dark panels. Setup steps are unchanged.

- Adopted MIT for ZENO’s original code and included the license in Windows setup. The README now demonstrates the desktop organizer’s approval flow.

- Added a local desktop organizer for typed and voice commands. Enable Files and folders, then review the suggested moves before applying them.

- Protected the app and data folders from file tools, restricted coding subprocess credentials, and scoped diagnostic listings to file access. Browser sessions use tab storage and only approved commands extend inactivity time. Online playback and microphone transcription now require separate opt-ins after upgrade.
- Keyboard and mouse commands check the selected window. Windows lock and disconnect notifications revoke browser access. Server-generated passphrases and signing keys last for the process.
- Remote requests recheck the grant before individual actions and before sending results from a pending task.
- New activity files use the per-user profile. Set `HISTORY_RETENTION_DAYS` to expire generated audit files, task reports and screenshots on launch. The setup guide describes migration and browser re-pairing.
- Windows setup prepares dependencies separately before switching environments. GitHub checks both the Python suite and the installed desktop, including an installed-source comparison.

- Removed superseded implementation plans, historical design-review notes and unused screenshots from the repository. Reviewed the setup guide: installation steps and runtime dependencies are unchanged.

- The voice setup guide now explains how to select and preview your own voice across all three speech providers.

- Added optional ElevenLabs speech for replies with a provider voice ID and personal API key. It uses the dashboard’s online speech permission and falls back to Windows speech when unavailable.

- Replaced the dashboard ribbon with Serafim’s Violet Swirl animation. The background works offline and follows the existing accent cycle and reduced-motion preference. The desktop uses native smooth scrolling, and the swirl holds its frame while panels scroll.

- Browser control requires a fresh PC-issued code and Windows consent. Access
  defaults to playback only, ends on a time limit or desktop lock, and uses
  loopback unless an HTTPS tunnel is explicitly requested. Existing browser
  sessions must pair again. See the browser instructions in `docs/setup.md`.


- Ordinary file commands block credential locations and protected folder trees.
  File reads stop at 200 lines or 64 KiB and identify truncated previews.
- Close-app requests ask one visible window to close and allow the application's
  usual save prompt. Ambiguous requests ask the user to focus the intended window.
- New diagnostic logs omit action arguments; audit logs and saved task reports
  record outcomes without copying free-form action descriptions or file text.
  Existing log files are retained. Custom log directories are created at startup.

- Dashboard buttons shimmer on hover and keyboard focus, and Run task has a
  rotating accent border. Expanded island action buttons show a matching sheen.
  Reduce motion disables these effects. Setup reviewed; no setup change is needed.

- The dashboard moves a persistent ribbon layer during cursor tracking and the
  compact island repaints its orb independently, reducing flicker. Setup reviewed;
  restart ZENO after updating.

- The island icon and expanded voice orb follow the cursor with highlights from
  the dashboard's synchronized ribbon palette. Setup reviewed; no configuration change.

- Added an unsigned Windows x64 preview installer with private Python, optional
  model setup, Start menu integration and uninstall support. The README links
  directly to the EXE, checksum and manual installation guide.
- The black dashboard now has flowing ribbons that bend toward the pointer.
  The ribbon and gradient buttons share an accent that changes every 16 seconds.
  Reduce motion freezes the background and palette.

- The desktop island is pinned to the top center of the primary display and can
  no longer be dragged.

- Moving the cursor off the expanded island immediately starts a gentler
  460 ms closing animation. Setup reviewed; no configuration change is needed.

- The docked island curves slightly outward where it meets the screen edge.
  Setup reviewed; this is a visual change only.

- The island now meets the top of the monitor with no transparent gap or
  horizontal border across its top edge, including during expansion.

- The desktop island has square upper corners and rounded lower corners at its
  existing sizes. Setup reviewed; the shape changes only how the window is drawn.

- Music now has a dedicated black pill that expands on hover into a player with
  album art, elapsed and remaining time, and Windows playback controls. Restart
  desktop mode to load the new layout.

- The native island shows the current track, artist and playback timeline for
  supported Windows players. Compact task updates and microphone capture take
  priority. Enable Media and volume in App access to display playback.

- App access now confirms each switch separately. Changing another permission or
  refreshing the page while a save is pending keeps the selected switch in place.
  Setup reviewed. Reopen ZENO to load the updated dashboard and controller.

- Removed the moving background light and layered backdrop filters from the native
  dashboard to reduce flicker during hover and scrolling. Setup was reviewed.
  Reopen ZENO to load the updated dashboard assets.

- Added App access to the desktop dashboard, with per-user switches for supported
  accounts, applications, device controls, AI services and background sources.
  Fresh profiles require opt-in. Review the setup guide and enable desired tools.
  Configured AI providers can be enabled in a running desktop session.
- Added one-click exit on the island and dashboard. Typing can interrupt reply
  playback. Folder and mail requests can run in sequence. Gmail now retains the
  recipient and content across clarification turns and checks cancellation before
  submitting a send. Reviews accept spoken digits and normalized email addresses.
  The island and dashboard can send the reviewed version with a button when
  speech recognition misses the command.
- Desktop shutdown disposes the dashboard's embedded browser before ending the
  Qt event loop. Setup reviewed. The existing Exit buttons use this shutdown path.
- Fixed trailing command qualifications, polite wrappers, wake/stop handling,
  folder acknowledgements, unverified remote outcomes, steady-noise capture,
  pause/resume semantics and Gmail date filters. Removed broken Aurora links.
  Install updated requirements for Windows media controls. App access settings
  live in ZENO_DATA_DIR; see the updated setup and privacy guides.

- Gmail supports saving drafts with dictated text or an AI-written subject and
  body. A draft preview and its session-specific code control sending.
  Existing read-only connections can opt in using `--connect gmail --gmail-compose`.
- Added on-demand local screenshot interpretation using Ollama's vision API.
  Install the vision model and restart ZENO. The default `OLLAMA_VISION_MODEL`
  is `qwen3-vl:2b`. Screen replies bypass planner memory. Setup, environment
  and privacy documentation updated.

- Added on-demand read-only Gmail searches and numbered email reads through the
  desktop, CLI and remote command handler. Results bypass OS action planning and
  persistent chat memory. Background polling continues to fetch metadata.
  Setup and privacy guides updated. Restart ZENO after updating. Existing
  gmail.readonly connections work, and expired connections need Google sign-in
  again. No new dependency or scope is required.

- Fixed negative and hypothetical requests turning into actions, ambiguous voice
  answers granting permission, and remote folder clarifications losing their
  plan approval. Remote approvals now require the matching action ID. Busy,
  oversized and failed browser requests show a terminal result.
- The local CLI and remote executor now share command ownership in combined
  mode. Cancellation waits for a started system action. Folder moves verify the
  path actually used. Browser and Windows operation failures reach the caller.
  Mute and unmute request the corresponding Windows audio state.
- App launch resolves installed executable names. Coding snapshots filter Google
  OAuth client files and ZENO runtime data. The legacy background launcher now
  accepts its forwarded launcher flag, and CI installs the PDF test dependency.
- Setup reviewed and updated. Reinstall requirements in the ZENO environment,
  remove retired python-jose and ecdsa packages, and refresh remote clients.
  PyJWT uses the existing HS256 key and device claims. The Pillow, oauthlib and
  pyasn1 dependency versions include advisory fixes.

- Fixed command chaining, diagnostic executable selection and file destination
  collisions. File creation and coding edits publish fully written files.
  Literal terminal commands work offline and return the diagnostic output.
  Closing an app targets its exact executable. Explicit remote agent folder
  requests use plan approval.
- Remote sessions now expire while connected. Re-pairing cannot reactivate an
  older token. Device updates serialize across workers, expired login lockouts
  reset, and each connection has its own clarification and chat history.
  The audit dashboard reads a bounded tail and reports unreadable records.
- The island stays open during typing, scrolls on shorter displays and keeps
  its controls on screen during expansion. The dashboard follows live system
  motion changes. Setup reviewed and updated. Restart ZENO to load these fixes
  and sign in again on remote browsers. No new packages are required.

- Thinned the island's chrome border again, from 1.5px to 0.75px, with proportional
  bevel strokes. Setup reviewed: drawing-only adjustment; restart desktop mode
  to load it. No dependencies, configuration or migration changes.

- Halved the island's chrome band from 3px to 1.5px, including its bevel strokes.
  Reflections now travel around the complete perimeter in a faster, seamless
  approximately 12-second loop, with matching start/end colors. Reduced motion
  remains static. Setup reviewed: only drawing changes; restart desktop mode to
  load them. No dependency, configuration or migration change is needed.

- Restyled only the native island's outer shell after the Joly UI Liquid Metal
  Button reference: black center, narrow chrome frame, flowing silver/slate
  reflections and a pointer-driven white glint. Compact, listening and expanded
  views share the finish. Reduced motion fixes the reflections in place; inner
  liquid-glass controls and spotlight tiles are retained. Setup reviewed/updated:
  restart desktop mode; no shader/npm package, setting, account or data migration.
  Native previews are synthetic; microphone/provider checks remain manual.

- Fixed Open workspace leaving a minimized dashboard minimized. The island and
  tray now restore the existing dashboard, and construction failures are logged
  and shown in the island instead of failing silently. Added button-driven first
  open, minimized/closed-window reopening and failed-open retry checks. Setup
  reviewed/updated: quit and restart through Start-ZENO.cmd; launch the GUI with
  normal window visibility. No dependencies, settings or data migration.

- Added the supplied GlowCard/spotlight-card treatment to the native Dynamic
  Island shell, live voice card and controls. One existing pointer timer drives
  a soft radial wash, colored edge bloom and white hotspot; hue follows horizontal
  screen position. Reduced motion disables the spotlight, disabled controls stay
  quiet, and microphone/approval/focus behavior is retained. Setup reviewed:
  restart desktop mode; no dependencies, configuration, accounts or migration.
  Added synthetic native spotlight previews; live hardware/provider checks remain
  manual.

- Applied the supplied LiquidButton glass treatment throughout ZENO's workspace,
  activity, settings, sign-in/approval dialogs, audit page, native tray and island.
  Shared web styling adds frosted layers, inset reflections, focus rings and
  bounded hover refraction; original Qt painting gives native controls matching
  reflective edges. Text remains unfiltered, reduced motion disables press/hover
  motion, and mobile navigation/settings adapt to narrow widths. Setup reviewed:
  restart desktop mode and refresh browser pages; no npm runtime, dependency,
  account, configuration or data migration. Hardware/provider checks stay manual.

- Restyled the native island with an Apple-inspired black pill, soft eased
  expansion, an aurora orb, rounded action tiles and a compact 360px listening
  view. Adapted the Dynamic Island patterns found on 21st.dev into original Qt
  painting; no React source, remote assets or new dependencies are shipped.
  Waveforms use measured capture levels and reduced motion keeps them static.
  Existing approvals, commands, focus rules and dashboard routing are retained.
  Setup reviewed and updated: restart desktop mode; no account, configuration or
  data migration. Added reproducible synthetic native previews; live hardware
  and provider checks remain manual.

- Added local Ollama reasoning and opt-in free-tier Gemini-to-local routing.
  Cloud calls default off; an existing key alone no longer enables them. Free
  cloud requires explicit confirmation of a billing-disabled Free-tier project,
  allows only reviewed Flash models and excludes hosted paid tools/cache options.
  Quota/auth failures fall back locally without retries. Local text, structured
  routing and planning preserve action validation; local text models cannot see
  screenshots. Added local runtime startup, diagnostics and a text-only smoke
  command. Local speech defaults to SAPI/faster-whisper without online fallback.
  External coding now requires separate CODING_ALLOW_EXTERNAL opt-in; it is not
  covered by the free-tier routing policy.
  Setup updated for Ollama/model downloads, speech dependencies, model storage,
  deadlines, account/privacy checks and explicit existing-.env migration.
  Live cloud billing/quota and hardware voice checks remain manual; no release
  or licensing decision is made.

- Replaced the microphone-active overlay with a reference-inspired slim black
  listening island, left-aligned label, cyan glow and level-reactive bars.
  Removed screen-edge lighting; click the listening island for controls, while
  approvals remain automatic. Reduced motion keeps capture feedback static.
  Setup and desktop guides updated: restart desktop mode; no new dependencies,
  settings, accounts or migration. Live microphone/provider checks remain manual.


- Added original JARVIS/Siri-inspired interaction refinements: Focused/Warm/Balanced
  assistant profiles, an island conversation-only toggle, focused Escape handling,
  a grounded capability guide, a state-reactive native orb and phase-specific copy.
  Actual microphone callbacks gate live capture feedback. Fixed native dashboard
  mode-selector pointer access. Setup reviewed/updated: restart/refresh; no new
  packages, accounts, voice models or environment settings. Explicit profile choices
  persist in existing memory; mode is session-only. Live hardware/provider checks
  remain pending; no commercial release or license decision is declared.

- Added Just talk mode for native/browser text and native on-demand voice, with
  a tool-free companion route, contextual conversational tone, synthetic examples,
  language matching, nonexclusive support and safety instructions. Added explicit
  conversation-style preferences and session context clearing. Memory changes
  now require direct instructions rather than incidental phrases. This configures
  the existing Gemini model; no fine-tuning, private-chat collection or new model
  is introduced. Setup/privacy/launch readiness reviewed for controls, saved style,
  provider context and pending human safety/quality evaluation; no new dependencies.

- Added a native coding-workspace specialist using an installed, signed-in Codex
  CLI independently of Gemini. Island requests and dashboard Coding task mode
  accept a literal project folder, read tutorial/source context, propose code and
  apply approved text changes with backups, stale-edit checks and read-back
  verification. Optional PDF support uses requirements-coding.txt; DOCX uses the
  standard library. VS Code launch is requested after saving. No training,
  generated-code execution or runtime test loop is performed. Setup/privacy/launch
  readiness reviewed for account/configuration, OneDrive roots, retained run data
  and pending real provider/OS checks. No settings migration is required.

- Redesigned the native island around OriginKit-inspired ribbon motion, reflective
  glass accents and a cursor ring field. Added icon-based quick-action tiles,
  animated button highlights and a footer; input/approval panels grow to fit.
  Hover expansion/collapse, focus rules, microphone lifecycle and the separate
  dashboard are retained. The effects are original Qt implementations rather than
  imported web source. Lucide 0.468.0 SVG icons and their ISC/Feather notices are
  bundled. Setup guide reviewed/updated: restart; no new packages or migration.


- Added a Glance-inspired matte-black island/workspace design, compact voice
  card, colored listening rim, measured level visualization and input-transparent
  screen-edge light with an entrance bloom and reactive pulse. Dashboard remains
  a separate window. Actual stream-open/close callbacks now control mic feedback;
  opening/permission failure, Stop and capture closure cannot leave it active.
  Reduced motion keeps a static capture indicator. Setup reviewed and updated:
  restart/refresh; no extra dependencies or settings migration. Visual previews
  simulate microphone activity; no live mic/provider success is claimed.


- Added Aurora's reference-inspired Edge light style: dark desktop, animated
  perimeter glow, stacked floating lyrics, subtle clock and compact song footer.
  The mini-overlay defaults to transparent. Timed words retain their actual
  timestamps across visual rows; reduced motion disables drifting/pulsing. Select
  Edge light once on upgrade, retaining older styles and per-song presets. Setup
  reviewed/updated; restart required, no new dependencies or ZENO migration.

- Fixed Aurora desktop ambience covering icons: host its window below Explorer's
  icon layer, supporting classic WorkerW and Windows 11 raised desktops. Invalid
  layouts hide the canvas; no icon/wallpaper settings or Explorer restarts required.
  Restart Aurora to replace the old overlay. New-song lookups now survive cooldowns
  and automatically retry transient failures with capped backoff. Equivalent
  recordings on different album releases are selected automatically. Setup and
  diagnostics updated; no new dependencies, credentials or ZENO migration.

- Fixed Aurora lyric lookup for direct endpoint failures with one bounded search
  fallback. Accept up to five seconds of duration difference while retaining title,
  artist and album checks. The reported Spotify recording had available lyrics but
  a four-second provider duration mismatch and a direct endpoint 503.
  Added a shared click-through desktop ambience canvas, cover artwork, brighter
  artwork palettes and late-artwork retries. Player choice and desktop visibility
  persist; `--desktop` and `--player` are documented in setup. No wallpaper, startup
  or ZENO settings are changed by installation. Provider availability still varies.

- Extended standalone Aurora with opt-in LRCLIB lookup, strict recording matching,
  bounded/cancellable requests, cached/imported lyrics and per-song presets. Added
  enhanced-LRC word highlighting, smooth artwork palette transitions, draggable
  translucent overlay, source selection, tray and opt-in Windows startup. Added
  unsigned portable build and isolated smoke commands. Setup reviewed/updated for
  Aurora storage, privacy, startup and build paths; no ZENO migration or credentials
  changed. Spotify play/pause and YouTube Music in Chrome were checked; the latter
  loaded artwork and 47 timed lyric lines through the full app path. Fixed selected
  player preservation when recreating the reader and tolerated malformed cache origins;
  full player smoke tests and distribution rights remain pending. Secure Windows
  lock-screen replacement is unsupported, not marked complete.

- Added an independent Aurora desktop prototype under `standalone/aurora`, with
  silent sample lyrics, local LRC imports, artwork-derived colours, appearance
  controls, fullscreen and an optional Windows media-session reader. It has its
  own environment/launcher and no ZENO runtime dependency. Setup reviewed and
  linked to its guide; no ZENO environment variables or account migration needed.
  Online lyrics and partial player verification were subsequently added above;
  secure lock-screen rendering remains unsupported. This is not a product release.

- Fixed unbounded SDK retry work behind reasoning timeouts: pass transport
  timeouts and disable nested retries; bound the fallback chain to a 36-second
  application budget with 12-second attempts. Report overload/timeouts, rejected
  credentials, quota and model failures distinctly without logging provider
  response bodies. Failed desktop reasoning is marked AI unavailable, with an
  explicit island Retry action; it is no longer recorded as a successful answer.
  Setup reviewed and updated: restart, no new credentials/dependencies/config.
  Live diagnostics found Gemini 503/timeouts; provider recovery is unverified.

- Removed the legacy white desktop assistant/settings window. The black dashboard
  is now the only full desktop window; its Preferences page includes shortcut
  recording/disable, microphone, pause, spoken replies, privacy information and
  Quit. Island Settings and tray Preferences open that same window. The compact
  island remains separate. Existing desktop.json settings are preserved; busy
  tasks block settings changes and shortcut conflicts preserve the old binding.
  Setup/desktop guides reviewed and updated: restart ZENO, no new dependencies.


- Separated the compact desktop island from the full dashboard. Dashboard opens
  only from its button or tray menu, in a separate resizable window sharing the
  same controller. Closing it leaves the island active. Qt WebEngine loads lazily.
- Fixed hover-away collapse using actual cursor coordinates across child controls:
  550 ms delay, smooth transition, preserved typed drafts and ongoing tasks.
  Pending approvals remain expanded. Strengthened the smoothed cursor highlight.
  Setup/desktop guides reviewed and updated; restart desktop mode, no settings
  migration or additional dependencies beyond the previous dashboard update.


- Replaced the island's small native content panel with the actual shared dashboard
  HTML/CSS/JS and glass artwork, including navigation, composer, conversation,
  activity, approvals, telemetry and media controls. Added a restricted local
  WebChannel bridge to the existing desktop controller; no HTTP server or token
  is required. Hover expands to a screen-fitted dashboard; reduced motion also
  disables native expansion. Dashboard session data stays in memory.
- Setup updated: quit ZENO and reinstall `requirements-desktop.txt` before
  restarting. Adds pinned PySide6-Addons and PySide6-WebEngine alongside Essentials.
  Native voice and task execution retain their existing behavior; provider and
  microphone smoke checks are still manual. No commercial readiness claim.


- Desktop island now mirrors the dashboard's charcoal glass layers, silver
  borders and white actions, with cursor-following lighting, drifting ambient
  highlights and a smooth, reversible hover expansion/content fade. Hidden
  islands stop their visual timers. Setup guide reviewed and updated: restart
  desktop mode; no new dependencies or settings migration.

### Added

- Floating activity panel glass styling: neutral translucent surface, faint
  border, soft shadow and muted monochrome voice bars. Setup reviewed: no installation or
  configuration changes; restart ZENO to see the updated styling. This is a
  painted glass effect, without native desktop background blur.

- Non-activating floating desktop panel with live microphone levels, recognized
  command, response and stage indicators; automatically hides after completion.
- Adjustable end-of-command pause: 0.6s default, 0.9s balanced or 1.4s relaxed.
  Speech-model loading overlaps recording; per-stage latency is logged locally.
  Setup guide reviewed and updated. Restart desktop mode to use these changes;
  no new dependencies or credentials are needed. Existing settings adopt 0.6s.

- Native Windows press-to-talk desktop app with a user-selected global shortcut,
  Apple-inspired settings, typed fallback, microphone choice and system tray.
- The same shortcut cancels recording, speech and remaining task steps. Started
  OS calls drain before another request; completed changes are not undone.
- Desktop approval cards with request-bound responses, expiry and high-risk
  double confirmation; uncertain recognition becomes a draft for user review.
- Optional local wake-word conversation windows and headphone speech interruption
  for the CLI, with local-only standby recognition and uncertainty handling.
- Setup, privacy, support, security and commercial launch-readiness documentation;
  contribution/agent instructions and PR checks require setup review with changes.
- Windows CI and local documentation validation.

### Setup and upgrade notes

- Existing users must install `requirements-desktop.txt` to use `--desktop`, then
  choose a shortcut. `Start-ZENO.cmd` opens desktop mode without a terminal.
- The desktop Qt dependency is pinned to the version used for development checks.
- Install `requirements-speech.txt` and run `--setup-speech` for the local model;
  install `requirements-awareness.txt` for neural voice/account integrations.
- `WAKE_WORD_ENABLED`, `VOICE_FOLLOWUP_SECONDS` and `VOICE_BARGE_IN` are documented
  in `.env.example`. Desktop activation uses its shortcut instead of a wake word.
- The example ngrok token is now empty so a fresh installation does not try to
  authenticate a tunnel using placeholder text. Existing configuration is preserved.
- Upgrade by quitting ZENO, pulling without discarding local edits, reinstalling
  selected dependencies and comparing `.env.example`; see `docs/setup.md`.

Licensing remains undecided. No commercial product release is declared here.

### Glass workspace and backend integration

- Added the responsive champagne glass workspace, cursor illumination, editable
  voice drafts, session activity, preferences, exact approvals and live telemetry.
- Added bounded web agent planning, interruption, media commands and task progress.
- Preserved the latest device registry, native desktop, awareness and contextual
  conversation work while merging the web interface. Browser authentication now
  supplies a stable random device identity; revoked connections are rejected.
- Web commands explicitly signal completion so intermediate results do not make
  the composer available while a multi-step command still runs.
- Setup reviewed and updated in docs/setup.md. Restart the server and refresh the
  browser; old sessions may require sign-in. Existing credentials remain in .env.
  No frontend build step is required. Hardware/provider and commercial-release
  checks remain outstanding in the launch-readiness guide.

### Monochrome web theme

- Replaced champagne colours with a high-contrast black, white and silver palette,
  including monochrome hero artwork, cursor lighting, controls and dialogs.
- Setup reviewed: no dependencies, configuration or backend changes. Refresh the
  browser after restarting an older server to load the updated stylesheet.

### Persistent desktop island

- Desktop mode now starts with an always-on-top monochrome island. Hover expands
  it for voice start/stop, typed requests, replies and request-bound approvals.
- Shortcuts no longer open the main window. Settings remain available from the
  island and tray. Closing settings leaves the island accessible.
- Idle completion collapses the island instead of hiding it. Uncertain speech
  remains a draft; pending approvals stay visible with the complete prompt.
- Setup and desktop guides updated. Restart desktop mode to apply. No dependency,
  credential or automatic Windows-startup changes are needed.
