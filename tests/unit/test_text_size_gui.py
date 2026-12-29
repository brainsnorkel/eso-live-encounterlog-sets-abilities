#!/usr/bin/env python3
"""The app-wide text size (issue #77, gui.text_size), offscreen: the steps
and their limits, Ctrl+=, Ctrl++, Ctrl+- and Ctrl+0 from the main window
and from a pop-up, the saved setting read at the next start, Settings'
slider, a Ctrl+wheel zoom giving way to the setting, and what is drawn in
pixels growing with it (icons in the pages, the strip's rows and label
column, the graph's legend) while 100% draws exactly what it did."""

import json
import re
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

_app = None


def _ensure_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _slot(n):
    return {"id": str(n), "name": f"Skill {n}", "icon": "ability_1handed_001"}  # bundled


def _entry():
    from fight_history import FightHistoryEntry
    entry = FightHistoryEntry()
    entry.boss_name = "Sharpfang"
    entry.zone_name = "Moonlit Cove"
    entry.timestamp = "2026-10-28 20:00:00"
    entry.duration_s = 100.0
    entry.dps_time_s = 92.0
    entry.group_dps = 3000.0
    entry.players = [{
        "role": "D", "name": "@me", "character": "My Char", "is_local": True,
        "class_abbr": "NB", "class_name": "Nightblade", "dps": 1000.0, "boss_dps": 0.0,
        "dmg_pct": 100.0, "boss_pct": 0.0, "h": 20000, "m": 30000, "s": 15000,
        "unit_id": "1", "sets": [], "all_sets": [], "skill_lines": [], "class_lines": [],
        "front_bar": [f"Skill {n}" for n in range(1, 7)],
        "back_bar": [f"Skill {n}" for n in range(1, 7)],
        "front_bar_slots": [_slot(n) for n in range(1, 7)],
        "back_bar_slots": [_slot(n) for n in range(1, 7)]}]
    entry.tracked = [{"name": "Major Force", "kind": "uptime", "scope": "group", "text": "Major Force:10%",
                      "uptime_pct": 10.0, "shown": True, "intervals": [
                          {"start_ms": 10_000, "end_ms": 20_000, "source": "@me", "target": "@me"}]}]
    return entry


class TestSteps(unittest.TestCase):
    """The arithmetic, without a window."""

    def tearDown(self):
        from gui import text_size
        text_size._pct = text_size.DEFAULT_PCT

    def test_clamp(self):
        from gui.text_size import clamp
        self.assertEqual([clamp(v) for v in (50, 80, 125.4, 200, 300, None, "x", "150")],
                         [80, 80, 125, 200, 200, 100, 100, 150])

    def test_step_stops_at_the_ends_and_zero_resets(self):
        from gui.text_size import step
        self.assertEqual(step(100, 1), 110)
        self.assertEqual(step(100, -1), 90)
        self.assertEqual(step(200, 1), 200)
        self.assertEqual(step(80, -1), 80)
        self.assertEqual(step(170, 0), 100)

    def test_pixels_grow_above_100_and_never_shrink(self):
        from gui import text_size
        for pct, expected in ((100, 22), (80, 22), (150, 33), (200, 44)):
            text_size._pct = pct
            self.assertEqual(text_size.scaled_px(22), expected, pct)

    def test_a_block_at_100(self):
        """Within at_default() sizes are those of 100%; the size in force is
        back after it, and after an error in it."""
        from gui import text_size
        text_size._pct = 150
        with text_size.at_default():
            self.assertEqual((text_size.percent(), text_size.scaled_px(22)), (100, 22))
        self.assertEqual(text_size.percent(), 150)
        with self.assertRaises(ValueError), text_size.at_default():
            raise ValueError
        self.assertEqual(text_size.percent(), 150)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TextSizeTestCase(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.windows = []

    def tearDown(self):
        from gui import text_size
        for win in self.windows:
            win.close()
        # The application font is shared by every test after this one
        text_size.apply(text_size.DEFAULT_PCT)
        self.tmp.cleanup()

    def _window(self, pct=None, show=True):
        from PySide6.QtTest import QTest

        from app_config import AppConfig
        from gui.main_window import MainWindow
        config = AppConfig(path=self.root / "config.json")
        config.set("log_path", str(self.root / "Encounter.log"))
        config.set("update.check_enabled", False)
        if pct is not None:
            config.set("display.text_scale", pct)
        config.save()
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        self.windows.append(win)
        if show:
            win.show()
            win.activateWindow()
            self.assertTrue(QTest.qWaitForWindowActive(win, 2000))
        win._on_fight_completed(_entry())
        win.history_list.select_fight(0)
        return win

    def _press(self, target, key_text):
        from PySide6.QtGui import QKeySequence
        from PySide6.QtTest import QTest
        combo = QKeySequence(key_text)[0]
        QTest.keyClick(target, combo.key(), combo.keyboardModifiers())
        _app.processEvents()

    def _saved(self):
        return json.loads((self.root / "config.json").read_text())["display"]["text_scale"]

    def _base_pt(self):
        from gui import text_size
        return text_size._base_font.pointSizeF()


class TestShortcuts(TextSizeTestCase):

    def test_starts_at_100_with_the_system_font(self):
        win = self._window()
        self.assertAlmostEqual(QApplication.font().pointSizeF(), self._base_pt())
        self.assertAlmostEqual(win.fight_view.font().pointSizeF(), self._base_pt())

    def test_ctrl_equals_and_ctrl_plus_go_up_and_are_saved(self):
        win = self._window()
        self._press(win.history_list, "Ctrl+=")
        self.assertEqual(self._saved(), 110)
        self._press(win.history_list, "Ctrl++")
        self.assertEqual(self._saved(), 120)
        self.assertAlmostEqual(win.fight_view.font().pointSizeF(), self._base_pt() * 1.2)
        self.assertIn("Text size 120%", win.statusBar().currentMessage())

    def test_ctrl_minus_and_ctrl_zero(self):
        win = self._window(130)
        self._press(win.history_list, "Ctrl+-")
        self.assertEqual(self._saved(), 120)
        self._press(win.history_list, "Ctrl+0")
        self.assertEqual(self._saved(), 100)
        self.assertAlmostEqual(QApplication.font().pointSizeF(), self._base_pt())

    def test_it_stops_at_200_and_80(self):
        win = self._window()
        for _ in range(15):
            self._press(win.history_list, "Ctrl+=")
        self.assertEqual(self._saved(), 200)
        for _ in range(15):
            self._press(win.history_list, "Ctrl+-")
        self.assertEqual(self._saved(), 80)

    def test_up_and_back_returns_to_the_same_size(self):
        win = self._window()
        before = win.fight_view.toHtml()
        for _ in range(7):
            self._press(win.history_list, "Ctrl+=")
        self.assertNotEqual(win.fight_view.toHtml(), before)
        for _ in range(7):
            self._press(win.history_list, "Ctrl+-")
        self.assertAlmostEqual(QApplication.font().pointSizeF(), self._base_pt())
        self.assertEqual(win.fight_view.toHtml(), before)

    def test_the_saved_size_is_used_at_the_next_start(self):
        win = self._window(150)
        self.assertAlmostEqual(QApplication.font().pointSizeF(), self._base_pt() * 1.5)
        self.assertAlmostEqual(win.history_list.font().pointSizeF(), self._base_pt() * 1.5)

    def test_the_keys_work_from_a_popup_window(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtTest import QTest
        win = self._window()
        win.fight_view.anchorClicked.emit(QUrl("esolog:build/1"))
        from gui.player_window import BUILD_TAB
        build = win._player_window
        build.activateWindow()
        self.assertTrue(QTest.qWaitForWindowActive(build, 2000))
        html = build.view(BUILD_TAB).toHtml()
        self._press(build, "Ctrl+=")
        self.assertEqual(self._saved(), 110)
        self.assertAlmostEqual(build.view(BUILD_TAB).font().pointSizeF(), self._base_pt() * 1.1)
        self.assertNotEqual(build.view(BUILD_TAB).toHtml(), html)  # re-rendered at the new size

    def test_a_wheel_zoom_gives_way_to_the_setting(self):
        win = self._window()
        win.fight_view.zoomIn(4)
        self.assertGreater(win.fight_view.font().pointSizeF(), self._base_pt())
        self._press(win.history_list, "Ctrl+0")
        self.assertAlmostEqual(win.fight_view.font().pointSizeF(), self._base_pt())
        self._press(win.history_list, "Ctrl+=")
        self.assertAlmostEqual(win.fight_view.font().pointSizeF(), self._base_pt() * 1.1)

    def test_a_wheel_zoom_in_an_open_window_gives_way_too(self):
        """The pages of the windows open beside the main one take the
        setting as the pane does: their views are in the list it goes
        through (MainWindow._windows, issue #196)."""
        from PySide6.QtCore import QUrl
        win = self._window()
        win.fight_view.anchorClicked.emit(QUrl("esolog:build/1"))
        from gui.player_window import BUILD_TAB
        view = win._player_window.view(BUILD_TAB)
        view.zoomIn(4)
        self.assertGreater(view.font().pointSizeF(), self._base_pt())
        self._press(win.history_list, "Ctrl+=")
        self.assertAlmostEqual(view.font().pointSizeF(), self._base_pt() * 1.1)


def _widths(page: str, family: str) -> set:
    """The widths of the page's icons whose names begin with *family*."""
    return set(re.findall(r'<img src="icon:' + family + r'[^"]*"[^>]*width="(\d+)"', page))


class TestPixels(TextSizeTestCase):

    def test_icons_in_the_pane_grow(self):
        win = self._window()
        self.assertEqual(_widths(win.fight_view.toHtml(), 'ability_'), {'22'})
        before = _widths(win.fight_view.toHtml(), 'class_')
        win.set_text_size(150)
        self.assertEqual(_widths(win.fight_view.toHtml(), 'ability_'), {'33'})
        # The class icon (gui.class_icons) follows the line's height
        after = _widths(win.fight_view.toHtml(), 'class_')
        self.assertTrue(before and after)
        self.assertGreater(int(max(after)), int(max(before)))

    def test_icons_never_shrink(self):
        win = self._window()
        win.set_text_size(80)
        self.assertIn('width="22"', win.fight_view.toHtml())

    def test_the_strip_grows_with_the_text(self):
        from gui.timeline_strip import LABEL_WIDTH, ROW_HEIGHT, SCOPE_WIDTH, SUM_ROW_HEIGHT
        win = self._window()
        strip = win.timeline_strip
        self.assertEqual(strip._row_rect(0).height(), ROW_HEIGHT)
        self.assertEqual(strip._track_rect().left(), LABEL_WIDTH + SCOPE_WIDTH)
        height = strip.sizeHint().height()
        win.set_text_size(150)
        self.assertEqual(strip._row_rect(0).height(), 15)
        self.assertEqual(strip._track_rect().left(), 180 + 69)
        self.assertGreater(strip.sizeHint().height(), height)
        # and the higher rows with the others
        strip.set_timeline(60_000, crit={
            "name": "Crit damage", "label": "Crit damage +41%", "scope": "boss", "stacks_max": 75,
            "intervals": [{"start_ms": 0, "end_ms": 60_000, "stacks": 41}]})
        self.assertEqual(strip._row_rect(0).height(), round(1.5 * SUM_ROW_HEIGHT))
        # the label font follows the application font, in proportion
        self.assertAlmostEqual(strip._label_font().pointSizeF(), (self._base_pt() - 2) * 1.5)

    def test_the_graph_legend_widens(self):
        """The legend's widest and narrowest follow the text size; between
        them it takes what the chart leaves (issue #196)."""
        from gui.dps_graph import LEGEND_LEAST, LEGEND_WIDTH
        win = self._window()
        win._show_graph()
        graph = win.dps_panel
        self.assertEqual((graph.legend.minimumWidth(), graph.legend.maximumWidth()),
                         (LEGEND_LEAST, LEGEND_WIDTH))
        win.set_text_size(150)
        self.assertEqual((graph.legend.minimumWidth(), graph.legend.maximumWidth()), (150, 345))

    def test_the_bundled_icons_are_64_px(self):
        from PySide6.QtGui import QImage

        from ability_icons import icons_dir
        paths = sorted(icons_dir().glob("ability_*.png"))[:20]
        self.assertTrue(paths)
        for path in paths:
            image = QImage(str(path))
            self.assertEqual((image.width(), image.height()), (64, 64), path.name)


class TestTheLinkReachedWithTab(TextSizeTestCase):

    def test_a_new_size_keeps_the_link_where_it_was_on_the_screen(self):
        """Tabbed to a link at the foot of the pane, the reader makes the
        text bigger: the link keeps Tab's focus where it was on the screen,
        so Enter opens one they can see (issue #199). The page grew under
        the bar's old position, which put the link out of sight."""
        from copy import deepcopy

        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        win = self._window()
        group = _entry()
        one = group.players[0]
        group.players = [dict(deepcopy(one), unit_id=str(n), name=f"@player{n}",
                              character=f"Char {n}", is_local=n == 1) for n in range(1, 9)]
        win._on_fight_completed(group)
        win.history_list.select_fight(-1)
        view = win.fight_view
        view.setMaximumHeight(160)  # short enough to scroll on every platform
        _app.processEvents()
        bar = view.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        view.setFocus()
        for _ in range(40):
            QTest.keyClick(view, Qt.Key_Tab)
            if bar.value() > 0:
                break
        else:
            self.fail('no link below the pane\'s first screen')
        link = view.textCursor().selectedText()
        top = view.link_top()
        self.assertIsNotNone(top)
        win.set_text_size(150)
        _app.processEvents()
        self.assertEqual(view.textCursor().selectedText(), link)
        self.assertIsNotNone(view.link_top())
        # Higher up by its line's growth at most, so all of it shows
        self.assertLessEqual(abs(view.link_top() - top), view.cursorRect().height())

    def test_a_link_at_the_panes_foot_stays_whole_as_the_window_grows(self):
        """Tab leaves each link it scrolls to at the pane's foot. A bigger
        size grows the toolbar, the strip, the search row and the status
        bar, and the pane gives them that height after the redraw: the link
        goes back once the window is laid out at the new size, so the whole
        of its line stays in the pane (review of PR #200). Where the window
        does not shrink the pane, its line stays whole too."""
        from copy import deepcopy

        from PySide6.QtCore import Qt
        from PySide6.QtGui import QTextCursor
        from PySide6.QtTest import QTest
        win = self._window()
        win.resize(900, 560)
        group = _entry()
        one = group.players[0]
        # Long enough to scroll in a window that does not shrink
        group.players = [dict(deepcopy(one), unit_id=str(n), name=f"@player{n}",
                              character=f"Char {n}", is_local=n == 1) for n in range(1, 17)]
        win._on_fight_completed(group)
        win.history_list.select_fight(-1)
        _app.processEvents()
        view = win.fight_view
        bar = view.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)

        def line():
            cursor = view.textCursor()
            start = QTextCursor(cursor)
            start.setPosition(cursor.selectionStart())
            return view.cursorRect(start)
        view.setFocus()
        for _ in range(200):
            QTest.keyClick(view, Qt.Key_Tab)
            if bar.value() > 0 and line().bottom() >= view.viewport().height() - 4:
                break
        else:
            self.fail("Tab left no link at the pane's foot")
        link = view.textCursor().selectedText()
        win.set_text_size(200)
        QTest.qWait(600)  # the hold over, as the reader sees it
        self.assertEqual(view.textCursor().selectedText(), link)
        self.assertGreaterEqual(line().top(), 0)
        self.assertLess(line().bottom(), view.viewport().height())


class TestSettings(TextSizeTestCase):

    def _dialog(self, pct=None):
        from app_config import AppConfig
        from gui.settings_dialog import SettingsDialog
        config = AppConfig(path=self.root / "config.json")
        if pct is not None:
            config.set("display.text_scale", pct)
        dialog = SettingsDialog(config)
        self.addCleanup(dialog.deleteLater)
        return config, dialog

    def test_the_slider_shows_and_writes_the_size(self):
        config, dialog = self._dialog(140)
        self.assertEqual(dialog.text_size.value(), 140)
        self.assertEqual(dialog.text_size_label.text(), "140%")
        dialog.text_size.setValue(170)
        self.assertEqual(dialog.text_size_label.text(), "170%")
        dialog.apply_to_config()
        self.assertEqual(config.get("display.text_scale"), 170)

    def test_the_slider_snaps_to_a_step(self):
        _, dialog = self._dialog()
        dialog.text_size.setValue(127)
        self.assertEqual(dialog.text_size.value(), 130)
        self.assertEqual(dialog.text_size_label.text(), "130%")

    def test_a_bad_saved_value_shows_as_100(self):
        _, dialog = self._dialog("big")
        self.assertEqual(dialog.text_size.value(), 100)

    def test_helper_lines_are_in_points_and_follow_the_size(self):
        from gui import text_size
        _, dialog = self._dialog()
        self.assertNotIn("px", dialog._small_style("muted"))
        small = text_size.small_pt()
        text_size.apply(150)
        self.assertAlmostEqual(text_size.small_pt(), round(small * 1.5, 2), places=1)

    def test_saving_settings_applies_the_size(self):
        from unittest import mock

        from gui.settings_dialog import SettingsDialog
        win = self._window()

        def save_with_130(dialog):
            dialog.text_size.setValue(130)
            return SettingsDialog.Accepted

        # Settings opened and saved with the slider moved, without the
        # modal loop
        with mock.patch.object(SettingsDialog, "exec", save_with_130):
            win._open_settings()
        self.assertAlmostEqual(QApplication.font().pointSizeF(), self._base_pt() * 1.3)
        self.assertEqual(self._saved(), 130)
        self.assertIn('width="29"', win.fight_view.toHtml())


class TestPositionsWindowText(TextSizeTestCase):
    """The positions window (issue #214) beside the main window: its
    markers, its table's rows and columns follow the text size, never
    shrinking below their 100% sizes, and the text size keys work from
    it (they are the main window's, application-wide)."""

    def _positions(self, win):
        from fight_reread import RereadEvent
        from gui.positions_window import PositionsWindow
        from tests.unit.test_positions_window_gui import (
            DEATH,
            DPS,
            session,
            split_and_states,
        )
        _log, _path, fights, states = split_and_states(self.root, session())
        entry = fights[0]
        window = PositionsWindow(win)
        window.open(entry, DEATH, DPS, dark=False, names=None)
        window.reread_done(RereadEvent("loaded", entry.locator, states))
        _app.processEvents()
        return window

    def test_markers_and_rows_grow_with_the_setting(self):
        win = self._window()
        window = self._positions(win)
        radius, row, health = (window.canvas.radius(), window.table.rowHeight(0),
                               window.table.columnWidth(3))
        self.assertEqual(radius, 8)
        win.set_text_size(150)
        _app.processEvents()
        self.assertEqual(window.canvas.radius(), 12)
        self.assertGreater(window.table.rowHeight(0), row)
        self.assertGreater(window.table.columnWidth(3), health)
        self.assertEqual(window.views(), [])  # no FightView for set_text_size to walk

    def test_80_percent_draws_markers_as_100(self):
        win = self._window()
        window = self._positions(win)
        win.set_text_size(80)
        _app.processEvents()
        self.assertEqual(window.canvas.radius(), 8)
        self.assertEqual(window.table.iconSize().width(), 12)

    def test_the_keys_work_from_the_positions_window(self):
        from PySide6.QtTest import QTest
        win = self._window()
        window = self._positions(win)
        window.activateWindow()
        self.assertTrue(QTest.qWaitForWindowActive(window, 2000))
        self._press(window, "Ctrl+=")
        self.assertEqual(self._saved(), 110)
        self.assertEqual(window.canvas.radius(), 9)  # 8 px at 110%


if __name__ == "__main__":
    unittest.main()
