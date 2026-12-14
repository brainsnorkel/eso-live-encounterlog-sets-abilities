#!/usr/bin/env python3
"""An update leaves only the files the new version ships (issue #390): the
installer's script removes the program folder before it copies, and
scripts/check_installer_update.py, which CI runs on the built installer,
fails an installer that leaves a file behind, loses one, or removes what is
not its own."""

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
ISS = REPO / "installer" / "esolog-gui.iss"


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
        if line.startswith("["):
            name = line.strip("[]")
            sections.setdefault(name, [])
        elif name:
            sections[name].append(line)
    return sections


def _copy_over(_setup, target: Path, _log, bundle: Path) -> None:
    """What an installer with no [InstallDelete] does: its files over the
    folder's."""
    shutil.copytree(bundle, target, dirs_exist_ok=True)
    (target / "unins000.exe").write_bytes(b"uninstaller")


def _clean_then_copy(setup, target: Path, log, bundle: Path) -> None:
    shutil.rmtree(target / update.PROGRAM_FOLDER, ignore_errors=True)
    _copy_over(setup, target, log, bundle)


class TestTheInstallersScript(unittest.TestCase):

    def test_it_removes_the_program_folder_before_it_copies(self):
        sections = _sections(ISS.read_text(encoding="utf-8"))
        self.assertEqual(sections.get("InstallDelete"),
                         [r'Type: filesandordirs; Name: "{app}\_internal"'])

    def test_the_folder_it_removes_holds_nothing_but_the_bundle(self):
        """Everything the script copies there comes from the bundle, and
        the folder is the one PyInstaller puts the program's files in."""
        sections = _sections(ISS.read_text(encoding="utf-8"))
        into_app = [line for line in sections["Files"] if 'DestDir: "{app}"' in line]
        self.assertEqual(len(into_app), len(sections["Files"]))
        self.assertEqual(sum(r"dist\esolog-gui\*" in line for line in into_app), 1)
        self.assertEqual(update.PROGRAM_FOLDER, "_internal")

    def test_the_check_reads_the_scripts_own_app_id(self):
        self.assertEqual(update.app_id(ISS.read_text(encoding="utf-8")),
                         "{7E2C4A9B-1D3F-4E8A-9C5B-6F0A2B8D4E71}")
        with self.assertRaises(ValueError):
            update.app_id("[Setup]\nAppName=x\n")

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


class TestTheCheck(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.bundle = self.tmp / "bundle"
        for name in ("esolog-gui.exe", "_internal/python314.dll",
                     "_internal/PySide6/plugins/imageformats/qjpeg.dll",
                     "_internal/data/sets/offense.json"):
            path = self.bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
        self.checked = []

    def _check(self, install, status=0):
        def self_check(exe):
            self.checked.append(exe)
            return status, "the app's report"
        return update.check(Path("setup.exe"), self.bundle, self.tmp / "work",
                            install=lambda setup, target, log: install(setup, target, log, self.bundle),
                            self_check=self_check)

    def test_an_installer_that_cleans_the_program_folder_passes(self):
        self.assertEqual(self._check(_clean_then_copy), [])
        self.assertEqual([exe.name for exe in self.checked], ["esolog-gui.exe"])
        self.assertTrue(self.checked[0].is_file())

    def test_an_installer_that_only_copies_leaves_the_old_files(self):
        problems = self._check(_copy_over)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("3 files the bundle does not hold", problems[0])
        for name in update.PLANTED:
            self.assertIn(name, problems[0])
        self.assertEqual(len(update.PLANTED), 3)
        self.assertTrue(all(name.startswith("_internal/") for name in update.PLANTED))

    def test_a_file_the_installer_lost_is_named(self):
        installs = []

        def loses_one(setup, target, log, bundle):
            installs.append(target)
            _clean_then_copy(setup, target, log, bundle)
            if len(installs) == 2:
                (target / "_internal" / "data" / "sets" / "offense.json").unlink()
        problems = self._check(loses_one)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("1 file of the bundle is missing", problems[0])
        self.assertIn("_internal/data/sets/offense.json", problems[0])

    def test_a_file_beside_the_program_is_not_the_installers_to_remove(self):
        def removes_the_lot(setup, target, log, bundle):
            shutil.rmtree(target, ignore_errors=True)
            _copy_over(setup, target, log, bundle)
        problems = self._check(removes_the_lot)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(update.KEPT, problems[0])
        self.assertNotIn("/", update.KEPT)

    def test_an_app_that_fails_its_own_check_after_the_update_fails(self):
        problems = self._check(_clean_then_copy, status=1)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("status 1", problems[0])
        self.assertIn("the app's report", problems[0])

    def test_a_first_install_that_differs_from_the_bundle_stops_the_check(self):
        """Then the comparison after the update would say nothing."""
        calls = []

        def partial(setup, target, log, bundle):
            calls.append(target)
            _clean_then_copy(setup, target, log, bundle)
            (target / "_internal" / "python314.dll").unlink()
        problems = self._check(partial)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("first install", problems[0])
        self.assertEqual(self.checked, [])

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


class TestItsGuard(unittest.TestCase):
    """The check installs for real, under the app's own id: on a machine
    where the app is installed it would move that install."""

    def _main(self, where):
        out = io.StringIO()
        with mock.patch.object(update, "installed_where", return_value=where) as asked, \
                mock.patch.object(update, "check",
                                  side_effect=AssertionError("it went on to install")), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            status = update.main(["setup.exe", "bundle"])
        return status, out.getvalue(), asked

    def test_it_refuses_where_the_app_is_installed(self):
        status, said, asked = self._main(r"C:\Programs\ESO Log Tail")
        self.assertEqual(status, 2)
        self.assertIn(r"C:\Programs\ESO Log Tail", said)
        asked.assert_called_once_with("{7E2C4A9B-1D3F-4E8A-9C5B-6F0A2B8D4E71}")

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
