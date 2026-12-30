#!/usr/bin/env python3
"""The command that draws the trial bosses' rooms (scripts/extract_boss_rooms.py,
issue #562): its table of rooms, what it writes, and with numpy and OpenCV,
which CI has not, the floor and the picture of a made-up room, and how the
looks of its surfaces are read."""

import ctypes
import io
import json
import pickle
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import extract_boss_rooms as command
from boss_rooms.rooms import ROOMS, Room

import map_rooms

try:
    import cv2
    import numpy as np
    HAVE_NUMPY = True
except ImportError:
    HAVE_NUMPY = False

ARENA = Room("a-room", 1, 2, ("Boss",), (0, 0, 0), 1000)


class TestTheTable(unittest.TestCase):

    def test_each_room_has_a_name_of_its_own_and_a_square(self):
        self.assertEqual(len({room.key for room in ROOMS}), len(ROOMS))
        for room in ROOMS:
            with self.subTest(room.key):
                self.assertRegex(room.key, r"^[a-z0-9]+(-[a-z0-9]+)+$")
                self.assertTrue(2000 <= room.half <= 12_000)
                self.assertEqual(len(room.middle), 3)
                self.assertTrue(room.bosses)

    def test_a_floor_s_next_one_is_there_and_so_are_the_stairs(self):
        rooms = {room.key: room for room in ROOMS}
        for room in ROOMS:
            self.assertEqual(bool(room.next), bool(room.way), room.key)
            if room.next:
                above = rooms[room.next]
                self.assertEqual((above.zone, above.maps, above.half), (room.zone, room.maps, room.half))
                self.assertGreater(above.middle[1], room.middle[1])

    def test_the_squares_of_a_path_overlap_from_one_to_the_next(self):
        """By 8 m, so that both fade out over the other: from the first
        square every one is reached."""
        for path in {room.path for room in ROOMS} - {""}:
            left = [room for room in ROOMS if room.path == path]
            self.assertEqual(len({(room.zone, room.world) for room in left}), 1)
            reached = [left.pop()]
            for room in reached:
                near = [other for other in left if all(
                    abs(room.middle[n] - other.middle[n]) <= room.half + other.half - 800 for n in (0, 2))]
                reached += near
                left = [other for other in left if other not in near]
            self.assertEqual(left, [], path)

    def test_a_run_at_xoryn_is_on_the_way_from_its_landing_to_the_court(self):
        """The two stretches where players stood in no square (#653), each as
        far as they went in 45 runs: down the stairs, and out of the south
        gate. Past a square's last 1.5 m no place counts (places.of_room)."""
        rooms = {room.key: room for room in ROOMS}
        for key, x0, x1, z0, z1 in (("lucent-citadel-way-00", 148067, 150630, 92475, 101358),
                                    ("lucent-citadel-way-13", 136675, 141897, 168551, 175970)):
            room = rooms[key]
            self.assertEqual(room.path, "xoryn")
            for x, z in ((x0, z0), (x1, z1), *((x, z) for x, _y, z in room.also)):
                self.assertLess(max(abs(x - room.middle[0]), abs(z - room.middle[2])), room.half - 150, (key, x, z))

    def test_only_where_no_boss_is_fought_has_a_room_the_whole_combat_s_places(self):
        """The other rooms' floors were found, and their pictures looked at,
        with the places at the boss."""
        self.assertEqual([room.key for room in ROOMS if room.whole], ["lucent-citadel-way-00", "lucent-citadel-way-13"])

    def test_the_app_has_rooms_of_the_table_only(self):
        self.assertLessEqual(set(map_rooms.keys()), {room.key for room in ROOMS})

    def test_a_row_of_the_app_is_what_its_room_gives_today(self):
        """The app reads rooms.json and never rooms.py, and a row is written
        only when its room is drawn. A square moved here and not drawn again,
        or a row that lost its path, is players on an empty background (#653)
        with every other test passing: the review of #664 tried both."""
        rows = json.loads(command.TABLE.read_text(encoding="utf-8"))
        rooms = {room.key: room for room in ROOMS}
        for key, row in rows.items():
            with self.subTest(key):
                self.assertEqual(command.row(rooms[key], {int(map_id): 1 for map_id in row["maps"]}, row["tilted"]), row)

    def test_the_app_has_every_square_of_a_path_and_all_on_the_same_maps(self):
        """One left out is a gap in the middle of a run, and one on another
        map is never joined to the rest (map_rooms.rooms_of)."""
        rows = json.loads(command.TABLE.read_text(encoding="utf-8"))
        for path in {room.path for room in ROOMS} - {""}:
            keys = [room.key for room in ROOMS if room.path == path]
            self.assertLessEqual(set(keys), set(rows), path)
            self.assertEqual(len({tuple(sorted(rows[key]["maps"])) for key in keys}), 1, path)

    def test_which_floor_a_room_is(self):
        low, mid, top = (ARENA._replace(key=key, next=after, way=way) for key, after, way in
                         (("low", "mid", (1, 1)), ("mid", "top", (2, 2)), ("top", "", ())))
        rooms = [top, ARENA, low, mid]
        for number, room in enumerate((low, mid, top)):
            self.assertEqual(command.ways_to(room, rooms), (number, ((1, 1), (2, 2))))
        self.assertEqual(command.ways_to(ARENA, rooms), (0, ()))


class TestWhatIsWritten(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.table = Path(folder.name) / "rooms.json"

    def test_a_row_is_what_map_rooms_reads(self):
        def place(_zone, map_id, x, _y, z):
            return (0.5 + x / 10_000, 0.5 + z / 10_000) if map_id == 7 else None
        with mock.patch.object(command.map_world, "place", side_effect=place):
            row = command.row(ARENA._replace(next="b-room", way=(500, 0)), {7: 100}, [0.1, 0.65])
            with self.assertRaises(ValueError):
                command.row(ARENA, {8: 100}, [0.1, 0.65])
        self.assertEqual(row, {"maps": {"7": [0.4, 0.6, 0.4, 0.6]}, "tilted": [0.1, 0.65],
                               "next": ["b-room", {"7": [0.42, 0.68, 0.37, 0.63]}]})
        command.write(self.table, {"a-room": row}, {})
        map_rooms._table.cache_clear()
        self.addCleanup(map_rooms._table.cache_clear)
        with mock.patch.object(map_rooms, "rooms_file", return_value=self.table):
            room, = map_rooms.rooms_of(7, [(0.5, 0.5)])
        self.assertEqual((room.key, room.next, room.way), ("a-room", "b-room", (0.42, 0.68, 0.37, 0.63)))
        with mock.patch.object(command.map_world, "place", side_effect=place):
            self.assertEqual(command.row(ARENA._replace(path="way"), {7: 100}, [0.1, 0.65])["path"], "way")

    def test_a_room_that_no_map_shows_gets_no_row(self):
        """The app would never show it, and nothing would say so."""
        with self.assertRaisesRegex(ValueError, "no fight .* in its square"):
            command.row(ARENA, {}, [0.1, 0.65])

    @unittest.skipUnless(HAVE_NUMPY, "numpy and OpenCV not installed")
    def test_a_room_in_whose_square_no_place_lies_fails_before_the_game_is_read(self):
        """So does a path's square whose places all lie past its border, in
        the ground it knows of the next square (picture.MARGIN): each end of
        Xoryn's way with a places file from before #653. Drawn from the
        neighbour's places it would have a picture and a map it is not on."""
        from boss_rooms import client, picture, places
        places_file = self.table.with_name("places.pkl")
        for path, away, here in (("", 5000, 0), ("way", ARENA.half + picture.MARGIN // 2, 0), ("", 5000, 19)):
            x = np.where(np.arange(100) < here, 0, away)        # a fight with 19 places in a square was not fought there
            rows = np.column_stack([x, np.zeros(100), np.arange(100)]).astype(float)
            places_file.write_bytes(pickle.dumps({(1, "Boss"): [places.Pull("a.log", 1, 7, rows)]}))
            with (self.subTest(path=path, here=here), mock.patch.object(command, "ROOMS", (ARENA._replace(path=path),)),
                  mock.patch.object(command, "PLACES", places_file), mock.patch.object(client, "Client") as game):
                with self.assertRaisesRegex(ValueError, "no fight .* in its square"):
                    command.make("a-room", ("", "", ""))
                game.assert_not_called()

    @unittest.skipUnless(HAVE_NUMPY, "numpy and OpenCV not installed")
    def test_a_path_s_square_knows_the_ground_past_its_border(self):
        """Its floor, its places and what is seen there: else the same floor
        has one height in this picture and another in the next."""
        from boss_rooms import client, ground, picture, places, skins
        places_file = self.table.with_name("places.pkl")
        places_file.write_bytes(pickle.dumps({}))
        for path, wide in ((None, 1000), ("way", 1000 + picture.MARGIN)):
            room, found = ARENA._replace(path=path), mock.Mock(levels=(), **{"share.return_value": 1.0})
            drawn = {tilted: picture.Picture(b"", [0, 1], None, (1, 1)) for tilted in (False, True)}
            with (mock.patch.object(command, "ROOMS", (room,)), mock.patch.object(command, "PLACES", places_file),
                  mock.patch.object(command, "on_maps", return_value={}), mock.patch.object(client, "Client") as game,
                  mock.patch.object(places, "of_room", return_value=(np.zeros((1, 3)), {})) as stood,
                  mock.patch.object(ground, "settle", return_value=(found, set())) as settle, mock.patch.object(skins, "Skins"),
                  mock.patch.object(picture, "pictures", return_value=drawn) as made, mock.patch.object(picture, "floor_seen", return_value=1.0)):
                command.make("a-room", ("", "", ""))
            self.assertEqual(stood.call_args.args[1].half, wide)
            self.assertEqual(settle.call_args.args[1].half, wide)
            self.assertEqual(game.return_value.dressed.call_args.args[2], wide)
            self.assertEqual(made.call_args.args[3:5], (1000, wide - 1000))

    def test_new_rooms_come_beside_the_old_and_a_dropped_one_goes(self):
        for key in ("a-room", "b-room"):
            command.write(self.table, {key: {"maps": {}}}, {f"{key}-flat.webp": b"1", f"{key}-tilted.webp": b"2"})
        self.assertEqual(sorted(json.loads(self.table.read_text())), ["a-room", "b-room"])
        with mock.patch.object(command, "ROOMS", (ARENA,)):
            self.assertEqual(command.drop_the_rest(self.table), ["b-room"])
            self.assertEqual(command.drop_the_rest(self.table), [])
        self.assertEqual(json.loads(self.table.read_text()), {"a-room": {"maps": {}}})
        self.assertEqual(sorted(path.name for path in (self.table.parent / "rooms").iterdir()),
                         ["a-room-flat.webp", "a-room-tilted.webp"])


def slab(x0, x1, z0, z1, y):
    """A level square as two triangles, facing up."""
    a, b, c, d = (x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)
    return np.array([[a, b, c], [a, c, d]], "f8")


def block(x0, x1, z0, z1, y0, y1):
    """An upright box without its foot."""
    sides = [[(x0, z0), (x1, z0)], [(x1, z0), (x1, z1)], [(x1, z1), (x0, z1)], [(x0, z1), (x0, z0)]]
    walls = []
    for (ax, az), (bx, bz) in sides:
        walls += [[(ax, y0, az), (bx, y0, bz), (bx, y1, bz)], [(ax, y0, az), (bx, y1, bz), (ax, y1, az)]]
    return np.concatenate([np.array(walls, "f8"), slab(x0, x1, z0, z1, y1)])


class Hall:
    """A made-up client: a floor of 16 by 16 m with a step up to 50 cm in the
    east and a ledge at 2 m in the north, a wall in the south, and a banner's
    box in the middle that players stand in."""

    def __init__(self):
        self.models = {
            "floor": slab(-800, 400, -500, 800, 0), "step": block(400, 800, -500, 800, -10, 50),
            "ledge": block(-800, 800, -800, -500, -10, 200), "wall": block(-800, 800, 600, 700, 0, 500),
            "banner": block(-150, 150, -150, 150, 0, 160)}

    def placed(self, _world):
        from boss_rooms.client import Placed
        return [Placed(name, (0, 0, 0), (0, 0, 0)) for name in self.models]

    def standing(self, model):
        return self.models[model.model]

    def surfaces(self, _world, _middle, _half, _up, _down, without=()):
        found = [self.models[model.model] for model in self.placed(0) if model.name() not in without]
        triangles = np.concatenate(found)
        return triangles, np.zeros(len(triangles), bool)

    def dressed(self, without=(), looks=None):
        """The same with looks: each model is of the material its name has in
        *looks*, else of STONE."""
        from boss_rooms.client import Dressed
        from boss_rooms.granny import NUMBERS, OUT, PLACE, SKIN
        looks, materials, parts, which = looks or {}, [STONE], [], []
        for model in self.placed(0):
            if model.name() in without:
                continue
            places = self.models[model.model]
            corners = np.ones((len(places), 3, NUMBERS), "f4")
            corners[:, :, PLACE] = places
            corners[:, :, SKIN] = places[:, :, [0, 2]] / 1000
            out = np.cross(places[:, 1] - places[:, 0], places[:, 2] - places[:, 0])
            corners[:, :, OUT] = (out / np.linalg.norm(out, axis=1)[:, None])[:, None]
            material = looks.get(model.model, STONE)
            if material not in materials:
                materials.append(material)
            parts.append(corners)
            which.append(np.full(len(corners), materials.index(material)))
        return Dressed(np.concatenate(parts), np.concatenate(which), materials)


if HAVE_NUMPY:
    from boss_rooms.granny import HOLES, OVER, WHOLE, Material
    STONE = Material(WHOLE, 0x808080)


class Paint:
    """Looks in one colour, the number of the texture; each has the *alpha*
    given for it, or that a function gives for places on the texture."""

    def __init__(self, alpha=None):
        self.alphas = alpha or {}

    def alpha(self, material, spots):
        much = self.alphas.get(material.colour, 1.0)
        return much(spots.skin) if callable(much) else np.full(len(spots.skin), much, "f4")

    def look(self, material, spots):
        colour = [material.colour >> shift & 255 for shift in (16, 8, 0)]
        return np.tile(np.array(colour, "f4"), (len(spots.skin), 1)), np.zeros((len(spots.skin), 2), "f4")


def parts_of(data):
    """The four parts of a picture's file, in red, green and blue."""
    return np.split(cv2.imdecode(np.frombuffer(data, "u1"), cv2.IMREAD_COLOR)[:, :, ::-1], 4)


def stood(*spots, fights=4, each=30):
    """Places about these spots, in several fights."""
    chance = np.random.default_rng(3)
    return np.array([(x + dx, z + dz, fight) for x, z in spots for fight in range(fights)
                     for dx, dz in chance.uniform(-60, 60, (each, 2))])


class Sheet(Hall):
    """A hall whose players walk on a sheet nobody sees: at the room's height
    in the west, over ground *deep* cm lower, which comes up to that height
    from 2 m in the east on. The *more* models are seen."""

    def __init__(self, deep=70, **more):
        super().__init__()
        self.models = {"sheet": slab(-800, 200, -800, 800, 0), "ground": slab(-800, 200, -800, 800, -deep),
                       "east": slab(200, 800, -800, 800, 0), **more}

    def dressed(self, without=(), looks=None):
        unseen = {model.name() for model in self.placed(0) if model.model == "sheet"}
        return super().dressed({*without, *unseen}, looks)


@unittest.skipUnless(HAVE_NUMPY, "numpy and OpenCV not installed")
class TestTheFloor(unittest.TestCase):

    def test_it_grows_up_a_step_and_not_up_a_ledge_or_through_a_wall(self):
        from boss_rooms import ground
        found, without = ground.settle(Hall(), ARENA, stood((-500, 0), (0, 300)))

        def height(x, z):
            return found.floor[int((z + 1000) / ground.CELL), int((x + 1000) / ground.CELL)]
        self.assertEqual(without, set())
        self.assertAlmostEqual(height(-500, 0), 0, delta=5)
        self.assertAlmostEqual(height(600, 0), 50, delta=5)
        self.assertTrue(np.isnan(height(0, -650)))
        self.assertTrue(np.isnan(height(0, 650)))
        self.assertTrue(np.isnan(height(0, 0)))         # the box in the middle stands, unless someone was in it
        self.assertGreater(found.share(), 0.95)     # the surfaces are points, so a cell here and there has none

    def test_what_players_stood_inside_is_left_out(self):
        from boss_rooms import ground
        found, without = ground.settle(Hall(), ARENA, stood((-500, 0), (0, 0)))
        self.assertEqual({name[0] for name in without}, {"banner"})
        self.assertGreater(found.share(), 0.95)

    def test_what_carries_much_of_the_floor_stays(self):
        """The players in the banner stand on the floor under it either way,
        but the east of the hall is the banner's too."""
        from boss_rooms import ground
        for wide, stays in ((300, False), (600, True)):         # 33 and 66 square metres
            hall = Hall()
            del hall.models["step"]
            hall.models["floor"] = slab(-800, 800 - wide, -500, 800, 0)
            hall.models["banner"] = np.concatenate([hall.models["banner"], slab(800 - wide, 800, -500, 800, 0)])
            found, without = ground.settle(hall, ARENA, stood((-500, 0), (0, 0)))
            self.assertEqual(without == set(), stays, wide)
            self.assertEqual(np.isnan(found.floor[int(1000 / ground.CELL), int(1700 / ground.CELL)]), not stays, wide)

    def test_mist_is_no_floor_where_only_what_is_seen_may_be(self):
        """A sheet of it a metre over the ground, at the room's height."""
        from boss_rooms import ground
        for seen, height in ((False, 0), (True, -100)):
            hall = Hall()
            hall.models = {"floor": slab(-800, 800, -800, 800, -100), "mist": slab(-700, 700, -700, 700, 0)}
            hall.look = lambda model: [] if model == "mist" else ["a surface"]
            found, _without = ground.settle(hall, ARENA._replace(seen=seen), stood((-500, 0), (0, 0)))
            self.assertAlmostEqual(found.floor[int(1000 / ground.CELL), int(1000 / ground.CELL)], height, delta=5)

    def test_a_few_places_of_one_fight_leave_nothing_out(self):
        from boss_rooms import ground
        places = np.concatenate([stood((-500, 0)), stood((0, 0), fights=1)])
        _found, without = ground.settle(Hall(), ARENA, places)
        self.assertEqual(without, set())

    def test_no_place_on_the_ground_is_an_error(self):
        from boss_rooms import ground
        with self.assertRaises(ValueError):
            ground.settle(Hall(), ARENA._replace(middle=(0, 1000, 0)), stood((-500, 0)))


@unittest.skipUnless(HAVE_NUMPY, "numpy and OpenCV not installed")
class TestThePicture(unittest.TestCase):

    def setUp(self):
        from boss_rooms import picture
        smaller = mock.patch.object(picture, "LEAST", 452)      # as many pixels a metre as a wide room has
        smaller.start()
        self.addCleanup(smaller.stop)

    def _made(self, hall, spots, looks=None, alpha=None, half=1000, room=ARENA, **how):
        from boss_rooms import ground, picture
        found, without = ground.settle(hall, room, spots)
        return picture.pictures(hall.dressed(without, looks), Paint(alpha), found, half, **how)

    def _at(self, part, tilted, x, y, z, half=1000):
        """The value of a part of a picture at a place of the room."""
        from boss_rooms import picture
        x, y, _near = picture.Look.of(tilted, half).on_paper(np.array((x, y, z), "f4"), half)
        return part[int(y) // picture.FINER, int(x) // picture.FINER]

    def test_floor_stone_and_nothing_are_where_they_are_in_the_room(self):
        from boss_rooms import picture
        made = self._made(Hall(), stood((-500, 0), (0, 0), (0, 300)))
        for tilted, (data, (pad, high), shown, _tone) in made.items():
            _bright, _hue, floor, solid = parts_of(data)
            wide = floor.shape[1]
            self.assertEqual(shown.shape, floor.shape[:2])
            self.assertAlmostEqual(len(floor) / wide, high, delta=0.001)

            def at(x, z, wide=wide, pad=pad, tilted=tilted):
                x, z = x / 2000, z / 2000
                spot = (0.5 + (x - z) / 2, pad + 0.25 + (x + z) / 4) if tilted else (x + 0.5, z + 0.5)
                return round(spot[1] * wide), round(spot[0] * wide)
            for x, z in ((-300, 0), (0, 0), (600, 0)):
                self.assertGreater(floor[at(x, z)].min(), 220, (tilted, x, z))
                self.assertGreater(solid[at(x, z)].min(), 220, (tilted, x, z))
                self.assertGreater(shown[at(x, z)], 0.9)
            self.assertLess(shown[at(0, 650)], 0.1, tilted)         # the wall's stub
            if not tilted:
                spots = np.array([(-300, 0), (0, 0), (600, 0), (0, 650)], "f8")
                self.assertEqual(picture.floor_seen(shown, spots, 1000), 0.75)
            self.assertEqual(solid[at(-990, 990)].max(), 0, tilted)     # nothing in the corner

    def test_a_floor_that_rises_steeply_to_the_viewer_is_lit_from_above(self):
        """Steeper than the view's 30 degrees, so its lower side is to the
        viewer; and one that rises as much away from the viewer."""
        from boss_rooms import picture
        look = picture.Look.of(True, 1000)
        for way in (1, -1):
            hall, rise = Hall(), 0.7
            far, left, right = (-1000, 0, -1000), (-1000, 0, 1000), (1000, 0, -1000)
            near = 1000, way * rise * 1000 * 2 ** 0.5, 1000
            hall.models = {"floor": np.array([(far, left, right), (left, near, right)], "f8")}
            made = self._made(hall, stood((-300, -300), (100, 100)))[True]
            bright, _hue, floor, _solid = parts_of(made.data)
            level, slope = (float(self._at(bright, True, x, 0, x).max() / 255) ** 2 for x in (-400, 400))
            self.assertGreater(self._at(floor, True, 400, 0, 400).min(), 220)
            up = np.array((-way * rise / 2 ** 0.5, 1, -way * rise / 2 ** 0.5)) / (1 + rise ** 2) ** 0.5
            level_light, slope_light = (0.3 + 0.7 * v @ look.light for v in (np.array((0, 1, 0)), up))
            self.assertAlmostEqual(slope / level, slope_light / level_light, delta=0.05)

    def test_the_ground_under_a_sheet_nobody_sees_is_the_floor(self):
        """Players walk on the sheet, 70 cm over what they see."""
        for tilted, made in self._made(Sheet(), stood((-500, 0), (0, 0), (0, 300))).items():
            _bright, _hue, floor, solid = parts_of(made.data)
            for x, z in ((-300, 0), (0, 0), (600, 0), (0, 500)):
                self.assertGreater(self._at(floor, tilted, x, 0, z).min(), 220, (tilted, x, z))
                self.assertGreater(self._at(solid, tilted, x, 0, z).min(), 220, (tilted, x, z))
                self.assertGreater(self._at(made.floor[..., None], tilted, x, 0, z)[0], 0.9)     # before the gaps are closed

    def test_the_ground_under_a_sheet_nobody_sees_is_where_the_marks_are(self):
        """A green tile at (-400, 0) is at that place of the marks' plane, as
        a red one is where there is no sheet. The tilted view drew the green
        one 1.2 m to the south-east."""
        hall = Sheet(green=slab(-500, -300, -100, 100, -66), red=slab(400, 600, -100, 100, 4))
        looks = {"green": Material(WHOLE, 0x00FF00), "red": Material(WHOLE, 0xFF0000)}
        for tilted, made in self._made(hall, stood((-500, 0), (0, 0), (0, 300), (500, 300)), looks).items():
            hue = parts_of(made.data)[1].astype(int)
            for part, middle in ((1, -400), (0, 500)):
                for x, z in ((0, 0), (-70, -70), (70, 70), (-70, 70), (70, -70)):
                    self.assertGreater(self._at(hue, tilted, middle + x, 0, z)[part], 200, (tilted, part, x, z))
                for x, z in ((-130, 0), (130, 0), (0, -130), (0, 130)):
                    self.assertLess(self._at(hue, tilted, middle + x, 0, z)[part], 170, (tilted, part, x, z))

    def test_on_a_path_a_few_places_are_enough_for_it(self):
        """The green tile again, where too few of a room's places are. On a
        path the next square has more of them, and draws the same tile."""
        from boss_rooms import ground, picture
        hall, half = Sheet(green=slab(-500, -300, -100, 100, -66)), 700
        spots = np.concatenate([np.tile(stood((500, -300), (500, 0), (500, 300)), (3, 1)), stood((-500, 0), fights=1, each=8)])
        for margin, there in ((0, False), (picture.MARGIN, True)):
            found, without = ground.settle(hall, ARENA._replace(half=half + margin), spots)
            made = picture.pictures(hall.dressed(without, {"green": Material(WHOLE, 0x00FF00)}), Paint(), found, half, margin)
            hue = parts_of(made[True].data)[1].astype(int)
            self.assertEqual(self._at(hue, True, -470, 0, -70, half)[1] > 200, there, margin)

    def test_which_ground_gives_the_floor_its_height(self):
        """What lies under a wide sheet that players stood on, or paving over
        the ground that was found. Not where only a few of the places are,
        unless the room is a square of a path, whose next one has more; nor
        a pit narrower than 2 m, nor a flagstone's height, nor mist. And not
        the drop beside the paving. A deck of planks counts whole, slits and
        all, and so does the lower part of a slab whose height varies. The
        bars of a grating do not, nor what is seen between them, also where
        the bars are the texture of one level sheet. A carpet is such a sheet
        without holes. Of what lies close over the ground, thin mist and thick
        moss, only the moss is what is seen, and not under mist, where the
        picture has no moss. A patch nobody stood in keeps its height up to
        its edge, also beside one that is taken."""
        from boss_rooms import ground, picture
        on, off = stood((-500, 0), (0, 0), (0, 300)), stood((500, -300), (500, 0), (500, 300))
        few = np.concatenate([np.tile(off, (3, 1)), stood((-500, 0), fights=1, each=8)])
        pit = np.concatenate([slab(-800, -100, -800, 800, 0), slab(50, 200, -800, 800, 0), slab(-100, 50, -800, 800, -70)])
        plain, paving, close = (slab(-800, 200, -800, 800, high) for high in (0, 30, 24))
        drop = Sheet(ground=np.concatenate([slab(-800, -250, -800, 800, -150), slab(-250, 200, -800, 800, 0)]),
                     paving=slab(-250, 200, -800, 800, 30))
        beside = np.concatenate([slab(-800, -287.5, -800, 800, -70), slab(-287.5, -212.5, -800, 800, 0),
                                 slab(-212.5, 200, -800, 800, -150)])
        deck = np.concatenate([slab(x, x + 125, -800, 800, 30) for x in range(-800, 200, 150)])
        bars = np.concatenate([slab(x, x + 25, -800, 800, 30) for x in range(-800, 200, 75)])
        uneven = np.concatenate([slab(-800, -350, -800, 800, 15), slab(-350, 200, -800, 800, 30)])
        looks = {"mist": Material(OVER, 1), "moss": Material(OVER, 1), "thin": Material(OVER, 2),
                 "net": Material(HOLES, 2), "carpet": Material(HOLES, 1)}
        paint = Paint({2: 0.3})
        for says, hall, spots, lower, west in (
                ("stood on", Sheet(), on, 70, 70), ("few", Sheet(), few, 0, 0), ("few on a path", Sheet(), few, 70, 70),
                ("flat", Sheet(15), on, 0, 0),
                ("narrow", Sheet(ground=pit), on, 0, 0), ("paving", Sheet(ground=plain, paving=paving), on, -30, -30),
                ("mist", Sheet(ground=plain, mist=paving), on, 0, 0), ("a deck", Sheet(ground=plain, deck=deck), on, -30, -30),
                ("a grating", Sheet(ground=plain, bars=bars), on, 0, 0),
                ("a net", Sheet(ground=plain, net=paving), on, 0, 0), ("a carpet", Sheet(ground=plain, carpet=paving), on, -30, -30),
                ("thin mist", Sheet(ground=plain, thin=close), on, 0, 0), ("moss", Sheet(ground=plain, moss=close), on, -24, -24),
                ("mist over moss", Sheet(ground=plain, moss=close, thin=paving), on, 0, 0),
                ("the next patch", Sheet(ground=beside), stood((-600, -300), (-600, 0), (-600, 300)), 0, 70),
                ("uneven", Sheet(ground=plain, paving=uneven), on, -30, -15), ("a drop", drop, stood((-50, 0), (0, 0), (0, 300)), -30, 0)):
            with self.subTest(says):
                found, without = ground.settle(hall, ARENA, spots)
                seen = picture.seen_ground(found, hall.dressed(without, looks), 1000, paint, "path" in says)
                self.assertEqual(seen is found, not lower and not west)
                for x, less in ((-600, west), (-512, west), (-200, lower), (170, lower), (230, 0), (600, 0)):
                    cell = int(1000 / ground.CELL), int((x + 1000) / ground.CELL)
                    self.assertAlmostEqual(found.near[cell] - seen.near[cell], less, delta=6, msg=x)
                self.assertAlmostEqual(found.near[80, 0] - seen.near[80, 0], west, delta=6)      # past the floor's edge

    def test_a_wall_is_cut_down_for_the_floor_past_the_square_s_border_too(self):
        """That floor is in the next square of a path."""
        from boss_rooms import ground, picture
        hall = Hall()
        hall.models = {"floor": slab(-800, 800, -800, 800, 0), "wall": block(-800, 800, -250, -200, 0, 500)}
        spots, half = stood((-100, 100), (100, -500)), 300
        for margin, stands in ((0, True), (picture.MARGIN, False)):
            wide = ARENA._replace(half=half + margin)
            here = spots[(abs(spots[:, :2]) < wide.half).all(1)]
            found, _without = ground.settle(hall, wide, here)
            made = picture.pictures(hall.dressed(), Paint(), found, half, margin)[True]
            solid = parts_of(made.data)[3]
            self.assertEqual(self._at(solid, True, -60, 300, -200, half).max() > 30, stands, margin)

    def test_what_stands_past_a_square_s_border_hides_nothing_in_it(self):
        """A path's surfaces are known further than its picture shows."""
        from boss_rooms import ground, picture
        half, wide = 700, ARENA._replace(half=700 + picture.MARGIN)
        found, _without = ground.settle(Hall(), wide, stood((-500, 0), (0, 300)))
        hall = Hall()
        alone = picture.pictures(hall.dressed(), Paint(), found, half, picture.MARGIN)
        for n, (x0, x1, z0, z1) in enumerate(((740, 790, -790, 790), (-790, -740, -790, 790), (-740, 740, 740, 790), (-740, 740, -790, -740))):
            hall.models[f"past{n}"] = block(x0, x1, z0, z1, 0, 500)
        beside = picture.pictures(hall.dressed(), Paint(), found, half, picture.MARGIN)
        for tilted in (False, True):
            self.assertEqual(alone[tilted].data, beside[tilted].data, tilted)

    def test_in_an_open_room_no_wall_hides_floor_far_from_the_fight(self):
        """The wall hides floor 14 to 22 m from the only fight."""
        from boss_rooms import picture
        hall = Hall()
        hall.models = {"floor": slab(-950, 950, -950, 950, 0), "wall": block(500, 950, 500, 550, 0, 500)}
        for sight, stands in ((picture.IN_SIGHT, True), (picture.PASSED, False)):
            made = self._made(hall, stood((-800, -800)), sight=sight)[True]
            self.assertEqual(self._at(made.floor, True, 700, 250, 550) < 0.4, stands, sight)

    def test_each_surface_has_its_colour_and_its_brightness_among_the_others(self):
        """The floor's median and that of the rest are one value in the file,
        whatever the light, and the colour is without its brightness."""
        looks = {"floor": Material(WHOLE, 0xA06030), "step": Material(WHOLE, 0x503018), "wall": Material(WHOLE, 0x205080)}
        for tilted, made in self._made(Hall(), stood((-500, 0), (0, 0), (0, 300)), looks).items():
            bright, hue, _floor, _solid = parts_of(made.data)
            median = 255 / 6 ** 0.5
            self.assertAlmostEqual(self._at(bright, tilted, -500, 0, 0)[0], median, delta=6)
            self.assertAlmostEqual(self._at(bright, tilted, 600, 0, 0)[0], median / 2 ** 0.5, delta=6)     # half as bright
            grey = 0.299 * 160 + 0.587 * 96 + 0.114 * 48
            for x in (-500, 600):       # one hue
                for value, want in zip(self._at(hue, tilted, x, 0, 0), (160, 96, 48)):
                    self.assertAlmostEqual(value, want / grey / 2 * 255, delta=8)
            self.assertGreater(made.tone[0], made.tone[1])

    def test_brightness_can_be_counted_from_given_medians(self):
        """So that the squares of a path fit each other, each view by its own."""
        from boss_rooms import picture
        made = self._made(Hall(), stood((-500, 0), (0, 0)), {"floor": Material(WHOLE, 0x606060)})[False]
        told = self._made(Hall(), stood((-500, 0), (0, 0)), {"floor": Material(WHOLE, 0x606060)},
                          tone=((made.tone[0] * 4, made.tone[1]), (1, 1)))[False]
        own, other = (int(self._at(parts_of(each.data)[0], False, -500, 0, 0)[0]) for each in (made, told))
        self.assertAlmostEqual(own / other, 2, delta=0.1)
        self.assertEqual(told.tone, made.tone)
        layers = np.zeros((40, 40, 5), "f4")        # nothing at all
        self.assertEqual(picture.coded(layers).shape, (160, 40, 3))

    def test_a_gap_in_the_floor_is_toned_as_it_is_unless_it_is_large(self):
        """Of one a little larger than the piece that closes them (20 of 400
        pixels) a round spot was left; one three times as wide is no gap."""
        from boss_rooms import picture
        for wide, toned in ((14, 1), (23, 1), (60, 0)):
            layers = np.ones((400, 400, 5), "f4")
            layers[200:200 + wide, 200:200 + wide, 3] = 0
            floor = picture.coded(layers)[800:1200, :, 0] / 255
            self.assertAlmostEqual(floor[200 + wide // 2, 200 + wide // 2], toned, delta=0.05, msg=wide)
        layers = np.zeros((400, 400, 5), "f4")          # what is outside is none: a floor of 300
        layers[50:350, 50:350] = 1
        self.assertEqual(picture.coded(layers)[800 + 20, 20, 0], 0)

    def test_what_lies_under_water_is_blue_and_as_bright_as_before(self):
        """Water 30 cm over the floor: the step, 50 cm up, is dry, though the
        picture shows both as one plane."""
        from boss_rooms import picture
        spots = stood((-500, 0), (0, 0), (600, 0))
        for tilted in (False, True):
            dry, wet = (parts_of(self._made(Hall(), spots, water=water)[tilted].data) for water in (None, 30))
            for x, much in ((-500, picture.WET), (600, 0)):
                want = 0.5 * (1 - much) + 0.5 * picture.BLUE * much
                np.testing.assert_allclose(self._at(wet[1], tilted, x, 0, 0) / 255, want, atol=0.04, err_msg=f"{tilted}, {x}")
                self.assertAlmostEqual(int(self._at(wet[0], tilted, x, 0, 0)[0]), int(self._at(dry[0], tilted, x, 0, 0)[0]), delta=4)
        half = picture.under_water(np.full((1, 3), 100, "f4"), np.array([picture.DEEP / 2]))
        np.testing.assert_allclose(half, 100 * (1 - picture.WET / 2) + 100 * picture.BLUE[None] * picture.WET / 2, rtol=1e-3)

    def test_what_lies_over_a_surface_covers_as_much_as_its_alpha_says(self):
        hall = Hall()
        hall.models["dirt"] = slab(-700, -400, 100, 400, 1)
        green = self._hues(hall, 0x00FF00, (0, 0.5, 1.0), (-550, 1, 250))
        self.assertAlmostEqual(green[0], 128, delta=6)              # the stone's
        self.assertGreater(green[1], green[0] + 30)
        self.assertGreater(green[2], green[1] + 15)

    def test_with_nothing_behind_it_is_there_from_some_alpha_on(self):
        hall = Hall()
        hall.models = {"floor": slab(-500, 500, -500, 500, 0), "web": slab(-590, -510, -300, 300, 40)}
        for alpha, there in ((0.2, False), (0.6, True)):
            made = self._made(hall, stood((-400, 0), (0, 0)), {"web": Material(OVER, 0x00FF00)}, {0x00FF00: alpha})[False]
            self.assertEqual(self._at(parts_of(made.data)[3], False, -550, 40, 0).min() > 200, there, alpha)

    def test_a_picture_with_nothing_but_what_lies_over_others(self):
        """No pixel has a surface of its own then."""
        hall = Hall()
        hall.models = {"floor": slab(-500, 500, -500, 500, 0)}
        for alpha, there in ((0.2, False), (0.6, True)):
            for tilted, made in self._made(hall, stood((-400, 0), (0, 0)), {"floor": Material(OVER, 0x00FF00)},
                                           {0x00FF00: alpha}).items():
                self.assertEqual(self._at(parts_of(made.data)[1], tilted, -200, 0, 0)[1] > 200, there, (tilted, alpha))

    def test_a_hole_in_a_texture_shows_what_is_behind(self):
        hall = Hall()
        hall.models["leaves"] = slab(-700, -400, 100, 400, 50)
        made = self._made(hall, stood((-500, 0), (0, 0)), {"leaves": Material(HOLES, 0x00FF00)},
                          {0x00FF00: lambda skin: (skin[:, 0] < -0.55).astype("f4")})[False]
        hue = parts_of(made.data)[1]
        self.assertGreater(self._at(hue, False, -650, 50, 250)[1], 200)
        self.assertAlmostEqual(int(self._at(hue, False, -450, 50, 250)[1]), 128, delta=6)

    def _hues(self, hall, colour, alphas, at):
        looks = {"dirt": Material(OVER, colour)}
        return [int(self._at(parts_of(self._made(hall, stood((-500, 0), (0, 0)), looks, {colour: alpha})[False].data)[1],
                             False, *at)[1]) for alpha in alphas]

    def test_a_triangle_cut_in_pieces_keeps_its_looks(self):
        from boss_rooms import picture
        from boss_rooms.granny import PLACE, SKIN
        dressed = Hall().dressed()
        corners, which = picture.cut_up(dressed.corners, dressed.which + 5, 200)
        self.assertGreater(len(corners), 5 * len(dressed.corners))
        self.assertEqual(set(which.tolist()), {5})
        np.testing.assert_allclose(corners[:, :, SKIN] * 1000, corners[:, :, PLACE][:, :, [0, 2]], atol=0.01)

    def test_floor_given_by_hand_has_the_height_given(self):
        """A disc 12 m up that players stood on, with a surface under it at
        the room's own height; one that nobody came to; one outside the box."""
        from boss_rooms import ground
        hall = Hall()
        hall.models = {"floor": slab(-900, 200, -900, 900, 0), "under": slab(400, 900, 0, 900, 20),
                       "disc": slab(400, 900, 0, 900, 1200), "other": slab(400, 900, -900, -100, 300)}
        spots = stood((-500, 0), (600, 500))

        def heights(also):
            found, _without = ground.settle(hall, ARENA._replace(also=also), spots)
            self.assertEqual(len(found.across), len(spots) + len(also[:2]))
            self.assertGreater(found.share(slice(len(spots))), 0.95)
            return [float(found.floor[int((z + 1000) / ground.CELL), int((x + 1000) / ground.CELL)])
                    for x, z in ((-500, 0), (600, 500), (600, -500))]
        before, after = heights(()), heights(((620, 1210, 480), (620, 290, -480), (5000, 0, 0)))
        for value, want in zip(before[:2] + after, (0, 20, 0, 1200, 300)):
            self.assertAlmostEqual(value, want, delta=5)
        self.assertTrue(np.isnan(before[2]))

    def test_a_cliff_fades_before_the_picture_ends(self):
        """Not in a straight line along its foot."""
        hall = Hall()
        hall.models["cliff"] = block(-800, 800, -500, 800, -2500, -20)
        solid = parts_of(self._made(hall, stood((-500, 0), (0, 0), (0, 300)))[True].data)[3]
        self.assertLess(solid[-1].max(), 12)
        self.assertGreater(solid[len(solid) * 4 // 5].max(), 100)


@unittest.skipUnless(HAVE_NUMPY, "numpy and OpenCV not installed")
class TestTheLooks(unittest.TestCase):
    """granny.py and skins.py, on made-up files."""

    def test_what_the_game_never_shows_is_not_drawn(self):
        from boss_rooms.granny import _kind
        art = "C:\\EsoGameData\\client\\Art\\"
        for path, mesh, alpha, want in (
                ("Environment\\Collision\\Invisible\\textures\\INV_col_graygrid001.dds", "CLN_INV_NocamPillar001", 1, None),
                ("Fixture\\Generic\\Blockout\\textures\\Yellow.dds", "GEN_TST_YellowBox001", 1, None),
                ("Environment\\pfx\\Water\\textures\\Invis_alpha_d.dds", "PFX_GEN_FireSmall001", 1, None),
                ("Environment\\Rocks\\Gray\\textures\\ROC_GRY_Auridon002_d.dds", "CLN_INV_EnviroBlockLarge003", 1, None),
                ("Environment\\pfx\\Generic\\textures\\PFX_GEN_Fog001_d.dds", "PFX_GEN_Fog001", 4, None),
                ("Fixture\\Unique\\DungeonsCaves\\textures\\UNI_BLP_BlackPlane001_d.dds", "CLN_BLP_BlackPlane03", 1, None),
                ("Environment\\pfx\\Rock\\textures\\Lava_005_d.dds", "PFX_WTR_LavaPlane010", 2, OVER),
                ("Environment\\Vegetation\\textures\\veg_els_crontonyellow001_d.dds", "VEG_ELS_CrontonYellow005", 3, HOLES),
                ("Environment\\Rocks\\Gray\\textures\\ROC_GRY_Auridon002_d.dds", "ROC_GRY_Auridon001", 1, WHOLE),
                ("Fixture\\Badlands\\textures\\bad_str_dedgrate_d.dds", "BAD_STR_Grate001", 5, OVER)):
            self.assertEqual(_kind(art + path, mesh, alpha), want, (path, mesh))

    def test_a_box_painted_black_is_the_dark_behind_a_door(self):
        from boss_rooms import granny
        name, bound = ctypes.create_string_buffer(b"BlackBox"), ctypes.create_string_buffer(struct.pack("<Q", 1))
        mesh = ctypes.create_string_buffer(struct.pack("<Q28xiQ", ctypes.addressof(name), 1, ctypes.addressof(bound)))
        corners = np.ones((9, granny.NUMBERS), "f4")
        corners[:3, granny.PAINT] = 0, 0, 0, 1
        corners[3:5, granny.PAINT] = 0, 0, 0, 1             # the third of its corners is white
        reader = granny.Granny.__new__(granny.Granny)
        reader._meshes = lambda _data: [(ctypes.addressof(mesh), 9, 9)]
        reader._corners = lambda *_mesh: corners
        reader._order = lambda _mesh, _indices: np.arange(9)[:self.many].reshape(-1, 3)
        with mock.patch.object(granny, "_material", lambda _at, _mesh: STONE):
            self.many = 9
            (_material, found), = reader.dressed(b"")
            np.testing.assert_array_equal(found, corners[3:].reshape(2, 3, -1))
            self.many = 3
            self.assertEqual(reader.dressed(b""), [])

    def test_a_room_can_be_drawn_without_the_land_outside(self):
        from boss_rooms import client, granny
        places = slab(-100, 100, -100, 100, 0)
        corners = np.ones((len(places), 3, granny.NUMBERS), "f4")
        corners[:, :, granny.PLACE] = places
        game = client.Client.__new__(client.Client)
        game.placed = lambda _world: [client.Placed("house", (0, 0, 0), (0, 0, 0))]
        game.look = lambda _model: [(STONE, corners)]
        game.ground = lambda *_square: slab(-500, 500, -500, 500, -40)
        with_it, without = (game.dressed(1, (0, 0, 0), 1000, 100, 100, (), land) for land in (True, False))
        self.assertEqual(set(with_it.which), {0, 1})
        self.assertEqual(set(without.which), {1})
        self.assertEqual(without.materials[1], STONE)

    def test_the_corners_of_a_model_from_its_own_layout(self):
        """Two triangles with one side in common: smooth across it where the
        artists' ways out are the same, an edge where they are not."""
        from boss_rooms import granny
        names = [ctypes.create_string_buffer(name) for name in (b"Position", b"DiffuseColor0", b"Normal", b"TextureCoord0")]
        layout = b"".join(struct.pack("<iQQi20x", kind, ctypes.addressof(name), 0, wide)
                          for name, kind, wide in zip(names, (10, 12, 21, 21), (3, 4, 2, 2))) + bytes(44)
        places = [(0, 0, 0), (1, 0, 0), (0, 0, 1), (1, 0, 0), (0, 0, 1), (1, 1, 1)]
        for way, smooth in ((7, True), (8, False)):
            ways = [7, 7, 7, way, way, way]
            corners = b"".join(struct.pack("<3f4B2h2h", *place, 0, 51, 255, 255, out, 0, 512, -1024)
                               for place, out in zip(places, ways))
            layout_at, corners_at = (ctypes.create_string_buffer(data, len(data)) for data in (layout, corners))
            held = ctypes.create_string_buffer(struct.pack("<QiQ", ctypes.addressof(layout_at), 6, ctypes.addressof(corners_at)))
            mesh = ctypes.create_string_buffer(struct.pack("<QQ", 0, ctypes.addressof(held)))
            reader = granny.Granny.__new__(granny.Granny)
            reader._order = lambda _mesh, _indices: np.array([(0, 1, 2), (3, 4, 5)])
            found = reader._corners(ctypes.addressof(mesh), 6, 6)
            np.testing.assert_allclose(found[:, granny.PLACE], places)
            np.testing.assert_allclose(found[0, granny.SKIN], (0.5, -1))
            np.testing.assert_allclose(found[0, granny.SECOND], (0.5, -1))      # it has no second
            np.testing.assert_allclose(found[0, granny.PAINT], (1, 0.2, 0, 1), atol=1e-6)
            self.assertEqual(np.allclose(found[1, granny.OUT], found[3, granny.OUT]), smooth)
            np.testing.assert_allclose(np.linalg.norm(found[:, granny.OUT], axis=1), 1, atol=1e-6)

    def _skins(self, files=None, tables=None, cells=None):
        """The looks as a client with these files has them."""
        from boss_rooms import skins
        from PIL import Image

        def packed(picture):
            data = io.BytesIO()
            Image.fromarray(np.asarray(picture, "u1"), "RGBA").save(data, "DDS")
            return data.getvalue()
        files = {name: data if isinstance(data, bytes) else packed(data) for name, data in (files or {}).items()}
        client = SimpleNamespace(models={name: name for name in files}, cells=cells or {}, tables=tables or {},
                                 read=files.__getitem__)
        return skins.Skins(client, 5, (0, 0, 0))

    def _spots(self, skin, fine=0.0, x=(0,), z=(0,), second=None):
        from boss_rooms.skins import Spots
        skin = np.array(skin, "f4")
        many = len(skin)
        return Spots(skin, skin if second is None else np.array(second, "f4"), np.full(many, fine, "f4"), np.full(many, fine, "f4"),
                     np.ones((many, 4), "f4"), np.array(x, "f8"), np.array(z, "f8"))

    def test_a_texture_is_read_at_the_size_it_is_drawn(self):
        """Near, its own points; far, their mean. It goes on past its edge."""
        chess = np.full((8, 8, 4), 255)
        chess[(np.indices((8, 8)).sum(0) % 2).astype(bool), :3] = 55
        skins = self._skins({1: chess})
        middles = np.array([(0.5, 0.5), (1.5, 0.5), (8.5, 16.5)]) / 8
        near = skins.look(Material(WHOLE, 1), self._spots(middles, -3, x=(0,) * 3, z=(0,) * 3))[0]
        self.assertEqual(near[:, 0].tolist(), [255, 55, 255])
        far = skins.look(Material(WHOLE, 1), self._spots(middles, 0, x=(0,) * 3, z=(0,) * 3))[0]
        np.testing.assert_allclose(far, 155, atol=1)

    def test_a_second_texture_gives_its_grain_and_not_its_colour(self):
        plain, light = np.full((4, 4, 4), 100), np.full((4, 4, 4), 200)
        light[:, 2:, :3] = 100
        look = self._skins({1: plain, 2: light}).look
        for detail, want in ((0, (100, 100)), (2, (100 * 200 / 150, 100 * 100 / 150))):
            colour, leaning = look(Material(WHOLE, 1, detail),
                                   self._spots([(0.4, 0.4)] * 2, -2, second=[(0.25, 0.5), (0.75, 0.5)], x=(0, 0), z=(0, 0)))
            np.testing.assert_allclose(colour[:, 0], want, atol=1)
            self.assertFalse(leaning.any())

    def test_a_second_texture_that_is_black_or_missing_changes_nothing(self):
        """The ice in Yaseyla's room has one with values in its alpha only."""
        plain, black = np.full((4, 4, 4), 100), np.zeros((4, 4, 4))
        black[:, ::2, 3] = 90
        look = self._skins({1: plain, 2: black}).look
        for detail in (2, 3):
            colour, _leaning = look(Material(WHOLE, 1, detail), self._spots([(0.4, 0.4)], -2))
            np.testing.assert_allclose(colour, 100, atol=1)

    def test_the_ground_is_its_textures_by_weight(self):
        """The west of the cell has one, the middle half of each, and a fifth
        grid tints them."""
        def land(spans, colours, bumps):
            record = zlib.compress(bytes(25) + struct.pack("<f", spans) + bytes(4) + struct.pack(">II", colours, bumps))
            return struct.pack(">3I", 99, 99, len(record)) + record
        lands = land(4, 11, 0), land(8, 12, 0)
        contents = b"\xfb\xfb\xec\xec" + bytes(22) + struct.pack(">I", 2) + struct.pack(">4I", 70, 0, 71, len(lands[0]))
        weights = np.zeros((5, 128, 128, 4), "u1")
        weights[0] = 128                                # the tint: half as bright
        weights[1, :, :, 0] = np.linspace(255, 0, 128).round()
        weights[1, :, :, 1] = 255 - weights[1, :, :, 0]
        parts = [b"" .join([bytes(16)] + [bytes(2) + row.tobytes() for row in grid]) for grid in weights]
        head = 10 + 9 * 5 + 2 + 64
        starts = np.cumsum([head] + [len(part) for part in parts])
        cell = (bytes(9) + bytes([5]) + b"".join(struct.pack("<BII", kind + 1, starts[kind], len(parts[kind])) for kind in range(5))
                + bytes(2) + struct.pack("<16I", 70, 71, *[0] * 14) + b"".join(parts))
        red, blue = (np.tile(np.array(colour, "u1"), (4, 4, 1)) for colour in ((200, 0, 0, 255), (0, 0, 100, 255)))
        skins = self._skins({11: red, 12: blue, "cell": cell, "lands": b"".join(lands), "where": contents},
                            {(0x60000000, 41): "lands", (0x60000001, 41): "where"}, {(5, 1): [(2, 3, "cell")]})
        x = (20_001, 25_000, 29_999, 31_000)            # the last in a cell without a file
        colour, _leaning = skins.look(Material("ground"), self._spots([(0, 0)] * 4, 0, x=x, z=(33_000,) * 4))
        np.testing.assert_allclose(colour, [(100, 0, 0), (50, 0, 25), (0, 0, 50), (90, 90, 90)], atol=2)

    def test_ground_with_no_known_texture_is_grey_and_not_black(self):
        """All of it, or as far as the texture that is not known has a share."""
        for lands, weights, want in (((70,), (255,), 200), ((99,), (255,), 90), ((99, 70), (51, 204), 178), ((70,), (0,), 90)):
            skins = self._skins({11: np.full((4, 4, 4), 200)})
            skins._where, skins._lands = {70: 0}, {70: (400.0, 11, 0)}
            grids = np.zeros((4, 128, 128, 4), "f4")
            grids[0, :, :, :len(weights)] = weights
            skins._grounds[0, 0] = lands + (0,) * (16 - len(lands)), list(grids), np.full((128, 128, 4), 255, "f4")
            colour, _leaning = skins.look(Material("ground"), self._spots([(0, 0)], x=(500,), z=(500,)))
            np.testing.assert_allclose(colour, [[want] * 3], atol=1, err_msg=f"{lands} {weights}")

    def test_a_world_without_the_table_has_grey_ground(self):
        colour, _leaning = self._skins().look(Material("ground"), self._spots([(0, 0)]))
        self.assertEqual(colour.tolist(), [[90, 90, 90]])


HEAD = '4,ZONE_CHANGED,1121,"Sunspire",VETERAN\n5,MAP_CHANGED,1649,"Sunspire","sunspire/a"\n'


def unit(number, kind, name, boss):
    return f'9,UNIT_ADDED,{number},{kind},F,1,0,{boss},3,3,"{name}","@{name}",0,50,1000,0,HOSTILE,T\n'


def hit(at, source, target, x, y):
    state = ",1/1,1/1,1/1,1/1,1/1,0"
    return f"{at},COMBAT_EVENT,DAMAGE,FIRE,1,5,0,7,8,{source}{state},{x},{y},0,{target}{state},0.7,0.7,0\n"


@unittest.skipUnless(HAVE_NUMPY, "numpy not installed")
class TestTheLogs(unittest.TestCase):

    def _read(self, lines):
        from boss_rooms import places
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.log"
            path.write_text("".join(lines), encoding="utf-8")
            return places.read(path)

    def _fight(self, seconds=20, hits=400, before=0, after=0):
        """So many *hits* on the boss in these *seconds*. *Before* them and
        *after*, hits on what is no boss, one in 50 ms."""
        yield HEAD
        yield unit(1, "PLAYER", "Somebody", "F") + unit(30, "MONSTER", "Lokkestiiz", "T") + unit(31, "MONSTER", "Guard", "F")
        yield "10,BEGIN_COMBAT\n"
        for n in range(before):
            yield hit(100 + n * 50, 1, 31, 0.4, 0.25)
        start = 100 + before * 50
        for n in range(hits):
            yield hit(start + n * seconds * 1000 // hits, 1, 30, 0.5, 0.25)
        for n in range(after):
            yield hit(start + seconds * 1000 + n * 50, 1, 31, 0.6, 0.25)
        yield "99999,END_COMBAT\n"

    def test_a_boss_fight_s_places_without_a_player_s_name(self):
        import map_world
        (zone, boss, pull), = self._read(self._fight())
        self.assertEqual((zone, boss, pull.log, pull.number, pull.map_id), (1121, "Lokkestiiz", "a.log", 1, 1649))
        self.assertEqual(len(pull.places), 100)             # one hit in four, the player's place in each
        for value, want in zip(pull.places[0], map_world.world(1121, 1649, 0.5, 0.25)):
            self.assertAlmostEqual(value, want, delta=1)
        self.assertNotIn("Somebody", repr(pull))

    def test_a_short_fight_is_left_out(self):
        self.assertEqual(self._read(self._fight(seconds=10)), [])

    def test_a_combat_s_places_before_and_after_the_boss_are_kept_and_it_says_which(self):
        """One hit in four is read: the 84th of all is the first of them on
        the boss, the 480th the last."""
        import map_world
        (_zone, _boss, pull), = self._read(self._fight(before=80, after=40))
        self.assertEqual((pull.first, pull.last), (100 + 83 * 50, 100 + 479 * 50))
        when = pull.places[:, 2]
        for share, those in ((0.4, when < pull.first), (0.5, (when >= pull.first) & (when <= pull.last)), (0.6, when > pull.last)):
            self.assertEqual(those.sum(), {0.4: 20, 0.5: 100, 0.6: 10}[share])
            np.testing.assert_allclose(pull.places[those, 0], map_world.world(1121, 1649, share, 0.25)[0], atol=1)
        (_zone, _boss, alone), = self._read(self._fight())
        self.assertEqual(len(pull.at_the_boss()), len(alone.places))

    def test_a_combat_on_two_maps_is_two_rows_and_one_fight_in_the_report(self):
        """The group comes from another map, and its places there are kept
        under that map. The report counted such a fight twice. None of the
        361 in the 44 Lucent Citadel logs is on two maps."""
        class Here:
            """A pool that works in this process."""
            map = staticmethod(map)

            def __init__(self, _jobs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *_error):
                return False

        lines = list(self._fight(before=80))
        lines.insert(3 + 80, '4100,MAP_CHANGED,1649,"Sunspire","sunspire/a"\n')
        lines[0] = lines[0].replace("MAP_CHANGED,1649", "MAP_CHANGED,1650")
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "a.log").write_text("".join(lines), encoding="utf-8")
            with (mock.patch.object(command, "PLACES", Path(folder) / "places.pkl"), mock.patch.object(command, "log") as says,
                  mock.patch.object(command, "ProcessPoolExecutor", Here)):
                command.read_places(Path(folder), 1)
            pulls = pickle.loads((Path(folder) / "places.pkl").read_bytes())
        self.assertEqual({key: [(pull.number, pull.map_id, len(pull.places)) for pull in found] for key, found in pulls.items()},
                         {(1121, "Lokkestiiz"): [(1, 1650, 20), (1, 1649, 100)]})
        self.assertRegex(says.call_args.args[0], "^1 fights with 1 bosses from 1 logs: ")

    def test_a_fight_is_kept_for_its_time_and_its_places_at_the_boss(self):
        """However long the combat about them was."""
        self.assertEqual(self._read(self._fight(seconds=10, before=400, after=400)), [])
        self.assertEqual(self._read(self._fight(hits=200, before=400, after=400)), [])      # 50 places
        (_zone, _boss, pull), = self._read(self._fight(hits=204, before=400, after=400))
        self.assertEqual((len(pull.at_the_boss()), len(pull.places)), (51, 251))

    def test_a_room_has_the_places_at_the_boss_unless_it_asks_for_the_whole_combat(self):
        """The group comes in from the west, fights and goes out to the east."""
        from boss_rooms import places
        when = np.arange(0, 60_000, 100)
        x = np.where(when < 20_000, -5000, np.where(when <= 45_000, 0, 5000))
        rows = np.column_stack([x, np.zeros(len(x)), when]).astype(float)
        pulls = {(1, "Boss"): [places.Pull("a.log", 1, 7, rows, 20_000, 45_000)]}
        for middle, half, at_the_boss, whole in ((-5000, 1000, 0, 200), (0, 1000, 251, 251), (5000, 1000, 0, 149),
                                                 (0, 9000, 251, 600)):
            room = ARENA._replace(middle=(middle, 0, 0), half=half)
            for asks, many in ((False, at_the_boss), (True, whole)):
                with self.subTest(middle=middle, half=half, whole=asks):
                    found, maps = places.of_room(pulls, room._replace(whole=asks))
                    self.assertEqual((len(found), maps), (many, {7: many} if many else {}))

    def test_a_places_file_from_before_has_the_places_it_had(self):
        """Its fights are cut to the boss already, and do not say when that was."""
        from boss_rooms import places

        class Before(NamedTuple):
            log: str
            number: int
            map_id: int
            places: object
        Before.__module__, Before.__qualname__ = places.__name__, "Pull"
        rows = np.column_stack([np.zeros(100), np.zeros(100), np.arange(100) * 500]).astype(float)
        with mock.patch.object(places, "Pull", Before):
            data = pickle.dumps({(1, "Boss"): [Before("a.log", 1, 7, rows)]})
        pulls = pickle.loads(data)
        self.assertIsInstance(pulls[1, "Boss"][0], places.Pull)
        for whole in (False, True):
            found, maps = places.of_room(pulls, ARENA._replace(whole=whole))
            np.testing.assert_array_equal(found, np.zeros((100, 3)))
            self.assertEqual(maps, {7: 100})

    def test_a_floor_has_no_places_on_a_map_the_group_left_before_the_boss(self):
        from boss_rooms import places
        rows = np.column_stack([np.zeros(100), np.zeros(100), np.arange(100)]).astype(float)
        pulls = {(1, "Boss"): [places.Pull("a.log", 1, 7, rows, 20_000, 45_000)]}
        found, maps = places.of_room(pulls, ARENA, 0, ((5000, 0),))
        self.assertEqual((len(found), maps), (0, {}))

    def test_a_floor_has_the_places_from_one_stairs_to_the_next(self):
        from boss_rooms import places
        when = np.arange(0, 60_000, 100)
        x = np.where(when < 20_000, 0, np.where(when < 22_000, 5000, np.where(when < 40_000, 100, 200)))
        x[when // 100 % 400 == 0] = 0
        stairs = (5000, 0)
        rows = np.column_stack([x, np.zeros(len(x)), when]).astype(float)
        room = ARENA._replace(half=9000)
        pulls = {(1, "Boss"): [places.Pull("a.log", 1, 7, rows)]}
        low, maps = places.of_room(pulls, room, 0, (stairs,))
        high, _maps = places.of_room(pulls, room, 1, (stairs,))
        self.assertEqual((len(low), len(high)), (200, 400))
        self.assertEqual(maps, {7: 200})
        self.assertEqual(len(places.of_room(pulls, room)[0]), 600)
        self.assertEqual(len(places.of_room(pulls, room._replace(maps=(8,)))[0]), 0)


if __name__ == "__main__":
    sys.exit(unittest.main())
