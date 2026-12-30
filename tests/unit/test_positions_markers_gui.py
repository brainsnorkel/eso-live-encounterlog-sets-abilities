#!/usr/bin/env python3
"""The raid addons' markers as the positions canvas paints them
(gui.positions_markers), offscreen: each shape where the world puts it, from
above and in the isometric view, to the world's scale and no smaller than can
be read; what lies and what stands; the lines; what is painted over what; the
pictures of a made-up AddOns folder; Hide names; markers of nonsense; that the
canvas is what it was without markers; and what is kept between repaints.

Everything is read off the pixels of a grab, or off plain functions that
record a call: a mock round a paint method would end the run. The world, the
markers, the names and the pictures are made up (test_positions_markers)."""

import hashlib
import math
import os
import random
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dds_files import header, plain

import addon_markers as am
import map_world
from addon_markers import Marker
from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_positions_markers import (
    BLUE,
    LOWER,
    MAP,
    RED,
    UPPER,
    ZONE,
    icon,
    line,
    made_world,
)

WHOLE = (0.0, 1.0, 0.0, 1.0)
# (dark, the window, the paper), as the app's two themes and a black one
THEMES = ((False, "#f3f3f3", "#ffffff"), (True, "#1e1e1e", "#2d2d2d"), (True, "#000000", "#000000"))
GREEN, WHITE = (0, 200, 0, 255), (255, 255, 255, 255)
AMBER = (240, 180, 40, 255)     # light enough to have the dark edge, which is seen on white paper
C = math.sqrt(0.5)

# Places of each shape's square, one wide round its middle with y down, that
# are inside the shape and outside it
INSIDE = {am.CIRCLE: ((0.0, 0.0), (0.3, 0.3)), am.RING: ((0.455, 0.0), (0.0, -0.455)),
          am.HEXAGON: ((0.0, 0.0), (0.4, 0.0)), am.SQUARE: ((0.0, 0.0), (0.4, 0.4)),
          am.DIAMOND: ((0.0, 0.0), (0.2, 0.2)), am.OCTAGON: ((0.0, 0.0), (0.42, 0.0)),
          am.CHEVRON: ((0.0, 0.3), (0.4, -0.2)), am.ARROW: ((0.0, -0.3), (0.0, 0.3)),
          am.PICTURE: ((0.0, 0.0), (0.4, 0.0))}
OUTSIDE = {am.CIRCLE: ((0.45, 0.45),), am.RING: ((0.0, 0.0), (0.2, 0.2), (0.45, 0.45)),
           am.HEXAGON: ((0.0, 0.48), (0.45, 0.45)), am.SQUARE: ((0.5, 0.5),),
           am.DIAMOND: ((0.3, 0.3),), am.OCTAGON: ((0.4, 0.4),),
           am.CHEVRON: ((0.0, -0.2), (0.4, 0.3)), am.ARROW: ((0.3, -0.3), (0.35, 0.3)),
           am.PICTURE: ((0.45, 0.45),)}


def player(number, x, y):
    from fight_reread import State
    from gui.positions_canvas import ALIVE, DRAWN, MARK_PLAYER, UnitAt
    return UnitAt(str(number), str(number), MARK_PLAYER, number, "D", f"@p{number}",
                  State(0, x, y, 0.0, 100, 100, 0, 0, 0, 0, 0, 0, 0, 0), 0, DRAWN, ALIVE)


def in_theme(widget, window, base):
    from PySide6.QtGui import QColor, QPalette
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(window))
    palette.setColor(QPalette.Base, QColor(base))
    widget.setPalette(palette)


def grab(canvas):
    from PySide6.QtGui import QImage
    return canvas.grab().toImage().convertToFormat(QImage.Format_RGB32)


def rows_of(image) -> list:
    width, bits = image.width(), memoryview(image.constBits()).cast("I")
    each = image.bytesPerLine() // 4
    return [bits[y * each:y * each + width].tolist() for y in range(image.height())]


def changed(one, two) -> list:
    """The (x, y) of each pixel that two pictures of one size do not share."""
    return [(x, y) for y, (a, b) in enumerate(zip(rows_of(one), rows_of(two), strict=True))
            for x, (p, q) in enumerate(zip(a, b, strict=True)) if p != q]


def box_of(points) -> tuple:
    """(left, top, right, bottom) of the pixels, the last two past them."""
    xs, ys = [x for x, _y in points], [y for _x, y in points]
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def rgb(image, x, y) -> tuple:
    colour = image.pixelColor(math.floor(x), math.floor(y))
    return colour.red(), colour.green(), colour.blue()


def digest(image) -> str:
    return hashlib.sha256(bytes(image.constBits())).hexdigest()


def apart(one, two) -> int:
    """How far two pictures of one size are apart at most, in levels of a
    channel."""
    assert one.size() == two.size()
    a, b = (bytes(image.constBits()) for image in (one, two))
    return max((abs(x - y) for x, y in zip(a, b, strict=True)), default=0)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class MarkersTestCase(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from gui import positions_markers
        self.pm = positions_markers
        made_world(self)
        self.pm.forget()
        self.addCleanup(self.pm.forget)

    def _canvas(self, units=(), box=WHOLE, size=(600, 400), tilted=False, theme=THEMES[0], names=None):
        from gui.positions_canvas import PositionsCanvas, Scene
        canvas = PositionsCanvas()
        self.addCleanup(canvas.deleteLater)
        canvas.resize(*size)
        in_theme(canvas, theme[1], theme[2])
        canvas.set_scene(Scene(0, 0, "Map", box, tuple(units), (), None), names)
        canvas.set_isometric(tilted)
        return canvas

    def _shown(self, markers, chart=MAP, addons=None, source=am.ELMS):
        return self.pm.Layer({source: list(markers)}, ZONE, addons).on_map(chart)

    def _drawn(self, canvas, markers, **more):
        """(the canvas's picture with the markers, its picture without, the
        Shown), with no error met on the way."""
        canvas.set_markers(None)
        bare = grab(canvas)
        shown = self._shown(markers, **more)
        canvas.set_markers(shown)
        image = grab(canvas)
        self.assertIsNone(shown.fault)
        return image, bare, shown

    def _side(self, canvas, share):
        """A share of the map's side in the canvas's pixels."""
        return share * canvas.projection().scale

    def assertBox(self, found, wanted, slack=2.0):
        for name, one, other in zip(("left", "top", "right", "bottom"), found, wanted, strict=True):
            self.assertAlmostEqual(one, other, delta=slack, msg=f"{name}: {found} for {wanted}")

    def assertColour(self, found, wanted, slack=2):
        self.assertTrue(all(abs(a - b) <= slack for a, b in zip(found, wanted[:3], strict=True)),
                        f"{found} for {wanted[:3]}")


def lying(ux, uy):
    """A place of a shape's square as it lies on the tilted ground."""
    return C * (ux - uy), C / 2 * (ux + uy)


# ------------------------------------------- each shape, where it should be --

class TestEachShape(MarkersTestCase):
    """A marker of 30 m at (0.4, 0.6) of a map of 100 m."""
    AT, SIZE = (0.4, 0.6), 3000.0

    def _outline_box(self, shape, to_screen):
        """The box of a shape's outline through *to_screen*, with its edge."""
        from PySide6.QtGui import QTransform
        fine = 1000.0       # a curve is made straight to a fraction of one unit: of a thousandth, then
        polygon = QTransform.fromScale(fine, fine).map(self.pm.outline(shape)).toFillPolygon()
        points = [to_screen(polygon.at(n).x() / fine, polygon.at(n).y() / fine) for n in range(polygon.count())]
        xs, ys = [x for x, _y in points], [y for _x, y in points]
        edge = self.pm.EDGE_PX
        return min(xs) - edge, min(ys) - edge, max(xs) + edge, max(ys) + edge

    def _check(self, shape, tilted, flat):
        canvas = self._canvas(tilted=tilted)
        marker = icon(*self.AT, shape, AMBER, size=self.SIZE, flat=flat)
        image, bare, _shown = self._drawn(canvas, [marker])
        px, py = canvas.projection().point(*self.AT)
        side = self._side(canvas, 0.3)
        self.assertLess(side * 1.5, self.pm.SPRITE_MOST)        # kept as a picture
        if tilted and flat:
            def to_screen(ux, uy):
                dx, dy = lying(ux, uy)
                return px + dx * side, py + dy * side
        elif tilted:
            def to_screen(ux, uy):          # upright, its foot on its place
                return px + ux * side, py - side / 2 + uy * side
        else:
            def to_screen(ux, uy):          # from above, its middle on its place
                return px + ux * side, py + uy * side
        self.assertBox(box_of(changed(image, bare)), self._outline_box(shape, to_screen))
        for spot in INSIDE[shape]:
            self.assertColour(rgb(image, *to_screen(*spot)), AMBER)
        for spot in OUTSIDE[shape]:
            at = to_screen(*spot)
            self.assertEqual(rgb(image, *at), rgb(bare, *at), (shape, spot))

    def test_every_shape_has_its_places(self):
        self.assertEqual(set(INSIDE) | {am.NONE}, set(am.SHAPES))
        self.assertEqual(set(OUTSIDE), set(INSIDE))

    def test_from_above_standing(self):
        for shape in INSIDE:
            with self.subTest(shape=shape):
                self._check(shape, tilted=False, flat=False)

    def test_from_above_lying(self):
        for shape in INSIDE:
            with self.subTest(shape=shape):
                self._check(shape, tilted=False, flat=True)

    def test_tilted_standing(self):
        for shape in INSIDE:
            if shape == am.RING:        # a ring lies (TestRing)
                continue
            with self.subTest(shape=shape):
                self._check(shape, tilted=True, flat=False)

    def test_tilted_lying(self):
        for shape in INSIDE:
            with self.subTest(shape=shape):
                self._check(shape, tilted=True, flat=True)

    def test_a_text_alone(self):
        """NONE is its text and nothing else: ink round its place from
        above, over its place when it stands in the isometric view, in the
        marker's colour with the edge of that colour."""
        for tilted in (False, True):
            with self.subTest(tilted=tilted):
                canvas = self._canvas(tilted=tilted)
                image, bare, _shown = self._drawn(canvas, [icon(*self.AT, am.NONE, WHITE, "8", size=self.SIZE)])
                px, py = canvas.projection().point(*self.AT)
                side = self._side(canvas, 0.3)
                left, top, right, bottom = box_of(changed(image, bare))
                middle = py - side / 2 if tilted else py
                self.assertAlmostEqual((left + right) / 2, px, delta=2.0)
                self.assertGreater(bottom - top, side * 0.3)            # letters as large as the marker
                self.assertGreaterEqual(top, middle - side * 0.75)
                self.assertLessEqual(bottom, middle + side * 0.75)
                seen = {rgb(image, x, y) for x, y in changed(image, bare)}
                self.assertIn((255, 255, 255), seen)
                self.assertLess(min(map(self.pm.luminance, seen)), 0.03)        # the dark edge round it

    def test_a_text_on_a_shape(self):
        """In the ink that reads on the shape's colour, inside the shape."""
        for rgba, ink in ((RED, (255, 255, 255)), ((250, 240, 120, 255), (26, 26, 26))):
            with self.subTest(rgba=rgba):
                canvas = self._canvas()
                plain_one, _bare, _shown = self._drawn(canvas, [icon(*self.AT, am.SQUARE, rgba, size=self.SIZE)])
                written, _bare, _shown = self._drawn(canvas, [icon(*self.AT, am.SQUARE, rgba, "MT", size=self.SIZE)])
                letters = changed(written, plain_one)
                self.assertGreater(len(letters), 40)
                px, py = canvas.projection().point(*self.AT)
                half = self._side(canvas, 0.3) * 0.46
                left, top, right, bottom = box_of(letters)
                self.assertTrue(px - half <= left and right <= px + half and py - half <= top and bottom <= py + half)
                self.assertIn(ink, {rgb(written, x, y) for x, y in letters})

    def test_a_text_that_does_not_fit_its_shape_is_made_smaller(self):
        canvas = self._canvas()
        px, py = canvas.projection().point(*self.AT)
        half = self._side(canvas, 0.3) / 2
        for text in ("Group 1", "one\ntwo\nthree", "WWWWWW"):
            with self.subTest(text=text):
                bald, _bare, _shown = self._drawn(canvas, [icon(*self.AT, am.CIRCLE, RED, size=self.SIZE)])
                written, _bare, _shown = self._drawn(canvas, [icon(*self.AT, am.CIRCLE, RED, text, size=self.SIZE)])
                left, top, right, bottom = box_of(changed(written, bald))
                self.assertTrue(px - half <= left and right <= px + half, (left, right))
                self.assertTrue(py - half <= top and bottom <= py + half, (top, bottom))
                family = canvas.font().family()
                self.assertLess(self.pm.text_px(am.CIRCLE, text, 2 * half, 1.0, family),
                                self.pm.text_px(am.CIRCLE, "W", 2 * half, 1.0, family))

    def test_but_never_smaller_than_can_be_read(self):
        """A text too long for its shape at the least font is over the
        shape's sides, in that font, with its middle on the shape's."""
        canvas = self._canvas()
        px, py = canvas.projection().point(*self.AT)
        text = "W" * 24
        family = canvas.font().family()
        self.assertEqual(self.pm.text_px(am.CIRCLE, text, 40.0, 1.0, family), self.pm.TEXT_LEAST_PX)
        self.assertEqual(self.pm.text_px(am.CIRCLE, text, 40.0, 1.5, family), 1.5 * self.pm.TEXT_LEAST_PX)
        bald, _bare, _shown = self._drawn(canvas, [icon(*self.AT, am.CIRCLE, RED, size=1000.0)])
        written, bare, _shown = self._drawn(canvas, [icon(*self.AT, am.CIRCLE, RED, text, size=1000.0)])
        left, top, right, bottom = box_of(changed(written, bald))
        self.assertAlmostEqual((left + right) / 2, px, delta=2.0)
        self.assertAlmostEqual((top + bottom) / 2, py, delta=4.0)
        self.assertLessEqual(bottom - top, 2 * self.pm.TEXT_LEAST_PX)
        self.assertGreaterEqual(bottom - top, 6)
        self.assertGreater(right - left, self._side(canvas, 0.1))
        self.assertEqual(digest(bare), digest(grab(self._canvas())))


class TestTurned(MarkersTestCase):
    """A marker that lies is turned on the ground as its addon has it:
    against the clock as seen from above, 0 the way its shape is drawn, a
    chevron's point to the south."""
    AT = (0.45, 0.5)
    TURNS = (0.0, 30.0, 90.0, 180.0, 239.0, 270.0)

    def _on_screen(self, canvas, size, turn):
        """Where a place of the shape's square (one wide, y down) is on the
        canvas: turned on the map, then through the view as any place is."""
        cos, sin = math.cos(math.radians(turn)), math.sin(math.radians(turn))

        def to_screen(ux, uy):
            east, south = ux * cos + uy * sin, uy * cos - ux * sin
            return canvas.projection().point(self.AT[0] + east * size / 10_000, self.AT[1] + south * size / 10_000)
        return to_screen

    def _check(self, image, bare, shape, rgba, to_screen, turn):
        for spot in INSIDE[shape]:
            self.assertColour(rgb(image, *to_screen(*spot)), rgba)
        for spot in OUTSIDE[shape]:
            at = to_screen(*spot)
            self.assertEqual(rgb(image, *at), rgb(bare, *at), (shape, turn, spot))

    def test_a_chevron_points_the_way_its_addon_turned_it(self):
        for tilted in (False, True):
            for turn, way in ((0.0, (0, 1)), (90.0, (1, 0)), (180.0, (0, -1)), (270.0, (-1, 0))):
                with self.subTest(tilted=tilted, turn=turn):
                    canvas = self._canvas(tilted=tilted)
                    image, bare, _shown = self._drawn(
                        canvas, [icon(*self.AT, am.CHEVRON, AMBER, size=3000.0, flat=True, turn=turn)])
                    self._check(image, bare, am.CHEVRON, AMBER, self._on_screen(canvas, 3000.0, turn), turn)
                    # Its point: to the south at 0, the east at 90, the north at 180, the west at 270
                    tip = [0.3 * step * 3000.0 / 10_000 for step in way]
                    at = canvas.projection().point(self.AT[0] + tip[0], self.AT[1] + tip[1])
                    self.assertColour(rgb(image, *at), AMBER)
                    behind = canvas.projection().point(self.AT[0] - tip[0], self.AT[1] - tip[1])
                    self.assertEqual(rgb(image, *behind), rgb(bare, *behind))

    def test_every_shape_at_every_turn(self):
        for tilted in (False, True):
            canvas = self._canvas(tilted=tilted)
            for shape in INSIDE:
                for turn in self.TURNS:
                    with self.subTest(shape=shape, turn=turn, tilted=tilted):
                        marker = icon(*self.AT, shape, AMBER, size=3000.0, flat=True, turn=turn)
                        image, bare, _shown = self._drawn(canvas, [marker])
                        self._check(image, bare, shape, AMBER, self._on_screen(canvas, 3000.0, turn), turn)

    def test_a_large_shape_too_whole_and_see_through_at_each_repaint(self):
        """Wider than SPRITE_MOST a shape is a path, and a see-through one's
        edge a path of its own; at the second repaint both are a picture."""
        for tilted in (False, True):
            canvas = self._canvas(tilted=tilted, size=(900, 700))
            for turn in (90.0, 239.0):
                for alpha in (255, 128):
                    with self.subTest(tilted=tilted, turn=turn, alpha=alpha):
                        rgba = (*AMBER[:3], alpha)
                        shown = self._shown([icon(*self.AT, am.CHEVRON, rgba, size=6000.0, flat=True, turn=turn)])
                        canvas.set_markers(None)
                        bare = grab(canvas)
                        self.assertGreater(self._side(canvas, 0.6), self.pm.SPRITE_MOST)
                        canvas.set_markers(shown)
                        to_screen = self._on_screen(canvas, 6000.0, turn)
                        for _repaint in range(2):
                            image = grab(canvas)
                            for spot in INSIDE[am.CHEVRON]:
                                at = to_screen(*spot)
                                under = rgb(bare, *at)
                                share = alpha / 255
                                self.assertColour(rgb(image, *at), [round(a * share + b * (1 - share)) for a, b in
                                                                    zip(AMBER[:3], under)], slack=3)
                            for spot in OUTSIDE[am.CHEVRON]:
                                at = to_screen(*spot)
                                self.assertEqual(rgb(image, *at), rgb(bare, *at))
                            # Its edge is round the turned shape too, and nowhere else
                            box = box_of(changed(image, bare))
                            ends = [to_screen(*corner) for corner in
                                    ((-0.5, -0.45), (0.0, 0.05), (0.5, -0.45), (0.5, -0.05), (0.0, 0.5), (-0.5, -0.05))]
                            xs, ys = [x for x, _y in ends], [y for _x, y in ends]
                            self.assertBox(box, (min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1), slack=3.0)

    def test_two_of_one_shape_turned_two_ways_are_two_looks(self):
        """Kept apart (sprite's key), and one look kept of the same turn."""
        canvas = self._canvas()
        markers = [icon(0.2, 0.5, am.CHEVRON, AMBER, size=1500.0, flat=True, turn=0.0),
                   icon(0.5, 0.5, am.CHEVRON, AMBER, size=1500.0, flat=True, turn=180.0),
                   icon(0.8, 0.5, am.CHEVRON, AMBER, size=1500.0, flat=True, turn=540.0)]
        image, bare, _shown = self._drawn(canvas, markers)
        self.assertEqual(len(self.pm._sprites), 2)
        for (x, y), point in (((0.2, 0.5), 1), ((0.5, 0.5), -1), ((0.8, 0.5), -1)):
            tip = canvas.projection().point(x, y + point * 0.3 * 0.15)
            behind = canvas.projection().point(x, y - point * 0.3 * 0.15)
            self.assertColour(rgb(image, *tip), AMBER)
            self.assertEqual(rgb(image, *behind), rgb(bare, *behind))

    def test_its_text_stays_upright(self):
        """A square turned a quarter is the same square, so with the text
        turned as well the two pictures would not be the same."""
        for tilted in (False, True):
            for size in (3000.0, 9000.0):       # a kept picture, and a path with its text over it
                with self.subTest(tilted=tilted, size=size):
                    canvas = self._canvas(tilted=tilted)
                    images = [self._drawn(canvas, [icon(*self.AT, am.SQUARE, RED, "F", size=size, flat=True, turn=turn)])[0]
                              for turn in (0.0, 90.0)]
                    self.assertLessEqual(apart(*images), 40)        # a corner's pixel, by rounding
                    self.assertLess(len(changed(*images)), 30)
                    no_text = self._drawn(canvas, [icon(*self.AT, am.SQUARE, RED, "", size=size, flat=True)])[0]
                    self.assertGreater(len(changed(images[0], no_text)), 60)

    def test_where_no_turn_shows_none_is_kept(self):
        for marker, turn in ((icon(0.5, 0.5, am.CHEVRON, flat=True, turn=45.0), 45.0),
                             (icon(0.5, 0.5, am.CHEVRON, turn=45.0), 0.0),              # one that stands
                             (icon(0.5, 0.5, am.CIRCLE, flat=True, turn=45.0), 0.0),
                             (icon(0.5, 0.5, am.RING, flat=True, turn=45.0), 0.0),
                             (icon(0.5, 0.5, am.NONE, text="1", flat=True, turn=45.0), 0.0),
                             (icon(0.5, 0.5, am.CIRCLE, flat=True, turn=45.0, picture="a/b.dds"), 45.0),
                             (icon(0.5, 0.5, am.NONE, flat=True, turn=45.0, picture="a/b.dds"), 45.0),
                             (icon(0.5, 0.5, am.CHEVRON, flat=True, turn=-90), 270.0),
                             (icon(0.5, 0.5, am.CHEVRON, flat=True, turn=math.nan), 0.0),
                             (icon(0.5, 0.5, am.CHEVRON, flat=True, turn=math.inf), 0.0),
                             (icon(0.5, 0.5, am.CHEVRON, flat=True, turn=None), 0.0),
                             (icon(0.5, 0.5, am.CHEVRON, flat=True, turn="45"), 0.0)):
            self.assertEqual(self._shown([marker]).spots[0].turn, turn, marker)


# ---------------------------------------------------------------- the ring --

class TestRing(MarkersTestCase):
    """A ring of 30 m round (0.5, 0.5) of a map of 100 m, and two players
    who stand on it, 30 m apart."""

    def _ring(self, tilted, ends):
        canvas = self._canvas([player(1, *ends[0]), player(2, *ends[1])], tilted=tilted)
        first, second = (item.point for item in canvas.placed())
        canvas.set_scene(canvas.scene()._replace(units=()))     # their marks would cover its ends
        image, bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.RING, AMBER, size=3000.0)])
        return canvas, box_of(changed(image, bare)), first, second

    def test_from_above_it_is_a_circle_to_the_world_s_scale(self):
        canvas, (left, top, right, bottom), west, east = self._ring(False, ((0.35, 0.5), (0.65, 0.5)))
        edge = self.pm.EDGE_PX
        self.assertAlmostEqual(left, west.x() - edge, delta=1.5)
        self.assertAlmostEqual(right, east.x() + edge, delta=1.5)
        across = east.x() - west.x()
        self.assertAlmostEqual(across, self._side(canvas, 0.3), places=6)
        self.assertAlmostEqual(right - left, across + 2 * edge, delta=2.0)
        self.assertAlmostEqual(bottom - top, across + 2 * edge, delta=2.0)
        self.assertAlmostEqual((top + bottom) / 2, west.y(), delta=1.5)

    def test_tilted_it_is_an_ellipse_twice_as_wide_as_high(self):
        # The two ends of the ring that are furthest apart on the screen: south-west and north-east
        reach = 0.15 * C
        canvas, (left, top, right, bottom), west, east = self._ring(
            True, ((0.5 - reach, 0.5 + reach), (0.5 + reach, 0.5 - reach)))
        edge = self.pm.EDGE_PX
        self.assertAlmostEqual(west.y(), east.y(), places=6)
        self.assertAlmostEqual(left, west.x() - edge, delta=1.5)
        self.assertAlmostEqual(right, east.x() + edge, delta=1.5)
        across = east.x() - west.x()
        self.assertAlmostEqual(across, self._side(canvas, 0.3), places=6)
        self.assertAlmostEqual(bottom - top, across / 2 + 2 * edge, delta=2.0)
        self.assertAlmostEqual((top + bottom) / 2, west.y(), delta=1.5)

    def test_a_ring_lies_whether_its_marker_says_so_or_not(self):
        canvas = self._canvas(tilted=True)
        said, bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.RING, BLUE, size=3000.0, flat=True)])
        unsaid, _bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.RING, BLUE, size=3000.0, flat=False)])
        self.assertNotEqual(digest(said), digest(bare))
        self.assertEqual(digest(said), digest(unsaid))


class TestStandsOrLies(MarkersTestCase):

    def test_a_standing_icon_is_upright_on_its_place_and_centred_from_above(self):
        for at in ((0.3, 0.4), (0.62, 0.71)):
            flat, tilted = self._canvas(), self._canvas(tilted=True)
            marker = icon(*at, am.DIAMOND, AMBER, size=2000.0)
            for canvas in (flat, tilted):
                image, bare, _shown = self._drawn(canvas, [marker])
                px, py = canvas.projection().point(*at)
                side = self._side(canvas, 0.2)
                left, top, right, bottom = box_of(changed(image, bare))
                # As wide and as high as from above: it is not squeezed with the ground
                self.assertAlmostEqual(right - left, side + 2, delta=2.0)
                self.assertAlmostEqual(bottom - top, side + 2, delta=2.0)
                self.assertAlmostEqual((left + right) / 2, px, delta=1.5)
                if canvas is tilted:
                    self.assertAlmostEqual(bottom, py + 1, delta=1.5)       # its foot on its place
                else:
                    self.assertAlmostEqual((top + bottom) / 2, py, delta=1.5)

    def test_a_lying_icon_is_squeezed_with_the_ground(self):
        canvas = self._canvas(tilted=True)
        image, bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.CIRCLE, AMBER, size=2000.0, flat=True)])
        px, py = canvas.projection().point(0.5, 0.5)
        side = self._side(canvas, 0.2)
        self.assertBox(box_of(changed(image, bare)),
                       (px - side / 2 - 1, py - side / 4 - 1, px + side / 2 + 1, py + side / 4 + 1))

    def test_the_nearer_of_two_that_stand_is_painted_last(self):
        """Tilted, whatever their order in the addon's file."""
        far, near = icon(0.5, 0.5, am.SQUARE, RED, size=3000.0), icon(0.53, 0.53, am.SQUARE, BLUE, size=3000.0)
        for markers in ((far, near), (near, far)):
            with self.subTest(first=markers[0].rgba):
                canvas = self._canvas(tilted=True)
                image, _bare, shown = self._drawn(canvas, markers)
                side = self._side(canvas, 0.3)
                for at in ((0.5, 0.5), (0.53, 0.53)):
                    px, py = canvas.projection().point(*at)
                    self.assertColour(rgb(image, px, py - side / 2), BLUE)
                self.assertEqual([spot.rgba for spot in shown._far_to_near], [RED, BLUE])

    def test_far_to_near_is_down_the_screen(self):
        """Many of them: each is painted after every one that stands higher
        on the tilted screen."""
        places = [(0.15 + 0.04 * (n * 7 % 18), 0.15 + 0.035 * (n * 5 % 18)) for n in range(18)]
        canvas = self._canvas(tilted=True)
        shown = self._shown([icon(x, y, am.SQUARE, (10 * n, 0, 0, 255), size=500.0) for n, (x, y) in enumerate(places)])
        view = canvas.projection()
        down = [view.point(spot.x, spot.y)[1] for spot in shown._far_to_near]
        self.assertEqual(down, sorted(down))
        self.assertEqual(len(set(down)), len(down))
        canvas.set_markers(shown)
        grab(canvas)
        items = shown.listed(view, canvas.width(), canvas.height(), 1.0, canvas.font())
        tops = [item[1].y() + item[2].height() for item in items]     # each picture's foot
        self.assertEqual(tops, sorted(tops))

    def test_from_above_they_are_painted_in_their_order(self):
        far, near = icon(0.5, 0.5, am.SQUARE, RED, size=3000.0), icon(0.53, 0.53, am.SQUARE, BLUE, size=3000.0)
        for markers, top in (((far, near), BLUE), ((near, far), RED)):
            canvas = self._canvas()
            image, _bare, _shown = self._drawn(canvas, markers)
            self.assertColour(rgb(image, *canvas.projection().point(0.515, 0.515)), top)

    def test_what_stands_is_over_what_lies_and_both_are_over_the_lines(self):
        for tilted in (False, True):
            with self.subTest(tilted=tilted):
                canvas = self._canvas(tilted=tilted)
                bare = grab(canvas)
                shown = self.pm.Layer({am.ELMS: [icon(0.5, 0.5, am.SQUARE, RED, size=600.0)],
                                       am.M0R: [icon(0.5, 0.5, am.CIRCLE, GREEN, size=4000.0, flat=True)],
                                       am.BREADCRUMBS: [line((0.2, 0.2), (0.8, 0.8), BLUE, width=600.0)]},
                                      ZONE).on_map(MAP)
                canvas.set_markers(shown)
                image = grab(canvas)
                view = canvas.projection()
                px, py = view.point(0.5, 0.5)
                self.assertColour(rgb(image, px, py - (self._side(canvas, 0.06) / 2 if tilted else 0)), RED)
                self.assertColour(rgb(image, *view.point(0.6, 0.6)), GREEN)       # on the line, in the disc
                self.assertColour(rgb(image, *view.point(0.25, 0.25)), BLUE)      # on the line, past the disc
                self.assertNotEqual(rgb(bare, *view.point(0.25, 0.25)), rgb(image, *view.point(0.25, 0.25)))


# -------------------------------------------------------------- how large --

class TestHowLarge(MarkersTestCase):

    def _box(self, marker, canvas=None):
        canvas = canvas or self._canvas()
        image, bare, _shown = self._drawn(canvas, [marker])
        left, top, right, bottom = box_of(changed(image, bare))
        return right - left, bottom - top

    def test_to_the_world_s_scale(self):
        """A circle of 20 m on a map of 100 m is a fifth of the map's side,
        at the fit and zoomed."""
        for zoom in (1.0, 2.0, 0.5):
            with self.subTest(zoom=zoom):
                canvas = self._canvas()
                canvas.zoom_by(zoom)
                wide, high = self._box(icon(0.5, 0.5, am.CIRCLE, AMBER, size=2000.0), canvas)
                side = self._side(canvas, 0.2)
                self.assertAlmostEqual(side, 0.2 * canvas.transform()[0])
                self.assertAlmostEqual(wide, side + 2, delta=2.0)
                self.assertAlmostEqual(high, side + 2, delta=2.0)

    def test_an_icon_that_stands_is_never_smaller_than_a_player_s_body(self):
        from gui.positions_canvas import RADIUS_PX
        least = 2 * RADIUS_PX + 2 * self.pm.EDGE_PX
        for size in (1.0, 0, math.nan, 30.0):
            with self.subTest(size=size):
                wide, high = self._box(icon(0.5, 0.5, am.CIRCLE, AMBER, size=size))
                self.assertAlmostEqual(wide, least, delta=1.0)
                self.assertAlmostEqual(high, least, delta=1.0)
        # A map of 100 m is 360 px or so here: 5 m is over the least, and is its own size
        canvas = self._canvas()
        wide, _high = self._box(icon(0.5, 0.5, am.CIRCLE, AMBER, size=500.0), canvas)
        self.assertAlmostEqual(wide, self._side(canvas, 0.05) + 2, delta=1.5)
        self.assertGreater(wide, least + 1)

    def test_the_least_grows_with_the_text_size(self):
        with mock.patch.object(self.pm, "text_scale", lambda: 1.5):
            wide, high = self._box(icon(0.5, 0.5, am.CIRCLE, AMBER, size=1.0))
        self.assertAlmostEqual(wide, 1.5 * (self.pm.LEAST_PX + 2 * self.pm.EDGE_PX), delta=1.5)
        self.assertAlmostEqual(high, wide, delta=1.0)

    def test_a_digit_alone_is_never_too_small_to_read(self):
        """Its font is the size of the marker, a body's width at least: the
        ink is as high as a digit of that font, in both views."""
        for tilted in (False, True):
            canvas = self._canvas(tilted=tilted)
            _wide, high = self._box(icon(0.5, 0.5, am.NONE, WHITE, "7", size=1.0), canvas)
            self.assertGreaterEqual(high, 9)
            self.assertLessEqual(high, self.pm.LEAST_PX + 6)
        self.assertEqual(self.pm.text_px(am.NONE, "7", float(self.pm.LEAST_PX), 1.0, "any"), self.pm.LEAST_PX)
        self.assertGreaterEqual(self.pm.text_px(am.CIRCLE, "12", 16.0, 1.0, "any"), self.pm.TEXT_LEAST_PX)
        self.assertGreaterEqual(self.pm.text_px(am.CIRCLE, "12", 16.0, 2.0, "any"), 2 * self.pm.TEXT_LEAST_PX)

    def test_an_icon_that_lies_and_says_nothing_is_a_dot_at_least(self):
        wide, high = self._box(icon(0.5, 0.5, am.CIRCLE, AMBER, size=1.0, flat=True))
        dot = self.pm.DOT_PX + 2 * self.pm.EDGE_PX
        self.assertAlmostEqual(wide, dot, delta=1.0)
        self.assertAlmostEqual(high, dot, delta=1.0)
        # With a text it is to be read, and is as large as one that stands
        wide, _high = self._box(icon(0.5, 0.5, am.CIRCLE, AMBER, "A", size=1.0, flat=True))
        self.assertAlmostEqual(wide, self.pm.LEAST_PX + 2 * self.pm.EDGE_PX, delta=1.0)

    def test_a_small_ring_keeps_its_hole(self):
        canvas = self._canvas()
        image, bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.RING, RED, size=1600.0)])
        px, py = canvas.projection().point(0.5, 0.5)
        self.assertEqual(rgb(image, px, py), rgb(bare, px, py))
        self.assertColour(rgb(image, px + self._side(canvas, 0.16) * 0.455, py), RED)


# -------------------------------------------------------------- the lines --

class TestLines(MarkersTestCase):

    def _across(self, image, bare, at, way, body, reach=40):
        """How many pixels of a line's own colour a cut through *at* meets,
        going *way* ('x' or 'y'), each soft pixel by its share: the line's
        width there."""
        x, y = math.floor(at[0]), math.floor(at[1])
        total = 0.0
        for step in range(-reach, reach + 1):
            spot = (x + step, y) if way == "x" else (x, y + step)
            was, now = rgb(bare, *spot), rgb(image, *spot)
            # Green tells this body from the ground and from its white edge alike
            total += (was[1] - now[1]) / (was[1] - body[1])
        return total

    def test_as_wide_as_in_the_world_from_above(self):
        """A line of 3 m on a map of 100 m: 0.03 of the map's side."""
        canvas = self._canvas()
        image, bare, _shown = self._drawn(canvas, [line((0.2, 0.5), (0.8, 0.5), RED, width=300.0),
                                                   line((0.3, 0.1), (0.3, 0.4), RED, width=300.0)])
        wide = self._side(canvas, 0.03)
        view = canvas.projection()
        self.assertGreater(wide, 8)
        self.assertAlmostEqual(self._across(image, bare, view.point(0.5, 0.5), "y", RED), wide, delta=0.5)
        self.assertAlmostEqual(self._across(image, bare, view.point(0.3, 0.25), "x", RED), wide, delta=0.5)

    def test_never_thinner_than_a_hairline(self):
        for width in (1.0, 0, math.nan):
            with self.subTest(width=width):
                canvas = self._canvas()
                image, bare, _shown = self._drawn(canvas, [line((0.2, 0.5), (0.8, 0.5), RED, width=width)])
                self.assertLess(self._side(canvas, 0.0001), 0.1)
                found = self._across(image, bare, canvas.projection().point(0.5, 0.5), "y", RED)
                self.assertAlmostEqual(found, self.pm.HAIR_PX, delta=0.2)

    def test_the_hairline_grows_with_the_text_size(self):
        canvas = self._canvas()
        with mock.patch.object(self.pm, "text_scale", lambda: 2.0):
            image, bare, _shown = self._drawn(canvas, [line((0.2, 0.5), (0.8, 0.5), RED, width=1.0)])
        found = self._across(image, bare, canvas.projection().point(0.5, 0.5), "y", RED)
        self.assertAlmostEqual(found, 2 * self.pm.HAIR_PX, delta=0.3)

    def test_tilted_it_is_squeezed_with_the_ground(self):
        """Half as wide where it runs across the screen, as wide as from
        above where it runs down it; a hairline is a hairline either way."""
        canvas = self._canvas(tilted=True)
        across = line((0.3, 0.7), (0.7, 0.3), RED, width=300.0)       # north-east: across the screen
        down = line((0.3, 0.3), (0.7, 0.7), RED, width=300.0)         # south-east: down the screen
        wide = self._side(canvas, 0.03)
        view = canvas.projection()
        image, bare, _shown = self._drawn(canvas, [across])
        (ax, ay), (bx, by) = view.point(0.3, 0.7), view.point(0.7, 0.3)
        self.assertAlmostEqual(ay, by, places=6)
        self.assertAlmostEqual(self._across(image, bare, ((ax + bx) / 2 + 30, ay), "y", RED), wide / 2, delta=0.5)
        image, bare, _shown = self._drawn(canvas, [down])
        (ax, ay), (bx, by) = view.point(0.3, 0.3), view.point(0.7, 0.7)
        self.assertAlmostEqual(ax, bx, places=6)
        self.assertAlmostEqual(self._across(image, bare, (ax, (ay + by) / 2 + 20), "x", RED), wide, delta=0.5)
        for marker, at, way in ((line((0.3, 0.7), (0.7, 0.3), RED, width=1.0), view.point(0.55, 0.45), "y"),
                                (line((0.3, 0.3), (0.7, 0.7), RED, width=1.0), view.point(0.55, 0.55), "x")):
            image, bare, _shown = self._drawn(canvas, [marker])
            self.assertAlmostEqual(self._across(image, bare, at, way, RED), self.pm.HAIR_PX, delta=0.2)

    def test_from_end_to_end_and_no_further(self):
        """A line's ends are square, half its width past each end."""
        canvas = self._canvas()
        image, bare, _shown = self._drawn(canvas, [line((0.3, 0.5), (0.7, 0.5), AMBER, width=300.0)])
        view = canvas.projection()
        wide = self._side(canvas, 0.03)
        left, top, right, bottom = box_of(changed(image, bare))
        (ax, ay), (bx, _by) = view.point(0.3, 0.5), view.point(0.7, 0.5)
        edge = self.pm.EDGE_PX
        self.assertBox((left, top, right, bottom), (ax - wide / 2 - edge, ay - wide / 2 - edge,
                                                    bx + wide / 2 + edge, ay + wide / 2 + edge))

    def test_a_line_has_an_edge_that_reads_on_the_paper(self):
        """A white line on white paper is seen by its dark edge, on both
        sides and at both ends."""
        canvas = self._canvas()
        image, bare, _shown = self._drawn(canvas, [line((0.3, 0.5), (0.7, 0.5), WHITE, width=300.0)])
        view = canvas.projection()
        px, py = view.point(0.5, 0.5)
        half = self._side(canvas, 0.03) / 2
        self.assertEqual(rgb(bare, px, py), (255, 255, 255))
        for at in ((px, py - half - 0.5), (px, py + half + 0.5), (view.point(0.3, 0.5)[0] - half - 0.5, py),
                   (view.point(0.7, 0.5)[0] + half + 0.5, py)):
            self.assertLess(self.pm.luminance(rgb(image, *at)), 0.25, at)
        self.assertEqual(rgb(image, px, py), (255, 255, 255))

    def test_a_see_through_line_is_not_darkened_by_its_edge(self):
        """Its edge goes round it, not under it: inside, it is its own
        colour over the ground."""
        canvas = self._canvas()
        image, bare, _shown = self._drawn(canvas, [line((0.3, 0.5), (0.7, 0.5), (255, 255, 0, 128), width=300.0)])
        px, py = canvas.projection().point(0.5, 0.5)
        ground = rgb(bare, px, py)
        wanted = tuple(round(c * 128 / 255 + g * (1 - 128 / 255)) for c, g in zip((255, 255, 0), ground, strict=True))
        self.assertColour(rgb(image, px, py), wanted, slack=3)
        half = self._side(canvas, 0.03) / 2
        self.assertLess(self.pm.luminance(rgb(image, px, py - half - 0.5)), self.pm.luminance(rgb(image, px, py)))

    def test_lines_that_meet_do_not_cut_one_another(self):
        """Every edge is under every line: where two cross there is no
        edge."""
        canvas = self._canvas()
        image, _bare, _shown = self._drawn(canvas, [line((0.3, 0.5), (0.7, 0.5), RED, width=300.0),
                                                    line((0.5, 0.3), (0.5, 0.7), RED, width=300.0)])
        px, py = canvas.projection().point(0.5, 0.5)
        half = math.floor(self._side(canvas, 0.03) / 2) + 2
        for dx in range(-half, half + 1):
            for dy in range(-half, half + 1):
                if abs(dx) < half - 3 or abs(dy) < half - 3:        # inside either line
                    self.assertColour(rgb(image, px + dx, py + dy), RED)

    def test_a_line_that_leaves_the_map_and_one_of_no_length(self):
        for tilted in (False, True):
            canvas = self._canvas(tilted=tilted)
            image, bare, shown = self._drawn(canvas, [line((0.5, 0.5), (60.0, 0.5), RED, width=300.0),
                                                      line((0.2, 0.2), (0.2, 0.2), BLUE, width=300.0)])
            view = canvas.projection()
            self.assertColour(rgb(image, *view.point(0.9, 0.5)), RED)
            self.assertColour(rgb(image, *view.point(0.2, 0.2)), BLUE)     # a square dot
            self.assertEqual(len(shown.spots), 2)
            self.assertNotEqual(digest(image), digest(bare))

    def test_a_line_on_another_floor_is_not_painted(self):
        canvas = self._canvas()
        bare = grab(canvas)
        canvas.set_markers(self._shown([line((0.2, 0.2), (0.8, 0.8), heights=(100.0, 1500.0))], LOWER))
        self.assertIsNone(canvas.markers())
        self.assertEqual(digest(grab(canvas)), digest(bare))


# ------------------------------------------------ on the map, on the floor --

class TestInView(MarkersTestCase):
    """How many of the map's markers are in the picture, for the words."""

    def _in_view(self, canvas, shown):
        return shown.in_view(canvas.projection(), canvas.width(), canvas.height())

    def test_what_is_counted_is_what_is_painted(self):
        """Each marker painted alone, in views seen from above and tilted,
        fitted, zoomed in and zoomed out: counted when it paints. Those at
        the very edge of the picture are the next test's."""
        rng = random.Random(532)
        markers = [icon(rng.random(), rng.random(), size=100.0, flat=n % 3 == 0) for n in range(24)]
        markers += [line((0.0, 0.5), (1.0, 0.52)),          # through it, both its ends outside
                    line((0.0, 0.02), (1.0, 0.05)), line((0.48, 0.46), (0.5, 0.47))]
        told = {}
        for tilted in (False, True):
            canvas = self._canvas(box=(0.35, 0.65, 0.35, 0.65), size=(500, 500), tilted=tilted)
            for zoom in (1.0, 3.0, 0.5):
                canvas.reset_view()
                canvas.zoom_by(zoom)
                canvas.set_markers(None)
                bare = digest(grab(canvas))
                for marker in markers:
                    x, y = canvas.projection().point(marker.x / 10_000, marker.z / 10_000)
                    if marker.kind == am.ICON and min(abs(x), abs(x - 500), abs(y), abs(y - 500)) < 24:
                        continue
                    shown = self._shown([marker])
                    canvas.set_markers(shown)
                    painted = digest(grab(canvas)) != bare
                    self.assertEqual(self._in_view(canvas, shown), {am.ELMS: 1} if painted else {},
                                     (tilted, zoom, marker))
                    key = (tilted, marker.kind, painted)
                    told[key] = told.get(key, 0) + 1
        self.assertEqual(len(told), 8, told)            # both answers, for both kinds, in both views
        self.assertGreater(min(count for (_tilted, kind, _painted), count in told.items() if kind == am.ICON), 9)

    def test_a_shape_over_the_edge_is_counted_by_what_of_it_is_there(self):
        """Wide and small ones on their way over the edges and a corner of the
        picture, lying, turned and standing, from above and tilted: counted
        when they paint a few pixels in, and not when they paint nothing.
        A ring round the whole picture, seen from above, paints nothing in
        it."""
        told = {}
        for tilted in (False, True):
            canvas = self._canvas(box=(0.35, 0.65, 0.35, 0.65), size=(200, 200), tilted=tilted)
            view, across, down = canvas.projection(), canvas.width(), canvas.height()
            canvas.set_markers(None)
            bare = grab(canvas)
            for shape, size, flat, turn in ((am.CIRCLE, 4790.0, True, 0.0), (am.RING, 9000.0, True, 0.0),
                                            (am.RING, 3000.0, True, 0.0),
                                            (am.CHEVRON, 3000.0, True, 30.0), (am.DIAMOND, 2500.0, False, 0.0),
                                            (am.SQUARE, 100.0, False, 0.0), (am.SQUARE, 100.0, True, 45.0)):
                half = max(8.0, size / 20_000 * view.scale)     # px, from its middle to its side
                for past in (None, -0.1, 0.4, 0.8, 1.15, 1.5):  # how far its middle is past the edge, in halves
                    for way in ((1, 0), (0, -1), (-1, 1)):
                        at = [side / 2 + (step * (side / 2 + past * half) if past is not None else 0)
                              for step, side in zip(way, (across, down), strict=True)]
                        marker = icon(*view.map_of(*at), shape, size=size, flat=flat, turn=turn)
                        shown = self._shown([marker])
                        if not shown.spots:     # past the edge of the map as well
                            continue
                        canvas.set_markers(shown)
                        points = changed(grab(canvas), bare)
                        deep = any(4 <= x < across - 4 and 4 <= y < down - 4 for x, y in points)
                        counted = self._in_view(canvas, shown) == {am.ELMS: 1}
                        if deep or not points:
                            self.assertEqual(counted, deep, (tilted, shape, size, flat, at))
                            told[tilted, size > 100, deep] = told.get((tilted, size > 100, deep), 0) + 1
                        if past is None and (shape, size, tilted) == (am.RING, 9000.0, False):
                            self.assertEqual((counted, points), (False, []))
        self.assertEqual(len(told), 8, told)            # both answers, wide and small, in both views
        # One of M0R Markers' own circles, its middle outside: it covers more than half of the picture
        canvas = self._canvas(box=(0.35, 0.65, 0.35, 0.65), size=(500, 500))
        shown = self._shown([icon(0.68, 0.5, size=4790.0, flat=True)])
        self.assertGreater(canvas.projection().point(0.68, 0.5)[0], 500)
        self.assertEqual(self._in_view(canvas, shown), {am.ELMS: 1})

    def test_a_text_that_hide_names_leaves_out_is_not_counted(self):
        """A marker that is a text alone is nothing without it; one on a
        shape keeps its shape. A text alone goes by its middle."""
        from gui.name_mask import NameMask
        mask = NameMask(True, hidden=("@someone",))
        canvas = self._canvas()
        view = canvas.projection()
        shown = self._shown([icon(0.5, 0.5, am.NONE, WHITE, "Someone MT"), icon(0.4, 0.5, am.NONE, WHITE, "Stack"),
                             icon(0.3, 0.5, am.SQUARE, RED, "Someone MT")])
        self.assertEqual(shown.in_view(view, 600, 400), {am.ELMS: 3})
        self.assertEqual(shown.in_view(view, 600, 400, mask), {am.ELMS: 2})
        self.assertEqual(shown.in_view(view, 600, 400, NameMask(False, hidden=("@someone",))), {am.ELMS: 3})
        for flat in (False, True):                       # nothing at all to paint
            shown = self._shown([icon(0.5, 0.5, am.NONE, WHITE, "", flat=flat)])
            self.assertEqual(shown.in_view(view, 600, 400), {})
        x = view.map_of(603, 200)[0]
        self.assertEqual(self._shown([icon(x, 0.5, am.NONE, WHITE, "Stack")]).in_view(view, 600, 400), {})

    def test_the_slanted_area_and_not_its_bounds(self):
        """In the isometric view the box of the map round what is shown holds
        places that are not shown: nothing there is counted."""
        canvas = self._canvas(box=(0.35, 0.65, 0.35, 0.65), size=(500, 500), tilted=True)
        x0, x1, y0, y1 = canvas.visible_box()
        corners = [icon(x, y, size=100.0) for x in (x0 + 0.03, x1 - 0.03) for y in (y0 + 0.03, y1 - 0.03)]
        shown = self._shown([*corners, icon((x0 + x1) / 2, (y0 + y1) / 2)])
        self.assertEqual(len(shown.spots), 5)
        self.assertEqual(self._in_view(canvas, shown), {am.ELMS: 1})

    def test_the_addons_in_their_order_and_none_without_a_view(self):
        canvas = self._canvas()
        shown = self.pm.Layer({am.CRUTCH: [icon(0.5, 0.5)], am.ELMS: [icon(0.4, 0.5), icon(0.3, 0.5)]}, ZONE).on_map(MAP)
        self.assertEqual(list(self._in_view(canvas, shown).items()), [(am.ELMS, 2), (am.CRUTCH, 1)])
        self.assertEqual(shown.in_view(None, 600, 400), {})
        self.assertEqual(shown.in_view(canvas.projection(), 0, 400), {})
        for scale in (math.nan, math.inf, 0.0):          # a view that nothing is painted in
            self.assertEqual(shown.in_view(canvas.projection()._replace(scale=scale), 600, 400), {})
        self.assertEqual(self.pm.Shown().in_view(canvas.projection(), 600, 400), {})


class TestOnTheMap(MarkersTestCase):

    def test_an_icon_off_the_map_or_on_another_floor_paints_nothing(self):
        canvas = self._canvas()
        bare = digest(grab(canvas))
        for markers, chart in (([icon(1.3, 0.5), icon(0.5, -0.2)], MAP),
                               ([icon(0.5, 0.5, height=1500.0)], LOWER),
                               ([icon(0.5, 0.5, height=200.0)], UPPER),
                               ([icon(0.5, 0.5)], 99), ([icon(0.5, 0.5)], None)):
            with self.subTest(chart=chart):
                shown = self._shown(markers, chart)
                self.assertFalse(shown)
                canvas.set_markers(shown)
                self.assertIsNone(canvas.markers())
                self.assertEqual(digest(grab(canvas)), bare)

    def test_each_floor_has_its_own(self):
        layer = self.pm.Layer({am.ELMS: [icon(0.3, 0.5, am.SQUARE, RED, size=2000.0, height=200.0),
                                         icon(0.7, 0.5, am.SQUARE, BLUE, size=2000.0, height=1500.0)]}, ZONE)
        canvas = self._canvas()
        bare = grab(canvas)
        view = canvas.projection()
        for chart, here, there, colour in ((LOWER, (0.3, 0.5), (0.7, 0.5), RED), (UPPER, (0.7, 0.5), (0.3, 0.5), BLUE)):
            canvas.set_markers(layer.on_map(chart))
            image = grab(canvas)
            self.assertColour(rgb(image, *view.point(*here)), colour)
            self.assertEqual(rgb(image, *view.point(*there)), rgb(bare, *view.point(*there)))

    def test_a_marker_is_where_a_unit_at_its_place_is(self):
        """The canvas puts a player at a share of the map; a marker at the
        world's place of that share is under them, flat and tilted, zoomed
        and dragged."""
        from PySide6.QtCore import QPointF
        for tilted in (False, True):
            with self.subTest(tilted=tilted):
                canvas = self._canvas([player(1, 0.31, 0.64)], box=(0.1, 0.8, 0.3, 0.9), size=(640, 480), tilted=tilted)
                canvas.zoom_by(1.7, QPointF(200.0, 150.0))
                at = canvas.placed()[0].point
                canvas.set_scene(canvas.scene()._replace(units=()))
                image, bare, _shown = self._drawn(canvas, [icon(0.31, 0.64, am.CIRCLE, RED, size=800.0, flat=True)])
                left, top, right, bottom = box_of(changed(image, bare))
                self.assertAlmostEqual((left + right) / 2, at.x(), delta=1.5)
                self.assertAlmostEqual((top + bottom) / 2, at.y(), delta=1.5)


# ------------------------------------------------- what is over what, and off --

class TestTheCanvas(MarkersTestCase):

    def _walls(self):
        from gui.positions_walls import Walls
        return Walls((((0.05, 0.45), (0.95, 0.45)), ((0.05, 0.05), (0.95, 0.05), (0.95, 0.95), (0.05, 0.95), (0.05, 0.05))))

    def test_set_and_read_back_and_painted_once_for_a_change(self):
        canvas = self._canvas()
        self.assertIsNone(canvas.markers())
        shown, other = self._shown([icon(0.5, 0.5)]), self._shown([icon(0.4, 0.4)])
        calls = []
        with mock.patch.object(canvas, "update", lambda: calls.append(1)):
            canvas.set_markers(None)
            self.assertEqual(calls, [])
            canvas.set_markers(shown)
            self.assertIs(canvas.markers(), shown)
            canvas.set_markers(shown)
            self.assertEqual(calls, [1])
            canvas.set_markers(other)
            self.assertEqual(calls, [1, 1])
            canvas.set_markers(self.pm.Shown())        # one that holds nothing is none
            self.assertIsNone(canvas.markers())
            canvas.set_markers(None)
            self.assertEqual(calls, [1, 1, 1])

    def test_without_markers_the_canvas_paints_what_it_did(self):
        """Never given any, given none, given a map's that holds none, and
        given some and then none: one picture, flat and tilted, in each
        theme."""
        units = [player(1, 0.4, 0.4), player(2, 0.6, 0.55), player(3, 0.6, 0.56)]
        for theme in THEMES:
            for tilted in (False, True):
                with self.subTest(theme=theme, tilted=tilted):
                    untouched = self._canvas(units, tilted=tilted, theme=theme)
                    untouched.set_walls(self._walls())
                    before = digest(grab(untouched))
                    canvas = self._canvas(units, tilted=tilted, theme=theme)
                    canvas.set_walls(self._walls())
                    self.assertEqual(digest(grab(canvas)), before)
                    canvas.set_markers(None)
                    self.assertEqual(digest(grab(canvas)), before)
                    canvas.set_markers(self._shown([icon(3.0, 3.0)]))
                    self.assertEqual(digest(grab(canvas)), before)
                    canvas.set_markers(self._shown([icon(0.5, 0.5, am.SQUARE, RED, "MT", size=2000.0),
                                                    line((0.1, 0.2), (0.9, 0.7))]))
                    self.assertNotEqual(digest(grab(canvas)), before)
                    canvas.set_markers(None)
                    self.assertEqual(digest(grab(canvas)), before)
                    self.assertEqual(digest(grab(untouched)), before)

    def test_without_markers_nothing_of_them_runs(self):
        canvas = self._canvas([player(1, 0.4, 0.4)])
        ran = []

        def record(name):
            return lambda *args, **more: ran.append(name)
        with mock.patch.object(self.pm.Shown, "paint", record("paint")), \
                mock.patch.object(self.pm.Shown, "listed", record("listed")), \
                mock.patch.object(self.pm, "sprite", record("sprite")), \
                mock.patch.object(self.pm, "picture", record("picture")):
            grab(canvas)
            canvas.set_markers(self.pm.Shown())
            grab(canvas)
        self.assertEqual(ran, [])

    def test_painted_after_the_walls_and_before_all_that_moves(self):
        canvas = self._canvas([player(1, 0.4, 0.4), player(2, 0.6, 0.6)])
        canvas.set_walls(self._walls())
        canvas.set_markers(self._shown([icon(0.5, 0.5)]))
        order, patches = [], []

        def recorder(name, real):
            def record(*args, **more):
                order.append(name)
                return real(*args, **more)
            return record
        for name in ("_paint_ground", "_paint_walls", "_paint_markers", "_paint_icons", "_paint_trails",
                     "_paint_notes", "_paint_unit", "_paint_boss_names"):
            patches.append(mock.patch.object(canvas, name, recorder(name, getattr(canvas, name))))
        for patch in patches:
            patch.start()
        try:
            grab(canvas)
        finally:
            for patch in patches:
                patch.stop()
        self.assertEqual(order.count("_paint_markers"), 1)
        at = order.index("_paint_markers")
        # The ground and the walls before them (the walls paint the ground again where they are cut)
        self.assertEqual(set(order[:at]), {"_paint_ground", "_paint_walls"})
        self.assertEqual(order[at + 1:], ["_paint_icons", "_paint_trails", "_paint_notes", "_paint_unit", "_paint_unit",
                                          "_paint_boss_names"])

    def test_a_marker_is_under_a_unit_s_mark_and_over_the_walls(self):
        for tilted in (False, True):
            with self.subTest(tilted=tilted):
                canvas = self._canvas([player(1, 0.5, 0.45)], tilted=tilted)
                canvas.set_walls(self._walls())
                view = canvas.projection()
                mark = canvas.placed()[0].point
                wall = view.point(0.42, 0.45)
                with_walls = grab(canvas)
                canvas.set_walls(None)
                self.assertNotEqual(rgb(grab(canvas), *wall), rgb(with_walls, *wall))     # a wall is painted there
                canvas.set_walls(self._walls())
                canvas.set_markers(self._shown([icon(0.5, 0.45, am.SQUARE, RED, size=4000.0, flat=True)]))
                image = grab(canvas)
                self.assertColour(rgb(image, *wall), RED)                                 # the marker over it
                # The player's mark over it: its body as it was, but for the little of the
                # ground that a body lets through, and nowhere the marker's red
                self.assertColour(rgb(image, mark.x() + 14, mark.y() + 14), RED)
                for dx in range(-5, 6):
                    for dy in range(-5, 6):
                        at = (mark.x() + dx, mark.y() + dy)
                        self.assertColour(rgb(image, *at), rgb(with_walls, *at), slack=24)
                        self.assertGreater(abs(rgb(image, *at)[0] - RED[0]) + abs(rgb(image, *at)[2] - RED[2]), 40)
                self.assertColour(rgb(image, *view.point(0.6, 0.55)), RED)

    def test_a_marker_moves_nothing_of_the_canvas(self):
        """The fit, the units' places, the piles, what a click finds and the
        part of the map in view are what they were."""
        from PySide6.QtCore import QPointF
        units = [player(1, 0.4, 0.4), player(2, 0.6, 0.55), player(3, 0.6, 0.551)]
        for tilted in (False, True):
            canvas = self._canvas(units, box=(0.3, 0.7, 0.3, 0.7), tilted=tilted)

            def found(x, y, canvas=canvas):
                item = canvas.unit_at(QPointF(x, y))
                return item.unit.key if item is not None else None

            def state(canvas=canvas, found=found):
                singles, piles = canvas.layout()
                at = canvas.placed()[0].point
                return (canvas.transform(), canvas.view_box(), canvas.visible_box(),
                        [(item.unit.key, item.point.x(), item.point.y()) for item in canvas.placed()],
                        [item.unit.key for item in singles], [[m.unit.key for m in pile.members] for pile in piles],
                        found(at.x(), at.y()), found(3.0, 3.0))
            before = state()
            canvas.set_markers(self._shown([icon(0.01, 0.99, size=9000.0), icon(0.4, 0.4, am.SQUARE, size=3000.0),
                                            line((-0.9, -0.9), (1.9, 1.9), width=500.0)]))
            grab(canvas)
            self.assertEqual(state(), before)
            self.assertEqual(before[-2], "1")
            self.assertIsNone(before[-1])

    def test_the_painter_is_left_as_it_was(self):
        from PySide6.QtCore import QSizeF
        from PySide6.QtGui import QColor, QImage, QPainter, QPen
        canvas = self._canvas()
        shown = self._shown([icon(0.5, 0.5, am.SQUARE, RED, "MT", size=2000.0), icon(0.3, 0.3, size=9000.0, flat=True),
                             line((0.1, 0.2), (0.9, 0.7))])
        image = QImage(canvas.size(), QImage.Format_ARGB32_Premultiplied)
        image.fill(0)
        view, font = canvas.projection(), canvas.font()
        painter = QPainter(image)
        try:        # nothing is asserted with the painter open: a failure would leave it so
            painter.setPen(QPen(QColor(1, 2, 3), 7.0))
            painter.setBrush(QColor(4, 5, 6))
            painter.setOpacity(0.5)
            painter.translate(3.0, 4.0)
            before = (painter.pen(), painter.brush(), painter.opacity(), painter.transform(), painter.renderHints(),
                      painter.compositionMode())
            for _ in range(2):      # as paths, then with them as a picture
                shown.paint(painter, view, QSizeF(canvas.size()), 1.0, font)
            after = (painter.pen(), painter.brush(), painter.opacity(), painter.transform(), painter.renderHints(),
                     painter.compositionMode())
        finally:
            painter.end()
        self.assertEqual(after, before)
        self.assertIsNone(shown.fault)
        self.assertTrue(any(image.pixelColor(x, 200).alpha() for x in range(0, 600, 3)))


# ----------------------------------------------------------- the readable --

class TestReadable(MarkersTestCase):

    def _lightest(self, dark, base):
        from gui.positions_canvas import colors
        from gui.positions_shade import tones
        return max(tones(colors(dark, base), dark), key=lambda tone: self.pm.luminance(
            (tone.red(), tone.green(), tone.blue())))

    def test_a_white_digit_on_the_map_s_lightest_tone_in_each_theme(self):
        """At its least size, as Elms Markers' digits mostly are: against
        the ground some of its pixels, the ink's or the edge's, are 7:1 or
        better. Measured with the app's font: 17.4:1 on the light map's
        #ffffff by the edge, 12.1:1 on the dark map's #363636 by the ink."""
        for dark, window, base in THEMES:
            tone = self._lightest(dark, base)
            for ground in (tone.name(), base):
                with self.subTest(dark=dark, ground=ground):
                    canvas = self._canvas(theme=(dark, window, ground))
                    image, bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.NONE, WHITE, "7", size=1.0)])
                    spots = changed(image, bare)
                    back = rgb(bare, *spots[0])
                    self.assertEqual("#{:02x}{:02x}{:02x}".format(*back), ground)
                    ratios = [self.pm.contrast(rgb(image, x, y), back) for x, y in spots]
                    self.assertGreaterEqual(max(ratios), 7.0)
                    self.assertGreaterEqual(sum(ratio >= 3.0 for ratio in ratios), 12)
                    # The ink is white and its edge the dark one, whatever the theme: on white
                    # paper the ink is the paper's colour and the edge is what is seen
                    seen = {rgb(image, x, y) for x, y in spots}
                    if back != (255, 255, 255):
                        self.assertIn((255, 255, 255), seen)
                    self.assertLessEqual(min(map(self.pm.luminance, seen)), 0.02)

    def test_a_marker_looks_the_same_in_every_theme(self):
        """Its edge is chosen by its own colour: the pixels it covers whole
        are the same on each ground."""
        seen = []
        for theme in THEMES:
            canvas = self._canvas(theme=theme)
            image, _bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.SQUARE, WHITE, "2", size=3000.0)])
            px, py = canvas.projection().point(0.5, 0.5)
            half = math.floor(self._side(canvas, 0.3) * 0.46) - 1
            seen.append([rgb(image, px + dx, py + dy) for dx in range(-half, half + 1, 3) for dy in range(-half, half + 1, 3)])
        self.assertEqual(seen[0], seen[1])
        self.assertEqual(seen[0], seen[2])

    def test_a_see_through_shape_is_see_through_and_its_text_is_not(self):
        canvas = self._canvas()
        solid, bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.SQUARE, (0, 0, 200, 255), "MT", size=3000.0)])
        faint, _bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.SQUARE, (0, 0, 200, 64), "MT", size=3000.0)])
        px, py = canvas.projection().point(0.5, 0.5)
        corner = (px - self._side(canvas, 0.3) * 0.4, py - self._side(canvas, 0.3) * 0.4)
        ground = rgb(bare, *corner)
        self.assertColour(rgb(solid, *corner), (0, 0, 200))
        wanted = tuple(round(c * 64 / 255 + g * (1 - 64 / 255)) for c, g in zip((0, 0, 200), ground, strict=True))
        self.assertColour(rgb(faint, *corner), wanted, slack=3)
        # The letters' ink is whole on both
        letters = [spot for spot in changed(solid, bare) if rgb(solid, *spot) == (255, 255, 255)]
        self.assertGreater(len(letters), 20)
        self.assertTrue(all(rgb(faint, *spot) == (255, 255, 255) for spot in letters))

    def test_a_text_alone_has_its_marker_s_see_through(self):
        canvas = self._canvas()
        solid, bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.NONE, WHITE, "8", size=3000.0)])
        faint, _bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.NONE, (255, 255, 255, 64), "8", size=3000.0)])
        dark = [spot for spot in changed(solid, bare) if self.pm.luminance(rgb(solid, *spot)) < 0.2]
        self.assertGreater(len(dark), 20)
        for spot in dark[::5]:
            self.assertGreater(self.pm.luminance(rgb(faint, *spot)), 0.4)


# ------------------------------------------------------------- Hide names --

class TestHideNames(MarkersTestCase):

    def _mask(self):
        from gui.name_mask import NameMask
        return NameMask(True, keep=("@me", "My Character"), hidden=("A Character",))

    def test_a_text_that_names_a_player_is_left_out(self):
        from gui.name_mask import NO_MASK
        mask = self._mask()
        texts = ["@someone", "A Character", "Stack", "@me", "to @someone now", "A Character\nleft", "MT", ""]
        shown = self._shown([icon(0.1 + 0.1 * n, 0.5, am.NONE, WHITE, text) for n, text in enumerate(texts)])
        self.assertEqual([shown.text(spot, mask) for spot in shown.spots], ["", "", "Stack", "@me", "", "", "MT", ""])
        self.assertEqual([shown.text(spot, NO_MASK) for spot in shown.spots], [text for text in texts])
        self.assertEqual([shown.text(spot) for spot in shown.spots], texts)
        # Asked again, and by a mask that is off
        self.assertEqual([shown.text(spot, mask) for spot in shown.spots], ["", "", "Stack", "@me", "", "", "MT", ""])
        from gui.name_mask import NameMask
        self.assertEqual([shown.text(spot, NameMask(False, hidden=("A Character",))) for spot in shown.spots], texts)

    def test_on_the_canvas(self):
        """A text alone that names a player paints nothing; on a shape the
        shape is painted as with no text; a text that names nobody is
        painted as it is."""
        open_canvas, hidden = self._canvas(), self._canvas(names=self._mask())
        self.assertEqual(digest(grab(open_canvas)), digest(grab(hidden)))
        alone = [icon(0.5, 0.5, am.NONE, WHITE, "@someone", size=3000.0)]
        named, bare, _shown = self._drawn(open_canvas, alone)
        self.assertNotEqual(digest(named), digest(bare))
        masked, bare, shown = self._drawn(hidden, alone)
        self.assertEqual(digest(masked), digest(bare))
        self.assertEqual(shown.counts, {am.ELMS: 1})        # it is still one of the map's
        on_shape = [icon(0.5, 0.5, am.SQUARE, RED, "A Character", size=4000.0)]
        no_text = [icon(0.5, 0.5, am.SQUARE, RED, "", size=4000.0)]
        self.assertEqual(digest(self._drawn(hidden, on_shape)[0]), digest(self._drawn(hidden, no_text)[0]))
        self.assertNotEqual(digest(self._drawn(open_canvas, on_shape)[0]), digest(self._drawn(open_canvas, no_text)[0]))
        plain_text = [icon(0.5, 0.5, am.SQUARE, RED, "Stack", size=4000.0)]
        self.assertEqual(digest(self._drawn(hidden, plain_text)[0]), digest(self._drawn(open_canvas, plain_text)[0]))

    def test_a_name_the_mask_learns_of_later_is_left_out_from_then_on(self):
        """A fight followed live has a player who joins, and the next pull of
        the same zone keeps the markers it has: the answer kept for one mask
        is not another's."""
        from gui.name_mask import NameMask
        shown = self._shown([icon(0.5, 0.5, am.NONE, WHITE, "A Character")])
        spot = shown.spots[0]
        self.assertEqual(shown.text(spot, NameMask(True)), "A Character")
        self.assertEqual(shown.text(spot, NameMask(True, hidden=("A Character",))), "")
        self.assertEqual(shown.text(spot, NameMask(True)), "A Character")

    def test_switched_on_while_shown(self):
        canvas = self._canvas()
        image, bare, shown = self._drawn(canvas, [icon(0.5, 0.5, am.NONE, WHITE, "@someone", size=3000.0)])
        self.assertNotEqual(digest(image), digest(bare))
        canvas.set_scene(canvas.scene(), self._mask())
        self.assertEqual(digest(grab(canvas)), digest(bare))
        from gui.name_mask import NO_MASK
        canvas.set_scene(canvas.scene(), NO_MASK)
        self.assertEqual(digest(grab(canvas)), digest(image))
        self.assertIsNone(shown.fault)


class TestHideNamesTheWholeLabel(MarkersTestCase):
    """The mask is asked about a marker's whole text, the way a person types
    a label: a name that the drawn text cuts in two is a name still."""

    NAMED = ("Off tank stands: A Character Of Some Length",     # the name past the 24th letter
             "A Character Of\nSome Length",                      # over the end of a line
             "a character of some length",                       # in small letters
             "A CHARACTER OF SOME LENGTH",
             "Someone MT", "someone", "to SOMEONE now",          # the handle without its @
             "A Character", "length", "MTsomeone2", "Someones",  # a longer word of a name, wherever it stands
             "My Character")                                     # which costs a label that shares one
    # What names nobody, a kept handle, and what is not known for a name: its shorter words alone
    OPEN = ("Stack", "MT", "@me", "Some of it", "Charact", "leng")

    def _mask(self):
        from gui.name_mask import NameMask
        return NameMask(True, keep=("@me", "My Character"), hidden=("A Character Of Some Length", "@someone"))

    def test_a_name_the_drawn_text_does_not_show_whole_is_left_out(self):
        mask = self._mask()
        texts = [*self.NAMED, *self.OPEN]
        shown = self._shown([icon(0.05 + 0.05 * n, 0.5, am.NONE, WHITE, text) for n, text in enumerate(texts)])
        drawn = [shown.text(spot, mask) for spot in shown.spots]
        for text, said in zip(texts, drawn, strict=True):
            with self.subTest(text=text):
                self.assertEqual(said, "" if text in self.NAMED else self.pm.said(text))
        # With Hide names off each is drawn as it is cut: the name is no longer whole in it
        self.assertEqual(shown.text(shown.spots[0]), "Off tank stands: A Char…")
        self.assertEqual(shown.text(shown.spots[1]), "A Character Of\nSome Length")
        self.assertEqual([spot.label for spot in shown.spots[:2]],
                         ["Off tank stands: A Character Of Some Length", "A Character Of Some Length"])

    def test_on_the_canvas_the_shape_stays_and_no_letter_of_the_name_is_drawn(self):
        hidden = self._canvas(names=self._mask())
        no_text = digest(self._drawn(hidden, [icon(0.5, 0.5, am.SQUARE, RED, "", size=4000.0)])[0])
        for text in self.NAMED:
            with self.subTest(text=text):
                image = self._drawn(hidden, [icon(0.5, 0.5, am.SQUARE, RED, text, size=4000.0)])[0]
                self.assertEqual(digest(image), no_text)
        written = self._drawn(hidden, [icon(0.5, 0.5, am.SQUARE, RED, "Some of it", size=4000.0)])[0]
        self.assertNotEqual(digest(written), no_text)

    def test_what_is_asked_of_the_mask(self):
        from gui.name_mask import NO_MASK, NameMask
        pm, mask = self.pm, self._mask()
        self.assertTrue(pm.names_a_player("Someone MT", mask))
        self.assertFalse(pm.names_a_player("Someone MT", NO_MASK))
        self.assertFalse(pm.names_a_player("Someone MT", NameMask(False, hidden=("@someone",))))
        self.assertFalse(pm.names_a_player("", mask))
        self.assertFalse(pm.names_a_player("Stack", NameMask(True)))            # a mask that hides nobody
        # A name with what a pattern would read as its own signs is looked for as it is written
        odd = NameMask(True, hidden=("Dot.Star (the) Elk", "@plus+one"))
        self.assertTrue(pm.names_a_player("dot.star (the) elk", odd))
        self.assertTrue(pm.names_a_player("Plus+One left", odd))
        self.assertFalse(pm.names_a_player("DotXStar (the) Elk", odd))
        # Another kind of mask, with no names to look through: what it says of the text alone
        other = types.SimpleNamespace(active=True, text_in=lambda text: text.replace("Somebody", "####"))
        self.assertEqual([pm.names_a_player(text, other) for text in ("Somebody", "somebody")], [True, False])
        self.assertEqual(pm.one_line(" Off  tank:\n\tA\x00Character \n"), "Off tank: A Character")
        self.assertEqual(pm.one_line(None), "")

    def test_a_word_of_a_name_is_looked_for_from_five_letters(self):
        """The way a raid leader writes a label: a first name, a handle
        without its number, a role stuck to it. A name with no word of five
        letters is looked for whole, wherever it stands too: its shorter
        words alone, 'the' and 'of', would find a name in most labels."""
        from gui.name_mask import NameMask
        pm = self.pm
        self.assertEqual(pm.NAME_LEAST, 5)
        mask = NameMask(True, hidden=("Bramm of the Vale", "@Made_Upton99x", "Édélie", "Ayla", "Ana-Marisol"))
        for text in ("Bramm", "bramm 2", "MTBramm", "BRAMM_OT", "upton", "Upton99", "2Upton", "édélie", "ÉDÉLIE left",
                     "Ayla", "ayla MT", "Marisol", "Bramm\nleft"):
            self.assertTrue(pm.names_a_player(pm.one_line(text), mask), text)
        for text in ("Vale", "of the", "Made", "99x", "Bram", "Ana", "Edelie", "Stack left", "B r a m m"):
            self.assertFalse(pm.names_a_player(pm.one_line(text), mask), text)
        short = NameMask(True, hidden=("Ayla", "Dro'zel", "@ab12cd", "Jo of Fell"))
        for text in ("Ayla2", "2ayla", "MTAyla", "MT_Ayla", "MTDro'zel", "dro'zel2", "MTab12cd", "AB12CD2", "@ab12cd",
                     "2Jo of Fell", "jo\nof fell"):
            self.assertTrue(pm.names_a_player(pm.one_line(text), short), text)
        for text in ("Ayl", "Dro", "zel", "ab12", "Jo", "of", "Fell", "Stack"):
            self.assertFalse(pm.names_a_player(pm.one_line(text), short), text)

    def test_the_names_looked_for_are_the_mask_s_own_list_of_them(self):
        """NameMask.hidden, and nothing the mask keeps to itself: a mask of
        another kind that offers the list has its names found the same way,
        and one that has only a field of that private name is asked through
        text_in alone."""
        from gui.name_mask import NameMask
        pm, mask = self.pm, self._mask()
        self.assertEqual(mask.hidden, {"A Character Of Some Length", "@someone"})
        texts = ("Someone MT", "a character of some length", "Stack", "Some of it")

        def double(**more):
            return types.SimpleNamespace(active=True, text_in=lambda text: text, **more)

        listed = double(hidden=mask.hidden)
        self.assertEqual([pm.names_a_player(text, listed) for text in texts], [True, True, False, False])
        self.assertEqual([pm.names_a_player(text, mask) for text in texts], [True, True, False, False])
        for names in (["@someone", "A Character Of Some Length"], ("@someone",), {"@someone"}):
            self.assertTrue(pm.names_a_player("Someone MT", double(hidden=names)))
        for nothing in (None, (), frozenset()):
            self.assertFalse(pm.names_a_player("Someone MT", double(hidden=nothing)))
        self.assertFalse(pm.names_a_player("Someone MT", double(_hidden=mask.hidden)))

        class Renamed(NameMask):
            """A mask whose own field has another name: what it offers is all that is read."""

            def __init__(self, hidden):
                super().__init__(True)
                self._others = frozenset(hidden)

            @property
            def hidden(self):
                return self._others

        self.assertTrue(pm.names_a_player("to SOMEONE now", Renamed(("@someone",))))
        self.assertFalse(pm.names_a_player("to SOMEONE now", Renamed(())))


# ----------------------------------------------------- an addon's pictures --

class PicturesTestCase(MarkersTestCase):

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.addons = self.root / "AddOns"
        self.art = self.addons / "Made" / "Icons"
        self.art.mkdir(parents=True)
        self._write("red.dds", plain(8, 8, lambda x, y: (255, 0, 0, 255)))
        self._write("white.dds", plain(8, 8, lambda x, y: (255, 255, 255, 255)))
        self._write("clear.dds", plain(8, 8, lambda x, y: (0, 0, 0, 0)))
        self._write("rubbish.dds", b"this is no texture at all, whatever its name says" * 4)

    def _write(self, name, data):
        (self.art / name).write_bytes(data)
        return f"Made/Icons/{name}"


class TestPictures(PicturesTestCase):

    def test_read_from_the_folder(self):
        red = self.pm.picture(self.addons, "Made/Icons/red.dds")
        self.assertEqual((red.plain, red.rgb, red.image.width(), red.image.height()), (False, (255, 0, 0), 8, 8))
        white = self.pm.picture(self.addons, "Made/Icons/white.dds")
        self.assertEqual((white.plain, white.rgb), (True, (255, 255, 255)))
        self.assertNotEqual(red.serial, white.serial)

    def test_a_coloured_picture_is_drawn_in_place_of_the_shape(self):
        for tilted in (False, True):
            with self.subTest(tilted=tilted):
                canvas = self._canvas(tilted=tilted)
                image, bare, shown = self._drawn(
                    canvas, [icon(0.5, 0.5, am.CIRCLE, BLUE, size=3000.0, picture="Made/Icons/red.dds")],
                    addons=self.addons)
                self.assertIsNotNone(shown.art(shown.spots[0]))
                px, py = canvas.projection().point(0.5, 0.5)
                side = self._side(canvas, 0.3)
                middle = py - side / 2 if tilted else py
                self.assertColour(rgb(image, px, middle), (255, 0, 0))
                # The whole square of the picture, where a circle has nothing
                self.assertColour(rgb(image, px + side * 0.45, middle + side * 0.45), (255, 0, 0))
                self.assertNotIn(BLUE[:3], {rgb(image, x, y) for x, y in changed(image, bare)})
                left, top, right, bottom = box_of(changed(image, bare))
                self.assertBox((left, top, right, bottom), (px - side / 2 - 1, middle - side / 2 - 1,
                                                            px + side / 2 + 1, middle + side / 2 + 1))

    def test_a_picture_that_lies_is_squeezed_with_the_ground(self):
        canvas = self._canvas(tilted=True)
        image, bare, _shown = self._drawn(
            canvas, [icon(0.5, 0.5, am.CIRCLE, BLUE, size=3000.0, flat=True, picture="Made/Icons/red.dds")],
            addons=self.addons)
        px, py = canvas.projection().point(0.5, 0.5)
        side = self._side(canvas, 0.3)
        self.assertColour(rgb(image, px, py), (255, 0, 0))
        left, top, right, bottom = box_of(changed(image, bare))
        self.assertAlmostEqual(right - left, side * 2 * C + 2, delta=4.0)      # a square's diamond
        self.assertAlmostEqual(bottom - top, side * C + 2, delta=4.0)

    def test_a_picture_that_lies_is_turned_with_its_marker(self):
        """Its upper half red and its lower blue: turned a quarter against
        the clock the red is to the west. Small, and stretched."""
        self._write("halves.dds", plain(16, 16, lambda x, y: (255, 0, 0, 255) if y < 8 else (0, 0, 255, 255)))
        for tilted in (False, True):
            for size in (2000.0, 9000.0):
                for turn, red_way in ((0.0, (0, -1)), (90.0, (-1, 0)), (180.0, (0, 1)), (270.0, (1, 0))):
                    with self.subTest(tilted=tilted, size=size, turn=turn):
                        canvas = self._canvas(tilted=tilted, size=(900, 700))
                        image, _bare, shown = self._drawn(canvas, [icon(
                            0.5, 0.5, am.SQUARE, WHITE, size=size, flat=True, picture="Made/Icons/halves.dds", turn=turn)],
                            addons=self.addons)
                        self.assertIsNotNone(shown.art(shown.spots[0]))
                        way = [0.25 * size / 10_000 * step for step in red_way]
                        red = canvas.projection().point(0.5 + way[0], 0.5 + way[1])
                        blue = canvas.projection().point(0.5 - way[0], 0.5 - way[1])
                        self.assertColour(rgb(image, *red), (255, 0, 0), slack=6)
                        self.assertColour(rgb(image, *blue), (0, 0, 255), slack=6)

    def test_a_plain_picture_is_tinted_with_the_marker_s_colour(self):
        canvas = self._canvas()
        px, py = canvas.projection().point(0.5, 0.5)
        for rgba, wanted in ((GREEN, (0, 200, 0)), (WHITE, (255, 255, 255)), ((40, 80, 160, 255), (40, 80, 160))):
            with self.subTest(rgba=rgba):
                image, _bare, _shown = self._drawn(
                    canvas, [icon(0.5, 0.5, am.NONE, rgba, size=3000.0, picture="Made/Icons/white.dds")],
                    addons=self.addons)
                self.assertColour(rgb(image, px, py), wanted)

    def test_a_picture_has_the_edge(self):
        """A white picture on white paper is seen by it."""
        canvas = self._canvas()
        image, bare, _shown = self._drawn(
            canvas, [icon(0.5, 0.5, am.NONE, WHITE, size=3000.0, picture="Made/Icons/white.dds")], addons=self.addons)
        px, py = canvas.projection().point(0.5, 0.5)
        half = self._side(canvas, 0.3) / 2
        self.assertEqual(rgb(bare, px, py), (255, 255, 255))
        for at in ((px - half - 0.5, py), (px + half + 0.5, py), (px, py - half - 0.5), (px, py + half + 0.5)):
            self.assertLess(self.pm.luminance(rgb(image, *at)), 0.3, at)

    def test_which_pictures_have_the_marker_s_text_on_them(self):
        """A plain picture of a shape is written on. A coloured one shows
        its sign itself, and so does the picture of a text alone."""
        canvas = self._canvas()

        def painted(shape, picture, text):
            return digest(self._drawn(canvas, [icon(0.5, 0.5, shape, RED, text, size=3000.0, picture=picture)],
                                      addons=self.addons)[0])
        self.assertNotEqual(painted(am.CIRCLE, "Made/Icons/white.dds", "MT"), painted(am.CIRCLE, "Made/Icons/white.dds", ""))
        self.assertEqual(painted(am.CIRCLE, "Made/Icons/red.dds", "MT"), painted(am.CIRCLE, "Made/Icons/red.dds", ""))
        self.assertEqual(painted(am.NONE, "Made/Icons/white.dds", "7"), painted(am.NONE, "Made/Icons/white.dds", ""))
        white = self.pm.picture(self.addons, "Made/Icons/white.dds")
        red = self.pm.picture(self.addons, "Made/Icons/red.dds")
        self.assertEqual([self.pm.writes(am.CIRCLE, "MT", art) for art in (None, white, red)], [True, True, False])
        self.assertEqual([self.pm.writes(am.NONE, "7", art) for art in (None, white, red)], [True, False, False])
        self.assertFalse(self.pm.writes(am.CIRCLE, "", None))

    def test_what_is_no_picture_leaves_the_shape(self):
        """The game's own art, which is not on the disk; a file that is not
        there, is no texture, shows nothing, is too large or lies outside
        the folder: the marker's own shape in its own colour, and no error."""
        (self.root / "outside.dds").write_bytes(plain(8, 8, lambda x, y: (255, 0, 0, 255)))
        self._write("red.png", plain(8, 8, lambda x, y: (255, 0, 0, 255)))
        self._write("cut.dds", plain(8, 8, lambda x, y: (255, 0, 0, 255))[:150])
        self._write("head.dds", header(8, 8))
        self._write("wide.dds", plain(self.pm.PICTURE_MOST_SIDE + 4, 2, lambda x, y: (255, 0, 0, 255)))
        self._write("tall.dds", plain(2, self.pm.PICTURE_MOST_SIDE + 4, lambda x, y: (255, 0, 0, 255)))
        self._write("heavy.dds", plain(8, 8, lambda x, y: (255, 0, 0, 255)) + bytes(self.pm.PICTURE_MOST_BYTES))
        self._write("empty.dds", b"")
        (self.art / "folder.dds").mkdir()
        paths = ["esoui/art/icons/mapkey/mapkey_groupboss.dds", "Made/Icons/none.dds", "Made/Icons/rubbish.dds",
                 "Made/Icons/clear.dds", "Made/Icons/red.png", "Made/Icons/cut.dds", "Made/Icons/head.dds",
                 "Made/Icons/wide.dds", "Made/Icons/tall.dds", "Made/Icons/heavy.dds", "Made/Icons/empty.dds",
                 "Made/Icons/folder.dds",
                 "../outside.dds", "Made/../../outside.dds", "Made/Icons/../../../outside.dds",
                 str(self.root / "outside.dds"), "/outside.dds", "\\\\server\\share\\x.dds", "C:outside.dds",
                 "Made/Icons/red.dds\x00.png", "Made/Icons/red.dds/", "", ".dds", "Made/Icons", "CON.dds",
                 "Made/Icons/" + "a" * 300 + ".dds"]
        canvas = self._canvas()
        px, py = canvas.projection().point(0.5, 0.5)
        for path in paths:
            with self.subTest(path=path):
                self.assertIsNone(self.pm.picture(self.addons, path))
                image, _bare, shown = self._drawn(canvas, [icon(0.5, 0.5, am.CIRCLE, BLUE, size=3000.0, picture=path)],
                                                  addons=self.addons)
                self.assertIsNone(shown.art(shown.spots[0]))
                self.assertColour(rgb(image, px, py), BLUE)
        for folder in (None, "", self.root / "no such folder", self.art / "red.dds"):
            self.assertIsNone(self.pm.picture(folder, "Made/Icons/red.dds"))
        self.assertIsNotNone(self.pm.picture(self.addons, "Made/Icons/red.dds"))

    def test_the_security_page_gives_a_picture_s_limits_as_the_code_has_them(self):
        """docs/security.md, What the app takes in: beside the limits of the
        files themselves (test_addon_markers)."""
        page = (Path(__file__).resolve().parents[2] / "docs" / "security.md").read_text(encoding="utf-8")
        self.assertIn("A `.dds` inside the AddOns folder, reached through no link in it, of at most 1 MB and "
                      "256 px a side.", page)
        self.assertEqual((self.pm.PICTURE_MOST_BYTES, self.pm.PICTURE_MOST_SIDE), (1024 * 1024, 256))

    def test_a_path_spelled_as_the_addon_spells_it(self):
        """The game does not mind the case of a path; a disk may. Each part
        is taken as the disk has it, when the disk has it once."""
        self.assertEqual(self.pm._spelled(self.addons, "made/icons/RED.DDS"), "Made/Icons/red.dds")
        self.assertEqual(self.pm._spelled(self.addons, "MADE\\ICONS\\white.dds"), "Made/Icons/white.dds")
        self.assertEqual(self.pm._spelled(self.addons, "./Made//Icons/red.dds"), "Made/Icons/red.dds")
        self.assertEqual(self.pm._spelled(self.addons, "made/icons/none.dds"), "")
        self.assertEqual(self.pm._spelled(self.addons, "made/../made/icons/red.dds"), "")
        self.assertEqual(self.pm.picture_file(self.addons, "made/icons/RED.DDS").name.lower(), "red.dds")
        self.assertIsNotNone(self.pm.picture(self.addons, "MADE/icons/Red.dds"))
        # A disk that tells the spellings apart and has no file of that one: found by the listing
        real = self.pm._is_file

        def exact(path):
            return real(path) and Path(path).name in os.listdir(Path(path).parent) and "Made" in Path(path).parts
        with mock.patch.object(self.pm, "_is_file", exact):
            self.assertEqual(self.pm.picture_file(self.addons, "made/icons/RED.DDS"), self.art / "red.dds")
            self.assertIsNone(self.pm.picture_file(self.addons, "made/icons/none.dds"))
        # Two names that differ by case alone: neither is taken
        listing = os.listdir

        def twice(folder):
            return [*listing(folder), "MADE"] if Path(folder) == self.addons else listing(folder)
        with mock.patch.object(self.pm.os, "listdir", twice):
            self.assertEqual(self.pm._spelled(self.addons, "made/icons/red.dds"), "")
            self.assertEqual(self.pm._spelled(self.addons, "Made/icons/red.dds"), "Made/Icons/red.dds")

    def test_decoded_once_and_kept_until_the_file_changes(self):
        read, real = [], self.pm._read

        def counted(file, serial):
            read.append(Path(file).name)
            return real(file, serial)
        markers = [icon(0.2 + 0.1 * n, 0.5, picture="Made/Icons/red.dds") for n in range(5)]
        markers.append(icon(0.5, 0.2, picture="Made/Icons/white.dds"))
        with mock.patch.object(self.pm, "_read", counted):
            first = self._shown(markers, addons=self.addons)
            self.assertEqual(sorted(read), ["red.dds", "white.dds"])
            again = self.pm.Layer({am.M0R: markers}, ZONE, self.addons).on_map(MAP)
            self.assertEqual(len(read), 2)
            self.assertIs(again.art(again.spots[0]), first.art(first.spots[0]))
            self.pm.picture(self.addons, "Made/Icons/rubbish.dds")
            self.pm.picture(self.addons, "Made/Icons/rubbish.dds")
            self.assertEqual(read.count("rubbish.dds"), 1)        # what is no picture is kept as well
            self._write("red.dds", plain(4, 4, lambda x, y: (0, 0, 255, 255)))
            later = self.pm.picture(self.addons, "Made/Icons/red.dds")
            self.assertEqual((read.count("red.dds"), later.rgb, later.image.width()), (2, (0, 0, 255), 4))
            self.assertNotEqual(later.serial, first.art(first.spots[0]).serial)

    def test_no_more_are_kept_than_the_cap(self):
        with mock.patch.object(self.pm, "PICTURES_KEPT", 3):
            for n in range(6):
                self.pm.picture(self.addons, self._write(f"n{n}.dds", plain(2, 2, lambda x, y: (9, 9, 9, 255))))
                self.assertLessEqual(len(self.pm._arts), 3)
        self.assertEqual([Path(key).name for key in self.pm._arts], ["n3.dds", "n4.dds", "n5.dds"])

    def test_no_file_is_touched_while_the_canvas_paints(self):
        canvas = self._canvas()
        shown = self._shown([icon(0.5, 0.5, picture="Made/Icons/red.dds"), icon(0.3, 0.5, picture="Made/Icons/none.dds"),
                             icon(0.7, 0.5, am.NONE, GREEN, picture="Made/Icons/white.dds")], addons=self.addons)
        canvas.set_markers(shown)
        touched = []

        def record(name):
            def touch(*args, **more):
                touched.append(name)
                raise OSError("not while painting")
            return touch
        with mock.patch.object(self.pm, "picture", record("picture")), \
                mock.patch.object(self.pm, "picture_file", record("picture_file")), \
                mock.patch.object(self.pm, "_read", record("_read")), \
                mock.patch.object(self.pm.os, "stat", record("stat")), \
                mock.patch.object(self.pm.os, "listdir", record("listdir")), \
                mock.patch.object(map_world, "place", record("place")), \
                mock.patch.object(map_world, "on_map", record("on_map")), \
                mock.patch.object(map_world, "metres_across", record("metres_across")):
            for tilted in (False, True):
                canvas.set_isometric(tilted)
                grab(canvas)
                canvas.zoom_by(1.5)
                grab(canvas)
        self.assertEqual(touched, [])
        self.assertIsNone(shown.fault)


def outlined(inner, side=16):
    """A white square *inner* px wide with a black line of its own round it
    that fills the picture: what an addon's white digit is, more or less of
    it line."""
    low, high = (side - inner) // 2, (side + inner) // 2
    return plain(side, side, lambda x, y: (255, 255, 255, 255) if low <= x < high and low <= y < high
                 else (0, 0, 0, 255))


class TestTheEdgeOfAPlainPicture(PicturesTestCase):

    def test_a_white_sign_with_a_dark_line_of_its_own_has_the_dark_edge_however_much_of_it_is_line(self):
        """By the mean of all it shows a sign that is mostly line was a dark
        picture and had the light edge, and its neighbour the dark one."""
        pm = self.pm
        by_mean = set()
        for inner in (6, 10, 12, 14):
            path = self._write(f"sign{inner}.dds", outlined(inner))
            art = pm.picture(self.addons, path)
            self.assertTrue(art.plain)
            self.assertEqual(art.ink, (255, 255, 255))
            by_mean.add(pm.edge_of(art.rgb))
            for theme in THEMES[:2]:
                with self.subTest(inner=inner, dark=theme[0]):
                    canvas = self._canvas(theme=theme)
                    px, py = canvas.projection().point(0.5, 0.5)
                    half = self._side(canvas, 0.3) / 2
                    image, _bare, _shown = self._drawn(
                        canvas, [icon(0.5, 0.5, am.NONE, WHITE, size=3000.0, picture=path)], addons=self.addons)
                    for at in ((px - half - 0.5, py), (px + half + 0.5, py), (px, py - half - 0.5),
                               (px, py + half + 0.5)):
                        self.assertEqual(rgb(image, *at), pm.DARK, at)
        self.assertEqual(by_mean, {pm.LIGHT, pm.DARK})      # what the mean made of the four

    def test_the_ink_is_the_lighter_half_of_what_a_picture_shows(self):
        pm = self.pm
        sign = pm.picture(self.addons, self._write("sign.dds", outlined(8)))
        self.assertEqual((sign.ink, sign.rgb), ((255, 255, 255), (64, 64, 64)))
        grey = pm.picture(self.addons, self._write("grey.dds", plain(8, 8, lambda x, y: (90, 90, 90, 255))))
        self.assertEqual((grey.plain, grey.ink, grey.rgb), (True, (90, 90, 90), (90, 90, 90)))
        red = pm.picture(self.addons, "Made/Icons/red.dds")
        self.assertEqual((red.plain, red.ink), (False, (255, 0, 0)))

    def test_tinted_dark_it_has_the_light_edge(self):
        """The edge is the tinted ink's: a sign an addon paints dark blue
        is a dark one."""
        path = self._write("sign.dds", outlined(12))
        canvas = self._canvas(theme=THEMES[1])
        image, _bare, _shown = self._drawn(
            canvas, [icon(0.5, 0.5, am.NONE, (0, 0, 120, 255), size=3000.0, picture=path)], addons=self.addons)
        px, py = canvas.projection().point(0.5, 0.5)
        self.assertEqual(rgb(image, px + self._side(canvas, 0.3) / 2 + 0.5, py), self.pm.LIGHT)

    def test_a_coloured_picture_has_the_edge_of_its_mean_in_the_theme(self):
        pm = self.pm
        green = self._write("green.dds", plain(8, 8, lambda x, y: (0, 230, 0, 255) if x else (0, 200, 0, 255)))
        for theme, edges in ((THEMES[0], (pm.DARK, pm.DARK)), (THEMES[1], (pm.DARK, pm.LIGHT))):
            canvas = self._canvas(theme=theme)
            px, py = canvas.projection().point(0.5, 0.5)
            half = self._side(canvas, 0.3) / 2
            for path, edge in zip((green, "Made/Icons/red.dds"), edges, strict=True):
                image, _bare, _shown = self._drawn(
                    canvas, [icon(0.5, 0.5, am.NONE, WHITE, size=3000.0, picture=path)], addons=self.addons)
                self.assertEqual(rgb(image, px, py - half - 0.5), edge, (theme, path))

    def test_every_kind_of_marker_changes_its_edge_with_the_theme(self):
        """A red one, on a canvas that goes from one theme to the other and
        back: nothing else on it is darker than the red on the paper, or
        lighter than the red on the dark ground."""
        pm = self.pm
        pure = (255, 0, 0, 255)
        red = pm.luminance(pure)
        self.assertTrue(pm.EDGE_AT[False] < red < pm.EDGE_AT[True])
        canvas = self._canvas(size=(900, 700))
        cases = (("small", icon(0.5, 0.5, am.SQUARE, pure, size=1000.0, flat=True)),
                 ("large", icon(0.5, 0.5, am.SQUARE, pure, size=6000.0, flat=True)),
                 ("text", icon(0.5, 0.5, am.NONE, pure, "2", size=3000.0)),
                 ("line", line((0.2, 0.5), (0.8, 0.5), pure, 1000.0)))
        for name, marker in cases:
            canvas.set_markers(self._shown([marker]))
            for theme in (THEMES[0], THEMES[1], THEMES[0]):
                in_theme(canvas, theme[1], theme[2])
                seen = [pm.luminance((value >> 16 & 255, value >> 8 & 255, value & 255))
                        for value in {value for row in rows_of(grab(canvas)) for value in row}]
                with self.subTest(marker=name, dark=theme[0]):
                    if theme[0]:
                        self.assertGreater(max(seen), 1.5 * red)
                    else:
                        self.assertLess(min(seen), red / 1.5)


class TestAPictureWithItsSign(PicturesTestCase):

    def test_a_coloured_picture_that_carries_its_marker_s_sign_is_wider_at_the_least(self):
        """A blue diamond with a 2 in it: the 2 is a third of the picture,
        so the picture is SIGNED_PX wide where a body is LEAST_PX. A plain
        digit, and a coloured picture of a marker with no text, are as wide
        as a body."""
        pm = self.pm
        red = pm.picture(self.addons, "Made/Icons/red.dds")
        white = pm.picture(self.addons, "Made/Icons/white.dds")
        self.assertEqual([pm.signed(text, art) for text, art in (("2", red), ("", red), ("2", white), ("2", None))],
                         [True, False, False, False])
        self.assertGreater(pm.SIGNED_PX, pm.LEAST_PX)
        canvas = self._canvas(theme=THEMES[1])      # where a red picture's light edge is seen
        cases = (("2", "Made/Icons/red.dds", pm.SIGNED_PX), ("", "Made/Icons/red.dds", pm.LEAST_PX),
                 ("2", "Made/Icons/white.dds", pm.LEAST_PX))
        for flat in (False, True):
            for text, path, least in cases:
                with self.subTest(flat=flat, text=text, path=path):
                    image, bare, _shown = self._drawn(
                        canvas, [icon(0.5, 0.5, am.NONE, WHITE, text, size=1.0, flat=flat, picture=path)],
                        addons=self.addons)
                    left, top, right, bottom = box_of(changed(image, bare))
                    self.assertAlmostEqual(right - left, least + 2 * pm.EDGE_PX, delta=1.0)
                    self.assertAlmostEqual(bottom - top, least + 2 * pm.EDGE_PX, delta=1.0)

    def test_it_grows_with_the_text_size_and_is_to_scale_when_that_is_larger(self):
        pm = self.pm
        canvas = self._canvas(theme=THEMES[1])
        signed = [icon(0.5, 0.5, am.NONE, WHITE, "2", size=1.0, picture="Made/Icons/red.dds")]
        with mock.patch.object(pm, "text_scale", lambda: 2.0):
            image, bare, _shown = self._drawn(canvas, signed, addons=self.addons)
        left, _top, right, _bottom = box_of(changed(image, bare))
        self.assertAlmostEqual(right - left, 2 * (pm.SIGNED_PX + 2 * pm.EDGE_PX), delta=1.5)
        image, bare, _shown = self._drawn(canvas, [signed[0]._replace(size_cm=3000.0)], addons=self.addons)
        left, _top, right, _bottom = box_of(changed(image, bare))
        self.assertAlmostEqual(right - left, self._side(canvas, 0.3) + 2 * pm.EDGE_PX, delta=2.0)


class TestAPictureNotOpened(PicturesTestCase):
    """A file that is there and cannot be opened just now, as one that a
    sync of the folder holds for a moment."""

    def _held(self, name):
        """Path.read_bytes with the file *name* held for as long as the list
        given back holds anything."""
        held, real = [name], Path.read_bytes

        def read_bytes(path):
            if held and Path(path).name.lower() == name:
                raise PermissionError(13, "another program has it")
            return real(path)
        patch = mock.patch.object(Path, "read_bytes", read_bytes)
        patch.start()
        self.addCleanup(patch.stop)
        return held

    def test_nothing_is_kept_of_it_and_the_next_asking_opens_it(self):
        pm = self.pm
        held = self._held("red.dds")
        self.assertIsNone(pm.picture(self.addons, "Made/Icons/red.dds"))
        self.assertIsNone(pm.picture(self.addons, "Made/Icons/red.dds"))
        self.assertEqual(len(pm._arts), 0)
        self.assertIsNotNone(pm.picture(self.addons, "Made/Icons/white.dds"))     # another file is read
        del held[:]
        red = pm.picture(self.addons, "Made/Icons/red.dds")
        self.assertEqual((red.rgb, red.image.width()), ((255, 0, 0), 8))

    def test_its_map_is_worked_out_again_at_the_next_reading(self):
        pm = self.pm
        markers = [icon(0.5, 0.5, am.CIRCLE, BLUE, size=3000.0, picture="Made/Icons/red.dds")]
        held = self._held("red.dds")
        layer = pm.Layer({am.ELMS: markers}, ZONE, self.addons)
        shown = layer.on_map(MAP)
        self.assertTrue(shown.unread)
        self.assertIsNone(shown.art(shown.spots[0]))            # its shape, for now
        self.assertFalse(layer.holds({am.ELMS: markers}, ZONE, self.addons))
        del held[:]
        again = pm.Layer({am.ELMS: markers}, ZONE, self.addons)
        later = again.on_map(MAP)
        self.assertFalse(later.unread)
        self.assertIsNotNone(later.art(later.spots[0]))
        self.assertTrue(again.holds({am.ELMS: markers}, ZONE, self.addons))

    def test_a_file_that_is_no_picture_is_settled(self):
        """Read once and kept as none: its Layer is held."""
        pm = self.pm
        for path in ("Made/Icons/rubbish.dds", "Made/Icons/none.dds", "esoui/art/icons/any.dds", "../outside.dds"):
            with self.subTest(path=path):
                markers = [icon(0.5, 0.5, picture=path)]
                layer = pm.Layer({am.ELMS: markers}, ZONE, self.addons)
                self.assertFalse(layer.on_map(MAP).unread)
                self.assertTrue(layer.holds({am.ELMS: markers}, ZONE, self.addons))


class TestPicturesReadOffTheUiThread(PicturesTestCase):
    """fetch() opens and decodes on the thread that reads the addons' files
    and makes nothing of Qt; keep() takes it on the UI thread.

    One of PATHS is red.dds in capitals. On Windows that is the same file
    and read once, on Linux there is no such file, and on macOS the disk
    finds it and the two spellings are read and kept apart, which costs a
    reading and nothing else. So names are compared in small letters."""

    PATHS = ("Made/Icons/red.dds", "Made/Icons/white.dds", "made/icons/RED.DDS", "Made/Icons/rubbish.dds",
             "Made/Icons/none.dds", "esoui/art/icons/any.dds", "../outside.dds", "", 7, None)

    def _fetched(self, paths=PATHS):
        out = {}
        thread = threading.Thread(target=lambda: out.update(read=self.pm.fetch(self.addons, paths)))
        thread.start()
        thread.join(30.0)
        return out["read"]

    def test_what_is_fetched(self):
        pm = self.pm
        (self.root / "outside.dds").write_bytes(plain(8, 8, lambda x, y: (255, 0, 0, 255)))
        fetched = self._fetched()
        named = {Path(key).name.lower(): read for key, read in fetched.items()}
        self.assertEqual(sorted(named), ["red.dds", "rubbish.dds", "white.dds"])
        if os.path.normcase("A") == "a":            # Windows: two spellings, one reading
            self.assertEqual(len(fetched), 3)
        self.assertEqual(len(pm._arts), 0)          # nothing is kept by it: that is the UI thread's
        _state, red = named["red.dds"]
        self.assertIs(type(red), pm.Raw)
        self.assertEqual((red.wide, red.high, len(red.pixels), red.pixels[:4]), (8, 8, 256, bytes((255, 0, 0, 255))))
        self.assertIsNone(named["rubbish.dds"][1])              # what is no picture is told too
        for _state, raw in fetched.values():
            self.assertTrue(raw is None or [type(part) for part in raw] == [int, int, bytes])

    def test_kept_it_is_what_picture_gives_and_no_file_is_opened_for_it(self):
        pm = self.pm
        pm.keep(self._fetched())
        opened, real = [], pm._load

        def noted(file):
            opened.append(Path(file).name)
            return real(file)
        with mock.patch.object(pm, "_load", noted):
            red = pm.picture(self.addons, "Made/Icons/red.dds")
            self.assertEqual((red.plain, red.rgb, red.ink, red.image.width()), (False, (255, 0, 0), (255, 0, 0), 8))
            self.assertIsNone(pm.picture(self.addons, "Made/Icons/rubbish.dds"))
            shown = self._shown([icon(0.5, 0.5, picture="Made/Icons/white.dds")], addons=self.addons)
            self.assertTrue(shown.art(shown.spots[0]).plain)
            self.assertEqual(opened, [])
            self.assertEqual(self._fetched(), {})               # what is kept is not read again
            self._write("red.dds", plain(4, 4, lambda x, y: (0, 0, 255, 255)))
            again = self._fetched()
            self.assertEqual({Path(key).name.lower() for key in again}, {"red.dds"})
            self.assertEqual({name.lower() for name in opened}, {"red.dds"})
            self.assertEqual(len(opened), len(again))           # once for each spelling the disk knows
            pm.keep(again)
            self.assertEqual(pm.picture(self.addons, "Made/Icons/red.dds").rgb, (0, 0, 255))
            self.assertEqual(len(opened), len(again))

    def test_a_file_it_cannot_open_is_tried_again_there_and_not_by_whoever_draws_it(self):
        """On the UI thread it was tried once for each map and at each
        opening of Show, and a disk slow to say no held the window up."""
        pm, real, red = self.pm, Path.read_bytes, "Made/Icons/red.dds"
        held, tried = [1], []

        def read_bytes(path):
            if held and Path(path).name.lower() == "red.dds":
                tried.append(threading.current_thread() is threading.main_thread())
                raise PermissionError(13, "another program has it")
            return real(path)
        with mock.patch.object(Path, "read_bytes", read_bytes):
            fetched = self._fetched()
            told = {Path(key).name.lower(): raw for key, (_state, raw) in fetched.items()}
            self.assertEqual(told["red.dds"], pm.UNOPENED)
            pm.keep(fetched)
            for _map in range(2):
                shown = self._shown([icon(0.5, 0.5, picture=red)], addons=self.addons)
                self.assertTrue(shown.unread)
                self.assertIsNone(shown.art(shown.spots[0]))
            self.assertEqual(set(tried), {False})           # tried, and never on this thread
            del held[:]
            self.assertIsNone(pm.picture(self.addons, red))         # until the thread has had it again
            pm.keep(self._fetched())
            self.assertFalse(self._shown([icon(0.5, 0.5, picture=red)], addons=self.addons).unread)
            self.assertEqual(pm.picture(self.addons, red).rgb, (255, 0, 0))
            pm._arts.clear()        # as others push it out in time: read once, nothing is held against it
            self.assertEqual(pm.picture(self.addons, red).rgb, (255, 0, 0))

    def test_a_file_that_could_not_be_opened_and_is_another_since_is_read(self):
        pm, red = self.pm, "Made/Icons/red.dds"
        _file, key, state = pm._file_state(self.addons, red)
        pm.keep({key: (state, pm.UNOPENED)})
        self.assertIsNone(pm.picture(self.addons, red))
        self._write("red.dds", plain(4, 4, lambda x, y: (0, 0, 255, 255)))
        self.assertEqual(pm.picture(self.addons, red).rgb, (0, 0, 255))
        pm.keep({key: (pm._file_state(self.addons, red)[2], pm.UNOPENED)})      # what is kept stays kept
        self.assertEqual(pm.picture(self.addons, red).rgb, (0, 0, 255))
        pm.forget()
        self.assertEqual(pm.picture(self.addons, red).rgb, (0, 0, 255))         # and nothing is held against it

    def test_what_is_no_reading_is_passed_over(self):
        pm = self.pm
        for junk in (None, "pictures", 7, [("a", "b")], {"a": "b"}, {"a": ((1, 2), "pixels")},
                     {"a": ((1, 2), pm.Raw(4, 4, b"too short"))}, {"a": ((1, 2), pm.Raw(0, 0, b""))},
                     {"a": ((1, 2), pm.Raw(-4, -4, bytes(64)))}, {"a": (1, 2, 3)}):
            with self.subTest(junk=junk):
                pm.keep(junk)
                self.assertFalse(any(kept[1] is not None for kept in pm._arts.values()))
        self.assertEqual(pm.fetch(None, self.PATHS), {})
        self.assertEqual(pm.fetch(self.root / "no such folder", self.PATHS), {})
        self.assertEqual(pm.fetch(self.addons, ()), {})


# --------------------------------------------------------------- nonsense --

class TestNonsense(PicturesTestCase):
    """A marker is whatever a file on the disk says. Painting never raises:
    an error under an open painter ends the app."""

    def _nonsense(self):
        (self.root / "outside.dds").write_bytes(plain(8, 8, lambda x, y: (255, 0, 0, 255)))
        return [
            Marker(am.ELMS, ZONE, am.ICON, math.nan, 0.0, 5000.0), Marker(am.ELMS, ZONE, am.ICON, 5000.0, math.inf, 5000.0),
            icon(0.5, 0.5, size=math.nan), icon(0.4, 0.5, size=1e30), icon(0.3, 0.3, size=-1), icon(0.35, 0.3, size=1e-300),
            icon(0.45, 0.3, size=1e30, flat=True, text="wide"), icon(0.5, 0.3, am.RING, size=1e30),
            icon(0.6, 0.5, am.NONE, text=""), icon(0.6, 0.6, am.NONE, text="x" * 200),
            icon(0.65, 0.6, am.SQUARE, text="word " * 40), icon(0.65, 0.7, am.DIAMOND, text="a\nb\nc\nd\ne\n" * 30),
            icon(0.7, 0.7, am.NONE, text="\x00\x01\u202e\ufeff"), icon(0.75, 0.7, am.NONE, text="𝔘𝔫𝔦 ✓ 漢字"),
            icon(0.2, 0.6, shape="blob"), icon(0.2, 0.65, shape=None), icon(0.2, 0.2, rgba="red"),
            icon(0.25, 0.2, rgba=(math.nan,) * 4), icon(0.3, 0.2, rgba=(1e9, -1e9, 0.5, 300)),
            icon(0.7, 0.2, picture="../../outside.dds"), icon(0.7, 0.3, picture="Made/Icons/rubbish.dds"),
            icon(0.7, 0.4, picture=str(self.root / "outside.dds")), icon(0.8, 0.4, picture="x" * 5000),
            icon(0.8, 0.5, am.NONE, picture="Made/Icons/clear.dds"), icon(0.8, 0.8, am.RING, size=0),
            icon(0.1, 0.8, am.RING, size=math.nan, flat=True), icon(0.1, 0.9, am.NONE, text="7", size=0, flat=True),
            line((0.1, 0.1), (0.1, 0.1)), line((-50.0, 0.5), (50.0, 0.5), width=1e30),
            line((0.2, 0.9), (0.9, 0.2), width=math.nan), line((0.2, 0.9), (0.9, 0.2), width=-3),
            icon(0.2, 0.8, am.CHEVRON, flat=True, turn=math.nan), icon(0.3, 0.8, am.CHEVRON, flat=True, turn="north"),
            icon(0.4, 0.8, am.ARROW, size=1e30, flat=True, turn=-1e300), icon(0.5, 0.8, am.SQUARE, size=0, flat=True, turn=30),
            line((1e15, 0.5), (0.5, 0.5)), Marker(am.BREADCRUMBS, ZONE, am.LINE, 5000.0, 0.0, 5000.0, end=None),
            Marker(am.BREADCRUMBS, ZONE, am.LINE, 5000.0, 0.0, 5000.0, end=(math.nan, 0.0, 0.0)),
            Marker(am.ELMS, ZONE, "blob", 5000.0, 0.0, 5000.0), "junk", None, 7,
        ]

    def test_every_kind_of_nonsense_paints_something_sensible_or_nothing(self):
        from PySide6.QtCore import QPointF
        shown = self.pm.Layer({am.ELMS: self._nonsense(), "an addon nobody knows": [icon(0.5, 0.9)]},
                              ZONE, self.addons).on_map(MAP)
        self.assertGreater(len(shown.spots), 20)
        self.assertEqual(shown.counts["an addon nobody knows"], 1)
        for spot in shown.spots:
            self.assertIn(spot.shape, am.SHAPES)
            self.assertLessEqual(len(spot.text), self.pm.LINES_MOST * (self.pm.LETTERS_MOST + 1))
            self.assertTrue(all(math.isfinite(v) for v in (spot.x, spot.y, spot.x2, spot.y2, spot.wide, spot.high)))
        for tilted in (False, True):
            canvas = self._canvas([player(1, 0.5, 0.5)], tilted=tilted)
            bare = grab(canvas)
            canvas.set_markers(shown)
            for zoom, anchor in ((1.0, None), (40.0, QPointF(300.0, 200.0)), (1e6, QPointF(10.0, 10.0)),
                                 (1e-9, None), (1e-6, QPointF(599.0, 399.0)), (1e3, None)):
                with self.subTest(tilted=tilted, zoom=zoom):
                    canvas.zoom_by(zoom, anchor)
                    for _ in range(3):      # a new view, the view again, and once more
                        image = grab(canvas)
                        self.assertIsNone(shown.fault)
                    self.assertEqual(image.size(), bare.size())
            canvas.reset_view()
            self.assertNotEqual(digest(grab(canvas)), digest(bare))
            self.assertIsNone(shown.fault)

    def test_a_canvas_of_any_size_and_pixel_ratio(self):
        from PySide6.QtGui import QImage
        shown = self._shown(self._nonsense(), addons=self.addons)
        for size in ((1, 1), (3, 900), (2000, 7), (40, 40), (1407, 1123)):
            for ratio in (1.0, 1.25, 2.0, 3.0):
                with self.subTest(size=size, ratio=ratio):
                    canvas = self._canvas(size=size, tilted=size[0] % 2 == 1)
                    canvas.set_markers(shown)
                    canvas.devicePixelRatioF = lambda ratio=ratio: ratio
                    image = QImage(round(size[0] * ratio), round(size[1] * ratio), QImage.Format_RGB32)
                    image.setDevicePixelRatio(ratio)
                    canvas.render(image)
                    canvas.render(image)
                    self.assertIsNone(shown.fault)

    def test_a_view_of_no_numbers_paints_nothing(self):
        from PySide6.QtCore import QSizeF
        from PySide6.QtGui import QImage, QPainter

        from gui.positions_tilt import Projection
        canvas = self._canvas()
        shown = self._shown([icon(0.5, 0.5, am.SQUARE, RED, "MT", size=2000.0), line((0.1, 0.2), (0.9, 0.7)),
                             icon(0.5, 0.5, size=9000.0, flat=True)])
        image = QImage(600, 400, QImage.Format_ARGB32_Premultiplied)
        image.fill(0)
        empty = digest(image)
        font, faults = canvas.font(), []
        painter = QPainter(image)
        try:        # nothing is asserted with the painter open: a failure would leave it so
            for view in (Projection(math.nan, 0.0, 0.0), Projection(360.0, math.inf, 0.0),
                         Projection(360.0, 0.0, -math.inf), Projection(0.0, 0.0, 0.0), Projection(-5.0, 0.0, 0.0),
                         Projection(math.inf, 0.0, 0.0, True)):
                for ratio in (1.0, 0.0, -2.0, math.nan):
                    shown.paint(painter, view, QSizeF(600.0, 400.0), ratio, font)
                    faults.append(shown.fault)
            painter.end()
            nothing = digest(image)
            painter.begin(image)
            # A canvas of no size, and a pixel ratio that is none: no error
            for size, ratio in ((QSizeF(0.0, 0.0), 1.0), (QSizeF(-5.0, 10.0), 1.0), (QSizeF(600.0, 400.0), math.nan)):
                shown.paint(painter, Projection(360.0, 100.0, 20.0), size, ratio, font)
                faults.append(shown.fault)
        finally:
            painter.end()
        self.assertEqual(faults, [None] * len(faults))
        self.assertEqual(nothing, empty)
        self.assertNotEqual(digest(image), empty)

    def test_an_error_while_working_out_what_to_paint_is_kept_and_nothing_is_painted(self):
        """What cannot be foreseen: paint() itself raises nothing."""
        canvas = self._canvas([player(1, 0.3, 0.3)])
        bare = digest(grab(canvas))
        shown = self._shown([icon(0.5, 0.5, am.SQUARE, RED, "MT", size=2000.0)])
        canvas.set_markers(shown)

        def broken(*args, **more):
            raise RuntimeError("made up")
        with mock.patch.object(self.pm, "sprite", broken):
            self.assertEqual(digest(grab(canvas)), bare)
        self.assertIsInstance(shown.fault, RuntimeError)
        # Kept without the calls it came through: they hold the painter of that repaint
        self.assertIsNone(shown.fault.__traceback__)
        self.assertIsNone(shown.fault.__context__)
        self.assertNotEqual(digest(grab(canvas)), bare)      # and the next repaint is whole again


# ------------------------------------------------------------ what is kept --

class TestKept(MarkersTestCase):

    def _made(self):
        made, real = [], self.pm._made

        def counted(shape, rgba, text, *rest):
            made.append((shape, rgba, text))
            return real(shape, rgba, text, *rest)
        return made, mock.patch.object(self.pm, "_made", counted)

    def test_a_marker_s_look_is_drawn_once(self):
        """Twelve white digits, five of them a '1': eight looks, made at the
        first repaint and at no later one, nor when the view is dragged."""
        texts = ["1", "2", "3", "4", "1", "5", "1", "6", "7", "1", "8", "1"]
        canvas = self._canvas()
        canvas.set_markers(self._shown([icon(0.1 + 0.07 * n, 0.5, am.NONE, WHITE, text) for n, text in enumerate(texts)]))
        made, patch = self._made()
        with patch:
            grab(canvas)
            self.assertEqual(sorted(text for _shape, _rgba, text in made), [str(n) for n in range(1, 9)])
            for _ in range(3):
                grab(canvas)
            canvas.pan_by(13.0, -7.0)
            grab(canvas)
            self.assertEqual(len(made), 8)
        self.assertEqual(len(self.pm._sprites), 8)

    def test_what_is_painted_is_worked_out_once_for_a_view(self):
        canvas = self._canvas()
        shown = self._shown([icon(0.1 + 0.07 * n, 0.5, am.SQUARE, RED, str(n), size=300.0) for n in range(10)]
                            + [line((0.1, 0.2), (0.9, 0.7))])
        view, font = canvas.projection(), canvas.font()
        listed, real = [], shown._list

        def counted(*args):
            listed.append(1)
            return real(*args)
        with mock.patch.object(shown, "_list", counted):
            first = shown.listed(view, 600, 400, 1.0, font)
            for _ in range(5):
                self.assertIs(shown.listed(view, 600, 400, 1.0, font), first)
            self.assertEqual(len(listed), 1)
            canvas.set_markers(shown)
            for _ in range(4):
                grab(canvas)
            self.assertEqual(len(listed), 1)
            canvas.zoom_by(1.25)
            grab(canvas)
            grab(canvas)
            self.assertEqual(len(listed), 2)
            canvas.set_isometric(True)
            grab(canvas)
            self.assertEqual(len(listed), 3)
            with mock.patch.object(self.pm, "text_scale", lambda: 1.5):
                grab(canvas)
            self.assertEqual(len(listed), 4)
        self.assertEqual(len(first), 12)        # ten pictures, the lines' edge and the lines

    def test_a_large_shape_is_a_path_at_a_view_s_first_repaint_and_a_picture_after(self):
        """The same picture either way, to a level of a channel or two."""
        pm = self.pm
        for tilted in (False, True):
            with self.subTest(tilted=tilted):
                canvas = self._canvas(tilted=tilted)
                bare = grab(canvas)
                shown = self._shown([icon(0.5, 0.5, am.RING, (255, 255, 255, 200), size=10_000.0),
                                     icon(0.4, 0.6, am.HEXAGON, BLUE, "A", size=9000.0, flat=True),
                                     icon(0.6, 0.4, am.SQUARE, RED, "2", size=300.0)])
                view, font = canvas.projection(), canvas.font()
                self.assertGreater(self._side(canvas, 0.9), pm.SPRITE_MOST)
                canvas.set_markers(shown)
                first = grab(canvas)
                kinds = [item[0] for item in shown._listed[2]]
                self.assertEqual(kinds[:4], [pm._SHAPE] * 4)              # an edge and a fill for each
                self.assertNotIn(pm._SHAPE, kinds[4:])
                second = grab(canvas)
                kinds = [item[0] for item in shown._listed[2]]
                self.assertNotIn(pm._SHAPE, kinds)
                self.assertEqual(len(kinds), len(shown.listed(view, 600, 400, 1.0, font)))
                third = grab(canvas)
                self.assertNotEqual(digest(first), digest(bare))
                self.assertLessEqual(apart(first, second), 2)
                self.assertEqual(digest(second), digest(third))
                self.assertIsNone(shown.fault)
                # Another view: paths again, for the one repaint
                canvas.zoom_by(1.1)
                grab(canvas)
                self.assertIn(pm._SHAPE, [item[0] for item in shown._listed[2]])

    def test_the_picture_of_the_large_shapes_is_no_larger_than_the_canvas(self):
        from PySide6.QtCore import QPointF
        canvas = self._canvas()
        shown = self._shown([icon(0.5, 0.5, am.CIRCLE, RED, size=9000.0, flat=True)])
        canvas.set_markers(shown)
        canvas.zoom_by(30.0, QPointF(300.0, 200.0))
        first = grab(canvas)
        second = grab(canvas)
        kind, at, picture, _none = shown._listed[2][0]
        self.assertEqual(kind, self.pm._IMAGE)
        self.assertLessEqual(picture.width(), 600)
        self.assertLessEqual(picture.height(), 400)
        self.assertGreaterEqual(at.x(), 0.0)
        self.assertLessEqual(apart(first, second), 2)
        self.assertColour(rgb(second, 300, 200), RED)
        # Over the cap it stays a path
        with mock.patch.object(self.pm, "LAYER_BYTES", 1000):
            canvas.zoom_by(1.01)
            grab(canvas)
            grab(canvas)
            self.assertEqual(shown._listed[2][0][0], self.pm._SHAPE)
            self.assertIsNone(shown.fault)

    def test_on_a_screen_of_another_scale_each_is_made_anew(self):
        """The window moved to a screen of 200% with nothing else changed: a
        kept picture and a large shape's are as sharp as that screen."""
        from PySide6.QtGui import QImage
        canvas = self._canvas()
        shown = self._shown([icon(0.5, 0.5, am.SQUARE, RED, "1"), icon(0.5, 0.5, size=10_000.0, flat=True)])
        for ratio in (1.0, 2.0, 1.0):
            for _repaint in range(2):       # at the second the large shape is a picture too
                items = shown.listed(canvas.projection(), 600, 400, ratio, canvas.font())
            pictures = [part for item in items for part in item if isinstance(part, QImage)]
            self.assertEqual([picture.devicePixelRatio() for picture in pictures], [ratio, ratio])

    def test_the_kept_pictures_have_a_cap(self):
        with mock.patch.object(self.pm, "SPRITES_BYTES", 40_000):
            for n in range(60):
                self.pm.sprite(am.SQUARE, (n, 0, 0, 255), "", None, 40, 40, False, 1.0, 1.0, "any")
                self.assertLessEqual(self.pm._sprite_bytes, 40_000 + 42 * 42 * 4)
        self.assertLess(len(self.pm._sprites), 12)
        self.assertEqual(self.pm._sprite_bytes,
                         sum(made.image.sizeInBytes() for made in self.pm._sprites.values() if made is not None))
        self.pm.forget()
        self.assertEqual((len(self.pm._sprites), self.pm._sprite_bytes, len(self.pm._arts)), (0, 0, 0))

    def test_a_marker_off_the_canvas_has_no_picture_made(self):
        """Zoomed in on one of thirty markers of thirty looks: one picture
        is made, and none at the steps of a drag that brings no other in."""
        from PySide6.QtCore import QPointF
        places = [(0.1 + 0.16 * (n % 6), 0.1 + 0.2 * (n // 6)) for n in range(30)]
        for tilted in (False, True):
            for flat in (False, True):
                with self.subTest(tilted=tilted, flat=flat):
                    self.pm.forget()
                    canvas = self._canvas(tilted=tilted)
                    shown = self._shown([icon(x, y, am.SQUARE, RED, str(n), size=300.0, flat=flat)
                                         for n, (x, y) in enumerate(places)])
                    canvas.set_markers(shown)
                    canvas.zoom_by(12.0, QPointF(300.0, 200.0))
                    px, py = canvas.projection().point(*places[14])
                    canvas.pan_by(300.0 - px, 200.0 - py)
                    bare_of_it = self.pm.sprite     # the same function: nothing is patched but _made
                    made, patch = self._made()
                    with patch:
                        image = grab(canvas)
                        self.assertEqual([text for _shape, _rgba, text in made], ["14"])
                        for _step in range(3):
                            canvas.pan_by(5.0, -3.0)
                            grab(canvas)
                        self.assertEqual(len(made), 1)
                    self.assertIs(self.pm.sprite, bare_of_it)
                    self.assertIn(RED[:3], {rgb(image, x, y) for x in range(220, 381, 8) for y in range(60, 281, 8)})
                    self.assertEqual(len(self.pm._sprites), 1)
                    self.assertIsNone(shown.fault)

    def test_where_a_marker_s_picture_would_be_is_known_with_nothing_drawn(self):
        """extent() is what a view asks before it has a picture made: the
        same numbers as the picture's own."""
        pm = self.pm
        family = self._canvas().font().family()
        looks = [(am.SQUARE, RED, "MT", 40, 40, False), (am.RING, AMBER, "", 90, 90, True),
                 (am.NONE, WHITE, "12", 30, 30, False), (am.DIAMOND, BLUE, "a longer text", 24, 24, True),
                 (pm._LABEL, WHITE, "MT", 40, 1, False), (am.CHEVRON, GREEN, "", 17, 31, False)]
        for ratio in (1.0, 2.0):
            for shape, rgba, text, wide, high, slanted in looks:
                with self.subTest(shape=shape, ratio=ratio):
                    made, patch = self._made()
                    with patch:
                        box = pm.extent(shape, text, None, wide, high, slanted, ratio, 1.0, family)
                        self.assertEqual(made, [])
                    kept = pm.sprite(shape, rgba, text, None, wide, high, slanted, ratio, 1.0, family)
                    self.assertEqual(box, (kept.ox, kept.oy, kept.wide, kept.high))
        self.assertIsNone(pm.extent(am.NONE, "", None, 20, 20, False, 1.0, 1.0, family))
        self.assertIsNone(pm.sprite(am.NONE, WHITE, "", None, 20, 20, False, 1.0, 1.0, family))

    def test_a_view_keeps_the_pictures_it_shows_whatever_the_cap(self):
        """Zoomed in, what a view shows holds more than the cap. Each step
        of a drag finds every picture of the step before; those of a view
        that is shown no more are let go."""
        from PySide6.QtCore import QPointF
        pm = self.pm
        canvas = self._canvas()
        canvas.set_markers(self._shown([icon(0.42 + 0.04 * (n % 5), 0.42 + 0.04 * (n // 5), am.SQUARE, RED, str(n),
                                             size=300.0) for n in range(25)]))
        canvas.zoom_by(4.0, QPointF(300.0, 200.0))
        made, patch = self._made()
        with patch, mock.patch.object(pm, "SPRITES_BYTES", 20_000):
            grab(canvas)
            self.assertEqual(len(made), 25)
            self.assertGreater(pm._sprite_bytes, 5 * 20_000)
            for _step in range(4):
                canvas.pan_by(3.0, -2.0)
                grab(canvas)
            self.assertEqual(len(made), 25)
            self.assertEqual(len(pm._sprites), 25)
            canvas.set_markers(self._shown([icon(0.5, 0.5, am.CIRCLE, BLUE, "x", size=300.0)]))
            grab(canvas)
            self.assertLessEqual(pm._sprite_bytes, 20_000)
            self.assertLessEqual(len(pm._sprites), 2)
            self.assertEqual(next(reversed(pm._sprites))[2], "x")       # the view's own is kept

    def test_large_shapes_apart_are_a_picture_each(self):
        """Two rings in opposite corners of the room: a picture of each,
        and none of the canvas between them."""
        pm = self.pm
        for tilted in (False, True):
            with self.subTest(tilted=tilted):
                canvas = self._canvas(size=(1200, 900), tilted=tilted)
                shown = self._shown([icon(0.22, 0.22, am.RING, AMBER, size=3600.0),
                                     icon(0.78, 0.78, am.RING, AMBER, size=3600.0)])
                side = self._side(canvas, 0.36)
                self.assertGreater(side, pm.SPRITE_MOST)
                canvas.set_markers(shown)
                first = grab(canvas)
                self.assertEqual([item[0] for item in shown._listed[2]], [pm._SHAPE] * 4)
                second = grab(canvas)
                pictures = shown._listed[2]
                self.assertEqual([item[0] for item in pictures], [pm._IMAGE] * 2)
                for _kind, _at, picture, _none in pictures:
                    self.assertLessEqual(picture.width(), side * (2 * C if tilted else 1) + 8)
                    self.assertLessEqual(picture.height(), side * (C if tilted else 1) + 8)
                self.assertLessEqual(apart(first, second), 2)
                self.assertEqual(digest(grab(canvas)), digest(second))
                self.assertIsNone(shown.fault)

    def test_large_shapes_over_one_another_are_painted_in_their_order_as_pictures_too(self):
        """See-through ones, where the order shows: sharing a picture (the
        box round both is no larger than their two) or with one each."""
        pm = self.pm
        faint_red, faint_blue = (220, 0, 0, 150), (0, 0, 220, 150)
        for tilted in (False, True):
            for second_at, pictures in (((0.45, 0.5), 1), ((0.68, 0.68), 2)):
                with self.subTest(tilted=tilted, pictures=pictures):
                    canvas = self._canvas(size=(1200, 900), tilted=tilted)
                    shown = self._shown([icon(0.35, 0.4, am.CIRCLE, faint_red, size=3600.0, flat=True),
                                         icon(*second_at, am.SQUARE, faint_blue, size=3600.0, flat=True)])
                    self.assertGreater(self._side(canvas, 0.36), pm.SPRITE_MOST)
                    canvas.set_markers(shown)
                    first, second = grab(canvas), grab(canvas)
                    self.assertEqual([item[0] for item in shown._listed[2]], [pm._IMAGE] * pictures)
                    self.assertLessEqual(apart(first, second), 2)
                    self.assertIsNone(shown.fault)

    def test_a_large_see_through_shape_has_the_edge_of_a_small_one(self):
        """All of it outside the shape, at a view's first repaint and as a
        picture after. The half of it under the fill showed through, so a
        shape past SPRITE_MOST had an edge twice as thick."""
        faint = (*AMBER[:3], 150)       # a red of 246 over the white paper, and its dark edge one of 120
        for tilted in (False, True):
            for shape in (am.SQUARE, am.RING, am.CIRCLE, am.HEXAGON, am.DIAMOND, am.ARROW, am.PICTURE):
                with self.subTest(tilted=tilted, shape=shape):
                    small, large = [], []
                    for px, seen in ((self.pm.SPRITE_MOST - 16, small), (self.pm.SPRITE_MOST + 40, large)):
                        canvas = self._canvas(size=(1200, 900), tilted=tilted)
                        shown = self._shown([icon(0.5, 0.5, shape, faint, flat=True,
                                                  size=px / self._side(canvas, 1.0) * 10_000)])
                        canvas.set_markers(shown)
                        x, y = canvas.projection().point(0.5, 0.5)
                        for _repaint in range(2):
                            image = grab(canvas)
                            # How dark the way up from its middle is, to past its upper side
                            seen.append(sum(max(0, 240 - rgb(image, x + 7, y - up)[0])
                                            for up in range(round(px * 0.75))))
                        self.assertIsNone(shown.fault)
                    for dark in large:
                        self.assertLess(dark, 1.15 * small[0])
                        self.assertGreater(dark, 0.7 * small[0])

    def test_sharp_on_a_screen_of_two_pixels_to_one(self):
        """A marker's picture is made in the screen's own pixels."""
        from PySide6.QtGui import QImage
        canvas = self._canvas()
        canvas.set_markers(self._shown([icon(0.5, 0.5, am.SQUARE, AMBER, size=2000.0)]))
        canvas.devicePixelRatioF = lambda: 2.0
        image = QImage(1200, 800, QImage.Format_RGB32)
        image.setDevicePixelRatio(2.0)
        canvas.render(image)
        px, py = canvas.projection().point(0.5, 0.5)
        half = self._side(canvas, 0.2) * 0.46
        # Its side is one screen pixel sharp: amber half a canvas pixel inside it, the edge just outside
        y = round(py * 2)
        inside, outside = round((px + half) * 2) - 2, round((px + half) * 2) + 1
        self.assertColour(rgb(image, inside, y), AMBER)
        self.assertLess(self.pm.luminance(rgb(image, outside, y)), 0.1)
        self.assertEqual(rgb(image, outside + 3, y), (255, 255, 255))


if __name__ == "__main__":
    unittest.main()
