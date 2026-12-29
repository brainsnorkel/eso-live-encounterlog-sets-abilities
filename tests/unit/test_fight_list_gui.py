#!/usr/bin/env python3
"""The fight list in blocks by instance (issue #129), offscreen: a header
naming the zone and difficulty above each block, fight rows without the
zone, the run's result in an inert row under the fight that completed it,
alternate blocks on a faint band, and the arrow keys stepping over the
inert rows."""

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


RESULT = {'trial_id': 12, 'name': 'Sunspire', 'is_vet': True, 'duration_ms': 1351407,
          'score': 253117, 'vitality': 35, 'vitality_max': 36}


def _entry(boss, zone='Sunspire', zone_id='1121', difficulty='VETERAN', result=None, run=''):
    from fight_history import FightHistoryEntry
    entry = FightHistoryEntry()
    entry.boss_name = boss
    entry.zone_name = zone
    entry.zone_id = zone_id
    entry.difficulty = difficulty
    entry.is_vet = difficulty == 'VETERAN'
    entry.timestamp = '2026-10-21 21:50:00'
    entry.duration_s = 100.0
    entry.group_dps = 150000.0
    entry.trial_result = result
    entry.trial_run = run
    entry.players = [{
        'role': 'D', 'name': '@me', 'class_abbr': 'NB', 'dps': 1000.0, 'dmg_pct': 100.0,
        'h': 20000, 'm': 30000, 's': 15000, 'unit_id': '1', 'sets': [], 'all_sets': [],
        'skill_lines': [], 'class_lines': [], 'front_bar': [], 'back_bar': [],
        'front_bar_slots': [], 'back_bar_slots': []}]
    return entry


class TestBlockRule(unittest.TestCase):

    def test_where_a_block_starts(self):
        from fight_blocks import starts_block
        first = _entry('Lokkestiiz')
        self.assertTrue(starts_block(None, first))
        # A wipe and a walk back in: same zone and difficulty, no result
        self.assertFalse(starts_block(first, _entry('Yolnahkriin')))
        self.assertTrue(starts_block(first, _entry('Yolnahkriin', difficulty='NORMAL')))
        self.assertTrue(starts_block(first, _entry('Iron Atronach', 'Craglorn', '888', 'NONE')))
        # A fresh run after a completed one, in the same zone
        self.assertTrue(starts_block(_entry('Nahviintaas', result=RESULT), _entry('Lokkestiiz')))

    def test_another_run_of_a_trial_starts_a_block(self):
        # A reset after a death: a new instance of the same trial
        from fight_blocks import blocks, starts_block
        first = _entry('Lokkestiiz', run='1797936463843')
        self.assertTrue(starts_block(first, _entry('Lokkestiiz', run='1797936685828')))
        self.assertFalse(starts_block(first, _entry('Lokkestiiz', run='1797936463843')))
        # One whose run no line told is not known to be another run's
        self.assertFalse(starts_block(first, _entry('Lokkestiiz')))
        self.assertFalse(starts_block(_entry('Lokkestiiz'), first))
        # An entry from before the run was kept
        del first.trial_run
        self.assertFalse(starts_block(first, _entry('Lokkestiiz', run='1797936685828')))
        fights = [_entry('Lokkestiiz', run=run) for run in ('1', '1', '2', '3', '3')]
        self.assertEqual([len(block) for block in blocks(fights)], [2, 1, 2])

    def test_the_zone_id_tells_zones_of_one_name_apart(self):
        # A solo dungeon has its group dungeon's name
        from fight_blocks import starts_block
        self.assertTrue(starts_block(_entry('a', 'March of Sacrifices', '1055', 'NORMAL'),
                                     _entry('b', 'March of Sacrifices', '1592', 'NORMAL')))

    def test_header_text(self):
        from fight_blocks import header_text
        self.assertEqual(header_text(_entry('a')), 'Sunspire · Veteran')
        self.assertEqual(header_text(_entry('a', difficulty='NORMAL')), 'Sunspire · Normal')
        self.assertEqual(header_text(_entry('a', 'Craglorn', '888', 'NONE')), 'Craglorn')

    def test_a_fight_read_again_has_the_same_key(self):
        # Issue #196: a Settings replay builds new entries for the same
        # fights, with other figures
        from types import SimpleNamespace

        from fight_blocks import fight_key
        first, again = _entry('Lokkestiiz'), _entry('Lokkestiiz', result=RESULT)
        again.group_dps, again.deaths, again.players = 1.0, 3, []
        self.assertEqual(fight_key(first), ('2026-10-21 21:50:00', '1121', 0))
        self.assertEqual(fight_key(first), fight_key(again))
        # The boss is no part of it: a fight the game cut in two can come
        # back under another one
        self.assertEqual(fight_key(first), fight_key(_entry('Yolnahkriin')))
        # Another start or zone is another fight
        later = _entry('Lokkestiiz')
        later.timestamp = '2026-10-21 21:58:12'
        for other in (later, _entry('Lokkestiiz', 'March of Sacrifices', '1055', 'NORMAL')):
            self.assertNotEqual(fight_key(first), fight_key(other))
        # Two fights begun in one second are told apart by how many of the
        # fights before them share the start: the other zone's does not
        elsewhere = _entry('Lokkestiiz', 'March of Sacrifices', '1055', 'NORMAL')
        self.assertEqual(fight_key(again, [first, elsewhere]), ('2026-10-21 21:50:00', '1121', 1))
        # An entry from before the zone id was kept
        old = SimpleNamespace(timestamp='2026-10-21 21:50:00', boss_name='Lokkestiiz',
                              zone_name='Sunspire')
        self.assertEqual(fight_key(old), ('2026-10-21 21:50:00', '', 0))


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestFightList(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from gui.fight_list import FightList
        self.list = FightList()
        self.fights = [_entry('Lokkestiiz'), _entry('Nahviintaas', result=RESULT),
                       _entry('Lokkestiiz'), _entry('Iron Atronach', 'Craglorn', '888', 'NONE')]
        for entry in self.fights:
            self.list.add_fight(entry)

    def tearDown(self):
        self.list.deleteLater()

    def _rows(self):
        from gui.fight_list import KIND_ROLE
        return [(self.list.item(row).data(KIND_ROLE), self.list.item(row).text())
                for row in range(self.list.count())]

    def test_rows(self):
        rows = self._rows()
        self.assertEqual([kind for kind, _ in rows], [
            'header', 'fight', 'fight', 'result', 'header', 'fight', 'header', 'fight'])
        self.assertEqual(rows[0][1], 'Sunspire · Veteran · 21 Oct')
        self.assertEqual(rows[3][1], '✓ Sunspire vet · Vitality 35/36 · 253,117 · 22:31')
        self.assertEqual(rows[6][1], 'Craglorn · 21 Oct')
        # The header names the zone, so the fight rows do not
        self.assertTrue(rows[1][1].startswith('Lokkestiiz · 1:40 · 150.0k gdps · '))
        for kind, text in rows:
            if kind == 'fight':
                self.assertNotIn('Sunspire', text)
                self.assertNotIn('Craglorn', text)

    def test_a_new_instance_has_its_own_header(self):
        """Three resets of one evening's Sunspire, in one zone and at one
        difficulty."""
        fights = [_entry('Lokkestiiz', run=run) for run in ('1', '1', '2', '3')]
        self.list.set_fights(fights)
        self.assertEqual([kind for kind, _ in self._rows()], [
            'header', 'fight', 'fight', 'header', 'fight', 'header', 'fight'])
        self.assertEqual({text for kind, text in self._rows() if kind == 'header'},
                         {'Sunspire · Veteran · 21 Oct'})
        self.assertEqual(self.list.block_of(fights[1]), fights[:2])

    def test_the_picker_tells_new_instances_of_one_evening_apart(self):
        """The Replay fight window's picker has a submenu for each group, by
        its title alone: groups with the same words have the time their
        first fight began, and a group with words of its own has not."""
        fights = [_entry('Lokkestiiz', run=run) for run in ('1', '1', '2', '3')]
        for entry, time in zip(fights, ('21:47:56', '21:49:04', '21:51:38', '22:02:37')):
            entry.timestamp = f'2026-12-22 {time}'
        fights.append(_entry('Iron Atronach', 'Craglorn', '888', 'NONE'))
        self.list.set_fights(fights)
        self.assertEqual(self.list.fight_groups(), [
            ('Sunspire · Veteran · 22 Dec · from 21:47', fights[:2]),
            ('Sunspire · Veteran · 22 Dec · from 21:51', fights[2:3]),
            ('Sunspire · Veteran · 22 Dec · from 22:02', fights[3:4]),
            ('Craglorn · 21 Oct', fights[4:])])
        # A time that cannot be read is left out
        for entry in fights:
            entry.timestamp = 'unknown time'
        self.list.set_fights(fights)
        self.assertEqual([title for title, _fights in self.list.fight_groups()],
                         ['Sunspire · Veteran'] * 3 + ['Craglorn'])

    def test_the_header_dates_its_block(self):
        """The rows draw their time alone (test_fight_columns_gui); their
        text has the whole date."""
        one = _entry('Lokkestiiz')
        one.timestamp = '2026-10-11 23:40:00'
        two = _entry('Nahviintaas')
        two.timestamp = '2026-10-12 00:01:00'
        self.list.set_fights([one])
        self.assertEqual(self.list.item(0).text(), 'Sunspire · Veteran · 11 Oct')
        self.assertIn('2026-10-11 23:40:00', self.list.fight_item(0).text())
        self.list.set_fights([one, two])
        self.assertEqual(self.list.item(0).text(), 'Sunspire · Veteran · 11 Oct–12 Oct')
        two.timestamp = '2027-01-01 00:01:00'
        self.list.update_fight(two)
        self.assertEqual(self.list.item(0).text(),
                         'Sunspire · Veteran · 11 Oct 2026–1 Jan 2027')

    def test_the_headers_dates_follow_each_fight(self):
        """As they come, live, and as a fight is corrected."""
        fights = []
        self.list.clear()
        for stamp, dates in (('2026-10-11 23:48:00', '11 Oct'), ('2026-10-11 23:55:00', '11 Oct'),
                             ('2026-10-12 00:02:00', '11 Oct–12 Oct'),
                             ('2026-10-12 00:08:00', '11 Oct–12 Oct')):
            fights.append(_entry('Lokkestiiz'))
            fights[-1].timestamp = stamp
            self.list.add_fight(fights[-1])
            self.assertEqual(self.list.item(0).text(), f'Sunspire · Veteran · {dates}')
        for entry, dates in zip(fights[2:], ('11 Oct–12 Oct', '11 Oct')):
            entry.timestamp = '2026-10-11 23:59:00'
            self.list.update_fight(entry)
            self.assertEqual(self.list.item(0).text(), f'Sunspire · Veteran · {dates}')

    def test_an_update_that_changes_nothing_lays_nothing_out(self):
        """The row's date was set anew each time, which to Qt is another
        value: 146 ms for each update of a fight in a list of 915."""
        from PySide6.QtTest import QSignalSpy
        self.list.set_fights(self.fights)
        changed = QSignalSpy(self.list.model().dataChanged)
        self.list.update_fight(self.fights[-1])
        self.assertEqual(changed.count(), 0)

    def test_the_words_of_a_row_keep_their_contrast(self):
        """Kill, Wipe and the quiet figures, on the list's base and on its
        band, selected, under the pointer or neither, in both themes (issue
        #77's rule)."""
        from PySide6.QtGui import QColor

        from gui.fight_list import (
            HOVER_TINT,
            OUTCOME_COLORS,
            QUIET_COLORS,
            SELECTION_TINT,
            HeaderDelegate,
            band_color,
        )
        from tests.unit.colour_measure import contrast
        for dark, base, text, highlight in ((False, '#ffffff', '#000000', '#0067c0'),
                                            (True, '#2d2d2d', '#ffffff', '#4cc2ff')):
            grounds = [QColor(base), band_color(QColor(base), QColor(text))]
            grounds += [HeaderDelegate._mix(ground, QColor(towards), tint) for ground in grounds
                        for towards, tint in ((highlight, SELECTION_TINT), (text, HOVER_TINT))]
            words = dict(OUTCOME_COLORS[dark], quiet=QUIET_COLORS[dark])
            for word, color in words.items():
                for ground in grounds:
                    self.assertGreaterEqual(contrast(color, ground.name()), 4.5,
                                            (word, dark, ground.name()))

    def test_an_unparseable_timestamp_keeps_its_text_without_a_date_header(self):
        entry = _entry('Lokkestiiz')
        entry.timestamp = 'unknown time'
        self.list.set_fights([entry])
        self.assertEqual(self.list.item(0).text(), 'Sunspire · Veteran')
        self.assertTrue(self.list.fight_item(0).text().endswith(' · unknown time'))

    def _show_scrollable_blocks(self):
        fights = []
        for block in range(3):
            for fight in range(4):
                entry = _entry(f'Boss {block}-{fight}', f'Zone {block}', str(100 + block))
                entry.timestamp = f'2026-10-21 21:{50 + block * 4 + fight:02}:00'
                fights.append(entry)
        self.list.set_fights(fights)
        self.list.resize(420, 70)
        self.list.show()
        _app.processEvents()
        self.assertGreater(self.list.verticalScrollBar().maximum(), 0)
        return fights

    def _scroll_fight_to_top(self, entry):
        bar = self.list.verticalScrollBar()
        rect = self.list.visualItemRect(self.list.item(self.list.row_of(entry)))
        bar.setValue(bar.value() + rect.top())
        _app.processEvents()

    def test_header_sticks_and_is_pushed_by_the_next_block(self):
        from gui.fight_list import BLOCK_ROLE

        fights = self._show_scrollable_blocks()
        self._scroll_fight_to_top(fights[4])
        block = self.list.item(self.list.row_of(fights[4])).data(BLOCK_ROLE)
        header = self.list._block_headers[block]
        self.assertIs(self.list._pinned_header, header)
        self.assertFalse(self.list.visualItemRect(header).intersects(self.list.viewport().rect()))
        self.assertEqual(self.list._pinned_rect.top(), 0)
        self.assertEqual(self.list._pinned_rect.width(), self.list.viewport().width())

        next_header = self.list._block_headers[block + 1]
        next_rect = self.list.visualItemRect(next_header)
        height = self.list._pinned_rect.height()
        desired_top = height // 2
        bar = self.list.verticalScrollBar()
        bar.setValue(bar.value() + next_rect.top() - desired_top)
        _app.processEvents()
        next_rect = self.list.visualItemRect(next_header)
        self.assertIs(self.list._pinned_header, header)
        self.assertLess(self.list._pinned_rect.top(), 0)
        self.assertEqual(self.list._pinned_rect.bottom(), next_rect.top() - 1)
        bar.setValue(bar.value() + next_rect.top())
        _app.processEvents()
        self.assertEqual(self.list.visualItemRect(next_header).top(), 0)
        self.assertIsNone(self.list._pinned_header)

    def test_the_pinned_header_hides_the_fight_under_it(self):
        """The first block has no band, and the style draws nothing behind
        such a row: the fight under the pinned header showed through it."""
        fights = self._show_scrollable_blocks()
        self._scroll_fight_to_top(fights[1])
        header = self.list._block_headers[0]
        self.assertIs(self.list._pinned_header, header)
        rect = self.list._pinned_rect
        pinned = self.list.viewport().grab(rect).toImage()
        self.list.scrollToTop()
        _app.processEvents()
        self.assertIsNone(self.list._pinned_header)
        self.assertEqual(self.list.visualItemRect(header).top(), 0)
        self.assertEqual(pinned, self.list.viewport().grab(rect).toImage())

    def test_the_header_stays_over_its_runs_result(self):
        """The rows under a block's last fight are the block's too: its
        header went with the fight, the result still on screen."""
        fights = self._show_scrollable_blocks()
        fights[3].trial_result = RESULT
        self.list.set_fights(fights)
        _app.processEvents()
        result = self.list.item(self.list.row_of(fights[3]) + 1)
        bar = self.list.verticalScrollBar()
        bar.setValue(bar.value() + self.list.visualItemRect(result).top() + 1)
        _app.processEvents()
        self.assertEqual(self.list.visualItemRect(result).top(), -1)
        self.assertIs(self.list._pinned_header, self.list._block_headers[0])
        # And the next block's header, a pixel from its place, pushes it
        self.assertEqual(self.list._pinned_rect.bottom() + 1,
                         self.list.visualItemRect(self.list._block_headers[1]).top())

    def test_a_small_scroll_paints_the_pinned_header_again(self):
        """Qt scrolls by moving the pixels it has, the pinned header's with
        them, and a header pinned before and after was not painted again: it
        was left a few pixels up or down. A picture of the list (grab)
        paints it all and shows nothing of this."""
        from PySide6.QtCore import QEvent, QObject
        fights = self._show_scrollable_blocks()
        self._scroll_fight_to_top(fights[1])
        rect = self.list._pinned_rect
        painted = []

        class Paints(QObject):
            def eventFilter(self, _watched, event):
                if event.type() == QEvent.Paint:
                    painted.append(event.region().boundingRect())
                return False

        paints = Paints()
        self.list.viewport().installEventFilter(paints)
        self.addCleanup(self.list.viewport().removeEventFilter, paints)
        bar = self.list.verticalScrollBar()
        bar.setValue(bar.value() + 3)
        _app.processEvents()
        self.assertEqual(self.list._pinned_rect, rect)
        self.assertTrue(any(region.contains(rect) for region in painted), painted)

    def test_a_press_on_the_pinned_header_opens_that_header_or_nothing(self):
        """Not the one pinned by the time of the release, and nothing when
        the list was filled anew between the two."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        fights = self._show_scrollable_blocks()
        opened = []
        self.list.instance_requested.connect(opened.append)
        self._scroll_fight_to_top(fights[1])
        point = self.list._pinned_rect.center()
        QTest.mousePress(self.list.viewport(), Qt.LeftButton, pos=point)
        self._scroll_fight_to_top(fights[5])
        self.assertIs(self.list._pinned_header, self.list._block_headers[1])
        QTest.mouseRelease(self.list.viewport(), Qt.LeftButton, pos=point)
        self.assertEqual(opened, [])

        QTest.mousePress(self.list.viewport(), Qt.LeftButton, pos=point)
        self.list.set_fights(fights)
        self._scroll_fight_to_top(fights[1])
        QTest.mouseRelease(self.list.viewport(), Qt.LeftButton, pos=point)
        self.assertEqual(opened, [])

    def test_a_drag_from_a_fight_ends_over_the_pinned_header(self):
        """The release of a press on a row is Qt's, wherever it comes: the
        list was left in the middle of a drag."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QAbstractItemView
        fights = self._show_scrollable_blocks()
        opened = []
        self.list.instance_requested.connect(opened.append)
        self._scroll_fight_to_top(fights[1])
        row = self.list.visualItemRect(self.list.item(self.list.row_of(fights[3])))
        QTest.mousePress(self.list.viewport(), Qt.LeftButton, pos=row.center())
        self.list.setState(QAbstractItemView.DragSelectingState)
        QTest.mouseRelease(self.list.viewport(), Qt.LeftButton,
                           pos=self.list._pinned_rect.center())
        self.assertEqual(self.list.state(), QAbstractItemView.NoState)
        self.assertEqual(opened, [])

    def test_the_hand_comes_with_the_pinned_header(self):
        """The header came under a pointer that did not move, after the hand
        had been set for the rows as they were."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QCursor
        fights = self._show_scrollable_blocks()
        before = QCursor.pos()
        self.addCleanup(QCursor.setPos, before)
        self._scroll_fight_to_top(fights[1])
        QCursor.setPos(self.list.viewport().mapToGlobal(self.list._pinned_rect.center()))
        self.list.scrollToTop()
        self.list.clear()  # nothing under the pointer: the arrow
        _app.processEvents()
        self.assertNotEqual(self.list.viewport().cursor().shape(), Qt.PointingHandCursor)
        self.list.set_fights(fights)
        self.list._hand_check.stop()
        self._scroll_fight_to_top(fights[1])
        for _ in range(3):
            _app.processEvents()
        self.assertIsNotNone(self.list._pinned_header)
        self.assertEqual(self.list.viewport().cursor().shape(), Qt.PointingHandCursor)

    def test_the_fight_under_the_pointer_is_shaded(self):
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtWidgets import QStyle, QStyleOptionViewItem
        self.list.set_fights([_entry('Lokkestiiz')])
        self.list.resize(420, 120)
        self.list.show()
        _app.processEvents()
        item = self.list.fight_item(0)
        shades = []
        for state in (QStyle.State_None, QStyle.State_MouseOver):
            option = QStyleOptionViewItem()
            self.list.initViewItemOption(option)
            option.rect = self.list.visualItemRect(item)
            option.state |= state
            image = QImage(self.list.viewport().size(), QImage.Format_RGB32)
            painter = QPainter(image)
            self.list.itemDelegate().paint(painter, option, self.list.indexFromItem(item))
            painter.end()
            shades.append(image.pixelColor(1, option.rect.center().y()).lightness())
        self.assertLess(shades[1], shades[0])

    def test_a_fight_without_a_name_keeps_the_hover_of_its_mark(self):
        """The (i) is in its own column, in a fight that has no boss or mob
        to name too; in the row's text it follows the first part."""
        entry = _entry('')
        entry.players[0]['build_issues'] = [{'title': 'No food', 'name': 'food'}]
        self.list.set_fights([entry])
        self.list.resize(420, 120)
        self.list.show()
        _app.processEvents()
        row = self.list.row_of(entry)
        self.assertTrue(self.list.item(row).text().startswith('1:40 ⓘ'))
        mark = self.list.issues_mark_rect(row)
        self.assertIsNotNone(mark)
        self.assertTrue(self.list.visualItemRect(self.list.item(row)).contains(mark))

    def test_sticky_header_click_and_tooltip_use_the_instance_action(self):
        from PySide6.QtCore import QEvent, QPoint, Qt
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtTest import QTest

        from gui.fight_list import INSTANCE_CUE

        fights = self._show_scrollable_blocks()
        self.list.resize(200, 70)  # narrower than a row in any system's font
        _app.processEvents()
        self._scroll_fight_to_top(fights[4])
        self.assertIsNotNone(self.list._pinned_header)
        row = self.list.row_of(fights[4])
        fights[4].players[0]["build_issues"] = [{"name": "Test issue"}]
        self.list.update_fight(fights[4])
        horizontal = self.list.horizontalScrollBar()
        self.assertGreater(horizontal.maximum(), 0)
        mark = self.list.issues_mark_rect(row)
        self.assertIsNotNone(mark)
        if mark.right() >= self.list.viewport().width():
            horizontal.setValue(min(horizontal.maximum(),
                                    horizontal.value() + mark.right()
                                    - self.list.viewport().width() // 2))
        _app.processEvents()
        mark = self.list.issues_mark_rect(row)
        self.assertTrue(self.list._pinned_rect.contains(mark.center()))
        point = mark.center()
        self.list._set_hand(point)
        self.assertEqual(self.list.viewport().cursor().shape(), Qt.PointingHandCursor)

        tooltip = QHelpEvent(QEvent.ToolTip, point,
                             self.list.viewport().mapToGlobal(point))
        _app.sendEvent(self.list.viewport(), tooltip)
        self.assertEqual(self.list.current_tooltip, INSTANCE_CUE)

        opened = []
        self.list.instance_requested.connect(opened.append)
        current = self.list.currentRow()
        expected = self.list.row(self.list._pinned_header)
        QTest.mouseClick(self.list.viewport(), Qt.LeftButton, pos=point)
        self.assertEqual(opened, [expected])
        self.assertEqual(self.list.currentRow(), current)
        QTest.mouseDClick(self.list.viewport(), Qt.LeftButton, pos=point)
        self.assertEqual(opened, [expected])

        outside = QPoint(point.x(), self.list._pinned_rect.bottom() + 2)
        QTest.mousePress(self.list.viewport(), Qt.LeftButton, pos=point)
        QTest.mouseMove(self.list.viewport(), outside)
        QTest.mouseRelease(self.list.viewport(), Qt.LeftButton, pos=outside)
        self.assertEqual(opened, [expected])

    def test_keyboard_selection_moves_clear_of_the_sticky_header(self):
        fights = self._show_scrollable_blocks()
        self._scroll_fight_to_top(fights[4])
        self.list.setCurrentRow(self.list.row_of(fights[4]))
        _app.processEvents()
        rect = self.list.visualItemRect(self.list.item(self.list.row_of(fights[4])))
        self.assertGreater(rect.top(), self.list._pinned_rect.bottom())

    def test_the_arrow_keys_never_leave_a_fight_under_the_pinned_header(self):
        """Up from a block's first fight: the last of the block above came
        to the list's top, wholly under the header pinned a moment later."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        fights = self._show_scrollable_blocks()
        self.list.select_fight(-1)
        _app.processEvents()
        keys = [Qt.Key_Up] * (len(fights) - 1) + [Qt.Key_Down] * (len(fights) - 1)
        for key in keys:
            QTest.keyClick(self.list, key)
            _app.processEvents()
            row = self.list.visualItemRect(self.list.currentItem())
            where = self.list.current_entry().boss_name
            self.assertFalse(self.list._pinned_rect.intersects(row), where)
            self.assertGreaterEqual(row.top(), 0, where)
            self.assertLess(row.bottom(), self.list.viewport().height(), where)
        self.assertIs(self.list.current_entry(), fights[-1])

    def test_sticky_header_reflows_on_resize_and_disappears_after_list_reset(self):
        fights = self._show_scrollable_blocks()
        self._scroll_fight_to_top(fights[4])
        header = self.list._pinned_header
        self.assertIsNotNone(header)
        row_count = self.list.count()
        self.list.resize(520, 72)
        self.list.refresh_art()
        _app.processEvents()
        self.assertIs(self.list._pinned_header, header)
        self.assertEqual(self.list._pinned_rect.width(), self.list.viewport().width())
        self.assertEqual(self.list.count(), row_count)
        self.assertEqual(self.list.accessibleName(), "Fights")

        self.list.clear()
        _app.processEvents()
        self.assertIsNone(self.list._pinned_header)
        self.assertFalse(self.list._pinned_rect.isValid())
        self.list.set_fights([_entry("One fresh fight")])
        self.list.scrollToTop()
        _app.processEvents()
        self.assertIsNone(self.list._pinned_header)

    def test_pinned_context_refreshes_once_after_bulk_review_load(self):
        from PySide6.QtTest import QSignalSpy

        checks = QSignalSpy(self.list._pinned_check.timeout)
        self.list.set_fights(self.fights * 25)
        _app.processEvents()
        self.assertEqual(checks.count(), 1)

    def test_selected_fight_remains_obvious_without_focus_at_all_text_sizes(self):
        from PySide6.QtGui import QFontMetrics, QPalette
        from PySide6.QtWidgets import QLineEdit

        from gui import text_size
        from tests.unit.colour_measure import contrast

        original = text_size.percent()
        other = QLineEdit()
        other.show()
        self.addCleanup(other.deleteLater)
        second = _entry('Iron Atronach', 'Craglorn', '888', 'NONE')
        themes = (('#ffffff', '#000000', '#0067c0', '#003e92'),
                  ('#1e1e1e', '#ffffff', '#4cc2ff', '#99ebff'))
        try:
            for percent in (100, 150, 200):
                for base, text, highlight, link in themes:
                    text_size.apply(percent)
                    self.list.set_fights([self.fights[0], second])
                    palette = QPalette(self.list.palette())
                    palette.setColor(QPalette.Base, base)
                    palette.setColor(QPalette.Text, text)
                    palette.setColor(QPalette.Highlight, highlight)
                    palette.setColor(QPalette.Link, link)
                    self.list.setPalette(palette)
                    self.list.restyle()
                    self.list.show()
                    self.list.select_fight(1)
                    other.setFocus()
                    _app.processEvents()
                    row = self.list.visualItemRect(self.list.fight_item(1))
                    unselected_row = self.list.visualItemRect(self.list.fight_item(0))
                    image = self.list.viewport().grab().toImage()
                    marker = image.pixelColor(1, row.center().y())
                    tint = image.pixelColor(4, row.center().y())
                    unselected = image.pixelColor(1, unselected_row.center().y())
                    ground = palette.color(QPalette.Base)
                    band = self.list.fight_item(1).background().color()
                    self.assertEqual(marker, palette.color(QPalette.Link))
                    self.assertGreaterEqual(contrast(marker.name(), ground.name()), 3)
                    self.assertGreaterEqual(contrast(marker.name(), band.name()), 3)
                    self.assertNotEqual(tint, ground)
                    self.assertNotEqual(marker, unselected)
                    self.assertFalse(self.list.hasFocus())
                    self.assertGreaterEqual(row.height(), QFontMetrics(self.list.font()).height())
        finally:
            text_size.apply(original)

    def test_header_and_result_rows_are_inert(self):
        from PySide6.QtCore import Qt

        from gui.fight_list import ENTRY_ROLE
        for row, (kind, _) in enumerate(self._rows()):
            item = self.list.item(row)
            if kind == 'fight':
                self.assertTrue(item.flags() & Qt.ItemIsSelectable)
                self.assertIn(item.data(ENTRY_ROLE), self.fights)
            else:
                self.assertEqual(item.flags(), Qt.NoItemFlags)
                self.assertIsNone(item.data(ENTRY_ROLE))
        self.assertTrue(self.list.item(0).font().bold())

    def test_alternate_blocks_lie_on_a_band(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QPalette

        from gui.fight_list import band_color
        palette = self.list.palette()
        band = band_color(palette.color(QPalette.Base), palette.color(QPalette.Text))
        styles = [self.list.item(row).background().style() for row in range(self.list.count())]
        self.assertEqual(styles, [Qt.NoBrush] * 4 + [Qt.SolidPattern] * 2 + [Qt.NoBrush] * 2)
        self.assertEqual(self.list.item(4).background().color(), band)
        self.assertNotEqual(band, palette.color(QPalette.Base))

    def test_the_band_follows_the_theme(self):
        from PySide6.QtGui import QColor, QPalette

        from gui.fight_list import band_color
        dark = QPalette(self.list.palette())
        dark.setColor(QPalette.Base, QColor('#1e1e1e'))
        dark.setColor(QPalette.Text, QColor('#ffffff'))
        self.list.setPalette(dark)
        self.assertEqual(self.list.item(4).background().color(),
                         band_color(QColor('#1e1e1e'), QColor('#ffffff')))
        # An inert row is not greyed out
        self.assertEqual(self.list.item(0).foreground().color(), QColor('#ffffff'))

    def test_fight_index_calls(self):
        self.assertEqual(self.list.fight_count(), 4)
        self.assertIs(self.list.entry_at(1), self.fights[0])
        self.assertIsNone(self.list.entry_at(0))
        self.assertEqual(self.list.row_of(self.fights[2]), 5)
        self.assertEqual(self.list.fight_item(2).text(), self.list.item(5).text())
        self.list.select_fight(-1)
        self.assertIs(self.list.current_entry(), self.fights[3])
        self.assertEqual(self.list.current_fight_index(), 3)

    def test_the_arrow_keys_step_over_the_inert_rows(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        self.list.show()
        self.list.select_fight(1)  # the run's last fight, above its result
        for expected in (2, 3):
            QTest.keyClick(self.list, Qt.Key_Down)
            self.assertEqual(self.list.current_fight_index(), expected)
        for expected in (2, 1):
            QTest.keyClick(self.list, Qt.Key_Up)
            self.assertEqual(self.list.current_fight_index(), expected)
        QTest.keyClick(self.list, Qt.Key_Home)
        self.assertEqual(self.list.current_fight_index(), 0)
        QTest.keyClick(self.list, Qt.Key_End)
        self.assertEqual(self.list.current_fight_index(), 3)

    def test_the_keys_with_no_fight_current(self):
        # Issue #196: a Settings replay leaves no fight current until its
        # fights are in, and Qt then starts every key at the first. End,
        # the page keys and the keys that move up go to the newest
        from PySide6.QtCore import QModelIndex, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QAbstractItemView
        self.list.show()
        for key, expected in ((Qt.Key_End, 3), (Qt.Key_PageDown, 3), (Qt.Key_Up, 3),
                              (Qt.Key_PageUp, 3), (Qt.Key_Home, 0), (Qt.Key_Down, 0)):
            self.list.setCurrentIndex(QModelIndex())
            QTest.keyClick(self.list, key)
            self.assertEqual(self.list.current_fight_index(), expected, key.name)
        # Shift+Tab and Tab, with tab key navigation on
        self.list.setCurrentIndex(QModelIndex())
        for action, expected in ((QAbstractItemView.MovePrevious, 3),
                                 (QAbstractItemView.MoveNext, 0)):
            row = self.list.moveCursor(action, Qt.NoModifier).row()
            self.assertIs(self.list.entry_at(row), self.fights[expected], action.name)

    def test_a_result_that_came_after_its_fight(self):
        from gui.fight_list import FightList
        listed = FightList()
        try:
            final = _entry('Nahviintaas')
            listed.add_fight(final)
            self.assertEqual(listed.count(), 2)
            final.trial_result = RESULT
            self.assertEqual(listed.update_fight(final), 1)
            self.assertEqual(listed.item(2).text(), '✓ Sunspire vet · Vitality 35/36 · 253,117 · 22:31')
            listed.update_fight(final)  # again: still one result row
            self.assertEqual(listed.count(), 3)
            # The next fight opens a block of its own
            listed.add_fight(_entry('Lokkestiiz'))
            self.assertEqual(listed.item(3).text(), 'Sunspire · Veteran · 21 Oct')
            self.assertIsNone(listed.update_fight(_entry('not listed')))
        finally:
            listed.deleteLater()


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestWindow(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from app_config import AppConfig
        from gui.main_window import MainWindow
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        config = AppConfig(path=root / 'config.json')
        config.set('log_path', str(root / 'Encounter.log'))
        config.set('update.check_enabled', False)
        self.win = MainWindow(config)
        self.win.worker_thread.quit()
        self.win.worker_thread.wait(3000)

    def tearDown(self):
        self.win.close()
        self.tmp.cleanup()

    def test_live_fights_follow_and_the_final_fight_shows_the_result(self):
        from PySide6.QtGui import QGuiApplication
        self.win._on_fight_completed(_entry('Lokkestiiz'))
        final = _entry('Nahviintaas', result=RESULT)
        self.win._on_fight_completed(final)
        # The newest fight is current, not the result row under it
        self.assertIs(self.win.history_list.current_entry(), final)
        # The strip is the pane's first line (a table's text opens with a
        # line break)
        shown = self.win.fight_view.toPlainText().lstrip()
        self.assertTrue(shown.startswith('✓ Sunspire vet · Vitality 35/36 · 253,117 · 22:31'))
        self.win._copy_current()
        self.assertIn('Vitality 35/36', QGuiApplication.clipboard().text())
        self.win.history_list.select_fight(0)
        self.assertNotIn('Vitality', self.win.fight_view.toPlainText())

    def test_copy_session_copies_the_list_as_a_recap(self):
        from PySide6.QtGui import QGuiApplication
        self.win._copy_session()
        self.assertEqual(self.win.statusBar().currentMessage(), "No fights to copy")
        self.win._on_fight_completed(_entry('Lokkestiiz'))
        self.win._on_fight_completed(_entry('Nahviintaas', result=RESULT))
        self.win._copy_session()
        text = QGuiApplication.clipboard().text()
        self.assertTrue(text.startswith('Sunspire · Veteran · 2026-10-21 21:50 to 21:51'))
        self.assertIn('Trash: 2 fights, 3:20', text)
        self.assertIn('Vitality 35/36', text)
        self.assertTrue(self.win.statusBar().currentMessage().startswith(
            'Session recap copied to clipboard for Discord, '))
        self.assertEqual(self.win.copy_session_action.shortcut().toString(), 'Ctrl+Shift+C')

    def test_a_late_result_redraws_the_fight_on_screen(self):
        final = _entry('Nahviintaas')
        self.win._on_fight_completed(final)
        self.assertNotIn('Vitality', self.win.fight_view.toPlainText())
        final.trial_result = RESULT
        self.win._on_fight_updated(final)
        self.assertIn('Vitality 35/36', self.win.fight_view.toPlainText())
        self.assertEqual(self.win.history_list.count(), 3)

    def test_review_lists_blocks_and_picks_the_last_fight(self):
        fights = [_entry('Lokkestiiz', result=RESULT), _entry('Lokkestiiz')]
        self.win._on_review_loaded('review.log', fights)
        self.assertEqual(self.win.history_list.count(), 5)
        self.assertIs(self.win.history_list.current_entry(), fights[-1])

    def test_review_banner_link_is_safe_keyboard_accessible_and_returns_to_live(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QAccessible
        from PySide6.QtTest import QTest

        from tests.unit.colour_measure import contrast

        live = _entry('Lokkestiiz')
        reviewed = _entry('Iron Atronach', 'Craglorn', '888', 'NONE')
        self.win._on_fight_completed(live)
        path = str(Path(self.tmp.name) / '<Trial & final>.log')
        self.win.show()
        self.win._on_review_loaded(path, [reviewed])
        _app.processEvents()

        self.assertTrue(self.win.back_to_live_action.isVisible())
        self.assertEqual(self.win.banner.textFormat(), Qt.RichText)
        self.assertTrue(self.win.banner.textInteractionFlags() & Qt.LinksAccessibleByMouse)
        self.assertTrue(self.win.banner.textInteractionFlags() & Qt.LinksAccessibleByKeyboard)
        self.assertIn('&lt;Trial &amp; final&gt;.log', self.win.banner.text())
        self.assertIn('href="esolog:back-to-live"', self.win.banner.text())
        self.assertNotIn(path, self.win.banner.text())
        self.assertGreaterEqual(contrast('#99ebff', '#37474f'), 4.5)
        # A screen reader hears the line itself, not a name in its place
        heard = QAccessible.queryAccessibleInterface(self.win.banner).text(QAccessible.Text.Name)
        self.assertIn('<Trial & final>.log', heard)
        self.assertTrue(heard.endswith('Back to live'), heard)

        # Several spaces in a name stay several
        self.win._review_path = 'D:/My  logs/a.log'
        self.win.banner.setText(self.win._review_banner_text())
        heard = QAccessible.queryAccessibleInterface(self.win.banner).text(QAccessible.Text.Name)
        self.assertIn('D:/My  logs/a.log', heard)
        self.win._review_path = path

        self.win._toggle_hide_names(True)
        self.assertIn('&lt;Trial &amp; final&gt;.log', self.win.banner.text())
        self.assertIn('Back to live</a>', self.win.banner.text())
        self.assertNotIn(self.tmp.name, self.win.banner.text())

        self.win.banner.setFocus()
        self.assertTrue(self.win.banner.hasFocus())
        QTest.keyClick(self.win.banner, Qt.Key_Tab)
        QTest.keyClick(self.win.banner, Qt.Key_Enter)
        _app.processEvents()
        self.assertIsNone(self.win._review_fights)
        self.assertIs(self.win.history_list.current_entry(), live)
        self.assertTrue(self.win.history_list.hasFocus())


if __name__ == '__main__':
    unittest.main()
