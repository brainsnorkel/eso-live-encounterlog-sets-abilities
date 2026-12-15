#!/usr/bin/env python3
"""The Fight replay window's instance strip (#452, step 4), offscreen: the
segments' rule, what the strip shows, and the window's use of it."""

import copy
import itertools
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT, _ensure_app

_app = None


class TestSegments(unittest.TestCase):
    """The rule: instance_strip.segments."""

    def _segments(self, *args):
        try:
            from gui.instance_strip import segments
        except ImportError:
            self.skipTest("PySide6 not installed")
        return segments(*args)

    def test_by_length_with_a_least_width_and_gaps(self):
        # 104 px less the 4 px gap is 100: each fight's least 2 px, and the
        # 96 left shared 1 to 3
        spans = self._segments([1000, 3000], 104, 2, 4)
        self.assertEqual(spans, [(0.0, 26.0), (30.0, 104.0)])

    def test_a_short_fight_keeps_its_least_width(self):
        spans = self._segments([3000, 7_200_000], 400, 3, 1)
        self.assertGreaterEqual(spans[0][1] - spans[0][0], 3)
        self.assertAlmostEqual(spans[-1][1], 400)

    def test_more_fights_than_fit_end_at_the_edge(self):
        # An Infinite Archive run: 300 fights at 3 px and 1 px gaps want
        # 1,199 px of 400; all shrunk alike, in order, none past the edge
        spans = self._segments([1000] * 299 + [60_000], 400, 3, 1)
        self.assertEqual(len(spans), 300)
        self.assertAlmostEqual(spans[-1][1], 400)
        for (left, right), (after, _end) in itertools.pairwise(spans):
            self.assertLessEqual(left, right)
            self.assertLessEqual(right, after)

    def test_no_fights_and_no_lengths(self):
        self.assertEqual(self._segments([], 100, 3, 1), [])
        spans = self._segments([0, 0], 101, 3, 1)
        self.assertEqual([round(right - left, 3) for left, right in spans], [50.0, 50.0])


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheStrip(unittest.TestCase):

    def setUp(self):
        global _app
        _app = _ensure_app()

    def _strip(self, fights, current=0):
        from gui.instance_strip import InstanceStrip, StripFight
        strip = InstanceStrip()
        self.addCleanup(strip.deleteLater)
        strip.resize(420, 12)
        strip.set_fights([StripFight(*fight) for fight in fights], current)
        return strip

    def test_hidden_with_one_fight_and_described(self):
        strip = self._strip([("Boss · Kill", 60_000, True, True)])
        self.assertTrue(strip.isHidden())
        strip = self._strip([("Trash · Kill", 20_000, True, False),
                             ("Boss · Kill", 60_000, True, True)], current=1)
        self.assertFalse(strip.isHidden())
        self.assertEqual(strip.accessibleName(), "Instance")
        self.assertEqual(strip.accessibleDescription(), "Fight 2 of 2: Boss · Kill")
        from PySide6.QtCore import Qt
        self.assertEqual(strip.focusPolicy(), Qt.NoFocus)

    def test_a_click_names_the_fight_and_how_far_in(self):
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        strip = self._strip([("Trash · Kill", 20_000, True, False),
                             ("Old · Kill", 20_000, False, False),
                             ("Boss · Kill", 60_000, True, True)])
        picked = []
        strip.picked.connect(lambda index, share: picked.append((index, round(share, 2))))
        rects = strip.rects()
        self.assertEqual(len(rects), 3)
        for x in (rects[2].left() + rects[2].width() / 4, rects[1].center().x()):
            event = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(x, 5), QPointF(x, 5),
                                Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
            strip.mousePressEvent(event)
        self.assertEqual(picked, [(2, 0.25)])  # a fight with no replay is not picked
        self.assertGreater(rects[2].width(), rects[0].width())

    def test_it_paints(self):
        strip = self._strip([("Trash · Kill", 20_000, True, False),
                             ("Old · Kill", 20_000, False, False),
                             ("Boss · Kill", 60_000, True, True)])
        strip.set_moment(0.5)
        self.assertFalse(strip.grab().isNull())


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheWindowsStrip(unittest.TestCase):
    """The window's side: set_instance, the moment, a click."""

    @classmethod
    def setUpClass(cls):
        from tests.unit.test_positions_window_gui import PositionsTestCase
        cls.base = PositionsTestCase
        PositionsTestCase.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        global _app
        _app = _ensure_app()

    def _window(self, **kwargs):
        return self.base._window(self, **kwargs)

    def test_the_window_shows_its_instance_and_a_click_asks_for_that_point(self):
        from tests.unit.test_positions_window_gui import DEATH, START
        window = self._window()
        other = copy.copy(self.entry)
        trash = copy.copy(self.entry)
        trash.locator = None
        window.set_instance([(trash, "Trash", 20_000, False, False),
                             (window.entry, "Test Boss", 12_000, True, True),
                             (other, "Test Boss again", 12_000, True, True)])
        strip = window.instance_strip
        self.assertFalse(strip.isHidden())
        self.assertEqual(strip.current(), 1)
        locator = window.entry.locator
        span = locator.end_ms - locator.start_ms
        self.assertAlmostEqual(strip._share, (DEATH - START) / span)
        asked = []
        window.instance_moment_requested.connect(lambda fight, ms: asked.append((fight, ms)))
        strip.picked.emit(2, 0.5)
        self.assertEqual(asked, [(other, round(span / 2))])
        strip.picked.emit(1, 0.25)
        self.assertEqual(window.moment(), START + round(span / 4))
        strip.picked.emit(0, 0.5)  # no locator: nothing
        self.assertEqual(len(asked), 1)
        window.set_instance([])
        self.assertTrue(strip.isHidden())

    def test_a_hidden_window_lets_its_instance_go(self):
        window = self._window()
        window.set_instance([(copy.copy(self.entry), "A", 1000, True, False),
                             (window.entry, "B", 1000, True, True)])
        hidden = []
        window.hidden.connect(lambda: hidden.append(True))
        window.hide()
        self.assertEqual(window._instance, [])
        self.assertEqual(hidden, [True])  # the main window lets a read ahead go


if __name__ == "__main__":
    unittest.main()
