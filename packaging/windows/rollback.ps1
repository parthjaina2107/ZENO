# Reinstall the preceding verified preview over this per-user installation.
param([switch]$Unattended)
$ErrorActionPreference = 'Stop'
$url = 'https://raw.githubusercontent.com/parthjaina2107/ZENO/ba763a90cb0cc4f7b0247b99d013ff0554acbb42/installers/ZENO-Setup-x64.exe'
$expected = '7c1a03568792eccc6f5e3c3d24f700e1c6bcd31f499ba38898414970eb69c666'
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
