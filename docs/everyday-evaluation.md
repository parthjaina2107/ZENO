# Everyday requests in 0.3.0 preview

These checks cover specific English requests on one development PC. They do
not measure a general success rate, certify real microphone accuracy or
establish a comparison with other assistants.

## Offline benchmark

The development set was written before implementing the new shortcuts and
deliberately emphasizes the gaps. On the 0.2.1 code it passed 14 of 108 cases.
With the changes it passed all 108. A second run with seed 9925886 passed
108 of 108 on the first run with that seed. It changed values, combinations,
names, prefixes and order using the same templates. The two runs are related.

| Check | Passed on seed 9925886 | What was evaluated |
| --- | ---: | --- |
| Arithmetic, percentages and splitting | 18/18 | Numeric result |
| Unit conversions | 15/15 | Converted number |
| Calendar | 9/9 | Day of week and date |
| Timers and reminders | 16/16 | Persisted label and due time, without waiting for alerts |
| Folders, notes and checklists | 24/24 | Directory layout and file contents under a temporary root |
| App, media, search and PC requests | 26/26 | Ordered action names and parameters, with no Windows actions executed |

To repeat on Windows with the development environment, run these PowerShell
commands from the repository root. Omit the seed for the original set.

```powershell
$env:ZENO_CASE_SEED = '9925886'
.\.venv\Scripts\python.exe -m pytest tests/test_everyday_benchmark.py -q
```

The tests isolate the profile, disable model reasoning and allow only temporary
folder and file creation in the executor. Other tests cover invalid targets,
existing files, denied access, cancellation, ambiguous times, quoted content,
compound requests and model output handling. Additional tests caught a unit
scale error and a next-day reminder issue outside the original templates.
Both were fixed before packaging.

## Separate exploratory checks

- **Synthetic speech.** Windows speech synthesis produced 32 English WAV
  clips. Local faster-whisper base transcription and the assistant's reply or
  action parameters matched 30/32 on the first pass (93.75%). The misses were
  “open the calculator” and “how many minutes are in three hours”. After
  changes to article and spoken-number handling, the same clips matched
  32/32. A replay is not an independent sample. No physical microphone,
  ambient noise, wake detection, actual app launch or playback was tested.
- **Open-ended questions.** In a separate development run using local Qwen 3
  4B with no tool execution, 15 of 20 responses met a manual first-pass
  review. Examples included translation, summarizing a short note, Python
  explanations and planning a day. Five missed requests involved a length
  constraint, an incomplete exercise suggestion, live weather, live sports
  and a recipe that received a follow-up instead of instructions. These are
  subjective checks on an intermediate build. Live weather and scores require
  fresh data that the offline assistant cannot supply.
- **Local drafting.** Early trials saved two request echoes. A further
  trial invented meeting details. After prompt and validation changes, four
  test files were saved under temporary folders for an algebra plan, book club
  invitation, camping checklist and Python example. File creation alone does
  not establish quality. Drafts may include placeholders or inaccurate details.
  Review them before use. The Python example was saved as text, not executed.

There was no live inbox, paid coding-provider, real phone or hardware test.
Coding integration tests use controlled fixtures. The [launch checklist](launch-readiness.md)
continues to track manual and distribution work.
