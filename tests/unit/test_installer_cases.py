#!/usr/bin/env python3
"""scripts/check_installer_cases.py (issue #442): the installer's script
under another AppId and a small bundle of its own, the comparison that
tells one version from the other, and the CI step that runs it."""

import contextlib
import importlib.util
import io
import re
import shutil
import tempfile
import unittest
from pathlib import Path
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
        self.assertGreaterEqual(minutes, 15)


if __name__ == "__main__":
    unittest.main()
