[Setup]
AppId={{6E0C2C33-5B1D-4F0E-9C35-4D61A7A3F2B1}
AppName=Match cut maker
AppVersion=0.3
DefaultDirName={autopf}\Match cut maker
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=Match cut maker installeren
SetupIconFile=icoon.ico
UninstallDisplayIcon={app}\Match cut maker.exe
Compression=lzma2/fast
SolidCompression=no
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl"
[Tasks]
Name: "bureaublad"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
[Files]
Source: "..\dist\Match cut maker\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{autoprograms}\Match cut maker"; Filename: "{app}\Match cut maker.exe"; AppUserModelID: "MatchCutMaker"
Name: "{autodesktop}\Match cut maker"; Filename: "{app}\Match cut maker.exe"; AppUserModelID: "MatchCutMaker"; Tasks: bureaublad
[Run]
Filename: "{app}\Match cut maker.exe"; Description: "{cm:LaunchProgram,Match cut maker}"; Flags: nowait postinstall skipifsilent
