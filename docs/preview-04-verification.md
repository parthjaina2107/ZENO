# ZENO 0.4.0 preview verification

Windows x64, 16 December 2026. The [candidate installer](../installers/ZENO-Setup-x64.exe)
was built with Inno Setup 6.4.3 from `f721693` and committed with its
[checksum](../installers/ZENO-Setup-x64.exe.sha256) in `16cd462`.
The installer is unsigned. No public release has been published for 0.4.

## Automated checks

- Local Python 3.11 suite with offscreen Qt, isolated profiles and simulated
  providers and OS operations. 685 passed in 115.90 seconds. SpeechRecognition
  imports deprecated aifc and audioop modules.
- Both jobs passed in the [GitHub Windows run](https://github.com/parthjaina2107/ZENO/actions/runs/49853894371)
  at `16cd462`. The [installer job](https://github.com/parthjaina2107/ZENO/actions/runs/49853894371/job/153620331022)
  verified the EXE digest, installed program files against Git, the private
  runtime, dashboard launch, speech model load and a local Qwen response.
  It simulated dependency failure, upgraded, rolled back to 0.3.1 and
  reinstalled 0.4. A synthetic task survived. Uninstall kept the profile
  database and a user note. The test used silent setup on a fresh runner.
- The EXE downloaded from GitHub matched the local build. SHA-256 was
  `1f83683a0f5fad1008897a5bdd99ab2ecfb540f19430025280833cb1db26ec95`.
- Ten English phrases synthesized as Windows WAV files reached the expected
  task commands using local faster-whisper base. No uncertainty flag fired.
  The replay covered adding tomorrow's report, listing tasks, asking about
  today, marking done, reopening, setting a reminder, snoozing, reviewing
  completed tasks, resuming and completing. It checked decoded commands,
  without microphone input, speaker feedback or desktop actions.

## Typed request trial

The first run at `b617013` used 120 distinct prompts, seed 2201875531,
a new desktop engine per request, local Qwen3 4B when needed, live public
weather and sports sources, and synthetic files and reminders. No personal
inboxes or paid APIs were used. The attached [case ledger](../evals/preview-04.md)
records the inputs and first outcomes. Grading includes human judgment
about completeness and accuracy. Timing and real alert presentation were
outside this trial.

| Group | First pass | Notes |
| --- | --- | --- |
| Questions and writing | 52/60 | 40 were repetitive ordering, apology or short email patterns. Eight more varied prompts missed a requirement. |
| Calculations and dates | 20/20 | Tested percentages, distance conversion, dates and products. |
| Weather | 10/10 | Compared returned city, temperature and humidity with the response. Unqualified Kochi resolved to Japan. Specify the country when a name is ambiguous. |
| Sports | 10/10 | Checked the provider feed and the 48-hour inclusion window. Six scoreboards had only fixtures outside that window. |
| File creation and scheduling | 10/20 | The ten file cases used an incorrectly configured harness. All ten timer and reminder cases produced saved events. |

The raw total was **102/120**. The harness placed output inside ZENO's
protected data folder for all ten file cases. ZENO correctly refused these
writes. A separate replay with permitted temporary folders produced five
folders and five notes containing the expected text. The ten invalid cases
stay in the raw denominator. The run cannot establish a comparable
improvement over the [previous trial](live-evaluation.md).

After the writing changes, a second run of the same prompts used separate
profile and document folders. The test model timed out repeatedly and was
stopped during the run. This replay is unsuitable for a model quality
comparison. The file outputs and stored reminder intervals checked out,
and cases 25 and 51 produced the requested drafts locally.

## Checks requiring people and physical hardware

Use synthetic work only. Record build, device, settings, elapsed time,
wrong actions and corrections. Leave unchecked until observed.

- [ ] After sign-in, start with ZENO closed, press Ctrl+Space, wait for
  Listening and speak a task. Repeat warm. Verify Stop, disconnected
  microphone and shortcut conflict behavior.
- [ ] Set a task alarm, let the test laptop sleep through it and wake it.
  Check one overdue entry, quiet hours, snooze, dismissal and no duplicate
  alert after completion. Repeat after quitting and reopening ZENO.
- [ ] With five volunteers, compare resuming a report, finding a missed
  reminder and completing work with their current method and Today.
  Alternate the order. Record unaided successes out of 15, failures,
  interactions and median time on paired successes. Targets are 12/15 and
  a 30% reduction. No participant results have been collected.
