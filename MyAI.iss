[Setup]
AppId={{B1A2E3D4-9F87-4A21-ABCD-1234567890AB}
AppName=Ghost
AppVersion=0.1.0
AppPublisher=Ghost
DefaultDirName={autopf}\Ghost
DefaultGroupName=Ghost
OutputDir=Output
OutputBaseFilename=Ghost-Setup
SetupIconFile=assets\ghost.ico
UninstallDisplayIcon={app}\Ghost.exe
ArchitecturesInstallIn64BitMode=x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Tasks]
Name: "desktopicon"; Description: "Создать значок на рабочем столе"; GroupDescription: "Дополнительные задачи:"

[Files]
Source: "dist\Ghost.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Ghost"; Filename: "{app}\Ghost.exe"
Name: "{autodesktop}\Ghost"; Filename: "{app}\Ghost.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Ghost.exe"; Description: "Запустить Ghost"; Flags: postinstall nowait skipifsilent
