# ZENO 0.7.1 preview verification

The unsigned [Windows x64 installer](https://raw.githubusercontent.com/parthjaina2107/ZENO/1d9a2d09cee942f8d25165a0b0cb4e5fbe965b00/installers/ZENO-Setup-x64.exe)
was built from `7221685` and pushed in `1d9a2d0`. Its GitHub download
matched SHA-256 `a1422abc991c0567a13d77d583ea1bee12fbcaafda7fd27cf404c402423155d1`.
See [Home and Shortcuts setup](setup.md#071-voice-and-island).

## Local verification

- 730 tests passed in 67.25 seconds. SpeechRecognition emitted two existing
  deprecation warnings for aifc and audioop. Dependency, documentation and
  JavaScript syntax checks passed.
- Ten synthetic English Windows speech samples were replayed through cached
  faster-whisper base on CPU. The nine commands routed to the intended
  local calculation or action type and the digit sequence kept its order.
  An English-only run with added Gaussian noise at approximately 20 dB
  signal-to-noise ratio produced the same outcomes. The original decoder
  also passed the clean synthetic set. This does not measure improvement
  on real microphones.
- [Speech tests](../tests/test_speech_fix.py) cover local calculations
  after an app request, decoder uncertainty, disabled permissions and
  simulated launches. [Dashboard tests](../tests/test_dashboard_island.py)
  cover the compact reminder, routine editing and screen navigation.
- Offscreen Qt checks examined Home, Today, Shortcuts, Assist, Activity,
  Preferences and App access at 600, 800 and 1200 pixels wide. No view
  required page-wide horizontal scrolling. A separate run created a
  routine with the launch buttons, previewed it from Home and verified
  dispatch to a mock controller. A report was verified in a temporary
  folder and its form cleared on leaving Shortcuts.

## Windows installer

Both [Windows jobs](https://github.com/parthjaina2107/ZENO/actions/runs/50112740560)
passed for `1d9a2d0`. Python 3.11 ran 730 tests in 63.17 seconds with two
warnings. GitHub also reported that the pinned actions targeting Node 20
ran on Node 24.

The installer test verified the EXE checksum and compared installed files
with Git. It loaded the speech model offline, obtained a local Qwen reply
and opened the installed dashboard. A simulated dependency update failure
left the active environment intact. The test then upgraded successfully,
restored 0.7.0 and reinstalled 0.7.1. A saved task and routine survived
those changes. Uninstall preserved the personal task database.

## Manual checks still open

Use Test microphone with the original input device. Compare the island
transcript with the spoken request, then verify actual launches of
Calculator and Notepad. Test the same conversion and percentage after
a launch. If short English phrases are misdetected, try English in
Preferences. Check Windows display scaling, real microphones and language
switching separately. See the [0.7 report](preview-07-verification.md)
for prior outstanding provider checks.
