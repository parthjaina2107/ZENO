# Reinstall the preceding verified preview over this per-user installation.
param([switch]$Unattended)
$ErrorActionPreference = 'Stop'
$url = 'https://github.com/parthjaina2107/ZENO/raw/f31b1ad9a8b1f3c2c86a67c7fc300a05761e9b18/installers/ZENO-Setup-x64.exe'
$expected = 'a6e13e3fece0045bb32bbeff8484edfe6b29630eee98e7ddcbe9839f267bca95'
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
