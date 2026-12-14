#!/usr/bin/env python3
"""An update leaves only the files the new version ships (issue #390): the
installer's script removes an older version's leftovers once the new files
are copied, and scripts/check_installer_update.py, which CI runs on the
built installer, fails an installer that leaves a file behind, loses one,
removes what is not its own, or leaves no program when an update fails."""

import contextlib
import importlib.util
import io
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import esolog_gui

REPO = Path(__file__).resolve().parents[2]
ISS = REPO / "installer" / "esolog-gui.iss"
APP_ID = "{7E2C4A9B-1D3F-4E8A-9C5B-6F0A2B8D4E71}"


def _load(name: str):
    path = REPO / "scripts" / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


update = _load("check_installer_update.py")


def _sections(text: str) -> dict:
    """The script's lines by section, comments and blank lines dropped."""
    sections, name = {}, None
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            name = line.strip("[]")
            sections.setdefault(name, [])
        elif name:
            sections[name].append(line)
    return sections


def _copy(target: Path, bundle: Path) -> None:
    shutil.copytree(bundle, target, dirs_exist_ok=True)
    (target / "unins000.exe").write_bytes(b"uninstaller")


def _leftovers(target: Path, bundle: Path) -> list:
    folder = target / update.PROGRAM_FOLDER
    return [path for path in folder.rglob("*") if path.is_file()
            and not (bundle / path.relative_to(target)).is_file()]


# Installers as functions of (the folder, the bundle, whether a file of the
# program is held open): each returns Setup's status, 0 for done.

def _updates_well(target: Path, bundle: Path, held: bool) -> int:
    """This script's installer: a held file fails the copy and nothing is
    removed; an update removes the leftovers after the copy; a first
    install removes nothing."""
    if held:
        return 5
    update_of = (target / update.APP_EXE).is_file()
    _copy(target, bundle)
    if update_of:
        for path in _leftovers(target, bundle):
            path.unlink()
    return 0


def _only_copies(target: Path, bundle: Path, held: bool) -> int:
    """The installer before this change."""
    if held:
        return 5
    _copy(target, bundle)
    return 0


def _deletes_first(target: Path, bundle: Path, held: bool) -> int:
    """An [InstallDelete] entry: the folder goes before the copy, and a
    copy that fails is rolled back to nothing."""
    update_of = (target / update.APP_EXE).is_file()
    if update_of:
        shutil.rmtree(target / update.PROGRAM_FOLDER, ignore_errors=True)
    if held:
        return 5
    _copy(target, bundle)
    return 0


def _cleans_any_folder(target: Path, bundle: Path, held: bool) -> int:
    """Removes what it does not ship from a folder the app was never in."""
    if held:
        return 5
    _copy(target, bundle)
    for path in _leftovers(target, bundle):
        path.unlink()
    return 0


class TestTheInstallersScript(unittest.TestCase):

    def setUp(self):
        self.text = ISS.read_text(encoding="utf-8")
        self.sections = _sections(self.text)

    def test_nothing_is_deleted_before_the_copy(self):
        """An [InstallDelete] entry empties the folder first, and an update
        that then fails or is cancelled leaves no program at all."""
        self.assertNotIn("InstallDelete", self.sections)

    def test_each_file_of_the_bundle_is_noted_as_it_is_copied(self):
        bundle = [line for line in self.sections["Files"] if r"dist\esolog-gui\*" in line]
        self.assertEqual(len(bundle), 1)
        self.assertTrue(bundle[0].endswith("; BeforeInstall: NoteShipped"), bundle[0])
        into_app = [line for line in self.sections["Files"] if 'DestDir: "{app}"' in line]
        self.assertEqual(len(into_app), len(self.sections["Files"]))
        self.assertEqual(update.PROGRAM_FOLDER, "_internal")

    def test_the_leftovers_go_after_the_copy_and_only_in_an_update(self):
        lines = [line for line in self.sections["Code"] if not line.startswith("//")]
        code = " ".join(" ".join(lines).split())
        # Whether the app was in the folder is read before the copy
        self.assertIn("if CurStep = ssInstall then "
                      "WasThere := FileExists(ExpandConstant('{app}\\{#AppExe}'));", code)
        # and the leftovers go after it, in an update, from the program's
        # folder alone
        self.assertIn("if (CurStep = ssPostInstall) and WasThere and (Shipped <> nil) then "
                      "begin Folder := AddBackslash(ExpandConstant('{app}')) + '_internal';",
                      code)
        self.assertEqual(code.count("DeleteFile("), 1)
        self.assertEqual(code.count("RemoveDir("), 1)
        # Nothing goes unless every file noted for the folder was found
        # there under its noted name: the list describes the folder
        self.assertIn("Leftovers(Folder, False); "
                      "if (Met > 0) and (Met = ShippedIn(Folder)) then "
                      "begin Leftovers(Folder, True);", code)
        self.assertEqual(code.count("Leftovers(Folder, True)"), 1)
        # The files noted for the folder are counted by the start of their names
        self.assertIn("function ShippedIn(const Folder: String): Integer; "
                      "var I: Integer; Start: String; "
                      "begin Start := Uppercase(Folder) + '\\'; Result := 0; "
                      "for I := 0 to Shipped.Count - 1 do "
                      "if Copy(Shipped[I], 1, Length(Start)) = Start then Result := Result + 1; "
                      "end;", code)
        # A file goes only when the installer did not ship it
        self.assertIn("else if Shipped.IndexOf(Uppercase(Path)) >= 0 then Met := Met + 1 "
                      "else if Remove and DeleteFile(Path) then Removed := Removed + 1;", code)
        self.assertIn("Shipped.Add(Uppercase(ExpandConstant(CurrentFilename)));", code)
        # a link is not followed, and a folder goes only when this emptied it
        self.assertIn("else if Found.Attributes and FILE_ATTRIBUTE_REPARSE_POINT <> 0 then "
                      "else if Found.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0 then", code)
        self.assertIn("if Removed > Before then RemoveDir(Path);", code)

    def test_the_check_reads_the_scripts_own_app_id(self):
        self.assertEqual(update.app_id(self.text), APP_ID)
        with self.assertRaises(ValueError):
            update.app_id("[Setup]\nAppName=x\n")

    def test_the_check_knows_what_the_scripts_uninstall_removes(self):
        """The uninstaller deletes the autostart value, whoever wrote it."""
        registry = [line for line in self.sections["Registry"] if "uninsdeletevalue" in line]
        self.assertEqual(len(registry), 1)
        self.assertIn(f'Subkey: "{update.RUN_KEY}"', registry[0])
        self.assertIn(f'ValueName: "{update.RUN_VALUE}"', registry[0])

    def test_the_file_the_check_holds_open_is_one_the_bundle_always_has(self):
        """And not one Setup would close its holder for: Restart Manager
        looks at programs and libraries."""
        spec = (REPO / "esolog-tail.spec").read_text(encoding="utf-8")
        self.assertEqual(update.HELD, "_internal/CHANGELOG.md")
        self.assertIn("('CHANGELOG.md', '.')", spec)

    def test_ci_checks_the_built_installer(self):
        workflow = (REPO / ".github" / "workflows" / "build-installers.yml").read_text(encoding="utf-8")
        compiled = workflow.index("iscc /DAppVersion=")
        checked = workflow.index("python scripts/check_installer_update.py ")
        self.assertLess(compiled, checked)
        self.assertLess(checked, workflow.index("build-linux:"))
        step = workflow[checked:workflow.index("\n", checked)].strip()
        # The installer the job uploads, and the bundle it was made from
        version = "${{ steps.version.outputs.VERSION }}"
        self.assertIn(f"path: dist/esolog-tail-windows-setup-{version}.exe", workflow)
        self.assertEqual(step, "python scripts/check_installer_update.py "
                               f"dist\\esolog-tail-windows-setup-{version}.exe dist\\esolog-gui")

    def test_the_checks_own_waits_end_before_the_ci_steps(self):
        """So that a Setup that hangs is stopped by the check, which then
        uninstalls, and not by the job."""
        workflow = (REPO / ".github" / "workflows" / "build-installers.yml").read_text(encoding="utf-8")
        step = workflow[workflow.index("- name: Check an update leaves only"):
                        workflow.index("python scripts/check_installer_update.py ")]
        minutes = int(re.search(r"timeout-minutes: (\d+)", step).group(1))
        longest = (3 * update.INSTALL_SECONDS + 2 * update.SELF_CHECK_SECONDS
                   + update.UNINSTALL_SECONDS)
        self.assertLess(longest, minutes * 60)


class CheckCase(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.bundle = self.tmp / "bundle"
        for name in ("esolog-gui.exe", "_internal/python314.dll", "_internal/CHANGELOG.md",
                     "_internal/PySide6/plugins/imageformats/qjpeg.dll",
                     "_internal/data/sets/offense.json"):
            path = self.bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
        self.checked = []
        self.held = []
        self.installs = []

    def _check(self, installer, statuses=(0, 0), answer=None):
        """The problems the check finds with *installer*, one of the
        functions above or one of a test's own; *statuses* are what the
        app's own check answers, in turn, or *answer* is asked with the
        executable each time."""
        holding = []
        answers = iter(statuses)

        @contextlib.contextmanager
        def held(path):
            self.held.append(path)
            holding.append(path)
            try:
                yield
            finally:
                holding.pop()

        def install(setup, target, log):
            self.installs.append((setup, target, log.name, bool(holding)))
            return installer(target, self.bundle, bool(holding))

        def self_check(exe):
            self.checked.append(exe)
            return (answer(exe) if answer else next(answers)), "the app's report"
        return update.check(Path("setup.exe"), self.bundle, self.tmp / "work",
                            install=install, self_check=self_check, held=held)


class TestTheCheck(CheckCase):

    def test_an_installer_that_cleans_after_the_copy_passes(self):
        self.assertEqual(self._check(_updates_well), [])
        target = self.tmp / "work" / "app"
        self.assertEqual(self.installs, [
            (Path("setup.exe"), target, "install-1.log", False),
            (Path("setup.exe"), target, "install-2.log", True),
            (Path("setup.exe"), target, "install-3.log", False)])
        self.assertEqual(self.held, [target / "_internal" / "CHANGELOG.md"])
        # The app's own check, after the update that failed and after the one that did not
        self.assertEqual(self.checked, [target / "esolog-gui.exe"] * 2)

    def test_an_installer_that_only_copies_leaves_the_old_files(self):
        problems = self._check(_only_copies)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the update left 3 files the bundle does not hold: ", problems[0])
        for name in update.PLANTED:
            self.assertIn(name, problems[0])
        self.assertEqual(len(update.PLANTED), 3)
        self.assertTrue(all(name.startswith("_internal/") for name in update.PLANTED))

    def test_an_installer_that_deletes_first_leaves_no_program_when_the_update_fails(self):
        problems = self._check(_deletes_first)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("an update that failed left the program without 4 files of the bundle: ",
                      problems[0])
        self.assertIn("_internal/python314.dll", problems[0])
        # The update that works is not tried on a broken program
        self.assertEqual(len(self.installs), 2)
        self.assertEqual(self.checked, [])

    def test_an_app_that_no_longer_runs_after_a_failed_update_fails(self):
        problems = self._check(_updates_well, statuses=(3,))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("after an update that failed the app fails its own check with status 3",
                      problems[0])
        self.assertIn("the app's report", problems[0])
        self.assertEqual(len(self.installs), 2)

    def test_the_app_is_asked_while_no_leftover_is_in_its_folder(self):
        """The built app fails its own check while an old picture reader is
        in its folder, and rightly (measured: 'holds
        imageformats/qolder.dll, which a build leaves out'). An update
        that fails removes nothing, so it is tried before the leftovers
        are put there."""
        def as_the_app(exe):
            return int(any((exe.parent / name).is_file() for name in update.PLANTED))
        self.assertEqual(self._check(_updates_well, answer=as_the_app), [])
        self.assertEqual(len(self.checked), 2)
        self.assertIn("_internal/PySide6/plugins/imageformats/qolder.dll", update.PLANTED)
        # and an installer that leaves them is still caught, by the files
        self.checked.clear()
        shutil.rmtree(self.tmp / "work")
        problems = self._check(_only_copies, answer=as_the_app)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the update left 3 files", problems[0])

    def test_an_install_that_does_not_fail_with_a_file_held_proves_nothing(self):
        def never_fails(target, bundle, _held):
            return _updates_well(target, bundle, False)
        problems = self._check(never_fails)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("did not fail with _internal/CHANGELOG.md held open", problems[0])
        self.assertEqual(len(self.installs), 2)

    def test_a_first_install_leaves_another_programs_file_alone(self):
        problems = self._check(_cleans_any_folder)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(f"the first install removed {update.FOREIGN}", problems[0])
        self.assertTrue(update.FOREIGN.startswith("_internal/"))
        self.assertEqual(len(self.installs), 1)

    def test_a_file_the_update_lost_is_named(self):
        def loses_one(target, bundle, held):
            status = _updates_well(target, bundle, held)
            if len(self.installs) == 3:
                (target / "_internal" / "data" / "sets" / "offense.json").unlink()
            return status
        problems = self._check(loses_one)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("after the update 1 file of the bundle is missing: "
                      "_internal/data/sets/offense.json", problems[0])

    def test_a_file_beside_the_program_is_not_the_installers_to_remove(self):
        def removes_the_lot(target, bundle, held):
            if held:
                return 5
            if (target / update.APP_EXE).is_file():
                shutil.rmtree(target, ignore_errors=True)
            _copy(target, bundle)
            return 0
        problems = self._check(removes_the_lot)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(f"the update removed {update.KEPT}", problems[0])
        self.assertNotIn("/", update.KEPT)

    def test_an_app_that_fails_its_own_check_after_the_update_fails(self):
        problems = self._check(_updates_well, statuses=(0, 1))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the updated app fails its own check with status 1", problems[0])
        self.assertIn("the app's report", problems[0])

    def test_an_install_that_ends_badly_is_reported_with_its_status(self):
        for failing, words in ((1, "the first install ended with status 7"),
                               (3, "the update ended with status 7")):
            with self.subTest(failing=failing):
                self.installs.clear()
                shutil.rmtree(self.tmp / "work", ignore_errors=True)

                def fails(target, bundle, held, failing=failing):
                    if len(self.installs) == failing:
                        return 7
                    return _updates_well(target, bundle, held)
                problems = self._check(fails)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn(words, problems[0])

    def test_a_first_install_that_differs_from_the_bundle_stops_the_check(self):
        """Then the comparisons after it would say nothing."""
        def partial(target, bundle, held):
            status = _updates_well(target, bundle, held)
            (target / "_internal" / "python314.dll").unlink()
            return status
        problems = self._check(partial)
        self.assertEqual(len(self.installs), 1)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the first install is not the bundle", problems[0])
        self.assertIn("_internal/python314.dll", problems[0])
        self.assertEqual(self.checked, [])

    def test_a_first_install_with_a_file_more_stops_the_check(self):
        def adds_one(target, bundle, held):
            status = _updates_well(target, bundle, held)
            (target / "_internal" / "not-in-the-bundle.dll").write_bytes(b"x")
            return status
        problems = self._check(adds_one)
        self.assertEqual(len(self.installs), 1)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the first install is not the bundle", problems[0])
        self.assertTrue(problems[0].endswith(": _internal/not-in-the-bundle.dll"), problems[0])

    def test_a_first_install_without_the_executable_stops_the_check(self):
        def no_exe(target, bundle, held):
            status = _updates_well(target, bundle, held)
            (target / update.APP_EXE).unlink()
            return status
        problems = self._check(no_exe)
        self.assertEqual(len(self.installs), 1)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the first install is not the bundle", problems[0])
        self.assertIn(update.APP_EXE, problems[0])

    def test_the_differences_are_of_the_program_folder_only(self):
        installed = self.tmp / "installed"
        shutil.copytree(self.bundle, installed)
        (installed / "unins000.dat").write_bytes(b"x")
        (installed / "README.md").write_bytes(b"x")
        self.assertEqual(update.differences(installed, self.bundle), ([], []))
        (installed / "_internal" / "old.dll").write_bytes(b"x")
        (installed / "_internal" / "python314.dll").unlink()
        self.assertEqual(update.differences(installed, self.bundle),
                         (["_internal/old.dll"], ["_internal/python314.dll"]))


class TestWhatItRuns(unittest.TestCase):
    """The three programs the check starts, each with a wait of its own."""

    def _run(self, call, returncode=0):
        done = subprocess.CompletedProcess([], returncode, stdout="out", stderr="err")
        with mock.patch.object(update.subprocess, "run", return_value=done) as run:
            result = call()
        return result, run

    def test_the_installer_runs_with_no_window_into_the_folder(self):
        status, run = self._run(lambda: update.run_installer(Path("s.exe"), Path("t"), Path("l.log")),
                                returncode=5)
        self.assertEqual(status, 5)
        command = run.call_args.args[0]
        self.assertEqual(command[0], "s.exe")
        for switch in ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCLOSEAPPLICATIONS",
                       "/DIR=t", "/LOG=l.log"):
            self.assertIn(switch, command)
        self.assertEqual(run.call_args.kwargs["timeout"], update.INSTALL_SECONDS)
        self.assertFalse(run.call_args.kwargs["check"])

    def test_the_installed_app_is_asked_for_its_own_check(self):
        exe = Path("work") / "app" / "esolog-gui.exe"
        (status, report), run = self._run(lambda: update.run_self_check(exe), returncode=1)
        self.assertEqual((status, report), (1, "outerr"))
        self.assertEqual(run.call_args.args[0], [str(exe)])
        self.assertEqual(update.SELF_CHECK_VARIABLE, esolog_gui.SELF_CHECK_VARIABLE)
        self.assertEqual(run.call_args.kwargs["env"][esolog_gui.SELF_CHECK_VARIABLE], "1")
        # Outside the checkout, whose data/ a relative path would find
        self.assertEqual(run.call_args.kwargs["cwd"], Path("work"))
        self.assertEqual(run.call_args.kwargs["timeout"], update.SELF_CHECK_SECONDS)

    def test_an_app_that_does_not_end_is_stopped_and_has_failed(self):
        """A program that cannot start waits on a message box (measured on
        an install with no program folder): the check reports it, it does
        not end in a traceback."""
        exe = Path("work") / "app" / "esolog-gui.exe"
        late = subprocess.TimeoutExpired([str(exe)], update.SELF_CHECK_SECONDS)
        with mock.patch.object(update.subprocess, "run", side_effect=late):
            status, report = update.run_self_check(exe)
        self.assertNotEqual(status, 0)
        self.assertEqual(report, f"no answer: stopped after {update.SELF_CHECK_SECONDS} seconds")

    @unittest.skipUnless(sys.platform == "win32", "a file in use, as Windows has them")
    def test_a_held_file_cannot_be_read_replaced_or_deleted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, other = Path(tmp) / "held.md", Path(tmp) / "other.md"
            path.write_text("the old\n", encoding="utf-8")
            other.write_text("the new\n", encoding="utf-8")
            with update.held_open(path):
                for use in (path.read_text, path.unlink, lambda: other.replace(path)):
                    with self.assertRaises(PermissionError):
                        use()
            other.replace(path)
            self.assertEqual(path.read_text(encoding="utf-8"), "the new\n")
            with self.assertRaises(OSError), update.held_open(Path(tmp) / "no-such-file"):
                pass

    def test_the_uninstaller_is_run_when_the_install_left_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            _nothing, run = self._run(lambda: update.uninstall(target))
            run.assert_not_called()
            (target / "unins000.exe").write_bytes(b"x")
            _nothing, run = self._run(lambda: update.uninstall(target))
            command = run.call_args.args[0]
            self.assertEqual(command[0], str(target / "unins000.exe"))
            self.assertIn("/VERYSILENT", command)
            self.assertEqual(run.call_args.kwargs["timeout"], update.UNINSTALL_SECONDS)


class TestMain(unittest.TestCase):
    """The check installs for real, under the app's own id: on a machine
    where the app is installed it would move that install, and its
    uninstall takes the app's autostart value with it."""

    def _main(self, where=None, autostart=None, problems=(), late=None):
        """(status, what was printed, the mocks) of a run on a machine
        with the app installed at *where* and this autostart value.
        *late*: the check is ended by this wait running out."""
        out = io.StringIO()
        seen = {}

        def check(_setup, _bundle, work):
            seen["work"] = work
            seen["there"] = work.is_dir()
            (work / "install-2.log").write_text("line one\nSetup's last line\n", encoding="utf-8")
            if late:
                raise late
            return list(problems)
        with mock.patch.object(update, "installed_where", return_value=where) as asked, \
                mock.patch.object(update, "_registry", return_value=autostart) as read, \
                mock.patch.object(update, "check", side_effect=check) as checked, \
                mock.patch.object(update, "uninstall") as uninstall, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            status = update.main(["setup.exe", "bundle"])
        return status, out.getvalue(), {"asked": asked, "read": read, "check": checked,
                                        "uninstall": uninstall, **seen}

    def test_it_refuses_where_the_app_is_installed(self):
        status, said, mocks = self._main(where=r"C:\Programs\ESO Log Tail")
        self.assertEqual(status, 2)
        self.assertIn(r"C:\Programs\ESO Log Tail", said)
        mocks["asked"].assert_called_once_with(APP_ID)
        mocks["check"].assert_not_called()
        mocks["uninstall"].assert_not_called()

    def test_it_refuses_where_the_app_starts_at_sign_in(self):
        """A portable copy can have written the value: no install is
        recorded, and the check's uninstall would still delete it."""
        status, said, mocks = self._main(autostart='"D:\\portable\\esolog-gui.exe"')
        self.assertEqual(status, 2)
        self.assertIn("starts when you sign in", said)
        mocks["read"].assert_called_once_with("HKCU", update.RUN_KEY, update.RUN_VALUE)
        mocks["check"].assert_not_called()

    def test_it_uninstalls_and_removes_its_folder_whatever_the_check_found(self):
        for problems, expected in (((), 0), (("the update left 1 file",), 1)):
            with self.subTest(problems=problems):
                status, said, mocks = self._main(problems=problems)
                self.addCleanup(shutil.rmtree, mocks["work"], True)
                self.assertEqual(status, expected, said)
                self.assertTrue(mocks["there"])
                mocks["uninstall"].assert_called_once_with(mocks["work"] / "app")
                self.assertFalse(mocks["work"].exists())

    def test_a_failure_prints_setups_own_logs_before_they_are_removed(self):
        status, said, _mocks = self._main(problems=("the update left 1 file",))
        self.assertEqual(status, 1)
        self.assertIn("FAILED the update left 1 file", said)
        self.assertIn("install-2.log", said)
        self.assertIn("Setup's last line", said)
        _status, said, _mocks = self._main()
        self.assertNotIn("Setup's last line", said)
        self.assertIn("ok     ", said)

    def test_a_setup_that_does_not_end_is_a_failure_with_its_logs(self):
        # The path as this system writes one: the tests run on all three
        setup = str(Path("dist") / "setup.exe")
        late = subprocess.TimeoutExpired([setup, "/VERYSILENT"], update.INSTALL_SECONDS)
        status, said, mocks = self._main(late=late)
        self.assertEqual(status, 1, said)
        self.assertIn(f"FAILED setup.exe did not end within {update.INSTALL_SECONDS} seconds", said)
        self.assertIn("Setup's last line", said)
        mocks["uninstall"].assert_called_once_with(mocks["work"] / "app")
        self.assertFalse(mocks["work"].exists())

    def test_the_install_is_looked_up_under_the_installers_key(self):
        asked = []

        def read(hive, key, value):
            asked.append((hive, key, value))
            return r"C:\somewhere\\" if hive == "HKLM" else None
        self.assertEqual(update.installed_where("{ID}", read=read), r"C:\somewhere\\")
        key = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{ID}_is1"
        self.assertEqual(asked, [("HKCU", key, "InstallLocation"), ("HKLM", key, "InstallLocation")])
        self.assertIsNone(update.installed_where("{ID}", read=lambda *_: None))

    def test_the_scripts_own_words_name_the_real_script(self):
        self.assertTrue(re.search(r"installer[\\/]esolog-gui\.iss", update.__doc__))


if __name__ == "__main__":
    unittest.main()
