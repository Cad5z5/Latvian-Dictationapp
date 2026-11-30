; Inno Setup 6 script for Latvian-Dictationapp (Windows 11 x64).
; Built by packaging/build_windows.ps1, which passes /DAppVersion=... and expects:
;   dist\Latvian-Dictationapp\      PyInstaller output
;   assets\whisper\                 whisper.cpp v1.9.2 CUDA build (scripts/fetch_assets.py)
;   assets\models\                  ggml-model-q8_0.bin [+ ggml-model-q5_0.bin]
;   assets\redist\vc_redist.x64.exe Microsoft Visual C++ runtime
; The finished installer needs no internet connection.

#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#define AppName "Latvian-Dictationapp"
#define Root ".."

[Setup]
AppId={{6E0E54C1-8E2B-4E0B-9C4B-1B6C2C3B9A11}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Latvian-Dictationapp contributors
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
OutputDir={#Root}\dist
OutputBaseFilename={#AppName}-{#AppVersion}-setup
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
Compression=lzma2/max
SolidCompression=no
; model + CUDA libraries exceed 2 GB: split into setup.exe + setup-1.bin (keep both in one folder)
DiskSpanning=yes
DiskSliceSize=max
WizardStyle=modern
LicenseFile={#Root}\LICENSE
UninstallDisplayIcon={app}\{#AppName}.exe
PrivilegesRequired=admin

[Languages]
Name: "latvian"; MessagesFile: "compiler:Languages\Latvian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Types]
Name: "standard"; Description: "Standarta (precīzais modelis q8_0)"
Name: "full"; Description: "Pilna (abi modeļi)"
Name: "custom"; Description: "Pielāgota"; Flags: iscustom

[Components]
Name: "app"; Description: "Programma un whisper.cpp (GPU + CPU)"; Types: standard full custom; Flags: fixed
Name: "q8"; Description: "Runas modelis q8_0 – precīzs (1.7 GB)"; Types: standard full
Name: "q5"; Description: "Runas modelis q5_0 – mazāk atmiņas (1.1 GB)"; Types: full

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "Palaist kopā ar Windows (fonā, gatavs Ctrl+Alt+Space)"; Flags: unchecked

[Files]
Source: "{#Root}\dist\Latvian-Dictationapp\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion; Components: app
Source: "{#Root}\data\*"; DestDir: "{app}\data"; Flags: recursesubdirs ignoreversion; Components: app
Source: "{#Root}\assets\whisper\*"; DestDir: "{app}\whisper"; Flags: ignoreversion; Components: app
Source: "{#Root}\assets\models\ggml-model-q8_0.bin"; DestDir: "{app}\models"; Flags: nocompression; Components: q8
Source: "{#Root}\assets\models\ggml-model-q5_0.bin"; DestDir: "{app}\models"; Flags: nocompression skipifsourcedoesntexist; Components: q5
Source: "{#Root}\assets\redist\vc_redist.x64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Components: app
Source: "{#Root}\LICENSE"; DestDir: "{app}"; Components: app
Source: "{#Root}\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Components: app

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Parameters: "--minimized"; Tasks: autostart

[Run]
Filename: "{tmp}\vc_redist.x64.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Instalē Microsoft Visual C++ bibliotēkas…"; Check: NeedsVCRedist; Flags: waituntilterminated
Filename: "{app}\{#AppName}.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
function NeedsVCRedist: Boolean;
var
  Installed: Cardinal;
begin
  Result := not (RegQueryDWordValue(HKLM64, 'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64', 'Installed', Installed) and (Installed = 1));
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = wpSelectComponents) and not WizardIsComponentSelected('q8') and not WizardIsComponentSelected('q5') then
  begin
    MsgBox('Izvēlieties vismaz vienu runas modeli.', mbError, MB_OK);
    Result := False;
  end;
end;
