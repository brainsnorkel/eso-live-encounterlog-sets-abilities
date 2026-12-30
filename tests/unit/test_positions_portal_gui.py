#!/usr/bin/env python3
"""Who is in a boss's portal, in the fight replay (issue #568), offscreen: the
pool under the marks of those inside, a player's in every state, a boss's and
an add's, in both themes and both views; the mark on it as it is without; no
pool on another unit's mark; badges that hold the players of one world; and
the words of the table, the hover and the screen reader. Read off the pixels
of a grab, at the offscreen platform's pixel ratio, 1."""

import copy
import math
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from tests.unit.test_gui import HAVE_QT
from tests.unit.test_positions_badge_gui import alike
from tests.unit.test_positions_isometric_gui import IsoTestCase, player, unit
from tests.unit.test_positions_window_gui import (
    ADD,
    DPS,
    START,
    TANK,
    PositionsTestCase,
    dps,
    foe,
    hit,
    merged,
    session,
    split_and_states,
)

IN, OUT = START + 2000, START + 4500     # the damage dealer's stay


def within(item, inside=True):
    return item._replace(inside=inside)


def in_a_portal():
    """The session (see test_positions_window_gui) with the damage dealer in
    Z'Maja's portal from IN to OUT, hitting the add there."""
    lines = [f"{t},EFFECT_CHANGED,{how},1,{t},108045,{dps('0.6000', '0.5000')},*"
             for t, how in ((IN, "GAINED"), (OUT, "FADED"))]
    lines += [hit(IN + 100 * k, dps("0.6000", "0.5000"), foe(ADD, "5000/10000", "0.5500", "0.4500"))
              for k in range(1, 5)]
    return merged(session(), lines)


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestThePool(IsoTestCase):

    def _shot(self, canvas, dark=False):
        canvas.dark = lambda: dark
        return canvas.grab().toImage()

    def _rim(self, canvas, image, item, selected=False):
        """How many of 36 places round a unit's mark, in the middle of its
        pool's rim, are the portal's colour."""
        from gui.positions_canvas import PORTAL_RIM_PX, portal_reach
        from gui.text_size import scaled_px
        reach = portal_reach(item.unit.mark, canvas.radius(), selected) - scaled_px(PORTAL_RIM_PX) / 2
        violet, found = canvas.colours()["portal"], 0
        for k in range(36):
            x = item.point.x() + reach * math.cos(k * math.pi / 18)
            y = item.point.y() + reach * math.sin(k * math.pi / 18)
            shade = image.pixelColor(math.floor(x), math.floor(y))
            found += max(abs(shade.red() - violet.red()), abs(shade.green() - violet.green()),
                         abs(shade.blue() - violet.blue())) < 60
        return found

    def test_the_units_inside_have_it_and_no_other(self):
        from gui.positions_canvas import (
            DEAD,
            LOST,
            MARK_ADD,
            MARK_BOSS,
            MARK_LOOSE,
            STALE,
        )
        units = [player(1, 0.2, 0.2), player(2, 0.4, 0.2, role="T"), player(3, 0.6, 0.2, look=STALE),
                 player(4, 0.8, 0.2, look=LOST, role="H"), player(5, 0.2, 0.7, look=DEAD),
                 unit("b", MARK_BOSS, 0.4, 0.7), unit("a", MARK_ADD, 0.6, 0.7), unit("l", MARK_LOOSE, 0.8, 0.7)]
        for dark in (False, True):
            for tilted in (False, True):
                for selected in (None, "1", "b", "a"):
                    with self.subTest(dark=dark, tilted=tilted, selected=selected):
                        inside = self._canvas([within(u) for u in units], selected=selected, tilted=tilted)
                        outside = self._canvas(units, selected=selected, tilted=tilted)
                        with_pool, without = self._shot(inside, dark), self._shot(outside, dark)
                        for item in inside.layout()[0]:
                            mine = item.unit.key == selected
                            self.assertGreaterEqual(self._rim(inside, with_pool, item, mine), 30, item.unit.key)
                            self.assertLessEqual(self._rim(outside, without, item, mine), 2, item.unit.key)

    def test_the_mark_on_it_is_the_mark_without_it(self):
        """The body with its number, to the pixel; and the ring of health."""
        from gui.positions_canvas import RING_GAP_PX, health_color
        from gui.text_size import scaled_px
        for dark in (False, True):
            one = player(12, 0.5, 0.5, health=(60, 100))
            inside, outside = self._canvas([within(one)], tilted=False), self._canvas([one], tilted=False)
            a, b = self._shot(inside, dark), self._shot(outside, dark)
            (item,), r = inside.layout()[0], inside.radius()
            cx, cy = int(item.point.x()), int(item.point.y())
            half = int(r * 0.7)
            for x in range(cx - half, cx + half + 1):
                for y in range(cy - half, cy + half + 1):
                    self.assertEqual(a.pixelColor(x, y), b.pixelColor(x, y))
            ring = a.pixelColor(math.floor(item.point.x() + r + scaled_px(RING_GAP_PX)), cy)
            self.assertTrue(alike(ring, health_color(inside.colours(), 0.6), 24), ring.name())

    def test_it_lies_under_every_other_mark(self):
        """A player outside beside one inside, nearer than its pool reaches:
        the number of the one outside is as it is with no pool there."""
        near = [player(1, 0.5, 0.5), player(2, 0.56, 0.5)]
        a = self._canvas([within(near[0]), near[1]], tilted=False)
        b = self._canvas(near, tilted=False)
        singles, piles = a.layout()
        self.assertFalse(piles)
        r, other = a.radius(), next(i for i in singles if i.unit.key == "2")
        gap = abs(other.point.x() - next(i for i in singles if i.unit.key == "1").point.x())
        from gui.positions_canvas import MARK_PLAYER, portal_reach
        self.assertLess(gap, portal_reach(MARK_PLAYER, r) + r)    # the pool reaches the body
        one, two = self._shot(a), self._shot(b)
        half = int(r * 0.7)
        cx, cy = int(other.point.x()), int(other.point.y())
        for x in range(cx - half, cx + half + 1):
            for y in range(cy - half, cy + half + 1):
                self.assertEqual(one.pixelColor(x, y), two.pixelColor(x, y))

    def test_a_badge_keeps_off_it(self):
        """The badge of two players beside one inside, whose pool their box
        would lie on if it held its place."""
        from PySide6.QtCore import QRectF

        from gui.positions_canvas import MARK_PLAYER, portal_reach
        canvas = self._canvas([player(1, 0.5, 0.5), player(2, 0.5, 0.5), within(player(3, 0.5, 0.59))],
                              tilted=False)
        (item,), (badge,) = canvas.layout()
        reach = portal_reach(MARK_PLAYER, canvas.radius())
        pool = QRectF(item.point.x() - reach, item.point.y() - reach, 2 * reach, 2 * reach)
        in_place = badge.rect.translated(badge.centre - badge.rect.center())
        self.assertTrue(in_place.intersects(pool))
        self.assertFalse(badge.rect.intersects(pool))

    def test_no_wall_is_drawn_through_it(self):
        from PySide6.QtCore import QPointF

        from gui.positions_canvas import MARK_ADD, portal_reach
        canvas = self._canvas([within(player(1, 0.3, 0.5)), within(unit("a", MARK_ADD, 0.7, 0.5))], tilted=False)
        singles, piles = canvas.layout()
        gaps = canvas.wall_gaps(singles, piles)
        for item in singles:
            reach = portal_reach(item.unit.mark, canvas.radius())
            self.assertTrue(gaps.contains(item.point + QPointF(0, reach)))
            self.assertFalse(gaps.contains(item.point + QPointF(0, reach * 2)))


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestBadges(IsoTestCase):

    def _piles(self, units, **more):
        singles, piles = self._canvas(units, **more).layout()
        return ([item.unit.number for item in singles],
                sorted([m.unit.number for m in pile.members] for pile in piles), piles)

    def test_one_holds_the_players_of_one_world(self):
        units = [within(player(n, 0.5, 0.5), n % 2 == 0) for n in range(1, 7)]
        for tilted in (False, True):
            singles, piles, rects = self._piles(units, tilted=tilted)
            self.assertEqual((singles, piles), ([], [[1, 3, 5], [2, 4, 6]]))
            self.assertFalse(rects[0].rect.intersects(rects[1].rect))

    def test_one_inside_on_one_outside_has_a_badge_alone(self):
        units = [player(1, 0.5, 0.5), within(player(2, 0.505, 0.5)), within(player(3, 0.8, 0.5))]
        singles, piles, _rects = self._piles(units, tilted=False)
        self.assertEqual((singles, piles), ([1, 3], [[2]]))
        # Both are to be seen, whichever is the selected or the ticked one
        singles, piles, _rects = self._piles(units, tilted=False, selected="2")
        self.assertEqual((sorted(singles), piles), ([1, 2, 3], []))

    def test_no_badges_line_or_dot_lies_on_a_mark(self):
        """A badge that stepped off the mark of a player of the other world
        has its line and dot under that mark, in both views: of one inside
        beside one outside, two beside one, and two outside beside one
        inside. The picture is the mark's without the others."""
        for tilted in (False, True):
            for inside, others in ((True, (2,)), (True, (2, 3)), (False, (2, 3))):
                with self.subTest(tilted=tilted, inside=inside, others=others):
                    alone = within(player(12, 0.5, 0.5), not inside)
                    more = [within(player(n, 0.503, 0.5), inside) for n in others]
                    canvas, bare = (self._canvas(units, tilted=tilted) for units in ([alone, *more], [alone]))
                    singles, (badge,) = canvas.layout()
                    (item,) = singles
                    self.assertEqual(item.unit.number, 12)
                    self.assertFalse(badge.rect.contains(badge.centre))
                    one, two = canvas.grab().toImage(), bare.grab().toImage()
                    half = int(canvas.radius() * 0.6)
                    cx, cy = int(item.point.x()), int(item.point.y())
                    for x in range(cx - half, cx + half + 1):
                        for y in range(cy - half, cy + half + 1):
                            self.assertEqual(one.pixelColor(x, y), two.pixelColor(x, y), (x - cx, y - cy))

    def test_theirs_has_the_portals_outline(self):
        for dark in (False, True):
            for inside in (False, True):
                canvas = self._canvas([within(player(n, 0.5, 0.5), inside) for n in (1, 2, 3)], tilted=False)
                canvas.dark = lambda dark=dark: dark
                image, colours = canvas.grab().toImage(), canvas.colours()
                (pile,) = canvas.layout()[1]
                x, y = int(pile.rect.center().x()), int(pile.rect.top())
                self.assertEqual(image.pixelColor(x, y).name() == colours["portal"].name(), inside)
                # Its ground is the surface's, which its numbers are read on
                self.assertEqual(image.pixelColor(x, y + 3).name(), colours["base"].name())


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestTheWords(PositionsTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        root = cls.root / "portal"
        root.mkdir()
        cls.log, cls.path, cls.fights, cls.states = split_and_states(root, in_a_portal())
        cls.entry = cls.fights[0]

    def test_the_moment_has_who_is_inside(self):
        """The player for their stay; the add they alone hit, all along."""
        for t, inside in ((IN - 100, {ADD}), (IN + 1000, {DPS, ADD}), (OUT, {ADD})):
            window = self._window(t=t, unit=None)
            self.assertEqual({u.unit_key for u in window.scene().units if u.inside}, inside, t)

    def test_the_table_the_hover_and_the_screen_reader_say_so(self):
        from gui.positions_window import STATE_COL, cell_text
        window = self._window(t=IN + 500, unit=None)
        rows = {u.key: cell_text(u, STATE_COL) for u in window.model.units()}
        self.assertEqual(rows[DPS], "in the portal")
        self.assertNotIn("portal", rows[TANK])
        self.assertIn(" · in the portal", window.canvas.hover_words(self._unit(window, DPS)))
        self.assertNotIn("portal", window.canvas.hover_words(self._unit(window, TANK)))
        for reader in (window.canvas, window.table):
            self.assertIn("3 alive, 1 in the portal.", reader.accessibleDescription())
        window._go_to(OUT)
        self.assertEqual(cell_text(self._unit(window, DPS), STATE_COL), "alive")
        self.assertNotIn("portal", window.canvas.accessibleDescription())

    def test_what_wins_over_it_in_the_state(self):
        from gui.positions_canvas import DEAD, LEFT, LOST, OFF_MAP, STALE
        from gui.positions_window import state_text
        one = self._unit(self._window(t=IN + 500, unit=None), DPS)
        self.assertEqual(state_text(one._replace(look=STALE, age=3200)), "in the portal, last seen 3 s ago")
        self.assertEqual(state_text(one._replace(look=LOST, age=12_000)), "in the portal, last seen 12 s ago")
        self.assertEqual(state_text(one._replace(look=DEAD)), "dead")
        self.assertEqual(state_text(one._replace(look=DEAD, death=(1, "Pierce", ""))), "Dead: Pierce")
        self.assertEqual(state_text(one._replace(where=OFF_MAP)), "not on this map")
        self.assertEqual(state_text(one._replace(where=LEFT)), "left")

    def test_the_state_column_has_room_for_it_from_the_start(self):
        from PySide6.QtGui import QFontMetrics

        from gui.positions_window import PORTAL_MOST, STATE_COL
        window = self._window(t=IN - 500, unit=None)
        width = window.table.columnWidth(STATE_COL)
        self.assertGreaterEqual(width, QFontMetrics(window.table.font()).horizontalAdvance(PORTAL_MOST))
        window._go_to(IN + 500)
        self.assertEqual(window.table.columnWidth(STATE_COL), width)

    def test_the_state_column_widens_when_a_read_brings_a_portal(self):
        """The same rows and causes of death, and a portal among the lines
        now read."""
        from fight_reread import RereadEvent
        from gui.positions_window import STATE_COL
        window, before = self._window(load=False), copy.copy(self.states)
        before.portal = {}
        window.reread_done(RereadEvent("loaded", self.entry.locator, before))
        width = window.table.columnWidth(STATE_COL)
        window.reread_done(RereadEvent("loaded", self.entry.locator, self.states))
        self.assertGreater(window.table.columnWidth(STATE_COL), width)


if __name__ == "__main__":
    unittest.main()
