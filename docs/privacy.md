# Data and privacy overview

Meeting suggestions read today's primary Google Calendar on demand and
check it again before preparing a local reply. Only time ranges, local
day, expiry and the calendar token file's revision are kept for the
follow-up. Titles and attendees are excluded from reply text. Suggested
times and the preview can appear in Activity or be spoken using the
configured voice provider. This workflow does not contact Gmail.

After a verified Notepad entry with continuing access, the desktop
can retain the window, process and editor accessibility identifiers
in memory for up to 90 seconds. These identifiers do not grant access.
The invoice follow-up uses the selected file path and revision in
memory. Clear conversation discards both references.

For supported indirect calculation requests such as “Help me figure out
15 times 9”, ZENO can pass the wording, including operands, to enabled
Local Ollama for intent classification. The calculator computes the value
locally. The model cannot supply the number or select an editor. Direct
“Calculate” requests use the calculator without that classification.

**Installed app lookup** checks local Windows App Paths registrations
and reads display names and versions from eligible executable files on
request. The desktop checks access before scanning and again before
returning results. It does not save an inventory or send the query to
a search engine or reasoning model. Matching names, filenames, versions
and counts can appear in Activity or be spoken using the configured
voice service. The reply omits full installation paths. Disable the
lookup independently from launch permissions in App access.

“Open installed app” can also read matching shared Start menu shortcuts.
The local choice list holds paths and file identities for up to 90 seconds.
Matching parent folder names may appear in replies. The native launch
approval shows the full path. The launch check compares the foreground
process executable with that approved path.

Native desktop follow-ups keep short-lived references to the previous
number, launch, work selection or pending question. They expire after
90 seconds or clear on a new unrelated turn. Activity can still display
the remaining app names after the retry expires. Resuming a launch
checks permissions again. One-time app permissions
exist only during approved steps. Always allow changes the named groups
in app-access.json. A proposed work preference stays in conversation
memory until confirmed, cancelled, superseded or expired. One-time
exclusions leave the stored list unchanged. A saved work preference stores app names and whether
to show Today in desktop-workflows.sqlite3. Say “Forget my work preference”
to clear it. It contains no permission grants.

The optional Weekly report comparison uses Web browser access to request
two selected URLs directly, once on comparison and again when saving.
Sites see your IP address and request path. No browser cookies, scripts
or signed-in sessions are used. Titles and prices are treated as plain
text. The draft includes both URLs and their product metadata.

Weekly report text stays in the form and the Documents file. Documents
may sync through your Windows account. The local workflow database retains
hashes of the destination and contents and a verification flag so a retry
can recognize the file. Clearing the form does not delete files or receipts.

The desktop keeps the last supported launch group in memory. Opt-in
recording collects eligible ZENO launch actions while its indicator is
visible. It does not record global keystrokes, screen images, arbitrary
URLs, private paths or typed content. Saving writes the reviewed commands
to desktop-workflows.sqlite3. Avoid putting secrets in manual commands.
The usual execution logs and permission checks still apply.

Local reply previews use your dictated words or a fixed suggestion.
Reading Gmail can select a suggestion for 90 seconds without sending
mail content to a writing provider. No recipient is imported into it.

After a file search, ZENO keeps local file references in memory for
selection for up to 90 seconds. A numbered summary can show and speak
matching passages with the configured voice. The summary uses no
reasoning provider. Weekly report imports read the selected TXT or
Markdown notes locally. The saved report includes reviewed text and
filenames and line numbers for unchanged suggestions. Copying task or
calendar titles from Today uses the displayed plan without another fetch.

With screen access enabled, the island records the foreground window
handle, process, thread and bounds for the current request. Explicit
pointing requests check matching accessibility controls locally for
up to eight seconds. No screenshot, pointer input or cloud model is
used to draw the outline. For multiple matches, the next command can use
the requested label, window identity, control IDs and bounds for up to
90 seconds. These choices stay in session memory. A new turn, locking
the desktop or disabling screen access in the dashboard clears them.

Choosing a one-time reminder for a proposed routine stores the reminder
time, an ID and the app names or website addresses as text. The text can
appear in the reminder inbox and notifications. No permission grant or
executable routine is saved by this choice.

Desktop invoice commands search locally. File names and the matching due
date may appear in replies or be spoken. A requested alert stores the
filename, file identifier and reminder time in the local awareness database.
Document text never supplies commands or recipients.

Desktop Assist reads a single requested selection via Windows UI Automation.
Replacement checks the focused control and range again. RichEdit50W
must explicitly report plain-text mode before replacement is allowed.
It skips password controls. Pasted text, selections and excerpts are sent
to local Ollama only when you request a transformation. Review sensitive
content before doing so. The folder search reads permitted local files
on demand. Assist writes no index, chat history or clipboard content.
Clearing the session discards results. A request already sent to Ollama
may still finish.

Region capture hides the dashboard and grabs the chosen rectangle after
the overlay closes. Screen pixels can contain sensitive information even
when UI Automation would refuse a password control. The crop is previewed
in memory. Only **Read region with local Ollama** sends it to local vision.

This describes the current source preview, not a completed commercial privacy
policy. The launch checklist includes the product policy, consent and data-control
work still required. Defaults below are those in `.env.example`; review your own
configuration before using private content.

## Data flows

Calendar uses a separate Windows user-encrypted token in
`accounts/calendar.token` under the ZENO data folder. It requests
read-only event access. [Account setup and removal](setup.md#05-day-planner-accounts)
also cover Gmail.

Day planning fetches primary event times, IDs, titles and availability.
Gmail follow-ups use unread inbox metadata only. ZENO keeps the results
in session memory. Briefing replies can appear in Activity and use the
selected speech provider. No calendar or email content enters AI planning.
Saving a suggested task copies its subject and a hash of the Gmail message
ID to the existing awareness database. Deleting the task removes the link.
Turning off an account leaves explicitly saved tasks in place.

The 0.4 source preview saves personal tasks in the local awareness database.
Recognized task commands stay out of conversation-model context. Task
requests and replies can appear in desktop Activity and use the configured
speech providers. Choose local transcription and playback for private work.
Phone and CLI sessions cannot use these task commands.
Attaching a note stores its local path and file identity alongside the
task. Resume uses a reviewed Notepad launch. Paths can appear in Activity
and action logs. Detaching removes the active reference, leaving the note
and previously recorded history intact.

The desktop memory reviewer reads saved facts and preferences on request.
Deleting an entry removes it from the active saved profile. Earlier messages,
logs, backups and provider copies are unaffected. Clear the conversation
separately to remove recent in-session context. The memory writer no longer
logs fact keys or values when saving them. Updated sessions reload saved facts and preferences on demand.
Older builds may keep cached copies until restarted.

Updated source builds coordinate profile writes using `app-access.json.lock`
and a file named after the memory file with `.lock` appended. These adjacent
files contain no saved facts or permission choices. If removing a profile,
close all ZENO sessions first, including any using a custom memory path.

Weather and Sports scores each require App access. For a recognized weather
lookup, ZENO sends the parsed place name to Open-Meteo geocoding and the
selected city's coordinates and requested units to Open-Meteo forecast.
Use a public city name only. ZENO does not need GPS. For sports, it requests
a league scoreboard from ESPN or the match feed from ESPNcricinfo. Team
filtering runs locally. Hosts receive normal connection information such as
your IP address. A live watch repeats those requests while ZENO runs.

Recognized lookups bypass the conversation model. Unrecognized wording may
use your configured assistant provider. The live watch list and pending
updates are held in memory. Ordinary activity displays and logs can still
include requests and replies. Say “stop live updates” or quit to stop both
watches. Disabling a source prevents new checks and suppresses pending alerts.
It cannot recall an already transmitted request.

The “write … and save it as …” shortcut sends only the writing prompt to
local Ollama. The normal file tool receives the generated draft and the
requested destination. As with other file commands, text and paths may
appear in local history. Review generated content before using it.

| Feature | Data handled and destination |
| --- | --- |
| Desktop recording | Opens only after activation; PCM audio is held for transcription, and recording closes before reasoning/execution/speech |
| Local faster-whisper | Processes audio on the computer using a cached model; setup downloads model files |
| Google recognition fallback | Disabled by default; if enabled, captured audio can go to Google's online recognizer. Set `STT_ALLOW_ONLINE_FALLBACK=false` to disable fallback |
| Local Ollama reasoning | Sends relevant requests/context to the loopback server on this PC; model setup downloads weights, inference does not require cloud |
| Gemini reasoning | Disabled by default; confirmed free-cloud mode sends relevant requests, recent context, saved facts and selected tool observations to Google; free-tier terms may permit product improvement use |
| Screen interpretation | Interprets requested screenshots using a local Ollama vision model or Gemini in enabled free-cloud mode |
| ElevenLabs speech | With online speech permission, sends reply text and the configured voice ID to ElevenLabs. Authentication uses your private API key. Generated MP3 files are temporary during playback. |
| Edge neural speech | Sends the text to speak to Microsoft's online speech service via edge-tts; `TTS_BACKEND=sapi` selects installed local speech |
| Gmail/Outlook | Polls inbox metadata. Explicit Gmail commands can read message text and, with compose permission, save drafts and send reviewed messages |
| Windows notifications | Collects the notification text Windows exposes; this can include private previews |
| AI update summaries | Explicit summary requests send up to ten collected titles/previews to local Ollama or, when enabled, Gemini; routine polling does not call the LLM |
| Spoken update details | A readout can send private previews to online TTS when enabled |
| Remote browser/tunnel | Commands, results and approvals pass between the browser and running server; starting with `--tunnel` routes that session through ngrok |

The desktop interface does not save recordings. The legacy `whisper` backend may
use a temporary WAV file during transcription and attempts to remove it afterward.
Requests and tool details can still appear in local memory, logs and reports.

The preview does not implement a ZENO-owned cloud analytics backend. External
providers have their own data practices and terms. Local processing options do not
make Gemini, connected-mail or explicitly enabled remote features offline.

## Local storage

| Default location | Contents / lifecycle |
| --- | --- |
| `%USERPROFILE%\.ollama\models` | Local reasoning model weights; remove through Ollama when no longer needed |
| Project `.env` | User-configured API keys and remote credentials. A generated browser passphrase and signing key expire when the server exits |
| `%LOCALAPPDATA%\ZENO\.env` if present | Older saved configuration fallback; not automatically removed by uninstalling a checkout |
| `%LOCALAPPDATA%\ZENO\desktop.json` | Shortcut, input-device index and spoken-reply preference |
| `%LOCALAPPDATA%\ZENO\accounts\*.token` | OAuth credentials; encrypted for the current Windows user with DPAPI |
| `%LOCALAPPDATA%\ZENO\awareness.sqlite3` | Collected events/preferences/reminders; event retention is capped at seven days and 1,000 records |
| `%LOCALAPPDATA%\ZENO\models` | Downloaded speech-model cache |
| `%LOCALAPPDATA%\ZENO\zeno_memory.json` | Saved personal facts and preferences |
| `%LOCALAPPDATA%\ZENO\audit` | Daily action decisions and outcomes |
| `%LOCALAPPDATA%\ZENO\task_reports` | Task status, step identifiers and verification flags |
| `%LOCALAPPDATA%\ZENO\screenshots` | Screenshots the user asked to save |
| `%LOCALAPPDATA%\ZENO\paired_devices.json` | Paired devices. An adjacent lock file coordinates writes. |
| `%LOCALAPPDATA%\ZENO\voiceagent.log` | Rotating diagnostics, 5 MiB with five backups |

`ZENO_DATA_DIR` sets the profile location. Explicit `MEMORY_FILE` and `LOG_FILE` paths take precedence.
Set `HISTORY_RETENTION_DAYS` to a positive number to remove older generated audit files,
screenshots and task reports at startup. The default of zero keeps them until you remove them.
Older installations may also have personal files in the installation folder. See the
[upgrade instructions](setup.md#existing-data-and-upgrades).

## Stop collection, disconnect or remove local data

Quit all ZENO interfaces before changing or removing runtime files. Desktop
window close may only hide it in the tray; choose **Quit ZENO**. A task cancellation
stops that request, not previously enabled background awareness collection.

Set `AWARENESS_ENABLED=false` and restart to disable awareness polling. Revoke
connected access in your Google/Microsoft account settings to disconnect the
provider. Removing a local token alone does not revoke its grant at the provider.
Review Windows notification access separately if you enabled it.

The Windows installer adds an uninstaller in Settings → Apps. Uninstalling retains
personal data. To remove local data,
first back up anything you want to retain, identify the actual configured paths,
and remove only the relevant generated files/directories listed above. Do not
delete unrelated project files. Revoke or rotate API keys if you want them to stop
working. Copies already sent to providers follow those providers' policies;
deleting local files does not delete remote copies automatically.

Never attach raw `.env`, OAuth JSON/tokens, logs, screenshots, memory files, event
databases or task reports to a public issue. Redact private content before sharing
diagnostics. See [SECURITY.md](../SECURITY.md) for vulnerability reporting.

## Coding-workspace data

Native coding requests send filtered source/tutorial context to the signed-in
Codex provider after consent. Common secret filenames are excluded, but source can
still contain private data; this is not a secret scanner. ZENO_DATA_DIR/coding_runs
(normally %LOCALAPPDATA%\ZENO\coding_runs) retains goals, paths, schemas, provider
events, proposed code, reports and backups. Older audit logs and task reports
may contain action arguments, diff previews or file text. Updating ZENO does
not rewrite those files. Review them locally before sharing diagnostics.
Temporary snapshots are removed after planning. There is no automatic retention
cleanup. Deleting run data does not erase project files or provider-side copies.
See [coding workspaces](coding-workspace.md) before approving sensitive source.

## Companion conversations

Just talk uses local Ollama or explicitly enabled free-tier Gemini with recent in-process context and
explicitly saved facts. ZENO adds no training-data capture or fine-tuning pipeline;
provider policies still govern provider-side handling. Recent context is bounded
to 12 entries. Explicit conversation-style preferences persist in the existing
memory file. Conversation-only messages do not write facts or run tools.
`clear conversation` clears brain context but not saved facts, visible dashboard
messages, terminal output or provider copies. Online recognition/TTS still follow
the existing flows above. No confidential health-service guarantee is made.
See [companion details](companion.md) before sharing sensitive experiences.

Assistant profile choices are explicit preferences stored in the same memory file
as conversation style. They affect model instructions, not voice recordings or
model weights. The island mode is session-only. No new training capture, analytics
or data destination is added by the orb/profile controls.


Explicit Gmail searches fetch up to five sender/subject/date results from Gmail.
Reading a numbered result fetches up to 6,000 characters of mail text. The mailbox
handler keeps numbered search results in session memory and returns replies to the
interface and configured speaker. These results bypass action planning and saved
conversation memory. Background Gmail polling continues to collect metadata only.

Desktop command mode opens Assist for screen questions. Only the region
you choose is captured. The local rewrite command sends the selected
passage to local Ollama and keeps the preview in Assist. Clear session
to discard it. Approval to replace the exact selection expires after 90
seconds. In the CLI, on-demand screen reading captures one primary-monitor
screenshot. Local vision
sends it to Ollama on loopback. Opt-in cloud vision can send it to Gemini.
Screen replies are displayed or spoken and bypass saved assistant memory.

With optional Gmail compose permission, ZENO saves the reviewed message in
your Google account and sends it when you provide the draft's confirmation code
or click **Send reviewed draft** in the desktop app.
If access or draft verification fails during a send attempt, ZENO
discards that code. It does not automatically retry the send.
AI-assisted writing sends the topic you supply to the configured reasoning model.
The draft preview is visible to the requesting interface and may be spoken aloud.
Paired remote controllers can use these mailbox features on the host account.

The native dashboard stores per-feature access choices in `ZENO_DATA_DIR/app-access.json`.
Fresh profiles start with optional tools off. Disabling a source blocks new requests
and filters its collected events from subsequent briefings. OAuth grants and stored
events can be managed separately. New CLI voice captures omit full transcripts from
the normal application log. The optional headphone interruption listener accepts
only local stop or correction intents while ZENO is speaking.
