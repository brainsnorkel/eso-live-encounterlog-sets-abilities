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

    def test_a_fight_in_the_room_has_it(self):
        self.table({"a": ROW})
        room = map_rooms.room_of("10", (0.25, 0.3, 0.25, 0.35))
        self.assertEqual((room.key, room.box, room.pad, room.high), ("a", (0.2, 0.4, 0.2, 0.4), 0.1, 0.65))
        self.assertEqual(map_rooms.room_of(10, (0.25, 0.3, 0.25, 0.35)), room)
        self.assertEqual(map_rooms.room_of("11", (0.5, 0.6, 0.5, 0.6)).box, (0.0, 1.0, 0.0, 1.0))

    def test_one_elsewhere_or_that_ran_out_of_it_has_none(self):
        self.table({"a": ROW})
        self.assertIsNone(map_rooms.room_of("10", (0.5, 0.6, 0.5, 0.6)))
        self.assertIsNone(map_rooms.room_of("10", (0.1, 0.4, 0.2, 0.4)))      # a third of it outside
        self.assertIsNotNone(map_rooms.room_of("10", (0.19, 0.4, 0.2, 0.4)))  # a twentieth
        self.assertIsNone(map_rooms.room_of("12", (0.25, 0.3, 0.25, 0.35)))
        self.assertIsNone(map_rooms.room_of("10", None))
        self.assertIsNone(map_rooms.room_of(None, (0.25, 0.3, 0.25, 0.35)))

    def test_one_that_never_moved(self):
        """A box with no size: in the room or not."""
        self.table({"a": ROW})
        self.assertIsNotNone(map_rooms.room_of("10", (0.3, 0.3, 0.3, 0.3)))
        self.assertIsNone(map_rooms.room_of("10", (0.5, 0.5, 0.3, 0.3)))

    def test_of_two_the_one_that_holds_more(self):
        near = {"maps": {"10": [0.24, 0.5, 0.2, 0.4]}, "tilted": [0.1, 0.65]}
        self.table({"near": near, "a": ROW})
        self.assertEqual(map_rooms.room_of("10", (0.23, 0.33, 0.25, 0.35)).key, "a")
        self.assertEqual(map_rooms.room_of("10", (0.35, 0.41, 0.25, 0.35)).key, "near")


class TestABadTable(RoomsCase):

    def test_none_or_one_that_does_not_read_is_no_rooms(self):
        for text in ("", "{", "[]", "null", '"rooms"'):
            with self.subTest(text):
                self.table(text)
                self.assertEqual(map_rooms.keys(), [])
        map_rooms._table.cache_clear()
        with mock.patch.object(map_rooms, "rooms_file", return_value=Path("no such file")):
            self.assertIsNone(map_rooms.room_of("10", (0.25, 0.3, 0.25, 0.35)))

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
