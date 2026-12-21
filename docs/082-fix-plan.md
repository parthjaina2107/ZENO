# ZENO 0.8.2 error-fixing plan

**First priority** is to stop a cancelled action from going ahead and keep forgotten information out of later replies. Then make invoice answers reliable, retest spoken requests and verify the packaged app. Keep new features out of this pass.

## Implementation results

The [verified preview](preview-082-verification.md) includes the fixes below.
The status labels in the original plan describe the scan before implementation.

| Source checkpoint | Implemented and tested |
| --- | --- |
| `84b5e27`, `5cf9e16` | Draft cancellation, session memory refresh, concurrent settings writes, short answers, speech shutdown and stale guidance |
| `91240ff` | Reject a changed batch before applying approved code |
| `a9cd7fc` | Block ambiguous dates and incomplete invoice searches |
| `f9f74e6`, `c58b068` | Task and input guards, asynchronous templates, Qt signal names and cleanup after interrupted remote reviews |
| `2cb5583` | Rebuilt installer, verified download and both Windows checks |

For the earlier build at `2cb5583`, all 841 automated tests passed locally and in Windows CI. The four additional
cases below now have regression coverage. Physical voice, mixed display
scales and live accounts remain manual checks.

## Maintenance checks

[Windows CI](https://github.com/parthjaina2107/ZENO/actions/runs/50803693401)
and the local suite passed all 845 tests. The installer job verified the
source payload, upgrades and uninstall on build `0846469` from `85a1ebd`.

The follow-up on Windows cleared the 241 remaining Pyright diagnostics
and three Ruff ASYNC109 findings. Pyright 1.1.414 checked 109 non-test
Python files with Python 3.11. Ruff 0.17.6 checked all 157 tracked Python
files with the same rule set used in the scan. No diagnostic rules were
disabled. Remote review deadlines include delivery, and existing callers
can still pass the timeout by name. Both SpeechRecognition deprecation
warnings remain separate from these checks.

To reproduce with the project environment and the tools available via uv,
run the following in PowerShell at the repository root.

```powershell
$files = git ls-files '*.py' | Where-Object { $_ -notmatch '^tests/' }
uvx pyright@1.1.414 --pythonpath .\.venv\Scripts\python.exe --pythonversion 3.11 $files
uvx ruff@0.17.6 check --target-version py311 --select F,B,PLE,ASYNC (git ls-files '*.py')
```

## What the scan established

The scan covered all 264 files tracked at `b76a99c` on `codex/zeno-0.8.2`, including 157 Python files. The website, Aurora, private profiles, generated files and virtual environment are outside this repository scope.

| Check | Result |
| --- | --- |
| Same seven expanded test files against two source trees | 174 passed and 20 failed against an isolated export of `b76a99c`. All 194 passed with the local candidate changes. Several cases exercise the same defect. |
| Complete local candidate suite on Windows | 823 passed. SpeechRecognition emitted deprecation warnings for `aifc` and `audioop`. |
| Additional checks using temporary files | Four gaps reproduced on both trees, detailed below. They were outside the passing suite. |
| Static checks | Python compilation, JavaScript syntax, PowerShell parsing, dashboard ID and label references, image file checks, documentation checks and compatibility of 113 installed packages passed. The existing EXE matched its stored checksum. |

**Candidate** means a change exists locally with passing tests. **Open** means the behavior still needs a fix. The original scan predates the rebuilt installer.

## 1. Protect user decisions

### Gmail and dependent actions · Candidate

Review `awareness/gmail.py`, `desktop/requests.py` and `desktop/engine.py` together. “Don't send it” must clear the pending code. Check that the reviewed draft still matches after each wait and immediately before sending. A cancelled draft save must never enable a later send. A folder creation without a verified result must stop the dependent email step.

**Pass when** mocked cancellation during draft creation and a session lock during the final version check cause zero send requests. Replaying the old code must fail. A valid approved draft still sends once. Run `test_gmail.py` and `test_natural_desktop.py` with fake accounts.

### Saved memory and access settings · Candidate writes, open reads

1. Open two memory instances on one temporary profile containing “language = Hindi”. Forget it in the first. The second still lists Hindi while a new instance sees no fact.
2. Keep the candidate's locked updates, atomic replacement, exact key lookup and honest save failures. Refresh the saved profile before recall, listing and prompt construction. Route direct preference reads in `brain/companion.py` through the same snapshot. Preserve separate conversation histories. A failed read must never restore old facts.
3. Extend `test_memory.py`, `test_companion.py` and `test_app_access.py` with two processes, concurrent writes to different keys, revoked access, corrupt JSON and a failed replacement. No forgotten fact may appear in a new lookup or prompt. Asking for “age” must never retrieve “language”.

Verify the adjacent `.lock` files, existing profile paths and older-version upgrade precautions in [setup](setup.md), [privacy](privacy.md) and the [changelog](../CHANGELOG.md) with the source change.

### Coding approvals · Open

An isolated test validated a proposal for `n=1`, changed its in-memory content to `n=2` and called `apply_plan`. The second value was written. This tests the function boundary. A normal desktop interaction that changes the proposal was not observed.

In `executor/coding_workspace.py`, freeze the reviewed paths, order, file count and before/after digests before waiting for approval. Validate the entire batch against that snapshot before the first write. Apply only the checked bytes. Preserve the existing on-disk change checks, backups and rollback.

**Pass when** changing content, renaming, adding, dropping or reordering files during fake approval leaves the project untouched and requires fresh review. Cover a valid batch and a mid-write failure in `test_coding_workspace.py`. No external coding service is needed.

## 2. Prevent incorrect invoice reminders · Open

| Reproduction | Change | Pass condition |
| --- | --- | --- |
| One line reads “Due 2040-02-01 or 2040-03-02”. ZENO selects the first date. | In `desktop/documents.py`, detect alternatives and ranges under one label. Ask for clarification and clear any previous invoice context. | The follow-up “Remind me the day before” creates zero reminders. Repeated identical dates remain valid. |
| A newer file contains “Invoice” only in its text. Simulate a failed read-handle check. Search reports zero skipped files and selects an older invoice. | In `executor/passage_search.py`, surface failed verification as an unreadable file. Propagate the incomplete result to the newest-file lookup. | The reply says the search was incomplete. No newest file is claimed and no reminder is armed. |

Add both cases to `test_document_commands.py` first. Also test a unique valid date, a tied timestamp, revoked access and an edited source. The answer must cite the document. A follow-up request must create exactly one local reminder.

## 3. Retest everyday work and voice · Candidate, hardware checks open

| Scenario | Acceptance check |
| --- | --- |
| Open Calculator, Calc and Notepad, then ask for 18% of 750 | Each app opens once. A standalone calculation returns **135** in one line. “Put that number in Notepad” uses 135 only after verifying the editor. |
| Say and type “Convert 5 km to miles” | Both return approximately **3.11 miles**. Record the exact Heard text, interpreted request and result separately to distinguish transcription from routing. Test compact units, percentages, ordinal dates and February 29 around 2100. |
| Interrupt speech and immediately start another turn | Old speech stays stopped, the queue drains and the next request works. Repeat during playback, during generation and at exit. |
| Start screen help twice or change the selection while waiting | Ignore late outlines, report success only for visible guidance and discard stale previews. Follow the [screen checklist](preview-082-verification.md) on real displays and a disposable editor. |

Run the everyday, voice, speech, natural desktop and screen guidance tests. Repeat each spoken request three times from cold and warm starts. Record corrections, elapsed time and unintended actions. Keep physical microphone accuracy open until measured.

## 4. Triage diagnostics and verify the Windows build

1. Pyright reported 334 diagnostics across 109 non-test Python files. Review the ten possible unbound-variable reports in task attachments, input targeting and WebSocket authentication first. Add tests for reachable faults. Simplify guards or type declarations where control flow is already safe.
2. Ruff reported 77 findings with `F,B,PLE,ASYNC`, including 60 unused imports or locals. Review Qt object lifetime and optional imports before removing anything. Move template reads off the async request thread in `server/app.py` and test missing pages. Track remaining diagnostics separately from confirmed runtime failures.
3. For each checkpoint, reproduce the issue in isolation, run the affected tests, inspect the diff and commit only reviewed files. Use the project environment, a disposable profile and mocked providers. Run `python -m pytest tests -q`, `python scripts/check_docs.py --base b76a99c` and `git diff --check` before packaging.
4. Build from committed source with `packaging/windows/build.ps1`. Verify the EXE and checksum together, push to the preview branch and run the Windows workflow on that exact commit. Require both test and installer jobs to pass, including upgrade, profile preservation, rollback and uninstall. Verify the downloaded checksum and record the commit, workflow and retest evidence.

Keep the existing installer available for rollback. Leave real accounts, remote-device checks, signing and other [launch checks](launch-readiness.md) open until separately verified.
