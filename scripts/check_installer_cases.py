#!/usr/bin/env python3
"""Run the installer's script on the folders an update can meet, with a
small installer built from it under another AppId, and fail when one is
left as anything but one version, whole (issue #442).

usage: check_installer_cases.py [ISCC.exe] [-k WORDS]

-k runs only the cases whose names hold WORDS.

Design: The cases of an update that the check of the built installer does
not reach.

scripts/check_installer_update.py runs the installer CI builds, under the
app's own AppId and against the whole bundle, six times. That is the proof
that the installer CI ships does what it should, but six installs of a
bundle of 2,600 files take a few minutes, and some cases cannot be made
with it at all: a program left running from the folder, Setup killed or
cancelled half-way, the folder a link. Those were tried by hand when
issue #441 was fixed, and nothing ran them again when the script changed.

This check runs them. It compiles a variant of installer/esolog-gui.iss
(variant_script): its [Code] and its [Files] as they are, but under another
AppId and name, with no shortcuts, tasks, registry entries or launch, no
compression, and with two bundles it writes itself in place of the app's
(write_bundles). The two versions differ in every file but the
executable's size, each has a file the other lacks, and both carry a copy
of Windows' ping.exe, a program that can be left running from the folder.
A few hundred files of filler make a copy last long enough to be stopped
half-way. Each case installs into a new scratch folder and compares what
is there with each version (which_version); the uninstall and the folder
are removed afterwards whatever happened.

Because the AppId is not the app's, the check runs on a machine where the
app is installed, and leaves it as it was: it refuses to start when an
install under its own AppId is already there, which would be a run of it
that did not end.

The cases, each a function of this module whose name starts with case_:

- the folder named another way: with a slash at its end, with forward
  slashes, in another case, by its short name, and through ``..``;
- a link in the program's folder to a folder elsewhere, whose files must be
  left alone; and the program's folder itself a link;
- read-only files in the old program, in an update that works and in one
  that fails;
- a program running from the folder through an update, a second update,
  and a third once it has ended;
- a file of the program set aside held open while Setup would move it
  back, after an update that was cut off, and while Setup would move an
  update marked finished out of the way: Setup must stop with nothing
  deleted;
- a first install beside a folder named like the ones an update leaves;
- Setup killed in the copy, then run again so that it works, or so that it
  fails;
- Setup cancelled in the copy, by its window and its question, as a player
  would.

A Setup that does not end is stopped with the process it starts for its
work (check_installer_update.run_setup), which a timeout of its own would
leave running.

The whole run fits in its CI step. On this machine, under heavy load from
other work, the 17 cases took about 13 minutes. No case starts once
BUDGET_SECONDS have passed, and no Setup is given longer than what is left
of them, so a slow runner or a Setup that hangs ends the run with the
cases not run named, not with the step killed and nothing printed. What
can still run past the budget is TAIL_SECONDS at most: one Setup stopped,
a cancelled one waited on, the running program's end, a link made and the
uninstall.

Setup's command line is written by hand (Cases.install), not by
subprocess, which doubles a backslash before a closing quote: Inno reads
backslashes as they are, so a folder with a slash at its end would reach
Setup with two.
"""

import contextlib
import ctypes
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "installer" / "esolog-gui.iss"


def _load_update_check():
    path = Path(__file__).resolve().parent / "check_installer_update.py"
    spec = importlib.util.spec_from_file_location("check_installer_update", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


update = _load_update_check()

# Not the app's: so that the check runs where the app is installed
APP_ID = "{5B0C9E1A-63D7-4B52-A7F4-2C8E9D10B3A6}"
APP_NAME = "ESO Log Tail installer cases"
VERSIONS = ("v1", "v2")
# The files of both versions, as (path, text); ONLY[version] is in that one
COMMON = ("_internal/CHANGELOG.md", "_internal/a.txt", "_internal/sub/b.txt",
          "_internal/z.txt")
ONLY = {"v1": "_internal/only-v1.dll", "v2": "_internal/only-v2.json"}
# A program that can be left running from the folder
RUNNER = "_internal/runner.exe"
PING = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "PING.EXE"
# Enough to stop a copy half-way: Setup copies a few hundred to a few
# thousand of these a second
FILLER = 2000
FILLER_BYTES = 16 * 1024
INSTALL_SECONDS = 120
# No case starts after this, and no Setup is given longer than what is left
BUDGET_SECONDS = 20 * 60
# What can run past the budget: a Setup stopped and waited on, a stopped or
# cancelled one waited on, the running program's end, a link made, the uninstall
TAIL_SECONDS = 5 * 60


def variant_script(text: str, bundle: Path, readme: Path, version: str) -> str:
    """The installer's script with this check's AppId and name, *bundle*
    for the app's files and *readme* for its README, with no shortcuts,
    tasks, registry entries or launch, and no compression."""
    replaced = [
        (r"(?m)^AppId=\{\{[^}\s]+\}$", "AppId={" + APP_ID),
        (r'(?m)^#define AppName ".*"$', f'#define AppName "{APP_NAME}"'),
        (r"(?m)^DefaultDirName=.*$", "DefaultDirName={autopf}\\" + APP_NAME),
        (r"(?m)^SetupIconFile=.*\n", ""),
        (r"(?m)^OutputDir=.*$", "OutputDir=."),
        (r"(?m)^OutputBaseFilename=.*$", f"OutputBaseFilename=setup-{version}"),
        (r"(?m)^Compression=.*$", "Compression=none"),
        (r"(?m)^SolidCompression=.*\n", ""),
        (r'Source: "\.\.\\dist\\esolog-gui\\\*"', f'Source: "{bundle}\\*"'),
        (r'Source: "\.\.\\README\.md"', f'Source: "{readme}"'),
    ]
    for pattern, new in replaced:
        text, count = re.subn(pattern, lambda _match, new=new: new, text)
        if count != 1:
            raise ValueError(f"the installer's script has no single line for {pattern}")
    for section in ("Tasks", "Icons", "Registry", "Run"):
        text = re.sub(rf"(?ms)^\[{section}\]\n.*?(?=^\[|\Z)", "", text)
    return text


def write_bundles(root: Path) -> dict[str, Path]:
    """Two versions of a small bundle under *root*, and a README."""
    bundles = {}
    for version in VERSIONS:
        bundle = root / "bundles" / version
        for name in (update.APP_EXE, *COMMON, ONLY[version]):
            path = bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{version} {name}\n", encoding="utf-8")
        filler = bundle / "_internal" / "filler"
        filler.mkdir()
        for number in range(FILLER):
            (filler / f"{number:04}.bin").write_bytes(
                version.encode() * (FILLER_BYTES // len(version)))
        shutil.copyfile(PING, bundle / RUNNER)
        bundles[version] = bundle
    (root / "README.md").write_text("the README\n", encoding="utf-8")
    return bundles


def compile_installers(iscc: Path, root: Path, bundles: dict[str, Path]) -> dict[str, Path]:
    text = SCRIPT.read_text(encoding="utf-8").replace("\r\n", "\n")
    setups = {}
    for version, bundle in bundles.items():
        script = root / f"cases-{version}.iss"
        script.write_text(variant_script(text, bundle, root / "README.md", version),
                          encoding="utf-8")
        # A number: the script gives it to VersionInfoVersion as well, which
        # takes nothing else
        number = version.removeprefix("v")
        subprocess.run([str(iscc), "/Q", f"/DAppVersion={number}", str(script)], check=True,
                       timeout=300)
        setups[version] = root / f"setup-{version}.exe"
    return setups


def _digests(root: Path) -> dict[str, bytes]:
    """What the program in *root* is, outside the folders an update keeps
    an older version in: a digest of each file by its path from *root*."""
    found = {}
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if not path.is_file() or name.startswith((update.BEFORE, update.DONE, "README")):
            continue
        if path.parent == root and name.startswith(("unins", "is-")):
            continue  # Setup's own files beside the program
        with contextlib.suppress(OSError):  # a file the case holds open
            found[name] = hashlib.sha256(path.read_bytes()).digest()
    return found


def which_version(root: Path, bundles: dict[str, Path]) -> str:
    """The version the program in *root* is, whole, or what it is instead."""
    there = _digests(root)
    for version, bundle in bundles.items():
        if there == _digests(bundle):
            return version
    old, new = _digests(bundles["v1"]), _digests(bundles["v2"])
    return (f"neither version: {sum(there.get(name) == digest for name, digest in old.items())} "
            f"of v1's {len(old)} files and "
            f"{sum(there.get(name) == digest for name, digest in new.items())} of v2's {len(new)}")


def leftovers(root: Path) -> list[str]:
    """The folders an update keeps an older version in, still there."""
    return sorted(path.name for path in root.iterdir()
                  if path.name.startswith((update.BEFORE, update.DONE)))


def files_in(folder: Path) -> int:
    """How many entries *folder* holds while Setup works on it: 0 when it
    is not there.

    Design: The count of a folder Setup is moving.

    The poll that stops Setup half-way (Cases._stopped_half_way) counts the
    filler while Setup sets the old program aside, which moves the old
    ``_internal``, filler and all, into another folder. A look that asked
    whether the folder was there and then listed it could find it there and
    have it moved before the listing: the v0.72.1 tag's first run failed
    that way, with FileNotFoundError in "setup cancelled" (issue #524).
    Counting in one call that reads a folder gone or being moved as empty
    leaves the poll to look again 5 ms later, as it does for any count out
    of its range.
    """
    try:
        return sum(1 for _ in folder.iterdir())
    except OSError:
        return 0


def _children(pid: int) -> list[int]:
    """The processes *pid* started, from a snapshot of the processes, which
    takes milliseconds: PowerShell took a second or more, long enough for a
    Setup to finish the copy the cancel case stops it in."""
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
    kernel = ctypes.windll.kernel32
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snapshot = kernel.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if snapshot in (None, wintypes.HANDLE(-1).value):
        raise OSError("no snapshot of the processes")
    found, entry = [], Entry()
    entry.dwSize = ctypes.sizeof(Entry)
    try:
        more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            if entry.th32ParentProcessID == pid:
                found.append(entry.th32ProcessID)
            more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    return found


class Cases:
    """Each case_ method installs into a folder of its own and returns what
    is wrong, or an empty list."""

    def __init__(self, setups: dict[str, Path], bundles: dict[str, Path], work: Path,
                 deadline: float = float("inf")):
        self.setups, self.bundles, self.work = setups, bundles, work
        self.deadline = deadline
        self.folder = None

    def left(self, most: float) -> float:
        """*most* seconds, or what is left before the deadline if less."""
        return max(1.0, min(most, self.deadline - time.monotonic()))

    def install(self, version: str, folder=None, log="install", *switches, timeout=INSTALL_SECONDS):
        """Setup's status for a silent install of *version*."""
        target = self.folder if folder is None else folder
        command = [str(self.setups[version]), "/VERYSILENT", "/SUPPRESSMSGBOXES",
                   "/NORESTART", "/NOCLOSEAPPLICATIONS", f"/DIR={target}",
                   f"/LOG={self.work / (log + '.log')}", *switches]
        line = " ".join(f'"{part}"' if " " in part else part for part in command)
        return update.run_setup(line, self.left(timeout))

    def installed(self, version="v1") -> None:
        """A first install of *version* into the case's folder."""
        status = self.install(version, log="first")
        if status != 0 or which_version(self.folder, self.bundles) != version:
            raise AssertionError(f"the first install of {version} did not work: status {status}")

    def plant_leftovers(self) -> None:
        for name in ("_internal/old.dll", "_internal/gone/deeper/old.json"):
            path = self.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("left by an older version\n", encoding="utf-8")

    def expect(self, status, wanted_status, version) -> list[str]:
        wrong = []
        if status != wanted_status:
            wrong.append(f"Setup ended with status {status}")
        now = which_version(self.folder, self.bundles)
        if now != version:
            wrong.append(f"the program is {now}, not {version}")
        if leftovers(self.folder):
            wrong.append("left " + ", ".join(leftovers(self.folder)))
        return wrong

    # The folder named another way

    def _named(self, spelling) -> list[str]:
        self.installed()
        self.plant_leftovers()
        return self.expect(self.install("v2", spelling(self.folder)), 0, "v2")

    def case_folder_with_a_slash_at_its_end(self):
        return self._named(lambda folder: str(folder) + "\\")

    def case_folder_with_forward_slashes(self):
        return self._named(lambda folder: folder.as_posix())

    def case_folder_in_another_case(self):
        return self._named(lambda folder: str(folder).upper())

    def case_folder_by_its_short_name(self):
        def short(folder):
            buffer = ctypes.create_unicode_buffer(1000)
            size = ctypes.windll.kernel32.GetShortPathNameW(str(folder), buffer, 1000)
            if not size or buffer.value.lower() == str(folder).lower():
                raise AssertionError("the folder has no short name on this drive, so the case "
                                     "was not made")
            return buffer.value
        return self._named(short)

    def case_folder_through_dot_dot(self):
        return self._named(lambda folder: str(folder / "_internal" / ".."))

    # Links

    def _junction(self, link: Path, target: Path) -> None:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True,
                       capture_output=True, timeout=60)

    def case_a_link_in_the_program_folder(self):
        self.installed()
        outside = self.work / "outside"
        outside.mkdir()
        (outside / "theirs.txt").write_text("not the app's\n", encoding="utf-8")
        self._junction(self.folder / "_internal" / "link", outside)
        wrong = self.expect(self.install("v2"), 0, "v2")
        if not (outside / "theirs.txt").is_file():
            wrong.append("the file the link pointed at is gone")
        return wrong

    def _folder_a_link(self, held):
        self.installed()
        outside = self.work / "outside"
        shutil.move(str(self.folder / "_internal"), str(outside))
        self._junction(self.folder / "_internal", outside)
        before = _digests(outside)
        with update.held_open(self.folder / "README.md") if held else contextlib.nullcontext():
            status = self.install("v2")
        wrong = self.expect(status, 5 if held else 0, "v1" if held else "v2")
        if _digests(outside) != before:
            wrong.append("what the program folder's link pointed at was changed")
        return wrong

    def case_the_program_folder_a_link(self):
        return self._folder_a_link(held=False)

    def case_the_program_folder_a_link_and_the_update_fails(self):
        return self._folder_a_link(held=True)

    # Read-only files

    def case_read_only_files(self):
        self.installed()
        self.plant_leftovers()
        for name in ("_internal/z.txt", "_internal/old.dll"):
            (self.folder / name).chmod(0o444)
        return self.expect(self.install("v2"), 0, "v2")

    def case_read_only_files_and_the_update_fails(self):
        self.installed()
        (self.folder / "_internal" / "z.txt").chmod(0o444)
        with update.held_open(self.folder / "README.md"):
            status = self.install("v2")
        return self.expect(status, 5, "v1")

    # A program running from the folder

    def case_a_program_running_from_the_folder(self):
        self.installed()
        runner = subprocess.Popen([str(self.folder / RUNNER), "-n", "600", "127.0.0.1"],
                                  stdout=subprocess.DEVNULL, creationflags=0x08000000)
        try:
            wrong = []
            status = self.install("v2", log="update")
            now = which_version(self.folder, self.bundles)
            if status != 0 or now != "v2":
                wrong.append(f"the update while it ran: status {status}, the program {now}")
            status = self.install("v1", log="second")
            now = which_version(self.folder, self.bundles)
            if status != 0 or now != "v1":
                wrong.append(f"a second update while it ran: status {status}, the program {now}")
            with update.held_open(self.folder / "README.md"):
                status = self.install("v2", log="failing")
            now = which_version(self.folder, self.bundles)
            if status == 0 or now != "v1":
                wrong.append(f"an update that failed while it ran: status {status}, the program "
                             f"{now}")
        finally:
            runner.kill()
            runner.wait(30)
        return wrong + self.expect(self.install("v2", log="after"), 0, "v2")

    # Held open while Setup would move the program set aside

    def _set_aside(self, finished: bool) -> Path:
        """The folder as an update leaves it: cut off half-way in the copy,
        or done but not able to rename the folder it set v1 aside in."""
        before = self.folder / update.BEFORE
        before.mkdir()
        if finished:
            for name in ("_internal", update.APP_EXE):
                source = self.bundles["v1"] / name
                if source.is_dir():
                    shutil.copytree(source, before / name)
                else:
                    shutil.copyfile(source, before / name)
            (before / update.FINISHED).write_bytes(b"")
        else:
            for name in ("_internal", update.APP_EXE):
                (self.folder / name).rename(before / name)
            for name in (update.APP_EXE, "_internal/a.txt", ONLY["v2"]):
                (self.folder / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.bundles["v2"] / name, self.folder / name)
        return before

    def case_held_while_an_update_cut_off_is_put_back(self):
        self.installed()
        before = self._set_aside(finished=False)
        here = _digests(self.folder)
        with update.held_open(before / "_internal" / "z.txt"):
            status = self.install("v2")
        there = _digests(before)  # with the held file, once it is let go
        wrong = []
        if status == 0:
            wrong.append("Setup went on")
        if _digests(self.folder) != here:
            wrong.append("what was in the program's place was changed")
        if there != _digests(self.bundles["v1"]):
            wrong.append("the program set aside was changed")
        return wrong + self.expect(self.install("v2", log="after"), 0, "v2")

    def case_held_while_a_finished_update_is_moved_away(self):
        self.installed("v2")
        before = self._set_aside(finished=True)
        with update.held_open(before / "_internal" / "a.txt"):
            status = self.install("v1")
        wrong = []
        if status == 0:
            wrong.append("Setup went on")
        if which_version(self.folder, self.bundles) != "v2":
            wrong.append("the program is no longer v2")
        if not (before / update.FINISHED).is_file():
            wrong.append("the folder marked finished was changed")
        return wrong + self.expect(self.install("v1", log="after"), 0, "v1")

    # A first install

    def case_a_first_install_beside_a_folder_named_as_an_update_names_them(self):
        theirs = self.folder / f"{update.DONE}7" / "theirs.txt"
        theirs.parent.mkdir(parents=True)
        theirs.write_text("not the app's\n", encoding="utf-8")
        status = self.install("v2")
        wrong = [] if status == 0 else [f"the install ended with status {status}"]
        if which_version(self.folder, self.bundles) != "v2":
            wrong.append("the program is not v2")
        if not theirs.is_file():
            wrong.append(f"{theirs.parent.name} was removed")
        return wrong

    # Setup stopped half-way

    def _stopped_half_way(self, how: str) -> int:
        """Start an update to v2 and, when it has copied part of the
        program, kill it or cancel it as a player would. Its status."""
        command = [str(self.setups["v2"]), "/SUPPRESSMSGBOXES", "/NORESTART",
                   "/NOCLOSEAPPLICATIONS", f"/DIR={self.folder}",
                   f"/LOG={self.work / (how + '.log')}",
                   "/SILENT" if how == "cancel" else "/VERYSILENT"]
        process = subprocess.Popen(command)
        try:
            ends = time.monotonic() + self.left(INSTALL_SECONDS)
            filler = self.folder / "_internal" / "filler"
            while process.poll() is None and time.monotonic() < ends:
                if (self.folder / update.BEFORE).is_dir() and \
                        FILLER // 10 < files_in(filler) < FILLER // 2:
                    break
                time.sleep(0.005)
            if process.poll() is not None:
                raise AssertionError(f"Setup ended with status {process.returncode} before it "
                                     "could be stopped half-way")
            if how == "kill":
                update.stop_tree(process.pid)
            else:
                _cancel(process.pid, ends)
            return process.wait(update.STOP_SECONDS)
        finally:
            if process.poll() is None:
                update.stop_tree(process.pid)

    def case_setup_killed_then_run_again(self):
        self.installed()
        self._stopped_half_way("kill")
        return self.expect(self.install("v2", log="again"), 0, "v2")

    def case_setup_killed_then_a_run_that_fails(self):
        self.installed()
        self._stopped_half_way("kill")
        with update.held_open(self.folder / "README.md"):
            status = self.install("v2", log="again")
        return self.expect(status, 5, "v1")

    def case_setup_cancelled(self):
        self.installed()
        return self.expect(self._stopped_half_way("cancel"), 5, "v1")


def _cancel(pid: int, ends: float) -> None:
    """Close Setup's window, and answer Yes when it asks whether to exit."""
    from ctypes import wintypes
    user = ctypes.windll.user32
    found = []
    each = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def windows(pids):
        found.clear()

        def look(handle, _unused):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(handle, ctypes.byref(owner))
            if owner.value in pids:
                name = ctypes.create_unicode_buffer(64)
                user.GetClassNameW(handle, name, 64)
                found.append((handle, name.value))
            return True
        user.EnumWindows(each(look), 0)
        return list(found)
    pids = {pid, *_children(pid)}
    closed = False
    while time.monotonic() < ends:
        for handle, name in windows(pids):
            if name == "TWizardForm" and not closed:
                user.PostMessageW(handle, 0x0010, 0, 0)  # WM_CLOSE
                closed = True
            elif name == "#32770" and user.IsWindowVisible(handle):
                user.PostMessageW(handle, 0x0111, 6, 0)  # WM_COMMAND, IDYES
                return
        time.sleep(0.05)
    raise AssertionError("Setup did not ask whether to exit")


def find_iscc() -> Path | None:
    """Inno Setup's compiler: on PATH, as on CI, or where its installer
    puts it."""
    found = shutil.which("iscc")
    if found:
        return Path(found)
    for root in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles(x86)", ""),
                 os.environ.get("ProgramFiles", "")):
        candidate = Path(root) / ("Programs" if root.endswith("Local") else "") / \
            "Inno Setup 6" / "ISCC.exe"
        if root and candidate.is_file():
            return candidate
    return None


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    only = ""
    if "-k" in args:
        at = args.index("-k")
        only = " ".join(args[at + 1:at + 2]).replace(" ", "_")
        del args[at:at + 2]
    iscc = Path(args[0]) if args else find_iscc()
    if iscc is None or not iscc.is_file():
        print("Inno Setup's compiler (ISCC.exe) was not found: give its path.", file=sys.stderr)
        return 2
    if update.installed_where(APP_ID):
        print(f"An install under this check's AppId {APP_ID} is already there, from a run that "
              "did not end: uninstall it first.", file=sys.stderr)
        return 2
    deadline = time.monotonic() + BUDGET_SECONDS
    root = Path(tempfile.mkdtemp(prefix="esolog-installer-cases-"))
    failed = 0
    try:
        bundles = write_bundles(root)
        setups = compile_installers(iscc, root, bundles)
        names = [name for name in dir(Cases) if name.startswith("case_") and only in name]
        for at, name in enumerate(names):
            if time.monotonic() >= deadline:
                late = [late.removeprefix("case_").replace("_", " ") for late in names[at:]]
                failed += len(late)
                print(f"NOT RUN, past the budget of {BUDGET_SECONDS // 60} minutes: "
                      + "; ".join(late), flush=True)
                break
            work = root / name
            work.mkdir()
            cases = Cases(setups, bundles, work, deadline)
            cases.folder = work / "The App"
            started = time.monotonic()
            wrong = []
            try:
                wrong = getattr(cases, name)()
            except Exception as error:  # noqa: BLE001 - one case's fault is reported, the rest run
                wrong = [f"{type(error).__name__}: {error}"]
            finally:
                try:
                    update.uninstall(cases.folder)
                except Exception as error:  # noqa: BLE001 - the case's own result is kept
                    wrong.append(f"the uninstall: {type(error).__name__}: {error}")
                for path in work.rglob("*"):
                    with contextlib.suppress(OSError):
                        path.chmod(0o666)
            seconds = time.monotonic() - started
            label = name.removeprefix("case_").replace("_", " ")
            if wrong:
                failed += 1
                print(f"FAILED {label} ({seconds:.0f} s): " + "; ".join(wrong), flush=True)
                for log in sorted(work.glob("*.log")):
                    text = log.read_text(encoding="utf-8-sig", errors="replace").splitlines()
                    print(f"--- the end of {log.name}\n" + "\n".join(text[-25:]))
            else:
                print(f"ok     {label} ({seconds:.0f} s)", flush=True)
        if update.installed_where(APP_ID):
            failed += 1
            print(f"FAILED an install under {APP_ID} is still there after the cases")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(f"{len(names) - failed} of {len(names)} cases left one version, whole")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
