"""The Windows files a release carries are the signed ones, and only the job
that signs can sign (.github/workflows/build-installers.yml)."""

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "check_signatures.ps1"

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

    def test_the_app_is_signed_before_it_is_packed_and_the_installer_after(self):
        job = _job("sign-windows")
        steps = [job.index(part) for part in (
            r"files: ${{ github.workspace }}\dist\esolog-gui\esolog-gui.exe",
            "iscc ",
            r"files: ${{ github.workspace }}\dist\esolog-tail-windows-setup-",
            "Compress-Archive",
            "name: signed-windows-setup")]
        self.assertEqual(steps, sorted(steps))

    def test_every_signature_has_a_time_stamp(self):
        """The certificates last three days."""
        job = _job("sign-windows")
        signings = job.count("uses: azure/artifact-signing-action@")
        self.assertEqual(signings, 2)
        self.assertEqual(job.count("timestamp-rfc3161: http://timestamp.acs.microsoft.com"), signings)

    def test_the_signed_files_are_checked_as_the_unsigned_ones_are(self):
        job = _job("check-signed-windows")
        self.assertIn(r".\scripts\check_signatures.ps1 ", job)
        self.assertIn("python scripts/check_installer_update.py ", job)
        limit = re.compile(r"timeout-minutes: (\d+)\n\s+run: python scripts/check_installer_update")
        self.assertEqual(limit.search(job).group(1), limit.search(_job("build-windows")).group(1))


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
        self.assertEqual(job.count("cache-dependencies: false"), 2)

    def test_every_action_of_the_signing_job_is_pinned_to_a_commit(self):
        """The right to sign is the job's, so any step of it could use it."""
        uses = facts.workflow_uses(_workflow())
        signing = [use for use in uses if use[0] == "sign-windows"]
        self.assertEqual([use for use in signing if not use[3]], [])
        self.assertEqual([use[1] for use in signing if use[1].startswith("azure/")],
                         ["azure/login", "azure/artifact-signing-action", "azure/artifact-signing-action"])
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

    def _pwsh(self, *args, **more):
        return subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", *args], timeout=60, check=False,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              env={**os.environ, **more})

    def _run(self, *args):
        return self._pwsh("-File", str(SCRIPT), *args)

    def test_a_file_with_no_signature_fails(self):
        result = self._run(str(REPO / "README.md"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("the signature is not good", result.stderr + result.stdout)

    def test_a_file_that_is_not_there_fails(self):
        self.assertNotEqual(self._run(str(REPO / "no-such-file.exe")).returncode, 0)

    def test_a_good_signature_passes_for_its_publisher_only(self):
        signed = Path(sys.base_prefix) / "python.exe"
        # In the environment: what follows -Command is run, a path included
        name = self._pwsh(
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


if __name__ == "__main__":
    unittest.main()
