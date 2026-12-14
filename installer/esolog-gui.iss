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
; NoteShipped ([Code], at the end) lists each file of the bundle as it is
; copied: what an update removes afterwards is what is not on that list
Source: "..\dist\esolog-gui\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; BeforeInstall: NoteShipped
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

; Uninstall removes installed files and shortcuts only; the user's
; config.json (per-user config dir) and archived logs are left in place.

[Code]
// An update leaves no file of an older version that the new one no longer
// ships (issue #390). scripts\check_installer_update.py has the reasoning
// and the measurements, and CI runs it on every built installer.
//
// Setup copies its files over the folder's and removes nothing, so the
// leftovers are removed here: from the program's folder, {app}\_internal,
// and only
// - after the copy (ssPostInstall, which Setup does not reach when the
//   copy fails or is cancelled): an [InstallDelete] entry would empty the
//   folder first, and an update that then failed or was cancelled would
//   leave no program;
// - in an update: a folder the app was not in may hold another program's
//   files, which a first install leaves alone (from the first update on,
//   the folder is taken for the app's own);
// - when every file noted for the folder is found there under the same
//   name: if the list did not describe the folder, removing by it would
//   remove the program. A file the user told the wizard to skip is such a
//   case when it is new; an old copy under the same name counts as found.
var
  Shipped: TStringList;   // every file Setup copies, in upper case
  WasThere: Boolean;      // the app's executable was in the folder before
  Met, Removed: Integer;  // files of the folder on the list; files removed

procedure NoteShipped;
begin
  if Shipped = nil then
  begin
    Shipped := TStringList.Create;
    Shipped.Sorted := True;
  end;
  Shipped.Add(Uppercase(ExpandConstant(CurrentFilename)));
end;

// The files Setup noted that lie in Folder or below it
function ShippedIn(const Folder: String): Integer;
var
  I: Integer;
  Start: String;
begin
  Start := Uppercase(Folder) + '\';
  Result := 0;
  for I := 0 to Shipped.Count - 1 do
    if Copy(Shipped[I], 1, Length(Start)) = Start then
      Result := Result + 1;
end;

// Counts the files of Folder that Setup copied (Met) and, with Remove,
// deletes the others (Removed). A link to another folder is not followed:
// what it points at is not this folder's
procedure Leftovers(const Folder: String; Remove: Boolean);
var
  Found: TFindRec;
  Path: String;
  Before: Integer;
begin
  if not FindFirst(Folder + '\*', Found) then
    Exit;
  try
    repeat
      Path := Folder + '\' + Found.Name;
      if (Found.Name = '.') or (Found.Name = '..') then
        // the folder itself and the one above it
      else if Found.Attributes and FILE_ATTRIBUTE_REPARSE_POINT <> 0 then
        // a link: left as it is
      else if Found.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0 then
      begin
        Before := Removed;
        Leftovers(Path, Remove);
        // A folder this emptied goes too; one the bundle ships empty stays
        if Removed > Before then
          RemoveDir(Path);
      end
      else if Shipped.IndexOf(Uppercase(Path)) >= 0 then
        Met := Met + 1
      else if Remove and DeleteFile(Path) then
        Removed := Removed + 1;
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Folder: String;
begin
  if CurStep = ssInstall then
    WasThere := FileExists(ExpandConstant('{app}\{#AppExe}'));
  if (CurStep = ssPostInstall) and WasThere and (Shipped <> nil) then
  begin
    Folder := AddBackslash(ExpandConstant('{app}')) + '_internal';
    Met := 0;
    Removed := 0;
    Leftovers(Folder, False);
    if (Met > 0) and (Met = ShippedIn(Folder)) then
    begin
      Leftovers(Folder, True);
      Log(Format('Removed %d files of an older version from %s', [Removed, Folder]));
    end
    else
      // (no line of a script may start with a square bracket)
      Log(Format('No leftovers removed: %d of the %d files copied to %s were found there', [
        Met, ShippedIn(Folder), Folder]));
  end;
end;
