# Reinstall the preceding verified preview over this per-user installation.
param([switch]$Unattended)
$ErrorActionPreference = 'Stop'
$url = 'https://github.com/parthjaina2107/ZENO/raw/26f8337d3baacfd65904e21111fb42a58dcd208d/installers/ZENO-Setup-x64.exe'
$expected = 'a5737388c7df07dec4aece1ca1512ffb57f1a69d8f81f6da9c32f0cce1fe1994'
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
