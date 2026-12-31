#!/usr/bin/env python3
"""An update is one version or the other, whole (issues #390 and #441): the
installer's script sets the old program aside before it copies and puts it
back when the copy does not finish, and scripts/check_installer_update.py,
which CI runs on the built installer, fails an installer that leaves a file
behind, loses one, removes what is not its own, or leaves anything but the
older version when an update fails."""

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


def _move(source: Path, target: Path) -> None:
    """The program in *source*, moved to *target*."""
    target.mkdir(exist_ok=True)
    for name in (update.PROGRAM_FOLDER, update.APP_EXE):
        if (source / name).exists():
            if (target / name).is_dir():
                shutil.rmtree(target / name)
            (source / name).replace(target / name)


def _recover(target: Path) -> None:
    before = target / update.BEFORE
    if (before / update.FINISHED).is_file():
        shutil.rmtree(before)
    elif before.is_dir():
        _move(before, target)
        before.rmdir()


# Installers as functions of (the folder, the bundle, the name of the file
# held open or None): each returns Setup's status, 0 for done.

def _updates_well(target: Path, bundle: Path, held) -> int:
    """This script's installer."""
    _recover(target)
    if held == update.HELD:
        return 3
    update_of = (target / update.APP_EXE).is_file()
    if update_of:
        _move(target, target / update.BEFORE)
    _copy(target, bundle)
    if held:
        _recover(target)
        return 5
    if update_of:
        shutil.rmtree(target / update.BEFORE)
    return 0


def _copies_over(target: Path, bundle: Path, held) -> int:
    """The installer of v0.64.0: copies over the old files in the order of
    their names and, when a file is in use, stops there. A copy that works
    removes the leftovers."""
    update_of = (target / update.APP_EXE).is_file()
    for path in [bundle / update.APP_EXE, *sorted((bundle / update.PROGRAM_FOLDER).rglob("*"))]:
        name = path.relative_to(bundle).as_posix()
        if name == held:
            return 5
        if path.is_file():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target / name)
    if held:
        return 5
    (target / "unins000.exe").write_bytes(b"uninstaller")
    if update_of:
        extra, _missing = update.differences(target, bundle)
        for name in extra:
            (target / name).unlink()
    return 0


def _copies_over_tidily(target: Path, bundle: Path, held) -> int:
    """v0.64.0's installer, but one that knows the mark of a finished
    update, so that it gets as far as the update that cannot start."""
    if (target / update.BEFORE / update.FINISHED).is_file():
        shutil.rmtree(target / update.BEFORE)
    return _copies_over(target, bundle, held)


def _deletes_first(target: Path, bundle: Path, held) -> int:
    """An [InstallDelete] entry: the folder goes before the copy, and a
    copy that fails is rolled back to nothing."""
    if (target / update.APP_EXE).is_file():
        shutil.rmtree(target / update.PROGRAM_FOLDER, ignore_errors=True)
    if held:
        return 5
    _copy(target, bundle)
    return 0


def _cleans_any_folder(target: Path, bundle: Path, held) -> int:
    """Removes what it does not ship from a folder the app was never in."""
    shutil.rmtree(target / update.PROGRAM_FOLDER, ignore_errors=True)
    return _updates_well(target, bundle, held)


class TestTheInstallersScript(unittest.TestCase):

    def setUp(self):
        self.text = ISS.read_text(encoding="utf-8")
        self.sections = _sections(self.text)

    def _code(self) -> str:
        lines = [line for line in self.sections["Code"] if not line.startswith("//")]
        return " ".join(" ".join(lines).split())

    def test_nothing_is_deleted_before_the_copy(self):
        """An [InstallDelete] entry empties the folder first, and an update
        that then fails or is cancelled leaves no program at all."""
        self.assertNotIn("InstallDelete", self.sections)

    def test_the_bundle_goes_into_the_folder_the_check_looks_in(self):
        bundle = [line for line in self.sections["Files"] if r"dist\esolog-gui\*" in line]
        self.assertEqual(len(bundle), 1)
        self.assertEqual(len(self.sections["Files"]), 2)
        for line in self.sections["Files"]:
            self.assertIn('DestDir: "{app}"', line)
        # The README is the last file copied, so holding it open fails an
        # update that has written everything else
        self.assertIn(f'Source: "..\\{update.HELD_LAST}"', self.sections["Files"][-1])
        self.assertEqual(update.PROGRAM_FOLDER, "_internal")

    def test_the_old_program_is_set_aside_before_the_copy_and_only_in_an_update(self):
        code = self._code()
        step = code[code.index("procedure CurStepChanged"):code.index("procedure DeinitializeSetup")]
        before, after = step.split("if (CurStep = ssPostInstall) and SetAside then")
        self.assertIn("if CurStep = ssInstall then", before)
        # What an update that was cut off left is put back first
        self.assertIn("Ready := not DirExists(Before) or Restore; "
                      "if Ready and FileExists(InApp('{#AppExe}')) and DirExists(InApp('_internal')) "
                      "then begin Ready := PutAside; SetAside := Ready; end;", before)
        # Without it nothing is installed
        self.assertIn("MB_RETRYCANCEL, IDCANCEL) <> IDRETRY then "
                      "begin Log('Nothing installed: the old program could not be set aside'); "
                      "Abort; end; until Ready;", before)
        self.assertEqual(after.strip(), "Finish; end;")

    def test_both_parts_are_moved_and_both_come_back(self):
        code = self._code()
        self.assertIn("if Move(InApp('_internal'), Before + '\\_internal') then "
                      "Result := Move(InApp('{#AppExe}'), Before + '\\{#AppExe}'); "
                      "if not Result then Restore;", code)
        self.assertIn("Result := PutBack('_internal'); if Result then "
                      "Result := PutBack('{#AppExe}'); if Result then RemoveDir(Before);", code)
        self.assertIn("procedure DeinitializeSetup; begin if not SetAside then Exit; "
                      "if Restore then", code)

    def test_a_finished_update_is_marked_before_anything_else(self):
        """The rename after the mark can fail, and the next Setup must not
        take what is left for a program to go back to."""
        code = self._code()
        self.assertIn("procedure Finish; begin SetAside := False; "
                      "if not SaveStringToFile(Finished, '', False) then "
                      "Log('Could not mark the update finished in ' + Before); Restore; end;", code)
        self.assertIn("function Restore: Boolean; begin if FileExists(Finished) then "
                      "Result := Move(Before, NextDone) else begin", code)

    def test_nothing_is_deleted_before_it_is_out_of_the_way(self):
        code = self._code()
        # The only deletes are of what is no longer wanted, and they come
        # after the empty update-before that says so
        self.assertEqual(code.count("DelTree("), 1)
        self.assertNotIn("DeleteFile(", code)
        self.assertIn("if FindFirst(InApp('update-done*'), Found) then", code)
        self.assertIn("if Result then RemoveDir(Before); end; if Result then DeleteDone; end;", code)
        self.assertEqual(code.count("DeleteDone;"), 2)  # its own name, and Restore
        # What is in the old program's place goes out of the way, and back
        # when the old one cannot follow
        self.assertIn("Away := NextDone; "
                      "Result := ForceDirectories(Away) and Move(InApp(Name), Away + '\\' + Name); "
                      "end; if Result then begin "
                      "Result := Move(Before + '\\' + Name, InApp(Name)); "
                      "if not Result and (Away <> '') then Move(Away + '\\' + Name, InApp(Name)); "
                      "end;", code)

    def test_the_check_knows_the_scripts_names_and_the_uninstall_removes_them(self):
        code = self._code()
        self.assertIn(f"Result := InApp('{update.BEFORE}');", code)
        self.assertIn(f"Result := Before + '\\{update.FINISHED}';", code)
        self.assertIn(f"InApp(Format('{update.DONE}%d', [Number]))", code)
        self.assertEqual(self.sections["UninstallDelete"], [
            f'Type: filesandordirs; Name: "{{app}}\\{update.BEFORE}"',
            f'Type: filesandordirs; Name: "{{app}}\\{update.DONE}*"'])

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
        step = workflow[workflow.index("- name: Check an update leaves one version"):
                        workflow.index("python scripts/check_installer_update.py ")]
        minutes = int(re.search(r"timeout-minutes: (\d+)", step).group(1))
        # A Setup that does not end ends the check, so it is stopped once
        longest = (6 * update.INSTALL_SECONDS + 2 * update.SELF_CHECK_SECONDS
                   + update.SIGNATURE_SECONDS + update.UNINSTALL_SECONDS + 2 * update.STOP_SECONDS)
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
        self.assertEqual(update.contents(self.bundle).keys(),
                         {"esolog-gui.exe"} | {f"_internal/{name}" for name in (
                             "python314.dll", "CHANGELOG.md", "data/sets/offense.json",
                             "PySide6/plugins/imageformats/qjpeg.dll")})
        self.checked = []
        self.held = []
        self.installs = []

    def _check(self, installer=_updates_well, statuses=(0, 0), answer=None):
        """The problems the check finds with *installer*, one of the
        functions above or one of a test's own; *statuses* are what the
        app's own check answers, in turn, or *answer* is asked with the
        executable each time."""
        work = self.tmp / "work" / "app"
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
            self.installs.append((setup, target, log.name))
            name = holding[0].relative_to(work).as_posix() if holding else None
            return installer(target, self.bundle, name)

        def self_check(exe):
            self.checked.append(exe)
            return (answer(exe) if answer else next(answers)), "the app's report"
        return update.check(Path("setup.exe"), self.bundle, self.tmp / "work",
                            install=install, self_check=self_check, held=held)


class TestTheCheck(CheckCase):

    def test_an_installer_that_sets_the_old_program_aside_passes(self):
        self.assertEqual(self._check(), [])
        target = self.tmp / "work" / "app"
        self.assertEqual(self.installs, [
            (Path("setup.exe"), target, f"install-{number}.log") for number in range(1, 7)])
        self.assertEqual(self.held, [target / "README.md", target / "_internal" / "CHANGELOG.md",
                                     target / "README.md", target / "README.md"])
        # The app's own check, after an update that failed and after the one that did not
        self.assertEqual(self.checked, [target / "esolog-gui.exe"] * 2)

    def test_v0_64_0s_installer_is_caught(self):
        """It does not know the folder of a finished update."""
        self.assertEqual(self._check(_copies_over), [(
            "an update that failed, after one that was done but kept the version before it, "
            "did not leave the version that was there: update-before is still there")])

    def test_an_installer_that_copies_over_the_old_files_leaves_a_mix(self):
        """What #441 is about: the file held open is an early one here, and
        the new executable is beside the old tables."""
        problems = self._check(_copies_over_tidily)
        self.assertEqual(problems, [(
            "an update that could not start did not leave the older version: "
            "1 file is no longer that version's: esolog-gui.exe")])
        self.assertEqual(self.checked, [])

    def test_an_installer_that_puts_nothing_back_is_caught_at_the_last_file(self):
        def waits_then_copies_over(target, bundle, held):
            if held == update.HELD:
                return 3
            return _copies_over_tidily(target, bundle, held)
        problems = self._check(waits_then_copies_over)
        self.assertEqual(problems, [(
            "an update that failed did not leave the older version: 3 files are no longer "
            "that version's: _internal/CHANGELOG.md, _internal/data/sets/offense.json, "
            "esolog-gui.exe")])
        self.assertEqual(len(self.installs), 4)

    def test_an_installer_that_takes_a_finished_update_for_a_way_back_is_caught(self):
        def goes_back(target, bundle, held):
            before = target / update.BEFORE
            if before.is_dir():
                (before / update.FINISHED).unlink(missing_ok=True)
                _recover(target)
            return _updates_well(target, bundle, held)
        problems = self._check(goes_back)
        self.assertEqual(problems, [(
            "an update that failed, after one that was done but kept the version before it, "
            "did not leave the version that was there: 3 files are no longer that version's: "
            "_internal/CHANGELOG.md, _internal/data/sets/offense.json, esolog-gui.exe")])
        self.assertEqual(len(self.installs), 2)

    def test_an_installer_that_forgets_an_update_cut_off_is_caught(self):
        """It takes the half-copied program for the old one."""
        def forgets(target, bundle, held):
            if (target / update.BEFORE).is_dir():
                shutil.rmtree(target / update.BEFORE)
            return _updates_well(target, bundle, held)
        problems = self._check(forgets)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("an update that failed, after one cut off, did not leave the older version: ",
                      problems[0])
        self.assertIn("2 files of that version are missing: ", problems[0])
        self.assertEqual(len(self.installs), 5)

    def test_an_installer_that_stops_at_an_update_cut_off_is_caught(self):
        """It leaves the older version, but says a file is in use where
        none is, and the player has to run it twice."""
        def stops(target, bundle, held):
            if (target / update.BEFORE).is_dir():
                _recover(target)
                return 3
            return _updates_well(target, bundle, held)
        self.assertEqual(self._check(stops), [(
            "an update after one cut off ended with status 3, where the same update without it "
            "ended with 5: it did not get as far")])

    def test_a_program_still_set_aside_after_a_failed_update_is_caught(self):
        def leaves_it(target, bundle, held):
            status = _updates_well(target, bundle, held)
            if held == update.HELD:
                (target / update.BEFORE).mkdir(exist_ok=True)
            return status
        problems = self._check(leaves_it)
        self.assertEqual(problems, [("an update that could not start did not leave the older "
                                     "version: update-before is still there")])

    def test_the_older_version_left_beside_the_new_one_is_caught(self):
        for name in (update.BEFORE, f"{update.DONE}1"):
            with self.subTest(name=name):
                shutil.rmtree(self.tmp / "work", ignore_errors=True)
                self.installs.clear()

                def leaves_it(target, bundle, held, name=name):
                    status = _updates_well(target, bundle, held)
                    if len(self.installs) == 6:
                        (target / name).mkdir()
                    return status
                self.assertEqual(self._check(leaves_it), [
                    f"the update left the older version beside the new one: {name}"])

    def test_an_update_that_keeps_an_old_file_is_caught(self):
        def keeps_one(target, bundle, held):
            table = target / "_internal" / "data" / "sets" / "offense.json"
            old = table.read_bytes() if table.is_file() else None
            status = _updates_well(target, bundle, held)
            if len(self.installs) == 6:
                table.write_bytes(old)
            return status
        self.assertEqual(self._check(keeps_one), [
            "after the update 1 file is not the new version's: _internal/data/sets/offense.json"])

    def test_an_installer_that_leaves_the_old_files_is_caught(self):
        def keeps_leftovers(target, bundle, held):
            kept = {name: (target / name).read_bytes() for name in update.PLANTED
                    if (target / name).is_file()}
            status = _updates_well(target, bundle, held)
            for name, data in kept.items():
                (target / name).parent.mkdir(parents=True, exist_ok=True)
                (target / name).write_bytes(data)
            return status

        def as_the_app(exe):
            return int(any((exe.parent / name).is_file() for name in update.PLANTED))
        problems = self._check(keeps_leftovers, answer=as_the_app)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the update left 3 files the bundle does not hold: ", problems[0])
        for name in update.PLANTED:
            self.assertIn(name, problems[0])
        self.assertEqual(len(update.PLANTED), 3)
        self.assertTrue(all(name.startswith("_internal/") for name in update.PLANTED))
        # The built app fails its own check while an old picture reader is
        # in its folder, and rightly: the leftovers are put there after it
        # was asked, so that only an installer that leaves them is caught
        self.assertEqual(len(self.checked), 1)

    def test_an_installer_that_deletes_first_leaves_no_program_when_the_update_fails(self):
        problems = self._check(_deletes_first)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("did not leave the version that was there: 4 files of that version are "
                      "missing: ", problems[0])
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
        self.assertEqual(len(self.installs), 4)

    def test_an_install_that_does_not_fail_with_a_file_held_proves_nothing(self):
        for number, name in ((3, update.HELD), (2, update.HELD_LAST)):
            with self.subTest(name=name):
                shutil.rmtree(self.tmp / "work", ignore_errors=True)
                self.installs.clear()

                def does_not_fail(target, bundle, held, name=name):
                    return _updates_well(target, bundle, None if held == name else held)
                self.assertEqual(self._check(does_not_fail), [(
                    f"install {number} did not fail with {name} held open, so an update that "
                    "fails was not tried")])
                self.assertEqual(len(self.installs), number)

    def test_a_first_install_leaves_another_programs_file_alone(self):
        problems = self._check(_cleans_any_folder)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(f"the first install removed {update.FOREIGN}", problems[0])
        self.assertTrue(update.FOREIGN.startswith("_internal/"))
        self.assertEqual(len(self.installs), 1)

    def test_a_file_the_update_lost_is_named(self):
        def loses_one(target, bundle, held):
            status = _updates_well(target, bundle, held)
            if len(self.installs) == 6:
                (target / "_internal" / "data" / "sets" / "offense.json").unlink()
            return status
        problems = self._check(loses_one)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("after the update 1 file of the bundle is missing: "
                      "_internal/data/sets/offense.json", problems[0])

    def test_a_file_beside_the_program_is_not_the_installers_to_remove(self):
        def removes_the_lot(target, bundle, held):
            if not held and (target / update.APP_EXE).is_file():
                shutil.rmtree(target, ignore_errors=True)
            return _updates_well(target, bundle, held)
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
                               (6, "the update ended with status 7")):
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


    def test_an_older_version_differs_where_a_byte_more_does_no_harm(self):
        target = self.tmp / "installed"
        shutil.copytree(self.bundle, target)
        older, new = update.contents(target), update.contents(self.bundle)
        self.assertEqual(older, new)
        self.assertEqual(update.not_the_older(target, older), "")
        update.make_older(target)
        older = update.contents(target)
        self.assertEqual({name for name in new if older[name] != new[name]},
                         {"esolog-gui.exe", "_internal/CHANGELOG.md",
                          "_internal/data/sets/offense.json"})

    def test_an_update_cut_off_is_the_old_program_aside_and_half_of_the_new(self):
        target = self.tmp / "installed"
        shutil.copytree(self.bundle, target)
        update.make_older(target)
        older = update.contents(target)
        update.cut_off(target, self.bundle)
        self.assertEqual(update.contents(target / update.BEFORE), older)
        new = update.contents(self.bundle)
        self.assertEqual(update.contents(target), {
            name: new[name] for name in ("esolog-gui.exe", "_internal/CHANGELOG.md",
                                         "_internal/PySide6/plugins/imageformats/qjpeg.dll")})


class TestWhatItRuns(unittest.TestCase):
    """The programs the check starts, each with a wait of its own."""

    def _run(self, call, returncode=0):
        done = subprocess.CompletedProcess([], returncode, stdout="out", stderr="err")
        with mock.patch.object(update.subprocess, "run", return_value=done) as run:
            result = call()
        return result, run

    def test_the_installer_runs_with_no_window_into_the_folder(self):
        with mock.patch.object(update, "run_setup", return_value=5) as run:
            status = update.run_installer(Path("s.exe"), Path("t"), Path("l.log"))
        self.assertEqual(status, 5)
        command = run.call_args.args[0]
        self.assertEqual(command[0], "s.exe")
        for switch in ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCLOSEAPPLICATIONS",
                       "/DIR=t", "/LOG=l.log"):
            self.assertIn(switch, command)

    def test_a_setup_that_does_not_end_is_stopped_with_what_it_started(self):
        """Setup starts a second process for its work, which goes on when
        only Setup is stopped."""
        process = mock.Mock(pid=4321)
        process.wait.side_effect = [subprocess.TimeoutExpired(["s.exe"], 5), 1]
        with mock.patch.object(update.subprocess, "Popen", return_value=process), \
                mock.patch.object(update.subprocess, "run") as run, \
                self.assertRaises(subprocess.TimeoutExpired):
            update.run_setup(["s.exe"], timeout=5)
        self.assertEqual(process.wait.call_args_list[0].args, (5,))
        self.assertEqual(run.call_args.args[0], ["taskkill", "/F", "/T", "/PID", "4321"])
        self.assertEqual(run.call_args.kwargs["timeout"], update.STOP_SECONDS)
        self.assertEqual(process.wait.call_args_list[1].args, (update.STOP_SECONDS,))
        # and one that ends gives its status
        process.wait.side_effect = None
        process.wait.return_value = 3
        with mock.patch.object(update.subprocess, "Popen", return_value=process) as popen:
            self.assertEqual(update.run_setup(["s.exe"]), 3)
        self.assertEqual(popen.call_args.args[0], ["s.exe"])
        self.assertEqual(process.wait.call_args.args, (update.INSTALL_SECONDS,))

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
            status, run = self._run(lambda: update.uninstall(target), returncode=1)
            run.assert_not_called()
            self.assertEqual(status, 0)
            (target / "unins000.exe").write_bytes(b"x")
            status, run = self._run(lambda: update.uninstall(target))
            command = run.call_args.args[0]
            self.assertEqual(command[0], str(target / "unins000.exe"))
            self.assertIn("/VERYSILENT", command)
            self.assertEqual(run.call_args.kwargs["timeout"], update.UNINSTALL_SECONDS)
            self.assertEqual(status, 0)
            status, _run = self._run(lambda: update.uninstall(target), returncode=1)
            self.assertEqual(status, 1)

    def test_the_uninstaller_is_judged_as_a_releases_other_files_are(self):
        file = Path("work") / "app" / "unins000.exe"
        faults, run = self._run(lambda: update.signature_faults(file))
        self.assertEqual(faults, [])
        self.assertEqual(run.call_args.args[0][-3:],
                         ["-File", str(REPO / "scripts" / "check_signatures.ps1"), str(file)])
        self.assertTrue(update.SIGNATURES.is_file())
        self.assertEqual(run.call_args.kwargs["timeout"], update.SIGNATURE_SECONDS)
        faults, _run = self._run(lambda: update.signature_faults(file), returncode=1)
        self.assertEqual(faults, [("the unins000.exe the installs left is not signed as a release's "
                                   "files are:\nout")])

    @unittest.skipUnless(sys.platform == "win32" and shutil.which("pwsh"),
                         "Windows with PowerShell 7")
    def test_an_uninstaller_with_no_signature_is_caught(self):
        """As every one was up to 0.88.0; and one that is not there."""
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "unins000.exe"
            for there, words in ((False, "unins000.exe"), (True, "signed by '', not by")):
                with self.subTest(there=there):
                    if there:
                        shutil.copyfile(REPO / "README.md", file)
                    faults = update.signature_faults(file)
                    self.assertEqual(len(faults), 1)
                    self.assertIn(words, faults[0].split("\n", 1)[1])


class TestMain(unittest.TestCase):
    """The check installs for real, under the app's own id: on a machine
    where the app is installed it would move that install, and its
    uninstall takes the app's autostart value with it."""

    def _main(self, where=None, autostart=None, problems=(), late=None, args=(), unsigned=(),
              left=0):
        """(status, what was printed, the mocks) of a run on a machine
        with the app installed at *where* and this autostart value.
        *late*: the check is ended by this wait running out. *args*: more
        words on its command line. *unsigned*: what is wrong with the
        uninstaller's signature. *left*: the status the uninstaller ends
        with."""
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
                mock.patch.object(update, "uninstall", return_value=left) as uninstall, \
                mock.patch.object(update, "signature_faults",
                                  return_value=list(unsigned)) as signature, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            status = update.main(["setup.exe", "bundle", *args])
        return status, out.getvalue(), {"asked": asked, "read": read, "check": checked,
                                        "uninstall": uninstall, "signature": signature, **seen}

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

    def test_a_releases_uninstaller_must_be_signed(self):
        status, said, mocks = self._main(args=["--signed"])
        self.assertEqual(status, 0, said)
        mocks["signature"].assert_called_once_with(mocks["work"] / "app" / "unins000.exe")
        self.assertIn("unins000.exe they leave is signed", said)
        status, said, mocks = self._main(args=["--signed"], unsigned=["it has no signature"])
        self.assertEqual(status, 1)
        self.assertIn("FAILED it has no signature", said)
        mocks["uninstall"].assert_called_once_with(mocks["work"] / "app")

    def test_an_uninstaller_that_fails_fails_the_check(self):
        """Alone, and beside what the check found."""
        status, said, _mocks = self._main(left=1)
        self.assertEqual(status, 1)
        self.assertIn("FAILED the uninstaller ended with status 1, not 0", said)
        self.assertNotIn("ok ", said)
        status, said, _mocks = self._main(problems=("the update left 1 file",), left=3)
        self.assertEqual(status, 1)
        self.assertIn("FAILED the update left 1 file", said)
        self.assertIn("FAILED the uninstaller ended with status 3, not 0", said)

    def test_a_pull_requests_uninstaller_need_not_be(self):
        status, said, mocks = self._main(unsigned=["it has no signature"])
        self.assertEqual(status, 0, said)
        mocks["signature"].assert_not_called()
        self.assertNotIn("signed", said)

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
