#!/usr/bin/env python3
"""The cycles of an Infinite Archive run in the fight list (issue #454),
offscreen: an inert row above the first fight of each cycle, a boss's run
row above the next cycle's, the stage in the hover of a fight's time, in its
title on the pane and in its copy."""

import os
import unittest
from datetime import datetime

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

_app = None

RUN = "1792579003000"


def _ensure_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _pull(boss, outcome="kill", health_left=0.0, start_s=0.0, end_s=40.0):
    return {"boss": boss, "bosses": [boss], "outcome": outcome, "health_left": health_left,
            "health_start": 100.0, "health": {boss: [100.0, health_left]},
            "boss_died": outcome == "kill", "players": 2, "dead_at_end": [],
            "local_dead_at_end": False, "start_s": start_s, "end_s": end_s,
            "zone": "1436|NORMAL", "continues": False, "cut": False, "went_on": False}


def _entry(name, done=None, pull=None, run=RUN, zone="Infinite Archive", zone_id="1436",
           difficulty="NORMAL"):
    """A fight begun with *done* stages of *run* ended; outside a run for
    None."""
    from archive_run import place
    from fight_history import FightHistoryEntry
    entry = FightHistoryEntry()
    entry.boss_name = name
    entry.zone_name = zone
    entry.zone_id = zone_id
    entry.difficulty = difficulty
    entry.timestamp = "2026-12-13 04:31:00"
    entry.duration_s = 12.0
    entry.group_dps = 35100.0
    entry.pull = pull
    entry.archive = place(run, done) if done is not None else None
    entry.players = [{
        'role': 'D', 'name': '@me', 'class_abbr': 'NB', 'dps': 1000.0, 'dmg_pct': 100.0,
        'h': 20000, 'm': 30000, 's': 15000, 'unit_id': '1', 'sets': [], 'all_sets': [],
        'skill_lines': [], 'class_lines': [], 'front_bar': [], 'back_bar': [],
        'front_bar_slots': [], 'back_bar_slots': [], 'is_local': True}]
    entry.player_names = [{'name': '@me', 'character': 'Me', 'is_local': True}]
    return entry


def _cycle_three():
    """The end of cycle 3 of the first arc and the start of cycle 4."""
    return [_entry("Dreadhorn Scrapper", 6), _entry("Silver Rose Knight", 7),
            _entry("Shadowrend", 8, _pull("Shadowrend", "wipe", 40.0)),
            _entry("Shadowrend", 8, _pull("Shadowrend", start_s=60.0, end_s=100.0)),
            _entry("Grovebound Bruiser", 9)]


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestCycleRows(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from gui.fight_list import FightList
        self.list = FightList()
        self.fights = _cycle_three()
        for entry in self.fights:
            self.list.add_fight(entry)

    def tearDown(self):
        self.list.deleteLater()

    def _rows(self, view=None):
        from gui.fight_list import KIND_ROLE
        view = view or self.list
        return [(view.item(row).data(KIND_ROLE), view.item(row).text())
                for row in range(view.count())]

    def _kinds(self, view=None):
        return [kind for kind, _ in self._rows(view)]

    def _cycles(self, view=None):
        return [text for kind, text in self._rows(view) if kind == "cycle"]

    def _same_as_at_once(self, fights):
        """The list's rows are those of *fights* listed in one go."""
        from gui.fight_list import FightList
        batch = FightList()
        try:
            batch.set_fights(fights)
            self.assertEqual(self._rows(), self._rows(batch))
        finally:
            batch.deleteLater()

    def test_a_row_above_the_first_fight_of_each_cycle(self):
        rows = self._rows()
        self.assertEqual([kind for kind, _ in rows], [
            "header", "cycle", "fight", "fight", "fight", "fight", "run", "cycle", "fight"])
        self.assertEqual(rows[0][1], "Infinite Archive · Normal · 13 Dec")
        self.assertEqual(rows[1][1], "Arc 1 · Cycle 3")
        self.assertEqual(rows[7][1], "Arc 1 · Cycle 4")
        # The boss's run row stays under its last pull, above the next cycle
        self.assertTrue(rows[6][1].startswith("Shadowrend: 2 pulls"))

    def test_the_whole_list_at_once_has_the_same_rows(self):
        from gui.fight_list import FightList
        batch = FightList()
        try:
            batch.set_fights(self.fights)
            self.assertEqual(self._rows(batch), self._rows())
        finally:
            batch.deleteLater()

    def test_a_cycle_row_is_inert(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        for row in (1, 7):
            self.assertFalse(self.list.item(row).flags() & Qt.ItemIsEnabled)
            self.assertIsNone(self.list.entry_at(row))
        self.assertEqual(self.list.fight_count(), 5)
        # The arrows step over it, both ways
        self.list.select_entry(self.fights[3])
        QTest.keyClick(self.list, Qt.Key_Down)
        self.assertIs(self.list.current_entry(), self.fights[4])
        QTest.keyClick(self.list, Qt.Key_Up)
        self.assertIs(self.list.current_entry(), self.fights[3])
        QTest.keyClick(self.list, Qt.Key_Home)
        self.assertIs(self.list.current_entry(), self.fights[0])

    def test_a_click_on_it_opens_the_instance(self):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtTest import QTest

        from gui.fight_list import INSTANCE_CUE
        self.list.resize(420, 400)
        self.list.show()
        _app.processEvents()
        self.list.select_entry(self.fights[0])
        opened = []
        self.list.instance_requested.connect(opened.append)
        point = self.list.visualItemRect(self.list.item(7)).center()
        QTest.mouseClick(self.list.viewport(), Qt.LeftButton, pos=point)
        self.assertEqual(opened, [7])
        self.assertIs(self.list.current_entry(), self.fights[0])
        # The page's top, with the fight on screen kept
        self.assertEqual(self.list.instance_of(7, self.fights[0]), (self.fights[0], None))
        self.list._set_hand(point)
        self.assertEqual(self.list.viewport().cursor().shape(), Qt.PointingHandCursor)
        tip = QHelpEvent(QEvent.ToolTip, point, self.list.viewport().mapToGlobal(point))
        _app.sendEvent(self.list.viewport(), tip)
        self.assertEqual(self.list.current_tooltip, INSTANCE_CUE)

    def test_a_click_from_another_block_makes_the_cycles_first_fight_current(self):
        # The run's last fight, the header's choice, can be arcs away
        elsewhere = _entry("Seeker", zone="Apocrypha", zone_id="1413", difficulty="NONE")
        self.list.add_fight(elsewhere)
        self.assertEqual(self.list.instance_of(1, elsewhere), (self.fights[0], None))
        self.assertEqual(self.list.instance_of(7, elsewhere), (self.fights[4], None))
        self.assertEqual(self.list.instance_of(1, None), (self.fights[0], None))
        # The header's own choice is as it was: its block's last fight,
        # also where a fight and no cycle row is under it
        self.assertEqual(self.list.instance_of(0, elsewhere), (self.fights[4], None))
        last = _entry("Seeker Aspirant", zone="Apocrypha", zone_id="1413", difficulty="NONE")
        self.list.add_fight(last)
        header = self.list.row_of(elsewhere) - 1
        self.assertEqual(self.list.instance_of(header, self.fights[0]), (last, None))

    def test_its_words_and_a_line_after_them(self):
        from PySide6.QtGui import QColor, QPalette

        from gui.fight_list import CYCLE_RULE_MIX, QUIET_COLORS, HeaderDelegate
        self.list.resize(420, 400)
        self.list.show()
        _app.processEvents()
        item = self.list.item(7)
        rect = self.list.visualItemRect(item)
        option = self.list._option_of(item)
        ground = HeaderDelegate.ground(option, self.list.indexFromItem(item))
        palette = self.list.palette()
        quiet = QColor(QUIET_COLORS[palette.color(QPalette.Base).lightness() < 128])
        image = self.list.viewport().grab().toImage()
        scale = image.devicePixelRatio()

        def pixel(x, y):
            return image.pixelColor(round(x * scale), round(y * scale))

        def far(color, other):
            return max(abs(color.red() - other.red()), abs(color.green() - other.green()),
                       abs(color.blue() - other.blue()))

        middle = rect.center().y()
        words = option.fontMetrics.horizontalAdvance(item.text())
        # The words, at the row's left, in the quiet colour and no stronger:
        # the list's text colour is further from the ground
        inked = max((pixel(x, y) for x in range(rect.left(), rect.left() + words + 12)
                     for y in range(rect.top() + 2, rect.bottom() - 1)),
                    key=lambda color: far(color, ground))
        self.assertGreater(far(quiet, ground), 40)
        self.assertGreater(far(palette.color(QPalette.Text), ground), far(quiet, ground) + 40)
        self.assertGreater(far(inked, ground), far(quiet, ground) // 2)
        self.assertLessEqual(far(inked, ground), far(quiet, ground) + 8)
        # The line, fainter than the words: across the middle of the row's
        # right half, one pixel high, and nothing above or under it there
        rule = HeaderDelegate._mix(ground, quiet, CYCLE_RULE_MIX)
        right = list(range(rect.center().x(), self.list.viewport().width() - 12))
        self.assertTrue(all(pixel(x, middle).rgb() == rule.rgb() for x in right))
        for y in (middle - 1, middle + 1, rect.top() + 2, rect.bottom() - 2):
            self.assertTrue(all(pixel(x, y).rgb() == ground.rgb() for x in right), y)
        # A cycle's row asks for no width of its own
        self.assertEqual(self.list.sizeHintForIndex(self.list.indexFromItem(item)).width(), 1)

    def test_a_bosss_pulls_are_a_run_within_a_cycle_only(self):
        # The boss's death was not seen, and the next cycle's boss has its
        # name: two encounters, and no run row across the cycle's row
        lost = _pull("Shadowrend", "unseen", 12.0)
        self.list.set_fights([
            _entry("Dreadhorn Scrapper", 8), _entry("Shadowrend", 8, lost),
            _entry("Grovebound Bruiser", 9), _entry("Shadowrend", 11, _pull("Shadowrend"))])
        self.assertEqual(self._kinds(), ["header", "cycle", "fight", "fight",
                                         "cycle", "fight", "fight"])
        # ... nor across two runs
        self.list.set_fights([
            _entry("Shadowrend", 2, _pull("Shadowrend", "wipe", 40.0)),
            _entry("Shadowrend", 2, _pull("Shadowrend"), run="1792579999000")])
        self.assertEqual(self._kinds(), ["header", "cycle", "fight", "cycle", "fight"])
        # Outside the Archive a boss's pulls are joined as before
        from pull_outcome import runs
        plain = [_entry("Lokkestiiz", None, _pull("Lokkestiiz", "wipe", 40.0), zone="Sunspire",
                        zone_id="1121", difficulty="VETERAN"),
                 _entry("Lokkestiiz", None, _pull("Lokkestiiz"), zone="Sunspire",
                        zone_id="1121", difficulty="VETERAN")]
        self.assertEqual([len(run) for run in runs(plain)], [2])
        self.assertEqual([len(run) for run in runs(self.fights)], [2])

    def test_no_row_for_a_fight_without_a_place(self):
        # A run whose beginning the app did not read
        self.list.set_fights([_entry("Dreadhorn Scrapper"), _entry("Silver Rose Knight")])
        self.assertEqual(self._kinds(), ["header", "fight", "fight"])
        # ... and a place that comes later gets its row
        self.list.add_fight(_entry("Grovebound Bruiser", 0, run="1792579999000"))
        self.assertEqual(self._kinds(), ["header", "fight", "fight", "cycle", "fight"])
        self.assertEqual(self.list.item(3).text(), "Arc 1 · Cycle 1")

    def test_a_row_closes_the_cycle_where_the_count_stops(self):
        # The count is lost in cycle 3 and told again: the two fights
        # between are not that cycle's, and are not left under its row
        from PySide6.QtCore import Qt

        from archive_run import NO_PLACE_TEXT
        fights = [_entry("Dreadhorn Scrapper", 6), _entry("Silver Rose Knight", 7),
                  _entry("Dreadhorn Scrapper"), _entry("Silver Rose Knight"),
                  _entry("Grovebound Bruiser", 7)]
        self.list.set_fights(fights)
        self.assertEqual(self._kinds(), ["header", "cycle", "fight", "fight", "cycle", "fight",
                                         "fight", "cycle", "fight"])
        self.assertEqual(self._cycles(), ["Arc 1 · Cycle 3", NO_PLACE_TEXT, "Arc 1 · Cycle 3"])
        self.assertEqual(NO_PLACE_TEXT, "Arc and cycle not known")
        # A row as a cycle's is
        self.assertFalse(self.list.item(4).flags() & Qt.ItemIsEnabled)
        self.assertEqual(self.list.instance_of(4, fights[0]), (fights[0], None))
        # The same rows fight by fight
        self.list.clear()
        for entry in fights:
            self.list.add_fight(entry)
        self._same_as_at_once(fights)

    def test_a_fight_sent_again_with_a_place_gets_its_cycles_row(self):
        # Whatever the engine sends, the rows follow: the count gives no
        # fight a place late today, and the list does not lean on that
        from archive_run import NO_PLACE_TEXT, place
        first, late = _entry("Dreadhorn Scrapper", 6), _entry("Silver Rose Knight")
        self.list.set_fights([first, late])
        self.assertEqual(self._cycles(), ["Arc 1 · Cycle 3", NO_PLACE_TEXT])
        self.list.select_entry(late)
        late.archive = place(RUN, 9)
        self.assertEqual(self.list.update_fight(late), 4)
        self.assertEqual(self._kinds(), ["header", "cycle", "fight", "cycle", "fight"])
        self.assertEqual(self._cycles(), ["Arc 1 · Cycle 3", "Arc 1 · Cycle 4"])
        self.assertIs(self.list.current_entry(), late)
        # Sent once more, in the cycle it is listed in now: the rows stay
        row = self.list.item(3)
        late.deaths = 1
        self.list.update_fight(late)
        self.assertIs(self.list.item(3), row)
        # The next fights of its cycle stand under that row, and the next
        # cycle has its own
        more = [_entry("Grovebound Bruiser", 9), _entry("Dreadhorn Scrapper", 10),
                _entry("Silver Rose Knight", 12)]
        for entry in more:
            self.list.add_fight(entry)
        self.assertEqual(self._kinds(), ["header", "cycle", "fight", "cycle", "fight", "fight",
                                         "fight", "cycle", "fight"])
        self.assertEqual(self._cycles(), ["Arc 1 · Cycle 3", "Arc 1 · Cycle 4", "Arc 1 · Cycle 5"])
        self._same_as_at_once([first, late, *more])

    def test_a_fight_sent_again_without_its_place_loses_its_cycles_row(self):
        from archive_run import NO_PLACE_TEXT
        # The last fight, the first of its cycle, under the boss's run row
        self.fights[4].archive = None
        self.list.update_fight(self.fights[4])
        self.assertEqual(self._kinds(), ["header", "cycle", "fight", "fight", "fight", "fight",
                                         "run", "cycle", "fight"])
        self.assertEqual(self._cycles(), ["Arc 1 · Cycle 3", NO_PLACE_TEXT])
        self._same_as_at_once(self.fights)
        # The next fight of that cycle gets the row the cycle has lost
        self.fights.append(_entry("Silver Rose Knight", 9))
        self.list.add_fight(self.fights[-1])
        self.assertEqual(self._cycles(), ["Arc 1 · Cycle 3", NO_PLACE_TEXT, "Arc 1 · Cycle 4"])
        self._same_as_at_once(self.fights)

    def test_a_fight_sent_again_in_an_earlier_block_leaves_the_newest_alone(self):
        from archive_run import place
        elsewhere = _entry("Seeker", zone="Apocrypha", zone_id="1413", difficulty="NONE")
        back = _entry("Silver Rose Knight", 12)
        self.list.add_fight(elsewhere)
        self.list.add_fight(back)
        self.fights[4].archive = place(RUN, 8)
        self.list.update_fight(self.fights[4])
        # The first block has one cycle now; the last fight's row is as it was
        self.assertEqual(self._cycles(), ["Arc 1 · Cycle 3", "Arc 1 · Cycle 5"])
        self.list.add_fight(_entry("Dreadhorn Scrapper", 12))
        self.assertEqual(self._cycles(), ["Arc 1 · Cycle 3", "Arc 1 · Cycle 5"])
        self._same_as_at_once([*self.fights, elsewhere, back, _entry("Dreadhorn Scrapper", 12)])

    def test_a_new_run_starts_at_its_own_first_cycle(self):
        # Two runs in a row, the second begun in the cycle the first ended in
        self.list.set_fights([_entry("Dreadhorn Scrapper", 0), _entry("Silver Rose Knight", 1),
                              _entry("Dreadhorn Scrapper", 0, run="1792579999000")])
        rows = self._rows()
        self.assertEqual([kind for kind, _ in rows], ["header", "cycle", "fight", "fight",
                                                      "cycle", "fight"])
        self.assertEqual((rows[1][1], rows[4][1]), ("Arc 1 · Cycle 1", "Arc 1 · Cycle 1"))

    def test_the_first_fight_of_a_block_has_its_cycles_row(self):
        # Back in the Archive after a fight elsewhere, in the cycle left
        elsewhere = _entry("Seeker", zone="Apocrypha", zone_id="1413", difficulty="NONE")
        self.list.set_fights([_entry("Dreadhorn Scrapper", 6), elsewhere,
                              _entry("Silver Rose Knight", 6)])
        self.assertEqual(self._kinds(), ["header", "cycle", "fight", "header", "fight",
                                         "header", "cycle", "fight"])

    def test_an_update_keeps_the_rows(self):
        before = self._rows()
        self.fights[4].deaths = 1
        self.list.update_fight(self.fights[4])
        self.fights[1].deaths = 1
        self.list.update_fight(self.fights[1])
        after = self._rows()
        self.assertEqual([kind for kind, _ in after], [kind for kind, _ in before])
        self.assertEqual([text for kind, text in after if kind == "cycle"],
                         ["Arc 1 · Cycle 3", "Arc 1 · Cycle 4"])

    def test_the_cycles_rows_lie_on_their_blocks_band(self):
        from gui.fight_list import BLOCK_ROLE
        other = _entry("Seeker", zone="Apocrypha", zone_id="1413", difficulty="NONE")
        self.list.set_fights([other, _entry("Dreadhorn Scrapper", 6)])
        cycle = self.list.item(3)
        self.assertEqual(cycle.text(), "Arc 1 · Cycle 3")
        self.assertEqual(cycle.data(BLOCK_ROLE), 1)
        self.assertEqual(cycle.background().color(), self.list.item(4).background().color())


class TestTheStageInWords(unittest.TestCase):

    def test_the_hover_of_a_fights_time(self):
        from gui.fight_columns import time_hover
        now = datetime(2026, 12, 13, 5, 0, 0)  # noqa: DTZ001  local time, as the fight's is
        self.assertEqual(time_hover(_entry("Silver Rose Knight", 7), now),
                         "Sun 13 Dec 2026, 04:31:00 to 04:31:12\n"
                         "Length 12s, ended 28m ago\n"
                         "Arc 1 · Cycle 3 · Stage 2")
        self.assertEqual(time_hover(_entry("Silver Rose Knight"), now).count("\n"), 1)
        late = _entry("Silver Rose Knight", 7)
        late.timestamp = "not a time"
        self.assertEqual(time_hover(late, now),
                         "Start not known\nLength 12s\nArc 1 · Cycle 3 · Stage 2")

    def test_the_title_on_the_pane(self):
        from gui.fight_render import render_html
        html = render_html(_entry("Silver Rose Knight", 7), detailed=False)
        self.assertIn(" · Infinite Archive · Arc 1 · Cycle 3 · Stage 2 · ", html)
        self.assertNotIn("Cycle", render_html(_entry("Silver Rose Knight"), detailed=False))
        # A fight with no name is titled by its zone
        html = render_html(_entry("", 7), detailed=False)
        self.assertIn(">Infinite Archive · Arc 1 · Cycle 3 · Stage 2</span>", html)

    def test_the_copy(self):
        from gui.fight_render import summary_line
        entry = _entry("Silver Rose Knight", 7)
        self.assertEqual(summary_line(entry),
                         "Silver Rose Knight · 12s · 35.1k gdps · Infinite Archive · "
                         "Arc 1 · Cycle 3 · Stage 2 · 2026-12-13 04:31:00")
        # The list's rows leave the zone to the header, and the place with it
        self.assertNotIn("Cycle", summary_line(entry, zone=False))
        # A fight with no place has its zone alone ('Archive' holds 'Arc')
        self.assertEqual(summary_line(_entry("Silver Rose Knight")),
                         "Silver Rose Knight · 12s · 35.1k gdps · Infinite Archive · "
                         "2026-12-13 04:31:00")


if __name__ == "__main__":
    unittest.main()
