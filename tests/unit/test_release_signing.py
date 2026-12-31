"""The Windows files a release carries are the signed ones, the uninstaller
they leave among them, only the job that signs can sign, and every file names
one publisher (.github/workflows/build-installers.yml)."""

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "check_signatures.ps1"
DETAILS = REPO / "scripts" / "check_version_details.ps1"
ISS = REPO / "installer" / "esolog-gui.iss"
SPEC = REPO / "esolog-tail.spec"

_spec = importlib.util.spec_from_file_location(
    "build_release_facts", REPO / "scripts" / "build_release_facts.py")
facts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(facts)


def _workflow() -> str:
    return (REPO / ".github" / "workflows" / "build-installers.yml").read_text(encoding="utf-8")


def _job(name: str) -> str:
    """The lines of one job, without its comments."""
    text = _workflow()
    start = text.index(f"\n  {name}:\n") + 1
    after = re.search(r"^  [\w-]+:$", text[start + len(name) + 4:], re.MULTILINE)
    body = text[start:start + len(name) + 4 + after.start()] if after else text[start:]
    return "\n".join(line for line in body.splitlines() if not line.lstrip().startswith("#"))


def _pwsh(*args, **more):
    return subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", *args], timeout=60, check=False,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          env={**os.environ, **more})


class TestTheReleaseTakesSignedFiles(unittest.TestCase):

    def test_the_release_waits_for_the_signing_and_its_check(self):
        needs = re.search(r"needs: \[(.*)\]", _job("release")).group(1).split(", ")
        self.assertEqual(set(needs), {"build-windows", "sign-windows",
                                      "check-signed-windows", "build-linux"})

    def test_the_release_downloads_no_unsigned_windows_file(self):
        """build-windows leaves an installer and a zip under the very names
        the release publishes, so a download of everything could publish
        either."""
        release = _job("release")
        self.assertEqual(release.count("uses: actions/download-artifact@"), 2)
        self.assertEqual(re.findall(r"(?:name|pattern): ((?:signed|esolog|unsigned)\S*)", release),
                         ["signed-windows-*", "esolog-tail-linux-x86_64"])

    def test_only_the_signing_job_uploads_artifacts_the_release_takes(self):
        uploads = re.findall(r"name: (signed-windows-\S+)", _workflow())
        self.assertEqual(uploads, re.findall(r"name: (signed-windows-\S+)", _job("sign-windows")))
        self.assertEqual(uploads, ["signed-windows-setup", "signed-windows-portable"])

    def test_what_goes_into_the_installer_is_signed_before_it_and_the_installer_after(self):
        job = _job("sign-windows")
        steps = [job.index(part) for part in (
            r"files: ${{ github.workspace }}\dist\esolog-gui\esolog-gui.exe",
            "- name: Make the uninstaller to sign",
            "files: ${{ steps.uninstaller.outputs.file }}",
            "- name: Compile installer",
            r"files: ${{ github.workspace }}\dist\esolog-tail-windows-setup-",
            "Compress-Archive",
            "name: signed-windows-setup")]
        self.assertEqual(steps, sorted(steps))

    def test_every_signature_has_a_time_stamp(self):
        """The certificates last three days."""
        job = _job("sign-windows")
        signings = job.count("uses: azure/artifact-signing-action@")
        self.assertEqual(signings, 3)
        self.assertEqual(job.count("timestamp-rfc3161: http://timestamp.acs.microsoft.com"), signings)

    def test_the_signed_files_are_checked_as_the_unsigned_ones_are(self):
        job = _job("check-signed-windows")
        self.assertIn(r".\scripts\check_signatures.ps1 ", job)
        self.assertIn("python scripts/check_installer_update.py ", job)
        limit = re.compile(r"timeout-minutes: (\d+)\n\s+run: python scripts/check_installer_update")
        self.assertEqual(limit.search(job).group(1), limit.search(_job("build-windows")).group(1))

    def test_a_release_waits_for_the_look_at_the_uninstallers_signature(self):
        """No pull request has one to look at."""
        run = re.compile(r"python scripts/check_installer_update\.py .*")
        self.assertTrue(run.search(_job("check-signed-windows")).group().endswith(" --signed"))
        self.assertNotIn("--signed", _job("build-windows"))


class TestTheUninstallerIsSigned(unittest.TestCase):
    """The installer is compiled twice, and its uninstaller signed between
    (SignedUninstaller in installer/esolog-gui.iss)."""

    def test_only_the_signing_job_asks_for_a_signed_uninstaller(self):
        """Any other build has nothing to sign with: its compile would stop."""
        both = re.findall(r"^\s+(?:run: )?iscc (.*)$", _job("sign-windows"), re.MULTILINE)
        one = (r'"/DAppVersion=$env:VERSION" '
               r'"/DSignedUninstallerDir=$env:GITHUB_WORKSPACE\dist\uninstaller" '
               r"installer\esolog-gui.iss")
        self.assertEqual(both, [one, one])
        for name in facts.workflow_jobs(_workflow()):
            if name != "sign-windows":
                self.assertNotIn("SignedUninstaller", _job(name), name)

    def test_the_script_asks_for_it_only_when_the_folder_is_named(self):
        lines = [line for line in ISS.read_text(encoding="utf-8").splitlines()
                 if line and not line.startswith(";")]
        start = lines.index("#ifdef SignedUninstallerDir")
        self.assertEqual(lines[start:start + 4], [
            "#ifdef SignedUninstallerDir", "SignedUninstaller=yes",
            "SignedUninstallerDir={#SignedUninstallerDir}", "#endif"])
        rest = "\n".join(lines[:start] + lines[start + 4:])
        self.assertNotIn("SignedUninstaller", rest)
        self.assertNotIn("SignTool", rest)

    @unittest.skipUnless(sys.platform == "win32" and shutil.which("pwsh"),
                         "Windows with PowerShell 7")
    def test_the_first_compile_may_end_in_one_way_only(self):
        """The step as GitHub runs it, with a stand-in for the compiler that
        writes some files and ends with some status."""
        job = _workflow()[_workflow().index("- name: Make the uninstaller to sign"):]
        body = re.search(r"run: \|\n((?: {8}.*\n)+)", job).group(1)
        e32, setup = r"dist\uninstaller\uninst-1.e32", r"dist\esolog-tail-windows-setup-1.2.3.exe"
        for status, written, passes in (
                (2, [e32], True),
                (2, [], False),  # it failed for another reason
                (2, [e32, r"dist\uninstaller\uninst-2.e32"], False),
                (2, [e32, setup], False),
                (1, [e32], False),
                (0, [e32, setup], False),  # the script no longer asks
                (0, [setup], False)):
            with self.subTest(status=status, written=written), \
                    tempfile.TemporaryDirectory() as tmp:
                work, tools = Path(tmp) / "work", Path(tmp) / "tools"
                for folder in (work / "dist", tools):
                    folder.mkdir(parents=True)
                (tools / "iscc.cmd").write_text("\n".join([
                    "@echo off", r"if not exist dist\uninstaller mkdir dist\uninstaller",
                    *(f"echo x> {name}" for name in written), f"exit /b {status}", ""]),
                    encoding="utf-8")
                script, output = Path(tmp) / "step.ps1", Path(tmp) / "output"
                script.write_text("$ErrorActionPreference = 'stop'\nSet-Location $env:WORK\n"
                                  + textwrap.dedent(body)
                                  + "\nif (Test-Path variable:\\LASTEXITCODE) { exit $LASTEXITCODE }\n",
                                  encoding="utf-8")
                done = _pwsh("-Command", ". $env:STEP", STEP=str(script), WORK=str(work),
                             VERSION="1.2.3", GITHUB_WORKSPACE=str(work), GITHUB_OUTPUT=str(output),
                             PATH=str(tools) + os.pathsep + os.environ["PATH"])
                said = done.stdout + done.stderr
                self.assertEqual(done.returncode == 0, passes, said)
                self.assertEqual("::error::" in said, not passes, said)
                file = output.read_text(encoding="utf-8") if output.is_file() else ""
                self.assertEqual(file.strip().endswith(e32), passes, said)


class TestThePublisherIsOneName(unittest.TestCase):

    def test_the_installer_the_app_and_the_checks_name_the_same(self):
        """Windows shows the certificate's name at the installer's start,
        AppPublisher under Installed apps, and the company in a file's
        details. Up to 0.88.0 the installer said another than its signature,
        and the app said none."""
        names = [re.search(pattern, path.read_text(encoding="utf-8")).group(1) for path, pattern in (
            (ISS, r'#define AppPublisher "(.*)"'),
            (SPEC, r"StringStruct\('CompanyName', '(.*)'\)"),
            (SCRIPT, r"\$Publisher = '(.*)'"),
            (DETAILS, r"\$Publisher = '(.*)'"))]
        self.assertEqual(names, ["FlatMap IT Pty Ltd"] * 4)

    def test_both_files_get_the_apps_version(self):
        self.assertIn("\nVersionInfoVersion={#AppVersion}\n", ISS.read_text(encoding="utf-8"))
        spec = SPEC.read_text(encoding="utf-8")
        self.assertIn("from version import __version__, __version_info__\n", spec)
        self.assertIn("StringStruct('FileVersion', __version__)", spec)
        self.assertIn("    version=_version_details,\n", spec)

    def test_the_licence_has_the_line_the_app_shows(self):
        lines = re.findall(r"^Copyright .+$", (REPO / "LICENSE").read_text(encoding="utf-8"),
                           re.MULTILINE)
        self.assertEqual(len(lines), 1)

    def test_ci_reads_the_details_back_from_the_two_built_files(self):
        job = _job("build-windows")
        step = re.search(r"run: \.\\scripts\\check_version_details\.ps1 (.*)", job)
        for file in (r"dist\esolog-gui\esolog-gui.exe", r"dist\esolog-tail-windows-setup-"):
            self.assertIn(file, step.group(1))
        self.assertLess(job.index("iscc /DAppVersion="), step.start())


class TestOnlyTheSigningJobCanSign(unittest.TestCase):

    def test_one_job_has_the_environment_and_the_token(self):
        for name in facts.workflow_jobs(_workflow()):
            job = _job(name)
            signs = name == "sign-windows"
            self.assertEqual("environment: release-signing" in job, signs, name)
            self.assertEqual("id-token: write" in job, signs, name)
            self.assertEqual("secrets.AZURE_" in job, signs, name)

    def test_the_signing_job_installs_and_runs_nothing_from_outside(self):
        """Of Python it runs the tag's guard alone, which needs no package."""
        job = _job("sign-windows")
        for word in ("pip", "PyInstaller", "SELF_CHECK", "check_installer"):
            self.assertNotIn(word, job)
        self.assertEqual(re.findall(r"python \S+", job), ["python scripts/release_guard.py"])
        self.assertEqual(job.count("cache-dependencies: false"), 3)

    def test_every_action_of_the_signing_job_is_pinned_to_a_commit(self):
        """The right to sign is the job's, so any step of it could use it."""
        uses = facts.workflow_uses(_workflow())
        signing = [use for use in uses if use[0] == "sign-windows"]
        self.assertEqual([use for use in signing if not use[3]], [])
        self.assertEqual([use[1] for use in signing if use[1].startswith("azure/")],
                         ["azure/login"] + ["azure/artifact-signing-action"] * 3)
        self.assertEqual({use[0] for use in uses if use[1].startswith("azure/")}, {"sign-windows"})

    def test_a_tag_is_checked_before_the_job_can_sign(self):
        job = _job("sign-windows")
        guard = job.index("run: python scripts/release_guard.py $env:GITHUB_REF_NAME $env:GITHUB_SHA")
        self.assertLess(guard, job.index("uses: azure/login@"))
        self.assertIn("if: startsWith(github.ref, 'refs/tags/')\n", job[:guard])
        self.assertIn("fetch-depth: 0\n", job[:guard])

    def test_a_pull_request_signs_nothing(self):
        condition = re.search(r"if: \$\{\{ (.*) \}\}", _job("sign-windows")).group(1)
        self.assertEqual(condition, "startsWith(github.ref, 'refs/tags/') || "
                                    "(github.event_name == 'workflow_dispatch' && "
                                    "github.ref == 'refs/heads/main')")


@unittest.skipUnless(sys.platform == "win32" and shutil.which("pwsh"), "Windows with PowerShell 7")
class TestCheckSignatures(unittest.TestCase):
    """The script against files this machine has: python.exe, which python.org
    signs and time stamps, and a file with no signature."""

    def _run(self, *args):
        return _pwsh("-File", str(SCRIPT), *args)

    def test_a_file_with_no_signature_fails(self):
        result = self._run(str(REPO / "README.md"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("the signature is not good", result.stderr + result.stdout)

    def test_a_file_that_is_not_there_fails(self):
        self.assertNotEqual(self._run(str(REPO / "no-such-file.exe")).returncode, 0)

    def test_a_good_signature_passes_for_its_publisher_only(self):
        signed = Path(sys.base_prefix) / "python.exe"
        # In the environment: what follows -Command is run, a path included
        name = _pwsh(
            "-Command",
            "$s = Get-AuthenticodeSignature -FilePath $env:SIGNED; if ($s.Status -eq 'Valid' -and "
            "$s.TimeStamperCertificate) { $s.SignerCertificate.GetNameInfo('SimpleName', $false) }",
            SIGNED=str(signed)).stdout.strip()
        if not name:
            self.skipTest("this Python is not signed")
        passed = self._run(str(signed), "-Publisher", name)
        self.assertEqual(passed.returncode, 0, passed.stderr)
        other = self._run(str(signed))
        self.assertNotEqual(other.returncode, 0)
        self.assertIn("not by 'FlatMap IT Pty Ltd'", other.stderr + other.stdout)


@unittest.skipUnless(sys.platform == "win32" and shutil.which("pwsh"), "Windows with PowerShell 7")
class TestCheckVersionDetails(unittest.TestCase):
    """The script against a file with no version details, as the app was up
    to 0.88.0, and python.exe, which has its own. CI gives it the two built
    files, which must pass."""

    def _faults(self, *args) -> list[str]:
        done = _pwsh("-File", str(DETAILS), *args)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        return [line.split(": ", 1)[1] for line in done.stdout.splitlines()[1:] if line]

    def test_a_file_with_no_details_fails_on_each(self):
        self.assertEqual(self._faults("1.2.3", str(REPO / "README.md")), [
            "its company is '', not 'FlatMap IT Pty Ltd'", "its product is '', not 'ESO Log Tail'",
            "it has no description", "its file version is '' (0.0.0.0), not '1.2.3'"])

    def test_another_programs_details_are_not_the_apps(self):
        faults = self._faults("1.2.3", str(Path(sys.base_prefix) / "python.exe"))
        self.assertEqual(len(faults), 3, faults)
        self.assertIn("Python Software Foundation", faults[0])
        named = self._faults("1.2.3", str(Path(sys.base_prefix) / "python.exe"),
                             "-Publisher", "Python Software Foundation", "-Product", "Python")
        self.assertEqual(named, faults[2:])
        self.assertIn("its file version is", named[0])

    def test_a_file_that_is_not_there_fails(self):
        self.assertNotEqual(_pwsh("-File", str(DETAILS), "1.2.3",
                                  str(REPO / "no-such-file.exe")).returncode, 0)


if __name__ == "__main__":
    unittest.main()
