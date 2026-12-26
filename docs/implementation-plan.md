# ZENO Desktop implementation plan

**Next build proposal for 0.7.1 users** • [Natural requests and optional
saved actions](assistant-implementation-plan.md) sets the proposed order
for 0.7.2 through 0.8.2. It brings everyday language, speech correction
and verified app launches ahead of broader document export. See the
[baseline and acceptance cases](assistant-acceptance.md) for the test plan.
The earlier estimates and priorities below remain for historical context.

Proposed on 14 December 2026 against `3fcc59e`. Version numbers are planning
labels. The [Today setup guide](setup.md#today-tasks-in-the-04-source-preview)
describes the 0.4.0 candidate. The 0.3.1 installer predates this work.

## 0.4 source progress on 16 December 2026

| Checkpoint | Source evidence |
| --- | --- |
| Existing reminder and approval behavior | `82e8cc3` added restart, acknowledgement and countdown tests. |
| Local tasks and offline commands | `fd93f55` and `8d1d7f7` added versioned storage and desktop command handling. |
| Alerts and Today | `7d2ed3a` and `6beaa91` added task reminders, the dashboard and an island count. |
| Resume and memory | `d3ec134` and `5df63a4` added approved note opening and exact-key memory review. |
| Request handling and navigation | `b17c016` and `ac8ffe1` added spoken IDs, writing regressions, a two-session test and separate island shortcuts. |

On `ac8ffe1`, the local Windows suite passed 684 tests with two
SpeechRecognition deprecation warnings for aifc and audioop. The run used
temporary profiles, offscreen Qt and disabled background awareness by default.
The [report scenario](../tests/test_personal_tasks.py) uses a simulated
clock, two desktop engines and a mock Notepad launch. The [dashboard
test](../tests/test_dashboard_island.py) uses Qt WebEngine to exercise task
creation, completion, Undo, memory editing and deletion.

The first implementation keeps each task's reminder occurrence on the
task itself so private titles stay out of shared briefings. Ordinary
alarms retain their existing storage format. **Resume** currently supports
text and Markdown notes. **Reopen** leaves the previous alarm off and
offers **Remind** to schedule another. Unsupported dates require repeating
the request with a specific date.

See the [0.4 verification report](preview-04-verification.md) for the typed
trial, synthetic voice replay and Windows checks. Physical voice and wake
testing and the five-person baseline comparison are still pending.
See [0.5 verification](preview-05-verification.md) for the Windows candidate.
See [0.6 verification](preview-06-verification.md) for Assist, folder
search and pending checks. See [0.7 verification](preview-07-verification.md)
for reusable launches, report retries and read-only product comparison.
Milestones from 0.8 onward remain proposals.

## First outcome — pick up unfinished work

Start with one daily experience that works on a Windows laptop without a
connected account or a model. A student or office worker should be able to
leave a task unfinished, close ZENO and come back to a useful next step.

| When | What the user does | What ZENO should do |
| --- | --- | --- |
| Monday afternoon | “Add a task to finish the project report tomorrow. Next step is to check the figures.” | Save one task with Tuesday's date and the next step. Show an editable confirmation. |
| Before leaving | Attach an existing report and choose a Tuesday 9 AM reminder. | Verify the file is in an allowed folder. Show the reminder time and explain whether desktop alerts are enabled. |
| Tuesday at 10 AM, after reopening ZENO | “What should I work on today?” | Show the report once with its overdue reminder. Offer **Resume**, **Snooze** and **Done**. |
| After choosing Resume | Review the proposed file and open it. | Recheck access and the file. If it moved, offer to locate it. Leave the task open. |
| After finishing | “Mark the project report done.” | Resolve the exact task, cancel its outstanding reminder and remove it from Today. Offer Undo. |

This is the first end-to-end acceptance test. A later version can add meetings,
emails and suggested work periods to the same view.

## Build order

| Priority | Milestone | What makes it worth building |
| --- | --- | --- |
| First | 0.4 · Today | Users can recover unfinished work without reconstructing it from chat history. |
| Next | 0.5 · Calendar and mail | Users can fit tasks around meetings and catch replies they owe. |
| Next | 0.6 · Text and file assistance | Users can find a source and use it without copying between apps. |
| After those workflows are reliable | 0.7 · Routines and 0.8 · Documents | Users can repeat a reviewed process and check the result. |
| Expand reach | 0.9 · Languages and phone | Users can use the same tasks across languages and devices. |
| Before wider distribution | 1.0 candidate | Verify installation, upgrades and safety on supported systems. |

If time is limited, deliver the first two iterations of 0.4 together as a
local task list with missed-reminder review. Defer file resume and memory
editing until their permission and deletion tests pass.

## What to keep and what to change

| Existing behavior | Implementation decision |
| --- | --- |
| [Reminders survive a restart](../tests/test_awareness.py). The [island](../desktop/app.py) reads future reminders directly from SQLite. | Share a reminder query between the island, Today and spoken replies. Add overdue review, snooze and explicit dismissal. A delivered notification never completes a task. |
| [Briefings](../awareness/service.py) acknowledge selected events. The [event store](../awareness/store.py) limits history and prunes old events. | Give Today a read-only query that leaves announcements pending. Keep unfinished tasks independent of event retention. |
| [Memory](../brain/memory.py) stores facts and preferences. [Desktop workflows](../executor/desktop_data.py) store routines and cleanup recovery. | Add only user-saved work context. Keep files, task titles and next steps out of general model prompts. Reuse the routine editor. |
| The [typed evaluation](live-evaluation.md) scored 94/120 overall and 40/60 on open-ended requests. Scheduling checks covered saved times only. | Test request understanding, saved state, alert presentation and actual completion separately. Retain the original scores as historical evidence. |

## 0.4 — build Today in three iterations

Allow roughly **four to six engineering weeks** for one developer familiar
with the codebase, assuming existing Windows controls and no new providers.
Re-estimate after the first iteration. The ranges exclude release validation.
Each numbered item is a separately reviewable change.

### Iteration 1 — save and retrieve tasks, 1–2 weeks

1. **Capture the current behavior.** Add a temporary-profile test with a
   controllable clock, a fake desktop and two launches. Extend
   [awareness tests](../tests/test_awareness.py) to check a due event before
   and after a briefing. In [island tests](../tests/test_dashboard_island.py),
   verify the countdown and approval controls during a pending reminder.
   Preserve existing
   alarms, text checklists, “task:” execution and Just talk behavior. Record
   the number of interactions and elapsed time for today's manual workflow.
2. **Add a small local task store.** Extend [EventStore](../awareness/store.py)
   with an additive, versioned table for personal tasks. Put CRUD operations
   behind a proposed `awareness/tasks.py` service. Include stable ID, title,
   optional local due date, next step, optional approved file reference,
   status, revision and timestamps. A date without a time creates no alert.
   Tasks must work with proactive polling disabled.
3. **Support explicit requests.** Route add, list, rename, complete and reopen
   through [ZenoBrain](../brain/zeno_brain.py) after the conversation-only
   check. Keep personal tasks separate from agent execution. Resolve “it”
   only against a single current selection. Ask when two titles match. Use
   the same service for typed requests and transcripts. Restrict the new
   commands to the native desktop initially. Test the shared brain entry
   points so a paired phone cannot access private tasks through them.

**Exit test** — Add two similarly named tasks, restart, list both, complete
one by ID and reopen it. A stale edit must trigger refresh. Test a locked
database and a failed write. Neither may produce a success message.

### Iteration 2 — connect reminders and the island, 1–2 weeks

4. **Make reminder changes atomic.** Keep the current reminder IDs and
   `state.reminders` format readable by the previous preview. Associate an
   optional reminder ID with a task. Move read-modify-write operations from
   [service.py](../awareness/service.py) and [sources.py](../awareness/sources.py)
   into store transactions. Track due time and acknowledgement for linked
   reminders beyond event pruning. Give each snooze a fresh occurrence ID.
   Completing a task must suppress both future and already queued alerts for
   that occurrence. Undo restores the task and asks before rearming an alert.
5. **Build a shared Today view.** Return overdue tasks, today's tasks and
   upcoming reminders using the PC's local date. Group a linked alert with
   its task. Show undated work under **Later**. Order by due time with a
   stable tie-breaker. List the first three items in a spoken response and
   keep the full list available in the dashboard.
6. **Wire up controls.** Use the [dashboard bridge](../desktop/dashboard.py)
   and [island](../desktop/overlay.py) to show a compact count and one next
   action. Keep approvals, Stop and microphone status visible before task
   suggestions. Refresh after mutations, startup, wake and local midnight.
   Run database work off the UI thread.

**Exit test** — Simulate closing before a due time, reopening after it,
polling twice, opening Today, snoozing and completing. Assert a single
pending occurrence, no accidental acknowledgement on view and no alert
after completion. Cover quiet hours, disabled alerts, clock changes and
overlapping desktop and CLI writes. ZENO cannot alert while closed or asleep.

### Iteration 3 — resume safely and measure the result, 2 weeks

7. **Resume saved work.** Let the user pin a next step and a file from the
   task editor. Start with file types supported by the existing open actions.
   Recheck path, file identity, App access and normal execution approvals on
   every resume. Offer a file picker when a reference is stale. Never replay
   past clicks, sends, deletions or unfinished agent plans.
8. **Add memory controls.** Let users inspect, edit and delete saved facts,
   preferences and task references by exact ID. Explain which facts can enter
   model context. Redact fact values from logging before expanding memory.
   Removing a reference must leave the original document intact. Provide
   permanent task deletion separately from marking work done.
9. **Improve request handling.** Add regression cases for the [previous
   misses](live-evaluation.md), including invented details, changed deadlines
   and ignored output formats. Test [local answers](../brain/answers.py),
   routing and model output separately. Handle ambiguous dates with one
   focused question. Keep the local task flow working if the model fails.

**Exit test** — Run the Monday-to-Tuesday scenario offline through the
desktop. Repeat with a missing file, revoked permission, unavailable model
and cancelled approval. Verify no unintended file opens, task loss or
private content in provider requests. Then run the pilot below.

## How to decide whether 0.4 helps

These are proposed targets. Collect results before marking any milestone done.

| Measure | Test and target |
| --- | --- |
| Less work for the user | In a five-person pilot with synthetic documents, have each person resume a report, find a missed reminder and finish a task using both workflows. Alternate which workflow goes first. Aim for at least 12/15 unaided completions with ZENO and 30% lower median time on paired successes. Report failures separately. |
| Reliable state | Pass every automated restart, duplicate, cancellation, clock, permission and rollback scenario. No unsolicited actions or lost tasks in the pilot. |
| Understanding | Run a fresh typed set with the [same category counts](live-evaluation.md) and grading rules. Target at least 102/120 overall and 48/60 open-ended. Report each category, model and build. Keep replays separate. |
| Voice and delivery | First use prerecorded speech and a fake clock. Separately verify physical shortcut → Listening → request → visible result and wake → overdue review on a Windows test machine. Record wrong actions, corrections and delays. |

If people struggle to find or resume work, fix that flow before adding
more sources. If the general answer target is missed, keep improving it
separately from the offline task feature.

## Later milestones and dependencies

### 0.5 — plan the day around real commitments

The [0.5 preview](setup.md#05-day-planner-accounts) implements read-only
primary calendar planning, optional Gmail suggestions, on-demand briefings
and explicit carry-over. Review messages in Gmail or add a local task.
Live account checks are pending. The original scope follows.

Depends on the Today query and permission checks. Start with one read-only
calendar connector, proposed Google Calendar, behind its own App access
switch. Reuse [account handling](../awareness/accounts.py). Calendar access
must be granted separately from Gmail. Normalize time zones, all-day events,
recurring exceptions and cancellations. Show last refresh and unavailable
sources. Do not infer free time from an unavailable calendar.

Add optional mail follow-up suggestions using authorized metadata, with a
link back to the source and a reason for each suggestion. Let the user
convert one into a task or review a Gmail draft. Preserve send confirmation.
Build the morning briefing and evening carry-over from the same Today query.
Offer a proposed schedule for review before introducing calendar writes.

**Exit test** — With overlapping meetings, one cancelled event and a stale
inbox, suggest only genuinely free periods. Disconnect an account and verify
its cached details disappear. Refreshing twice creates no duplicate tasks.

### 0.6 — help with selected text and finding files

Can proceed after 0.4 independently of calendar work. Extend the
[UI inspector](../executor/ui_inspector.py) to read an explicitly selected
passage in supported apps. Offer Explain, Rewrite and Translate. Fall back
to user-pasted text. Add a visible, user-selected region capture through
[vision](../brain/vision.py) only when needed. Exclude password fields.
Preview edits and recheck focus and selection before applying them.

Start file search with names, dates and text in chosen folders. Return a
path and matching excerpt. Test PDF extraction next. Add a local semantic
index only if it improves a fixed set of real search tasks enough to justify
storage and processing costs.

**Exit test** — Find the correct invoice among similar names and show the
matching passage. Revoking folder access removes its results and index
entries. Switching windows during a rewrite prevents insertion.

### 0.7 — automate repeat work with verifiable results

Build on [routines](../desktop/workflows.py) and the [agent runner](../executor/agent_runner.py).
First offer **Save as routine** for successful, supported steps. Let the
user replace changing values with inputs and review a dry run. Then test
one read-only browser workflow, such as comparing two user-selected product
pages. Add opt-in demonstration recording only after reliable step validation.
Capture supported actions with visible Start and Stop controls. Exclude
credentials, raw keystrokes and continuous screenshots.

**Exit test** — A weekly report routine creates a new file, verifies the
result and stops at draft review. Interrupt it halfway and retry without
duplicating the file. A changed page or unknown outcome halts dependent
steps. Web content cannot authorize a tool call.

### 0.8 — turn work and study material into useful documents

Reuse scoped file access and verified writes. Start with an imported
transcript or study document. Produce linked decisions, owners, deadlines
or revision questions. Allow selected items to become tasks. Add document
and presentation export one format at a time. Keep live meeting capture
separate until consent, retention and deletion controls are tested.

**Exit test** — Every proposed deadline links to supporting text. Unknown
owners stay unassigned. Export opens correctly and preserves the source.

### 0.9 — broaden voice support and phone continuity

Collect consented English, Hindi and Hinglish test phrases from 0.4 onward.
Evaluate [transcription](../voice/local_stt.py) separately from intent,
date and name parsing. Add per-language corrections and uncertain-time
confirmation. Extend the paired phone interface with a minimal Today view
only after device-specific permissions and revocation work. Let users choose
on-demand briefings or proactive suggestions with quiet hours and rate limits.

**Exit test** — Publish separate results per language for the same everyday
tasks. Verify that locked, revoked and media-only sessions cannot read
private tasks or resume files. Test with a real paired phone separately.

### 1.0 candidate — validate distribution

Use the [launch checklist](launch-readiness.md) throughout development.
Record evidence by build for clean installation, upgrade, rollback,
uninstall, accessibility, hardware, account integrations, privacy and
security review. The version label alone authorizes no release.

## Engineering checks for every change

- Keep new data sources opt-in. Apply [App access](../app_access.py) at
  collection, display and execution. Treat email, page and document text as
  data. Test disabled access explicitly because the default
  [test fixture](../tests/conftest.py) enables all registered features.
- Test schema upgrades on a copy of a synthetic 0.3.1 profile. Simulate
  interrupted migration, opening the profile in the previous preview and
  upgrading again. Preserve unrelated data. Document any feature that the
  older build cannot display or honor.
- Follow [Contributing](../CONTRIBUTING.md) using the project environment.
  Start with the affected suites, then run the full offline suite and
  documentation check. Use fake providers, clocks and desktop actions.
  Schedule live provider and hardware checks separately with permission.
- Update [setup](setup.md), [privacy](privacy.md), relevant feature guides,
  example settings and [changelog](../CHANGELOG.md) alongside each change.
  Record test results, limitations and rollback behavior in the review.
