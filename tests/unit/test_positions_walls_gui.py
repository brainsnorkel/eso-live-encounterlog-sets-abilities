#!/usr/bin/env python3
"""The walls under the marks of the positions canvas (issue #418), offscreen:
when they are drawn (gui.positions_walls' rules), the gap round every mark,
that they move nothing, and that they do not blink.

The fight and the maps' walls are test_positions_map_gui's: the first map's
walls go all round the group."""

import math
import os
import unittest
from itertools import pairwise
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_positions_map_gui import (
    ARENA,
    FLOOR,
    ON_ARENA,
    ON_FLOOR,
    SmallMapTestCase,
    square,
)
from tests.unit.test_positions_window_gui import ADD, BOSS, DEATH, DPS, HEALER, TANK

_app = None
VIEW = (0.4, 0.6, 0.4, 0.6)
# A view that no wall of these tests surrounds
AWAY = (0.8, 1.0, 0.8, 1.0)


def lattice(step, box):
    """Walls a *step* apart all over a view, so that some pass every mark."""
    x0, x1, y0, y1 = box
    across = [x0 + k * step for k in range(math.ceil((x1 - x0) / step) + 1)]
    down = [y0 + k * step for k in range(math.ceil((y1 - y0) / step) + 1)]
    return tuple(((x, y0), (x, y1)) for x in across) + tuple(((x0, y), (x1, y)) for y in down)


def arc(ways, of=16, reach=0.08):
    """A wall seen from the middle of VIEW in the first *ways* of its 16
    directions, one point in the middle of each."""
    return tuple((0.5 + reach * math.cos((k + 0.5) / of * math.tau),
                  0.5 + reach * math.sin((k + 0.5) / of * math.tau)) for k in range(ways))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestWhenTheyAreDrawn(unittest.TestCase):

    def test_they_surround_the_fight(self):
        from gui.positions_walls import surrounds
        self.assertTrue(surrounds((square(0.42, 0.58),), VIEW))

    def test_not_with_walls_on_one_side_only(self):
        """Eight of the sixteen directions are enough, seven are not."""
        from gui.positions_walls import surrounds
        self.assertFalse(surrounds((((0.42, 0.42), (0.42, 0.58)),), VIEW))
        self.assertTrue(surrounds((arc(8),), VIEW))
        self.assertFalse(surrounds((arc(7),), VIEW))

    def test_not_with_a_tangle(self):
        """Rooms over each other: together up to 8 times the view's side."""
        from gui.positions_walls import surrounds
        room = square(0.41, 0.59)                        # 3.6 of the view's side
        self.assertTrue(surrounds((room,) * 2, VIEW))    # 7.2
        self.assertFalse(surrounds((room,) * 3, VIEW))   # 10.8

    def test_only_what_is_in_view_counts(self):
        from gui.positions_walls import surrounds
        self.assertFalse(surrounds((square(0.1, 0.9),), VIEW))
        # Nor does a tangle elsewhere spoil it
        self.assertTrue(surrounds((square(0.42, 0.58), *(square(0.1, 0.3),) * 9), VIEW))

    def test_the_view_is_the_square_on_the_longer_side(self):
        """A fight along a corridor has the corridor's walls beside it."""
        from gui.positions_walls import surrounds
        corridor = (((0.3, 0.45), (0.7, 0.45)), ((0.3, 0.55), (0.7, 0.55)))
        self.assertTrue(surrounds(corridor, (0.4, 0.6, 0.49, 0.51)))

    def test_nothing_to_go_by(self):
        from gui.positions_walls import surrounds
        self.assertFalse(surrounds((), VIEW))
        self.assertFalse(surrounds((square(0.42, 0.58),), (0.5, 0.5, 0.5, 0.5)))
        self.assertFalse(surrounds((square(0.42, 0.58),), None))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestRounding(unittest.TestCase):

    def test_sharp_turns_stay_and_bends_are_cut(self):
        from gui.positions_walls import rounded
        corner = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0))
        self.assertEqual(rounded(corner), list(corner))
        bend = ((0.0, 0.0), (1.0, 0.0), (2.0, 0.5), (3.0, 0.5))
        out = rounded(bend)
        self.assertEqual((out[0], out[-1]), (bend[0], bend[-1]))
        self.assertNotIn((1.0, 0.0), out)

        def sharpest(wall):
            ways = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in pairwise(wall)]
            return max(abs(b - a) for a, b in pairwise(ways))
        self.assertLess(sharpest(out), sharpest(bend) / 2)

    def test_two_points_stay_a_line(self):
        from gui.positions_walls import rounded
        self.assertEqual(rounded(((0.0, 0.0), (1.0, 1.0))), ((0.0, 0.0), (1.0, 1.0)))

    def test_every_piece_meets_the_next(self):
        """A long wall is cut into pieces, with nothing left out."""
        from gui.positions_walls import PIECE, Walls
        wall = tuple((k / 200, (k % 2) / 100) for k in range(PIECE * 3 + 5))
        pieces = Walls((wall,)).plain
        self.assertEqual(len(pieces), 4)
        self.assertEqual(sum(path.elementCount() - 1 for *_box, path in pieces), len(wall) - 1)
        for (*_a, one), (*_b, two) in pairwise(pieces):
            end, start = one.currentPosition(), two.elementAt(0)
            self.assertEqual((end.x(), end.y()), (start.x, start.y))


class WallsTestCase(SmallMapTestCase):

    def setUp(self):
        global _app
        super().setUp()
        _app = _ensure_app()

    def walls(self):
        # The arena's room round the group; the Floor has walls, far away
        return {ARENA: (square(0.36, 0.64),), FLOOR: (square(0.8, 0.9),)}

    def _rows(self, image):
        """The image's pixels, a row each."""
        from PySide6.QtGui import QImage
        image = image.convertToFormat(QImage.Format_RGB32)
        width, bits = image.width(), memoryview(image.constBits()).cast("I")
        each = image.bytesPerLine() // 4
        return [bits[y * each:y * each + width].tolist() for y in range(image.height())]

    def _wall_pixels(self, canvas):
        """Where the canvas differs with its walls and without them: by
        more than the level or two of a gap's soft edge on the grid."""
        walls = canvas.walls()
        with_them = self._rows(canvas.grab().toImage())
        canvas.set_walls(None)
        without = self._rows(canvas.grab().toImage())
        canvas.set_walls(walls)
        return {(x, y) for y, (one, two) in enumerate(zip(with_them, without)) if one != two
                for x, (a, b) in enumerate(zip(one, two))
                if a != b and any(abs((a >> k & 255) - (b >> k & 255)) > 3 for k in (0, 8, 16))}


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestOnTheCanvas(WallsTestCase):

    def test_drawn_where_they_stand(self):
        """The room's walls, at the places' own scale, in both themes."""
        window = self._window(t=ON_ARENA)
        canvas = window.canvas
        self.assertIsNotNone(canvas.walls())
        pixels = self._wall_pixels(canvas)
        scale, ox, oy = canvas.transform()
        self.assertGreater(len(pixels), 300)
        for x, y in pixels:
            # The middle of the pixel, back in shares of the map
            place = ((x + 0.5 - ox) / scale, (y + 0.5 - oy) / scale)
            off = min(abs(abs(v - 0.5) - 0.14) for v in place) * scale
            self.assertLess(off, 2.1, place)

    def test_the_line_stands_out_from_the_grid_and_less_than_a_mark(self):
        from PySide6.QtGui import QColor

        from gui.positions_canvas import colors
        from gui.positions_walls import line_colour

        def light(colour):
            return sum(share * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
                       for share, v in zip((0.2126, 0.7152, 0.0722), colour.getRgbF()[:3]))

        def contrast(one, two):
            low, high = sorted((light(one), light(two)))
            return (high + 0.05) / (low + 0.05)
        for dark, base, least in ((False, "#ffffff", 2.3), (True, "#2d2d2d", 3.0)):
            colours = colors(dark, QColor(base))
            line = line_colour(colours, dark)
            self.assertEqual(line.alpha(), 255)
            self.assertGreater(contrast(line, colours["base"]), least)
            self.assertLess(contrast(line, colours["base"]),
                            contrast(colours["muted"], colours["base"]) * 0.8)   # a trail

    def test_no_wall_touches_a_mark(self):
        """With walls all over the map: none within the gap of a mark's
        outer edge, as the mark is painted, its ring, shield, nose, arrow
        and selection with it; and none is kept much further off."""
        from PySide6.QtGui import QFont, QImage, QPainter

        from gui import text_size
        from gui.positions_canvas import (
            ALIVE,
            DEAD,
            LOST,
            MARK_PLAYER,
            STALE,
            number_font,
        )
        from gui.positions_walls import Walls
        seen = set()
        moments = [(ON_ARENA, unit) for unit in (DPS, TANK, HEALER, f"{BOSS}@1200", f"{ADD}@1200")]
        moments += [(DEATH - 100, TANK), (DEATH + 1500, DPS), (DEATH + 1500, TANK)]
        views = [(100, 1, 0, None), (200, 1, 0, None), (100, 0.2, 0, None), (100, 6, 0, None),
                 (100, 1, 400, None), (100, 1, 0, "together"), (200, 1, 0, "together")]
        views += [(pct, 1, 0, look) for pct in (100, 200) for look in (ALIVE, STALE, LOST, DEAD)]
        for pct, zoom, pan, look in views:
            for t, unit in moments if look is None else moments[2:5]:
                text_size.apply(pct)
                window = self._window(t=t, unit=unit)
                canvas = window.canvas
                if look is not None:   # every mark in it, whatever the log had
                    scene = canvas.scene()
                    canvas.set_scene(scene._replace(units=[
                        each._replace(look=look) if look != "together"
                        else each._replace(state=each.state._replace(x=0.5, y=0.5))
                        if each.mark == MARK_PLAYER else each
                        for each in scene.units]), window._names)
                canvas.zoom_by(zoom)
                canvas.pan_by(pan, 0)
                canvas.set_walls(Walls(lattice(9 / canvas.transform()[0], canvas.visible_box())))
                walls = self._wall_pixels(canvas)
                singles, piles = canvas.layout()
                marks = QImage(canvas.size(), QImage.Format_ARGB32_Premultiplied)
                marks.fill(0)
                painter = QPainter(marks)
                painter.setRenderHint(QPainter.Antialiasing)
                selected = canvas.scene().selected
                for item in singles:
                    mine = item.unit.key == selected
                    seen.add((item.unit.mark, item.unit.look, mine, item.pinned))
                    canvas._paint_unit(painter, canvas.colours(), item, canvas.radius(),
                                       number_font(canvas.font()), QFont(canvas.font()), mine)
                for pile in piles:
                    seen.add("pile")
                    canvas._paint_pile(painter, canvas.colours(), pile, canvas.radius(),
                                       number_font(canvas.font()))
                painter.end()
                gap = 2 * pct // 100            # GAP_PX is 3: one for the line's soft edge
                near = [(dx, dy) for dx in range(-gap, gap + 1) for dy in range(-gap, gap + 1)
                        if math.hypot(dx, dy) <= gap]
                close = {(x, y) for y, row in enumerate(self._alpha(marks))
                         for x, alpha in enumerate(row) if alpha > 40
                         and any((x + dx, y + dy) in walls for dx, dy in near)}
                self.assertEqual(close, set(), (pct, zoom, pan, look, t, unit))
                # And none is kept far off: a wall is seen close to each mark
                for item in singles:
                    reach = canvas.radius() * 1.8 + 18 * pct / 100
                    x, y = item.point.x(), item.point.y()
                    self.assertTrue(any(math.hypot(px - x, py - y) < reach for px, py in walls),
                                    (pct, zoom, item.unit.key))
                window.close()
        self.assertIn("pile", seen)
        self.assertTrue(any(what[3] for what in seen if what != "pile"))          # one pinned
        self.assertGreaterEqual(len({what[:2] for what in seen if what != "pile"}), 6)

    def _alpha(self, image):
        width, bits = image.width(), memoryview(image.constBits()).cast("I")
        each = image.bytesPerLine() // 4
        return [[v >> 24 for v in bits[y * each:y * each + width]] for y in range(image.height())]

    def test_the_grid_goes_on_under_a_mark(self):
        """Only the walls keep off: with walls that pass no mark, the
        canvas round the marks is the one without walls, grid and all."""
        window = self._window(t=ON_ARENA)
        canvas = window.canvas
        gaps = canvas.wall_gaps(*canvas.layout())
        for x, y in self._wall_pixels(canvas):
            self.assertFalse(gaps.contains(canvas.rect().topLeft() + type(canvas.pos())(x, y)))

    def test_everything_else_stands_where_it_did(self):
        """Marks, badges, labels and notes: their places are the same with
        Map outline off, and the pixels differ along the walls alone."""
        for t, unit in ((ON_ARENA, DPS), (ON_ARENA, f"{BOSS}@1200"), (DEATH + 500, TANK)):
            window = self._window(t=t, unit=unit)
            canvas, drawn, words = window.canvas, [], []

            def recorder(real, words=words):
                # Not a mock: it would keep the painter after its widget
                def record(painter, colours, *args):
                    box = real(painter, colours, *args)
                    words.append((repr(args), repr(box)))
                    return box
                return record
            with mock.patch.object(canvas, "_paint_label", recorder(canvas._paint_label)), \
                    mock.patch.object(canvas, "_paint_boss_names",
                                      recorder(canvas._paint_boss_names)):
                for _ in range(2):
                    words.clear()
                    canvas.grab()
                    drawn.append((canvas.transform(), repr(canvas.layout()), canvas.note_lines(),
                                  list(words)))
                    window.outline_action.trigger()
                    _app.processEvents()
            self.assertTrue(drawn[0][3])
            self.assertEqual(drawn[0], drawn[1])


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestInTheWindow(WallsTestCase):

    def test_only_where_they_surround_the_fight(self):
        window = self._window(t=ON_ARENA)
        self.assertIsNotNone(window.canvas.walls())
        window._go_to(ON_FLOOR)
        window._selected = TANK
        window._draw()
        self.assertEqual(window.scene().frame, 1)
        self.assertIsNone(window.canvas.walls())
        self.assertIsNotNone(window.small_map.place())   # which has its own rule

    def test_they_do_not_come_and_go(self):
        """The same walls at every frame of playback, at every zoom and
        wherever the reader drags."""
        window = self._window(t=ON_ARENA)
        walls, seen = window.canvas.walls(), []
        self._play(window, 40, lambda: seen.append(window.canvas.walls()))
        for step in (4, 4, 0.01, 1):
            window.canvas.zoom_by(step)
            window.canvas.pan_by(300, 0)
            window._step(100)
            seen.append(window.canvas.walls())
        self.assertGreater(len(seen), 40)
        self.assertTrue(all(each is walls for each in seen))

    def test_a_view_that_follows_has_the_whole_fights_walls(self):
        """Also at a moment whose own view no wall surrounds."""
        from gui import positions_walls as pw
        window = self._window(t=ON_ARENA)

        class Follow:
            def follows(self, frame):
                return True

            def box_at(self, frame, t):
                return AWAY

            def usual_side(self, frame):
                return 0.2
        window._follow, window._places = Follow(), {}
        with mock.patch("gui.positions_window.surrounds", wraps=pw.surrounds) as asked:
            for _ in range(5):
                window._step(100)
                self.assertFalse(pw.surrounds(self.walls()[ARENA], window.scene().box))
                self.assertIsNotNone(window.canvas.walls())
        self.assertEqual(asked.call_count, 1)

    def test_map_outline_turns_them_off_with_the_small_map(self):
        window = self._window(t=ON_ARENA)
        window.outline_action.trigger()
        self.assertIsNone(window.canvas.walls())
        self.assertEqual(self._wall_pixels(window.canvas), set())
        window.outline_action.trigger()
        self.assertIsNotNone(window.canvas.walls())

    def test_the_reader_is_told_the_map_and_its_walls(self):
        window = self._window(t=ON_ARENA)

        def told():
            return window.canvas.accessibleDescription()
        self.assertTrue(told().endswith("Map: Arena, its walls drawn."))
        window.outline_action.trigger()
        self.assertTrue(told().endswith("Map: Arena."))
        window.outline_action.trigger()
        self.assertTrue(told().endswith("Map: Arena, its walls drawn."))

    def test_a_map_with_no_name_is_not_told(self):
        from gui.positions_window import map_words
        self.assertEqual(map_words("", True), "")

    def test_zoomed_in_they_are_rounded(self):
        window = self._window(t=ON_ARENA)
        canvas = window.canvas
        canvas.grab()
        self.assertNotIn("rounded", canvas.walls().__dict__)
        canvas.zoom_by(8)
        canvas.grab()
        self.assertIn("rounded", canvas.walls().__dict__)

    def test_hidden_the_window_keeps_none(self):
        window = self._window(t=ON_ARENA)
        window.hide()
        self.assertIsNone(window.canvas.walls())


if __name__ == "__main__":
    unittest.main()
