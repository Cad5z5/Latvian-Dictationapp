<#
.SYNOPSIS
  Builds the offline Windows 11 installer for Latvian-Dictationapp.

.DESCRIPTION
  Needs (on the build PC, with internet): Python 3.12 x64, Inno Setup 6 (iscc.exe on PATH or in the
  default folder). The produced installer needs no internet on the target PC.

  Steps: venv + dependencies -> tests -> PyInstaller -> download model, whisper.cpp and VC++ runtime
  -> Inno Setup.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
  powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1 -WithQ5
#>
param(
  [switch]$WithQ5,
  [switch]$SkipTests
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$version = (Select-String -Path "latvian_dictationapp\__init__.py" -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value
Write-Host "== Latvian-Dictationapp $version =="

if (-not (Test-Path ".venv-build")) {
  if (Get-Command py -ErrorAction SilentlyContinue) { py -3.12 -m venv .venv-build } else { python -m venv .venv-build }
  if ($LASTEXITCODE -ne 0) { throw "could not create the Python 3.12 virtual environment" }
}
$py = Join-Path $root ".venv-build\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -r requirements-dev.txt

if (-not $SkipTests) {
  $env:QT_QPA_PLATFORM = "offscreen"
  & $py -m pytest -q tests
  if ($LASTEXITCODE -ne 0) { throw "tests failed" }
  Remove-Item Env:\QT_QPA_PLATFORM
}

& $py -m PyInstaller --noconfirm --clean packaging\Latvian-Dictationapp.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$models = if ($WithQ5) { "q8_0,q5_0" } else { "q8_0" }
& $py scripts\fetch_assets.py --models $models --whisper windows-cuda --vcredist
if ($LASTEXITCODE -ne 0) { throw "asset download failed" }

$iscc = (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
if (-not $iscc) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
& $iscc "/DAppVersion=$version" packaging\installer.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
Write-Host "Done: dist\Latvian-Dictationapp-$version-setup.exe (+ setup-*.bin)"
