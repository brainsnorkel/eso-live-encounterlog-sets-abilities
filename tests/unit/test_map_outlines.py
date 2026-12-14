#!/usr/bin/env python3
"""The walls of the game's maps (map_outlines, issue #416) and their grey
pictures (#438): the reader, and the files it reads."""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import map_outlines

REPO = Path(__file__).resolve().parents[2]
TABLE = REPO / "data" / "maps" / "outlines.json"
SHADES = REPO / "data" / "maps" / "shades"
DREADSAIL = "systres/dsr_boss1_map"


class TestReader(unittest.TestCase):

    def setUp(self):
        map_outlines._walls.cache_clear()
        self.addCleanup(map_outlines._walls.cache_clear)

    def _bundle(self, text=None):
        """A bundle's folder whose table holds *text* (no table when None)."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        if text is not None:
            path = Path(tmp.name) / "data" / "maps" / "outlines.json"
            path.parent.mkdir(parents=True)
            path.write_bytes(text.encode())
        patch = mock.patch.object(sys, "_MEIPASS", tmp.name, create=True)
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_map_by_its_texture_path(self):
        walls = map_outlines.walls(DREADSAIL)
        table = json.loads(TABLE.read_text(encoding="utf-8"))["maps"][DREADSAIL]
        self.assertEqual(len(walls), len(table))
        self.assertGreater(len(walls), 0)
        for wall, steps in zip(walls, table):
            self.assertEqual(len(wall), len(steps) // 2)
            self.assertEqual(wall[0], (steps[0] / 2047, steps[1] / 2047))
            self.assertAlmostEqual(wall[-1][0], sum(steps[::2]) / 2047)
            self.assertAlmostEqual(wall[-1][1], sum(steps[1::2]) / 2047)

    def test_mixed_case(self):
        """The log writes the path in the client's own spelling."""
        self.assertTrue(map_outlines.walls("Systres/DSR_Boss1_Map"))
        self.assertEqual(map_outlines.walls("Systres/DSR_Boss1_Map"), map_outlines.walls(DREADSAIL))

    def test_shares_of_the_map(self):
        self._bundle('{\n"maps":{\n"a/b":[[0,0,2047,0,0,2047]],\n"a/c":[]\n}}\n')
        self.assertEqual(map_outlines.walls("a/b"), (((0, 0), (1, 0), (1, 1)),))
        self.assertEqual(map_outlines.walls("a/c"), ())

    def test_windows_line_endings(self):
        self._bundle('{\r\n"maps":{\r\n"a/b":[[0,0,2047,0]],\r\n"a/c":[[0,0,0,2047]]\r\n}}\r\n')
        self.assertEqual(map_outlines.walls("a/b"), (((0, 0), (1, 0)),))
        self.assertEqual(map_outlines.walls("a/c"), (((0, 0), (0, 1)),))

    def test_a_map_that_is_not_there(self):
        for texture in ("no/such_map", "", None, "maps", "generated", DREADSAIL[:-1], "dsr_boss1_map"):
            with self.subTest(texture=texture):
                self.assertEqual(map_outlines.walls(texture), ())

    def test_only_the_map_s_own_line_is_read(self):
        self._bundle('{\n"maps":{\n"a/b":[[0,0,2047,0]],\n"a/c":[[0,0,\n')
        self.assertEqual(map_outlines.walls("a/b"), (((0, 0), (1, 0)),))

    def test_a_file_held_for_a_moment_is_read_the_next_time(self):
        self._bundle('{\n"maps":{\n"a/b":[[0,0,2047,0]]\n}}\n')
        with mock.patch("builtins.open", side_effect=PermissionError):
            self.assertEqual(map_outlines.walls("a/b"), ())
        self.assertEqual(map_outlines.walls("a/b"), (((0, 0), (1, 0)),))

    def test_a_missing_or_broken_file(self):
        self._bundle()
        self.assertEqual(map_outlines.walls(DREADSAIL), ())
        self._bundle(f'{{\n"maps":{{\n"{DREADSAIL}":[[1,2,\n')
        map_outlines._walls.cache_clear()
        self.assertEqual(map_outlines.walls(DREADSAIL), ())


class TestShadeFile(unittest.TestCase):
    """The grey picture of a map (#438)."""

    def test_by_the_texture_path_as_the_log_writes_it(self):
        path = map_outlines.shade_file("Systres/DSR_Boss1_Map")
        self.assertEqual(path, SHADES / "systres" / "dsr_boss1_map.webp")
        self.assertEqual(path.read_bytes()[:4], b"RIFF")

    def test_none_for_a_map_without_one(self):
        for texture in ("", None, "no/such_map", "systres", "tamriel/tamriel"):
            with self.subTest(texture=texture):
                self.assertIsNone(map_outlines.shade_file(texture))

    def test_a_log_names_no_file_outside_the_folder(self):
        """Each of these would be a file that is there, taken as a path."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data" / "maps"
            for name in ("shades/a/b.webp", "shades/top.webp", "other/b.webp", "shades/a/deep/b.webp"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(b"x")
            with mock.patch.object(sys, "_MEIPASS", tmp, create=True):
                self.assertIsNotNone(map_outlines.shade_file("A/B"))
                for texture in ("../other/b", "a/../../other/b", "a/deep/b", "top", "/top", "./top", "../shades/top",
                                "..\\other\\b", f"{root.as_posix()}/other/b".lower(), "a/b\0", "a/b:stream"):
                    with self.subTest(texture=texture):
                        self.assertIsNone(map_outlines.shade_file(texture))


class TestShades(unittest.TestCase):
    """The folder of grey pictures, as the script wrote it."""

    @classmethod
    def setUpClass(cls):
        cls.files = sorted(SHADES.rglob("*.*"))
        cls.keys = [path.relative_to(SHADES).with_suffix("").as_posix() for path in cls.files]

    def test_every_one_is_found_by_its_maps_key(self):
        """A map may have a picture and no wall."""
        maps = json.loads(TABLE.read_text(encoding="utf-8"))["maps"]
        for key, path in zip(self.keys, self.files):
            self.assertEqual(map_outlines.shade_file(key), path)
            self.assertIn(key, maps)

    def test_the_maps_where_groups_fight(self):
        self.assertGreater(len(self.keys), 300)
        for key in (DREADSAIL, "dungeons/osscage_secret2map007", "eastmarch/ui_map_frvfrstvlt03_base",
                    "deshaan/cauldronmapboss2", "eastmarch/direfrostkeepheroic_base", "rivenspire/rivenyardsecarea1"):
            self.assertIn(key, self.keys)

    def test_they_stay_small(self):
        sizes = [path.stat().st_size for path in self.files]
        self.assertLess(max(sizes), 20_000)
        self.assertLess(sum(sizes) / len(sizes), 8_000)


class TestTable(unittest.TestCase):
    """Every outline in the file, as scripts/extract_map_outlines.py wrote it."""

    @classmethod
    def setUpClass(cls):
        cls.text = TABLE.read_text(encoding="utf-8")
        cls.maps = json.loads(cls.text)["maps"]

    def test_every_wall_lies_inside_its_map(self):
        for key, walls in self.maps.items():
            for wall in walls:
                whole = all(type(v) is int for v in wall) and len(wall) >= 4 and len(wall) % 2 == 0
                self.assertTrue(whole, f"{key}: {wall[:8]}")
                places = map_outlines.points(wall)
                inside = all(0 <= x <= 1 and 0 <= y <= 1 for x, y in places)
                self.assertTrue(inside, f"{key}: {wall[:8]}")

    def test_the_reader_finds_every_line(self):
        """It looks for a line that starts with the key, so each map has one
        to itself, its key in lower case, with no space after the colon."""
        self.assertGreater(len(self.maps), 2_400)
        lines = self.text.splitlines()
        found = [m.group(1) for m in (re.match(r'"([^"]+)":\[', line) for line in lines) if m]
        self.assertEqual(found, sorted(self.maps))
        self.assertEqual(found, [key.lower() for key in found])

    def test_nearly_every_map_has_walls(self):
        self.assertLess(sum(not walls for walls in self.maps.values()), 50)


if __name__ == "__main__":
    unittest.main()
