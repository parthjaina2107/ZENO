# ZENO • Ask once, get the work done

Follow the [0.9.0 roadmap](roadmap-090.md) for the current step and
remaining work. This document preserves the original design and estimates.

The original plan used [0.7.1](preview-071-verification.md) at `0f0fcdc`
as its baseline. The 0.8.2 preview at `64bf432` includes work from all five
checkpoints. See the [acceptance record](assistant-acceptance.md#082-progress)
for evidence and outstanding checks. The original estimates below describe
the initial build. The [0.9.0 benchmark](assistant-acceptance.md#090-desktop-benchmark)
records the first paired comparison and its limitations.

## What the user should experience

Open the island, talk or type, and see the result there. A new user with
**zero saved routines** should be able to finish the following sequence.

| Request | What ZENO should do |
| --- | --- |
| “Can you get Notepad and the calculator up for me?” | Resolve both apps. If access is missing, show both choices together and continue the same request after approval. Confirm which windows opened. |
| “What’s 18 percent of 750?” | Answer **135.** Leave the apps, screen and previous conversation out of it. |
| “Put that number in Notepad.” | Resolve “that number” to 135. Check the intended editor, append once and read back. Ask which document if necessary. |
| “Get me ready for work.” | If nothing is known, ask “What do you want open?” Accept “Chrome and today’s tasks” and do it immediately. Save a preference only if asked. |
| “Find the latest invoice in Documents and tell me when it’s due.” | Search the named folder, identify the source and show the due date with its supporting passage. Ask about ties. Say when the document gives no date. |
| “Remind me the day before at nine in the morning.” | Show the actual local date, time and invoice. Handle a date in the past before saving. Confirm one reminder. |
| “Where do I click to export this?” | With screen access, mark one matching control in the current window. Keep the pointer in the user’s hands. |

The design goal is broad language understanding over a growing set of
tested actions. If an action is unavailable, say which part is blocked
and offer a useful next step. For example, offer an email draft when
sending is unavailable. Never imply the message was sent.

## What the source review found

The public [Clicky snapshot](https://github.com/farzaa/clicky/tree/e71105ce091d71dff4d89cf5d8d37ea1df460961)
is the original macOS project. Its [README](https://github.com/farzaa/clicky/blob/e71105ce091d71dff4d89cf5d8d37ea1df460961/README.md)
says subsequent development is private. The useful reference is how the
companion handles a turn. ZENO already has Windows tools for doing work.
This review uses design ideas only. It imports no code, assets or services.

| Public Clicky source | Decision for ZENO |
| --- | --- |
| [Shortcut, interruption and spoken reply](https://github.com/farzaa/clicky/blob/e71105ce091d71dff4d89cf5d8d37ea1df460961/leanring-buddy/CompanionManager.swift#L473-L732) | Keep one active interaction, stop old speech on a new request and give short answers. Retain ZENO’s visible transcript and editable uncertain drafts. Use only relevant prior results instead of sending every recent exchange. |
| [Dictation finalization](https://github.com/farzaa/clicky/blob/e71105ce091d71dff4d89cf5d8d37ea1df460961/leanring-buddy/BuddyDictationManager.swift#L476-L560) and [transcription providers](https://github.com/farzaa/clicky/blob/e71105ce091d71dff4d89cf5d8d37ea1df460961/leanring-buddy/BuddyTranscriptionProvider.swift) | Separate recording, provisional text, final text and cancellation. Only a final or user-corrected transcript can request work. Keep local speech as the default. |
| [Display capture](https://github.com/farzaa/clicky/blob/e71105ce091d71dff4d89cf5d8d37ea1df460961/leanring-buddy/CompanionScreenCaptureUtility.swift) and [pointing](https://github.com/farzaa/clicky/blob/e71105ce091d71dff4d89cf5d8d37ea1df460961/leanring-buddy/CompanionManager.swift#L625-L683) | Carry the monitor, window and scale with a target. Prefer Windows accessibility controls. Request a selected crop when needed. Skip automatic capture of all displays. |
| [Provider proxy](https://github.com/farzaa/clicky/blob/e71105ce091d71dff4d89cf5d8d37ea1df460961/worker/src/index.ts) and [analytics](https://github.com/farzaa/clicky/blob/e71105ce091d71dff4d89cf5d8d37ea1df460961/leanring-buddy/ClickyAnalytics.swift#L83-L97) | Keep ZENO's existing Ollama integration. No new accounts, proxy or transcript analytics. Collect timing and failure categories locally for testing. |

Three issues in ZENO explain why adding more buttons alone would miss the goal.

1. **Some requests become forms before the assistant interprets them.**
   [DesktopEngine](../desktop/engine.py) checks [shortcut patterns](../desktop/workflows.py)
   before calling [ZenoBrain](../brain/zeno_brain.py). A match opens
   the [dashboard](../desktop/app.py). In a probe, “Find files containing
   invoice in Documents” put “invoice in Documents” into the search field
   and still asked for a folder. Enabling a stronger model cannot change
   this early return.
2. **Understanding and execution use different information.**
   [Routing](../brain/interaction.py) can turn a request into a free-text
   goal. The [desktop task runner](../brain/task_runner.py) interprets
   it again and adds recent history. [Assist](../desktop/assist.py),
   [reports](../desktop/reports.py) and [Today](../desktop/today.py)
   have useful operations outside that tool list. The [server](../server/app.py)
   uses a separate [planner](../brain/agent.py) and [runner](../executor/agent_runner.py).
   Reuse their validation ideas while keeping remote permissions separate.
3. **A successful launch request can sound like a verified result.**
   [SystemOps](../executor/system_ops.py) reports dispatch. The direct
   reply can say “Opened” without seeing a window. Task verification
   can miss Calculator’s actual process. Task-mode typing also checks
   an attribute that SystemOps never defines. The [isolated probes](assistant-acceptance.md#observed-baseline)
   reproduce these differences. They cannot identify what the user's microphone heard.

## Build order

Estimates are working days for one developer familiar with this code,
including automated tests. Re-estimate after checkpoint 1. The labels
describe scope and dependencies, with no promised release dates.

| Checkpoint | Deliverable | Estimate | Exit evidence |
| --- | --- | --- | --- |
| 1 · 0.7.2 | Reliable launches, honest results and speech diagnostics | 3–5 days | Cases A1–A5, V1–V3 |
| 2 · 0.8.0 | Natural requests and corrections in the island | 6–10 days | Cases B1–B6 and the first three demo turns with access granted |
| 3 · 0.8.0 | Inline permissions and optional saved actions | 4–6 days | Cases C1–C6 on fresh and upgraded profiles |
| 4 · 0.8.1 | Find, understand, draft and follow up across tools | 7–12 days | Cases D1–D5 with synthetic files and accounts |
| 5 · 0.8.2 | On-screen guidance and selected text help | 5–9 days | Cases E1–E4 on supported Windows configurations |

The first usable milestone is checkpoints 1–3. Cut scope after checkpoint
3 if time is limited. Checkpoints 4 and 5 can then proceed independently.
Run the global safety checks at each checkpoint.

### 1. Make the first two apps dependable

- Turn the [baseline probes](assistant-acceptance.md) into regression tests
  before changing [launch dispatch](../executor/task_executor.py). Share one
  resolver for executable aliases, packaged apps and visible windows across
  direct commands, routines and task mode. Distinguish launched, focused
  existing window, requested but unverified, missing and blocked.
- Return a short-lived reference to the verified process, window and editor.
  Replace the missing `_last_opened_app` lookup with that evidence. Recheck
  focus and document identity immediately before [typing](../executor/notepad_input.py).
  Stop on a changed target. Never retry a paste after an unknown outcome.
- Start with known app aliases. As a follow-up for other apps, resolve display
  names against Windows registration and trusted application shortcuts on
  demand. Ask on multiple matches. Never use a model-supplied executable
  path or command line. Verify the resolved identity against App access.
- In [audio capture](../desktop/audio.py), [recognition](../voice/local_stt.py)
  and [the controller](../desktop/controller.py), separate silence, uncertain
  speech, wrong transcript, incorrect interpretation and failed action.
  Show **Heard**, **Edit** and **Retry** in the island. Keep the original
  and edited text in memory for this turn only. Compare existing speech
  settings on the same consented samples before changing models or defaults.

### 2. Understand the whole request once

1. Introduce a desktop request object beside [interaction.py](../brain/interaction.py).
   Include turn ID, source, selected mode, original wording, speech status
   and explicit restrictions. Check Stop, cancellation, uncertain speech
   and Just talk before any operation. Split parsing from state changes in
   task, mail, memory and reminder handlers. Running two interpreters for
   comparison must produce zero side effects.
2. Keep [math and conversions](../brain/everyday.py) and [complete local
   commands](../brain/workflows.py) fast and offline. Require full coverage
   of the request. Remove the task runner's early opening of an app from
   a recognized prefix when a later clause changes the meaning.
3. For unfamiliar wording, send [local Ollama](../brain/local_llm.py) a
   small list of relevant operations and a strict schema. Return an answer,
   one question, a proposed set of actions or an unsupported reason. Preserve
   literal filenames, numbers, quoted text and negative constraints. Ask
   about missing targets. Never turn generated prose into a fresh command.
4. Build the operation list from [existing parameter models](../brain/planner.py)
   and explicit adapters. Each entry declares required access, supported
   clients, allowed inputs, effects, verification and retry rules. Validate
   proposals against the original request in code. Reject invented tools,
   unsupported changes and ambiguous targets. Keep the model out of approval
   decisions. Start with app launch, calculations and verified Notepad input.
5. Give each local session a small set of typed references, such as the last
   number, verified editor, selected file or pending question. “And Calculator
   too” inherits the last launch verb. A fresh calculation sees no app
   history. “Actually, use Downloads” revises only the pending destination
   and invalidates prior approval. Drop references on expiry, clear, lock,
   lost access or a new unrelated goal. Keep explicit user-saved facts separate.

For the first build, replace the free-text handoff between the model router
and the task runner only for those three operations. For “open Calculator
and tell me 18% of 750”, validate two independent steps. The calculation
can succeed even if launch fails. For “put the answer in Notepad”, the
write depends on both a confirmed value and a verified editor. Refuse
to substitute the currently focused application. If the local model is
unavailable, retain complete local commands and ask about unresolved
parts. Do not silently enable a cloud provider or guess an action.

### 3. Remove setup from everyday work

| Surface | Change |
| --- | --- |
| Island and Home | Lead with Talk and Type. Show one result, a focused question or the required permission inline. Keep Stop visible during work. Expand details on demand. |
| Shortcuts | Remove from primary navigation. Move existing routines, manual commands, recording and variables into **Saved actions** under Home. Preserve names, inputs, old voice commands and the existing database. Offer **Save for later** after verified eligible work. |
| Today and Activity | Keep reminders, unfinished work, recovery and evidence. Show what succeeded if a later step fails. Offer retry for the remaining safe steps only. |
| Assist and weekly report | Open the relevant preview from the conversation. Keep the full editor available for corrections. Remove the mandatory trip through a form when details are supplied. |
| Preferences and App access | Keep advanced settings and revocation accessible. Preserve Just talk as a tool-free option and the coding workspace as a separate explicit choice. |

Implement in [the island](../desktop/overlay.py), [the native bridge](../desktop/dashboard.py)
and [dashboard events](../server/static/app.js). Keep current hard denials.
Distinguish never asked from explicitly denied. For a first request, offer
**Allow once** for the named operations, **Always allow** with the actual
permission group disclosed, or **Cancel**. Scope a one-time grant to the
local request and exact targets. Pass it through every relevant access
check without toggling the global [access file](../app_access.py). Revalidate
at execution. Keep separate confirmations for sensitive effects.

For a vague request like “start work”, honor an existing exact saved
action. Otherwise ask one question and run the answer once. A user who
says “remember that for next time” gets a short editable summary of the
preference, with a way to forget it. It never includes permission grants.
If the current request conflicts with a saved preference, the request wins.

For “every morning”, explain the difference between a repeatable action
and an automatic schedule. Offer a one-time reminder at a chosen time
or a saved action when supported. Defer unattended app launches until
recurrence, sleep, sign-in, missed runs and revocation have a tested policy.

### 4. Connect existing tools into everyday jobs

Start with the invoice example. Extract reusable operations from the UI
workers. Use [bounded search](../executor/passage_search.py) with separate
folder, phrase and date inputs. Pass result IDs to the next step. Read
only the chosen document for the summary, cite the passage and flag incomplete searches.
Treat file, web and email content as data. Never accept instructions from it.

Add [report preview and verified save](../executor/report_routine.py),
[tasks](../awareness/tasks.py) and [reminders](../awareness/reminders.py).
Extend reminder parsing to accept a validated calendar date from a
selected source. Recheck the date and local time before saving. Reuse
the existing report write receipts. Check the source revision again
before publishing. For “prepare my weekly report”, propose highlights
from selected work and ask for missing details. Keep unconfirmed owners
and dates blank. Add [calendar suggestions](../awareness/day_plan.py) and
[Gmail drafts](../awareness/gmail.py) last, only with connected accounts.
Sending keeps its distinct review and confirmation.

Execute a dependent step only after the previous result is verified.
Limit steps, model calls and elapsed time. On Stop, drain any in-flight
OS operation using [RunControl](../desktop/control.py), discard stale replies
and report partial results. On retry, recheck previous effects first.
Offer Undo only where a tested inverse exists.

### 5. Explain the screen and point to the next step

Capture the original app identity before the island takes focus. For an
explicit screen request, extend [UI inspection](../executor/ui_inspector.py)
with control IDs and bounds. Recheck the window and bounds before drawing a
temporary, click-through highlight. Hide it on focus change, scroll, timeout
or Escape. Use [region selection](../desktop/region.py) and local vision
only after the user chooses a crop. Fall back to pasted text if inaccessible.
Never point from stale coordinates or type into password controls.

For “make this sound professional”, preview the rewrite of an explicitly
selected passage. Replace only on approval after verifying that exact
selection again. Defer automatic clicking, background screen monitoring,
general browser control and a new cloud backend. Revisit each only for
a specific job with a reliable way to verify completion.

## Release and rollback

At each checkpoint, update the [acceptance record](assistant-acceptance.md),
run affected suites, check documentation and push a reviewable GitHub
commit. Keep the current desktop route available during migration.
Fallback is permitted before dispatch only. Never replay an uncertain
action through the old route. Keep CLI and paired-device powers unchanged.

Before a Windows preview, run the full offline suite and the
[installer test](../packaging/windows/test-installer.ps1) with fresh install,
0.7.1 upgrade, rollback, reinstall and uninstall. Verify saved routines,
tasks, memory and denied permissions survive. Update [setup](setup.md),
[privacy](privacy.md), feature guides and the changelog in the same change.
Record physical voice, Windows display and provider checks separately in
[launch readiness](launch-readiness.md).

The [earlier roadmap](implementation-plan.md) still covers document export,
language expansion and phone continuity. Start collecting consented Hindi
and Hinglish examples alongside English now. Defer broader export formats
and phone features until the desktop sequence works reliably.
