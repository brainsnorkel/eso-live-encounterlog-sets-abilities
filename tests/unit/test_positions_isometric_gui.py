#!/usr/bin/env python3
"""The isometric view of the positions canvas (gui.positions_tilt), offscreen:
the ground tilted and everything on it upright. The fit, to where the group
stands along the screen's own two axes, the zoom at the pointer, the drag and
the switch; what is drawn over what, the trails under the icons; the players'
icons, see-through and one for each player of a pile, and the badge that hangs
under them and keeps off the others'; the headings; the pins; the part of the
map in view and the small map's slanted mark; the grey map, the walls, the grid
and the trails where the projection says; that with the view off nothing has
changed; and the window's side of it, Show's Isometric view.

The canvas alone is given moments made by hand. The grey map, the walls, the
small map and the trails are those of the other positions tests' fights.

Most of the tests that read a grabbed picture's pixels are written for a
pixel ratio of 1, the offscreen platform's own. Ten of them take the
picture's device pixels for the canvas's and fail at a ratio of 1.5 or 2
(QT_SCALE_FACTOR, or QT_FONT_DPI=144): the trail under an icon, every mark
in the picture, the small map's two pictures, the grey map's ground, the
walls' two, the grid's two and a trail's width. The tests of a badge's line
and dot read pixels in the canvas's own units (changed), and the two that
compare a window's canvas with an earlier picture of it, or another
window's, leave out a last row the canvas covers half of (whole_rows): those
hold at 1, 1.5 and 2."""

import math
import os
import random
import sys
import unittest
from itertools import pairwise
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_player_icons_gui import BLUE, GREEN, RED, Icons, solid
from tests.unit.test_positions_map_gui import ON_ARENA, SmallMapTestCase
from tests.unit.test_positions_shade_gui import (
    FIELDS,
    PAPER,
    SIDE,
    THEMES,
    ShadeTestCase,
    field_of,
    in_theme,
)
from tests.unit.test_positions_view_gui import AFTER, ViewTestCase, mouse, wheel
from tests.unit.test_positions_walls_gui import WallsTestCase, lattice
from tests.unit.test_positions_window_gui import DPS, HEALER, TANK

# A step across a line of the map's own axes is this long across it on the
# tilted screen, of what it is seen from above: sqrt(0.5) / sqrt(1.25)
ACROSS = math.sqrt(0.5) / math.sqrt(1.25)
WHOLE = (0.0, 1.0, 0.0, 1.0)
# A group along the north and the west side of a square of the map, 0.4 a
# side, each place twice (the fit's trimming leaves out the one farthest out
# each way). Its box's middle is the square's, (0.5, 0.5); on the tilted
# screen it stands in the upper half of the square's diamond, round (0.4, 0.4)
LOPSIDED = ([(0.3 + 0.1 * k, 0.3) for k in range(5)] + [(0.3, 0.3 + 0.1 * k) for k in range(1, 5)]) * 2


def unit(key, mark, x, y, number=None, heading=0.0, role="D", health=(100, 100), look=None):
    """A drawn unit made by hand; a numbered one is the player '@p' and its
    number."""
    from fight_reread import State
    from gui.positions_canvas import ALIVE, DRAWN, UnitAt
    name = f"@p{number}" if number is not None else key
    return UnitAt(key, key, mark, number, role, name,
                  State(0, x, y, heading, health[0], health[1], 0, 0, 0, 0, 0, 0, 0, 0), 0, DRAWN,
                  look or ALIVE)


def player(number, x, y, **more):
    from gui.positions_canvas import MARK_PLAYER
    return unit(str(number), MARK_PLAYER, x, y, number, **more)


def old_transform(canvas, zoom=None, shift=None):
    """(scale, x origin, y origin) as the canvas worked them out before there
    was a tilt, term for term, at this zoom and shift (its own when None)."""
    zoom = canvas.zoom() if zoom is None else zoom
    shift = canvas.shift() if shift is None else shift
    x0, x1, y0, y1 = canvas.scene().box
    cx, cy = (x0 + x1) / 2 + shift[0], (y0 + y1) / 2 + shift[1]
    half_w, half_h = (x1 - x0) / 2 / zoom, (y1 - y0) / 2 / zoom
    x0, x1, y0, y1 = (cx - half_w, cx + half_w, cy - half_h, cy + half_h)
    width, height = max(1e-9, x1 - x0), max(1e-9, y1 - y0)
    margin = canvas.margin()
    room_w = max(1.0, canvas.width() - 2 * margin)
    room_h = max(1.0, canvas.height() - 2 * margin)
    scale = min(room_w / width, room_h / height)
    ox = margin + (room_w - width * scale) / 2 - x0 * scale
    oy = margin + (room_h - height * scale) / 2 - y0 * scale
    return scale, ox, oy


def old_box_of(xs, ys):
    """The box of the map (x0, x1, y0, y1) the view from above is fitted to
    for these places, as the canvas worked it out before the isometric view
    had a fit of its own, term for term."""
    from gui.positions_canvas import FIT_HIGH, FIT_LOW, FIT_PAD, MIN_SIDE
    xs, ys = sorted(xs), sorted(ys)

    def share(values, q):
        return values[int(q * (len(values) - 1))]
    x0, x1 = share(xs, FIT_LOW), share(xs, FIT_HIGH)
    y0, y1 = share(ys, FIT_LOW), share(ys, FIT_HIGH)
    side = max(x1 - x0, y1 - y0, MIN_SIDE)
    pad = FIT_PAD * side
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    half_w, half_h = max(x1 - x0, MIN_SIDE) / 2 + pad, max(y1 - y0, MIN_SIDE) / 2 + pad
    return (cx - half_w, cx + half_w, cy - half_h, cy + half_h)


def ground(across, deep, at=(0.5, 0.4), steps=4):
    """Places that fill a part of the ground *across* by *deep* (shares of
    the map) along the tilted screen's two axes, round the place *at*: a
    grid of them, each twice, so that the fit's trimming, which leaves out
    the one place farthest out each way, leaves the part as it is."""
    out = []
    for i in range(steps):
        for j in range(steps):
            a, b = across * (i / (steps - 1) - 0.5), deep * (j / (steps - 1) - 0.5)
            out.append((at[0] + (a + b) / 2, at[1] + (b - a) / 2))
    return out * 2


def rows_of(image, alpha=False):
    """An image's pixels, a row each: 0xffRRGGBB, or with *alpha* its own
    alpha in the top byte (a picture painted on nothing)."""
    from PySide6.QtGui import QImage
    image = image.convertToFormat(QImage.Format_ARGB32 if alpha else QImage.Format_RGB32)
    width, bits = image.width(), memoryview(image.constBits()).cast("I")
    each = image.bytesPerLine() // 4
    return [bits[y * each:y * each + width].tolist() for y in range(image.height())]


def apart(one, two) -> int:
    """How far two pictures of one size are apart at most, in levels of a
    channel, alpha with them."""
    assert one.size() == two.size()
    a, b = (bytes(image.constBits()) for image in (one, two))
    return max((abs(x - y) for x, y in zip(a, b)), default=0)


def changed(one, two, by=0) -> list:
    """Where two pictures of one size differ by more than *by* levels of a
    channel: the middle of each pixel that does, (x, y) in the canvas's own
    units, whatever the pictures' pixel ratio."""
    assert one.size() == two.size()
    ratio = one.devicePixelRatio()
    return [((x + 0.5) / ratio, (y + 0.5) / ratio)
            for y, (row, other) in enumerate(zip(rows_of(one), rows_of(two)))
            for x, (a, b) in enumerate(zip(row, other))
            if a != b and max(abs((a >> k & 255) - (b >> k & 255)) for k in (0, 8, 16)) > by]


def whole_rows(widget):
    """A widget's picture without a last device row or column that the
    widget covers half of. At a pixel ratio of 1.5 a canvas 347 px high is
    520.5 device rows: grab() gives 521 and leaves the last one as it found
    the memory, so two grabs one after the other differed there in 4 of 8
    tries, and a picture compared with an earlier one in about half the runs.
    With a whole ratio it is the picture as grabbed."""
    image = widget.grab().toImage()
    ratio = image.devicePixelRatio()
    return image.copy(0, 0, int(widget.width() * ratio + 1e-6), int(widget.height() * ratio + 1e-6))


def painted(canvas, paint, base=None, sharp=1):
    """What *paint* draws with a painter on a picture as large as the canvas:
    clear, or on *base*."""
    from PySide6.QtGui import QImage, QPainter
    image = QImage(canvas.size() * sharp, QImage.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(sharp)
    image.fill(base if base is not None else 0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    paint(painter)
    painter.end()
    return image


def ink(rows, colour, base) -> float:
    """How many whole pixels of *colour* these rows hold on *base*, its soft
    edges by their share."""
    down, up = base.green(), colour.green()
    return sum((((v >> 8) & 255) - down) / (up - down) for row in rows for v in row)


# The canvas's paint methods that take (painter, colours or the marks, ...)
PAINTS = ("_paint_ground", "_paint_walls", "_paint_icons", "_paint_trails", "_paint_notes",
          "_paint_pile_line", "_paint_rings", "_paint_unit", "_paint_pile", "_paint_label")


def painted_in_order(canvas) -> list:
    """What one grab of the canvas paints, in the order the methods are
    started in (a badge's own line, seen from above, after its badge, which
    paints it): (the method, the units it was given, the painter's (opacity,
    whether it is clipped) before, and after). Each method is wrapped in a
    plain function that keeps nothing of the painter: a mock round a paint
    method would keep it past its widget."""
    calls, patches = [], []

    def recorder(name, real):
        def record(painter, first, *rest, **more):
            call = [name, (), (painter.opacity(), painter.hasClipping()), None]
            calls.append(call)
            out = real(painter, first, *rest, **more)
            if name in ("_paint_rings", "_paint_unit", "_paint_label"):     # (painter, colours, the Placed, ...)
                call[1] = (rest[0].unit.key,)
            elif name in ("_paint_pile", "_paint_pile_line"):
                call[1] = tuple(member.unit.key for member in rest[0].members)
            elif name == "_paint_icons":                    # (painter, singles, piles)
                call[1] = tuple(item.unit.key for item, _face, _box in canvas.icon_boxes(first, *rest))
            call[3] = (painter.opacity(), painter.hasClipping())
            return out
        return record
    for name in PAINTS:
        patches.append(mock.patch.object(canvas, name, recorder(name, getattr(canvas, name))))
    for patch in patches:
        patch.start()
    try:
        canvas.grab()
    finally:
        for patch in patches:
            patch.stop()
    return [tuple(call) for call in calls]


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class IsoTestCase(unittest.TestCase):

    def setUp(self):
        _ensure_app()

    def _canvas(self, units, box=WHOLE, size=(600, 400), selected=None, tilted=True):
        from gui.positions_canvas import PositionsCanvas, Scene
        canvas = PositionsCanvas()
        self.addCleanup(canvas.deleteLater)
        canvas.resize(*size)
        canvas.set_scene(Scene(0, 0, "Map", box, tuple(units), (), selected))
        canvas.set_isometric(tilted)
        return canvas

    def _group(self, places, size=(600, 400), tilted=True, more=()):
        """A canvas with a numbered player on each of *places*, fitted to
        them as a fight's map frame is (positions_canvas.box_of): the box
        for the view from above and the bounds for this one; *more* units
        with them, which the fit does not count."""
        from gui.positions_canvas import PositionsCanvas, Scene, box_of
        fit = box_of(*zip(*places))
        units = [player(n, x, y) for n, (x, y) in enumerate(places, start=1)]
        canvas = PositionsCanvas()
        self.addCleanup(canvas.deleteLater)
        canvas.resize(*size)
        canvas.set_scene(Scene(0, 0, "Map", fit.box, tuple(units) + tuple(more), (), None, fit.bounds))
        canvas.set_isometric(tilted)
        return canvas

    def _keys(self, canvas):
        return [item.unit.key for item in canvas.placed()]


# ------------------------------------------------------------ the switch --

class TestTheSwitch(IsoTestCase):

    def test_off_until_asked_for_and_read_back(self):
        from gui.positions_canvas import PositionsCanvas
        canvas = PositionsCanvas()
        self.addCleanup(canvas.deleteLater)
        self.assertFalse(canvas.isometric())
        calls = []
        with mock.patch.object(canvas, "update", lambda: calls.append(1)):
            canvas.set_isometric(False)
            self.assertEqual(calls, [])
            canvas.set_isometric(True)
            self.assertTrue(canvas.isometric())
            canvas.set_isometric(True)
            self.assertEqual(calls, [1])        # painted again once, for the change
            canvas.set_isometric(False)
            self.assertEqual((canvas.isometric(), calls), (False, [1, 1]))

    def test_off_the_canvas_works_out_what_it_always_did(self):
        """To the last digit: the transform, each mark's place, the part of the
        map in view, and the shift a zoom at the pointer and a drag leave,
        against the lines the canvas had before. Also after the view was on
        and off again."""
        from PySide6.QtCore import QPointF
        units = [player(1, 0.41, 0.33), player(2, 0.66, 0.48), player(3, 0.5, 0.25)]
        canvas = self._canvas(units, box=(0.31, 0.74, 0.2, 0.52), size=(613, 407), tilted=False)
        for _ in range(2):
            scale, ox, oy = old_transform(canvas)
            self.assertEqual(canvas.transform(), (scale, ox, oy))
            self.assertEqual([(item.point.x(), item.point.y()) for item in canvas.placed()],
                             [(ox + u.state.x * scale, oy + u.state.y * scale) for u in units])
            shown = (-ox / scale, (613 - ox) / scale, -oy / scale, (407 - oy) / scale)
            self.assertEqual(canvas.visible_box(), shown)
            self.assertEqual(canvas.visible_quad(), ((shown[0], shown[2]), (shown[1], shown[2]),
                                                     (shown[1], shown[3]), (shown[0], shown[3])))
            anchor = QPointF(431.0, 77.0)
            mx, my = (anchor.x() - ox) / scale, (anchor.y() - oy) / scale
            canvas.zoom_by(1.25 ** 2, anchor)
            scale, ox, oy = old_transform(canvas, shift=(0.0, 0.0))
            shift = (0.0 + (ox + mx * scale - anchor.x()) / scale,
                     0.0 + (oy + my * scale - anchor.y()) / scale)
            self.assertEqual(canvas.shift(), shift)
            scale = old_transform(canvas)[0]
            canvas.pan_by(13.0, -7.0)
            self.assertEqual(canvas.shift(), (shift[0] - 13.0 / scale, shift[1] - -7.0 / scale))
            self.assertEqual(canvas.transform(), old_transform(canvas))
            canvas.reset_view()
            canvas.set_isometric(True)
            self.assertNotEqual(canvas.transform(), old_transform(canvas))
            canvas.set_isometric(False)

    def test_off_the_picture_is_the_one_before_it_was_on(self):
        units = [player(1, 0.4, 0.3, heading=1.0), player(2, 0.7, 0.5, heading=4.0),
                 unit("boss", "boss", 0.5, 0.5, heading=2.0), unit("add", "add", 0.3, 0.6, heading=5.0)]
        canvas = self._canvas(units, selected="2", tilted=False)
        before, layout = canvas.grab().toImage(), repr(canvas.layout())
        canvas.set_isometric(True)
        self.assertNotEqual(canvas.grab().toImage(), before)
        canvas.set_isometric(False)
        self.assertEqual(canvas.grab().toImage(), before)
        self.assertEqual(repr(canvas.layout()), layout)

    def test_the_transform_is_three_numbers_in_both_views(self):
        """What the tests unpack, and the canvas hands to the grey map and
        the walls; tilted, they are the projection's own."""
        canvas = self._canvas([player(1, 0.5, 0.5)])
        scale, ox, oy = canvas.transform()
        view = canvas.projection()
        self.assertEqual((scale, ox, oy, True), tuple(view))
        canvas.set_isometric(False)
        self.assertEqual((*canvas.transform(), False), tuple(canvas.projection()))
        canvas.set_scene(None)
        self.assertIsNone(canvas.projection())
        self.assertIsNone(canvas.transform())
        self.assertIsNone(canvas.visible_quad())


# --------------------------------------------- the fit, the zoom, the drag --

class TestTheView(IsoTestCase):

    def test_the_fit_is_to_where_the_group_stands(self):
        """Along the screen's own two axes: every place is in the picture,
        clear of its edge, the padded bounds reach the margins across or
        down, and the group itself fills 1 / (1 + 2 TILT_PAD) of the canvas
        that way, whether it stands wide, deep or round."""
        from gui import positions_canvas as pc
        from gui import positions_tilt as tilt
        self.assertEqual(pc.TILT_PAD, 0.2)
        for across, deep in ((0.3, 0.03), (0.03, 0.3), (0.2, 0.2)):
            for size in ((600, 400), (627, 711), (320, 260), (1400, 500)):
                places = ground(across, deep)
                canvas = self._group(places, size)
                fit = pc.box_of(*zip(*places))
                self.assertEqual((canvas.scene().box, canvas.scene().bounds), (fit.box, fit.bounds))
                self.assertEqual(canvas.view_bounds(), fit.bounds)
                margin, view = canvas.margin(), canvas.projection()
                self.assertEqual(view, tilt.fit_bounds(fit.bounds, *size, margin))
                placed = canvas.placed()
                self.assertEqual(len(placed), len(places))
                for item in placed:
                    self.assertFalse(item.pinned, (across, deep, size, item.unit.key))
                    x, y = view.point(item.unit.state.x, item.unit.state.y)
                    self.assertEqual((item.point.x(), item.point.y()), (x, y))
                    self.assertTrue(margin < x < size[0] - margin, (across, deep, size, x))
                    self.assertTrue(margin < y < size[1] - margin, (across, deep, size, y))
                left, right, top, bottom = fit.bounds
                room = (size[0] - 2 * margin, size[1] - 2 * margin)
                spare = (room[0] - (right - left) * view.scale, room[1] - (bottom - top) * view.scale)
                self.assertAlmostEqual(min(spare), 0.0, places=6)
                self.assertGreaterEqual(max(spare), -1e-6)
                xs, ys = zip(*((item.point.x(), item.point.y()) for item in placed))
                filled = max((max(xs) - min(xs)) / room[0], (max(ys) - min(ys)) / room[1])
                self.assertAlmostEqual(filled, 1 / (1 + 2 * pc.TILT_PAD), places=6)
                # In the middle of the canvas, not shifted down
                self.assertAlmostEqual((min(xs) + max(xs)) / 2, size[0] / 2, places=6)
                self.assertAlmostEqual((min(ys) + max(ys)) / 2, size[1] / 2, places=6)

    def test_four_places_worked_out_by_hand(self):
        """A square of the map 0.2 a side, a player twice in each corner.
        On the tilted screen it is a diamond 0.4 C across and 0.2 C high,
        0.4 C long on the ground both ways, so the pad is 0.08 C across and
        half of it down: bounds 0.56 C by 0.28 C. A canvas 600 by 400 is
        less than twice as wide as high inside its margins, so across
        decides: the left and right corners stand a seventh of the room in
        from the margins, and the top and bottom ones 1 / 5.6 of the room's
        width over and under the middle (at 100% text, at 100 and 500 across
        and 100 and 300 down)."""
        corners = {"left": (0.5, 0.7), "top": (0.5, 0.5), "right": (0.7, 0.5), "bottom": (0.7, 0.7)}
        canvas = self._group(list(corners.values()) * 2)
        margin = canvas.margin()
        room = 600 - 2 * margin
        want = {"left": (margin + room / 7, 200.0), "right": (600 - margin - room / 7, 200.0),
                "top": (300.0, 200 - room / 5.6), "bottom": (300.0, 200 + room / 5.6)}
        for item in canvas.placed():
            where = next(name for name, place in corners.items()
                         if place == (item.unit.state.x, item.unit.state.y))
            self.assertFalse(item.pinned, where)
            for got, wanted in zip((item.point.x(), item.point.y()), want[where]):
                self.assertAlmostEqual(got, wanted, places=6, msg=where)
        self.assertAlmostEqual(canvas.transform()[0], room / (0.56 * math.sqrt(0.5)), places=6)
        # Seen from above the same players are fitted as they always were:
        # the square, padded by 12% of its side
        canvas.set_isometric(False)
        for got, wanted in zip(canvas.scene().box, (0.476, 0.724, 0.476, 0.724)):
            self.assertAlmostEqual(got, wanted, places=12)
        self.assertEqual(canvas.scene().box, old_box_of(*zip(*(list(corners.values()) * 2))))
        self.assertEqual(canvas.transform(), old_transform(canvas))

    def test_a_place_far_out_is_left_to_the_edge(self):
        """The same trimming as seen from above: one player far from the
        group does not shrink it, and is pinned to the canvas's edge."""
        from gui import positions_canvas as pc
        places = ground(0.2, 0.2)
        group = self._group(places, (627, 711))
        canvas = self._group(places + [(1.4, 1.3)], (627, 711))
        self.assertEqual(pc.box_of(*zip(*(places + [(1.4, 1.3)]))), pc.box_of(*zip(*places)))
        self.assertEqual(canvas.projection(), group.projection())
        pinned = [item.unit.key for item in canvas.placed() if item.pinned]
        self.assertEqual(pinned, [str(len(places) + 1)])

    def test_the_group_is_larger_than_by_its_boxs_four_corners(self):
        """What the fit is for. A group standing in a ring fills its box
        seen from above, and no one stands in the far points of the diamond
        that box is on the tilted screen: fitted to where it stands, the
        ground is 1.25 times as large as fitted to the box's corners."""
        from gui import positions_tilt as tilt
        places = [(0.5 + 0.1 * math.cos(k / 48 * math.tau), 0.4 + 0.1 * math.sin(k / 48 * math.tau))
                  for k in range(48)]
        canvas = self._group(places, (627, 711))
        by_corners = tilt.fit_bounds(tilt.corner_bounds(canvas.scene().box), 627, 711, canvas.margin())
        self.assertAlmostEqual(canvas.projection().scale / by_corners.scale, 1.25, delta=0.03)
        self.assertFalse(any(item.pinned for item in canvas.placed()))

    def test_seen_from_above_the_fit_keeps_exactly_its_old_numbers(self):
        """The box, and the transform a canvas makes of it, to the last
        digit, before the isometric view was on and after."""
        from gui import positions_canvas as pc
        rng = random.Random(41)
        for size in ((600, 400), (627, 711), (333, 281)):
            places = [(rng.uniform(0.1, 0.9), rng.uniform(0.1, 0.9)) for _ in range(rng.randint(1, 90))]
            xs, ys = zip(*places)
            fit = pc.box_of(xs, ys)
            self.assertEqual(fit.box, old_box_of(xs, ys))
            canvas = self._group(places, size, tilted=False)
            self.assertEqual(canvas.scene().box, old_box_of(xs, ys))
            for _ in range(2):
                self.assertEqual(canvas.transform(), old_transform(canvas))
                canvas.set_isometric(True)
                self.assertNotEqual(canvas.transform(), old_transform(canvas))
                canvas.set_isometric(False)

    def test_a_scene_with_a_box_alone_is_fitted_by_its_four_corners(self):
        """A moment made with a box and no places (no bounds): a unit in
        each corner of the box is in the picture, not pinned to its edge, in
        a wide box, a high one and a square one. (A hair inside the corner:
        the fit puts the corner itself on the margin to the last digit or a
        digit past it.)"""
        hair = 1e-7
        for box in ((0.2, 0.9, 0.4, 0.5), (0.45, 0.5, 0.1, 0.9), WHOLE, (0.3, 0.4, 0.3, 0.4)):
            for size in ((600, 400), (320, 260), (1400, 500)):
                x0, x1, y0, y1 = box
                wide, high = (x1 - x0) * hair, (y1 - y0) * hair
                units = [player(n, x, y) for n, (x, y) in enumerate(
                    ((x0 + wide, y0 + high), (x1 - wide, y0 + high),
                     (x1 - wide, y1 - high), (x0 + wide, y1 - high)), start=1)]
                canvas = self._canvas(units, box=box, size=size)
                margin, view = canvas.margin(), canvas.projection()
                placed = canvas.placed()
                self.assertEqual(len(placed), 4)
                for item in placed:
                    self.assertFalse(item.pinned, (box, size, item.unit.key))
                    x, y = view.point(item.unit.state.x, item.unit.state.y)
                    self.assertEqual((item.point.x(), item.point.y()), (x, y))
                    self.assertTrue(margin <= x <= size[0] - margin, (box, size, x))
                    self.assertTrue(margin <= y <= size[1] - margin, (box, size, y))
                # As large as it can be: the corners reach the margins one
                # way, and stand as far from them the other way on each side
                xs, ys = zip(*(view.point(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))))
                spare = (size[0] - 2 * margin - (max(xs) - min(xs)),
                         size[1] - 2 * margin - (max(ys) - min(ys)))
                self.assertAlmostEqual(min(spare), 0.0, places=6)
                self.assertGreaterEqual(max(spare), -1e-6)
                self.assertAlmostEqual(min(xs) - margin, size[0] - margin - max(xs), places=6)
                self.assertAlmostEqual(min(ys) - margin, size[1] - margin - max(ys), places=6)

    def test_one_player_and_everybody_on_one_spot_have_the_least_ground(self):
        """Places with no extent: the view is MIN_SIDE of ground across the
        screen, half of that down it (the ground is drawn half as deep),
        and the pad round both, the spot in the middle of the canvas."""
        from gui.positions_canvas import MIN_SIDE, TILT_PAD
        for count in (1, 8):
            canvas = self._group([(0.31, 0.62)] * count)
            room = 600 - 2 * canvas.margin(), 400 - 2 * canvas.margin()
            wide = MIN_SIDE * (1 + 2 * TILT_PAD)
            self.assertAlmostEqual(canvas.projection().scale, min(room[0] / wide, room[1] / (wide / 2)))
            self.assertEqual(len(canvas.placed()), count)
            for item in canvas.placed():
                self.assertFalse(item.pinned)
                self.assertAlmostEqual(item.point.x(), 300, places=6)
                self.assertAlmostEqual(item.point.y(), 200, places=6)

    def _both(self, tilted=True):
        """A canvas fitted to a group (its bounds), one that stands to one
        side of its box's middle, and one with a box alone."""
        return (self._group(LOPSIDED, tilted=tilted),
                self._canvas([player(1, 0.5, 0.5)], tilted=tilted))

    def test_the_wheel_zooms_at_the_pointer(self):
        """The place under the pointer stays under it, wherever it is."""
        from PySide6.QtCore import QPointF
        for canvas in self._both():
            for at in (QPointF(40, 30), QPointF(520, 350), QPointF(300, 200), QPointF(599, 0)):
                canvas.reset_view()
                fitted = canvas.projection()
                place = fitted.map_of(at.x(), at.y())
                wheel(canvas, at, 2)
                self.assertAlmostEqual(canvas.zoom(), 1.25 ** 2)
                self.assertAlmostEqual(canvas.projection().scale, fitted.scale * 1.25 ** 2)
                x, y = canvas.projection().point(*place)
                self.assertAlmostEqual(x, at.x(), places=6)
                self.assertAlmostEqual(y, at.y(), places=6)
                wheel(canvas, at, -3)
                x, y = canvas.projection().point(*place)
                self.assertAlmostEqual(x, at.x(), places=6)
                self.assertAlmostEqual(y, at.y(), places=6)

    def test_a_drag_moves_the_picture_with_the_pointer(self):
        from PySide6.QtCore import QPointF, Qt
        for canvas in self._both():
            origin = QPointF(120, 330)
            self.assertIsNone(canvas.unit_at(origin))
            place = canvas.projection().map_of(origin.x(), origin.y())
            mouse(canvas, "press", origin)
            mouse(canvas, "move", origin + QPointF(-50, -20))
            mouse(canvas, "move", origin + QPointF(70, 35))
            mouse(canvas, "release", origin + QPointF(70, 35), buttons=Qt.NoButton)
            x, y = canvas.projection().point(*place)
            self.assertAlmostEqual(x, origin.x() + 70, places=6)
            self.assertAlmostEqual(y, origin.y() + 35, places=6)
            # Which is not the shift a drag leaves seen from above
            scale = canvas.transform()[0]
            self.assertNotAlmostEqual(canvas.shift()[0], -70 / scale, places=3)

    def test_the_buttons_zoom_about_the_middle(self):
        for canvas in self._both():
            canvas.pan_by(40, -25)
            middle = canvas.projection().map_of(300, 200)
            canvas.zoom_by(1.5)
            for got, want in zip(canvas.projection().point(*middle), (300, 200)):
                self.assertAlmostEqual(got, want, places=6)

    def test_fit_is_the_fitted_view_again(self):
        """Fit and a double click on no mark: the group's bounds as they
        were, no zoom and no shift left."""
        from PySide6.QtCore import QPointF
        for canvas in self._both():
            fitted = canvas.projection()
            canvas.zoom_by(3, QPointF(410, 90))
            canvas.pan_by(-60, 45)
            self.assertNotEqual(canvas.projection(), fitted)
            canvas.reset_view()
            self.assertTrue(canvas.view_is_fitted())
            self.assertEqual(canvas.projection(), fitted)
            canvas.zoom_by(0.5)
            origin = QPointF(30, 370)
            self.assertIsNone(canvas.unit_at(origin))
            mouse(canvas, "double", origin)
            self.assertEqual(canvas.projection(), fitted)

    def test_a_fitted_view_stays_fitted_across_the_switch(self):
        """The fitted view of the view switched to, each round its own
        middle: the group's box seen from above, and where it stands along
        the screen's axes here. Nothing of the reader's view is made up."""
        from gui import positions_tilt as tilt
        canvas = self._group(LOPSIDED, tilted=False)
        scene = canvas.scene()
        self.assertNotAlmostEqual(tilt.middle_of(scene.bounds)[0], (scene.box[0] + scene.box[1]) / 2,
                                  places=3)
        told = []
        canvas.view_changed.connect(lambda: told.append(1))
        for _ in range(2):
            self.assertEqual(canvas.transform(), old_transform(canvas, 1.0, (0.0, 0.0)))
            canvas.set_isometric(True)
            self.assertTrue(canvas.view_is_fitted())
            self.assertEqual((canvas.zoom(), canvas.shift()), (1.0, (0.0, 0.0)))
            self.assertEqual(canvas.projection(), tilt.fit_bounds(scene.bounds, 600, 400, canvas.margin()))
            self.assertFalse(any(item.pinned for item in canvas.placed()))
            canvas.set_isometric(False)
            self.assertTrue(canvas.view_is_fitted())
        self.assertEqual(told, [])

    def test_a_moved_view_keeps_its_zoom_and_the_place_in_the_middle(self):
        """Across the switch, both ways. The two views are fitted round
        different middles, so the shift, which is from the fit's own, is
        another: the place it stands for is the same. Switched back, the
        view from above is to the last digit the one it was."""
        from PySide6.QtCore import QPointF
        for canvas in self._both(tilted=False):
            canvas.zoom_by(2, QPointF(100, 80))
            canvas.pan_by(33, -21)
            zoom, shift, flat = canvas.zoom(), canvas.shift(), canvas.transform()
            middle = canvas.projection().map_of(300, 200)
            told = []
            canvas.view_changed.connect(lambda told=told: told.append(1))
            for _ in range(3):
                canvas.set_isometric(True)
                self.assertEqual(canvas.zoom(), zoom)
                for got, want in zip(canvas.projection().point(*middle), (300, 200)):
                    self.assertAlmostEqual(got, want, places=6)
                for got, want in zip(canvas.projection().map_of(300, 200), middle):
                    self.assertAlmostEqual(got, want, places=12)
                canvas.set_isometric(False)
                self.assertEqual((canvas.zoom(), canvas.shift()), (zoom, shift))
                self.assertEqual(canvas.transform(), flat)
                self.assertEqual(canvas.transform(), old_transform(canvas))
            self.assertEqual(told, [])     # the reader's view is as it was
        # A group to one side of its box: the shift itself has changed
        canvas = self._group(LOPSIDED, tilted=False)
        canvas.pan_by(33, -21)
        shift = canvas.shift()
        canvas.set_isometric(True)
        self.assertGreater(math.hypot(canvas.shift()[0] - shift[0], canvas.shift()[1] - shift[1]), 0.005)

    def test_a_view_moved_here_keeps_its_place_seen_from_above(self):
        """Zoomed and dragged in this view, then switched: the place in the
        middle of the canvas stays, and stays when the reader moves the view
        again before switching back."""
        from PySide6.QtCore import QPointF
        for canvas in self._both():
            canvas.zoom_by(1.5, QPointF(480, 120))
            canvas.pan_by(-45, 30)
            for move in (None, lambda canvas=canvas: canvas.pan_by(17, 9),
                         lambda canvas=canvas: canvas.zoom_by(1.25, QPointF(200, 300))):
                if move is not None:
                    move()
                zoom, middle = canvas.zoom(), canvas.projection().map_of(300, 200)
                canvas.set_isometric(not canvas.isometric())
                self.assertEqual(canvas.zoom(), zoom)
                for got, want in zip(canvas.projection().point(*middle), (300, 200)):
                    self.assertAlmostEqual(got, want, places=6)
            self.assertFalse(canvas.view_is_fitted())

    def test_a_moved_view_keeps_its_place_when_the_fit_changed_before_the_way_back(self):
        """Moved, switched, and then shown another fit (the fight's next map
        frame, or another fight): switched back, the place in the middle of
        the canvas stays. The shift the first switch left behind was from
        the first fit's middle, and is not the one to go back to."""
        from gui.positions_canvas import box_of
        canvas = self._group(LOPSIDED, tilted=False)
        canvas.zoom_by(2)
        canvas.pan_by(33, -21)
        first = canvas.shift()
        canvas.set_isometric(True)
        fit = box_of(*zip(*ground(0.3, 0.05, at=(0.6, 0.45))))
        canvas.set_scene(canvas.scene()._replace(box=fit.box, bounds=fit.bounds))
        middle = canvas.projection().map_of(300, 200)
        canvas.set_isometric(False)
        for got, want in zip(canvas.projection().point(*middle), (300, 200)):
            self.assertAlmostEqual(got, want, places=6)
        # With the shift of before the first switch it was over 30 px off
        scale = canvas.transform()[0]
        self.assertGreater(math.hypot(canvas.shift()[0] - first[0], canvas.shift()[1] - first[1]) * scale, 30)

    def test_zoomed_in_and_out_again_it_switches_to_the_fitted_view(self):
        """The wheel in and out again at the pointer: the zoom is 1 and the
        shift what the arithmetic left, about 1e-17 of the map. That is not
        the fitted view to the last digit, and no move of the reader's: the
        switch gives the other view's fitted one, with no shift at all, and
        not the fit moved by the way between the two middles (50 px here).
        Switched back, the view from above is the one it was, remainder and
        all."""
        from PySide6.QtCore import QPointF

        from gui import positions_canvas as pc
        from gui import positions_tilt as tilt
        for at, notches in (((450, 120), 3), ((40, 30), 1), ((123, 77), 2)):
            canvas = self._group(LOPSIDED, tilted=False)
            scene = canvas.scene()
            wheel(canvas, QPointF(*at), notches)
            self.assertGreater(canvas.zoom(), 1.2)
            wheel(canvas, QPointF(*at), -notches)
            zoom, shift, flat = canvas.zoom(), canvas.shift(), canvas.transform()
            self.assertEqual(zoom, 1.0)
            self.assertTrue(0 < math.hypot(*shift) < 1e-15, shift)
            self.assertLess(math.hypot(*shift), pc.SHIFT_NONE)
            self.assertFalse(canvas.view_is_fitted())
            told = []
            canvas.view_changed.connect(lambda told=told: told.append(1))
            for _ in range(2):
                canvas.set_isometric(True)
                self.assertEqual((canvas.zoom(), canvas.shift()), (1.0, (0.0, 0.0)))
                self.assertTrue(canvas.view_is_fitted())
                self.assertEqual(canvas.projection(), tilt.fit_bounds(scene.bounds, 600, 400, canvas.margin()))
                canvas.set_isometric(False)
                self.assertEqual((canvas.zoom(), canvas.shift(), canvas.transform()), (zoom, shift, flat))
            self.assertEqual(told, [])
        # The two middles are 50 px apart on this canvas: where the box's
        # stood in the view switched to, before
        canvas.set_isometric(True)
        box = canvas.scene().box
        x, y = canvas.projection().point((box[0] + box[1]) / 2, (box[2] + box[3]) / 2)
        self.assertAlmostEqual(math.hypot(x - 300, y - 200), 50, delta=0.5)

    def test_a_shift_the_reader_can_see_is_a_move_of_theirs(self):
        """A pixel's drag is over SHIFT_NONE at any zoom: the place in the
        middle is kept for it, as for any move."""
        from gui import positions_canvas as pc
        for zoom in (1.0, pc.ZOOM_MAX):
            canvas = self._group([(0.5, 0.5)] * 4, tilted=False)        # the least box there is
            canvas.zoom_by(zoom)
            canvas.pan_by(1, 0)
            self.assertGreater(math.hypot(*canvas.shift()), 100 * pc.SHIFT_NONE)
            middle = canvas.projection().map_of(300, 200)
            canvas.set_isometric(True)
            self.assertNotEqual(canvas.shift(), (0.0, 0.0))
            for got, want in zip(canvas.projection().point(*middle), (300, 200)):
                self.assertAlmostEqual(got, want, places=6)

    def _fitted(self, canvas):
        """The fitted view of the canvas's view as it is now: the
        transform's three numbers."""
        from gui import positions_tilt as tilt
        if canvas.isometric():
            return tuple(tilt.fit_bounds(canvas.scene().bounds, 600, 400, canvas.margin()))[:3]
        return old_transform(canvas, 1.0, (0.0, 0.0))

    def test_zoomed_with_the_buttons_it_keeps_its_place_and_zooms_back_to_the_fit(self):
        """The + or the - button, the switch, and the button back, from
        either view. A view only zoomed stands on its fit's middle: the
        switch keeps the place that is in the middle of the canvas, as it
        does for a moved view, and does not take the view to the other
        fit's middle, 50 px away in the isometric view (103 px seen from
        above) and that many times the zoom on the screen. Switched back it
        is the very view it was. The shift that keeps the place is the
        switch's and no move of the reader's: zoomed back to 1 the view is
        the fitted view of the view switched to, to the last digit, with no
        shift at all."""
        from gui import positions_canvas as pc
        for tilted in (False, True):
            for presses in (1, 2, 5, -1):
                canvas = self._group(LOPSIDED, tilted=tilted)
                step = pc.BUTTON_ZOOM if presses > 0 else 1 / pc.BUTTON_ZOOM
                for _ in range(abs(presses)):
                    canvas.zoom_by(step)
                zoom, shift, before = canvas.zoom(), canvas.shift(), canvas.projection()
                self.assertAlmostEqual(zoom, pc.BUTTON_ZOOM ** presses, places=9)
                self.assertLess(math.hypot(*shift), pc.SHIFT_NONE)
                self.assertFalse(canvas.view_is_fitted())
                middle = before.map_of(300, 200)
                told = []
                canvas.view_changed.connect(lambda told=told: told.append(1))
                for _ in range(2):
                    canvas.set_isometric(not tilted)
                    self.assertEqual(canvas.zoom(), zoom)
                    for got, want in zip(canvas.projection().point(*middle), (300, 200)):
                        self.assertAlmostEqual(got, want, places=6)
                    # This fit's own middle is 50 px from there at a zoom of 1
                    # in the isometric view, 103 px seen from above
                    far = canvas.projection().point(*canvas._fit_middle())
                    self.assertGreater(math.hypot(far[0] - 300, far[1] - 200), 40 * zoom)
                    canvas.set_isometric(tilted)
                    self.assertEqual((canvas.zoom(), canvas.shift(), canvas.projection()), (zoom, shift, before))
                self.assertEqual(told, [])
                canvas.set_isometric(not tilted)
                for k in range(abs(presses)):
                    self.assertGreater(math.hypot(*canvas.shift()), 0.005, (tilted, presses, k))
                    canvas.zoom_by(1 / step)
                self.assertEqual((canvas.zoom(), canvas.shift()), (1.0, (0.0, 0.0)), (tilted, presses))
                self.assertTrue(canvas.view_is_fitted())
                self.assertEqual(canvas.transform(), self._fitted(canvas))
                self.assertEqual(len(told), abs(presses))
                # And from there the view from where it came is its fitted one too
                canvas.set_isometric(tilted)
                self.assertTrue(canvas.view_is_fitted())
                self.assertEqual(canvas.transform(), self._fitted(canvas))

    def test_zoomed_on_after_the_switch_it_is_back_on_its_fits_middle(self):
        """Zoomed with the button, switched, zoomed again here, in or in
        and out with the wheel at a pointer, and switched back: the view
        still shows the place the first fit has for its middle, and is on
        it again, with no shift at all, not one a last digit off."""
        from PySide6.QtCore import QPointF

        from gui import positions_canvas as pc
        for tilted in (False, True):
            for more in (lambda canvas: canvas.zoom_by(pc.BUTTON_ZOOM),
                         lambda canvas: (wheel(canvas, QPointF(450, 120), 3), wheel(canvas, QPointF(450, 120), -3))):
                canvas = self._group(LOPSIDED, tilted=tilted)
                canvas.zoom_by(pc.BUTTON_ZOOM)
                canvas.set_isometric(not tilted)
                kept = canvas.shift()
                more(canvas)
                self.assertLess(math.hypot(canvas.shift()[0] - kept[0], canvas.shift()[1] - kept[1]),
                                pc.SHIFT_NONE)
                zoom = canvas.zoom()
                canvas.set_isometric(tilted)
                self.assertEqual((canvas.zoom(), canvas.shift()), (zoom, (0.0, 0.0)))
                if not tilted:
                    self.assertEqual(canvas.transform(), old_transform(canvas, zoom, (0.0, 0.0)))

    def test_a_zoomed_view_the_reader_moves_after_the_switch_is_theirs(self):
        """Zoomed, switched, and then dragged or zoomed at the pointer: the
        shift is the reader's now, and the view zoomed back to 1 keeps the
        place they put in its middle. So does a view they dragged before
        the switch. And Fit forgets the switch's shift: a drag that ends on
        the place it kept is a drag like any other."""
        from PySide6.QtCore import QPointF

        from gui import positions_canvas as pc
        for tilted in (False, True):
            canvas = self._group(LOPSIDED, tilted=tilted)
            canvas.zoom_by(pc.BUTTON_ZOOM)
            canvas.pan_by(7, -3)
            middle = canvas.projection().map_of(300, 200)
            canvas.set_isometric(not tilted)
            canvas.zoom_by(1 / pc.BUTTON_ZOOM)
            self.assertEqual(canvas.zoom(), 1.0)
            for got, want in zip(canvas.projection().point(*middle), (300, 200)):
                self.assertAlmostEqual(got, want, places=6)
            self.assertNotEqual(canvas.transform(), self._fitted(canvas))
            for move in (lambda canvas: canvas.pan_by(7, -3),
                         lambda canvas: canvas.zoom_by(1.25, QPointF(100, 80))):
                canvas = self._group(LOPSIDED, tilted=tilted)
                canvas.zoom_by(pc.BUTTON_ZOOM)
                canvas.set_isometric(not tilted)
                move(canvas)
                canvas.zoom_by(1 / canvas.zoom(), QPointF(300, 200))
                self.assertEqual(canvas.zoom(), 1.0)
                self.assertGreater(math.hypot(*canvas.shift()), 0.005)
                self.assertNotEqual(canvas.transform(), self._fitted(canvas))
            # The place the switch kept, 50 px from this fit's middle in the
            # isometric view, 103 px seen from above
            canvas = self._group(LOPSIDED, tilted=tilted)
            canvas.zoom_by(pc.BUTTON_ZOOM)
            canvas.set_isometric(not tilted)
            kept = canvas.shift()
            canvas.reset_view()
            at = canvas.projection().point(canvas._fit_middle()[0] + kept[0], canvas._fit_middle()[1] + kept[1])
            canvas.pan_by(300 - at[0], 200 - at[1])
            self.assertLess(math.hypot(canvas.shift()[0] - kept[0], canvas.shift()[1] - kept[1]), pc.SHIFT_NONE)
            canvas.zoom_by(pc.BUTTON_ZOOM)
            canvas.zoom_by(1 / pc.BUTTON_ZOOM)
            self.assertEqual(canvas.zoom(), 1.0)
            self.assertLess(math.hypot(canvas.shift()[0] - kept[0], canvas.shift()[1] - kept[1]), pc.SHIFT_NONE)
            self.assertFalse(canvas.view_is_fitted())


class TestTheViewThatFollows(IsoTestCase):
    """The view that follows the group (positions_trails.FollowView) gives
    this view the bounds of each moment as it gives the view from above the
    box: of the places round the moment, eased, and between two seconds'."""

    def _walk(self):
        """Four players walking together from the map's west to its east
        over two minutes, a little apart: (their place at a second, the
        fight's fits, the following view, and one given boxes alone)."""
        from gui import positions_tilt as tilt
        from gui.positions_canvas import FIT_KINDS, box_of, fit_boxes
        from gui.positions_trails import FollowView
        from tests.unit.test_positions_trails import FakeTrack, states_of, walk

        def place(p, second):
            return 0.1 + 0.8 * second / 120 + 0.004 * p, 0.5 - 0.003 * p
        tracks = [FakeTrack(walk([place(p, k) for k in range(121)], every=1000), key=str(p))
                  for p in range(4)]
        states = states_of(tracks, 0, 120_000)
        boxes = fit_boxes(states)
        return (place, boxes, FollowView(states, boxes, box_of, FIT_KINDS),
                FollowView(states, boxes, lambda xs, ys: tilt.Fit(box_of(xs, ys).box), FIT_KINDS))

    def test_it_gives_the_bounds_of_the_moment_with_its_box(self):
        from gui import positions_tilt as tilt
        place, boxes, follow, _plain = self._walk()
        self.assertTrue(follow.follows(0))
        whole = boxes[0].bounds
        for second in (10, 60, 110):
            fit = follow.box_at(0, second * 1000)
            self.assertIsInstance(fit, tilt.Fit)
            left, right, top, bottom = fit.bounds
            # Far tighter than the fight's, and round the group of the moment
            self.assertLess(right - left, (whole[1] - whole[0]) / 3)
            for p in range(4):
                u, v = tilt.unit(*place(p, second))
                self.assertTrue(left < u < right and top < v < bottom, (second, p))
                x, y = place(p, second)
                self.assertTrue(fit.box[0] < x < fit.box[1] and fit.box[2] < y < fit.box[3])
        early, late = follow.box_at(0, 10_000).bounds, follow.box_at(0, 110_000).bounds
        self.assertLess(early[1], late[0])           # the bounds have moved on with the group
        middle = follow.box_at(0, 60_500)            # between two seconds'
        a, b = follow.box_at(0, 60_000), follow.box_at(0, 61_000)
        for k in range(4):
            self.assertAlmostEqual(middle.bounds[k], (a.bounds[k] + b.bounds[k]) / 2)
            self.assertNotEqual(a.bounds[k], b.bounds[k])
        # Before the first second's and after the last's: theirs
        self.assertEqual(follow.box_at(0, -5), follow.box_at(0, 0))
        self.assertEqual(follow.box_at(0, 10 ** 7), follow.box_at(0, 120_000))

    def test_the_boxes_are_the_ones_it_gave_before_it_had_bounds(self):
        """Whether a frame is followed, and each moment's box, come from
        the boxes alone: given fits with no bounds it gives the same boxes
        to the last digit, and no bounds."""
        _place, _boxes, follow, plain = self._walk()
        self.assertEqual(follow.gains, plain.gains)
        self.assertEqual(follow.usual_side(0), plain.usual_side(0))
        for t in (-5, 0, 999, 10_000, 60_000, 60_500, 61_000, 119_999, 120_000, 10 ** 7):
            self.assertEqual(follow.box_at(0, t).box, plain.box_at(0, t).box)
            self.assertIsNone(plain.box_at(0, t).bounds)
            self.assertIsNotNone(follow.box_at(0, t).bounds)

    def _by_hand(self, place, of):
        """The walk's fits worked out here from the places themselves, as
        the following view worked its boxes out before it had bounds: for
        each second the four edges *of* the places up to FOLLOW_WINDOW_MS
        either side, then each edge the mean of those of the seconds up to
        EASE_MS either side. (The edges of each second, the eased ones.)"""
        from gui import positions_trails as trails
        reach, ease = trails.FOLLOW_WINDOW_MS // 1000, trails.EASE_MS // 1000
        self.assertEqual((reach, ease), (10, 5))
        raw = []
        for k in range(121):
            places = [place(p, kk) for kk in range(max(0, k - reach), min(120, k + reach) + 1)
                      for p in range(4)]
            raw.append(tuple(of(*zip(*places))))
        eased = []
        for k in range(121):
            window = raw[max(0, k - ease):min(120, k + ease) + 1]
            eased.append(tuple(sum(edges[e] for edges in window) / len(window) for e in range(4)))
        return raw, eased

    def test_each_moments_box_and_bounds_are_those_of_the_places_round_it(self):
        """To the last digit, against the arithmetic written out here: the
        box as it was before this view had a fit of its own, the bounds by
        the same steps from where the same places stand on the tilted
        screen (not from the box's corners), both eased, between two
        seconds in step, and the first's and the last's outside them."""
        from gui import positions_canvas as pc
        from gui import positions_tilt as tilt
        place, boxes, follow, plain = self._walk()
        raw, eased = self._by_hand(place, old_box_of)
        raw_bounds, bounds = self._by_hand(place, lambda xs, ys: tilt.bounds_of(
            xs, ys, pc.FIT_LOW, pc.FIT_HIGH, pc.TILT_PAD, pc.MIN_SIDE))
        for second in (0, 3, 7, 10, 59, 60, 61, 114, 117, 120):
            fit = follow.box_at(0, second * 1000)
            self.assertEqual(fit, tilt.Fit(eased[second], bounds[second]), second)
            self.assertEqual(plain.box_at(0, second * 1000), tilt.Fit(eased[second]), second)
        # Near the fight's two ends the easing tells: the mean is not the second's own
        for second in (3, 117):
            self.assertGreater(abs(eased[second][1] - raw[second][1]), 1e-4)
            self.assertGreater(abs(bounds[second][1] - raw_bounds[second][1]), 1e-4)
        # The bounds are not those of the box's four corners
        corners = tilt.corner_bounds(eased[60])
        for edge in range(4):
            self.assertGreater(abs(corners[edge] - bounds[60][edge]), 0.003)
        for t in (60_250, 60_500, 3_999, 116_001):
            j, share = t // 1000, (t % 1000) / 1000
            fit = follow.box_at(0, t)
            for got, a, b in ((fit.box, eased[j], eased[j + 1]), (fit.bounds, bounds[j], bounds[j + 1])):
                self.assertEqual(got, tuple(p + (q - p) * share for p, q in zip(a, b)), t)
        self.assertEqual(follow.box_at(0, -5), tilt.Fit(eased[0], bounds[0]))
        self.assertEqual(follow.box_at(0, 10 ** 7), tilt.Fit(eased[120], bounds[120]))
        # The last second's, which holds the group's last place and not its first
        x, y = place(1, 118)
        u, _v = tilt.unit(x, y)
        self.assertTrue(eased[120][0] < x < eased[120][1] and bounds[120][0] < u < bounds[120][1])
        self.assertFalse(eased[0][0] < x < eased[0][1] or bounds[0][0] < u < bounds[0][1])
        # Whether the frame is followed, and by how much: from the boxes of each second
        whole = boxes[0].box
        side = max(whole[1] - whole[0], whole[3] - whole[2])
        gains = sorted(side / max(box[1] - box[0], box[3] - box[2]) for box in raw)
        self.assertEqual(follow.gains, {0: gains[60]})
        sides = sorted(max(box[1] - box[0], box[3] - box[2]) for box in eased)
        self.assertEqual(follow.usual_side(0), sides[60])

    def test_bounds_for_every_second_or_for_none(self):
        """Fits of which some have no bounds: the following view gives the
        boxes, and no bounds at all."""
        from gui import positions_tilt as tilt
        from gui.positions_canvas import FIT_KINDS, box_of, fit_boxes
        from gui.positions_trails import FollowView
        from tests.unit.test_positions_trails import FakeTrack, states_of, walk
        place, _boxes, follow, _plain = self._walk()
        tracks = [FakeTrack(walk([place(p, k) for k in range(121)], every=1000), key=str(p))
                  for p in range(4)]
        states = states_of(tracks, 0, 120_000)

        def some(xs, ys):
            fit = box_of(xs, ys)
            return fit if min(xs) > 0.5 else tilt.Fit(fit.box)
        mixed = FollowView(states, fit_boxes(states), some, FIT_KINDS)
        for t in (0, 30_000, 60_000, 90_000, 120_000):
            self.assertEqual(mixed.box_at(0, t), tilt.Fit(follow.box_at(0, t).box))

    def _moving(self, places, t=0):
        """A scene of a moment of a frame the view follows, fitted to
        *places*: its box and its bounds are the moment's own."""
        from gui.positions_canvas import Scene, box_of
        fit = box_of(*zip(*places))
        units = tuple(player(n, x, y) for n, (x, y) in enumerate(places[:4], start=1))
        return Scene(t, 0, "Map", fit.box, units, (), None, fit.bounds, True)

    def test_a_moved_view_that_follows_keeps_its_shift_across_the_switch(self):
        """The reader's zoom and shift ride along with the group's fit, of
        this view or the other, and the two fits' middles lie another way
        apart at each moment (0.1 of the map along each of its axes in the
        first here, nothing in the second). So the switch leaves the shift
        as it stands: a shift changed by that way at one moment stayed off
        by it at the next, and the group left the picture. Switched back at
        a later moment, the view from above is the one of a canvas that was
        never switched."""
        from PySide6.QtCore import QPointF

        from gui import positions_tilt as tilt
        from gui.positions_canvas import PositionsCanvas
        first, later = self._moving(LOPSIDED), self._moving(ground(0.3, 0.05, at=(0.6, 0.45)), t=5_000)
        apart = [math.dist(tilt.middle_of(scene.bounds), ((scene.box[0] + scene.box[1]) / 2,
                                                          (scene.box[2] + scene.box[3]) / 2))
                 for scene in (first, later)]
        self.assertAlmostEqual(apart[0], 0.1 * math.sqrt(2), places=6)
        self.assertAlmostEqual(apart[1], 0.0, places=6)
        canvases = []
        for _ in range(2):
            canvas = PositionsCanvas()
            self.addCleanup(canvas.deleteLater)
            canvas.resize(600, 400)
            canvas.set_scene(first)
            canvas.zoom_by(2, QPointF(100, 80))
            canvas.pan_by(33, -21)
            canvases.append(canvas)
        canvas, never = canvases
        zoom, shift = canvas.zoom(), canvas.shift()
        told = []
        canvas.view_changed.connect(lambda: told.append(1))
        canvas.set_isometric(True)
        self.assertEqual((canvas.zoom(), canvas.shift()), (zoom, shift))
        # From this view's own middle: as far from the group's as it was
        self.assertEqual(canvas.projection(), tilt.fit_bounds(first.bounds, 600, 400, canvas.margin(),
                                                              zoom, shift))
        for scene in (later, first, later):
            canvas.set_scene(scene)
            never.set_scene(scene)
            self.assertEqual((canvas.zoom(), canvas.shift()), (zoom, shift))
            # As far from the middle of the moment's group as the reader put it
            middle = tilt.middle_of(scene.bounds)
            for got, want in zip(canvas.projection().map_of(300, 200),
                                 (middle[0] + shift[0], middle[1] + shift[1])):
                self.assertAlmostEqual(got, want, places=9)
            canvas.set_isometric(False)
            self.assertEqual((canvas.zoom(), canvas.shift()), (zoom, shift))
            self.assertEqual(canvas.transform(), never.transform())
            self.assertEqual(canvas.transform(), old_transform(canvas))
            canvas.set_isometric(True)
            self.assertEqual(canvas.shift(), shift)
        self.assertEqual(told, [])
        # A fit that holds still is another matter: there the place in the middle stays
        canvas.set_isometric(False)
        canvas.set_scene(first._replace(moving=False))
        place = canvas.projection().map_of(300, 200)
        canvas.set_isometric(True)
        self.assertNotEqual(canvas.shift(), shift)
        for got, want in zip(canvas.projection().point(*place), (300, 200)):
            self.assertAlmostEqual(got, want, places=6)


    def test_the_canvas_fits_the_moments_bounds(self):
        """The group of the moment is in the picture, clear of its edge and
        round its middle, and larger than in the fight's own fit."""
        from gui.positions_canvas import PositionsCanvas, Scene
        place, boxes, follow, _plain = self._walk()
        scales = []
        for fit in (follow.box_at(0, 60_000), boxes[0]):
            canvas = PositionsCanvas()
            self.addCleanup(canvas.deleteLater)
            canvas.resize(627, 711)
            units = tuple(player(p + 1, *place(p, 60)) for p in range(4))
            canvas.set_scene(Scene(60_000, 0, "Map", fit.box, units, (), None, fit.bounds))
            canvas.set_isometric(True)
            self.assertEqual(canvas.view_bounds(), fit.bounds)
            margin = canvas.margin()
            for item in canvas.placed():
                self.assertFalse(item.pinned)
                self.assertTrue(margin < item.point.x() < 627 - margin)
                self.assertTrue(margin < item.point.y() < 711 - margin)
            if not scales:      # the moment's own fit: the group round the canvas's middle
                xs, ys = zip(*((item.point.x(), item.point.y()) for item in canvas.placed()))
                self.assertLess(abs(sum(xs) / 4 - 627 / 2), 627 * 0.15)
                self.assertLess(abs(sum(ys) / 4 - 711 / 2), 711 * 0.15)
            scales.append(canvas.transform()[0])
        self.assertGreater(scales[0], 3 * scales[1])


# ------------------------------------------------------------- the depth --

class TestFarToNear(IsoTestCase):

    def _units(self):
        from gui.positions_canvas import MARK_ADD, MARK_BOSS
        # Lower on the tilted screen, so nearer, is further east and south
        return [player(1, 0.8, 0.8), player(2, 0.2, 0.2), player(3, 0.6, 0.3), player(4, 0.3, 0.5),
                unit("boss", MARK_BOSS, 0.5, 0.5),
                unit("a", MARK_ADD, 0.9, 0.9), unit("b", MARK_ADD, 0.1, 0.4), unit("c", MARK_ADD, 0.5, 0.1)]

    def test_within_a_kind_from_the_top_of_the_canvas_down(self):
        canvas = self._canvas(self._units())
        self.assertEqual(self._keys(canvas), ["b", "c", "a", "boss", "2", "4", "3", "1"])
        heights = {item.unit.key: item.point.y() for item in canvas.placed()}
        for kind in (("b", "c", "a"), ("2", "4", "3", "1")):
            self.assertEqual(sorted(kind, key=heights.get), list(kind))
        # The nearest of all is an add, the farthest a player: a kind is not
        # drawn over another for being nearer
        self.assertEqual(max(heights, key=heights.get), "a")
        self.assertEqual(min(heights, key=heights.get), "2")

    def test_seen_from_above_the_order_is_the_moments(self):
        canvas = self._canvas(self._units(), tilted=False)
        self.assertEqual(self._keys(canvas), ["a", "b", "c", "boss", "1", "2", "3", "4"])

    def test_the_canvass_own_rules_for_a_kind_come_first(self):
        """The selected unit over all, a ticked one over its kind, the living
        over the dead: far to near among the marks those leave equal."""
        from gui.positions_canvas import DEAD
        from gui.positions_ticks import follow_of
        canvas = self._canvas(self._units(), selected="4")
        self.assertEqual(self._keys(canvas), ["b", "c", "a", "boss", "2", "3", "1", "4"])
        canvas.set_followed({"3": follow_of(0, False), "b": follow_of(1, False)})
        self.assertEqual(self._keys(canvas), ["c", "a", "b", "boss", "2", "1", "3", "4"])
        units = [u._replace(look=DEAD) if u.key == "1" else u for u in self._units()]
        canvas = self._canvas(units)
        self.assertEqual(self._keys(canvas), ["b", "c", "a", "boss", "1", "2", "4", "3"])

    def test_a_ticked_boss_stays_under_the_players_who_stand_on_it(self):
        """test_positions_ticks_gui's moment: the kinds' order is the flat
        view's."""
        from PySide6.QtCore import QPointF

        from gui.positions_canvas import MARK_ADD, MARK_BOSS
        from gui.positions_ticks import follow_of
        units = (player(1, 0.5, 0.5), player(2, 0.8, 0.8), unit("boss", MARK_BOSS, 0.5, 0.5),
                 unit("add", MARK_ADD, 0.2, 0.2), unit("other", MARK_ADD, 0.3, 0.2))
        for tilted in (False, True):
            canvas = self._canvas(units, size=(400, 400), tilted=tilted)
            canvas.set_followed({"boss": follow_of(0, False), "add": follow_of(1, False),
                                 "1": follow_of(2, False)})
            self.assertEqual(self._keys(canvas), ["other", "add", "boss", "2", "1"], tilted)
            canvas.set_followed({"boss": follow_of(0, False)})
            centre = next(item.point for item in canvas.placed() if item.unit.key == "1")
            self.assertEqual(canvas.unit_at(QPointF(centre).toPoint()).unit.key, "1")

    def test_a_click_finds_the_nearer_of_two_marks(self):
        """What is painted on top: the later of the moment seen from above,
        the nearer here."""
        from PySide6.QtCore import QPointF

        from gui.positions_canvas import MARK_ADD
        units = [unit("near", MARK_ADD, 0.505, 0.505), unit("far", MARK_ADD, 0.5, 0.5)]
        for tilted, found in ((False, "far"), (True, "near")):
            canvas = self._canvas(units, tilted=tilted)
            a, b = (item.point for item in canvas.placed())
            self.assertLess(math.hypot(a.x() - b.x(), a.y() - b.y()), 4)
            between = QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)
            self.assertEqual(canvas.unit_at(between).unit.key, found)
            self.assertEqual(self._keys(canvas)[-1], found)


class TestTheNames(IsoTestCase):
    """A name takes the first free side of its mark, so the order the names
    are placed in decides the side: the flat view's order, not far to near."""

    def _above(self, canvas) -> dict:
        """Whether each named unit's name is over its mark's middle, by the
        unit's key, as one grab of the canvas places them."""
        placed, real = [], canvas._place

        def record(width, height, around, taken, *sides):
            box = real(width, height, around, taken, *sides)
            placed.append((around.center(), box.center()))
            return box
        with mock.patch.object(canvas, "_place", record):
            canvas.grab()
        out = {}
        for item in canvas.placed():
            for around, name in placed:
                if math.hypot(around.x() - item.point.x(), around.y() - item.point.y()) < 1e-6:
                    out[item.unit.key] = name.y() < item.point.y()
        return out

    def test_two_bosses_names_keep_their_sides_as_one_passes_the_other(self):
        from gui.positions_canvas import MARK_BOSS
        for tilted in (True, False):
            nearest, sides = [], []
            for step in (-0.001, 0.001):    # the second boss a little farther, then a little nearer
                units = [unit("one", MARK_BOSS, 0.49, 0.51),
                         unit("two", MARK_BOSS, 0.51 + step, 0.49 + step)]
                canvas = self._canvas(units, box=(0.3, 0.7, 0.3, 0.7), size=(600, 500), tilted=tilted)
                nearest.append(self._keys(canvas)[-1])
                sides.append(self._above(canvas))
            self.assertEqual(nearest, ["one", "two"] if tilted else ["two", "two"])
            self.assertEqual(sorted(sides[0]), ["one", "two"])
            self.assertNotEqual(sides[0]["one"], sides[0]["two"])
            self.assertEqual(sides[0], sides[1], tilted)

    def test_at_the_canvass_foot_a_bosss_name_is_not_on_its_own_mark(self):
        """A boss near the canvas's foot with a player's mark over it: no
        room for its name above it, and below it the canvas's edge pushes
        the name back up, onto the boss's own mark. In this view that side
        is passed over and the name goes beside the boss. Seen from above
        it is where it always was, on the mark."""
        from PySide6.QtCore import QRectF

        from gui.positions_canvas import MARK_BOSS
        from gui.text_size import scaled_px
        for tilted in (True, False):
            view = self._canvas([], size=(600, 400), tilted=tilted).projection()
            for foot in (380, 372):
                units = [unit("boss", MARK_BOSS, *view.map_of(300, foot)),
                         player(1, *view.map_of(300, foot - 34))]
                canvas = self._canvas(units, size=(600, 400), tilted=tilted)
                placed, real = [], canvas._place

                def record(width, height, around, taken, *sides, placed=placed, real=real):
                    box = real(width, height, around, taken, *sides)
                    placed.append((QRectF(around), QRectF(box)))
                    return box
                with mock.patch.object(canvas, "_place", record):
                    canvas.grab()
                ((around, name),) = placed
                boss = next(item for item in canvas.placed() if item.unit.key == "boss")
                self.assertFalse(boss.pinned)
                self.assertEqual(around, canvas._extent(boss, canvas.radius()))
                gap = scaled_px(3)
                self.assertGreater(around.bottom() + gap + name.height(), 398)      # no room below
                above = QRectF(around.center().x() - name.width() / 2, around.top() - gap - name.height(),
                               name.width(), name.height())
                mark = next(item for item in canvas.placed() if item.unit.key == "1")
                self.assertTrue(above.intersects(canvas._extent(mark, canvas.radius())))    # nor above
                if tilted:
                    self.assertFalse(name.intersects(around), foot)
                    self.assertAlmostEqual(name.left(), around.right() + gap, places=6)
                    self.assertAlmostEqual(name.center().y(), around.center().y(), places=6)
                else:
                    self.assertTrue(name.intersects(around), foot)
                    self.assertAlmostEqual(name.bottom(), 398, places=6)
                    self.assertAlmostEqual(name.center().x(), around.center().x(), places=6)

    def _boss_name(self, canvas) -> tuple:
        """(the square of the boss's mark, its name's box, whether no side
        was free for it and it was moved off what it covered: _avoid), as
        one grab of the canvas places the name. No scene here has a badge,
        which is placed by _avoid too."""
        from PySide6.QtCore import QRectF
        placed, moved, place, avoid = [], [], canvas._place, canvas._avoid

        def record(width, height, around, taken, *sides):
            box = place(width, height, around, taken, *sides)
            placed.append((QRectF(around), QRectF(box)))
            return box

        def count(rect, taken, *soft):
            moved.append(QRectF(rect))
            return avoid(rect, taken, *soft)
        with mock.patch.object(canvas, "_place", record), mock.patch.object(canvas, "_avoid", count):
            canvas.grab()
        self.assertEqual(canvas.layout()[1], [])
        boss = next(item for item in canvas.placed() if item.unit.key == "boss")
        self.assertFalse(boss.pinned)
        square = canvas._extent(boss, canvas.radius())
        ((_around, name),) = [(around, name) for around, name in placed if around == square]
        return square, name, bool(moved)

    def test_at_the_canvass_top_and_in_its_corners_a_bosss_name_is_not_on_its_own_mark(self):
        """A boss alone at the canvas's top: the first side for its name,
        above, has no room, and the edge pushes the name back down onto the
        boss's own mark; in a top corner the canvas's side has pushed it
        along as well. In this view the name goes under the boss, 3 px
        clear of its mark, with nobody selected, with the boss selected and
        with a player far off selected. Seen from above it is on the mark,
        as it always was. At the foot, at both sides and in the lower
        corners the first side is free and both views take it."""
        from PySide6.QtCore import QRectF

        from gui.positions_canvas import MARK_BOSS
        from gui.text_size import scaled_px
        gap = scaled_px(3)
        places = (((300, 22), False), ((22, 22), False), ((578, 22), False), ((300, 378), True),
                  ((22, 200), True), ((578, 200), True), ((22, 378), True), ((578, 378), True))
        for tilted in (True, False):
            view = self._canvas([], size=(600, 400), tilted=tilted).projection()
            for at, room_above in places:
                for selected in (None, "boss", "1"):
                    units = [unit("boss", MARK_BOSS, *view.map_of(*at)), player(1, *view.map_of(300, 200))]
                    canvas = self._canvas(units, size=(600, 400), tilted=tilted, selected=selected)
                    square, name, moved = self._boss_name(canvas)
                    case = (tilted, at, selected)
                    self.assertFalse(moved, case)
                    self.assertTrue(QRectF(2, 2, 596, 396).contains(name), case)
                    self.assertLess(abs(name.center().x() - square.center().x()), name.width() / 2, case)
                    if room_above:
                        self.assertAlmostEqual(name.bottom(), square.top() - gap, places=6, msg=case)
                    elif tilted:
                        self.assertAlmostEqual(name.top(), square.bottom() + gap, places=6, msg=case)
                    else:
                        self.assertAlmostEqual(name.top(), 2, places=6, msg=case)
                    self.assertEqual(name.intersects(square), not (room_above or tilted), case)

    def test_with_no_side_free_a_bosss_name_is_moved_off_its_own_mark(self):
        """A boss at the canvas's top with a player's mark on its left, on
        its right and under it: no side has room for its name. In this view
        the name, which starts on the boss's own mark where the edge pushed
        it, is moved off it as off any other mark (_avoid), and lies on
        none of the boss. Seen from above the first side passes for free,
        as it always did, and the name is on the boss's mark."""
        from PySide6.QtCore import QRectF

        from gui.positions_canvas import MARK_BOSS
        from gui.text_size import scaled_px
        gap = scaled_px(3)
        for tilted in (True, False):
            view = self._canvas([], size=(600, 400), tilted=tilted).projection()
            units = [unit("boss", MARK_BOSS, *view.map_of(300, 22))]
            units += [player(n, *view.map_of(*at)) for n, at in enumerate(((255, 22), (345, 22), (300, 67)), start=1)]
            for selected in (None, "boss"):
                canvas = self._canvas(units, size=(600, 400), tilted=tilted, selected=selected)
                square, name, moved = self._boss_name(canvas)
                case = (tilted, selected, name)
                # Under the boss, on its right and on its left a player's mark is in the name's way
                marks = [canvas._extent(item, canvas.radius()) for item in canvas.placed() if item.unit.key != "boss"]
                width, height, middle = name.width(), name.height(), square.center()
                for side in (QRectF(middle.x() - width / 2, square.bottom() + gap, width, height),
                             QRectF(square.right() + gap, middle.y() - height / 2, width, height),
                             QRectF(square.left() - gap - width, middle.y() - height / 2, width, height)):
                    self.assertEqual(sum(side.intersects(mark) for mark in marks), 1, case)
                self.assertTrue(QRectF(2, 2, 596, 396).contains(name), case)
                self.assertEqual(moved, tilted, case)
                self.assertEqual(name.intersects(square), not tilted, case)
                if not tilted:
                    self.assertAlmostEqual(name.top(), 2, places=6, msg=case)

    def test_ticked_players_names_are_placed_in_the_moments_order(self):
        from gui.positions_ticks import follow_of
        for step, far_to_near in ((-0.001, ["2", "1", "3"]), (0.001, ["1", "2", "3"])):
            units = [player(1, 0.49, 0.51), player(2, 0.51 + step, 0.49 + step), player(3, 0.2, 0.2)]
            for tilted in (False, True):
                canvas = self._canvas(units, selected="3", tilted=tilted)
                canvas.set_followed({"1": follow_of(0, False), "2": follow_of(1, False)})
                self.assertEqual(self._keys(canvas), far_to_near if tilted else ["1", "2", "3"])
                self.assertEqual([item.unit.key for item in canvas.labelled()], ["1", "2", "3"])
        # And with no moment there is no name
        canvas.set_scene(None)
        self.assertEqual(canvas.labelled(), [])

    def test_ticked_names_are_placed_by_the_canvass_rules_first(self):
        """As seen from above: an add's name before the players', a dead
        player's before the living ones', and only then as the moment lists
        them, wherever they stand."""
        from gui.positions_canvas import DEAD, MARK_ADD
        from gui.positions_ticks import follow_of
        units = [player(1, 0.3, 0.7), player(2, 0.7, 0.6, look=DEAD), player(3, 0.2, 0.3),
                 unit("add", MARK_ADD, 0.8, 0.8)]
        for tilted, drawn in ((False, ["add", "2", "1", "3"]), (True, ["add", "2", "3", "1"])):
            canvas = self._canvas(units, tilted=tilted)
            canvas.set_followed({key: follow_of(k, False) for k, key in enumerate(("1", "2", "3", "add"))})
            self.assertEqual(self._keys(canvas), drawn)
            self.assertEqual([item.unit.key for item in canvas.labelled()], ["add", "2", "1", "3"])


# ------------------------------------------------------------- the icons --

class TestTheIcons(Icons, IsoTestCase):

    def _icons_painted(self, canvas):
        """(the picture of the icons alone on white, each drawImage's square
        and the painter's opacity at it)."""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QImage, QPainter

        class Recorder(QPainter):
            """A painter that notes what it is asked to draw: not a mock
            round the canvas's method, which would keep the painter."""

            def drawImage(self, *args):
                drawn.append((QRectF(args[0]), self.opacity()))
                return super().drawImage(*args)
        drawn = []
        image = QImage(canvas.size(), QImage.Format_RGB32)
        image.fill(0xffffff)
        painter = Recorder(image)
        canvas._paint_icons(painter, *canvas.layout())
        painter.end()
        return image, drawn

    def _close(self, image, at, colour, within=3):
        got = image.pixelColor(round(at.x()), round(at.y()))
        for channel, want in zip((got.red(), got.green(), got.blue()), colour):
            self.assertLessEqual(abs(channel - want), within, (got.name(), colour))

    def test_far_to_near_see_through_the_selected_last_and_in_full(self):
        from gui import positions_canvas as pc
        self.assertEqual(pc.ICON_OPACITY, 0.7)
        self.use(still={"@p1": solid(RED), "@p2": solid(GREEN), "@p3": solid(BLUE)})
        # 1 stands nearer than 2, their big icons one behind the other; 3,
        # the selected, apart and farthest
        canvas = self._canvas([player(1, 0.56, 0.56), player(2, 0.44, 0.44), player(3, 0.5, 0.1)],
                              selected="3")
        canvas.set_icon_size(400)
        boxes = {item.unit.key: box for item, _face, box in canvas.icon_boxes()}
        self.assertEqual(list(boxes), ["2", "1", "3"])
        image, drawn = self._icons_painted(canvas)
        self.assertEqual([box for box, _opacity in drawn], list(boxes.values()))
        self.assertEqual([round(opacity, 6) for _box, opacity in drawn], [0.7, 0.7, 1.0])
        both = boxes["1"] & boxes["2"]
        self.assertGreater(min(both.width(), both.height()), 10)
        self.assertFalse(both.intersects(boxes["3"]))
        see = 255 * 0.3     # what comes through an icon
        self._close(image, boxes["3"].center(), (0, 0, 255), 0)
        self._close(image, boxes["2"].topLeft() + type(both.center())(6, 6), (see, 255, see))
        self._close(image, boxes["1"].bottomRight() - type(both.center())(6, 6), (255, see, see))
        # The nearer over the farther, and that through it
        self._close(image, both.center(), (255 * 0.7 + see * 0.3, see, see * 0.3))

    def test_seen_from_above_they_are_painted_in_full_in_the_moments_order(self):
        self.use(still={"@p1": solid(RED), "@p2": solid(GREEN), "@p3": solid(BLUE)})
        canvas = self._canvas([player(1, 0.56, 0.56), player(2, 0.44, 0.44), player(3, 0.5, 0.1)],
                              selected="3", tilted=False)
        canvas.set_icon_size(400)
        boxes = {item.unit.key: box for item, _face, box in canvas.icon_boxes()}
        self.assertEqual(list(boxes), ["1", "2", "3"])
        image, drawn = self._icons_painted(canvas)
        self.assertEqual([opacity for _box, opacity in drawn], [1.0, 1.0, 1.0])
        both = boxes["1"] & boxes["2"]
        self.assertGreater(min(both.width(), both.height()), 10)
        self._close(image, both.center(), (0, 255, 0), 0)

    def test_a_trail_is_under_an_icon_here_and_over_it_seen_from_above(self):
        """By the pixels of the whole canvas: a trail across the middle of
        two icons of one flat colour. Here an icon is painted over the
        trail: the selected player's, in full, hides it, and through a
        ticked player's it shows at what an icon lets through. Seen from
        above the trail is painted over both icons, as it always was."""
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QPainterPath

        from gui import positions_canvas as pc
        from gui import positions_trails as trails
        from gui.positions_ticks import follow_of
        self.use(still={"@p1": solid(RED), "@p2": solid(RED)})
        ticked = follow_of(0, False)
        for tilted in (True, False):
            canvas = self._canvas([player(1, 0.25, 0.75), player(2, 0.75, 0.25)], size=(400, 400),
                                  selected="1", tilted=tilted)
            canvas.set_icon_size(400)
            canvas.set_followed({"2": ticked})
            boxes = {item.unit.key: box for item, _face, box in canvas.icon_boxes()}
            self.assertEqual(sorted(boxes), ["1", "2"])
            self.assertFalse(boxes["1"].intersects(boxes["2"]))
            view, strokes = canvas.projection(), []
            for key in ("2", "1"):      # the selected unit's last, as the canvas has them
                box = boxes[key]
                ends = [view.map_of(x, box.center().y()) for x in (box.left() - 15, box.right() + 15)]
                path = QPainterPath(QPointF(*ends[0]))
                path.lineTo(QPointF(*ends[1]))
                strokes.append((SimpleNamespace(key=key, mark=pc.MARK_PLAYER),
                                SimpleNamespace(paths={(trails.SOLID, trails.TAPER_BANDS - 1): path})))
            with mock.patch.object(canvas, "trail_strokes", lambda strokes=strokes: strokes):
                image = canvas.grab().toImage()
            ink, hue = canvas.colours()["ink"], ticked.colour
            see = 1 - pc.ICON_OPACITY
            want = {"1": ((255, 0, 0) if tilted else ink.getRgb()[:3]),
                    "2": (tuple(255 * pc.ICON_OPACITY * (k == 0) + see * channel
                                for k, channel in enumerate(hue.getRgb()[:3]))
                          if tilted else hue.getRgb()[:3])}
            for key, box in boxes.items():
                # The trail is 2.5 px wide round the square's middle row:
                # the pixel rows either side of it are wholly under it
                x, y = int(box.center().x()) + 9, int(box.center().y())
                self.assertEqual(box.center().y(), y)
                for row in (y - 1, y):
                    self._close(image, QPointF(x, row), want[key])
                # And off the trail the icon is the icon in both views
                if key == "1" or not tilted:
                    self._close(image, QPointF(x, y - 12), (255, 0, 0))

    def test_a_muted_icon_keeps_its_own_fading_under_the_views(self):
        """The dead player's picture is the muted one, kept as it is, and
        painted at the view's opacity like any other."""
        from gui import player_icons
        from gui.positions_canvas import DEAD
        self.use(still={"@p1": solid(RED), "@p2": solid(RED)})
        canvas = self._canvas([player(1, 0.7, 0.7, look=DEAD), player(2, 0.3, 0.3)])
        faces = {item.unit.key: (face, box) for item, face, box in canvas.icon_boxes()}
        self.assertTrue(faces["1"][0].muted)
        self.assertFalse(faces["2"][0].muted)
        image, drawn = self._icons_painted(canvas)
        self.assertEqual([round(opacity, 6) for _box, opacity in drawn], [0.7, 0.7])
        kept = player_icons.image(faces["1"][0], 1.0).pixelColor(8, 8)
        self.assertAlmostEqual(kept.alphaF(), player_icons.MUTED_OPACITY, delta=0.01)
        level = 255 - (255 - kept.red()) * kept.alphaF() * 0.7
        self._close(image, faces["1"][1].center(), (level, level, level))

    def _pile(self, tilted):
        self.use(still={"@p1": solid(RED), "@p2": solid(GREEN), "@p3": solid(BLUE), "@p4": solid(RED)})
        # Three standing close enough for a pile in both views, each a
        # little nearer than the one before, and one apart
        return self._canvas([player(1, 0.50, 0.50), player(2, 0.525, 0.485), player(3, 0.55, 0.47),
                             player(4, 0.9, 0.2)], size=(400, 400), tilted=tilted)

    def test_a_player_in_a_pile_has_an_icon_here_and_none_seen_from_above(self):
        canvas = self._pile(True)
        singles, (pile,) = canvas.layout()
        self.assertEqual([m.unit.key for m in pile.members], ["1", "2", "3"])
        boxes = {item.unit.key: (item, box) for item, _face, box in canvas.icon_boxes()}
        self.assertEqual(sorted(boxes), ["1", "2", "3", "4"])
        view, r = canvas.projection(), canvas.radius()
        for key, (item, box) in boxes.items():
            # Above the player's own place, as an icon stands above a mark
            x, y = view.point(item.unit.state.x, item.unit.state.y)
            self.assertEqual((item.point.x(), item.point.y()), (x, y))
            self.assertLess(abs(box.center().x() - x), 1.01, key)
            self.assertLessEqual(box.bottom(), y - r, key)
            self.assertNotIn((x, y), [(cell.x(), cell.y()) for cell in pile.cells])
        # And every one of them is painted
        _image, drawn = self._icons_painted(canvas)
        self.assertEqual(len(drawn), 4)
        self.assertEqual(sorted((box.x(), box.y()) for box, _o in drawn),
                         sorted((box.x(), box.y()) for _item, box in boxes.values()))
        # Whoever asks: the squares are those of the moment, not of the
        # marks handed over
        self.assertEqual(len(canvas.icon_boxes(singles)), 4)
        flat = self._pile(False)
        self.assertEqual([m.unit.key for m in flat.layout()[1][0].members], ["1", "2", "3"])
        self.assertEqual([item.unit.key for item, _face, _box in flat.icon_boxes()], ["4"])

    def _crowd(self, tilted, at=(0.5, 0.5), size=(400, 400)):
        """Eight players on one spot, whose badge has two rows and moves
        aside for the mark of the selected ninth among them, and a tenth
        apart."""
        self.use(still={f"@p{n}": solid((RED, GREEN, BLUE)[n % 3]) for n in range(1, 11)})
        x, y = at
        units = [player(n, x + 0.004 * n, y - 0.003 * n) for n in range(1, 9)]
        units += [player(9, x + 0.02, y - 0.01), player(10, 0.9, 0.5)]
        return self._canvas(units, size=size, selected="9", tilted=tilted)

    def _over_its_mark(self, canvas, item, box, size=100):
        """*box* is the square the canvas's rule gives *item*'s icon: over
        the middle of its own mark, clear of it."""
        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        gap, side = canvas.radius() + scaled_px(pc.ICON_GAP_PX), 2 * canvas.radius() * size / 100
        self.assertEqual((box.x(), box.y(), box.width(), box.height()),
                         (round(item.point.x() - side / 2), round(item.point.y() - gap - side), side, side),
                         item.unit.key)

    def test_every_icon_stands_over_its_own_mark_badge_or_none(self):
        """The squares are what they were before a badge kept off them: no
        icon moves for a badge, not a piled player's, not the selected
        player's among them, at any size. The badge is what moves: off the
        selected player's mark in the middle of the group, and to a spot
        clear of every icon."""
        for size in (100, 200, 400):
            canvas = self._crowd(True)
            canvas.set_icon_size(size)
            (pile,) = canvas.layout()[1]
            self.assertEqual(len(pile.members), 8)
            self.assertGreater(pile.rect.height(), 50)          # two rows
            boxes = {item.unit.key: (item, box) for item, _face, box in canvas.icon_boxes()}
            self.assertEqual(len(boxes), 10)
            self.assertEqual(list(boxes)[-1], "9")
            for item, box in boxes.values():
                self._over_its_mark(canvas, item, box, size)
            for key, (item, box) in boxes.items():
                self.assertFalse(box.intersects(pile.rect), (size, key))
            chosen = boxes["9"][0]
            self.assertFalse(pile.rect.intersects(canvas._extent(chosen, canvas.radius())))
            # Moved aside, it has its line to where its players stand
            self.assertFalse(pile.rect.contains(pile.centre))

    def test_a_badge_hangs_under_its_own_players_icons(self):
        """At its players' place, straight under it: its top a pixel under
        the foot of the lowest of their icons, whatever the icons' size, so
        it lies on none of them, and their place is still inside it."""
        self.use(still={f"@p{n}": solid((RED, GREEN, BLUE)[n % 3]) for n in range(1, 11)})
        units = [player(n, 0.5 + 0.004 * n, 0.5 - 0.003 * n) for n in range(1, 9)]
        units.append(player(10, 0.9, 0.2))      # far off: no icon of another near the badge
        flat = self._canvas(units, size=(400, 400), tilted=False)
        (at_its_place,) = flat.layout()[1]
        for size in (100, 200, 400):
            canvas = self._canvas(units, size=(400, 400))
            canvas.set_icon_size(size)
            (pile,) = canvas.layout()[1]
            self.assertEqual(len(pile.members), 8)
            self.assertEqual((pile.rect.width(), pile.rect.height()),
                             (at_its_place.rect.width(), at_its_place.rect.height()))
            boxes = {item.unit.key: box for item, _face, box in canvas.icon_boxes()}
            feet = [boxes[member.unit.key].bottom() for member in pile.members]
            for member in pile.members:
                self.assertFalse(boxes[member.unit.key].intersects(pile.rect), (size, member.unit.key))
                self.assertLess(boxes[member.unit.key].bottom(), member.point.y())
            self.assertEqual(pile.rect.top(), max(feet) + 1)
            self.assertAlmostEqual(pile.rect.center().x(), pile.centre.x(), delta=0.5)
            self.assertTrue(pile.rect.contains(pile.centre))
            # Lower than a badge round its players' place, which lay on them
            round_it = pile.centre.y() - pile.rect.height() / 2
            self.assertGreater(pile.rect.top(), round_it + 5)
            self.assertLess(round_it, min(feet))
        # Seen from above a badge is round its players' place, as it was
        self.assertAlmostEqual(at_its_place.rect.center().y(), at_its_place.centre.y(), delta=0.5)
        self.assertAlmostEqual(at_its_place.rect.center().x(), at_its_place.centre.x(), delta=0.5)

    def test_a_badge_of_players_without_icons_stays_round_their_place(self):
        """Nothing to hang under: the badge is where it was."""
        units = [player(n, 0.5 + 0.004 * n, 0.5 - 0.003 * n) for n in range(1, 9)]
        canvas = self._canvas(units, size=(400, 400))
        (pile,) = canvas.layout()[1]
        self.assertEqual(canvas.icon_boxes(), [])
        self.assertAlmostEqual(pile.rect.center().y(), pile.centre.y(), delta=0.5)
        self.assertAlmostEqual(pile.rect.center().x(), pile.centre.x(), delta=0.5)

    def _poked(self, bite):
        """The three of _pile with their badge, and a fourth player whose
        icon's top left corner stands *bite* px into the bottom right corner
        of where that badge hangs: (the canvas, the badge's box with the
        fourth far off, the fourth's icon's square)."""
        from PySide6.QtCore import QRectF

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        alone = self._pile(True)
        alone.set_icon_size(200)
        (pile,) = alone.layout()[1]
        hung, side = pile.rect, round(pc.ICON_RADII * alone.radius() * 200 / 100)
        gap = alone.radius() + scaled_px(pc.ICON_GAP_PX)
        left, top = math.floor(hung.right()) - bite, math.floor(hung.bottom()) - bite
        place = alone.projection().map_of(left + side / 2, top + side + gap)
        units = [u for u in alone.scene().units if u.key != "4"] + [player(4, *place)]
        canvas = self._canvas(units, size=(400, 400))
        canvas.set_icon_size(200)
        square = next(box for item, _face, box in canvas.icon_boxes() if item.unit.key == "4")
        self.assertEqual(square, QRectF(left, top, side, side))
        return canvas, hung, square

    def test_a_badge_stays_on_the_corner_of_an_icon_and_takes_the_click_there(self):
        """Another player's icon a few pixels into the badge's corner: the
        badge does not leave its players' place for that (a sixteenth of
        the icon weighs as a sixteenth of BADGE_ICON_WAY_PX, 5 px, and the
        step aside is 11). It is painted over the icon, so a click there
        finds the badge, its bare edge or the last of its players, and
        beside it the icon's player."""
        from PySide6.QtCore import QPointF, Qt
        canvas, hung, square = self._poked(8)
        (pile,) = canvas.layout()[1]
        self.assertEqual(pile.rect, hung)
        both = pile.rect & square
        self.assertEqual((both.width(), both.height()), (8, 8))
        told = []
        canvas.unit_clicked.connect(told.append)
        inside = canvas._found_at(both.topLeft() + QPointF(1, 1))
        self.assertEqual((inside[0].unit.key, inside[1]), ("3", False))
        on_both = both.bottomRight() - QPointF(1, 1)
        self.assertEqual(canvas._found_at(on_both), (None, False))
        mouse(canvas, "press", on_both)
        mouse(canvas, "release", on_both, buttons=Qt.NoButton)
        self.assertEqual(told, [])
        beside = QPointF(pile.rect.right() + 3, both.center().y())
        self.assertTrue(square.contains(beside))
        item, by_icon = canvas._found_at(beside)
        self.assertEqual((item.unit.key, by_icon), ("4", True))
        mouse(canvas, "press", beside)
        mouse(canvas, "release", beside, buttons=Qt.NoButton)
        self.assertEqual(told, ["4"])

    def test_a_badge_steps_off_an_icon_that_is_well_into_it(self):
        """The same icon 16 px into the badge: a quarter of it, which weighs
        as 21 px of way, more than the 19 px of the step aside. The badge
        steps off it, beside it, and stays off its own players' icons. And
        24 px into the badge, over half of the icon, 48 px of way: that step
        is 27 px, the 24 and the 3 px kept clear. It is within
        BADGE_REACH_PX, and the badge takes it too (with a reach of 24 px it
        stayed on that icon)."""
        from gui.text_size import scaled_px
        for bite in (16, 24):
            canvas, hung, square = self._poked(bite)
            (pile,) = canvas.layout()[1]
            self.assertNotEqual(pile.rect, hung)
            for item, _face, box in canvas.icon_boxes():
                self.assertFalse(box.intersects(pile.rect), (bite, item.unit.key))
            # Beside the icon, at the height it hung at
            self.assertEqual(pile.rect.top(), hung.top())
            self.assertAlmostEqual(pile.rect.right(), square.left() - scaled_px(3), places=6)
            self.assertEqual(hung.left() - pile.rect.left(), bite + 3)
            both = hung & square
            self.assertEqual(both.width() * both.height() > square.width() * square.height() / 2, bite == 24)

    def _beside_eight(self, across):
        """Eight players close together, whose badge has two rows and hangs
        under their icons, and a ninth whose icon at 4 times stands on that
        badge's lower right corner, *across* px into its width and 56 px
        into its height: (the canvas, the badge's box with the ninth far
        off, the ninth's icon's square). The ninth's mark is under their
        icon, clear of the badge."""
        from PySide6.QtCore import QRectF

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        self.use(still={f"@p{n}": solid((RED, GREEN, BLUE)[n % 3]) for n in range(1, 10)})
        eight = [player(n, 0.5 + 0.004 * n, 0.5 - 0.003 * n) for n in range(1, 9)]
        alone = self._canvas([*eight, player(9, 0.9, 0.2)], size=(400, 400))
        alone.set_icon_size(400)
        (pile,) = alone.layout()[1]
        hung, side = pile.rect, round(pc.ICON_RADII * alone.radius() * 400 / 100)
        gap = alone.radius() + scaled_px(pc.ICON_GAP_PX)
        left, top = hung.right() - across, hung.bottom() - 56
        place = alone.projection().map_of(left + side / 2, top + side + gap)
        canvas = self._canvas([*eight, player(9, *place)], size=(400, 400))
        canvas.set_icon_size(400)
        square = next(box for item, _face, box in canvas.icon_boxes() if item.unit.key == "9")
        self.assertEqual(square, QRectF(left, top, side, side))
        return canvas, hung, square

    def test_a_badge_does_not_go_far_for_an_icon(self):
        """A badge of eight, two rows, 128 px by 72, and a ninth player's
        icon at 4 times, 64 px a side, 56 px of its height on the badge's
        right end. With 36 px of the badge's width on the icon, half the
        icon is under the badge: 36 x 56 of its 64 x 64 is 0.49, which
        weighs as 42 px of way. The step aside is those 36 px, the 3 px kept
        clear, and the part of a pixel its players' middle has over the
        badge's whole pixels: within 40, BADGE_REACH_PX. The badge takes it.
        With 38 px on the icon the step is 41 px, past its reach, though
        that much of the icon weighs as 44 px. The badge stays with its
        players, painted over the icon, and takes the click there."""
        from PySide6.QtCore import QPointF

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        self.assertEqual(pc.BADGE_REACH_PX, 40)
        for across in (36, 38):
            canvas, hung, square = self._beside_eight(across)
            singles, (pile,) = canvas.layout()
            self.assertEqual(len(pile.members), 8)
            self.assertEqual((hung.width(), hung.height()), (128, 72))
            both = hung & square
            self.assertEqual((both.width(), both.height()), (across, 56))
            weight = pc.BADGE_ICON_WAY_PX * both.width() * both.height() / (64 * 64)
            aside = hung.right() - (square.left() - scaled_px(3))
            self.assertEqual(aside, across + 3)
            self.assertTrue(aside < weight < aside + 4, across)
            # The ninth's own mark is under the badge's foot: nothing but the icon is in its way
            (ninth,) = [item for item in singles if item.unit.key == "9"]
            self.assertGreater(canvas._extent(ninth, canvas.radius()).top(), hung.bottom())
            if across == 36:
                self.assertEqual(pile.rect, hung.translated(-aside, 0))
                for item, _face, box in canvas.icon_boxes():
                    self.assertFalse(box.intersects(pile.rect), item.unit.key)
                continue
            self.assertEqual(pile.rect, hung)
            self.assertTrue(pile.rect.contains(pile.centre))
            # What is found there is the badge's: a mark in it or nothing, not the icon
            found, by_icon = canvas._found_at(QPointF(both.center()))
            self.assertFalse(by_icon)
            self.assertIn(found.unit.key if found else None, (None, *"12345678"))

    def test_a_nearer_players_icon_stays_over_their_own_mark(self):
        """One player nearer than a group, their big icon reaching up to
        where the group's badge hangs: the icon is not moved, not onto the
        badge, where it read as one of the group, and a step of the player
        moves it by that step. The badge does not move either: clear of the
        icon is 79 px to the side, across the group, so it stays where it
        hangs with that player far off, painted over the icon."""
        self.use(still={f"@p{n}": solid(RED) for n in range(1, 6)})
        tops = []
        for down in (0.4, 0.42):
            units = [player(n, 0.5 + 0.002 * n, 0.5 - 0.002 * n) for n in range(1, 5)]
            far = self._canvas([*units, player(5, 0.9, 0.2)], size=(400, 400))
            far.set_icon_size(400)
            (hung,) = far.layout()[1]
            units.append(player(5, 0.5 + down, 0.5 + down))
            canvas = self._canvas(units, size=(400, 400))
            canvas.set_icon_size(400)
            singles, (pile,) = canvas.layout()
            self.assertEqual([m.unit.key for m in pile.members], ["1", "2", "3", "4"])
            boxes = {found[0].unit.key: found for found in canvas.icon_boxes()}
            item, _face, box = boxes["5"]
            self.assertIn(item, singles)
            # 60 to 90 px under the group's place, which the icon's square reaches
            self.assertTrue(60 < item.point.y() - pile.centre.y() < 90)
            self.assertTrue(box.top() < pile.centre.y() + 2 * canvas.radius() < box.bottom())
            self._over_its_mark(canvas, item, box, 400)
            self.assertEqual(pile.rect, hung.rect)
            self.assertTrue(pile.rect.contains(pile.centre))
            for key, (_item, _face, square) in boxes.items():
                self.assertEqual(square.intersects(pile.rect), key == "5", key)
            # As wide as the icon and over 20 px deep: the badge is on top there
            both = pile.rect & box
            self.assertTrue(both.width() == box.width() and both.height() > 20)
            found, by_icon = canvas._found_at(both.center())
            self.assertFalse(by_icon)
            self.assertIn(found.unit.key if found else None, (None, "1", "2", "3", "4"))
            tops.append((box.y(), item.point.y()))
        (first, at), (second, then) = tops
        self.assertAlmostEqual(second - first, then - at, delta=1.0)

    def test_at_the_canvass_top_an_icon_goes_under_its_mark(self):
        """Where an icon has no room over its mark it goes under the mark,
        as seen from above, a badge there or none. The badge is not hung
        under icons that stand under their marks: round its players' place
        it is kept inside the canvas, its top at 2 px, on the selected
        player's mark. That mark's foot is at 44.8 px and sends the badge 3
        px under it, to 47.8, in whole pixels 48: 45.8 px down, and onto all
        nine icons. Clear of them is 3 px under the feet of seven of them (two end a pixel
        lower). Under icons 16 px a side, which end at 63 px, that is at
        66, and under icons of 32 px, down to 79, at 82: 18.2 and 34.2 px
        further than the mark alone sends the badge, within its reach, and
        it goes there. Under icons of 64 px, down to 111, it is at 114,
        66.2 px further and past its reach. Within it there is the spot
        beside the selected player's mark, against the canvas's top: 83.3
        px to the side (half the badge, half the mark, the 3 px kept clear
        and the third of a pixel between the two middles), 37.5 px further
        than the 45.8. There the badge has the top corners of the nine
        icons under it, three quarters of one icon in all, where under the
        mark it had over 8.8 icons: it goes there."""
        from PySide6.QtCore import QRectF

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        for size, foot, further in ((100, 63, 18.2), (200, 79, 34.2), (400, 111, 66.2)):
            under = size < 400          # under the icons is within its reach
            # A wide canvas: the map's north-west corner is at its top margin
            canvas = self._crowd(True, at=(0.02, 0.05), size=(500, 220))
            canvas.set_icon_size(size)
            singles, (pile,) = canvas.layout()
            (by_marks,) = by_the_marks_alone(canvas)
            boxes = {item.unit.key: (item, box) for item, _face, box in canvas.icon_boxes()}
            self.assertEqual(len(boxes), 10)
            gap, side = canvas.radius() + scaled_px(pc.ICON_GAP_PX), 2 * canvas.radius() * size / 100
            for key in "123456789":
                item, box = boxes[key]
                self.assertLess(item.point.y() - gap - side, 0, key)
                self.assertEqual((box.x(), box.y()), (round(item.point.x() - side / 2),
                                                      round(item.point.y() + gap)), key)
                self.assertEqual(box.intersects(pile.rect), not under, (size, key))
                self.assertTrue(box.intersects(by_marks.rect), (size, key))
            chosen = next(item for item in singles if item.unit.key == "9")
            mark = canvas._extent(chosen, canvas.radius())
            self.assertAlmostEqual(mark.bottom(), 44.8, places=6)
            self.assertLess(pile.centre.y() - 72 / 2, 2)
            self.assertEqual((by_marks.rect.width(), by_marks.rect.height()), (128, 72))
            # Where the mark sends it, before it goes to a whole pixel
            left, top = pile.centre.x() - 128 / 2, mark.bottom() + scaled_px(3)
            self.assertAlmostEqual(top - 2, 45.8, places=6)
            self.assertEqual((by_marks.rect.left(), by_marks.rect.top()), (round(left), round(top)))
            feet = sorted(boxes[key][1].bottom() for key in "123456789")
            self.assertEqual((feet[0], feet[6], feet[7], feet[8]), (foot, foot, foot + 1, foot + 1))
            self.assertAlmostEqual(feet[0] + scaled_px(3) - top, further, places=6)
            if under:
                self.assertEqual(pile.rect.top(), feet[0] + scaled_px(3))
                self.assertEqual(pile.rect.left(), by_marks.rect.left())
                continue
            # Beside the selected player's mark, on its left, against the canvas's top
            beside = QRectF(mark.left() - scaled_px(3) - 128, 2, 128, 72)
            aside = left - beside.left()
            self.assertAlmostEqual(aside, 64 + 16 + 3 + pile.centre.x() - chosen.point.x(), places=6)
            self.assertTrue(83 < aside < 83.5 and 37 < aside - 45.8 < 38)
            self.assertEqual(pile.rect, beside)
            self.assertFalse(pile.rect.intersects(mark))

            def icons_under(rect, boxes=boxes, side=side):
                return sum((rect & box).width() * (rect & box).height() / (side * side)
                           for _item, box in (boxes[key] for key in "123456789"))
            # At most 18 px by 27 of each icon there, 0.12 of it
            self.assertTrue(0.7 < icons_under(beside) < 0.8 < 9 * 18 * 27 / (64 * 64))
            self.assertGreater(icons_under(by_marks.rect), 8.8)
            # The like spot on the mark's right is two thirds of a pixel
            # nearer and has a little more of the icons under it: more in
            # all, a whole icon weighed as BADGE_ICON_WAY_PX of way
            right = QRectF(mark.right() + scaled_px(3), 2, 128, 72)
            way = right.left() - left
            self.assertTrue(82.5 < way < aside)
            self.assertLess(aside + pc.BADGE_ICON_WAY_PX * icons_under(beside),
                            way + pc.BADGE_ICON_WAY_PX * icons_under(right))

    def test_seen_from_above_an_icon_stays_where_it_was_badge_or_none(self):
        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        canvas = self._crowd(False)
        (pile,) = canvas.layout()[1]
        self.assertEqual(len(pile.members), 8)
        boxes = {item.unit.key: (item, box) for item, _face, box in canvas.icon_boxes()}
        self.assertEqual(sorted(boxes), ["10", "9"])
        gap, side = canvas.radius() + scaled_px(pc.ICON_GAP_PX), 2 * canvas.radius()
        item, box = boxes["9"]
        self.assertTrue(box.intersects(pile.rect))
        self.assertEqual((box.x(), box.y()), (round(item.point.x() - side / 2),
                                              round(item.point.y() - gap - side)))

    def test_a_click_on_a_piled_players_icon_selects_that_player(self):
        from PySide6.QtCore import QPointF, Qt

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        canvas = self._pile(True)
        (pile,) = canvas.layout()[1]
        boxes = {item.unit.key: box for item, _face, box in canvas.icon_boxes()}
        self.assertEqual(list(boxes), ["1", "2", "3", "4"])     # far to near
        # The icons of the three lie over one another: a point that 1's
        # alone holds, one of 1's and 2's, and one of 2's and 3's
        points = {"1": (QPointF(boxes["1"].left() + 2, boxes["1"].center().y()), ["1"]),
                  "2": (QPointF(boxes["3"].left() - 2, boxes["2"].center().y()), ["1", "2"]),
                  "3": (boxes["3"].center(), ["2", "3"])}
        told = []
        canvas.unit_clicked.connect(told.append)
        for key, (at, holding) in points.items():
            # The one painted last, the nearest, is the one found
            self.assertEqual([k for k, box in boxes.items() if box.contains(at)], holding)
            self.assertFalse(pile.rect.contains(at))
            item, by_icon = canvas._found_at(at)
            self.assertEqual((item.unit.key, by_icon), (key, True))
            mouse(canvas, "press", at)
            self.assertEqual(told, [])          # a drag's until it is let go
            mouse(canvas, "release", at, buttons=Qt.NoButton)
            self.assertEqual(told.pop(), key)
        # Their marks in the badge are theirs as before
        for member, cell in zip(pile.members, pile.cells):
            self.assertEqual(canvas._found_at(cell)[0].unit.key, member.unit.key)
            self.assertFalse(canvas._found_at(cell)[1])
        # Seen from above a piled player has no icon to click, where one
        # would have its middle
        flat = self._pile(False)
        ((pile,),) = flat.layout()[1:]
        for member in pile.members:
            above = QPointF(member.point.x(), member.point.y() - 2 * flat.radius() - scaled_px(pc.ICON_GAP_PX))
            self.assertFalse(pile.rect.contains(above))
            self.assertEqual(flat._found_at(above), (None, False))

    def test_a_click_on_an_icon_selects_its_player_in_both_views(self):
        from PySide6.QtCore import Qt
        self.use(still={"@p1": solid(RED), "@p2": solid(GREEN)})
        for tilted in (False, True):
            canvas = self._canvas([player(1, 0.3, 0.3), player(2, 0.7, 0.6)], tilted=tilted)
            canvas.set_icon_size(300)
            told = []
            canvas.unit_clicked.connect(told.append)
            for key in ("1", "2"):
                box = next(box for item, _face, box in canvas.icon_boxes() if item.unit.key == key)
                item, by_icon = canvas._found_at(box.center())
                self.assertEqual((item.unit.key, by_icon), (key, True), tilted)
                mouse(canvas, "press", box.center())
                mouse(canvas, "release", box.center(), buttons=Qt.NoButton)
                self.assertEqual(told.pop(), key)

    def test_a_click_finds_the_icon_painted_on_top(self):
        """Where two icons lie over each other: the nearer player's here,
        the later of the moment's seen from above; the selected player's
        before both."""
        self.use(still={"@p1": solid(RED), "@p2": solid(GREEN), "@p3": solid(BLUE)})
        units = [player(1, 0.56, 0.56), player(2, 0.44, 0.44), player(3, 0.5, 0.1)]
        for tilted, found in ((False, "2"), (True, "1")):
            canvas = self._canvas(units, tilted=tilted)
            canvas.set_icon_size(400)
            boxes = {item.unit.key: box for item, _face, box in canvas.icon_boxes()}
            both = boxes["1"] & boxes["2"]
            self.assertGreater(min(both.width(), both.height()), 10)
            self.assertEqual(canvas.unit_at(both.center()).unit.key, found, tilted)
        canvas = self._canvas(units, selected="2")
        canvas.set_icon_size(400)
        self.assertEqual([item.unit.key for item, _f, _b in canvas.icon_boxes()], ["3", "1", "2"])
        self.assertEqual(canvas.unit_at(both.center()).unit.key, "2")

    def test_a_player_pinned_to_the_edge_has_an_icon_too(self):
        self.use(still={"@p1": solid(RED), "@p2": solid(RED)})
        canvas = self._canvas([player(1, 0.5, 0.5), player(2, 0.5, -3.0)])
        self.assertTrue(next(item for item in canvas.placed() if item.unit.key == "2").pinned)
        self.assertEqual(sorted(item.unit.key for item, _f, _b in canvas.icon_boxes()), ["1", "2"])

    def test_a_big_icon_is_whole_inside_the_canvas_in_both_views(self):
        """At 400% an icon is 64 px a side, over three times the canvas's
        margin: over a player 25 px from the canvas's left or right side it
        is moved along, against the side. With the text at 200% it is 128
        px a side and its foot 38 px from its player's place, and the
        canvas may still be its least 260 px high: there it has no room
        over a mark in the middle (130 - 38 - 128 is above the top) nor
        under it (130 + 38 + 128 is below the foot), is kept off the foot,
        against it, and lies on the mark. The same squares in both views."""
        from PySide6.QtCore import QRectF

        from gui import text_size
        self.addCleanup(text_size.apply, text_size.percent())
        self.use(still={f"@p{n}": solid(RED) for n in range(1, 4)})
        for percent, size, side, places, squares in (
                (100, (600, 400), 64, ((25, 200), (575, 200), (300, 150)), ((0, 117), (536, 117), (268, 67))),
                (200, (640, 260), 128, ((320, 130), (40, 130), (600, 130)), ((256, 132), (0, 132), (512, 132)))):
            text_size.apply(percent)
            for tilted in (False, True):
                view = self._canvas([], size=size, tilted=tilted).projection()
                units = [player(n, *view.map_of(*at)) for n, at in enumerate(places, start=1)]
                canvas = self._canvas(units, size=size, tilted=tilted)
                canvas.set_icon_size(400)
                self.assertEqual((canvas.width(), canvas.height()), size)
                self.assertFalse(any(item.pinned for item in canvas.placed()))
                boxes = {item.unit.key: box for item, _face, box in canvas.icon_boxes()}
                self.assertEqual(boxes, {str(n): QRectF(*at, side, side) for n, at in enumerate(squares, start=1)},
                                 (percent, tilted))
                whole = QRectF(0, 0, *size)
                self.assertTrue(all(whole.contains(box) for box in boxes.values()))

    def test_a_hover_on_a_piled_players_icon_names_that_player(self):
        """What a click finds, a hover tells, on an icon as on a mark: here,
        of icons that lie on one another, in the last line of the window that
        shows each of them (#555, test_positions_stacks_gui)."""
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent

        from gui import positions_canvas as pc
        canvas = self._pile(True)
        (pile,) = canvas.layout()[1]
        box = next(box for item, _face, box in canvas.icon_boxes() if item.unit.key == "3")
        at = box.center().toPoint()
        self.assertFalse(pile.rect.contains(at))
        shown = []
        tips = SimpleNamespace(showText=lambda _pos, text, *_more: shown.append(text),
                               hideText=lambda: shown.append(None))
        with mock.patch.object(pc, "QToolTip", tips):
            canvas.event(QHelpEvent(QEvent.ToolTip, at, canvas.mapToGlobal(at)))
            self.assertIn("3", canvas.stack_shown().who())
            self.assertTrue(canvas._stack_tip.words[1].startswith("3 "), canvas._stack_tip.words[1])
            canvas.event(QHelpEvent(QEvent.ToolTip, QPoint(5, 5), canvas.mapToGlobal(QPoint(5, 5))))
        self.assertIsNone(canvas.stack_shown())
        self.assertEqual(shown, [None, None])   # Qt's own is put away both times


def one_by_one(areas) -> float:
    """The areas added one after another, which is not sum()'s total to the
    last digit since Python 3.12 (sum keeps what each addition rounds off)."""
    total = 0.0
    for area in areas:
        total += area
    return total


def old_avoid(canvas, rect, taken, total=sum):
    """Where a badge went before it kept off any icon, term for term: *rect*
    inside the canvas, moved to the nearest of the spots beside each box of
    *taken* it covers where it covers none, else the one covering least.
    *total*: how the areas it covers are added, sum() as it always was."""
    from gui.text_size import scaled_px
    rect = canvas._put(rect)

    def covered(box):
        return total(box.intersected(other).width() * box.intersected(other).height()
                     for other in taken if box.intersects(other))
    if not covered(rect):
        return rect
    gap = scaled_px(3)
    spots = [rect]
    for other in taken:
        if not rect.intersects(other):
            continue
        for dx, dy in ((0, other.bottom() + gap - rect.top()), (0, other.top() - gap - rect.bottom()),
                       (other.right() + gap - rect.left(), 0), (other.left() - gap - rect.right(), 0)):
            spots.append(canvas._put(rect.translated(dx, dy)))
    centre = rect.center()
    return min(spots, key=lambda box: (covered(box), math.hypot(box.center().x() - centre.x(),
                                                                box.center().y() - centre.y())))


def by_the_marks_alone(canvas) -> list:
    """The piles of *canvas*'s moment with no word of any icon to _avoid:
    each badge where the marks, the notes, the buttons and the badges before
    it alone send it, from where it hangs (_under)."""
    real = canvas._avoid
    with mock.patch.object(canvas, "_avoid", lambda rect, taken, soft=(): real(rect, taken)):
        return canvas.layout()[1]


class TestTheBadge(Icons, IsoTestCase):
    """A badge that has to move aside: strictly off the marks, the other
    badges, the notes and the view's buttons, as it always was, and off the
    players' icons where that is not far."""

    def _boxes(self, *numbers):
        from PySide6.QtCore import QRectF
        return [QRectF(*four) for four in numbers]

    def test_it_takes_the_free_spot_that_is_off_the_icons(self):
        """A mark under the badge, and four spots beside it: the one below is
        the nearest, 29 px away, then the two at its sides, 33 px, then the
        one above, 37 px. With an icon under the spot below, the badge goes
        to the next, on the right; without the icon, or with no word of it,
        below, as it always did."""
        from PySide6.QtCore import QRectF

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        self.assertEqual((pc.BADGE_ICON_WAY_PX, pc.BADGE_REACH_PX), (85, 40))
        canvas, gap = self._canvas([], size=(600, 400)), scaled_px(3)
        # The mark a little high in the badge: the spot below it is the
        # nearest (26 px and the gap), then the two beside it (30 px and
        # the gap), then the one above
        rect, mark = QRectF(280, 180, 40, 40), self._boxes((290, 186, 20, 20))
        below, right = QRectF(280, 206 + gap, 40, 40), QRectF(310 + gap, 180, 40, 40)
        self.assertEqual(canvas._avoid(rect, mark), below)
        self.assertEqual(canvas._avoid(rect, mark, ()), below)
        # 40 px by 23 px of an icon under that spot: 920 of its 2,400 square
        # pixels, which weigh as 33 px of way
        icon = self._boxes((270, 223 + gap, 60, 40))
        self.assertEqual(canvas._avoid(rect, mark, icon), right)
        # An icon the badge would only touch the corner of, 4 px by 4 px of
        # its 900, is not worth the 4 px more
        corner = self._boxes((316, 242 + gap, 30, 30))
        self.assertEqual(canvas._avoid(rect, mark, corner), below)

    def test_an_icon_weighs_by_its_share_at_every_size(self):
        """The spot below is 29 px away and the one beside it 33: the 4 px
        more are worth it for an icon a sixteenth under the spot below (5 px
        of way) and not for one a twenty-fifth under it (3 px), whether the
        icon is 16, 32 or 64 px wide. By its square pixels the big icon's
        twenty-fifth (164) weighed 16 times the small one's (10).

        And the weight of a whole icon itself, BADGE_ICON_WAY_PX: the 4 px
        are worth it from 4/85 of an icon on, 0.04706. An icon 1/4.6 of its
        side into the spot each way has 0.04726 of itself under it (4.02 px
        of way) and one 1/4.62 has 0.04685 (3.98 px): with 84 px for a
        whole icon the first stayed below, with 86 the second went
        beside."""
        from PySide6.QtCore import QRectF

        from gui.text_size import scaled_px
        canvas, gap = self._canvas([], size=(600, 400)), scaled_px(3)
        rect, mark = QRectF(280, 180, 40, 40), self._boxes((290, 186, 20, 20))
        below, right = QRectF(280, 206 + gap, 40, 40), QRectF(310 + gap, 180, 40, 40)
        for side in (16, 32, 64):
            for part, spot in ((5, below), (4.62, below), (4.6, right), (4, right)):
                # The icon's top left corner in the spot's bottom right one
                icon = QRectF(below.right() - side / part, below.bottom() - side / part, side, side)
                self.assertFalse(icon.intersects(rect) or icon.intersects(right))
                both = icon & below
                self.assertAlmostEqual(both.width() * both.height() * part * part, side * side)
                self.assertEqual(canvas._avoid(rect, mark, [icon]), spot, (side, part))

    def test_it_goes_no_further_than_its_reach_for_an_icon(self):
        """A wide mark under the badge: the spot below is 29 px away, the
        ones beside it 73, the one above 69 or 70 by the mark's height. An
        icon 50 px a side lies over the whole of the spot below, 0.64 of
        the icon, which weighs as 54 px of way: 83 with the 29, more than
        the way up. The badge goes above where that is BADGE_REACH_PX
        further than below (40 px: 69 less 29), and stays below, on the
        icon, where it is 41. The spots beside the icon are no way out: the
        one under it is 77 px away and the other three lie on the mark.

        And with nothing but an icon in its way, over the whole height of
        the badge's right end: 37 px of the badge's width is 0.59 of the
        icon, 50 px of way, and the step off it is those 37 px and the 3
        kept clear, 40. The badge takes it. With 38 px on the icon the step
        is 41 px, and the badge stays, though that much of the icon weighs
        as 52 px (over and under the icon are 48 px away, past it 55 and
        more)."""
        from PySide6.QtCore import QRectF

        from gui import positions_canvas as pc
        from gui import text_size
        self.addCleanup(text_size.apply, text_size.percent())
        # With larger text the reach is as many pixels more as everything else
        for percent in (100, 200):
            text_size.apply(percent)
            k, gap = percent // 100, text_size.scaled_px(3)
            self.assertEqual((gap, text_size.scaled_px(pc.BADGE_REACH_PX)), (3 * k, 40 * k))
            canvas = self._canvas([], size=(600 * k, 400 * k))
            rect, below = QRectF(280 * k, 180 * k, 40 * k, 40 * k), QRectF(280 * k, 209 * k, 40 * k, 40 * k)
            icon = self._boxes((275 * k, 204 * k, 50 * k, 50 * k))
            self.assertTrue(icon[0].contains(below))
            for top, further in ((154, 40), (153, 41)):
                mark = self._boxes((250 * k, top * k, 100 * k, (206 - top) * k))
                above = QRectF(280 * k, (top - 3 - 40) * k, 40 * k, 40 * k)
                self.assertEqual(canvas._avoid(rect, mark), below)
                self.assertEqual(rect.top() - above.top() - (below.top() - rect.top()), further * k)
                self.assertEqual(canvas._avoid(rect, mark, icon), above if further == 40 else below,
                                 (percent, top))
            for left, aside in ((283, 40), (282, 41)):
                icon = self._boxes((left * k, 175 * k, 50 * k, 50 * k))
                both = rect & icon[0]
                self.assertEqual((both.width(), both.height()), ((aside - 3) * k, 40 * k))
                self.assertEqual(rect.right() - (icon[0].left() - gap), aside * k)
                self.assertEqual(canvas._avoid(rect, [], icon),
                                 rect.translated(-aside * k, 0) if aside == 40 else rect, (percent, left))

    def test_it_lies_on_an_icon_before_it_lies_on_a_mark(self):
        """Marks, another badge, a note or the buttons on three sides and an
        icon on the fourth: the icon is what it covers."""
        from PySide6.QtCore import QRectF

        from gui.text_size import scaled_px
        canvas, gap = self._canvas([], size=(600, 400)), scaled_px(3)
        rect = QRectF(280, 180, 40, 40)
        taken = self._boxes((290, 190, 20, 20), (270, 140, 60, 30), (325, 170, 40, 60), (235, 170, 40, 60))
        icon = self._boxes((270, 222, 60, 60))
        placed = canvas._avoid(rect, taken, icon)
        self.assertEqual(placed, QRectF(280, 210 + gap, 40, 40))
        self.assertTrue(placed.intersects(icon[0]))
        self.assertFalse(any(placed.intersects(box) for box in taken))
        # And off an icon alone it moves too, with nothing else in its way:
        # 21 px to the left, for 18 px by 40 px of an icon 50 px wide
        icon = self._boxes((302, 175, 50, 50))
        self.assertEqual(canvas._avoid(rect, [], icon), QRectF(302 - gap - 40, 180, 40, 40))
        # Not 33 px, for a third of a larger one: that weighs as 28 px of way
        self.assertEqual(canvas._avoid(rect, [], self._boxes((290, 170, 60, 60))), rect)

    def test_where_no_spot_is_free_it_takes_the_one_that_covers_least_of_the_marks(self):
        """A mark under the badge and one close on each side of it: every
        spot beside the middle mark covers more of them (520 square pixels)
        than the badge does where it is (400), and with no icon it stays.
        An icon on its corner gives it two more spots, beside the icon. The
        one on the icon's right covers 200 square pixels of the marks, 20 px
        along, and the badge takes it: the least of the marks comes first.
        By its way and the icon alone it had stayed, a tenth of the icon
        under it weighing 9 px against those 20."""
        from PySide6.QtCore import QRectF

        from gui import positions_canvas as pc
        canvas = self._canvas([], size=(600, 400))
        rect = QRectF(280, 180, 40, 40)
        taken = self._boxes((290, 190, 20, 20), (280, 240, 40, 30), (280, 130, 40, 30), (340, 180, 30, 40),
                            (230, 180, 30, 40))

        def cover(box):
            return sum((box & mark).width() * (box & mark).height() for mark in taken if box.intersects(mark))
        beside = [QRectF(280, 213, 40, 40), QRectF(280, 147, 40, 40), QRectF(313, 180, 40, 40),
                  QRectF(247, 180, 40, 40)]
        self.assertEqual((cover(rect), [cover(spot) for spot in beside]), (400, [520] * 4))
        self.assertEqual(canvas._avoid(rect, taken), rect)
        self.assertEqual(canvas._avoid(rect, taken, ()), rect)
        icon = QRectF(257, 150, 40, 40)
        on_it = rect & icon
        self.assertAlmostEqual(pc.BADGE_ICON_WAY_PX * on_it.width() * on_it.height() / 1600, 9.03, places=2)
        right_of_it, under_it = QRectF(300, 180, 40, 40), QRectF(280, 193, 40, 40)
        self.assertEqual((cover(right_of_it), cover(under_it)), (200, 340))
        self.assertFalse(right_of_it.intersects(icon) or under_it.intersects(icon))
        self.assertEqual(canvas._avoid(rect, taken, [icon]), right_of_it)

    def test_far_from_any_icon_it_is_where_it_was(self):
        canvas = self._canvas([], size=(600, 400))
        rect = self._boxes((280, 180, 40, 40))[0]
        self.assertEqual(canvas._avoid(rect, [], self._boxes((100, 100, 30, 30))), rect)

    def test_with_no_icons_every_figure_is_the_old_one(self):
        """What holds the view from above, which names no icon to it: the
        same spot, among random marks, in the canvas's middle and against
        its edges."""
        from PySide6.QtCore import QRectF
        canvas = self._canvas([], size=(600, 400))
        rng = random.Random(77)
        moved = 0
        for _ in range(300):
            rect = QRectF(rng.uniform(-20, 560), rng.uniform(-20, 380), rng.uniform(30, 140),
                          rng.uniform(30, 60))
            taken = [QRectF(rng.uniform(0, 560), rng.uniform(0, 360), rng.uniform(10, 80),
                            rng.uniform(10, 80)) for _ in range(rng.randint(0, 9))]
            want = old_avoid(canvas, rect, taken)
            got = canvas._avoid(rect, taken)
            self.assertEqual((got.x(), got.y(), got.width(), got.height()),
                             (want.x(), want.y(), want.width(), want.height()))
            self.assertEqual(got, canvas._avoid(rect, taken, ()))
            moved += got.topLeft() != rect.topLeft()
        self.assertGreater(moved, 100)

    def test_marks_alike_on_both_sides_are_added_up_as_they_were(self):
        """Marks mirrored round the badge: two spots that cover as much, or
        a last digit more or less by how the areas are added, and then
        another spot is the nearest of the least. They are added with sum()
        as before: one after another, the badge went elsewhere in some of
        these moments: in 3 of the first 400 and in 9 of the 1,200, with
        Python 3.13 and 3.14 (from 3.12 on sum() keeps what each step of
        adding floats rounds off). Over half of the 9 are asked for. The
        middle is a whole pixel, as a badge's place is."""
        from PySide6.QtCore import QRectF
        canvas = self._canvas([], size=(320, 260))
        rng = random.Random(531)
        told = 0
        for _ in range(1200):
            cx, cy = 160 + rng.randint(-2, 2), 130 + rng.randint(-2, 2)
            taken = []
            for _ in range(rng.randint(4, 14)):
                dx, dy = rng.uniform(0, 150), rng.uniform(0, 120)
                taken += [QRectF(cx + sx * dx - 16.5, cy + sy * dy - 16.5, 33.0, 33.0)
                          for sx in (-1, 1) for sy in (-1, 1)]
            rect = QRectF(cx - 64, cy - 20, 128.0, 40.0)
            want, got = old_avoid(canvas, rect, taken), canvas._avoid(rect, taken)
            self.assertEqual((got.x(), got.y()), (want.x(), want.y()))
            other = old_avoid(canvas, rect, taken, one_by_one)
            told += (other.x(), other.y()) != (want.x(), want.y())
        if sys.version_info >= (3, 12):
            self.assertGreaterEqual(told, 5)

    def test_among_icons_it_covers_no_more_of_a_mark_and_stays_within_its_reach(self):
        """Random marks and icons, crowded or not: with the icons named the
        badge covers no more of the marks than it did with none, is at most
        BADGE_REACH_PX further from where it started than it was then, and
        where it covers as much it is no worse off, by its way and the
        icons' shares under it, than at that spot. Where no spot is free of
        the marks that holds too."""
        from PySide6.QtCore import QRectF

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        canvas = self._canvas([], size=(320, 260))
        self.assertEqual((canvas.width(), canvas.height()), (320, 260))
        rng = random.Random(1870)
        reach, whole = scaled_px(pc.BADGE_REACH_PX), scaled_px(pc.BADGE_ICON_WAY_PX)
        moved = further = crowded = 0
        for _ in range(500):
            rect = QRectF(rng.uniform(-20, 260), rng.uniform(-20, 230), float(rng.randint(40, 130)),
                          rng.choice((40.0, 72.0)))
            taken = [QRectF(rng.uniform(0, 290), rng.uniform(0, 230), 33.0, 33.0)
                     for _ in range(rng.choice((0, 1, 2, 4, 9, 14)))]
            side = rng.choice((16.0, 32.0, 64.0))
            soft = [QRectF(rng.uniform(0, 300), rng.uniform(0, 240), side, side)
                    for _ in range(rng.randint(1, 12))]
            start = canvas._put(rect)

            def cover(box, boxes=taken):
                return sum(box.intersected(other).width() * box.intersected(other).height()
                           for other in boxes if box.intersects(other))

            def way(box, start=start):
                return math.hypot(box.center().x() - start.center().x(), box.center().y() - start.center().y())

            def weight(box, soft=soft):
                return way(box) + whole * sum(
                    box.intersected(icon).width() * box.intersected(icon).height() / (icon.width() * icon.height())
                    for icon in soft if box.intersects(icon))
            old, got = old_avoid(canvas, rect, taken), canvas._avoid(rect, taken, soft)
            self.assertLessEqual(cover(got), cover(old))
            self.assertLessEqual(way(got), way(old) + reach)
            self.assertLessEqual((cover(got), weight(got)), (cover(old), weight(old)))
            self.assertTrue(2 <= got.left() and got.right() <= 318 + 1e-9)
            self.assertTrue(2 <= got.top() and got.bottom() <= 258 + 1e-9)
            moved += got != old
            further += way(got) > way(old) + reach / 2
            crowded += cover(old) > 0
        self.assertGreater(moved, 80)
        self.assertGreater(further, 30)
        self.assertGreater(crowded, 10)

    def test_at_each_edge_of_the_canvas_it_stays_inside_it(self):
        """Eight players with icons on one spot, carried to each edge of the
        canvas a few pixels at a time: at every size of the icons their
        badge is whole inside the canvas, 2 px clear, and right against the
        edge where its players stand at it."""
        self.use(still={f"@p{n}": solid((RED, GREEN, BLUE)[n % 3]) for n in range(1, 9)})
        units = [player(n, 0.5, 0.5) for n in range(1, 9)]
        for size in (100, 200, 400):
            for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                seen = against = 0
                for way in range(120, 200, 3):
                    canvas = self._canvas(units, size=(400, 400))
                    canvas.set_icon_size(size)
                    canvas.pan_by(dx * way, dy * way)
                    for pile in canvas.layout()[1]:
                        rect = pile.rect
                        self.assertEqual(len(pile.members), 8)
                        self.assertTrue(2 <= rect.left() and rect.right() <= 398, (size, dx, dy, way))
                        self.assertTrue(2 <= rect.top() and rect.bottom() <= 398, (size, dx, dy, way))
                        seen += 1
                        against += (2 in (rect.left(), rect.top())) or (398 in (rect.right(), rect.bottom()))
                self.assertGreater(seen, 15, (size, dx, dy))
                self.assertGreater(against, 3, (size, dx, dy))

    def test_at_the_canvass_foot_it_does_not_leap(self):
        """A group of eight walking down to the canvas's foot, 2 px a step:
        their badge goes with them, and then stays against the foot, lying
        on their icons there. It never leaps: its longest step is the
        group's own, 2.0 px, at every size of the icons (the bound here is
        2.5). (Before it had a reach it went 80 px to the side to clear
        them, the group having moved 4 to 8.)"""
        self.use(still={f"@p{n}": solid((RED, GREEN, BLUE)[n % 3]) for n in range(1, 9)})
        for size in (100, 200, 400):
            for spread in (0.0, 0.004):
                units = [player(n, 0.5 + spread * n, 0.5 - 0.7 * spread * n) for n in range(1, 9)]
                last, steps, at_the_foot = None, [], 0
                for down in range(100, 180, 2):
                    canvas = self._canvas(units, size=(400, 400))
                    canvas.set_icon_size(size)
                    canvas.pan_by(0, down)
                    (pile,) = canvas.layout()[1]
                    now = pile.rect.center()
                    if last is not None:
                        steps.append(math.hypot(now.x() - last.x(), now.y() - last.y()))
                    last = now
                    at_the_foot += pile.rect.bottom() == 398
                self.assertEqual(len(steps), 39)
                self.assertLessEqual(max(steps), 2.5, (size, spread))
                self.assertGreater(at_the_foot, 5, (size, spread))

    def _eight(self, dx=0.0):
        """Eight players with icons close together, *dx* of the map along
        from where they stand at first."""
        self.use(still={f"@p{n}": solid((RED, GREEN, BLUE)[n % 3]) for n in range(1, 13)})
        return [player(n, 0.5 + 0.004 * n + dx, 0.5 - 0.003 * n) for n in range(1, 9)]

    def test_a_group_that_comes_back_a_few_pixels_has_its_badge_back(self):
        """Nothing of the last picture is kept, not a badge's place either:
        a group moved by a pixel, by a few, and by twenty, and moved back,
        has its badge where it was at first, and on the way a badge that
        went as far as its players did."""
        canvas = self._canvas(self._eight(), size=(400, 400))
        canvas.set_icon_size(200)
        scene = canvas.scene()
        (first,) = canvas.layout()[1]
        scale = canvas.projection().scale
        for px in (1, 3, 8, 20):
            dx = px / (scale * math.sqrt(0.5))        # this far along the map's x: px across the canvas
            canvas.set_scene(scene._replace(units=tuple(self._eight(dx))))
            (moved,) = canvas.layout()[1]
            self.assertAlmostEqual(moved.centre.x() - first.centre.x(), px, places=6)
            self.assertAlmostEqual(moved.rect.left() - first.rect.left(), px, places=6)
            self.assertAlmostEqual(moved.rect.top() - first.rect.top(), px / 2, delta=1.0)
            canvas.set_scene(scene)
            (back,) = canvas.layout()[1]
            self.assertEqual(back.rect, first.rect)
            self.assertEqual(back.cells, first.cells)

    def test_the_selected_and_a_dead_players_icons_are_kept_off_as_any(self):
        """A ninth player's icon a little into the corner of where the
        group's badge hangs, far enough to step off: the badge does, also
        when that player is the selected one, a ticked one, or dead."""
        from gui import positions_canvas as pc
        from gui.positions_canvas import DEAD
        from gui.positions_ticks import follow_of
        from gui.text_size import scaled_px
        for chosen, look, ticked in ((None, None, False), ("9", None, False), (None, DEAD, False),
                                     (None, None, True)):
            canvas = self._canvas(self._eight(), size=(400, 400))
            canvas.set_icon_size(200)
            (hung,) = canvas.layout()[1]
            # The ninth's icon's top left corner 16 px into the badge's bottom right one
            side = round(pc.ICON_RADII * canvas.radius() * 200 / 100)
            gap = canvas.radius() + scaled_px(pc.ICON_GAP_PX)
            left, top = math.floor(hung.rect.right()) - 16, math.floor(hung.rect.bottom()) - 16
            place = canvas.projection().map_of(left + side / 2, top + side + gap)
            ninth = player(9, *place, **({"look": look} if look else {}))
            scene = canvas.scene()
            canvas.set_scene(scene._replace(units=scene.units + (ninth,), selected=chosen))
            if ticked:
                canvas.set_followed({"9": follow_of(0, False)})
            case = (chosen, look, ticked)
            boxes = {item.unit.key: box for item, _face, box in canvas.icon_boxes()}
            self.assertEqual((boxes["9"].left(), boxes["9"].top()), (left, top), case)
            self.assertTrue(boxes["9"].intersects(hung.rect))
            (pile,) = canvas.layout()[1]
            self.assertEqual(len(pile.members), 8)
            self.assertFalse(boxes["9"].intersects(pile.rect), case)
            self.assertTrue(15 < hung.rect.left() - pile.rect.left() < 24, case)

    def test_a_player_pinned_to_the_edge_has_their_icon_kept_off_as_any(self):
        """The group near the canvas's right side, and a ninth player far
        out to the east, pinned to that side: their icon stands over the
        pin, its top left corner 16 px into the corner of where the group's
        badge hangs. The badge steps off it as off any other."""
        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        canvas = self._canvas(self._eight(), size=(400, 400))
        canvas.set_icon_size(200)
        side = round(pc.ICON_RADII * canvas.radius() * 200 / 100)
        gap = canvas.radius() + scaled_px(pc.ICON_GAP_PX)
        # Over the pin, which is the canvas's margin from its side
        left = round(400 - canvas.margin() - side / 2)
        (hung,) = canvas.layout()[1]
        canvas.pan_by(left + 16 - math.floor(hung.rect.right()), 0)
        (hung,) = canvas.layout()[1]
        self.assertEqual(math.floor(hung.rect.right()) - 16, left)
        top = math.floor(hung.rect.bottom()) - 16
        ninth = player(9, *canvas.projection().map_of(400 + 300, top + side + gap))
        scene = canvas.scene()
        canvas.set_scene(scene._replace(units=scene.units + (ninth,)))
        pin = next(item for item in canvas.placed() if item.unit.key == "9")
        self.assertTrue(pin.pinned)
        self.assertEqual((pin.point.x(), round(pin.point.y(), 6)), (400 - canvas.margin(), top + side + gap))
        boxes = {item.unit.key: box for item, _face, box in canvas.icon_boxes()}
        self.assertEqual((boxes["9"].left(), boxes["9"].top()), (left, top))
        self.assertTrue(boxes["9"].intersects(hung.rect))
        (pile,) = canvas.layout()[1]
        self.assertEqual(len(pile.members), 8)
        self.assertFalse(boxes["9"].intersects(pile.rect))
        self.assertTrue(15 < hung.rect.left() - pile.rect.left() < 24, (hung.rect, pile.rect))

    def test_a_badge_of_players_without_icons_keeps_off_the_others_icons(self):
        """Eight players with no icon of their own, whose badge stays round
        their place (it is hung under nothing), and a ninth with one, its
        top left corner 24 px across and 16 px up into the badge's bottom
        right one: the badge steps off it, the shorter way, as a badge under
        its own players' icons does."""
        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        self.use(still={"@p9": solid(RED)})
        eight = [player(n, 0.5 + 0.004 * n, 0.5 - 0.003 * n) for n in range(1, 9)]
        canvas = self._canvas(eight, size=(400, 400))
        canvas.set_icon_size(200)
        (round_them,) = canvas.layout()[1]
        self.assertEqual(canvas.icon_boxes(), [])
        self.assertAlmostEqual(round_them.rect.center().y(), round_them.centre.y(), delta=0.5)
        side = round(pc.ICON_RADII * canvas.radius() * 200 / 100)
        gap = canvas.radius() + scaled_px(pc.ICON_GAP_PX)
        left, top = round_them.rect.right() - 24, round_them.rect.bottom() - 16
        ninth = player(9, *canvas.projection().map_of(left + side / 2, top + side + gap))
        scene = canvas.scene()
        canvas.set_scene(scene._replace(units=scene.units + (ninth,)))
        ((_item, _face, box),) = canvas.icon_boxes()
        self.assertEqual((box.left(), box.top()), (left, top))
        self.assertTrue(box.intersects(round_them.rect))
        (pile,) = canvas.layout()[1]
        self.assertEqual(len(pile.members), 8)
        self.assertFalse(box.intersects(pile.rect))
        # Straight up, with no icon of its own over it: the 16 px and the gap
        self.assertEqual(pile.rect, round_them.rect.translated(0, -16 - scaled_px(3)))

    def test_a_badge_that_is_under_its_icons_already_is_not_lifted_to_them(self):
        """Hung under means moved down, never up: two players, the higher
        one with an icon and the lower one without, whose badge at their
        place is under the icon's foot already. It stays round their
        place."""
        self.use(still={"@p1": solid(RED)})
        canvas = self._canvas([player(1, 0.5, 0.5), player(2, 0.55, 0.55)], size=(400, 400))
        (pile,) = canvas.layout()[1]
        (box,) = [box for _item, _face, box in canvas.icon_boxes()]
        self.assertLess(box.bottom() + 1, pile.rect.top() - 1)
        self.assertAlmostEqual(pile.rect.center().y(), pile.centre.y(), delta=0.5)
        self.assertAlmostEqual(pile.rect.center().x(), pile.centre.x(), delta=0.5)

    def test_with_larger_text_the_icons_and_the_badge_under_them_grow_alike(self):
        """At 200% text a mark's body, the gap over it and the icon's side
        are twice as many pixels, and the badge hangs a pixel under the
        icons' feet as at 100%."""
        from gui import positions_canvas as pc
        from gui import text_size
        before = text_size.percent()
        self.addCleanup(text_size.apply, before)
        seen = {}
        for percent in (100, 200):
            text_size.apply(percent)
            canvas = self._canvas(self._eight(), size=(900, 900))
            canvas.set_icon_size(200)
            (pile,) = canvas.layout()[1]
            boxes = {item.unit.key: (item, box) for item, _face, box in canvas.icon_boxes()}
            self.assertEqual(len(boxes), 8)
            r = canvas.radius()
            for item, box in boxes.values():
                self.assertEqual(box.width(), round(pc.ICON_RADII * r * 2))
                self.assertEqual(box.y(), round(item.point.y() - r - text_size.scaled_px(pc.ICON_GAP_PX)
                                                - box.width()))
                self.assertFalse(box.intersects(pile.rect))
            self.assertEqual(pile.rect.top(), max(box.bottom() for _item, box in boxes.values()) + 1)
            item, box = boxes["1"]
            seen[percent] = (r, box.width(), item.point.y() - box.bottom())
        self.assertEqual((seen[100][:2], seen[200][:2]), ((8, 32), (16, 64)))
        # The icon's foot over the mark's middle: the body's radius and ICON_GAP_PX, to the pixel
        self.assertAlmostEqual(seen[100][2], 19, delta=0.51)
        self.assertAlmostEqual(seen[200][2], 38, delta=0.51)

    def _moment(self):
        """Two groups one under the other on the screen, a boss between
        them where the first one's badge would hang, a player alone beside
        them, and a note of a death at the top."""
        from gui.positions_canvas import MARK_BOSS, Note
        self.use(still={f"@p{n}": solid((RED, GREEN, BLUE)[n % 3]) for n in range(1, 13)})
        units = [player(n, 0.40 + 0.003 * n, 0.40 - 0.002 * n) for n in range(1, 5)]
        units += [player(n, 0.47 + 0.003 * n, 0.47 - 0.002 * n) for n in range(5, 9)]
        units += [player(9, 0.52, 0.36), unit("boss", MARK_BOSS, 0.445, 0.445)]
        canvas = self._canvas(units, size=(500, 500))
        canvas.set_scene(canvas.scene()._replace(notes=(Note(-500, 1, "@p1", "A hit", "Boss"),)))
        return canvas

    def test_in_a_crowd_it_lies_on_no_mark_badge_note_or_button(self):
        """What each badge is told to keep strictly off (the marks drawn on
        their own, the notes, the view's buttons, the badges before it) and
        what softly (every player's icon); and that it lies on none of the
        first, the view's buttons standing where the first badge would
        go."""
        from PySide6.QtCore import QRectF
        for size in (100, 400):
            canvas = self._moment()
            canvas.set_icon_size(size)
            free = canvas.layout()[1]
            buttons = QRectF(free[0].rect.adjusted(10, 10, -10, -10))
            # And a trail's head where the second badge would go
            head = QRectF(free[1].rect.adjusted(30, 10, -30, -10))
            asked, real = [], canvas._avoid

            def record(rect, taken, soft=(), asked=asked, real=real):
                out = real(rect, taken, soft)
                asked.append((list(taken), list(soft), out))
                return out
            with mock.patch.object(canvas, "overlay_rect", lambda buttons=buttons: buttons), \
                    mock.patch.object(canvas, "trail_head_boxes", lambda head=head: [head]), \
                    mock.patch.object(canvas, "_avoid", record):
                singles, piles = canvas.layout()
                notes = [box for box, _offset, _text in canvas.note_lines()]
            self.assertEqual([[m.unit.key for m in pile.members] for pile in piles],
                             [["1", "2", "3", "4"], ["5", "6", "7", "8"]])
            self.assertEqual(sorted(item.unit.key for item in singles), ["9", "boss"])
            r = canvas.radius()
            strict = [canvas._extent(item, r) for item in singles] + notes + [buttons, head]
            self.assertEqual(len(strict), 2 + 1 + 2)
            self.assertTrue(free[1].rect.intersects(head))
            icons = [box for _item, _face, box in canvas.icon_boxes()]
            self.assertEqual(len(icons), 9)
            self.assertEqual(len(asked), 2)
            for (taken, soft, out), pile in zip(asked, piles):
                self.assertEqual(out, pile.rect)
                for box in strict:
                    self.assertIn(box, taken)
                    self.assertFalse(pile.rect.intersects(box), (size, box))
                self.assertEqual(sorted((box.x(), box.y()) for box in soft),
                                 sorted((box.x(), box.y()) for box in icons))
            self.assertIn(piles[0].rect, asked[1][0])
            self.assertFalse(piles[0].rect.intersects(piles[1].rect))
            self.assertNotEqual(piles[0].rect, free[0].rect)
            # The boss stands where the first group's badge would be
            boss = next(item for item in singles if item.unit.key == "boss")
            at_its_place = QRectF(free[0].rect)
            at_its_place.moveCenter(free[0].centre)
            self.assertTrue(at_its_place.intersects(canvas._extent(boss, r)))

    def test_the_same_moment_is_the_same_picture_after_any_other(self):
        """Nothing of a picture is kept for the next: a moment shown again
        after other moments, other views and the view from above is drawn
        as it was, badges, icons and all."""
        from PySide6.QtCore import QPointF
        canvas = self._moment()
        canvas.set_icon_size(200)
        scene = canvas.scene()
        first, layout = canvas.grab().toImage(), repr(canvas.layout())
        squares = [(item.unit.key, box) for item, _face, box in canvas.icon_boxes()]
        others = [scene._replace(units=tuple(
            each._replace(state=each.state._replace(x=each.state.x + dx * k, y=each.state.y + dy * k))
            for k, each in enumerate(scene.units))) for dx, dy in ((0.01, -0.004), (-0.02, 0.015))]
        for other in others:
            canvas.set_scene(other)
            self.assertNotEqual(canvas.grab().toImage(), first)
        canvas.zoom_by(1.7, QPointF(120, 300))
        canvas.pan_by(-30, 12)
        canvas.grab()
        canvas.reset_view()
        canvas.set_isometric(False)
        canvas.grab()
        canvas.set_isometric(True)
        canvas.set_scene(scene)
        self.assertEqual(repr(canvas.layout()), layout)
        self.assertEqual([(item.unit.key, box) for item, _face, box in canvas.icon_boxes()], squares)
        self.assertEqual(canvas.grab().toImage(), first)

    def _two_groups(self, tilted, along=30):
        """Two groups of four with icons and a ninth player apart. In the
        isometric view the second group stands where the first one's badge
        hangs, *along* px along it from its middle (30: on its last mark;
        20: between its last two): that badge is in the way of the second's,
        which moves under it and has a line and a dot back to its players'
        place, on the first badge."""
        self.use(still={f"@p{n}": solid((RED, GREEN, BLUE)[n % 3]) for n in range(1, 10)})
        view = self._canvas([], size=(400, 400), tilted=tilted).projection()
        first = [(196 + 3 * k, 183 - 2 * k) for k in range(4)]
        second = [(197 + along + 2 * k, 189 - 2 * k) for k in range(4)]
        units = [player(n, *view.map_of(*at)) for n, at in enumerate(first + second, start=1)]
        units.append(player(9, *view.map_of(60, 60)))
        return self._canvas(units, size=(400, 400), tilted=tilted)

    def _started(self, canvas) -> list:
        """The marks', the badges' and the badges' lines' paint methods in
        the order one grab of the canvas starts them: (the method, whose
        mark, badge or line, whether the painter is clipped)."""
        return [(name, "".join(what), before[1]) for name, what, before, _after in painted_in_order(canvas)
                if name in ("_paint_rings", "_paint_unit", "_paint_pile", "_paint_pile_line")]

    def test_every_badges_line_is_painted_before_the_marks_and_the_badges(self):
        """Here, the line of each badge that moved; and once more, cut to
        its box, by each other badge that it crosses, before that badge's
        own marks. Seen from above each badge asks for its own line as it
        paints itself, after the marks drawn on their own, as it always
        did."""
        self.assertEqual(self._started(self._two_groups(True)),
                         [("_paint_pile_line", "5678", False), ("_paint_rings", "9", False),
                          ("_paint_unit", "9", False),
                          ("_paint_pile", "1234", False), ("_paint_pile_line", "5678", True),
                          ("_paint_pile", "5678", False)])
        self.assertEqual(self._started(self._two_groups(False)),
                         [("_paint_rings", "9", False), ("_paint_unit", "9", False),
                          ("_paint_pile", "1234", False),
                          ("_paint_pile_line", "1234", False), ("_paint_pile", "5678", False),
                          ("_paint_pile_line", "5678", False)])

    def _with_and_without_lines(self, canvas):
        """The canvas's picture, and its picture with no badge's line or
        dot painted."""
        with_lines = canvas.grab().toImage()
        with mock.patch.object(canvas, "_paint_pile_line", lambda painter, colours, pile: None):
            return with_lines, canvas.grab().toImage()

    def test_a_moved_badges_line_is_under_another_badges_numbers_and_shows_on_its_box(self):
        """The second group's place is on a player's icon in the first
        group's badge, and the line from it runs down through that badge to
        its own. The dot is under that icon and the line under the icon, the
        number and the bar of that player's health: where the first badge's
        icons, numbers and bars are, the picture is to the pixel the one
        painted with no line at all. On the badge's box under the bar the
        line shows, as it does between the two badges: a box is painted over
        the lines, and the part of one that crosses it once more on it.
        (Painted under the box alone, the line was gone, and with it the tie
        of a twentieth of the moved badges of three real fights.)"""
        from PySide6.QtCore import QPointF, QRectF

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        canvas = self._two_groups(True)
        first, second = canvas.layout()[1]
        self.assertEqual([len(pile.members) for pile in (first, second)], [4, 4])
        self.assertTrue(first.rect.contains(first.centre))
        self.assertFalse(second.rect.contains(second.centre))
        self.assertTrue(first.rect.contains(second.centre))
        r, x = canvas.radius(), second.centre.x()
        cell = first.cells[3]
        self.assertLess(math.hypot(cell.x() - x, cell.y() - second.centre.y()), r / 2)
        # Straight under it, the gap between them
        self.assertTrue(second.rect.left() < x < second.rect.right())
        self.assertAlmostEqual(second.rect.top() - first.rect.bottom(), 3, places=6)
        with_lines, without = self._with_and_without_lines(canvas)
        marks = changed(with_lines, without)
        with mock.patch.object(pc, "draw_member", lambda *_args: None):
            _lines, empty = self._with_and_without_lines(canvas)
        members = set(changed(without, empty))   # every pixel of the two badges' icons, numbers and bars
        self.assertGreater(len(members), 8 * 100)
        # The rim that keeps a line off a number is not quite solid at its
        # very edge: a line under it changed a pixel there by up to 4 levels
        # of 255 (macOS, and three fonts tried on Windows)
        self.assertEqual(members & set(changed(with_lines, without, by=8)), set())
        bar = QRectF(cell.x() - r, cell.y() + r + scaled_px(pc.PILE_BAR_PX), 2 * r, scaled_px(3))
        self.assertIn((round(x) + 0.5, bar.center().y()), members)
        self.assertLess(bar.bottom() + 4, first.rect.bottom())
        on_the_badge = [(px, py) for px, py in marks if first.rect.contains(QPointF(px, py))]
        for px, py in on_the_badge:     # the line, and what shows of the dot beside a slim icon
            self.assertTrue(abs(px - x) < 1.01 or math.hypot(px - x, py - second.centre.y())
                            < pc.BADGE_DOT_PX + 1, (px, py))
        under_the_bar = [py for _px, py in on_the_badge if bar.bottom() < py < first.rect.bottom() - 1]
        self.assertGreater(len(set(under_the_bar)), 2)
        between = [py for px, py in marks if first.rect.bottom() < py < second.rect.top()]
        self.assertTrue(between)
        self.assertTrue(all(abs(px - x) < 1.01 for px, py in marks if py > first.rect.bottom()))

    def test_a_moved_badges_dot_shows_on_another_badges_box(self):
        """The second group's place between two marks of the first group's
        badge: its dot is painted on that badge's box, as large as on the
        bare canvas, and the marks either side are to the pixel what they
        are with no line. (Under the box it was not seen, and a dot at a
        badge's edge looked like that badge's own.)"""
        from gui import positions_canvas as pc
        canvas = self._two_groups(True, along=20)
        first, second = canvas.layout()[1]
        self.assertTrue(first.rect.contains(first.centre))
        self.assertFalse(second.rect.contains(second.centre))
        r, (x, y) = canvas.radius(), (second.centre.x(), second.centre.y())
        left, right = first.cells[2], first.cells[3]
        self.assertAlmostEqual(x, (left.x() + right.x()) / 2, delta=0.6)
        self.assertLess(abs(y - left.y()), r / 2)
        with_lines, without = self._with_and_without_lines(canvas)
        marks = changed(with_lines, without)
        for px, py in marks:
            for cell in first.cells:
                self.assertGreater(math.hypot(px - cell.x(), py - cell.y()), r - 1, (px, py))
        # The dot's middle column, which the two marks leave free: 3 px of it, the dot's own colour
        ratio = with_lines.devicePixelRatio()
        dot = [(px, py) for px, py in marks if math.hypot(px - x, py - y) <= pc.BADGE_DOT_PX - 0.75
               and abs(px - x) < 1]
        self.assertGreaterEqual(len({py for _px, py in dot}), int(3 * ratio))
        muted = canvas.colours()["muted"].rgb()
        for px, py in dot:
            self.assertEqual(with_lines.pixel(int(px * ratio), int(py * ratio)), muted, (px, py))

    def test_a_line_from_beyond_a_badge_shows_on_its_box_all_the_way_across(self):
        """The same two badges, the second group's place put 8 px above the
        first one's badge (by hand, in the layout the canvas paints, so
        that the dot is clear of the box): the dot is on the bare canvas
        and the line crosses the whole box, between two of its marks and
        their bars. It shows on the box from its top to its foot, in
        dashes, and nowhere else on it."""
        from PySide6.QtCore import QPointF
        canvas = self._two_groups(True, along=20)
        singles, (first, second) = canvas.layout()
        x = second.centre.x()
        self.assertAlmostEqual(x, (first.cells[2].x() + first.cells[3].x()) / 2, delta=0.6)
        crossing = second._replace(centre=QPointF(x, first.rect.top() - 8))
        self.assertTrue(crossing.rect.top() > first.rect.bottom() and crossing.rect.left() < x < crossing.rect.right())
        with mock.patch.object(canvas, "layout", lambda: (singles, [first, crossing])):
            self.assertEqual(self._started(canvas)[-2:], [("_paint_pile_line", "5678", True),
                                                          ("_paint_pile", "5678", False)])
            with_lines, without = self._with_and_without_lines(canvas)
        marks = changed(with_lines, without)
        on_the_box = [(px, py) for px, py in marks if first.rect.contains(QPointF(px, py))]
        self.assertTrue(all(abs(px - x) < 1.01 for px, _py in on_the_box))
        rows, ratio = {py for _px, py in on_the_box}, with_lines.devicePixelRatio()
        # Two thirds of the way across is painted, and no 6 px at either edge without a dash
        self.assertTrue(0.5 < len(rows) / (first.rect.height() * ratio) < 0.8, len(rows))
        self.assertLess(min(rows), first.rect.top() + 6)
        self.assertGreater(max(rows), first.rect.bottom() - 6)
        # And the dot over the box, whole
        self.assertGreater(len([1 for px, py in marks if math.hypot(px - x, py - crossing.centre.y()) < 2]),
                           6 * ratio * ratio)

    def _tied(self, tilted):
        """Three players whose badge a trail's end sends straight down
        from their place, where nothing else is painted, and two far off
        whose badge holds theirs: (the canvas, that trail's end's box)."""
        from PySide6.QtCore import QRectF
        view = self._canvas([], size=(400, 400), tilted=tilted).projection()
        places = [(150 + 3 * k, 150 - 2 * k) for k in range(3)] + [(300, 300), (305, 298)]
        canvas = self._canvas([player(n, *view.map_of(*at)) for n, at in enumerate(places, start=1)],
                              size=(400, 400), tilted=tilted)
        centre = canvas.layout()[1][0].centre
        return canvas, QRectF(centre.x() - 30, centre.y() - 30, 60, 60)

    def test_a_moved_badge_has_a_dot_at_its_players_place_and_a_dashed_line_from_it(self):
        """In both views, by the pixels the line's method paints: a disc
        where the badge's players stand, and from it straight to the
        badge's edge a line of dashes, 4 px and 2 px apart, a pixel wide.
        Nothing else: none for the badge that holds its players' place."""
        from gui import positions_canvas as pc
        self.assertEqual(pc.BADGE_DOT_PX, 2.5)
        for tilted in (False, True):
            canvas, head = self._tied(tilted)
            with mock.patch.object(canvas, "trail_head_boxes", lambda head=head: [head]):
                moved, held = canvas.layout()[1]
                with_lines, without = self._with_and_without_lines(canvas)
            self.assertEqual([len(pile.members) for pile in (moved, held)], [3, 2])
            self.assertTrue(held.rect.contains(held.centre))
            x, y, top = moved.centre.x(), moved.centre.y(), moved.rect.top()
            self.assertTrue(moved.rect.left() < x < moved.rect.right())
            self.assertEqual(top - y, 33)
            marks = changed(with_lines, without)
            for px, py in marks:
                on_the_dot = math.hypot(px - x, py - y) < pc.BADGE_DOT_PX + 1
                on_the_line = abs(px - x) < 1.01 and y < py < top + 1
                self.assertTrue(on_the_dot or on_the_line, (tilted, px, py))
            line = [(px, py) for px, py in marks if py > y + pc.BADGE_DOT_PX + 1]
            # The dot, whole
            ratio = with_lines.devicePixelRatio()
            steps = range(-int(4 * ratio), int(4 * ratio) + 1)
            disc = {(px, py) for px, py in (((int(x * ratio) + i + 0.5) / ratio, (int(y * ratio) + j + 0.5) / ratio)
                                            for i in steps for j in steps)
                    if math.hypot(px - x, py - y) <= pc.BADGE_DOT_PX - 0.75}
            self.assertGreater(len(disc), 8)
            self.assertLessEqual(disc, set(marks), tilted)
            # The dashes: two thirds of the way is painted, from the dot to the badge
            rows = {py for _px, py in line}
            way = (top - 1 - (y + pc.BADGE_DOT_PX + 1)) * ratio
            self.assertTrue(0.5 < len(rows) / way < 0.8, (tilted, len(rows), way))
            # No 6 px of the way without a dash, at either end
            self.assertLess(min(rows), y + pc.BADGE_DOT_PX + 1 + 6)
            self.assertGreater(max(rows), top - 1 - 6)

    def test_a_dot_beside_its_own_badge_is_painted_on_the_badges_edge(self):
        """A badge moved so little that its players' place is a pixel
        outside it: the dot reaches into the box, and is painted on it,
        whole, in both views. Seen from above a badge's line is painted
        after its box, as it always was; here the box is painted over the
        lines, and the dot once more on it."""
        from PySide6.QtCore import QRectF

        from gui import positions_canvas as pc
        for tilted in (False, True):
            canvas, _head = self._tied(tilted)
            centre = canvas.layout()[1][0].centre
            # A trail's end over the place: under it the badge's top is a pixel under the place
            head = QRectF(centre.x() - 10, centre.y() - 12, 20, 10)
            with mock.patch.object(canvas, "trail_head_boxes", lambda head=head: [head]):
                moved = canvas.layout()[1][0]
                image = canvas.grab().toImage()
            x, y = moved.centre.x(), moved.centre.y()
            self.assertEqual(moved.rect.top() - y, 1)
            ratio = image.devicePixelRatio()
            muted, seen = canvas.colours()["muted"].rgb(), 0
            steps = range(-int(4 * ratio), int(4 * ratio) + 1)
            for i in steps:
                for j in steps:
                    px, py = (int(x * ratio) + i + 0.5) / ratio, (int(y * ratio) + j + 0.5) / ratio
                    if math.hypot(px - x, py - y) <= pc.BADGE_DOT_PX - 0.75:
                        self.assertEqual(image.pixel(int(px * ratio), int(py * ratio)), muted, (tilted, px, py))
                        seen += py > moved.rect.top()
            self.assertGreater(seen, 0, tilted)     # some of it on the box


class TestTheWholeCanvas(Icons, IsoTestCase):
    """The tilted canvas as paintEvent paints it: every layer, in this
    view's order (the trails under the icons, where seen from above the
    icons are under the trails), and nothing but the icons see-through."""

    def _moment(self, tilted, selected="6", boss=(0.7, 0.4)):
        """*boss*: where the boss stands; at the three's place their badge
        has to move off it, and has a line."""
        from gui.positions_canvas import MARK_ADD, MARK_BOSS
        from gui.positions_walls import Walls
        self.use(still={f"@p{n}": solid(RED) for n in range(1, 7)})
        canvas = self._canvas([player(1, 0.50, 0.50), player(2, 0.51, 0.495), player(3, 0.52, 0.49),
                               player(4, 0.8, 0.7), player(5, 0.2, 0.7), player(6, 0.3, 0.3),
                               unit("boss", MARK_BOSS, *boss), unit("far", MARK_ADD, 0.7, 0.6),
                               unit("near", MARK_ADD, 0.2, 0.2)],
                              size=(500, 500), selected=selected, tilted=tilted)
        canvas.set_walls(Walls((((0.1, 0.1), (0.9, 0.1)),)))
        return canvas

    def test_everything_is_painted_in_its_views_order_and_in_full(self):
        """The ground, the walls, the trails, the icons, the notes, a moved
        badge's line, the marks far to near (every player's rings before any
        player's body), the badges, the names: the
        trails under the icons, which stand on the ground they lie on (seen
        from above the icons are painted first, as they always were), the
        icons under every line and mark, a line under every mark (seen from
        above it is painted by its badge, after the marks drawn on their
        own), and the painter handed on at full strength and unclipped, so
        no mark and no word is faded or cut. With the badge at its players'
        place and with the boss there, which it moves off."""
        for boss, moved in (((0.7, 0.4), False), ((0.51, 0.495), True)):
            for tilted, playing in ((False, False), (True, False), (True, True), (False, True)):
                canvas = self._moment(tilted, boss=boss)
                canvas.set_moving(playing)      # the same order while the fight plays
                singles, (pile,) = canvas.layout()
                self.assertEqual(not pile.rect.contains(pile.centre), moved, (tilted, boss))
                calls = painted_in_order(canvas)
                # Seen from above the ground is painted again inside _paint_walls
                order = [name for name, *_rest in calls if name != "_paint_ground"]
                order = [name for k, name in enumerate(order) if not k or order[k - 1] != name]
                self.assertEqual(calls[0][0], "_paint_ground")
                if tilted:
                    # The line of a badge that moved, before every mark; none for one that did not
                    want = ["_paint_trails", "_paint_icons", "_paint_notes",
                            *(["_paint_pile_line"] if moved else []),
                            "_paint_unit", "_paint_rings", "_paint_unit", "_paint_pile"]
                else:
                    # A badge asks for its line each time: nothing is painted for one that did not move
                    want = ["_paint_icons", "_paint_trails", "_paint_notes",
                            "_paint_unit", "_paint_rings", "_paint_unit", "_paint_pile", "_paint_pile_line"]
                # The selected player last, whole: their mark asks for its own rings
                self.assertEqual(order, ["_paint_walls", *want, "_paint_unit", "_paint_rings", "_paint_label"],
                                 (tilted, boss))
                for name, what, before, after in calls:
                    if name != "_paint_ground":
                        self.assertEqual((before, after), ((1.0, False), (1.0, False)), (tilted, name, what))
                units = [what[0] for name, what, *_rest in calls if name == "_paint_unit"]
                self.assertEqual(units, [item.unit.key for item in singles])
                self.assertEqual(units[-1], "6")
                rings = [what[0] for name, what, *_rest in calls if name == "_paint_rings"]
                self.assertEqual(rings, units[-3:])     # the three players on their own
                for method in ("_paint_pile", "_paint_pile_line") if moved or not tilted else ("_paint_pile",):
                    self.assertEqual([what for name, what, *_rest in calls if name == method],
                                     [("1", "2", "3")], (tilted, method))
                (icons,) = [what for name, what, *_rest in calls if name == "_paint_icons"]
                self.assertEqual(sorted(icons), ["1", "2", "3", "4", "5", "6"] if tilted else ["4", "5", "6"])

    def test_the_icons_strength_is_theirs_alone(self):
        """With no player selected the last icon is see-through: what comes
        after it is not."""
        for selected in ("boss", None):
            for name, what, before, after in painted_in_order(self._moment(True, selected)):
                self.assertEqual((before[0], after[0]), (1.0, 1.0), (selected, name, what))

    def test_every_mark_badge_and_icon_is_in_the_picture(self):
        """The pixels: at each mark's middle, each place in a badge and each
        icon's middle the picture is not the canvas's without units."""
        canvas = self._moment(True)
        singles, piles = canvas.layout()
        with_marks = canvas.grab().toImage()
        points = [item.point for item in singles] + [cell for pile in piles for cell in pile.cells]
        points += [box.center() for _item, _face, box in canvas.icon_boxes()]
        self.assertEqual(len(points), 6 + 3 + 6)
        canvas.set_scene(canvas.scene()._replace(units=()))
        without = canvas.grab().toImage()
        for point in points:
            at = point.toPoint()
            near = [(at.x() + dx, at.y() + dy) for dx in range(-3, 4) for dy in range(-3, 4)]
            self.assertTrue(any(with_marks.pixel(x, y) != without.pixel(x, y) for x, y in near), point)

    def test_the_walls_keep_off_a_badge(self):
        canvas = self._moment(True)
        singles, (pile,) = canvas.layout()
        gaps, rect = canvas.wall_gaps(singles, [pile]), pile.rect
        for corner in (rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()):
            self.assertTrue(gaps.contains(corner))


class TestPiles(IsoTestCase):

    def test_by_the_distance_on_the_screen(self):
        """Two players one behind the other on the tilted ground stand half
        as far apart on the screen as seen from above: a badge there, and
        two marks for two side by side, as far apart on both."""
        from gui.positions_canvas import PILE_SHARE
        canvas = self._canvas([], size=(400, 400))
        reach = PILE_SHARE * canvas.radius() / canvas.transform()[0]
        step = 1.5 * reach / math.sqrt(2)       # 1.5 of the reach along the ground
        behind = [player(1, 0.5, 0.5), player(2, 0.5 + step, 0.5 + step)]
        self.assertEqual(len(self._canvas(behind, size=(400, 400)).layout()[1]), 1)
        beside = [player(1, 0.5, 0.5), player(2, 0.5 + step, 0.5 - step)]
        self.assertEqual(self._canvas(beside, size=(400, 400)).layout()[1], [])
        # Seen from above neither pair is close enough
        for pair in (behind, beside):
            self.assertEqual(self._canvas(pair, size=(400, 400), tilted=False).layout()[1], [])


# ---------------------------------------------------------- the headings --

class TestHeadings(IsoTestCase):

    def _mark(self, canvas, image):
        """The part of a picture round the canvas's one mark."""
        from PySide6.QtCore import QRect
        point = canvas.placed()[0].point.toPoint()
        return image.copy(QRect(point.x() - 40, point.y() - 40, 80, 80))

    def _as_painted(self, canvas):
        """The canvas's one mark as the canvas paints it."""
        from PySide6.QtGui import QFont

        from gui.positions_canvas import number_font
        item = canvas.placed()[0]

        def paint(painter):
            canvas._paint_unit(painter, canvas.colours(), item, canvas.radius(),
                               number_font(canvas.font()), QFont(canvas.font()), False)
        return self._mark(canvas, painted(canvas, paint))

    def _as_drawn(self, canvas, mark, heading):
        """The same mark by the drawing functions themselves, seen from
        above, facing *heading*."""
        from gui import positions_canvas as pc
        point, r, colours = canvas.placed()[0].point, canvas.radius(), canvas.colours()
        x, y = point.x(), point.y()

        def paint(painter):
            if mark == pc.MARK_PLAYER:
                pc.draw_rings(painter, colours, x, y, r, pc.ALIVE, 1.0, 0.0, heading)
                pc.draw_body(painter, colours, x, y, r, "D", 7, pc.ALIVE, pc.number_font(canvas.font()))
            elif mark == pc.MARK_BOSS:
                pc.draw_boss(painter, colours, x, y, r, pc.ALIVE, 1.0, heading)
            else:
                pc.draw_add(painter, colours, x, y, r, pc.ALIVE, heading)
        return self._mark(canvas, painted(canvas, paint))

    def test_a_nose_and_a_point_are_turned_with_the_ground(self):
        """Each mark as the canvas paints it here is the mark of the heading
        that the tilt turns its own into, and not its own."""
        from gui import positions_canvas as pc
        from gui import positions_tilt as tilt
        for mark in (pc.MARK_PLAYER, pc.MARK_BOSS, pc.MARK_ADD):
            for heading in (0.0, 1.0, 2.5, 4.0, 5.5):
                one = unit("u", mark, 0.5, 0.5, 7 if mark == pc.MARK_PLAYER else None, heading)
                canvas = self._canvas([one])
                fx, fy = tilt.turned(*pc.facing(heading))
                self.assertAlmostEqual(math.hypot(fx, fy), 1.0)
                turned = math.atan2(-fx, -fy)
                for got, want in zip(pc.facing(turned), (fx, fy)):
                    self.assertAlmostEqual(got, want)
                here = self._as_painted(canvas)
                self.assertLessEqual(apart(here, self._as_drawn(canvas, mark, turned)), 2, (mark, heading))
                self.assertGreater(apart(here, self._as_drawn(canvas, mark, heading)), 100, (mark, heading))
                canvas.set_isometric(False)
                self.assertEqual(apart(self._as_painted(canvas), self._as_drawn(canvas, mark, heading)), 0)

    def test_north_points_up_and_to_the_right(self):
        """A heading of 0 faces north (positions_canvas.facing): its nose is
        right of the mark and above it, twice as far across as up."""
        from PySide6.QtGui import QFont

        from gui import positions_canvas as pc
        one = unit("u", pc.MARK_PLAYER, 0.5, 0.5, 7, 0.0, health=(0, 0))    # no ring
        canvas = self._canvas([one])
        item, r = canvas.placed()[0], canvas.radius()
        image = painted(canvas, lambda p: canvas._paint_unit(
            p, canvas.colours(), item, r, pc.number_font(canvas.font()), QFont(canvas.font()), False))
        rows, cx, cy = rows_of(image, alpha=True), item.point.x(), item.point.y()
        nose = [(x + 0.5 - cx, y + 0.5 - cy) for y, row in enumerate(rows) for x, v in enumerate(row)
                if v >> 24 > 60 and math.hypot(x + 0.5 - cx, y + 0.5 - cy) > r * 1.3]
        self.assertGreater(len(nose), 8)
        dx, dy = (sum(v) / len(nose) for v in zip(*nose))
        self.assertAlmostEqual(dx / math.hypot(dx, dy), 2 / math.sqrt(5), delta=0.03)
        self.assertAlmostEqual(dy / math.hypot(dx, dy), -1 / math.sqrt(5), delta=0.03)

    def test_the_walls_gap_for_a_nose_is_where_the_nose_is(self):
        from PySide6.QtCore import QPointF

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        one = unit("u", pc.MARK_PLAYER, 0.5, 0.5, 7, 0.0)
        for tilted in (False, True):
            canvas = self._canvas([one], tilted=tilted)
            item, r = canvas.placed()[0], canvas.radius()
            gaps = canvas.wall_gaps(*canvas.layout())
            reach = r + scaled_px(pc.NOSE_GAP_PX) + scaled_px(pc.NOSE_LENGTH_PX) + 2.5
            north = QPointF(item.point.x(), item.point.y() - reach)
            turned = QPointF(item.point.x() + reach * 2 / math.sqrt(5), item.point.y() - reach / math.sqrt(5))
            self.assertEqual((gaps.contains(north), gaps.contains(turned)), (not tilted, tilted))


# -------------------------------------------------------------- the pins --

class TestPins(IsoTestCase):

    def _pinned(self, tilted):
        from gui.positions_canvas import MARK_ADD
        # Far to the north of the view: up and to the right on the tilted
        # screen, straight up seen from above
        return self._canvas([player(1, 0.5, 0.5), unit("far", MARK_ADD, 0.5, -3.0)], tilted=tilted)

    def test_at_the_edge_nearest_its_place_in_this_view(self):
        canvas = self._pinned(True)
        item = next(i for i in canvas.placed() if i.unit.key == "far")
        self.assertTrue(item.pinned)
        margin, view = canvas.margin(), canvas.projection()
        x, y = view.point(0.5, -3.0)
        self.assertGreater(x, canvas.width())
        self.assertLess(y, 0)
        self.assertEqual((item.point.x(), item.point.y()), (canvas.width() - margin, margin))
        self.assertEqual(canvas.unit_at(item.point).unit.key, "far")
        flat = self._pinned(False)
        item = next(i for i in flat.placed() if i.unit.key == "far")
        self.assertEqual((item.point.x(), item.point.y()), (300.0, flat.margin()))

    def test_its_arrow_points_to_where_it_stands_on_the_tilted_ground(self):
        """A unit to the east of the view and a little north: down and to the
        right here, where seen from above it is to the right and up."""
        from gui.positions_canvas import MARK_ADD
        for tilted in (True, False):
            canvas = self._canvas([player(1, 0.5, 0.5), unit("far", MARK_ADD, 6.0, 0.2)], tilted=tilted)
            item = next(i for i in canvas.placed() if i.unit.key == "far")
            self.assertTrue(item.pinned)
            image = painted(canvas, lambda p, canvas=canvas, item=item: canvas._paint_pin(
                p, canvas.colours(), item, canvas.radius()))
            rows = rows_of(image, alpha=True)
            arrow =[(x + 0.5 - item.point.x(), y + 0.5 - item.point.y())
                     for y, row in enumerate(rows) for x, v in enumerate(row) if v >> 24 > 60]
            self.assertGreater(len(arrow), 8)
            dx, dy = (sum(v) / len(arrow) for v in zip(*arrow))
            tx, ty = canvas.projection().point(6.0, 0.2)
            tx, ty = tx - item.point.x(), ty - item.point.y()
            self.assertGreater((dx * tx + dy * ty) / (math.hypot(dx, dy) * math.hypot(tx, ty)), 0.99)
            self.assertEqual(dy > 0, tilted)
            # And the walls keep off it as off any pinned mark's
            self.assertTrue(canvas.wall_gaps(*canvas.layout()).contains(
                type(item.point)(item.point.x() + dx, item.point.y() + dy)))


# ----------------------------------------------- the part of the map shown --

class TestWhatItShows(IsoTestCase):

    def test_the_four_corners_and_their_bounds(self):
        from PySide6.QtCore import QPointF
        canvas = self._canvas([player(1, 0.5, 0.5)], box=(0.3, 0.8, 0.35, 0.6))
        canvas.zoom_by(1.7, QPointF(100, 300))
        canvas.pan_by(31, -17)
        view, quad = canvas.projection(), canvas.visible_quad()
        for corner, pixel in zip(quad, ((0, 0), (600, 0), (600, 400), (0, 400))):
            for got, want in zip(view.point(*corner), pixel):
                self.assertAlmostEqual(got, want, places=6)
        x0, x1, y0, y1 = canvas.visible_box()
        xs, ys = [x for x, _y in quad], [y for _x, y in quad]
        self.assertEqual((x0, x1, y0, y1), (min(xs), max(xs), min(ys), max(ys)))
        # Slanted: each side of the box is touched by one corner alone, so
        # its own corners are places the canvas does not show
        self.assertEqual([xs.count(x0), xs.count(x1), ys.count(y0), ys.count(y1)], [1, 1, 1, 1])
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            px, py = view.point(x, y)
            self.assertFalse(0 <= px <= 600 and 0 <= py <= 400, (x, y))

    def test_every_mark_in_the_picture_stands_in_the_four_corners(self):
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QPolygonF
        units = [player(n, 0.1 + 0.2 * (n % 5), 0.1 + 0.2 * (n // 5)) for n in range(1, 25)]
        canvas = self._canvas(units)
        canvas.zoom_by(2.5, QPointF(200, 150))
        shown = QPolygonF([QPointF(x, y) for x, y in canvas.visible_quad()])
        placed = canvas.placed()
        self.assertTrue(any(item.pinned for item in placed) and not all(item.pinned for item in placed))
        for item in placed:
            inside = shown.containsPoint(QPointF(item.unit.state.x, item.unit.state.y), Qt.OddEvenFill)
            self.assertTrue(inside or item.pinned, item.unit.key)

    def test_a_walls_pieces_are_left_out_by_the_bounds_of_what_is_shown(self):
        """A wall's piece in the corner of the bounds, which the slanted area
        does not reach, is still handed to the painter, and one outside the
        bounds is not: the bounds, not the flat view's box at the same three
        numbers, are what pieces are left out by. (TestTheTrails has the
        trails'.)"""
        from gui.positions_walls import Walls
        canvas = self._canvas([player(1, 0.5, 0.5)])
        x0, x1, y0, y1 = canvas.visible_box()
        inside = ((x0 + (x1 - x0) * 0.02, y0 + (y1 - y0) * 0.02), (x0 + (x1 - x0) * 0.03, y0 + (y1 - y0) * 0.03))
        outside = ((x1 + 0.5, y1 + 0.5), (x1 + 0.6, y1 + 0.6))
        walls = Walls((inside, outside))

        class Paths:
            """A painter noting the paths it is asked to draw."""
            def __init__(self, painter):
                self.painter, self.drawn = painter, []

            def drawPath(self, path):
                self.drawn.append(path)

            def __getattr__(self, name):
                return getattr(self.painter, name)
        seen = []

        def paint(painter):
            notes = Paths(painter)
            walls.paint(notes, canvas.colours(), False, canvas.transform(), canvas.size(), 1.0, True)
            seen.extend(notes.drawn)
        painted(canvas, paint)
        self.assertEqual(len(seen), 1)
        self.assertEqual((seen[0].elementAt(0).x, seen[0].elementAt(0).y), inside[0])


# --------------------------------------------------------- the small map --

class TestTheSmallMap(SmallMapTestCase):

    def _tilted(self, zoom=3.0):
        window = self._window(t=ON_ARENA)
        canvas, small = window.canvas, window.small_map
        canvas.set_isometric(True)
        canvas.zoom_by(zoom, canvas.point_of(TANK))     # in on a unit, which stays in view
        self._mark(window)
        return window, canvas, small

    def _mark(self, window):
        """The small map told of the canvas's view, its four corners with it."""
        window.small_map.set_view(window.canvas.visible_box(), window.canvas.visible_quad())

    def _sides(self, shape):
        points = [shape.at(k) for k in range(shape.count())]
        return list(zip(points, points[1:] + points[:1]))

    def test_its_mark_is_the_slanted_area_the_canvas_shows(self):
        from PySide6.QtCore import QPointF, Qt
        _window, canvas, small = self._tilted()
        scale, ox, oy = small.transform()
        quad, shape = canvas.visible_quad(), small.shape()
        self.assertEqual(shape.count(), 4)
        for k, (x, y) in enumerate(quad):
            self.assertAlmostEqual(shape.at(k).x(), ox + x * scale, places=3)
            self.assertAlmostEqual(shape.at(k).y(), oy + y * scale, places=3)
        # A rectangle turned half a right angle, in the bounds the upright
        # one would fill
        for a, b in self._sides(shape):
            self.assertAlmostEqual(abs(b.x() - a.x()), abs(b.y() - a.y()), places=3)
            self.assertGreater(abs(b.x() - a.x()), 10)
        for got, want in zip(shape.boundingRect().getCoords(), small.mark().getCoords()):
            self.assertAlmostEqual(got, want, places=3)
        # Every mark in the canvas's picture stands in it; the bounds'
        # corners are not in it
        placed = [item for item in canvas.placed() if not item.pinned]
        self.assertTrue(placed)
        for item in placed:
            at = QPointF(ox + item.unit.state.x * scale, oy + item.unit.state.y * scale)
            self.assertTrue(shape.containsPoint(at, Qt.OddEvenFill))
        self.assertFalse(shape.containsPoint(small.mark().topLeft() + QPointF(2, 2), Qt.OddEvenFill))

    def test_it_is_painted_slanted_and_upright_seen_from_above(self):
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QColor

        from gui.positions_map import MARK_COLORS
        _window, canvas, small = self._tilted()
        violet = QColor(MARK_COLORS[False])

        def is_mark(image, at):
            got = image.pixelColor(round(at.x() - 0.5), round(at.y() - 0.5))
            return all(abs(a - b) <= 40 for a, b in zip(got.getRgb()[:3], violet.getRgb()[:3]))
        image, mark = small.grab().toImage(), small.mark()
        for a, b in self._sides(small.shape()):
            self.assertTrue(is_mark(image, (a + b) / 2))
        corners = [mark.topLeft(), mark.topRight(), mark.bottomLeft(), mark.bottomRight()]
        self.assertFalse(any(is_mark(image, corner) for corner in corners))
        # Seen from above the mark is the rectangle, as it was
        canvas.set_isometric(False)
        small.set_view(canvas.visible_box())
        self.assertIsNone(small.shape())
        image, mark = small.grab().toImage(), small.mark()
        inset = QPointF(0.5, 0.5)
        self.assertTrue(is_mark(image, mark.topLeft() + inset))
        self.assertTrue(is_mark(image, mark.bottomRight() - inset))

    def test_the_slanted_mark_is_never_lost(self):
        """Zoomed far in it keeps its least size and its slant; dragged past
        the picture's edge it stays there, upright; zoomed out it is cut at
        the edge."""
        from PySide6.QtCore import QRectF

        from gui.positions_map import MARK_LEAST_PX
        window, canvas, small = self._tilted(32)
        bounds = small.shape().boundingRect()
        self.assertAlmostEqual(min(bounds.width(), bounds.height()), MARK_LEAST_PX, places=3)
        for a, b in self._sides(small.shape()):
            self.assertAlmostEqual(abs(b.x() - a.x()), abs(b.y() - a.y()), places=3)
        for dx, dy in ((-1e6, 0), (2e6, 0), (0, -1e6), (0, 2e6)):
            canvas.pan_by(dx, dy)
            self._mark(window)
            bounds = small.shape().boundingRect()
            self.assertTrue(QRectF(small.rect()).contains(bounds), (dx, dy))
            self.assertGreaterEqual(min(bounds.width(), bounds.height()), MARK_LEAST_PX - 0.01)
        canvas.reset_view()
        canvas.zoom_by(0.5)
        self._mark(window)
        bounds = small.shape().boundingRect()
        self.assertTrue(QRectF(small.rect()).contains(bounds))
        self.assertGreater(small.shape().count(), 4)        # cut at the picture's edge
        self.assertFalse(small.grab().isNull())

    def test_the_least_mark_is_round_the_place_the_picture_shows(self):
        """Zoomed in past its least size the mark is grown about its middle,
        slanted and upright: grown from a corner it stood beside the place."""
        window, canvas, small = self._tilted(32)
        scale, ox, oy = small.transform()
        for tilted in (True, False):
            canvas.set_isometric(tilted)
            if tilted:
                self._mark(window)
                middle = small.shape().boundingRect().center()
            else:
                small.set_view(canvas.visible_box())
                self.assertIsNone(small.shape())
                middle = small.mark().center()
            x, y = canvas.projection().map_of(canvas.width() / 2, canvas.height() / 2)
            self.assertAlmostEqual(middle.x(), ox + x * scale, places=3)
            self.assertAlmostEqual(middle.y(), oy + y * scale, places=3)

    def test_painted_again_only_when_the_mark_moves(self):
        _window, canvas, small = self._tilted()
        box, quad = canvas.visible_box(), canvas.visible_quad()
        scale = small.transform()[0]
        calls = []
        with mock.patch.object(small, "update", lambda: calls.append(1)):
            small.set_view(box, quad)
            self.assertEqual(calls, [])
            small.set_view(box, tuple((x + 0.1 / scale, y) for x, y in quad))
            self.assertEqual(calls, [])
            # A turn of the area in the same bounds is a move too
            small.set_view(box, tuple((x + 0.3 / scale, y) for x, y in quad))
            self.assertEqual(calls, [1])
            small.set_view(box)
            self.assertEqual(calls, [1, 1])
            small.set_view(box, quad)
            self.assertEqual(calls, [1, 1, 1])


def area_of(points) -> float:
    """The area of a shape, by its corners (x, y) in order."""
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))) / 2


class TestTheSmallMapsMarkAtTheEdge(IsoTestCase):
    """The picture dragged off the place: the slanted mark is cut at the
    small map's edge, and where too little of it is left, a square of the
    least size stays at the edge. The slanted shape never marks more here
    than the canvas shows; the square does."""

    def _small(self, size):
        from gui import positions_map as pm
        canvas = self._canvas([player(1, 0.5, 0.5)], box=(0.4, 0.6, 0.4, 0.6), size=size)
        small = pm.SmallMap()
        self.addCleanup(small.deleteLater)
        small.resize(200, 200)
        wall = ((0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9), (0.1, 0.1))
        small.set_place(pm.Place((wall,), (0.08, 0.92, 0.08, 0.92)), "Map")
        return canvas, small

    def _corners(self, small):
        shape = small.shape()
        return [(shape.at(k).x(), shape.at(k).y()) for k in range(shape.count())]

    def test_dragged_past_the_places_corner_it_shrinks_to_a_square_there(self):
        from gui import positions_map as pm
        least, edge = pm.MARK_LEAST_PX, pm.MARK_PX / 2
        for size in ((600, 500), (1100, 500)):
            canvas, small = self._small(size)
            scale, ox, oy = small.transform()
            marked, in_view, squares = [], [], 0
            for _step in range(70):
                canvas.pan_by(0, 20)    # the picture down: the view to the north west, past the corner
                small.set_view(canvas.visible_box(), canvas.visible_quad())
                quad = [(ox + x * scale, oy + y * scale) for x, y in canvas.visible_quad()]
                seen = pm._cut(quad, 0, 0, small.width(), small.height())
                corners = self._corners(small)
                marked.append(area_of(corners))
                in_view.append(area_of(seen) if seen else 0.0)
                xs, ys = [x for x, _y in corners], [y for _x, y in corners]
                bounds = (min(xs), min(ys), max(xs), max(ys))
                if len(corners) == 4 and bounds == (edge, edge, edge + least, edge + least):
                    # The square, in the corner the view left by: little or
                    # nothing of the place is in the picture
                    squares += 1
                    self.assertLess(in_view[-1], least * least, (size, _step))
                else:
                    # The slanted shape, never more than what is in the picture
                    self.assertLessEqual(marked[-1], in_view[-1] + 1e-6, (size, _step))
                    self.assertGreaterEqual(min(bounds[2] - bounds[0], bounds[3] - bounds[1]),
                                            least - 1e-6, (size, _step))
            self.assertGreater(squares, 5)
            self.assertEqual(in_view[-1], 0.0)
            self.assertGreater(marked[0], 20 * least * least)
            # It does not grow as the reader drags away (a thin slanted mark
            # may step up to the square), and it ends as the square
            for before, after in pairwise(marked):
                self.assertLessEqual(after, max(before, least * least) + 1e-6, size)
            self.assertAlmostEqual(marked[-1], least * least, places=6)
            self.assertFalse(small.grab().isNull())

    def test_the_square_is_at_the_point_nearest_to_what_the_canvas_shows(self):
        from gui.positions_map import _nearest
        room = (1.0, 1.0, 199.0, 199.0)
        # A corner of the shape beside the picture: straight across from it
        self.assertEqual(_nearest([(250, 100), (300, 50), (350, 100), (300, 150)], *room), (199.0, 100))
        self.assertEqual(_nearest([(100, -50), (150, -100), (100, -150), (50, -100)], *room), (100, 1.0))
        # A side of the shape past the picture's corner: that corner
        self.assertEqual(_nearest([(230, -100), (330, 0), (430, -100), (330, -200)], *room), (199.0, 1.0))
        self.assertEqual(_nearest([(-30, 300), (-130, 200), (-230, 300), (-130, 400)], *room), (1.0, 199.0))
        # And the mark goes there: dragged off to the east of the place
        canvas, small = self._small((600, 500))
        canvas.pan_by(-4000, -2000)     # the picture up and left: the view to the map's east
        small.set_view(canvas.visible_box(), canvas.visible_quad())
        corners = self._corners(small)
        xs, ys = [x for x, _y in corners], [y for _x, y in corners]
        self.assertEqual((min(xs), max(xs)), (187.0, 199.0))
        self.assertAlmostEqual(max(ys) - min(ys), 12.0, places=6)
        scale, ox, oy = small.transform()
        nearest = min((ox + x * scale, oy + y * scale) for x, y in canvas.visible_quad())
        self.assertAlmostEqual((min(ys) + max(ys)) / 2, nearest[1], places=6)


# ------------------------------------------------------------ the ground --

class TestTheGreyMap(ShadeTestCase):

    def _ground(self, canvas, sharp):
        from PySide6.QtGui import QImage, QPainter
        image = QImage(canvas.size() * sharp, QImage.Format_RGB32)
        image.setDevicePixelRatio(sharp)
        image.fill(0xff00ff)
        painter = QPainter(image)
        with mock.patch.object(canvas, "_paint_grid", lambda *_args: None):
            canvas._paint_ground(painter, canvas.colours(), canvas.transform())
        painter.end()
        return rows_of(image)

    def test_it_lies_where_the_projection_puts_the_map(self):
        """Each field under the places it has on the map, in the theme's
        tones, also zoomed, dragged past the map's edge, where the paper goes
        on, and on a scaled display."""
        from gui.positions_shade import tones
        canvas, seen = self._window(t=ON_ARENA, unit=None).canvas, set()
        canvas.set_isometric(True)
        for dark, window, base in THEMES:
            in_theme(canvas, window, base)
            colour = [each.rgb() for each in tones(canvas.colours(), dark)]
            for zoom, dx, dy in ((1, 0, 0), (0.5, 0, 0), (0.5, -250, 90), (5, 40, 0)):
                canvas.reset_view()
                canvas.zoom_by(zoom)
                canvas.pan_by(dx, dy)
                view = canvas.projection()
                for sharp in (1, 2):
                    rows = self._ground(canvas, sharp)
                    for y in range(3, len(rows), 23):
                        for x in range(3, len(rows[y]), 23):
                            at = view.map_of((x + 0.5) / sharp, (y + 0.5) / sharp)
                            # Not the seam of two fields, which is blended
                            # as the picture is tilted and again as it is drawn
                            if min(abs(v - seam) for v in at for seam in (0.25, 0.5, 0.75)) < 2.5 / SIDE:
                                continue
                            grey = field_of(*at)
                            seen.add((grey, all(0 <= v <= 1 for v in at)))
                            got, want = rows[y][x], colour[grey]
                            self.assertLessEqual(max(abs((got >> k & 255) - (want >> k & 255))
                                                     for k in (0, 8, 16)), 1, (dark, zoom, dx, sharp, at))
        self.assertEqual(seen, {(grey, True) for grey in (*FIELDS.values(), PAPER)} | {(PAPER, False)})

    def test_the_tilted_picture_is_made_once_for_a_theme_and_kept(self):
        """Not turned at every paint: the same picture at every zoom, a new
        one for another theme, and none seen from above."""
        canvas = self._window(t=ON_ARENA).canvas
        shade = canvas.shade()
        canvas.grab()
        self.assertIsNone(shade._slanted[1])
        canvas.set_isometric(True)
        kept = []
        for _dark, window, base in THEMES[:2]:
            in_theme(canvas, window, base)
            for zoom in (1, 3):
                canvas.zoom_by(zoom)
                canvas.grab()
                kept.append(shade._slanted[1])
        self.assertIsNotNone(kept[0])
        self.assertIs(kept[0], kept[1])
        self.assertIsNot(kept[1], kept[2])
        self.assertIs(kept[2], kept[3])
        # Two pixels to one of the map's straight across, one up and down:
        # 2 x sqrt(2) times as wide, sqrt(2) times as high
        self.assertEqual(kept[0].width(), math.ceil(2 * math.sqrt(2) * SIDE))
        self.assertEqual(kept[0].height(), math.ceil(math.sqrt(2) * SIDE))

    def test_only_the_maps_drawn_last_keep_a_tilted_picture(self):
        from PySide6.QtGui import QImage, QPainter

        from gui import positions_shade
        from gui.positions_canvas import colors
        self.addCleanup(positions_shade._tilted.clear)
        self.assertEqual(positions_shade.TILTED_KEPT, 2)
        shades = []
        for _ in range(3):
            picture = QImage(SIDE, SIDE, QImage.Format_RGB32)
            picture.fill(0x808080)
            shades.append(positions_shade.Shade(picture))
        target = QImage(200, 200, QImage.Format_RGB32)

        def draw(shade, tilted=True):
            painter = QPainter(target)
            shade.paint(painter, colors(False), False, (150.0, 100.0, 20.0), target.size(), tilted)
            painter.end()

        def kept():
            return [shade._slanted[1] is not None for shade in shades]
        draw(shades[0])
        draw(shades[1])
        first = shades[0]._slanted[1]
        self.assertEqual(kept(), [True, True, False])
        # The first drawn again, then a third: the second is the one not
        # drawn for longest, though the first's picture is the oldest
        draw(shades[0])
        draw(shades[2])
        self.assertEqual(kept(), [True, False, True])
        self.assertIs(shades[0]._slanted[1], first)
        draw(shades[1], tilted=False)       # seen from above asks for none
        self.assertEqual(kept(), [True, False, True])
        draw(shades[1])
        self.assertEqual(kept(), [False, True, True])

    def test_the_ground_is_painted_once_and_the_walls_keep_off_the_marks(self):
        """Seen from above the ground and the grid are painted again in the
        marks' gaps. Here the walls' own stroke is cut there, so the ground
        is painted once, and what is in the gaps is the ground as it is
        without walls all the same."""
        from PySide6.QtCore import QPointF

        from gui.positions_walls import Walls
        for tilted, times in ((False, 2), (True, 1)):
            for unit_key in (DPS, TANK):
                canvas = self._window(t=ON_ARENA, unit=unit_key).canvas
                canvas.set_isometric(tilted)
                self.assertIsNotNone(canvas.shade())
                canvas.set_walls(Walls(lattice(9 / canvas.transform()[0], canvas.visible_box())))
                calls, real = [], canvas._paint_ground

                def record(painter, colours, at, calls=calls, real=real):
                    # Not a mock: it would keep the painter after its widget
                    calls.append(at)
                    return real(painter, colours, at)
                with mock.patch.object(canvas, "_paint_ground", record):
                    canvas.grab()
                self.assertEqual(len(calls), times, tilted)
                gaps, pixels = canvas.wall_gaps(*canvas.layout()), self._wall_pixels(canvas)
                self.assertGreater(len(pixels), 1000)
                # A pixel wholly in a gap, not on its soft edge
                self.assertEqual([at for at in pixels if all(
                    gaps.contains(QPointF(at[0] + dx, at[1] + dy)) for dx in (-1, 2) for dy in (-1, 2))], [])


class TestTheWalls(WallsTestCase):

    def test_drawn_where_they_stand_on_the_tilted_ground(self):
        """The room's walls at the places' own scale: each pixel of them,
        taken back to the map, is on a wall."""
        canvas = self._window(t=ON_ARENA).canvas
        canvas.set_isometric(True)
        self.assertIsNotNone(canvas.walls())
        pixels, view = self._wall_pixels(canvas), canvas.projection()
        self.assertGreater(len(pixels), 300)
        for x, y in pixels:
            place = view.map_of(x + 0.5, y + 0.5)
            off = min(abs(abs(v - 0.5) - 0.14) for v in place) * view.scale * ACROSS
            self.assertLess(off, 2.1, place)
        # All four walls of the room, not one or two
        sides = {(k, v > 0.5) for x, y in pixels
                 for k, v in enumerate(view.map_of(x + 0.5, y + 0.5)) if abs(abs(v - 0.5) - 0.14) < 0.004}
        self.assertEqual(len(sides), 4)

    def test_the_line_is_as_wide_as_seen_from_above(self):
        """2 px of the canvas across, on a scaled display too: along a row of
        the picture a wall that runs north and south is cut at a slant, 2 px
        over the sine of its slope of one in two."""
        from gui.positions_walls import Walls, line_colour
        canvas = self._window(t=ON_ARENA).canvas
        canvas.set_isometric(True)
        middle = canvas.projection().map_of(canvas.width() / 2, 100.5)
        canvas.set_walls(Walls((((middle[0], -5.0), (middle[0], 5.0)),)))
        colours = canvas.colours()
        colour = line_colour(colours, False)
        for sharp in (1, 2):
            with mock.patch.object(canvas, "_paint_grid", lambda *_args: None), \
                    mock.patch.object(canvas, "devicePixelRatioF", lambda sharp=sharp: float(sharp)):
                rows = rows_of(painted(canvas, lambda painter: canvas._paint_walls(
                    painter, colours, canvas.transform(), [], []), colours["base"], sharp))
            row = rows[100 * sharp]
            self.assertIn(colour.rgb() & 0xffffff, {v & 0xffffff for v in row})
            self.assertAlmostEqual(ink([row], colour, colours["base"]), 2 * sharp * math.sqrt(5), delta=0.25)

    def test_no_wall_touches_a_mark(self):
        """With walls all over the map: none within the gap of a mark as it
        is painted here, its turned nose with it, nor of a badge, and none
        kept far off."""
        from PySide6.QtGui import QFont, QImage, QPainter

        from gui.positions_canvas import MARK_PLAYER, number_font
        from gui.positions_walls import Walls
        seen = set()
        for unit_key, zoom, together in ((DPS, 1, False), (TANK, 1, False), (HEALER, 3, False),
                                         (None, 0.6, False), (None, 1, True), (TANK, 1, True)):
            window = self._window(t=ON_ARENA, unit=unit_key)
            canvas = window.canvas
            canvas.set_isometric(True)
            if together:    # the players on one spot: a badge
                scene = canvas.scene()
                canvas.set_scene(scene._replace(units=[
                    each._replace(state=each.state._replace(x=0.5, y=0.5))
                    if each.mark == MARK_PLAYER else each for each in scene.units]), window._names)
            canvas.zoom_by(zoom)
            canvas.set_walls(Walls(lattice(12 / canvas.transform()[0], canvas.visible_box())))
            walls = self._wall_pixels(canvas)
            self.assertGreater(len(walls), 1000)
            singles, piles = canvas.layout()
            marks = QImage(canvas.size(), QImage.Format_ARGB32_Premultiplied)
            marks.fill(0)
            painter = QPainter(marks)
            painter.setRenderHint(QPainter.Antialiasing)
            selected = canvas.scene().selected
            for item in singles:
                seen.add((item.unit.mark, item.pinned))
                canvas._paint_unit(painter, canvas.colours(), item, canvas.radius(),
                                   number_font(canvas.font()), QFont(canvas.font()),
                                   item.unit.key == selected)
            for pile in piles:
                seen.add("pile")
                canvas._paint_pile(painter, canvas.colours(), pile, canvas.radius(),
                                   number_font(canvas.font()))
            painter.end()
            gap = 2                 # GAP_PX is 3: one for the line's soft edge
            near = [(dx, dy) for dx in range(-gap, gap + 1) for dy in range(-gap, gap + 1)
                    if math.hypot(dx, dy) <= gap]
            rows = rows_of(marks, alpha=True)
            close ={(x, y) for y, row in enumerate(rows) for x, v in enumerate(row)
                     if v >> 24 > 40 and any((x + dx, y + dy) in walls for dx, dy in near)}
            self.assertEqual(close, set(), (unit_key, zoom, together))
            for item in singles:
                reach = canvas.radius() * 1.8 + 22
                x, y = item.point.x(), item.point.y()
                self.assertTrue(any(math.hypot(px - x, py - y) < reach for px, py in walls),
                                (unit_key, zoom, item.unit.key))
        self.assertIn("pile", seen)
        self.assertGreaterEqual(len({what[0] for what in seen if what != "pile"}), 3)

    def test_the_reader_is_told_of_the_walls_in_the_tilted_view(self):
        """By the slanted area the canvas shows: a wall in it is told. One
        that the flat view at the same three numbers would show, and this
        one does not, is not, and neither is one in the corners of the box
        of the map round that area, which the canvas does not show."""
        from gui.positions_walls import Walls
        window = self._window(t=ON_ARENA)
        canvas = window.canvas
        window.isometric_action.trigger()
        canvas.zoom_by(6)
        x0, x1, y0, y1 = canvas.visible_box()
        flat = canvas.projection()._replace(tilted=False).map_bounds(canvas.width(), canvas.height())
        self.assertFalse(flat[0] < (x0 + x1) / 2 < flat[1] and flat[2] < (y0 + y1) / 2 < flat[3])
        in_a_corner = [((x0 + (x1 - x0) * across, y0 + (y1 - y0) * down), False)
                       for across in (0.03, 0.97) for down in (0.03, 0.97)]
        for place, told in ((((x0 + x1) / 2, (y0 + y1) / 2), True), *in_a_corner,
                            (((flat[0] + flat[1]) / 2, (flat[2] + flat[3]) / 2), False)):
            canvas.set_walls(Walls(((place, (place[0] + 1e-4, place[1])),)))
            window._describe()
            self.assertEqual(canvas.accessibleDescription().endswith("its walls drawn."), told, place)


def grid_seen(case, canvas) -> None:
    """Each of the grid's lines in the canvas's view has its pixels: half way
    between each two crossings of a line in the picture, clear of the marks,
    the picture with the grid is not the one without."""
    from gui.positions_canvas import GRID_STEPS
    from gui.text_size import scaled_px
    with_grid = rows_of(canvas.grab().toImage())
    with mock.patch.object(canvas, "_paint_grid", lambda *_args: None):
        without = rows_of(canvas.grab().toImage())
    view = canvas.projection()
    step = next(s for s in GRID_STEPS if s * view.scale >= scaled_px(56))
    x0, x1, y0, y1 = canvas.visible_box()
    wide, high = canvas.width(), canvas.height()
    marks = [item.point for item in canvas.placed()]
    looked = [0, 0]
    for way, (low, top, start, end) in enumerate(((x0, x1, y0, y1), (y0, y1, x0, x1))):
        for k in range(math.ceil(low / step), math.floor(top / step) + 1):
            along = math.ceil(start / step) * step + step / 2
            while along < end:
                place = (k * step, along) if way == 0 else (along, k * step)
                along += step
                x, y = view.point(*place)
                if not (3 <= x < wide - 3 and 3 <= y < high - 3):
                    continue
                if any(math.hypot(x - mark.x(), y - mark.y()) < 60 for mark in marks):
                    continue
                looked[way] += 1
                near = [(int(x) + dx, int(y) + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
                case.assertTrue(any(with_grid[j][i] != without[j][i] for i, j in near), (way, k, place))
    case.assertGreater(min(looked), 8)


class TestTheGrid(IsoTestCase):

    def test_it_is_the_maps_own_lines_slanted(self):
        from gui.positions_canvas import GRID_STEPS
        from gui.text_size import scaled_px
        canvas = self._canvas([player(1, 0.5, 0.5)], size=(500, 360))
        with_grid = rows_of(canvas.grab().toImage())
        with mock.patch.object(canvas, "_paint_grid", lambda *_args: None):
            without = rows_of(canvas.grab().toImage())
        lines = [(x, y) for y, (one, two) in enumerate(zip(with_grid, without))
                 for x, (a, b) in enumerate(zip(one, two)) if a != b]
        self.assertGreater(len(lines), canvas.width())
        view = canvas.projection()
        step = next(s for s in GRID_STEPS if s * view.scale >= scaled_px(56))
        ways = [0, 0]
        for x, y in lines:
            place = view.map_of(x + 0.5, y + 0.5)
            off = [abs(v - round(v / step) * step) * view.scale * ACROSS for v in place]
            self.assertLess(min(off), 1.3, (x, y))
            if max(off) > 4:        # clear of a crossing, where a pixel is near lines both ways
                ways[off.index(min(off))] += 1
        self.assertGreater(min(ways), canvas.width())       # lines both ways
        # A pixel wide: a line goes two across to one up, so each line that
        # crosses a column of the picture has one pixel in it
        for x in (40, 130, 370, 460):
            ends = zip(view.map_of(x + 0.5, 0), view.map_of(x + 0.5, canvas.height()))
            crossed = sum(abs(math.floor(top / step) - math.floor(bottom / step)) for top, bottom in ends)
            self.assertGreater(crossed, 5, x)
            self.assertLessEqual(abs(sum(1 for at, _y in lines if at == x) - crossed), 1, x)

    def test_every_line_both_ways_over_the_whole_canvas(self):
        """From the lines to the pixels: none is missing, at the fitted view
        and zoomed and dragged."""
        canvas = self._canvas([player(1, 0.5, 0.5)], size=(500, 360))
        grid_seen(self, canvas)
        canvas.zoom_by(2)
        canvas.pan_by(90, -60)
        grid_seen(self, canvas)

    def test_every_line_both_ways_in_a_view_fitted_to_a_room(self):
        """As a fight's is: no edge of the map is in the picture, and the
        lines of each way start at another number than the other's."""
        for box in ((0.45, 0.55, 0.45, 0.55), (0.75, 0.85, 0.1, 0.2), (0.1, 0.2, 0.75, 0.85)):
            with self.subTest(box=box):
                unit = player(1, (box[0] + box[1]) / 2, (box[2] + box[3]) / 2)
                grid_seen(self, self._canvas([unit], box=box, size=(500, 360)))

    def test_its_lines_are_not_smoothed(self):
        """A line two pixels across to one up is drawn in whole pixels of one
        tone; smoothed, the lines were most of what this view cost over the
        flat one on a scaled display."""
        from PySide6.QtGui import QPainter
        canvas = self._canvas([], size=(500, 360))
        colours = canvas.colours()
        hints = []

        def paint(painter):
            canvas._paint_grid(painter, colours, *canvas.transform())
            hints.append(painter.testRenderHint(QPainter.Antialiasing))
        for sharp in (1, 2):
            tones = {v for row in rows_of(painted(canvas, paint, colours["base"], sharp)) for v in row}
            # The surface, a line on it, and two lines where they cross
            self.assertEqual(len(tones), 3, sharp)
        self.assertEqual(hints, [True, True])       # and the painter is handed on as it came


class TestTheGridOnTheGreyMap(ShadeTestCase):

    def test_it_goes_on_over_the_grey_map(self):
        canvas = self._window(t=ON_ARENA, unit=None).canvas
        canvas.set_isometric(True)
        canvas.zoom_by(0.5)
        self.assertIsNotNone(canvas.shade())
        with_grid = canvas.grab().toImage()
        with mock.patch.object(canvas, "_paint_grid", lambda *_args: None):
            self.assertNotEqual(canvas.grab().toImage(), with_grid)


class TestTheTrails(ViewTestCase):

    def test_a_trail_lies_on_the_tilted_ground_as_wide_as_seen_from_above(self):
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QPainterPath

        from gui import positions_canvas as pc
        from gui import positions_trails as trails
        canvas = self._window(t=AFTER, unit=None).canvas
        colours = canvas.colours()
        ends = (QPointF(150.3, 150.3), QPointF(350.3, 250.3))
        width = pc.TRAIL_EVERY_WIDEST_PX        # one of many's, at its newest
        for tilted in (True, False):
            canvas.set_isometric(tilted)
            view = canvas.projection()
            a, b = (view.map_of(end.x(), end.y()) for end in ends)
            path = QPainterPath(QPointF(*a))
            path.lineTo(QPointF(*b))
            strokes = [(SimpleNamespace(key="x", mark=pc.MARK_PLAYER),
                        SimpleNamespace(paths={(trails.SOLID, trails.TAPER_BANDS - 1): path}))]
            with mock.patch.object(canvas, "trail_strokes", lambda strokes=strokes: strokes):
                rows = rows_of(painted(canvas, lambda painter: canvas._paint_trails(painter, colours),
                                       colours["base"]))
            base = colours["base"].rgb()
            drawn = [(x, y) for y, row in enumerate(rows) for x, v in enumerate(row) if v != base]
            self.assertGreater(len(drawn), 200)
            (ax, ay), (bx, by) = ((end.x(), end.y()) for end in ends)
            long = math.hypot(bx - ax, by - ay)
            for x, y in drawn:
                along = ((x + 0.5 - ax) * (bx - ax) + (y + 0.5 - ay) * (by - ay)) / long
                across = abs((x + 0.5 - ax) * (by - ay) - (y + 0.5 - ay) * (bx - ax)) / long
                self.assertLess(across, width / 2 + 1.0, (tilted, x, y))
                self.assertTrue(-2 < along < long + 2, (tilted, x, y))
            self.assertAlmostEqual(ink(rows, colours["muted"], colours["base"]) / long, width, delta=0.1)

    def test_a_trail_is_in_the_painted_canvas_under_the_icons_and_the_marks(self):
        """Here the trails are painted before the icons; seen from above,
        after them, as they always were. Under the marks in both."""
        canvas = self._window(t=AFTER, unit=HEALER).canvas
        canvas.set_isometric(True)
        with_trail = canvas.grab().toImage()
        with mock.patch.object(canvas, "trail_strokes", list):
            self.assertNotEqual(canvas.grab().toImage(), with_trail)
        names = [name for name, *_rest in painted_in_order(canvas)]
        self.assertLess(names.index("_paint_trails"), names.index("_paint_icons"))
        self.assertLess(names.index("_paint_icons"), names.index("_paint_unit"))
        canvas.set_isometric(False)
        names = [name for name, *_rest in painted_in_order(canvas)]
        self.assertLess(names.index("_paint_icons"), names.index("_paint_trails"))
        self.assertLess(names.index("_paint_trails"), names.index("_paint_unit"))

    def test_they_are_worked_out_again_for_the_other_view(self):
        """The same three numbers of a transform are two views: the kept
        strokes are of the view they were worked out in."""
        canvas = self._window(t=AFTER, unit=HEALER).canvas
        at = canvas.transform()
        with mock.patch.object(canvas, "transform", lambda: at):
            first = canvas.trail_strokes()
            self.assertTrue(first)
            self.assertIs(canvas.trail_strokes(), first)
            canvas.set_isometric(True)
            second = canvas.trail_strokes()
            self.assertIsNot(second, first)
            self.assertIs(canvas.trail_strokes(), second)
            canvas.set_isometric(False)
            self.assertIsNot(canvas.trail_strokes(), second)

    def test_a_trails_pieces_are_left_out_by_the_bounds_of_what_is_shown(self):
        """The part of the map a trail's pieces are kept for: the canvas's
        own box seen from above, and here the bounds of the slanted area,
        which is another part of the map at the same three numbers."""
        from gui import positions_trails as trails
        canvas = self._window(t=AFTER, unit=HEALER).canvas
        seen, real = [], trails.stroke

        def record(*args):
            seen.append(args[-1])
            return real(*args)
        for tilted in (True, False):
            canvas.set_isometric(tilted)
            canvas.zoom_by(1.5)
            del seen[:]
            with mock.patch.object(trails, "stroke", record):
                canvas.pan_by(20, -10)      # a new view: worked out again, by whoever asks first
                self.assertTrue(canvas.trail_strokes())
            x0, x1, y0, y1 = canvas.visible_box()
            for got, want in zip(seen[-1].getCoords(), (x0, y0, x1, y1)):
                self.assertAlmostEqual(got, want, places=9)
            scale, ox, _oy = canvas.transform()
            self.assertEqual(abs(seen[-1].left() - -ox / scale) < 1e-9, not tilted)

    def test_the_labels_keep_off_the_trails_end_where_it_is_drawn(self):
        from gui import positions_canvas as pc
        from gui import positions_trails as trails
        window = self._window(t=AFTER, unit=HEALER)
        canvas = window.canvas
        canvas.set_isometric(True)
        boxes, view = canvas.trail_head_boxes(), canvas.projection()
        self.assertTrue(boxes)
        healer = self._unit(window, HEALER)
        hx, hy = view.point(healer.state.x, healer.state.y)
        stroke = next(stroke for unit_at, stroke in canvas.trail_strokes() if unit_at.key == HEALER)
        points = [view.point(path.elementAt(k).x, path.elementAt(k).y)
                  for (_style, band), path in stroke.paths.items() if band == trails.TAPER_BANDS - 1
                  for k in range(path.elementCount())]
        for box in boxes:
            centre = box.center()
            self.assertLessEqual(math.hypot(centre.x() - hx, centre.y() - hy),
                                 pc.TRAIL_HEAD_RADII * canvas.radius() + 1e-6)
            self.assertTrue(any(math.hypot(centre.x() - x, centre.y() - y) < 1e-6 for x, y in points))
        # The mark's own place is one of them
        self.assertTrue(any(box.contains(*canvas.point_of(HEALER).toTuple()) for box in boxes))


# --------------------------------------------------- Show's Isometric view --

class TestShowsIsometricView(SmallMapTestCase):
    """The window's side: Show's item, the canvas and the small map it
    turns, and whom it tells."""

    def _corners(self, shape):
        return [(shape.at(k).x(), shape.at(k).y()) for k in range(shape.count())]

    def _told_the_canvass(self, window):
        """The small map's mark is the one of the canvas's view now: as a
        small map of its size and place draws it, told of that view."""
        from gui.positions_map import SmallMap
        canvas, small = window.canvas, window.small_map
        fresh = SmallMap()
        self.addCleanup(fresh.deleteLater)
        fresh.resize(small.size())
        fresh.set_place(small.place())
        fresh.set_view(canvas.visible_box(), canvas.visible_quad() if canvas.isometric() else None)
        self.assertEqual(small.mark(), fresh.mark())
        if not canvas.isometric():
            self.assertIsNone(small.shape())
            return
        self.assertEqual(self._corners(small.shape()), self._corners(fresh.shape()))

    def test_an_item_straight_after_map_off_at_first(self):
        from gui.positions_window import ISOMETRIC_ITEM, ISOMETRIC_TIP, OUTLINE_TIP
        window = self._window(t=ON_ARENA)
        actions, action = window.show_menu.actions(), window.isometric_action
        self.assertEqual(actions.index(action), actions.index(window.outline_action) + 1)
        # Then Markers (#532), and the icons' sizes after it
        self.assertEqual(actions.index(window.markers_menu.menuAction()), actions.index(action) + 1)
        self.assertEqual(actions.index(window.icon_menu.menuAction()), actions.index(action) + 2)
        self.assertEqual((action.text(), ISOMETRIC_ITEM), ("Isometric view", "Isometric view"))
        self.assertTrue(action.isCheckable())
        self.assertFalse(action.isChecked() or window.isometric() or window.canvas.isometric())
        self.assertIsNone(window.small_map.shape())
        # A hover as its neighbours have, shown by the menu, and no key
        self.assertEqual(action.toolTip(), ISOMETRIC_TIP)
        self.assertIn("north to the upper right", ISOMETRIC_TIP)
        self.assertNotEqual(ISOMETRIC_TIP, OUTLINE_TIP)
        self.assertTrue(window.show_menu.toolTipsVisible())
        self.assertTrue(action.shortcut().isEmpty())

    def test_a_click_tilts_the_picture_and_slants_the_small_maps_mark(self):
        window = self._window(t=ON_ARENA)
        canvas, small = window.canvas, window.small_map
        canvas.zoom_by(3.0, canvas.point_of(TANK))      # in, so the mark is cut by no edge
        flat, upright = whole_rows(canvas), whole_rows(small)
        window.isometric_action.trigger()
        self.assertTrue(window.isometric())
        self.assertTrue(canvas.isometric())
        self.assertNotEqual(whole_rows(canvas), flat)
        scale, ox, oy = small.transform()
        corners = self._corners(small.shape())
        self.assertEqual(len(corners), 4)
        for (x, y), (qx, qy) in zip(corners, canvas.visible_quad()):
            self.assertAlmostEqual(x, ox + qx * scale, places=3)
            self.assertAlmostEqual(y, oy + qy * scale, places=3)
        self.assertNotEqual(whole_rows(small), upright)
        window.isometric_action.trigger()
        self.assertFalse(window.isometric() or canvas.isometric())
        self.assertIsNone(small.shape())
        self.assertEqual(whole_rows(canvas), flat)
        self.assertEqual(whole_rows(small), upright)

    def test_told_at_the_readers_click_alone(self):
        window = self._window(t=ON_ARENA)
        told = []
        window.isometric_changed.connect(told.append)
        window.isometric_action.trigger()
        self.assertEqual(told, [True])
        window.isometric_action.trigger()
        self.assertEqual(told, [True, False])
        said = window.canvas.accessibleDescription()
        window.set_isometric(True)      # the settings'
        self.assertEqual(told, [True, False])
        self.assertTrue(window.isometric_action.isChecked() and window.canvas.isometric())
        self._told_the_canvass(window)
        self.assertNotIn("Isometric", said)
        self.assertIn("Isometric view, north to the upper right.",
                      window.canvas.accessibleDescription())
        window.set_isometric(False)
        self.assertEqual(told, [True, False])
        self.assertFalse(window.isometric_action.isChecked() or window.canvas.isometric())
        self._told_the_canvass(window)
        self.assertEqual(window.canvas.accessibleDescription(), said)

    def test_the_settings_choice_comes_before_any_fight(self):
        """As the main window gives it, at the window's making: nothing to
        draw or describe yet, and the first fight opens tilted."""
        from fight_reread import RereadEvent
        from gui.name_mask import NameMask
        from gui.positions_window import PositionsWindow
        window = PositionsWindow()
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        told = []
        window.isometric_changed.connect(told.append)
        window.set_isometric(True)
        self.assertEqual((window.isometric(), window.canvas.isometric(), told), (True, True, []))
        self.assertEqual(window.canvas.accessibleDescription(), "")
        window.resize(1120, 700)
        window.open(self.entry, ON_ARENA, DPS, dark=False, names=NameMask.for_entry(self.entry, False))
        window.reread_done(RereadEvent("loaded", self.entry.locator, self.states))
        self._widen(window, self.SIDE_PX)
        self.assertTrue(window.canvas.isometric())
        self.assertIn("Isometric view, north to the upper right.",
                      window.canvas.accessibleDescription())
        self._told_the_canvass(window)
        self.assertIsNotNone(window.small_map.shape())

    def test_a_fights_view_is_fitted_to_where_its_group_stands(self):
        """The window's scene carries its frame's bounds with its box
        (fit_boxes), and the canvas fits them: no player who stood within
        them is pinned to the edge, and Fit and the switch come back to
        them."""
        from gui import positions_tilt as tilt
        from gui.positions_canvas import MARK_PLAYER, fit_boxes
        window = self._window(t=ON_ARENA)
        canvas, scene = window.canvas, window.scene()
        fit = fit_boxes(self.states)[scene.frame]
        self.assertIsNotNone(fit.bounds)
        self.assertEqual((scene.box, scene.bounds), (fit.box, fit.bounds))
        window.isometric_action.trigger()
        fitted = tilt.fit_bounds(fit.bounds, canvas.width(), canvas.height(), canvas.margin())
        self.assertEqual(canvas.projection(), fitted)
        self.assertNotEqual(fitted, tilt.fit_bounds(tilt.corner_bounds(fit.box), canvas.width(),
                                                    canvas.height(), canvas.margin()))
        left, right, top, bottom = fit.bounds
        players = [item for item in canvas.placed() if item.unit.mark == MARK_PLAYER]
        self.assertTrue(players)
        for item in players:
            u, v = tilt.unit(item.unit.state.x, item.unit.state.y)
            if left <= u <= right and top <= v <= bottom:
                self.assertFalse(item.pinned, item.unit.key)
        self.assertTrue(any(not item.pinned for item in players))
        window.zoom_in()
        self.assertNotEqual(canvas.projection(), fitted)
        window.fit_view()
        self.assertEqual(canvas.projection(), fitted)
        window.isometric_action.trigger()
        window.isometric_action.trigger()
        self.assertEqual(canvas.projection(), fitted)
        self._told_the_canvass(window)

    def test_the_readers_view_is_kept_and_moves_the_slanted_mark(self):
        window = self._window(t=ON_ARENA)
        canvas, small = window.canvas, window.small_map
        canvas.zoom_by(3.0, canvas.point_of(TANK))
        canvas.pan_by(15, -10)
        zoom, shift, flat = canvas.zoom(), canvas.shift(), canvas.transform()
        middle = canvas.projection().map_of(canvas.width() / 2, canvas.height() / 2)
        window.isometric_action.trigger()
        # The zoom, and the place in the middle of the canvas: the shift is
        # from this view's own fitted middle
        self.assertEqual(canvas.zoom(), zoom)
        for got, want in zip(canvas.projection().map_of(canvas.width() / 2, canvas.height() / 2),
                             middle):
            self.assertAlmostEqual(got, want, places=9)
        window.isometric_action.trigger()
        self.assertEqual((canvas.zoom(), canvas.shift(), canvas.transform()), (zoom, shift, flat))
        window.isometric_action.trigger()
        self._told_the_canvass(window)
        seen = [self._corners(small.shape())]
        for move in (window.zoom_in, lambda: canvas.pan_by(-40, 25), window.zoom_out,
                     lambda: window.resize(1000, 640), window.fit_view):
            move()
            _ensure_app().processEvents()
            self._told_the_canvass(window)
            seen.append(self._corners(small.shape()))
        self.assertEqual(len({tuple(corners) for corners in seen}), len(seen))

    def test_the_slanted_mark_follows_the_view_at_every_frame(self):
        """While the fight plays and the view follows the group, also
        between two descriptions: the scene of each frame has the bounds
        the following view gives for its moment, and the canvas fits
        them."""
        from gui import positions_tilt as tilt
        window = self._window(t=ON_ARENA)

        def fit_at(t):
            x = 0.45 + (t - ON_ARENA) / 1e5
            u, v = tilt.unit(x, 0.47)
            return tilt.Fit((x, x + 0.05, 0.45, 0.5), (u - 0.03, u + 0.03, v - 0.01, v + 0.01))

        class Follow:
            def follows(self, frame):
                return True

            def box_at(self, frame, t):
                return fit_at(t)

            def usual_side(self, frame):
                return 0.05
        window._follow = Follow()
        window.isometric_action.trigger()
        canvas, small, seen = window.canvas, window.small_map, []

        def look():
            self._told_the_canvass(window)
            seen.append(tuple(self._corners(small.shape())))
            scene = window.scene()
            self.assertEqual((scene.box, scene.bounds), fit_at(scene.t))
            self.assertEqual(canvas.projection(), tilt.fit_bounds(
                scene.bounds, canvas.width(), canvas.height(), canvas.margin()))
        self._play(window, 15, look)
        self.assertEqual(len(set(seen)), len(seen))
        self.assertTrue(all(len(corners) == 4 for corners in seen))

    def test_a_following_view_with_a_box_alone_is_fitted_by_its_corners(self):
        from gui import positions_tilt as tilt
        window = self._window(t=ON_ARENA)

        class Follow:
            def follows(self, frame):
                return True

            def box_at(self, frame, t):
                return tilt.Fit((0.45, 0.5, 0.45, 0.5))

            def usual_side(self, frame):
                return 0.05
        window._follow = Follow()
        window.isometric_action.trigger()
        window._step(100)
        canvas, scene = window.canvas, window.scene()
        self.assertEqual((scene.box, scene.bounds), ((0.45, 0.5, 0.45, 0.5), None))
        self.assertEqual(canvas.projection(), tilt.fit_bounds(
            tilt.corner_bounds(scene.box), canvas.width(), canvas.height(), canvas.margin()))

    def test_a_scene_says_whether_its_fit_is_the_moments_own(self):
        """build_scene: in a frame the view follows, and in one with no fit
        of its own, which is fitted to the units drawn at the moment, their
        box and their bounds both; not in a frame fitted once for the
        fight."""
        from gui import positions_tilt as tilt
        from gui.positions_canvas import (
            DRAWN,
            box_of,
            build_scene,
            fit_boxes,
            roster_of,
        )
        roster, boxes = roster_of(self.entry), fit_boxes(self.states)
        still = build_scene(self.states, roster, ON_ARENA, boxes=boxes)
        self.assertEqual((still.box, still.bounds, still.moving), (*boxes[still.frame], False))
        self.assertFalse(self._window(t=ON_ARENA).scene().moving)
        own = tilt.Fit((0.45, 0.5, 0.45, 0.5), (0.0, 0.03, 0.3, 0.32))
        for fit in (own, None):
            follow = SimpleNamespace(box_at=lambda frame, t, fit=fit: fit)
            scene = build_scene(self.states, roster, ON_ARENA, boxes=boxes, follow=follow)
            self.assertEqual((scene.box, scene.bounds, scene.moving),
                             (*own, True) if fit else (*boxes[still.frame], False))
        # A frame the fight has no fit for: the units drawn at the moment
        alone = build_scene(self.states, roster, ON_ARENA, boxes={})
        drawn = [each.state for each in alone.units if each.where == DRAWN]
        self.assertGreater(len(drawn), 2)
        fit = box_of([state.x for state in drawn], [state.y for state in drawn])
        self.assertIsNotNone(fit.bounds)
        self.assertEqual((alone.box, alone.bounds, alone.moving), (fit.box, fit.bounds, True))
        self.assertNotEqual(alone.bounds, tilt.corner_bounds(alone.box))

    def test_a_moved_view_that_follows_is_switched_with_the_group_in_it(self):
        """A fight whose view follows the group, the two fits' middles
        another way apart at each moment: zoomed, dragged and switched, and
        played on, the view is as far from the group's middle as the reader
        put it, in this view and back in the one from above, where it is
        the view of a window that was never switched.

        The two windows are compared once both are laid out again. With
        larger text or a display scaled to 150% the line under the canvas
        that names the map takes a second row as the fight plays on ("Not on
        this map: 2"), and a canvas is 14 px lower from its window's next
        events on. The switch back lays its own window out at once and the
        window that was never switched waits for its events: compared at the
        click the two canvases were 347 and 333 px high and their transforms
        7 px apart, in every run with a pixel ratio of 1.5 or an 11 pt
        font."""
        from gui import positions_tilt as tilt

        def fit_at(t):
            x = 0.45 + (t - ON_ARENA) / 1e5
            u, v = tilt.unit(x + 0.025, 0.475)
            off = 0.02 * math.sin((t - ON_ARENA) / 400)
            return tilt.Fit((x, x + 0.05, 0.45, 0.5), (u - 0.03 + off, u + 0.03 + off, v - 0.01, v + 0.01))
        follow = SimpleNamespace(follows=lambda frame: True, box_at=lambda frame, t: fit_at(t),
                                 usual_side=lambda frame: 0.05)
        windows = []
        for _ in range(2):
            window = self._window(t=ON_ARENA)
            window._follow = follow
            window._step(100)
            self.assertTrue(window.scene().moving)
            window.zoom_in()
            window.canvas.pan_by(15, -10)
            windows.append(window)
        window, never = windows
        canvas = window.canvas
        zoom, shift = canvas.zoom(), canvas.shift()
        window.isometric_action.trigger()
        self.assertEqual((canvas.zoom(), canvas.shift()), (zoom, shift))
        ways = set()

        def look():
            scene = window.scene()
            self.assertEqual((scene.box, scene.bounds, scene.moving), (*fit_at(scene.t), True))
            self.assertEqual((canvas.zoom(), canvas.shift()), (zoom, shift))
            self.assertEqual(canvas.projection(), tilt.fit_bounds(
                scene.bounds, canvas.width(), canvas.height(), canvas.margin(), zoom, shift))
            ways.add(round(tilt.middle_of(scene.bounds)[0] - (scene.box[0] + scene.box[1]) / 2, 6))
        self._play(window, 15, look)
        self.assertGreater(len(ways), 10)
        self._play(never, 15, lambda: None)
        self.assertEqual(window.scene().t, never.scene().t)
        window.isometric_action.trigger()
        self.assertEqual((canvas.zoom(), canvas.shift()), (zoom, shift))
        _ensure_app().processEvents()
        self.assertEqual((canvas.zoom(), canvas.shift()), (zoom, shift))
        self.assertEqual(canvas.size(), never.canvas.size())
        self.assertEqual(canvas.transform(), never.canvas.transform())
        self.assertEqual(whole_rows(canvas), whole_rows(never.canvas))

    def test_playing_plays_on_and_the_next_describing_frame_says_it(self):
        window = self._window(t=ON_ARENA)
        window._wall_ms = lambda: 0.0
        window.play()
        said = window.canvas.accessibleDescription()
        self.assertNotIn("Isometric", said)
        window.isometric_action.trigger()
        self.assertTrue(window.is_playing())
        self.assertTrue(window.canvas.isometric())
        self._told_the_canvass(window)
        self.assertEqual(window.canvas.accessibleDescription(), said)
        window._wall_ms = lambda: 500.0
        self.assertFalse(window._tick())
        self.assertEqual(window.canvas.accessibleDescription(), said)
        window._wall_ms = lambda: 1100.0
        self.assertTrue(window._tick())
        self.assertIn("Isometric view, north to the upper right.",
                      window.canvas.accessibleDescription())
        window.pause()
        self.assertTrue(window.canvas.isometric())

    def test_another_fight_and_a_hidden_window_keep_the_view(self):
        """Show's choice is the window's, as its others are: a link to
        another moment, a hide and the next open leave it on."""
        from fight_reread import RereadEvent
        from gui.name_mask import NameMask
        window = self._window(t=ON_ARENA)
        window.isometric_action.trigger()
        window.hide()
        self.assertTrue(window.isometric() and window.canvas.isometric())
        self.assertIsNone(window.small_map.shape())     # nothing shown, no mark
        window.open(self.entry, ON_ARENA + 500, TANK, dark=False,
                    names=NameMask.for_entry(self.entry, False))
        window.reread_done(RereadEvent("loaded", self.entry.locator, self.states))
        self._widen(window, self.SIDE_PX)
        self.assertTrue(window.isometric() and window.canvas.isometric())
        self._told_the_canvass(window)
        self.assertIn("Isometric view", window.canvas.accessibleDescription())


if __name__ == "__main__":
    unittest.main()
