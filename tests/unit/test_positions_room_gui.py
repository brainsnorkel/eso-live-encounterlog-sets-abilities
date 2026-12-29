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
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import map_rooms
from tests.unit.test_gui import HAVE_QT
from tests.unit.test_positions_map_gui import ON_ARENA, ON_FLOOR
from tests.unit.test_positions_shade_gui import THEMES, ShadeTestCase, in_theme

BOX = (0.2, 0.8, 0.2, 0.8)
WIDE = 80


def layers(path, high):
    """Three greys under each other: full light; stone west, floor east;
    nothing in the top quarter."""
    from PySide6.QtGui import QColor, QImage
    image = QImage(WIDE, 3 * high, QImage.Format_RGB32)
    for y in range(high):
        for x in range(WIDE):
            for part, grey in enumerate((255, 255 if x >= WIDE // 2 else 0, 0 if y < high // 4 else 255)):
                image.setPixelColor(x, y + part * high, QColor(grey, grey, grey))
    assert image.save(str(path), "PNG")


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestColours(unittest.TestCase):

    def _themes(self):
        from PySide6.QtGui import QColor

        from gui.positions_canvas import colors
        for dark, _window, base in THEMES:
            yield dark, colors(dark, QColor(base))

    def test_every_mark_and_word_is_read_on_every_light_of_the_floor(self):
        """Muted text 4.5:1, every ring and mark 3:1, as on the grey map."""
        from PySide6.QtGui import QColor

        from gui.positions_room import tables
        from tests.unit.colour_measure import contrast
        for dark, colours in self._themes():
            marks = [*colours["health"], *(colours[name] for name in ("shield", "damage", "hostile", "boss"))]
            for value in set(tables(colours, dark)[0]):
                ground = QColor(value).name()
                for name in ("ink", "muted"):
                    self.assertGreaterEqual(contrast(colours[name].name(), ground), 4.5, (dark, name, ground))
                for mark in marks:
                    self.assertGreaterEqual(contrast(mark.name(), ground), 3.0, (dark, mark.name(), ground))

    def test_the_stone_leaves_ink_readable(self):
        """No one stands there, but a name can hang over it."""
        from PySide6.QtGui import QColor

        from gui.positions_room import tables
        from tests.unit.colour_measure import contrast
        for dark, colours in self._themes():
            for table in tables(colours, dark)[1:]:
                least = min(contrast(colours["ink"].name(), QColor(value).name()) for value in table)
                self.assertGreaterEqual(least, 3.0, dark)

    def test_more_light_is_lighter(self):
        from PySide6.QtGui import QColor

        from gui.positions_room import tables
        from tests.unit.colour_measure import luminance
        for dark, colours in self._themes():
            for table in tables(colours, dark):
                light = [luminance(QColor(value).name()) for value in table]
                self.assertEqual(len(light), 256)
                self.assertLess(light[0], light[-1])
                self.assertEqual(light, sorted(light))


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

        def room_of(map_id, fitted):
            self.wanted.append(map_id)
            return self.room if fitted is not None and len(self.wanted) and self.on else None
        self.on = True
        for patch in (mock.patch.object(map_rooms, "rooms_dir", return_value=self.folder),
                      mock.patch.object(map_rooms, "room_of", side_effect=room_of)):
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
        Room(self.room).paint(painter, self.colours, False, at, QSize(side, side), tilted)
        painter.end()
        return image

    def _is(self, image, x, y, what):
        from PySide6.QtGui import QColor

        from gui.positions_room import VOID, tables
        from gui.positions_shade import tone
        floor, _other, stone = tables(self.colours, False)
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
        from gui.positions_room import Room
        at = (300, 200, 60)
        left, right, top, bottom = tilt.Projection(*at, True).bounds(BOX)
        whole = Room(self.room).place(at, True)
        self.assertAlmostEqual(whole.left(), left)
        self.assertAlmostEqual(whole.right(), right)
        self.assertAlmostEqual(whole.top(), top - (right - left) * 8 / WIDE)
        self.assertAlmostEqual(whole.bottom(), bottom, delta=0.5)
        image = self._painted(True, at)
        middle = (top + bottom) / 2 + 20
        self._is(image, left + (right - left) * 0.3, middle, "stone")
        self._is(image, left + (right - left) * 0.7, middle, "floor")

    def test_coloured_once_for_a_theme(self):
        from gui import positions_room
        with mock.patch.object(positions_room, "_painted", wraps=positions_room._painted) as painted:
            for _ in range(3):
                self._painted(False, (400, 0, 0))
            self.assertEqual(painted.call_count, 1)
            self._painted(True, (300, 200, 60))
            self.assertEqual(painted.call_count, 2)

    def test_a_picture_that_cannot_be_read_is_an_empty_ground(self):
        (self.folder / "a-flat.webp").write_bytes(b"<html>")
        self._is(self._painted(False, (400, 0, 0)), 280, 240, "void")


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheShippedPictures(unittest.TestCase):

    def test_each_is_three_layers_of_its_view_s_shape(self):
        from PySide6.QtGui import QImage
        for key in map_rooms.keys():
            room = next(room for rooms in map_rooms._table().values() for room in rooms if room.key == key)
            for tilted in (False, True):
                with self.subTest(key, tilted=tilted):
                    image = QImage(str(room.picture(tilted)))
                    self.assertFalse(image.isNull())
                    self.assertEqual(image.height() % 3, 0)
                    share = image.height() / 3 / image.width()
                    self.assertAlmostEqual(share, room.high if tilted else 1.0, delta=0.002)


if __name__ == "__main__":
    unittest.main()
