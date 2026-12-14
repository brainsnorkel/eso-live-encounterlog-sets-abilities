#!/usr/bin/env python3
"""Install the built Windows installer twice, and fail when the second
install leaves a file the new version does not ship (issue #390).

usage: check_installer_update.py dist/esolog-tail-windows-setup-<version>.exe dist/esolog-gui

Design: An update leaves only the files the new version ships.

An installer made by Inno Setup copies its files into the app's folder and
removes none that is already there, so a file a later version stops
shipping stays for good. Every update of the app is such a copy over the
version before it. Measured on 2026-12-14 on the maintainer's machine,
which has had the app since October and was updated that day: 20 of the
program folder's 2,280 files (40.5 MB) were written by October's installs
and are not in the version installed. Among them the DLLs of two older
Pythons and of OpenSSL, eight Qt libraries the build has stopped shipping
and six plugins of the Qt of that time. A leftover is not dead weight
only: Qt loads the plugins it finds in its folders whichever version put
them there, so an old plugin stays part of the app and never gets that
Qt's later fixes.

The fix is one entry in the installer's script (installer/esolog-gui.iss):
``[InstallDelete]`` removes ``{app}\\_internal`` before the files are
copied. PyInstaller puts every file of the program but the executable in
that folder, the script copies nothing else into it, and the app writes
nothing there (its settings, logs and pictures are in the user's own
folders), so the folder holds the installer's files and no one else's.
The executable beside it is replaced by name, and a file a player put
beside it stays. The delete runs as the first step of the install, after
Setup has closed the running app.

This check is what keeps it true. It installs the built installer into a
new folder, puts three files where an older version might have left them
(PLANTED: one beside the program's DLLs, one among Qt's picture readers,
one in a folder of its own) and one beside the executable (KEPT), installs
again over it as an update does, and then:

- the program folder must hold exactly the bundle's files (dist/esolog-gui),
  by path: no file more, and none missing;
- the file beside the executable must still be there;
- the installed app must pass its own check (src/self_check.py), which
  reads every table and asks Qt which picture formats it reads.

A first install that already differs from the bundle stops the check: the
comparison after the update would then say nothing about the update.

CI runs it on the installer of every build, where no version of the app is
installed. The install is a real one under the app's own AppId, and Setup
keeps one install per AppId for an account: on a machine that has the app,
the check would move that install into its scratch folder. So it looks the
AppId up first and refuses to run where the app is installed. Afterwards
it uninstalls and removes its folder.

Measured on 2026-12-14 with Inno Setup 6 on an installer compiled from a
copy of the script under another AppId: without the entry the three
planted files were still there after the second install; with it the
program folder was the bundle's 2,216 files, path for path, and the file
beside the executable was kept. Each pair of installs took 17 seconds.
"""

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

# Put into the first install as an older version's leftovers
PLANTED = (
    "_internal/left-by-an-older-version.dll",
    "_internal/PySide6/plugins/imageformats/qolder.dll",
    "_internal/a-folder-no-longer-shipped/table.json",
)
# Put beside the executable: not the installer's file, so not its to remove
KEPT = "a-file-of-the-players.txt"

UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{}_is1"
SELF_CHECK_VARIABLE = "ESOLOG_TAIL_SELF_CHECK"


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


def run_installer(setup: Path, target: Path, log: Path) -> None:
    """Install into *target* with no window, and wait for it."""
    subprocess.run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                    f"/DIR={target}", f"/LOG={log}"], check=True, timeout=900)


def run_self_check(exe: Path) -> tuple[int, str]:
    """(status, report) of the installed app's own check, started outside
    the checkout as CI starts the bundle's."""
    done = subprocess.run([str(exe)], env={**os.environ, SELF_CHECK_VARIABLE: "1"},
                          cwd=exe.parent.parent, capture_output=True, text=True, timeout=300,
                          check=False)
    return done.returncode, (done.stdout + done.stderr).strip()


def uninstall(target: Path) -> None:
    """Take the install out again, if the installer got far enough to
    leave its uninstaller."""
    uninstaller = target / "unins000.exe"
    if uninstaller.is_file():
        subprocess.run([str(uninstaller), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                       check=False, timeout=300)


def check(setup: Path, bundle: Path, work: Path,
          install=run_installer, self_check=run_self_check) -> list[str]:
    """Install *setup* into a folder of *work*, plant the leftovers, install
    again, and return what is wrong, each as a line; none when the update
    left the bundle's files and nothing else (see the module)."""
    target = work / "app"
    work.mkdir(parents=True, exist_ok=True)
    install(setup, target, work / "install-1.log")
    extra, missing = differences(target, bundle)
    if extra or missing or not (target / APP_EXE).is_file():
        return ["the first install is not the bundle, so the update was not tried: "
                + ", ".join([*extra, *missing] or [APP_EXE])]
    for name in PLANTED:
        planted = target / name
        planted.parent.mkdir(parents=True, exist_ok=True)
        planted.write_text("left by an older version\n", encoding="utf-8")
    (target / KEPT).write_text("not the installer's\n", encoding="utf-8")

    install(setup, target, work / "install-2.log")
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
        status, report = self_check(target / APP_EXE)
        if status != 0:
            problems.append(f"the updated app failed its own check with status {status}:\n{report}")
    return problems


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
    work = Path(tempfile.mkdtemp(prefix="esolog-installer-check-"))
    try:
        problems = check(setup, bundle, work)
    finally:
        uninstall(work / "app")
        shutil.rmtree(work, ignore_errors=True)
    for problem in problems:
        print(f"FAILED {problem}")
    if problems:
        return 1
    print(f"ok     an update leaves the {len(_files(bundle / PROGRAM_FOLDER)):,} files of the "
          f"bundle's {PROGRAM_FOLDER} folder and no other, keeps a file beside the program, "
          "and the updated app passes its own check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
