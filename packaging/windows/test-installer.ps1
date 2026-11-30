# Explicit install/uninstall test for a Windows x64 account without an existing
# managed ZENO installation. Run in a new PowerShell process.
param([switch]$WithModels = ($env:GITHUB_EVENT_NAME -eq 'workflow_dispatch'))
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$exe = Join-Path $root 'installers\ZENO-Setup-x64.exe'
$expected = (Get-Content "$exe.sha256").Split(' ')[0]
if ((Get-FileHash $exe).Hash -ne $expected) { throw 'Installer checksum mismatch.' }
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
        if ($WithModels) {
            & '.\.venv\Scripts\python.exe' -c "import os; from faster_whisper import WhisperModel; WhisperModel('base',device='cpu',compute_type='int8',download_root=os.path.join(os.environ['LOCALAPPDATA'],'ZENO','models'),local_files_only=True)"
            if ($LASTEXITCODE) { throw 'Installed speech model could not load offline.' }
            $model = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:11434/api/generate' -ContentType 'application/json' -Body '{"model":"qwen3:4b","prompt":"Say hello.","think":false,"stream":false,"options":{"num_predict":32}}' -TimeoutSec 240
            if (!$model.done -or !$model.response) { throw 'Installed reasoning model did not answer.' }
        }
        if (!(Test-Path 'docs\setup.md') -or !(Test-Path 'docs\desktop.md')) { throw 'Missing guides.' }
        & '.\.venv\Scripts\python.exe' (Join-Path $PSScriptRoot 'check-payload.py') $root $appDir
        if ($LASTEXITCODE) { throw 'Rebuild the installer from the committed application source.' }
        Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-desktop.py') | & '.\.venv\Scripts\python.exe' -
        if ($LASTEXITCODE) { throw 'Installed desktop failed to open its dashboard.' }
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
        if ($WithModels) {
            $envFile = Join-Path $appDir '.env'
            if (!(Test-Path $envFile)) { Set-Content $envFile '# rollback smoke test' }
            $before = (Get-FileHash $envFile).Hash
            & .\rollback.ps1 -Unattended
            if ((Get-FileHash $envFile).Hash -ne $before -or !(Test-Path 'user-note.txt')) { throw 'Rollback lost settings or user data.' }
            Get-Content -Raw (Join-Path $PSScriptRoot 'smoke-desktop.py') | & '.\.venv\Scripts\python.exe' -
            if ($LASTEXITCODE) { throw 'Restored preview dashboard did not open.' }
        }
    } finally { Pop-Location }
} finally {
    $p = Start-Process "$appDir\unins000.exe" -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -WindowStyle Hidden -PassThru -Wait
    if ($p.ExitCode -ne 0 -or (Test-Path "$appDir\main.py")) { throw 'Uninstall failed.' }
}
if (!(Test-Path "$appDir\user-note.txt")) { throw 'Uninstall removed user data.' }
Write-Output "Verified EXE checksum, Git payload, dashboard, failed and successful dependency updates, uninstall, and user data retention."
