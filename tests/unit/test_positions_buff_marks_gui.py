#!/usr/bin/env python3
"""The picked buff on the fight replay's picture (issue #678), offscreen: what
the canvas is told of it and what it keeps; the icon above a player on their
own, its outline in the giver's colour, single, double or none; the side it
takes where another mark is in its place; the badges, joined from further
apart and with room for the icon over each member; what keeps off it; who has
none; the players' own icons, gone while it is there; the pointer on it; and
that with no buff picked the picture is the one it was.

The tests that read a grab's pixels (shot) take its device pixels for the
canvas's: they hold at the offscreen platform's pixel ratio, 1. The one of
other ratios draws on a picture of its own."""

import math
import os
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from tests.unit.test_gui import HAVE_QT
from tests.unit.test_player_icons_gui import BLUE, Icons, solid
from tests.unit.test_positions_badge_gui import ROLES, pixels
from tests.unit.test_positions_isometric_gui import IsoTestCase, player, unit
from tests.unit.test_positions_shade_gui import THEMES, in_theme
from tests.unit.test_positions_view_gui import mouse

PICTURE, GIVER, OTHER_GIVER = "#00c8a0", "#e87ba4", "#2a78d6"    # no colour of the canvas's
VIEWS = [(dark, tilted) for dark in (False, True) for tilted in (False, True)]


class BuffTestCase(IsoTestCase):

    def setUp(self):
        super().setUp()
        from gui import text_size
        self.addCleanup(text_size.apply, text_size.percent())

    def icon(self, colour=PICTURE, side=64):
        from PySide6.QtGui import QColor, QImage
        image = QImage(side, side, QImage.Format_ARGB32)
        image.fill(QColor(colour))
        return image

    def pick(self, canvas, *keys, colour=GIVER, double=False, image=None):
        """Pick a buff that the units of *keys* have from one giver."""
        from PySide6.QtGui import QColor

        from gui.positions_canvas import BuffMark
        mark = BuffMark(QColor(colour) if colour else None, double)
        canvas.set_buff(image or self.icon(), {str(key): mark for key in keys})

    def at(self, places, **more):
        """A canvas with a numbered player at each of *places*, pixels from
        its middle."""
        canvas = self._canvas([player(1, 0.5, 0.5)], **more)
        view, w, h = canvas.projection(), canvas.width() / 2, canvas.height() / 2
        units = [player(n, *view.map_of(w + x, h + y), role=ROLES[n % 3])
                 for n, (x, y) in enumerate(places, start=1)]
        canvas.set_scene(canvas.scene()._replace(units=tuple(units)))
        return canvas

    def themed(self, canvas, dark):
        _dark, window, base = THEMES[1 if dark else 0]
        in_theme(canvas, window, base)
        return canvas

    def shot(self, canvas):
        return canvas.grab().toImage()

    def edges(self, box):
        """A box as (left, top, right, bottom), whole pixels."""
        sides = (box.left(), box.top(), box.right(), box.bottom())
        self.assertEqual(sides, tuple(round(side) for side in sides))
        return tuple(int(side) for side in sides)

    def the_box(self, canvas, key="1"):
        boxes = dict(canvas.buff_boxes())
        self.assertIn(key, boxes)
        return boxes[key]


def same_outside(one, two, boxes) -> bool:
    """Whether two pictures are one but for *boxes*."""
    from PySide6.QtGui import QColor, QPainter
    for image in (one, two):
        painter = QPainter(image)
        for box in boxes:
            painter.fillRect(box, QColor("black"))
        painter.end()
    return one == two


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestWhatTheCanvasIsTold(IsoTestCase):

    def _bare(self):
        from gui.positions_canvas import PositionsCanvas
        canvas = PositionsCanvas()
        self.addCleanup(canvas.deleteLater)
        return canvas

    def test_no_buff_is_picked_at_first(self):
        self.assertIsNone(self._bare().buff())

    def test_a_picked_buff_is_kept_with_who_has_it(self):
        from PySide6.QtGui import QColor, QImage

        from gui.positions_canvas import BuffMark
        canvas, image = self._bare(), QImage(32, 32, QImage.Format_ARGB32)
        marks = {"7": BuffMark(QColor("#e87ba4")), "9": BuffMark(None)}
        canvas.set_buff(image, marks)
        self.assertEqual(canvas.buff(), (image, marks))
        self.assertFalse(marks["7"].double)

    def test_a_buff_nobody_has_is_still_picked(self):
        from PySide6.QtGui import QImage
        canvas, image = self._bare(), QImage(32, 32, QImage.Format_ARGB32)
        canvas.set_buff(image, {})
        self.assertEqual(canvas.buff(), (image, {}))

    def test_none_takes_it_off(self):
        from PySide6.QtGui import QImage
        canvas = self._bare()
        canvas.set_buff(QImage(32, 32, QImage.Format_ARGB32), {})
        canvas.set_buff(None)
        self.assertIsNone(canvas.buff())


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestTheIcon(BuffTestCase):

    def test_it_stands_over_the_mark_clear_of_the_shields_arc(self):
        from gui import text_size
        from gui.positions_canvas import BUFF_GAP_PX, BUFF_LINE_PX, shield_ring
        for percent in (100, 150, 200):
            text_size.apply(percent)
            for dark, tilted in VIEWS:
                with self.subTest(percent=percent, dark=dark, tilted=tilted):
                    canvas = self.themed(self.at([(0, 0)], tilted=tilted), dark)
                    self.pick(canvas)
                    without = self.shot(canvas)
                    self.pick(canvas, 1)
                    image, r, box = self.shot(canvas), canvas.radius(), self.the_box(canvas)
                    point, line = canvas.point_of("1"), text_size.scaled_px(BUFF_LINE_PX)
                    self.assertEqual((box.width(), box.height()), (2 * r + line, 2 * r + line))
                    self.assertLessEqual(abs(box.center().x() - point.x()), 0.5)
                    arc, wide = shield_ring(r)
                    self.assertTrue(0 < point.y() - arc - wide / 2 - box.bottom()
                                    < text_size.scaled_px(BUFF_GAP_PX) + 1)
                    left, top, right, bottom = self.edges(box)
                    giver = len(pixels(image, self._colour(GIVER), (left, top, right, bottom)))
                    whole, inner = (right - left) ** 2, (right - left - 2 * line) ** 2
                    self.assertEqual(giver, whole - inner)     # to its corners
                    self.assertEqual(len(pixels(image, self._colour(PICTURE), (left, top, right, bottom))), inner)
                    self.assertTrue(same_outside(image, without, [box]))

    def _colour(self, name):
        from PySide6.QtGui import QColor
        return QColor(name)

    def test_sharp_at_every_pixel_ratio(self):
        """Nothing but the outline's colour and the picture's in its square:
        every edge is on a whole pixel of the screen."""
        from PySide6.QtCore import QPoint, QSize
        from PySide6.QtGui import QImage
        for ratio in (1.0, 1.5, 2.0):
            for places, double in (([(0.3, 0.7)], False), ([(0.3, 0.7), (1, 2)], False), ([(0.3, 0.7)], True)):
                canvas = self.at(places, size=(300, 260), tilted=False)
                canvas.devicePixelRatioF = lambda ratio=ratio: ratio
                self.pick(canvas, 1, 2, double=double)
                image = QImage(QSize(300, 260) * ratio, QImage.Format_RGB32)
                image.setDevicePixelRatio(ratio)
                canvas.render(image, QPoint())
                for _key, box in canvas.buff_boxes():
                    left, top, right, bottom = (side * ratio for side in box.getCoords())
                    for side in (left, top, right, bottom):
                        self.assertAlmostEqual(side, round(side), 6)
                    seen = {image.pixelColor(x, y).name() for x in range(round(left), round(right))
                            for y in range(round(top), round(bottom))}
                    between = {canvas.colours()["base"].name()} if double else set()
                    self.assertEqual(seen, {GIVER, PICTURE} | between, (ratio, len(places)))

    def test_a_see_through_icon_is_on_the_canvass_own_colour(self):
        """A picture of nothing, with a line of the grid under it, 36 px over
        the canvas's middle."""
        for dark in (False, True):
            canvas = self.themed(self.at([(0, -5)], tilted=False), dark)
            self.pick(canvas, 1, image=self.icon("transparent"))
            left, top, right, bottom = self.edges(self.the_box(canvas))
            image, base = self.shot(canvas), canvas.colours()["base"]
            self.assertTrue(top + 2 <= 164 < bottom - 2)
            self.assertNotEqual(image.pixelColor(left - 1, 164), base)
            inside = (left + 2, top + 2, right - 2, bottom - 2)
            self.assertEqual(len(pixels(image, base, inside)), (right - left - 4) ** 2)

    def test_a_copy_of_no_other_giver_has_a_grey_hairline(self):
        from tests.unit.colour_measure import contrast
        for dark, tilted in VIEWS:
            canvas = self.themed(self.at([(0, 0)], tilted=tilted), dark)
            self.pick(canvas, 1, colour=None)
            image, colours = self.shot(canvas), canvas.colours()
            left, top, right, bottom = self.edges(self.the_box(canvas))
            box = (left, top, right, bottom)
            side = right - left
            self.assertEqual(len(pixels(image, colours["muted"], box)), (side - 2) ** 2 - (side - 4) ** 2)
            self.assertEqual(len(pixels(image, self._colour(PICTURE), box)), (side - 4) ** 2)
            self.assertGreaterEqual(contrast(colours["muted"].name(), colours["base"].name()), 4.5)

    def test_the_hairline_is_seen_on_every_grey_of_the_map(self):
        from PySide6.QtGui import QColor

        from gui.positions_canvas import colors
        from gui.positions_shade import tones
        from tests.unit.colour_measure import contrast
        for dark, _window, base in THEMES:
            colours = colors(dark, QColor(base))
            for tone in tones(colours, dark):
                self.assertGreaterEqual(contrast(colours["muted"].name(), tone.name()), 3.0)

    def test_a_double_outline_is_two_lines_with_the_canvass_colour_between(self):
        from gui import text_size
        for percent in (100, 200):
            text_size.apply(percent)
            canvas = self.at([(0, 0)], tilted=False)
            self.pick(canvas, 1, double=True)
            image, base = self.shot(canvas), canvas.colours()["base"].name()
            left, top, right, bottom = self.edges(self.the_box(canvas))
            middle = (left + right) // 2
            k = percent // 100
            for run in ([image.pixelColor(middle, top + d).name() for d in range(3 * k + 1)],
                        [image.pixelColor(left + d, (top + bottom) // 2).name() for d in range(3 * k + 1)],
                        [image.pixelColor(right - 1 - d, (top + bottom) // 2).name() for d in range(3 * k + 1)],
                        [image.pixelColor(middle, bottom - 1 - d).name() for d in range(3 * k + 1)]):
                self.assertEqual(run, [GIVER] * k + [base] * k + [GIVER] * k + [PICTURE])
            box = self.the_box(canvas)
            self.pick(canvas, 1)
            self.assertEqual(self.the_box(canvas), box)     # the same square

    def test_the_picture_is_scaled_once(self):
        canvas = self.at([(0, 0), (60, 0), (100, 0), (104, 0)], tilted=False)
        image = self.icon()
        self.pick(canvas, 1, 2, 3, 4, image=image)
        self.shot(canvas)
        kept = dict(canvas._buff_pictures)
        self.assertEqual(sorted(kept), [12, 14])
        self.pick(canvas, 1, 2, image=image)
        self.shot(canvas)
        self.assertTrue(all(canvas._buff_pictures[side] is kept[side] for side in kept))
        self.pick(canvas, 1, image=self.icon("#123456"))
        left, top, right, bottom = self.edges(self.the_box(canvas))
        self.assertEqual(self.shot(canvas).pixelColor((left + right) // 2, (top + bottom) // 2).name(), "#123456")


class CrowdTestCase(BuffTestCase):

    def lies_on(self, canvas) -> list:
        """(whose icon, what it lies on) for each icon of a player on their
        own that lies on a mark drawn on its own, with all that is round it,
        on another icon, a badge or a note."""
        from PySide6.QtCore import QPointF

        from gui.positions_canvas import mark_edge
        singles, piles = canvas.layout()
        alone, out = {item.unit.key for item in singles}, []
        boxes = canvas.buff_boxes()
        notes = [box for box, _offset, _text in canvas.note_lines()]
        r, selected = canvas.radius(), canvas.scene().selected
        for key, box in boxes:
            self.assertTrue(canvas.rect().toRectF().contains(box))
            if key not in alone:
                continue
            out += [(key, other) for other, its in boxes if other != key and box.intersects(its)]
            out += [(key, "note") for note in notes if box.intersects(note)]
            out += [(key, "badge") for pile in piles if box.intersects(pile.rect)]
            for item in singles:
                near = QPointF(min(max(item.point.x(), box.left()), box.right()),
                               min(max(item.point.y(), box.top()), box.bottom())) - item.point
                if math.hypot(near.x(), near.y()) < mark_edge(item.unit.mark, r, item.unit.key == selected) - 1e-6:
                    out.append((key, item.unit.key))
        return out

    def crowd(self, seed, tilted, **more):
        """Twelve players, a boss and three adds round the middle, one
        selected and one ticked, with a death noted. 85% of the players are
        on their own, as in two real trials (positions_canvas)."""
        from PySide6.QtGui import QColor

        from gui.positions_canvas import MARK_ADD, MARK_BOSS, Note
        from gui.positions_ticks import Follow
        luck = random.Random(seed)
        canvas = self.at([(luck.gauss(0, 90), luck.gauss(0, 70)) for _ in range(12)], tilted=tilted,
                         selected="3", **more)
        view, w, h = canvas.projection(), canvas.width() / 2, canvas.height() / 2
        others = [unit("boss", MARK_BOSS, *view.map_of(w + luck.gauss(0, 60), h + luck.gauss(0, 50)))]
        others += [unit(f"add{k}", MARK_ADD, *view.map_of(w + luck.gauss(0, 90), h + luck.gauss(0, 70)))
                   for k in range(3)]
        scene = canvas.scene()
        canvas.set_scene(scene._replace(units=scene.units + tuple(others),
                                        notes=(Note(-400, 5, "@p5", "Slam", "boss"),)))
        canvas.set_followed({"7": Follow(QColor(OTHER_GIVER), False, 0)})
        return canvas

    def names(self, canvas):
        """The boxes of the names one paint draws."""
        seen = []
        label, bosses = canvas._paint_label, canvas._paint_boss_names

        def one(*args, **more):
            seen.append(label(*args, **more))
            return seen[-1]

        def all_bosses(*args):
            out = bosses(*args)
            seen.extend(out)
            return out
        with mock.patch.object(canvas, "_paint_label", one), \
                mock.patch.object(canvas, "_paint_boss_names", all_bosses):
            canvas.grab()
        return seen


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestItsPlace(CrowdTestCase):

    def side_of(self, canvas, key="1"):
        box, point = self.the_box(canvas, key), canvas.point_of(key)
        dx, dy = box.center().x() - point.x(), box.center().y() - point.y()
        return ("below" if dy > 0 else "above") if abs(dy) > abs(dx) else ("right" if dx > 0 else "left")

    def test_it_takes_another_side_where_a_mark_is_in_its_place(self):
        """A player over the first, then one under them too, then one to
        their right: below, right, left."""
        for tilted in (False, True):
            places, sides = [(0, 0)], []
            for other in ((3, -30), (-3, 30), (30, 2)):
                sides.append(self._side_among(places, tilted))
                places.append(other)
            sides.append(self._side_among(places, tilted))
            self.assertEqual(sides, ["above", "below", "right", "left"])

    def _side_among(self, places, tilted):
        canvas = self.at(places, tilted=tilted)
        self.pick(canvas, 1)
        self.assertFalse(canvas.piles())
        self.assertEqual(self.lies_on(canvas), [])
        return self.side_of(canvas)

    def _move(self, canvas, places, t=0):
        """The canvas's players at *places* at *t* ms, as a later moment has
        them."""
        view, w, h = canvas.projection(), canvas.width() / 2, canvas.height() / 2
        units = [player(n, *view.map_of(w + x, h + y), role=ROLES[n % 3])
                 for n, (x, y) in enumerate(places, start=1)]
        canvas.set_scene(canvas.scene()._replace(t=t, units=tuple(units)))

    def _sizes(self, tilted):
        """(the icon's side, a mark's edge, how far under a mark's middle an
        icon below it begins) on a canvas of these tests."""
        from gui.positions_canvas import MARK_PLAYER, mark_edge
        canvas = self.at([(0, 0)], tilted=tilted)
        self.pick(canvas, 1)
        box, point = self.the_box(canvas), canvas.point_of("1")
        return box.width(), mark_edge(MARK_PLAYER, canvas.radius(), False), point.y() - box.bottom()

    def test_it_keeps_a_side_for_a_second_of_the_fight(self):
        """A player walks past another while the fight plays: the icon that
        went below stays there for BUFF_DWELL_MS, so it never flickers, and
        is above again after that, where there is room to spare. Scrubbed
        back, it is placed afresh."""
        from gui.positions_canvas import BUFF_DWELL_MS
        for tilted in (False, True):
            canvas = self.at([(0, 0), (3, -30)], tilted=tilted)
            canvas.set_moving(True)
            self.pick(canvas, 1)
            self.assertEqual(self.side_of(canvas), "below")
            self._move(canvas, [(0, 0), (200, 0)], t=BUFF_DWELL_MS - 1)
            self.assertEqual(self.side_of(canvas), "below")
            self._move(canvas, [(0, 0), (200, 0)], t=BUFF_DWELL_MS)
            self.assertEqual(self.side_of(canvas), "above")
            self._move(canvas, [(0, 0), (3, -30)], t=BUFF_DWELL_MS + 10)
            self.assertEqual(self.side_of(canvas), "above")     # under the other's mark for now
            self._move(canvas, [(0, 0), (3, -30)], t=BUFF_DWELL_MS - 500)
            self.assertEqual(self.side_of(canvas), "below")
            # Played on from there, the stay is counted from the jump: the
            # moment it took the side the first time starts no second one
            self._move(canvas, [(0, 0), (200, 0)], t=2 * BUFF_DWELL_MS)
            self.assertEqual(self.side_of(canvas), "above")
            self._move(canvas, [(0, 0), (200, 0)], t=BUFF_DWELL_MS)
            self.assertEqual(self.side_of(canvas), "above")
            self._move(canvas, [(0, 0), (0, -22)], t=2 * BUFF_DWELL_MS + 10)   # right on its place
            self.assertFalse(canvas.piles())
            self.assertEqual(self.side_of(canvas), "below")

    def test_the_stay_is_a_second_of_the_readers_time_at_any_speed(self):
        """At five times the speed a second of the fight is a fifth of a
        second on the screen, which is a flicker."""
        from gui.positions_canvas import BUFF_DWELL_MS
        canvas = self.at([(0, 0), (3, -30)], tilted=False)
        canvas.set_moving(True, 5)
        self.pick(canvas, 1)
        self.assertEqual(self.side_of(canvas), "below")
        self._move(canvas, [(0, 0), (200, 0)], t=5 * BUFF_DWELL_MS - 1)
        self.assertEqual(self.side_of(canvas), "below")
        self._move(canvas, [(0, 0), (200, 0)], t=5 * BUFF_DWELL_MS)
        self.assertEqual(self.side_of(canvas), "above")

    def test_a_still_picture_is_placed_afresh(self):
        """While the fight does not play nothing flickers, and the reader
        studies the picture: the moment, a zoom, a tick or the other view
        each place every icon on its first free side, whatever it had. The
        time stands still then, so a stay counted in it would never end."""
        for tilted in (False, True):
            canvas = self.at([(0, 0), (3, -30)], tilted=tilted)
            self.pick(canvas, 1)
            self.assertEqual(self.side_of(canvas), "below")
            self._move(canvas, [(0, 0), (200, 0)], t=10)
            self.assertEqual(self.side_of(canvas), "above")
        canvas = self.at([(0, 0), (6, -60)], tilted=False)
        self.pick(canvas, 1)
        self.assertEqual((self.side_of(canvas), self.lies_on(canvas)), ("above", []))
        canvas.zoom_by(0.5)     # the two marks are half as far apart now
        self.assertEqual((self.side_of(canvas), self.lies_on(canvas)), ("below", []))

    def test_play_goes_on_from_the_sides_of_the_still_picture(self):
        canvas = self.at([(0, 0), (3, -30)], tilted=False)
        self.pick(canvas, 1)
        self.assertEqual(self.side_of(canvas), "below")
        canvas.set_moving(True)
        self._move(canvas, [(0, 0), (200, 0)], t=500)
        self.assertEqual(self.side_of(canvas), "below")

    def test_it_goes_back_above_only_where_there_is_room_to_spare(self):
        """Another player beside the place above it, which is free: with
        less than BUFF_BACK_SHARE of an icon between them it stays below,
        or it would be back and forth as the two move a little."""
        from gui.positions_canvas import BUFF_BACK_SHARE
        for tilted in (False, True):
            side, edge, away = self._sizes(tilted)
            for share, where in ((BUFF_BACK_SHARE - 0.2, "below"), (BUFF_BACK_SHARE + 0.2, "above")):
                canvas = self.at([(0, 0), (3, -30)], tilted=tilted)
                canvas.set_moving(True)
                self.pick(canvas, 1)
                self.assertEqual(self.side_of(canvas), "below")
                self._move(canvas, [(0, 0), (side / 2 + edge + share * side, -away - side / 2)], t=9000)
                self.assertFalse(canvas.piles())
                self.assertEqual(self.side_of(canvas), where, (tilted, share))

    def test_it_leaves_a_side_where_it_lies_deep_in_something(self):
        """Below, with no room to spare above: a mark that comes to lie on
        less than BUFF_KEEP_SHARE of it leaves it there, and one that lies
        deeper sends it to the first free side."""
        from gui.positions_canvas import BUFF_BACK_SHARE, BUFF_KEEP_SHARE
        for tilted in (False, True):
            side, edge, away = self._sizes(tilted)
            beside = (side / 2 + edge + (BUFF_BACK_SHARE - 0.2) * side, -away - side / 2)
            for share, where in ((BUFF_KEEP_SHARE - 0.2, "below"), (BUFF_KEEP_SHARE + 0.2, "above")):
                canvas = self.at([(0, 0), (3, -30), (250, 0)], tilted=tilted)
                canvas.set_moving(True)
                self.pick(canvas, 1)
                self.assertEqual(self.side_of(canvas), "below")
                self._move(canvas, [(0, 0), beside, (0, away + side + edge - share * side)], t=9000)
                self.assertFalse(canvas.piles())
                self.assertEqual(self.side_of(canvas), where, (tilted, share))

    def test_the_side_kept_is_forgotten_with_the_buff_the_holder_and_the_fight(self):
        for forget in ("no buff", "another buff", "the holder", "the fight"):
            canvas = self.at([(0, 0), (3, -30)], tilted=False)
            canvas.set_moving(True)
            self.pick(canvas, 1)
            self.assertEqual(self.side_of(canvas), "below")
            if forget == "no buff":
                canvas.set_buff(None)
            elif forget == "another buff":
                self.pick(canvas, 1, image=self.icon(OTHER_GIVER))
            elif forget == "the holder":
                self.pick(canvas, 2)
                canvas.layout()
            else:
                canvas.reset_view()
            self._move(canvas, [(0, 0), (200, 0)])
            self.pick(canvas, 1)
            self.assertEqual(self.side_of(canvas), "above", forget)

    def test_asking_twice_at_one_moment_gives_one_answer(self):
        canvas = self.crowd(3, False)
        self.pick(canvas, *range(1, 13))
        first = canvas.buff_boxes()
        self.assertEqual(canvas.buff_boxes(), first)
        canvas.grab()
        self.assertEqual(canvas.buff_boxes(), first)

    def test_under_the_canvass_top_it_is_below(self):
        for tilted in (False, True):
            canvas = self.at([(0, -400)], tilted=tilted)     # pinned to the top edge
            self.pick(canvas, 1)
            self.assertEqual(self.side_of(canvas), "below")

    def test_it_keeps_off_a_note_and_the_views_buttons(self):
        from PySide6.QtWidgets import QWidget

        from gui.positions_canvas import Note
        for playing in (False, True):   # a note sends it off at once, within its stay too
            canvas = self.at([(-250, -150)], tilted=False)
            canvas.set_moving(playing)
            self.pick(canvas, 1)
            self.assertEqual(self.side_of(canvas), "above")
            canvas.set_scene(canvas.scene()._replace(notes=(Note(-400, 5, "@p5", "Slam", "boss"),)))
            self.assertEqual(self.side_of(canvas), "below", playing)
        canvas = self.at([(220, 140), (220, 105)], tilted=False)     # one over the other
        self.pick(canvas, 1)
        self.assertEqual(self.side_of(canvas), "below")
        buttons = QWidget()
        buttons.setFixedSize(80, 40)
        canvas.set_overlay(buttons)
        canvas.show()
        self.addCleanup(canvas.hide)
        self.assertEqual(canvas.overlay_rect().top(), 356)
        self.assertEqual(self.side_of(canvas), "right")

    def test_it_is_clear_of_the_ring_of_a_selection_and_of_a_portals_pool(self):
        from gui.positions_canvas import (
            MARK_PLAYER,
            SELECT_WIDTH_PX,
            portal_reach,
            select_ring,
        )
        for inside in (False, True):
            canvas = self.at([(0, 0)], tilted=False, selected="1")
            one = canvas.scene().units[0]._replace(inside=inside)
            canvas.set_scene(canvas.scene()._replace(units=(one,)))
            self.pick(canvas, 1)
            r = canvas.radius()
            reach = portal_reach(MARK_PLAYER, r, True) if inside else select_ring(r) + SELECT_WIDTH_PX / 2
            self.assertEqual(self.the_box(canvas).bottom(), canvas.point_of("1").y() - reach - 1)

    def test_with_no_side_free_it_is_above_and_under_the_marks(self):
        """Ringed in by others, every mark with its number is as it is with
        nobody having the buff."""
        from gui.positions_canvas import shield_ring
        ring = [(32 * math.cos(k * math.pi / 4), 32 * math.sin(k * math.pi / 4)) for k in range(8)]
        canvas = self.at([(0, 0), *ring], tilted=False)
        self.pick(canvas)
        self.assertFalse(canvas.piles())
        before = self.shot(canvas)
        self.pick(canvas, 1)
        after = self.shot(canvas)
        self.assertEqual(self.side_of(canvas), "above")
        self.assertNotEqual(before, after)
        arc, wide = shield_ring(canvas.radius())
        self.assertGreater(arc + wide / 2, 12)
        for item in canvas.layout()[0]:
            x, y = int(item.point.x()), int(item.point.y())
            for dx in range(-8, 9):
                for dy in range(-8, 9):
                    if math.hypot(dx, dy) < 7:
                        self.assertEqual(before.pixelColor(x + dx, y + dy), after.pixelColor(x + dx, y + dy))

    def test_next_to_no_icon_lies_on_anything_in_a_crowd(self):
        """Sixty crowds, everyone with the buff: of some 650 icons of players
        on their own, 2% lie on a mark or what is round it, another icon, a
        badge or a note, every side taken; always over the mark, 17% did. A
        name lies on one where there is no other room."""
        alone, on, named = 0, set(), 0
        for seed in range(60):
            canvas = self.crowd(seed, seed % 2 == 1, size=(800, 700))
            self.pick(canvas, *range(1, 13))
            boxes = canvas.buff_boxes()
            self.assertEqual(len(boxes), 12)
            alone += 12 - sum(len(pile.members) for pile in canvas.piles())
            on |= {(seed, key) for key, _other in self.lies_on(canvas)}
            names = self.names(canvas)
            self.assertGreaterEqual(len(names), 2)
            named += sum(any(box.intersects(name) for name in names) for _key, box in boxes)
        self.assertGreater(alone, 600)
        self.assertLess(len(on), 0.04 * alone)
        self.assertLess(named, 6)

    def test_a_name_keeps_off_it(self):
        """The selected player's name goes to their right; the icon of one
        who stands there, over their mark, is not under it. Where the name
        is depends on the system's font, so the other player is stood under
        wherever it is."""
        alone = self.at([(0, 0)], tilted=False, selected="1")
        (name,) = self.names(alone)
        x, y = name.center().x() - alone.width() / 2, name.center().y() - alone.height() / 2
        for down in range(20, 45, 3):
            canvas = self.at([(0, 0), (x, y + down)], tilted=False, selected="1")
            (before,) = self.names(canvas)
            self.pick(canvas, 2)
            if before.intersects(self.the_box(canvas, "2")):
                break
        else:
            self.fail("nowhere would the icon stand under the name")
        (after,) = self.names(canvas)
        self.assertFalse(after.intersects(self.the_box(canvas, "2")))


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestABadge(BuffTestCase):

    def test_players_join_one_from_further_apart_while_a_buff_is_picked(self):
        from gui.positions_canvas import BUFF_PILE_SHARE, PILE_SHARE
        self.assertEqual((PILE_SHARE, BUFF_PILE_SHARE), (1.5, 2.3))
        for tilted in (False, True):
            for radii, without, picked in ((1.4, 1, 1), (1.6, 0, 1), (2.2, 0, 1), (2.4, 0, 0)):
                canvas = self.at([(0, 0), (8 * radii, 0)], tilted=tilted)
                self.assertEqual(len(canvas.piles()), without, radii)
                self.pick(canvas)
                self.assertEqual(len(canvas.piles()), picked, radii)
                canvas.set_buff(None)
                self.assertEqual(len(canvas.piles()), without, radii)

    def test_each_place_has_room_whoever_has_it(self):
        """The badge of eight, in two rows, is the same whether none, one or
        all have the buff, and a row is higher by the icon and its gap."""
        from gui import text_size
        for percent in (100, 200):
            text_size.apply(percent)
            canvas = self.at([(0, 0)] * 8, tilted=False)
            (bare,) = canvas.piles()
            k = percent // 100
            self.assertEqual((bare.rect.width(), bare.rect.height()), (128 * k, 72 * k))   # as before #678
            seen = []
            for have in ((), (2,), range(1, 9)):
                self.pick(canvas, *have)
                (pile,) = canvas.piles()
                seen.append((pile.rect, pile.cells, pile.boxes))
                self.assertEqual({key for key, _box in canvas.buff_boxes()}, {str(n) for n in have})
            self.assertEqual(seen[0], seen[1])
            self.assertEqual(seen[0], seen[2])
            self.assertEqual(seen[0][0].height() - bare.rect.height(), 2 * 20 * k)
            self.assertEqual(seen[0][0].width(), bare.rect.width())

    def test_the_icon_is_over_its_member_in_their_place(self):
        from gui import text_size
        for percent in (100, 150, 200):
            text_size.apply(percent)
            for dark, tilted in VIEWS:
                canvas = self.themed(self.at([(0, 0)] * 8, tilted=tilted), dark)
                self.pick(canvas)
                without = self.shot(canvas)
                self.pick(canvas, 2, 7)
                image, (pile,) = self.shot(canvas), canvas.piles()
                boxes = dict(canvas.buff_boxes())
                self.assertEqual(set(boxes), {"2", "7"})
                for member, cell, place in zip(pile.members, pile.cells, pile.boxes):
                    box = boxes.get(member.unit.key)
                    if box is None:
                        continue
                    self.assertTrue(place.contains(box) and pile.rect.contains(box))
                    self.assertLess(box.width(), place.width())
                    self.assertEqual(box.center().x(), cell.x())
                    self.assertLess(box.bottom(), cell.y() - canvas.radius())    # clear of the role's icon
                    found = pixels(image, self._giver(), self.edges(box))
                    self.assertGreater(len(found), 4 * box.width())
                self.assertTrue(same_outside(image, without, list(boxes.values())))

    def _giver(self):
        from PySide6.QtGui import QColor
        return QColor(GIVER)


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestWhoHasOne(BuffTestCase):

    def test_numbered_players_on_the_picture_and_no_one_else(self):
        """Dead, stale, lost or pinned to the edge, as the marks say; not one
        who is not drawn, and no other unit."""
        from gui.positions_canvas import (
            ALIVE,
            DEAD,
            LOST,
            MARK_BOSS,
            MARK_LOOSE,
            OTHER_MAP,
            STALE,
        )
        units = [player(n, 0.1 + 0.18 * n, 0.3, look=look)
                 for n, look in enumerate((ALIVE, DEAD, STALE, LOST), start=1)]
        units += [player(5, 3.0, 0.6), player(6, 0.3, 0.7)._replace(where=OTHER_MAP),
                  unit("loose", MARK_LOOSE, 0.5, 0.7), unit("boss", MARK_BOSS, 0.7, 0.7)]
        for tilted in (False, True):
            canvas = self._canvas(units, tilted=tilted)
            self.pick(canvas, 1, 2, 3, 4, 5, 6, "loose", "boss", "nobody")
            self.assertEqual(sorted(key for key, _box in canvas.buff_boxes()), ["1", "2", "3", "4", "5"])

    def test_a_dead_players_is_as_strong_as_any(self):
        from PySide6.QtGui import QColor

        from gui.positions_canvas import DEAD, LOST
        for look in (DEAD, LOST):
            canvas = self._canvas([player(1, 0.5, 0.5, look=look)], tilted=True)
            self.pick(canvas, 1)
            found = pixels(self.shot(canvas), QColor(PICTURE), self.edges(self.the_box(canvas)))
            self.assertEqual(len(found), 14 * 14)


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestThePlayersOwnIcons(Icons, BuffTestCase):

    def test_they_go_while_a_buff_is_picked_and_come_back(self):
        from PySide6.QtGui import QColor
        self.use(still={f"@p{n}": solid(BLUE) for n in (1, 2, 3)})
        for tilted in (False, True):
            canvas = self.at([(0, 0), (4, 0), (80, 0)], tilted=tilted)
            canvas.set_icon_size(200)
            before = self.shot(canvas)
            self.assertTrue(canvas.icon_boxes())
            self.assertEqual(bool(canvas.stacks()), tilted)
            self.pick(canvas, 3)
            picked = self.shot(canvas)
            self.assertEqual((canvas.icon_boxes(), canvas.stacks()), ([], []))
            self.assertFalse(pixels(picked, QColor(*BLUE[:3])))
            canvas.set_buff(None)
            self.assertEqual(self.shot(canvas), before)


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestThePointer(BuffTestCase):

    def test_it_finds_the_player_under_their_icon(self):
        """After every mark, as their own icon is: pressed it may be a drag,
        and let go it selects them. In a badge the place is theirs."""
        for tilted in (False, True):
            canvas = self.at([(0, 0), (100, 0), (101, 0)], tilted=tilted)
            self.pick(canvas, 1, 2)
            clicked = []
            canvas.unit_clicked.connect(clicked.append)
            for key in ("1", "2"):
                at = self.the_box(canvas, key).center()
                self.assertEqual(canvas.unit_at(at).unit.key, key)
            at = self.the_box(canvas).center()
            mouse(canvas, "press", at)
            self.assertEqual(clicked, [])
            mouse(canvas, "release", at)
            self.assertEqual(clicked, ["1"])
            canvas.set_buff(None)
            self.assertIsNone(canvas.unit_at(at))


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestWithNoBuffPicked(CrowdTestCase):

    def test_the_picture_is_the_one_it_was(self):
        from gui import text_size
        for percent in (100, 200):
            text_size.apply(percent)
            for seed in range(6):
                for tilted in (False, True):
                    canvas = self.crowd(seed, tilted)
                    canvas.set_scene(canvas.scene()._replace(units=tuple(
                        u._replace(inside=u.key in ("2", "4", "9")) for u in canvas.scene().units)))
                    before, laid = self.shot(canvas), repr(canvas.layout())
                    self.pick(canvas, 1, 2, 5)
                    self.assertNotEqual(self.shot(canvas), before)
                    canvas.set_buff(None)
                    self.assertEqual((self.shot(canvas), canvas.buff_boxes()), (before, []))
                    self.assertEqual(repr(canvas.layout()), laid)


if __name__ == "__main__":
    unittest.main()
