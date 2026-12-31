#!/usr/bin/env python3
"""Install the built Windows installer over an older version, and fail when
an update leaves a file the new version does not ship (issue #390), or when
an update that fails leaves anything but the older version (issue #441).

usage: check_installer_update.py dist/esolog-tail-windows-setup-<version>.exe dist/esolog-gui [--signed]

--signed is for the installer of a release: the uninstaller the installs
leave must then be signed by the publisher, with a time stamp.

Design: An update is one version or the other, and nothing of both.

An installer made by Inno Setup copies its files over the ones in the app's
folder, one by one. That has two faults, and each was found in the app:

- It removes no file that is already there, so a file a later version stops
  shipping stays for good. Measured on 2026-12-14 on the maintainer's
  machine, which has had the app since October: 20 of the program folder's
  2,280 files (40.5 MB) were October's, among them eight Qt libraries and
  six Qt plugins. A leftover is not dead weight only: Qt loads the plugins
  it finds in its folders whichever version put them there.
- When a copy fails or the user cancels, it removes the files it created
  and brings back none that it replaced. The executable, which holds the
  app's Python code, is copied first, so the app was left as the new code
  with the new version of some tables and the old version of the others.
  The app's loaders read a table they cannot find as empty and say
  nothing, so nothing told the player.

What the installer does (installer/esolog-gui.iss, its [Code]). Before it
copies anything, an update moves the old program, whole, into
``{app}\\update-before``: the program's folder ``_internal``, where
PyInstaller puts every file but the executable, and the executable. Setup
then copies into an empty place. When the copy is done, a file named
``finished`` is written into ``update-before``, which is renamed to
``update-done1`` and deleted, and every leftover goes with it. When the copy
failed or was cancelled, Setup's own roll-back runs first, and then the old
program is moved back. If Setup was ended before it could do either, the
next Setup moves it back before it starts, unless it is marked finished.

Why it is done this way:

- A rename, not a copy or a delete. Moving a folder takes no time and no
  disk space, and it can be undone. An ``[InstallDelete]`` entry, which was
  tried for issue #390, cannot: an update that then failed left 1 of 2,216
  files. The old and the new program are both on the disk until the copy is
  done, about 150 MB more than before.
- A mark decides, not a delete. While ``update-before`` is there, and not
  marked finished, it holds the program to go back to. The rename after the
  mark can fail, and without it the next Setup would take the finished
  update's old program for one to go back to. Whether the old files can be
  deleted decides nothing, because often they cannot: Windows lets the
  folder of a running program be renamed but not its files deleted. What is
  left then goes with the next update or the uninstall.
- Nothing is deleted before the program it belonged to is no longer wanted.
  Moving the old program back first moves what is in its place out of the
  way, and back again if the old one cannot follow.
- At Setup's step before the copy (ssInstall), the last at which a script
  can stop Setup with nothing changed: an error raised later, as the first
  file is copied, is written to the log and the copy goes on (measured).
  Setup looks for the programs that use the app's files before that step,
  on its Preparing to Install page, but closes them only after it
  (measured: the log's order). That does not matter to a running app: it has no file of its folder open
  (measured: 233 renames of the folder in the 13 seconds of its own check,
  none refused).
- A file of the program that another program does hold open stops the
  update there: after five seconds Setup says so and offers to try again.
  Before, Setup found that file half-way through the copy.
- Only in an update. A first install into a folder that holds something
  else (the wizard warns, and lets the user go on) moves and removes
  nothing. From the first update on, ``_internal`` is taken for the app's
  own, and what else is in it goes with the old version.

What it does not cover. The README beside the executable is Setup's own
last file and is replaced as before. Setup's message about a file it cannot
write offers to skip that file, "not recommended": the new version then
lacks it, where it used to keep the old one. And an update ended by a power
cut leaves an app that does not start until an installer is run again,
where it used to leave a mix that may have started.

This check is what keeps it true. It runs the built installer six times
into a new folder:

1. A first install, into a folder that already holds another program's
   file (FOREIGN). The folder must then be the bundle's files
   (dist/esolog-gui), path for path, and that file. The install is then
   made an older version (make_older): the executable and every table are
   changed by a byte that does not matter to them, so that each later
   comparison can tell which version a file is of. Before that,
2. An update that fails at the last file Setup copies, the README
   (HELD_LAST), after one that was done but could not rename the folder of
   the version before it (finished_but_kept). Setup must leave the
   bundle's version, and nothing of the one before.
3. An update with a file of the program held open (HELD). Setup must give
   up, and every file must be the older version's.
4. An update that fails at its last file, when it has written the whole
   new version. Again every file
   must be the older version's, and the app must pass its own check
   (src/self_check.py), which reads every table and asks Qt which picture
   formats it reads.
5. The same update, over one that was ended half-way (cut_off), with no
   chance to put anything back. Setup must find the older version, go on
   to its last file as in 4, with the same status, and leave the older
   version when it fails there.
6. An update over leftovers. Three files are put where an older version
   might have left them (PLANTED: one beside the program's DLLs, one among
   Qt's picture readers, one in a folder of its own) and one beside the
   executable (KEPT). After it every file must be the bundle's, and no
   other be in the program folder; nothing of the older version may be left
   beside it; the file beside the executable must still be there; and the
   app must pass its own check.

A step that goes wrong stops the check: the comparisons after it would then
say nothing. The leftovers are put there last, because the app's own check
fails while an old picture reader is in its folder, as it should.

With ``--signed`` it then looks at ``unins000.exe``, the uninstaller, with
scripts/check_signatures.ps1. The other files of a release are looked at
before anything is installed, but this one is packed inside the installer and
only an install brings it out. Up to 0.88.0 it had no signature, under an
installer and an app that both had one (measured 2027-01-01; how it gets one:
SignedUninstaller in installer/esolog-gui.iss). It is the last thing looked
at, since every install writes the uninstaller anew. The installers of pull
requests are signed by nobody, so CI gives ``--signed`` for a release's only.

The files held open are no programs or libraries, so Setup's Restart
Manager, which closes whatever holds those, does not look at the check's own
process. The installs are silent and with ``/NOCLOSEAPPLICATIONS`` for the
same reason. So the wizard's pages and the closing of a running app are not
what is tested here: the app closes itself before it starts a downloaded
installer (gui.main_window, _on_update_ready).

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
and not the job. It is stopped together with the process it starts for its
own work, which goes on when only Setup is stopped.

Measured on 2026-12-15 with Inno Setup 6.7.3, on installers compiled from
two versions of the script under another AppId, for two versions of a whole
bundle that differ in 2,042 of its files:

- An update that fails at the last file. With the script of v0.64.0 all
  2,042 files were the new version's and the installer said it had failed.
  With this script every file was the old version's, and the app passed its
  own check.
- An update cancelled at the 201st file left the old version, whole.
- An update whose Setup was killed at about that file left a program that
  does not start. The next Setup made it the new version, whole; one that
  failed as well left the old version, whole.
- This check stops at its second install with the script of v0.64.0 (the
  new executable beside the old program) and passes with this one.

And with a bundle of seven files, for what the folder can be: the folder
named with a slash at its end, with forward slashes, in another case, by its
short name or through ``..``; read-only files; a link in the program folder
to another folder, whose files are left alone; the program folder itself a
link, which becomes a real folder while what it pointed at stays; Setup
ended at each point between two renames; a program that runs from the
folder all the while, which neither stops the update nor the way back; an
update marked finished whose folder was not renamed, which the next Setup
moves out of the way and does not go back to; and a file of the program set
aside held open while Setup would move it back, which stops Setup with the
copy it had made back in its place and nothing deleted.
"""

import contextlib
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "installer" / "esolog-gui.iss"
SIGNATURES = REPO / "scripts" / "check_signatures.ps1"

# Where PyInstaller puts the program's files, beside the executable
PROGRAM_FOLDER = "_internal"
APP_EXE = "esolog-gui.exe"
# What Setup leaves beside the program to take it out again
UNINSTALLER = "unins000.exe"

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
# Held open to make an update fail, the first before anything is copied and
# the second when everything else is: in every install, and no program or
# library, which Setup's Restart Manager would close the holder of
HELD = "_internal/CHANGELOG.md"
HELD_LAST = "README.md"
# Where the installer's script keeps the old program during an update, and
# the start of what it calls it afterwards, until it is deleted
BEFORE = "update-before"
DONE = "update-done"
FINISHED = "finished"
# What make_older changes: files that read the same with a line break more
# at their end (the executable's own data is looked for from its end)
OLDER = (".json", ".md")

UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{}_is1"
# The app's "start when I sign in" value (src/autostart.py), which the
# installer's script removes on uninstall
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "ESO Log Tail"
SELF_CHECK_VARIABLE = "ESOLOG_TAIL_SELF_CHECK"

# The longest each program is waited for. Six installs, two checks of
# the app, the look at a signature and the uninstall must fit in the CI
# step's time (a test adds them up)
INSTALL_SECONDS = 120
SELF_CHECK_SECONDS = 60
SIGNATURE_SECONDS = 60
UNINSTALL_SECONDS = 60
# The longest a stopped Setup is waited on, and the stop itself
STOP_SECONDS = 30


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


def contents(root: Path) -> dict[str, bytes]:
    """What the program in *root* is: a digest of the executable and of each
    file of the program folder, by its path from *root*."""
    names = {f"{PROGRAM_FOLDER}/{name}" for name in _files(root / PROGRAM_FOLDER)}
    if (root / APP_EXE).is_file():
        names.add(APP_EXE)
    return {name: hashlib.sha256((root / name).read_bytes()).digest() for name in names}


def make_older(target: Path) -> None:
    """Make the install in *target* another version than the bundle, one
    that still runs: see OLDER."""
    for name in contents(target):
        if name == APP_EXE or name.endswith(OLDER):
            with open(target / name, "ab") as file:
                file.write(b"\n")


def cut_off(target: Path, bundle: Path) -> None:
    """Leave *target* as an update that was ended half-way does: the old
    program set aside, and the executable and half of the new program's
    files copied."""
    before = target / BEFORE
    before.mkdir()
    for name in (PROGRAM_FOLDER, APP_EXE):
        (target / name).rename(before / name)
    names = sorted(_files(bundle / PROGRAM_FOLDER))
    for name in (APP_EXE, *(f"{PROGRAM_FOLDER}/{name}" for name in names[:len(names) // 2])):
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bundle / name, target / name)


def finished_but_kept(target: Path) -> None:
    """Leave *target* as an update that was done does when it cannot rename
    the folder it set the version before it aside in: that version still
    in it, and the mark that the update was finished."""
    before = target / BEFORE
    for name in (PROGRAM_FOLDER, APP_EXE):
        if (target / name).is_dir():
            shutil.copytree(target / name, before / name)
        else:
            before.mkdir(exist_ok=True)
            shutil.copyfile(target / name, before / name)
    make_older(before)
    (before / FINISHED).write_bytes(b"")


def not_the_older(target: Path, older: dict[str, bytes]) -> str:
    """How the program in *target* differs from the version that was there,
    whose contents() are *older*; "" when it is that version, whole."""
    now = contents(target)
    wrong = [(_counted(len(names), rest), sorted(names)) for names, rest in (
        (older.keys() - now.keys(), "of that version is missing"),
        (now.keys() - older.keys(), "is there that that version does not have"),
        ({name for name in now.keys() & older.keys() if now[name] != older[name]},
         "is no longer that version's")) if names]
    if (target / BEFORE).exists():
        wrong.append((f"{BEFORE} is still there", []))
    return "; ".join(text + (": " + _some(names) if names else "") for text, names in wrong)


def _some(names: list[str], most: int = 5) -> str:
    """The first of *names*, and how many more there are."""
    more = f" and {len(names) - most} more" if len(names) > most else ""
    return ", ".join(names[:most]) + more


def _counted(count: int, rest: str) -> str:
    """'1 file of the bundle is missing', '3 files of the bundle are missing'."""
    if count == 1:
        return f"1 file {rest}"
    return f"{count} files" + f" {rest}".replace(" is ", " are ")


def stop_tree(pid: int) -> None:
    """Stop a process and every process it started."""
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True,
                   check=False, timeout=STOP_SECONDS)


def run_setup(command: list[str] | str, timeout: float = INSTALL_SECONDS) -> int:
    """Run Setup and return its status. One that does not end in *timeout*
    seconds is stopped together with the process it started for its own
    work (setup.tmp), which goes on when only setup.exe is stopped (issue
    #442), and TimeoutExpired is raised."""
    process = subprocess.Popen(command)
    try:
        return process.wait(timeout)
    except subprocess.TimeoutExpired:
        stop_tree(process.pid)
        process.wait(STOP_SECONDS)
        raise


def run_installer(setup: Path, target: Path, log: Path) -> int:
    """Install into *target* with no window, wait for it, and return
    Setup's status: 0 when it installed."""
    return run_setup([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                      "/NOCLOSEAPPLICATIONS", f"/DIR={target}", f"/LOG={log}"])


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


def signature_faults(file: Path) -> list[str]:
    """What is wrong with the signature of *file*, as a line; none when it is
    the publisher's, good and time stamped, as scripts/check_signatures.ps1
    asks of every file of a release."""
    done = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", str(SIGNATURES),
                           str(file)], capture_output=True, text=True, timeout=SIGNATURE_SECONDS,
                          check=False)
    if done.returncode == 0:
        return []
    return [f"the {file.name} the installs left is not signed as a release's files are:\n"
            + (done.stdout.strip() or done.stderr.strip())]


def uninstall(target: Path) -> int:
    """Take the install out again, if the installer got far enough to
    leave its uninstaller, and return the uninstaller's status: 0 when it
    did its work, or when there was none to run. The uninstall's record is
    gone when its process returns (measured: 1.2 s).

    The status is the only thing here that says whether the uninstaller a
    release leaves can run at all, and a signed one needs a second file
    beside it for its texts (SignedUninstaller in installer/esolog-gui.iss).
    Up to 0.88.0 it was thrown away, so a release whose uninstaller could
    not start passed this check (the review of pull request #689)."""
    uninstaller = target / UNINSTALLER
    if not uninstaller.is_file():
        return 0
    return subprocess.run([str(uninstaller), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                          check=False, timeout=UNINSTALL_SECONDS).returncode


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
    """Run the five installs of *setup* into a folder of *work* (see the
    module) and return what is wrong, each as a line; none when each left
    what it should."""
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

    # 2. An update that fails, after one that was done but kept the version
    # before it
    new = contents(target)
    finished_but_kept(target)
    with held(target / HELD_LAST):
        status = install(setup, target, work / "install-2.log")
    if status == 0:
        return [(f"install 2 did not fail with {HELD_LAST} held open, so an update that fails "
                 "was not tried")]
    wrong = not_the_older(target, new)
    if wrong:
        return [("an update that failed, after one that was done but kept the version before "
                 f"it, did not leave the version that was there: {wrong}")]
    make_older(target)
    older = contents(target)

    at_the_end = 0  # Setup's status when the last file cannot be written

    # 3 to 5. Updates that fail: before the copy, at its end, and at the end
    # of one that follows an update ended half-way
    for number, name, what in ((3, HELD, "an update that could not start"),
                               (4, HELD_LAST, "an update that failed"),
                               (5, HELD_LAST, "an update that failed, after one cut off,")):
        if number == 5:
            cut_off(target, bundle)
        with held(target / name):
            status = install(setup, target, work / f"install-{number}.log")
        if status == 0:
            return [(f"install {number} did not fail with {name} held open, so an update that "
                     "fails was not tried")]
        wrong = not_the_older(target, older)
        if wrong:
            return [f"{what} did not leave the older version: {wrong}"]
        if number == 5 and status != at_the_end:
            return [(f"an update after one cut off ended with status {status}, where the same "
                     f"update without it ended with {at_the_end}: it did not get as far")]
        if number == 4:
            at_the_end = status
            status, report = self_check(exe)
            if status != 0:
                return [("after an update that failed the app fails its own check with status "
                         f"{status}:\n{report}")]

    # 6. An update, over an older version's leftovers
    for name in PLANTED:
        planted = target / name
        planted.parent.mkdir(parents=True, exist_ok=True)
        planted.write_text("left by an older version\n", encoding="utf-8")
    (target / KEPT).write_text("not the installer's\n", encoding="utf-8")
    status = install(setup, target, work / "install-6.log")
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
    now, new = contents(target), contents(bundle)
    stale = sorted(name for name in now.keys() & new.keys() if now[name] != new[name])
    if stale:
        problems.append(f"after the update {_counted(len(stale), 'is not the new version')}'s: "
                        + _some(stale))
    beside = sorted(path.name for path in target.iterdir() if path.name.startswith((BEFORE, DONE)))
    if beside:
        problems.append("the update left the older version beside the new one: " + ", ".join(beside))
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
    args = list(sys.argv[1:] if argv is None else argv)
    signed = "--signed" in args
    if signed:
        args.remove("--signed")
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
            if signed and not problems:
                problems = signature_faults(work / "app" / UNINSTALLER)
        except subprocess.TimeoutExpired as late:
            problems = [f"{Path(late.cmd[0]).name} did not end within {late.timeout:.0f} seconds"]
        if problems:
            print(_log_ends(work))
    finally:
        left = uninstall(work / "app")
        shutil.rmtree(work, ignore_errors=True)
    if left:
        problems = [*problems, f"the uninstaller ended with status {left}, not 0"]
    for problem in problems:
        print(f"FAILED {problem}")
    if problems:
        return 1
    print(f"ok     an update leaves the {len(_files(bundle / PROGRAM_FOLDER)):,} files of the "
          f"bundle's {PROGRAM_FOLDER} folder and no other, keeps a file beside the program, "
          "and an update that fails leaves the older version, whole; the app passes its own "
          "check after both" + (f"; the {UNINSTALLER} they leave is signed" if signed else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
