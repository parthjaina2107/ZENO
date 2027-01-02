# Explicit install/uninstall test for a Windows x64 account without an existing
# managed ZENO installation. Run in a new PowerShell process.
param([switch]$WithModels = ($env:GITHUB_EVENT_NAME -eq 'workflow_dispatch'),
      [switch]$WithRollback = ($env:GITHUB_ACTIONS -eq 'true'))
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$exe = Join-Path $root 'installers\ZENO-Setup-x64.exe'
$expected = (Get-Content "$exe.sha256").Split(' ')[0]
if ((Get-FileHash $exe).Hash -ne $expected) { throw 'Installer checksum mismatch.' }
if ((Get-Item $exe).VersionInfo.FileVersion.Trim() -ne '0.9.0.0') { throw 'Expected the 0.9.0 installer.' }
if (Test-Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ZENODesktopPreview_is1') {
    throw 'Use a separate Windows account to avoid changing the existing installation.'
}
$scratch = Join-Path $env:TEMP ('zeno-installer-test-' + [guid]::NewGuid())
New-Item -ItemType Directory $scratch | Out-Null
$appDir = Join-Path $scratch 'ZENO Desktop'
$env:ZENO_DATA_DIR = Join-Path $scratch 'test-profile'
$env:QT_QPA_PLATFORM = 'windows'
$env:AWARENESS_ENABLED = 'false'
$argsList = '/VERYSILENT /SP- /SUPPRESSMSGBOXES /NORESTART /NOICONS /MERGETASKS=!speech,!localai,!desktopicon'
$firstArgs = $argsList
if ($WithModels) { $firstArgs = $argsList.Replace('!speech,!localai', 'speech,localai') }
$p = Start-Process $exe -ArgumentList "$firstArgs /DIR=""$appDir"" /LOG=""$scratch\install.log""" -WindowStyle Hidden -PassThru -Wait
if ($p.ExitCode) { throw "Setup failed. See $scratch\install.log and $env:TEMP\ZENO-setup.log." }
try {
    Push-Location $appDir
    try {
        & '.\.venv\Scripts\python.exe' -c "import pywinauto, av; assert pywinauto.__version__ == '0.6.9' and av.__version__ == '18.1.1'"
        if ($LASTEXITCODE) { throw 'Missing desktop automation or audio dependencies.' }
        if ($env:GITHUB_ACTIONS -eq 'true') {
            Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-guidance.py') | & '.\.venv\Scripts\python.exe' -
            if ($LASTEXITCODE) { throw 'Could not locate the test window control.' }
            if ($env:RUNNER_ENVIRONMENT -eq 'github-hosted') {
                $reports = Join-Path $env:RUNNER_TEMP 'zeno-python-inventory'
                & '.\.venv\Scripts\python.exe' -I (Join-Path $root 'scripts\windows_inventory.py') $reports
                if ($LASTEXITCODE) { throw 'Installed Python dependencies differ from the release lock or inventory failed.' }
                $bom = Get-Content -Raw (Join-Path $reports 'windows.cdx.json') | ConvertFrom-Json
                $notices = Get-Content -Raw (Join-Path $reports 'python-notices.json') | ConvertFrom-Json
                $summary = @(
                    '### Windows Python inventory'
                    "Installer SHA-256 $expected"
                    ''
                    '| Package | Version | dist-info notice found |'
                    '| --- | --- | --- |'
                    foreach ($item in $bom.components) {
                        $found = $item.name -notin $notices.missing_dist_info_notices
                        "| $($item.name) | $($item.version) | $found |"
                    }
                )
                $summary | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY -Encoding utf8
                Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-input.py') | & '.\.venv\Scripts\python.exe' -
                if ($LASTEXITCODE) { throw 'Native Windows input trial failed.' }
                Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-requests.py') | & '.\.venv\Scripts\python.exe' -
                if ($LASTEXITCODE) { throw 'Installed desktop request trial failed.' }
                Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-selection.py') | & '.\.venv\Scripts\python.exe' -
                if ($LASTEXITCODE) { throw 'Native Windows selection trial failed.' }
            }
        }
        if ($WithModels) {
            & '.\.venv\Scripts\python.exe' -c "from voice.local_stt import load_model; load_model()"
            if ($LASTEXITCODE) { throw 'Installed speech model could not load offline.' }
            $model = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:11434/api/generate' -ContentType 'application/json' -Body '{"model":"qwen3:4b","prompt":"Say hello.","think":false,"stream":false,"options":{"num_predict":32}}' -TimeoutSec 240
            if (!$model.done -or !$model.response) { throw 'Installed reasoning model did not answer.' }
        }
        if (!(Test-Path 'docs\setup.md') -or !(Test-Path 'docs\desktop.md')) { throw 'Missing guides.' }
        & '.\.venv\Scripts\python.exe' (Join-Path $PSScriptRoot 'check-payload.py') $root $appDir
        if ($LASTEXITCODE) { throw 'Rebuild the installer from the committed application source.' }
        Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-desktop.py') | & '.\.venv\Scripts\python.exe' -
        if ($LASTEXITCODE) { throw 'Installed desktop failed to open its dashboard.' }
        & '.\.venv\Scripts\python.exe' -c "from awareness.tasks import Tasks; Tasks().add('Installer check', step='Verify retention')"
        if ($LASTEXITCODE) { throw 'Unable to create a Today task.' }
        & '.\.venv\Scripts\python.exe' -c "from desktop.workflows import save_routine; from executor.desktop_data import set_setting; import app_access; app_access.set_choice('utilities',False); set_setting('work_apps',dict(apps=['chrome'],today=True)); save_routine('Install check',['open note Documents/{week}.md'])"
        if ($LASTEXITCODE) { throw 'Unable to save a routine.' }
        & '.\.venv\Scripts\python.exe' -c "from brain.memory import ZenoMemory; ZenoMemory().remember_fact('preview_test','retained')"
        if ($LASTEXITCODE) { throw 'Unable to store test memory.' }
        & '.\.venv\Scripts\python.exe' -c "from desktop.documents import parse_lookup; from executor.report_notes import read_notes; from awareness.gmail import reply_request; assert reply_request('Draft a reply') and parse_lookup('find files containing invoice in documents', None); from awareness.day_plan import plan; from desktop.dashboard import dashboard_html; assert not plan()['blocks'] and all(x in dashboard_html(intro=False) for x in ('eveningPlan','findPassage','pickRegion','applyPreview','recordRoutine','routineDry','reportWrite','reportNotes','compareProducts','shortcutShelf','launchPicker','speechLanguage','Saved actions'))"
        if ($LASTEXITCODE) { throw 'Dashboard features missing or proposed time without access.' }
        Set-Content 'user-note.txt' 'installer test marker'
        # A failed dependency update must leave the usable environment in place.
        $broken = Join-Path $scratch 'broken-dependencies'
        New-Item -ItemType Directory $broken | Out-Null
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'bootstrap.ps1') -Destination $broken
        Set-Content (Join-Path $broken 'requirements.lock') 'invalid requirement ???'
        Set-Content '.venv\zeno-smoke-marker.txt' 'original environment'
        $ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
        $p = Start-Process $ps -ArgumentList "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File ""$broken\bootstrap.ps1"" -AppDir ""$appDir""" -WindowStyle Hidden -PassThru -Wait
        if ($p.ExitCode -eq 0 -or !(Test-Path '.venv\zeno-smoke-marker.txt')) { throw 'Failed upgrade changed the active environment.' }
        & '.\.venv\Scripts\python.exe' -c 'import PySide6.QtWebEngineWidgets'
        if ($LASTEXITCODE) { throw 'Original runtime is unusable after a failed update.' }
        $p = Start-Process $exe -ArgumentList "$argsList /DIR=""$appDir"" /LOG=""$scratch\upgrade.log""" -WindowStyle Hidden -PassThru -Wait
        if ($p.ExitCode -ne 0 -or !(Test-Path 'runtime\zeno-previous-env\zeno-smoke-marker.txt') -or
            (Test-Path '.venv\zeno-smoke-marker.txt') -or !(Test-Path 'user-note.txt')) { throw 'Upgrade did not switch environments or preserve user data.' }
        Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-desktop.py') | & '.\.venv\Scripts\python.exe' -
        if ($LASTEXITCODE) { throw 'Upgraded dashboard did not open.' }
        $checkTask = "from awareness.tasks import Tasks; from executor.desktop_data import routines, setting; import app_access; assert app_access.choices()['utilities'] is False and setting('work_apps')==dict(apps=['chrome'],today=True) and Tasks().items()[0]['step']=='Verify retention' and routines()['install check']==['open note Documents/{week}.md']"
        $checkTask += "; from brain.memory import ZenoMemory; assert ZenoMemory().recall_fact('preview_test')=='retained'"
        & '.\.venv\Scripts\python.exe' -c $checkTask
        if ($LASTEXITCODE) { throw 'Upgrade lost the task.' }
        Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-routine.py') | & '.\.venv\Scripts\python.exe' -
        if ($LASTEXITCODE) { throw 'Upgraded routine failed validation.' }
        if ($WithModels -or $WithRollback) {
            $envFile = Join-Path $appDir '.env'
            if (!(Test-Path $envFile)) { Set-Content $envFile '# rollback smoke test' }
            $before = (Get-FileHash $envFile).Hash
            & .\rollback.ps1 -Unattended
            if ((Get-FileHash $envFile).Hash -ne $before -or !(Test-Path 'user-note.txt')) { throw 'Rollback lost settings or user data.' }
            Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-desktop.py') | & '.\.venv\Scripts\python.exe' -
            if ($LASTEXITCODE) { throw 'Restored preview dashboard did not open.' }
            $installed = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ZENODesktopPreview_is1'
            if ($installed.DisplayVersion -ne '0.8.2-preview+8c3cfd4acca8') { throw 'Rollback did not restore 0.8.2.' }
            & '.\.venv\Scripts\python.exe' -c $checkTask
            if ($LASTEXITCODE) { throw 'Previous preview cannot read the saved task.' }
            Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-routine.py') | & '.\.venv\Scripts\python.exe' -
            if ($LASTEXITCODE) { throw 'Rolled back routine failed validation.' }
            $p = Start-Process $exe -ArgumentList "$argsList /DIR=""$appDir""" -WindowStyle Hidden -PassThru -Wait
            if ($p.ExitCode) { throw 'Reinstall after rollback failed.' }
            & '.\.venv\Scripts\python.exe' -c $checkTask
            if ($LASTEXITCODE) { throw 'Rollback and reinstall lost the task.' }
            Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-routine.py') | & '.\.venv\Scripts\python.exe' -
            if ($LASTEXITCODE) { throw 'Reinstalled routine failed validation.' }
        }
    } finally { Pop-Location }
} finally {
    $p = Start-Process "$appDir\unins000.exe" -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -WindowStyle Hidden -PassThru -Wait
    if ($p.ExitCode -ne 0 -or (Test-Path "$appDir\main.py")) { throw 'Uninstall failed.' }
}
if (!(Test-Path "$appDir\user-note.txt")) { throw 'Uninstall removed user data.' }
if (!(Test-Path "$env:ZENO_DATA_DIR\awareness.sqlite3")) { throw 'Uninstall removed personal tasks.' }
Write-Output "Verified EXE checksum, Git payload, dashboard, failed and successful dependency updates, uninstall, and user data retention."

if ($env:GITHUB_ACTIONS -eq 'true' -and $WithRollback) {
    $legacy = Join-Path $scratch 'legacy.exe'
    $legacyDir = Join-Path $scratch 'Upgrade from 071'
    $env:ZENO_DATA_DIR = Join-Path $scratch 'legacy-profile'
    Invoke-WebRequest -Uri 'https://raw.githubusercontent.com/parthjaina2107/ZENO/1d9a2d09cee942f8d25165a0b0cb4e5fbe965b00/installers/ZENO-Setup-x64.exe' -OutFile $legacy -MaximumRetryCount 2
    if ((Get-FileHash $legacy).Hash -ne 'a1422abc991c0567a13d77d583ea1bee12fbcaafda7fd27cf404c402423155d1') { throw '0.7.1 checksum mismatch.' }
    $legacyArgs = "$argsList /DIR=""$legacyDir"""
    $p = Start-Process $legacy -ArgumentList $legacyArgs -WindowStyle Hidden -PassThru -Wait
    if ($p.ExitCode) { throw 'Legacy setup failed.' }
    Push-Location $legacyDir
    try {
        & '.\.venv\Scripts\python.exe' -c "from awareness.tasks import Tasks; from desktop.workflows import save_routine; from brain.memory import ZenoMemory; import app_access; Tasks().add('Legacy task'); save_routine('Legacy',['open note Documents/{week}.md']); app_access.set_choice('utilities',False); ZenoMemory().remember_fact('preview_test','legacy')"
        if ($LASTEXITCODE) { throw '0.7.1 profile setup failed.' }
        $p = Start-Process $exe -ArgumentList $legacyArgs -WindowStyle Hidden -PassThru -Wait
        if ($p.ExitCode) { throw 'Legacy upgrade failed.' }
        & '.\.venv\Scripts\python.exe' -c "from awareness.tasks import Tasks; from executor.desktop_data import routines; from brain.memory import ZenoMemory; from desktop.assist import selection_request; import app_access; assert selection_request('Make this more professional') and Tasks().items()[0]['title']=='Legacy task' and routines()['legacy']==['open note Documents/{week}.md'] and app_access.choices()['utilities'] is False and ZenoMemory().recall_fact('preview_test')=='legacy'"
        if ($LASTEXITCODE) { throw 'Legacy upgrade lost personal data.' }
        Write-Output 'Verified direct 0.7.1 upgrade with task, variable routine, memory and denied permission.'
    } finally {
        Pop-Location
        $p = Start-Process "$legacyDir\unins000.exe" -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -WindowStyle Hidden -PassThru -Wait
        if ($p.ExitCode) { throw 'Legacy installation cleanup failed.' }
    }
}
