# Reinstall the preceding verified preview over this per-user installation.
param([switch]$Unattended)
$ErrorActionPreference = 'Stop'
$url = 'https://raw.githubusercontent.com/parthjaina2107/ZENO/679895e160805610b8b68fe22c374358b2f96ccc/installers/ZENO-Setup-x64.exe'
$expected = '3b041f9ff6cf2b06a7ad0ba4bfd375ddd2e0344049df9763eac50fe9cfaaf834'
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
