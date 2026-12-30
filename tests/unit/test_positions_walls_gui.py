#!/usr/bin/env python3
"""The walls under the marks of the positions canvas (issue #418), offscreen:
when they are drawn (gui.positions_walls' rules), the gap round every mark,
that they move nothing, and that they do not blink.

The fight and the maps' walls are test_positions_map_gui's: the first map's
walls go all round the group."""

import math
import os
import re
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
# A view with no wall of these tests round it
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
        from gui.positions_walls import drawn
        self.assertTrue(drawn((square(0.42, 0.58),), VIEW))

    def test_not_with_walls_on_one_side_only(self):
        """Eight of the sixteen directions are enough, seven are not."""
        from gui.positions_walls import drawn
        self.assertFalse(drawn((((0.42, 0.42), (0.42, 0.58)),), VIEW))
        self.assertTrue(drawn((arc(8),), VIEW))
        self.assertFalse(drawn((arc(7),), VIEW))

    def test_a_long_wall_close_by_counts_as_round_the_fight(self):
        """It takes up half the directions, which is what the rule asks."""
        from gui.positions_walls import drawn
        for off, yes in ((0.02, True), (0.035, True), (0.05, False)):
            self.assertEqual(drawn((((0.0, 0.5 + off), (1.0, 0.5 + off)),), VIEW), yes, off)

    def test_not_with_a_tangle(self):
        """Rooms over each other: together up to 8 times the view's side."""
        from gui.positions_walls import drawn
        room = square(0.41, 0.59)                        # 3.6 of the view's side
        self.assertTrue(drawn((room,) * 2, VIEW))    # 7.2
        self.assertFalse(drawn((room,) * 3, VIEW))   # 10.8

    def test_only_what_is_in_view_counts(self):
        from gui.positions_walls import drawn
        self.assertFalse(drawn((square(0.1, 0.9),), VIEW))
        # Nor does a tangle elsewhere spoil it
        self.assertTrue(drawn((square(0.42, 0.58), *(square(0.1, 0.3),) * 9), VIEW))

    def test_the_view_is_the_square_on_the_longer_side(self):
        """A fight along a corridor has the corridor's walls beside it."""
        from gui.positions_walls import drawn
        corridor = (((0.3, 0.45), (0.7, 0.45)), ((0.3, 0.55), (0.7, 0.55)))
        self.assertTrue(drawn(corridor, (0.4, 0.6, 0.49, 0.51)))

    def test_nothing_to_go_by(self):
        from gui.positions_walls import drawn
        self.assertFalse(drawn((), VIEW))
        self.assertFalse(drawn((square(0.42, 0.58),), (0.5, 0.5, 0.5, 0.5)))
        self.assertFalse(drawn((square(0.42, 0.58),), None))
        self.assertFalse(drawn((), VIEW, True))

    def test_on_a_grey_map_only_a_tangle_is_left_out(self):
        """The ground says which side of a wall is the room (#438): one wall
        is enough there, or one the view comes to later."""
        from gui.positions_walls import drawn
        one, room = ((0.42, 0.42), (0.42, 0.58)), square(0.41, 0.59)
        for walls, bare, grey in (((one,), False, True), ((square(0.1, 0.9),), False, True),
                                  ((room,) * 2, True, True), ((room,) * 3, False, False)):
            self.assertEqual((drawn(walls, VIEW), drawn(walls, VIEW, True)), (bare, grey), walls)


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


_FAR = bytes(level > 3 for level in range(256))


def _apart(one, two):
    """Where two pictures of one size differ by more than three levels of a
    colour: a row of bytes for each of theirs, 1 at such a pixel. Qt takes
    the one from the other and a table marks the levels: asked a pixel at a
    time in Python, a million a picture, this and _within were most of the
    file's time (issue #519)."""
    from PySide6.QtGui import QImage, QPainter
    both = one.convertToFormat(QImage.Format_RGB32)
    painter = QPainter(both)
    painter.setCompositionMode(QPainter.CompositionMode_Difference)
    painter.drawImage(0, 0, two.convertToFormat(QImage.Format_RGB32))
    painter.end()
    levels = bytes(both.constBits()).translate(_FAR)   # blue, green, red and a spare, no gap after a row
    far = 0
    for colour in range(3):
        far |= int.from_bytes(levels[colour::4], "little")
    pixels = far.to_bytes(len(levels) // 4, "little")
    width = both.width()
    return [pixels[at:at + width] for at in range(0, len(pixels), width)]


def _marked(rows):
    """The pixels marked in *rows* (_apart), as (x, y)."""
    return {(at.start(), y) for y, row in enumerate(rows) for at in re.finditer(b"\1", row)}


def _within(rows, reach):
    """The pixels *reach* or less from one marked in *rows* (_apart), marked
    in the same way. A row is moved and laid over another as one number."""
    lines = [int.from_bytes(row, "little") for row in rows]
    out = [0] * len(rows)
    for dy in range(-reach, reach + 1):
        side = math.isqrt(reach * reach - dy * dy)
        for y in range(max(0, -dy), min(len(rows), len(rows) - dy)):
            line = lines[y + dy]
            if line:
                for dx in range(-side, side + 1):
                    out[y] |= line << 8 * dx if dx >= 0 else line >> -8 * dx
    # What was moved out over a row's end is cut off
    return [(line & (1 << 8 * len(row)) - 1).to_bytes(len(row), "little") for line, row in zip(out, rows)]


class WallsTestCase(SmallMapTestCase):

    def setUp(self):
        global _app
        super().setUp()
        _app = _ensure_app()
        # The made-up fight is on a real map, which may have a boss's room
        # (positions_room) in place of its walls and its grey map
        patch = mock.patch("map_rooms.has_rooms", return_value=False)
        patch.start()
        self.addCleanup(patch.stop)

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

    def _wall_rows(self, canvas):
        """Where the canvas differs with its walls and without them: by
        more than the level or two of a gap's soft edge on the grid."""
        walls = canvas.walls()
        with_them = canvas.grab().toImage()
        canvas.set_walls(None)
        without = canvas.grab().toImage()
        canvas.set_walls(walls)
        return _apart(with_them, without)

    def _wall_pixels(self, canvas):
        return _marked(self._wall_rows(canvas))


class TestWithin(unittest.TestCase):

    def test_it_is_the_distance_between_pixels(self):
        """The same pixels as asking each one for its distance."""
        walls = {(0, 0), (7, 3), (8, 3), (23, 6), (19, 11), (3, 11)}
        rows = [bytes((x, y) in walls for x in range(24)) for y in range(12)]
        for reach in (0, 1, 2, 4):
            self.assertEqual(_marked(_within(rows, reach)),
                             {(x, y) for y in range(12) for x in range(24)
                              if any(math.hypot(x - a, y - b) <= reach for a, b in walls)})


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestApart(unittest.TestCase):

    def test_it_is_more_than_three_levels_of_any_one_colour(self):
        """The same pixels as asking each one for its levels."""
        from PySide6.QtGui import QColor, QImage
        one, two = QImage(9, 7, QImage.Format_RGB32), QImage(9, 7, QImage.Format_RGB32)
        colours = {}
        for x in range(9):
            for y in range(7):
                # Each colour's step in turn, from none to eight levels, up and down
                a = (100, 0, 250)
                b = tuple(level + (x if level < 200 else -x) * (y % 3 == k) for k, level in enumerate(a))
                colours[x, y] = (a, b) if y % 2 else (b, a)
                one.setPixelColor(x, y, QColor(*colours[x, y][0]))
                two.setPixelColor(x, y, QColor(*colours[x, y][1]))
        want = {at for at, (a, b) in colours.items() if any(abs(p - q) > 3 for p, q in zip(a, b))}
        self.assertEqual(len(want), 5 * 7)
        self.assertEqual(_marked(_apart(one, two)), want)
        self.assertEqual(_marked(_apart(one, one)), set())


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

    def _painted(self, canvas, sharp, paint):
        """What *paint* draws on the surface, at *sharp* of the screen's
        pixels to one of the canvas's: how much of *colour* each pixel has,
        a row each."""
        from PySide6.QtGui import QImage, QPainter
        image = QImage(canvas.size() * sharp, QImage.Format_RGB32)
        image.setDevicePixelRatio(sharp)
        image.fill(canvas.colours()["base"])
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        with mock.patch.object(canvas, "devicePixelRatioF", lambda: float(sharp)):
            paint(painter)
        painter.end()
        return self._rows(image)

    def _ink(self, rows, colour, base):
        """How many whole pixels of *colour* these rows hold, its soft
        edges by their share."""
        down, up = base.green(), colour.green()
        return sum((((v >> 8) & 255) - down) / (up - down) for row in rows for v in row)

    def test_the_line_in_both_themes_and_on_a_scaled_display(self):
        """2 px of the canvas wide, in its theme's strength."""
        from PySide6.QtGui import QColor, QPalette

        from gui.positions_walls import Walls, line_colour
        canvas = self._window(t=ON_ARENA).canvas
        x0, x1, _y0, _y1 = canvas.visible_box()
        wall = Walls((((x0 * 0.6 + x1 * 0.4, 0.0), (x0 * 0.6 + x1 * 0.4, 1.0)),))
        canvas.set_walls(wall)
        for dark, window, surface in ((False, "#f3f3f3", "#ffffff"), (True, "#202020", "#2d2d2d")):
            palette = QPalette()
            palette.setColor(QPalette.Window, QColor(window))
            palette.setColor(QPalette.Base, QColor(surface))
            canvas.setPalette(palette)
            self.assertEqual(canvas.dark(), dark)
            colours = canvas.colours()
            colour = line_colour(colours, dark)
            for sharp in (1, 2):
                # The surface alone, without the grid
                with mock.patch.object(canvas, "_paint_grid", lambda *_args: None):
                    rows = self._painted(canvas, sharp, lambda painter, colours=colours:
                                         canvas._paint_walls(painter, colours, canvas.transform(), [], []))
                self.assertIn(colour.rgb() & 0xffffff, {v & 0xffffff for v in rows[100]})
                self.assertAlmostEqual(self._ink(rows[100:101], colour, colours["base"]), 2 * sharp,
                                       delta=0.1)

    def test_a_trail_is_as_wide_on_a_scaled_display(self):
        """Walls and trails keep to each other: twice as long and twice as
        wide at two of the screen's pixels to one."""
        canvas = self._window(t=DEATH + 1500, unit=TANK).canvas
        colours = canvas.colours()
        one, two = (self._ink(self._painted(canvas, sharp, lambda painter:
                                            canvas._paint_trails(painter, colours)),
                              colours["ink"], colours["base"]) for sharp in (1, 2))
        self.assertGreater(one, 20)
        self.assertAlmostEqual(two / one, 4, delta=0.4)

    def test_a_wall_that_leaves_the_view_is_drawn_to_its_edge(self):
        """Zoomed in on the middle of one wall of the room."""
        canvas = self._window(t=ON_ARENA, unit=None).canvas
        canvas.zoom_by(3)
        scale, ox, _oy = canvas.transform()
        canvas.pan_by(canvas.width() * 0.2 - (ox + 0.36 * scale), 0)
        x0, x1, y0, y1 = canvas.visible_box()
        self.assertTrue(x0 < 0.36 < x1 < 0.64 and 0.36 < y0 < y1 < 0.64)
        rows = {y for _x, y in self._wall_pixels(canvas)}
        self.assertGreater(len(rows), canvas.height() * 0.8)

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
                walls = self._wall_rows(canvas)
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
                alphas = self._alpha(marks)
                self.assertEqual([len(row) for row in alphas], [len(row) for row in walls])
                close = {(x, y) for y, (row, near) in enumerate(zip(alphas, _within(walls, gap)))
                         if max(row) > 40 and any(near)
                         for x, (alpha, by) in enumerate(zip(row, near)) if alpha > 40 and by}
                self.assertEqual(close, set(), (pct, zoom, pan, look, t, unit))
                # And none is kept far off: a wall is seen close to each mark
                for item in singles:
                    reach = canvas.radius() * 1.8 + 18 * pct / 100
                    x, y = item.point.x(), item.point.y()
                    left, over = max(0, math.floor(x - reach)), math.ceil(x + reach) + 1
                    self.assertTrue(any(math.hypot(px - x, py - y) < reach
                                        for py in range(max(0, math.floor(y - reach)),
                                                        min(len(walls), math.ceil(y + reach) + 1))
                                        for px, wall in enumerate(walls[py][left:over], left) if wall),
                                    (pct, zoom, item.unit.key))
                window.close()
        self.assertIn("pile", seen)
        self.assertTrue(any(what[3] for what in seen if what != "pile"))          # one pinned
        self.assertGreaterEqual(len({what[:2] for what in seen if what != "pile"}), 6)

    def test_no_wall_touches_the_dot_of_a_box_that_moved_aside(self):
        """The dot is where its players stand."""
        from PySide6.QtCore import QRectF

        from gui.positions_canvas import BADGE_DOT_PX, MARK_PLAYER
        from gui.positions_walls import Walls
        window = self._window(t=ON_ARENA, unit=None)
        canvas, scene = window.canvas, window.scene()
        canvas.set_scene(scene._replace(units=[
            each._replace(state=each.state._replace(x=0.5, y=0.5)) for each in scene.units
            if each.mark == MARK_PLAYER]), window._names)
        centre = canvas.layout()[1][0].centre
        near = QRectF(centre.x() - 12, centre.y() - 12, 24, 24)
        canvas.trail_head_boxes = lambda: [near]   # a trail's end, say
        (pile,) = canvas.layout()[1]
        self.assertFalse(pile.rect.contains(pile.centre))
        canvas.set_walls(Walls(lattice(7 / canvas.transform()[0], canvas.visible_box())))
        walls = self._wall_pixels(canvas)
        off = min(math.hypot(x + 0.5 - centre.x(), y + 0.5 - centre.y()) for x, y in walls)
        self.assertGreater(off, BADGE_DOT_PX + 2)
        self.assertLess(off, BADGE_DOT_PX + 8)

    def _alpha(self, image):
        """The alpha of the image's pixels, a row of bytes each."""
        bits, each = bytes(image.constBits()), image.bytesPerLine()
        return [bits[y * each + 3:y * each + image.width() * 4:4] for y in range(image.height())]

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
        Show's Map off, and the pixels differ along the walls alone."""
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
                from gui.positions_tilt import Fit
                return Fit(AWAY)

            def usual_side(self, frame):
                return 0.2
        window._follow, window._places = Follow(), {}
        with mock.patch("gui.positions_window.drawn", wraps=pw.drawn) as asked:
            for _ in range(5):
                window._step(100)
                self.assertFalse(pw.drawn(self.walls()[ARENA], window.scene().box))
                self.assertIsNotNone(window.canvas.walls())
        self.assertEqual(asked.call_count, 1)
        # Rounded at every scale, which goes up and down as the view moves
        walls = window.canvas.walls()
        self.assertLess(window.canvas.transform()[0], pw.ROUNDED_FROM * 2)
        window.canvas.zoom_by(0.1)
        window.canvas.grab()
        self.assertIn("rounded", walls.__dict__)
        self.assertNotIn("plain", walls.__dict__)

    def test_show_s_map_turns_them_off_with_the_small_map(self):
        window = self._window(t=ON_ARENA)
        window.outline_action.trigger()
        self.assertIsNone(window.canvas.walls())
        self.assertEqual(self._wall_pixels(window.canvas), set())

    def test_a_paused_picture_is_painted_again_at_the_switch(self):
        from PySide6.QtCore import QEvent, QObject
        window = self._window(t=ON_ARENA)

        class Paints(QObject):
            count = 0

            def eventFilter(self, _watched, event):
                self.count += event.type() == QEvent.Paint
                return False
        paints = Paints()
        window.canvas.installEventFilter(paints)
        for _ in range(2):
            _app.processEvents()
            before = paints.count
            window.outline_action.trigger()
            _app.processEvents()
            self.assertGreater(paints.count, before)
        window.canvas.removeEventFilter(paints)

    def test_show_s_map_turns_them_on_again(self):
        window = self._window(t=ON_ARENA)
        window.outline_action.trigger()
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

    def test_the_reader_is_told_of_walls_in_view_alone(self):
        """Zoomed in between them there are none; dragged to one there is."""
        window = self._window(t=ON_ARENA)
        canvas = window.canvas
        canvas.zoom_by(8)
        self.assertEqual(self._wall_pixels(canvas), set())
        self.assertTrue(canvas.accessibleDescription().endswith("Map: Arena."))
        scale, ox, _oy = canvas.transform()
        canvas.pan_by(canvas.width() / 2 - (ox + 0.36 * scale), 0)
        self.assertNotEqual(self._wall_pixels(canvas), set())
        self.assertTrue(canvas.accessibleDescription().endswith("Map: Arena, its walls drawn."))

    def test_in_view(self):
        from gui.positions_tilt import Projection
        from gui.positions_walls import Walls
        view = Projection(1000.0, -400.0, -400.0)       # 0.4 to 0.6 each way on a canvas of 200 px
        for wall, seen in ((((0.0, 0.5), (1.0, 0.5)), True),    # through it, its ends outside
                           (((0.3, 0.45), (0.45, 0.3)), False),   # past a corner
                           (((0.35, 0.5), (0.5, 0.35)), True),    # across that corner
                           (((0.45, 0.45), (0.46, 0.46)), True),  # inside
                           (((0.7, 0.0), (0.7, 1.0)), False),
                           (((0.5, 0.5), (0.5, 0.5)), True)):
            self.assertEqual(Walls((wall,)).in_view(view, 200, 200), seen, wall)
        self.assertFalse(Walls((((0.0, 0.5), (1.0, 0.5)),)).in_view(None, 200, 200))

    def test_in_view_is_what_the_canvas_shows_of_a_wall_in_both_views(self):
        """Against the wall walked in small steps through the projection."""
        import random
        from itertools import pairwise

        from gui.positions_tilt import Projection
        from gui.positions_walls import Walls
        rng, wide, high, told = random.Random(418), 300, 200, {}
        for tilted in (False, True):
            view = Projection(700.0, -210.0, -260.0, tilted)
            for _ in range(400):
                wall = tuple((rng.uniform(0.0, 1.4), rng.uniform(0.0, 1.4)) for _point in range(rng.choice((2, 3))))
                inside = near = False
                for (ax, ay), (bx, by) in pairwise(wall):
                    for k in range(501):
                        x, y = view.point(ax + (bx - ax) * k / 500, ay + (by - ay) * k / 500)
                        inside |= 0 <= x <= wide and 0 <= y <= high
                        near |= -2 <= x <= wide + 2 and -2 <= y <= high + 2
                seen = Walls((wall,)).in_view(view, wide, high)
                self.assertTrue(seen or not inside, (tilted, wall))
                self.assertTrue(near or not seen, (tilted, wall))
                told[tilted, seen] = told.get((tilted, seen), 0) + 1
        self.assertEqual(len(told), 4)
        self.assertGreater(min(told.values()), 60)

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
