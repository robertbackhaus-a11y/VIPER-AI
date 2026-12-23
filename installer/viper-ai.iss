; Copyright (C) 2026 Robert Backhaus
; SPDX-License-Identifier: Apache-2.0
;
; VIPER-AI Windows x64 installer (Inno Setup 6). Built by installer\build-installer.ps1, which passes AppVersion, PythonVersion,
; StageDir and OutputDir. The stage holds a private CPython runtime (runtime\) and a relocatable virtual environment with the
; VIPER-AI wheel, the web extra and all dependencies (.venv\).
;
; The installation folder is the runtime root: the marker viper-ai-install.json tells VIPER-AI so, and every runtime path
; (database, logs, scheduler, private universe and data files, backups) follows from it. VIPER_TRADING_ROOT still wins.
;
; Install and update replace .venv\ and runtime\ only. Everything else stays: data\, app\universe, app\data, logs\, scheduler\,
; backup\ and every other folder, and the settings in %LOCALAPPDATA%\VIPER-AI. An earlier pip installation in the same folder
; (<folder>\.venv) is taken over in place. Uninstall removes the program files only.

#ifndef AppVersion
  #error AppVersion is required (use build-installer.ps1)
#endif
#ifndef PythonVersion
  #error PythonVersion is required (use build-installer.ps1)
#endif
#ifndef StageDir
  #error StageDir is required (use build-installer.ps1)
#endif
#ifndef OutputDir
  #define OutputDir "output"
#endif

#define AppName "VIPER-AI"
#define AppPort "8765"

[Setup]
AppId={{6F0B8C52-3E1D-4A7B-9C2E-5D8A41F7B093}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Robert Backhaus
AppCopyright=Copyright (C) 2026 Robert Backhaus
VersionInfoVersion={#AppVersion}
DefaultDirName=C:\tools\Viper-AI
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
DirExistsWarning=no
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#OutputDir}
OutputBaseFilename=VIPER-AI-Setup-v{#AppVersion}
SetupIconFile=viper-ai.ico
UninstallDisplayIcon={app}\viper-ai.ico
UninstallDisplayName={#AppName} {#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
SetupLogging=yes

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
de.DesktopIcon=Desktop-Verknüpfung erstellen
en.DesktopIcon=Create a desktop shortcut
de.AutostartIcon=VIPER-AI bei der Anmeldung starten (ohne Browser)
en.AutostartIcon=Start VIPER-AI at logon (without browser)
de.StartNow=VIPER-AI jetzt starten
en.StartNow=Start VIPER-AI now
de.StopEntry=VIPER-AI beenden
en.StopEntry=Stop VIPER-AI
de.StillRunning=VIPER-AI läuft noch und konnte nicht automatisch beendet werden.%n%nBitte VIPER-AI beenden und Setup erneut ausführen.
en.StillRunning=VIPER-AI is still running and could not be stopped automatically.%n%nPlease stop VIPER-AI and run Setup again.
de.OtherRoot=Die Benutzer-Umgebungsvariable VIPER_TRADING_ROOT ist gesetzt (%1) und hat Vorrang: VIPER-AI verwendet deshalb Datenbank und Daten dort, nicht im Installationsordner.%n%nSoll der Installationsordner gelten, die Variable entfernen oder auf ihn setzen.
en.OtherRoot=The user environment variable VIPER_TRADING_ROOT is set (%1) and wins: VIPER-AI therefore uses the database and data there, not in the installation folder.%n%nTo use the installation folder, remove the variable or set it to that folder.
de.QueryFailed=Setup konnte nicht prüfen, ob VIPER-AI in diesem Ordner noch läuft (Prozessabfrage fehlgeschlagen: %1).%n%nSetup hat nichts verändert. Bitte VIPER-AI beenden und Setup erneut ausführen.
en.QueryFailed=Setup could not check whether VIPER-AI is still running in this folder (process query failed: %1).%n%nSetup has changed nothing. Please stop VIPER-AI and run Setup again.
de.FilesLocked=Programmdateien dieser Installation sind gesperrt (%1), zum Beispiel durch ein noch laufendes Programm.%n%nSetup hat nichts verändert. Bitte das Programm beenden und Setup erneut ausführen.
en.FilesLocked=Program files of this installation are locked (%1), for example by a program that is still running.%n%nSetup has changed nothing. Please stop that program and run Setup again.
de.TaskRunning=Ein Programm dieser Installation läuft noch (zum Beispiel eine geplante VIPER-Aufgabe):%n%n%1%n%nBitte warten, bis es beendet ist, und Setup erneut ausführen.
en.TaskRunning=A program of this installation is still running (for example a scheduled VIPER task):%n%n%1%n%nPlease wait until it has finished and run Setup again.

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; Flags: unchecked
Name: "autostart"; Description: "{cm:AutostartIcon}"; Flags: unchecked

[InstallDelete]
; Program files are replaced as a whole on every update (also the .venv of an earlier pip installation); nothing else is listed here.
; PrepareToInstall has already moved both folders aside (MoveAside), so these entries only remove what an interrupted run left behind.
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\runtime"

[Dirs]
Name: "{app}\data"; Flags: uninsneveruninstall
Name: "{app}\logs"; Flags: uninsneveruninstall
Name: "{app}\backup"; Flags: uninsneveruninstall

[Files]
Source: "{#StageDir}\runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\.venv\*"; DestDir: "{app}\.venv"; Excludes: "pyvenv.cfg"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\THIRD-PARTY-NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "viper-ai.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\.venv\Scripts\viper-ai-start.exe"; WorkingDir: "{app}"; IconFilename: "{app}\viper-ai.ico"; Comment: "VIPER-AI starten und im Browser öffnen"
Name: "{group}\{cm:StopEntry}"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: "-m viper_ai.cli stop"; WorkingDir: "{app}"; IconFilename: "{app}\viper-ai.ico"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\.venv\Scripts\viper-ai-start.exe"; WorkingDir: "{app}"; IconFilename: "{app}\viper-ai.ico"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}"; Filename: "{app}\.venv\Scripts\viper-ai-start.exe"; Parameters: "--no-browser"; WorkingDir: "{app}"; IconFilename: "{app}\viper-ai.ico"; Tasks: autostart

[Run]
Filename: "{app}\.venv\Scripts\viper-ai-start.exe"; WorkingDir: "{app}"; Description: "{cm:StartNow}"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{app}\.venv\Scripts\python.exe"; Parameters: "-m viper_ai.cli stop"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; RunOnceId: "StopViper"

[UninstallDelete]
; Files the runtime writes itself (bytecode caches) and the marker; data\, logs\, backup\, scheduler\ and app\ stay.
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\runtime"
Type: files; Name: "{app}\viper-ai-install.json"

[Code]
var
  MovedVenv, MovedRuntime, InstallDone: Boolean;

function LikePattern(Folder: String): String;
begin
  { WQL LIKE pattern of a folder (backslashes doubled, [ _ % and quotes escaped) }
  Result := Folder;
  StringChangeEx(Result, '\', '\\', True);
  StringChangeEx(Result, '[', '[[]', True);
  StringChangeEx(Result, '_', '[_]', True);
  StringChangeEx(Result, '%', '[%]', True);
  StringChangeEx(Result, '''', '\''', True);
end;

function AppProcesses(WebOnly: Boolean; Terminate: Boolean; var Found: String; var Pids: String; var Failure: String): Boolean;
var
  Locator, Service, Items, Item: Variant;
  Venv, Runtime, Query, CommandLine: String;
  I, ProcessId: Integer;
begin
  { Processes of THIS installation only: an executable in <app>\.venv\ or <app>\runtime\ (the relocatable .venv launcher starts
    <app>\runtime\pythonw.exe), or a base interpreter that a .venv launcher of an earlier pip installation started (its command line names
    <app>\.venv\ *and* a VIPER component). The trailing backslash keeps a neighbouring folder such as C:\tools\Viper-AI2 out. A command line
    that only mentions the .venv path (an editor, a build script, a shell) is not a VIPER process and must not be terminated.
    WebOnly: only the web front end.  Result False: the query itself failed (Failure names why) - that is NOT "nothing is running". }
  Result := False;
  Found := '';
  Pids := ',';
  Failure := '';
  Venv := LikePattern(ExpandConstant('{app}\.venv\'));
  Runtime := LikePattern(ExpandConstant('{app}\runtime\'));
  Query := 'SELECT ProcessId, CommandLine FROM Win32_Process WHERE ((ExecutablePath LIKE ''' + Venv + '%'')'
    + ' OR (ExecutablePath LIKE ''' + Runtime + '%'')'
    + ' OR ((CommandLine LIKE ''%' + Venv + '%'') AND ((CommandLine LIKE ''%viper[_]ai%'') OR (CommandLine LIKE ''%viper-ai%''))))';
  if WebOnly then
    Query := Query + ' AND ((CommandLine LIKE ''%viper-ai-start%'') OR (CommandLine LIKE ''%viper-ai-web%'') OR (CommandLine LIKE ''%viper[_]ai.web%''))';
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\CIMV2');
    Items := Service.ExecQuery(Query);
    for I := 0 to Items.Count - 1 do
    begin
      Item := Items.ItemIndex(I);
      CommandLine := Item.CommandLine;
      ProcessId := Item.ProcessId;
      Found := Found + CommandLine + #13#10;
      Pids := Pids + IntToStr(ProcessId) + ',';
      if Terminate then
      begin
        Log('Terminate process ' + IntToStr(ProcessId) + ': ' + CommandLine);
        try
          Item.Terminate();
        except
          Log('Terminate failed: ' + GetExceptionMessage());
        end;
      end;
    end;
    Result := True;
  except
    Failure := GetExceptionMessage();
    Log('Process query failed: ' + Failure + ' - query: ' + Query);
  end;
end;

function WebState(var Running: Boolean; var Pids: String; var Failure: String): Boolean;
var
  Found: String;
begin
  { False: the state is unknown (query failed); Running is only meaningful when the result is True. }
  Result := AppProcesses(True, False, Found, Pids, Failure);
  Running := Result and (Found <> '');
end;

function PortOwnedBy(Pids: String): Boolean;
var
  Locator, Service, Items: Variant;
  I, Owner: Integer;
begin
  { True only when the process listening on the VIPER port is one of Pids (a web process of this installation): another installation
    serving the port, for example a second VIPER on the same machine, never receives the shutdown request. }
  Result := False;
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\StandardCimv2');
    Items := Service.ExecQuery('SELECT OwningProcess FROM MSFT_NetTCPConnection WHERE LocalPort = {#AppPort} AND State = 2');
    for I := 0 to Items.Count - 1 do
    begin
      Owner := Items.ItemIndex(I).OwningProcess;
      if Pos(',' + IntToStr(Owner) + ',', Pids) > 0 then
        Result := True;
    end;
    Log('Port {#AppPort} served by this installation: ' + IntToStr(Ord(Result)) + ' (web processes ' + Pids + ')');
  except
    Log('Port owner query failed: ' + GetExceptionMessage());
  end;
end;

function WaitUntilStopped(): Boolean;
var
  Waited: Integer;
  Running: Boolean;
  Pids, Failure: String;
begin
  { True when the web front end of this installation is known to be stopped. }
  Waited := 0;
  Result := WebState(Running, Pids, Failure) and not Running;
  while (not Result) and (Waited < 40) do
  begin
    Sleep(500);
    Waited := Waited + 1;
    Result := WebState(Running, Pids, Failure) and not Running;
  end;
end;

function StopRunningViper(var Failure: String): Boolean;
var
  Request: Variant;
  Running: Boolean;
  Pids, Found: String;
begin
  { Only the web front end of this installation is stopped; another installation is never touched.  False with Failure: the process query
    failed, so nothing is known.  False without Failure: the web front end is still running. }
  Result := False;
  if not WebState(Running, Pids, Failure) then
    exit;
  if not Running then
  begin
    Result := True;
    exit;
  end;
  { Since 1.5.0 the web front end stops on request, the same graceful shutdown as viper-ai stop - only when it is ours that serves the port. }
  if PortOwnedBy(Pids) then
  begin
    try
      Request := CreateOleObject('WinHttp.WinHttpRequest.5.1');
      Request.SetTimeouts(2000, 2000, 2000, 5000);
      Request.Open('POST', 'http://127.0.0.1:{#AppPort}/api/shutdown', False);
      Request.SetRequestHeader('Content-Type', 'application/json');
      Request.Send('{}');
    except
    end;
    if WaitUntilStopped() then
    begin
      Result := True;
      exit;
    end;
  end;
  { An earlier version has no shutdown request, or the server runs on another port: end the web processes of this installation. }
  if not AppProcesses(True, True, Found, Pids, Failure) then
    exit;
  Result := WaitUntilStopped();
end;

procedure BackupData();
var
  Source, Target: String;
  Names: array of String;
  I: Integer;
begin
  Source := ExpandConstant('{app}\data');
  if not FileExists(Source + '\trading.db') then
    exit;
  Target := ExpandConstant('{app}\backup\update-{#AppVersion}-') + GetDateTimeString('yyyymmdd-hhnnss', #0, #0);
  ForceDirectories(Target);
  SetArrayLength(Names, 3);
  Names[0] := 'trading.db';
  Names[1] := 'trading.db-wal';
  Names[2] := 'trading.db-shm';
  for I := 0 to GetArrayLength(Names) - 1 do
    if FileExists(Source + '\' + Names[I]) then
      FileCopy(Source + '\' + Names[I], Target + '\' + Names[I], False);
  if FileExists(ExpandConstant('{app}\scheduler\tasks.json')) then
    FileCopy(ExpandConstant('{app}\scheduler\tasks.json'), Target + '\tasks.json', False);
  Log('Data backup: ' + Target);
end;

function AsideName(Name: String): String;
begin
  Result := ExpandConstant('{app}\' + Name + '.update-old');
end;

function MoveAside(Name: String; var Moved: Boolean): Boolean;
var
  Path, Aside: String;
begin
  { The program folder is renamed, not deleted: a rename fails as long as one of its files is open (a loaded interpreter or DLL), and the
    old folder stays complete until the new one is installed.  A leftover of an interrupted run is handled first: alone it is the last
    complete copy and is put back, next to a current folder it is removed. }
  Moved := False;
  Path := ExpandConstant('{app}\' + Name);
  Aside := AsideName(Name);
  if DirExists(Aside) then
  begin
    if DirExists(Path) then
      DelTree(Aside, True, True, True)
    else if RenameFile(Aside, Path) then
      Log('Restored ' + Path + ' from an interrupted update');
  end;
  if not DirExists(Path) then
  begin
    Result := True;
    exit;
  end;
  Result := RenameFile(Path, Aside);
  Moved := Result;
  if Result then
    Log('Moved aside: ' + Path)
  else
    Log('Cannot move aside (locked): ' + Path);
end;

procedure RestoreAside(Name: String; var Moved: Boolean);
var
  Path: String;
begin
  { Puts the previous program folder back after a failed or cancelled installation; whatever the failed run left in its place goes. }
  if not Moved then
    exit;
  Path := ExpandConstant('{app}\' + Name);
  if DirExists(Path) then
    DelTree(Path, True, True, True);
  if RenameFile(AsideName(Name), Path) then
  begin
    Moved := False;
    Log('Restored previous ' + Path);
  end
  else
    Log('Could not restore ' + Path + ' from ' + AsideName(Name));
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Running, Pids, Failure: String;
begin
  Result := '';
  if not StopRunningViper(Failure) then
  begin
    if Failure <> '' then
      Result := FmtMessage(CustomMessage('QueryFailed'), [Failure])
    else
      Result := CustomMessage('StillRunning');
    exit;
  end;
  if not AppProcesses(False, False, Running, Pids, Failure) then
  begin
    Result := FmtMessage(CustomMessage('QueryFailed'), [Failure]);
    exit;
  end;
  if Running <> '' then
  begin
    Result := FmtMessage(CustomMessage('TaskRunning'), [Running]);
    exit;
  end;
  { Nothing of the current installation is changed before both program folders could be moved aside. }
  if not MoveAside('.venv', MovedVenv) then
  begin
    Result := FmtMessage(CustomMessage('FilesLocked'), [ExpandConstant('{app}\.venv')]);
    exit;
  end;
  if not MoveAside('runtime', MovedRuntime) then
  begin
    RestoreAside('.venv', MovedVenv);
    Result := FmtMessage(CustomMessage('FilesLocked'), [ExpandConstant('{app}\runtime')]);
    exit;
  end;
  BackupData();
end;

function JsonText(Value: String): String;
begin
  Result := Value;
  StringChangeEx(Result, '\', '\\', True);
  StringChangeEx(Result, '"', '\"', True);
end;

procedure WriteInstallation();
var
  Python: String;
  Code: Integer;
begin
  { The virtual environment belongs to the private runtime of this installation folder. }
  SaveStringToFile(ExpandConstant('{app}\.venv\pyvenv.cfg'),
    'home = ' + ExpandConstant('{app}\runtime') + #13#10 +
    'include-system-site-packages = false' + #13#10 +
    'version = {#PythonVersion}' + #13#10 +
    'relocatable = true' + #13#10, False);
  { The marker that makes this folder the runtime root of VIPER-AI. }
  SaveStringToFile(ExpandConstant('{app}\viper-ai-install.json'),
    '{"product": "VIPER-AI", "version": "{#AppVersion}", "root": "' + JsonText(ExpandConstant('{app}')) + '"}' + #13#10, False);
  { Scheduled tasks of an existing installation are brought to this installation (interpreter, scripts, runtime root). }
  if FileExists(ExpandConstant('{app}\scheduler\tasks.json')) then
  begin
    Python := ExpandConstant('{app}\.venv\Scripts\python.exe');
    if Exec(Python, '-m viper_ai.cli tasks deploy', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code) then
      Log('viper-ai tasks deploy: exit code ' + IntToStr(Code))
    else
      Log('viper-ai tasks deploy could not be started');
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Configured: String;
begin
  if CurStep = ssPostInstall then
  begin
    InstallDone := True;
    WriteInstallation();
    if RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'VIPER_TRADING_ROOT', Configured) and (Trim(Configured) <> '')
       and (CompareText(RemoveBackslashUnlessRoot(Trim(Configured)), RemoveBackslashUnlessRoot(ExpandConstant('{app}'))) <> 0) then
      SuppressibleMsgBox(FmtMessage(CustomMessage('OtherRoot'), [Configured]), mbInformation, MB_OK, IDOK);
  end;
end;

procedure DeinitializeSetup();
begin
  { A failed or cancelled installation (Inno Setup has rolled back its own files) gets the previous program folders back; after a
    successful one the moved-aside folders are removed (a locked leftover is removed by the next run). }
  if InstallDone then
  begin
    if MovedVenv then
      DelTree(AsideName('.venv'), True, True, True);
    if MovedRuntime then
      DelTree(AsideName('runtime'), True, True, True);
  end
  else
  begin
    RestoreAside('.venv', MovedVenv);
    RestoreAside('runtime', MovedRuntime);
  end;
end;
