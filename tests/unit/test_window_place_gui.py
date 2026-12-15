#!/usr/bin/env python3
"""gui.window_place, offscreen: the fight replay and the player window come
up on a screen that is there, whatever became of the monitor they were
last on, and stay where they are wherever the reader can see them.

The several-monitor cases run in a process of their own: Qt's offscreen
platform takes its screens from a file, read once as the app starts."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT
from tests.unit.test_player_window_gui import PlayerWindowTestCase, _damage_entry

SRC = Path(__file__).resolve().parents[2] / "src"

# The main screen, one to its left and higher, and one above it
SCREENS = [("main", 0, 0, 1920, 1080), ("left", -2560, -200, 2560, 1440),
           ("upper", 0, -1080, 1920, 1080)]

# Each case: the main window's place, the dialog's before, its size
CASES = {
    "kept on the left": ((100, 100), (-2000, -100), (900, 600)),
    "kept on the upper": ((100, 100), (100, -900), (900, 600)),
    "kept across two": ((100, 100), (-450, 10), (900, 600)),
    "lost, main window left": ((-2400, 0), (9000, 0), (900, 600)),
    "lost, main window upper": ((100, -1000), (9000, 0), (900, 600)),
    "lost and too big": ((-2400, 0), (9000, 0), (5000, 4000)),
}

CHILD = """
import json, sys
from PySide6.QtWidgets import QApplication, QDialog, QMainWindow
from gui.window_place import bring_into_reach
app = QApplication([])
main = QMainWindow()
main.resize(300, 200)
found = {}
for name, (at, place, size) in json.loads(sys.argv[1]).items():
    main.move(*at)
    main.show()
    app.processEvents()
    dialog = QDialog(main)
    dialog.resize(*size)
    dialog.move(*place)
    dialog.show()
    app.processEvents()  # the frame's size is known from here on
    bring_into_reach(dialog)
    app.processEvents()
    found[name] = dialog.frameGeometry().getRect()
    dialog.hide()
print(json.dumps(found))
"""


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestInReach(unittest.TestCase):
    """Whether a window can be seen and taken hold of on any screen."""

    def _in_reach(self, x, y, width=900, height=800, screens=((0, 0, 1800, 1081),)):
        from PySide6.QtCore import QRect

        from gui.window_place import in_reach
        return in_reach(QRect(x, y, width, height), [QRect(*area) for area in screens])

    def test_the_place_seen_on_the_day(self):
        """The fight replay on a monitor that a remote session lacks."""
        self.assertFalse(self._in_reach(3926, 414, 1826, 816))
        self.assertTrue(self._in_reach(3926, 414, 1826, 816,
                                       screens=((0, 0, 2560, 1400), (2560, 0, 3840, 2100))))

    def test_partly_off_is_the_readers_choice(self):
        self.assertTrue(self._in_reach(1300, 100))
        self.assertTrue(self._in_reach(-400, 100))
        self.assertTrue(self._in_reach(100, 600))

    def test_a_corner_left_by_a_smaller_screen_is_not_in_reach(self):
        """2560 x 1440 become 1800 x 1130: 100 px of title bar are left."""
        self.assertFalse(self._in_reach(1700, 1000, 1826, 816))
        self.assertFalse(self._in_reach(1400, 100))
        self.assertFalse(self._in_reach(-500, 100))
        self.assertFalse(self._in_reach(100, 800))

    def test_a_lost_title_bar_is_not_in_reach(self):
        self.assertFalse(self._in_reach(100, -100))

    def test_two_screens_parts_count_together(self):
        screens = ((0, 0, 1800, 1081), (-1800, 0, 1800, 1081))
        self.assertTrue(self._in_reach(-450, 500, screens=screens))
        self.assertTrue(self._in_reach(-1700, 100, screens=screens))

    def test_a_window_already_up_needs_only_its_title_bar(self):
        """The player window parked mostly off the right edge, beside the
        fight list."""
        from PySide6.QtCore import QRect

        from gui.window_place import in_reach
        screen = [QRect(0, 0, 1800, 1081)]
        self.assertFalse(in_reach(QRect(1360, 100, 900, 800), screen))
        self.assertTrue(in_reach(QRect(1360, 100, 900, 800), screen, half=False))
        self.assertFalse(in_reach(QRect(1790, 100, 900, 800), screen, half=False))

    def test_no_screen_at_all(self):
        self.assertFalse(self._in_reach(0, 0, screens=()))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestSeveralScreens(unittest.TestCase):

    def test_kept_on_any_screen_and_lost_to_the_main_windows(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "screens.json").write_text(json.dumps({"screens": [
                {"name": name, "x": x, "y": y, "width": width, "height": height,
                 "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}
                for name, x, y, width, height in SCREENS]}), encoding="utf-8")
            # A bare file name: a Windows path's colon ends the option
            run = subprocess.run(
                [sys.executable, "-c", CHILD, json.dumps(CASES)], cwd=folder, check=False,
                env=dict(os.environ, QT_QPA_PLATFORM="offscreen:configfile=screens.json",
                         PYTHONPATH=str(SRC)),
                capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        found = json.loads(run.stdout.strip().splitlines()[-1])
        areas = {name: (x, y, width, height) for name, x, y, width, height in SCREENS}
        for name, (_at, place, size) in CASES.items():
            with self.subTest(name):
                x, y, width, height = found[name]
                if name.startswith("kept"):
                    # The place asked for, less the frame's few pixels
                    self.assertLess(abs(x - place[0]) + abs(y - place[1]), 60)
                    self.assertGreaterEqual(width, size[0])
                    continue
                left, top, wide, high = areas["upper" if "upper" in name else "left"]
                self.assertGreaterEqual(x, left)
                self.assertGreaterEqual(y, top)
                # This platform shifts a window moved while shown by its 2 px
                # frame, on the event loop's next turn
                self.assertLessEqual(x + width, left + wide + 2)
                self.assertLessEqual(y + height, top + high + 2)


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
        # Minimised: a link puts it back up
        window.showMinimized()
        reopen()
        self.assertFalse(window.isMinimized())
        self._on_screen(window)

    def _check_parked(self, window, reopen):
        """Up and mostly off the right edge: a link leaves it there; closed
        there, the next link brings it back."""
        reopen()
        area = window.parentWidget().screen().availableGeometry()
        window.move(area.right() - 200, 30)
        before = window.geometry()
        reopen()
        self.assertEqual(window.geometry(), before)
        window.hide()
        reopen()
        self._on_screen(window)

    def test_a_parked_window_stays_while_up(self):
        self._check_parked(*self._fight_replay())
        self._check_parked(*self._player())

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

    def test_a_minimum_size_larger_than_the_screen_keeps_the_title_bar_on_it(self):
        from PySide6.QtWidgets import QDialog, QWidget

        from gui.window_place import bring_into_reach
        parent = QWidget()
        self.windows.append(parent)
        parent.show()
        dialog = QDialog(parent)
        area = parent.screen().availableGeometry()
        dialog.setMinimumSize(area.width() + 300, area.height() + 300)
        dialog.move(9000, 0)
        dialog.show()
        bring_into_reach(dialog)
        frame = dialog.frameGeometry()
        self.assertEqual((frame.x(), frame.y()), (area.x(), area.y()))

    def test_the_screen_without_its_taskbar(self):
        """The area a window is fitted into is the screen's available one."""
        from PySide6.QtCore import QRect

        from gui import window_place
        screen = mock.Mock()
        screen.availableGeometry.return_value = QRect(0, 0, 1000, 700)
        window = mock.Mock()
        window.isMinimized.return_value = window.isMaximized.return_value = False
        window.frameGeometry.return_value = QRect(9000, 0, 404, 404)
        window.geometry.return_value = QRect(9002, 2, 400, 400)
        window.parentWidget.return_value.screen.return_value = screen
        with mock.patch.object(window_place.QGuiApplication, "screens", return_value=[screen]):
            window.width.return_value = window.height.return_value = 400
            window_place.bring_into_reach(window)
        window.move.assert_called_once_with(298, 148)
        screen.geometry.assert_not_called()

    def test_a_lost_maximised_window_keeps_its_own_size(self):
        from PySide6.QtWidgets import QApplication, QDialog, QWidget

        from gui.window_place import bring_into_reach
        parent = QWidget()
        self.windows.append(parent)
        parent.show()
        dialog = QDialog(parent)
        dialog.setGeometry(50, 50, 500, 300)
        dialog.show()
        own = dialog.size()
        dialog.showMaximized()
        QApplication.processEvents()  # geometry() is the maximised one from here
        self.assertNotEqual(dialog.size(), own)
        self.assertTrue(dialog.isMaximized())
        # A move would end the maximised state on this platform, which also
        # puts the window's own size back by itself on the next turn: the
        # size asked for is what shows the fix (on Windows, the window's)
        asked = []
        resize = dialog.resize
        with mock.patch("gui.window_place.in_reach", return_value=False), \
                mock.patch.object(dialog, "resize",
                                  side_effect=lambda *a: (asked.append(a), resize(*a))):
            bring_into_reach(dialog)
        self.assertEqual(asked, [(own.width(), own.height())])
        QApplication.processEvents()
        self.assertFalse(dialog.isMaximized())
        self.assertEqual(dialog.size(), own)
        self._on_screen(dialog)


if __name__ == "__main__":
    unittest.main()
