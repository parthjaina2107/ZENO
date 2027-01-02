# Windows setup guide

## Optional 0.9.0 verification from source

For a timed check of reminder delivery to the desktop reply handler,
run `.\.venv\Scripts\python.exe scripts/check_reminder_delivery.py`.
Allow about two minutes. The check uses temporary local data and no
system tray, live account or microphone.

To prepare the English [voice trial](assistant-acceptance.md#scoring-a-physical-voice-trial),
run `.\.venv\Scripts\python.exe scripts/score_voice_trial.py --kit "$env:TEMP\zeno-trial-en-01"`
with a new folder name. The kit contains instructions, 20 prompts,
four fictional files and a blank score sheet. It never records audio.
Use it only with a consenting speaker in a disposable Windows account.
Neither script is required for normal desktop use.

For a separate synthetic speech check, use a Windows US English SAPI
voice and a locally installed faster-whisper model. Run
`.\.venv\Scripts\python.exe scripts/check_voice_recognition.py` in the
source checkout with speech dependencies installed. It will not download
a model. It renders fictional prompts to temporary WAV files without
playback, recording, command execution or online transcription. It reports
word differences and decoding times. Use the physical trial for actual
task completion and microphone measurements.

For the optional [five-person comparison](assistant-acceptance.md#scoring-the-usability-trial),
run `.\.venv\Scripts\python.exe scripts/score_usability.py --kit "$env:TEMP\zeno-usability-01"`
from the source checkout using a new directory. Use the moderator guide
and disposable profiles. The script creates fictional documents and an
empty sheet. It does not install either build or observe participants.

## 0.9.0 desktop requests

Quit ZENO and install the updated Windows preview or restart from updated
source. No new model or data migration is needed.
Try these requests by typing or speaking on the desktop.

- “Open both Paint and Notepad.” Follow with “Calculator too.”
- “Open that. Please.” asks which app you mean, even if transcription
  splits the request into two sentences. Name the app to continue.
- After correcting a conditional file lookup to Downloads, you can ask
  “Every morning open Notepad and Calculator” to switch to a routine
  review. This does not schedule launches or open either app.
- After launching an app, “What about Calculator?” asks for confirmation.
  Say “Yes” on the next turn to open it. A different request clears the offer.
- “What's half of 86?” Follow with “Put that figure in Notepad.”
  Check the target editor before approving text entry.
- “Calculate 18% of 750 and put the answer in Notepad” gives a preview
  of 135. Reply “Yes” within 90 seconds to continue or “Cancel” to drop
  it. Notepad and keyboard access still apply. This wording works offline.
  With Local Ollama enabled and a model available, try “Help me figure
  out 15 times 9 and put the result in Notepad”. If ZENO asks you to
  rephrase, use the direct “Calculate” form.
- “Search Downloads for files containing parking permit.” Enable **Files and
  folders** to search locally. For a folder outside Documents, Downloads or
  Desktop, use the folder picker in Assist.
- “How do I bring up Paint?” gives instructions and leaves the app closed.
- Try “What's a quarter of 196?” or “Which files contain museum pass in Documents?”

See the [desktop benchmark](assistant-acceptance.md#090-desktop-benchmark)
for what was tested and how to reproduce the results.

### Suggest a meeting time and draft a reply

Connect [Google Calendar](#05-day-planner-accounts) and enable its App
access switch. In desktop command mode ask “When am I free today?” for
30-minute suggestions or “Find 45 free minutes today”. Choose 15 to 120
minutes. ZENO checks today's primary calendar between 09:00 and 18:00
local time and lists up to three openings. Other calendars, appointments
outside that window and other people's availability are outside this check.

Within 90 seconds, say “Draft a reply with option two” using a displayed
number. ZENO checks the slot again and previews the date, time and UTC
offset. If the account refreshed, a meeting changed or time ran out,
ask for fresh options. The preview needs no Gmail access. It clears
any pending send code, selects no recipient and never books a meeting,
saves a Gmail draft or sends a message.

### From search results to a weekly report

Enable **Files and folders** under **App access**. In desktop command
mode, ask “Find files containing sprint in Documents”. Within 90 seconds,
say “Summarize result two” using a displayed number. For TXT and Markdown
results ZENO quotes up to three matching lines with line numbers. If the
filename matches, the first nonblank lines can also appear. The extracts
are local and may be spoken. Search again after a file changes or a
selection expires.

To prepare a report, use **Assist → Find a file → Choose folder**. Search
and click **Use in weekly report** on one TXT or Markdown result within
90 seconds. ZENO imports that entire note, up to 128 KB of UTF-8 text.
Check **Highlights** and **Next steps**, fill missing details and enter
a week or project name. No file is written until you choose **Preview
report**, check the destination and choose **Save or resume and verify**.
The preview and saved file cite source filenames and line numbers for
unchanged suggestions. Review the citations before sharing. If interrupted,
preview the same inputs and retry with the same name. A changed source
requires a fresh search and review. Existing files are never overwritten.

### Continue with the same tab or invoice

After a verified Notepad entry with Notepad and Keyboard and mouse
access enabled, type `Append " Project Alpha" to the same Notepad tab`
within 90 seconds. Keep the original tab focused and review the new
approval. The leading space is part of the quoted text. This command
does not reopen Notepad or switch tabs. One-time grants do not carry
over. Changed targets or expired references require a fresh request.

After a verified invoice lookup, ask “When is that invoice due again?”
on the next turn. ZENO checks the same file even if a newer invoice
appears. Search again if the original changed.

### Look up an installed app

In desktop command mode, try “Is Visual Studio installed?” or “Find
installed apps named Studio”. Choose **Allow once** to check only this
request or **Always allow** to keep **Installed app lookup** enabled in
**App access → Applications**. The new permission starts off, including
on upgrades. If you previously disabled it, turn it back on in App access.
It grants no permission to open or close applications.

ZENO checks Windows App Paths registrations for your user and the computer.
It matches the program filename, product name and description. Exact matches
appear before partial matches. Up to five results appear, with versions
when available. A partial search means ZENO skipped entries or reached
the scan limit. Try a more specific name to narrow the displayed list.

Some programs have only a Start menu shortcut or a Store registration.
Others run from redirected or network locations that ZENO skips. If no
match appears, check the Windows Start menu. This lookup is read-only.
Numbered results are for comparison and cannot be launched by number.

### Open a registered app

Try “Open installed app Studio” or “Launch installed app named Audacity”.
Use one name without arguments. Built-in names like Calculator keep their
existing launch flow. Other names use **Installed app lookup** to check
App Paths and matching shared Start menu shortcuts. Only direct local
executables under Program Files or Program Files (x86) qualify. ZENO
skips shortcut arguments, redirected paths and per-user installs outside
those folders.

If asked which app, reply “Choose two” within 90 seconds or say “Cancel”.
The lookup may ask again after a one-time grant. Check the application
access group and the full executable path in the separate approval
prompt. Decline unfamiliar paths. Even with access enabled, the discovered
program needs your approval. ZENO checks the selection again and requests
one launch. If the foreground window cannot be confirmed, check the
taskbar before asking again.

## Pillow and PDF reader updates

The 0.9.0 preview now pins Pillow 13.1.0. Quit ZENO and run the
updated installer. For a source checkout, activate the project environment,
run `python -m pip install -r requirements.txt` and check that
`python -m pip show Pillow` reports 13.1.0 before restarting.
No account changes or data migration are needed.

Quit ZENO and run the updated installer. For source installs with PDF
support, run `python -m pip install -r requirements-coding.txt` in the
active project environment and restart. Check with `python -m pip show
pypdf` for version 7.4.2. No settings or file migration is needed.
The standard launcher also blocks Pillow’s unused ImageMath modules.
Screenshot capture still uses Pillow.

## 0.8.2 screen help

Fresh installations have no global shortcut assigned. In Preferences,
click the shortcut field, press a combination and choose Save settings.
Use the [offline practice page](examples-082/screen-help.html) to test.

Enable **Screen reading and capture** under **App access**. Keep the
target app in front and use your global voice shortcut. Ask “Where is
Export?”, “Where is the Print button?” or “Where do I click to export
this?” ZENO looks for enabled, visible Windows accessibility controls
with the requested name. Open the menu yourself first if necessary.

If two to five matches occupy distinct parts of the window, ZENO lists
their positions. Keep the window in front and use the voice shortcut again.
Say “Show control two” to outline the second option. Answer on the next
turn within 90 seconds. If the window, controls or positions change,
ask the original question again. For overlapping or hard-to-distinguish
matches, paste non-sensitive labels in **Assist** or choose **Capture region**
and review the crop yourself.

The outline lasts up to four seconds. Escape or Stop dismisses it.
ZENO never clicks the highlighted control.
If speech recognition hears “X-Sport”, ZENO asks for clarification.
Try the longer phrase “Where do I click to export this?”

Moving the window, changing focus or losing a match ends guidance.
Controls spanning monitors, custom controls and protected windows may
be unavailable. Use **Assist** to paste labels or choose a crop yourself.
No additional model is needed for the outline.

For a rewrite, enable **Local Ollama** and keep a selection of up to
4,000 characters in focus. Use the global shortcut and say “Make this
more professional” or “Explain my selection”. Assist shows the original
and local preview. You can also paste text and choose **Make professional**.
Choose **Clear session** to cancel. For a supported writable Windows Edit
control, enable **Keyboard and mouse** and choose **Replace original
selection in 4s** within 90 seconds. Return to the unchanged selection
before the countdown ends. In 0.9.0 plain-text RichEdit50W controls
also qualify. Windows must expose the selection through UI Automation.
Some classic Edit controls do not support this. Paste text in Assist
instead. For formatted editors, copy the preview manually.

Desktop command mode opens Assist for “Read my screen”. Choose a region
and review it before using local vision. See [Assist](#06-desktop-assist).

## 0.8.1 desktop workflows

Say “Draft a reply, don’t send it” for a local text preview. After
reading an email, the next reply can use a fixed invoice or meeting
acknowledgment for 90 seconds. Without Gmail, try “Draft a reply saying
Friday works”. This clears any previous send code. It never creates a
Gmail draft or sends mail. Existing Gmail compose and send commands
still require their own permissions and review.

In 0.9.0 a failed Gmail connection, permission or draft version check
invalidates the send code. Check Sent and Drafts in Gmail before trying
again. Restore access if needed and review a fresh draft to get a new code.

Ask “Prepare my weekly report from these notes and save it”. In the
report form choose **Choose notes** with Files and folders enabled.
Select up to five UTF-8 TXT or Markdown files, each up to 128 KB.
Plain lines and checked items become editable highlights. Unchecked
items and lines under “Next steps” become proposed next steps. Add a
project name and fill in missing details. Preview, then save. If a note
changes, clear the form and select the notes again.

Alternatively, review your plan in Today and expand **Use items in a
weekly report**. Select task or connected calendar titles to copy as
editable next steps. These are snapshots. Check them before saving.

In desktop command mode, enable **App access → Files and folders**.
Try “Find files containing invoice in Documents”. Search checks file names
and supported text, Markdown, CSV and PDF contents. It lists up to five
paths. Desktop and Downloads are also supported. After an invoice search,
ask “When is the newest one due?” to check the folder again.

In 0.9.0, try “In Downloads, which files contain library card?”,
“Which files in Documents mentioned venue hire?” or
“Find files in Documents that mention venue hire”. Put double quotes
around a literal search like “something” or “the words winter market”
to distinguish it from a placeholder or an introduction to a phrase.

Try “Find the latest invoice in Documents and tell me when it’s due”.
Latest means last modified. If several files tie, reply with the number
shown. An incomplete search blocks automatic selection. Check the quoted
date against the file. Use explicit labels such as “Due date 2040-03-01”
or “Payment due 1 March 2040”. Scanned images require searchable text.

With awareness enabled, say “Remind me the day before at 9 AM” within
90 seconds. In 0.9.0 you can also say “Remind me two days before it’s
due at 4:30 PM” or “Remind me on the due date at 12 PM”.
Choose the due date or one to seven calendar days earlier.
Include AM or PM. If asked to clarify, repeat the full reminder with
the corrected time. ZENO rechecks the source before saving the local
alert. Say “List reminders” to verify it. Keep ZENO running and
the PC awake. Quiet hours and polling can delay alerts.

## 0.8.0 natural desktop requests

With **Windows utilities** access enabled, try “Open Calculator”. The 0.9.0 preview
recognizes both classic and packaged Calculator windows. If ZENO cannot
confirm focus, check the window before repeating the command.

In the 0.9.0 preview, “Launch Spotify and Paint” prefers the known
desktop apps. After an app launch, “How about Paint as well?” asks for
confirmation. Say “Yes” on the next turn to accept.

In desktop command mode try “Can you pull up Note Pad and the calculator
for me?” or “Open Notepad” followed by “And Calculator too”. Try “What’s
18% of 750?”, then “Double that” and “Put that number in Notepad”.
The value sent to Notepad is 270. You can also ask “What’s ten percent
of that?” or “Subtract five from the result”. Each calculation uses the
last plain number ZENO gave you. Follow-ups use
the preceding relevant turn for up to 90 seconds. Ask a fresh question
or use Clear conversation to discard the reference. Short unfamiliar
app requests can use the enabled local model to suggest named apps for
confirmation. No additional model or account is required.

For “Open Notepad only if my report exists”, respond with a direct
file path like Documents/Report.txt. “Actually, use Downloads” changes
the pending folder before you provide the filename. Enable Files and
folders first. ZENO checks for the file without reading its contents.
This condition supports TXT, Markdown, PDF, DOCX, CSV and XLSX files
directly under Desktop, Documents or Downloads.

For first-time named launches and associated Notepad input, the island
can ask for all missing groups together. **Allow once** applies to the
listed actions only. **Always allow** enables each named group for future
use, including closing apps or keyboard and mouse control where listed.
Use **Cancel** to decline. Explicitly disabled groups stay blocked until
you enable them under App access. The permission prompt expires after
one minute. Remote clients cannot grant access.

If a group of launches stops because an app is missing or access was
revoked, fix the problem and say “Resume launches” within 90 seconds.
Alternatively, open the latest request in **Activity** and choose
**Review remaining launches**. Check the list and submit the draft
unchanged within the same time limit. ZENO checks permissions again
and leaves earlier apps alone. If an app is missing and more apps
follow it, say “Skip missing app” to open just those later apps.
After another request or expiry, ask for the remaining apps by name.

This also works with a saved routine of two or more plain app launches
such as `open notepad` and `open calculator`. Use the lowercase command
forms shown here. Changes to the saved list invalidate the retry. Routines
with links, files, close actions or variable inputs require separate
review. If the result of a paste or launch is uncertain, check the
window before asking again. ZENO offers no automatic replay.

Ask “Get me ready for work”. Reply with supported app names, for example
“Chrome and today’s tasks”. This opens them once. After a successful
launch say “Remember that for next time” to save the work preference.
Use “Show my work preference” or “Forget my work preference”. A named
Start work routine retains priority for the exact phrase “Start work”.

In 0.9.0, say “Change my work preference to Chrome, Calculator and
today’s tasks” to review a new list without opening anything. To replace
the draft, say “Use Notepad and Calculator instead”. Check the whole list
and say “Save my work preference” on the next turn within 90 seconds.
“Cancel” leaves the previous list in place. Saving grants no permissions.

“Start work without Calculator” or “Today skip Chrome and today’s tasks”
runs the rest of the saved preference once. These requests leave the
saved list and named routines unchanged. If a name is unknown or isn’t
in the saved list, nothing opens. Check “Show my work preference” and
repeat the request.

Home → Saved actions replaces the Shortcuts navigation item. Existing
routines and their variables need no migration. Use Save for later on
Home after a verified launch. Automatic schedules remain unsupported.

## 0.7.2 voice and app verification

After an uncertain or cut-off command, select **Edit** in the island,
check the text and press Enter to submit, or choose **Retry** to speak
again. Retry records a new phrase. In Test microphone it repeats only
the test. A successful test returns to Talk. For silence check your input
device. For a wrong transcript try the language selector below.
The local speech model and language defaults are unchanged.

Windows desktop setup now includes pywinauto 0.6.9 and the packaged
speech decoder uses av 18.1.1. For a source upgrade, reinstall
`requirements-desktop.txt` and update `av` to 18.1.1 in the project environment.
Enable Notepad and Windows utilities under App access for launch tests.
For typing, also enable Keyboard and mouse. Keep the target window and
tab in focus until the result appears. If ZENO cannot confirm a launch
or paste, check the actual window before trying again.

## 0.7.1 voice and island

Say “Every morning open Notepad and Calculator”. Automatic launches
are unavailable. Choose one of these follow-ups within 90 seconds.

- “Remind me tomorrow at 9 AM” or “Remind me in ten minutes” saves
  one local alert with the app names. You can also say “One-time
  reminder” and give the time when asked. Local awareness must be
  enabled. Keep ZENO running and the PC awake. Quiet hours and polling
  can delay the alert. The alert never opens apps or sites.
- “Save for later” opens a routine for review. “Cancel” drops the
  suggestion without saving anything.

You can also open **Home → Saved actions** directly. Choose apps with
the plus buttons or remove steps, check the name and select **Save
routine**. It will run only on request. Choose its name on Home to
preview it or say “Run routine Morning”. Home also offers the last
eligible launch, a weekly report and file search. Try “Prepare my weekly
report” or “Find files containing invoice” in desktop command mode.
When an app launch is blocked by App access, Home can enable the named
permission group. Review the group first. It stays enabled until revoked.
Repeat the request to launch. Earlier routines need no migration.

For short English commands, choose **Preferences → Speech recognition →
English** and save settings. Hindi is also available for transcription.
Default keeps the existing STT_LANGUAGE setting or detects language
automatically. This setting affects local faster-whisper on the desktop.
Use Test microphone before trying a spoken command. Review uncertain
transcripts before submitting. The small countdown next to the island
microphone opens the reminder when clicked. No new model is required.

## 0.7 reviewed routines

In **Home → Saved actions → Weekly report**, enter a week or project, highlights
and next steps. Enable **Files and folders**. Choose **Preview report**,
check the path and text, then **Save or resume and verify**. The routine
creates a plain text file in Documents and checks the bytes before showing
the draft for review. Nothing is sent. Select **Stop** to interrupt it.
A write already started may finish. Retry with identical inputs to check
that file again. Use a new label for different content. Existing unrelated
files are never overwritten. Leaving Saved actions clears the form.

The first write adds a report_runs table to desktop-workflows.sqlite3.
Older versions ignore this table. No manual migration is needed.

For an optional comparison, enable **Web browser** and expand **Compare
two products** in Weekly report. Both sites must support TLS 1.2 or newer.
Paste two direct public HTTPS product
links and choose **Compare pages**. Use unsigned links without queries,
fragments, credentials or custom ports. ZENO makes read-only requests
without your browser session. Pages must serve UTF-8 HTML up to 2 MB
with og:title, product:price:amount and product:price:currency metadata.
Redirects, private hosts and script-rendered prices are unsupported.
Review the currencies and prices yourself. No currency conversion or
purchase occurs. To include the result, leave both links in place and
preview the report. Saving rechecks both pages and stops if either
response changes, including changes unrelated to the price. Compare
again or remove both links to continue without a comparison.

Open **Home → Saved actions → Routines**. Use **Save last launch as routine** to
load the last eligible group of successful ZENO launch requests, or
choose **Start recording**, ask ZENO to open supported apps, built-in
sites or a standard folder, then click the red **Stop** control. Only
complete eligible groups count, up to 12 steps. A launch means the tool
accepted the request. Check that the app actually opened. Recording
stops when you close the dashboard. Review, name and save the commands.

For a changing path, expand **Edit commands or add inputs**, enter
`open note Documents/{project}/{week}.md` and save the routine.
Use lowercase input names, fill the fields with letters, digits, spaces,
underscores or hyphens, choose **Preview steps** and check each expanded step
before **Run reviewed steps**. Edit and save again to change the template.
Voice shortcuts still work for saved commands without inputs. Each launch
uses the normal App access and approval rules.

## 0.6 desktop Assist

Enable **Local Ollama** and install the local text model described below
(`ollama pull qwen3:4b` by default). Paste up to 4,000 characters, choose
**Use excerpt** on a search match, or enable **Screen reading and capture**
and click **Read selection in 4s**. Switch to the selected text in another
app within four seconds. Windows PowerShell and UI Automation must be
available. Password controls and unsupported selections are refused.

Choose **Explain**, **Rewrite** or enter a target language and choose
**Translate**. Check the preview. Copy it with Ctrl+C, or for supported
standard Windows Edit controls enable **Keyboard and mouse** and choose
**Replace original selection in 4s**. Switch back to the same selection.
Clear session cancels the countdown. Check the edit in the target app.

For text you cannot select, install the local vision model
(`ollama pull qwen3-vl:2b` by default). Open the dashboard on the same
monitor as the text. With screen access enabled, click **Capture region**
and drag a rectangle, or press Esc to cancel. Avoid secrets. Review the
crop before clicking **Read region with local Ollama**. Check recognized
text before using it. Crops above 8 MiB are rejected.

Enable **Files and folders** under **App access**. In **Assist**, choose
a permitted folder, enter part of a name or a phrase, or select inclusive
local modification dates. Press **Search**. For PDF text, source users
need `python -m pip install -r requirements-coding.txt`.
Search checks subfolders, UTF-8 TXT, Markdown and CSV files and the first
20 pages of text PDFs. Use trusted local documents. Scans need OCR elsewhere.
Files over 4 MiB match by name only. Narrow the folder if a search reaches
1,500 entries, 32 MiB of reads or 40 hits. Links and protected paths are
excluded. Clear session, change views or revoke access to discard results.
No search index is stored.

## 0.5 day planner accounts

Use the Windows desktop. Source users need the existing `requirements-awareness.txt`
dependencies. No new model or paid service is required. Both new switches
start off, including on upgrades. For Google Calendar, enable the Calendar API
for a Google Cloud project, configure consent and any test users, and download
a Desktop OAuth client JSON outside the repository. Run
`.\.venv\Scripts\python.exe main.py --connect calendar --credentials "C:\private\client.json"`
and complete the browser prompt for read-only event access. Enable **Google
Calendar** in App access. This is separate from Gmail. For optional follow-up
suggestions, connect Gmail as described in [Awareness](awareness.md) and
enable both **Gmail inbox** and **Gmail follow-ups**. Gmail inbox also
permits existing inbox checks. Compose permission is unnecessary.

Turn off the source in App access, quit ZENO and run
`.\.venv\Scripts\python.exe main.py --disconnect calendar` or use
`--disconnect gmail` to remove that provider's local token, including any
Gmail compose access for the latter. Revoke Google access separately.
The previous preview ignores the new switches and calendar token.

Say or type “Morning briefing”, “Plan my day around my meetings” or
“Evening review” in desktop command mode. The first two check enabled
sources on demand and propose up to three 30-minute blocks between 09:00
and 18:00 PC time for overdue and due tasks. Only the primary calendar is
checked. No events are written. Evening review uses local tasks only.

Open **Today → Plan my day** for a proposed schedule. Select **Morning
briefing** to see priorities first. Review again after changing calendars.
The view expires after five minutes or at local midnight. **Evening review → Move to tomorrow**
changes the due date and clears the old task alert. Use Remind to replace it.
**Open Gmail** needs Web browser access and the matching Google account
in the browser. **Add task** saves the suggested subject locally, even if
you disconnect later. Repeating it finds the same task until deleted.

## Today tasks in the 0.4 source preview

Personal tasks use a versioned table in `awareness.sqlite3` under the active
ZENO data directory. It is created on first use. No account, extra dependency,
model or background monitoring is required. Quit ZENO before backing up
the database. Earlier builds ignore the table and cannot display these tasks.
Today is included in the 0.4.0 preview installer. The public 0.3.1 release
predates this feature. Upgrading keeps your existing profile.

In the Windows desktop workspace, type or say “Add a task to finish the
project report tomorrow. Next step is to check the figures.” Use today,
tomorrow or YYYY-MM-DD. A date alone does not schedule an alert. Try
“List tasks”, “Rename task 1 to Report”, “Mark the report done”, “Show
completed tasks” and “Reopen task 1”. Use the number shown in your list.
When a single task was just selected, “Mark it done” also works. Replies
list up to three matches. Just talk stays conversational. The separate
`task:` prefix still requests agent execution.

Short spoken numbers work too. Try “Resume task one”, “Complete task two”
or “What do I need to do today?” Use a numeric ID if the task title itself
starts with a number.

Ask “What should I work on today?” for overdue and current work. Try
“Remind me about task 1 tomorrow at 9 AM”, “Snooze task 1” (ten minutes)
or “Dismiss reminder for task 1”. Each task supports one reminder. A new
time replaces the old one. Done cancels it and reopening leaves it off.
Task reminders are desktop-only and separate from “List reminders”.
For automatic alerts enable both [desktop alarm settings](#answer-formats-and-in-app-alarms).
Keep the computer awake and ZENO running. Review overdue work after restart.

Open **Today** in the desktop sidebar. Choose **Add task**, enter a title
and optionally a date and next step. Choose **Remind** to set a local
time. The island shows a due count while idle. Click it to review tasks.
**Done** moves work to Completed. Use **Undo** or **Reopen** to restore it.
**Delete** asks before permanently removing a task. Completed tasks remain
local until deleted. Today refreshes while open and never marks alerts read.
The island's **View task** button still opens Activity for a running
desktop request, even if you have work due today.

Use **Attach** on an open task to pick a permitted .txt or .md file. Enable
**Files and folders** and **Notepad** in App access to use **Resume** or
“Resume task 1”. Check the full path before approving. A moved or replaced
note needs to be attached again. Opening a note leaves the task open.
Without a note, Resume reads the saved next step. Detach and Delete leave
the file untouched.

In **Preferences → Saved memories**, choose **Review saved memories**.
Select a fact or preference, edit its value and save, or choose Delete
and confirm. Use Hide to clear the panel. Recall and “Forget my …” use the
exact saved key. If another session changed the entry, reopen the list
before editing. Updated sessions refresh saved facts and preferences on each lookup.
Clear conversation history separately if a past message contains a deleted fact.

The updated source coordinates writes using a small `.lock` file beside
the memory file and another beside `app-access.json`. The same rule applies
to a custom `MEMORY_FILE`. Keep the parent folders writable. Leave these
files in place while ZENO is running. Close older versions before upgrading
because they do not use the locks. Existing profiles need no migration.

The installer places the [MIT License](../LICENSE) for ZENO’s original code in the application folder. Third-party components retain their own terms.

## Live answers from source

Run the updated source and open **App access → Live updates** in the desktop
dashboard. **Weather** and **Sports scores** are separate switches, both
off by default on new and upgraded profiles. Enable only the sources you
want. A one-time lookup requires internet access. No new model, API key,
account or database migration is required. These steps also apply to the
0.3.1 preview installer.

- Try “Weather in Delhi” or “Forecast for Toronto, Canada tomorrow in
  Fahrenheit”. Use a city and optionally a country or region after a comma.
  Check the returned location before relying on it. ZENO does not locate your PC.
- Try “India cricket score”, “Latest Premier League results” or “NBA scores
  for the Warriors”. A fixture can appear without a score.
- For automatic desktop alerts, set `AWARENESS_ENABLED=true` and
  `PROACTIVE_DESKTOP=true` in your active `.env`, review your other enabled
  sources and restart ZENO. Ask “watch weather in Pune” or “watch NBA scores”.
  Use “stop live updates” to cancel both. [Watch limits and timing](awareness.md#live-weather-and-scores)
  and [what leaves your PC](privacy.md#data-flows) explain how this works.

“Write a two-sentence email requesting Friday off. Just show me the text.”
and “Suggest a 5-minute workout” illustrate short drafts and movement
breaks. Use digits for the duration, such as “Suggest a 5-minute workout”,
to use the built-in routine. For recipes like “How do I bake a cake?”,
configure an existing chat provider as described below. A text-only draft
does not need Gmail access. Review generated content before using it.

## Answer formats and in-app alarms

Update the source or install this branch's rebuilt preview and restart ZENO.
Keep your existing model and permissions. General answers need a configured
chat provider. The tested local model is `qwen3:4b`. No new downloads,
settings or data migration are required for this update. Some simple English
requests use [built-in answers](answer-quality.md) without model access.

To receive desktop alarms, set `AWARENESS_ENABLED=true` and
`PROACTIVE_DESKTOP=true` in your active `.env`, review the other enabled
sources, then restart. Say “Set an alarm for seven tomorrow morning” or
“Wake me up at 8:15 AM tomorrow”. Check the local time in the reply or
say “List reminders”. Keep the PC awake and ZENO running. Polling, focus
mode and quiet hours can delay delivery. This is a ZENO notification and
does not create a Windows Clock alarm.

## Everyday requests

These additions are in 0.3.0-preview. Quit ZENO before updating, then run
the new installer or restart the updated source. Existing settings apply.
**Restore previous preview** in 0.9.0 targets 0.8.2. It does not undo changes
made by commands or remove documents created with the new version.

Speak or type “What is 18 percent of 850?”, “Split 750 between 3 people”,
“Convert 5 km to miles” or “What date will it be in 14 days?” These use
local calculations and the PC calendar. Use digits and English unit names
for best results. No model download is needed for these typed questions.

With **Files and folders** enabled, try “Set up a project called Atlas in
Documents”. This adds Notes, Resources and Deliverables. Or choose your own
layout with “Create a folder called Atlas on my desktop with subfolders Photos
and Plans”. Notes and checklists default to Documents. Say “Create a checklist
called Trip with tickets, passport and charger”. Use double quotes around a
note before adding another command, for example
`Save a note called Ideas saying "Plan a walk" then copy it to Desktop`.
New files never replace an existing one. Each step needs its tool enabled.
If a step fails, earlier changes remain. Use normal input without a task prefix.
For a project and a first document together, type
`Set up a project called Fieldwork in Documents then save a note called Goals there saying "Photograph plants" then copy it to my Desktop`.
This creates the three project subfolders, a note in Fieldwork and a separate
copy of the note on Desktop. “There” and “it” refer to this request only.

Try “Open Notepad and Calculator” or “Give me a system report” with the
corresponding app and system permissions. For timers and local clock reminders
keep ZENO running with awareness enabled. See [reminder examples](awareness.md#commands).

For longer writing, install Ollama and the local model, then enable **Local
Ollama** and **Files and folders**. Try “Write a three-day revision plan for
algebra and save it as Revision.txt in Documents”. The model gets the writing
prompt only. ZENO chooses the path from your request and saves new text or
Markdown files only. Review the result for accuracy. This shortcut has no
cloud fallback and does not send messages.

## Windows installer

1. Use a 64-bit Intel or AMD PC running Windows 10 or 11. Connect to the internet
   and allow several GB of free disk space for Python, Qt and model downloads.
   Quit an existing instance of ZENO before installing or updating.
2. [Download ZENO-Setup-x64.exe](https://raw.githubusercontent.com/parthjaina2107/ZENO/3039a4de4176945915127a6b33c6a4821dce8a16/installers/ZENO-Setup-x64.exe).
   This preview is unsigned. To check the download, run
   `Get-FileHash "$HOME\Downloads\ZENO-Setup-x64.exe" -Algorithm SHA256` in
   PowerShell and compare the result with the [published SHA-256](../installers/ZENO-Setup-x64.exe.sha256).
   If your organization blocks unsigned apps, use its approved installation process.
3. Double-click the EXE. Local speech recognition is selected by default.
   Select **Install Ollama and download qwen3:4b** for local AI reasoning.
   That option uses Windows App Installer (winget) if Ollama is missing and
   downloads several additional GB. Leave speech unchecked for a text-only start.
4. Click **Install**. Keep the setup window open while it downloads the private
   Python runtime, verified packages and selected models. Choose **Open ZENO
   Desktop** on the last page. Later, open it from Start.
5. On first launch, the workspace opens to **Getting started**. Choose permissions in **App access**. Enable System information for the offline battery command, Microphone for the spoken phrase test, or Local Ollama to check the installed model. Select **Finish setup** when ready. The checks remain available in Preferences.
6. If setup fails, read `%TEMP%\ZENO-setup.log`. Check network access to PyPI
   and GitHub, and to Hugging Face or Ollama for the selected models. Retry
   setup or deselect the failing model and add it later using the steps below.
   If the EXE itself cannot run, use the manual installation path.

The installer uses `%LOCALAPPDATA%\Programs\ZENO Desktop`. To update, quit
ZENO and run the newer installer. To uninstall, open **Settings → Apps → Installed
apps → ZENO Desktop → Uninstall**. The uninstaller removes its runtime, application
files and shortcuts. User-created files, settings and speech models in
`%LOCALAPPDATA%\ZENO` are retained, as are Ollama and its models. Review the
[data locations](privacy.md) before removing personal data.

For commands in this guide that use `.\.venv\Scripts\python.exe`, EXE users
can first run `Set-Location "$env:LOCALAPPDATA\Programs\ZENO Desktop"` in PowerShell.
The installer includes its own Python. For another supported Windows x64 PC,
download the EXE there and run setup under the intended user's Windows account.
If you set the Windows environment variable `ZENO_DATA_DIR` to an absolute folder
before running the installer, it downloads the speech model into that profile.
The installed application includes `scripts\local_ai_smoke.py` for checking local reasoning.

Keyboard and mouse input checks the focused window before dispatch. Focus the intended app before issuing an input command. A click outside its window is declined.

ZENO file commands cannot access its program or private data directories, even inside an allowed Desktop folder. Choose a separate project subfolder for coding. The terminal directory listing needs both file and terminal access, and defaults to the Desktop. Browser pairing credentials last for one tab; reopen the audit page in that tab.

File reads return a preview of up to 200 lines or 64 KiB. Ordinary file commands
block common credential files, hard-linked files, and tree operations containing
protected files or links. Close-app requests go to one visible window. If several
match, focus the desired window and retry. Respond to save prompts in the app.
Existing logs and task reports may retain private text from older versions;
see the [privacy guide](privacy.md) before sharing them.

## Manual installation

Enable **Files and folders** and ask “Organize my desktop” to review up to ten
suggested moves. ZENO groups named screenshots in Desktop/Screenshots and files
older documents, pictures and archives under Documents/Desktop files by category.
The age threshold is 30 days since the last edit. Check the names and destinations
in the approval prompt. Ask again for the next batch. Cross-drive moves are skipped
with a message. Existing folders, shortcuts and unclassified files stay in place.

1. Install Git and Python 3.11 x64 using [Prerequisites](#1-prerequisites).
2. Open PowerShell and follow [Download and install](#2-download-and-install)
   to create a private environment and install dependencies.
3. Follow [Configure your API key and preferences](#3-configure-your-api-key-and-preferences)
   to create a local configuration and choose your AI runtime. For local speech,
   run `.\.venv\Scripts\python.exe main.py --setup-speech` from the ZENO folder.
4. From that folder run `.\Start-ZENO.cmd`. Open the workspace from the top
   island and choose your permissions under **App access**.

## Existing data and upgrades

New screenshots, task reports, daily audit files, device registrations, memory and diagnostic logs use
`%LOCALAPPDATA%\ZENO` by default. Set `ZENO_DATA_DIR` for a separate profile.
On first use of the default profile, ZENO copies existing saved facts from the old installation
if the new memory file is absent. For a custom profile, copy the memory file you want while ZENO is closed.
Pair your browser again after upgrading. Older audit logs, screenshots and reports stay in the
original installation folder. Review them there and remove them yourself when appropriate.

An explicit `MEMORY_FILE` or `LOG_FILE` still takes precedence. Remove an old
`LOG_FILE=voiceagent.log` entry to use the new per-user default. To expire generated
screenshots, reports and audit files, set, for example, `HISTORY_RETENTION_DAYS=30`
in your private `.env` and restart ZENO. Zero keeps them indefinitely.
The installer stages updated dependencies separately and keeps the previous environment until the next upgrade.
Allow disk space for two runtime environments and quit ZENO before updating.
If an update is interrupted, rerun setup to finish. A previous EXE and a backup of your profile
are still needed for a full version rollback.

For a source installation, follow these steps in PowerShell as your normal Windows user.
Administrator privileges are not required for the usual installation.

## 1. Prerequisites

- Windows 10 or 11, 64-bit. Python 3.11 x64 is the currently tested baseline;
  compatibility with newer Python versions is not guaranteed.
- [Python for Windows](https://www.python.org/downloads/windows/), including the
  Python launcher (`py`), and [Git for Windows](https://git-scm.com/download/win).
- A connected microphone and speakers/headphones for voice use.
- Internet for downloading dependencies and the local speech model. Gemini,
  connected mail and online voice features also need internet at runtime.
- Ollama with a downloaded model for local reasoning, or an optional confirmed
  Free-tier Gemini project. Basic literal commands
  can use the local fallback, and mail accounts are optional.

Confirm the tools are installed:

```powershell
git --version
py -3.11 --version
```

If a command is unavailable, finish installing the corresponding tool and reopen
PowerShell. Use a folder you can write to; the source preview currently stores
some runtime files next to its source.

## 2. Download and install

```powershell
git clone https://github.com/parthjaina2107/ZENO.git
Set-Location .\ZENO
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-desktop.txt -r requirements-speech.txt -r requirements-awareness.txt -r requirements-coding.txt
```

These commands install the base application, desktop UI, CPU speech recognition,
soft online voice and optional awareness/account libraries. Installing an account
library does not authorize an inbox. No virtual-environment activation is needed,
so there is no PowerShell execution-policy change to make.

If you already use [uv](https://docs.astral.sh/uv/), the equivalents are
`uv venv --python 3.11` and
`uv pip install --python .venv/Scripts/python.exe -r requirements.txt -r requirements-desktop.txt -r requirements-speech.txt -r requirements-awareness.txt -r requirements-coding.txt`.
Use either installation method in the same `.venv`.

For CLI-only Windows accessibility tools, install `pywinauto`:

```powershell
.\.venv\Scripts\python.exe -m pip install "pywinauto>=0.6.8"
```

The separate `requirements-optional.txt` also installs the legacy openai-whisper
backend and its dependencies. It is not required for the default faster-whisper
setup above.

## 3. Configure your API key and preferences

Copy the example only if you do not already have a project `.env`:

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
notepad .env
```

ZENO now defaults to **local AI**, with cloud calls disabled even if a Gemini key
is already saved. Install Ollama from its [Windows instructions](https://docs.ollama.com/windows),
then download the text model once:

```powershell
ollama pull qwen3:4b
```

ZENO looks for `%LOCALAPPDATA%\ZENO\ollama\ollama.exe` (portable), then the
standard `%LOCALAPPDATA%\Programs\Ollama` installation, then PATH. Desktop/CLI
startup launches an installed server hidden on `127.0.0.1:11434` with
`OLLAMA_NO_CLOUD=1` if that port is not already in use. It never downloads models
on startup. The server may remain running after ZENO closes; stop its process
when finished. Models normally live in `%USERPROFILE%\.ollama\models`; set
Ollama's own `OLLAMA_MODELS` only if you deliberately choose another location.
An already-running server is not reconfigured; cloud-backed model aliases are
rejected by the request adapter. No Windows login-startup entry is added by ZENO.

If conversation reports that the service is unavailable, check **App access →
Local Ollama** in the active ZENO profile. For a portable install, keep
`ollama.exe` and its accompanying `lib` directory together in the location
above. Restart ZENO and enter `check local model setup`.

Set these values in your existing `.env`, preserving credentials:

```dotenv
LLM_MODE=local
GEMINI_FREE_TIER_CONFIRMED=false
LOCAL_LLM_ENABLED=true
OLLAMA_MODEL=qwen3:4b
OLLAMA_TIMEOUT_SECONDS=90
TTS_BACKEND=sapi
STT_BACKEND=faster-whisper
STT_ALLOW_ONLINE_FALLBACK=false
```

Install `requirements-speech.txt` and run `main.py --setup-speech` once for local
speech recognition (see the speech section below). SAPI uses installed Windows
voices. Existing `.env` speech settings retain precedence: change them explicitly
when upgrading if they currently select online speech. Text input works without
a microphone or cached speech model.

For optional free cloud reasoning, create/check your project in
[Google AI Studio](https://aistudio.google.com/): **billing must be disabled and
the project must be on Free tier**. A key cannot prove billing status. Only after
checking that, set `LLM_MODE=free-cloud-local`, `GEMINI_FREE_TIER_CONFIRMED=true`,
and `GEMINI_API_KEY` to that project's key. Leave confirmation false if unsure.
The default `GEMINI_MODEL=gemini-3.8-flash` and fallback Flash models have free-tier
standard inference listed in [Google pricing](https://ai.google.dev/gemini-api/docs/pricing)
as reviewed on 2026-10-31. Eligibility, quotas and pricing can change; confirmation
is a user assertion, not an automatic billing check or a guarantee of zero charges.
Do not enable billing. No paid model, hosted search/tool or cache option is routed.
On quota/auth failure ZENO immediately tries local AI; other cloud failures have
a bounded retry chain. Local inference has a separate 90-second default deadline.

Simple supported commands still use the local parser first. Chat, interpretation
and task planning can use the downloaded model; all actions retain parameter
validation and permission checks. Qwen3 4B handles text requests. To enable local screen interpretation, run
`ollama pull qwen3-vl:2b` with the installed Ollama runtime. If you installed the
portable runtime under `%LOCALAPPDATA%\ZENO\ollama`, use its `ollama.exe`.
Set `OLLAMA_VISION_MODEL` to select a different installed vision-capable model.
In desktop command mode, ask “read my screen” and choose a crop in Assist.
The separate CLI screen reader captures one primary-monitor image per
request. Local mode sends the image to
the loopback Ollama service for inference. Cloud vision
requires the explicitly enabled free-cloud mode. Free-tier cloud requests can
send conversation context, requested file contents or explicitly requested screen
images to Google; its free-tier terms may allow product improvement use.

A 16 GB RAM / 4 GB GPU laptop is a reasonable starting target for the compact
model, but speed and memory headroom need local checks. No full-size model or
fine-tuning is required. To disable local inference, set `LOCAL_LLM_ENABLED=false`;
with cloud disabled, only the deterministic fallback remains.

Verify local text, structured routing and task planning without recording or
running actions:

```powershell
.venv\Scripts\python.exe scripts\local_ai_smoke.py
```

Restart ZENO after changing settings. Optional Codex coding workflows and
user-requested online integrations are separate from this reasoning router; local
mode does not make those integrations offline or change their billing terms.
External Codex execution now defaults off (`CODING_ALLOW_EXTERNAL=false`). Only
set it true after separately deciding to use that account/service; it is not
covered by the free Gemini restriction. Existing coding users must opt back in.

The desktop does not need an ngrok token. Leave `NGROK_AUTH_TOKEN` empty unless
you deliberately configure a public tunnel. Remote authentication placeholders
are replaced with random secrets when the server initializes; keep those private.

Useful preferences in `.env`:

| Setting | Meaning |
| --- | --- |
| `TTS_BACKEND=elevenlabs` | Set `TTS_VOICE` to your ElevenLabs voice ID and `ELEVENLABS_API_KEY` in your private .env. Enable **App access → Online speech playback**, then restart ZENO. Reply text is sent to ElevenLabs and uses account credits. Test with `.venv\Scripts\python.exe main.py --voice-preview`. |
| `TTS_BACKEND=edge` | Soft online neural voice, with installed Windows speech fallback |
| `TTS_BACKEND=sapi` | Installed Windows speech, without online neural TTS |
| `TTS_VOICE` | Your Edge voice short name or ElevenLabs voice ID |
| `STT_BACKEND=faster-whisper` | Local CPU transcription with an explicitly downloaded model |
| `STT_ALLOW_ONLINE_FALLBACK=false` | Disable Google audio fallback when local transcription is unavailable |
| `STT_LANGUAGE=` | Automatic language selection; set `en` or `hi` to constrain it |
| `AWARENESS_ENABLED=false` | Disable background notification, mail, project and system collection |

Process environment variables take precedence over the project `.env`. A saved
`%LOCALAPPDATA%\ZENO\.env` supplies fallback values when present; blank project
values can mask those fallbacks. Use the project `.env` as the main configuration
for a new source installation. Restart ZENO after changing it.

### Choose a voice for spoken replies

Open the private `.env` alongside `main.py`. For a default EXE installation,
open `%LOCALAPPDATA%\Programs\ZENO Desktop`. For a source installation, open
the repository folder. If `.env` is missing, copy `.env.example` to `.env`.

Choose one speech provider and edit its settings in that file.

| Provider | How to choose your voice |
| --- | --- |
| Windows (offline) | Set `TTS_BACKEND=sapi` and `TTS_LOCAL_VOICE` to the name of an installed Windows speech voice. To list the voices ZENO can use, run `(New-Object -ComObject SAPI.SpVoice).GetVoices() \| ForEach-Object { $_.GetDescription() }` in PowerShell. |
| Microsoft Edge (online) | Set `TTS_BACKEND=edge`. From the ZENO folder, run `.\.venv\Scripts\python.exe -m edge_tts --list-voices` and copy the short name of your chosen voice into `TTS_VOICE`. |
| ElevenLabs (online) | Preview voices in your ElevenLabs account, choose one you have access to, and copy its voice ID into `TTS_VOICE`. Set `TTS_BACKEND=elevenlabs` and put your own text-to-speech API key in `ELEVENLABS_API_KEY`. |

After upgrading from the combined online speech switch, select each permission you want again. Enable **Online microphone transcription** separately if you use Google recognition.

For either online provider, enable **Dashboard → App access → Online speech playback**.
Spoken reply text goes to the selected provider. ElevenLabs may use account credits.

Save the file, quit ZENO and reopen it. To hear your selection, run the following
from the ZENO folder. If an online voice falls back to Windows speech, check
the online speech permission, voice name or ID, and any required account credentials.

```powershell
.\.venv\Scripts\python.exe main.py --voice-preview
```

## 4. Prepare speech and check setup

```powershell
.\.venv\Scripts\python.exe main.py --setup-speech
.\.venv\Scripts\python.exe main.py --doctor
```

The first command downloads the configured speech model to the local ZENO data
directory. Initial download/loading can take time. Run it again if you change
`WHISPER_MODEL`. Normal listening does not download models automatically.

The doctor checks cached model loading and configuration without recording or
reading email. A configured API key or saved account sign-in is not a verified
live connection. Optional voice preview:

```powershell
.\.venv\Scripts\python.exe main.py --voice-preview
```

## 5. Start the desktop and choose your shortcut

```powershell
.\.venv\Scripts\python.exe main.py --desktop
```

After installation you can also double-click `Start-ZENO.cmd` to open the app
without a terminal.

**Start with voice.** In the source build, enable **Microphone** under **App access**.
Choose **Preferences → Getting started → Test microphone**, wait for **Listening**
and say a short phrase. This test displays the transcript without executing it.
For a real request, click the island mic or **Talk to ZENO** at the top of the
workspace. Say “What time is it?” and pause. If you need system information,
enable that tool in App access too. The keyboard shortcut below is optional.
The desktop microphone stays off until you explicitly start voice input.

1. Open **Preferences**, click the shortcut field, press your combination
   and click **Save settings**. Fresh installs have no preassigned shortcut.
2. Use a combination such as Ctrl+Shift+Y or a supported function key. Avoid
   keys used by other apps; NVIDIA may intercept Alt+Z combinations. Fn behavior
   depends on your laptop. Windows-key combinations and reserved F12 are rejected.
3. Open **Voice & microphone** and select an available input device. If Windows
   blocks it, review microphone access for desktop apps in Windows Settings.
4. Press your shortcut once. Wait for **Listening**, say **“what time is it”**,
   then pause naturally. There are 15 seconds to begin and 25 seconds per phrase.
   The island stays fixed at the top center of your primary display. Click the listening pill for
   controls. Hover over the idle pill to see the transcript and progress.
   It returns to its compact size when you move away. An open draft or pending
   approval keeps the panel expanded.
   In **Voice & microphone**, choose the pause before sending: **Quick (0.6s)**,
   **Balanced (0.9s)** or **Relaxed (1.4s)**. Quick is the new default, including
   for existing settings files. Choose Relaxed if your phrases get cut short.
   A two-minute silence is not required; the selected short pause sends the request.
5. Press the **same shortcut while busy** to stop. During recording this discards
   the recording; it does not submit it. Remaining actions and spoken output stop.
6. If recognition is uncertain, choose **Talk** and repeat the request or
   review the editable draft before sending it. If the input fails to open,
   check Windows desktop microphone access, choose a working microphone in
   Preferences and run **Test microphone** again. The source build tries the
   selected device’s native rate if 16 kHz fails.

You can also type a command. Try `open notepad` only after the time query works.
Deletion and shutdown/restart still need approval. Stopping does not undo
completed actions, and an already-started OS call may finish. See the
[desktop guide](desktop.md) for the exact cancellation behavior.

Closing the window keeps it in the tray while the tray is available. **Quit ZENO**
releases the shortcut and exits. Run one desktop instance at a time. Automatic
Windows startup is not enabled by these steps.

### Start ZENO by voice shortcut

In the Windows desktop app, save **Ctrl+Space** in Preferences. This global
binding can override editor autocomplete. Choose another combination if needed.
Keep **Microphone** enabled under **App access** to use voice.
For the installer, use `%LOCALAPPDATA%\Programs\ZENO Desktop` as the project
root below. Exit the helper from its tray icon before updating or uninstalling.
Remove its Startup shortcut before uninstalling. Quit the helper before rollback.

To listen for the shortcut while the desktop is closed, run
`.\.venv\Scripts\pythonw.exe -m desktop.standby` from the project root.
The helper registers the saved shortcut and leaves the microphone off.
Press once, wait for **Listening**, speak and pause. Press again while
busy to stop. After **Quit ZENO**, the helper reclaims the shortcut.

For automatic startup, press **Win+R**, enter `shell:startup` and create
a shortcut named **ZENO Voice Shortcut**. Set its target to
`"<project>\.venv\Scripts\pythonw.exe" -m desktop.standby` and **Start in**
to the project root. Replace `<project>` with the full path. Update both paths
if the project moves. Delete this Startup shortcut to undo automatic startup.
When ZENO is closed, right-click the helper tray icon and choose **Exit shortcut
helper** to stop it for this session. To release the key in both programs,
choose **Disable shortcut** and **Save settings** in Preferences.

The helper shares `desktop.json` and uses `shortcut.lock` in `%LOCALAPPDATA%\ZENO`
or the configured `ZENO_DATA_DIR`. For a direct launch, `python main.py --desktop --listen`
starts one voice request on a new instance. Keep that command out of Startup
because it requests microphone access automatically after the intro.

## 6. Optional email and work updates

The setup above does not connect Gmail or Outlook automatically. Follow the
[account and awareness guide](awareness.md) for Google Desktop OAuth JSON,
Microsoft client registration, notification access and supported commands.

```powershell
.\.venv\Scripts\python.exe main.py --connect gmail --credentials "C:\path\outside-repository\google-client.json"
.\.venv\Scripts\python.exe main.py --connect outlook
```

Run only the provider command you configured. Outlook requires `OUTLOOK_CLIENT_ID`.
Keep the terminal running through sign-in. If a Google localhost callback is
refused, rerun the connect command and use its newly opened browser page; an old
callback is not a standalone web service. Never paste OAuth tokens into issues.

`--briefing` checks live sources and may fetch private metadata; use it deliberately:

```powershell
.\.venv\Scripts\python.exe main.py --briefing
```

For proactive desktop updates, set `AWARENESS_ENABLED=true` and
`PROACTIVE_DESKTOP=true` in your local .env and restart ZENO. The source
launcher starts collection when the desktop opens. Enable **Project and process
monitoring** or **Scheduled research** under App access for the sources you want.
Say `research battery recycling every 24 hours` to create a Crossref publication
watch. The island and system tray show updates between interactions. Focus mode
and quiet hours defer delivery. See the [monitoring and research commands](awareness.md).

## 7. Other operating modes

```powershell
# Local typed requests
.\.venv\Scripts\python.exe main.py --mode local --text
# Local continuous voice
.\.venv\Scripts\python.exe main.py --mode local --calibrate
# Optional local wake-word session
.\.venv\Scripts\python.exe main.py --mode local --calibrate --wake-word
```

Browser access is optional. Start the following command on the unlocked Windows PC.
The browser workspace listens on loopback, including on upgrades with an old
`SERVER_HOST=0.0.0.0` setting. The desktop shortcut and default CLI start locally.

```powershell
.venv\Scripts\python.exe main.py --mode server
```

Open the printed loopback URL on the PC. For a phone, configure your ngrok token
and append `--tunnel` to the command, then open the printed **HTTPS** URL.
A saved ngrok credential alone does not open a tunnel. Direct LAN HTTP is disabled.

1. Enter the host's configured `ACCESS_TOKEN` (or the temporary passphrase printed in its terminal) and the one-use code displayed in
   its terminal within five minutes. Approve the Windows prompt on the PC.
2. The default grant accepts play, pause, next, previous and stop. Enable
   **Media and volume** in the desktop dashboard for playback to work.
3. To allow a broader command session, restart server mode with
   `--remote-control`. The PC owner reviews each incoming command, and also
   reviews actions that require permission. Sending a Gmail draft shows its recipient,
   subject and body for a separate PC approval. Remote prompts time out after 30 seconds.
4. Press Ctrl+C on the host to disconnect. The grant ends after 15 minutes,
   five minutes without an accepted command, or Windows lock, logoff or disconnect.
   ZENO checks the grant again before each remote action and before sending results.
   Restart server mode for a fresh grant after expiry, denial or pairing another device.
   Existing browsers must pair again after each restart. A started OS operation may finish.

In a source checkout, `start_zeno.bat --background` launches the legacy local/server
interface. To run that interface at login with standard user privileges, use
`scripts\register_task.bat`. Rerun the script to update a previously registered task.

## 8. Updating an existing installation

Quit ZENO first. In the project folder:

```powershell
git status --short
git pull --ff-only
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-desktop.txt -r requirements-speech.txt -r requirements-awareness.txt
.\.venv\Scripts\python.exe main.py --doctor
.\.venv\Scripts\python.exe main.py --desktop
```

This update upgrades Pillow and replaces python-jose with PyJWT for HS256 remote
sessions. Update the virtual environment before starting ZENO. In an existing
ZENO-only virtual environment, remove the retired packages with
`.\.venv\Scripts\python.exe -m pip uninstall -y python-jose ecdsa`. For a uv-managed
environment use `uv pip uninstall --python .venv/Scripts/python.exe python-jose ecdsa`
after installing the updated requirements with uv. Keep your existing access token
and JWT signing key. Existing unexpired device-generation sessions remain valid.

If Git reports local changes or refuses the pull, preserve and resolve your edits
before continuing. Do not reset or overwrite them. Compare the updated
`.env.example` with your own `.env` and add new settings manually. Do not replace
your keys or tokens. Read [CHANGELOG.md](../CHANGELOG.md) for setup changes; model
changes require `--setup-speech` again. There is no automatic updater yet.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `.venv` command not found | Run environment creation from the repository root |
| Desktop dependency missing | Install `requirements-desktop.txt` with the same `.venv` interpreter |
| Silent launcher failure | Start `main.py --desktop` from PowerShell to see diagnostics |
| Shortcut unavailable or inactive | Save a different combination; check overlays and that ZENO is running |
| Already running | Run the launcher again to restore an existing dashboard. If only the island has opened, choose **Open dashboard** from the ZENO tray icon. |
| No speech recognized | Check input, Windows permissions, cached model and noise; try typed input |
| Local speech model couldn't load | Run `.\.venv\Scripts\python.exe main.py --setup-speech` from the ZENO folder, then restart ZENO. If setup fails, check internet access and the data directory. |
| Gemini authentication/quota/model error | Check key, accessible model and provider quota; retry a basic command |
| AI unavailable / Gemini 503 | Wait for the service to recover and ask again. Talk always starts a fresh voice request in the source build. Local commands such as `check battery` remain available with permission. |
| Unexpected voice/data transmission | Check `TTS_BACKEND`, `STT_BACKEND` and online fallback before your next request |
| Mail unavailable | Check account setup/status and reconnect; a saved token may have expired |
| Long Stopping state | An in-flight worker is still draining; another task will not start concurrently |

See [support instructions](../SUPPORT.md) for a redacted bug report and
[privacy/storage details](privacy.md) before sharing diagnostics or removing data.

Reasoning requests use an 12-second per-attempt timeout and a 36-second overall
fallback budget. SDK retries are disabled for these calls; ZENO manages retries
and fallback models. The underlying SDK transport also receives the timeout so
abandoned calls cannot keep retrying indefinitely. Worker cleanup may extend
the final return beyond the application budget. Restart ZENO after upgrading;
no credentials, packages or environment changes are required.

## Glass web workspace

The web dashboard is served by the same FastAPI process as `/auth`, `/ws`, and
`/api/devices`; no separate frontend build or API URL is needed. Start it with
`.venv\Scripts\python.exe main.py --mode server`, then open
`http://127.0.0.1:8765` (or your configured `SERVER_PORT`). Your normal `.env`
configuration supplies provider keys; never copy them into frontend code.

After upgrading, restart server mode and refresh the browser. Each launch
requires new pairing, even for a remembered device. The browser sends its
device ID, passphrase and one-use code over the pairing form. The WebSocket
takes the session token in its first message. Keep the data directory writable
for the registry and its adjacent `paired_devices.lock`.

Terminal commands run a single allowlisted diagnostic. Use `run command hostname`
or `run command echo Hello ZENO` for a local check. Shell chains and redirection
are rejected. Use `route print`, `arp -a`, or `ipconfig /all` for read-only
network diagnostics. File creation and copying require a free destination name. Closing an app matches
its exact executable or known app name, such as `close Microsoft Edge`.

Agent task mode supports explicit offline sequences and bounded model planning.
For a multi-word folder name, answer the clarification with `call it Project Notes`.
A remote agent folder request still needs plan approval after that answer. An approval
must include both the request ID and action ID. Refresh older browser clients after
upgrading. Local spoken approvals accept an explicit answer such as `yes` or `go ahead`.
Single command mode preserves the configured routine-action policy. Browser voice
input produces an editable draft: review it and press Run. Voice capture requires
a browser that supports SpeechRecognition and microphone access; typing remains
available. Browser preferences include spoken replies, recognition language, and
reduced motion. Changes to the operating system motion preference apply while
the dashboard is open. The bundled [Violet Swirl](https://21st.dev/community/shaders/violet-swirl-b81565f8-59b7-4860-93cb-bb6e4d950458) background by Serafim follows the cursor and shifts accent
color every 16 seconds. While you scroll, the dashboard holds the current background frame and resumes the swirl when scrolling settles. Reduced motion freezes both the background and the matching
button colors.

See [the UI verification notes](ui-redesign.md) and
[agent implementation notes](agent-task-upgrade.md). Local CLI and native desktop
retain their contextual verified-task workflows, which require configured local or cloud AI for goal
planning. Do not run independent ZENO processes against the same desktop at once.


## Persistent desktop island and separate dashboard

Launch ZENO with normal window visibility using `Start-ZENO.cmd` or the command
below. If the dashboard is hidden or minimized, choose **Open workspace** on the
island. Running the updated launcher again can also restore the dashboard in
the current session. If the dashboard has never opened in that session, choose
**Open dashboard** from the ZENO tray icon.
If dashboard construction fails, the island shows a message and
the application log records the error for diagnosis; the button can retry.

### Desktop opening animations

After upgrading, quit ZENO from the tray and start it again. The island plays
a silent 1.8-second intro on each launch, then shows the current media session
if one is available. A fresh **Ctrl+Space** or `--desktop --listen` launch
plays the same intro, then starts one voice request automatically. Wait for
**Listening** before speaking. If ZENO is already running in the tray, the
shortcut activates voice directly. Hover to open controls immediately. On every regular desktop launch,
the dashboard opens after the island intro, including after setup is complete. Its 1.6-second intro starts when
the dashboard first becomes visible in that session.
Click or press a key to skip it. Restoring a window does not replay either intro.

To skip both from launch, turn off **Animation effects** in Windows accessibility
settings (on Windows 10, turn off **Show animations in Windows**) before starting
ZENO. The dashboard's **Reduce motion** control applies during the session.
No extra setup, model download, account or data migration is needed.

### Using the island

`main.py --desktop` and `Start-ZENO.cmd` start the compact island. Hover opens its
quick-access panel, not the dashboard. Moving the pointer away immediately starts
the closing animation. The panel stays open while you type or review an approval. On shorter
displays, scroll the panel to reach all controls. Drafts survive an explicit collapse. Cursor lighting follows the pointer across the island controls.

Choose **Open workspace** on the island or **Open dashboard** in the tray to open the
full workspace in a separate resizable window. Closing it leaves the island
running. Both use the same desktop controller, without a web server or token.
Choose **Preferences** on the island or **Preferences** in the black dashboard
for microphone, shortcut, pause and spoken-reply settings. The old white desktop
settings window has been removed. Save settings on this page; the existing
desktop.json location and values are preserved. Restart desktop mode to load
this interface update; no new dependencies or migration are required.

After upgrading, quit ZENO and install the optional desktop requirements:

```powershell
uv pip install --python .venv/Scripts/python.exe -r requirements-desktop.txt
.\.venv\Scripts\python.exe main.py --desktop
```

PySide6-Essentials supplies the island. The separate desktop dashboard also needs
the pinned PySide6-Addons and PySide6-WebEngine packages. They are loaded only
when opening that dashboard; CLI/server installations do not require Qt. Keep
versions aligned with `requirements-desktop.txt`. No credentials or settings
migration is needed. Reduced motion in dashboard Preferences applies to both
interfaces for the session. Windows sign-in startup remains unchanged.
See [desktop controls](desktop.md).

## Notch lighting update

Restart desktop mode and refresh the browser to load the matte-black workspace
and compact voice panel. No new dependencies or configuration migration are
required. During actual capture, a wide, slim dark island shows **Listening** on
its left and animated cyan bars on its right. Screen-edge lighting is removed.
Click the listening island to reveal **Stop** and other controls; hovering does
not expand it during capture. Approvals still open automatically. Stop/stream
closure clears the listening view. Reduce motion keeps the indicator static.
The island does not grant microphone access or replace Windows indicators. See the
[interface and microphone lifecycle](desktop.md#reactive-notch-interface).

## OriginKit-inspired island update

The current [liquid-metal outer shell](island-21st.md) uses a black center and
moving chrome reflections across all island sizes. Quit ZENO from its tray menu
and reopen `Start-ZENO.cmd` to load it. **Reduce motion** keeps the metal static.
This changes only local native drawing; no shader/npm package, account, setting
or saved-data migration is required.

The island also adapts the supplied [GlowCard spotlight](island-21st.md): pointer
movement lights nearby edges and action tiles. Quit from the tray and restart
with `Start-ZENO.cmd` or `.\.venv\Scripts\python.exe main.py --desktop` to load it.
Dashboard **Reduce motion** disables this effect for the session. No dependency
installation, React build, account, configuration or data migration is needed.

The current [liquid-glass treatment](liquid-glass.md) also applies to the workspace,
settings, dialogs and audit page. Restart desktop mode and refresh open browser
pages after updating. Keep `server/static/liquid-glass.css` with the bundled UI;
the native dashboard embeds it locally. No React, Tailwind, npm installation,
new account, environment setting or saved-data migration is required.

The newer [21st.dev-inspired island](island-21st.md) supersedes the earlier
visual treatment below. Quit ZENO from the tray and restart with
`.\.venv\Scripts\python.exe main.py --desktop` (or `Start-ZENO.cmd`) to load it.
No dependency installation, account, environment or settings migration is needed.
The listening pill is now 360px wide, capped to the available screen width;
hover still opens idle controls, and clicking opens controls during capture.
Dashboard **Reduce motion** also disables orb drift and waveform motion.

Restart desktop mode to load the redesigned native island. **Open workspace**
opens the existing dashboard separately; **Preferences** opens its settings page.
The island now includes local ribbon/cursor effects, icon tiles and a panel that
grows for the composer and approvals. **Minimize** or leaving the island returns
to the pill. The normal shortcut, voice settings and approval policy are retained.
No package install, browser server, credential or settings migration is required.
Icons and their license are bundled in `desktop/assets/icons/`. Keep that folder
with the desktop sources when copying a checkout. Reduced motion also controls
ribbon and button animation. See [island details](desktop.md#originkit-inspired-island).

## Native coding-workspace update

Install/sign in to a current Codex CLI; VS Code is detected separately. For PDF
instructions install `requirements-coding.txt` in the project environment. Restart
desktop mode, select **Coding task · Codex** and supply a full project folder.
In the source build, enter the folder before pressing **Talk to ZENO**.
The spoken goal uses the selected project and the usual code review process.
Optional settings: CODING_CODEX_PATH, CODING_VSCODE_PATH, CODING_MODEL and
CODING_TIMEOUT_SECONDS (default 900). Existing OneDrive Desktop/Documents roots
are now permitted alongside local file roots; existing shortcut aliases remain
unchanged. No Gemini change, model training or settings migration is required.
Context consent and approved file proposals precede saving. Reports, provider
logs and backups persist in ZENO_DATA_DIR/coding_runs. Generated code and runtime
tests are not executed automatically. See [coding workspaces](coding-workspace.md).

## Companion conversation update

Restart ZENO and refresh the dashboard to get **Just talk** for conversation-only
text and native voice turns. Island/CLI requests can use `Chat:`. Existing Gemini
credentials/models and speech settings apply; no new packages, training dataset,
model download or account is required. Explicit `conversation style gentle` (also
balanced/playful/direct) saves a preference in the existing memory file.
`clear conversation` clears in-process dialogue context, not saved facts or UI/
provider copies. The new mode does not add background listening. See
[companion controls, provider data and limitations](companion.md). No settings
migration is required; general conversation still needs a working provider.

## Assistant experience update

Restart desktop mode and refresh browser pages. Dashboard Preferences now offers
Assistant personality: choose Focused, Warm or Balanced and Apply profile. The
choice persists in the existing memory file; Balanced is the default. In 0.2.1,
the island's text field, Talk button and activation shortcut handle both conversation
and tasks automatically. The mode button is gone. Use `Chat:` for a conversation-only
turn or choose **Just talk** in the dashboard. Escape works while
the island has focus, stopping a request or collapsing idle UI. No new packages,
accounts, environment variables or voice models are needed. Existing speech and
approval settings are retained. See [assistant controls and preview](assistant-experience.md).


## App access and quitting ZENO

Enable **Media and volume** to show the current Windows media session on the
island. Players that publish a timeline show elapsed and remaining time.
Live streams without a duration show playback status. ZENO's current task and
microphone take priority. Hover over the black music pill to expand the artwork,
timeline and playback controls. Previous, play/pause and next follow the player's
supported actions. Select the microphone icon to open ZENO's assistant controls.

Open the native dashboard and choose **App access** in the sidebar. Switch on the
accounts, installed applications and tools you want ZENO to use. New profiles
start with these switches off. For voice, enable **Microphone**. After recording, the desktop shows audio processing and transcription. Select Stop during a spoken reply to interrupt playback. In Activity, search this session's requests and replies. Expand a typed request and select **Edit request** to review it in the workspace before submitting again. For local AI,
enable **Local Ollama**. For folder commands, enable **Files and folders**.
Gmail inbox and Gmail sending have separate switches and still require the
corresponding Google consent. Coding requires **Coding workspace**, **Files and
folders** and the existing external coding configuration. Web and CLI requests
respect the host's selections. Only the native dashboard can change them.

Settings are saved in `app-access.json` inside `ZENO_DATA_DIR`. Changes apply to
subsequent operations, including background polling. Turning off a feature leaves
its provider credentials in place. AI, Windows and OAuth configuration can
independently limit a feature. The switches control ZENO's built-in tools.
Enabling **Local Ollama** starts the installed runtime when local AI is configured.
ZENO checks **Google Gemini** access before each cloud request, including retries.
Restart a running CLI voice session if its microphone was off at launch.
If ZENO reports that it cannot load these settings, close it and move the damaged
`app-access.json` aside. Reopen ZENO and choose the tools to enable again.

Hover over the idle or music island to reveal its exit control. During microphone
capture, click the listening island to expand it. **Exit** on the expanded island
and **Exit ZENO** in the dashboard header close the desktop
app, including its tray icon. During a task, ZENO requests cancellation and quits
after the worker finishes. Exit also shuts down the dashboard's embedded browser.
Closing only the dashboard window hides the workspace.
You can click **Type a request** during speech playback to interrupt a reply and
enter the next command.

Update the project requirements for Windows media controls. Pause and resume now
use the current media session's explicit pause and play operations. Stop remains
available during active CLI work even after a wake window expires.

## On-demand Gmail requests

Connect your Google account using the Gmail steps above, then restart ZENO to load
the current command handler. Ask `check my emails`, `show unread emails`,
`search my emails for invoice` or `emails from alice@example.com`. Say
`read email 1` after searching to read that result. Up to five matches are returned
per search and numbered reads fetch up to 6,000 text characters. The existing
`gmail.readonly` scope covers these reads. If Gmail reports an expired connection,
rerun `python main.py --connect gmail` and finish the new Google sign-in page.
Requests work through the brain's command handler even with background awareness
disabled.

To enable drafting and sending, run the following in the project environment and
approve both Gmail permissions on Google's page.

```powershell
.\.venv\Scripts\python.exe main.py --connect gmail --gmail-compose
```

Ask `write an email to alex@example.com about rescheduling our call` for AI assistance,
or dictate exact wording with `draft an email to alex@example.com subject Meeting body Can we meet Friday?`.
ZENO saves the draft to Gmail and displays the recipient, subject and body.
To send, say `send draft` followed by the six-digit code in that preview.
In the desktop app you can also click **Send reviewed draft** under the preview
after speech playback finishes. Dictating just a number brings back the preview.
The code is specific to the current draft and session. Before sending,
say `Cancel send` or `Don't send it` to clear the pending confirmation.
The draft stays in Gmail. If you interrupted a save, check Gmail Drafts
before trying again.
See [Gmail details](awareness.md#direct-gmail-inbox-connection).

For a multi-turn message, start with `send a mail to my friend`, supply the address
when asked, and then dictate the body. You can also say `create a folder named
Parthz on desktop then send an email to alex@example.com`. The mail step starts
only after folder creation succeeds. Digit-by-digit send codes and single-recipient
addresses spoken with “at” and “dot” are supported. Review the displayed address
before sending.


## Desktop workflows in preview 0.2.0

- In **Preferences → Desktop cleanup**, choose where screenshots should go. Say “always put screenshots in Pictures” to save that choice. Use the dashboard approval to deselect individual files. The island's Allow approves the displayed batch. In **Activity**, select **Undo cleanup** to restore a batch. ZENO skips files that changed, disappeared or would overwrite another file.
- Expand a request in **Activity** to see its steps and their outcomes. If preparing email is unconfirmed after creating a folder, check Gmail Drafts and use **Review email step** to edit that step before submitting again.
- In **Home → Saved actions → Routines**, use the launch buttons or expand **Edit commands or add inputs**. Save and [review it](#07-reviewed-routines) or say “run routine” followed by its name. A routine named “Start work” also responds to that phrase.
- Pending reminders show a countdown on the island while ZENO is running. Click it for the reminder in Activity. Use **View task** for the current request. An approval stays expanded until answered or expired.
- Saved rules, routine definitions, setup status and cleanup recovery paths live in desktop-workflows.sqlite3 in the ZENO data folder. Activity conversations are session-only.
- To update, quit ZENO and run the newer EXE. To roll back this preview, quit ZENO and choose **ZENO → Restore previous preview** in Start. The shortcut downloads and checks the previous installer before opening its wizard. Both versions use the same user profile. After rollback, routines and reports are in Preferences. The earlier version ignores the new recognition language choice.
