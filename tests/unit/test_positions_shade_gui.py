#!/usr/bin/env python3
"""The flat grey map under the marks of the positions canvas and under the
small map's walls (issue #438), offscreen: its tones (gui.positions_shade),
where it lies, and when there is none.

The fight is test_positions_map_gui's. Its first map has a picture made here:
four fields round the middle of the map, where the group stands, in four
greys, on bare paper."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT
from tests.unit.test_positions_map_gui import ARENA, FLOOR, ON_ARENA, ON_FLOOR, square
from tests.unit.test_positions_walls_gui import WallsTestCase, lattice
from tests.unit.test_positions_window_gui import BOSS, DPS, TANK

SIDE = 64
FIELDS = {"nw": 0, "ne": 60, "sw": 220, "se": 255}      # each field's grey
PAPER = 180
THEMES = ((False, "#f3f3f3", "#ffffff"), (True, "#1e1e1e", "#2d2d2d"), (True, "#000000", "#000000"))


def field_of(x, y):
    """The grey the made-up picture has at this place of the map."""
    if not (0.25 <= x < 0.75 and 0.25 <= y < 0.75):
        return PAPER
    return FIELDS[("n" if y < 0.5 else "s") + ("w" if x < 0.5 else "e")]


def picture(path):
    from PySide6.QtGui import QColor, QImage
    image = QImage(SIDE, SIDE, QImage.Format_RGB32)
    for y in range(SIDE):
        for x in range(SIDE):
            grey = field_of((x + 0.5) / SIDE, (y + 0.5) / SIDE)
            image.setPixelColor(x, y, QColor(grey, grey, grey))
    assert image.save(str(path), "PNG")
    return path


def in_theme(widget, window, base):
    from PySide6.QtGui import QColor, QPalette
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(window))
    palette.setColor(QPalette.Base, QColor(base))
    widget.setPalette(palette)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTones(unittest.TestCase):

    def _colours(self):
        from PySide6.QtGui import QColor

        from gui.positions_canvas import colors
        for dark, _window, base in THEMES:
            yield dark, colors(dark, QColor(base))

    def test_every_mark_and_word_is_read_on_every_grey(self):
        """Muted text 4.5:1, every ring and mark 3:1, as on the surface."""
        from gui.positions_map import MARK_COLORS
        from gui.positions_shade import tones
        from tests.unit.colour_measure import contrast
        for dark, colours in self._colours():
            marks = [*colours["health"], *(colours[name] for name in ("shield", "damage", "hostile", "boss"))]
            marks = [colour.name() for colour in marks] + [MARK_COLORS[dark]]
            for tone in {tone.name() for tone in tones(colours, dark)}:
                for name in ("ink", "muted"):
                    self.assertGreaterEqual(contrast(colours[name].name(), tone), 4.5, (dark, name, tone))
                for mark in marks:
                    self.assertGreaterEqual(contrast(mark, tone), 3.0, (dark, mark, tone))

    def test_they_are_flat_and_run_from_dark_to_light(self):
        """From the rock to the floor in one order in either theme, less
        far apart than a wall's line is from any of them."""
        from gui.positions_shade import tones
        from gui.positions_walls import line_colour
        from tests.unit.colour_measure import contrast, luminance
        for dark, colours in self._colours():
            steps = [tone.name() for tone in tones(colours, dark)]
            self.assertEqual(len(steps), 256)
            light = [luminance(tone) for tone in steps]
            self.assertEqual(light, sorted(light))
            apart = contrast(steps[0], steps[-1])
            self.assertLess(apart, 1.45)
            line = line_colour(colours, dark).name()
            self.assertGreater(min(contrast(line, tone) for tone in steps), max(1.8, apart))
            self.assertLess(contrast(steps[PAPER], colours["base"].name()), 1.2)

    def test_a_picture_that_cannot_be_read(self):
        from gui import positions_shade
        self.assertIsNone(positions_shade.read(None))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "map.webp"
            self.assertIsNone(positions_shade.read(path))
            path.write_bytes(b"<html>not a picture</html>")
            self.assertIsNone(positions_shade.read(path))
            picture(path)       # whole again: the failure was not kept
            shade = positions_shade.read(path)
            self.assertIsNotNone(shade)
            self.assertIs(positions_shade.read(path), shade)

    def test_every_shipped_picture_can_be_read(self):
        import map_outlines
        from gui import positions_shade
        paths = sorted(map_outlines.shades_dir().glob("*/*.webp"))
        self.assertGreater(len(paths), 300)
        for path in paths:
            shade = positions_shade.read(path)
            self.assertIsNotNone(shade, path.name)
            self.assertEqual((shade._grey.width(), shade._grey.height()), (448, 448), path.name)


class ShadeTestCase(WallsTestCase):

    def setUp(self):
        import map_outlines
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = picture(Path(tmp.name) / "arena.png")
        self.asked = []

        def shade_file(texture):
            self.asked.append(texture)
            return path if texture == ARENA else None
        patch = mock.patch.object(map_outlines, "shade_file", shade_file)
        patch.start()
        self.addCleanup(patch.stop)

    def walls(self):
        return {ARENA: (square(0.1, 0.17), square(0.02, 0.98)), FLOOR: (square(0.8, 0.9),)}


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestOnTheCanvas(ShadeTestCase):

    def _ground(self, canvas, sharp):
        """The ground alone, at *sharp* of the screen's pixels to one."""
        from PySide6.QtGui import QImage, QPainter
        image = QImage(canvas.size() * sharp, QImage.Format_RGB32)
        image.setDevicePixelRatio(sharp)
        image.fill(0xff00ff)
        painter = QPainter(image)
        with mock.patch.object(canvas, "_paint_grid", lambda *_args: None):
            canvas._paint_ground(painter, canvas.colours(), canvas.transform())
        painter.end()
        return self._rows(image)

    def test_it_lies_where_the_map_does(self):
        """Each field under the places it has on the map, in the theme's
        tones, also zoomed, dragged past the map's edge, where the paper
        goes on, and on a scaled display."""
        from gui.positions_shade import tones
        canvas, seen = self._window(t=ON_ARENA, unit=None).canvas, set()
        for dark, window, base in THEMES:
            in_theme(canvas, window, base)
            colour = [each.rgb() for each in tones(canvas.colours(), dark)]
            for zoom, dx, dy in ((1, 0, 0), (0.2, 0, 0), (0.2, -250, 90), (5, 40, 0)):
                canvas.reset_view()
                canvas.zoom_by(zoom)
                canvas.pan_by(dx, dy)
                scale, ox, oy = canvas.transform()
                for sharp in (1, 2):
                    rows = self._ground(canvas, sharp)
                    for y in range(3, len(rows), 23):
                        for x in range(3, len(rows[y]), 23):
                            at = (((x + 0.5) / sharp - ox) / scale, ((y + 0.5) / sharp - oy) / scale)
                            # Not the seam of two fields, which Qt blends
                            if min(abs(v - seam) for v in at for seam in (0.25, 0.5, 0.75)) < 1.1 / SIDE:
                                continue
                            grey = field_of(*at)
                            seen.add((grey, all(0 <= v <= 1 for v in at)))
                            self.assertEqual(rows[y][x] | 0xff000000, colour[grey], (dark, zoom, dx, sharp, at))
        self.assertEqual(seen, {(grey, True) for grey in (*FIELDS.values(), PAPER)} | {(PAPER, False)})

    def test_it_is_under_the_marks_of_a_painted_canvas(self):
        """The canvas itself, not its ground alone: between the marks."""
        from gui.positions_shade import tones
        canvas = self._window(t=ON_ARENA).canvas
        rows = self._rows(canvas.grab().toImage())
        found = {v & 0xffffff for row in rows for v in row}
        for grey in FIELDS.values():
            self.assertIn(tones(canvas.colours(), False)[grey].rgb() & 0xffffff, found, grey)

    def test_enlarged_it_is_soft(self):
        """Between two fields, at a pixel of the picture for many of the
        canvas's, there are tones in between and no step."""
        from PySide6.QtGui import QImage, QPainter

        from gui.positions_shade import tones
        canvas = self._window(t=ON_ARENA).canvas
        image = QImage(canvas.size(), QImage.Format_RGB32)
        painter = QPainter(image)
        scale = 40 * SIDE
        canvas.shade().paint(painter, canvas.colours(), False, (scale, 200 - scale / 2, 100 - 0.6 * scale), canvas.size())
        painter.end()
        low, high = (tones(canvas.colours(), False)[FIELDS[name]].green() for name in ("sw", "se"))
        across = [v >> 8 & 255 for v in self._rows(image)[100][150:250]]
        self.assertEqual((across[0], across[-1]), (low, high))
        self.assertGreater(len(set(across)), 4)

    def test_a_ticked_trail_lies_on_the_bare_surface(self):
        """An edge of it on both sides of the trail, whose colours were
        chosen on it, and not between its dashes. No other trail has one,
        and none has without the grey map."""
        from types import SimpleNamespace

        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath

        from gui import positions_canvas
        from gui import positions_trails as trails
        from gui.positions_ticks import Follow
        canvas = self._window(t=ON_ARENA, unit=None).canvas
        hue, shade = QColor("#eb6834"), canvas.shade()
        scale, ox, oy = canvas.transform()

        def line(y):
            y += 0.3        # no pixel's middle is on an end of the pen's width
            path = QPainterPath(QPointF((100 - ox) / scale, (y - oy) / scale))
            path.lineTo(QPointF((300 - ox) / scale, (y - oy) / scale))
            return path
        band = trails.TAPER_BANDS - 1
        strokes = [(SimpleNamespace(key=key, mark=positions_canvas.MARK_PLAYER), SimpleNamespace(paths={
            (trails.SOLID, band): line(y), (trails.DASHED, band): line(y + 40)})) for key, y in (("a", 100), ("b", 200))]

        def painted(dark, base, with_shade):
            in_theme(canvas, "#1e1e1e" if dark else "#f3f3f3", base)
            canvas.set_shade(with_shade)
            canvas.set_followed({"a": Follow(hue, False, 0)})
            image = QImage(canvas.size(), QImage.Format_RGB32)
            image.fill(0xff00ff)
            painter = QPainter(image)
            with mock.patch.object(canvas, "trail_strokes", lambda: strokes):
                canvas._paint_trails(painter, canvas.colours())
                self.assertFalse(painter.testRenderHint(QPainter.Antialiasing), "as it was")
                painter.setRenderHint(QPainter.Antialiasing)
                smooth = QImage(image)
                again = QPainter(smooth)
                again.setRenderHint(QPainter.Antialiasing)
                canvas._paint_trails(again, canvas.colours())
                again.end()
            painter.end()
            # The trails themselves are drawn smooth: in more than their own colour
            self.assertGreater(len({v for row in self._rows(smooth) for v in row}), 8)
            return self._rows(image)

        def column(rows, y, x=200):
            return [rows[k][x] & 0xffffff for k in range(y - 12, y + 13)]
        for dark, _window, base in THEMES:
            surface, rgb = QColor(base).rgb() & 0xffffff, hue.rgb() & 0xffffff
            rows, bare = painted(dark, base, shade), painted(dark, base, None)
            seen = column(rows, 100)
            first, last = seen.index(rgb), len(seen) - 1 - seen[::-1].index(rgb)
            self.assertEqual((seen[first - 1], seen[last + 1]), (surface, surface), base)
            self.assertEqual(seen.count(surface), 2 * positions_canvas.EDGE_PX, base)
            self.assertNotIn(surface, column(bare, 100), base)
            dashes = [[k for k in range(100, 300) if each[140][k] & 0xffffff == rgb] for each in (rows, bare)]
            self.assertEqual(*dashes)
            along = [v & 0xffffff for v in rows[140][120:280]]
            # Between two dashes: the edge of one, the ground, the edge of the next
            runs = [v for k, v in enumerate(along) if v != along[k - 1]]
            period = runs.index(rgb, runs.index(rgb) + 1) - runs.index(rgb)
            self.assertEqual(period, 4, base)
            self.assertEqual(runs[:9], (runs[:4] * 3)[:9], base)
            for y in (200, 240):
                self.assertEqual(column(rows, y), column(bare, y), base)

    def test_the_grid_goes_on_over_it(self):
        canvas = self._window(t=ON_ARENA).canvas
        with_grid = self._rows(canvas.grab().toImage())
        with mock.patch.object(canvas, "_paint_grid", lambda *_args: None):
            without = self._rows(canvas.grab().toImage())
        lines = sum(a != b for one, two in zip(with_grid, without) for a, b in zip(one, two))
        self.assertGreater(lines, canvas.width())

    def test_far_from_the_map_there_is_paper(self):
        from PySide6.QtGui import QImage, QPainter

        from gui.positions_shade import tones
        canvas = self._window(t=ON_ARENA).canvas
        image = QImage(canvas.size(), QImage.Format_RGB32)
        painter = QPainter(image)
        canvas.shade().paint(painter, canvas.colours(), False, (300, 5000, -4000), canvas.size())
        painter.end()
        self.assertEqual({v for row in self._rows(image) for v in row},
                         {tones(canvas.colours(), False)[PAPER].rgb()})

    def test_a_canvas_is_painted_again_for_another_map(self):
        canvas, calls = self._window(t=ON_ARENA).canvas, []
        shade = canvas.shade()
        with mock.patch.object(canvas, "update", lambda: calls.append(1)):
            canvas.set_shade(shade)
            self.assertEqual(calls, [])
            canvas.set_shade(None)
            self.assertEqual(calls, [1])

    def test_the_marks_keep_the_walls_off_and_not_the_ground(self):
        """With walls that pass every mark, what is in their gaps is the
        ground as it is without walls."""
        from PySide6.QtCore import QPointF

        from gui.positions_walls import Walls
        for t, unit in ((ON_ARENA, DPS), (ON_ARENA, f"{BOSS}@1200"), (ON_ARENA, TANK)):
            canvas = self._window(t=t, unit=unit).canvas
            self.assertIsNotNone(canvas.shade())
            canvas.set_walls(Walls(lattice(9 / canvas.transform()[0], canvas.visible_box())))
            gaps, pixels = canvas.wall_gaps(*canvas.layout()), self._wall_pixels(canvas)
            self.assertGreater(len(pixels), 1000)
            # A pixel wholly in a gap, not on its soft edge
            self.assertEqual([at for at in pixels if all(
                gaps.contains(QPointF(at[0] + dx, at[1] + dy)) for dx in (-1, 2) for dy in (-1, 2))], [])

    def test_nothing_else_moves(self):
        """Marks, boxes and notes stand where they do without it."""
        canvas, seen = self._window(t=ON_ARENA).canvas, []
        for _ in range(2):
            canvas.grab()
            seen.append((canvas.transform(), repr(canvas.layout()), canvas.note_lines()))
            canvas.set_shade(None)
        self.assertEqual(seen[0], seen[1])

    def test_coloured_once_for_a_theme(self):
        canvas, drawn = self._window(t=ON_ARENA).canvas, []
        shade = canvas.shade()
        for _dark, window, base in THEMES[:2]:
            in_theme(canvas, window, base)
            for _ in range(2):
                canvas.grab()
                drawn.append(shade._drawn[1])
        self.assertIs(drawn[0], drawn[1])
        self.assertIsNot(drawn[1], drawn[2])
        self.assertIs(drawn[2], drawn[3])


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestInTheWindow(ShadeTestCase):

    def test_by_the_moments_map(self):
        """The arena has a picture and the Floor has none. Looked for once
        a fight and map."""
        window = self._window(t=ON_ARENA)
        shade = window.canvas.shade()
        self.assertIsNotNone(shade)
        self.assertIs(window.small_map.place().shade, shade)
        window._go_to(ON_FLOOR)
        self.assertIsNone(window.canvas.shade())
        self.assertIsNone(window.small_map.place().shade)
        window._go_to(ON_ARENA)
        self.assertIs(window.canvas.shade(), shade)
        self.assertEqual(self.asked, [ARENA, FLOOR])

    def test_the_walls_are_on_it_where_the_bare_grid_would_have_none(self):
        """None of the arena's walls is in the fitted view; the reader who
        zooms out sees them."""
        from gui.positions_walls import drawn
        window = self._window(t=ON_ARENA)
        self.assertFalse(drawn(self.walls()[ARENA], window.scene().box))
        self.assertIsNotNone(window.canvas.walls())
        window._go_to(ON_FLOOR)
        self.assertIsNone(window.canvas.walls())

    def test_show_s_map_turns_it_off_and_on(self):
        window = self._window(t=ON_ARENA)
        with_it = window.canvas.grab().toImage()
        window.outline_action.trigger()
        self.assertIsNone(window.canvas.shade())
        self.assertNotEqual(window.canvas.grab().toImage(), with_it)
        window.outline_action.trigger()
        self.assertEqual(window.canvas.grab().toImage(), with_it)

    def test_none_in_high_contrast(self):
        """As the app's other pictures; the walls then follow the bare
        grid's rule, and both change when the system's setting does."""
        from gui import instance_art
        window = self._window(t=ON_ARENA)
        shade = window.canvas.shade()
        with mock.patch.object(instance_art, "high_contrast", return_value=True):
            window.refresh_map()
            self.assertIsNone(window.canvas.shade())
            self.assertIsNone(window.small_map.place().shade)
            self.assertIsNone(window.canvas.walls())
        window.refresh_map()
        self.assertIs(window.canvas.shade(), shade)
        self.assertIsNotNone(window.canvas.walls())

    def test_off_no_picture_is_looked_for(self):
        from gui.positions_window import PositionsWindow
        with mock.patch.object(PositionsWindow, "outline", lambda self: False):
            window = self._window(t=ON_ARENA)
            window._go_to(ON_FLOOR)
        self.assertEqual(self.asked, [])

    def test_hidden_the_window_keeps_none(self):
        window = self._window(t=ON_ARENA)
        window.hide()
        self.assertIsNone(window.canvas.shade())

    def test_the_small_map_has_it_under_its_walls(self):
        """In every theme, with the rectangle over it."""
        from PySide6.QtGui import QColor

        from gui.positions_canvas import colors
        from gui.positions_map import MARK_COLORS
        from gui.positions_shade import tones
        from tests.unit.test_positions_ticks_gui import _near
        small = self._window(t=ON_ARENA).small_map
        scale, ox, oy = small.transform()
        for dark, window, base in THEMES:
            in_theme(small, window, base)
            image = small.grab().toImage()
            colour = [each.name() for each in tones(colors(dark, QColor(base)), dark)]
            for x, y in ((0.28, 0.28), (0.72, 0.28), (0.28, 0.72), (0.72, 0.72), (0.2, 0.5), (0.9, 0.9)):
                got = image.pixelColor(round(ox + x * scale), round(oy + y * scale)).name()
                self.assertEqual(got, colour[field_of(x, y)], (dark, x, y))
            self.assertGreater(_near(image, QColor(MARK_COLORS[dark])), 80)


if __name__ == "__main__":
    unittest.main()
