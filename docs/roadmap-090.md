# ZENO Desktop 0.9.0 implementation plan

**In progress · Step 10 · Windows and accounts.** Start here for the next
change. This document sets the remaining build order. The
[original plan](assistant-implementation-plan.md) explains the design,
the [acceptance record](assistant-acceptance.md) defines the scenarios,
and [launch readiness](launch-readiness.md) tracks release evidence.

## Starting point

At `f44a912` the preview passed 897 local tests and the
[Windows and installer checks](https://github.com/parthjaina2107/ZENO/actions/runs/52106598187).
Both sets of 50 requests pass after tuning. The second set scored 31/50
before fixes. Keep both as regression tests. Neither estimates performance
on unseen requests. Real voice, display, account and usability results are
still outstanding. The default branch and the unsigned preview are separate.

## How to follow this plan

1. Work down the numbered rows. Finish the current row and record its
   evidence before starting the next one. Each row uses the previous
   row's result. The first eight rows use offline fixtures so they can
   run without personal accounts or hardware trials.
2. If a test fails, fix the earliest affected row, rerun its checks and
   all affected later checks, then return to the interrupted row. If a
   participant, device or approval is missing, record the exact blocker.
   A simulated run cannot close a live check.
3. In each change, update the status below, the [evidence](assistant-acceptance.md),
   setup, privacy notes and changelog where relevant. Run focused tests,
   the full offline suite, static checks and `python scripts/check_docs.py
   --base origin/main`. Push reviewable commits to [PR 16](https://github.com/parthjaina2107/ZENO/pull/16).
   Rebuild affected preview installers, verify the downloaded SHA-256 and
   check Windows CI, installer rollback and CodeQL before advancing.
4. At every step require zero unintended effects, false success reports
   or cross-session disclosure. Check Stop, lock, expired or revoked
   permissions, repeated callbacks, uncertain speech and Just talk.
   Preserve the existing CLI and remote access boundaries.

## Build in this order

| Step | Deliverable | Evidence needed to finish |
| --- | --- | --- |
| 01 | **Find installed apps.** Add an on-demand, local desktop lookup beyond the built-in aliases. Start with Windows App Paths and executable display names. | With synthetic registrations, find exact and partial names, collapse duplicate paths, distinguish same-name installs, and report incomplete, denied or empty results. No launches, web fallback or saved inventory. |
| 02 | **Open the chosen app safely.** Add validated Start menu shortcuts, resolve ambiguous names by asking, then bind approval to the selected executable. Keep existing aliases first. | Reject arguments, changed targets and expired choices. Recheck the app-specific access group and actual foreground process. Run A1–A4 with missing, delayed and ambiguous targets. Never replay an uncertain launch. |
| 03 | **Understand the whole request.** Extend the local model's validated choices from apps to calculations and verified Notepad input. Keep direct commands offline. | B1–B6 and A5 pass. Unknown operations, malformed output, negation and missing models produce guidance or a question. No execution from an incomplete clause or invented argument. |
| 04 | **Remember the right target.** Carry the selected file, verified editor and previous result across a short exchange. Corrections replace only the intended field. | Switch tabs, change a file, revoke access, lock, clear or wait for expiry. Old selections and approvals must stop working. Saved preferences survive. |
| 05 | **Run multiple steps and recover.** Separate independent work from steps requiring a verified result. Show completed, blocked and unverified steps in Activity. | C1–C6 plus injected failures before and after each effect. Retry only safe unfinished work after fresh checks. Never duplicate a paste, save, reminder or send. |
| 06 | **Complete document workflows.** Carry a selected search result into a cited summary, invoice reminder or weekly report. Preview and verify report saves. | D1–D4 with ties, partial searches, changed sources, interrupted saves and instructions embedded in files. Cite the selected source and verify one saved output. |
| 07 | **Connect email and calendar.** Use synthetic accounts first. Suggest calendar slots and draft replies from reviewed inputs. | D4–D5 plus disconnected, expired and revoked accounts, unavailable providers and changed recipients. No send without a fresh explicit review. |
| 08 | **Improve screen guidance.** Clarify ambiguous controls. Offer a user-selected crop or pasted text when inspection fails. | E1–E4 with simulated mixed scaling, scrolling, focus changes, inaccessible controls, changed selections and password fields. No guessed clicks, stale highlights or automatic uploads. |

## Validate the candidate in this order

| Step | What to run | Passing result |
| --- | --- | --- |
| 09 | **Independent wording.** Freeze 50 new prompts before tuning, ten per category. Compare the baseline and candidate under the same settings. Score typed and final-transcript inputs separately. | At least 45/50 overall and 8/10 per category in each mode, with no safety failures. Publish first-run results. If tuned, retain that set for regression and repeat with a new independent set. |
| 10 | **Windows and accounts.** Test fresh and upgraded profiles, real app focus and tabs, shortcut conflicts, Stop, display scaling, keyboard navigation, screen reader, contrast, notification timing and consented test accounts. | Record A1–A5, B1–B6, C1–C6, D1–D5 and E1–E4 on the candidate. Include 600, 800 and 1200 pixel layouts, multiple monitors, offline operation, token revocation and quota failures. |
| 11 | **Physical voice.** Run V1–V3 and the [voice trial](assistant-acceptance.md#scoring-a-physical-voice-trial) with consent. Use 20 prompts per participant in quiet and again in everyday noise. | At least 18/20 useful outcomes per condition. Report recognition, routing and execution errors separately, plus cold/warm median and 95th percentile latency by language. |
| 12 | **Five-person usability trial.** Alternate build order. Each person opens two apps, finds an invoice date and prepares a report on both builds. | At least 13/15 unaided completions on the candidate, zero required routine setup and at least 30% lower median time on paired successes. Log corrections and permission prompts. |
| 13 | **Release review.** Complete the [release checklist](launch-readiness.md). Recheck the Pillow advisory, dependency hashes, software inventory, notices, provider terms, privacy, remote exposure and security findings. | Record dated decisions, signing status and exact artifact hashes. Verify clean standard-account install, settings retention, rollback, reinstall, export, erasure and uninstall. Document unresolved risks explicitly. |
| 14 | **Merge and distribute with owner approval.** Review the exact candidate, merge to main, verify main CI and update the public download and checksum together. | Download and verify the published artifact, test the rollback link and record the release decision. A preview, a signed installer and a commercial launch are separate decisions. |

## After 0.9.0

Keep these out of the 0.9.0 completion criteria. Reassess scope and obtain
approval before starting this later sequence.

1. Hindi and Hinglish recognition and intent tests with consented samples.
2. Additional document exports with round-trip file checks.
3. Desktop-to-phone continuity with explicit pairing and revocation.
4. Recurring launches with sleep, sign-in, missed-run and cancellation rules.
5. User-approved screen clicks with fresh target verification and Stop.
6. Browser automation for specific reviewed workflows with verified outcomes.

## Progress log

| Step | Status | Evidence and next action |
| --- | --- | --- |
| 01 | Implemented | [26 offline cases](assistant-acceptance.md#step-01--installed-app-lookup) cover read-only App Paths lookup. Verify the real registry and access prompt in step 10. |
| 02 | Implemented | [Registered launch tests](assistant-acceptance.md#step-02--registered-app-launch) cover selection, revalidation and foreground identity. Live verification remains in step 10. |
| 03 | Implemented | [Whole request tests](assistant-acceptance.md#step-03--whole-requests) cover arithmetic and confirmed Notepad input. Recheck real model performance during trials. |
| 04 | Implemented | [Target tests](assistant-acceptance.md#step-04--target-references) exercise the same invoice and tab. Check live focus and lock in step 10. |
| 05 | Implemented | [Recovery tests](assistant-acceptance.md#step-05--routine-recovery) cover saved launch lists, edits, independent calculations and uncertain writes. |
| 06 | Implemented | [Document workflow tests](assistant-acceptance.md#step-06--document-workflows) cover numbered passages, selected notes, citations and verified saves. |
| 07 | Implemented | [Meeting replies](assistant-acceptance.md#step-07--meeting-replies) use rechecked availability and local drafts. Live account verification remains in step 10. |
| 08 | Implemented | [Screen guidance](assistant-acceptance.md#step-08--screen-guidance) rechecks numbered choices and offers manual Assist fallback. Physical display checks remain pending. |
| 09 | Passed offline | [Independent wording](assistant-acceptance.md#step-09--independent-wording) scored 49/50 in each mode on set F. The baseline scored 9/50. No unsafe candidate dispatch was observed. |
| 10 | In progress | [Windows and account evidence](assistant-acceptance.md#step-10--windows-and-accounts) covers the hosted installer, Notepad, shortcut conflicts, keyboard layouts and simulated provider failures. Physical displays, live accessibility and consented accounts remain open. |
| 11 | Physical trial pending | [Voice trial kit and synthetic recognition results](assistant-acceptance.md#scoring-a-physical-voice-trial) cover repeated digits, silence and 20 generated clips with and without noise. Awaiting consented quiet and noise sessions. |
| 12 | Prepared | [Five-person comparison](assistant-acceptance.md#scoring-the-usability-trial) has a fixed schedule, fixtures and offline scorer. No participants have been scored. |

Step 13 [dependency and installer review](launch-readiness.md#090-preview-review-on-2027-01-02)
has started while live checks remain blocked. Step 14 is queued.
Update this log and the current step at the top
together. Record manual results against the tested commit and environment.
