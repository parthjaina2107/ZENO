# ZENO desktop audit, 13 December 2026

This review covers the Windows source checkout at `c886827` with local voice
and shortcut changes, using Python 3.11. The separate website and Aurora
workspaces were outside the desktop repository test suite.

## What passed

| Check | Evidence |
| --- | --- |
| Full automated suite | 668 passed in 37.33 seconds, zero failures or skips, two deprecation warnings |
| Windows activation | Verified the per-user Startup shortcut, running helper and reserved Ctrl+Space binding with ZENO closed |
| Event delivery | A Windows message posted to a private Qt test loop reached the callback once. Simulated handoff covered repeated activation during launch, quit and disable |
| Hidden launch | The virtual environment's pythonw ran the desktop entry point with a replacement voice callback. The callback ran once after the island intro finished, or immediately with reduced motion. The CLI rejected a standalone listen flag |
| Dependencies | uv found no version conflicts among 112 installed packages |
| Static checks | Ruff found no undefined names, invalid exports or unbound locals across 129 Python files. Node parsed both first-party server scripts |
| Packaging | The existing preview executable matched its SHA-256 file. This only checks consistency with the stored digest |

## Gaps in priority order

1. **Voice on real hardware remains unmeasured.** The microphone stayed off.
   A real sign-in, physical keypress, first spoken word, recognition and
   completed action still need one combined test. Measure launch-to-Listening
   time on cold and warm starts, then test cancellation, a disconnected input
   and a shortcut conflict. Wait for Listening before speaking.
2. **Everyday answers still need work.** The earlier English typed evaluation
   on 150 new requests recorded 120 first-attempt successes (80%). Weather
   scored 8/13, sports 8/12, open questions 57/75, calculations and dates
   22/25, files and scheduling 25/25. Prioritize missing data, correct dates
   and following requested formats. Retest new requests separately for voice,
   typed input and coding. Passing known [rechecks](answer-quality.md) cannot
   establish a new first-attempt rate.
3. **Deployment depends on this checkout.** The [helper](setup.md#start-zeno-by-voice-shortcut)
   uses the project directory and virtual environment. Moving either can break
   startup. The existing installer predates these changes. Verify a rebuilt
   package in a clean Windows environment, including upgrade, opt-in startup,
   rollback and uninstall, before distributing it.
4. **Provider and security checks remain open.** This isolated run did not
   use live accounts, paid providers, a physical phone or remote desktop
   control. Follow the [release checklist](launch-readiness.md) for these
   manual checks. Dependency compatibility does not establish vulnerability
   status.
5. **Maintenance.** Ruff rules F, B and PLE reported 72 findings. Of these,
   46 were unused imports and 14 unused variables. Review the speech
   cancellation callback in voice/speaker.py and paired input lengths in
   executor/coding_workspace.py before cosmetic cleanup. These are review
   leads, not confirmed runtime failures. SpeechRecognition imported deprecated
   aifc and audioop modules. Recheck compatibility before changing Python.

The suite used an isolated data directory, offscreen Qt and disabled awareness.
It exercises programmed scenarios. Its pass percentage cannot estimate how
often ZENO completes unfamiliar requests.
