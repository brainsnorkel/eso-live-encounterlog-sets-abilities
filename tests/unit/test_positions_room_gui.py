#!/usr/bin/env python3
"""A boss's room under the marks of the positions canvas (issue #562),
offscreen: its colours (gui.positions_room), where it lies in both views, and
which fight has it.

The fight is test_positions_map_gui's. The room made here covers the middle of
its first map: stone in the west half, floor in the east, nothing in the
north."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import map_rooms
from tests.unit.test_gui import HAVE_QT
from tests.unit.test_positions_map_gui import ON_ARENA, ON_FLOOR
from tests.unit.test_positions_shade_gui import THEMES, ShadeTestCase

BOX = (0.2, 0.8, 0.2, 0.8)
WIDE = 80


def layers(path, high):
    """The four parts under each other: as bright as can be; without a
    colour; stone west, floor east; nothing in the top quarter."""
    from PySide6.QtGui import QColor, QImage
    image = QImage(WIDE, 4 * high, QImage.Format_RGB32)
    for y in range(high):
        for x in range(WIDE):
            for part, grey in enumerate((255, 128, 255 if x >= WIDE // 2 else 0, 0 if y < high // 4 else 255)):
                image.setPixelColor(x, y + part * high, QColor(grey, grey, grey))
    assert image.save(str(path), "PNG")


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestColours(unittest.TestCase):

    def _themes(self):
        from PySide6.QtGui import QColor

        from gui.positions_canvas import colors
        for dark, _window, base in THEMES:
            yield dark, colors(dark, QColor(base))

    def _marks(self, colours):
        return [*colours["health"], *(colours[name] for name in ("shield", "damage", "hostile", "boss", "portal", "muted"))]

    def test_every_mark_is_read_on_every_brightness_of_the_floor(self):
        """Marks, rings and trails 3:1, and ink 4.5:1. No word in the muted
        ink lies on the ground itself."""
        from PySide6.QtGui import QColor

        from gui.positions_room import tables
        from tests.unit.colour_measure import contrast
        for dark, colours in self._themes():
            for value in set(tables(dark)[0]):
                ground = QColor(value).name()
                self.assertGreaterEqual(contrast(colours["ink"].name(), ground), 4.5, (dark, ground))
                for mark in self._marks(colours):
                    self.assertGreaterEqual(contrast(mark.name(), ground), 3.0, (dark, mark.name(), ground))

    def test_and_so_it_is_where_a_deluge_exploded_on_it(self):
        """Its tint over every brightness of the floor, at its full strength
        and while it goes out. A portal's rim is in no fight with it."""
        from PySide6.QtGui import QColor

        from gui import positions_canvas
        from gui.positions_room import tables
        from tests.unit.colour_measure import contrast
        for dark, colours in self._themes():
            tint = colours["blast_ground"].getRgb()[:3]
            marks = [mark for mark in self._marks(colours) if mark != colours["portal"]]
            for value in set(tables(dark)[0]):
                for share in (positions_canvas.BLAST_TINT, positions_canvas.BLAST_TINT / 2):
                    ground = QColor(*(round(share * over + (1 - share) * under)
                                      for over, under in zip(tint, QColor(value).getRgb()))).name()
                    for mark in marks:
                        self.assertGreaterEqual(contrast(mark.name(), ground), 3.0, (dark, mark.name(), ground))

    def test_and_so_it_is_on_the_colours_of_every_room_s_floor(self):
        """The tables are grey, and a colour of the same brightness has more
        light or less. Of each floor some thousand points, as the app colours
        them, before it shrinks the picture: a hundredth of them may have a
        little less than the greys, but no room more, in neither view. The
        hardest colour of an addon's marker, whose edge goes by a line, is the
        one at that line."""
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QImage, QPainter

        from gui import positions_room
        from gui.positions_markers import EDGE_AT
        from tests.unit.colour_measure import luminance
        ends, rooms = {}, map_rooms.keys()
        for dark, colours in self._themes():
            light = [luminance(mark.name()) for mark in self._marks(colours)] + [EDGE_AT[dark]]
            # With 5% to spare for what the packing of the file does to a point
            ends[dark] = (min(light) + 0.05) / 2.85 - 0.05 if dark else (max(light) + 0.05) * 2.85 - 0.05
        # Of each part of a colour, in the order of an image's bytes
        parts = [[luminance(form.format(value)) for value in range(256)] for form in ("#0000{:02x}", "#00{:02x}00", "#{:02x}0000")]
        for path in [map_rooms.rooms_dir() / f"{key}-{view}.webp" for key in rooms for view in ("flat", "tilted")]:
            whole = QImage(str(path))
            high = whole.height() // positions_room.PARTS
            size = QSize(whole.width() // 12, high // 12)
            layers = QImage(size.width(), size.height() * positions_room.PARTS, QImage.Format_RGB32)
            painter = QPainter(layers)
            for part in range(positions_room.PARTS):    # points of the file, no means of them
                painter.drawImage(0, size.height() * part, whole.copy(0, high * part, whole.width(), high).scaled(size))
            painter.end()
            many, greys = size.width() * size.height(), bytes(layers.constBits())[::4]
            floor = [spot for spot in range(many) if greys[2 * many + spot] > 250 and greys[3 * many + spot] > 250]
            self.assertGreater(len(floor), 100, path.name)
            for dark, end in ends.items():
                image = positions_room._painted(layers, dark)
                blue, green, red = (bytes(image.constBits())[part::4] for part in range(3))
                found = [parts[0][blue[spot]] + parts[1][green[spot]] + parts[2][red[spot]] for spot in floor]
                below = sum(value > end if dark else value < end for value in found)
                self.assertLessEqual(below / len(floor), 0.01, (path.name, dark))

    def test_more_light_is_lighter(self):
        from PySide6.QtGui import QColor

        from gui.positions_room import MOST, TONES, tables
        for dark in (False, True):
            for table, tone in zip(tables(dark), TONES[dark]):
                light = [QColor(value).red() for value in table]
                self.assertEqual(len(light), 256)
                self.assertEqual(light, sorted(light))
                self.assertTrue(tone.least <= light[0] < light[-1] <= tone.most)
                self.assertAlmostEqual(light[round(255 * MOST ** -0.5)], tone.median, delta=1)


class RoomTestCase(ShadeTestCase):

    def setUp(self):
        super().setUp()
        from gui import positions_room
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        layers(self.folder / "a-flat.webp", WIDE)
        layers(self.folder / "a-tilted.webp", WIDE // 2 + 8)
        self.room = map_rooms.Room("a", BOX, 8 / WIDE, 0.6)
        self.wanted = []

        def rooms_of(map_id, places):
            self.wanted.append(map_id)
            return self.found if self.on and places else []
        self.on, self.found = True, [self.room]
        for patch in (mock.patch.object(map_rooms, "rooms_dir", return_value=self.folder),
                      mock.patch.object(map_rooms, "has_rooms", return_value=True),
                      mock.patch.object(map_rooms, "rooms_of", side_effect=rooms_of)):
            patch.start()
            self.addCleanup(patch.stop)
        positions_room.forget()
        self.addCleanup(positions_room.forget)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestInTheWindow(RoomTestCase):

    def test_it_takes_the_place_of_the_grey_map_and_the_walls(self):
        from gui.positions_room import Room
        window = self._window(t=ON_ARENA)
        self.assertIsInstance(window.canvas.shade(), Room)
        self.assertIsNone(window.canvas.walls())
        self.assertNotIsInstance(window.small_map.place().shade, Room)
        self.assertIsNotNone(window.small_map.place().shade)

    def test_a_fight_outside_it_keeps_both(self):
        from gui.positions_room import Room
        self.on = False
        window = self._window(t=ON_ARENA)
        self.assertNotIsInstance(window.canvas.shade(), Room)
        self.assertIsNotNone(window.canvas.walls())

    def test_show_s_map_and_high_contrast_turn_it_off(self):
        from gui import instance_art
        window = self._window(t=ON_ARENA)
        window.outline_action.trigger()
        self.assertIsNone(window.canvas.shade())
        window.outline_action.trigger()
        self.assertIsNotNone(window.canvas.shade())
        with mock.patch.object(instance_art, "high_contrast", return_value=True):
            window.refresh_map()
            self.assertIsNone(window.canvas.shade())

    def test_without_its_pictures_the_grey_map_is_there(self):
        from gui.positions_room import Room
        (self.folder / "a-tilted.webp").unlink()
        window = self._window(t=ON_ARENA)
        self.assertIsNotNone(window.canvas.shade())
        self.assertNotIsInstance(window.canvas.shade(), Room)

    def test_worked_out_once_a_map(self):
        window = self._window(t=ON_ARENA)
        window._go_to(ON_FLOOR)
        window._go_to(ON_ARENA)
        self.assertEqual(len(self.wanted), len(set(self.wanted)))

    def test_the_same_rooms_again_change_nothing(self):
        """An update closes the window of a stack of icons (#555)."""
        window = self._window(t=ON_ARENA)
        with mock.patch.object(window.canvas, "update") as painted:
            window.refresh_map()
            painted.assert_not_called()
            window.canvas.set_shade(None)
            painted.assert_called_once()

    def test_a_room_of_two_floors_has_the_moment_s(self):
        """Going back shows the floor the group was on then."""
        layers(self.folder / "b-flat.webp", WIDE)
        layers(self.folder / "b-tilted.webp", WIDE // 2 + 8)
        way = (0.0, 0.1, 0.0, 0.1)
        floors = [self.room._replace(next="b", way=way), self.room._replace(key="b")]
        with mock.patch.object(map_rooms, "floors_of", return_value=floors), \
                mock.patch.object(map_rooms, "floor_times", return_value=[ON_ARENA + 1000]) as told:
            window = self._window(t=ON_ARENA)
            self.assertEqual(window.canvas.shade().rooms[0].key, "a")
            window._go_to(ON_ARENA + 999)
            self.assertEqual(window.canvas.shade().rooms[0].key, "a")
            window._go_to(ON_ARENA + 1000)
            self.assertEqual(window.canvas.shade().rooms[0].key, "b")
            window._go_to(ON_ARENA)
            self.assertEqual(window.canvas.shade().rooms[0].key, "a")
            asked, seconds, places = told.call_args_list[0].args
        self.assertEqual(asked, floors)
        self.assertEqual(len(seconds), len(places))
        self.assertTrue(any(places))

    def test_a_fight_in_two_rooms_has_both_the_further_first(self):
        near = self.room._replace(key="b", box=(0.5, 0.9, 0.5, 0.9))
        for view in ("flat", "tilted"):
            layers(self.folder / f"b-{view}.webp", WIDE if view == "flat" else WIDE // 2 + 8)
        self.found = [near, self.room]
        window = self._window(t=ON_ARENA)
        self.assertEqual([room.key for room in window.canvas.shade().rooms], ["a", "b"])

    def _track(self, unit=None, frame=0, x=0.5, health=10, health_max=10, t=(0,), seen=None):
        """A player's, or *unit*'s, at a place for each of the times *t*;
        *x* and *frame* one for all of them or one for each."""
        from fight_locator import SELF
        many = len(t)

        def each(value):
            return value if isinstance(value, tuple) else (value,) * many
        return SimpleNamespace(unit=unit or SimpleNamespace(kind=SELF), t=t, x=each(x), y=(0.5,) * many,
                               frame=each(frame), seen=seen or t, health=(health,) * many,
                               health_max=(health_max,) * many)

    def _states(self, tracks, maps=("1", "2"), end_ms=10_000):
        return SimpleNamespace(start_ms=0, end_ms=end_ms, tracks=tracks,
                               frames=[SimpleNamespace(map_id=map_id) for map_id in maps])

    def test_the_players_it_asks_about_are_the_living_ones_on_the_map(self):
        from gui.positions_room import _players
        nobody = self._track(x=0.6)
        nobody.unit = None
        states = self._states([
            self._track(x=0.1), self._track(x=0.2, frame=1), self._track(x=0.3, health=0),
            self._track(x=0.4, health=0, health_max=0), nobody,
            self._track(x=0.7, unit=SimpleNamespace(kind="boss")), self._track(x=0.8, t=(3000,))])
        seconds, places = _players(states, "1")
        self.assertEqual(seconds, list(range(0, 10_001, 1000)))
        self.assertEqual(places[0], [(0.1, 0.5), (0.4, 0.5)])       # no health read yet is not dead
        self.assertEqual(places[3], [(0.1, 0.5), (0.4, 0.5), (0.8, 0.5)])
        self.assertEqual(places[9], [(0.8, 0.5)])                   # the others not placed for 9 s

    def test_a_map_named_again_goes_on_with_the_same_places(self):
        """Each MAP_CHANGED line begins a frame, the same map's too."""
        from gui.positions_room import _players
        track = self._track(t=(0, 2000, 4000), frame=(0, 1, 2), x=(0.1, 0.2, 0.3))
        states = self._states([track], maps=("1", "2", "1"), end_ms=5000)
        _seconds, places = _players(states, "1")
        self.assertEqual(places, [[(0.1, 0.5)], [(0.1, 0.5)], [], [], [(0.3, 0.5)], [(0.3, 0.5)]])

    def test_a_floor_once_reached_stays_when_the_map_is_named_again(self):
        """Xalvakka's stairs at 3 s, her map again at 5 s: still the second
        floor, in both frames."""
        from gui.positions_room import ground
        layers(self.folder / "b-flat.webp", WIDE)
        layers(self.folder / "b-tilted.webp", WIDE // 2 + 8)
        floors = [self.room._replace(next="b", way=(0.0, 0.1, 0.4, 0.6)), self.room._replace(key="b")]
        tracks = [self._track(t=(0, 3000, 4000, 5000), frame=(0, 0, 0, 1), x=(0.5, 0.05, 0.5, 0.5))
                  for _ in range(3)]
        states = self._states(tracks, maps=("1", "1"))
        with mock.patch.object(map_rooms, "floors_of", return_value=floors):
            for frame in (0, 1):
                got = [ground(states, frame).at(t).rooms[0].key for t in (0, 2999, 3000, 9000)]
                self.assertEqual(got, ["a", "a", "b", "b"], frame)

    def test_a_map_the_fight_was_on_for_no_whole_second_has_its_room(self):
        """Falgravn's third floor 443 ms before the end, or in the second
        after it: where each living player was last on it says the room."""
        from gui.positions_room import _players, ground
        for changed in (9600, 10_300):
            tracks = [self._track(t=(0, changed, changed + 50), frame=(0, 1, 1), x=(0.1, 0.2, 0.3)),
                      self._track(t=(0, changed), frame=(0, 1), x=(0.1, 0.4), health=0),
                      self._track(t=(0,), x=0.1)]
            states = self._states(tracks, end_ms=9999 if changed < 10_000 else 10_000)
            with self.subTest(changed):
                self.assertEqual(_players(states, "2"), ([changed + 50], [[(0.3, 0.5)]]))
                self.assertIsNotNone(ground(states, 1))

    def test_a_map_nobody_was_seen_on_has_none(self):
        from gui.positions_room import _players
        self.assertEqual(_players(self._states([self._track()]), "2"), ([], []))

    def test_the_marks_are_where_they_were(self):
        window = self._window(t=ON_ARENA)
        for tilted in (False, True):
            window.set_isometric(tilted)
            here = window.canvas.transform()
            self.on = False
            window.refresh_map()
            self.assertEqual(window.canvas.transform(), here)
            self.on = True
            window.refresh_map()


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestWhereItLies(RoomTestCase):

    def _painted(self, tilted, at, side=400):
        """The room alone on a square of *side* pixels in the light theme."""
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QColor, QImage, QPainter

        from gui.positions_canvas import colors
        from gui.positions_room import Room
        self.colours = colors(False, QColor("#ffffff"))
        image = QImage(side, side, QImage.Format_RGB32)
        painter = QPainter(image)
        Room(tuple(self.found)).paint(painter, self.colours, False, at, QSize(side, side), tilted)
        painter.end()
        return image

    def _is(self, image, x, y, what):
        from PySide6.QtGui import QColor

        from gui.positions_room import VOID, tables
        from gui.positions_shade import tone
        floor, stone = tables(False)
        want = {"floor": QColor(floor[255]), "stone": QColor(stone[255]),
                "void": tone(self.colours, VOID[False])}[what]
        got = image.pixelColor(round(x), round(y))
        self.assertLess(max(abs(got.red() - want.red()), abs(got.green() - want.green()),
                            abs(got.blue() - want.blue())), 4, (x, y, what, got.name(), want.name()))

    def test_from_above(self):
        image = self._painted(False, (400, 0, 0))
        for x, y, what in ((0.3, 0.6, "stone"), (0.7, 0.6, "floor"), (0.3, 0.25, "void"),
                           (0.1, 0.6, "void"), (0.9, 0.6, "void"), (0.5, 0.9, "void")):
            self._is(image, x * 400, y * 400, what)

    def test_tilted_its_diamond_is_the_square_s(self):
        """The picture's width is the diamond's, and its foot the diamond's
        foot, with the walls' room above it."""
        from gui import positions_tilt as tilt
        from gui.positions_room import place
        at = (300, 200, 60)
        left, right, top, bottom = tilt.Projection(*at, True).bounds(BOX)
        whole = place(self.room, at, True)
        self.assertAlmostEqual(whole.left(), left)
        self.assertAlmostEqual(whole.right(), right)
        self.assertAlmostEqual(whole.top(), top - (right - left) * 8 / WIDE)
        self.assertAlmostEqual(whole.bottom(), bottom, delta=0.5)
        image = self._painted(True, at)
        middle = (top + bottom) / 2 + 20
        self._is(image, left + (right - left) * 0.3, middle, "stone")
        self._is(image, left + (right - left) * 0.7, middle, "floor")

    def test_two_rooms_lie_each_in_its_place(self):
        self.found = [self.room._replace(box=(0.0, 0.4, 0.2, 0.6)), self.room._replace(box=(0.6, 1.0, 0.4, 0.8))]
        image = self._painted(False, (400, 0, 0))
        for x, y, what in ((0.1, 0.5, "stone"), (0.3, 0.5, "floor"), (0.5, 0.5, "void"),
                           (0.7, 0.7, "stone"), (0.9, 0.7, "floor"), (0.9, 0.3, "void")):
            self._is(image, x * 400, y * 400, what)

    def test_coloured_once_for_a_theme(self):
        from gui import positions_room
        with mock.patch.object(positions_room, "_painted", wraps=positions_room._painted) as painted:
            for _ in range(3):
                self._painted(False, (400, 0, 0))
            self.assertEqual(painted.call_count, 1)
            self._painted(True, (300, 200, 60))
            self.assertEqual(painted.call_count, 2)

    def test_kept_at_the_size_it_is_drawn_or_up_to_twice_that(self):
        from gui.positions_room import _size
        for full, wanted, size in ((2600, 3000, 2600), (2600, 2600, 2600), (2600, 1301, 2600), (2600, 1300, 1300),
                                   (2600, 400, 650), (1629, 814, 814), (0, 100, 0), (80, 0, 40)):
            self.assertEqual(_size(full, wanted), size, (full, wanted))

    def test_drawn_small_it_is_kept_small_and_made_of_the_larger_one(self):
        from gui import positions_room
        layers(self.folder / "a-flat.webp", WIDE)
        with mock.patch.object(positions_room, "_painted", wraps=positions_room._painted) as painted:
            self._painted(False, (400, 0, 0))
            image = self._painted(False, (50, 0, 0))            # 30 pixels wide
            self.assertEqual(painted.call_count, 1)
            self.assertEqual([kept.width() for kept in positions_room._kept.values()], [WIDE, WIDE // 2])
            for x, y, what in ((0.35, 0.6, "stone"), (0.65, 0.6, "floor"), (0.3, 0.22, "void")):
                self._is(image, x * 50, y * 50, what)
            positions_room.forget()
            self._painted(False, (50, 0, 0))
            self._painted(False, (400, 0, 0))                   # a small one does not do for a large one
            self.assertEqual(painted.call_count, 3)

    def test_what_is_kept_has_a_limit_but_not_what_one_frame_needs(self):
        from gui import positions_room
        for key in "bcd":
            layers(self.folder / f"{key}-flat.webp", WIDE)
        rooms = [self.room._replace(key=key) for key in "abcd"]

        def kept():
            return [Path(key[1]).name[0] for key in positions_room._kept]
        with mock.patch.object(positions_room, "KEPT", 2 * 4 * WIDE * WIDE):
            for room in rooms:
                self.found = [room]
                self._painted(False, (400, 0, 0))
            self.assertEqual(kept(), ["c", "d"])
            self.found = rooms
            with mock.patch.object(positions_room, "_painted", wraps=positions_room._painted) as painted:
                for _ in range(3):
                    self._painted(False, (400, 0, 0))
                self.assertEqual(painted.call_count, 2)
            self.assertEqual(kept(), ["a", "b", "c", "d"])

    def test_the_four_parts_in_one(self):
        """The brightness's grey of the floor or the stone, as much of each as
        the third part says, times the colour, of which half the values are
        what has none; as much of it as is floor is mixed with white in the
        light theme, and with black in the dark one, until its green or red is
        at the bound; and only as much of all that as the last part says."""
        from PySide6.QtGui import QColor, QImage

        from gui import positions_room
        wide = 5
        floor, stone = 60, 180
        tables = tuple([0xFF000000] * 7 + [QColor(grey, grey, grey).rgb()] * 249 for grey in (floor, stone))
        hues = ((128, 128, 128), (255, 128, 64), (128, 128, 128), (64, 128, 0), (128, 128, 128))
        shares = (0, 0, 128, 255, 255)
        layers = QImage(wide, 8, QImage.Format_RGB32)
        for x in range(wide):
            for y, colour in enumerate([(7,) * 3] * 2 + [hues[x]] * 2 + [(shares[x],) * 3] * 2 + [(255,) * 3, (128,) * 3]):
                layers.setPixelColor(x, y, QColor(*colour))
        red, green = positions_room.RED, positions_room.GREEN
        for much, dark, bounds in ((1.0, False, {}), (0.5, True, {}), (0.5, False, {green: 100}), (0.5, True, {red: 40, green: 50})):
            with mock.patch.multiple(positions_room, tables=lambda _dark: tables, COLOUR={dark: much}, BOUNDS={dark: bounds}):
                image = positions_room._painted(layers, dark)
            self.assertEqual((image.width(), image.height()), (wide, 2))
            for x in range(wide):
                grey = floor * shares[x] / 255 + stone * (1 - shares[x] / 255)
                want = [min(255, grey * part / 127.5) * much + grey * (1 - much) for part in hues[x]]
                for part, bound in bounds.items():
                    value, end = want[2 - part], 0 if dark else 255
                    if value > bound if dark else value < bound:
                        mixed = (value - bound) / (value - end) * shares[x] / 255
                        want = [value + (end - value) * mixed for value in want]
                for y, solid in ((0, 255), (1, 128)):
                    got = image.pixelColor(x, y)
                    self.assertEqual(got.alpha(), solid)
                    for part, value in zip((got.red(), got.green(), got.blue()), want):
                        self.assertAlmostEqual(part, value, delta=4, msg=(much, dark, x, y))

    def test_a_picture_that_cannot_be_read_is_an_empty_ground(self):
        (self.folder / "a-flat.webp").write_bytes(b"<html>")
        self._is(self._painted(False, (400, 0, 0)), 280, 240, "void")

    def test_a_picture_that_reads_again_is_back_at_the_next_paint(self):
        """Something held the file for a moment."""
        from gui import positions_room
        whole = (self.folder / "a-flat.webp").read_bytes()
        (self.folder / "a-flat.webp").write_bytes(b"")
        self._is(self._painted(False, (400, 0, 0)), 280, 240, "void")
        self.assertFalse(positions_room._kept)
        (self.folder / "a-flat.webp").write_bytes(whole)
        self._is(self._painted(False, (400, 0, 0)), 280, 240, "floor")


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheShippedPictures(unittest.TestCase):

    def test_each_is_four_parts_of_its_view_s_shape(self):
        from PySide6.QtGui import QImage

        from gui.positions_room import PARTS
        rooms = {room.key: room for on_map in map_rooms._table().values() for room in on_map}
        self.assertEqual(sorted(rooms), map_rooms.keys())
        for key, room in rooms.items():
            for tilted in (False, True):
                with self.subTest(key, tilted=tilted):
                    image = QImage(str(room.picture(tilted)))
                    self.assertFalse(image.isNull())
                    self.assertEqual(image.height() % PARTS, 0)
                    share = image.height() / PARTS / image.width()
                    self.assertAlmostEqual(share, room.high if tilted else 1.0, delta=0.002)


if __name__ == "__main__":
    unittest.main()
