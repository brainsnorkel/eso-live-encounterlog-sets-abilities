#!/usr/bin/env python3
"""Which boss rooms have a picture and which fight gets one (issue #562): the
table src/map_rooms.py reads, by made-up rows and by the one that ships."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import map_rooms

ROW = {"maps": {"10": [0.2, 0.4, 0.2, 0.4], "11": [0.0, 1.0, 0.0, 1.0]}, "tilted": [0.1, 0.65]}


class RoomsCase(unittest.TestCase):

    def table(self, data):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "rooms.json"
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        patch = mock.patch.object(map_rooms, "rooms_file", return_value=path)
        patch.start()
        self.addCleanup(patch.stop)
        map_rooms._table.cache_clear()
        self.addCleanup(map_rooms._table.cache_clear)


class TestWhichRoom(RoomsCase):

    def _keys(self, map_id, *places):
        return [room.key for room in map_rooms.rooms_of(map_id, list(places))]

    def test_a_fight_in_the_room_has_it(self):
        self.table({"a": ROW})
        room, = map_rooms.rooms_of("10", [(0.25, 0.3), (0.3, 0.35)])
        self.assertEqual((room.key, room.box, room.pad, room.high), ("a", (0.2, 0.4, 0.2, 0.4), 0.1, 0.65))
        self.assertEqual(map_rooms.rooms_of(10, [(0.25, 0.3)]), [room])
        self.assertEqual(map_rooms.rooms_of("11", [(0.5, 0.6)])[0].box, (0.0, 1.0, 0.0, 1.0))

    def test_one_elsewhere_or_that_ran_out_of_it_has_none(self):
        self.table({"a": ROW})
        here, away = (0.3, 0.3), (0.5, 0.5)
        self.assertEqual(self._keys("10", away), [])
        self.assertEqual(self._keys("10", *[here] * 17, *[away] * 3), [])
        self.assertEqual(self._keys("10", *[here] * 18, *[away] * 2), ["a"])
        self.assertEqual(self._keys("12", here), [])
        self.assertEqual(self._keys("10"), [])
        self.assertEqual(self._keys(None, here), [])
        self.assertEqual([map_rooms.has_rooms(map_id) for map_id in ("10", 10, "12", None)],
                         [True, True, False, False])

    def test_a_fight_in_two_rooms_has_both(self):
        """The one with more of the players first; one a player only passed
        through, with less than one place in a hundred, is not drawn."""
        self.table({"a": ROW, "b": dict(ROW, maps={"10": [0.6, 0.8, 0.6, 0.8]}),
                    "c": dict(ROW, maps={"10": [0.6, 0.8, 0.2, 0.4]})})
        west, east, north = (0.3, 0.3), (0.7, 0.7), (0.7, 0.3)
        self.assertEqual(self._keys("10", *[west] * 40, *[east] * 60), ["b", "a"])
        self.assertEqual(self._keys("10", *[west] * 99, east), ["a", "b"])
        self.assertEqual(self._keys("10", *[west] * 200, *[east] * 100, north), ["a", "b"])

    def test_a_fight_in_two_squares_of_a_path_has_the_whole_path(self):
        """In three seconds through the middle one, and before it came to the
        last; what lies on neither is still counted."""
        self.table({"b": dict(ROW, path="way"), "z": ROW | {"maps": {"10": [0.8, 0.9, 0.8, 0.9]}},
                    **{key: {"maps": {"10": [x, x + 0.2, 0.2, 0.4]}, "tilted": [0.1, 0.65], "path": "way"}
                       for key, x in (("a", 0.0), ("c", 0.4), ("d", 0.6))}})
        first, second, third, away = (0.1, 0.3), (0.3, 0.3), (0.5, 0.3), (0.5, 0.5)
        self.assertEqual(self._keys("10", *[third] * 300, second, *[first] * 100), ["c", "a", "b", "d"])
        self.assertEqual(self._keys("10", *[third] * 300, second), ["c"])
        self.assertEqual(self._keys("10", *[third] * 50, *[first] * 30, *[away] * 20), [])
        few = [place for place in ((0.1, 0.3), (0.3, 0.3), (0.7, 0.3)) for _ in range(3)]
        self.assertEqual(self._keys("10", *[third] * 700, *[first] * 100, *few, *[away] * 85), ["c", "a", "b", "d"])

    def test_a_room_of_floors_is_its_first_one(self):
        way = {"10": [0.3, 0.32, 0.3, 0.32]}
        self.table({"top": ROW, "low": dict(ROW, next=["mid", way]), "mid": dict(ROW, next=["top", way]),
                    "loop": dict(ROW, maps={"12": ROW["maps"]["11"]}, next=["loop", {"12": way["10"]}])})
        low, = map_rooms.rooms_of("10", [(0.25, 0.3)])
        self.assertEqual((low.key, low.next, low.way), ("low", "mid", (0.3, 0.32, 0.3, 0.32)))
        self.assertEqual([floor.key for floor in map_rooms.floors_of(low, 10)], ["low", "mid", "top"])
        top = map_rooms.floors_of(low, "10")[-1]
        self.assertEqual([floor.key for floor in map_rooms.floors_of(top, "10")], ["top"])
        # On a map without the stairs there is no next floor to tell
        self.assertEqual(map_rooms.floors_of(map_rooms.rooms_of("11", [(0.5, 0.6)])[0], "11")[0].next, "")

    def test_the_next_floor_begins_when_half_the_living_are_at_its_stairs(self):
        way = (0.0, 0.1, 0.0, 0.1)
        low, mid, top = (map_rooms.Room(key, (0, 1, 0, 1), 0.1, 0.65, after, way if after else ())
                         for key, after in (("low", "mid"), ("mid", "top"), ("top", "")))
        there, away = (0.05, 0.05), (0.5, 0.5)
        moments = [[away] * 4, [there] + [away] * 3, [there] * 2 + [away] * 2, [away] * 4, [there] * 2,
                   [there] * 3 + [away], [there] * 4]
        seconds = list(range(0, 7000, 1000))
        self.assertEqual(map_rooms.floor_times([low, mid, top], seconds, moments), [2000, 5000])
        self.assertEqual(map_rooms.floor_times([low, mid, top], seconds, moments[:4]), [2000])
        self.assertEqual(map_rooms.floor_times([low], seconds, moments), [])
        self.assertEqual(map_rooms.floor_times([low, mid], seconds, [[]] * 7), [])
        # Two of two there say nothing: a wipe's last players may stand anywhere
        self.assertEqual(map_rooms.floor_times([low, mid], seconds, [[there] * 2] * 7), [])

    def test_of_two_the_one_that_holds_more(self):
        near = {"maps": {"10": [0.24, 0.5, 0.2, 0.4]}, "tilted": [0.1, 0.65]}
        self.table({"near": near, "a": ROW})
        self.assertEqual(self._keys("10", (0.23, 0.3), (0.3, 0.3), (0.35, 0.3)), ["a"])
        self.assertEqual(self._keys("10", (0.41, 0.3), (0.3, 0.3), (0.35, 0.3)), ["near"])


class TestABadTable(RoomsCase):

    def test_none_or_one_that_does_not_read_is_no_rooms(self):
        for text in ("", "{", "[]", "null", '"rooms"'):
            with self.subTest(text):
                self.table(text)
                self.assertEqual(map_rooms.keys(), [])
        map_rooms._table.cache_clear()
        with mock.patch.object(map_rooms, "rooms_file", return_value=Path("no such file")):
            self.assertEqual(map_rooms.rooms_of("10", [(0.25, 0.3)]), [])

    def test_a_bad_row_leaves_the_others(self):
        bad = {"b": None, "c": {}, "d": {"maps": [], "tilted": [0.1, 0.65]},
               "e": {"maps": {"10": [0.4, 0.2, 0.2, 0.4]}, "tilted": [0.1, 0.65]},
               "f": {"maps": {"10": [0.2, 0.4, 0.2]}, "tilted": [0.1, 0.65]},
               "g": {"maps": {"10": [0.2, 0.4, 0.2, 0.4]}, "tilted": [0.1, 0.3]},
               "h": {"maps": {"10": [0.2, "x", 0.2, 0.4]}, "tilted": [0.1, 0.65]},
               "i": {"maps": {"10": [0.2, 0.4, 0.2, 0.4]}, "tilted": [0.1]}}
        self.table({**bad, "a": ROW})
        self.assertEqual(map_rooms.keys(), ["a"])


class TestTheShippedTable(unittest.TestCase):

    def test_every_room_has_both_pictures_and_no_picture_is_left_over(self):
        map_rooms._table.cache_clear()
        keys = map_rooms.keys()
        self.assertGreaterEqual(len(keys), 3)
        named = {f"{key}-{view}.webp" for key in keys for view in ("flat", "tilted")}
        self.assertEqual({path.name for path in map_rooms.rooms_dir().glob("*")}, named)

    def test_the_rooms_lie_on_their_maps(self):
        for map_id, rooms in map_rooms._table().items():
            for room in rooms:
                with self.subTest(room.key, map=map_id):
                    x0, x1, y0, y1 = room.box
                    self.assertTrue(-0.1 < x0 < x1 < 1.1 and -0.1 < y0 < y1 < 1.1)
                    self.assertAlmostEqual(x1 - x0, y1 - y0, delta=(x1 - x0) * 0.02)


if __name__ == "__main__":
    sys.exit(unittest.main())
