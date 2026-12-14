#!/usr/bin/env python3
"""gui.window_place, offscreen: the fight replay and the player window come
up on a screen that is there, whatever became of the monitor they were
last on, and stay where they are wherever the reader can reach them."""

import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT
from tests.unit.test_player_window_gui import PlayerWindowTestCase, _damage_entry


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestReachable(unittest.TestCase):
    """Whether a frame's title bar can be taken hold of on any screen."""

    def _reachable(self, x, y, width=900, height=800, screens=((0, 0, 1800, 1081),)):
        from PySide6.QtCore import QRect

        from gui.window_place import reachable
        return reachable(QRect(x, y, width, height), [QRect(*area) for area in screens])

    def test_the_place_seen_on_the_day(self):
        """The fight replay on a monitor that a remote session lacks."""
        self.assertFalse(self._reachable(3926, 414, 1826, 816))
        self.assertTrue(self._reachable(3926, 414, 1826, 816,
                                        screens=((0, 0, 2560, 1400), (2560, 0, 3840, 2100))))

    def test_partly_off_is_the_readers_choice(self):
        self.assertTrue(self._reachable(1600, 100))
        self.assertTrue(self._reachable(-700, 100))
        self.assertTrue(self._reachable(100, 900))

    def test_a_sliver_or_a_lost_title_bar_is_not_reachable(self):
        self.assertFalse(self._reachable(1790, 100))
        self.assertFalse(self._reachable(-890, 100))
        self.assertFalse(self._reachable(100, -400))
        self.assertFalse(self._reachable(100, 1200))

    def test_no_screen_at_all(self):
        self.assertFalse(self._reachable(0, 0, screens=()))


class TestOpenedAfterAMonitorWent(PlayerWindowTestCase):

    def _on_screen(self, window):
        area = window.parentWidget().screen().availableGeometry()
        self.assertTrue(area.contains(window.frameGeometry()),
                        f"{window.frameGeometry()} is not in {area}")

    def _fight_replay(self):
        win = self._window(_damage_entry(), show=True)
        window = win._positions()
        entry = SimpleNamespace(locator=None)
        return window, lambda: window.open(entry, 0, None, False)

    def _player(self):
        win = self._window(_damage_entry(), show=True)
        unit = win._fights[0].players[0]["unit_id"]
        win._open_player(unit, "build")
        return win._player_window, lambda: win._open_player(unit, "build")

    def _check(self, window, reopen):
        reopen()
        # Hidden, its monitor goes; then a link again
        window.hide()
        window.move(9000, 400)
        reopen()
        self.assertTrue(window.isVisible())
        self._on_screen(window)
        # Still up, its monitor goes; then a link
        window.move(9000, 400)
        reopen()
        self._on_screen(window)
        # Larger than the screen that is left
        window.resize(5000, 4000)
        window.move(9000, 400)
        reopen()
        self._on_screen(window)

    def _check_kept(self, window, reopen):
        reopen()
        window.hide()
        window.move(40, 30)
        before = window.geometry()
        reopen()
        self.assertEqual(window.geometry(), before)

    def test_the_fight_replay(self):
        self._check(*self._fight_replay())

    def test_the_player_window(self):
        self._check(*self._player())

    def test_a_place_in_reach_is_kept(self):
        self._check_kept(*self._fight_replay())
        self._check_kept(*self._player())


if __name__ == "__main__":
    unittest.main()
