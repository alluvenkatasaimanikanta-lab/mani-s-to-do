; Inno Setup script for Momentum — Habit Tracker & Daily Planner
; Build the EXE first:  pyinstaller --windowed --name Momentum ... run.py
; Then compile:         iscc installer\setup.iss
; or open this file in Inno Setup Compiler and press F9.

#define AppName "Momentum"
#define AppVersion "1.0.0"
#define AppPublisher "Momentum Labs"
#define AppExeName "Momentum.exe"

[Setup]
; Unique id for this application (do not change it between versions).
AppId={{9B2F5C1E-4A72-4C36-9E1D-3F7A0C6D8B54}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Per-user install: no administrator prompt, data stays in %APPDATA%.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist\installer
OutputBaseFilename=Momentum-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked; OnlyBelowVersion: 6.1

[Files]
; PyInstaller one-folder build: the EXE plus its _internal folder.
Source: "..\dist\Momentum\{#AppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\Momentum\_internal\*"; DestDir: "{app}\_internal"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Start Menu shortcut (always) and Desktop shortcut (optional task).
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"; \
    Comment: "{#AppName} — habit tracker and daily planner"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon; \
    Comment: "{#AppName} — habit tracker and daily planner"
Name: "{userappdata}\Microsoft\Internet Explorer\Quick Launch\{#AppName}"; \
    Filename: "{app}\{#AppExeName}"; Tasks: quicklaunchicon

[Run]
Filename: "{app}\{#AppExeName}"; \
    Description: "{cm:LaunchProgram,{#StringChange(AppName, '&', '&&')}}"; \
    Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Only the installed program files are removed.
; Your data in %APPDATA%\Momentum is kept so a reinstall restores everything.
Type: filesandordirs; Name: "{app}"
