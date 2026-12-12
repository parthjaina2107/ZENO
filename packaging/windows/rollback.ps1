# Reinstall the preceding verified preview over this per-user installation.
param([switch]$Unattended)
$ErrorActionPreference = 'Stop'
$url = 'https://github.com/parthjaina2107/ZENO/raw/ffb2ac8fe0cf8ceebdfc8500659819c83558fa34/installers/ZENO-Setup-x64.exe'
$expected = '48da2ad552390c41da6dcf35c92dc304c04447138d26f3334578b1241f8609fc'
$file = Join-Path $env:TEMP ('ZENO-previous-' + [guid]::NewGuid() + '.exe')
try {
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $file
    if ((Get-FileHash -LiteralPath $file).Hash -ne $expected) { throw 'Previous installer checksum mismatch.' }
    $arguments = "/DIR=""$PSScriptRoot"""
    if ($Unattended) { $arguments += ' /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /NOICONS /MERGETASKS=!speech,!localai,!desktopicon' }
    $setup = Start-Process -FilePath $file -ArgumentList $arguments -PassThru -Wait
    if ($setup.ExitCode) { throw "Previous setup ended with code $($setup.ExitCode)." }
} finally {
    if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
}
