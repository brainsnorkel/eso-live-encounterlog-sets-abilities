#!/usr/bin/env python3
"""The isometric view's arithmetic (gui.positions_tilt): flat, the canvas's old
lines term for term; tilted, the 2:1 projection, its way back, its bounds and
its fit, to where a group stands along the screen's own two axes. No Qt."""

import ast
import math
import random
import unittest
from pathlib import Path

from gui import positions_tilt as tilt
from gui.positions_tilt import (
    C,
    Fit,
    Projection,
    bounds_of,
    corner_bounds,
    fit,
    fit_bounds,
    middle_of,
    turned,
)


def cases(count=200, seed=7):
    """Boxes of a map, widgets and margins, as the canvas has them."""
    rng = random.Random(seed)
    for _ in range(count):
        x0, y0 = rng.uniform(-0.5, 1.2), rng.uniform(-0.5, 1.2)
        box = (x0, x0 + rng.uniform(0.001, 0.8), y0, y0 + rng.uniform(0.001, 0.8))
        yield box, rng.randint(320, 2400), rng.randint(260, 1400), rng.choice((20.0, 23.0, 28.0, 37.0))


class TestFlat(unittest.TestCase):
    """With the view off every figure is the one the canvas worked out
    before there was a tilt: the same terms in the same order, so equal and
    not nearly equal."""

    def test_the_fit_is_the_old_transform(self):
        for box, width, height, margin in cases():
            x0, x1, y0, y1 = box
            w, h = max(1e-9, x1 - x0), max(1e-9, y1 - y0)
            room_w = max(1.0, width - 2 * margin)
            room_h = max(1.0, height - 2 * margin)
            scale = min(room_w / w, room_h / h)
            ox = margin + (room_w - w * scale) / 2 - x0 * scale
            oy = margin + (room_h - h * scale) / 2 - y0 * scale
            self.assertEqual(fit(box, width, height, margin), (scale, ox, oy, False))

    def test_a_box_of_no_size_and_a_widget_of_no_room(self):
        view = fit((0.5, 0.5, 0.5, 0.5), 10, 10, 20.0)
        self.assertEqual(view.scale, 1.0 / 1e-9)
        self.assertTrue(all(math.isfinite(v) for v in view[:3]))

    def test_a_place_a_pixel_and_a_move(self):
        rng = random.Random(3)
        for box, width, height, margin in cases(50):
            view = fit(box, width, height, margin)
            scale, ox, oy = view.scale, view.ox, view.oy
            x, y = rng.uniform(-4, 5), rng.uniform(-4, 5)
            sx, sy = rng.uniform(0, width), rng.uniform(0, height)
            self.assertEqual(view.point(x, y), (ox + x * scale, oy + y * scale))
            self.assertEqual(view.map_of(sx, sy), ((sx - ox) / scale, (sy - oy) / scale))
            self.assertEqual(view.offset(sx, sy), (sx / scale, sy / scale))
            self.assertEqual(view.direction(x, y), (x, y))

    def test_what_a_widget_shows(self):
        for box, width, height, margin in cases(50):
            view = fit(box, width, height, margin)
            scale, ox, oy = view.scale, view.ox, view.oy
            shown = (-ox / scale, (width - ox) / scale, -oy / scale, (height - oy) / scale)
            self.assertEqual(view.map_bounds(width, height), shown)
            x0, x1, y0, y1 = shown
            for got, want in zip(view.quad(width, height), ((x0, y0), (x1, y0), (x1, y1), (x0, y1))):
                self.assertEqual(got, want)

    def test_the_painters_numbers_and_a_boxs_bounds(self):
        view = Projection(300.0, 12.5, -40.0)
        self.assertFalse(view.tilted)
        self.assertEqual(view.matrix(), (300.0, 0.0, 0.0, 300.0, 12.5, -40.0))
        self.assertEqual(view.bounds((0.2, 0.6, 0.1, 0.9)),
                         (12.5 + 0.2 * 300.0, 12.5 + 0.6 * 300.0, -40.0 + 0.1 * 300.0, -40.0 + 0.9 * 300.0))


class TestTilted(unittest.TestCase):

    def _views(self, count=40):
        """Views fitted to a box's four corners: a box that came with no
        places."""
        for box, width, height, margin in cases(count):
            yield box, width, height, margin, fit_bounds(corner_bounds(box), width, height, margin)

    def test_north_is_to_the_upper_right_and_half_as_high(self):
        """The classic 2:1: a step east goes right and down, south left and
        down, twice as far across as down."""
        view = Projection(100.0, 0.0, 0.0, True)
        for (dx, dy), (right, down) in (((1, 0), (1, 1)), ((0, 1), (-1, 1)),
                                        ((0, -1), (1, -1)), ((-1, 0), (-1, -1))):
            x, y = view.point(dx, dy)
            self.assertAlmostEqual(x, right * 100 * C)
            self.assertAlmostEqual(y, down * 50 * C)
        self.assertAlmostEqual(C, math.cos(math.radians(45)))
        self.assertEqual(tilt.LINEAR, ((C, -C), (C / 2, C / 2)))

    def test_it_does_not_change_with_the_view(self):
        """One matrix: the same step on the map is the same step on the
        screen, at the scale, wherever the view is."""
        for _box, _w, _h, _m, view in self._views():
            (ax, ay), (bx, by) = view.point(0.3, 0.4), view.point(0.31, 0.43)
            self.assertAlmostEqual((bx - ax) / view.scale, (0.01 - 0.03) * C)
            self.assertAlmostEqual((by - ay) / view.scale, (0.01 + 0.03) * C / 2)

    def test_there_and_back(self):
        rng = random.Random(11)
        for _box, width, height, _m, view in self._views():
            x, y = rng.uniform(-1, 2), rng.uniform(-1, 2)
            for got, want in zip(view.map_of(*view.point(x, y)), (x, y)):
                self.assertAlmostEqual(got, want, places=9)
            sx, sy = rng.uniform(0, width), rng.uniform(0, height)
            for got, want in zip(view.point(*view.map_of(sx, sy)), (sx, sy)):
                self.assertAlmostEqual(got, want, places=6)

    def test_a_move_on_the_screen_is_the_move_on_the_map(self):
        """What the drag and the zoom at the pointer need: two places a move
        apart on the map are that many pixels apart."""
        for _box, _w, _h, _m, view in self._views():
            dx, dy = view.offset(37.0, -12.0)
            (ax, ay), (bx, by) = view.point(0.5, 0.5), view.point(0.5 + dx, 0.5 + dy)
            self.assertAlmostEqual(bx - ax, 37.0, places=6)
            self.assertAlmostEqual(by - ay, -12.0, places=6)

    def test_the_painters_numbers_draw_where_a_place_is(self):
        """QTransform's order: x' = m11 x + m21 y + dx, y' = m12 x + m22 y + dy."""
        for _box, _w, _h, _m, view in self._views():
            m11, m12, m21, m22, dx, dy = view.matrix()
            x, y = 0.37, 0.81
            for got, want in zip((m11 * x + m21 * y + dx, m12 * x + m22 * y + dy), view.point(x, y)):
                self.assertAlmostEqual(got, want, places=6)

    def test_a_direction_is_turned_and_one_long(self):
        rng = random.Random(5)
        view = Projection(250.0, 10.0, 20.0, True)
        for _ in range(100):
            angle = rng.uniform(0, math.tau)
            long = rng.choice((1.0, 0.2, 40.0))
            dx, dy = math.cos(angle) * long, math.sin(angle) * long
            ux, uy = view.direction(dx, dy)
            self.assertAlmostEqual(math.hypot(ux, uy), 1.0)
            # And it points as a step that way does on the screen
            (ax, ay), (bx, by) = view.point(0.5, 0.5), view.point(0.5 + dx, 0.5 + dy)
            step = math.hypot(bx - ax, by - ay)
            self.assertAlmostEqual(ux, (bx - ax) / step)
            self.assertAlmostEqual(uy, (by - ay) / step)
        self.assertEqual(view.direction(0.0, 0.0), (0.0, 0.0))
        self.assertEqual(turned(0.0, 0.0), (0.0, 0.0))
        north = turned(0.0, -1.0)
        self.assertAlmostEqual(north[0], 2 / math.sqrt(5))
        self.assertAlmostEqual(north[1], -1 / math.sqrt(5))

    def test_a_boxs_bounds_are_its_four_corners(self):
        for box, _w, _h, _m, view in self._views():
            x0, x1, y0, y1 = box
            left, right, top, bottom = view.bounds(box)
            corners = [view.point(x, y) for x in (x0, x1) for y in (y0, y1)]
            self.assertEqual((left, right), (min(x for x, _y in corners), max(x for x, _y in corners)))
            self.assertEqual((top, bottom), (min(y for _x, y in corners), max(y for _x, y in corners)))
            # The south-west and north-east corners are the box's left and
            # right, the north-west and south-east ones its top and bottom
            self.assertEqual((left, top), (view.point(x0, y1)[0], view.point(x0, y0)[1]))
            self.assertEqual((right, bottom), (view.point(x1, y0)[0], view.point(x1, y1)[1]))

    def test_a_box_with_no_places_is_fitted_by_its_four_corners(self):
        """Its four corners inside the margins, touching them across or down,
        and its middle in the widget's."""
        for box, width, height, margin, view in self._views(200):
            self.assertTrue(view.tilted)
            self.assertEqual(corner_bounds(box), Projection(1.0, 0.0, 0.0, True).bounds(box))
            left, right, top, bottom = view.bounds(box)
            self.assertGreaterEqual(left, margin - 1e-6)
            self.assertLessEqual(right, width - margin + 1e-6)
            self.assertGreaterEqual(top, margin - 1e-6)
            self.assertLessEqual(bottom, height - margin + 1e-6)
            across, down = (right - left) - (width - 2 * margin), (bottom - top) - (height - 2 * margin)
            self.assertAlmostEqual(max(across, down), 0.0, places=6)
            x, y = view.point((box[0] + box[1]) / 2, (box[2] + box[3]) / 2)
            self.assertAlmostEqual(x, width / 2, places=6)
            self.assertAlmostEqual(y, height / 2, places=6)
            for got, want in zip(middle_of(corner_bounds(box)), ((box[0] + box[1]) / 2, (box[2] + box[3]) / 2)):
                self.assertAlmostEqual(got, want, places=12)

    def test_a_square_needs_1_41_times_its_side_across(self):
        """Why a group is not fitted by its box's corners: a square box is a
        diamond 1.41 times its side across, and nobody stands in its far
        points."""
        view = fit_bounds(corner_bounds((0.0, 1.0, 0.0, 1.0)), 1040, 2000, 20.0)
        self.assertAlmostEqual(view.scale, 1000 / math.sqrt(2))
        left, right, top, bottom = view.bounds((0.0, 1.0, 0.0, 1.0))
        self.assertAlmostEqual((right - left) / (bottom - top), 2.0)

    def test_what_a_widget_shows_is_slanted_and_its_bounds_hold_it(self):
        for _box, width, height, _m, view in self._views():
            quad = view.quad(width, height)
            for corner, pixel in zip(quad, ((0, 0), (width, 0), (width, height), (0, height))):
                for got, want in zip(view.point(*corner), pixel):
                    self.assertAlmostEqual(got, want, places=6)
            x0, x1, y0, y1 = view.map_bounds(width, height)
            self.assertEqual((x0, x1), (min(x for x, _y in quad), max(x for x, _y in quad)))
            self.assertEqual((y0, y1), (min(y for _x, y in quad), max(y for _x, y in quad)))
            # A rectangle still, turned: the widget's top runs north-east
            # on the map, its side south-east, twice as far for a pixel
            (ax, ay), (bx, by), (cx, cy), _d = quad
            self.assertAlmostEqual(bx - ax, -(by - ay))
            self.assertAlmostEqual(cx - bx, cy - by)
            self.assertAlmostEqual(math.hypot(bx - ax, by - ay) * view.scale, width, places=6)
            self.assertAlmostEqual(math.hypot(cx - bx, cy - by) * view.scale, 2 * height, places=6)
            # The bounds hold places the widget does not show
            self.assertFalse(0 <= view.point(x0, y0)[0] <= width and 0 <= view.point(x0, y0)[1] <= height)


class TestTheFitToThePlaces(unittest.TestCase):
    """The isometric view is fitted to where the places stand along the
    screen's own two axes, across (x - y) and down (x + y, half as high),
    trimmed and padded as the view from above trims and pads its box."""

    def _same(self, got, want):
        self.assertEqual(len(got), len(want))
        for a, b in zip(got, want):
            self.assertAlmostEqual(a, b, places=12)

    def test_four_places_worked_out_by_hand(self):
        """A square of the map, 0.2 a side: across the screen its corners
        stand from -0.2 C to 0.2 C, and down it from 0.5 C to 0.7 C, so it is
        0.4 C long on the ground both ways. A quarter of that is 0.1 C of
        pad across and half of it down."""
        places = ((0.5, 0.5), (0.7, 0.5), (0.5, 0.7), (0.7, 0.7))
        xs, ys = zip(*places)
        self._same(bounds_of(xs, ys, 0.0, 1.0, 0.25, 0.01), (-0.3 * C, 0.3 * C, 0.45 * C, 0.75 * C))
        # With no pad, the places' own bounds on the screen
        self._same(bounds_of(xs, ys, 0.0, 1.0, 0.0, 0.01), (-0.2 * C, 0.2 * C, 0.5 * C, 0.7 * C))
        for x, y in places:
            self._same(tilt.unit(x, y), ((x - y) * C, (x + y) * C / 2))
            self._same(tilt.unit(x, y), Projection(1.0, 0.0, 0.0, True).point(x, y))

    def test_the_pad_is_of_the_longer_side_on_the_ground(self):
        """A step up the screen is twice as long on the ground as it is
        drawn. Two places one behind the other, 0.2 C apart down the screen,
        are 0.4 C apart on the ground: the pad is a quarter of that, 0.1 C
        across and 0.05 C down, and across the bounds are the least side
        wide besides."""
        self._same(bounds_of((0.5, 0.7), (0.5, 0.7), 0.0, 1.0, 0.25, 0.01),
                   (-0.005 - 0.1 * C, 0.005 + 0.1 * C, 0.45 * C, 0.75 * C))
        # Two side by side, 0.4 C apart across: the same pad, and down the
        # bounds are half the least side high besides
        self._same(bounds_of((0.4, 0.6), (0.6, 0.4), 0.0, 1.0, 0.25, 0.01),
                   (-0.3 * C, 0.3 * C, 0.5 * C - 0.0025 - 0.05 * C, 0.5 * C + 0.0025 + 0.05 * C))

    def test_one_place_has_the_least_side_twice_as_wide_as_high(self):
        left, right, top, bottom = bounds_of((0.3,), (0.6,), 0.02, 0.98, 0.2, 0.01)
        self._same((right - left, bottom - top), (0.01 * 1.4, 0.005 * 1.4))
        self._same(((left + right) / 2, (top + bottom) / 2), tilt.unit(0.3, 0.6))

    def test_the_trimming_is_the_view_from_aboves(self):
        """The same two percentiles by the same rule, values[int(q x (n -
        1))], along the screen's axes: of five places a quarter and three
        quarters are the second and the fourth, and the two far out do not
        count, wherever they are."""
        def places(far):
            # Across the screen: -far, -0.1, 0, 0.1, far (x C), all at one height
            return zip(*((0.5 + d / 2, 0.5 - d / 2) for d in (-far, -0.1, 0.0, 0.1, far)))
        near = bounds_of(*places(0.2), 0.25, 0.75, 0.0, 0.001)
        self._same(near, (-0.1 * C, 0.1 * C, 0.5 * C - 0.00025, 0.5 * C + 0.00025))
        self._same(bounds_of(*places(40.0), 0.25, 0.75, 0.0, 0.001), near)
        # Each axis by itself: a place far down the screen and in the middle
        # across is cut off down, and is one of the middle ones across (the
        # fourth of the five there is at 0, the fourth down at 0.52 C)
        xs, ys = zip((0.5, 0.5), (0.52, 0.5), (0.5, 0.52), (0.52, 0.52), (9.0, 9.0))
        self._same(bounds_of(xs, ys, 0.0, 0.75, 0.0, 0.001), (-0.02 * C, 0.0, 0.5 * C, 0.52 * C))
        # And one far up the screen is cut off at the top: the second of the
        # five down the screen is at 0.5 C, and across it is the middle one,
        # so the second across is at 0 and the last at 0.02 C
        xs, ys = zip((-9.0, -9.0), (0.5, 0.5), (0.52, 0.5), (0.5, 0.52), (0.52, 0.52))
        self._same(bounds_of(xs, ys, 0.25, 1.0, 0.0, 0.001), (0.0, 0.02 * C, 0.5 * C, 0.52 * C))

    def test_each_of_the_four_edges_is_trimmed(self):
        """One place far out each way, across the screen and up and down
        it, among 50 that stand close: the 2% and 98% the view is fitted
        with leave each of the four out (of 51 places, the first and the
        last), and without the trimming each moves its own edge and no
        other."""
        # A grid along the screen's own axes, five by five, each place
        # twice: a across (x - y) and b down (x + y), so every edge of the
        # group is held by ten places
        steps = [0.015 * k for k in range(-2, 3)]
        near = [(0.5 + (a + b) / 2, 0.5 + (b - a) / 2) for a in steps for b in steps] * 2
        tight = bounds_of(*zip(*near), 0.0, 1.0, 0.0, 0.001)
        self._same(tight, (-0.03 * C, 0.03 * C, 0.485 * C, 0.515 * C))
        # (the far place across and down, the edge it would move)
        for (a, b), edge in (((-6.0, 0.0), 0), ((6.0, 0.0), 1), ((0.0, -6.0), 2), ((0.0, 6.0), 3)):
            places = [*near, (0.5 + (a + b) / 2, 0.5 + (b - a) / 2)]
            self.assertEqual(len(places), 51)
            self._same(bounds_of(*zip(*places), 0.02, 0.98, 0.0, 0.001), tight)
            whole = bounds_of(*zip(*places), 0.0, 1.0, 0.0, 0.001)
            for k in range(4):
                if k == edge:
                    self.assertGreater(abs(whole[k] - tight[k]), 1.0, (a, b))
                else:
                    self.assertAlmostEqual(whole[k], tight[k], places=12, msg=(a, b, k))

    def test_the_fit_holds_every_place_in_the_bounds_and_fills_one_way(self):
        """Every place within the trimmed bounds is inside the margins, the
        padded bounds reach them across or down, and their middle is the
        widget's."""
        rng = random.Random(23)
        for _box, width, height, margin in cases(120):
            cx, cy = rng.uniform(0.1, 0.9), rng.uniform(0.1, 0.9)
            wide, deep = rng.uniform(0.001, 0.3), rng.uniform(0.001, 0.3)
            places = [(cx + rng.uniform(-wide, wide), cy + rng.uniform(-deep, deep)) for _ in range(60)]
            xs, ys = zip(*places)
            bounds = bounds_of(xs, ys, 0.02, 0.98, 0.2, 0.01)
            trimmed = bounds_of(xs, ys, 0.02, 0.98, 0.0, 0.0)
            view = fit_bounds(bounds, width, height, margin)
            self.assertTrue(view.tilted)
            inside = 0
            for x, y in places:
                u, v = tilt.unit(x, y)
                if trimmed[0] <= u <= trimmed[1] and trimmed[2] <= v <= trimmed[3]:
                    inside += 1
                    px, py = view.point(x, y)
                    self.assertTrue(margin < px < width - margin, (px, width))
                    self.assertTrue(margin < py < height - margin, (py, height))
            self.assertGreaterEqual(inside, 48)
            left, right, top, bottom = bounds
            across = (right - left) * view.scale - (width - 2 * margin)
            down = (bottom - top) * view.scale - (height - 2 * margin)
            self.assertAlmostEqual(max(across, down), 0.0, places=6)
            for got, want in zip(view.point(*middle_of(bounds)), (width / 2, height / 2)):
                self.assertAlmostEqual(got, want, places=6)
            self._same(tilt.unit(*middle_of(bounds)), ((left + right) / 2, (top + bottom) / 2))

    def test_a_group_is_larger_than_by_its_boxs_corners(self):
        """A group that fills its box seen from above stands, in the box's
        diamond, clear of its far points: fitted to where it stands, a round
        group is 1.41 times as large as fitted to the corners at the same
        pad."""
        places = [(0.5 + 0.1 * math.cos(k / 50 * math.tau), 0.5 + 0.1 * math.sin(k / 50 * math.tau))
                  for k in range(50)]
        xs, ys = zip(*places)
        box = (min(xs) - 0.04, max(xs) + 0.04, min(ys) - 0.04, max(ys) + 0.04)     # padded by 0.2
        by_corners = fit_bounds(corner_bounds(box), 627, 711, 20.0)
        by_places = fit_bounds(bounds_of(xs, ys, 0.0, 1.0, 0.2, 0.01), 627, 711, 20.0)
        self.assertAlmostEqual(by_places.scale / by_corners.scale, math.sqrt(2), delta=0.01)

    def test_the_readers_zoom_and_shift(self):
        """The scale that many times the fitted one, and the place that far
        on the map from the bounds' middle in the middle of the widget."""
        rng = random.Random(29)
        for box, width, height, margin in cases(60):
            bounds = corner_bounds(box)
            fitted = fit_bounds(bounds, width, height, margin)
            self.assertEqual(fit_bounds(bounds, width, height, margin, 1.0, (0.0, 0.0)), fitted)
            zoom, shift = rng.choice((0.5, 1.0, 2.5, 32.0)), (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3))
            view = fit_bounds(bounds, width, height, margin, zoom, shift)
            self.assertAlmostEqual(view.scale, fitted.scale * zoom)
            mx, my = middle_of(bounds)
            x, y = view.point(mx + shift[0], my + shift[1])
            self.assertAlmostEqual(x, width / 2, places=6)
            self.assertAlmostEqual(y, height / 2, places=6)

    def test_bounds_of_no_size_and_a_widget_of_no_room(self):
        view = fit_bounds((0.1, 0.1, 0.3, 0.3), 10, 10, 20.0)
        self.assertEqual(view.scale, 1.0 / 1e-9)
        self.assertTrue(all(math.isfinite(v) for v in view[:3]))

    def test_what_a_view_is_fitted_to_is_not_a_box(self):
        """The box for the view from above and the bounds for this one ride
        together and are asked for by name: taken for a box of four numbers,
        a Fit fails at once and does not quietly lose its bounds."""
        box, bounds = (0.2, 0.6, 0.1, 0.9), (-0.3, 0.3, 0.2, 0.5)
        both = Fit(box, bounds)
        self.assertEqual((both.box, both.bounds), (box, bounds))
        self.assertIsNone(Fit(box).bounds)
        self.assertEqual(len(both), 2)
        with self.assertRaises(ValueError):
            _x0, _x1, _y0, _y1 = both


class TestTheModule(unittest.TestCase):

    def test_it_needs_no_qt(self):
        """The arithmetic alone: the canvas, the grey map, the walls and the
        small map all draw with it."""
        tree = ast.parse(Path(tilt.__file__).read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
        self.assertEqual(names, {"__future__", "math", "typing"})

    def test_a_projection_cannot_be_changed(self):
        view = Projection(1.0, 2.0, 3.0, True)
        with self.assertRaises(AttributeError):
            view.scale = 2.0
        self.assertEqual(view._replace(tilted=False), Projection(1.0, 2.0, 3.0))


if __name__ == "__main__":
    unittest.main()
