# Build the Windows preview installer

On Windows x64, install Inno Setup 6.4.3 and Git. Commit the application and
packaging sources to the revision you want to distribute. From the repository
root, run the following in PowerShell, using the installed compiler location.

```powershell
.\packaging\windows\build.ps1 -Compiler "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
```

The build exports an allowlist from Git HEAD and produces
`installers/ZENO-Setup-x64.exe` and its SHA-256 file. Commit both together.
The wizard records the source revision as its version. It downloads the private
Python runtime and dependencies during installation, so an internet connection
is required. When requirements change, regenerate `requirements.lock` on
Windows x64 with the uv command recorded at the top of that file and rebuild.
Check the [release gates](../../docs/launch-readiness.md) before any commercial release.

To verify the actual EXE on another Windows x64 test account without an installed
copy of ZENO Desktop, run the following from the repository root:

```powershell
powershell.exe -NoProfile -File .\packaging\windows\test-installer.ps1
```

The check installs to a fresh temporary folder, compares installed program files
with Git and opens the installed dashboard using the private runtime. It simulates
a failed dependency update, runs the installer again to test a successful update,
and checks that uninstall keeps a user-created file. Rebuild the EXE when changing
packaged application files.
Speech and Ollama downloads are separate optional checks.

## Python inventory

The hosted installer job runs [windows_inventory.py](../../scripts/windows_inventory.py)
with the freshly installed private interpreter. It rejects missing,
extra, duplicate or mismatched packages and malformed hash pins. The
installer enforces archive hashes during installation. The inventory
checks the resulting names and versions. It does not rehash installed code.

The GitHub Actions job summary lists the installed versions and package
notice coverage. The runner discards the raw reports. To retain the flat
CycloneDX 1.5 inventory with installer and lock SHA-256 values and the
JSON collection of package notices, run the following against a fresh
private environment from the matching checkout. Use a new output folder.

```powershell
& "$appDir\.venv\Scripts\python.exe" -I scripts/windows_inventory.py "$env:TEMP\zeno-review-01"
```

Set `$appDir` to the installed preview directory first. A development
environment with extra test packages will fail the exact comparison.
The report covers Python distributions only. Separately review native
libraries, bundled resources, optional models, Python itself, installer
tools and service terms. Retain the existing third-party notices.

The Windows installer job includes rollback to 0.8.2 and reinstalls 0.9.0 to verify
task, routine, memory, permission and work preference preservation. It also
checks an isolated Windows test button and a direct upgrade from 0.7.1.
On GitHub-hosted Windows runners only, the installed build registers a
conflicting shortcut and opens a disposable Notepad document. It checks
the foreground process, rejects a stale editor before input, appends once,
checks the clipboard and tries again after switching windows. It checks
Calculator focus when the executable is present. This trial overwrites the VM clipboard. It is
excluded from local installer checks and the ordinary unit test suite.
The hosted job also runs desktop commands against real Notepad and
Calculator windows in a separate temporary ZENO profile. The test answers
the access request programmatically and checks that temporary access
expires and revocation stops the second launch until explicit recovery.
It checks both windows remain open during arithmetic, verifies one
numeric append in a fresh test editor, then discards the scratch process.
The upgrade, rollback and reinstall stages also validate variable inputs,
preview paths and rejection of missing or stale routine reviews.
The hosted selection trial creates native text and password controls
containing fictional text in a test-owned window. It verifies screen
and input permissions, a cancelled replacement, a changed selection,
one verified edit and password refusal without using a model.
The trial also checks missing executables, foreground timeouts and
temporary work exclusions using Calculator and a disposable Today view.
Manual dispatch checks both optional models.
Locally use `-WithRollback` or `-WithModels` on the test
script in a disposable account. For signing, pass `-SigningThumbprint` with
the thumbprint of an installed trusted signing certificate with its private
key to the build script. Omit it for unsigned previews.
