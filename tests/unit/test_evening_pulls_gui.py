#!/usr/bin/env python3
"""A boss's pulls over an evening of new instances (evening_pulls) where the
app shows them: a row of the fight list under the boss's latest pull, and a
line on the Instance tab under the boss, redrawn as a pull comes in
elsewhere."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_instance_tab_gui import InstanceTabTestCase
from tests.unit.test_pull_outcome_gui import _entry, _pull, _recap

RESULT = {'trial_id': 12, 'name': "Sunspire", 'is_vet': True, 'duration_ms': 1351407,
          'score': 153117, 'vitality': 30, 'vitality_max': 36}


def _fight(minute, run, boss="Alkosh's Roar", outcome=None, health=0.0, **facts):
    """A Sunspire fight *minute* minutes after nine in the *run*-th
    instance, trash without an *outcome*."""
    pull = _pull(outcome, health, boss, start_s=minute * 60.0,
                 end_s=minute * 60.0 + 100.0) if outcome else None
    entry = _entry(boss, pull, **facts)
    entry.zone_name, entry.zone_id = "Sunspire", "1121"
    entry.timestamp = f"2026-12-22 {21 + minute // 60}:{minute % 60:02d}:00"
    entry.trial_run = str(1797936463843 + run)
    return entry


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheRow(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from gui.fight_list import FightList
        self.view = FightList()

    def tearDown(self):
        self.view.deleteLater()

    def _rows(self):
        """Each row as its kind and its text, a fight's boss alone."""
        from gui.fight_list import FIGHT, KIND_ROLE
        out = []
        for row in range(self.view.count()):
            item = self.view.item(row)
            kind = item.data(KIND_ROLE)
            out.append((kind, item.text().split(" · ")[0] if kind == FIGHT else item.text()))
        return out

    def test_it_is_under_the_latest_pull_and_moves_with_it(self):
        header, lokk = ("header", "Sunspire · Veteran · 22 Dec"), ("fight", "Lokkestiiz")
        trash = ("fight", "Alkosh's Roar")
        self.view.add_fight(_fight(0, 1, "Lokkestiiz", "wipe", 50.0))
        self.assertEqual(self._rows(), [header, lokk])
        self.view.add_fight(_fight(10, 2))
        row = self.view.add_fight(_fight(15, 2, "Lokkestiiz", "wipe", 15.0))
        line = ("run", "Lokkestiiz: 2 pulls in 2 instances, best 15%")
        self.assertEqual(self._rows(), [header, lokk, header, trash, lokk, line])
        self.assertEqual(row, 4)
        # An instance the boss was not reached in leaves it where it is
        self.view.add_fight(_fight(25, 3))
        self.assertEqual(self._rows(), [header, lokk, header, trash, lokk, line, header, trash])
        # The next pull takes it along, and the row told is the fight's own
        row = self.view.add_fight(_fight(30, 3, "Lokkestiiz", "kill"))
        self.assertEqual(self._rows(), [
            header, lokk, header, trash, lokk, header, trash, lokk,
            ("run", "Lokkestiiz: 3 pulls in 3 instances, 1 kill, best of the others 15%")])
        self.assertEqual(row, 7)

    def test_it_is_under_the_instances_own_run_row_and_above_the_result(self):
        self.view.add_fight(_fight(0, 1, "Nahviintaas", "wipe", 40.0))
        self.view.add_fight(_fight(20, 2, "Nahviintaas", "wipe", 60.0))
        last = _fight(25, 2, "Nahviintaas", "kill")
        self.view.add_fight(last)
        last.trial_result = dict(RESULT)
        self.view.update_fight(last)
        rows = self._rows()[-3:]
        self.assertEqual(rows[0], (
            "run", "Nahviintaas: 2 pulls, killed on pull 2, 3:20 between pulls"))
        self.assertEqual(rows[1], (
            "run", "Nahviintaas: 3 pulls in 2 instances, 1 kill, best of the others 40%"))
        self.assertEqual(rows[2][0], "result")

    def test_a_fight_sent_again_changes_it(self):
        self.view.add_fight(_fight(0, 1, "Lokkestiiz", "wipe", 50.0))
        last = _fight(10, 2, "Lokkestiiz", "unseen", 1.0)
        self.view.add_fight(last)
        self.assertIn(("run", "Lokkestiiz: 2 pulls in 2 instances, best 1.0%"), self._rows())
        last.pull["outcome"] = "kill"
        self.view.update_fight(last)
        self.assertEqual([text for kind, text in self._rows() if kind == "run"],
                         ["Lokkestiiz: 2 pulls in 2 instances, 1 kill, the other at 50%"])

    def test_the_rows_are_the_same_live_and_listed_at_once(self):
        fights = []
        for run in range(1, 5):
            fights += [_fight(run * 20, run), _fight(run * 20 + 3, run, "Lokkestiiz", "kill"),
                       _fight(run * 20 + 6, run, "Yolnahkriin", "wipe", 50.0 - run),
                       _fight(run * 20 + 9, run, "Yolnahkriin", "wipe", 60.0 - run)]
        for fight in fights:
            self.view.add_fight(fight)
        live = self._rows()
        self.assertEqual(sum("instances" in text for _kind, text in live), 2)
        self.view.set_fights(fights)
        self.assertEqual(self._rows(), live)
        self.view.refresh_all_runs()
        self.assertEqual(self._rows(), live)
        self.view.clear()
        self.view.add_fight(fights[1])
        self.assertEqual(len(self._rows()), 2)

    def test_a_click_on_it_opens_that_instance_at_the_boss(self):
        first, last = (_fight(0, 1, "Lokkestiiz", "wipe", 50.0),
                       _fight(15, 2, "Lokkestiiz", "wipe", 15.0))
        for fight in (first, _fight(10, 2), last):
            self.view.add_fight(fight)
        entry, run = self.view.instance_of(5, first)
        self.assertIs(entry, last)
        self.assertEqual(run, [[last]])

    def test_its_hover_tells_what_ended_every_pull(self):
        from gui.fight_list import run_description, run_tooltip, tally_of
        self.view.add_fight(_fight(0, 1, "Lokkestiiz", "wipe", 50.0,
                                   recaps=[_recap("2", "@other", 5000, "Frost Breath", "Lokkestiiz")],
                                   time_dead={"2": 90_000}))
        self.view.add_fight(_fight(10, 2, "Lokkestiiz", "wipe", 15.0,
                                   recaps=[_recap("1", "@me", 3000, "Storm Fury", "Lokkestiiz")],
                                   time_dead={"1": 30_000}))
        item = self.view.item(4)
        text = run_tooltip(tally_of(item), False, item.text())
        self.assertTrue(text.startswith("Lokkestiiz: 2 pulls in 2 instances, best 15%\n"))
        self.assertIn("First deaths: Frost Breath 1, Storm Fury 1", text)
        self.assertIn("Most time dead: @other 1:30, @me 30s", text)
        self.assertNotIn("@other", run_tooltip(tally_of(item), True, item.text()))
        from PySide6.QtCore import Qt
        spoken = item.data(Qt.AccessibleDescriptionRole)
        self.assertTrue(spoken.startswith("Lokkestiiz: 2 pulls in 2 instances, best 15%. First "))
        self.assertNotIn("@", spoken)
        self.assertNotIn("@", run_description(tally_of(item)))

    def test_the_hover_over_the_row(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtWidgets import QApplication
        for run in (1, 2):
            self.view.add_fight(_fight(run * 10, run, "Lokkestiiz", "wipe", 50.0,
                                       recaps=[_recap("1", "@me", 3000, "Storm Fury", "Lokkestiiz")]))
        self.view.resize(700, 400)
        self.view.show()
        QApplication.processEvents()
        port = self.view.viewport()
        point = self.view.visualItemRect(self.view.item(4)).center()
        QApplication.sendEvent(port, QHelpEvent(QEvent.ToolTip, point, port.mapToGlobal(point)))
        self.assertIn("First deaths: Storm Fury 2", self.view.current_tooltip)
        self.view.hide()

    def test_a_reader_further_up_keeps_their_place(self):
        # The row leaves an instance above the one being read
        from PySide6.QtWidgets import QApplication
        for run in range(1, 3):
            self.view.add_fight(_fight(run * 10, run, "Lokkestiiz", "wipe", 50.0))
        for minute in range(30, 60):
            self.view.add_fight(_fight(minute, 3))
        self.view.resize(700, 200)
        self.view.show()
        QApplication.processEvents()
        bar = self.view.verticalScrollBar()
        bar.setValue(bar.maximum() // 2)
        QApplication.processEvents()
        read = self.view.itemAt(20, 40)
        before = self.view.visualItemRect(read).top()
        self.view.add_fight(_fight(61, 3, "Lokkestiiz", "wipe", 40.0))
        QApplication.processEvents()
        self.assertEqual(self.view.visualItemRect(read).top(), before)
        self.view.hide()


class TestTheInstanceTab(InstanceTabTestCase):

    def _line(self, win):
        """The page's line that counts the evening, '' for none."""
        return next((line.strip() for line in win.instance_view.toPlainText().splitlines()
                     if line.strip().startswith("In all:")), "")

    def test_the_page_counts_the_evening_and_follows_it(self):
        first = _fight(0, 1, "Lokkestiiz", "wipe", 50.0)
        win = self._window(first, _fight(10, 2, "Lokkestiiz", "wipe", 15.0))
        # The first instance's page, read while the group is in the others
        win.history_list.select_entry(first)
        win.fight_tabs.setCurrentWidget(win.instance_view)
        self._settle()
        self.assertEqual(self._line(win), "In all: 2 pulls in 2 instances, best 15%")
        win._follow_live = False
        third = _fight(20, 3, "Lokkestiiz", "unseen", 12.0)
        win._on_fight_completed(third)
        self._settle()
        self.assertIs(win.history_list.current_entry(), first)
        self.assertEqual(self._line(win), "In all: 3 pulls in 3 instances, best 12%")
        third.pull["outcome"] = "kill"
        win._on_fight_updated(third)
        self._settle()
        self.assertEqual(self._line(win),
                         "In all: 3 pulls in 3 instances, 1 kill, best of the others 15%")

    def test_an_instance_that_begins_with_fights_of_no_known_run(self):
        # Back in a finished trial the log gives no run, and those fights are
        # listed with the new instance that follows
        back, first = _fight(0, 1), _fight(5, 1, "Lokkestiiz", "wipe", 50.0)
        back.trial_run = ""
        win = self._window(back, first, _fight(20, 2, "Lokkestiiz", "wipe", 15.0))
        win.history_list.select_entry(first)
        self.assertEqual(win.history_list.block_of(first), [back, first])
        win.fight_tabs.setCurrentWidget(win.instance_view)
        self._settle()
        self.assertEqual(self._line(win), "In all: 2 pulls in 2 instances, best 15%")
        win._follow_live = False
        win._on_fight_completed(_fight(30, 3, "Lokkestiiz", "wipe", 12.0))
        self._settle()
        self.assertEqual(self._line(win), "In all: 3 pulls in 3 instances, best 12%")

    def test_a_page_out_of_sight_counts_them_when_it_is_shown(self):
        first = _fight(0, 1, "Lokkestiiz", "wipe", 50.0)
        win = self._window(first)
        win.fight_tabs.setCurrentWidget(win.instance_view)
        self._settle()
        self.assertEqual(self._line(win), "")
        win.fight_tabs.setCurrentIndex(0)
        win._follow_live = False
        win._on_fight_completed(_fight(10, 2, "Lokkestiiz", "wipe", 15.0))
        win.fight_tabs.setCurrentWidget(win.instance_view)
        self._settle()
        self.assertIs(win.history_list.current_entry(), first)
        self.assertEqual(self._line(win), "In all: 2 pulls in 2 instances, best 15%")

    def test_a_click_on_the_row_opens_its_boss(self):
        win = self._window(_fight(0, 1, "Lokkestiiz", "wipe", 50.0), _fight(10, 2),
                           _fight(15, 2, "Lokkestiiz", "wipe", 15.0), _fight(30, 3))
        self._click(win, 5)
        self._settle()
        self.assertIs(win.fight_tabs.currentWidget(), win.instance_view)
        self.assertEqual(win.history_list.current_entry().timestamp, "2026-12-22 21:15:00")


if __name__ == "__main__":
    unittest.main()
