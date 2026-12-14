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

from map_outlines import SHADE_PAPER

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


class Shelf(dict):
    """Grey pictures kept in memory, as extract_map_outlines.Shades keeps them."""

    def keys(self):
        return sorted(super().keys())

    def write(self, key, data):
        new = self.get(key) != data
        self[key] = data
        return new


class TestRefresh(unittest.TestCase):

    def setUp(self):
        self.shades, self.shaded = Shelf({"a/one": b"grey"}), []
        self.client = {"a/one": "h1", "a/two": "h2", "b/three": "h3"}
        self.lines = {key: OLD for key in self.client}
        self.art = {key: outlines.mark(tiles, "plan", OLD, False) for key, tiles in self.client.items()}
        self.asked = []
        self.shown = []

    def _refresh(self, results=None, table=None, **more):
        """Refresh with a tracer that gives NEW for every map but those in
        *results*: {key: walls}, None for a failure, 'lost' for no result.
        The maps that want a grey picture get self.grey."""
        table = table or {}

        def trace(keys, shaded):
            self.shaded.append(sorted(shaded))
            for key in keys:
                self.asked.append(key)
                walls = (results or {}).get(key, NEW)
                if walls != "lost":
                    yield (key, table.get(key, "plan"), walls, "" if walls is not None else "ValueError: odd",
                           "art", self.grey if key in shaded and walls is not None else None)
        return outlines.refresh(self.client, self.lines, self.art, trace, self.shades, table=table,
                                show=lambda *seen: self.shown.append(seen), **more)

    grey = b"grey"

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
        self.assertEqual(self.shown, [("a/two", "plan", "art", OLD, NEW, None),
                                      ("c/four", "plan", "art", None, NEW, b"grey")])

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
        self.assertIn(("a/one", "plan", "art", OLD, [], b"grey"), self.shown)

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

    # the grey pictures

    def test_a_picture_is_made_for_a_map_that_has_one_and_for_a_new_map(self):
        """a/two has none and gets none, changed or not."""
        self.client |= {"a/one": "h1b", "a/two": "h2b", "c/four": "h4"}
        self.grey = b"other"
        report = self._refresh()
        self.assertEqual((self.asked, self.shaded), (["a/one", "a/two", "c/four"], [["a/one", "c/four"]]))
        self.assertEqual(report.shaded, ["a/one", "c/four"])
        self.assertEqual(self.shades, {"a/one": b"other", "c/four": b"other"})

    def test_a_deleted_picture_stays_away(self):
        del self.shades["a/one"]
        self.assertEqual(self._refresh(everything=True).shaded, [])
        self.assertEqual(self.shades, {})

    def test_a_map_out_of_reach_until_now_is_new(self):
        self.client["c/four"] = "h4"
        self._refresh({"c/four": "lost"})
        self.assertEqual(self._refresh().shaded, ["c/four"])

    def test_a_first_table_gives_no_map_a_picture(self):
        """Nor does a line taken out by hand: neither map is new in the client."""
        del self.lines["a/two"]
        self.assertEqual(self._refresh().shaded, [])
        self.lines, self.art, self.shades = {}, {}, Shelf()
        self.assertEqual(self._refresh().shaded, [])
        self.assertEqual(self.shades, {})

    def test_nor_one_that_could_not_be_traced_after_its_line_was_taken_out(self):
        for walls in (None, "lost"):
            with self.subTest(walls=walls):
                self.setUp()
                del self.lines["a/two"]
                self._refresh({"a/two": walls})
                self.assertEqual((self._refresh().changed, self.shades), (["a/two"], {"a/one": b"grey"}))
                self.assertEqual(self._refresh().due, [])

    def test_the_same_picture_is_not_news(self):
        self.client["a/one"] = "h1b"
        report = self._refresh({"a/one": OLD})
        self.assertEqual((report.changed, report.same, report.shaded, self.shown), ([], ["a/one"], [], []))
        self.assertIn("0 grey pictures new or different", told(report, self.client, self.lines, table={}))

    def test_another_picture_with_the_same_walls_is_shown(self):
        self.client["a/one"], self.grey = "h1b", b"other"
        report = self._refresh({"a/one": OLD})
        self.assertEqual((report.changed, report.shaded), ([], ["a/one"]))
        self.assertEqual(self.shown, [("a/one", "plan", "art", OLD, OLD, b"other")])
        self.assertIn("1 grey pictures new or different", told(report, self.client, self.lines, table={}))

    def test_maps_asked_for_by_name_get_one(self):
        report = self._refresh({"b/three": OLD}, also=["b/three"])
        self.assertEqual((report.due, report.same, report.shaded), (["b/three"], ["b/three"], ["b/three"]))
        self.assertEqual(self._refresh().due, [])

    def test_a_map_that_could_not_be_traced_keeps_its_picture(self):
        self.client["a/one"], self.grey = "h1b", b"other"
        for walls in (None, [], "lost"):
            with self.subTest(walls=walls):
                self.assertEqual(self._refresh({"a/one": walls}).shaded, [])
                self.assertEqual(self.shades, {"a/one": b"grey"})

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

    def test_the_folder_of_grey_pictures(self):
        with tempfile.TemporaryDirectory() as tmp:
            shades = outlines.Shades(Path(tmp) / "shades")
            self.assertEqual(shades.keys(), [])
            self.assertTrue(shades.write("b/two", b"one"))
            self.assertTrue(shades.write("a/one.v2", b"one"))
            self.assertFalse(shades.write("b/two", b"one"))
            self.assertTrue(shades.write("b/two", b"other"))
            self.assertEqual(shades.keys(), ["a/one.v2", "b/two"])
            files = sorted(p.relative_to(tmp).as_posix() for p in Path(tmp).rglob("*.*"))
            self.assertEqual(files, ["shades/a/one.v2.webp", "shades/b/two.webp"])
            self.assertEqual((Path(tmp) / "shades/b/two.webp").read_bytes(), b"other")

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

            def trace(self, keys, shaded):
                asked.extend(keys)
                for key in keys:
                    if test.walls[key] != "lost":
                        yield (key, "plan", test.walls[key], "", None,
                               f"grey {key}".encode() if key in shaded else None)
        with (mock.patch.multiple(outlines, OUTLINES=self.tmp / "outlines.json", ART=self.tmp / "art.json",
                                  SHADES=self.tmp / "shades", PICTURES=self.tmp, Client=Client, SORTED={}),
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

    def _shades(self):
        return {p.relative_to(self.tmp / "shades").as_posix(): p.read_bytes()
                for p in (self.tmp / "shades").rglob("*.*")}

    def test_shade_makes_the_named_maps_a_picture(self):
        """In any spelling, and the folder's only, with no name after it."""
        code, date, maps, asked = self._run("--shade", "A/Two")
        self.assertEqual((code, maps, asked, self._shades()), (0, self.walls, ["a/two"], {"a/two.webp": b"grey a/two"}))
        self.assertGreater(date, "2026-01-01")
        outlines.write(self.tmp / "outlines.json", self.walls, "2026-01-01")
        self.assertEqual(self._run("--shade"), (0, "2026-01-01", self.walls, ["a/two"]), "the same picture again")
        (self.tmp / "shades/a/two.webp").write_bytes(b"from an older shade.py")
        self.assertEqual(self._run()[3], [])
        self.assertGreater(self._run("--shade")[1], "2026-01-01")
        self.assertEqual(self._shades(), {"a/two.webp": b"grey a/two"})

    def test_shade_with_a_name_that_is_no_map_stops(self):
        before = (self.tmp / "outlines.json").read_bytes()
        with self.assertRaisesRegex(SystemExit, "a/typo"):
            self._run("--shade", "a/one", "a/typo")
        self.assertEqual((self.tmp / "outlines.json").read_bytes(), before)
        self.assertFalse((self.tmp / "shades").exists())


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
            jobs = list(client.trace(["z/a", "z/b"], {"z/a"}, table={"z/b": "painted"}))
        (sheet,), _ = job.sheet_from.call_args
        return ([(key, kind, [f.stem for f in files], shaded) for key, kind, files, _grid, shaded in jobs],
                [f[0].stem for f in sheet])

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
                         ([("z/a", None, ["0"], True), ("z/b", "painted", ["1"], False)], ["2", "3"]))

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
        key, _kind, walls, why, thumb, grey = job.outline(("a/one", None, self._tiles("red"), 2047, True))
        self.assertEqual((key, walls, why, grey), ("a/one", None, "ZeroDivisionError: odd", None))
        self.assertIsNotNone(thumb)
        self.assertIsNone(job.outline(("a/one", None, [Path(__file__)], 2047, False))[2], "a tile that is no picture")

    def test_a_grey_picture_is_made_when_it_is_wanted(self):
        """By the kind the map was traced as."""
        from map_tracer import job
        self.addCleanup(setattr, job, "_trace", None)
        tracer = types.ModuleType("evenwalls")
        tracer.trace = lambda _img, _sheet, kind: (kind or "plan", [])
        with mock.patch.dict(sys.modules, {"evenwalls": tracer}):
            job.start("the parchment", "evenwalls")
        with mock.patch.object(job.shade, "shade", side_effect=lambda _img, sheet, plan: (sheet, plan)):
            made = [job.outline(("a/one", kind, self._tiles("red"), 2047, wanted))[5]
                    for kind, wanted in ((None, True), ("painted", True), ("plan", False))]
        self.assertEqual(made, [("the parchment", True), ("the parchment", False), None])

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

    def test_a_sheet_shows_the_walls_on_their_grey_picture(self):
        from map_tracer import job, shade
        grey = np.full((shade.SIZE, shade.SIZE), 120, np.uint8)
        out = io.BytesIO()
        job.Image.fromarray(grey).save(out, "WEBP", quality=80)
        bare, on_grey = job.drawing(NEW, 2047), job.drawing(NEW, 2047, out.getvalue())
        self.assertEqual(bare[-5, -5].tolist(), [255] * 3)
        self.assertLess(abs(int(on_grey[-5, -5, 0]) - 120), 4)

    def test_a_line_just_over_the_edge_is_cut_there(self):
        (wall,) = self._packed((-2, 100), (770, 100))
        self.assertEqual(wall, [0, 267, 2047, 0])

    def test_a_line_that_leaves_the_map_is_an_error(self):
        for bad in (-20, 800, float("nan")):
            with self.assertRaises(ValueError):
                self._packed((bad, 100), (300, 100))


@unittest.skipUnless(HAVE_TRACER, "numpy, OpenCV and Pillow (requirements-maps.txt) are not installed")
class TestShade(unittest.TestCase):
    """map_tracer/shade.py, on painted maps made here: 768 px of one brown,
    with a darker and a lighter field."""

    def _map(self, paper, *fields):
        img = np.full((768, 768, 3), paper, np.uint8)
        for x0, x1, y0, y1, colour in fields:
            img[y0:y1, x0:x1] = colour
        return img

    def _grey(self, *args):
        from map_tracer import shade
        return shade.opened(shade.shade(self._map(*args), None, False)).astype(int)

    def test_paper_has_one_tone_and_fields_keep_their_side_of_it(self):
        from map_tracer import shade
        for paper in ((120, 150, 170), (60, 80, 90)):
            grey = self._grey(paper, (200, 350, 200, 560, [v - 45 for v in paper]),
                              (420, 560, 200, 560, [v + 45 for v in paper]))
            self.assertEqual(grey.shape, (shade.SIZE, shade.SIZE))
            at = {name: grey[220, x] for name, x in (("paper", 60), ("dark", 160), ("light", 286))}
            self.assertLess(abs(at["paper"] - SHADE_PAPER), 4, paper)
            self.assertLess(at["dark"], 90, paper)
            self.assertGreater(at["light"], 230, paper)

    def _plan(self, *fields):
        """A floor plan's grey picture: *fields* of other lightness on a
        parchment that is darker to the right, as the game's is stained."""
        from map_tracer import parchment, shade
        n = parchment.N
        sheet = np.tile(np.linspace(0.9, 0.6, n)[:, None] * np.array([0.62, 0.8, 0.9]), (n, 1, 1)).astype(np.float32)
        img = sheet.copy()
        for x0, x1, y0, y1, times in fields:
            img[y0:y1, x0:x1] *= times
        return shade.opened(shade.shade((img * 255).clip(0, 255).astype(np.uint8), sheet, True)).astype(int)

    def test_a_floor_plan_has_light_floors_dark_rock_and_even_paper(self):
        from map_tracer import parchment, shade
        n, size = parchment.N, shade.SIZE
        grey = self._plan((n // 4, 3 * n // 4, n // 4, 3 * n // 4, 0.72), (3 * n // 8, 5 * n // 8, 3 * n // 8, 5 * n // 8, 1.12 / 0.72))
        paper = grey[size // 10, [size // 10, size // 2, 9 * size // 10]]
        self.assertLess(np.abs(paper - SHADE_PAPER).max(), 12, "stains and all")
        self.assertLess(grey[size // 2, 5 * size // 16], SHADE_PAPER - 60)
        self.assertGreater(grey[size // 2, size // 2], SHADE_PAPER + 20)

    def test_a_thin_ring_is_kept_and_grain_is_not(self):
        """The steps and rings a player knows a room by; not the art's noise."""
        paper = (120, 150, 170)
        ring = self._grey(paper, (200, 560, 300, 304, [v - 22 for v in paper]))
        self.assertLess(ring[174:179, 224].min(), SHADE_PAPER - 12)
        from map_tracer import shade
        img = self._map(paper).astype(int)
        img[200:560, 200:560] += np.random.default_rng(1).integers(-16, 17, (360, 360, 1))
        flat = shade.opened(shade.shade(img.astype(np.uint8), None, False)).astype(int)
        self.assertLess(np.abs(flat - SHADE_PAPER).max(), 6)

    def test_a_stain_is_paper(self):
        grey = self._grey((120, 150, 170), (200, 560, 200, 560, (124, 154, 174)))
        self.assertLess(np.abs(grey - SHADE_PAPER).max(), 5)

    def test_the_rim_is_paper(self):
        grey = self._grey((120, 150, 170), (0, 768, 300, 400, (60, 80, 90)))
        self.assertLess(abs(grey[204, 0] - SHADE_PAPER), 12)
        self.assertLess(grey[204, 224], 100)

    def test_the_same_map_gives_the_same_file(self):
        from map_tracer import shade
        img = self._map((120, 150, 170), (200, 350, 200, 560, (60, 80, 90)))
        self.assertEqual(shade.shade(img, None, False), shade.shade(img, None, False))
        self.assertLess(len(shade.shade(img, None, False)), 8_000)


if __name__ == "__main__":
    unittest.main()
