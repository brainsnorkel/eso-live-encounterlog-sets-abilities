#!/usr/bin/env python3
"""The buff timeline beside the DPS graph (issue #599), offscreen: off at
first; over or under the chart with a second at one x in both, at any width
and text size, in a fight the group fought on after too; the chart's
crosshair and its marked moment through the rows; which rows are drawn, their
menu and what the settings keep of it; the room each gets; and the main
window's part, its pop-ups and links among it."""

import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_dps_graph import _entry as _graph_entry
from tests.unit.test_gui import HAVE_QT, _ensure_app

_app = None
GROUP = [f"@player{n}" for n in range(1, 4)]


def _row(name, spans, scope="boss", **more):
    """A tracked item, up on one target over *spans*, in seconds."""
    up = sum(end - start for start, end in spans)
    return {"name": name, "kind": "uptime", "text": f"{name}:{up * 10}%", "uptime_pct": up * 10.0,
            "shown": True, "scope": scope,
            "intervals": [{"start_ms": start * 1000, "end_ms": end * 1000, "source": "@player1",
                           "target": target}
                          for start, end in spans
                          for target in (GROUP if scope == "group" else ["Sharpfang"])], **more}


TRACKED = [_row("Major Courage", [(0, 10)], "group"), _row("Major Force", [(1, 3), (6, 8)], "group"),
           _row("Taunt", [(0, 9)]), _row("Off-Balance", [(4, 6)]), _row("My & rule", [(2, 3)])]


def _entry(fought_on=0.0, tracked=TRACKED, players=3):
    """The graph tests' ten-second fight with rows, the group's last hit
    *fought_on* seconds after its end."""
    entry = _graph_entry(players=players)
    entry.tracked = tracked
    entry.player_names = [{"name": name, "group": True} for name in GROUP]
    if fought_on:
        entry.damage_series["window"] = {**entry.damage_series["window"],
                                         "last_s": entry.duration_s + fought_on}
    return entry


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class GraphTimelineTestCase(unittest.TestCase):

    def setUp(self):
        global _app
        _app = _ensure_app()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def _facts(self, entry):
        from gui.timeline_strip import fight_ms, players_in_fight
        return {"duration_ms": fight_ms(entry), "tracked": entry.tracked,
                "players": players_in_fight(entry.player_names)}

    def _panel(self, place="above", entry=None, size=(1000, 640), rows=None):
        """The tab on its own, shown, with the timeline at *place*."""
        from gui.dps_graph import DpsGraphPanel
        panel = DpsGraphPanel()
        self.addCleanup(panel.deleteLater)
        self.addCleanup(panel.hide)
        panel.set_timeline_settings({"timeline": place, "rows": rows or {}})
        panel.resize(*size)
        panel.show()
        self._show(panel, entry or _entry())
        return panel

    def _show(self, panel, entry):
        panel.show_graph(entry, False)
        panel.show_buffs(self._facts(entry))
        self._settle()

    def _settle(self):
        for _ in range(4):
            _app.processEvents()

    def _move(self, widget, x, y):
        """The pointer over *widget*: QTest.mouseMove sends nothing offscreen."""
        from PySide6.QtCore import QEvent, QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        pos = QPointF(x, y)
        _app.sendEvent(widget, QMouseEvent(QEvent.MouseMove, pos, widget.mapToGlobal(pos),
                                           Qt.NoButton, Qt.NoButton, Qt.NoModifier))

    def _columns_of(self, widget, color, y):
        """The x of the pixels of *color* on line *y* of *widget*."""
        image = widget.grab().toImage()
        return [x for x in range(image.width()) if image.pixel(x, y) == color.rgb()]


class TestOneTimeAxis(GraphTimelineTestCase):

    def _assert_one_axis(self, panel):
        from PySide6.QtCore import QPoint
        graph, strip = panel.graph, panel.strip
        self.assertEqual(strip.mapTo(panel, QPoint(0, 0)).x(), graph.mapTo(panel, QPoint(0, 0)).x())
        for ms in (0, 1000, 4000, 6000, 9999, 10_000):
            self.assertAlmostEqual(strip._x_for_ms(ms), graph._x_for(ms / 1000), places=3)

    def test_a_second_is_at_one_x_at_any_width_and_text_size(self):
        from gui import text_size
        self.addCleanup(text_size.apply, text_size.DEFAULT_PCT)
        for pct in (100, 200):
            text_size.apply(pct)
            for place in ("above", "below"):
                for width in (480, 760, 1400):
                    with self.subTest(pct=pct, place=place, width=width):
                        self._assert_one_axis(self._panel(place, size=(width, 700)))

    def test_it_stays_so_through_a_resize_and_a_new_text_size(self):
        from gui import text_size
        self.addCleanup(text_size.apply, text_size.DEFAULT_PCT)
        panel = self._panel()
        before = panel.graph.time_axis()
        panel.resize(1300, 700)
        self._settle()
        self.assertNotEqual(panel.graph.time_axis(), before)
        self._assert_one_axis(panel)
        text_size.apply(150)
        self._settle()
        self._assert_one_axis(panel)
        self.assertEqual(panel.strip_pane.height(), panel.strip.sizeHint().height())

    def test_with_every_row_scrolled_the_bar_moves_nothing(self):
        """The rows' scroll bar takes width from the strip and none from the
        chart: the strip has to keep the chart's axis and not fit its own."""
        rows = [_row(f"Rule {n}", [(4, 6)]) for n in range(24)]
        panel = self._panel(entry=_entry(tracked=rows), size=(760, 420))
        self.assertTrue(panel.strip_pane.verticalScrollBar().isVisible())
        self.assertLess(panel.strip.width(), panel.graph.width())
        self._assert_one_axis(panel)
        # Nor is the bar over the end of a row
        self.assertLess(panel.graph.time_axis()[0] + panel.graph.time_axis()[1], panel.strip.width())

    def test_a_bar_is_drawn_where_the_chart_has_its_seconds(self):
        """Off-Balance from 4 to 6 s: its bar's first and last pixel columns
        against the crosshair the chart draws at those seconds."""
        panel = self._panel()
        strip, graph = panel.strip, panel.graph
        y = int(strip._row_rect(strip.rows.index("Off-Balance")).center().y())
        bar = self._columns_of(strip, strip.row_color("Off-Balance"), y)
        self.assertTrue(bar)
        self.assertLessEqual(abs(bar[0] - graph._x_for(4)), 1.5)
        self.assertLessEqual(abs(bar[-1] + 1 - graph._x_for(6)), 1.5)

    def test_after_the_fights_end_the_rows_are_blank(self):
        """The group fought on for 5 s: the chart is 15 s long, the rows end
        at 10, and nothing after it is a row's to hover or click."""
        from PySide6.QtCore import QPointF
        panel = self._panel(entry=_entry(fought_on=5.0))
        graph, strip = panel.graph, panel.strip
        self.assertAlmostEqual(graph.time_axis()[2], 15.0)
        self._assert_one_axis(panel)
        row = strip._row_rect(0)
        self.assertAlmostEqual(row.right(), graph._x_for(10.0), places=3)
        after = QPointF(graph._x_for(13.0), row.center().y())
        self.assertIsNone(strip._row_at(after))
        self.assertIsNone(strip._intervals_at(after))
        image = strip.grab().toImage()
        blank = image.pixel(int(graph._x_for(13.2)), 1)  # over the rows, between two ticks
        self.assertEqual(image.pixel(int(graph._x_for(13.2)), int(row.center().y())), blank)
        self.assertNotEqual(image.pixel(int(graph._x_for(9.2)), int(row.center().y())), blank)
        # The pointer over it still moves the crosshair, on to the chart's end
        self._move(strip, after.x(), after.y())
        self.assertEqual(graph.hover_second, 13)

    def test_the_fight_tabs_strip_keeps_its_own_axis(self):
        from gui.timeline_strip import AXIS_HEIGHT, LABEL_WIDTH, MARGIN, SCOPE_WIDTH, TimelineStrip
        strip = TimelineStrip()
        self.addCleanup(strip.deleteLater)
        strip.resize(800, 100)
        strip.set_timeline(**self._facts(_entry()))
        self.assertEqual(strip._track_span(), (LABEL_WIDTH + SCOPE_WIDTH,
                                               800 - LABEL_WIDTH - SCOPE_WIDTH - MARGIN))
        beside = self._panel(rows=dict.fromkeys(strip.rows, True)).strip
        self.assertEqual(beside.rows, strip.rows)
        self.assertEqual(strip.sizeHint().height() - beside.sizeHint().height(), AXIS_HEIGHT)


class TestTheChartsLines(GraphTimelineTestCase):

    def test_the_crosshair_goes_through_both_from_either(self):
        panel = self._panel()
        graph, strip = panel.graph, panel.strip
        y = strip._row_rect(0).center().y()
        self._move(strip, graph._x_for(5.2), y)
        self.assertEqual(graph.hover_second, 5)
        self._settle()
        self.assertEqual([round(x) for x in strip._lines_drawn], [round(graph._x_for(5))])
        self._move(strip, 5, y)  # over a label
        self.assertIsNone(graph.hover_second)
        self._move(graph, graph._x_for(7), graph._plot_rect().center().y())
        self._settle()
        self.assertEqual([round(x) for x in strip._lines_drawn], [round(graph._x_for(7))])
        self._leave(graph)
        self._settle()
        self.assertEqual(strip._lines_drawn, [])
        self._move(strip, graph._x_for(3), y)
        self._leave(strip)
        self.assertIsNone(graph.hover_second)
        self.assertTrue(strip.hasMouseTracking())  # moves with no button down

    def _leave(self, widget):
        from PySide6.QtCore import QEvent
        _app.sendEvent(widget, QEvent(QEvent.Leave))

    def test_a_move_paints_a_few_columns_and_they_come_out_the_same(self):
        """The columns painted at a move of the crosshair, bars passed over
        outside them, against the whole strip painted at once: solid,
        hatched, faded, stacking and one-pixel bars."""
        from PySide6.QtCore import QRect, Qt
        from PySide6.QtGui import QImage, QPainter, QRegion
        from PySide6.QtWidgets import QWidget
        rows = [
            _row("Solid", [(0, 2), (4, 6), (8, 10)]),
            _row("Hatched", [(1, 9)], "group"),
            _row("Faded", [(0, 3), (5, 10)], fight_pct=80.0),
            _row("Short", [(s, s) for s in range(11)]),
            {**_row("Stacks", []), "kind": "stacks", "max_stacks": 3, "intervals": [
                {"start_ms": s * 1000, "end_ms": s * 1000 + 1000, "target": "Sharpfang",
                 "stacks": 1 + s % 3} for s in range(10)]},
        ]
        rows[1]["intervals"] = rows[1]["intervals"][:1]
        panel = self._panel()
        strip = panel.strip
        strip.set_timeline(10_000, rows, window=[[2000, 7000]], players=GROUP)
        panel.graph.set_hover(5)
        self._settle()

        def painted(region):
            image = QImage(strip.size(), QImage.Format_ARGB32_Premultiplied)
            image.fill(Qt.white)
            painter = QPainter(image)
            strip.render(painter, region.boundingRect().topLeft(), region, QWidget.RenderFlag(0))
            painter.end()
            return image

        whole = painted(QRegion(strip.rect()))
        for left in range(0, strip.width() - 5, 7):
            part = QRect(left, 0, 5, strip.height())
            self.assertEqual(painted(QRegion(part)).copy(part), whole.copy(part), left)
        self.assertEqual(strip._exposed, (float("-inf"), float("inf")))

    def test_only_the_columns_of_the_line_are_painted_again(self):
        from PySide6.QtCore import QEvent, QObject
        panel = self._panel()
        strip = panel.strip
        panel.graph.set_hover(2)
        self._settle()
        seen = []

        class Paints(QObject):
            def eventFilter(self, _watched, event):
                if event.type() == QEvent.Paint:
                    seen.append(event.region())
                return False

        paints = Paints()
        strip.installEventFilter(paints)
        self.addCleanup(strip.removeEventFilter, paints)
        graph = panel.graph
        for move, columns in ((lambda: graph.set_hover(8), (2, 8)), (lambda: graph.set_hover(None), (8,)),
                              (lambda: panel.set_cursor_ms(5000), (5,)),
                              (lambda: panel.set_cursor_ms(None), (5,))):
            seen.clear()
            move()
            self._settle()
            painted = [rect for region in seen for rect in region]
            self.assertLessEqual(sum(rect.width() for rect in painted), 5 * len(columns), columns)
            for second in columns:
                self.assertTrue(any(rect.left() <= graph._x_for(second) <= rect.right() + 1
                                    for rect in painted), (second, painted))

    def test_the_moment_marked_goes_through_the_rows(self):
        from PySide6.QtGui import QPalette
        panel = self._panel()
        strip, graph = panel.strip, panel.graph
        highlight = strip.palette().color(QPalette.Highlight)
        self.assertEqual(self._columns_of(strip, highlight, 1), [])
        panel.set_cursor_ms(7500, "Died · Slap")
        columns = self._columns_of(strip, highlight, 1)
        self.assertTrue(columns)
        self.assertLessEqual(abs(columns[0] - graph._x_for(7.5)), 2)
        self._show(panel, _entry())  # another fight: the mark goes from both
        self.assertEqual(self._columns_of(strip, highlight, 1), [])


class TestWhereItStands(GraphTimelineTestCase):

    def test_off_the_tab_is_as_it_was(self):
        from gui.dps_graph import MARGIN_LEFT, DpsGraphPanel
        from gui.text_size import scaled_px
        panel = DpsGraphPanel()  # with no settings: off
        self.addCleanup(panel.deleteLater)
        self.addCleanup(panel.hide)
        panel.resize(1000, 640)
        panel.show()
        self._show(panel, _entry())
        self.assertEqual(panel.timeline_place, "off")
        self.assertFalse(panel.strip_pane.isVisible())
        self.assertFalse(panel.rows_button.isVisible())
        self.assertEqual(panel.graph.time_axis()[0], scaled_px(MARGIN_LEFT))
        self.assertEqual(panel.graph.height(), panel.legend.height())

    def test_above_below_and_off_again(self):
        from gui.timeline_strip import LABEL_WIDTH, SCOPE_WIDTH
        panel = self._panel("off", size=(1300, 640))
        for index, above in ((1, True), (2, False), (1, True)):
            panel.timeline_picker.setCurrentIndex(index)
            self._settle()
            self.assertTrue(panel.strip_pane.isVisible())
            self.assertTrue(panel.rows_button.isVisible())
            self.assertEqual(panel.strip_pane.y() < panel.graph.y(), above)
            self.assertEqual(panel.graph.time_axis()[0], LABEL_WIDTH + SCOPE_WIDTH)
            self.assertEqual(panel.graph.height() + panel.strip_pane.height(), panel.legend.height())
        panel.timeline_picker.setCurrentIndex(0)
        self._settle()
        self.assertFalse(panel.strip_pane.isVisible())
        self.assertEqual(panel.graph.height(), panel.legend.height())

    def test_a_fight_with_no_row_has_the_chart_alone(self):
        from gui.dps_graph import MARGIN_LEFT
        panel = self._panel(entry=_entry(tracked=[]))
        self.assertFalse(panel.strip_pane.isVisible())
        self.assertFalse(panel.rows_button.isEnabled())
        self.assertEqual(panel.graph.time_axis()[0], MARGIN_LEFT)
        self._show(panel, _entry())
        self.assertTrue(panel.strip_pane.isVisible())
        self.assertTrue(panel.rows_button.isEnabled())

    def test_the_rows_have_their_height_and_scroll_when_the_chart_needs_it(self):
        rows = [_row(f"Rule {n}", [(4, 6)]) for n in range(19)]
        panel = self._panel(entry=_entry(tracked=rows), size=(1000, 720))
        self.assertEqual(panel.strip_pane.height(), panel.strip.sizeHint().height())
        self.assertFalse(panel.strip_pane.verticalScrollBar().isVisible())
        panel.resize(1000, 430)
        self._settle()
        self.assertGreaterEqual(panel.graph.height(), panel.graph.minimumHeight())
        self.assertLess(panel.strip_pane.height(), panel.strip.sizeHint().height())
        self.assertTrue(panel.strip_pane.verticalScrollBar().isVisible())

    def test_short_of_room_the_chart_has_a_need_that_grows_with_the_text(self):
        """At 200% text in a low tab the chart gets more than its least
        height, whose two dps figures ran into each other, and the rows
        scroll."""
        from gui import text_size
        self.addCleanup(text_size.apply, text_size.DEFAULT_PCT)
        text_size.apply(200)
        rows = [_row(f"Rule {n}", [(4, 6)]) for n in range(19)]
        panel = self._panel(entry=_entry(tracked=rows), size=(1000, 600))
        self.assertGreater(panel.graph.height(), panel.graph.minimumHeight() + 20)
        least = panel.strip_pane.minimumSizeHint().height()
        self.assertGreaterEqual(panel.strip_pane.height(), least)
        self.assertTrue(panel.strip_pane.verticalScrollBar().isVisible())
        self.assertGreaterEqual(panel.column.minimumSizeHint().height(),
                                panel.graph.minimumHeight() + least)

    def test_a_new_text_size_alone_gives_the_rows_their_height(self):
        """With the chart's column as large as before: nothing else has it
        share its height out again."""
        from gui import text_size
        self.addCleanup(text_size.apply, text_size.DEFAULT_PCT)
        panel = self._panel()
        size = panel.column.size()
        panel.column.setFixedSize(size)
        self._settle()
        before = panel.strip_pane.height()
        text_size.apply(150)
        self._settle()
        self.assertEqual(panel.column.size(), size)
        self.assertGreater(panel.strip_pane.height(), before)
        self.assertEqual(panel.strip_pane.height(), panel.strip.sizeHint().height())
        self.assertEqual(panel.graph.height(), size.height() - panel.strip_pane.height())

    def test_the_tab_is_never_too_low_for_the_chart_and_its_controls(self):
        """The controls and the heading take more lines in a narrow tab, and
        the tab asks for their height: with one line counted, the chart's
        foot, where its times are, was cut off at the window's least
        height. The heading is long enough to wrap in any font: with the
        narrow ones of Linux and macOS a short one had one line at every
        width, and so had the controls."""
        from PySide6.QtWidgets import QMainWindow
        from gui import text_size
        from gui.dps_graph import DpsGraphPanel
        self.addCleanup(text_size.apply, text_size.DEFAULT_PCT)
        for pct in (100, 150, 200):
            for place in ("off", "above", "below"):
                with self.subTest(pct=pct, place=place):
                    text_size.apply(pct)
                    panel, window = DpsGraphPanel(), QMainWindow()
                    self.addCleanup(window.deleteLater)
                    self.addCleanup(window.hide)
                    panel.set_timeline_settings({"timeline": place})
                    window.setCentralWidget(panel)
                    window.resize(1500, 900)
                    window.show()
                    entry = _entry()
                    entry.boss_name = "Sharpfang " * 12
                    self._show(panel, entry)
                    lows = []
                    for width in (1500, 700, 420, 1500):
                        for _ in range(2):  # the least height follows the width
                            window.resize(width, 100)
                            self._settle()
                        lows.append(window.minimumHeight())
                        self.assertEqual(panel.column.height(),
                                         panel.column.minimumSizeHint().height())
                        self.assertLessEqual(panel.graph.geometry().bottom(),
                                             panel.column.rect().bottom())
                    self.assertGreater(lows[2], lows[0])
                    self.assertEqual(lows[3], lows[0])  # and a wide tab is as low as before

    def test_the_controls_wrap_and_a_wide_one_is_squeezed(self):
        """The timeline's controls go to a line of their own where the
        first is full; a control wider than the whole line has the line."""
        panel = self._panel(size=(1300, 640))
        show, beside = panel.mode.parentWidget(), panel.timeline_picker.parentWidget()
        self.assertEqual(show.geometry().center().y(), beside.geometry().center().y())
        self.assertEqual(show.width(), show.sizeHint().width())
        wide = show.sizeHint().width()
        for width in (wide + 20, wide - 20):
            panel._controls.setGeometry(panel.rect().adjusted(0, 0, width - panel.width(), 0))
            self.assertGreater(beside.y(), show.y())
            self.assertEqual(show.width(), min(wide, width))

    def test_a_narrow_tab_cuts_the_labels_before_the_plot(self):
        """At the chart's least width the labels have a quarter of it, the
        word for whose effect it is dropped and in the label's hover still;
        the tab's least width is what it was."""
        from PySide6.QtCore import QPointF
        from gui.dps_graph import MARGIN_RIGHT
        panel = self._panel()
        wide = panel.minimumSizeHint().width()
        graph, strip = panel.graph, panel.strip
        panel.column.setFixedWidth(360)
        self._settle()
        left, width, _seconds = graph.time_axis()
        self.assertEqual((left, width), (90, 360 - 90 - MARGIN_RIGHT))
        self.assertEqual(strip._columns(), (90, 0))
        metrics = strip.fontMetrics()
        self.assertLessEqual(metrics.horizontalAdvance(strip._painted_label(
            "Off-Balance", {"label": "Off-Balance on 97 of 120 mobs"}, metrics)), 90)
        middle = strip._row_rect(strip.rows.index("Off-Balance")).center().y()
        self.assertEqual(strip._label_at(QPointF(80, middle)), ("Off-Balance:20%", "boss"))
        self.assertIsNone(strip._label_at(QPointF(100, middle)))
        panel.timeline_picker.setCurrentIndex(0)
        self.assertLessEqual(wide - panel.minimumSizeHint().width(), panel.rows_button.sizeHint().width() + 10)


class TestTheRows(GraphTimelineTestCase):

    def _actions(self, panel):
        panel.rows_menu.aboutToShow.emit()
        return {action.text(): action for action in panel.rows_menu.actions() if action.text()}

    def test_those_that_are_nearly_always_up_are_left_out_at_first(self):
        """And a rule the app does not know is drawn; each row has the
        colour it has on the Fight tab, where all of them are."""
        from effect_rules import DEFAULT_RULES, parse_rules
        from gui.dps_graph import STEADY_ROWS
        from gui.timeline_strip import TimelineStrip
        panel = self._panel()
        self.assertEqual(panel.strip.rows, ["Major Force", "Off-Balance", "My & rule"])
        self.assertEqual(panel.strip.every_row, [row["name"] for row in TRACKED])
        fight_tab = TimelineStrip()
        self.addCleanup(fight_tab.deleteLater)
        fight_tab.set_timeline(**self._facts(_entry()))
        for name in panel.strip.rows:
            self.assertEqual(panel.strip.row_color(name), fight_tab.row_color(name))
        # Each is a default rule's name: a rule renamed in the defaults
        # would come back as a row here
        rules, _errors = parse_rules(DEFAULT_RULES)
        self.assertLessEqual(STEADY_ROWS, {rule.name for rule in rules})

    def test_the_menu_ticks_rows_and_says_so_once(self):
        panel = self._panel()
        saved = []
        panel.timeline_changed.connect(saved.append)
        actions = self._actions(panel)
        self.assertEqual(list(actions), ["Major Courage", "Major Force", "Taunt", "Off-Balance",
                                         "My && rule", "Every row", "The usual rows"])
        self.assertEqual([a.isChecked() for a in actions.values() if a.isCheckable()],
                         [False, True, False, True, True])
        actions["Taunt"].trigger()
        self.assertEqual(panel.strip.rows, ["Major Force", "Taunt", "Off-Balance", "My & rule"])
        actions["My && rule"].trigger()
        self.assertEqual(panel.strip.rows, ["Major Force", "Taunt", "Off-Balance"])
        self.assertEqual(saved[-1], {"timeline": "above", "rows": {"Taunt": True, "My & rule": False}})
        self.assertEqual(len(saved), 2)
        # Back to what it is at first: nothing to keep
        actions["Taunt"].trigger()
        self.assertEqual(saved[-1]["rows"], {"My & rule": False})

    def test_every_row_and_the_usual_ones(self):
        panel = self._panel(rows={"Off-Balance": False})
        self.assertEqual(panel.strip.rows, ["Major Force", "My & rule"])
        self._actions(panel)["Every row"].trigger()
        self.assertEqual(panel.strip.rows, panel.strip.every_row)
        # In the next fight too, whatever rows it has
        self._show(panel, _entry(tracked=[_row("Lucent Echoes", [(0, 5)], "group"), *TRACKED]))
        self.assertEqual(panel.strip.rows, panel.strip.every_row)
        self._actions(panel)["The usual rows"].trigger()
        self.assertEqual(panel.strip.rows, ["Major Force", "Off-Balance", "My & rule"])
        self.assertEqual(panel.timeline_settings["rows"], {})

    def test_with_every_row_unticked_the_menu_is_still_there(self):
        panel = self._panel(entry=_entry(tracked=[_row("Taunt", [(0, 9)])]))
        self.assertFalse(panel.strip_pane.isVisible())
        self.assertTrue(panel.rows_button.isEnabled())
        self._actions(panel)["Taunt"].trigger()
        self._settle()
        self.assertTrue(panel.strip_pane.isVisible())

    def test_the_menu_stays_open_at_a_tick(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        panel = self._panel()
        menu = panel.rows_menu
        menu.popup(panel.mapToGlobal(QPoint(10, 10)))
        self.addCleanup(menu.close)
        self._settle()
        taunt = next(a for a in menu.actions() if a.text() == "Taunt")
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(taunt).center())
        self.assertTrue(menu.isVisible())
        self.assertTrue(taunt.isChecked())
        self.assertIn("Taunt", panel.strip.rows)
        menu.setActiveAction(taunt)
        QTest.keyClick(menu, Qt.Key_Space)
        self.assertTrue(menu.isVisible())
        self.assertNotIn("Taunt", panel.strip.rows)
        # A live fight drawn meanwhile leaves the open menu's lines alone
        self._show(panel, _entry())
        self.assertIn(taunt, menu.actions())
        usual = next(a for a in menu.actions() if a.text() == "The usual rows")
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(usual).center())
        self.assertFalse(menu.isVisible())

    def test_the_release_of_the_opening_click_ticks_nothing(self):
        """The button opens the menu at the press, and a long menu is put
        over the button: the release of that click is over a row. So at the
        second opening too, after a tick."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        panel = self._panel()
        menu = panel.rows_menu
        self.addCleanup(menu.close)
        for ticks in (False, True):
            menu.popup(panel.mapToGlobal(QPoint(10, 10)))
            self._settle()
            taunt = next(a for a in menu.actions() if a.text() == "Taunt")
            at = menu.actionGeometry(taunt).center()
            QTest.mouseRelease(menu, Qt.LeftButton, pos=at)
            self.assertEqual(taunt.isChecked(), False)
            self.assertEqual(panel.timeline_settings["rows"], {})
            if not ticks:
                QTest.mouseClick(menu, Qt.LeftButton, pos=at)
                self.assertEqual(panel.timeline_settings["rows"], {"Taunt": True})
                QTest.mouseClick(menu, Qt.LeftButton, pos=at)
            menu.close()
            self._settle()

    def test_settings_edited_by_hand(self):
        from gui.dps_graph import DpsGraphPanel
        panel = DpsGraphPanel()
        self.addCleanup(panel.deleteLater)
        for junk in (None, "above", [], {"timeline": "left", "rows": ["Taunt"]},
                     {"timeline": None, "rows": {"Taunt": "yes"}}, {"timeline": ["above"]}):
            with self.subTest(junk=junk):
                panel.set_timeline_settings(junk)
                self.assertEqual(panel.timeline_settings, {"timeline": "off", "rows": {}})

    def test_the_sum_rows_are_ticked_too(self):
        entry = _entry()
        panel = self._panel(entry=entry)
        crit = {"name": "Crit damage", "label": "Crit damage +41%", "scope": "boss",
                "stacks_max": 75, "intervals": [{"start_ms": 0, "end_ms": 10_000, "stacks": 41}]}
        panel.show_buffs({**self._facts(entry), "crit": crit})
        self.assertEqual(panel.strip.rows[-1], "Crit damage")
        self._actions(panel)["Crit damage"].trigger()
        self.assertNotIn("Crit damage", panel.strip.rows)
        self.assertEqual(panel.timeline_settings["rows"], {"Crit damage": False})

    def test_what_a_reader_hears(self):
        from PySide6.QtGui import QAccessible
        panel = self._panel()
        iface = QAccessible.queryAccessibleInterface(panel.strip)
        self.assertEqual(iface.text(QAccessible.Name), "Buff timeline")
        self.assertEqual(panel.strip.accessibleDescription().split("\n"),
                         ["Major Force:40% group", "Off-Balance:20% boss", "My & rule:10% boss"])
        self.assertEqual(panel.timeline_picker.accessibleName(), "Buff timeline")
        self.assertEqual(panel.rows_button.accessibleName(), "Buff timeline: rows")


class TestMainWindow(GraphTimelineTestCase):

    def _window(self, *entries):
        from app_config import AppConfig
        from gui.main_window import MainWindow
        config = AppConfig(path=self.root / "config.json")
        config.set("log_path", str(self.root / "Encounter.log"))
        config.set("update.check_enabled", False)
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        self.addCleanup(win.close)
        win.resize(1200, 800)
        win.show()
        for entry in entries:
            win._on_fight_completed(entry)
        win.graph_action.trigger()
        self._settle()
        return win

    def _on_disk(self):
        return json.loads((self.root / "config.json").read_text(encoding="utf-8"))["graph"]

    def test_the_choice_is_saved_and_read_again(self):
        win = self._window(_entry())
        panel = win.dps_panel
        self.assertFalse(panel.strip_pane.isVisible())
        panel.timeline_picker.setCurrentIndex(2)
        self.assertTrue(panel.strip_pane.isVisible())
        self.assertEqual(self._on_disk(), {"timeline": "below", "rows": {}})
        panel._tick_row("Taunt", True)
        self.assertEqual(self._on_disk(), {"timeline": "below", "rows": {"Taunt": True}})
        again = self._window(_entry())
        self.assertEqual(again.dps_panel.timeline_place, "below")
        self.assertIn("Taunt", again.dps_panel.strip.rows)

    def test_it_follows_the_list_and_goes_with_the_last_fight(self):
        first, second = _entry(), _entry(tracked=[_row("Off-Balance", [(0, 3)])])
        win = self._window(first, second)
        panel = win.dps_panel
        panel.timeline_picker.setCurrentIndex(1)
        self.assertEqual(panel.strip.rows, ["Off-Balance"])
        win.history_list.select_fight(0)
        self.assertEqual(panel.strip.rows, ["Major Force", "Off-Balance", "My & rule"])
        # The same data as the Fight tab's
        self.assertEqual(panel.strip.summary_html("Off-Balance"),
                         win.timeline_strip.summary_html("Off-Balance"))
        win._show_placeholder("No fight")
        self.assertEqual((panel.strip.rows, panel.strip.every_row), ([], []))

    def test_hide_names_reaches_its_pop_up(self):
        win = self._window(_entry())
        panel = win.dps_panel
        panel.timeline_picker.setCurrentIndex(1)
        self.assertIn("@player1", panel.strip.summary_html("Off-Balance"))
        win.hide_names_action.setChecked(True)
        self._settle()
        self.assertNotIn("@player1", panel.strip.summary_html("Off-Balance"))

    def test_a_pop_up_links_to_the_events_and_closes_with_its_fight(self):
        from PySide6.QtCore import QPoint
        from gui.death_render import events_href
        from gui.timeline_strip import SummaryPopup
        from tests.unit.test_events_tab_gui import _fight
        entry = _fight()
        entry.tracked = [_row("Off-Balance", [(4, 6)])]
        win = self._window(_entry(), entry)
        panel = win.dps_panel
        panel.timeline_picker.setCurrentIndex(1)
        popup = panel.strip.show_summary("Off-Balance", QPoint(50, 50), at_ms=5000)
        self.assertIn(events_href(5000), popup.label.text())
        popup.label.linkActivated.emit(events_href(5000))
        self.assertIs(win.fight_tabs.currentWidget(), win.events_view)
        win.fight_tabs.setCurrentWidget(panel)
        panel.strip.show_summary("Off-Balance", QPoint(50, 50))
        open_now = [p for p in win.findChildren(SummaryPopup) if p.isVisible()]
        self.assertEqual(len(open_now), 1)
        win._redraw_fight()  # the same fight, the same figures: it stays
        self.assertTrue(open_now[0].isVisible())
        win.history_list.select_fight(0)
        self._settle()
        self.assertEqual([p for p in win.findChildren(SummaryPopup) if p.isVisible()], [])


if __name__ == "__main__":
    unittest.main()
