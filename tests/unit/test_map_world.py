#!/usr/bin/env python3
"""Where a place in the game's world lies on a map of the log (map_world):
the sums against figures measured in the game, the floors, the rooms the
game moves, the file the app ships, and files that are not what the script
writes."""

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import map_world

REPO = Path(__file__).resolve().parents[2]
SHIPPED = REPO / "data" / "client" / "map_world.json"
TAMRIEL_ZONE, TAMRIEL = 2, 27
KYNE, KYNE_MAP = 1196, 1805                 # Kyne's Aegis and its main map
TOP, MIDDLE, BOTTOM = 1806, 1807, 1808      # the three floors of its last room
REEF, REEF_ROOM, REEF_CAVE = 1344, 2183, 2184   # Dreadsail Reef: the Reef Guardian's room and the cave under it

# A table of the app's own shape with made-up rows: zone 5 has unlike scales
# and map 50 is not square; maps 61 to 63 are three floors of one room
MADE_UP = {
    "generated": "2026-01-02", "client": "eso.live.1.2.3",
    "zones": {"5": [0.05, 0.1, 1000, -2000], "6": [1.0, 1.0, 0, 0]},
    "maps": {"50": [400, 200, 1100, -1900], "61": [100, 100, 1000, -2000], "62": [100, 100, 1000, -2000],
             "63": [100, 100, 1000, -2000], "64": [100, 100, 1000, -2000]},
    "floors": {"61": [3000, None], "62": [1000, 3000], "63": [None, 1000]},
}

# Rooms the game moves, with made-up rows. Zone 7's centimetre is the
# tables' unit and map 70 is 10,000 wide from (0, 0), so a share of it is the
# position / 10,000. A room's row: its zone, its map (0 for none), the box's
# lower and higher x and z, two heights, the move east and south, two scales.
#   1     has map 71; the other maps have it at x 3,000 to 7,000, z 4,000 to 5,000
#   2     has no map; drawn at x 1,000 to 4,000 and z 2,000 to 4,000
#   3     has no map and lies inside room 2's box; drawn at 8,000 to 8,200
#   4, 5  one box at two heights, with maps 73 and 74
#   6, 7  one box, told apart only by their maps 75 and 76
#   8     has no map and lies inside room 1's box; drawn at x 6,000 to 6,200, z 4,500 to 4,700
MOVED = {
    "zones": {"7": [1.0, 1.0, 0, 0], "8": [1.0, 1.0, 0, 0]},
    "maps": {"70": [10_000, 10_000, 0, 0], "71": [2000, 2000, 20_000, 20_000],
             "73": [1000, 1000, 40_000, 40_000], "74": [1000, 1000, 40_000, 40_000],
             "75": [2000, 2000, 50_000, 50_000], "76": [2000, 2000, 50_000, 50_000]},
    "floors": {},
    "rooms": {"1": [7, 71, 20_000, 22_000, 20_000, 22_000, 0, 0, -17_000, -16_000, 2.0, 0.5],
              "2": [7, 0, 30_000, 31_000, 30_000, 31_000, 0, 0, -29_000, -28_000, 3.0, 2.0],
              "3": [7, 0, 30_200, 30_400, 30_200, 30_400, 0, 0, -22_200, -22_200, 1.0, 1.0],
              "4": [7, 73, 40_000, 41_000, 40_000, 41_000, 0, 1000, -35_000, -39_000, 1.0, 1.0],
              "5": [7, 74, 40_000, 41_000, 40_000, 41_000, 1000, 3000, -35_000, -39_000, 1.0, 1.0],
              "6": [7, 75, 50_000, 52_000, 50_000, 52_000, 0, 0, -45_000, -45_000, 1.0, 1.0],
              "7": [7, 76, 50_000, 52_000, 50_000, 52_000, 0, 0, -45_040, -45_040, 1.0, 1.0],
              "8": [7, 0, 20_500, 20_700, 20_500, 20_700, 0, 0, -14_500, -16_000, 1.0, 1.0]},
}
GOOD_ROOM = [7, 0, 30_000, 31_000, 30_000, 31_000, 0, 0, -29_000, -28_000, 3.0, 2.0]


class Bundle(unittest.TestCase):
    """Tests that read a table written into a folder of their own."""

    def setUp(self):
        map_world._read.cache_clear()
        self.addCleanup(map_world._read.cache_clear)

    def _bundle(self, data=None, text=None):
        """A bundle's folder whose table holds *data* (as JSON) or *text*;
        no table when both are None. The table's path."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "data" / "client" / "map_world.json"
        if data is not None or text is not None:
            path.parent.mkdir(parents=True)
            if text is None:
                text = json.dumps(data)
            path.write_bytes(text if isinstance(text, bytes) else text.encode())
        patch = mock.patch.object(sys, "_MEIPASS", tmp.name, create=True)
        patch.start()
        self.addCleanup(patch.stop)
        map_world._read.cache_clear()
        return path

    def _rows(self, zones=None, maps=None, floors=None, rooms=None):
        return self._bundle({"zones": zones or {}, "maps": maps or {}, "floors": floors or {},
                             "rooms": rooms or {}})

    def assertPlace(self, found, wanted):
        self.assertIsNotNone(found)
        for one, other in zip(found, wanted, strict=True):
            self.assertAlmostEqual(one, other, places=6)


class TestMeasured(Bundle):
    """The shipped table against figures measured in the game."""

    def test_the_map_of_tamriel(self):
        """2,500,000 wide, from (0, -350,000), in a zone whose centimetre
        is the tables' unit."""
        self.assertEqual(map_world.metres_across(TAMRIEL_ZONE, TAMRIEL), (25000.0, 25000.0))
        self.assertEqual(map_world.world(TAMRIEL_ZONE, TAMRIEL, 0, 0), (0.0, -350_000.0))
        self.assertEqual(map_world.world(TAMRIEL_ZONE, TAMRIEL, 1, 1), (2_500_000.0, 2_150_000.0))
        self.assertEqual(map_world.place(TAMRIEL_ZONE, TAMRIEL, 1_250_000, 0, 900_000), (0.5, 0.5))
        self.assertEqual(map_world.place(TAMRIEL_ZONE, TAMRIEL, 0, 123, -350_000), (0.0, 0.0))

    def test_kyne_s_aegis(self):
        """Its main map starts at the world's x 44,400 and z 35,280 and is
        118,020 cm wide."""
        self.assertPlace(map_world.world(KYNE, KYNE_MAP, 0, 0), (44_400.0, 35_280.0))
        self.assertPlace(map_world.metres_across(KYNE, KYNE_MAP), (1180.2, 1180.2))
        self.assertPlace(map_world.world(KYNE, KYNE_MAP, 1, 1), (44_400.0 + 118_020, 35_280.0 + 118_020))
        self.assertPlace(map_world.place(KYNE, KYNE_MAP, 44_400, 0, 35_280), (0.0, 0.0))
        self.assertPlace(map_world.place(KYNE, KYNE_MAP, 44_400 + 59_010, 0, 35_280 + 59_010), (0.5, 0.5))
        self.assertPlace(map_world.place(KYNE, KYNE_MAP, 44_400 + 118_020, 0, 35_280), (1.0, 0.0))

    def test_a_position_worked_by_hand(self):
        """x 100,000 and z 80,000 (a made-up place): (100,000 - 44,400) /
        118,020 across and (80,000 - 35,280) / 118,020 down."""
        spot = map_world.place(KYNE, KYNE_MAP, 100_000, 20_000, 80_000)
        self.assertPlace(spot, (55_600 / 118_020, 44_720 / 118_020))
        self.assertEqual(tuple(round(share, 5) for share in spot), (0.47111, 0.37892))
        self.assertEqual(map_world.on_map(KYNE, KYNE_MAP, 100_000, 20_000, 80_000), spot)

    def test_there_and_back(self):
        for zone, chart, across, down in ((KYNE, KYNE_MAP, 0.2942, 0.1757), (KYNE, TOP, 0.5, 0.4951),
                                          (TAMRIEL_ZONE, TAMRIEL, 0.123456, 0.987654), (KYNE, BOTTOM, -0.5, 1.5)):
            with self.subTest(zone=zone, chart=chart):
                x, z = map_world.world(zone, chart, across, down)
                self.assertPlace(map_world.place(zone, chart, x, 0, z), (across, down))

    def test_the_id_of_a_map_as_the_log_writes_it(self):
        """MapFrame.map_id is text."""
        self.assertEqual(map_world.place(KYNE, "1805", 100_000, 0, 80_000),
                         map_world.place(KYNE, 1805, 100_000, 0, 80_000))
        self.assertEqual(map_world.metres_across("1196", "1805"), map_world.metres_across(KYNE, KYNE_MAP))
        self.assertIsNotNone(map_world.world("1196", "1805", 0.5, 0.5))

    def test_the_three_floors_of_one_room(self):
        """Markers near the three heights measured there (217, 146 and 71
        to 77 m; round heights here, no saved marker's own) are each on
        one map only, though all three maps hold the place, and the
        trial's main map holds none of them: the room is one the game
        moves, and has no place on a map that is not its own."""
        x, z = map_world.world(KYNE, TOP, 0.5, 0.5)
        for chart in (TOP, MIDDLE, BOTTOM):
            spot = map_world.place(KYNE, chart, x, 0, z)
            self.assertTrue(0.4 < spot[0] < 0.6 and 0.4 < spot[1] < 0.6, spot)
        self.assertIsNone(map_world.place(KYNE, KYNE_MAP, x, 0, z))
        for height, floor in ((21_700, TOP), (21_000, TOP), (14_500, MIDDLE), (7_700, BOTTOM), (7_000, BOTTOM),
                              (18_100, TOP), (18_099, MIDDLE), (11_100, MIDDLE), (11_099, BOTTOM),
                              (99_999, TOP), (-5_000, BOTTOM)):
            with self.subTest(height=height):
                on = [chart for chart in (TOP, MIDDLE, BOTTOM, KYNE_MAP) if map_world.on_map(KYNE, chart, x, height, z)]
                self.assertEqual(on, [floor])

    def test_a_room_and_the_cave_under_it(self):
        """Dreadsail Reef's two maps of one square, 269 m across and their
        corners 0.4 m apart. A marker at the height of the ones saved in
        the room (398 m) is on the room's map alone, and one at the cave's
        height (near 360 m) on the cave's alone: before the two had their
        floors, each was on both. A made-up place, the square's middle."""
        self.assertPlace(map_world.metres_across(REEF, REEF_ROOM), map_world.metres_across(REEF, REEF_CAVE))
        self.assertAlmostEqual(map_world.metres_across(REEF, REEF_ROOM)[0], 268.71, places=2)
        x, z = map_world.world(REEF, REEF_ROOM, 0.5, 0.5)
        for chart in (REEF_ROOM, REEF_CAVE):
            spot = map_world.place(REEF, chart, x, 0, z)
            self.assertTrue(0.49 < spot[0] < 0.51 and 0.49 < spot[1] < 0.51, spot)
        for height, ground in ((39_800, REEF_ROOM), (40_100, REEF_ROOM), (36_000, REEF_CAVE), (37_000, REEF_ROOM),
                               (36_999, REEF_CAVE), (99_999, REEF_ROOM), (-5_000, REEF_CAVE)):
            with self.subTest(height=height):
                on = [chart for chart in (REEF_ROOM, REEF_CAVE) if map_world.on_map(REEF, chart, x, height, z)]
                self.assertEqual(on, [ground])

    def test_the_ground_where_the_game_draws_a_room(self):
        """The trial's main map and the log have Lord Falgravn's room about
        710 m from its box, by the room's row. A place on that ground is
        no place of the room's on the main map, and on the top floor's map
        it lies where the room's own place does. A made-up place, the
        middle of the top floor's map."""
        zone, chart, low_x, _high_x, low_z, _high_z, _low, _high, east, south, scale_east, scale_south = (
            json.loads(SHIPPED.read_bytes())["rooms"]["103"])
        self.assertEqual((zone, chart), (KYNE, TOP))
        x, z = map_world.world(KYNE, TOP, 0.5, 0.5)
        there = east + low_x + (x - low_x) * scale_east, south + low_z + (z - low_z) * scale_south
        self.assertTrue(700 < math.hypot(there[0] - x, there[1] - z) / 100 < 720)
        spot = map_world.on_map(KYNE, KYNE_MAP, there[0], 0, there[1])
        self.assertTrue(0.1 < spot[0] < 0.4 and 0.1 < spot[1] < 0.4, spot)
        self.assertPlace(map_world.world(KYNE, KYNE_MAP, *spot), there)
        self.assertPlace(map_world.place(KYNE, TOP, there[0], 0, there[1]), (0.5, 0.5))

    def test_rooms_with_no_map_are_put_where_the_game_draws_them(self):
        """The Cauldron's ten rooms: the middle of each box is on the
        dungeon's one map, where the two tables alone have every one of
        them off its edge, and the way back gives the box's middle."""
        zone, chart = 1229, 2042
        rooms = [row for row in json.loads(SHIPPED.read_bytes())["rooms"].values() if row[0] == zone]
        self.assertEqual([row[1] for row in rooms], [0] * 10)
        (east, south, origin_x, origin_y), (width, height, left, top) = map_world._rows(zone, chart)
        for row in rooms:
            with self.subTest(row=row):
                x, z = (row[2] + row[3]) / 2, (row[4] + row[5]) / 2
                unmoved = (origin_x + x * east - left) / width, (origin_y + z * south - top) / height
                self.assertFalse(0 <= unmoved[0] <= 1 and 0 <= unmoved[1] <= 1, unmoved)
                spot = map_world.on_map(zone, chart, x, 0, z)
                self.assertIsNotNone(spot)
                back = map_world.world(zone, chart, *spot)
                self.assertAlmostEqual(back[0], x, places=3)
                self.assertAlmostEqual(back[1], z, places=3)

    def test_a_room_drawn_on_the_map_it_names(self):
        """Crimson Cove's room 367 names map 2700, which has the row of
        the dungeon's map 990: the room's box lies off both and the box
        moved lies on both. So ground is on map 2700 where it is on map
        990, and the room is on both where the game draws it. Made-up
        places: the middle of the map and the middle of the box."""
        zone, new, old = 138, 2700, 990
        row = json.loads(SHIPPED.read_bytes())["rooms"]["367"]
        self.assertEqual(row[:2], [zone, new])
        self.assertEqual(map_world._rows(zone, new), map_world._rows(zone, old))
        x, z = map_world.world(zone, old, 0.5, 0.5)
        self.assertPlace(map_world.on_map(zone, old, x, 0, z), (0.5, 0.5))
        self.assertPlace(map_world.on_map(zone, new, x, 0, z), (0.5, 0.5))
        self.assertPlace(map_world.world(zone, new, 0.5, 0.5), (x, z))
        middle = (row[2] + row[3]) / 2, 0, (row[4] + row[5]) / 2
        spot = map_world.on_map(zone, new, *middle)
        self.assertTrue(0.67 < spot[0] < 0.71 and 0.44 < spot[1] < 0.48, spot)
        self.assertPlace(map_world.on_map(zone, old, *middle), spot)
        back = map_world.world(zone, new, *spot)
        self.assertAlmostEqual(back[0], middle[0], places=3)
        self.assertAlmostEqual(back[1], middle[2], places=3)

    def test_the_table_is_read_once(self):
        with mock.patch.object(map_world, "world_file", wraps=map_world.world_file) as asked:
            for _ in range(5):
                map_world.place(KYNE, KYNE_MAP, 100_000, 20_000, 80_000)
                map_world.on_map(KYNE, TOP, 25_000, 21_700, 10_000)
                map_world.metres_across(KYNE, KYNE_MAP)
                map_world.world(KYNE, KYNE_MAP, 0.5, 0.5)
            self.assertEqual(asked.call_count, 1)


class TestSums(Bundle):

    def setUp(self):
        super().setUp()
        self._bundle(MADE_UP)

    def test_east_and_south_are_kept_apart(self):
        """Zone 5 has 0.05 units in a centimetre east and 0.1 south, and
        map 50 is 400 wide and 200 high."""
        self.assertPlace(map_world.metres_across(5, 50), (80.0, 20.0))
        self.assertPlace(map_world.world(5, 50, 0, 0), (2000.0, 1000.0))
        self.assertPlace(map_world.world(5, 50, 1, 1), (10_000.0, 3000.0))
        self.assertPlace(map_world.place(5, 50, 2000, 0, 1000), (0.0, 0.0))
        self.assertPlace(map_world.place(5, 50, 6000, 0, 1500), (0.5, 0.25))
        self.assertPlace(map_world.place(5, 50, 10_000, 0, 3000), (1.0, 1.0))

    def test_east_is_right_and_south_is_down(self):
        here = map_world.place(5, 50, 6000, 0, 2000)
        self.assertGreater(map_world.place(5, 50, 6100, 0, 2000)[0], here[0])
        self.assertEqual(map_world.place(5, 50, 6100, 0, 2000)[1], here[1])
        self.assertGreater(map_world.place(5, 50, 6000, 0, 2100)[1], here[1])
        self.assertEqual(map_world.place(5, 50, 6000, 0, 2100)[0], here[0])

    def test_the_height_plays_no_part_in_the_place(self):
        self.assertEqual(map_world.place(5, 50, 6000, -70_000, 1500), map_world.place(5, 50, 6000, 99_999, 1500))

    def test_a_place_off_the_map_s_edge(self):
        self.assertPlace(map_world.place(5, 50, 0, 0, 0), (-0.25, -0.5))
        self.assertPlace(map_world.place(5, 50, 12_000, 0, 4000), (1.25, 1.5))
        for x, z in ((1999, 2000), (10_001, 2000), (6000, 999), (6000, 3001), (0, 0)):
            with self.subTest(x=x, z=z):
                self.assertIsNone(map_world.on_map(5, 50, x, 0, z))
        for x, z in ((2000, 1000), (10_000, 3000), (6000, 2000)):
            with self.subTest(x=x, z=z):
                self.assertEqual(map_world.on_map(5, 50, x, 0, z), map_world.place(5, 50, x, 0, z))

    def test_the_other_zone_s_scale_gives_another_place(self):
        """The zone is the marker's own: the tables do not say which zone a
        map is of."""
        self.assertNotEqual(map_world.place(5, 50, 6000, 0, 1500), map_world.place(6, 50, 6000, 0, 1500))
        self.assertPlace(map_world.metres_across(6, 50), (4.0, 2.0))

    def test_a_zone_or_a_map_that_is_not_known(self):
        for zone, chart in ((5, 51), (4, 50), (4, 51), (50, 5), (0, 0), (-5, 50), (5, -50)):
            with self.subTest(zone=zone, chart=chart):
                self.assertIsNone(map_world.place(zone, chart, 6000, 0, 1500))
                self.assertIsNone(map_world.on_map(zone, chart, 6000, 0, 1500))
                self.assertIsNone(map_world.metres_across(zone, chart))
                self.assertIsNone(map_world.world(zone, chart, 0.5, 0.5))

    def test_an_id_that_is_no_id(self):
        for value in (None, "", "5x", " 5", "5 ", "+5", "-5", "5.0", 5.0, True, b"5", "٥", "²", (5,), "5" * 11):
            with self.subTest(value=value):
                self.assertIsNone(map_world.place(value, 50, 6000, 0, 1500))
                self.assertIsNone(map_world.place(5, value, 6000, 0, 1500))
                self.assertIsNone(map_world.metres_across(value, 50))
                self.assertIsNone(map_world.world(5, value, 0.5, 0.5))
        self.assertIsNotNone(map_world.place("5", "50", 6000, 0, 1500))
        self.assertIsNotNone(map_world.place("05", "0050", 6000, 0, 1500))

    def test_a_number_that_is_no_number(self):
        for value in (math.nan, math.inf, -math.inf, None, "6000", True, 10 ** 400, [6000], 6000 + 0j):
            with self.subTest(value=value):
                self.assertIsNone(map_world.place(5, 50, value, 0, 1500))
                self.assertIsNone(map_world.place(5, 50, 6000, value, 1500))
                self.assertIsNone(map_world.place(5, 50, 6000, 0, value))
                self.assertIsNone(map_world.on_map(5, 50, 6000, value, 1500))
                self.assertIsNone(map_world.world(5, 50, value, 0.5))
                self.assertIsNone(map_world.world(5, 50, 0.5, value))
                self.assertFalse(map_world.on_floor(50, value))

    def test_a_sum_too_large_for_a_number(self):
        self._rows({"7": [50.0, 50.0, 0, 0], "8": [1e-300, 1e-300, 0, 0]},
                   {"50": [400, 200, 1100, -1900], "65": [1e300, 1e300, 0, 0]})
        self.assertIsNotNone(map_world.place(7, 50, 1e300, 0, -1e300))
        self.assertIsNone(map_world.place(7, 50, 1.7e308, 0, 0))
        self.assertIsNone(map_world.place(7, 50, 0, 0, -1.7e308))
        self.assertIsNone(map_world.on_map(7, 50, 1.7e308, 0, 0))
        self.assertIsNone(map_world.world(7, 50, 1.7e308, 0.5))
        self.assertIsNone(map_world.world(7, 50, 0.5, -1.7e308))
        self.assertIsNotNone(map_world.metres_across(7, 65))
        self.assertIsNone(map_world.metres_across(8, 65))

    def test_floors(self):
        """From its lower height up to its higher, which is the next
        floor's: no height is on two floors or on none."""
        for height, floor in ((3000, 61), (2999.9, 62), (1000, 62), (999, 63), (10 ** 9, 61), (-(10 ** 9), 63),
                              (3000.0, 61), (0, 63)):
            with self.subTest(height=height):
                self.assertEqual([chart for chart in (61, 62, 63) if map_world.on_floor(chart, height)], [floor])
                self.assertEqual([chart for chart in (61, 62, 63) if map_world.on_map(5, chart, 1000, height, 500)],
                                 [floor])
                self.assertEqual(map_world.on_floor(str(floor), height), True)

    def test_a_map_without_floors_takes_any_height(self):
        for height in (-(10 ** 9), 0, 999, 3000, 10 ** 9):
            with self.subTest(height=height):
                self.assertTrue(map_world.on_floor(64, height))
                self.assertTrue(map_world.on_floor(50, height))
                self.assertTrue(map_world.on_floor(999, height))
                self.assertIsNotNone(map_world.on_map(5, 64, 1000, height, 500))

    def test_a_floor_does_not_move_the_place(self):
        self.assertEqual(map_world.on_map(5, 62, 1000, 2000, 500), map_world.place(5, 62, 1000, 2000, 500))
        self.assertEqual(map_world.place(5, 61, 1000, 2000, 500), map_world.place(5, 62, 1000, 2000, 500))
        self.assertIsNone(map_world.on_map(5, 61, 1000, 2000, 500))


class TestRooms(Bundle):
    """Rooms the game moves, on the made-up table MOVED."""

    def setUp(self):
        super().setUp()
        self._bundle(MOVED)

    def test_a_room_on_its_own_map_is_where_the_two_tables_put_it(self):
        self.assertPlace(map_world.place(7, 71, 21_000, 0, 21_000), (0.5, 0.5))
        self.assertPlace(map_world.place(7, 71, 20_400, 99_999, 21_800), (0.2, 0.9))
        self.assertEqual(map_world.on_map(7, 71, 21_000, 0, 21_000), map_world.place(7, 71, 21_000, 0, 21_000))

    def test_the_box_s_edges_are_the_room_s(self):
        for x, z, spot in ((20_000, 20_000, (0.0, 0.0)), (22_000, 22_000, (1.0, 1.0)), (20_000, 22_000, (0.0, 1.0))):
            with self.subTest(x=x, z=z):
                self.assertPlace(map_world.place(7, 71, x, 0, z), spot)
                self.assertIsNone(map_world.place(7, 70, x, 0, z))

    def test_a_room_with_a_map_has_no_place_on_another_map(self):
        for chart in (70, 73, 75):
            with self.subTest(chart=chart):
                self.assertIsNone(map_world.place(7, chart, 21_000, 0, 21_000))
                self.assertIsNone(map_world.on_map(7, chart, 21_000, 0, 21_000))

    def test_a_step_outside_the_box_is_ground(self):
        self.assertPlace(map_world.place(7, 70, 19_999, 0, 21_000), (1.9999, 2.1))
        self.assertPlace(map_world.place(7, 70, 22_001, 0, 21_000), (2.2001, 2.1))
        self.assertPlace(map_world.place(7, 70, 21_000, 0, 19_999), (2.1, 1.9999))
        self.assertPlace(map_world.place(7, 70, 21_000, 0, 22_001), (2.1, 2.2001))
        self.assertPlace(map_world.place(7, 70, 31_001, 0, 30_500), (3.1001, 3.05))
        self.assertPlace(map_world.place(7, 70, 29_999, 0, 30_500), (2.9999, 3.05))
        self.assertIsNone(map_world.on_map(7, 70, 31_001, 0, 30_500))

    def test_a_room_with_no_map_is_moved(self):
        """offset + the box's lower corner + (raw - that corner) * scale:
        -29,000 + 30,000 + 500 * 3 east and -28,000 + 30,000 + 500 * 2
        south."""
        self.assertPlace(map_world.place(7, 70, 30_500, 0, 30_500), (0.25, 0.3))
        self.assertPlace(map_world.on_map(7, 70, 30_500, 0, 30_500), (0.25, 0.3))
        self.assertEqual(map_world.place(7, 70, 30_500, -9999, 30_500), map_world.place(7, 70, 30_500, 0, 30_500))

    def test_the_scale_turns_about_the_box_s_lower_corner(self):
        self.assertPlace(map_world.place(7, 70, 30_000, 0, 30_000), (0.1, 0.2))
        self.assertPlace(map_world.place(7, 70, 31_000, 0, 31_000), (0.4, 0.4))
        self.assertPlace(map_world.place(7, 70, 31_000, 0, 30_000), (0.4, 0.2))

    def test_a_room_is_its_zone_s(self):
        self.assertPlace(map_world.place(8, 70, 30_500, 0, 30_500), (3.05, 3.05))
        self.assertPlace(map_world.place(8, 71, 21_000, 0, 21_000), (0.5, 0.5))
        self.assertPlace(map_world.place(8, 70, 21_000, 0, 21_000), (2.1, 2.1))

    def test_ground_is_where_it_was_on_a_map_that_is_no_room_s(self):
        self.assertPlace(map_world.place(7, 70, 5000, 0, 2500), (0.5, 0.25))
        self.assertPlace(map_world.place(7, 70, 5000, 0, 4500), (0.5, 0.45))    # where room 1 is drawn

    def test_ground_on_a_room_s_own_map_is_brought_into_the_room_s_frame(self):
        """The ground the other maps have room 1 on, x 3,000 to 7,000 and
        z 4,000 to 5,000, fills the room's own map."""
        self.assertPlace(map_world.place(7, 71, 5000, 0, 4500), (0.5, 0.5))
        self.assertPlace(map_world.place(7, 71, 3000, 0, 4000), (0.0, 0.0))
        self.assertPlace(map_world.place(7, 71, 7000, 0, 5000), (1.0, 1.0))
        self.assertPlace(map_world.on_map(7, 71, 5000, 0, 4500), (0.5, 0.5))
        self.assertPlace(map_world.place(7, 71, 9000, 0, 4500), (1.5, 0.5))
        self.assertIsNone(map_world.on_map(7, 71, 9000, 0, 4500))

    def test_a_room_with_no_map_on_another_room_s_map(self):
        """Moved to (2,500, 3,000), then into room 1's frame."""
        self.assertPlace(map_world.place(7, 71, 30_500, 0, 30_500), (-0.125, -1.0))

    def test_the_smaller_of_two_boxes_that_hold_a_place(self):
        self.assertPlace(map_world.place(7, 70, 30_300, 0, 30_300), (0.81, 0.81))       # room 3, inside room 2
        self.assertPlace(map_world.place(7, 70, 30_200, 0, 30_200), (0.8, 0.8))         # its edges
        self.assertPlace(map_world.place(7, 70, 30_400, 0, 30_400), (0.82, 0.82))
        self.assertPlace(map_world.place(7, 70, 30_401, 0, 30_300), (0.2203, 0.26))     # room 2 again

    def test_a_room_with_no_map_inside_a_room_that_has_one(self):
        """Room 8 is drawn at (6,100, 4,600) on the main map, and on room
        1's map where that ground lies; room 1 around it is as it was."""
        self.assertPlace(map_world.place(7, 70, 20_600, 0, 20_600), (0.61, 0.46))
        self.assertPlace(map_world.place(7, 71, 20_600, 0, 20_600), (0.775, 0.6))
        self.assertPlace(map_world.place(7, 71, 20_400, 0, 20_400), (0.2, 0.2))
        self.assertIsNone(map_world.place(7, 70, 20_400, 0, 20_400))

    def test_rooms_of_one_box_at_different_heights(self):
        """From the lower height up to the higher, and 0 is no end."""
        for height, chart in ((999, 73), (0, 73), (-5, 73), (1000, 74), (2999.9, 74)):
            with self.subTest(height=height):
                other = 73 if chart == 74 else 74
                self.assertPlace(map_world.place(7, chart, 40_500, height, 40_500), (0.5, 0.5))
                self.assertIsNone(map_world.place(7, other, 40_500, height, 40_500))
                self.assertIsNone(map_world.place(7, 70, 40_500, height, 40_500))

    def test_a_height_that_is_no_room_s_is_ground(self):
        self.assertPlace(map_world.place(7, 70, 40_500, 3000, 40_500), (4.05, 4.05))
        self.assertPlace(map_world.place(7, 74, 40_500, 3000, 40_500), (35.5, 39.5))

    def test_rooms_of_one_box_told_apart_by_the_map_asked_about(self):
        for chart in (75, 76):
            with self.subTest(chart=chart):
                self.assertPlace(map_world.place(7, chart, 51_000, 0, 51_500), (0.5, 0.75))
        self.assertIsNone(map_world.place(7, 70, 51_000, 0, 51_500))
        self.assertIsNone(map_world.place(7, 71, 51_000, 0, 51_500))

    def test_two_rooms_of_one_box_and_no_map(self):
        """Nothing tells them apart: the lower id's move. The client's one
        such pair is the same row twice."""
        self._rows({"7": [1.0, 1.0, 0, 0]}, {"70": [10_000, 10_000, 0, 0]},
                   rooms={"9": [7, 0, 0, 100, 0, 100, 0, 0, 5000, 5000, 1.0, 1.0],
                          "4": [7, 0, 0, 100, 0, 100, 0, 0, 2000, 3000, 1.0, 1.0]})
        self.assertPlace(map_world.place(7, 70, 50, 0, 50), (0.205, 0.305))

    def test_two_rooms_that_name_one_map(self):
        """No two do in the client. Here the map's west half is room 5 and
        its east half room 6. The map is in the frame of the lower id's
        room, each room is on it where the two tables put it, and the way
        back knows a place in either for the room's."""
        self._rows({"7": [1.0, 1.0, 0, 0]}, {"71": [2000, 2000, 20_000, 20_000]},
                   rooms={"6": [7, 71, 21_000, 22_000, 20_000, 22_000, 0, 0, 0, 0, 1.0, 1.0],
                          "5": [7, 71, 20_000, 21_000, 20_000, 22_000, 0, 0, -17_000, -16_000, 2.0, 0.5]})
        self.assertEqual({key: room.key for key, room in map_world._table().own.items()}, {(7, 71): 5})
        self.assertPlace(map_world.place(7, 71, 5000, 0, 4500), (0.5, 0.5))         # ground, by room 5's move
        self.assertPlace(map_world.place(7, 71, 20_500, 0, 21_000), (0.25, 0.5))
        self.assertPlace(map_world.place(7, 71, 21_500, 0, 21_000), (0.75, 0.5))
        self.assertPlace(map_world.world(7, 71, 0.25, 0.5), (20_500, 21_000))
        self.assertPlace(map_world.world(7, 71, 0.75, 0.5), (21_500, 21_000))       # in room 6's box, not room 5's

    def test_a_room_whose_box_is_not_on_the_map_it_names_is_one_with_no_map(self):
        """Map 72 is the zone's ground from x 5,000 and z 2,000, 2,000
        each way. Room 9 names it, with a box far off it that is drawn at
        x 6,000 to 6,400 and z 3,000 to 3,400: on the map. So the map is
        in the frame the room is moved to, not in the room's own. The
        room is moved onto it as onto the main map, and ground keeps its
        place on it."""
        self._rows({"7": [1.0, 1.0, 0, 0]}, {"70": [10_000, 10_000, 0, 0], "72": [2000, 2000, 5000, 2000]},
                   rooms={"9": [7, 72, 60_000, 62_000, 60_000, 62_000, 0, 0, -54_000, -57_000, 0.2, 0.2]})
        table = map_world._table()
        self.assertEqual(table.own, {})
        self.assertEqual([(room.key, room.chart) for room in table.rooms[7]], [(9, None)])
        self.assertPlace(map_world.place(7, 72, 5500, 0, 2500), (0.25, 0.25))       # ground
        self.assertPlace(map_world.on_map(7, 72, 6000, 0, 3000), (0.5, 0.5))
        self.assertPlace(map_world.place(7, 72, 61_000, 0, 61_000), (0.6, 0.6))     # the room, moved
        self.assertPlace(map_world.place(7, 70, 61_000, 0, 61_000), (0.62, 0.32))
        self.assertPlace(map_world.world(7, 72, 0.6, 0.6), (61_000, 61_000))
        self.assertPlace(map_world.world(7, 72, 0.25, 0.25), (5500, 2500))

    def test_how_much_of_a_box_and_its_map_must_lie_on_one_another(self):
        """A half of the smaller of the two, or more. Map 71 is 2,000 each
        way from (20,000, 20,000)."""
        def own_of(*box):
            self._rows({"7": [1.0, 1.0, 0, 0]}, {"71": [2000, 2000, 20_000, 20_000]},
                       rooms={"1": [7, 71, *box, 0, 0, -17_000, -16_000, 2.0, 0.5]})
            return sorted(map_world._table().own)
        self.assertEqual(own_of(20_000, 22_000, 20_000, 22_000), [(7, 71)])         # the map itself
        self.assertEqual(own_of(21_000, 23_000, 20_000, 22_000), [(7, 71)])         # half the box on it
        self.assertEqual(own_of(21_001, 23_001, 20_000, 22_000), [])                # a little less
        self.assertEqual(own_of(20_000, 22_000, 21_000, 23_000), [(7, 71)])         # and down the map
        self.assertEqual(own_of(20_000, 22_000, 21_001, 23_001), [])
        self.assertEqual(own_of(22_000, 24_000, 20_000, 22_000), [])                # the boxes only touch
        self.assertEqual(own_of(0, 100_000, 0, 100_000), [(7, 71)])                 # a box that holds the whole map
        self.assertEqual(own_of(20_100, 20_200, 21_900, 22_000), [(7, 71)])         # a small box in a corner of it
        self.assertEqual(own_of(19_900, 20_100, 20_000, 20_200), [(7, 71)])         # half of a small box
        self.assertEqual(own_of(19_899, 20_099, 20_000, 20_200), [])
        self.assertEqual(own_of(60_000, 62_000, 60_000, 62_000), [])

    def test_a_zone_with_its_own_scales_and_origin_puts_the_box_on_the_map(self):
        """The box is in the zone's centimetres and the map in the tables'
        unit: zone 5 has 0.05 and 0.1 units in a centimetre from (1,000,
        -2,000), so x 2,000 to 10,000 and z 1,000 to 3,000 is map 50."""
        for box, own in (((2000, 10_000, 1000, 3000), [(5, 50)]), ((1100, 1500, -1900, -1700), [])):
            with self.subTest(box=box):
                self._rows({"5": [0.05, 0.1, 1000, -2000]}, {"50": [400, 200, 1100, -1900]},
                           rooms={"1": [5, 50, *box, 0, 0, 100_000, 100_000, 1.0, 1.0]})
                self.assertEqual(sorted(map_world._table().own), own)

    def test_the_way_back(self):
        for chart, across, down, spot in ((70, 0.25, 0.3, (30_500, 30_500)),        # room 2
                                          (70, 0.81, 0.81, (30_300, 30_300)),       # room 3
                                          (70, 0.61, 0.46, (20_600, 20_600)),       # room 8
                                          (70, 0.5, 0.25, (5000, 2500)),            # ground
                                          (70, 0.5, 0.45, (5000, 4500)),            # ground, where room 1 is drawn
                                          (71, 0.5, 0.5, (21_000, 21_000)),         # room 1 on its own map
                                          (71, 0.0, 1.0, (20_000, 22_000)),
                                          (71, 1.5, 0.5, (9000, 4500)),             # ground beside it
                                          (71, -0.125, -1.0, (30_500, 30_500)),     # room 2 on room 1's map
                                          (73, 0.5, 0.5, (40_500, 40_500)), (75, 0.5, 0.75, (51_000, 51_500)),
                                          (70, -3.0, 7.5, (-30_000, 75_000))):
            with self.subTest(chart=chart, across=across, down=down):
                self.assertPlace(map_world.world(7, chart, across, down), spot)
                self.assertPlace(map_world.place(7, chart, *spot[:1], 500, *spot[1:]), (across, down))

    def test_one_place_for_two_positions(self):
        """Room 8 lies in room 1's box: on room 1's map the way back gives
        room 1's position, which is room 8's when it is asked about."""
        self.assertPlace(map_world.world(7, 71, 0.3, 0.3), (20_600, 20_600))
        self.assertPlace(map_world.place(7, 71, 20_600, 0, 20_600), (0.775, 0.6))

    def test_the_way_back_on_a_room_s_map_knows_that_room_s_box_alone(self):
        """(5.25, 5.25) of room 1's map is, read as it is, a position in
        room 2's box. Room 2 is not on that map as it is, so the place is
        ground: room 1's move puts it at (24,000, 9,250)."""
        self.assertPlace(map_world.world(7, 71, 5.25, 5.25), (24_000, 9250))
        self.assertPlace(map_world.place(7, 71, 24_000, 0, 9250), (5.25, 5.25))

    def test_the_way_back_where_two_rooms_with_no_map_are_drawn(self):
        """Room 2 is drawn inside the square room 1 is drawn on, and its
        own box lies there as well. The way back gives the smaller room's
        position, and does not take that for a place in turn."""
        self._rows({"7": [1.0, 1.0, 0, 0]}, {"70": [10_000, 10_000, 0, 0]},
                   rooms={"1": [7, 0, 30_000, 31_000, 30_000, 31_000, 0, 0, -29_000, -28_000, 3.0, 2.0],
                          "2": [7, 0, 1500, 1900, 2500, 2900, 0, 0, 500, 200, 1.0, 1.0]})
        self.assertPlace(map_world.world(7, 70, 0.22, 0.29), (1700, 2700))
        self.assertPlace(map_world.place(7, 70, 1700, 0, 2700), (0.22, 0.29))
        self.assertPlace(map_world.world(7, 70, 0.35, 0.25), (30_000 + 2500 / 3, 30_250))    # room 1 alone is drawn there
        self.assertPlace(map_world.place(7, 70, 30_400, 0, 30_450), (0.22, 0.29))        # one place for two positions

    def test_ids_given_as_text(self):
        """MapFrame.map_id is text and a zone's id may be: the rooms are
        found by either, as by whole numbers."""
        for chart, x, z, spot in ((71, 21_000, 21_000, (0.5, 0.5)),         # a room on its own map
                                  (70, 21_000, 21_000, None),               # and on another map
                                  (70, 30_500, 30_500, (0.25, 0.3)),        # a room with no map
                                  (71, 5000, 4500, (0.5, 0.5)),             # ground on a room's map
                                  (71, 30_500, 30_500, (-0.125, -1.0)),     # a room with no map on it
                                  (70, 5000, 4500, (0.5, 0.45))):           # ground
            for zone_id, map_id in ((7, chart), ("7", str(chart)), (7, str(chart)), ("7", chart)):
                with self.subTest(chart=chart, x=x, zone_id=zone_id, map_id=map_id):
                    for ask in (map_world.place, map_world.on_map):
                        found = ask(zone_id, map_id, x, 0, z)
                        if spot is None or (ask is map_world.on_map and not all(0 <= share <= 1 for share in spot)):
                            self.assertIsNone(found)
                        else:
                            self.assertPlace(found, spot)
        for chart, across, down, spot in ((71, 0.5, 0.5, (21_000, 21_000)), (71, 1.5, 0.5, (9000, 4500)),
                                          (70, 0.25, 0.3, (30_500, 30_500)), (70, 0.5, 0.45, (5000, 4500))):
            for zone_id, map_id in ((7, chart), ("7", str(chart)), (7, str(chart)), ("7", chart)):
                with self.subTest(chart=chart, across=across, zone_id=zone_id, map_id=map_id):
                    self.assertPlace(map_world.world(zone_id, map_id, across, down), spot)

    def test_no_rooms_in_a_file_without_them(self):
        self._bundle(MADE_UP)
        self.assertEqual(map_world._table().rooms, {})
        self.assertEqual(map_world._table().own, {})
        self.assertPlace(map_world.place(5, 50, 6000, 0, 1500), (0.5, 0.25))
        self.assertPlace(map_world.world(5, 50, 0.5, 0.25), (6000, 1500))

    def test_what_is_read(self):
        table = map_world._table()
        self.assertEqual(sorted(table.rooms), [7])
        self.assertEqual([room.key for room in table.rooms[7]], [3, 8, 2, 4, 5, 1, 6, 7])     # the smallest first
        self.assertEqual({key: room.key for key, room in table.own.items()},
                         {(7, 71): 1, (7, 73): 4, (7, 74): 5, (7, 75): 6, (7, 76): 7})
        self.assertEqual(table.rooms[7][3], map_world.Room(4, 73, (40_000, 41_000, 40_000, 41_000), (None, 1000),
                                                           (-35_000, -39_000), (1.0, 1.0), 1_000_000))
        self.assertIsNone(table.rooms[7][0].chart)

    def test_a_number_that_is_no_number(self):
        for value in (math.nan, math.inf, -math.inf, None, "6000", True, 10 ** 400):
            with self.subTest(value=value):
                self.assertIsNone(map_world.place(7, 70, value, 0, 30_500))
                self.assertIsNone(map_world.place(7, 70, 30_500, value, 30_500))
                self.assertIsNone(map_world.place(7, 71, 30_500, 0, value))
                self.assertIsNone(map_world.world(7, 71, value, 0.5))

    def test_a_move_too_large_for_a_number(self):
        self._rows({"7": [1.0, 1.0, 0, 0]}, {"70": [10_000, 10_000, 0, 0], "71": [2000, 2000, 0, 0]},
                   rooms={"1": [7, 0, 0, 1e300, 0, 1e300, 0, 0, 1e300, 1e300, 1e300, 1e-300],
                          "2": [7, 71, 0, 1000, 0, 1000, 0, 0, 1e308, -1e308, 1e-300, 1e-300]})
        self.assertEqual(len(map_world._table().rooms[7]), 2)
        self.assertEqual({key: room.key for key, room in map_world._table().own.items()}, {(7, 71): 2})
        self.assertIsNone(map_world.place(7, 70, 1e299, 0, 1e299))
        self.assertIsNone(map_world.on_map(7, 70, 1e299, 0, 1e299))
        self.assertIsNone(map_world.place(7, 71, 5000, 0, 5000))
        self.assertIsNone(map_world.place(7, 71, 1e299, 0, 1e299))
        for chart in (70, 71):
            for spot in ((0.5, 0.5), (1e300, -1e300), (-1e304, 1e304)):
                with self.subTest(chart=chart, spot=spot):
                    found = map_world.world(7, chart, *spot)
                    self.assertTrue(found is None or all(map(math.isfinite, found)), found)

    def test_a_box_too_large_for_a_number_on_its_map(self):
        """Whether a room's box lies on the map it names is a sum of the
        file's numbers too: whatever they are, the file is read."""
        for name, zone, chart, box in (("a zone's scale", [1e300, 1e300, 0, 0], [2000, 2000, 0, 0], (-1e300, 1e300)),
                                       ("an origin", [1.0, 1.0, 1e308, -1e308], [2000, 2000, 0, 0], (-1e308, 1e308)),
                                       ("a map", [1.0, 1.0, 0, 0], [1e308, 1e308, 1e308, -1e308], (0, 1e308)),
                                       ("all of them", [1e308, 1e308, -1e308, 1e308], [1e308, 1e308, -1e308, 1e308],
                                        (-1e308, 1e308))):
            with self.subTest(name):
                self._rows({"7": zone}, {"71": chart}, rooms={"1": [7, 71, *box, *box, 0, 0, 5.0, 5.0, 1.0, 1.0]})
                table = map_world._table()
                self.assertEqual([room.key for room in table.rooms[7]], [1])
                self.assertIn(table.rooms[7][0].chart, (71, None))
                found = map_world.place(7, 71, 100, 0, 100)
                self.assertTrue(found is None or all(map(math.isfinite, found)), found)


class TestFiles(Bundle):
    """A file that is missing, broken or not the script's never raises."""

    def _nothing(self):
        self.assertIsNone(map_world.place(5, 50, 6000, 0, 1500))
        self.assertIsNone(map_world.on_map(5, 50, 6000, 0, 1500))
        self.assertIsNone(map_world.metres_across(5, 50))
        self.assertIsNone(map_world.world(5, 50, 0.5, 0.5))
        self.assertTrue(map_world.on_floor(61, 0))

    def test_no_file(self):
        self._bundle()
        self._nothing()

    def test_a_file_that_comes_later_is_read(self):
        path = self._bundle()
        self._nothing()
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(MADE_UP), encoding="utf-8")
        self.assertPlace(map_world.place(5, 50, 6000, 0, 1500), (0.5, 0.25))

    def test_a_folder_where_the_file_should_be(self):
        path = self._bundle()
        path.mkdir(parents=True)
        self._nothing()

    def test_the_file_is_kept_once_read(self):
        path = self._bundle(MADE_UP)
        self.assertPlace(map_world.place(5, 50, 6000, 0, 1500), (0.5, 0.25))
        path.unlink()
        self.assertPlace(map_world.place(5, 50, 6000, 0, 1500), (0.5, 0.25))

    def test_a_file_that_is_not_the_script_s(self):
        for name, text in (("empty", ""), ("cut", json.dumps(MADE_UP)[:-20]), ("not JSON", "zones = {}"),
                           ("a list", "[1, 2, 3]"), ("a number", "7"), ("text", '"zones"'), ("null", "null"),
                           ("not text", b"\xff\xfe\xff"), ("nor that", b"\x80\x81{}"),
                           ("nested too deep", "[" * 200_000),
                           ("no tables", "{}"), ("tables that are lists", '{"zones": [], "maps": [], "floors": []}'),
                           ("tables that are numbers", '{"zones": 1, "maps": 2.5, "floors": null}')):
            with self.subTest(name):
                self._bundle(text=text)
                self._nothing()

    def test_a_broken_file_is_not_asked_for_again(self):
        path = self._bundle(text="not JSON")
        self._nothing()
        path.write_text(json.dumps(MADE_UP), encoding="utf-8")
        self._nothing()
        map_world._read.cache_clear()
        self.assertIsNotNone(map_world.place(5, 50, 6000, 0, 1500))

    def test_a_file_too_long_is_not_read(self):
        text = json.dumps(MADE_UP)
        with mock.patch.object(map_world, "MAX_FILE", len(text) - 1):
            self._bundle(text=text)
            self._nothing()
        with mock.patch.object(map_world, "MAX_FILE", len(text)):
            self._bundle(text=text)
            self.assertIsNotNone(map_world.place(5, 50, 6000, 0, 1500))

    def test_windows_line_endings(self):
        self._bundle(text=json.dumps(MADE_UP, indent=0).replace("\n", "\r\n"))
        self.assertPlace(map_world.place(5, 50, 6000, 0, 1500), (0.5, 0.25))

    def test_a_truth_is_no_id(self):
        """A look-up takes True for 1."""
        self._rows({"1": [1.0, 1.0, 0, 0]}, {"1": [100, 100, 0, 0]}, {"1": [10, 20]})
        self.assertPlace(map_world.place(1, 1, 50, 0, 25), (0.5, 0.25))
        self.assertIsNone(map_world.place(True, 1, 50, 0, 25))
        self.assertIsNone(map_world.place(1, True, 50, 0, 25))
        self.assertFalse(map_world.on_floor(1, 5))
        self.assertTrue(map_world.on_floor(True, 5))

    def test_a_row_that_is_not_four_numbers_is_a_zone_or_map_not_known(self):
        good = "[0.05, 0.05, 0, 0]"
        for name, row in (("three", "[1, 1, 0]"), ("five", "[1, 1, 0, 0, 0]"), ("text", '["1", 1, 0, 0]'),
                          ("a truth", "[true, 1, 0, 0]"), ("nothing", "[null, 1, 0, 0]"), ("a table", '{"w": 1}'),
                          ("a number", "5"), ("a width of nought", "[0, 1, 0, 0]"), ("a height below it", "[1, -1, 0, 0]"),
                          ("no number", "[NaN, 1, 0, 0]"), ("no end", "[1, 1, Infinity, 0]"),
                          ("too large", "[1, 1, 0, 1e999]"), ("too long", "[1, 1, 0, " + "9" * 400 + "]"),
                          ("a list inside", "[[1], 1, 0, 0]")):
            with self.subTest(name):
                self._bundle(text='{"zones": {"5": ' + row + ', "6": ' + good + '}, "maps": {"50": ' + good
                             + ', "51": ' + row + '}, "floors": {}}')
                self.assertIsNone(map_world.place(5, 50, 6000, 0, 1500))    # the zone's row
                self.assertIsNone(map_world.place(6, 51, 6000, 0, 1500))    # the map's row
                self.assertIsNotNone(map_world.place(6, 50, 6000, 0, 1500))

    def test_a_number_with_too_many_digits_for_python(self):
        """Python refuses to read a whole number of more than 4,300 digits;
        the file is then not the script's."""
        self._bundle(text='{"zones": {"5": [1, 1, 0, ' + "9" * 5000 + ']}, "maps": {"50": [1, 1, 0, 0]}}')
        self._nothing()

    def test_a_key_that_is_no_id(self):
        row = [1.0, 1.0, 0, 0]
        self._rows({"5": row, "five": row, "5.0": row, "-6": row, "": row, " 7": row, "8" * 11: row},
                   {"50": row, "x": row})
        self.assertEqual(sorted(map_world._table().zones), [5])
        self.assertEqual(sorted(map_world._table().maps), [50])

    def test_a_floor_that_is_no_floor(self):
        row = [100, 100, 0, 0]
        maps = {str(key): row for key in range(1, 12)}
        self._rows({"5": [1.0, 1.0, 0, 0]}, maps, {
            "1": [10, 20], "2": [None, 20], "3": [10, None], "4": [None, None],     # floors
            "5": [20, 10], "6": [10, 10], "7": [10], "8": ["10", 20], "9": [10, 20, 30], "10": 15, "11": [True, 20],
            "x": [10, 20]})
        self.assertEqual(map_world._table().floors,
                         {1: (10, 20), 2: (None, 20), 3: (10, None), 4: (None, None)})
        for chart in range(5, 12):
            with self.subTest(chart=chart):
                self.assertTrue(map_world.on_floor(chart, 15))
                self.assertTrue(map_world.on_floor(chart, 999))
        self.assertEqual([map_world.on_floor(1, height) for height in (9, 10, 19, 20)], [False, True, True, False])
        self.assertEqual([map_world.on_floor(2, height) for height in (-999, 19, 20)], [True, True, False])
        self.assertEqual([map_world.on_floor(3, height) for height in (9, 10, 999)], [False, True, True])
        self.assertTrue(map_world.on_floor(4, 15))

    def test_a_floor_with_a_number_that_is_no_number(self):
        self._bundle(text='{"zones": {}, "maps": {}, "floors": {"1": [NaN, 20], "2": [10, Infinity], "3": [1, 2]}}')
        self.assertEqual(map_world._table().floors, {3: (1, 2)})

    def _with_rooms(self, rooms: str):
        self._bundle(text='{"zones": {"7": [1.0, 1.0, 0, 0]}, "maps": {"70": [10000, 10000, 0, 0]}, "floors": {}, '
                          '"rooms": ' + rooms + "}")

    def test_a_room_s_row_that_is_no_room_is_left_out_alone(self):
        """The room beside it is still moved, and a place in the broken
        one's box is ground."""
        def but(index, value):
            return json.dumps(GOOD_ROOM[:index] + [value] + GOOD_ROOM[index + 1:])
        other = "[7, 0, 40000, 41000, 40000, 41000, 0, 0, -39000, -39000, 1.0, 1.0]"
        for name, row in (("eleven", json.dumps(GOOD_ROOM[:-1])), ("thirteen", json.dumps(GOOD_ROOM + [1])),
                          ("a zone in text", but(0, "7")), ("a truth", but(0, True)), ("nothing", but(1, None)),
                          ("no zone", but(0, 0)), ("a zone below nought", but(0, -7)), ("a zone in parts", but(0, 7.0)),
                          ("a map below nought", but(1, -1)), ("a map in parts", but(1, 71.5)),
                          ("a box with no width", but(3, 30_000)), ("a box turned round", but(3, 29_000)),
                          ("a box with no depth", but(5, 30_000)), ("a box turned the other way", but(5, 100)),
                          ("a scale of nought", but(10, 0)), ("a scale below it", but(10, -3.0)),
                          ("the other scale of nought", but(11, 0.0)),
                          ("heights turned round", json.dumps(GOOD_ROOM[:6] + [2000, 1000] + GOOD_ROOM[8:])),
                          ("heights with nothing between", json.dumps(GOOD_ROOM[:6] + [1000, 1000] + GOOD_ROOM[8:])),
                          ("no number", but(8, 0).replace("-28000", "NaN")),
                          ("no end", but(8, 0).replace("-28000", "Infinity")),
                          ("too large", but(8, 0).replace("-28000", "1e999")),
                          ("too long", but(8, 0).replace("-28000", "9" * 400)),
                          ("a list inside", but(2, [30_000])), ("a table", '{"zone": 7}'), ("a number", "5"),
                          ("text", '"a room"'), ("null", "null")):
            with self.subTest(name):
                self._with_rooms('{"1": ' + row + ', "2": ' + other + "}")
                self.assertEqual({zone: [room.key for room in rooms]
                                  for zone, rooms in map_world._table().rooms.items()}, {7: [2]})
                self.assertEqual(map_world._table().own, {})
                self.assertPlace(map_world.place(7, 70, 40_500, 0, 40_500), (0.15, 0.15))
                self.assertPlace(map_world.place(7, 70, 30_500, 0, 30_500), (3.05, 3.05))

    def test_a_room_s_row_that_is_one(self):
        for name, row, spot in (("as the script writes it", GOOD_ROOM, (0.25, 0.3)),
                                ("with a top", GOOD_ROOM[:6] + [0, 500] + GOOD_ROOM[8:], (0.25, 0.3)),
                                ("with a bottom", GOOD_ROOM[:6] + [-200, 0] + GOOD_ROOM[8:], (0.25, 0.3)),
                                ("with both, and the place above them", GOOD_ROOM[:6] + [-200, 100] + GOOD_ROOM[8:],
                                 (3.05, 3.05)),
                                ("a box in parts of a centimetre", [7, 0, 29_999.5, 31_000.5, 30_000, 31_000, 0, 0,
                                                                    -29_001, -28_000, 3, 2], (0.25, 0.3))):
            with self.subTest(name):
                self._with_rooms(json.dumps({"1": row}))
                self.assertEqual([room.key for room in map_world._table().rooms[7]], [1])
                self.assertPlace(map_world.place(7, 70, 30_500, 300, 30_500), spot)

    def test_a_room_s_key_that_is_no_id(self):
        self._with_rooms(json.dumps({"1": GOOD_ROOM, "one": GOOD_ROOM, "-2": GOOD_ROOM, "3.0": GOOD_ROOM, "": GOOD_ROOM}))
        self.assertEqual([room.key for room in map_world._table().rooms[7]], [1])

    def test_rooms_that_are_no_table(self):
        for rooms in ("[]", "5", "null", '"rooms"', "[[7, 0, 1, 2, 1, 2, 0, 0, 0, 0, 1, 1]]", "true"):
            with self.subTest(rooms):
                self._with_rooms(rooms)
                self.assertEqual(map_world._table().rooms, {})
                self.assertEqual(map_world._table().own, {})
                self.assertPlace(map_world.place(7, 70, 30_500, 0, 30_500), (3.05, 3.05))
                self.assertPlace(map_world.world(7, 70, 0.25, 0.3), (2500, 3000))

    def test_a_room_of_a_zone_or_a_map_the_file_does_not_have(self):
        """It is read, and a place in it is on no map."""
        self._with_rooms(json.dumps({"1": [9] + GOOD_ROOM[1:], "2": [7, 99] + GOOD_ROOM[2:]}))
        self.assertEqual(sorted(map_world._table().rooms), [7, 9])
        self.assertIsNone(map_world.place(9, 70, 30_500, 0, 30_500))
        self.assertIsNone(map_world.place(7, 99, 30_500, 0, 30_500))
        self.assertIsNone(map_world.place(7, 70, 30_500, 0, 30_500))    # in the room of map 99
        self.assertIsNone(map_world.world(7, 99, 0.5, 0.5))


class TestShipped(unittest.TestCase):
    """The file the app ships, as scripts/extract_map_world.py writes it."""

    @classmethod
    def setUpClass(cls):
        cls.text = SHIPPED.read_bytes().decode("utf-8").replace("\r\n", "\n")
        cls.data = json.loads(cls.text)

    def setUp(self):
        map_world._read.cache_clear()
        self.addCleanup(map_world._read.cache_clear)

    def test_it_is_the_file_the_module_reads(self):
        self.assertEqual(map_world.world_file(), SHIPPED)
        self.assertLess(SHIPPED.stat().st_size, map_world.MAX_FILE // 4)

    def test_what_it_holds(self):
        self.assertEqual(list(self.data), ["generated", "client", "zones", "maps", "floors", "rooms"])
        self.assertGreater(len(self.data["zones"]), 1000)
        self.assertGreater(len(self.data["maps"]), 2600)
        self.assertGreater(len(self.data["rooms"]), 400)
        for key, chart in (("103", TOP), ("104", MIDDLE), ("105", BOTTOM)):
            self.assertEqual(self.data["rooms"][key][:2], [KYNE, chart])
            self.assertEqual(self.data["rooms"][key][2:8], self.data["rooms"]["103"][2:8])
        for zone in (TAMRIEL_ZONE, KYNE):
            self.assertIn(str(zone), self.data["zones"])
        for chart in (TAMRIEL, KYNE_MAP, TOP, MIDDLE, BOTTOM):
            self.assertIn(str(chart), self.data["maps"])
        self.assertEqual(self.data["maps"][str(TAMRIEL)], [2_500_000, 2_500_000, 0, -350_000])
        self.assertEqual(self.data["zones"][str(TAMRIEL_ZONE)], [1.0, 1.0, 0, 0])

    def test_a_zone_is_two_scales_and_an_origin(self):
        for key, row in self.data["zones"].items():
            self.assertTrue(key.isascii() and key.isdigit() and str(int(key)) == key, key)
            self.assertEqual([type(cell) for cell in row], [float, float, int, int], key)
            self.assertTrue(0 < row[0] < 100 and 0 < row[1] < 100, key)

    def test_a_map_is_a_size_and_a_corner(self):
        unsized = []
        for key, row in self.data["maps"].items():
            self.assertTrue(key.isascii() and key.isdigit() and str(int(key)) == key, key)
            self.assertEqual([type(cell) for cell in row], [int, int, int, int], key)
            self.assertTrue(row[0] >= 0 and row[1] >= 0, key)
            if not (row[0] and row[1]):
                unsized.append(key)
        self.assertLessEqual(len(unsized), 10, unsized)

    def test_a_floor_is_of_a_map_of_the_file(self):
        self.assertEqual(sorted(self.data["floors"]),
                         [str(TOP), str(MIDDLE), str(BOTTOM), str(REEF_ROOM), str(REEF_CAVE)])
        for key, (low, high) in self.data["floors"].items():
            self.assertIn(key, self.data["maps"])
            self.assertTrue(low is None or high is None or low < high, key)

    def test_a_room_is_twelve_numbers_of_a_zone_and_a_map_of_the_file(self):
        named = []
        for key, row in self.data["rooms"].items():
            self.assertTrue(key.isascii() and key.isdigit() and str(int(key)) == key, key)
            self.assertEqual([type(cell) for cell in row], [int] * 10 + [float, float], key)
            zone, chart, low_x, high_x, low_z, high_z, low, high, _east, _south, scale_east, scale_south = row
            self.assertIn(str(zone), self.data["zones"], key)
            self.assertTrue(chart == 0 or str(chart) in self.data["maps"], key)
            self.assertTrue(low_x < high_x and low_z < high_z, key)
            self.assertTrue(0.001 <= scale_east <= 1000 and 0.001 <= scale_south <= 1000, key)
            self.assertTrue(low == 0 or high == 0 or low < high, key)
            named += [(zone, chart)] if chart else []
        self.assertEqual(len(named), len(set(named)))       # no two rooms name one map
        self.assertEqual(len({chart for _zone, chart in named}), len(named))

    def test_the_module_reads_every_room(self):
        table = map_world._table()
        self.assertEqual(sorted(room.key for rooms in table.rooms.values() for room in rooms),
                         sorted(int(key) for key in self.data["rooms"]))
        self.assertEqual(sorted(table.rooms), sorted({row[0] for row in self.data["rooms"].values()}))
        for rooms in table.rooms.values():
            self.assertEqual([room.area for room in rooms], sorted(room.area for room in rooms))

    def _lying_on(self, row) -> float:
        """The part of the smaller of a room's box and the square of the
        map it names that lies on the other, by the file's rows."""
        zone, chart, low_x, high_x, low_z, high_z = row[:6]
        east, south, origin_x, origin_y = self.data["zones"][str(zone)]
        width, height, left, top = self.data["maps"][str(chart)]
        wide = min(origin_x + high_x * east, left + width) - max(origin_x + low_x * east, left)
        high = min(origin_y + high_z * south, top + height) - max(origin_y + low_z * south, top)
        box = (high_x - low_x) * east * (high_z - low_z) * south
        return max(0.0, wide) * max(0.0, high) / min(box, width * height)

    def test_a_room_s_own_map_is_one_its_box_lies_on(self):
        """Every room of the client that names a map has four fifths or
        more of its box on that map, or of the map on its box, but one:
        room 367 of Crimson Cove, whose box is nowhere on map 2700. That
        room is read as one with no map."""
        table = map_world._table()
        named = {(row[0], row[1]): (int(key), self._lying_on(row))
                 for key, row in self.data["rooms"].items() if row[1]}
        off = {pair: key for pair, (key, part) in named.items() if part < 0.5}
        self.assertEqual(off, {(138, 2700): 367})
        self.assertEqual(named[138, 2700][1], 0.0)
        self.assertGreater(min(part for pair, (key, part) in named.items() if pair not in off), 0.79)
        self.assertEqual({pair: room.key for pair, room in table.own.items()},
                         {pair: key for pair, (key, part) in named.items() if pair not in off})
        self.assertEqual([room.chart for room in table.rooms[138] if room.key == 367], [None])
        for (zone, chart), room in table.own.items():
            self.assertEqual(room.chart, chart)
            self.assertIn(room, table.rooms[zone])

    def test_sorted_by_id_a_row_to_a_line(self):
        """So that a patch shows as the rows it changed."""
        for name in ("zones", "maps", "floors", "rooms"):
            keys = list(self.data[name])
            self.assertEqual(keys, sorted(keys, key=int), name)
        lines = self.text.split("\n")
        rows = sum(len(self.data[name]) for name in ("zones", "maps", "floors", "rooms"))
        self.assertEqual(len(lines), rows + 13)
        self.assertNotIn(" ", self.text)

    def test_the_module_knows_every_zone_and_every_map_with_a_size(self):
        table = map_world._table()
        self.assertEqual(sorted(table.zones), sorted(int(key) for key in self.data["zones"]))
        self.assertEqual(sorted(table.maps),
                         sorted(int(key) for key, row in self.data["maps"].items() if row[0] and row[1]))
        self.assertEqual(table.floors, {int(key): tuple(row) for key, row in self.data["floors"].items()})
        for chart, row in table.maps.items():
            self.assertEqual(row, tuple(self.data["maps"][str(chart)]))

    def test_every_map_has_a_size_in_metres_in_every_zone(self):
        """No row of the file makes a sum fail. A zone's (0, 0) has a place
        on a map unless it lies in a room that has a map of its own."""
        table = map_world._table()
        for chart in table.maps:
            size = map_world.metres_across(KYNE, chart)
            self.assertTrue(size is not None and size[0] > 0 and size[1] > 0, chart)
        for zone in table.zones:
            in_a_room = any(room.chart and map_world._over(room, 0, 0) for room in table.rooms.get(zone, ()))
            self.assertEqual(map_world.place(zone, TAMRIEL, 0, 0, 0) is None, in_a_room, zone)
            self.assertIsNotNone(map_world.world(zone, TAMRIEL, 0.5, 0.5), zone)

    def test_no_room_s_row_makes_a_sum_fail(self):
        """Each room's middle on its own map and on Tamriel's: a place, or
        none, and no error; and the way back from the room's own map. The
        place need not be on the map's square: three rooms of zone 1502
        have one box, larger than the maps they name."""
        table = map_world._table()
        for zone, rooms in table.rooms.items():
            for room in rooms:
                x, z = (room.box[0] + room.box[1]) / 2, (room.box[2] + room.box[3]) / 2
                height = room.band[0] if room.band[0] is not None else (room.band[1] or 1) - 1
                for chart in (room.chart, TAMRIEL):
                    if chart is not None:
                        spot = map_world.place(zone, chart, x, height, z)
                        self.assertTrue(spot is None or all(map(math.isfinite, spot)), room.key)
                if room.chart is not None:
                    self.assertIsNotNone(map_world.world(zone, room.chart, 0.5, 0.5), room.key)


class TestImport(unittest.TestCase):

    def test_nothing_is_read_and_no_qt_at_import(self):
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import map_world; "
                "print(map_world._read.cache_info().currsize, "
                "sorted(name for name in sys.modules if name.split('.')[0] in ('PySide6', 'shiboken6')))")
        done = subprocess.run([sys.executable, "-X", "utf8", "-c", code, str(REPO / "src")],
                              capture_output=True, text=True, timeout=120, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.strip(), "0 []")


if __name__ == "__main__":
    unittest.main()
