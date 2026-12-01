<#
.SYNOPSIS
  Builds the Windows 11 packages for Latvian-Dictationapp.

.DESCRIPTION
  Needs (on the build PC, with internet): Python 3.12 x64, Inno Setup 6, and for -Msix the Windows 10/11 SDK
  (makeappx.exe). GitHub's windows-latest runners have all of these. The packages need no internet on the
  target PC.

  Output in dist\:
    Latvian-Dictationapp-<ver>-setup.exe   one-file installer (program, whisper.cpp, VC++ runtime), ~0.8 GB
    ggml-model-q8_0.bin                     speech model; setup.exe copies it when it sits in the same folder
    Latvian-Dictationapp-<ver>.msix         (with -Msix) everything in one package, for the Microsoft Store

  Signing: set SIGNTOOL_ARGS (see packaging\sign.ps1) and every unsigned exe/dll/pyd plus setup.exe and its
  uninstaller is signed. Without it the build is unsigned, which Smart App Control blocks.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
  powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1 -WithQ5 -Msix
#>
param(
  [switch]$WithQ5,
  [switch]$SkipTests,
  [switch]$BuildBootloader,   # compile PyInstaller's launcher from source (fewer antivirus false positives)
  [switch]$Msix,
  [string]$MsixName = $(if ($env:MSIX_IDENTITY_NAME) { $env:MSIX_IDENTITY_NAME } else { "LatvianDictationapp.Dev" }),
  [string]$MsixPublisher = $(if ($env:MSIX_PUBLISHER) { $env:MSIX_PUBLISHER } else { "CN=Latvian-Dictationapp-Dev" }),
  [string]$MsixPublisherDisplay = $(if ($env:MSIX_PUBLISHER_DISPLAY) { $env:MSIX_PUBLISHER_DISPLAY } else { "Latvian-Dictationapp contributors" })
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$sign = Join-Path $root "packaging\sign.ps1"

$version = (Select-String -Path "latvian_dictationapp\__init__.py" -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value
Write-Host "== Latvian-Dictationapp $version =="

# ---------------------------------------------------------------- Python environment
if (-not (Test-Path ".venv-build")) {
  if (Get-Command py -ErrorAction SilentlyContinue) { py -3.12 -m venv .venv-build } else { python -m venv .venv-build }
  if ($LASTEXITCODE -ne 0) { throw "could not create the Python 3.12 virtual environment" }
}
$py = Join-Path $root ".venv-build\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -r requirements-dev.txt
if ($BuildBootloader) {
  # Prebuilt PyInstaller launchers are shared by much malware, so antivirus engines flag them.
  # A launcher compiled here is unique to this project.
  $pyiVersion = (& $py -c "import PyInstaller; print(PyInstaller.__version__)").Trim()
  $env:PYINSTALLER_COMPILE_BOOTLOADER = "1"
  & $py -m pip install --force-reinstall --no-deps --no-binary pyinstaller "pyinstaller==$pyiVersion"
  if ($LASTEXITCODE -ne 0) { throw "building the PyInstaller bootloader failed" }
}

if (-not $SkipTests) {
  $env:QT_QPA_PLATFORM = "offscreen"
  & $py -m pytest -q tests
  if ($LASTEXITCODE -ne 0) { throw "tests failed" }
  Remove-Item Env:\QT_QPA_PLATFORM
}

# ---------------------------------------------------------------- program
& $py packaging\make_icons.py build\icons
& $py -m PyInstaller --noconfirm --clean packaging\Latvian-Dictationapp.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$models = if ($WithQ5) { "q8_0,q5_0" } else { "q8_0" }
& $py scripts\fetch_assets.py --models $models --whisper windows-cuda --vcredist
if ($LASTEXITCODE -ne 0) { throw "asset download failed" }

& powershell -NoProfile -ExecutionPolicy Bypass -File $sign "dist\Latvian-Dictationapp" "assets\whisper"
if ($LASTEXITCODE -ne 0) { throw "signing failed" }

# ---------------------------------------------------------------- setup.exe (Inno Setup)
$iscc = (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
if (-not $iscc) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
$isccArgs = @("/DAppVersion=$version")
if ($env:SIGNTOOL_ARGS) {
  # Inno calls this for setup.exe and the uninstaller, so both are signed too
  $isccArgs += "/DSignSetup"
  $isccArgs += "/Slvsign=powershell -NoProfile -ExecutionPolicy Bypass -File `$q$sign`$q `$f"
}
& $iscc @isccArgs packaging\installer.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
Copy-Item "assets\models\ggml-model-*.bin" "dist\" -Force
Write-Host "Done: dist\Latvian-Dictationapp-$version-setup.exe + dist\ggml-model-*.bin"

# ---------------------------------------------------------------- MSIX for the Microsoft Store
if ($Msix) {
  $layout = Join-Path $root "build\msix"
  if (Test-Path $layout) { Remove-Item $layout -Recurse -Force }
  New-Item -ItemType Directory $layout | Out-Null
  Copy-Item "dist\Latvian-Dictationapp\*" $layout -Recurse
  Copy-Item "data" "$layout\data" -Recurse
  Copy-Item "assets\whisper" "$layout\whisper" -Recurse
  New-Item -ItemType Directory "$layout\models" | Out-Null
  Copy-Item "assets\models\ggml-model-*.bin" "$layout\models\"
  Copy-Item "build\icons\Assets" "$layout\Assets" -Recurse
  Copy-Item "LICENSE", "THIRD_PARTY_NOTICES.md" $layout
  # MSIX cannot run vc_redist.x64.exe: ship the VC++ runtime DLLs app-locally (allowed by its license)
  foreach ($dll in "msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll", "vcomp140.dll") {
    Copy-Item "$env:SystemRoot\System32\$dll" "$layout\whisper\" -Force
  }
  $manifest = (Get-Content "packaging\msix\AppxManifest.xml.in" -Raw) `
    -replace '@NAME@', $MsixName -replace '@PUBLISHER@', $MsixPublisher `
    -replace '@PUBLISHER_DISPLAY@', $MsixPublisherDisplay -replace '@VERSION@', "$version.0"
  Set-Content -Path "$layout\AppxManifest.xml" -Value $manifest -Encoding UTF8

  $makeappx = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\makeappx.exe" |
    Sort-Object FullName -Descending | Select-Object -First 1
  if (-not $makeappx) { throw "makeappx.exe not found (install the Windows SDK)" }
  $msixPath = "dist\Latvian-Dictationapp-$version.msix"
  & $makeappx.FullName pack /o /d $layout /p $msixPath
  if ($LASTEXITCODE -ne 0) { throw "makeappx failed" }
  Write-Host "Done: $msixPath (unsigned; upload to Partner Center, the Store signs it)"
}
