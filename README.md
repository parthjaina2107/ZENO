# ZENO Desktop

A voice and keyboard assistant for Windows that lives in a Dynamic Island at the top of your screen.

**0.9.0 preview** · [Try natural requests](docs/setup.md#090-desktop-requests) · [Two 50-request benchmarks](docs/assistant-acceptance.md#090-desktop-benchmark)

[Find a visible button or rewrite selected text](docs/setup.md#082-screen-help).

[Invoice reminders, reports from notes and local replies](docs/setup.md#081-desktop-workflows).

[Summarize a numbered result or build a cited weekly report](docs/setup.md#from-search-results-to-a-weekly-report).

[Suggest a meeting time and preview a reply](docs/setup.md#suggest-a-meeting-time-and-draft-a-reply).

[Ask naturally on the desktop](docs/setup.md#080-natural-desktop-requests).
Try “Get me ready for work” or “Open Calculator and tell me what 18% of 750 is”.
Use **Allow once** for a single request. Saved actions are optional.

[Review uncertain speech and verify app launches](docs/setup.md#072-voice-and-app-verification).
Quit ZENO before upgrading. The previous preview can be restored from the Start menu.

[Home and Saved actions](docs/setup.md#080-natural-desktop-requests) bring routine creation, reports and file search together. Choose a speech recognition language in Preferences.

[Review routines](docs/setup.md#07-reviewed-routines), reuse launch steps and save a verified weekly report with an optional product comparison.

[Use Assist](docs/setup.md#06-desktop-assist) to find a file by phrase or date, review a matching passage and explain, rewrite or translate it with local Ollama.

[Plan your day](docs/setup.md#05-day-planner-accounts)
around Google Calendar meetings and review suggested Gmail follow-ups.
Try “Morning briefing” or “Evening review”. Both accounts are optional.

[Open Today](docs/setup.md#today-tasks-in-the-04-source-preview)
to review due work, snooze reminders and resume a saved note. Try “Add a task
to finish the report tomorrow” and “What do I need to do today?” Review
saved facts in **Preferences → Saved memories**. Use the unsigned preview
installer from this branch. The public 0.3.1 release predates Today.
See [0.8.2 verification and retest](docs/preview-082-verification.md),
[0.8.1 verification](docs/preview-081-verification.md),
[0.8.0 verification](docs/preview-080-verification.md),
[0.7.2 verification](docs/preview-072-verification.md),
[0.7.1 verification](docs/preview-071-verification.md),
[0.7 verification](docs/preview-07-verification.md),
[0.6 verification](docs/preview-06-verification.md),
[0.5 verification](docs/preview-05-verification.md) and the
[previous 0.4 results](docs/preview-04-verification.md).

**Try voice first.** Enable **Microphone** in App access,
then choose **Talk** on the island or **Talk to ZENO** at the top of the workspace.
Wait for **Listening**, say “What time is it?” and pause. Typing is optional.
With the optional [Windows shortcut helper](docs/setup.md#start-zeno-by-voice-shortcut),
press **Ctrl+Space** to launch ZENO and start one voice request even when the
desktop app is closed. Press again while busy to stop.
See [voice setup and troubleshooting](docs/setup.md#5-start-the-desktop-and-choose-your-shortcut).

## Live answers and everyday questions

Turn on **Weather** or **Sports scores** under **App access → Live updates**.
Try “Weather in Delhi”, “Will it rain tomorrow in Tokyo?”, “India cricket
score” or “Warriors NBA scores”. ZENO checks the provider and identifies
fixtures without a posted result. To follow changes while running, see
[live watches](docs/awareness.md#live-weather-and-scores).

Simple two-sentence request emails and short indoor workout suggestions
work locally. For recipes and general writing, enable a conversation model.
The 0.3.1 preview includes these changes. Try “Compare two approaches in three
bullet points” with your options, or “Set an alarm for seven tomorrow
morning”. In-app alarms require ZENO running, the PC awake and alerts
enabled. See [answer quality and limits](docs/answer-quality.md).
[Read the 120-request evaluation](docs/live-evaluation.md) for individual
results and limitations.

## New in 0.3.0 preview

Give one request using **Talk** or **Type a request**. Try these examples.

| Ask ZENO | What happens |
| --- | --- |
| “Open Calculator and Notepad then check my battery” | Plans the two launches and a battery check in order. |
| “Set up a project called Fieldwork in Documents then save a note called Goals there saying \"Photograph plants\" then copy it to my Desktop” | Creates the project, three subfolders, a note and a second copy. Existing files are preserved. |
| “Create a checklist called Trip with tickets, passport and charger” | Saves a text checklist in Documents. |
| “What is 18 percent of 850?” or “Convert 5 miles to kilometers” | Calculates locally. Dates and unit conversions work without an AI service. |
| “Remind me tomorrow at 9 AM to check my notes” | Schedules a local reminder. Keep ZENO running for alerts. |
| “Write a three-day study plan and save it as Revision.txt” | Uses local Ollama to draft a document. Review the output before using it. |

Choose the required tools in **App access**. If a step fails, earlier changes
can remain. For setup and limits see [everyday requests](docs/setup.md#everyday-requests).

The offline benchmark passed **82/82 answer or saved-result cases** and
**26/26 action-plan checks** on a fresh random seed. These are targeted
templates. Windows actions in the planning checks were not executed.
See [test details, speech replay and open-ended misses](docs/everyday-evaluation.md).

On each regular launch, the island glows briefly, then the dashboard opens
and the ZENO logo settles into the sidebar. [Opening animations and reduced motion](docs/setup.md#desktop-opening-animations)

[![MIT license](https://img.shields.io/badge/license-MIT-444)](LICENSE) · [Download for Windows x64](https://raw.githubusercontent.com/parthjaina2107/ZENO/fff614474cd558f8ee48b995967e7a484a0a60a1/installers/ZENO-Setup-x64.exe) · [Setup guide](docs/setup.md)

![ZENO’s island expanding to show a sample Desktop file move and its approval controls](docs/desktop-organizer-demo.gif)

**Try “Organize my desktop.”** With **Files and folders** enabled, ZENO inspects loose files and proposes where each one belongs. A screenshot might go into Desktop/Screenshots. An older receipt might go into Documents/Desktop files/Invoices and receipts. You see the destinations and reasons before approving a move.

## Install ZENO Desktop for Windows

**[Download ZENO Setup for Windows x64](https://raw.githubusercontent.com/parthjaina2107/ZENO/fff614474cd558f8ee48b995967e7a484a0a60a1/installers/ZENO-Setup-x64.exe)** · [Installer checksum](installers/ZENO-Setup-x64.exe.sha256) · [Step-by-step manual installation](docs/setup.md#manual-installation)

Run the unsigned preview installer on Windows 10 or 11 with an internet
connection. It installs Python and the desktop dependencies for your Windows
account, offers speech and local AI model downloads, and adds **ZENO Desktop**
to Start. Open **App access** in the dashboard to choose which tools ZENO may use.
For a first command, enable **System information** and type **check battery**.
The installer includes the setup, desktop, privacy and troubleshooting guides
in its `docs` folder. [Installation and troubleshooting](docs/setup.md#windows-installer)

Choose your own Windows, Microsoft Edge, or ElevenLabs voice for ZENO’s replies. [Voice setup guide](docs/setup.md#choose-a-voice-for-spoken-replies)

![ZENO desktop workspace with voice input, command composer and task status](docs/workspace-preview.jpg)

Local AI is now the default: Ollama runs `qwen3:4b`, while cloud calls stay off
until a billing-disabled Gemini Free-tier project is explicitly confirmed.
See [local/free-cloud setup](docs/setup.md#3-configure-your-api-key-and-preferences).
Existing saved cloud keys do not enable cloud calls by themselves.

## Agent task mode

Use **Talk** or **Type a request** on the island for both conversations and tasks.
Try “Can we talk about my day?” followed by “Open Notepad.” See
[the assistant experience](docs/assistant-experience.md) for controls and previews.

Choose **Just talk** in the dashboard or prefix an island or CLI message with
`Chat:` to keep that turn conversation-only. Conversation-only requests cannot run
computer actions. This configures the existing model, with no private-chat training
collection. See [companion controls, privacy and limits](docs/companion.md).

Native desktop/island users can select **Coding task · Codex** to work from a
tutorial/project folder, review proposed code, save it with backups, and request
VS Code to open. This uses a separately signed-in Codex CLI. Generated code and
runtime tests are not executed automatically. See
[coding workspace setup and limits](docs/coding-workspace.md).

Aurora is a separate local experiment with its own launcher and setup.

Say **“Zeno, task open Notepad then type Hello ZENO”**, type
`task: check battery then check cpu usage`, or enable **Agent task mode** in the phone UI.
ZENO turns the request into validated actions, shows its plan, executes a phase,
and uses the actual results to plan the next phase. It stops when complete, blocked,
or in need of more information. Task outcomes appear in the conversation.

- Explicit sequences work offline, including `open notepad then type "Hello ZENO"`.
  Quote literal text; the remainder after `type` is treated as dictation.
- With local AI or confirmed free-tier cloud AI, describe a goal such as “Find the text files in Downloads,
  read the relevant meeting note, and save a summary in Documents/summary.txt”.
  ZENO can search/read first, then plan the dependent write from the returned content.
- In task mode, routine app/URL opening, searches, telemetry, volume and media keys
  run automatically. File and keyboard/mouse steps require approval of the exact
  parameters as a group. Newly planned steps need a fresh approval. High-risk steps
  require two confirmations. Regular command mode retains per-action approval.
- Say **“Zeno, stop”** locally or on the phone, or press **STOP**, including inside
  the approval dialog. Cancellation stops subsequent steps; an OS operation already
  dispatched may finish. Local and remote tasks cannot drive the desktop concurrently.
- The phone UI shows live speech transcription and task progress. The local loop
  keeps listening during execution and routes yes/no to the pending approval.
  Microphone captures overlapping ZENO's own speech are discarded to avoid echo commands.
- `pause music`, `next song`, `previous song`, and `stop music` send media keys to
  the active player. Play/pause is a toggle; playback is not independently verified.

Tasks default to 12 executed steps, 4 planning rounds, and 180 seconds. Configure
`AGENT_MAX_STEPS`, `AGENT_MAX_ROUNDS`, and `AGENT_TIMEOUT` in `.env`. Bounds stop further
work; they cannot force-kill an already dispatched OS call. A failed step stops its
dependent steps. The planner may choose a different supported action, but an identical
previously attempted action is not automatically repeated.

**Current limits:** This is a bounded agent over ZENO's existing desktop/file tools.
It does not yet navigate arbitrary website interfaces, autonomously drive a coding CLI,
or verify screen state after every click. Complex planning sends the goal, tool results
(including requested file contents), and permitted directory names to Gemini. Screen
image data is excluded from task-planning history; the separate screen-vision feature
retains its existing behavior. Physical microphone accuracy and live Gemini responses
depend on your hardware, connectivity and configured API key.

See [implementation and verification notes](docs/agent-task-upgrade.md).

> **ZENO**: Control your computer via local voice commands or your smartphone, with confirmation for deletion, shutdown, and restart.

**Status: development preview.** The installer is unsigned. Commercial release checks remain open.

Start with the **[complete Windows setup guide](docs/setup.md)**. It covers a clean
checkout, dependencies, API configuration, microphone setup, first use and updates.

| Documentation | Purpose |
| --- | --- |
| [Windows setup](docs/setup.md) | Install, configure, run, update and troubleshoot |
| [Desktop guide](docs/desktop.md) | Custom shortcut, microphone and cancellation |
| [0.8.2 error-fixing plan](docs/082-fix-plan.md) | Scan results, reproducible errors, priorities and Windows retest criteria |
| [Current 0.9.0 roadmap](docs/roadmap-090.md) | Next step, ordered implementation work, tests and release decisions |
| [Assistant implementation plan](docs/assistant-implementation-plan.md) | Natural requests, optional saved actions and [acceptance cases](docs/assistant-acceptance.md) |
| [Earlier implementation plan](docs/implementation-plan.md) | Everyday workflows, milestone history and longer-term proposals |
| [Awareness and accounts](docs/awareness.md) | Work updates, Gmail/Outlook and voice |
| [Privacy overview](docs/privacy.md) | Data flows, storage and removal |
| [Launch readiness](docs/launch-readiness.md) | Remaining commercial release requirements |
| [Changelog](CHANGELOG.md) | Changes and setup implications |
| [Contributing](CONTRIBUTING.md) | Development and documentation requirements |
| [Security](SECURITY.md) / [Support](SUPPORT.md) | Report vulnerabilities or product issues |

---

## 🌟 Key Features

1. **Safety & Permission System**:
   - Routine actions execute immediately: opening apps, browser commands, volume, typing, shortcuts, file creation/copy/move, and allowed utility commands.
   - Confirmation is required only for file deletion and system shutdown/restart. Lock and sleep run immediately.
   - Local deletion/shutdown/restart retain double confirmation with exact action parameters.
   - Configure `CONFIRMATION_ACTIONS` and `CONFIRMATION_POWER_MODES` in `config.py` to change this policy. Existing path restrictions and command allowlists still apply.
   - Remote approvals bind to action IDs and the requesting paired device.
   - Detailed audit log kept under `%LOCALAPPDATA%\ZENO\audit` recording decisions, action IDs, and execution results.
   - Stop controls cancel pending work. Desktop mode uses the same keyboard shortcut to start and stop. Completed actions are not undone; OS calls already started may finish.

2. **Dual-Mode Operation**:
   - **Desktop Mode**: Native Windows app with a customizable global start/stop shortcut, status display, typed fallback, microphone selection and system tray. Microphone capture stays off until activation.
   - **Local CLI Mode**: Uses cached faster-whisper recognition by default, with configurable Google online fallback. Soft neural voice has installed Windows speech fallback. The microphone pauses during replies by default; optional headphone barge-in is not acoustic echo cancellation.
   - **Remote Mobile Control**: Modern responsive web app accessible from any smartphone browser with Web Speech API for voice input, real-time WebSocket communication, and responsive approval buttons.
   - **Simultaneous Operation**: Local and remote control can run at the same time.

3. **ZENO Cognitive Brain (Conversational AI + Memory + Multimodal Vision)**:
   - **General Conversational Intelligence**: Ask general questions, request explanations, or chat naturally. ZENO responds using local Ollama, or confirmed free-tier Gemini with a local fallback and bounded timeouts.
   - **👁️ Multimodal Screen Vision**: Ask *"Look at my screen, what's wrong?"* or *"Explain what is open on my screen"*.
     > Desktop command mode offers [local screen help](docs/setup.md#082-screen-help) in Assist. Choose and review a crop before local transcription. The separate CLI screen reader can send the requested screenshot to Gemini when free-cloud mode is enabled.
   - **💾 Short-Term Context**: Multi-turn conversational memory allows follow-ups without repeating context.
   - **🗃️ Persistent Long-Term Memory**: Teach ZENO facts (*"Remember that my project path is C:\Projects"*), recall them (*"What is my project path?"*), or forget them (*"Forget my project path"*). Uses atomic file replacement to prevent data corruption.
   - **Offline Local Fallback**: Fast regex-based rule parser with word boundary tokenization ensures common system queries work offline without an API key and prevents misroutes (e.g. "open instagram" is never confused for RAM usage).

4. **Extensive System Automation**:
   - **Applications**: Open and close software safely, list active apps, process termination safeguards.
   - **Browser**: Open URLs, search Google.
   - **System Telemetry**: Battery level & charging status, CPU usage, RAM utilization, disk space (auto-anchored to user home drive), IP address, and current time.
   - **Hardware Control**: Real audio endpoint volume control via `pycaw` (falling back to virtual keys), desktop screenshots (previewed in real-time on mobile).
   - **Input & Clipboard**: Unicode clipboard-based text typing with automatic restoration of previous clipboard contents.
   - **File Operations**: Safe file creation, reading, copying, moving, and search. Deletions move files safely to the Windows Recycle Bin (`send2trash`). Path traversal outside user directories is blocked.
   - **Safe Command Execution**: Whitelisted safe utility commands (`dir`, `ipconfig`, `whoami`, `ping`, etc.) executed with `shell=False` and 30s timeout protection, backed by dangerous command blacklist.

5. **Remote Security & Tunneling**:
   - Public HTTPS tunneling powered by `pyngrok` with automatic secret generation.
   - WebSocket authentication uses the first message. Protected REST endpoints use an Authorization bearer header.
   - Brute-force rate limiting with client IP tracking (10 failed attempts triggers a 1-hour lockout).
   - CORS origin isolation.
   - Paired-device sessions: each browser receives a stable device identity, sessions are checked against a local revocation registry, and permission responses are accepted only from the device that requested the action.

6. **Phase 1 Trust & Review UX**:
   - Multi-step commands execute in order without a blanket approval prompt. Deletion/shutdown/restart steps still require their own confirmation.
   - A protected local audit dashboard is available at `/audit` after mobile sign-in, backed by `/api/audit`.
   - Ask “inspect the focused window” to report the active window and—when optional `pywinauto` is installed—discover named accessibility controls for future semantic automation.

---

## 🚀 Quick Start

### Windows desktop: press to talk

Install the optional native interface and launch it:

```powershell
uv pip install --python .venv/Scripts/python.exe -r requirements-desktop.txt
.\.venv\Scripts\python.exe main.py --desktop
```

Or double-click `Start-ZENO.cmd` after installing dependencies. Hover over the
island for compact voice/text controls; move away to collapse an idle panel. Typing and approvals keep it open. Choose
**Dashboard** to open the full glass workspace in a separate window. Both share
the native controller. **Preferences** on the island opens Preferences inside that same black dashboard,
including shortcut and microphone controls. See the [upgrade steps](docs/setup.md#persistent-desktop-island-and-separate-dashboard)
and [native Dynamic Island design and preview](docs/island-21st.md).
The [liquid-glass UI](docs/liquid-glass.md) covers the workspace, settings,
dialogs, audit page and island.

Choose your own shortcut in dashboard Preferences: press it once to listen, speak and pause
to send, then press **the same shortcut while busy to stop**. The microphone is
closed until activation. Cancellation prevents remaining steps and interrupts
speech; an OS action already started may finish, and completed actions are not
undone. There is no automatic startup or remote-control server in desktop mode.
Closing the window keeps the app in the system tray; use **Quit ZENO** to exit.

New installation? Follow the [complete Windows setup](docs/setup.md) first; the
commands above assume the project environment and base dependencies already exist.
See [desktop controls and cancellation details](docs/desktop.md).

### Goal-driven console tasks

Run `.venv\Scripts\python.exe main.py --mode local --text` for keyboard input. Prefix a goal with `task:`, for example:

```text
task: Open Notepad, create Documents/zeno-demo.txt with the text Hello ZENO, then read the file back.
```

The task runner requests one validated action at a time from Gemini, uses results to plan the next step, verifies saved file contents, and saves a JSON report under the profile’s `task_reports/` directory. It stops after 12 steps, repeated actions, invalid actions, failed tools, or denied permissions. Routine steps run immediately; deletion/shutdown/restart keep confirmation.

This first task engine supports existing app/file/diagnostic operations and verified typing into Notepad after opening it. Notepad typing requires `pywinauto` from `requirements-optional.txt`; it focuses the actual editor, appends text, and reads it back before reporting success. It preserves existing outputs, and reports unverified outcomes instead of trusting the model's claim of success. App launches are checked against running process names. Browser navigation and volume changes do not yet have independent outcome verification. General task-mode keyboard/mouse automation, browser page reading, and arbitrary project test runners remain future work. Use Ctrl+C to interrupt a local task; the phone STOP control cancels remote tasks. An OS operation already started may finish.

Task mode supports local Ollama or explicitly enabled free-tier Gemini. The cloud default is `gemini-3.8-flash`, with configurable `GEMINI_MODEL` in `.env`; select a model your account can access. The optional live check `.venv\Scripts\python.exe scripts\task_smoke.py` opens Notepad and creates a new scratch file.

### 1. Requirements & Prerequisites
- Windows 10/11
- Python 3.11 x64 (currently tested baseline; see the setup guide)

### 2. Configuration
Copy `.env.example` to `.env` and fill in your keys:
```bash
copy .env.example .env
```
Settings inside `.env`:
```env
GEMINI_API_KEY=your_gemini_api_key_here     # Get free at https://aistudio.google.com/
GEMINI_MODEL=gemini-3.8-flash
NGROK_AUTH_TOKEN=your_ngrok_token_here     # Get free at https://ngrok.com/
ACCESS_TOKEN=your_secret_passphrase        # Passphrase used to log in from phone
SERVER_PORT=8765
```
*(The remote server initializes missing/default authentication secrets with random values. Keep your local `.env` private. Desktop-only use does not need an ngrok token.)*

### 3. Running the Agent

Run both local voice listener and remote web server concurrently:
```bash
start_zeno.bat
```
Or directly:
```bash
.venv\Scripts\python.exe main.py --mode all
```

Run in the background without a terminal window:
```bash
start_zeno.bat --background
```

Run only the remote web server:
```bash
.venv\Scripts\python.exe main.py --mode server
```

Run only local voice control:
```bash
.venv\Scripts\python.exe main.py --mode local
```

### 4. Windows Startup at Login (Optional)
To start ZENO automatically when you log into Windows (running silently in the background):

This legacy script starts the local/server interface, not the press-to-talk desktop app.
It is optional and is not part of desktop setup.
```bash
scripts\register_task.bat
```
To remove it from startup:
```bash
scripts\unregister_task.bat
```

---

## 📱 Connecting from your Phone

1. On the unlocked Windows PC, configure `NGROK_AUTH_TOKEN` and run
   `.venv\Scripts\python.exe main.py --mode server --tunnel`.
2. Open the printed HTTPS URL on the phone. Enter the PC's private access token
   and the one-use terminal code, then accept the Windows pairing prompt.
3. The phone can control media for up to 15 minutes. Broader commands require
   `--remote-control` at startup and approval on the PC. Press Ctrl+C to disconnect.
   [Browser setup and upgrade instructions](docs/setup.md)

---

## 🧪 Testing

### Proactive updates and voice

ZENO now supports grouped Windows notification briefings, Git project status, system health
alerts, watched-process exit notices, and persistent reminders while running. Say **"Brief me"**,
**"Work status"**, **"Connection status"**, or **"Focus mode"**. A softer female neural voice
has a local Windows fallback. Optional Gmail/Outlook inbox connections require your own OAuth
sign-in; WhatsApp, Telegram and Discord coverage comes from available Windows notifications.

See [setup, commands, account access and limitations](docs/awareness.md). Install optional
dependencies with `uv pip install --python .venv\Scripts\python.exe -r requirements-awareness.txt`.

### Conversation and spoken feedback

ZENO gives one brief spoken outcome per request. Execution steps, character counts,
verification details and diagnostic errors remain in the console and task reports.
Questions about battery, time and other observations still get an informative answer.
Desktop screen questions open Assist for a selected crop or pasted passage.

With a working local or enabled cloud model, requests beyond simple literal commands are interpreted
using recent conversation and actual execution outcomes. You do not need to say `task:`.
For example, say "Write a short poem about rain in Notepad". Missing details can trigger
a clarification question; answer it naturally. "Why does my laptop restart?" is a question,
not a restart command. Simple commands such as "Open Notepad" stay local and fast.

Context lasts for the current process; saved personal facts persist. Task planning still
uses the existing bounded tools: this does not add arbitrary browser interaction or
general GUI control. If reasoning is unavailable, complex requests stop with an explanation.

### Optional wake-word conversations

Run `python main.py --mode local --calibrate --wake-word`, then say “Hey ZENO”.
Follow-ups stay active for 30 seconds. Local speech diagnostics ask you to confirm
uncertain transcripts before execution. Headphone-only speech interruption is optional
(`VOICE_BARGE_IN=true`); it does not cancel running tasks. See
[conversation setup, privacy and limitations](docs/conversation.md).

Run the automated test suite with pytest:
```bash
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe scripts\check_docs.py
.venv\Scripts\python.exe -m pytest tests -v
```

The automated unit and integration tests verify:
- Configuration validation, auto-generated secrets, and safety lists
- NLU tokenization, regex word boundaries, and zero false-positive routing
- Multi-tier permission management, action ID binding, and audit logging
- Task execution (SystemOps, FileOps, BrowserOps)
- Atomic memory storage and persistence
- WebSocket deadlock prevention, command parallelism, and connection cleanup
- Rate limiting, IP tracking, and JWT authentication
- Read-only inbox adapters, awareness isolation, reminders, and OAuth recovery
- Local speech recognition, silence filtering, and speech-service fallbacks

The desktop dashboard's **App access** page controls available accounts,
applications and tools. **Exit** on the island or **Exit ZENO** in the dashboard
quits the desktop application. See [setup](docs/setup.md#app-access-and-quitting-zeno).

## License

ZENO’s original code is available under the [MIT License](LICENSE). Third-party components and assets retain their own licenses and notices.
