#!/usr/bin/env python3
"""The app's pop-ups (gui.popup, issue #569), offscreen: a row's of the
buff timeline, a player's and the group's possible build issues, and the
release notes. One of a fight closes when what it says no longer holds; each
is as big as its text at any text size and whole on the screen, or scrolls;
and Esc closes one wherever the cursor is, a search kept."""

import contextlib
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication, QTextBrowser
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

_app = None
MINUTE = 60_000
FINDINGS = [{"rule": "x", "title": f"A finding, the {nth}", "detail": "The rule behind it, in a sentence or two. " * 4}
            for nth in ("first", "second")]


def _ensure_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _player(unit_id, name, **more):
    return {"role": "D", "name": name, "character": f"Char {unit_id}", "is_local": unit_id == "1",
            "class_abbr": "NB", "class_name": "Nightblade", "dps": 1000.0, "boss_dps": 0.0,
            "dmg_pct": 50.0, "boss_pct": 0.0, "h": 20000, "m": 30000, "s": 15000,
            "unit_id": unit_id, "sets": [], "all_sets": [], "skill_lines": [], "class_lines": [],
            "front_bar": [], "back_bar": [], "front_bar_slots": [], "back_bar_slots": [], **more}


def _pen_crit(armour_left=9400, crit=41.4):
    """The series of the Armour and the Crit damage row (pen_crit)."""
    whole = [[0, MINUTE]]
    return {"armour": {"estimate": 18200, "kind": "instanced", "boss": True, "target": "Sharpfang", "window": whole,
                       "spans": [[0, MINUTE, 18200 - armour_left, "Major Breach"]]},
            "crit": {"boss": True, "average": crit, "highest": 86, "window": whole,
                     "spans": [[0, MINUTE, round(crit), "Major Force 16 of 20"]]}}


def _entry():
    """A minute's fight: Major Force, the group's crit damage and the boss's
    armour on its timeline, build issues of a player's and of the group's."""
    from fight_events import EventRecorder
    from fight_history import FightHistoryEntry
    entry = FightHistoryEntry()
    entry.boss_name, entry.zone_name = "Sharpfang", "Moonlit Cove"
    entry.timestamp = "2026-10-27 20:00:00"
    entry.duration_s = entry.dps_time_s = 60.0
    entry.players = [_player("1", "@me"), _player("2", "@friend", build_issues=FINDINGS)]
    entry.group_issues = [dict(FINDINGS[0], who_label="Slotted by", who=[["1", ""], ["2", ""]])]
    entry.tracked = [{"name": "Major Force", "kind": "uptime", "scope": "group", "text": "Major Force:17%",
                      "uptime_pct": 17.0, "shown": True, "intervals": [
                          {"start_ms": 10_000, "end_ms": 20_000, "source": "@friend", "target": "@me"}]}]
    entry.pen_crit = _pen_crit()
    entry.events = EventRecorder().fight_events(0, MINUTE)  # so a moment has its link
    return entry


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class PopupsTestCase(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    @contextlib.contextmanager
    def _window(self, *entries):
        """The main window shown and active, with *entries* in its list, the
        last on the page, and a release on offer."""
        from PySide6.QtTest import QTest

        from app_config import AppConfig
        from gui.main_window import MainWindow
        from update_check import UpdateInfo
        config = AppConfig(path=self.root / "config.json")
        config.set("log_path", str(self.root / "Encounter.log"))
        config.set("update.check_enabled", False)
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        try:
            win.show()
            win.activateWindow()
            self.assertTrue(QTest.qWaitForWindowActive(win, 2000))
            _app.processEvents()  # the worker's startup signals, before the fights
            win._on_update_available(UpdateInfo(
                version="9.9.9", tag="v9.9.9", installer_url="", installer_name="", published="2026-10-26T00:23:57Z",
                notes="## What's Changed\n" + "* A change in a line of its own\n" * 40,
                page_url="https://example.invalid/releases/v9.9.9"))
            for entry in entries or (_entry(),):
                win._on_fight_completed(entry)
            yield win
        finally:
            while (popup := QApplication.activePopupWidget()) is not None:
                popup.close()
            win.set_text_size(100)
            win.close()

    def _opened(self, win, name, pos=None):
        """The pop-up *name* opened at *pos*, or the corner of *win*."""
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QCursor

        from group_issues import GROUP_KEY
        pos = pos or win.mapToGlobal(QPoint(0, 0))
        QCursor.setPos(pos)
        if name in ("a player's build issues", "the group's build issues"):
            win.fight_view.issues_requested.emit(GROUP_KEY if "group" in name else "2")
        elif name == "the release notes":
            win._show_update_notes()
        else:
            win.timeline_strip.show_summary(name, pos, at_ms=15_000)
        popup = QApplication.activePopupWidget()
        self.assertIsNotNone(popup, name)
        return popup

    def _assert_whole(self, popup, scrolls=False):
        """*popup* is on the screen, and each of its texts has the room it
        needs and no more, with nothing drawn over it. *scrolls*: it is
        higher than the screen, and its foot can be scrolled to."""
        from PySide6.QtWidgets import QLabel, QScrollArea
        _app.processEvents()
        area = popup.screen().availableGeometry()
        # Offscreen a window has an edge of 2 px of its own
        self.assertTrue(area.adjusted(-2, -2, 2, 2).contains(popup.geometry()), popup.geometry())
        parts = [part for part in popup.findChildren(QLabel) + popup.findChildren(QTextBrowser)
                 if part.isVisible()]
        parts.sort(key=lambda part: part.mapTo(popup, part.rect().topLeft()).y())
        foot = None
        for part in parts:
            need = part.height()
            if isinstance(part, QLabel):
                need = part.heightForWidth(part.width()) if part.wordWrap() else part.sizeHint().height()
            top = part.mapTo(popup, part.rect().topLeft()).y()
            self.assertEqual(part.height(), need, type(part).__name__)
            self.assertTrue(foot is None or top >= foot, (type(part).__name__, top, foot))
            foot = top + part.height()
        end = foot + parts[-1].parentWidget().layout().contentsMargins().bottom() + popup.frameWidth()
        if (scroll := popup.findChild(QScrollArea)) is not None:
            self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)
            down = scroll.verticalScrollBar()
            self.assertEqual(down.maximum() > 0, scrolls, popup.geometry())
            end -= down.maximum() - down.value()  # still below the edge
        self.assertEqual(end, popup.height())


class TestItsFight(PopupsTestCase):
    """Its words are made as it opens, and its link goes to the events of
    the fight on the page."""

    ROWS = ("Major Force", "Armour", "Crit damage")
    ISSUES = ("a player's build issues", "the group's build issues")
    OF_A_FIGHT = ROWS + ISSUES

    def _after(self, change, left=(), names=OF_A_FIGHT):
        """*names* opened over the newest fight, all at once, which a reader
        cannot do, and *change*, given the window and that fight, made:
        those in *left*, and no others, are open still."""
        with self._window(_entry(), _entry()) as win:
            popups = {name: self._opened(win, name) for name in names}
            change(win, win.history_list.current_entry())
            self.assertEqual({name for name, popup in popups.items() if popup.isVisible()}, set(left))

    def test_the_next_fight_closes_it(self):
        """The page follows the live log, with nobody clicking anything. The
        words of the two are the same here, but not the fight of the link."""
        self._after(lambda win, entry: win._on_fight_completed(_entry()))

    def test_a_review_that_has_loaded_closes_it(self):
        self._after(lambda win, entry: win._on_review_loaded("a.log", [_entry()]))

    def test_a_replay_of_the_session_closes_it(self):
        """Settings saved: the list is emptied, and the page with it."""
        self._after(lambda win, entry: win._on_monitoring_restarting())

    def _written_again(self, left, **values):
        """The fight on the page, the same entry with other *values*."""
        def change(win, entry):
            for name, value in values.items():
                setattr(entry, name, value)
            win._on_fight_updated(entry)
        self._after(change, left=left)

    def test_a_fight_that_goes_on_closes_its_rows(self):
        """The game had cut it in two: the uptimes are of a longer fight."""
        self._written_again(("Armour", "Crit damage", *self.ISSUES), duration_s=90.0)

    def test_a_group_that_fights_on_closes_its_armour_and_crit(self):
        """After the fight's end, which stays where it was."""
        self._written_again(("Major Force", *self.ISSUES), pen_crit=_pen_crit(armour_left=9000, crit=43.0))

    def test_a_row_that_is_gone_closes_its_popup(self):
        self._written_again(("Armour", "Crit damage", *self.ISSUES), tracked=[])
        self._written_again(("Major Force", *self.ISSUES), pen_crit=None)

    def test_other_build_issues_close_theirs(self):
        one_less = [_player("1", "@me"), _player("2", "@friend", build_issues=FINDINGS[:1])]
        self._written_again((*self.ROWS, "the group's build issues"), players=one_less)
        self._written_again(self.ROWS, players=one_less[:1])  # whom the group's named
        self._written_again((*self.ROWS, "a player's build issues"), group_issues=[])

    def test_a_death_logged_late_leaves_it_open(self):
        self._written_again(self.OF_A_FIGHT, deaths=1)

    def test_an_older_fights_stays_as_the_next_one_ends(self):
        """The page does not leave a fight that was picked."""
        with self._window(_entry(), _entry()) as win:
            win.history_list.select_fight(0)
            picked = win.history_list.current_entry()
            popups = [self._opened(win, name) for name in self.OF_A_FIGHT]
            win._on_fight_completed(_entry())
            self.assertIs(win.history_list.current_entry(), picked)
            self.assertTrue(all(popup.isVisible() for popup in popups))

    def test_the_release_notes_stay(self):
        """They are of no fight."""
        notes = ("the release notes",)
        self._after(lambda win, entry: win._on_fight_completed(_entry()), left=notes, names=notes)


class TestSize(PopupsTestCase):
    """The size was worked out once, as one opened."""

    NAMES = (*TestItsFight.OF_A_FIGHT, "the release notes")

    def _assert_same(self, geometry, other):
        self.assertEqual(geometry.size(), other.size())
        # The edge again: a window shown already is moved without it
        self.assertLessEqual((geometry.topLeft() - other.topLeft()).manhattanLength(), 4)

    def test_it_grows_and_shrinks_with_the_text(self):
        """Ctrl+= and Ctrl+0 work while one is up, and it is as if it had
        been opened at the new size, where it was asked to. The release
        notes keep the height of the notes themselves, which scroll."""
        def popups(win):
            return {name: self._opened(win, name) for name in self.NAMES}

        with self._window() as win:
            opened = popups(win)
            before = {name: popup.geometry() for name, popup in opened.items()}
            for pct in (110, 150, 130):
                win.set_text_size(pct)
                for name, popup in opened.items():
                    with self.subTest(name, pct=pct):
                        self.assertTrue(popup.isVisible())
                        self._assert_whole(popup)
            grown = {name: popup.geometry() for name, popup in opened.items()}
            win.set_text_size(100)
            _app.processEvents()
            for name, popup in opened.items():
                with self.subTest(name, pct=100):
                    self._assert_same(popup.geometry(), before[name])
                    popup.close()
            win.set_text_size(130)
            for name, popup in popups(win).items():
                if name != "the release notes":
                    with self.subTest(name, opened_at=130):
                        self._assert_same(popup.geometry(), grown[name])

    def test_it_opens_where_it_was_asked_to(self):
        """And is not seen anywhere else first."""
        from PySide6.QtCore import QEvent, QObject, QPoint

        class Moves(QObject):
            def eventFilter(self, watched, event):
                if event.type() == QEvent.Move and watched.isVisible():
                    seen.append(watched.pos())
                return False

        with self._window() as win:
            area = win.screen().availableGeometry()
            asked = area.center() / 4
            for name in ("Major Force", "the release notes"):
                for pos in (asked, area.bottomRight(), area.topLeft() - QPoint(40, 40)):
                    with self.subTest(name, pos=pos):
                        seen, moves = [], Moves()
                        _app.installEventFilter(moves)
                        try:
                            popup = self._opened(win, name, pos)
                        finally:
                            _app.removeEventFilter(moves)
                        if pos == asked:
                            self.assertLessEqual((popup.pos() - pos).manhattanLength(), 4)
                        self._assert_whole(popup)
                        self.assertEqual([at for at in seen if at != popup.pos()], [])
                        popup.close()

    def test_a_timelines_popup_is_pulled_onto_the_screen(self):
        """As the others were: the Armour row's, clicked near the right edge,
        lay for the most part beside the screen. It goes back where it was
        clicked as it gets smaller again."""
        with self._window() as win:
            area = win.screen().availableGeometry()
            for name in ("Major Force", "Armour"):
                popup = self._opened(win, name, area.bottomRight())
                self._assert_whole(popup)
                before = popup.geometry()
                win.set_text_size(130)
                self._assert_whole(popup)
                win.set_text_size(100)
                _app.processEvents()
                self._assert_same(popup.geometry(), before)
                popup.close()

    def _long(self, reaches):
        """A pop-up of build issues whose text *reaches*(its height, the
        screen's)."""
        from gui.build_issues_popup import BuildIssuesPopup
        height = _app.primaryScreen().availableGeometry().height()
        times = 10
        while True:
            popup = BuildIssuesPopup("a long rule's sentence " * times)
            if reaches(popup.label.heightForWidth(popup.label.width()), height):
                self.addCleanup(popup.close)
                return popup
            popup.close()
            times += 5

    def test_a_long_text_has_more_than_two_thirds_of_the_screen(self):
        """Where QWidget.adjustSize stops, and cut the last lines off."""
        from PySide6.QtCore import QPoint
        popup = self._long(lambda need, height: need > 0.75 * height)
        popup.show_at(QPoint(0, 0))
        self._assert_whole(popup)

    def test_one_higher_than_the_screen_scrolls(self):
        """By the wheel and the keys: a row's in a fight with 12 players is
        1,154 px high at 200%."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        from gui import text_size
        popup = self._long(lambda need, height: need > 1.5 * height)
        popup.show_at(QPoint(0, 0))
        self._assert_whole(popup, scrolls=True)
        foot = popup.label.rect().bottomLeft()
        self.assertGreater(popup.label.mapTo(popup, foot).y(), popup.height())
        for _ in range(4):
            QTest.keyClick(popup.focusWidget() or popup, Qt.Key_PageDown)
        self.assertLess(popup.label.mapTo(popup, foot).y(), popup.height())
        # A reader who is on a link of the text stays there
        popup.label.setFocus()
        self.addCleanup(text_size.apply, 100)
        text_size.apply(110)
        self._assert_whole(popup, scrolls=True)
        self.assertIs(popup.focusWidget(), popup.label)
        QTest.keyClick(popup.label, Qt.Key_Escape)
        self.assertFalse(popup.isVisible())

    def test_the_scroll_area_is_not_seen(self):
        """The look of a pop-up is its frame's: Windows 11's paints one
        lighter than a window, and a scroll area paints a window's."""
        from PySide6.QtWidgets import QFrame, QScrollArea
        with self._window() as win:
            for name in ("Major Force", "a player's build issues", "the release notes"):
                scroll = self._opened(win, name).findChild(QScrollArea)
                self.assertEqual(scroll.frameShape(), QFrame.NoFrame)
                for part in (scroll, scroll.viewport(), scroll.widget()):
                    self.assertFalse(part.autoFillBackground(), (name, part))


class TestEsc(PopupsTestCase):
    """A click on the timeline or on the ⓘ of an update leaves the cursor in
    the search field, whose own Esc came first."""

    NAMES = ("Major Force", "a player's build issues", "the release notes")

    def test_it_closes_the_popup_and_then_clears_the_search(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        for name in self.NAMES:
            with self.subTest(name), self._window() as win:
                field = win.search_field
                field.setFocus()
                field.setText("force")
                popup = self._opened(win, name)
                self.assertIs(QApplication.focusWidget(), field)
                QTest.keyClick(popup, Qt.Key_Escape)
                self.assertIsNone(QApplication.activePopupWidget())
                self.assertEqual(field.text(), "force")
                QTest.keyClick(field, Qt.Key_Escape)
                self.assertEqual(field.text(), "")

    def test_it_closes_the_popup_whose_text_was_clicked(self):
        """The text has the focus then, and gets the key."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        for name in self.NAMES:
            with self.subTest(name), self._window() as win:
                win.search_field.setText("force")
                popup = self._opened(win, name)
                text = popup.notes if name == "the release notes" else popup.label
                text.setFocus()
                self.assertIs(popup.focusWidget(), text)
                QTest.keyClick(text, Qt.Key_Escape)
                self.assertIsNone(QApplication.activePopupWidget())
                self.assertEqual(win.search_field.text(), "force")

    def test_the_windows_other_keys_go_on_working(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        from gui import text_size
        with self._window() as win:
            popup = self._opened(win, "Major Force")
            QTest.keyClick(popup, Qt.Key_Equal, Qt.ControlModifier)
            self.assertEqual(text_size.percent(), 110)
            self.assertTrue(popup.isVisible())


if __name__ == "__main__":
    unittest.main()
