; Inno Setup script for ESO Log Tail (GUI)
; Build: iscc /DAppVersion=x.y.z installer\esolog-gui.iss
; Expects the PyInstaller onedir output at dist\esolog-gui\
;
; A release adds /DSignedUninstallerDir=<a folder's full path>, and compiles
; twice (sign-windows in .github\workflows\build-installers.yml). See
; SignedUninstaller below

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

#define AppName "ESO Log Tail"
#define AppExe "esolog-gui.exe"
; The name the certificate of a release's signature carries, so that Windows
; shows one publisher wherever it names one: at the installer's start, under
; Installed apps, and in the details of the installer and of the app
; (esolog-tail.spec). Up to 0.88.0 this was "brainsnorkel"
#define AppPublisher "FlatMap IT Pty Ltd"
#define AppURL "https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities"

[Setup]
; Stable AppId GUID: never change, so newer versions upgrade in place
AppId={{7E2C4A9B-1D3F-4E8A-9C5B-6F0A2B8D4E71}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
; The installer's own version details. Inno Setup fills in the company, the
; product and the description from AppPublisher and AppName, but no file
; version: it takes up to four numbers with dots between them.
; scripts\check_version_details.ps1 reads them back from the built installer
VersionInfoVersion={#AppVersion}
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
#ifdef SignedUninstallerDir
; The uninstaller is signed as well, by compiling twice.
;
; Setup leaves its uninstaller, unins000.exe, in the app's folder. It comes
; out of the compile, so signing the finished installer does not sign it: the
; one 0.88.0 installed had no signature (measured 2027-01-01). The same
; program is what the installer runs from the user's temporary folder, with no
; signature there either, and Inno Setup's help says of those copies that
; without this setting "security software can block them from running". Players
; do get antivirus warnings at the install; whether this is why is not known.
;
; With SignedUninstaller=yes and no SignTool, a compile looks in
; SignedUninstallerDir for the uninstaller, under a name with a hash of its
; contents (uninst-<Inno Setup's version>-<hash>.e32). The first compile
; finds none, so it writes the unsigned one there and stops, before it
; compresses a file. Once that file is signed, a second compile takes it,
; checks that it differs from its own by the signature alone, and goes on. It
; stops again if there is no signature, so no compile with this setting makes
; an installer that leaves an unsigned uninstaller. Read in Inno Setup 6.7.1's
; source, which GitHub's runner has, and tried with 6.7.3.
;
; A SignTool here would do it in one compile, but it needs a command that
; signs, and the action that signs a release gives none. Any other build has
; nothing to sign with, so the setting is only there when the folder is named.
;
; A signed uninstaller cannot hold the texts it shows, so they are in a file
; beside it, unins000.msg, which the uninstall removes
SignedUninstaller=yes
SignedUninstallerDir={#SignedUninstallerDir}
#endif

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
; What an update could not delete, when a program still ran from it, and an
; older version an update that was cut off left ([Code]); an update deletes
; them too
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
// - the copy is done (ssPostInstall): a file named "finished" is written
//   into update-before, which is renamed to update-done1 and deleted;
// - it failed or was cancelled (DeinitializeSetup, which comes after
//   Setup's own roll-back): what is in update-before is moved back;
// - Setup was ended before either, by a power cut say: the next Setup
//   moves it back before it starts, unless it is marked finished.
// So update-before holds a program to go back to while it is there and not
// marked finished. Nothing is deleted until the program it belonged to is
// no longer wanted, and the deletes decide nothing: Windows lets the folder
// of a running program be renamed, but not its files deleted.
var
  SetAside: Boolean;  // this Setup moved the old program away

function InApp(const Name: String): String;
begin
  Result := AddBackslash(ExpandConstant('{app}')) + Name;
end;

function Before: String;
begin
  Result := InApp('update-before');
end;

// The mark of an update that was done
function Finished: String;
begin
  Result := Before + '\finished';
end;

// Is there a file or a folder of this name
function IsThere(const Path: String): Boolean;
begin
  Result := FileExists(Path) or DirExists(Path);
end;

// A name for a folder of what is no longer wanted, which DeleteDone
// deletes. The number is for one that could not be deleted, because a
// program still runs from it
function NextDone: String;
var
  Number: Integer;
begin
  Number := 1;
  while IsThere(InApp(Format('update-done%d', [Number]))) do
    Number := Number + 1;
  Result := InApp(Format('update-done%d', [Number]));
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

// Deletes what is no longer wanted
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

// Moves one part of the old program back. What a copy that did not finish
// left in its place is moved out of the way first, not deleted, and moved
// back again when the old part cannot follow: either way one of the two is
// there, whole
function PutBack(const Name: String): Boolean;
var
  Away: String;
begin
  Result := True;
  if not IsThere(Before + '\' + Name) then
    Exit;
  Away := '';
  if IsThere(InApp(Name)) then
  begin
    Away := NextDone;
    Result := ForceDirectories(Away) and Move(InApp(Name), Away + '\' + Name);
  end;
  if Result then
  begin
    Result := Move(Before + '\' + Name, InApp(Name));
    if not Result and (Away <> '') then
      Move(Away + '\' + Name, InApp(Name));
  end;
end;

// Empties update-before: the old program back where it was or, when the
// update was finished, out of the way. True when it is empty
function Restore: Boolean;
begin
  if FileExists(Finished) then
    Result := Move(Before, NextDone)
  else
  begin
    Result := PutBack('_internal');
    if Result then
      Result := PutBack('{#AppExe}');
    if Result then
      RemoveDir(Before);
  end;
  if Result then
    DeleteDone;
end;

// The old program is no longer wanted. The mark is what says so: the rename
// after it may fail, and an update-before still there with the old program
// in it would be taken for the way back by the next Setup
procedure Finish;
begin
  SetAside := False;
  if not SaveStringToFile(Finished, '', False) then
    Log('Could not mark the update finished in ' + Before);
  Restore;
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
    // stopped before it copies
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
        if SuppressibleMsgBox('A file of {#AppName} is in use, so it cannot be updated yet.'
            + #13#10#13#10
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
  if (CurStep = ssPostInstall) and SetAside then
    Finish;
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
