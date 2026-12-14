#!/usr/bin/env python3
"""The command that traces the game's maps (scripts/extract_map_outlines.py,
issue #416): what it traces again and what it never loses, with a made-up
client and a made-up tracer. CI has neither the game nor numpy and OpenCV."""

import contextlib
import io
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import extract_map_outlines as outlines

try:
    import cv2  # noqa: F401
    import numpy as np
    import PIL  # noqa: F401
    HAVE_TRACER = True
except ImportError:
    HAVE_TRACER = False

OLD, NEW = [[0, 0, 5, 5]], [[0, 0, 9, 9]]


def told(*args, **more):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        outlines.tell(*args, **more)
    return out.getvalue()


class TestRefresh(unittest.TestCase):

    def setUp(self):
        self.client = {"a/one": "h1", "a/two": "h2", "b/three": "h3"}
        self.lines = {key: OLD for key in self.client}
        self.art = {key: outlines.mark(tiles, "plan", OLD, False) for key, tiles in self.client.items()}
        self.asked = []
        self.shown = []

    def _refresh(self, results=None, table=None, **more):
        """Refresh with a tracer that gives NEW for every map but those in
        *results*: {key: walls}, None for a failure, 'lost' for no result."""
        table = table or {}

        def trace(keys):
            for key in keys:
                self.asked.append(key)
                walls = (results or {}).get(key, NEW)
                if walls != "lost":
                    yield key, table.get(key, "plan"), walls, "" if walls is not None else "ValueError: odd", "art"
        return outlines.refresh(self.client, self.lines, self.art, trace, table=table,
                                show=lambda *seen: self.shown.append(seen), **more)

    def test_nothing_changed_traces_nothing(self):
        report = self._refresh()
        self.assertEqual((self.asked, report.due, report.changed), ([], [], []))

    def test_new_and_changed_maps_only(self):
        self.client |= {"a/two": "h2b", "c/four": "h4"}
        report = self._refresh()
        self.assertEqual(self.asked, ["a/two", "c/four"])
        self.assertEqual(report.changed, ["a/two", "c/four"])
        self.assertEqual(self.lines, {"a/one": OLD, "a/two": NEW, "b/three": OLD, "c/four": NEW})
        self.assertEqual(self.art["a/two"][:2], ["h2b", "plan"])
        self.assertEqual(self.art["c/four"][:2], ["h4", "plan"])
        self.assertEqual(self._refresh().due, [])
        self.assertEqual(self.shown, [("a/two", "plan", "art", OLD, NEW), ("c/four", "plan", "art", None, NEW)])

    def test_changed_art_with_the_same_walls(self):
        """The map is not asked again, and no outline has changed, so the
        table keeps its date."""
        self.client["a/two"] = "h2b"
        report = self._refresh({"a/two": OLD})
        self.assertEqual((report.changed, report.same, self.shown), ([], ["a/two"], []))
        self.assertEqual(self._refresh().due, [])

    def test_all(self):
        self.assertEqual(self._refresh(everything=True).changed, sorted(self.client))

    def test_a_new_map_without_walls_has_an_empty_outline(self):
        self.client["c/four"] = "h4"
        self.assertEqual(self._refresh({"c/four": []}).changed, ["c/four"])
        self.assertEqual(self.lines["c/four"], [])
        self.assertEqual(self._refresh().due, [])

    # the four ways an outline could be lost

    def _kept(self, walls, field, line):
        """a/one gives *walls*; a/two is traced as it should be. Once after a
        patch and once with --all, where the tiles are the same as before."""
        for everything in (False, True):
            with self.subTest(everything=everything):
                self.setUp()
                if not everything:
                    self.client |= {"a/one": "h1b", "a/two": "h2b"}
                report = self._refresh({"a/one": walls}, everything=everything)
                self.assertEqual(getattr(report, field), [("a/one", "ValueError: odd") if field == "failed" else "a/one"])
                self.assertIn("a/two", report.changed)
                self.assertNotIn("a/one", report.changed + report.same)
                self.assertEqual(self.lines["a/one"], OLD)
                self.assertEqual(report.stale(self.lines), ["a/one"])
                self.assertIn(line, told(report, self.client, self.lines, table={}))
                self.assertEqual(self._refresh().due, ["a/one"], "asked again at the next run")
                self.assertEqual(self.lines["a/one"], NEW)
                self.assertEqual(self._refresh().due, [])

    def test_a_map_that_cannot_be_extracted_keeps_its_outline(self):
        self._kept("lost", "lost", "1 could not be extracted and kept their old outline:\n  a/one\n")

    def test_a_map_that_makes_the_tracer_fail_keeps_its_outline(self):
        self._kept(None, "failed", "1 made the tracer fail:\n  a/one (kept its old outline): ValueError: odd\n")

    def test_a_map_that_comes_back_without_walls_keeps_its_outline(self):
        self._kept([], "emptied", "1 came back without a wall and kept their old outline:\n  a/one\n")

    def test_a_map_that_comes_back_without_walls_is_shown(self):
        self._refresh({"a/one": []}, everything=True)
        self.assertIn(("a/one", "plan", "art", OLD, []), self.shown)

    def test_a_new_map_out_of_reach_is_no_failure(self):
        """Five maps are, at every run."""
        self.client["c/four"] = "h4"
        report = self._refresh({"c/four": "lost"})
        self.assertEqual((report.lost, report.stale(self.lines)), (["c/four"], []))
        self.assertIn("1 could not be extracted and have none:\n  c/four\n",
                      told(report, self.client, self.lines, table={}))

    def test_a_line_taken_out_by_hand_takes_the_mark_along(self):
        del self.client["b/three"], self.lines["b/three"]
        self._refresh()
        self.assertEqual(sorted(self.art), ["a/one", "a/two"])

    def test_a_map_that_left_the_client_keeps_its_outline(self):
        del self.client["b/three"]
        for everything in (False, True):
            report = self._refresh(everything=everything)
            self.assertEqual(report.gone, ["b/three"])
            self.assertEqual(self.lines["b/three"], OLD)
        gone = "1 are no longer in the client and kept their outline:\n  b/three\n"
        self.assertIn(gone, told(report, self.client, self.lines, table={}))
        short = told(report, self.client, self.lines, incomplete=["b/three"], table={})
        self.assertIn("1 lack some of their tiles:\n  b/three (kept its old outline)\n", short)
        self.assertNotIn("no longer in the client", short)

    def test_a_new_map_that_fails_has_none(self):
        self.client["c/four"] = "h4"
        report = self._refresh({"c/four": None})
        self.assertNotIn("c/four", self.lines)
        self.assertIn("c/four (has none): ValueError: odd", told(report, self.client, self.lines, table={}))
        self.assertEqual(self._refresh().due, ["c/four"])

    def test_a_line_taken_out_by_hand_accepts_that_the_walls_are_gone(self):
        del self.lines["a/two"]
        self.assertEqual(self._refresh({"a/two": []}).changed, ["a/two"])
        self.assertEqual(self.lines["a/two"], [])
        again = self._refresh({"a/two": []}, everything=True)
        self.assertEqual((again.emptied, again.same), ([], ["a/two"]))

    def test_one_file_put_back_alone_traces_its_maps_again(self):
        self.client["a/two"] = "h2b"
        self._refresh()
        self.lines["a/two"] = OLD       # git checkout data/maps/outlines.json
        self.assertEqual(self._refresh().due, ["a/two"])

    # the table of maps sorted wrongly

    def test_a_line_added_changed_or_removed_traces_that_map_again(self):
        for table in ({"a/two": "painted"}, {"a/two": "plan"}, {}):
            with self.subTest(table=table):
                self.assertEqual(self._refresh(table=table).due, ["a/two"])
                self.assertEqual(self.art["a/two"], outlines.mark("h2", table.get("a/two", "plan"), NEW, bool(table)))
                self.assertEqual(self._refresh(table=table).due, [])

    def test_a_line_for_no_map_is_named(self):
        self.assertRegex(told(self._refresh(), self.client, self.lines, table={"a/typo": "plan"}), "SORTED.*\n  a/typo")


class TestFiles(unittest.TestCase):

    def test_written_and_read_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "maps" / "outlines.json"
            self.assertEqual(outlines.read(path), ({}, ""))
            outlines.write(path, {"b/two": [], "a/one": OLD}, "2026-12-14")
            self.assertEqual(path.read_bytes(), b'{\n"generated":"2026-12-14",\n"maps":{\n'
                                                b'"a/one":[[0,0,5,5]],\n"b/two":[]\n}}\n')
            self.assertEqual(outlines.read(path), ({"a/one": OLD, "b/two": []}, "2026-12-14"))

            self.assertEqual([file.name for file in path.parent.iterdir()], ["outlines.json"])

    def test_the_two_files_belong_together(self):
        """One was not put back, or merged, without the other."""
        (lines, date), (art, _) = outlines.read(outlines.OUTLINES), outlines.read(outlines.ART)
        self.assertEqual(sorted(lines), sorted(art))
        odd = [key for key, walls in lines.items()
               if art[key] != outlines.mark(art[key][0], art[key][1], walls, len(art[key]) > 3)]
        self.assertEqual(odd, [])
        self.assertRegex(date, r"^\d{4}-\d\d-\d\d$")

    def test_the_command_has_traced_the_maps_of_the_tables_by_hand(self):
        art, _ = outlines.read(outlines.ART)
        for key, kind in outlines.SORTED.items():
            self.assertIn(kind, ("plan", "painted"))
            self.assertEqual((art[key][1], art[key][3:]), (kind, ["table"]), key)
        self.assertEqual(len(outlines.SHEET_PLANS), 117)
        for key in outlines.SHEET_PLANS:
            self.assertEqual(art[key][1], "plan", key)

    def test_the_command_loads_without_the_tracer(self):
        """The requirements of the builds have neither numpy nor OpenCV."""
        code = ("import sys; sys.modules['numpy'] = sys.modules['cv2'] = None; "
                "sys.path.insert(0, 'scripts'); import extract_map_outlines")
        done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)


class TestMain(unittest.TestCase):
    """The run as a whole, with a made-up client."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.tiles = {"a/one": "h1", "a/two": "h2"}
        self.walls = {"a/one": OLD, "a/two": OLD}
        outlines.write(self.tmp / "outlines.json", self.walls, "2026-01-01")
        outlines.write(self.tmp / "art.json", {k: outlines.mark(h, "plan", OLD, False) for k, h in self.tiles.items()})

    def _run(self, *argv):
        """(exit code, the table's date, its maps, what was asked)."""
        test, asked = self, []

        class Client:
            def __init__(self, *_args):
                self.prints, self.incomplete = test.tiles, []

            def trace(self, keys):
                asked.extend(keys)
                for key in keys:
                    if test.walls[key] != "lost":
                        yield key, "plan", test.walls[key], "", None
        with (mock.patch.multiple(outlines, OUTLINES=self.tmp / "outlines.json", ART=self.tmp / "art.json",
                                  PICTURES=self.tmp, Client=Client, SORTED={}),
              mock.patch.object(outlines.Pictures, "show"),
              mock.patch.multiple(outlines.icons, find_extractor=mock.Mock(), find_eso_dir=mock.MagicMock()),
              contextlib.redirect_stdout(io.StringIO())):
            code = outlines.main(list(argv))
        maps, date = outlines.read(self.tmp / "outlines.json")
        return code, date, maps, asked

    def test_nothing_changed(self):
        before = [(self.tmp / name).read_bytes() for name in ("outlines.json", "art.json")]
        self.assertEqual(self._run(), (0, "2026-01-01", self.walls, []))
        self.assertEqual([(self.tmp / name).read_bytes() for name in ("outlines.json", "art.json")], before)

    def test_new_walls_date_the_table(self):
        self.tiles["a/two"], self.walls["a/two"] = "h2b", NEW
        code, date, maps, asked = self._run()
        self.assertEqual((code, maps["a/two"], asked), (0, NEW, ["a/two"]))
        self.assertGreater(date, "2026-01-01")
        self.assertEqual(self._run()[3], [], "the new tiles are known now")

    def test_new_tiles_with_the_same_walls_do_not(self):
        self.tiles["a/two"] = "h2b"
        self.assertEqual(self._run(), (0, "2026-01-01", self.walls, ["a/two"]))
        self.assertEqual(self._run()[3], [])

    def test_all(self):
        self.assertEqual(self._run("--all"), (0, "2026-01-01", self.walls, ["a/one", "a/two"]))

    def test_a_failure_is_the_exit_code_and_is_asked_again(self):
        for walls in (None, [], "lost"):
            with self.subTest(walls=walls):
                self.walls["a/two"] = walls
                code, date, maps, _asked = self._run("--all")
                self.assertEqual((code, date, maps["a/two"]), (1, "2026-01-01", OLD))
                self.walls["a/two"] = OLD
                self.assertEqual(self._run()[3], ["a/two"])


class TestClient(unittest.TestCase):
    """The file table, as the extractor dumps it."""

    HEAD = "Index, ID1, FileIndex, Unk1, Size, ZSize, Hash, Offset, ZTyp, Arch, Unk2, Filename\n"
    AHEAD = 1000        # how far the extractor's counter runs ahead of the table's index

    def _client(self, names, hashes=None, sizes=None, offset=0):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        rows = "".join(f"{i}, 0, 0, 0, {(sizes or {}).get(i, 16):#x}, 0x8, {(hashes or {}).get(i, i):08x}, "
                       f"{offset + 64 * i:#x}, 0, 0, 0, {name}\n" for i, name in enumerate(names))
        (Path(tmp.name) / "mnf.txt").write_text(self.HEAD + rows, encoding="utf-8")
        with mock.patch.object(outlines.icons, "run_extractor", return_value=""):
            return outlines.Client(Path("x.exe"), Path("eso.mnf"), Path(tmp.name))

    def _extracting(self, missing=()):
        """The extractor, giving a file for each index but those *missing*;
        self.ranges has what it was asked."""
        self.ranges = []

        def run(_exe, args, _cwd, timeout=0):
            first, last = int(args[3]) - self.AHEAD, int(args[5]) - self.AHEAD
            self.ranges.append((first, last))
            folder = Path(args[1]) / "0"
            folder.mkdir(parents=True)
            for index in range(first, last + 1):
                if index not in missing:
                    (folder / f"{index}.dds").write_text("")
        return mock.patch.multiple(outlines.icons, run_extractor=run, calibrate_offset=lambda *_a: self.AHEAD)

    def test_a_map_is_a_whole_square_of_tiles(self):
        tiles = [f"\\Art\\maps\\Zone\\Whole_{n}.dds" for n in (1, 0, 3, 2)]
        short = [f"\\art\\maps\\zone\\short_{n}.dds" for n in range(3)]
        shifted = [f"\\art\\maps\\zone\\shifted_{n}.dds" for n in (1, 2, 3, 4)]
        client = self._client(["\\other.dds", *tiles, *short, *shifted, "\\art\\maps\\zone\\one_0.dds"])
        self.assertEqual(sorted(client.prints), ["zone/one", "zone/whole"])
        self.assertEqual(client.tiles["zone/whole"], [2, 1, 4, 3])
        self.assertEqual(client.incomplete, ["zone/shifted", "zone/short"])

    def test_the_hash_of_a_map(self):
        """Another picture in one tile changes it, as does another size or two
        tiles that swap places; a file that only moved in the archive does not."""
        names = [f"\\art\\maps\\zone\\{m}_{n}.dds" for m in "ab" for n in range(4)]
        before = self._client(names).prints
        self.assertEqual(before, self._client(names, offset=4096).prints)
        for change in ({"hashes": {5: 0xff}}, {"sizes": {5: 99}}, {"hashes": {5: 6, 6: 5}}):
            with self.subTest(change=change):
                after = self._client(names, **change).prints
                self.assertEqual(before["zone/a"], after["zone/a"])
                self.assertNotEqual(before["zone/b"], after["zone/b"])

    def test_extracting(self):
        """The tiles come in the order of their numbers, a map that lacks one
        is left out, and so is one at the far end of the table."""
        names = [*(f"\\art\\maps\\z\\near_{n}.dds" for n in (1, 0, 3, 2)), "\\art\\maps\\z\\lost_0.dds",
                 *["\\other.dds"] * 5, "\\art\\maps\\z\\far_0.dds"]
        with mock.patch.object(outlines, "FAR", 3):
            client = self._client(names)
        self.assertIn("z/far", client.prints)
        with self._extracting(missing={4}):
            files = client.extract(["z/near", "z/lost", "z/far", "z/unknown"])
        self.assertEqual({key: [int(f.stem) for f in tiles] for key, tiles in files.items()}, {"z/near": [1, 0, 3, 2]})
        self.assertEqual(self.ranges, [(0, 4)])

    def test_no_map_in_reach_starts_no_extractor(self):
        """The unreachable maps are asked for at every run: they must not
        fetch the parchment's plans each time."""
        with mock.patch.object(outlines, "FAR", 3):
            client = self._client(["\\art\\maps\\z\\near_0.dds", *["\\other.dds"] * 5, "\\art\\maps\\z\\far_0.dds"])
        with self._extracting(), mock.patch.object(outlines, "SHEET_PLANS", ["z/near"]):
            self.assertEqual(list(client.trace(["z/far"])), [])
        self.assertEqual(self.ranges, [])

    def _traced(self, plans, missing=()):
        """The jobs trace() makes for z/a and z/b, and the plans of its parchment."""
        client = self._client([f"\\art\\maps\\z\\{m}_0.dds" for m in "abcd"])
        job = mock.MagicMock()
        pool = mock.MagicMock()
        pool.__enter__.return_value.map = lambda _work, jobs, chunksize: list(jobs)
        package = mock.MagicMock(job=job)
        with (self._extracting(missing), mock.patch.object(outlines, "SHEET_PLANS", plans),
              mock.patch.dict(sys.modules, {"map_tracer": package, "map_tracer.job": job}),
              mock.patch.object(outlines, "ProcessPoolExecutor", return_value=pool),
              mock.patch.object(outlines, "check_versions"),
              contextlib.redirect_stdout(io.StringIO())):
            jobs = list(client.trace(["z/a", "z/b"], table={"z/b": "painted"}))
        (sheet,), _ = job.sheet_from.call_args
        return [(key, kind, [f.stem for f in files]) for key, kind, files, _grid in jobs], [f[0].stem for f in sheet]

    def test_other_versions_than_the_pinned_stop_the_run(self):
        pins = dict(line.split("==") for line in outlines.PINS.read_text(encoding="utf-8").split() if "==" in line)
        self.assertEqual(sorted(pins), ["Pillow", "numpy", "opencv-python-headless"])
        with mock.patch.object(outlines.importlib.metadata, "version", side_effect=pins.get):
            outlines.check_versions()
        missing = outlines.importlib.metadata.PackageNotFoundError
        for found in (missing, lambda name: pins[name] if name != "numpy" else "1.0"):
            with mock.patch.object(outlines.importlib.metadata, "version", side_effect=found):
                with self.assertRaisesRegex(SystemExit, "numpy"):
                    outlines.check_versions()
                client = self._client(["\\art\\maps\\z\\a_0.dds"])
                with self._extracting(), self.assertRaises(SystemExit):
                    list(client.trace(["z/a"]))
                self.assertEqual(self.ranges, [], "stopped before anything was extracted")

    def test_the_kind_sorted_gives_is_the_tracers(self):
        self.assertEqual(self._traced(["z/c", "z/d"]),
                         ([("z/a", None, ["0"]), ("z/b", "painted", ["1"])], ["2", "3"]))

    def test_plans_missing_from_the_parchment(self):
        self.assertEqual(self._traced(["z/c", "z/d"], missing={3})[1], ["2"])
        with self.assertRaises(SystemExit):
            self._traced(["z/c", "z/d"], missing={2, 3})


@unittest.skipUnless(HAVE_TRACER, "numpy, OpenCV and Pillow (requirements-maps.txt) are not installed")
class TestJob(unittest.TestCase):

    def _packed(self, *line, size=768):
        from map_tracer import job
        return job.packed([np.array(line, float)], size, 2047)

    def test_a_ring_stays_closed(self):
        ring = [(100, 100), (300, 100), (500, 100), (500, 500), (100, 500), (100, 100)]
        (wall,) = self._packed(*ring)
        self.assertEqual(len(wall), 10, "the point on the straight is gone")
        self.assertEqual((sum(wall[2::2]), sum(wall[3::2])), (0, 0))

    def test_thinned_by_a_pixel_at_most(self):
        for bend, kept in ((0.8, 4), (1.3, 6)):
            with self.subTest(bend=bend):
                (wall,) = self._packed((100, 100), (300, 100 + bend), (500, 100))
                self.assertEqual(len(wall), kept)

    def test_a_closed_wall_that_encloses_nothing_is_left_out(self):
        from map_tracer import job
        for ring in ([(100, 100), (103, 103), (100, 100)],
                     [(100, 100), (100.1, 101), (100.1, 100), (100, 100)]):
            with self.subTest(ring=ring):
                self.assertEqual(job.packed([np.array(ring, float)], 768, 2047), [])
        self.assertEqual(len(self._packed((100, 100), (103, 103))), 1, "an open line of two points stays")

    def test_a_small_ring_is_not_thinned_away(self):
        (wall,) = self._packed((100, 100), (100.9, 100), (100.9, 100.9), (100, 100))
        self.assertGreaterEqual(len(wall), 6)

    def _tiles(self, *colours):
        from PIL import Image
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        files = []
        for i, colour in enumerate(colours):
            files.append(Path(tmp.name) / f"{i}.png")
            Image.new("RGB", (8, 8), colour).save(files[-1])
        return files

    def test_the_tiles_run_row_by_row(self):
        from map_tracer import job
        img = job.stitched(self._tiles("red", "lime", "blue", "white"))
        self.assertEqual([img[y, x].tolist() for y, x in ((0, 0), (0, 15), (15, 0), (15, 15))],
                         [[0, 0, 255], [0, 255, 0], [255, 0, 0], [255, 255, 255]])

    def test_a_tracer_that_breaks_costs_one_map(self):
        from map_tracer import job
        broken = types.ModuleType("brokentracer")

        def trace(_img, _sheet, _kind):
            raise ZeroDivisionError("odd")
        broken.trace = trace
        self.addCleanup(setattr, job, "_trace", None)
        with mock.patch.dict(sys.modules, {"brokentracer": broken}):
            job.start(None, "brokentracer")
        key, _kind, walls, why, thumb = job.outline(("a/one", None, self._tiles("red"), 2047))
        self.assertEqual((key, walls, why), ("a/one", None, "ZeroDivisionError: odd"))
        self.assertIsNotNone(thumb)
        self.assertIsNone(job.outline(("a/one", None, [Path(__file__)], 2047))[2], "a tile that is no picture")

    def test_the_kind_chooses_the_tracer(self):
        import map_tracer
        with (mock.patch.object(map_tracer.plan, "walls", return_value="plan's"),
              mock.patch.object(map_tracer.paint, "walls", return_value="paint's"),
              mock.patch.object(map_tracer, "kind_of", return_value="painted")):
            self.assertEqual([map_tracer.trace(None, None, kind) for kind in ("plan", "painted", None)],
                             [("plan", "plan's"), ("painted", "paint's"), ("painted", "paint's")])

    def test_the_sheets_of_pictures(self):
        from map_tracer import job
        with tempfile.TemporaryDirectory() as tmp:
            sheets = job.Sheets(Path(tmp) / "today", 2047)
            for i in range(job.COLUMNS * job.ROWS + 1):
                sheets.add(f"a/{i}", np.zeros((job.THUMB, job.THUMB, 3), np.uint8), None, NEW)
            sheets.close()
            self.assertEqual([p.name for p in sheets.pages], ["changes-001.jpg", "changes-002.jpg"])
            self.assertTrue(all(p.stat().st_size for p in sheets.pages))

    def test_a_line_just_over_the_edge_is_cut_there(self):
        (wall,) = self._packed((-2, 100), (770, 100))
        self.assertEqual(wall, [0, 267, 2047, 0])

    def test_a_line_that_leaves_the_map_is_an_error(self):
        for bad in (-20, 800, float("nan")):
            with self.assertRaises(ValueError):
                self._packed((bad, 100), (300, 100))


if __name__ == "__main__":
    unittest.main()
