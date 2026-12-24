# Builds dist\IconFolder.exe
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python -m PyInstaller --noconfirm --clean IconFolder.spec
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
