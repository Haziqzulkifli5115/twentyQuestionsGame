#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\build\pyinstaller\dist\TwentyQuestions"
#endif

[Setup]
AppId={{8F3C2A51-6B7E-4E2D-9A41-2C7D5E9B1F30}
AppName=Twenty Questions
AppVersion={#AppVersion}
AppPublisher=Twenty Questions
DefaultDirName={autopf}\Twenty Questions
DefaultGroupName=Twenty Questions
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=TwentyQuestions-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\TwentyQuestions.exe
UninstallDisplayName=Twenty Questions
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Twenty Questions"; Filename: "{app}\TwentyQuestions.exe"
Name: "{autodesktop}\Twenty Questions"; Filename: "{app}\TwentyQuestions.exe"

[Run]
Filename: "{app}\TwentyQuestions.exe"; Description: "Play Twenty Questions now"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{userappdata}\TwentyQuestions');
    if DirExists(DataDir) and not UninstallSilent then
    begin
      if MsgBox('Also remove my data?' + #13#10 + #13#10 +
                'This deletes your accounts, saved games and saved OpenAI key in:' + #13#10 + DataDir,
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
    end;
  end;
end;
