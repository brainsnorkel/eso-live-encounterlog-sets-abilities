#!/usr/bin/env python3
"""Install the built Windows installer over itself, and fail when an update
leaves a file the new version does not ship, or when an update that fails
leaves no program (issue #390).

usage: check_installer_update.py dist/esolog-tail-windows-setup-<version>.exe dist/esolog-gui

Design: An update leaves only the files the new version ships.

An installer made by Inno Setup copies its files into the app's folder and
removes none that is already there, so a file a later version stops
shipping stays for good. Every update of the app is such a copy over the
version before it. Measured on 2026-12-14 on the maintainer's machine,
which has had the app since October and was updated that day: 20 of the
program folder's 2,280 files (40.5 MB) were written by October's installs
and are not in the version installed. They are the DLLs of two older
Pythons and of OpenSSL, eight Qt libraries and one Qt module the build has
stopped shipping, six plugins of the Qt of that time and one data table.
A leftover is not dead weight only: Qt loads the plugins it finds in its
folders whichever version put them there, so an old plugin stays part of
the app and never gets that Qt's later fixes.

What the installer does (installer/esolog-gui.iss, its [Code]). It notes
each file of the bundle as it copies it, and once the copy is done it
removes from the program's folder, ``{app}\\_internal``, every file it did
not copy. PyInstaller puts every file of the program but the executable in
that folder and the app writes nothing there (its settings, logs and
pictures are in the user's own folders). Three limits:

- After the copy, never before it. The first form of this change was an
  ``[InstallDelete]`` entry, which empties the folder before the files are
  copied. Setup cannot bring back what that removes: an update that then
  fails or is cancelled rolls back the files it created, which is every
  one, and leaves an executable with no program (the review of this change
  found it; measured below). The leftovers now go at the step after the
  copy, which Setup does not reach when the copy fails or is cancelled.
- Only in an update. A first install into a folder that holds something
  else (the wizard warns, and lets the user go on) removes nothing: the
  leftovers are looked for only where the app's executable already was.
- Only when the installer can account for what it sees. It counts the
  files of the folder that it copied, and removes the others only if that
  count is every file it noted for the folder. If the two ever disagreed
  (a new file the user told the wizard to skip, a path spelt another way,
  a folder that is a link), it would be deleting by a list that does not
  describe the folder, so it removes nothing. A link to another folder is
  not followed.

A file beside the executable is not looked at. Two things stay: a leftover
marked read-only, and a folder an older version left empty. And the folder
is another program's only until the first update: from then on the
installer takes ``_internal`` for the app's own, and removes from it what
it did not copy.

This check is what keeps it true. It runs the built installer three
times into a new folder:

1. A first install, into a folder that already holds another program's
   file (FOREIGN). The folder must then be the bundle's files
   (dist/esolog-gui), path for path, and that file.
2. An update that fails: the installer runs with a file of the program
   held open (HELD), so that Setup cannot replace it and gives up. No file
   of the bundle may be missing afterwards, and the app must pass its own
   check (src/self_check.py), which reads every table and asks Qt which
   picture formats it reads.
3. An update over leftovers. Three files are put where an older version
   might have left them (PLANTED: one beside the program's DLLs, one among
   Qt's picture readers, one in a folder of its own) and one beside the
   executable (KEPT). After the update the program folder must hold
   exactly the bundle's files, the file beside the executable must still
   be there, and the app must pass its own check.

A first install that differs from the bundle stops the check: the
comparisons after it would then say nothing. So does a second install that
does not fail. The leftovers are put there after the update that fails,
not before it: that update removes nothing, and the app's own check fails
while an old picture reader is in its folder, as it should.

The update that fails is of a version over itself, so it shows two things
only: nothing is removed, and no file is lost. What a failed update from
one version to the next leaves is not this change's (issue #441), and is
not checked here: Setup has by then replaced the executable and every file
before the one it failed on, and brings none of them back, so the new
executable is left with part of the old program folder (measured in the
second review of this change, on two versions of a four-file bundle).

The file held open is the changelog: every bundle has it, and it is no
program or library, so Setup's Restart Manager, which closes whatever
holds those, does not look at the check's own process. The installs are
silent and with ``/NOCLOSEAPPLICATIONS`` for the same reason. So the
wizard's pages and the closing of a running app are not what is tested
here: the app closes itself before it starts a downloaded installer
(gui.main_window, _on_update_ready).

CI runs it on the installer of every build, where no version of the app is
installed. The install is a real one under the app's own AppId, and Setup
keeps one install per AppId for an account: on a machine that has the app,
the check would move that install into its scratch folder. Its uninstall
also removes the app's "start when I sign in" value, which a portable copy
may have written with no install on record. So it looks both up first and
refuses to run where it finds either. Afterwards it uninstalls and removes
its folder; when it fails it prints the end of Setup's own logs first. Its
waits for Setup and for the app add up to less than the CI step's, so a
Setup that hangs fails the check here, with its logs and the uninstall,
and not the job. The process Setup starts for its own work is not stopped
by that: on CI it ends with the machine.

Measured on 2026-12-14 with Inno Setup 6 on installers compiled from
copies of three versions of the script under another AppId, against a
bundle of 2,216 files in the program folder:

- the script before this change: the three planted files are still there
  after the update, and the check says so;
- the ``[InstallDelete]`` entry: the first install removes the other
  program's file, which is where the check stops; the update that fails
  (Setup's status 5, after 5 seconds) leaves 1 of the 2,216 files, the one
  held open;
- this script: the first install keeps the other program's file; the
  update that fails leaves all 2,216 files and an app that passes its own
  check, and over leftovers it removes none; the update removes the three
  planted files and leaves the bundle's 2,216, path for path, the file
  beside the executable and an app that passes its own check. The check
  takes 18 seconds.

And with a bundle of five files, for what the folder can be: an update
removes the leftovers and the folders it emptied whether the folder is
named with a slash at its end, with forward slashes, in another case, by
its short name or through ``..``; a file whose name differs from the
shipped one only in case is kept; a link in the program folder to another
folder is left as it is, and so is what it points at; a script whose list
of copied files matched the folder in 4 of 5 names, or in none, removed
nothing.
"""

import contextlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "installer" / "esolog-gui.iss"

# Where PyInstaller puts the program's files, beside the executable
PROGRAM_FOLDER = "_internal"
APP_EXE = "esolog-gui.exe"

# In the folder before the first install: another program's, which a first
# install has no business removing
FOREIGN = "_internal/another-programs-file.txt"
# Put into the first install as an older version's leftovers
PLANTED = (
    "_internal/left-by-an-older-version.dll",
    "_internal/PySide6/plugins/imageformats/qolder.dll",
    "_internal/a-folder-no-longer-shipped/table.json",
)
# Put beside the executable: not the installer's file, so not its to remove
KEPT = "a-file-of-the-players.txt"
# Held open to make an update fail: in every bundle, and no program or
# library, which Setup's Restart Manager would close the holder of
HELD = "_internal/CHANGELOG.md"

UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{}_is1"
# The app's "start when I sign in" value (src/autostart.py), which the
# installer's script removes on uninstall
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "ESO Log Tail"
SELF_CHECK_VARIABLE = "ESOLOG_TAIL_SELF_CHECK"

# The longest each program is waited for. Three installs, two checks of
# the app and the uninstall must fit in the CI step's time (a test adds
# them up): all of them took 18 s when measured
INSTALL_SECONDS = 120
SELF_CHECK_SECONDS = 60
UNINSTALL_SECONDS = 60


def app_id(script_text: str) -> str:
    """The AppId of an Inno Setup script, braces included. The script
    doubles the opening brace: ``AppId={{7E2C...}``."""
    found = re.search(r"(?m)^AppId=\{(\{[^}\s]+\})\s*$", script_text)
    if not found:
        raise ValueError("the installer's script names no AppId")
    return found.group(1)


def _registry(hive: str, key: str, value: str) -> str | None:
    import winreg
    root = winreg.HKEY_CURRENT_USER if hive == "HKCU" else winreg.HKEY_LOCAL_MACHINE
    try:
        with winreg.OpenKey(root, key) as handle:
            return str(winreg.QueryValueEx(handle, value)[0])
    except OSError:
        return None


def installed_where(app: str, read=_registry) -> str | None:
    """The folder the app with this AppId is installed in, for this account
    or for the machine; None when it is not installed."""
    key = UNINSTALL_KEY.format(app)
    for hive in ("HKCU", "HKLM"):
        where = read(hive, key, "InstallLocation")
        if where:
            return where
    return None


def _files(root: Path) -> set[str]:
    return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}


def differences(installed: Path, bundle: Path) -> tuple[list[str], list[str]]:
    """(the files of the installed program folder the bundle does not hold,
    the bundle's files it lacks), each by its path from the app's folder."""
    there = _files(installed / PROGRAM_FOLDER) if (installed / PROGRAM_FOLDER).is_dir() else set()
    shipped = _files(bundle / PROGRAM_FOLDER)
    named = [sorted(f"{PROGRAM_FOLDER}/{name}" for name in names)
             for names in (there - shipped, shipped - there)]
    return named[0], named[1]


def _counted(count: int, rest: str) -> str:
    """'1 file of the bundle is missing', '3 files of the bundle are missing'."""
    if count == 1:
        return f"1 file {rest}"
    return f"{count} files {rest.replace(' is ', ' are ')}"


def run_installer(setup: Path, target: Path, log: Path) -> int:
    """Install into *target* with no window, wait for it, and return
    Setup's status: 0 when it installed."""
    done = subprocess.run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                           "/NOCLOSEAPPLICATIONS", f"/DIR={target}", f"/LOG={log}"],
                          check=False, timeout=INSTALL_SECONDS)
    return done.returncode


def run_self_check(exe: Path) -> tuple[int, str]:
    """(status, report) of the installed app's own check, started outside
    the checkout as CI starts the bundle's. An app that does not end is
    stopped and has failed, with status -1: a program that cannot start
    waits on a message box."""
    try:
        done = subprocess.run([str(exe)], env={**os.environ, SELF_CHECK_VARIABLE: "1"},
                              cwd=exe.parent.parent, capture_output=True, text=True,
                              timeout=SELF_CHECK_SECONDS, check=False)
    except subprocess.TimeoutExpired:
        return -1, f"no answer: stopped after {SELF_CHECK_SECONDS} seconds"
    return done.returncode, (done.stdout + done.stderr).strip()


def uninstall(target: Path) -> None:
    """Take the install out again, if the installer got far enough to
    leave its uninstaller. The uninstall's record is gone when its process
    returns (measured: 1.2 s)."""
    uninstaller = target / "unins000.exe"
    if uninstaller.is_file():
        subprocess.run([str(uninstaller), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                       check=False, timeout=UNINSTALL_SECONDS)


@contextlib.contextmanager
def held_open(path: Path):
    """*path* open with nothing shared, so that no other program can open,
    replace or delete it: a file in use."""
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                     wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                     wintypes.HANDLE]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    generic_read, share_nothing, open_existing = 0x80000000, 0, 3
    handle = kernel32.CreateFileW(str(path), generic_read, share_nothing, None, open_existing,
                                  0, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        kernel32.CloseHandle(handle)


def check(setup: Path, bundle: Path, work: Path, install=run_installer,
          self_check=run_self_check, held=held_open) -> list[str]:
    """Run the three installs of *setup* into a folder of *work* (see the
    module) and return what is wrong, each as a line; none when a first
    install, an update that fails and an update each left what they
    should."""
    target = work / "app"
    exe = target / APP_EXE

    # 1. A first install, into a folder with another program's file
    foreign = target / FOREIGN
    foreign.parent.mkdir(parents=True, exist_ok=True)
    foreign.write_text("another program's\n", encoding="utf-8")
    status = install(setup, target, work / "install-1.log")
    if status != 0:
        return [f"the first install ended with status {status}"]
    extra, missing = differences(target, bundle)
    if missing or not exe.is_file() or extra not in ([FOREIGN], []):
        wrong = [*missing, *(name for name in extra if name != FOREIGN)]
        return ["the first install is not the bundle, so no update was tried: "
                + ", ".join(wrong or [APP_EXE])]
    if not extra:
        return [(f"the first install removed {FOREIGN}, a file that was in the folder before "
                 "the app was")]
    foreign.unlink()

    # 2. An update that fails
    with held(target / HELD):
        status = install(setup, target, work / "install-2.log")
    if status == 0:
        return [(f"the install did not fail with {HELD} held open, so an update that fails "
                 "was not tried")]
    _extra, missing = differences(target, bundle)
    if missing or not exe.is_file():
        return ["an update that failed left the program without "
                f"{_counted(len(missing), 'of the bundle')}: " + ", ".join(missing or [APP_EXE])]
    status, report = self_check(exe)
    if status != 0:
        return [("after an update that failed the app fails its own check with status "
                 f"{status}:\n{report}")]

    # 3. An update, over an older version's leftovers
    for name in PLANTED:
        planted = target / name
        planted.parent.mkdir(parents=True, exist_ok=True)
        planted.write_text("left by an older version\n", encoding="utf-8")
    (target / KEPT).write_text("not the installer's\n", encoding="utf-8")
    status = install(setup, target, work / "install-3.log")
    if status != 0:
        return [f"the update ended with status {status}"]
    problems = []
    extra, missing = differences(target, bundle)
    if extra:
        problems.append(f"the update left {_counted(len(extra), 'the bundle does not hold')}: "
                        + ", ".join(extra))
    if missing:
        problems.append(f"after the update {_counted(len(missing), 'of the bundle is missing')}: "
                        + ", ".join(missing))
    if not (target / KEPT).is_file():
        problems.append(f"the update removed {KEPT}, a file beside the program that is not "
                        "the installer's")
    if not problems:
        status, report = self_check(exe)
        if status != 0:
            problems.append(f"the updated app fails its own check with status {status}:\n{report}")
    return problems


def _log_ends(work: Path, lines: int = 40) -> str:
    """The last lines of each of Setup's logs in *work*."""
    ends = []
    for log in sorted(work.glob("install-*.log")):
        text = log.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        ends.append(f"--- the end of {log.name}\n" + "\n".join(text[-lines:]))
    return "\n".join(ends)


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    setup, bundle = Path(args[0]).resolve(), Path(args[1]).resolve()
    where = installed_where(app_id(SCRIPT.read_text(encoding="utf-8")))
    if where:
        print(f"ESO Log Tail is installed on this machine, in {where}. This check installs "
              "under the same AppId and would move that install into its scratch folder, so "
              "it does not run here. CI runs it; see the top of this script.", file=sys.stderr)
        return 2
    if _registry("HKCU", RUN_KEY, RUN_VALUE):
        print("ESO Log Tail starts when you sign in on this machine. This check ends with an "
              "uninstall, which removes that setting, so it does not run here. CI runs it; "
              "see the top of this script.", file=sys.stderr)
        return 2
    work = Path(tempfile.mkdtemp(prefix="esolog-installer-check-"))
    try:
        try:
            problems = check(setup, bundle, work)
        except subprocess.TimeoutExpired as late:
            problems = [f"{Path(late.cmd[0]).name} did not end within {late.timeout:.0f} seconds"]
        if problems:
            print(_log_ends(work))
    finally:
        uninstall(work / "app")
        shutil.rmtree(work, ignore_errors=True)
    for problem in problems:
        print(f"FAILED {problem}")
    if problems:
        return 1
    print(f"ok     an update leaves the {len(_files(bundle / PROGRAM_FOLDER)):,} files of the "
          f"bundle's {PROGRAM_FOLDER} folder and no other, keeps a file beside the program, "
          "and the app passes its own check after it and after an update that fails")
    return 0


if __name__ == "__main__":
    sys.exit(main())
