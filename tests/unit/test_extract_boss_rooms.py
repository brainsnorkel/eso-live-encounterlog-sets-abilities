#!/usr/bin/env python3
"""The command that draws the trial bosses' rooms (scripts/extract_boss_rooms.py,
issue #562): its table of rooms, what it writes, and with numpy and OpenCV,
which CI has not, the floor and the picture of a made-up room."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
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

    def test_the_app_has_rooms_of_the_table_only(self):
        self.assertLessEqual(set(map_rooms.keys()), {room.key for room in ROOMS})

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


def stood(*spots, fights=4, each=30):
    """Places about these spots, in several fights."""
    chance = np.random.default_rng(3)
    return np.array([(x + dx, z + dz, fight) for x, z in spots for fight in range(fights)
                     for dx, dz in chance.uniform(-60, 60, (each, 2))])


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

    def test_floor_stone_and_nothing_are_where_they_are_in_the_room(self):
        from boss_rooms import ground, picture
        hall = Hall()
        found, without = ground.settle(hall, ARENA, stood((-500, 0), (0, 0), (0, 300)))
        triangles, is_ground = hall.surfaces(0, (0, 0, 0), 1000, 0, 0, without)
        made = picture.pictures(triangles, is_ground, found, 1000)
        for tilted, (data, (pad, high)) in made.items():
            image = cv2.imdecode(np.frombuffer(data, "u1"), cv2.IMREAD_GRAYSCALE)
            wide = image.shape[1]
            _light, kind, solid = np.split(image, 3)
            self.assertAlmostEqual(len(kind) / wide, high, delta=0.001)

            def at(x, z, wide=wide, pad=pad, tilted=tilted):
                x, z = x / 2000, z / 2000
                spot = (0.5 + (x - z) / 2, pad + 0.25 + (x + z) / 4) if tilted else (x + 0.5, z + 0.5)
                return round(spot[1] * wide), round(spot[0] * wide)
            for x, z in ((-300, 0), (0, 0), (600, 0)):
                self.assertGreater(kind[at(x, z)], 220, (tilted, x, z))
                self.assertGreater(solid[at(x, z)], 220, (tilted, x, z))
            self.assertLess(kind[at(0, 650)], 15, tilted)           # the wall's stub
            if not tilted:
                spots = np.array([(-300, 0), (0, 0), (600, 0), (0, 650)], "f8")
                self.assertEqual(picture.floor_seen(data, spots, 1000), 0.75)
            self.assertEqual(solid[at(-990, 990)], 0, tilted)       # nothing in the corner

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
            data, _shape = picture.pictures(*hall.surfaces(0, (0, 0, 0), half, 0, 0), found, half, margin)[True]
            self.assertEqual(self._solid(data, (-60, 300, -200), half) > 30, stands, margin)

    def _solid(self, data, spot, half):
        """How solid the tilted picture is at a place of the room."""
        from boss_rooms import picture
        solid = np.split(cv2.imdecode(np.frombuffer(data, "u1"), cv2.IMREAD_GRAYSCALE), 3)[2]
        x, y, _near = picture.Look.of(True, half).on_paper(np.array(spot, "f4"), half)
        return solid[int(y) // picture.FINER, int(x) // picture.FINER]

    def test_in_an_open_room_no_wall_hides_floor_far_from_the_fight(self):
        """The wall hides floor 14 to 22 m from the only fight. The ground of
        the picture is the same either way, so the wall's own grey tells."""
        from boss_rooms import ground, picture
        hall = Hall()
        hall.models = {"floor": slab(-950, 950, -950, 950, 0), "wall": block(500, 950, 500, 550, 0, 500)}
        found, _without = ground.settle(hall, ARENA, stood((-800, -800)))
        for sight, stands in ((picture.IN_SIGHT, True), (picture.PASSED, False)):
            data, _shape = picture.pictures(*hall.surfaces(0, (0, 0, 0), 1000, 0, 0), found, 1000, sight=sight)[True]
            kind = np.split(cv2.imdecode(np.frombuffer(data, "u1"), cv2.IMREAD_GRAYSCALE), 3)[1]
            x, y, _near = picture.Look.of(True, 1000).on_paper(np.array([700, 250, 550], "f4"), 1000)
            self.assertEqual(kind[int(y) // picture.FINER, int(x) // picture.FINER] < 100, stands, sight)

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
        from boss_rooms import ground, picture
        hall = Hall()
        hall.models["cliff"] = block(-800, 800, -500, 800, -2500, -20)
        found, without = ground.settle(hall, ARENA, stood((-500, 0), (0, 0), (0, 300)))
        triangles, is_ground = hall.surfaces(0, (0, 0, 0), 1000, 0, 0, without)
        data, _shape = picture.pictures(triangles, is_ground, found, 1000)[True]
        solid = np.split(cv2.imdecode(np.frombuffer(data, "u1"), cv2.IMREAD_GRAYSCALE), 3)[2]
        self.assertLess(solid[-1].max(), 12)
        self.assertGreater(solid[len(solid) * 4 // 5].max(), 100)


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

    def _fight(self, seconds=20):
        yield HEAD
        yield unit(1, "PLAYER", "Somebody", "F") + unit(30, "MONSTER", "Lokkestiiz", "T")
        yield "10,BEGIN_COMBAT\n"
        for n in range(400):
            yield hit(100 + n * seconds * 1000 // 400, 1, 30, 0.5, 0.25)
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
