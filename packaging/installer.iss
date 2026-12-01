; Inno Setup 6 script for Latvian-Dictationapp (Windows 11 x64).
; Built by packaging/build_windows.ps1, which passes /DAppVersion=... and expects:
;   dist\Latvian-Dictationapp\      PyInstaller output
;   assets\whisper\                 whisper.cpp v1.9.2 CUDA build (scripts/fetch_assets.py)
;   assets\redist\vc_redist.x64.exe Microsoft Visual C++ runtime
; The speech model is NOT inside setup.exe (keeps it one file under 2 GB, no .bin parts).
; Setup copies ggml-model-q8_0.bin / ggml-model-q5_0.bin from the folder setup.exe is in;
; if it is not there, the app asks for the file on first start.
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
WizardStyle=modern
LicenseFile={#Root}\LICENSE
UninstallDisplayIcon={app}\{#AppName}.exe
#ifdef SignSetup
SignTool=lvsign
SignedUninstaller=yes
#endif
PrivilegesRequired=admin

[Languages]
; Inno Setup has no official Latvian translation, so the installer wizard is in English.
Name: "english"; MessagesFile: "compiler:Default.isl"

[Types]
Name: "standard"; Description: "Standard / Standarta (accurate model q8_0)"
Name: "full"; Description: "Full / Pilna (both models)"
Name: "custom"; Description: "Custom / Pielāgota"; Flags: iscustom

[Components]
Name: "app"; Description: "Program and whisper.cpp engine (GPU + CPU)"; Types: standard full custom; Flags: fixed
Name: "q8"; Description: "Speech model q8_0 - accurate (1.7 GB, copied from the setup folder)"; Types: standard full
Name: "q5"; Description: "Speech model q5_0 - less memory (1.1 GB, copied from the setup folder)"; Types: full

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "Start with Windows (in the background, ready for Ctrl+Alt+Space)"; Flags: unchecked

[Files]
Source: "{#Root}\dist\Latvian-Dictationapp\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion; Components: app
Source: "{#Root}\data\*"; DestDir: "{app}\data"; Flags: recursesubdirs ignoreversion; Components: app
Source: "{#Root}\assets\whisper\*"; DestDir: "{app}\whisper"; Flags: ignoreversion; Components: app
Source: "{src}\ggml-model-q8_0.bin"; DestDir: "{app}\models"; Flags: external skipifsourcedoesntexist; Components: q8
Source: "{src}\ggml-model-q5_0.bin"; DestDir: "{app}\models"; Flags: external skipifsourcedoesntexist; Components: q5
Source: "{#Root}\assets\redist\vc_redist.x64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Components: app
Source: "{#Root}\LICENSE"; DestDir: "{app}"; Components: app
Source: "{#Root}\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Components: app

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon
Name: "{autostartup}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Parameters: "--minimized"; Tasks: autostart

[Run]
Filename: "{tmp}\vc_redist.x64.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Installing Microsoft Visual C++ runtime..."; Check: NeedsVCRedist; Flags: waituntilterminated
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
  if (CurPageID = wpSelectComponents) and WizardIsComponentSelected('q8')
     and not FileExists(ExpandConstant('{src}\ggml-model-q8_0.bin')) then
    MsgBox('The speech model file ggml-model-q8_0.bin was not found next to this setup file.' + #13#10 +
           'You can continue: the program will ask for the file when it first starts.', mbInformation, MB_OK);
end;
