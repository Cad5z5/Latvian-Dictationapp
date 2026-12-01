<#
.SYNOPSIS
  Signs every unsigned .exe/.dll/.pyd under the given paths (or single files).

.DESCRIPTION
  Smart App Control blocks unsigned programs AND unsigned DLLs, so all of them must be signed,
  including third-party ones that ship unsigned (whisper.cpp, Python extension modules).
  Files that already carry a valid signature (Microsoft, NVIDIA, Python, Qt) are left alone.

  Does nothing unless signing is configured with environment variables, so unsigned
  development builds keep working:

    SIGNTOOL_ARGS   arguments for signtool.exe "sign" before the file name, for example
                    Azure Artifact Signing:
                      /v /fd SHA256 /tr http://timestamp.acs.microsoft.com /td SHA256
                      /dlib <path>\Azure.CodeSigning.Dlib.dll /dmdf <path>\metadata.json
                    or a certificate in the Windows certificate store / hardware token:
                      /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 /sha1 <thumbprint>

  Credentials are never stored in the repository; CI passes them as encrypted secrets.
#>
param([Parameter(Mandatory = $true, ValueFromRemainingArguments = $true)][string[]]$Paths)
$ErrorActionPreference = "Stop"
if (-not $env:SIGNTOOL_ARGS) { Write-Host "sign.ps1: signing not configured, skipping"; exit 0 }

$signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" -ErrorAction SilentlyContinue |
  Sort-Object FullName -Descending | Select-Object -First 1
if (-not $signtool) { throw "signtool.exe not found (install the Windows 10/11 SDK)" }

$files = foreach ($p in $Paths) {
  if (Test-Path $p -PathType Container) {
    Get-ChildItem $p -Recurse -File -Include *.exe, *.dll, *.pyd
  } else { Get-Item $p }
}
$todo = $files | Where-Object { (Get-AuthenticodeSignature $_.FullName).Status -ne "Valid" }
Write-Host "sign.ps1: $($todo.Count) unsigned of $($files.Count) files"
$argList = $env:SIGNTOOL_ARGS -split ' (?=(?:[^"]*"[^"]*")*[^"]*$)'
foreach ($batch in ($todo | ForEach-Object -Begin { $i = 0 } -Process { [pscustomobject]@{ g = [math]::Floor($i++ / 50); f = $_ } } |
    Group-Object g)) {
  & $signtool.FullName sign @argList @($batch.Group.f.FullName)
  if ($LASTEXITCODE -ne 0) { throw "signtool failed" }
}
