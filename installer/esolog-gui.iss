; Inno Setup script for ESO Log Tail (GUI)
; Build: iscc /DAppVersion=x.y.z installer\esolog-gui.iss
; Expects the PyInstaller onedir output at dist\esolog-gui\

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

#define AppName "ESO Log Tail"
#define AppExe "esolog-gui.exe"
#define AppPublisher "brainsnorkel"
#define AppURL "https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities"

[Setup]
; Stable AppId GUID: never change, so newer versions upgrade in place
AppId={{7E2C4A9B-1D3F-4E8A-9C5B-6F0A2B8D4E71}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
DefaultDirName={autopf}\ESO Log Tail
DefaultGroupName={#AppName}
; Per-user install: no administrator rights required
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=esolog-tail-windows-setup-{#AppVersion}
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; An update copies these into an empty place: [Code], at the end, has set
; the old program aside by then
Source: "..\dist\esolog-gui\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; The in-app "start when I sign in" toggle writes this value; remove it on
; uninstall so no stale autostart survives (never created at install time)
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "ESO Log Tail"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; The older version an update could not delete, when a program still ran
; from it ([Code]: Before and Done); the next update tries again
Type: filesandordirs; Name: "{app}\update-before"
Type: filesandordirs; Name: "{app}\update-done*"

; Uninstall removes installed files and shortcuts only; the user's
; config.json (per-user config dir) and archived logs are left in place.

[Code]
// An update is one version or the other, never parts of both (issue #441),
// and leaves no file of the older version (issue #390).
// scripts\check_installer_update.py has the reasoning and the measurements,
// and CI runs it on every built installer.
//
// Setup copies its files over the folder's, one by one. When a copy fails
// or is cancelled it removes the files it created, but brings back none it
// replaced. So an update first sets the old program aside, whole:
// {app}\_internal and the executable are moved into {app}\update-before,
// and Setup copies into an empty place. Then
// - the copy is done (ssPostInstall): update-before is renamed to
//   update-done, and deleted;
// - it failed or was cancelled (DeinitializeSetup, which comes after
//   Setup's own roll-back): what is in update-before is moved back;
// - Setup was ended before either, by a power cut say: the next Setup
//   moves it back before it starts.
// So update-before holds a program to go back to whenever it is there, and
// one rename ends that. The deletes do not decide anything: Windows lets
// the folder of a running program be renamed, but not its files deleted.
var
  SetAside: Boolean;  // this Setup moved the old program away

function Before: String;
begin
  Result := AddBackslash(ExpandConstant('{app}')) + 'update-before';
end;

function InApp(const Name: String): String;
begin
  Result := AddBackslash(ExpandConstant('{app}')) + Name;
end;

// Is there a file or a folder of this name
function IsThere(const Path: String): Boolean;
begin
  Result := FileExists(Path) or DirExists(Path);
end;

// Renames a file or a folder; for five seconds, since a virus scanner or
// the search index may have a file of it open for a moment
function Move(const Source, Target: String): Boolean;
var
  Tries: Integer;
begin
  Result := RenameFile(Source, Target);
  Tries := 0;
  while not Result and (Tries < 10) do
  begin
    Sleep(500);
    Result := RenameFile(Source, Target);
    Tries := Tries + 1;
  end;
  if not Result then
    Log(Format('Could not move %s to %s', [Source, Target]));
end;

// Moves one part of the old program back, over what a copy that did not
// finish left in its place
function PutBack(const Name: String): Boolean;
begin
  Result := True;
  if not IsThere(Before + '\' + Name) then
    Exit;
  // (DelTree leaves a single file where it is)
  if DirExists(InApp(Name)) then
    DelTree(InApp(Name), True, True, True)
  else
    DeleteFile(InApp(Name));
  Result := Move(Before + '\' + Name, InApp(Name));
end;

// The old program, back where it was; True when nothing of it is left in
// update-before
function Restore: Boolean;
begin
  Result := PutBack('_internal');
  if Result then
    Result := PutBack('{#AppExe}');
  if Result then
    RemoveDir(Before);
end;

// Deletes what earlier updates finished with
procedure DeleteDone;
var
  Found: TFindRec;
begin
  if FindFirst(InApp('update-done*'), Found) then
  try
    repeat
      if Found.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0 then
        DelTree(InApp(Found.Name), True, True, True);
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

// The old program is no longer needed: from the rename on, nothing takes it
// for one to go back to. The number is for an update-done that could not be
// deleted, because a program still runs from it
procedure Finish;
var
  Number: Integer;
begin
  Number := 1;
  while IsThere(InApp(Format('update-done%d', [Number]))) do
    Number := Number + 1;
  // Either way the new program is whole, and stays
  SetAside := False;
  Move(Before, InApp(Format('update-done%d', [Number])));
  DeleteDone;
end;

// Moves the old program into update-before. False when it could not, and
// then everything is where it was
function PutAside: Boolean;
begin
  Result := False;
  if not ForceDirectories(Before) then
    Exit;
  if Move(InApp('_internal'), Before + '\_internal') then
    Result := Move(InApp('{#AppExe}'), Before + '\{#AppExe}');
  if not Result then
    Restore;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Ready: Boolean;
begin
  if CurStep = ssInstall then
  begin
    // Here and not later: this is the last step at which Setup can still be
    // stopped with nothing changed
    repeat
      Ready := not DirExists(Before) or Restore;
      // Only in an update: in a folder the app was not in, _internal may be
      // another program's
      if Ready and FileExists(InApp('{#AppExe}')) and DirExists(InApp('_internal')) then
      begin
        Ready := PutAside;
        SetAside := Ready;
      end;
      if not Ready then
        if SuppressibleMsgBox('A file of {#AppName} is in use, so it cannot be updated yet. '
            + 'Nothing has been changed.' + #13#10#13#10
            + 'Close {#AppName}, and any program that has a file of its folder open, '
            + 'and try again:' + #13#10 + ExpandConstant('{app}'),
            mbError, MB_RETRYCANCEL, IDCANCEL) <> IDRETRY then
        begin
          Log('Nothing installed: the old program could not be set aside');
          Abort;
        end;
    until Ready;
    if SetAside then
      Log('Set the old program aside in ' + Before);
  end;
  if CurStep = ssPostInstall then
  begin
    if SetAside then
      Finish
    else
      DeleteDone;
  end;
end;

procedure DeinitializeSetup;
begin
  if not SetAside then
    Exit;
  if Restore then
    Log('The update did not finish: the old program is back')
  else
    SuppressibleMsgBox('The update did not finish, and the version you had could not be put '
      + 'back, because a file is in use. Run this installer again to repair {#AppName}.',
      mbError, MB_OK, IDOK);
end;
