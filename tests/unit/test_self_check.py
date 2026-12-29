#!/usr/bin/env python3
"""The bundle's check of its own data (self_check, issue #237): every table
the spec bundles is read through the app's own loader, a bundle without one
fails naming it, and the GUI entry runs the check before anything else."""

import ast
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import esolog_gui
import self_check
from gui import picture_readers

REPO = Path(__file__).resolve().parents[2]
TARGETS = "data/skills/ability_targets.json"


def _bundle(root: Path, leave_out=()) -> Path:
    """The data of a bundle under *root*, laid out as PyInstaller lays it
    out: a copy of each table the check reads but those in *leave_out*, and
    one picture for each folder of them (an icon, an instance's art, a map
    in grey). The boss rooms' table comes with every picture it names."""
    for path, _probe in self_check.TABLES:
        if path in leave_out:
            continue
        source, target = REPO / path, root / path
        if source.is_dir():
            target.mkdir(parents=True)
            picture = next(file for file in sorted(source.rglob("*.*"))
                           if file.suffix in (".png", ".jpg", ".webp"))
            copy = target / picture.relative_to(source)
            copy.parent.mkdir(exist_ok=True)
            shutil.copyfile(picture, copy)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            if path == "data/maps/rooms.json":
                shutil.copytree(source.with_suffix(""), target.with_suffix(""), dirs_exist_ok=True)
    return root


class TestSelfCheck(unittest.TestCase):

    def setUp(self):
        # The probes fill the loaders' caches from whichever folder they read
        self.addCleanup(self_check.forget_loaded)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def _run(self, bundle=None):
        """(status, report) of a check of *bundle* as a frozen build sees it
        (sys._MEIPASS), or of the repository's data/."""
        out = io.StringIO()
        if bundle is None:
            status = self_check.run(out)
        else:
            with mock.patch.object(sys, "_MEIPASS", str(bundle), create=True):
                status = self_check.run(out)
        return status, out.getvalue()

    def test_the_repository_data_passes(self):
        status, report = self._run()
        self.assertEqual(status, 0, report)
        lines = report.splitlines()
        self.assertEqual(len(lines), len(self_check.TABLES) + 3)
        self.assertIn("(run from source)", lines[0])
        for path, _probe in self_check.TABLES:
            self.assertRegex(report, rf"(?m)^ok     {re.escape(path)}: \S")
        self.assertIn(f"ok     {TARGETS}: ", report)
        self.assertIn("Impulse (28800) area", report)
        self.assertEqual(lines[-2], f"All {len(self_check.TABLES)} bundled tables loaded")
        self.assertEqual(lines[-1], "ok     picture formats: not checked, run from source")

    def test_a_bundle_with_every_table_passes(self):
        status, report = self._run(_bundle(self.tmp))
        self.assertEqual(status, 0, report)
        self.assertIn(str(self.tmp), report.splitlines()[0])

    def test_a_bundle_without_the_target_table_fails_naming_it(self):
        """The fault of issue #237: every other table is found."""
        status, report = self._run(_bundle(self.tmp, leave_out={TARGETS}))
        self.assertEqual(status, 1, report)
        self.assertIn(f"FAILED {TARGETS}: not found, or empty", report)
        self.assertEqual(report.count("FAILED "), 1, report)
        self.assertEqual(report.splitlines()[-2],
                         f"1 of {len(self_check.TABLES)} bundled tables did not load: {TARGETS}")

    def test_an_empty_bundle_fails_every_table(self):
        status, report = self._run(self.tmp)
        self.assertEqual(status, 1)
        for path, _probe in self_check.TABLES:
            self.assertIn(f"FAILED {path}: ", report)

    def test_a_target_table_without_impulse_as_area_fails(self):
        _bundle(self.tmp, leave_out={TARGETS})
        (self.tmp / TARGETS).write_text(json.dumps({"area": [], "single": [28800]}), encoding="utf-8")
        status, report = self._run(self.tmp)
        self.assertEqual(status, 1, report)
        self.assertIn(f"FAILED {TARGETS}: ValueError: Impulse (28800) is not listed as an area "
                      "skill", report)

    def test_the_instances_art_is_found_where_the_app_reads_it(self):
        """Issue #249: the folder the window's art cache reads, its
        pictures counted, one that is no JPEG named, a bundle without the
        folder failed."""
        art = "data/art/instances"
        _status, report = self._run()
        self.assertIn(f"ok     {art}: 19 instances' art", report)
        _bundle(self.tmp)
        status, report = self._run(self.tmp)
        self.assertEqual(status, 0, report)
        self.assertIn(f"ok     {art}: 1 instances' art", report)
        (self.tmp / art / "manifest.json").write_text("{}", encoding="utf-8")  # no picture
        (self.tmp / art / "notes.jpg").write_bytes(b"not named by a zone id")
        self.assertIn(f"ok     {art}: 1 instances' art", self._run(self.tmp)[1])
        (self.tmp / art / "1121.jpg").write_bytes(b"<html>not a picture</html>")
        status, report = self._run(self.tmp)
        self.assertEqual(status, 1, report)
        self.assertIn(f"FAILED {art}: ValueError: 1121.jpg is not a JPEG", report)
        shutil.rmtree(self.tmp / art)
        status, report = self._run(self.tmp)
        self.assertEqual(status, 1, report)
        self.assertIn(f"FAILED {art}: not found, or empty", report)

    def test_the_grey_maps_are_found_where_the_app_reads_them(self):
        """Issue #438: each looked at, one that is no WebP named, a bundle
        without the folder failed."""
        grey = "data/maps/shades"
        self.assertRegex(self._run()[1], rf"(?m)^ok     {grey}: 3\d\d maps in grey$")
        _bundle(self.tmp)
        status, report = self._run(self.tmp)
        self.assertEqual(status, 0, report)
        self.assertIn(f"ok     {grey}: 1 maps in grey", report)
        (self.tmp / grey / "zone").mkdir()
        (self.tmp / grey / "zone" / "odd.webp").write_bytes(b"<html>not a picture</html>")
        status, report = self._run(self.tmp)
        self.assertEqual(status, 1, report)
        self.assertIn(f"FAILED {grey}: ValueError: odd.webp is not a WebP picture", report)
        shutil.rmtree(self.tmp / grey)
        self.assertIn(f"FAILED {grey}: not found, or empty", self._run(self.tmp)[1])

    def test_the_boss_rooms_are_found_with_both_their_pictures(self):
        """Issue #562: one picture gone or no WebP is named, and so is a
        bundle without the table."""
        rooms, table = self.tmp / "data" / "maps" / "rooms", "data/maps/rooms.json"
        self.assertRegex(self._run()[1], rf"(?m)^ok     {table}: \d+ boss rooms$")
        _bundle(self.tmp)
        picture = sorted(rooms.glob("*-tilted.webp"))[0]
        picture.write_bytes(b"<html>not a picture</html>")
        self.assertIn(f"FAILED {table}: ValueError: {picture.name} is not a WebP picture", self._run(self.tmp)[1])
        picture.unlink()
        status, report = self._run(self.tmp)
        self.assertEqual(status, 1, report)
        self.assertIn(f"FAILED {table}: FileNotFoundError", report)
        (self.tmp / table).unlink()
        self.assertIn(f"FAILED {table}: not found, or empty", self._run(self.tmp)[1])

    def test_the_changelog_is_found_where_the_app_reads_it(self):
        """Issue #290: the Recent changes window's file, beside data/; a
        bundle without it, or with one that names no release, fails."""
        import version
        _status, report = self._run()
        self.assertRegex(report, rf"(?m)^ok     CHANGELOG\.md: \d+ releases, the newest "
                                 rf"{re.escape(version.__version__)}$")
        status, report = self._run(_bundle(self.tmp, leave_out={"CHANGELOG.md"}))
        self.assertEqual(status, 1, report)
        self.assertIn("FAILED CHANGELOG.md: not found, or empty", report)
        self.assertEqual(report.count("FAILED "), 1, report)
        (self.tmp / "CHANGELOG.md").write_text("# Changelog\n\n## [Unreleased]\n- x\n",
                                               encoding="utf-8")
        self.assertIn("FAILED CHANGELOG.md: not found, or empty", self._run(self.tmp)[1])
        (self.tmp / "CHANGELOG.md").write_text("## [1.2.3] - 2027-01-01\n- x\n", encoding="utf-8")
        status, report = self._run(self.tmp)
        self.assertEqual(status, 0, report)
        self.assertIn("ok     CHANGELOG.md: 1 releases, the newest 1.2.3", report)

    def test_a_probe_that_raises_is_reported_not_raised(self):
        def broken():
            raise KeyError("sets")
        with mock.patch.object(self_check, "TABLES", (("data/sets/offense.json", broken),)):
            status, report = self._run()
        self.assertEqual(status, 1)
        self.assertIn("FAILED data/sets/offense.json: KeyError: 'sets'", report)

    def test_every_table_the_spec_bundles_is_checked(self):
        """A table added to the spec's datas needs an entry in TABLES. The
        icons and the instances' art (issue #249) are each checked as their
        folder: the app reads no file there but the pictures. So are the
        maps in grey (#438), a folder inside the maps'."""
        spec = (REPO / "esolog-tail.spec").read_text(encoding="utf-8")
        folders = ast.literal_eval(re.search(r"for d in (\([^)]*\))", spec).group(1))
        pictures = {"data/icons/abilities", "data/art/instances"}
        self.assertLessEqual(pictures, set(folders))
        bundled = pictures | set(re.findall(r"\('(data/[^']+)', 'data/", spec))
        # The changelog, bundled beside data/ (issue #290)
        bundled |= set(re.findall(r"\('([^'/]+\.md)', '\.'\)", spec))
        self.assertIn("CHANGELOG.md", bundled)
        for folder in folders:
            if folder not in pictures:
                bundled |= {path.relative_to(REPO).as_posix()
                            for path in (REPO / folder).glob("*.json")}
        bundled.add("data/maps/shades")
        self.assertIn("data/maps", folders)
        self.assertIn("data/version.json", bundled)
        self.assertEqual(sorted(bundled), sorted(path for path, _probe in self_check.TABLES))


class TestPictureFormats(unittest.TestCase):
    """A build reads the picture formats of its own readers and no other
    (issue #390): asked of the build's Qt, after the tables."""

    def setUp(self):
        self.addCleanup(self_check.forget_loaded)

    def _run(self, formats, frozen=True, left_in=()):
        """(status, the report's last line, the question put to Qt) of a
        check in a build whose Qt reads *formats* (a callable is called)
        and finds the plugins *left_in* that a build leaves out."""
        asked = mock.Mock(side_effect=formats if callable(formats) else lambda: list(formats))
        self.found = mock.Mock(return_value=list(left_in))
        out = io.StringIO()
        with mock.patch.object(sys, "frozen", frozen, create=True), \
                mock.patch.object(sys, "_MEIPASS", str(REPO), create=True), \
                mock.patch.object(picture_readers, "formats_read", asked), \
                mock.patch.object(picture_readers, "plugins_left_in", self.found):
            status = self_check.run(out)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[-2], f"All {len(self_check.TABLES)} bundled tables loaded", lines)
        return status, lines[-1], asked

    def test_a_build_with_its_own_readers_passes(self):
        status, line, asked = self._run(reversed(picture_readers.FORMATS))
        self.assertEqual(status, 0, line)
        self.assertEqual(line, "ok     picture formats: bmp, cur, ico, jfif, jpeg, jpg, pbm, pgm, "
                               "png, ppm, webp, xbm, xpm")
        asked.assert_called_once_with()

    def test_a_build_with_another_reader_fails_naming_its_formats(self):
        status, line, _asked = self._run([*picture_readers.FORMATS, "svgz", "gif", "svg"])
        self.assertEqual(status, 1, line)
        self.assertEqual(line, "FAILED picture formats: reads gif, svg, svgz, "
                               "which no reader of the build should")

    def test_a_build_without_a_reader_fails_naming_its_formats(self):
        left = [name for name in picture_readers.FORMATS if name not in ("jpeg", "jpg", "jfif")]
        status, line, _asked = self._run(left)
        self.assertEqual(status, 1, line)
        self.assertEqual(line, "FAILED picture formats: cannot read jfif, jpeg, jpg")

    def test_a_build_with_the_svg_icon_reader_fails_naming_the_file(self):
        """It adds no picture format, so the formats alone would pass."""
        status, line, _asked = self._run(picture_readers.FORMATS,
                                         left_in=["iconengines/qsvgicon.dll"])
        self.assertEqual(status, 1, line)
        self.assertEqual(line, "FAILED picture formats: holds iconengines/qsvgicon.dll, "
                               "which a build leaves out")
        self.found.assert_called_once_with()

    def test_both_faults_are_named(self):
        status, line, _asked = self._run(["png", "tga"])
        self.assertEqual(status, 1, line)
        self.assertTrue(line.startswith("FAILED picture formats: reads tga, which no reader of "
                                        "the build should; cannot read bmp, cur, "), line)

    def test_a_qt_that_cannot_be_asked_is_reported_not_raised(self):
        def broken():
            raise ImportError("no QtGui")
        status, line, _asked = self._run(broken)
        self.assertEqual(status, 1, line)
        self.assertEqual(line, "FAILED picture formats: ImportError: no QtGui")

    def test_from_source_qt_is_not_asked(self):
        """The developer's Qt holds every reader, and the suite's own."""
        status, line, asked = self._run(["png", "gif"], frozen=False)
        self.assertEqual(status, 0, line)
        self.assertEqual(line, "ok     picture formats: not checked, run from source")
        asked.assert_not_called()
        self.found.assert_not_called()

    def test_the_tables_still_decide_with_the_formats_right(self):
        out = io.StringIO()
        with mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "_MEIPASS", str(REPO / "no-such-bundle"), create=True), \
                mock.patch.object(picture_readers, "formats_read",
                                  return_value=list(picture_readers.FORMATS)), \
                mock.patch.object(picture_readers, "plugins_left_in", return_value=[]):
            self.assertEqual(self_check.run(out), 1)
        self.assertIn("ok     picture formats: bmp, ", out.getvalue().splitlines()[-1])


class TestTheGuiEntry(unittest.TestCase):

    def test_the_check_runs_before_the_crash_log_qt_or_the_config(self):
        with mock.patch.dict(os.environ, {esolog_gui.SELF_CHECK_VARIABLE: "1"}), \
                mock.patch.object(self_check, "run", return_value=1) as run, \
                mock.patch.object(esolog_gui, "_enable_crash_log",
                                  side_effect=AssertionError("the app went on to start")):
            self.assertEqual(esolog_gui.main(), 1)
        run.assert_called_once_with()

    def test_an_error_in_the_check_is_printed_not_raised(self):
        """A windowed build would show a raised one in a dialog."""
        out = io.StringIO()
        with mock.patch.dict(os.environ, {esolog_gui.SELF_CHECK_VARIABLE: "1"}), \
                mock.patch.object(self_check, "run", side_effect=ImportError("no module x")), \
                contextlib.redirect_stdout(out):
            self.assertEqual(esolog_gui.main(), 1)
        self.assertIn("ImportError: no module x", out.getvalue())

    def test_ci_runs_the_check_on_every_bundle(self):
        """The Windows and Linux builds and the macOS smoke test."""
        workflow = (REPO / ".github" / "workflows" / "build-installers.yml").read_text(encoding="utf-8")
        self.assertEqual(esolog_gui.SELF_CHECK_VARIABLE, "ESOLOG_TAIL_SELF_CHECK")
        self.assertEqual(workflow.count("ESOLOG_TAIL_SELF_CHECK=1 "), 3)


if __name__ == "__main__":
    unittest.main()
