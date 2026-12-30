"""scripts/capture_screenshots.py draws real players into pictures that the
repository publishes. What it refuses to write there (issue #637)."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "capture_screenshots", ROOT / "scripts" / "capture_screenshots.py")
capture = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(capture)


class TestNamesInRepository(unittest.TestCase):
    LOG = Path("D:/esologs/splits/261104200512-Sunspire-vet.log")

    def test_a_real_log_without_hidden_names_is_refused_anywhere_in_the_repository(self):
        for out in (capture.PICTURES, ROOT / "docs", ROOT, ROOT / "docs" / "screencaps" / "new"):
            with self.subTest(out=out):
                self.assertIn("--hide-names", capture.names_in_repository(self.LOG, out, False))

    def test_a_path_that_leads_back_into_the_repository_is_refused(self):
        self.assertTrue(capture.names_in_repository(
            self.LOG, ROOT / ".." / ROOT.name / "docs" / "screencaps", False))

    def test_another_checkout_is_refused_and_another_repository_is_not(self):
        with tempfile.TemporaryDirectory() as folder:
            pictures = Path(folder) / "docs" / "screencaps"
            # A home folder can be a repository of its own
            (Path(folder) / ".git").mkdir()
            self.assertEqual(capture.names_in_repository(self.LOG, pictures, False), "")
            (Path(folder) / "scripts").mkdir()
            (Path(folder) / "scripts" / "capture_screenshots.py").touch()
            self.assertIn("--hide-names", capture.names_in_repository(self.LOG, pictures, False))

    def test_the_fixture_with_a_split_folder_needs_hidden_names(self):
        # The Instance tab shows the folder, which can name the machine's user
        self.assertIn("--split-dir", capture.names_in_repository(
            capture.FIXTURE, capture.PICTURES, False, "C:/Users/somebody/splits"))
        self.assertEqual(capture.names_in_repository(
            capture.FIXTURE, capture.PICTURES, True, "C:/Users/somebody/splits"), "")

    def test_hidden_names_the_fixture_and_a_folder_outside_are_let_through(self):
        with tempfile.TemporaryDirectory() as outside:
            self.assertEqual(capture.names_in_repository(self.LOG, Path(outside), False), "")
        self.assertEqual(capture.names_in_repository(self.LOG, capture.PICTURES, True), "")
        self.assertEqual(capture.names_in_repository(capture.FIXTURE, capture.PICTURES, False), "")

    def test_the_command_stops_before_it_makes_a_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "real.log"
            log.write_text("5,BEGIN_LOG,1755729685851,15,\"NA Megaserver\",\"en\",\"eso.live.12.1\"\n",
                           encoding="utf-8")
            out = ROOT / "docs" / "never-made-637"
            argv = ["capture_screenshots.py", "--log", str(log), "--out", str(out)]
            # The folder's making is what comes next: were nothing refused, the
            # test would end there and not start the app
            with mock.patch("sys.argv", argv), \
                    mock.patch.object(Path, "mkdir", side_effect=AssertionError("it went on")), \
                    self.assertRaises(SystemExit) as stopped:
                capture.main()
            self.assertIn("--hide-names", str(stopped.exception.code))
            self.assertFalse(out.exists())

    def test_the_readmes_picture_is_let_through_since_it_hides_the_names_itself(self):
        argv = ["capture_screenshots.py", "--replay", "--log", str(self.LOG)]
        with mock.patch("sys.argv", argv), \
                mock.patch.object(Path, "mkdir", side_effect=InterruptedError("it went on")), \
                self.assertRaises(InterruptedError):
            capture.main()


if __name__ == "__main__":
    unittest.main()
