#define AppName "NEXTBuds"
#define AppVersion "0.1.4"
#define AppPublisher "Harekawa CAT"
#define AppExe "NEXTBuds.exe"
#define SourceDir "..\dist\NEXTBuds"

[Setup]
AppId={{8F3A2C1E-5B7D-4C9A-9E2F-3D6B1A4C8E70}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL=https://github.com/HarekawaCAT/NEXTBuds
AppSupportURL=https://github.com/HarekawaCAT/NEXTBuds
AppUpdatesURL=https://github.com/HarekawaCAT/NEXTBuds
DefaultDirName={autopf}\NEXTBuds
DefaultGroupName=NEXTBuds
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#AppExe}
OutputDir=..\dist\installer
OutputBaseFilename=NEXTBuds-{#AppVersion}-setup
SetupIconFile=..\assets\nextbuds.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\NEXTBuds"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,NEXTBuds}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\NEXTBuds"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,NEXTBuds}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im NEXTBuds.exe"; Flags: runhidden; RunOnceId: "KillApp"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\data"
