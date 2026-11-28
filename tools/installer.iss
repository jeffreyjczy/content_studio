; Highlight Studio installer (Inno Setup 6). Built by tools\build.ps1, which passes
; /DAppVersion=<x.y.z> and /DDistDir=<build\HighlightStudio>.
; Installs for the current user only (no admin rights): %LOCALAPPDATA%\Programs\Highlight Studio.

#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#ifndef DistDir
  #define DistDir "..\build\HighlightStudio"
#endif

[Setup]
AppId={{6C4B7E52-2B7F-4C1E-9C55-1E2D8A2F4B10}
AppName=Highlight Studio
AppVersion={#AppVersion}
AppPublisher=Highlight Studio
DefaultDirName={localappdata}\Programs\Highlight Studio
DefaultGroupName=Highlight Studio
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=HighlightStudio-{#AppVersion}-setup
SetupIconFile={#DistDir}\app\studio\studio.ico
UninstallDisplayIcon={app}\app\studio\studio.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "claudecode"; Description: "Install Claude Code (needed to make highlights; skipped if it is already installed)"; GroupDescription: "AI:"; Check: not ClaudeInstalled

[Files]
Source: "{#DistDir}\python\*"; DestDir: "{app}\python"; Flags: recursesubdirs ignoreversion
Source: "{#DistDir}\app\*"; DestDir: "{app}\app"; Flags: recursesubdirs ignoreversion

[InstallDelete]
; a new version replaces the app files completely (settings and data live in %LOCALAPPDATA%\HighlightStudio)
Type: filesandordirs; Name: "{app}\app"

[Icons]
Name: "{group}\Highlight Studio"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\studio\main.py"""; WorkingDir: "{app}\app\studio"; IconFilename: "{app}\app\studio\studio.ico"
Name: "{userdesktop}\Highlight Studio"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\studio\main.py"""; WorkingDir: "{app}\app\studio"; IconFilename: "{app}\app\studio\studio.ico"; Tasks: desktopicon

[Run]
; Claude Code's official Windows installer (opens a PowerShell window the user can watch)
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""irm https://claude.ai/install.ps1 | iex; Write-Host; Write-Host 'Done. You can close this window.'; Start-Sleep 5"""; StatusMsg: "Installing Claude Code..."; Tasks: claudecode; Flags: waituntilterminated
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\studio\main.py"" --open settings:setup"; WorkingDir: "{app}\app\studio"; Description: "Start Highlight Studio"; Flags: postinstall nowait skipifsilent

[Code]
function ClaudeInstalled(): Boolean;
begin
  Result := FileExists(ExpandConstant('{%USERPROFILE}\.local\bin\claude.exe'));
end;
