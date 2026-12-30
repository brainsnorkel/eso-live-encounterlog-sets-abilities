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
from types import SimpleNamespace
from unittest import mock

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
    def _window(self, *entries, notes=40):
        """The main window shown and active, with *entries* in its list, the
        last on the page, and a release on offer with so many lines of
        *notes*."""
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
                notes="## What's Changed\n" + "* A change in a line of its own\n" * notes,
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

    @staticmethod
    def _screens(*areas):
        """Screens of these *areas* for the pop-ups, the first the main one:
        this platform has one, of 800 by 800."""
        from PySide6.QtCore import QRect
        screens = [SimpleNamespace(availableGeometry=lambda area=area: QRect(area)) for area in areas]
        return mock.patch("gui.popup.QApplication", SimpleNamespace(
            primaryScreen=lambda: screens[0],
            screenAt=lambda pos: next((screen for screen in screens if screen.availableGeometry().contains(pos)), None)))

    def _assert_whole(self, popup, scrolls=False, area=None):
        """*popup* is on the screen, or in *area*, and each of its texts has
        the room it needs and no more, with nothing drawn over it. *scrolls*:
        it is higher than the screen, and its foot can be scrolled to."""
        from PySide6.QtWidgets import QLabel, QScrollArea

        from gui.update_popup import NOTES_MAX_HEIGHT
        _app.processEvents()
        area = area or popup.screen().availableGeometry()
        # Offscreen a window has an edge of 2 px of its own
        self.assertTrue(area.adjusted(-2, -2, 2, 2).contains(popup.geometry()), popup.geometry())
        parts = [part for part in popup.findChildren(QLabel) + popup.findChildren(QTextBrowser)
                 if part.isVisible()]
        parts.sort(key=lambda part: part.mapTo(popup, part.rect().topLeft()).y())
        foot = None
        for part in parts:
            if isinstance(part, QLabel):
                need = part.heightForWidth(part.width()) if part.wordWrap() else part.sizeHint().height()
                self.assertEqual(part.height(), need)
            elif part.height() != NOTES_MAX_HEIGHT:  # from where on the notes scroll
                blank = part.height() - part.document().size().height()
                self.assertTrue(0 <= blank < 2 * part.fontMetrics().lineSpacing(), blank)
            top = part.mapTo(popup, part.rect().topLeft()).y()
            self.assertTrue(foot is None or top >= foot, (type(part).__name__, top, foot))
            foot = top + part.height()
        end = foot + parts[-1].parentWidget().layout().contentsMargins().bottom() + popup.frameWidth()
        if (scroll := popup.findChild(QScrollArea)) is not None:
            self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)
            down = scroll.verticalScrollBar()
            self.assertEqual((down.maximum() > 0, down.isVisible()), (scrolls, scrolls), popup.geometry())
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

    def test_a_players_issues_link_to_the_set_they_name(self):
        """Its words are made in one place for opening it and for closing
        it, and that place has the links."""
        from gui.main_window import esohub_set_url
        page = esohub_set_url("Spell Power Cure")
        self.assertTrue(page)
        entry = _entry()
        entry.players[1]["build_issues"] = [dict(FINDINGS[0], set="Spell Power Cure")]
        with self._window(entry) as win:
            self.assertIn(page, self._opened(win, "a player's build issues").label.text())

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

    def test_a_reviews_stays_as_a_live_fight_ends(self):
        """Which goes into the live list, behind the review."""
        with self._window() as win:
            win._on_review_loaded("a.log", [_entry(), _entry()])
            popups = [self._opened(win, name) for name in self.OF_A_FIGHT]
            win._on_fight_completed(_entry())
            self.assertTrue(all(popup.isVisible() for popup in popups))
            win.back_to_live_action.trigger()
            self.assertFalse(any(popup.isVisible() for popup in popups))

    def test_light_and_dark_close_it(self):
        """Its text has the old one's colours: a link on the new background
        could hardly be read. Windows can change by itself, at sunset."""
        from PySide6.QtGui import QColor, QPalette
        dark = QPalette()
        for group in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
            dark.setColor(group, QPalette.Window, QColor("#1e1e1e"))
            dark.setColor(group, QPalette.WindowText, QColor("#eeeeee"))

        def turn(win, _entry):
            win.setPalette(dark)
            win._on_theme_maybe_changed()
            self.assertTrue(win._dark)
        self._after(turn)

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
        been opened at the new size, where it was asked to."""
        def popups(win):
            return {name: self._opened(win, name) for name in self.NAMES}

        with self._window(notes=4) as win:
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
                # The space between two notes is made with them, at the size
                # they were read at: 8 px less here
                if name != "the release notes":
                    with self.subTest(name, opened_at=130):
                        self._assert_same(popup.geometry(), grown[name])

    def _drawn(self, popup, words):
        """How wide *words* are drawn in a pop-up of build issues, and how
        high the line they are on is."""
        from PySide6.QtGui import QTextDocument
        _app.processEvents()
        page = popup.label.findChild(QTextDocument)
        found = page.find(words)
        self.assertFalse(found.isNull(), words)
        block = found.block()
        page.documentLayout().blockBoundingRect(block)  # lays the text out
        line = block.layout().lineForTextPosition(found.selectionStart() - block.position())
        left, right = (line.cursorToX(at - block.position()) for at in (found.selectionStart(), found.selectionEnd()))
        return right[0] - left[0] if isinstance(right, tuple) else right - left, line.height()

    def test_the_small_print_grows_with_the_rest(self):
        """The links of a player's findings, and the players a group finding
        names, had 7.65 points at every text size (issue #581): less than
        half of the rule over them at 200%, and the links are to be clicked.
        They stay the small print: 0.8 of the rule at every size."""
        entry = _entry()
        star = {"star": "Fighting Finesse", "star_url": "https://example.invalid/fighting-finesse"}
        entry.players[1]["build_issues"] = [dict(FINDINGS[0], **star)]
        with self._window(entry) as win:
            for name, small in (("a player's build issues", "Fighting"),
                                ("the group's build issues", "Slotted by")):
                popup = self._opened(win, name)
                widths, heights = {}, {}
                for pct in (100, 80, 150, 200):
                    win.set_text_size(pct)
                    self.assertTrue(popup.isVisible(), (name, pct))
                    widths[pct], heights[pct] = zip(self._drawn(popup, small), self._drawn(popup, "The rule behind"))
                popup.close()
                win.set_text_size(100)
                for pct in (80, 150, 200):
                    with self.subTest(name, pct=pct):
                        grown, rule = (now / before for now, before in zip(widths[pct], widths[100]))
                        # Whole pixels: 10 of them are 8, 14 and 19, and the rule's 12 are 10, 18 and 24
                        self.assertAlmostEqual(grown / rule, 1, delta=0.15)
                for pct, (print_, rule) in heights.items():
                    with self.subTest(name, height_at=pct):
                        # Lines of whole pixels, so not 0.8 to the letter
                        self.assertAlmostEqual(print_ / rule, 0.8, delta=0.1)

    def test_no_scroll_bar_flashes_up_as_it_grows(self):
        """The page and the frame grow in one go. The scroll area grew the
        page before, and was painted once with both bars over the text."""
        from PySide6.QtCore import QEvent, QObject
        from PySide6.QtWidgets import QScrollArea

        class Paints(QObject):
            def eventFilter(self, watched, event):
                if event.type() == QEvent.Paint:
                    painted.append(any(bar.isVisible() for bar in bars))
                return False

        with self._window() as win:
            for name in self.NAMES:
                popup = self._opened(win, name)
                scroll = popup.findChild(QScrollArea)
                bars, painted, paints = (scroll.verticalScrollBar(), scroll.horizontalScrollBar()), [], Paints()
                scroll.viewport().installEventFilter(paints)
                for pct in (110, 130, 150, 100):
                    win.set_text_size(pct)
                    _app.processEvents()
                self.assertIn(False, painted, name)
                self.assertNotIn(True, painted, name)
                popup.close()

    def test_the_release_notes_scroll_only_when_they_are_long(self):
        """The box round them, too, had the height it opened with: a line
        that took a second at 110% had it out of sight, and with the notes of
        0.78.0 it was 172 px at 150%."""
        from gui.update_popup import NOTES_MAX_HEIGHT
        seen = set()
        for lines in (1, 4, 12, 40):
            with self.subTest(lines=lines), self._window(notes=lines) as win:
                popup = self._opened(win, "the release notes")
                for pct in (110, 150, 200, 80, 100):
                    win.set_text_size(pct)
                    self._assert_whole(popup)
                    long = popup.notes.height() == NOTES_MAX_HEIGHT
                    down, across = popup.notes.verticalScrollBar(), popup.notes.horizontalScrollBar()
                    self.assertEqual((down.maximum() > 0, down.isVisible(), across.isVisible()),
                                     (long, long, False), pct)
                    seen.add((lines, long))
        self.assertLessEqual({(1, False), (40, True)}, seen)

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
                        first = popup.geometry()
                        self._assert_whole(popup)
                        self._assert_same(popup.geometry(), first)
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

    def test_it_stays_on_the_screen_it_was_asked_to_open_on(self):
        """The game may be on the main one, and the app on another."""
        from PySide6.QtCore import QRect
        main, other = QRect(0, 0, 1280, 680), QRect(-1000, -300, 1000, 700)
        with self._screens(main, other), self._window() as win:
            for name in ("Major Force", "Armour", "a player's build issues", "the release notes"):
                for area in (other, main):
                    for pos in (area.topLeft(), area.center(), area.bottomRight()):
                        with self.subTest(name, pos=pos):
                            popup = self._opened(win, name, pos)
                            self._assert_whole(popup, area=area)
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
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QScrollArea

        from gui import text_size
        popup = self._long(lambda need, height: need > 1.5 * height)
        popup.show_at(QPoint(0, 0))
        self._assert_whole(popup, scrolls=True)
        foot = popup.label.rect().bottomLeft()
        self.assertGreater(popup.label.mapTo(popup, foot).y(), popup.height())
        down = popup.findChild(QScrollArea).verticalScrollBar()
        for notches, there in ((-1, self.assertGreater), (1, self.assertEqual)):
            QTest.wheelEvent(popup.windowHandle(), QPointF(50, 50), QPoint(0, 120 * notches))
            _app.processEvents()
            there(down.value(), 0)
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

    def test_one_a_little_higher_than_the_screen_scrolls(self):
        """The scroll area had its page a bar wider than the pop-up wants
        it, saw that this takes a line less, and had no bar: the last lines
        could not be reached."""
        from PySide6.QtCore import QPoint, QRect

        from gui.build_issues_popup import BuildIssuesPopup

        def lines_less(popup, bar=14):
            width = popup.label.width()
            return popup.label.heightForWidth(width) - popup.label.heightForWidth(width + bar)

        text = next(text for text in ("a " * times for times in range(80, 2000))
                    if lines_less(BuildIssuesPopup(text)) > 0)
        popup = BuildIssuesPopup(text)
        line = lines_less(popup)
        popup.show_at(QPoint(0, 0))
        self._assert_whole(popup)
        need = popup.height()
        popup.close()
        for over in (0, 1, line // 2, line, 2 * line):
            area = QRect(0, 0, 800, need - over)
            with self.subTest(over=over), self._screens(area):
                popup = BuildIssuesPopup(text)
                popup.show_at(QPoint(0, 0))
                self._assert_whole(popup, scrolls=over > 0, area=area)
                popup.close()

    def test_one_wider_than_the_screen_scrolls_sideways(self):
        """The Armour row's is 1,060 px wide at 200%. The bar for that is
        under the last line, not over it."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QScrollArea

        from gui.timeline_strip import SummaryPopup
        popup = SummaryPopup("a line of a table " * 20)
        self.addCleanup(popup.close)
        popup.show_at(QPoint(0, 0))
        _app.processEvents()
        area, scroll = popup.screen().availableGeometry(), popup.findChild(QScrollArea)
        self.assertGreater(popup.label.width(), area.width())
        self.assertLessEqual(popup.width(), area.width())
        self.assertEqual(scroll.verticalScrollBar().maximum(), 0)
        QTest.keyClick(popup.focusWidget() or popup, Qt.Key_Right)
        self.assertGreater(scroll.horizontalScrollBar().value(), 0)

    def test_a_word_or_two_has_a_small_one(self):
        """A scroll area is never lower than its bars' buttons need."""
        from PySide6.QtCore import QPoint

        from gui.timeline_strip import SummaryPopup
        popup = SummaryPopup("0%")
        self.addCleanup(popup.close)
        popup.show_at(QPoint(0, 0))
        self._assert_whole(popup)

    def test_the_scroll_bar_has_the_room_it_takes(self):
        """The bar's own width is asked, not the style's for any bar: that
        one was 4 px too small on macOS offscreen, where Qt takes 72 dpi
        for a bar it is not told of, and the text scrolled sideways."""
        from PySide6.QtCore import QPoint
        popup = self._long(lambda need, height: need > 1.5 * height)
        popup.setStyleSheet("QScrollBar:vertical { width: 40px; }")
        popup.show_at(QPoint(0, 0))
        self._assert_whole(popup, scrolls=True)

    def test_the_scroll_area_is_not_seen(self):
        """The look of a pop-up is its frame's: Windows 11's paints one
        lighter than a window, and a scroll area paints a window's. Nor does
        it take the first Tab, which goes to the text."""
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QFrame, QScrollArea
        with self._window() as win:
            for name in ("Major Force", "a player's build issues", "the release notes"):
                popup = self._opened(win, name)
                self.assertEqual(popup.frameShape(), QFrame.StyledPanel)
                scroll = popup.findChild(QScrollArea)
                self.assertEqual(scroll.frameShape(), QFrame.NoFrame)
                self.assertEqual(scroll.focusPolicy(), Qt.NoFocus)
                for part in (scroll, scroll.viewport(), scroll.widget()):
                    self.assertFalse(part.autoFillBackground(), (name, part))


class TestTab(PopupsTestCase):
    """It goes from link to link of one text, which a scroll area takes for
    one place: it showed the middle of the text at the first Tab, and stayed
    there while the links went by above and below."""

    def _line(self, popup, words):
        """Where in *popup* the line of its text with *words* is: its top
        and its foot, by the same text laid out once more."""
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QTextDocument
        label, page = popup.label, QTextDocument()
        page.setDefaultFont(label.font())
        page.setDocumentMargin(0)
        page.setHtml(label.text())
        page.setTextWidth(label.width())
        found = page.find(words)
        block = found.block()
        top = page.documentLayout().blockBoundingRect(block).top()  # lays it out
        line = block.layout().lineForTextPosition(found.selectionStart() - block.position())
        top = label.mapTo(popup, QPoint(0, round(top + line.y()))).y()
        return top, top + round(line.height())

    def test_a_link_it_comes_to_is_in_view(self):
        """In the middle where it can be: what it belongs to is above it,
        and at the foot of the screen its hover text would cover it."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QScrollArea

        from gui.build_issues_popup import BuildIssuesPopup
        from gui.timeline_strip import SummaryPopup
        links = [f"link {nth}" for nth in range(1, 6)]
        lines = _app.primaryScreen().availableGeometry().height() // 30  # two screens, in the five
        html = "".join("<p>a rule</p><p>" + "a line<br>" * lines + f"<a href='https://example.invalid/{link[-1]}'>"
                       f"{link}</a></p>" for link in links)
        for make in (BuildIssuesPopup, SummaryPopup):
            with self.subTest(make.__name__):
                popup = make(html)
                self.addCleanup(popup.close)
                popup.show_at(QPoint(0, 0))
                self._assert_whole(popup, scrolls=True)
                down, middles = popup.findChild(QScrollArea).verticalScrollBar(), []
                QTest.keyClick(popup.focusWidget(), Qt.Key_Tab)  # to the text, and no link of it
                self.assertEqual((popup.focusWidget(), popup.label.selectedText()), (popup.label, ""))
                self.assertEqual(down.value(), 0)
                for key, reached in ((Qt.Key_Tab, links), (Qt.Key_Backtab, links[-2::-1])):
                    for link in reached:
                        was = down.value()
                        QTest.keyClick(popup.label, key)
                        self.assertEqual(popup.label.selectedText(), link)
                        top, foot = self._line(popup, link)
                        self.assertGreaterEqual(top, 0, link)
                        self.assertLessEqual(foot, popup.height(), link)
                        if down.value() not in (was, 0, down.maximum()):
                            self.assertAlmostEqual((top + foot) / 2, popup.height() / 2, delta=3)
                            middles.append(link)
                self.assertGreaterEqual(len(middles), 2, "one on the way down and one up")

    def test_it_does_not_scroll_a_text_whose_links_are_in_view(self):
        """Nor when it leaves the last of them."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QScrollArea

        from gui.build_issues_popup import BuildIssuesPopup
        lines = _app.primaryScreen().availableGeometry().height() // 8
        popup = BuildIssuesPopup("a line<br>" * 6 + "<a href='https://example.invalid/1'>one</a> and "
                                 "<a href='https://example.invalid/2'>two</a>" + "<br>a line" * lines)
        self.addCleanup(popup.close)
        popup.show_at(QPoint(0, 0))
        self._assert_whole(popup, scrolls=True)
        down = popup.findChild(QScrollArea).verticalScrollBar()
        for reached in ("", "one", "two", "", "one"):
            QTest.keyClick(popup.focusWidget(), Qt.Key_Tab)
            self.assertEqual((popup.label.selectedText(), down.value()), (reached, 0))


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

    def test_what_had_the_focus_has_it_again(self):
        """Also after one that outgrew the screen while it was up, and took
        the keys to scroll by: the page keeps the link Tab came to, and an
        empty search field its row, when it is a pop-up they lose the focus
        to, and not when it is anything else. The window is asked for its
        focus and not the application, which has none here on macOS: offscreen
        a pop-up is the active window there, and Qt goes by that one."""
        from PySide6.QtCore import QRect, Qt
        from PySide6.QtTest import QTest
        low = self._screens(QRect(0, 0, 800, 250))
        for grown in (False, True):
            with self.subTest("a link", grown=grown), low, self._window() as win:
                page = win.fight_view
                page.setFocus()
                while "issues/2" not in (page._tab_link() or [""])[0]:
                    QTest.keyClick(page, Qt.Key_Tab)
                link = page._tab_link()
                QTest.keyClick(page, Qt.Key_Return)
                self._outgrown(win, grown)
                self.assertEqual((win.focusWidget(), page._tab_link()), (page, link))
            with self.subTest("the search", grown=grown), low, self._window() as win:
                win.resize(620, 600)
                win._find()
                field = win.search_field
                self.assertTrue(win.fight_views.search_open())
                self._opened(win, "Major Force")
                self._outgrown(win, grown)
                self.assertTrue(win.fight_views.search_open())
                self.assertIs(win.focusWidget(), field)

    def _outgrown(self, win, grown):
        """The pop-up that is up closed by Esc, *grown* past the screen by
        then or not."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QScrollArea
        popup = QApplication.activePopupWidget()
        down = popup.findChild(QScrollArea).verticalScrollBar()
        self.assertEqual(down.maximum(), 0)
        if grown:
            win.set_text_size(200)
            _app.processEvents()
            self.assertGreater(down.maximum(), 0)
            QTest.keyClick(popup.focusWidget(), Qt.Key_Down)
            self.assertGreater(down.value(), 0)
        QTest.keyClick(popup, Qt.Key_Escape)
        self.assertIsNone(QApplication.activePopupWidget())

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
