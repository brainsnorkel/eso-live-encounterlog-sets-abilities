#!/usr/bin/env python3
"""What no test of the raid addons' markers (issue #532) failed on when it was
undone, found with mutants on a copy: the markers wider than SPRITE_MOST, how
a marker looks on a scaled display, a picture's dark and see-through parts and
one that is not square, the edge of a slanted line, a map that is not square,
the markers of another character or another difficulty in the same zone, the
pictures' folder on its way to the canvas, and where the main window looks for
the game.

Everything is made up, as in the files the helpers come from
(test_positions_markers, _gui, _window_gui, test_positions_wiring_gui)."""

import copy
import math
import os
import sys
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dds_files import plain

import addon_markers as am
import crutch_markers
from addon_markers import CRUTCH, ELMS, Found, Logger, Marker
from tests.unit.test_addon_markers import character, elms
from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_positions_markers import BLUE, MAP, RED, ZONE, icon, line
from tests.unit.test_positions_markers_gui import (
    AMBER,
    GREEN,
    C,
    MarkersTestCase,
    PicturesTestCase,
    box_of,
    changed,
    digest,
    grab,
    rgb,
    rows_of,
)
from tests.unit.test_positions_markers_window_gui import (
    KEY,
    ME,
    OFF,
    ON_ARENA,
    ON_FLOOR,
    MarkersWindowTestCase,
    made,
    on_arena,
    on_floor,
)
from tests.unit.test_positions_wiring_gui import WiringTestCase, _pump

LONG = 79       # test_positions_markers.WORLD's map of 200 m by 100 m


# ------------------------------------------- markers wider than SPRITE_MOST --

class TestLargeMarkers(MarkersTestCase):
    """Wider than SPRITE_MOST of the screen's pixels: painted another way
    than the small ones the other tests measure, and as they are."""

    def _both(self, canvas, markers, **more):
        """The canvas at the view's first repaint and at its second."""
        canvas.set_markers(None)
        bare = grab(canvas)
        shown = self._shown(markers, **more)
        canvas.set_markers(shown)
        images = grab(canvas), grab(canvas)
        self.assertIsNone(shown.fault)
        return bare, images

    def test_a_large_ring_is_a_circle_from_above_and_an_ellipse_tilted(self):
        for tilted in (False, True):
            canvas = self._canvas(size=(900, 700), tilted=tilted)
            bare, images = self._both(canvas, [icon(0.5, 0.5, am.RING, AMBER, size=8000.0)])
            px, py = canvas.projection().point(0.5, 0.5)
            side = self._side(canvas, 0.8)
            self.assertGreater(side, self.pm.SPRITE_MOST)
            high = side / 2 if tilted else side
            for repaint, image in enumerate(images):
                with self.subTest(tilted=tilted, repaint=repaint):
                    self.assertBox(box_of(changed(image, bare)),
                                   (px - side / 2 - 1, py - high / 2 - 1, px + side / 2 + 1, py + high / 2 + 1))

    def test_a_large_shape_is_see_through_and_its_text_is_drawn_whole(self):
        for tilted in (False, True):
            canvas = self._canvas(size=(900, 700), tilted=tilted)
            faint = (0, 0, 200, 64)
            bare, bald = self._both(canvas, [icon(0.5, 0.5, am.SQUARE, faint, size=8000.0, flat=True)])
            _bare, written = self._both(canvas, [icon(0.5, 0.5, am.SQUARE, faint, "MT", size=8000.0, flat=True)])
            self.assertGreater(self._side(canvas, 0.8), self.pm.SPRITE_MOST)
            at = canvas.projection().point(0.2, 0.5)
            ground = rgb(bare, *at)
            wanted = tuple(round(c * 64 / 255 + g * (1 - 64 / 255)) for c, g in zip(faint, ground))
            for repaint in (0, 1):
                with self.subTest(tilted=tilted, repaint=repaint):
                    self.assertColour(rgb(bald[repaint], *at), wanted, slack=4)
                    letters = changed(written[repaint], bald[repaint])
                    self.assertGreater(len(letters), 200)
                    self.assertIn((255, 255, 255), {rgb(written[repaint], x, y) for x, y in letters})
                    left, top, right, bottom = box_of(letters)
                    px, py = canvas.projection().point(0.5, 0.5)
                    self.assertAlmostEqual((left + right) / 2, px, delta=3.0)
                    self.assertAlmostEqual((top + bottom) / 2, py, delta=12.0)

    def test_a_large_icon_that_stands_has_its_size_and_its_foot_on_its_place(self):
        for tilted in (False, True):
            with self.subTest(tilted=tilted):
                canvas = self._canvas(size=(1100, 1000), tilted=tilted)
                share = 1.25 * self.pm.SPRITE_MOST / canvas.projection().scale
                side = self._side(canvas, share)
                self.assertGreater(side, self.pm.SPRITE_MOST)
                bare, (image, _again) = self._both(canvas, [icon(0.55, 0.55, am.DIAMOND, AMBER, size=share * 10_000)])
                px, py = canvas.projection().point(0.55, 0.55)
                top = py - side if tilted else py - side / 2
                self.assertBox(box_of(changed(image, bare)),
                               (px - side / 2 - 1, top - 1, px + side / 2 + 1, top + side + 1), slack=3.0)

    def test_what_has_its_middle_off_the_canvas_is_drawn_where_it_is_on_it(self):
        """A ring round a boss, looked at closely: its middle is off the
        picture and its edge is on it. The same of a marker at the
        canvas's edge."""
        from PySide6.QtCore import QPointF
        for tilted in (False, True):
            for marker, share in ((icon(0.5, 0.5, am.RING, RED, size=6000.0), 0.6),
                                  (icon(0.5, 0.5, am.SQUARE, RED, size=600.0, flat=True), 0.06)):
                with self.subTest(tilted=tilted, shape=marker.shape):
                    canvas = self._canvas(tilted=tilted)
                    if marker.shape == am.RING:
                        canvas.zoom_by(3.0, QPointF(300.0, 200.0))
                    side = self._side(canvas, share)
                    px, _py = canvas.projection().point(0.5, 0.5)
                    canvas.pan_by(-px - side * 0.25, 0.0)       # its middle a quarter of its width off the left edge
                    px, _py = canvas.projection().point(0.5, 0.5)
                    self.assertLess(px, 0.0)
                    bare, images = self._both(canvas, [marker])
                    for image in images:
                        seen = changed(image, bare)
                        self.assertTrue(seen)
                        self.assertAlmostEqual(box_of(seen)[2], px + side * (0.5 if marker.shape == am.RING
                                                                             else 2 * C * 0.46 if tilted else 0.46) + 1,
                                               delta=2.5)

    def test_the_lines_are_over_a_large_shape_and_what_stands_over_both(self):
        for tilted in (False, True):
            canvas = self._canvas(size=(900, 700), tilted=tilted)
            shown = self.pm.Layer({ELMS: [icon(0.5, 0.5, am.CIRCLE, GREEN, size=9000.0, flat=True),
                                          icon(0.5, 0.5, am.SQUARE, RED, size=400.0)],
                                   am.BREADCRUMBS: [line((0.2, 0.5), (0.8, 0.5), BLUE, width=300.0)]}, ZONE).on_map(MAP)
            self.assertGreater(self._side(canvas, 0.9), self.pm.SPRITE_MOST)
            canvas.set_markers(shown)
            view = canvas.projection()
            for image in (grab(canvas), grab(canvas)):
                with self.subTest(tilted=tilted):
                    self.assertColour(rgb(image, *view.point(0.5, 0.7)), GREEN)
                    self.assertColour(rgb(image, *view.point(0.65, 0.5)), BLUE)
                    px, py = view.point(0.5, 0.5)
                    self.assertColour(rgb(image, px, py - (self._side(canvas, 0.04) / 2 if tilted else 0)), RED)

    def test_what_is_painted_as_a_path_is_smoothed_whatever_painter_is_given(self):
        """A line always is one, and a large shape at a view's first repaint:
        a slanted or round edge has more tones than the two it lies between.
        The canvas's own painter smooths already, so this one is a bare one,
        and it is handed back as it came."""
        from PySide6.QtGui import QImage, QPainter
        canvas = self._canvas(size=(900, 700))
        for marker in (line((0.2, 0.3), (0.8, 0.5), RED, width=200.0),
                       icon(0.5, 0.5, am.CIRCLE, RED, size=8000.0, flat=True)):
            shown = self._shown([marker])
            for repaint in (1, 2):
                with self.subTest(shape=marker.shape, repaint=repaint):
                    image = QImage(900, 700, QImage.Format_RGB32)
                    image.fill(0xFFFFFFFF)
                    painter = QPainter(image)
                    shown.paint(painter, canvas.projection(), canvas.size(), 1.0, canvas.font())
                    self.assertFalse(painter.testRenderHint(QPainter.Antialiasing))
                    painter.end()
                    self.assertIsNone(shown.fault)
                    self.assertGreater(len({tone for row in rows_of(image) for tone in row}), 12)


# ------------------------------------------------- on a display of any scale --

class TestAtAnyPixelRatio(MarkersTestCase):
    """The offscreen platform has one pixel of the screen to one of the
    canvas's, so each picture here is painted at a ratio that is said."""

    def _at(self, canvas, ratio, markers) -> tuple:
        """The canvas at *ratio* of the screen's pixels to one of its own:
        with the markers, and without."""
        from PySide6.QtGui import QImage
        pictures = []
        with mock.patch.object(canvas, "devicePixelRatioF", lambda: ratio):
            for shown in (self._shown(markers), None):
                canvas.set_markers(shown)
                image = QImage(round(canvas.width() * ratio), round(canvas.height() * ratio), QImage.Format_RGB32)
                image.setDevicePixelRatio(ratio)
                canvas.render(image)
                pictures.append(image)
                self.assertIsNone(shown and shown.fault)
        return tuple(pictures)

    def _box(self, one, other, ratio) -> list:
        """Where two of them differ, in the canvas's own pixels."""
        return [side / ratio for side in box_of(changed(one, other))]

    def test_a_marker_has_one_size_and_one_place(self):
        for tilted in (False, True):
            for flat in (False, True):
                canvas = self._canvas(tilted=tilted)
                marker = [icon(0.5, 0.5, am.SQUARE, AMBER, size=2000.0, flat=flat)]
                wanted = self._box(*self._at(canvas, 1.0, marker), 1.0)
                for ratio in (1.5, 2.0):
                    with self.subTest(tilted=tilted, flat=flat, ratio=ratio):
                        self.assertBox(self._box(*self._at(canvas, ratio, marker), ratio), wanted, slack=1.5)

    def test_the_text_of_a_large_shape_has_one_size(self):
        canvas = self._canvas(size=(1200, 900))
        self.assertGreater(self._side(canvas, 0.9), self.pm.SPRITE_MOST)

        def letters(ratio):
            written, bald = (self._at(canvas, ratio, [icon(0.5, 0.5, am.CIRCLE, RED, text, size=9000.0, flat=True)])[0]
                             for text in ("MT", ""))
            return self._box(written, bald, ratio)
        wanted = letters(1.0)
        self.assertGreater(wanted[3] - wanted[1], 60)
        for ratio in (1.5, 2.0):
            with self.subTest(ratio=ratio):
                self.assertBox(letters(ratio), wanted, slack=10.0)      # its edge grows a little with the ratio


class TestLargePictures(PicturesTestCase):

    def test_a_large_picture_that_lies_is_squeezed_with_the_ground(self):
        canvas = self._canvas(size=(900, 700), tilted=True)
        side = self._side(canvas, 0.6)
        self.assertGreater(side, self.pm.SPRITE_MOST)
        image, bare, _shown = self._drawn(
            canvas, [icon(0.5, 0.5, am.CIRCLE, BLUE, size=6000.0, flat=True, picture="Made/Icons/red.dds")],
            addons=self.addons)
        px, py = canvas.projection().point(0.5, 0.5)
        self.assertColour(rgb(image, px, py), (255, 0, 0))
        left, top, right, bottom = box_of(changed(image, bare))
        side *= 1 + 2 * self.pm.EDGE_PX / self.pm.SPRITE_MOST       # its edge, stretched with it
        self.assertAlmostEqual(right - left, side * 2 * C, delta=4.0)
        self.assertAlmostEqual(bottom - top, side * C, delta=4.0)

    def test_one_over_the_edge_is_counted_by_its_square(self):
        """For the words (Shown.in_view): the picture of a marker that is a
        text alone has no shape to go by."""
        for tilted in (False, True):
            canvas = self._canvas(box=(0.35, 0.65, 0.35, 0.65), size=(300, 200), tilted=tilted)
            view, across, down = canvas.projection(), canvas.width(), canvas.height()
            for past, there in ((40, True), (80, False)):       # its middle past the edge, half of it 60 px
                marker = icon(*view.map_of(across + past, down / 2), am.NONE, BLUE, "2",
                              size=120.0 / view.scale * 10_000, picture="Made/Icons/red.dds")
                image, bare, shown = self._drawn(canvas, [marker], addons=self.addons)
                self.assertEqual(len(shown.spots), 1)
                self.assertEqual((image != bare, shown.in_view(view, across, down)),
                                 (there, {ELMS: 1} if there else {}), (tilted, past))

    def test_a_picture_that_lies_is_never_smaller_than_can_be_read(self):
        canvas = self._canvas(theme=(True, "#1e1e1e", "#2d2d2d"))      # where a red picture's light edge is seen
        image, bare, _shown = self._drawn(
            canvas, [icon(0.5, 0.5, am.CIRCLE, BLUE, size=1.0, flat=True, picture="Made/Icons/red.dds")],
            addons=self.addons)
        left, top, right, bottom = box_of(changed(image, bare))
        self.assertAlmostEqual(right - left, self.pm.LEAST_PX + 2 * self.pm.EDGE_PX, delta=1.0)
        self.assertAlmostEqual(bottom - top, self.pm.LEAST_PX + 2 * self.pm.EDGE_PX, delta=1.0)

    def test_the_edge_of_a_tinted_picture_is_its_tint_s(self):
        """White digits an addon paints dark blue have the light edge."""
        canvas = self._canvas(theme=(True, "#1e1e1e", "#2d2d2d"))
        image, _bare, _shown = self._drawn(
            canvas, [icon(0.5, 0.5, am.NONE, (0, 0, 120, 255), size=3000.0, picture="Made/Icons/white.dds")],
            addons=self.addons)
        px, py = canvas.projection().point(0.5, 0.5)
        half = self._side(canvas, 0.3) / 2
        self.assertGreater(self.pm.luminance(rgb(image, px + half + 0.5, py)), 0.4)


class TestAPicturesParts(PicturesTestCase):

    def test_a_tint_leaves_its_dark_parts_dark_and_its_see_through_parts_clear(self):
        """Half of the addons' icons are white shapes with black lines on
        nothing: the tint takes the white, and only that."""
        def disc(x, y):
            far = math.hypot(x - 15.5, y - 15.5)
            return (0, 0, 0, 255) if far < 5 else (255, 255, 255, 255 if far < 15 else 0)
        path = self._write("disc.dds", plain(32, 32, disc))
        canvas = self._canvas()
        px, py = canvas.projection().point(0.5, 0.5)
        half = self._side(canvas, 0.3) / 2
        for alpha in (255, 128):        # a marker that is see-through as a whole, too
            with self.subTest(alpha=alpha):
                image, bare, _shown = self._drawn(
                    canvas, [icon(0.5, 0.5, am.CIRCLE, (255, 0, 0, alpha), size=3000.0, picture=path)],
                    addons=self.addons)
                paper = rgb(bare, px, py)
                for across, whole in ((0.0, (0, 0, 0)), (0.65, (255, 0, 0))):
                    wanted = [c * alpha / 255 + p * (1 - alpha / 255) for c, p in zip(whole, paper, strict=True)]
                    self.assertColour(rgb(image, px + half * across, py), wanted, slack=6)
                self.assertEqual(rgb(image, px + half * 0.85, py + half * 0.85), rgb(bare, px + half * 0.85, py + half * 0.85))

    def test_one_that_is_not_square_keeps_its_shape_about_its_place(self):
        path = self._write("oblong.dds", plain(32, 16, lambda x, y: (255, 0, 0, 255) if x < 16 else (0, 0, 255, 255)))
        canvas = self._canvas()
        px, py = canvas.projection().point(0.5, 0.5)
        half = self._side(canvas, 0.3) / 2
        image, bare, _shown = self._drawn(
            canvas, [icon(0.5, 0.5, am.CIRCLE, RED, size=3000.0, picture=path)], addons=self.addons)
        self.assertColour(rgb(image, px - half * 0.8, py), (255, 0, 0))
        self.assertColour(rgb(image, px + half * 0.8, py), (0, 0, 255))
        self.assertBox(box_of(changed(image, bare)),
                       (px - half - 1, py - half / 2 - 1, px + half + 1, py + half / 2 + 1))


class TestALink(PicturesTestCase):

    def test_a_path_found_by_the_listing_is_held_to_the_folder_too(self):
        """Where the disk tells spellings apart the path is spelled out from
        the listing, and that one may go through a link the first did not
        name."""
        outside = self.root / "elsewhere"
        outside.mkdir()
        (outside / "one.dds").write_bytes(plain(8, 8, lambda x, y: (255, 0, 0, 255)))
        link = self.addons / "Linked"
        try:
            if os.name == "nt":
                import _winapi
                _winapi.CreateJunction(str(outside), str(link))
            else:
                link.symlink_to(outside, target_is_directory=True)
        except (OSError, AttributeError) as error:
            self.skipTest(f"no link can be made here: {error}")
        self.addCleanup(link.rmdir if os.name == "nt" else link.unlink)
        self.assertTrue((link / "one.dds").is_file())
        with mock.patch.object(self.pm, "_spelled", lambda folder, name: "Linked/one.dds"):
            self.assertIsNone(self.pm.picture_file(self.addons, "another/one.dds"))
        self.assertIsNone(self.pm.picture_file(self.addons, "Linked/one.dds"))


class TestItsParts(MarkersTestCase):

    def test_a_see_through_line_has_its_edge_on_both_sides_and_ends_whatever_its_direction(self):
        """The edge is lines of their own beside it, since under it they
        would show through: laid by its direction, on the ground as it lies."""
        faint = (240, 180, 40, 128)
        for tilted in (False, True):
            canvas = self._canvas(tilted=tilted)
            view = canvas.projection()
            for end in ((0.7, 0.5), (0.65, 0.65), (0.5, 0.7), (0.35, 0.65)):
                image, _bare, _shown = self._drawn(canvas, [line((0.5, 0.5), end, faint, width=400.0)])
                (ax, ay), (bx, by) = view.point(0.5, 0.5), view.point(*end)
                long = math.hypot(bx - ax, by - ay)
                dx, dy, mx, my = (bx - ax) / long, (by - ay) / long, (ax + bx) / 2, (ay + by) / 2
                inside = self.pm.luminance(rgb(image, mx, my))
                for name, x, y, ux, uy in (("one side", mx, my, -dy, dx), ("the other", mx, my, dy, -dx),
                                           ("its start", ax, ay, -dx, -dy), ("its end", bx, by, dx, dy)):
                    with self.subTest(tilted=tilted, end=end, where=name):
                        way = [self.pm.luminance(rgb(image, x + ux * far / 2, y + uy * far / 2)) for far in range(60)]
                        self.assertLess(min(way), inside - 0.05)        # darker than the line, and than the paper

    def test_a_hexagon_has_six_corners_and_an_octagon_eight(self):
        self.assertEqual([self.pm.outline(shape).elementCount() - 1 for shape in (am.HEXAGON, am.OCTAGON)], [6, 8])

    def test_a_kept_picture_is_for_one_text_size(self):
        """After a change of the app's text size a marker's edge and letters
        are those of a fresh start at that size."""
        markers = [icon(0.5, 0.5, am.SQUARE, BLUE, "MT", size=2000.0), icon(0.3, 0.5, am.NONE, RED, "2", size=1500.0)]
        canvas = self._canvas()
        canvas.set_markers(self._shown(markers))
        before = digest(grab(canvas))
        with mock.patch.object(self.pm, "text_scale", lambda: 1.5):
            after = digest(grab(canvas))
            self.pm.forget()
            canvas.set_markers(self._shown(markers))
            self.assertEqual(digest(grab(canvas)), after)
        self.assertNotEqual(after, before)

    def test_the_lines_of_a_text_stand_clear_of_one_another(self):
        from PySide6.QtWidgets import QApplication
        family = QApplication.font().family()

        def high(text):
            return self.pm._words(text, family).boundingRect().height()
        self.assertGreaterEqual(high("M\nM"), high("M") + self.pm.REF_PX)
        self.assertGreaterEqual(high("M\nM\nM"), high("M") + 2 * self.pm.REF_PX)

    def test_it_stays_on_its_place_as_the_picture_is_dragged(self):
        for tilted in (False, True):
            with self.subTest(tilted=tilted):
                canvas = self._canvas(tilted=tilted)
                self._drawn(canvas, [icon(0.5, 0.5, am.CIRCLE, RED, size=800.0, flat=True)])
                before = canvas.projection().point(0.5, 0.5)
                canvas.pan_by(90, 40)
                px, py = canvas.projection().point(0.5, 0.5)
                self.assertEqual((round(px - before[0]), round(py - before[1])), (90, 40))
                image, shown = grab(canvas), canvas.markers()
                canvas.set_markers(None)
                left, top, right, bottom = box_of(changed(image, grab(canvas)))
                canvas.set_markers(shown)
                self.assertColour(rgb(image, px, py), RED)
                self.assertAlmostEqual((left + right) / 2, px, delta=1.5)
                self.assertAlmostEqual((top + bottom) / 2, py, delta=1.5)


class TestOtherSizes(MarkersTestCase):

    def test_on_a_map_that_is_not_square_a_marker_is_the_mean_of_its_two_shares(self):
        """10 m on a map of 200 m by 100 m is a twentieth of its width and a
        tenth of its height; the canvas draws the map square, so what is
        upright, and a line, are as wide as the mean of the two."""
        canvas = self._canvas()
        side = self._side(canvas, math.sqrt(0.05 * 0.1))
        at = Marker(ELMS, ZONE, am.ICON, 10_000.0, 0.0, 5000.0, size_cm=1000.0, shape=am.CIRCLE, rgba=AMBER)
        image, bare, _shown = self._drawn(canvas, [at._replace(shape=am.SQUARE)], chart=LONG)
        left, _top, right, _bottom = box_of(changed(image, bare))
        self.assertAlmostEqual(right - left, side + 2, delta=3.0)     # what stands is upright from above too
        long = Marker(am.BREADCRUMBS, ZONE, am.LINE, 6000.0, 0.0, 5000.0, end=(14_000.0, 0.0, 5000.0),
                      size_cm=1000.0, flat=True, rgba=AMBER)
        image, bare, _shown = self._drawn(canvas, [long], chart=LONG)
        _left, top, _right, bottom = box_of(changed(image, bare))
        self.assertAlmostEqual(bottom - top, side + 2, delta=1.5)

    def test_a_small_ring_on_the_tilted_ground_is_made_with_a_hairline_that_the_ground_squeezes_to_one(self):
        """The ground halves its stroke where it runs across the screen."""
        strokes, real = [], self.pm.outline

        def noted(shape, stroke=self.pm.RING_SHARE):
            strokes.append(stroke)
            return real(shape, stroke)
        for tilted, least in ((False, 1), (True, 2)):
            canvas = self._canvas(tilted=tilted)
            del strokes[:]
            with mock.patch.object(self.pm, "outline", noted):
                self._drawn(canvas, [icon(0.5, 0.5, am.RING, RED, size=300.0)])
            wide = round(self._side(canvas, 0.03))
            self.assertLess(self.pm.RING_SHARE * wide, self.pm.HAIR_PX)
            self.assertAlmostEqual(strokes[0] * wide, least * self.pm.HAIR_PX, places=6)

    def test_the_arrow_points_down_at_its_place(self):
        """Its head is its lower half."""
        canvas = self._canvas()
        image, bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.ARROW, AMBER, size=3000.0)])
        px, py = canvas.projection().point(0.5, 0.5)
        side = self._side(canvas, 0.3)
        self.assertColour(rgb(image, px + 0.28 * side, py + 0.08 * side), AMBER)
        self.assertEqual(rgb(image, px + 0.28 * side, py - 0.08 * side), rgb(bare, px + 0.28 * side, py - 0.08 * side))

    def test_a_dot_grows_with_the_text_size(self):
        canvas = self._canvas()
        with mock.patch.object(self.pm, "text_scale", lambda: 2.0):
            image, bare, _shown = self._drawn(canvas, [icon(0.5, 0.5, am.CIRCLE, AMBER, size=1.0, flat=True)])
        left, _top, right, _bottom = box_of(changed(image, bare))
        self.assertAlmostEqual(right - left, 2 * (self.pm.DOT_PX + 2 * self.pm.EDGE_PX), delta=1.5)


# ------------------------------------------------------------- the window --

class TestTheWindowFollows(MarkersWindowTestCase):

    def _as(self, name, handle=ME.handle, **more):
        """The fight as another character would have logged it."""
        from fight_locator import SELF
        other = copy.copy(self.entry)
        other.locator = self.entry.locator._replace(units=tuple(
            unit._replace(name=handle, character=name) if unit.kind == SELF else unit
            for unit in self.entry.locator.units))
        other.player_names = [dict(row, name=handle, character=name) if row.get("is_local") else row
                              for row in self.entry.player_names]
        for key, value in more.items():
            setattr(other, key, value)
        return other

    def _nobody(self):
        from fight_locator import GROUP, SELF
        nobody = copy.copy(self.entry)
        nobody.locator = self.entry.locator._replace(units=tuple(
            unit._replace(kind=GROUP) if unit.kind == SELF else unit for unit in self.entry.locator.units))
        nobody.player_names = [dict(row, is_local=False) for row in self.entry.player_names]
        return nobody

    def test_the_same_zone_logged_by_another_character_shows_that_characters(self):
        """The next pull after a change of character: its markers, not the
        ones of the character before, and none for a fight that does not
        say who logged it."""
        elms(self.game, {ME.handle: {
            KEY: character({1196: {1: on_arena()}}, name=ME.character),
            "8796093000000002": character({1196: {1: on_arena(0.2, 0.2), 2: on_arena(0.3, 0.6)}},
                                          name="Another Character")}})
        window = self._shown({ELMS: True})
        self.assertEqual(self._counts(window), {ELMS: 1})
        self.answering = False
        other = self._as("Another Character")
        self._open(window, other)
        self.assertIsNone(window.canvas.markers())        # not the character's before, for as long as the answer takes
        self.assertEqual(self.asked[-1].fight.logger, Logger(character="Another Character", handle=ME.handle))
        window.markers_read(self._answer(window, self.asked[-1]))
        self.assertEqual(self._counts(window), {ELMS: 2})
        self._open(window, self._nobody())
        self.assertIsNone(window.canvas.markers())
        self.assertEqual(window.markers_found(), {})

    def test_the_same_zone_at_another_difficulty_is_asked_for_as_that(self):
        self.found = {CRUTCH: Found((made(CRUTCH),))}
        window = self._shown({CRUTCH: True})
        self.assertEqual(self._counts(window), {CRUTCH: 1})
        self.answering = False
        normal = copy.copy(self.entry)
        normal.difficulty = "NORMAL"
        self._open(window, normal)
        self.assertIsNone(window.canvas.markers())
        self.assertIs(self.asked[-1].fight.veteran, False)

    def test_an_entry_that_changes_in_place_or_is_rebuilt_is_followed(self):
        """entry_updated's redraw and a Settings replay's rebind: what is
        asked for is the fight as it is now."""
        from gui.name_mask import NameMask
        window = self._made({CRUTCH: True})
        entry = copy.copy(self.entry)
        self._open(window, entry)
        self.assertEqual([ask.fight.veteran for ask in self.asked], [True])
        entry.difficulty = "NORMAL"
        window.entry_updated(entry, False)
        _ensure_app().processEvents()
        self.assertEqual([ask.fight.veteran for ask in self.asked], [True, False])
        again = copy.copy(entry)
        again.difficulty = "VETERAN"
        window.rebind(again, NameMask.for_entry(again, False))
        self.assertEqual([ask.fight.veteran for ask in self.asked], [True, False, True])

    def test_an_asking_of_the_fight_before_is_not_waited_for_in_the_next(self):
        """Show's Markers opened, and the next fight opened before the
        answer: nothing is ticked, so nothing is asked for the next, and
        what comes late is no one's, also where the next fight does not say
        who logged it."""
        self._saved(on_arena())
        for following in (self._as("Another Character"), self._nobody()):
            with self.subTest(logger=following is not None):
                del self.asked[:]
                self.answering = False
                window = self._open(self._made())
                self._menu(window)
                self.assertEqual([ask.sources for ask in self.asked], [am.SOURCES])
                self._open(window, following)
                self.assertEqual(len(self.asked), 1)
                window.markers_read(self._answer(window, self.asked[0]))
                self.assertEqual(window.markers_found(), {})
                self.assertFalse(self._item(window, ELMS).isEnabled())

    def test_of_two_equal_askings_the_older_one_s_answer_is_dropped(self):
        """Settings names another AddOns folder while the first reading is
        on its way: the same addons for the same fight, and what the old
        folder held is not taken for what the new one holds."""
        window = self._made({ELMS: True})
        self.answering = False
        self._open(window)
        window.reread_markers()
        older, newer = self.asked
        self.assertEqual(older, newer)
        self.assertIsNot(older, newer)
        self.found = {ELMS: Found((made(ELMS), made(ELMS, 4000.0)))}
        window.markers_read(self._answer(window, older))
        self.assertIsNone(window.canvas.markers())
        self.found = {ELMS: Found((made(ELMS),))}
        window.markers_read(self._answer(window, newer))
        self.assertEqual(self._counts(window), {ELMS: 1})

    def test_an_item_greyed_by_the_next_fight_keeps_its_tick(self):
        """Ticked where the addon has markers, then a fight where it has
        none, then the first again: greyed and still ticked, and drawn
        again without a click."""
        self._saved(on_arena())
        window = self._shown({ELMS: True})
        item = self._item(window, ELMS)
        self.assertEqual((item.isEnabled(), item.isChecked()), (True, True))
        elsewhere = copy.copy(self.entry)
        elsewhere.zone_id = "1263"
        self._open(window, elsewhere)
        self.assertEqual((item.isEnabled(), item.isChecked()), (False, True))
        self.assertTrue(window.markers()[ELMS])
        self._open(window)
        self.assertEqual((item.isEnabled(), item.isChecked()), (True, True))
        self.assertEqual(self._counts(window), {ELMS: 1})

    def test_the_menu_says_what_is_on_the_map_shown_before_it_is_answered(self):
        self._saved(on_arena(), on_arena(0.4, 0.6), on_floor())
        window = self._shown()
        self._menu(window)
        item = self._item(window, ELMS)
        self.assertEqual(item.toolTip(), "3 markers in this zone, 2 on the map shown")
        self.answering = False
        window._go_to(ON_FLOOR)
        self._menu(window)
        self.assertEqual(item.toolTip(), "3 markers in this zone, 1 on the map shown")

    def test_with_map_off_the_markers_are_still_drawn(self):
        self._saved(on_arena(), on_floor())
        window = self._shown({ELMS: True})
        window.outline_action.trigger()
        self.assertFalse(window.outline())
        self.assertEqual(self._counts(window), {ELMS: 1})
        window._go_to(ON_FLOOR)
        window._go_to(ON_ARENA)
        self.assertEqual(self._counts(window), {ELMS: 1})

    def test_an_addons_picture_reaches_the_canvas_from_the_folder_it_was_read_in(self):
        folder = self.game.addons / "Made"
        folder.mkdir()
        (folder / "one.dds").write_bytes(plain(8, 8, lambda x, y: (255, 0, 0, 255)))
        self.found = {ELMS: Found((made(ELMS)._replace(picture="Made/one.dds"),))}
        window = self._shown({ELMS: True})
        shown = window.canvas.markers()
        self.assertIsNotNone(shown.art(shown.spots[0]))
        self.assertEqual(self._pixel(window), (255, 0, 0))

    def test_crutch_alerts_places_through_the_window(self):
        """From the installed addon's own files, as the reader has them for
        the fight's zone as the log writes it."""
        from tests.unit.test_crutch_markers import install
        crutch_markers.forget()
        self.addCleanup(crutch_markers.forget)
        install(self.game.addons.parent)
        window = self._shown({CRUTCH: True})
        found = window.markers_found()[CRUTCH]
        self.assertEqual({marker.group for marker in found.markers}, {"Falgravn2ndFloor"})
        self._menu(window)
        self.assertTrue(self._item(window, CRUTCH).isEnabled())
        self.assertEqual(self._item(window, CRUTCH).toolTip().split(",")[0], f"{len(found.markers)} markers in this zone")

    def test_the_settings_untick_as_they_tick(self):
        window = self._shown({ELMS: True})
        window.set_markers(OFF)
        self.assertEqual(window.markers(), OFF)
        self.assertFalse(any(item.isChecked() for item in window.markers_menu.actions()))

    def test_the_folders_under_documents(self):
        """With no folder chosen and no log known, as at a first start."""
        from gui.positions_window import MarkersAsk, MarkersFight
        self._saved(on_arena())
        ask = MarkersAsk((ELMS,), MarkersFight("1196", ME, True, None))
        read = ask.find("", None, str(self.game.addons.parents[2]))
        self.assertEqual(read.addons, self.game.addons)
        self.assertEqual(len(read.found[ELMS].markers), 1)


class _Track:
    """A unit's states as healths_of reads them."""

    def __init__(self, kind, *healths):
        self.unit, self.health_max = types.SimpleNamespace(kind=kind), healths

    def __len__(self):
        return len(self.health_max)


class TestTheHealths(MarkersWindowTestCase):

    def test_the_greatest_of_a_unit_s_healths_wherever_it_stands(self):
        from gui.positions_window import healths_of
        tracks = (_Track("boss", 1, 9_000_000, 7), _Track("enemy", 5_000, 1), _Track("enemy", 1, 6_000), _Track("boss"))
        self.assertEqual(healths_of(types.SimpleNamespace(tracks=tracks)), (9_000_000, 5_000, 6_000))

    def test_hard_mode_is_worked_out_again_from_lines_read_again(self):
        """A live fight read again as it goes on: the boss's health may be
        in the later lines alone."""
        without = copy.copy(self.states)
        without.tracks = tuple(track for track in self.states.tracks
                               if track.unit is None or track.unit.kind != "boss")
        with mock.patch.dict(crutch_markers.HARD_MODE_HEALTH, {1196: 1_000_000}):
            from fight_reread import RereadEvent
            window = self._open(self._made({CRUTCH: True}), load=False)
            window.reread_done(RereadEvent("loaded", self.entry.locator, without))
            self.assertIsNot(self.asked[-1].fight.hard_mode, True)
            window.reread_done(RereadEvent("loaded", self.entry.locator, self.states))
            self.assertIs(self.asked[-1].fight.hard_mode, True)


# --------------------------------------------------------- the main window --

@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheRunner(unittest.TestCase):

    def test_a_request_replaces_the_one_waiting_and_the_one_running_is_told(self):
        """The newest asking is the one the window waits for: were it
        dropped for an older one, its items would say 'Looking for markers'
        for good."""
        from gui.main_window import _MarkerReads
        reads, told = _MarkerReads(), []
        self.addCleanup(reads.close, 5.0)
        running, go = threading.Event(), threading.Event()

        def first():
            running.set()
            go.wait(10.0)
            return "first"
        reads.request(first, told.append)
        self.assertTrue(running.wait(10.0))
        reads.request(lambda: "second", told.append)
        reads.request(lambda: "third", told.append)
        go.set()
        self.assertTrue(reads.wait(10.0))
        self.assertEqual(told, ["first", "third"])


class TestWhereTheMainWindowLooks(WiringTestCase):

    def test_documents_is_passed_on_and_no_log_is_searched_for(self):
        """At a first start there is no log and no folder chosen: the
        system's Documents folder is what is left, and the click does not
        walk the disk for a log."""
        from gui import player_icons
        entry = self._fight()
        win = self._window(entry)
        win.show_moment(entry, entry.locator.start_ms, None)
        window = win._positions_window
        documents = str(self.root / "Documents")
        calls, searched, known = [], [], win._known_log
        ask = types.SimpleNamespace(find=lambda *where: calls.append(where))

        def noted(search=True):
            searched.append(search)
            return known(search=search)
        with mock.patch.object(player_icons, "documents", lambda: documents), \
                mock.patch.object(win, "_known_log", noted):
            window.markers_wanted.emit(ask)
            self.assertTrue(_pump(lambda: calls))
        self.assertEqual(calls[0][2], documents)
        self.assertEqual(searched, [False])


if __name__ == "__main__":
    unittest.main()
