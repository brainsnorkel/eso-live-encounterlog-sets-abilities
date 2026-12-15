#!/usr/bin/env python3
"""The fight list's rows as aligned columns (issue #375), offscreen: time,
name, result, (i), deaths, length and dps in slots that line up down the
list, quiet trash rows, the length giving way for the whole list at once,
and a hover on what a slot cuts short."""

import os
import unittest
from datetime import datetime
from itertools import pairwise

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

_app = None

# The order the columns are drawn in
COLUMNS = ["time", "name", "result", "mark", "dead", "length", "dps"]
THEMES = ((False, "#ffffff", "#000000", "#0067c0", "#003e92"),
          (True, "#2d2d2d", "#ffffff", "#4cc2ff", "#99ebff"))


def _at(*when):
    return datetime(*when)  # noqa: DTZ001  local, as the list's are


def _ensure_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _pull(outcome, health_left=None, boss="Lord Falgravn", **more):
    return dict({"boss": boss, "bosses": [boss], "outcome": outcome, "health_left": health_left,
                 "health": {}, "zone": "1196|VETERAN", "start_s": None, "end_s": None,
                 "continues": False, "cut": False, "went_on": False}, **more)


def _fight(name, pull=None, deaths=0, issues=False, stamp="2026-10-11 19:07:01", length=145.4,
           dps=546800.0, boss_dps=0.0):
    from fight_history import FightHistoryEntry
    entry = FightHistoryEntry()
    entry.boss_name = name
    entry.zone_name, entry.zone_id = "Kyne's Aegis", "1196"
    entry.difficulty, entry.is_vet = "VETERAN", True
    entry.timestamp = stamp
    entry.duration_s = length
    entry.group_dps, entry.group_boss_dps = dps, boss_dps
    entry.pull = pull
    entry.deaths = deaths
    entry.players = [{"role": "D", "name": "@me", "class_abbr": "NB", "unit_id": "1",
                      "build_issues": [{"title": "No food", "name": "food"}] if issues else []}]
    return entry


def _mixed():
    """A block with one of every kind of row."""
    return [
        _fight("Half-Giant Raider", issues=True, deaths=2, length=41, dps=612300.0),
        _fight("Vampire Foot Soldier", length=8, dps=1_710_000.0),
        _fight("Yandir the Butcher", _pull("wipe", 37.0, "Yandir the Butcher"), deaths=12,
               issues=True),
        _fight("Yandir the Butcher", _pull("kill", 0.0, "Yandir the Butcher"), dps=950.0),
        _fight("Lord Falgravn", _pull("wipe", 100.0), deaths=93, length=3599),
        _fight("Count Ryelaz and Zilyesset", _pull("wipe", 34.0, "Zilyesset"), issues=True),
    ]


class TestShortForms(unittest.TestCase):
    """What a slot writes for a value wider than it."""

    def test_the_verdict_is_the_word_and_the_percentage(self):
        from gui.fight_columns import short_verdict
        for pull, text in (
                (None, ""),
                (_pull("kill", 0.0), "Kill"),
                (_pull("wipe", 37.0), "Wipe 37%"),
                (_pull("wipe", 100.0), "Wipe 100%"),
                (_pull("wipe", 8.1), "Wipe 8.1%"),
                (_pull("wipe", None), "Wipe"),
                (_pull("left", 84.0), "Left 84%"),
                (_pull("unseen", 31.0, went_on=True), "Lost 31%"),
                (_pull("unseen", 63.0, cut=True), "Cut 63%"),
                (_pull("stopped", 100.0), "Stop 100%"),
                (_pull("stopped", 45.0, cut=True), "Cut 45%"),
                (_pull("wipe", 34.0, "Zilyesset"), "Wipe 34%")):
            self.assertEqual(short_verdict(pull), text)

    def test_a_fight_with_no_pull_the_log_stopped_in_says_so(self):
        """In the copy, on the fight and in the player and replay windows'
        titles (issue #474); not of a fight that ended."""
        _ensure_app()
        from gui.fight_columns import short_result
        from gui.fight_render import render_html, summary_line
        from gui.player_window import fight_line
        from gui.positions_window import header_line
        stopped, ended = _fight("Dreadsail Deckhand"), _fight("Dreadsail Deckhand")
        stopped.log_stopped = True
        self.assertEqual((short_result(stopped), short_result(ended)), ("Stop", ""))
        for text in (summary_line, fight_line, header_line):
            self.assertIn(" · Logging stopped · ", text(stopped), text.__name__)
            self.assertNotIn("Logging stopped", text(ended), text.__name__)
        self.assertIn("Logging stopped · ", render_html(stopped, False))
        self.assertNotIn("Logging stopped", render_html(ended, False))

    def test_the_last_of_a_bosss_health_is_never_written_as_none(self):
        """'Wipe 0.04%' is wider than 'Wipe 100%', which the slot is
        measured for."""
        from gui.fight_columns import short_verdict
        self.assertEqual(short_verdict(_pull("wipe", 0.04)), "Wipe 0.1%")
        self.assertEqual(short_verdict(_pull("wipe", 0.52)), "Wipe 0.5%")
        self.assertEqual(short_verdict(_pull("wipe", 0.97)), "Wipe 1.0%")
        self.assertEqual(short_verdict(_pull("wipe", 0.0)), "Wipe 0%")

    def test_a_length_of_100_minutes_and_more_has_hours(self):
        from gui.fight_columns import short_length
        for seconds, text in ((8, "8s"), (145.4, "2:25"), (5999.4, "99:59"), (5999.6, "1h40"),
                              (6000, "1h40"), (7500, "2h05"), (0, "0s")):
            self.assertEqual(short_length(seconds), text)

    def test_a_dps_has_four_figures_at_most(self):
        from gui.fight_columns import short_dps
        for dps, text in ((950, "950"), (25_240, "25.2k"), (546_800, "546.8k"),
                          (999_960, "1.00M"), (1_710_000, "1.71M"), (12_340_000, "12.3M"),
                          (123_400_000, "123M"), (0, "0"), (None, "0")):
            self.assertEqual(short_dps(dps), text)

    def test_the_hover_of_a_time(self):
        """A fight's end is its start and its length: when the app built
        the entry is, in a review, when the log was replayed."""
        from gui.fight_columns import time_hover
        entry = _fight("Yandir the Butcher", stamp="2026-10-11 23:58:30", length=145.4)
        self.assertEqual(
            time_hover(entry, _at(2026, 10, 12, 0, 4, 0)),
            "Sun 11 Oct 2026, 23:58:30 to 00:00:55\nLength 2:25, ended 3m ago")
        self.assertEqual(
            time_hover(entry, _at(2026, 10, 14, 9, 0, 0)).splitlines()[1],
            "Length 2:25, ended 2d ago")
        # A clock put back since: no fight ended in the future
        self.assertEqual(
            time_hover(entry, _at(2026, 10, 11, 12, 0, 0)).splitlines()[1],
            "Length 2:25")
        entry.timestamp = "Unknown Time"
        self.assertEqual(time_hover(entry), "Start not known\nLength 2:25")

    def test_the_hover_of_a_time_the_log_stopped_in(self):
        """A fight the log stopped in did not end (issue #474)."""
        from gui.fight_columns import time_hover
        entry = _fight("Dreadsail Deckhand", stamp="2026-10-11 23:58:30", length=145.4)
        entry.log_stopped = True
        self.assertEqual(
            time_hover(entry, _at(2026, 10, 12, 0, 4, 0)),
            "Sun 11 Oct 2026, 23:58:30 to 00:00:55\nLength 2:25, logging stopped 3m ago")

    def test_the_hover_of_a_dps(self):
        from gui.fight_columns import dps_hover
        self.assertEqual(dps_hover(_fight("Harpy", dps=12_340_000.0)), "Group dps 12.34M")
        self.assertEqual(
            dps_hover(_fight("Yandir the Butcher", _pull("kill"), boss_dps=498_100.0)),
            "Group dps 546.8k, boss dps 498.1k")

    def test_a_dps_reads_the_same_in_the_row_and_its_hover(self):
        from gui.fight_columns import dps_hover
        self.assertEqual(dps_hover(_fight("Yandir", _pull("kill"), dps=999_960.0,
                                          boss_dps=999_960.0)),
                         "Group dps 1.00M, boss dps 1.00M")

    def test_a_screen_reader_hears_the_deaths(self):
        from gui.fight_columns import fight_description
        self.assertEqual(fight_description(_fight("Harpy")), "")
        self.assertEqual(fight_description(_fight("Harpy", deaths=1)), "1 death")
        self.assertEqual(fight_description(_fight("Harpy", deaths=12, issues=True)),
                         "12 deaths. Possible build issues: 1 player")


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class ColumnsCase(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from gui.fight_list import FightList
        self.list = FightList()
        self.addCleanup(self.list.deleteLater)
        self.addCleanup(self.list.close)

    def _show(self, fights, width=480, height=400):
        self.list.set_fights(fights)
        self.list.resize(width, height)
        self.list.show()
        self._pump()

    def _pump(self):
        for _ in range(4):
            _app.processEvents()

    def _resize_view(self, width, height=400):
        """The list, its viewport *width* wide."""
        for _ in range(3):
            self.list.resize(self.list.width() + width - self.list.viewport().width(), height)
            self._pump()
        self.assertEqual(self.list.viewport().width(), width)

    def _cells(self, i):
        """The *i*-th fight's drawn cells, as {column: (text, rect)}."""
        return {column: (text, rect) for column, text, rect, _font
                in self.list.cells(self.list.row(self.list.fight_item(i)))}

    def _least(self):
        """The narrowest viewport the columns fit, in this system's font."""
        return self.list.sizeHintForIndex(self.list.indexFromItem(self.list.fight_item(0))).width()

    def _hover(self, pos):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QHelpEvent
        event = QHelpEvent(QEvent.ToolTip, pos, self.list.viewport().mapToGlobal(pos))
        QApplication.sendEvent(self.list.viewport(), event)
        return self.list.current_tooltip


class TestColumns(ColumnsCase):

    def test_what_each_column_says(self):
        self._show(_mixed(), width=900)
        self.assertEqual({column: text for column, (text, _) in self._cells(2).items()},
                         {"time": "19:07", "name": "Yandir the Butcher", "result": "Wipe 37%",
                          "mark": "ⓘ", "dead": "☠12", "length": "2:25", "dps": "546.8k"})
        # An empty slot: no verdict, no finding, no deaths
        self.assertEqual({column: text for column, (text, _) in self._cells(1).items()},
                         {"time": "19:07", "name": "Vampire Foot Soldier", "length": "8s",
                          "dps": "1.71M"})
        self.assertEqual(self._cells(5)["result"][0], "Wipe 34%")

    def test_only_a_name_is_ever_cut_short(self):
        """Segoe UI's widths are fractions of a pixel: cut to a slot of whole
        ones, every time read '19:…' in the installed look, and none did
        in this test's font, whose widths are whole. Deaths too many for
        their slot in any font stand in for it."""
        self._show([_fight("A name with no end to it " * 20, _pull("wipe", 100.0), deaths=120,
                           length=6000)], width=900)
        self.assertEqual({column: text for column, (text, _) in self._cells(0).items()
                          if column != "name"},
                         {"time": "19:07", "result": "Wipe 100%", "dead": "☠120",
                          "length": "1h40", "dps": "546.8k"})

    def test_the_widest_values_do_not_run_into_the_column_before(self):
        """Only a death count of three digits is wider than its slot, by a
        digit, and has the space before it to run into."""
        from PySide6.QtGui import QFontMetrics
        self._show([_fight("Yandir", _pull("kill"), deaths=120, length=seconds, dps=888_800.0,
                           issues=True) for seconds in (5999, 6000, 35999)], width=900)
        for i in range(3):
            for column, text, rect, font in self.list.cells(
                    self.list.row(self.list.fight_item(i))):
                metrics = QFontMetrics(font)
                digit = metrics.horizontalAdvance("8") + 1
                self.assertLessEqual(metrics.horizontalAdvance(text) - rect.width(),
                                     digit if column == "dead" else 0, (column, text))

    def test_the_columns_line_up_down_the_list(self):
        self._show(_mixed(), width=900)
        for width in (self._least(), 900):
            self._resize_view(width)
            cells = [self._cells(i) for i in range(len(_mixed()))]
            for column in COLUMNS if width == 900 else [c for c in COLUMNS if c != "length"]:
                rects = [each[column][1] for each in cells if column in each]
                self.assertEqual(len({rect.left() for rect in rects}), 1, column)
                if column != "name":  # it runs on through an empty result
                    self.assertEqual(len({rect.right() for rect in rects}), 1, column)

    def test_the_row_is_drawn_in_its_slots_and_nowhere_else(self):
        """Read from the picture: the middle of the space between two
        columns has the row's own ground on every row, at every width and
        text size, and the figures end where their slot ends."""
        from gui import text_size
        before = text_size.percent()
        self.addCleanup(text_size.apply, before)
        for percent in (100, 150, 200):
            text_size.apply(percent)
            self._show(_mixed(), width=900)
            least = self._least()
            for width in (least, least + 40, least + 200):
                self._resize_view(width)
                image = self.list.viewport().grab().toImage()
                for i in range(len(_mixed())):
                    cells = self._cells(i)
                    drawn = [column for column in COLUMNS if column in cells]
                    ground = image.pixelColor(width - 2, cells["time"][1].center().y())
                    for left, right in pairwise(drawn):
                        a, b = cells[left][1], cells[right][1]
                        self.assertGreater(b.left() - a.right(), 4, (left, right, percent))
                        middle = (a.right() + b.left()) // 2
                        for x in (middle, middle + 1):
                            for y in range(a.top(), a.bottom() + 1):
                                self.assertEqual(image.pixelColor(x, y), ground,
                                                 (left, right, i, width, percent))
                    self.assertLess(cells["dps"][1].right(), width)

    def test_a_trash_name_runs_on_through_the_empty_result(self):
        self._show([_fight("Ghastly Ghoul of the Very Long Name"), _fight("Yandir", _pull("kill"))])
        self.assertEqual(self._cells(0)["name"][1].right(), self._cells(1)["result"][1].right())
        self.assertLess(self._cells(1)["name"][1].right(), self._cells(1)["result"][1].left())

    def test_the_length_gives_way_for_the_whole_list_at_once(self):
        from gui.fight_columns import NAME_FLOOR
        from gui.text_size import scaled_px
        self._show(_mixed(), width=900)
        least = self._least()
        seen = []
        for width in range(least, least + 80, 4):
            self._resize_view(width)
            cells = [self._cells(i) for i in range(len(_mixed()))]
            self.assertEqual(len({"length" in each for each in cells}), 1, width)
            self.assertGreaterEqual(cells[2]["name"][1].width(), scaled_px(NAME_FLOOR), width)
            seen.append("length" in cells[0])
        self.assertEqual(seen, sorted(seen))  # once there, it stays
        self.assertEqual({seen[0], seen[-1]}, {False, True})

    def test_the_list_scrolls_sideways_only_under_its_least_width(self):
        self._show([_fight("A boss with a very long name " * 12, _pull("wipe", 62.0), deaths=3)],
                   width=900)
        least = self._least()
        bar = self.list.horizontalScrollBar()
        self._resize_view(least)
        self.assertEqual(bar.maximum(), 0)
        at_least = self._cells(0)
        self._resize_view(least - 50)
        self.assertEqual(bar.maximum(), 50)
        # The columns keep their places in the row, which moves with the scroll
        self.assertEqual(self._cells(0)["dps"], at_least["dps"])
        bar.setValue(50)
        self.assertEqual(self._cells(0)["dps"][1].left(), at_least["dps"][1].left() - 50)
        self.assertLess(self._cells(0)["dps"][1].right(), self.list.viewport().width())

    def test_a_header_wider_than_the_list_takes_no_column_out_of_view(self):
        """Every row is as wide as the widest then; the columns keep to the
        list."""
        entry = _fight("Yandir", _pull("kill"))
        entry.zone_name = "A zone with a very long name " * 12
        self._show([entry], width=900)
        self.assertGreater(self.list.visualItemRect(self.list.item(1)).width(), 1200)
        dps = self._cells(0)["dps"][1]
        self.assertLess(dps.right(), self.list.viewport().width())
        self.assertGreater(dps.right(), self.list.viewport().width() - 20)

    def test_figures_end_where_their_column_ends(self):
        """Read from the picture: '8s' under '59:59', '950' under '888.8k'
        and one digit of deaths under two."""
        from PySide6.QtGui import QColor
        self._show([_fight("Harpy", deaths=8, length=8, dps=950.0),
                    _fight("Harpy", deaths=88, length=3599, dps=888_800.0)], width=900)
        image = self.list.viewport().grab().toImage()

        def ink(rect):
            ground = image.pixelColor(rect.right() + 3, rect.center().y())
            xs = [x for x in range(rect.left() - 2, rect.right() + 3)
                  if any(QColor(image.pixel(x, y)) != ground
                         for y in range(rect.top(), rect.bottom() + 1))]
            return min(xs), max(xs)

        for column in ("dead", "length", "dps"):
            short, full = (ink(self._cells(i)[column][1]) for i in (0, 1))
            self.assertAlmostEqual(short[1], full[1], delta=2, msg=column)
            self.assertGreater(short[0], full[0] + 3, column)

    def test_a_result_row_that_ends_out_of_view_has_a_hover(self):
        """A long header makes every row as wide as itself: the style has no
        need to cut the line then, and the list's edge does."""
        from PySide6.QtCore import QPoint

        from gui.fight_list import INSTANCE_CUE, KIND_ROLE, RESULT
        entry = _fight("Yandir", _pull("kill"))
        entry.zone_name = "A zone with a very long name " * 12
        entry.trial_result = {"trial_id": 12, "name": "A trial with a long name",
                              "is_vet": True, "duration_ms": 1351407, "score": 253117,
                              "vitality": 35, "vitality_max": 36}
        self._show([entry], width=900)
        item = next(self.list.item(row) for row in range(self.list.count())
                    if self.list.item(row).data(KIND_ROLE) == RESULT)
        rect = self.list.visualItemRect(item)
        self.assertGreater(rect.width(), 1200)

        def hover():
            return self._hover(QPoint(40, self.list.visualItemRect(item).center().y()))

        self.assertEqual(hover(), INSTANCE_CUE)
        whole = self.list.fontMetrics().horizontalAdvance(item.text())
        self._resize_view(whole - 20)
        self.assertEqual(hover(), f"{item.text()}\n{INSTANCE_CUE}")
        # Nor is it whole with its start scrolled out of view
        self._resize_view(900)
        self.list.horizontalScrollBar().setValue(60)
        self.assertEqual(hover(), f"{item.text()}\n{INSTANCE_CUE}")

    def test_a_run_and_a_result_row_never_widen_the_list(self):
        from gui.fight_list import KIND_ROLE, RESULT, RUN
        fights = [_fight("Yandir the Butcher", _pull("wipe", 37.0, "Yandir the Butcher"))
                  for _ in range(5)]
        fights[-1].trial_result = {"trial_id": 12, "name": "A trial with a long name " * 9,
                                   "is_vet": True, "duration_ms": 1351407, "score": 253117,
                                   "vitality": 35, "vitality_max": 36}
        self._show(fights, width=900)
        self._resize_view(self._least())
        self.assertEqual(self.list.horizontalScrollBar().maximum(), 0)
        # Each is cut with the whole of it in its hover
        seen = []
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item.data(KIND_ROLE) in (RUN, RESULT):
                seen.append(item.data(KIND_ROLE))
                hover = self._hover(self.list.visualItemRect(item).center())
                self.assertEqual(hover.splitlines()[0], item.text())
        self.assertEqual(seen, [RUN, RESULT])

    def test_a_time_stays_a_time_past_midnight_and_a_dash_without_one(self):
        self._show([_fight("Harpy", stamp="2026-10-11 23:58:59"),
                    _fight("Harpy", stamp="2026-10-12 00:02:00"),
                    _fight("Harpy", stamp="Unknown Time")])
        self.assertEqual([self._cells(i)["time"][0] for i in range(3)], ["23:58", "00:02", "–"])
        self.assertEqual(self.list.item(0).text(), "Kyne's Aegis · Veteran · 11 Oct–12 Oct")

    def test_a_fight_the_group_fought_on_is_drawn_anew(self):
        """waiting_hits.FOUGHT_ON_SLOTS: it can become a boss pull."""
        entry = _fight("Harpy")
        self._show([entry])
        self.list.resize(900, 400)
        self.assertNotIn("result", self._cells(0))
        entry.boss_name, entry.pull, entry.deaths = "Lord Falgravn", _pull("wipe", 62.0), 4
        self.list.update_fight(entry)
        cells = self._cells(0)
        self.assertEqual([cells[column][0] for column in ("name", "result", "dead")],
                         ["Lord Falgravn", "Wipe 62%", "☠4"])
        # A count that changes nothing in the row's text
        entry.deaths = 5
        self.list.update_fight(entry)
        self.assertEqual(self._cells(0)["dead"][0], "☠5")

    def test_the_rows_text_is_still_the_whole_line(self):
        """Typing a boss's first letters jumps to its row."""
        from PySide6.QtTest import QTest
        self._show(_mixed())
        self.assertEqual(self.list.fight_item(2).text(),
                         "Yandir the Butcher ☠ ⓘ · Wipe 37% · 2:25 · 546.8k gdps · 2026-10-11 19:07:01")
        self.list.select_fight(0)
        QTest.keyClicks(self.list, "Lord")
        self.assertEqual(self.list.current_entry().boss_name, "Lord Falgravn")


class TestNothingBesideTheDps(ColumnsCase):
    """From 0.60.0 until issue #459 a boss pull had a bar there."""

    def _fights(self):
        return [_fight("Harpy", dps=900_000.0),
                _fight("Yandir", _pull("kill"), dps=400_000.0, boss_dps=300_000.0),
                _fight("Vrol", _pull("wipe", 50.0, "Vrol"), dps=200_000.0)]

    def test_the_dps_is_the_last_column_on_every_row(self):
        """Laid out so, and read from the picture: the ground alone from the
        dps to the list's edge, on a boss's row as on a trash row."""
        from gui.text_size import scaled_px
        self._show(self._fights(), width=900)
        image = self.list.viewport().grab().toImage()
        edge = self.list.viewport().width()
        for i in range(3):
            cells = self._cells(i)
            self.assertEqual(list(cells)[-1], "dps", i)
            dps = cells["dps"][1]
            self.assertLessEqual(edge - dps.right(), scaled_px(8), i)
            beside = {image.pixelColor(x, y).name() for x in range(dps.right() + 2, edge - 2)
                      for y in range(dps.top() + 2, dps.bottom() - 1)}
            self.assertEqual(len(beside), 1, (i, beside))

    def test_the_length_needs_room_for_itself_alone(self):
        """What brings it back in the default window's list."""
        from gui.fight_columns import GAP
        from gui.text_size import scaled_px
        self._show(self._fights(), width=900)
        room = self._cells(1)["length"][1].width() + scaled_px(GAP)
        least = self._least()
        for width, shown in ((least + room, True), (least + room - 1, False)):
            self._resize_view(width)
            self.assertEqual(["length" in self._cells(i) for i in range(3)], [shown] * 3, width)

    def test_the_dps_hover_compares_with_no_other_pull(self):
        self._show(self._fights(), width=900)
        for i, text in enumerate(("Group dps 900.0k", "Group dps 400.0k, boss dps 300.0k",
                                  "Group dps 200.0k, boss dps 0")):
            self.assertEqual(self._hover(self._cells(i)["dps"][1].center()), text)

    def test_a_new_best_pull_paints_the_rows_above_as_they_were(self):
        self._show(self._fights(), width=900)
        rows = [self.list.visualItemRect(self.list.fight_item(i)) for i in range(3)]
        before = self.list.viewport().grab().toImage()
        self.list.add_fight(_fight("Falgravn", _pull("kill"), dps=800_000.0))
        self._pump()
        after = self.list.viewport().grab().toImage()
        for i, row in enumerate(rows):
            self.assertEqual(before.copy(row), after.copy(row), i)

    def test_a_dps_stays_as_listed_until_the_fight_is_updated(self):
        """The engine writes a listed fight's new figures on its own thread,
        before the list is told."""
        fights = self._fights()
        self._show(fights, width=900)
        fights[1].group_dps = 800_000.0
        self.assertEqual(self._cells(1)["dps"][0], "400.0k")
        self.list.update_fight(fights[1])
        self.assertEqual(self._cells(1)["dps"][0], "800.0k")

    def test_an_update_that_changes_nothing_paints_nothing(self):
        """A repaint at each took 50 ms on a busy PC."""
        from gui.fight_list import FightList

        class Watched(FightList):
            painted = 0

            def paintEvent(self, event):
                self.painted += 1
                super().paintEvent(event)

        self.list = Watched()
        self.addCleanup(self.list.deleteLater)
        self.addCleanup(self.list.close)
        fights = self._fights()
        self._show(fights, width=900)
        self.list.painted = 0
        self.list.update_fight(fights[1])
        self._pump()
        self.assertEqual(self.list.painted, 0)


class TestHovers(ColumnsCase):

    def test_a_cut_name_gives_the_whole_of_it_and_a_whole_one_nothing(self):
        name = "Count Ryelaz and Zilyesset of the Lucent Citadel"
        self._show([_fight(name, _pull("wipe", 34.0, name)), _fight("Yandir", _pull("kill"))],
                   width=900)
        self._resize_view(self._least())
        text, rect = self._cells(0)["name"]
        self.assertTrue(text.endswith("…"), text)
        self.assertEqual(self._hover(rect.center()), name)
        text, rect = self._cells(1)["name"]
        self.assertEqual(text, "Yandir")
        self.assertEqual(self._hover(rect.center()), "")
        self._resize_view(self._least() + 900)
        text, rect = self._cells(0)["name"]
        self.assertEqual((text, self._hover(rect.center())), (name, ""))

    def test_a_fight_with_no_pull_the_log_stopped_in(self):
        """Stop, with no health, and Logging stopped in its hover (issue
        #474); a fight with no pull that ended says nothing."""
        stopped, ended = _fight("Dreadsail Deckhand"), _fight("Dreadsail Deckhand")
        stopped.log_stopped = True
        self._show([stopped, ended])
        text, rect = self._cells(0)["result"]
        self.assertEqual((text, self._hover(rect.center())), ("Stop", "Logging stopped"))
        self.assertNotIn("result", self._cells(1))

    def test_a_shortened_verdict_gives_the_whole_of_it(self):
        rows = [(_pull("unseen", 31.0, "Yandir", went_on=True), "Lost 31%",
                 "Lost sight 31%, group went on"),
                (_pull("stopped", 45.0, "Yandir"), "Stop 45%", "Logging stopped 45%"),
                (_pull("kill", 0.0, "Lord Falgravn"), "Kill", "Kill (Lord Falgravn)"),
                (_pull("wipe", 34.0, "Zilyesset"), "Wipe 34%", "Wipe, Zilyesset 34%"),
                (_pull("wipe", 0.04, "Yandir"), "Wipe 0.1%", "Wipe 0.04%"),
                (_pull("wipe", 37.0, "Yandir"), "Wipe 37%", "")]
        self._show([_fight("Yandir", pull) for pull, _, _ in rows])
        for i, (_pull_, short, whole) in enumerate(rows):
            text, rect = self._cells(i)["result"]
            self.assertEqual((text, self._hover(rect.center())), (short, whole))

    def test_the_time_and_the_dps_have_a_hover_and_the_rest_none(self):
        from gui.fight_columns import dps_hover
        self._show(_mixed(), width=700)
        cells = self._cells(2)
        self.assertTrue(self._hover(cells["time"][1].center()).startswith(
            "Sun 11 Oct 2026, 19:07:01 to 19:09:26\nLength 2:25, ended "))
        self.assertEqual(self._hover(cells["dps"][1].center()), dps_hover(_mixed()[2]))
        self.assertIn("No food", self._hover(cells["mark"][1].center()))
        for column in ("dead", "length"):
            self.assertEqual(self._hover(cells[column][1].center()), "", column)
        # Nor has an empty slot
        self.assertEqual(self._hover(self._cells(1)["length"][1].center()), "")

    def test_a_screen_reader_hears_the_count(self):
        from PySide6.QtCore import Qt
        entry = _fight("Harpy", deaths=2)
        self._show([entry])
        item = self.list.fight_item(0)
        self.assertEqual(item.data(Qt.AccessibleDescriptionRole), "2 deaths")
        entry.deaths = 3
        self.list.update_fight(entry)
        self.assertEqual(item.data(Qt.AccessibleDescriptionRole), "3 deaths")


class TestLook(ColumnsCase):

    def _theme(self, base, text, highlight, link):
        from PySide6.QtGui import QColor, QPalette
        palette = QPalette(self.list.palette())
        for group in (QPalette.Active, QPalette.Inactive):
            palette.setColor(group, QPalette.Base, QColor(base))
            palette.setColor(group, QPalette.Text, QColor(text))
            palette.setColor(group, QPalette.Highlight, QColor(highlight))
            palette.setColor(group, QPalette.Link, QColor(link))
        self.list.setPalette(palette)

    def _strongest(self, image, rect):
        """(the pixel of *rect* that stands out most from its corner's,
        the corner's), as names."""
        from tests.unit.colour_measure import contrast
        ground = image.pixelColor(rect.right(), rect.top() + 2).name()
        seen = {image.pixelColor(x, y).name() for x in range(rect.left(), rect.right() + 1)
                for y in range(rect.top() + 2, rect.bottom() - 1)}
        return max(seen, key=lambda color: contrast(color, ground)), ground

    def test_a_trash_row_is_quiet_and_its_deaths_are_not(self):
        from PySide6.QtGui import QFont

        from gui.fight_list import QUIET_COLORS
        big = QFont(self.list.font())
        big.setPointSize(30)  # its strokes fill whole pixels
        self.list.setFont(big)
        for dark, base, text, highlight, link in THEMES:
            self._theme(base, text, highlight, link)
            self._show([_fight("Harpy", deaths=8, issues=True),
                        _fight("Yandir", _pull("left", 84.0, "Yandir"), deaths=8, issues=True)],
                       width=1500)
            image = self.list.viewport().grab().toImage()
            trash, boss = self._cells(0), self._cells(1)
            for column in ("time", "name", "length", "dps"):
                self.assertEqual(self._strongest(image, trash[column][1])[0], QUIET_COLORS[dark],
                                 (column, dark))
            for column in ("time", "length"):
                self.assertEqual(self._strongest(image, boss[column][1])[0], QUIET_COLORS[dark],
                                 (column, dark))
            for column in ("name", "result", "dps"):
                self.assertEqual(self._strongest(image, boss[column][1])[0], text, (column, dark))
            for row in (trash, boss):
                self.assertEqual(self._strongest(image, row["dead"][1])[0], text, dark)

    def test_a_kill_and_a_wipe_have_their_colours(self):
        from PySide6.QtGui import QFont

        from gui.fight_list import OUTCOME_COLORS
        big = QFont(self.list.font())
        big.setPointSize(30)
        self.list.setFont(big)
        for dark, *colors in THEMES:
            self._theme(*colors)
            self._show([_fight("Yandir", _pull(outcome, 0.0, "Yandir"))
                        for outcome in ("kill", "wipe")], width=1500)
            image = self.list.viewport().grab().toImage()
            seen = [self._strongest(image, self._cells(i)["result"][1])[0] for i in (0, 1)]
            self.assertEqual(seen, [OUTCOME_COLORS[dark][word] for word in ("Kill", "Wipe")])

    def test_the_focus_frame_keeps_clear_of_the_time(self):
        """In Fusion a row's text starts 3 px in, and a frame there ran
        through the time's first digit: '19:30' read as '9:30'."""
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtWidgets import QStyle, QStyleFactory, QStyleOptionViewItem
        fusion = QStyleFactory.create("Fusion")
        self.list.setStyle(fusion)
        self.addCleanup(fusion.deleteLater)
        self.addCleanup(self.list.setStyle, None)
        self._show(_mixed(), width=700)
        self.list.select_fight(2)
        self._pump()
        time = self._cells(2)["time"][1]
        item = self.list.fight_item(2)
        pictures = []
        for focused in (False, True):
            option = QStyleOptionViewItem(self.list._option_of(item))
            option.state = QStyle.State_Enabled | QStyle.State_Selected | QStyle.State_Active
            if focused:
                option.state |= QStyle.State_HasFocus
            image = QImage(self.list.viewport().size(), QImage.Format_RGB32)
            image.fill(0)
            painter = QPainter(image)
            self.list.itemDelegate().paint(painter, option, self.list.indexFromItem(item))
            painter.end()
            pictures.append(image)
        row = self.list.visualItemRect(item)
        changed = {(x, y) for x in range(row.width()) for y in range(row.top(), row.bottom() + 1)
                   if pictures[0].pixel(x, y) != pictures[1].pixel(x, y)}
        self.assertTrue(changed)
        # Its two sides, between its top and its bottom
        sides = {x for x, y in changed if row.top() + 1 < y < row.bottom() - 1}
        self.assertEqual(len(sides), 2)
        self.assertLess(min(sides), time.left() - 1)
        self.assertGreater(max(sides), self._cells(2)["dps"][1].right())

    def test_the_boss_is_semibold_and_the_figures_regular(self):
        from PySide6.QtGui import QFont
        self._show(_mixed(), width=900)
        for i, weight in ((0, QFont.Normal), (2, QFont.DemiBold)):
            row = self.list.row(self.list.fight_item(i))
            fonts = {column: font for column, _text, _rect, font in self.list.cells(row)}
            self.assertEqual(fonts["name"].weight(), weight)
            for column in ("time", "dead", "length", "dps"):
                self.assertEqual(fonts[column].weight(), QFont.Normal, column)

    def test_the_drawn_words_keep_their_contrast(self):
        """4.5:1 read from the picture, on the base and the band, selected
        or not, in both themes (issue #77's rule)."""
        from PySide6.QtGui import QFont

        from tests.unit.colour_measure import contrast
        big = QFont(self.list.font())
        big.setPointSize(30)
        self.list.setFont(big)
        rows = [_fight("Harpy", deaths=8), _fight("Yandir", _pull("wipe", 84.0, "Yandir")),
                _fight("Yandir", _pull("kill", 0.0, "Yandir"))]
        others = [_fight(entry.boss_name, entry.pull, entry.deaths) for entry in rows]
        for entry in others:
            entry.zone_id, entry.zone_name = "1121", "Sunspire"  # the next block, on its band
        for _dark, *colors in THEMES:
            self._theme(*colors)
            self._show(rows + others, width=1500, height=900)
            for selected in range(len(rows + others)):
                self.list.select_fight(selected)
                self._pump()
                image = self.list.viewport().grab().toImage()
                for column, (_text, rect) in self._cells(selected).items():
                    color, ground = self._strongest(image, rect)
                    self.assertGreaterEqual(contrast(color, ground), 4.5, (column, colors))
                other = (selected + 1) % len(rows + others)
                for column, (_text, rect) in self._cells(other).items():
                    color, ground = self._strongest(image, rect)
                    self.assertGreaterEqual(contrast(color, ground), 4.5, (column, colors))


if __name__ == "__main__":
    unittest.main()
