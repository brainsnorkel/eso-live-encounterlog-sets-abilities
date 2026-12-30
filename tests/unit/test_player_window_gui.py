#!/usr/bin/env python3
"""The player window (issue #196, PR 4), offscreen: one window with a tab
for each pane link in place of the build, damage, damage taken and death
recap windows. Which tab each link opens; the nine tabs and their Alt
letters, each pressed twice; Ctrl+PgDn, Ctrl+Up and the player picker;
tabs that do not apply; Boss targets only; Copy as picture; Show in list;
the fight changing in place and a Settings replay; a pen/crit save; the
size; the focus; the teardown; the names a screen reader is given."""

import os
import tempfile
import unittest
import weakref
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from build_session import fights

from tests.unit.test_damage_window_gui import _entry as _damage_entry
from tests.unit.test_death_recap_gui import _entry_with_deaths
from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_taken_window_gui import _entry as _taken_entry

_app = None


def _wait_for(condition, ms=1000):
    """Run the event loop until *condition()* holds or *ms* have passed;
    whether it holds (PySide6's QTest has no qWaitFor)."""
    import time

    from PySide6.QtTest import QTest
    deadline = time.monotonic() + ms / 1000
    while not condition() and time.monotonic() < deadline:
        QTest.qWait(20)
    return bool(condition())


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class PlayerWindowTestCase(unittest.TestCase):

    def setUp(self):
        global _app
        _app = _ensure_app()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.windows = []

    def tearDown(self):
        from gui import text_size
        for win in self.windows:
            win.close()
        text_size.apply(text_size.DEFAULT_PCT)  # the application font is shared
        self.tmp.cleanup()

    def _window(self, *entries, show=False):
        from app_config import AppConfig
        from gui.main_window import MainWindow
        config = AppConfig(path=self.root / "config.json")
        config.set("log_path", str(self.root / "Encounter.log"))
        config.set("update.check_enabled", False)
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        self.windows.append(win)
        if show:
            win.resize(1080, 720)
            win.show()
        # The worker's queued startup signals, before the fights
        _app.processEvents()
        for entry in entries:
            win._on_fight_completed(entry)
        if entries:
            win.history_list.select_fight(0)
        return win

    def _click(self, win, href):
        from PySide6.QtCore import QUrl
        win.fight_view.anchorClicked.emit(QUrl(href))
        return win._player_window

    def _active(self, window):
        from PySide6.QtTest import QTest
        window.activateWindow()
        self.assertTrue(QTest.qWaitForWindowActive(window, 2000))

    def _alone(self, entry, tab, unit="1", listed=True):
        """A player window of its own: offscreen, a second top-level window
        beside the main one never becomes the application's active window,
        so the window's keys would never reach it."""
        from gui.player_window import PlayerWindow
        window = PlayerWindow()
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        window.open(entry, unit, tab, dark=False, listed=listed)
        self._active(window)
        return window


class TestOneWindowForEveryLink(PlayerWindowTestCase):

    def test_each_pane_link_opens_its_tab(self):
        """The name and the lone mastery's '?' open Build, the dps figure
        Damage done, the token Pen and crit, the shield Damage taken, the
        skull and the Also died chip Deaths: one window, which each link
        reuses."""
        from gui.player_window import (
            BUILD_TAB,
            DAMAGE_TAB,
            DEATHS_TAB,
            HEALING_DONE_TAB,
            PEN_CRIT_TAB,
            TAKEN_TAB,
        )
        win = self._window(_entry_with_deaths())
        first = None
        for href, tab, unit in (("esolog:build/1", BUILD_TAB, "1"),
                                ("esolog:mastery/2", BUILD_TAB, "2"),
                                ("esolog:damage/1", DAMAGE_TAB, "1"),
                                ("esolog:healingdone/2", HEALING_DONE_TAB, "2"),
                                ("esolog:pencrit/2", PEN_CRIT_TAB, "2"),
                                ("esolog:taken/1", TAKEN_TAB, "1"),
                                ("esolog:deaths/1", DEATHS_TAB, "1"),
                                ("esolog:deaths/77", DEATHS_TAB, "77")):
            window = self._click(win, href)
            first = first or window
            self.assertIs(window, first, href)
            self.assertTrue(window.isVisible(), href)
            self.assertEqual((window.current_tab(), window.unit_id), (tab, unit), href)

    def test_the_nine_tabs_in_order_with_their_titles(self):
        from gui.player_window import TAB_KEYS
        win = self._window(fights()[0])
        window = self._click(win, "esolog:build/1")
        labels = [window.tabs.tabText(i) for i in range(window.tabs.count())]
        self.assertEqual(labels, ["&Build", "&Damage done", "Credited DP&S", "Hea&ling done", "&Pen and crit",
                                  "&Resources", "Damage &taken", "&Healing received", "D&eaths"])
        titles = []
        for index in range(len(TAB_KEYS)):
            window.tabs.setCurrentIndex(index)
            titles.append(window.windowTitle())
        self.assertEqual(titles, ["Build – @brainsnorkel (Pïque)", "Damage – @brainsnorkel",
                                  "Credited DPS – @brainsnorkel", "Healing done – @brainsnorkel",
                                  "Pen and crit – @brainsnorkel", "Resources – @brainsnorkel",
                                  "Damage taken – @brainsnorkel", "Healing received – @brainsnorkel",
                                  "Death recap – @brainsnorkel"])

    def test_the_header_names_the_fight_and_the_player(self):
        from gui.player_window import fight_line
        entry = _damage_entry()
        win = self._window(entry)
        window = self._click(win, "esolog:damage/1")
        # The start's date with its time, as the windows' headers had it, for
        # a fight from an older log under review (#204)
        self.assertEqual(window.fight_label.text(),
                         "Sharpfang · Moonlit Cove VET · 1:40 · 2026-10-03 16:54:04")
        self.assertEqual(window.fight_label.text(), fight_line(entry))
        self.assertEqual(window.picker.currentText(), "D  @tester  Templar")


class TestKeys(PlayerWindowTestCase):

    def test_each_alt_letter_twice(self):
        """The tab labels' mnemonics, never shortcuts too: each pressed
        twice lands on its tab both times (a key bound twice in a window
        works every other press). Alt+O ticks Boss targets only on Damage
        done, twice."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        from gui.player_window import BUILD_TAB, TAB_KEYS
        window = self._alone(_damage_entry(), BUILD_TAB)
        for letter, tab in zip("BDSLPRTHE", TAB_KEYS, strict=True):
            for press in (1, 2):
                QTest.keyClick(window, getattr(Qt, f"Key_{letter}"), Qt.AltModifier)
                self.assertEqual(window.current_tab(), tab, (letter, press))
        QTest.keyClick(window, Qt.Key_D, Qt.AltModifier)
        self.assertTrue(window.boss_only.isVisible())
        # A check box's mnemonic clicks it as a short animation
        QTest.keyClick(window, Qt.Key_O, Qt.AltModifier)
        self.assertTrue(_wait_for(window.boss_only.isChecked))
        QTest.keyClick(window, Qt.Key_O, Qt.AltModifier)
        self.assertTrue(_wait_for(lambda: not window.boss_only.isChecked()))

    def test_ctrl_page_keys_and_the_player_keys(self):
        """Ctrl+PgDn and Ctrl+PgUp change the tab from the page, round the
        end; Ctrl+Down and Ctrl+Up, and the buttons beside the picker, the
        player, keeping the tab, the buttons off at the ends."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        from gui.player_window import BUILD_TAB, DAMAGE_TAB, DEATHS_TAB
        window = self._alone(fights()[0], BUILD_TAB)
        QTest.keyClick(window.view(BUILD_TAB), Qt.Key_PageDown, Qt.ControlModifier)
        self.assertEqual(window.current_tab(), DAMAGE_TAB)
        QTest.keyClick(window.view(DAMAGE_TAB), Qt.Key_PageUp, Qt.ControlModifier)
        QTest.keyClick(window.view(BUILD_TAB), Qt.Key_PageUp, Qt.ControlModifier)
        self.assertEqual(window.current_tab(), DEATHS_TAB)
        QTest.keyClick(window.view(DEATHS_TAB), Qt.Key_PageDown, Qt.ControlModifier)
        self.assertEqual(window.current_tab(), BUILD_TAB)

        self.assertFalse(window.previous_player.isEnabled())
        QTest.keyClick(window.view(BUILD_TAB), Qt.Key_Down, Qt.ControlModifier)
        self.assertEqual((window.unit_id, window.current_tab()), ("2", BUILD_TAB))
        self.assertEqual(window.windowTitle(), "Build – @dualwield (Stabby)")
        window.next_player.click()
        self.assertEqual(window.unit_id, "3")
        self.assertFalse(window.next_player.isEnabled())
        QTest.keyClick(window.view(BUILD_TAB), Qt.Key_Up, Qt.ControlModifier)
        self.assertEqual(window.unit_id, "2")

    def test_opening_puts_the_focus_in_the_page(self):
        """Opened, the window's focus is in the page; a tab changed from the
        picker takes it into the new page, since PgDn there would change
        the player; Esc hides the window, Enter does not."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication

        from gui.player_window import DAMAGE_TAB, TAKEN_TAB
        window = self._alone(fights()[0], DAMAGE_TAB)
        self.assertIs(QApplication.focusWidget(), window.view(DAMAGE_TAB))
        window.picker.setFocus()
        QTest.keyClick(window, Qt.Key_T, Qt.AltModifier)
        self.assertEqual(window.current_tab(), TAKEN_TAB)
        self.assertIs(QApplication.focusWidget(), window.view(TAKEN_TAB))
        QTest.keyClick(window.view(TAKEN_TAB), Qt.Key_Return)
        self.assertTrue(window.isVisible())
        QTest.keyClick(window.view(TAKEN_TAB), Qt.Key_Escape)
        self.assertFalse(window.isVisible())

    def test_a_tab_link_comes_back_with_its_tab(self):
        """A link reached with Tab has Tab's focus again when its tab is
        shown again, by Ctrl+PgDn and Ctrl+PgUp or by an Alt letter, though
        Qt drops it as the page is hidden, the page where it was; and so
        when the fight changed in place meanwhile (#204)."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        from gui.player_window import BUILD_TAB, DAMAGE_TAB
        entry = fights()[0]
        window = self._alone(entry, BUILD_TAB)
        page = window.view(BUILD_TAB)
        for _ in range(3):
            QTest.keyClick(page, Qt.Key_Tab)
        link = page._tab_link()
        self.assertIsNotNone(link)
        scroll = page.verticalScrollBar().value()
        QTest.keyClick(page, Qt.Key_PageDown, Qt.ControlModifier)
        self.assertEqual(window.current_tab(), DAMAGE_TAB)
        QTest.keyClick(window.view(DAMAGE_TAB), Qt.Key_PageUp, Qt.ControlModifier)
        self.assertEqual(window.current_tab(), BUILD_TAB)
        self.assertEqual(page._tab_link(), link)
        self.assertEqual(page.verticalScrollBar().value(), scroll)
        QTest.keyClick(window, Qt.Key_D, Qt.AltModifier)
        window.entry_updated(entry, dark=False)
        QTest.keyClick(window, Qt.Key_B, Qt.AltModifier)
        self.assertEqual(page._tab_link(), link)
        QTest.qWait(50)  # the update's own redraw, of the tab on screen
        self.assertEqual(page._tab_link(), link)

    def test_a_player_button_going_off_leaves_the_focus_by_the_picker(self):
        """Space on ▶ at the second-last player steps to the last, and the
        button, off now, hands the focus to the picker, where Qt would move
        it on to Show in list (#204)."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        from gui.player_window import BUILD_TAB
        window = self._alone(fights()[0], BUILD_TAB, unit="2")
        window.next_player.setFocus()
        QTest.keyClick(window.next_player, Qt.Key_Space)
        self.assertEqual(window.unit_id, "3")
        self.assertFalse(window.next_player.isEnabled())
        self.assertIs(window.focusWidget(), window.picker)

    def test_a_link_from_the_main_window_puts_the_focus_in_the_page(self):
        """Opened from the pane, the main window still active: the player
        window's own focus is in the opened tab's page, for when it is
        brought up."""
        from gui.player_window import DAMAGE_TAB, TAKEN_TAB
        win = self._window(fights()[0], show=True)
        window = self._click(win, "esolog:damage/1")
        self.assertIs(window.focusWidget(), window.view(DAMAGE_TAB))
        window = self._click(win, "esolog:taken/1")
        self.assertIs(window.focusWidget(), window.view(TAKEN_TAB))


class TestWhatTheTabsShow(PlayerWindowTestCase):

    def test_the_picker_lists_the_rows_then_the_also_died(self):
        """The fight's rows in the pane's order, each with its deaths, then
        the players the table does not list who died: no build of theirs
        reached the log, so each tab but Deaths says so."""
        from gui.build_render import NO_BUILD
        from gui.player_window import BUILD_TAB, DEATHS_TAB
        win = self._window(_entry_with_deaths())
        window = self._click(win, "esolog:deaths/1")
        rows = [window.picker.itemText(i) for i in range(window.picker.count())]
        self.assertEqual(rows, ["D  @tester  ☠ ×2", "D  @friend", "@passerby  ☠  · also died"])
        window.picker.setCurrentIndex(2)
        self.assertEqual(window.unit_id, "77")
        self.assertIn("Death 1 of 1", window.view(DEATHS_TAB).toPlainText())
        window.tabs.setCurrentIndex(window.tabs.indexOf(window.view(BUILD_TAB)))
        self.assertIn(NO_BUILD, window.view(BUILD_TAB).toPlainText())

    def test_an_also_died_player_is_named_on_every_tab(self):
        """A player the table does not list who died: each tab's title names
        them, and their Deaths tab ends without the link to a Damage taken
        tab that has nothing of theirs, which a row's player keeps (#204)."""
        from gui.death_render import FIGHT_LINK_LEAD
        from gui.player_window import DEATHS_TAB, TAB_KEYS
        win = self._window(_entry_with_deaths())
        window = self._click(win, "esolog:deaths/77")
        self.assertIn("Death 1 of 1", window.view(DEATHS_TAB).toPlainText())
        self.assertNotIn(FIGHT_LINK_LEAD, window.view(DEATHS_TAB).toPlainText())
        titles = []
        for index in range(len(TAB_KEYS)):
            window.tabs.setCurrentIndex(index)
            titles.append(window.windowTitle())
        self.assertEqual(titles, [f"{prefix} – @passerby" for prefix in (
            "Build", "Damage", "Credited DPS", "Healing done", "Pen and crit", "Resources",
            "Damage taken", "Healing received", "Death recap")])
        window = self._click(win, "esolog:deaths/1")
        self.assertIn(FIGHT_LINK_LEAD, window.view(DEATHS_TAB).toPlainText())

    def test_tabs_that_do_not_apply_say_so(self):
        """A survivor's Deaths tab says they did not die; a companion's tabs
        past Damage done that none are logged for it, and its Deaths tab how
        often it died. No tab is disabled (Qt moves off a disabled current
        tab)."""
        from gui.player_window import (
            CREDIT_TAB,
            DEATHS_TAB,
            HEALING_DONE_TAB,
            HEALING_TAB,
            NO_COMPANION_DATA,
            PEN_CRIT_TAB,
            RESOURCES_TAB,
            TAB_KEYS,
            TAKEN_TAB,
        )
        entry = _taken_entry()
        entry.players[2]["deaths"] = 2
        win = self._window(entry)
        window = self._click(win, "esolog:deaths/2")
        self.assertEqual(window.view(DEATHS_TAB).toPlainText().strip(),
                         "@friend did not die in this fight.")
        window = self._click(win, "esolog:build/3")
        for tab in (CREDIT_TAB, HEALING_DONE_TAB, PEN_CRIT_TAB, RESOURCES_TAB, TAKEN_TAB, HEALING_TAB):
            window.tabs.setCurrentIndex(TAB_KEYS.index(tab))
            self.assertEqual(window.view(tab).toPlainText().strip(), NO_COMPANION_DATA, tab)
        window.tabs.setCurrentIndex(TAB_KEYS.index(DEATHS_TAB))
        self.assertIn("died 2 times; the log keeps no recap of a companion's deaths",
                      window.view(DEATHS_TAB).toPlainText())
        self.assertTrue(all(window.tabs.isTabEnabled(i) for i in range(window.tabs.count())))

    def test_boss_targets_only_on_damage_done_with_boss_damage(self):
        """The switch shows on Damage done for a player with damage to the
        bosses, narrowing the page to them; with none it is hidden and
        cleared; on the other tabs it is hidden, not cleared."""
        from gui.player_window import BUILD_TAB, DAMAGE_TAB, TAB_KEYS
        win = self._window(_damage_entry())
        window = self._click(win, "esolog:damage/1")
        self.assertTrue(window.boss_only.isVisibleTo(window))
        window.boss_only.setChecked(True)
        self.assertIn("damage to the bosses", window.view(DAMAGE_TAB).toPlainText())
        window.tabs.setCurrentIndex(TAB_KEYS.index(BUILD_TAB))
        self.assertFalse(window.boss_only.isVisibleTo(window))
        self.assertTrue(window.boss_only.isChecked())
        self._click(win, "esolog:damage/2")
        self.assertFalse(window.boss_only.isVisibleTo(window))
        self.assertFalse(window.boss_only.isChecked())

    def test_the_pages_links_are_the_windows_tabs(self):
        """A page's link to another of the player's pages switches the tab:
        the healing received line, the Damage dealt heading's link and the
        Deaths tab's last line."""
        from PySide6.QtCore import QUrl

        from gui.player_window import DAMAGE_TAB, DEATHS_TAB, HEALING_TAB, TAKEN_TAB
        win = self._window(_taken_entry())
        window = self._click(win, "esolog:taken/1")
        window.view(TAKEN_TAB).anchorClicked.emit(QUrl("esolog:healing/1"))
        self.assertEqual(window.current_tab(), HEALING_TAB)
        window.view(HEALING_TAB).anchorClicked.emit(QUrl("esolog:damage/1"))
        self.assertEqual(window.current_tab(), DAMAGE_TAB)
        window.view(DAMAGE_TAB).anchorClicked.emit(QUrl("esolog:taken/1"))
        self.assertEqual(window.current_tab(), TAKEN_TAB)
        window.view(TAKEN_TAB).anchorClicked.emit(QUrl("esolog:deaths/1"))
        self.assertEqual(window.current_tab(), DEATHS_TAB)

    def test_healing_done_links_to_the_heals_on_themselves(self):
        """Healing done's line on the heals on themselves opens Healing
        received, where they are listed by ability (issue #242)."""
        from PySide6.QtCore import QUrl

        from gui.player_window import HEALING_DONE_TAB, HEALING_TAB
        win = self._window(_taken_entry())
        window = self._click(win, "esolog:healingdone/2")
        self.assertEqual((window.current_tab(), window.unit_id), (HEALING_DONE_TAB, "2"))
        window.view(HEALING_DONE_TAB).anchorClicked.emit(QUrl("esolog:healing/2"))
        self.assertEqual((window.current_tab(), window.unit_id), (HEALING_TAB, "2"))


class TestCopyAsPicture(PlayerWindowTestCase):
    """The button on the Build tab (issue #553); what it says is tested on
    its own in test_page_picture_gui, and so is the picture. The pictures
    here are plain, each player's as wide as their number."""

    def setUp(self):
        super().setUp()
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.clipboard().setText("what was there")
        self.drawn = []

    def _stand_in(self):
        """A drawing that is quick to make and to know again."""
        def draw(_view, entry, unit_id, dark, names):
            from PySide6.QtGui import QImage
            self.drawn.append((entry, unit_id, dark, names))
            image = QImage(int(unit_id), 4, QImage.Format_RGB32)
            image.fill(0)
            return image
        patcher = mock.patch("gui.player_window.build_picture", draw)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def _says(window):
        return window.copy_button.text().replace("&", "")

    def test_a_press_copies_the_page_on_screen(self):
        """This player's, in the window's theme and under its Hide names
        mask, whichever player it stepped to."""
        from PySide6.QtGui import QGuiApplication

        from gui.name_mask import NameMask
        from gui.page_picture import build_picture
        from gui.player_window import BUILD_TAB
        entry = fights()[0]
        window = self._alone(entry, BUILD_TAB)
        hide = NameMask.for_entry(entry, True)
        window.refresh(True, names=hide)
        window.next_player.click()
        window.copy_button.click()
        self.assertEqual(self._says(window), "Copied")
        copied = QGuiApplication.clipboard().image()
        self.assertEqual(copied, build_picture(window.view(BUILD_TAB), entry, "2", True, hide))
        window.refresh(False)
        window.copy_button.click()
        self.assertNotEqual(QGuiApplication.clipboard().image(), copied)

    def test_it_shows_on_build_alone_and_moves_no_page(self):
        """Also where it would be the tallest thing in its row, as in the
        styles of Windows 10 and macOS: with letters twice as large here."""
        from gui.player_window import BUILD_TAB, TAB_KEYS
        for times in (1, 2):
            window = self._alone(_damage_entry(), BUILD_TAB)
            button = window.copy_button
            font = button.font()
            font.setPointSizeF(font.pointSizeF() * times)
            button.setFont(font)
            if times > 1:
                self.assertGreater(button.sizeHint().height(), window.picker.height())
            tops = set()
            for index, key in enumerate(TAB_KEYS):
                window.tabs.setCurrentIndex(index)
                window.layout().activate()
                self.assertEqual(button.isVisible(), key == BUILD_TAB, key)
                tops.add(window.tabs.y())
                if key == BUILD_TAB:
                    self.assertGreaterEqual(button.height(), window.boss_only.fontMetrics().height())
            self.assertEqual(len(tops), 1, (times, tops))

    def test_greyed_with_the_reason_for_a_player_without_a_build(self):
        from gui.build_render import NO_BUILD
        from gui.player_window import BUILD_TAB
        window = self._alone(_entry_with_deaths(), BUILD_TAB, unit="77")
        self.assertEqual((window.copy_button.isEnabled(), window.copy_button.toolTip()), (False, NO_BUILD))
        window.picker.setCurrentIndex(0)
        self.assertTrue(window.copy_button.isEnabled())
        self.assertNotEqual(window.copy_button.toolTip(), NO_BUILD)
        # A companion has a page
        self.assertTrue(self._alone(_taken_entry(), BUILD_TAB, unit="3").copy_button.isEnabled())

    def test_alt_c_from_the_page_leaves_the_focus_there(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication

        from gui.player_window import BUILD_TAB
        self._stand_in()
        window = self._alone(fights()[0], BUILD_TAB)
        QTest.keyClick(window.view(BUILD_TAB), Qt.Key_C, Qt.AltModifier)
        # A button's mnemonic clicks it as a short animation
        self.assertTrue(_wait_for(lambda: self._says(window) == "Copied"))
        self.assertIs(QApplication.focusWidget(), window.view(BUILD_TAB))

    def test_a_second_press(self):
        """One picture for a double press; a new one when something else has
        been copied since, though the button still says Copied."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtTest import QTest

        from gui.player_window import BUILD_TAB
        self._stand_in()
        clipboard = QGuiApplication.clipboard()
        window = self._alone(fights()[0], BUILD_TAB)
        window.copy_button.click()
        window.copy_button.click()
        self.assertEqual((len(self.drawn), self._says(window)), (1, "Copied"))
        page = window.view(BUILD_TAB)
        page.selectAll()
        QTest.keyClick(page, Qt.Key_C, Qt.ControlModifier)
        self.assertFalse(clipboard.mimeData().hasImage())
        window.copy_button.click()
        self.assertEqual((len(self.drawn), clipboard.image().width()), (2, 1))

    def test_enter_copies_nothing(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        from gui.player_window import BUILD_TAB
        self._stand_in()
        window = self._alone(fights()[0], BUILD_TAB)
        for widget in (window.view(BUILD_TAB), window.picker, window.show_in_list):
            widget.setFocus()
            QTest.keyClick(widget, Qt.Key_Return)
        self.assertEqual(self.drawn, [])
        self.assertTrue(window.isVisible())

    def test_copied_goes_with_the_page_it_was_said_of(self):
        from gui.name_mask import NameMask
        from gui.player_window import BUILD_TAB
        self._stand_in()
        entry = fights()[0]
        window = self._alone(entry, BUILD_TAB)
        for what, change in (
                ("the next player", window.next_player.click),
                ("another tab and back", lambda: (window._next_tab(), window._previous_tab())),
                ("Hide names", lambda: window.refresh(False, names=NameMask.for_entry(entry, True))),
                ("the theme", lambda: window.refresh(True)),
                ("another fight", lambda: window.open(_entry_with_deaths(), "1", BUILD_TAB, dark=False))):
            window.copy_button.click()
            self.assertEqual(self._says(window), "Copied", what)
            change()
            self.assertEqual(self._says(window), "Copy as picture", what)

    def test_could_not_copy_stays_while_the_page_is_the_same_players(self):
        """What would be pasted is not that page, whatever the reader looks
        at in between and however often the page is drawn again."""
        from gui.name_mask import NameMask
        from gui.player_window import BUILD_TAB
        self._stand_in()
        entry = fights()[0]
        window = self._alone(entry, BUILD_TAB)
        window.copy_button.copy(None)
        for what, change in (
                ("another tab and back", lambda: (window._next_tab(), window._previous_tab())),
                ("Hide names", lambda: window.refresh(False, names=NameMask.for_entry(entry, True))),
                ("the theme", lambda: window.refresh(True)),
                ("an update of the fight", lambda: (window.entry_updated(entry, True), _app.processEvents()))):
            change()
            self.assertEqual(self._says(window), "Could not copy", what)
        window.next_player.click()
        self.assertEqual(self._says(window), "Copy as picture", "another player")
        window.copy_button.copy(None)
        window.open(fights()[0], window.unit_id, BUILD_TAB, dark=False)
        self.assertEqual(self._says(window), "Copy as picture", "the same player in another fight")

    def test_hide_names_while_a_picture_still_waits_for_the_clipboard(self):
        """The picture has the names the reader has just hidden: it is not
        copied after that, and the button says so, also when the window was
        closed meanwhile. Nothing else takes a waiting picture back."""
        from gui.name_mask import NO_MASK, NameMask
        from gui.player_window import BUILD_TAB
        self._stand_in()
        entry = fights()[0]
        hide = NameMask.for_entry(entry, True)
        for closed in (False, True):
            window = self._alone(entry, BUILD_TAB)
            button = window.copy_button
            with mock.patch("gui.page_picture.put_on_clipboard", return_value=None):
                button.click()
                if closed:
                    window.hide()
                window.refresh(True)
                window.refresh(False, names=NO_MASK)
                self.assertTrue(button._again.isActive(), closed)
                window.refresh(False, names=hide)
                self.assertFalse(button._again.isActive(), closed)
                self.assertEqual(self._says(window), "Could not copy", closed)
                # Hidden in the picture already: it may go on waiting
                button.click()
                window.refresh(False, names=NameMask.for_entry(entry, True))
                window.refresh(False, names=NO_MASK)
                self.assertTrue(button._again.isActive(), closed)

    def test_an_error_in_the_drawing(self):
        """Whatever it is, the button says nothing was copied, the error is
        logged as any other, and the clipboard is as it was."""
        import sys

        from PySide6.QtGui import QGuiApplication

        from gui.player_window import BUILD_TAB
        window = self._alone(fights()[0], BUILD_TAB)
        with mock.patch("gui.page_picture.render_build_html", side_effect=KeyError("gear")), \
                mock.patch.object(sys, "excepthook") as logged:
            window.copy_button.click()
        self.assertEqual(self._says(window), "Could not copy")
        self.assertEqual([call.args[0] for call in logged.call_args_list], [KeyError])
        self.assertEqual(QGuiApplication.clipboard().text(), "what was there")

    def test_the_focus_when_the_button_goes(self):
        """Greyed, it hands the focus to the picker, as the player buttons
        do; hidden with its tab, to the page, also with the fight not in the
        list, whose two buttons in the row below are greyed: Qt would hand
        it on to the tab bar, where a tab changed from is meant to keep it.
        Boss targets only had the same fault."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication

        from gui.player_window import BUILD_TAB, CREDIT_TAB, DAMAGE_TAB
        window = self._alone(_entry_with_deaths(), BUILD_TAB, unit="2")
        window.copy_button.setFocus()
        window.refresh(True)
        self.assertIs(window.focusWidget(), window.copy_button)  # the same page drawn afresh
        window.next_player.click()
        self.assertFalse(window.copy_button.isEnabled())
        self.assertIs(window.focusWidget(), window.picker)
        for listed in (True, False):
            window = self._alone(_damage_entry(), BUILD_TAB, listed=listed)
            window.copy_button.setFocus()
            QTest.keyClick(window.copy_button, Qt.Key_PageDown, Qt.ControlModifier)
            self.assertIs(QApplication.focusWidget(), window.view(DAMAGE_TAB), listed)
            window.boss_only.setFocus()
            QTest.keyClick(window.boss_only, Qt.Key_PageDown, Qt.ControlModifier)
            self.assertIs(QApplication.focusWidget(), window.view(CREDIT_TAB), listed)

    def test_tab_reaches_it_between_the_player_and_the_fight(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication

        from gui.player_window import BUILD_TAB
        window = self._alone(fights()[0], BUILD_TAB)
        window.next_player.setFocus()
        for expected in (window.copy_button, window.show_in_list):
            QTest.keyClick(QApplication.focusWidget(), Qt.Key_Tab)
            self.assertIs(QApplication.focusWidget(), expected)

    def test_all_the_tab_shows_is_in_the_picture(self):
        """But for the links, which nobody can follow there: the tab and
        the picture ask for the page each on its own."""
        from PySide6.QtGui import QTextDocument

        from gui.name_mask import NO_MASK
        from gui.page_picture import lay_out
        from gui.player_window import BUILD_TAB
        entry = fights()[0]
        for unit in ("1", "2"):
            view = self._alone(entry, BUILD_TAB, unit=unit).view(BUILD_TAB)
            page = QTextDocument(view)
            lay_out(page, view, entry, unit, False, NO_MASK)
            page.setParent(None)
            shown, copied = (text.replace("\u00a0", " ") for text in (view.toPlainText(), page.toPlainText()))
            parts = [part for line in shown.splitlines() for part in line.split(" · ") if part.strip()]
            self.assertGreater(len(parts), 60)
            self.assertEqual([part for part in parts if part not in copied and "ESO-Hub" not in part], [])


class TestTheWindowsFight(PlayerWindowTestCase):

    def test_show_in_list_selects_the_fight(self):
        """Show in list selects the window's fight in the list, which has
        moved on, and brings the main window up; off, with its reason, while
        a review has the list, and on again at Back to live."""
        from gui.player_window import NOT_LISTED_TIP
        first, later = fights()[0], fights()[0]
        later.boss_name = "Another Boss"
        win = self._window(first, show=True)
        window = self._click(win, "esolog:build/1")
        win._on_fight_completed(later)
        self.assertIs(win.history_list.current_entry(), later)
        self.assertTrue(window.show_in_list.isEnabled())
        window.show_in_list.click()
        self.assertIs(win.history_list.current_entry(), first)
        win._on_review_loaded("old.log", [fights()[0]])
        self.assertFalse(window.show_in_list.isEnabled())
        self.assertEqual(window.show_in_list.toolTip(), NOT_LISTED_TIP)
        win._exit_review()
        self.assertTrue(window.show_in_list.isEnabled())

    def test_an_update_in_place_draws_the_tab_on_screen_once(self):
        """Three updates to the window's fight in one pass (mark_context and
        the backfill send one per earlier fight) draw the tab on screen
        once, on the event loop's next turn; another tab is drawn when it
        is shown."""
        from gui.player_window import BUILD_TAB, DAMAGE_TAB, TAB_KEYS
        entry = fights()[0]
        win = self._window(entry, show=True)
        window = self._click(win, "esolog:build/1")
        with mock.patch.object(window, "_render", wraps=window._render) as render:
            for _ in range(3):
                win._on_fight_updated(entry)
            self.assertEqual(render.call_count, 0)
            _app.processEvents()
            self.assertEqual([call.args for call in render.call_args_list], [(BUILD_TAB,)])
            window.tabs.setCurrentIndex(TAB_KEYS.index(DAMAGE_TAB))
            self.assertEqual(render.call_args_list[-1].args, (DAMAGE_TAB,))
            # Shown again with nothing new, a page is not drawn again
            count = render.call_count
            window.tabs.setCurrentIndex(TAB_KEYS.index(BUILD_TAB))
            self.assertEqual(render.call_count, count)

    def test_an_update_in_place_redraws_the_header_too(self):
        """The header rows follow the fight as the page does: a death the
        game writes after the fight ended shows in the picker, a player the
        fight gained is listed, and the fight line takes the whole length of
        a fight the game had cut in two (review of PR #203)."""
        from gui.player_window import DEATHS_TAB, fight_line
        entry = _entry_with_deaths()
        win = self._window(entry, show=True)
        window = self._click(win, "esolog:deaths/2")
        self.assertEqual(window.picker.itemText(1), "D  @friend")
        late = dict(entry.death_recaps[0], unit_id="2", name="@friend")
        entry.death_recaps = entry.death_recaps + [late]
        entry.players = entry.players + [dict(entry.players[1], unit_id="5", name="@latecomer")]
        entry.duration_s = entry.duration_s + 30
        win._on_fight_updated(entry)
        _app.processEvents()
        self.assertEqual((window.unit_id, window.current_tab()), ("2", DEATHS_TAB))
        self.assertIn("Death 1 of 1", window.view(DEATHS_TAB).toPlainText())
        rows = [window.picker.itemText(i) for i in range(window.picker.count())]
        self.assertEqual(rows, ["D  @tester  ☠ ×2", "D  @friend  ☠", "D  @latecomer",
                                "@passerby  ☠  · also died"])
        self.assertEqual(window.picker.currentIndex(), 1)
        self.assertEqual(window.fight_label.text(), fight_line(entry))

    def _replay(self, win, replayed):
        """A Settings replay as the engine's queued signals bring it."""
        win._restart_pending = True
        win._on_monitoring_restarting()
        for entry in replayed:
            win._on_fight_completed(entry)
        win._on_monitoring_started(str(self.root / "Encounter.log"))

    def test_a_settings_replay_puts_the_window_on_the_replayed_fight(self):
        """The window's fight read again, with the same key and the same
        player under its unit id: the window goes on to the new entry, at
        its tab (MainWindow._rebind_player_window)."""
        from gui.player_window import DAMAGE_TAB
        win = self._window(fights()[0])
        window = self._click(win, "esolog:damage/1")
        replayed = fights()[0]
        self._replay(win, [replayed])
        self.assertIs(window.entry, replayed)
        self.assertEqual(window.current_tab(), DAMAGE_TAB)
        self.assertFalse(window.replayed_label.isVisibleTo(window))
        self.assertTrue(window.show_in_list.isEnabled())

    def test_a_link_clicked_during_a_replay_is_kept_when_it_ends(self):
        """A pane link the reader clicks while a Settings replay runs puts
        the window on that fight and player, and the replay's end leaves it
        there, where it went back to the replayed copy of the fight from
        before the Save (review of PR #203)."""
        from gui.player_window import DAMAGE_TAB
        win = self._window(fights()[0], fights()[0])
        window = self._click(win, "esolog:build/1")
        before = window.entry
        win._restart_pending = True
        win._on_monitoring_restarting()
        replayed = [fights()[0], fights()[0]]
        for entry in replayed:
            win._on_fight_completed(entry)
        other = next(entry for entry in replayed if win._listed_key(entry) != win._listed_key(before))
        win.history_list.select_entry(other)
        window = self._click(win, "esolog:damage/2")
        self.assertIs(window.entry, other)
        win._on_monitoring_started(str(self.root / "Encounter.log"))
        self.assertIs(window.entry, other)
        self.assertEqual((window.unit_id, window.current_tab()), ("2", DAMAGE_TAB))

    def test_a_replay_without_the_fight_keeps_it_and_says_so(self):
        from gui.player_window import REPLAYED_NOTE
        entry = fights()[0]
        win = self._window(entry)
        window = self._click(win, "esolog:build/1")
        other = fights()[0]
        other.timestamp = "2026-01-01 00:00:00"
        self._replay(win, [other])
        self.assertIs(window.entry, entry)
        self.assertTrue(window.replayed_label.isVisibleTo(window))
        self.assertEqual(window.replayed_label.text(), REPLAYED_NOTE)
        self.assertFalse(window.show_in_list.isEnabled())
        # A link opens a listed fight again, without the note
        self._click(win, "esolog:build/1")
        self.assertFalse(window.replayed_label.isVisibleTo(window))

    def test_a_pen_crit_save_redraws_the_pages(self):
        """Settings saved with new pen/crit options redraw the pane and the
        player window's page at once (decision 10), where they waited for
        the next build window."""
        from gui.player_window import PEN_CRIT_TAB
        win = self._window(fights()[0], show=True)
        window = self._click(win, "esolog:pencrit/1")
        before = window.view(PEN_CRIT_TAB).toPlainText()
        pane = win.fight_view.toPlainText()

        class Settings:
            Accepted = 1

            def __init__(self, config, *_args, **_kwargs):
                self.config = config

            def exec(self):
                return self.Accepted

            def apply_to_config(self):
                self.config.set("pen_crit", {"cp_piercing": False, "cp_fighting_finesse": False,
                                             "crit_cap": 125, "armour_cap": 18200})

            def deleteLater(self):
                pass
        with mock.patch("gui.main_window.SettingsDialog", Settings):
            win._open_settings()
        self.assertNotEqual(window.view(PEN_CRIT_TAB).toPlainText(), before)
        self.assertIsNotNone(pane)


class TestPenCritBars(PlayerWindowTestCase):
    """The stacked bar of each section of the Pen and crit tab (issue #367,
    gui.cap_bar)."""

    def _fight(self):
        """A fight whose first player hit the boss under Major Breach, given
        by another player, and had Major Force for some of it."""
        entry = fights()[0]
        own = entry.players[0]["pen_crit"]
        entry.pen_crit["on"] = "boss"
        entry.pen_crit["debuffs"] = [
            {"name": "Major Breach", "pen": 5948, "crit": 0, "uptime_pct": 35,
             "casters": [{"name": "@someone", "pct": 35, "via": "", "value": None}]}]
        own["buffs"] = [{"name": "Major Force", "crit": 20, "uptime_pct": 40}]
        own["pen_hist"], own["crit_hist"] = [[0, 0.0, 190], [5948, 0.0, 810]], [[20, 1000]]
        own["sources"] = [
            {"name": "Major Force", "on": "player", "pen": 0.0, "crit": 20.0, "damage_pct": 100},
            {"name": "Major Breach", "on": "target", "pen": 4817.9, "crit": 0.0, "damage_pct": 81}]
        return entry

    def _open(self, entry, show=True):
        from gui.player_window import PEN_CRIT_TAB
        win = self._window(entry, show=show)
        window = self._click(win, f"esolog:pencrit/{entry.players[0]['unit_id']}")
        _app.processEvents()
        return win, window, window.view(PEN_CRIT_TAB)

    @staticmethod
    def _pictures(view):
        """The address of each of the bars' pictures on the page."""
        import re
        from html import unescape
        return [unescape(url) for url in re.findall(r'src="(capbar:[^"]+)"', view.toHtml())]

    def test_each_section_has_its_bar_with_the_share_of_damage_in_the_table(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QTextDocument
        _win, _window, view = self._open(self._fight())
        pictures = self._pictures(view)
        self.assertEqual([p.split("?")[0] for p in pictures if "swatch" not in p],
                         ["capbar:pen/0", "capbar:pen/1", "capbar:pen/2",  # Major Breach, Own, the space
                          # Base, Major Force, Own (Fighting Finesse), the space
                          "capbar:crit/0", "capbar:crit/1", "capbar:crit/2", "capbar:crit/3"])
        for picture in pictures:
            image = view.loadResource(QTextDocument.ImageResource, QUrl(picture))
            self.assertFalse(image.isNull(), picture)
        text = view.toPlainText()
        self.assertIn("35% · 81% of damage · @someone 35%", text)
        self.assertIn("40% · 100% of damage", text)
        self.assertIn("uptime · share of damage · who", text)
        spoken = view.accessibleDescription()
        self.assertIn("Major Breach, debuff on the boss, 4,818 on average", spoken)
        self.assertEqual(view.horizontalScrollBar().maximum(), 0)

    def test_the_tables_columns_are_where_they_were_without_the_bars(self):
        # A picture across the table's columns widened the first of them
        def columns(view):
            found = view.document().find("5,948")
            return view.cursorRect(found).x()
        entry = self._fight()
        # A trial's row: six casters, more than the page is wide
        entry.pen_crit["debuffs"][0]["casters"] = [
            {"name": f"@someone-{n}", "pct": 35, "via": "Elemental Susceptibility", "value": None}
            for n in range(6)]
        _win, window, view = self._open(entry)
        font = view.font()
        font.setPointSizeF(5)  # the lines across all columns shorter than the page, in any font
        view.setFont(font)
        window.refresh(False)
        self.assertTrue(self._pictures(view))
        with_bars = columns(view)
        with mock.patch("gui.player_window.cap_bars", return_value={}):
            window.refresh(False)
        self.assertEqual(self._pictures(view), [])
        self.assertEqual(with_bars, columns(view))

    def test_tab_reaches_a_source_and_shows_its_words(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        _win, window, view = self._open(self._fight())
        self._active(window)
        view.setFocus()
        said = []
        for _ in range(5):
            QTest.keyClick(view, Qt.Key_Tab)
            said.append(view.current_tooltip.split("</b>")[0])
        self.assertEqual(said, ["<b>Major Breach", "<b>Own", "<b>Base", "<b>Major Force", "<b>Own"])

    def test_the_bars_follow_the_pages_width(self):
        _win, window, view = self._open(self._fight())
        window.resize(window.width(), 400)  # most of the page below the fold
        _app.processEvents()
        before = view.cap_bars()["pen"].width
        # As the reader moves it: setValue would leave the place the first
        # drawing holds, at the top, to be put back
        view.verticalScrollBar().setSliderPosition(40)
        with mock.patch.object(window, "_render", wraps=window._render) as render:
            window.resize(window.width() + 100, window.height())
            for _ in range(5):
                _app.processEvents()
            self.assertEqual(render.call_count, 1)
            # A new height alone changes nothing on the page
            window.resize(window.width(), window.height() - 20)
            for _ in range(5):
                _app.processEvents()
            self.assertEqual(render.call_count, 1)
        after = view.cap_bars()["pen"].width
        self.assertAlmostEqual(after, before + 99, delta=4)
        self.assertEqual(view.horizontalScrollBar().maximum(), 0)
        self.assertEqual(view.verticalScrollBar().value(), 40)

    def test_the_bars_follow_the_pages_text_size(self):
        # Ctrl and the mouse wheel zoom the view: its font alone changes
        _win, window, view = self._open(self._fight())
        before = view.cap_bars()["pen"]
        view.zoomIn(4)
        for _ in range(5):
            _app.processEvents()
        after = view.cap_bars()["pen"]
        self.assertEqual(after.base_pt, view.font().pointSizeF())
        self.assertGreater(after.base_pt, before.base_pt)
        with mock.patch.object(window, "_render", wraps=window._render) as render:
            view.setFont(view.font())
            for _ in range(5):
                _app.processEvents()
            self.assertEqual(render.call_count, 0)

    def test_selected_text_stays_selected_at_a_new_width(self):
        from PySide6.QtGui import QTextCursor
        _win, window, view = self._open(self._fight())
        window.resize(window.width(), 400)
        _app.processEvents()
        cursor = view.document().find("Major Breach")
        cursor.movePosition(QTextCursor.End, QTextCursor.KeepAnchor)
        view.setTextCursor(cursor)
        view.verticalScrollBar().setSliderPosition(30)  # as the reader moves it
        ends, text = (cursor.anchor(), cursor.position()), cursor.selectedText()
        window.resize(window.width() + 40, window.height())
        for _ in range(5):
            _app.processEvents()
        kept = view.textCursor()
        self.assertEqual((kept.anchor(), kept.position()), ends)
        self.assertEqual(kept.selectedText(), text)
        self.assertEqual(view.verticalScrollBar().value(), 30)

    def test_a_link_tab_reached_keeps_its_frame_at_a_new_width(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        _win, window, view = self._open(self._fight())
        self._active(window)
        view.setFocus()
        QTest.keyClick(view, Qt.Key_Tab)
        window.resize(window.width() + 40, window.height())
        for _ in range(5):
            _app.processEvents()
        self.assertEqual(view.textCursor().charFormat().anchorHref(), "esolog:source/pen/0")
        self.assertIsNone(view.selection())  # Tab's link is not text the reader selected

    def test_hidden_names_stay_hidden_in_the_bars(self):
        from gui.name_mask import NameMask
        entry = self._fight()
        _win, window, view = self._open(entry)
        self.assertIn("@someone", str(view.cap_bars()["pen"].tooltips()))
        window.refresh(False, names=NameMask.for_entry(entry, True))
        self.assertNotIn("@someone", str(view.cap_bars()["pen"].tooltips()))
        self.assertNotIn("@someone", view.accessibleDescription())
        self.assertNotIn("@someone", view.toHtml())

    def test_no_bar_without_damage_or_on_an_older_entry(self):
        entry = self._fight()
        entry.players[0]["pen_crit"].pop("sources")
        _win, window, view = self._open(entry)
        self.assertEqual(self._pictures(view), [])
        self.assertIn("35% · @someone 35%", view.toPlainText())  # as it was
        self.assertIn("uptime · who", view.toPlainText())
        entry.players[0]["pen_crit"].update(sources=[], pen_hist=[], crit_hist=[])
        window.refresh(False)
        self.assertEqual(self._pictures(view), [])
        self.assertIn("35% · @someone 35%", view.toPlainText())
        self.assertIn("no damage of this player's", view.toPlainText())

    def test_the_other_tabs_have_none(self):
        from gui.player_window import PEN_CRIT_TAB, TAB_KEYS
        _win, window, _view = self._open(self._fight())
        for index, key in enumerate(TAB_KEYS):
            if key != PEN_CRIT_TAB:
                window.tabs.setCurrentIndex(index)
                self.assertEqual(window.view(key).cap_bars(), {})


class TestSizeAndTeardown(PlayerWindowTestCase):

    def test_the_size_its_least_width_and_its_place_saved(self):
        """900x840, no more than nine tenths of the screen; never narrower
        than its tab bar, at 100% and 200% text; its geometry saved with
        the main window's and put back at the next start."""
        from gui import text_size
        win = self._window(fights()[0])
        window = self._click(win, "esolog:build/1")
        area = window.screen().availableGeometry()
        self.assertLessEqual(window.width(), max(int(area.width() * 0.9), window.minimumWidth()))
        self.assertLessEqual(window.height(), int(area.height() * 0.9))
        for pct in (100, 200):
            win.set_text_size(pct)
            _app.processEvents()
            margins = window.layout().contentsMargins()
            needed = window.tabs.tabBar().sizeHint().width() + margins.left() + margins.right()
            self.assertGreaterEqual(window.minimumWidth(), min(needed, int(area.width() * 0.9)), pct)
        text_size.apply(100)
        window.resize(700, 600)
        window.move(40, 50)
        win._save_window_layout()
        saved = win.config.get("window.player_geometry")
        self.assertTrue(saved)
        again = self._window(fights()[0])
        reopened = self._click(again, "esolog:build/1")
        self.assertEqual(reopened.size().width(), window.size().width())

    def test_a_window_alone_is_freed_when_deleted(self):
        """The window holds no reference to the main window nor a lambda on
        a child: deleted, it is freed at once, with no collector run
        (conftest keeps it off)."""
        from PySide6.QtCore import QCoreApplication, QEvent

        from gui.player_window import BUILD_TAB, PlayerWindow
        window = PlayerWindow()
        window.open(fights()[0], "1", BUILD_TAB, dark=False)
        window.copy_button.click()
        freed = weakref.ref(window)
        window.deleteLater()
        del window
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertIsNone(freed())


class TestAccessibleNames(PlayerWindowTestCase):

    def test_the_pages_are_named_and_begin_with_the_fight(self):
        from gui.player_window import BUILD_TAB, TABS, fight_line
        entry = fights()[0]
        win = self._window(entry)
        window = self._click(win, "esolog:build/1")
        names = [window.view(key).accessibleName() for key, _label, _title in TABS]
        self.assertEqual(names, ["Build", "Damage done", "Credited DPS", "Healing done", "Pen and crit",
                                 "Resources", "Damage taken", "Healing received", "Death recap"])
        self.assertEqual(window.picker.accessibleDescription(), fight_line(entry))
        self.assertTrue(window.view(BUILD_TAB).accessibleDescription().startswith(
            fight_line(entry) + "\n"))
        self.assertEqual((window.previous_player.accessibleName(),
                          window.next_player.accessibleName()),
                         ("Previous player", "Next player"))


if __name__ == "__main__":
    unittest.main()
