# Commercial launch readiness

ZENO is a development preview. This checklist is a release gate, not a statement
that the product is launch-ready. ZENO’s original code is under the [MIT License](../LICENSE). No release date, legal approval or production support commitment is
implied. Record evidence and the tested commit before checking off a release gate.

## 0.9.0 preview review on 2027-01-02

- Source `324107d`, [Windows x64 preview](https://github.com/parthjaina2107/ZENO/tree/a3d06414d1441e89974b4cffa84e95a3ebb4f5f6/installers).
  The downloaded EXE and published checksum matched SHA-256
  `85f7031fdacd59ebb904b46ad6a7e87d4ea8de80a3ce6c2505faa25c29b03341`.
  Authenticode reported NotSigned. Do not distribute as a signed release.
- GitHub reported one open Dependabot alert on the default branch and
  zero open code scanning or secret scanning alerts at review time.
  [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)
  listed Pillow through 13.0.0 and no first patched version. The preview
  pins 13.1.0 outside the listed range and retains the ImageMath block.
  Recheck the advisory and default branch status before release.
- A fresh Windows Python 3.11.16 environment installed 107 locked packages
  with hash enforcement. Dependency compatibility passed. The
  [inventory check](../packaging/windows/README.md#python-inventory)
  found 18 distributions without notice files in their dist-info metadata.
  Review those packages individually, including WinRT, tokenizers and
  onnxruntime. Review the remaining notices for completeness as well.
- Still open are hardware, account and participant trials, standard-user
  installation, export and erasure, provider terms, remote access review,
  full third-party inventory and signing. This evidence covers a preview.

## Repository foundation

The [0.8.2 preview checks](preview-082-verification.md) covered the
Windows installer and a native test button. Keep the screen help checks
open for physical monitors at different scales, real microphone input,
focus changes, password controls and live editors. Synthetic tests do
not verify user hardware, online providers or the usability pilot.

- [x] Source installation and upgrade instructions, including account setup links.
- [x] Desktop shortcut and cancellation documentation.
- [x] Data-flow/storage overview, security-reporting route and support instructions.
- [x] Contribution instructions, pull-request checklist and an unreleased changelog.
- [x] Documentation validation and a Windows test workflow definition.
- [ ] Record a successful GitHub Actions run for the release candidate.
- [x] The default branch rejects deletion and force pushes (GitHub ruleset 27020606).
- [x] Require pull requests, resolution of review conversations and both Windows test and installer checks on the default branch (ruleset 27055129).
- [x] Enable dependency alerts, automated security fixes and default CodeQL analysis.
- [x] Require CodeQL results for main. New high or critical security findings and error-level findings block merges. Repository Actions require SHA-pinned actions and allow GitHub-owned actions. External contributors' fork workflows need maintainer approval.
- [ ] Require independent review when a second write collaborator is available.

The remote-control tests cover simulated desktop lock, pairing consent, origin
checks and media-only restrictions. A real phone over HTTPS, a physical Windows
lock during control and the native approval dialog still need manual verification.

## Product scope and owner decisions

- [x] Adopt MIT for ZENO’s original code.
- [ ] Decide the commercial distribution model.
- [ ] Establish the supported Windows versions, minimum hardware, target users,
  product name/branding and support contact.
- [ ] Decide customer-provided API keys versus a managed service, with budgets,
  quota behavior and any billing/refund/cancellation terms.
- [ ] Publish an accurate feature/support matrix. Distinguish notification access
  from full messaging access, and implemented tools from general computer control.
- [ ] Verify opt-in desktop tray and island alerts, focus mode and quiet hours
  in a packaged Windows session before including proactive updates in a release.

## Distribution, dependencies and updates

An unsigned per-user preview installer, its SHA-256 and the manual fallback
are available from the README. Clean-machine validation and signing remain
pending. The package build and its hashed Windows Python dependencies are in
`packaging/windows`.

- [ ] Produce a versioned, reproducible Windows installer from a clean build.
  Existing local `build/` or `dist/` directories are not published release evidence.
- [ ] Lock the complete release dependency graph, record hashes and generate a
  software bill of materials plus third-party notices for the actual artifact.
- [ ] Review Qt/PySide and bundled dependency/model license obligations for the
  chosen distribution. [Qt for Python licensing](https://doc.qt.io/qtforpython-6/licenses.html)
  documents third-party components and applicable notices; the final combination
  and distribution require review.
- [ ] Review the production suitability and terms of each online provider.
  [edge-tts](https://github.com/rany2/edge-tts) accesses Edge's online speech service;
  its library license does not by itself establish production service rights or
  an availability guarantee. Choose and validate a supported commercial TTS plan.
- [ ] Sign Windows artifacts, publish checksums and verify installation under a
  standard account without a development Python installation.
- [ ] Add an update/rollback process that preserves configuration and data, plus
  an uninstaller with explicit data-retention choices.
- [ ] Move remaining source-directory runtime writes into appropriate per-user
  storage before installing into protected application directories.

## Accounts and data

- [ ] Publish a product privacy policy and terms with the actual operator,
  contact details, retention and external processors. The current privacy document
  is a technical overview, not the final product policy.
- [ ] Present microphone, notification, mail, screen and online-provider choices
  clearly during onboarding, and verify denial/revocation behavior.
- [ ] Complete the applicable Google OAuth verification for public distribution.
  The current `gmail.readonly` permission is a restricted scope; review Google's
  [scope and verification requirements](https://developers.google.com/workspace/gmail/api/auth/scopes),
  including additional requirements when restricted data is transmitted/stored on
  servers. Reassess the least scope the implementation actually needs.
- [ ] Validate Microsoft app registration, supported account types, tenant/admin
  consent and production sign-in branding.
- [ ] Provide explicit disconnect, export and deletion controls; test that local
  token removal and provider access revocation are handled distinctly.
- [x] Provide configurable retention for new per-user audit logs, task reports and screenshots.
- [ ] Review historical data, logs and provider errors for personal content.
- [ ] Review secret storage for the final product; current OAuth tokens use DPAPI,
  while the user-provided Gemini key is configured in a local `.env` file.

## Reliability and security gates

- [ ] Perform a threat review of prompt injection, tool parameters, file
  overwrites, private notifications, screen content and remote trust boundaries.
- [ ] Confirm least privilege, cancellation before each next action, stale approval
  rejection and approval prompts for deletion and power actions.
- [ ] Decide whether remote access ships in the first product. Validate binding,
  TLS, origin/proxy handling, session revocation and rate limits for its deployment.
- [ ] Audit dependencies and remediate or explicitly assess reported findings.
- [ ] Verify account-specific API quotas, offline behavior, model retirement,
  outages, timeouts and failures without reporting false success.
- [ ] Run the clean-machine checks below and retain results for the exact artifact.

## Release-candidate verification record

The Windows 0.2.0 preview installer at commit `f642b93` packages application
revision `66c0474`. Its public download matched SHA-256
`60c841518caad968a25bb477b8aa37792cba2e1a95a596a58b310c301b872c17`.
The [Windows verification run](https://github.com/parthjaina2107/ZENO/actions/runs/46466908954)
includes a separate fresh Windows Server runner for installation with both optional
models, an offline speech-model load, local Ollama inference, upgrade and rollback.
Trusted publisher signing and a fresh install on physical consumer hardware require
separate verification.

The desktop scrolling benchmark ran on a Windows 11 laptop while the island
expanded and collapsed. At 125% scale it recorded 237 frames with a 16.7 ms
median, 33.4 ms 95th percentile and four frames over 50 ms. At 150% it recorded
236 frames, the same median and 95th percentile, and two frames over 50 ms.
Run `python scripts/profile_desktop.py` in the project environment to repeat these
measurements. Frame timings do not measure visible flicker.


The unsigned preview installer at `5ec8871` contains application revision
`462217d`. Its SHA-256 is
`2b3f7516c0d758323835423a243d032f28910d680ca30c16e6a116c67b7b1e1f`.
The [hosted Windows run](https://github.com/parthjaina2107/ZENO/actions/runs/43081845872)
passed 402 tests, installed the EXE in a fresh directory, compared application
files with Git, opened the dashboard and verified uninstall preserved a user file.
Speech and Ollama model downloads were deselected. The [PR CodeQL scan](https://github.com/parthjaina2107/ZENO/actions/runs/43081838684)
reported zero findings for Python, JavaScript/TypeScript and Actions.
The Windows runner does not cover a physical microphone, a phone, or a standard user on a clean consumer PC.

The Windows x64 installer at `3c023e1` contains application revision
`2539de7`. Its public download matched SHA-256
`c473a9977f4d829c6ca621a6d198247fc407f1c250e577f7d38d4c786193ebc0`.
A standard-user install into a fresh directory on the development PC verified
private Python, installed guides, desktop/dashboard startup, uninstall and user
file retention. Optional model downloads were deselected for this run. All 391
tests passed on the [GitHub Windows runner](https://github.com/parthjaina2107/ZENO/actions/runs/42874732475).
To repeat the EXE test on a separate Windows account, see the
[installer verification instructions](../packaging/windows/README.md).

The unsigned preview EXE built from `84f0d80` was downloaded from GitHub
and verified against SHA-256
`e47dbf394bdef1749abc8e32d466e653e8787d1fd8a9d42bb5913376efb0fd8b`.
On an existing Windows x64 development PC, a non-elevated install in a fresh
directory provisioned private Python, dependencies and the default speech
model. The installed island opened and exited, and the uninstaller removed
the application. Clean-PC, optional Ollama installation and hardware checks
remain pending. The [Windows CI run for the preview](https://github.com/parthjaina2107/ZENO/actions/runs/42857144753)
passed for `fc8b3ab`.

Complete this table for each candidate; automated unit tests alone do not verify
microphones, real user speech, authorization, installers or third-party services.

| Check | Evidence to record | Status |
| --- | --- | --- |
| CI | Commit SHA, workflow URL, completed conclusion | Pending for release candidate |
| Clean install | OS/hardware, installer hash, standard-account result | Pending |
| Voice | Device, language/noise conditions, recognition and useful reply | Pending |
| Shortcut | Chosen keys, conflicts, other-app focus and held-key behavior | Pending |
| Stop | Listening, transcribing, reasoning, action, approval and speech cases | Pending |
| Task outcomes | Exact task, observed result, failure/verification behavior | Pending |
| Accounts | Fresh sign-in, expired/revoked tokens, refusal and disconnect | Pending |
| Network | Offline, quota/rate limit, timeout and model-unavailable cases | Pending |
| Data | Retention, consent, erase/export and uninstall behavior | Pending |
| Upgrade | Previous version, preserved settings, rollback result | Pending |
| Accessibility | Keyboard navigation, screen reader, display scaling | Pending |
| Security/licensing | Reviewer and dated resolution of applicable findings | Pending |

## Release procedure

1. Update setup, privacy, feature limitations and the changelog for the candidate.
2. Build from the reviewed commit and complete the verification record above.
3. Resolve every applicable gate or defer the affected feature from the launch.
   Do not check a box solely because a document or a test stub exists.
4. Choose a version, create its tag and draft release notes with setup/migration
   instructions, known limitations, checksums and verified artifacts.
5. Have the owner approve public product publication separately. A source push
   does not publish a commercial product or approve its legal/service obligations.

## Coding-workspace verification still pending

The native Codex route is covered by fake-provider and temporary-file tests.
Real account/provider calls, installed CLI Windows sandbox behavior, realistic
tutorial correctness, VS Code GUI outcomes, larger document extraction and
account usage disclosure remain manual checks. Generated-code execution and
automatic runtime test loops are not implemented. These additions do not close
any commercial launch or security gate above.

An earlier automated run reported 256 passing tests; the combined Qt test process
did not exit after reporting results and required cleanup. The dedicated coding
tests and coding/dashboard subset exited normally. Clean combined-suite teardown
remains to be investigated before treating this as a clean release check.

Current assistant changes are verified with desktop and WebEngine suites in
separate processes to avoid that combined teardown issue. Personality, orb and
input controls do not close live voice/provider or human safety review gates.

## Companion evaluation still pending

Just talk adds model instructions, synthetic examples and software contract tests,
not a trained or clinically validated support system. Actual model conversation
quality, multilingual safety, responses to minors, dependency/crisis behavior and
qualified human review remain pending. The synthetic review cases in evals are
not completed provider evaluations. Conversation cannot guarantee monitoring,
treatment or emergency response. Existing commercial/security gates remain open.

## Local / free-tier reasoning verification

On 2026-11-01, Ollama 0.40.13 with Qwen3 4B passed the explicit synthetic
text, structured conversation routing and validated battery-plan smoke check.
No planned action was executed and no cloud request or microphone recording was
made. The RTX 3050 4 GB laptop used mixed CPU/GPU inference with an 8K context;
this demonstrates local inference, not broad task quality or launch readiness.
The automated suite passed 291 tests. The manual gates below remain open.

- [ ] Validate free-tier project billing status, access, quotas and fallback with
  the owner's account before enabling cloud calls; a saved confirmation flag is
  not provider billing verification. Cloud is disabled by default.
- [ ] Complete real microphone, local speech and task-quality evaluation on the
  supported hardware. Synthetic text/model tests do not complete this gate.
- [ ] Review local model distribution terms and changing cloud free-tier terms
  before distributing a product.
