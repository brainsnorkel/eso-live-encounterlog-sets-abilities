#!/usr/bin/env python3
"""A switch between light and dark with the app open (issue #609), offscreen:
every page is drawn again in the new theme's text colour. Qt tells the main
window of a new palette before its pages and the other windows have it, so a
page drawn at that moment had the old text colour: after a switch to light the
players' names on the Healing page were white on white."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

_app = None
# Text colours that no theme table of the app has, so one found on a page can
# only be the palette's
TEXT = {False: "#010203", True: "#f1f2f3"}


def _ensure_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _palette(dark):
    """A light or a dark palette, set by hand: offscreen ignores the colour
    scheme (tests/unit/test_positions_wiring_gui.py)."""
    from PySide6.QtGui import QColor, QPalette
    palette = QPalette()
    window, base = ("#1e1e1e", "#2d2d2d") if dark else ("#f3f3f3", "#ffffff")
    for role, value in ((QPalette.Window, window), (QPalette.Base, base), (QPalette.Button, base),
                        (QPalette.WindowText, TEXT[dark]), (QPalette.Text, TEXT[dark]),
                        (QPalette.ButtonText, TEXT[dark])):
        palette.setColor(role, QColor(value))
    return palette


def _entry():
    """A fight with something on every page: healing, and a death."""
    from tests.unit.test_death_recap_gui import _entry_with_deaths
    from tests.unit.test_role_icons import _healed
    entry = _healed()
    entry.death_recaps = [dict(recap, unit_id="2", name="@templar")
                          for recap in _entry_with_deaths().death_recaps[:1]]
    return entry


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestAThemeSwitch(unittest.TestCase):

    def setUp(self):
        from app_config import AppConfig
        from gui.main_window import MainWindow
        _ensure_app()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(_app.setPalette, _app.palette())
        _app.setPalette(_palette(False))
        config = AppConfig(path=Path(tmp.name) / "config.json")
        config.set("log_path", str(Path(tmp.name) / "Encounter.log"))
        config.set("update.check_enabled", False)
        self.win = MainWindow(config)
        self.addCleanup(self.win.close)
        self.win.worker_thread.quit()
        self.win.worker_thread.wait(3000)
        self.win.show()
        _app.processEvents()  # the worker's startup signals, before the fight
        self.win._on_fight_completed(_entry())

    def _switch(self, dark):
        _app.setPalette(_palette(dark))
        for _ in range(4):
            _app.processEvents()
        self.assertEqual(self.win._dark, dark)

    def _assert_follows(self, html):
        """What *html* gives as a page has the text colour of the theme in
        force alone, through a switch and back."""
        for dark in (True, False):
            self._switch(dark)
            self.assertIn(TEXT[dark], html())
            self.assertNotIn(TEXT[not dark], html())

    def test_the_tab_on_screen(self):
        win = self.win
        for view in (win.fight_view, win.deaths_view, win.healing_view, win.instance_view):
            with self.subTest(tab=win.fight_tabs.tabText(win.fight_tabs.indexOf(view))):
                win.fight_tabs.setCurrentIndex(max(0, win.fight_tabs.indexOf(view)))
                self._assert_follows(view.toHtml)

    def test_the_player_window(self):
        """A window of its own, which Qt tells after the main window."""
        from gui.player_window import DAMAGE_TAB
        self.win._show_damage(str(self.win.history_list.current_entry().players[0]["unit_id"]))
        self._assert_follows(self.win._player_window.view(DAMAGE_TAB).toHtml)

    def test_the_groups_line_in_the_graphs_legend(self):
        """The one stroke that is drawn in the text's colour."""
        self.win.graph_action.trigger()
        legend = self.win.dps_panel.legend
        for dark in (True, False):
            self._switch(dark)
            stroke = legend.item(0).icon().pixmap(28, 12).toImage()
            colours = {stroke.pixelColor(x, stroke.height() // 2).name() for x in range(stroke.width())
                       if stroke.pixelColor(x, stroke.height() // 2).alpha() == 255}
            self.assertEqual(colours, {TEXT[dark]})

    def test_a_switch_draws_the_fight_once(self):
        """Qt tells the window several times over; one of them redraws."""
        with mock.patch.object(self.win, "_redraw_fight", wraps=self.win._redraw_fight) as redraw:
            self._switch(True)
            self.assertEqual(redraw.call_count, 1)
            _app.setPalette(_palette(False))
            _app.setPalette(_palette(True))  # and back, before the event loop turns
            for _ in range(4):
                _app.processEvents()
            self.assertEqual(redraw.call_count, 1)
        self.assertIn(TEXT[True], self.win.fight_view.toHtml())


if __name__ == "__main__":
    unittest.main()
