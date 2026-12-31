#!/usr/bin/env python3
"""scripts/check_installer_cases.py (issue #442): the installer's script
under another AppId and a small bundle of its own, the comparison that
tells one version from the other, and the CI step that runs it."""

import contextlib
import importlib.util
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path, PureWindowsPath
from unittest import mock

REPO = Path(__file__).resolve().parents[2]


def _load(name: str):
    path = REPO / "scripts" / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cases = _load("check_installer_cases.py")


def _sections(text: str) -> dict:
    sections, name = {}, None
    for line in text.splitlines():
        if line.startswith("[") and line.rstrip().endswith("]"):
            name = line.strip().strip("[]")
            sections.setdefault(name, [])
        elif name:
            sections[name].append(line)
    return sections


class TestTheVariant(unittest.TestCase):

    def setUp(self):
        self.text = cases.SCRIPT.read_text(encoding="utf-8").replace("\r\n", "\n")
        self.bundle, self.readme = Path(r"C:\scratch\bundles\v1"), Path(r"C:\scratch\README.md")
        self.variant = cases.variant_script(self.text, self.bundle, self.readme, "v1")

    def test_it_installs_under_another_app_id_and_name(self):
        self.assertIn("AppId={" + cases.APP_ID + "\n", self.variant)
        self.assertNotIn("7E2C4A9B", self.variant)
        self.assertNotEqual(cases.APP_ID, cases.update.app_id(self.text))
        self.assertIn(f'#define AppName "{cases.APP_NAME}"', self.variant)
        self.assertIn(f"DefaultDirName={{autopf}}\\{cases.APP_NAME}\n", self.variant)
        self.assertIn("OutputBaseFilename=setup-v1\n", self.variant)
        self.assertIn("Compression=none\n", self.variant)

    def test_it_writes_nothing_outside_its_folder(self):
        """No shortcut, task, registry value (the app's own autostart value
        among them) or launch."""
        self.assertEqual(sorted(_sections(self.variant)),
                         ["Code", "Files", "Setup", "UninstallDelete"])
        for gone in ("SetupIconFile", "{autodesktop}", "HKCU", "postinstall"):
            self.assertNotIn(gone, self.variant)

    def test_the_code_and_the_files_are_the_scripts_own(self):
        """The cases test the real script: its [Code] and [UninstallDelete]
        untouched, its two [Files] lines pointed at the cases' bundle."""
        mine, theirs = _sections(self.variant), _sections(self.text)
        self.assertEqual(mine["Code"], theirs["Code"])
        self.assertEqual(mine["UninstallDelete"], theirs["UninstallDelete"])
        files = [line for line in mine["Files"] if line.startswith("Source:")]
        self.assertEqual(len(files), 2)
        self.assertTrue(files[0].startswith(f'Source: "{self.bundle}\\*"; DestDir: "{{app}}"'))
        self.assertTrue(files[1].startswith(f'Source: "{self.readme}"; DestDir: "{{app}}"'))
        for old, new in zip([line for line in theirs["Files"] if line.startswith("Source:")],
                            files, strict=True):
            self.assertEqual(old.split(";", 1)[1], new.split(";", 1)[1])

    def test_the_compiler_is_given_a_version_of_numbers(self):
        """The script hands it to VersionInfoVersion, which stops the compile
        at anything else."""
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(cases.subprocess, "run") as run:
            setups = cases.compile_installers(Path("ISCC.exe"), Path(tmp),
                                              dict.fromkeys(cases.VERSIONS, self.bundle))
        self.assertEqual([call.args[0][2] for call in run.call_args_list],
                         ["/DAppVersion=1", "/DAppVersion=2"])
        self.assertEqual({version: path.name for version, path in setups.items()},
                         {"v1": "setup-v1.exe", "v2": "setup-v2.exe"})

    def test_a_script_it_cannot_follow_is_refused(self):
        with self.assertRaises(ValueError):
            cases.variant_script(self.text.replace("Compression=lzma2\n", ""), self.bundle,
                                 self.readme, "v1")


class TestTheBundles(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        ping = self.root / "ping.exe"
        ping.write_bytes(b"a program")
        with mock.patch.object(cases, "PING", ping), mock.patch.object(cases, "FILLER", 3):
            self.bundles = cases.write_bundles(self.root)

    def test_the_two_versions_differ_in_every_file_but_the_program(self):
        v1, v2 = (cases._digests(self.bundles[version]) for version in cases.VERSIONS)
        self.assertEqual(v1.keys() ^ v2.keys(), set(cases.ONLY.values()))
        shared = v1.keys() & v2.keys()
        self.assertEqual({name for name in shared if v1[name] == v2[name]}, {cases.RUNNER})
        self.assertIn("esolog-gui.exe", shared)
        self.assertEqual(len([name for name in shared if "/filler/" in name]), 3)
        self.assertTrue((self.root / "README.md").is_file())

    def test_which_version_a_folder_is(self):
        folder = self.root / "app"
        shutil.copytree(self.bundles["v1"], folder)
        # Setup's own files, the README and an update's folders are not the program
        for name in ("unins000.exe", "unins000.dat", "is-ABC.tmp", "README.md",
                     "update-before/_internal/a.txt", "update-done3/x.txt"):
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text("x", encoding="utf-8")
        self.assertEqual(cases.which_version(folder, self.bundles), "v1")
        self.assertEqual(cases.leftovers(folder), ["update-before", "update-done3"])
        shutil.copyfile(self.bundles["v2"] / "esolog-gui.exe", folder / "esolog-gui.exe")
        self.assertEqual(cases.which_version(folder, self.bundles),
                         "neither version: 9 of v1's 10 files and 2 of v2's 10")

    def test_a_file_of_the_program_lost_is_not_a_version(self):
        folder = self.root / "app"
        shutil.copytree(self.bundles["v2"], folder)
        (folder / "_internal" / "a.txt").unlink()
        self.assertTrue(cases.which_version(folder, self.bundles).startswith("neither"))


class TestOneCase(unittest.TestCase):

    def setUp(self):
        # Windows paths, joined with a backslash wherever the tests run
        self.cases = cases.Cases({"v1": PureWindowsPath(r"C:\b\setup-v1.exe")}, {},
                                 PureWindowsPath(r"C:\w"), deadline=time.monotonic() + 10)
        self.cases.folder = PureWindowsPath(r"C:\w\The App")

    def test_setup_is_given_no_longer_than_what_is_left_of_the_budget(self):
        with mock.patch.object(cases.update, "run_setup", return_value=0) as run:
            self.cases.install("v1")
        self.assertLessEqual(run.call_args.args[1], 10)
        self.cases.deadline = time.monotonic() - 5
        with mock.patch.object(cases.update, "run_setup", return_value=0) as run:
            self.cases.install("v1")
        self.assertEqual(run.call_args.args[1], 1.0)

    def test_a_folder_with_a_slash_at_its_end_reaches_setup_with_one(self):
        """subprocess would write ...\\The App\\\\" and Inno would read two."""
        with mock.patch.object(cases.update, "run_setup", return_value=0) as run:
            self.cases.install("v1", str(self.cases.folder) + "\\")
        line = run.call_args.args[0]
        self.assertIsInstance(line, str)
        self.assertTrue(line.endswith('"/DIR=C:\\w\\The App\\" /LOG=C:\\w\\install.log'), line)

    def test_an_update_that_fails_another_way_is_not_the_failure_wanted(self):
        with mock.patch.object(cases, "which_version", return_value="v1"), \
                mock.patch.object(cases, "leftovers", return_value=[]):
            self.assertEqual(self.cases.expect(5, 5, "v1"), [])
            self.assertEqual(self.cases.expect(1, 5, "v1"), ["Setup ended with status 1"])
            self.assertEqual(self.cases.expect(5, 0, "v1"), ["Setup ended with status 5"])

    @unittest.skipUnless(sys.platform == "win32", "a snapshot of Windows' processes")
    def test_the_processes_setup_started(self):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        self.assertIn(child.pid, cases._children(os.getpid()))
        self.assertNotIn(os.getpid(), cases._children(os.getpid()))


class TestSetupHalfWay(unittest.TestCase):
    """The poll that stops Setup half-way through its copy (issue #524)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.cases = cases.Cases({"v2": self.work / "setup-v2.exe"}, {}, self.work,
                                 deadline=time.monotonic() + 60)
        self.cases.folder = self.work / "The App"
        self.filler = self.cases.folder / "_internal" / "filler"

    def _fill(self, count):
        self.filler.mkdir(parents=True, exist_ok=True)
        for number in range(count):
            (self.filler / f"{number:04}.bin").write_bytes(b"x")

    def test_the_files_in_a_folder_and_in_one_that_is_not_there(self):
        self._fill(3)
        self.assertEqual(cases.files_in(self.filler), 3)
        self.assertEqual(cases.files_in(self.work / "gone"), 0)

    def test_a_filler_moved_away_between_two_looks_is_looked_at_again(self):
        """Setup moves the old program's filler aside as the poll lists it:
        the listing finds nothing there, and the poll goes on until the new
        copy is half-way, instead of failing the case."""
        (self.cases.folder / cases.update.BEFORE).mkdir(parents=True)
        self._fill(cases.FILLER)  # the old version, whole
        listing = Path.iterdir
        moved = []

        def iterdir(folder):
            if folder == self.filler and not moved:
                shutil.rmtree(self.filler)  # Setup sets the old program aside
                moved.append(True)
            return listing(folder)

        looks = []

        def sleep(_seconds):
            looks.append(True)
            if len(looks) == 3:  # Setup has copied part of the new filler
                self._fill(cases.FILLER // 4)

        setup = mock.Mock(pid=1)
        setup.poll.return_value = None
        setup.wait.return_value = 5
        with mock.patch.object(Path, "iterdir", iterdir), \
                mock.patch.object(cases.subprocess, "Popen", return_value=setup), \
                mock.patch.object(cases.time, "sleep", sleep), \
                mock.patch.object(cases, "_cancel") as cancel, \
                mock.patch.object(cases.update, "stop_tree"):
            self.assertEqual(self.cases._stopped_half_way("cancel"), 5)
        self.assertEqual(moved, [True])
        self.assertGreaterEqual(len(looks), 3)
        cancel.assert_called_once()


class _Fake:
    """Cases with only the case_ methods a test gives it."""

    def __init__(self, setups, bundles, work, deadline):
        self.folder = None


class TestMain(unittest.TestCase):

    def _main(self, argv, where=None, iscc=None):
        out = io.StringIO()
        with mock.patch.object(cases.update, "installed_where", return_value=where), \
                mock.patch.object(cases, "find_iscc", return_value=iscc), \
                mock.patch.object(cases, "write_bundles") as bundles, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            status = cases.main(argv)
        return status, out.getvalue(), bundles

    def test_it_needs_the_compiler(self):
        status, said, bundles = self._main([])
        self.assertEqual(status, 2)
        self.assertIn("ISCC.exe", said)
        bundles.assert_not_called()

    def test_it_refuses_an_install_of_its_own_left_from_a_run_that_did_not_end(self):
        with tempfile.NamedTemporaryFile(suffix=".exe", delete=False) as iscc:
            self.addCleanup(Path(iscc.name).unlink)
        status, said, bundles = self._main([iscc.name], where=r"C:\left")
        self.assertEqual(status, 2)
        self.assertIn(cases.APP_ID, said)
        bundles.assert_not_called()

    def _run_cases(self, fake, budget=cases.BUDGET_SECONDS, uninstall=None):
        with tempfile.NamedTemporaryFile(suffix=".exe", delete=False) as iscc:
            self.addCleanup(Path(iscc.name).unlink)
        out = io.StringIO()
        with mock.patch.object(cases.update, "installed_where", return_value=None), \
                mock.patch.object(cases, "write_bundles"), \
                mock.patch.object(cases, "compile_installers"), \
                mock.patch.object(cases, "Cases", fake), \
                mock.patch.object(cases, "BUDGET_SECONDS", budget), \
                mock.patch.object(cases.update, "uninstall", side_effect=uninstall), \
                contextlib.redirect_stdout(out):
            status = cases.main([iscc.name])
        return status, out.getvalue()

    def test_a_case_that_breaks_is_reported_and_the_rest_run(self):
        class Fake(_Fake):
            def case_a(self):
                raise ValueError("an answer it did not expect")

            def case_b(self):
                return []
        late = subprocess.TimeoutExpired(["unins000.exe"], 60)
        status, said = self._run_cases(Fake, uninstall=[late, None])
        self.assertEqual(status, 1)
        self.assertIn("FAILED a (", said)
        self.assertIn("ValueError: an answer it did not expect; the uninstall: TimeoutExpired",
                      said)
        self.assertIn("ok     b (", said)
        self.assertIn("1 of 2 cases", said)

    def test_no_case_starts_past_the_budget(self):
        ran = []

        class Fake(_Fake):
            def case_a(self):
                ran.append("a")
                return []

            def case_b(self):
                ran.append("b")
                return []
        status, said = self._run_cases(Fake, budget=0)
        self.assertEqual((status, ran), (1, []))
        self.assertIn("NOT RUN, past the budget of 0 minutes: a; b", said)

    def test_the_cases_are_the_issues(self):
        names = sorted(name.removeprefix("case_") for name in dir(cases.Cases)
                       if name.startswith("case_"))
        self.assertEqual(len(names), 17)
        for words in ("folder_by_its_short_name", "link", "read_only", "running",
                      "held_while_an_update_cut_off", "held_while_a_finished_update",
                      "first_install", "killed", "cancelled"):
            self.assertTrue(any(words in name for name in names), words)


class TestCI(unittest.TestCase):

    def test_the_windows_job_runs_the_cases_after_compiling_the_installer(self):
        workflow = (REPO / ".github" / "workflows" / "build-installers.yml").read_text(
            encoding="utf-8")
        compiled = workflow.index("iscc /DAppVersion=")
        step = workflow.index("- name: Check the installer on the folders an update can meet")
        run = workflow.index("python scripts/check_installer_cases.py", step)
        self.assertLess(compiled, step)
        self.assertLess(run, workflow.index("build-linux:"))
        minutes = int(re.search(r"timeout-minutes: (\d+)", workflow[step:run]).group(1))
        # The check, not the job, stops the run: no case starts after the
        # budget, and what can still run after it is in the tail
        self.assertLessEqual(cases.BUDGET_SECONDS + cases.TAIL_SECONDS, minutes * 60)
        update = cases.update
        self.assertGreaterEqual(cases.TAIL_SECONDS,
                                2 * update.STOP_SECONDS  # a Setup stopped and waited on
                                + 2 * update.STOP_SECONDS  # one stopped half-way
                                + 30 + 60  # the running program's end, a link made
                                + update.UNINSTALL_SECONDS)


if __name__ == "__main__":
    unittest.main()
