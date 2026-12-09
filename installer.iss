; Inno Setup - tạo file VoicePlay_Setup.exe (cài tự động, người dùng không cần cài Python)
#define MyAppName "Voice Play"
#define MyAppVersion "1.0.0"
#define MyAppExe "VoicePlay.exe"

[Setup]
AppId={{38AFE974-AA37-493D-AE8A-1514D310F1BA}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Voice Play
DefaultDirName={autopf}\Voice Play
DefaultGroupName=Voice Play
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=VoicePlay_Setup
SetupIconFile=assets\voiceplay.ico
UninstallDisplayIcon={app}\{#MyAppExe}
WizardSmallImageFile=assets\wizard_small.bmp
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Tạo biểu tượng Voice Play ngoài màn hình (Desktop)"; GroupDescription: "Biểu tượng:"

[Files]
Source: "dist\VoicePlay\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Voice Play"; Filename: "{app}\{#MyAppExe}"; IconFilename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\Voice Play"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "Mở Voice Play ngay"; Flags: nowait postinstall skipifsilent
