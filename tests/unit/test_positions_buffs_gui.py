#!/usr/bin/env python3
"""The picked buff in the Fight replay window (issue #678), offscreen: Show's
Buff and the button that opens the same menu, the pick kept from fight to
fight, what the canvas is told, the table's column in Most from's place, the
strip under the scrub bar, the words of the description and of Ctrl+C, and
the window unchanged with none picked. The fight is the hand-made one of
test_positions_window_gui (12 s long; the damage dealer dies at 6 s, the
tank at 11), with bars of a buff put on a copy of its entry."""

import copy
import os
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT
from tests.unit.test_positions_window_gui import (
    DPS,
    END,
    HEALER,
    START,
    TANK,
    TWIN_BACK_AT,
    PositionsTestCase,
    boss_twins,
    split_and_states,
)

T, H, D = "@tester", "@healer", "@dps"      # the tank is the logging player; numbers 2, 3 and 1
LENGTH = END - START


def row(name, *held, **about):
    """A row of the fight's timeline: a bar for each (target, source, start,
    end)."""
    from effect_rules import Interval
    return {"name": name, "scope": "group", "shown": True,
            "intervals": [Interval(start, end, None, target, source) for target, source, start, end in held],
            **about}


# The healer gives it to the other two and has their own; the tank gives the
# damage dealer a shorter copy beside it
SLAYER = row("Major Slayer", (D, H, 1000, 5000), (T, H, 1000, 9000), (H, H, 1000, 9000), (D, T, 2000, 3000))
# No icon of its own; each has their own copy alone, the damage dealer's from the healer
WARD = row("Pearlescent Ward", (D, H, 0, LENGTH), (T, T, 0, LENGTH))


def read_back(name="Minor Toughness", *held):
    from replay_buffs import Buff, Held
    return Buff(name, "ability_buff_minor_toughness",
                tuple(Held(*h) for h in held or ((D, H, 0, 6000), (H, T, 0, 6000))), False)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class BuffTestCase(PositionsTestCase):

    def _entry(self, *rows):
        entry = copy.copy(self.entry)
        entry.tracked = list(rows)
        return entry

    def _states(self, *buffs):
        states = copy.copy(self.states)
        states.buffs = tuple(buffs)
        return states

    def _shown(self, *rows, into=2500, pick="Major Slayer", read=(), **about):
        """The window on the fight with *rows* at *into* ms, *pick* picked."""
        with mock.patch.object(self, "states", self._states(*read)):
            window = self._window(self._entry(*(rows or (SLAYER,))), t=START + into, unit=None, **about)
        if pick:
            window.set_buff(pick)
            self._settle()
        return window

    def _settle(self):
        from PySide6.QtCore import QCoreApplication, QEvent
        app = QCoreApplication.instance()
        for _ in range(3):
            QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
            app.processEvents()

    def _cell(self, window, key, role=None, column=None):
        from PySide6.QtCore import Qt

        from gui.positions_window import FROM_COL
        model = window.model
        return model.data(model.index(model.row_of(key), FROM_COL if column is None else column),
                          Qt.DisplayRole if role is None else role)

    def _items(self, window):
        return [(action.text(), action.isChecked()) for action in window.buff_menu.actions()]

    def _open(self, window, entry, states=None):
        """Another fight in the same window, its lines read."""
        from fight_reread import RereadEvent
        window.open(entry, START + 2500, None, dark=False)
        window.reread_done(RereadEvent("loaded", entry.locator, states or self._states()))
        self._settle()


# ------------------------------------------------------------- the picking --

class TestTheMenu(BuffTestCase):

    def test_none_first_then_what_the_fight_offers(self):
        window = self._shown(SLAYER, WARD, pick="", read=(read_back(),))
        self.assertEqual(self._items(window), [("None", True), ("Major Slayer", False),
                                               ("Pearlescent Ward", False), ("Minor Toughness", False)])
        actions = window.buff_menu.actions()
        self.assertTrue(all(action.isCheckable() for action in actions))
        self.assertTrue(actions[0].icon().isNull())
        self.assertFalse(any(action.icon().isNull() for action in actions[1:]))
        self.assertTrue(window.buff_menu.menuAction().isEnabled())
        self.assertIn(window.buff_menu.menuAction(), window.show_menu.actions())

    def test_one_at_a_time_from_either_place(self):
        window = self._shown(SLAYER, WARD, pick="")
        self.assertIs(window.buff_button.menu(), window.buff_menu)
        actions = window.buff_menu.actions()
        actions[2].trigger()
        self.assertEqual((window.buff(), [on for _text, on in self._items(window)]),
                         ("Pearlescent Ward", [False, False, True]))
        actions[1].trigger()
        self.assertEqual((window.buff(), [on for _text, on in self._items(window)]),
                         ("Major Slayer", [False, True, False]))
        actions[0].trigger()
        self.assertEqual((window.buff(), self._items(window)[0]), ("", ("None", True)))

    def test_greyed_with_the_reason_when_there_is_nothing_to_pick(self):
        from gui.positions_window import (
            BUFF_MENU_TIP,
            BUFF_NO_CHOICE,
            BUFF_NO_FIGHT,
            BUFF_UNREAD,
            NO_LOCATOR,
            READING,
            PositionsWindow,
        )
        bare = PositionsWindow()
        self.addCleanup(bare.deleteLater)
        window = self._window(self._entry(row("Mine", (D, D, 0, 100), scope="self")), unit=None)
        waiting = self._window(self._entry(), load=False)
        unread = self._window(self._entry(SLAYER), load=False)
        unread._drop_states(NO_LOCATOR)
        unread._bind()
        for shown, why in ((bare, BUFF_NO_FIGHT), (window, BUFF_NO_CHOICE), (waiting, READING),
                           (unread, BUFF_UNREAD)):
            entry = shown.buff_menu.menuAction()
            self.assertEqual((entry.isEnabled(), entry.toolTip(), shown.buff_menu.accessibleDescription()),
                             (False, why, why))
        entry = self._shown().buff_menu.menuAction()
        self.assertEqual((entry.isEnabled(), entry.toolTip()), (True, BUFF_MENU_TIP))

    def test_it_is_filled_again_for_other_buffs_only(self):
        window = self._shown(SLAYER)
        kept = window.buff_menu.actions()
        window.entry_updated(window.entry, False)
        window._redraw_now()
        self.assertEqual(window.buff_menu.actions(), kept)
        window.entry.tracked = [SLAYER, WARD]
        window.entry_updated(window.entry, False)
        window._redraw_now()
        self.assertEqual([text for text, _on in self._items(window)], ["None", "Major Slayer", "Pearlescent Ward"])
        self.assertEqual(window.buff(), "Major Slayer")

    def test_an_ampersand_in_a_rules_name_is_a_letter(self):
        window = self._shown(row("Salt & Ash", (D, H, 0, 9000)), pick="Salt & Ash")
        self.assertEqual(window.buff_menu.actions()[1].text(), "Salt && Ash")
        self.assertEqual((window.buff(), window.buff_button.accessibleName()), ("Salt & Ash", "Buff: Salt & Ash"))


class TestThePickIsKeptByName(BuffTestCase):

    def test_through_a_fight_without_it_to_the_next_that_has_it(self):
        window = self._shown()
        self._open(window, self._entry(WARD))
        self.assertEqual((window.buff(), self._items(window)[0][1]), ("", True))
        self.assertTrue(window.buff_strip.isHidden() and window.buff_button.isHidden())
        self.assertIsNone(window.canvas.buff())
        other = row("major slayer", (T, D, 0, 9000))
        self._open(window, self._entry(other))
        self.assertEqual((window.buff(), self._cell(window, TANK)), ("major slayer", "1 @dps · 7 s left"))
        self.assertFalse(window.buff_strip.isHidden())

    def test_through_a_close_and_none_stays_none(self):
        window = self._shown()
        window.hide()
        self.assertEqual((window.buff(), window.buff_choices()), ("", []))
        self._open(window, self._entry(SLAYER))
        self.assertEqual(window.buff(), "Major Slayer")
        window.set_buff("")
        self._open(window, self._entry(SLAYER))
        self.assertEqual(window.buff(), "")

    def test_the_strip_does_not_go_while_the_next_fight_is_read(self):
        """A buff of the timeline and one read back from the lines alike;
        and no icon stays over a fight that is not there yet."""
        for name, read in (("Major Slayer", ()), ("Minor Toughness", (read_back(),))):
            with self.subTest(name=name):
                window = self._shown(pick=name, read=read)
                entry = self._entry(SLAYER)
                entry.locator = copy.copy(entry.locator)
                with mock.patch.object(type(window), "has_states_for", return_value=False):
                    window.open(entry, START + 2500, None, dark=False)
                self.assertIsNone(window.states())
                self.assertEqual((window.buff(), window.buff_strip.isHidden()), (name, False))
                self.assertIsNone(window.canvas.buff())
                from fight_reread import RereadEvent
                window.reread_done(RereadEvent("missing", entry.locator))
                self.assertEqual((window.buff(), window.buff_strip.isHidden()), ("", True))


# ------------------------------------------------------------- the picture --

class TestTheMarks(BuffTestCase):

    def _outlines(self, window):
        return {key: mark.outline and mark.outline.name() for key, mark in window.canvas.buff()[1].items()}

    def test_each_who_has_it_in_the_givers_colour(self):
        from gui.dps_graph import SERIES_COLORS
        window = self._shown()
        healers = SERIES_COLORS[False][1]
        self.assertEqual(self._outlines(window), {DPS: healers, TANK: healers, HEALER: healers})
        window._go_to(START + 6000)
        self.assertEqual(set(self._outlines(window)), {TANK, HEALER})
        window._go_to(START + 9000)
        self.assertEqual(self._outlines(window), {})

    def test_ones_own_copy_from_no_giver_has_no_outline(self):
        window = self._shown(WARD, pick="Pearlescent Ward")
        self.assertIsNone(self._outlines(window)[TANK])
        self.assertIsNotNone(self._outlines(window)[DPS])

    def test_a_giver_with_no_row_is_muted(self):
        window = self._shown(row("Major Slayer", (D, "@gone", 0, 9000)))
        self.assertEqual(self._outlines(window), {DPS: window.canvas.muted().name()})

    def test_outside_the_fight_it_is_picked_and_nobody_has_it(self):
        window = self._shown(WARD, pick="Pearlescent Ward", into=-1)
        self.assertEqual(window.canvas.buff()[1], {})
        self.assertEqual(self._cell(window, DPS), "")
        window._go_to(END)          # where Play stops: as at the fight's last ms
        self.assertEqual(set(window.canvas.buff()[1]), {DPS, TANK})
        window._go_to(END + 1)
        self.assertEqual(window.canvas.buff()[1], {})

    def test_a_ticked_giver_has_their_ticks_colour_everywhere(self):
        window = self._shown()
        window.set_ticked(HEALER, True)
        ticked = window.ticked()[HEALER].colour.name()
        self.assertEqual(self._outlines(window)[DPS], ticked)
        self.assertEqual(window.model._giver_hues[HEALER], ticked)
        window.set_ticked(HEALER, False)
        self.assertNotEqual(self._outlines(window)[DPS], ticked)

    def test_the_colour_blind_set(self):
        from gui.dps_graph import COLORBLIND_SERIES_COLORS
        window = self._shown()
        window.set_colorblind(True)
        mark = window.canvas.buff()[1][DPS]
        self.assertEqual((mark.outline.name(), mark.double), (COLORBLIND_SERIES_COLORS[False][1], True))

    def test_playing_moves_the_marks_and_works_nothing_else_out_again(self):
        """Of a stretch in which nobody gains or loses the buff, the canvas
        is handed the same icon and the same marks; no frame fills the menu,
        picks colours or draws a tile."""
        window = self._shown(WARD, pick="Pearlescent Ward")
        window._draw(describe=False)
        image, marks = window.canvas.buff()
        with mock.patch("gui.positions_window.giver_styles", side_effect=AssertionError), \
                mock.patch("gui.positions_window.icon_at", side_effect=AssertionError), \
                mock.patch.object(type(window), "_bind_buffs", side_effect=AssertionError):
            for into in range(2500, 4000, 33):
                window._t = START + into
                window._draw(sync_table=False, describe=False)
        self.assertIs(window.canvas.buff()[0], image)
        self.assertEqual(window.canvas.buff()[1], marks)
        self.assertIs(window._buff.marks(3000, *window._buff_look()), window._buff.marks(3100, *window._buff_look()))

    def test_the_icon_is_the_bundled_one_or_a_tile(self):
        from gui.positions_buffs import TILE_GROUNDS, tile
        window = self._shown(SLAYER, WARD)
        bundled = window.canvas.buff()[0]
        self.assertEqual(bundled, window._buff_icons.image("ability_buff_major_slayer"))
        window.set_buff("Pearlescent Ward")
        drawn = window.canvas.buff()[0]
        self.assertIs(drawn, tile("Pearlescent Ward", False))
        self.assertEqual(drawn.pixelColor(1, 1).name(), TILE_GROUNDS[False])
        # Something is written on it
        self.assertGreater(len({drawn.pixel(x, y) for x in range(8, 56) for y in range(8, 56)}), 1)
        self.assertNotEqual(tile("Pearlescent Ward", True), drawn)


    def test_a_theme_switch_draws_the_tile_and_the_colours_again(self):
        from gui.dps_graph import SERIES_COLORS
        from gui.positions_buffs import TILE_GROUNDS, tile
        from tests.unit.test_positions_window_gui import _palette
        window = self._shown(WARD, pick="Pearlescent Ward")
        window.setPalette(_palette("#202020"))
        window.refresh(True)
        self._settle()
        self.assertIs(window.canvas.buff()[0], tile("Pearlescent Ward", True))
        self.assertEqual(window.canvas.buff()[1][DPS].outline.name(), SERIES_COLORS[True][1])
        for icon in (window.buff_menu.actions()[1].icon(), window.buff_button.icon()):
            image = icon.pixmap(icon.availableSizes()[0]).toImage()
            self.assertEqual(image.pixelColor(0, 0).name(), TILE_GROUNDS[True])


# --------------------------------------------------------------- the table --

class TestTheColumn(BuffTestCase):

    def test_from_whom_and_for_how_long(self):
        from PySide6.QtCore import Qt
        window = self._shown()
        from gui.positions_window import FROM_COL
        self.assertEqual(window.model.headerData(FROM_COL, Qt.Horizontal), "Major Slayer")
        self.assertIn("Major Slayer", window.model.headerData(FROM_COL, Qt.Horizontal, Qt.ToolTipRole))
        self.assertEqual({key: self._cell(window, key) for key in (DPS, TANK, HEALER)},
                         {DPS: "3 @healer · 3 s left", TANK: "3 @healer · 7 s left", HEALER: "own · 7 s left"})
        tip = self._cell(window, DPS, Qt.ToolTipRole)
        self.assertIn("3 @healer · 3 s left", tip)
        self.assertIn("2 @tester · 1 s left", tip)
        self.assertFalse(self._cell(window, DPS, Qt.DecorationRole).isNull())
        window._go_to(START + 6000)
        self.assertEqual((self._cell(window, DPS), self._cell(window, DPS, Qt.DecorationRole),
                          self._cell(window, DPS, Qt.ToolTipRole)), ("", None, None))

    def test_a_hidden_giver_is_hidden_from_the_cell_the_hover_and_the_reader(self):
        from PySide6.QtCore import Qt
        window = self._shown(hide=True)
        said = [self._cell(window, key, role) or "" for key in (DPS, TANK, HEALER)
                for role in (Qt.DisplayRole, Qt.ToolTipRole, Qt.AccessibleTextRole)]
        said += [window.moment_text(), window.canvas.accessibleDescription(), window.table.accessibleDescription(),
                 window.buff_strip.accessibleDescription()]
        self.assertFalse([words for words in said if "healer" in words.replace("Healer", "")])
        self.assertEqual(self._cell(window, DPS, Qt.AccessibleTextRole), "3 hidden name · 3 s left")
        self.assertIsNone(self._cell(window, HEALER, Qt.AccessibleTextRole))
        self.assertIn("2 @tester", self._cell(window, DPS, Qt.ToolTipRole))

    def test_the_givers_picture_has_their_colour_ticked_or_not(self):
        from PySide6.QtCore import Qt

        from gui.positions_window import NUMBER_COL
        window = self._shown(pick="")

        def hues(key):
            icon = self._cell(window, key, Qt.DecorationRole, NUMBER_COL)
            image = icon.pixmap(icon.availableSizes()[0]).toImage()
            return {image.pixelColor(x, y).name() for x in range(image.width()) for y in range(image.height())
                    if image.pixelColor(x, y).alpha() == 255}
        before = hues(HEALER)
        window.set_buff("Major Slayer")
        outline = window.canvas.buff()[1][HEALER].outline.name()
        self.assertEqual(hues(HEALER), {outline})
        self.assertNotIn(outline, hues(DPS))
        self.assertEqual(self._cell(window, HEALER, Qt.CheckStateRole, NUMBER_COL), Qt.Unchecked)
        window.set_buff("")
        self.assertEqual(hues(HEALER), before)

    def test_every_cell_of_the_fight_fits_at_every_text_size(self):
        from PySide6.QtGui import QFontMetrics

        from gui import text_size
        from gui.positions_window import FROM_COL
        for pct in (100, 200):
            for hide in (False, True):
                with self.subTest(pct=pct, hide=hide):
                    text_size.apply(pct)
                    window = self._shown(into=1000, hide=hide)
                    metrics = QFontMetrics(window.table.font())
                    width = window.table.columnWidth(FROM_COL)
                    self.assertGreaterEqual(width, window.table.horizontalHeader().sectionSizeHint(FROM_COL))
                    for into in range(1000, 9000, 1000):
                        window._go_to(START + into)
                        for key in (DPS, TANK, HEALER):
                            self.assertGreater(width - window.table.iconSize().width(),
                                               metrics.horizontalAdvance(self._cell(window, key)))
                            hint = window.table.sizeHintForIndex(
                                window.model.index(window.model.row_of(key), FROM_COL)).width()
                            self.assertGreaterEqual(width, hint)
                    self.assertEqual(window.table.columnWidth(FROM_COL), width)

    def test_a_new_text_size_and_a_new_mask_fit_it_again(self):
        """For a giver whose name is longer than any ability; and Most from
        is then put back at the new size's width, not the old one's."""
        from PySide6.QtGui import QFontMetrics

        from gui import text_size
        from gui.name_mask import NameMask
        from gui.positions_window import FROM_COL
        window = self._shown(row("Major Slayer", (D, "@" + "m" * 40, 0, 9000)))

        def room():
            return (window.table.columnWidth(FROM_COL) - window.table.iconSize().width()
                    - QFontMetrics(window.table.font()).horizontalAdvance(self._cell(window, DPS)))
        self.assertGreater(room(), 0)
        window.refresh(False, NameMask.for_entry(window.entry, True))
        self.assertGreater(room(), 0)
        text_size.apply(200)
        self._settle()
        self.assertGreater(room(), 0)
        plain = self._shown(pick="").table.columnWidth(FROM_COL)
        window.set_buff("")
        self.assertEqual(window.table.columnWidth(FROM_COL), plain)

    def test_most_from_comes_back_as_the_reader_had_it(self):
        from gui.positions_window import FROM_COL, NAME_COL
        window = self._shown(pick="", into=6000)
        table = window.table
        table.setColumnWidth(FROM_COL, 211)
        table.setColumnWidth(NAME_COL, 123)
        words = self._cell(window, DPS)
        self.assertIn("Grievous Pulse", words)
        window.set_buff("Major Slayer")
        self.assertNotEqual(table.columnWidth(FROM_COL), 211)
        table.setColumnWidth(FROM_COL, 333)
        window._go_to(START + 6100)
        window.entry_updated(window.entry, False)
        window._redraw_now()
        self.assertEqual(table.columnWidth(FROM_COL), 333)     # a width dragged stays
        window._go_to(START + 6000)
        window.set_buff("")
        self.assertEqual((table.columnWidth(FROM_COL), table.columnWidth(NAME_COL), self._cell(window, DPS)),
                         (211, 123, words))


# --------------------------------------------------------------- the strip --

class TestTheStrip(BuffTestCase):

    def test_as_high_as_how_many_have_it_on_the_scrub_bars_axis(self):
        window = self._shown()
        strip, scrub = window.buff_strip, window.scrub
        self.assertEqual((strip.width(), strip.mapTo(window, strip.rect().topLeft()).x()),
                         (scrub.width(), scrub.mapTo(window, scrub.rect().topLeft()).x()))
        track = strip.track()
        self.assertEqual((track.left(), track.right()), (scrub.x_of(START), scrub.x_of(END)))
        bars = [(round(bar.left()), round(bar.right()), round(bar.height() / track.height() * 3))
                for bar in strip.bars()]
        self.assertEqual(bars, [(round(scrub.x_of(START + a)), round(scrub.x_of(START + b)), n)
                                for a, b, n in ((1000, 5000, 3), (5000, 9000, 2))])

    def test_what_is_painted(self):
        """Ink where they have it, the surface where nobody does, nothing in
        the lead-in, and the moment's line, in both themes."""
        from gui.positions_canvas import colors
        from tests.unit.test_positions_window_gui import _palette
        window = self._shown(into=10_000)
        strip, scrub = window.buff_strip, window.scrub
        for window_hex in ("#f0f0f0", "#202020"):
            palette = _palette(window_hex)
            strip.setPalette(palette)
            image = strip.grab().toImage()
            colours = colors(window_hex == "#202020", strip.palette().color(strip.palette().ColorRole.Base))

            def at(into, y, image=image):
                return image.pixelColor(round(scrub.x_of(START + into)), y).name()
            bottom = int(strip.track().bottom()) - 2
            self.assertEqual(at(3000, 1), colours["muted"].name())
            self.assertEqual((at(7000, 1), at(7000, bottom)), (colours["base"].name(), colours["muted"].name()))
            self.assertEqual(at(9500, bottom), colours["base"].name())
            self.assertEqual(at(10_000, 4), colours["ink"].name())
            self.assertEqual(at(-5000, 4), window_hex)

    def test_a_click_and_a_drag_go_to_the_moment_as_the_scrub_bar_does(self):
        from PySide6.QtCore import QEvent, QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        window = self._shown()
        self._active(window)
        window.play()
        strip, scrub = window.buff_strip, window.scrub
        x = scrub.x_of(START + 4000)
        QTest.mousePress(strip, Qt.LeftButton, Qt.NoModifier, QPointF(x, 5).toPoint())
        self.assertFalse(window.is_playing())
        self.assertEqual(window.moment(), scrub.t_of(round(x)))
        self.assertTrue(scrub.hasFocus())
        to = QPointF(scrub.x_of(START + 7000), 5)
        QApplication.sendEvent(strip, QMouseEvent(QEvent.MouseMove, to, strip.mapToGlobal(to), Qt.NoButton,
                                                  Qt.LeftButton, Qt.NoModifier))
        self.assertEqual(window.moment(), scrub.t_of(to.x()))
        QTest.mouseRelease(strip, Qt.LeftButton, Qt.NoModifier, to.toPoint())
        QApplication.sendEvent(strip, QMouseEvent(QEvent.MouseMove, QPointF(x, 5), strip.mapToGlobal(QPointF(x, 5)),
                                                  Qt.NoButton, Qt.NoButton, Qt.NoModifier))
        self.assertEqual(window.moment(), scrub.t_of(to.x()))

    def test_what_a_reader_hears(self):
        window = self._shown()
        strip = window.buff_strip
        self.assertEqual((strip.accessibleName(), strip.accessibleDescription()),
                         ("How many players have Major Slayer", "3 of 3 players have Major Slayer at 0:02"))
        window._go_to(START + 6000)
        self.assertEqual(strip.accessibleDescription(), "2 of 3 players have Major Slayer at 0:06")
        window._t = START + 9500
        window._draw(sync_table=False, describe=False)     # a frame of playback says nothing
        self.assertEqual(strip.accessibleDescription(), "2 of 3 players have Major Slayer at 0:06")
        window._go_to(START - 2000)
        self.assertEqual(strip.accessibleDescription(), "Major Slayer is shown for the fight only")

    def test_a_grouped_player_with_no_row_is_counted_and_said_to_have_no_number(self):
        """As the Fight tab's row counts them (the entry's player_names)."""
        entry = self._entry(row("Major Slayer", *((iv.target, iv.source, iv.start_ms, iv.end_ms)
                                                  for iv in SLAYER["intervals"]), ("@norow", H, 1000, 4000)))
        entry.player_names = [{"name": name, "character": name[1:], "is_local": name == T, "group": True}
                              for name in (T, H, D, "@norow")]
        with mock.patch.object(self, "states", self._states()):
            window = self._window(entry, t=START + 2500, unit=None)
        window.set_buff("Major Slayer")
        self._settle()
        strip = window.buff_strip
        self.assertEqual(strip.accessibleDescription(),
                         "4 of 4 players have Major Slayer at 0:02, counting 1 with no number, who has it")
        self.assertIn("1 player with no number has it", window.canvas.accessibleDescription())
        window._go_to(START + 6000)
        self.assertEqual(strip.accessibleDescription(),
                         "2 of 4 players have Major Slayer at 0:06, counting 1 with no number, who is without it")
        self.assertIn("1 player with no number is without it", window.canvas.accessibleDescription())

    def test_it_takes_its_own_height_and_nothing_else_moves(self):
        from gui import text_size
        for pct in (100, 200):
            with self.subTest(pct=pct):
                text_size.apply(pct)
                window = self._shown(pick="", size=(1400, 900))

                def places(window=window):
                    return {name: (part.mapTo(window, part.rect().topLeft()), part.size())
                            for name, part in (("scrub", window.scrub), ("play", window.play_button),
                                               ("speed", window.speed_box), ("fights", window.fights_button))}
                before, high = places(), window.canvas.height()
                window.set_buff("Major Slayer")
                self._settle()
                strip = window.buff_strip
                self.assertEqual(strip.height(), strip.sizeHint().height())
                self.assertEqual(high - window.canvas.height(), strip.height())
                for name, (at, size) in places().items():
                    self.assertEqual((at.x(), size), (before[name][0].x(), before[name][1]), name)
                    self.assertEqual(before[name][0].y() - at.y(), strip.height(), name)
                self.assertTrue(window.rect().contains(window.buff_button.geometry()))
                # Play, the speed and the bar as far apart as before there was a button
                gap = window.speed_box.x() - window.play_button.geometry().right()
                self.assertEqual(gap, window.scrub.x() - window.speed_box.geometry().right())
                window.set_buff("")
                self._settle()
                self.assertEqual((places(), window.canvas.height()), (before, high))

    def test_a_long_name_is_cut_on_the_button_and_whole_in_its_hover(self):
        window = self._shown(WARD, pick="Pearlescent Ward")
        button = window.buff_button
        self.assertEqual(button.width(), window.speed_box.geometry().right() + 1 - window.play_button.x())
        self.assertLessEqual(button.sizeHint().width(), button.width() + 2)
        self.assertIn("Pearlescent Ward", button.toolTip())
        self.assertEqual(button.accessibleName(), "Buff: Pearlescent Ward")


class TestTheLeastHeight(BuffTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        root = cls.root / "twins"
        root.mkdir()
        cls.log, cls.path, cls.fights, cls.states = split_and_states(root, boss_twins())
        cls.entry = cls.fights[0]

    def test_four_bosses_at_200_percent_leave_it_a_line(self):
        """The window's least height there is a few pixels under what a
        1280x720 screen holds (test_positions_window_gui has the budget), so
        the strip gives way and the picture keeps its floor."""
        from gui import text_size
        from gui.positions_canvas import CANVAS_LEAST
        text_size.apply(200)
        window = self._shown(into=TWIN_BACK_AT + 3000 - START, size=(1280, 648), pick="")
        window.set_instance([(copy.copy(window.entry), "Trash", 1000, True, False),
                             (window.entry, "Test Boss", 1000, True, True)])
        self._settle()
        least = window.minimumSizeHint()
        window.set_buff("Major Slayer")
        self._settle()
        self.assertEqual(len(window.boss_bars.rows()), 4)
        self.assertFalse(window.buff_strip.isHidden())
        self.assertLessEqual(window.minimumSizeHint().height() - least.height(), 2)
        self.assertEqual(window.minimumSizeHint().width(), least.width())
        self.assertGreaterEqual(window.canvas.height(), CANVAS_LEAST[1])


# --------------------------------------------------------------- the words --

class TestTheWords(BuffTestCase):
    SAID = "Major Slayer: 1 and 2 from 3; 3 own."

    def test_the_description_and_the_copy_say_who_and_from_whom(self):
        window = self._shown()
        for words in (window.canvas.accessibleDescription(), window.table.accessibleDescription(),
                      window.moment_text()):
            self.assertIn(self.SAID, words)
        copied = window.moment_text()
        self.assertIn("\tTaken\tMajor Slayer\tRole", copied)
        self.assertIn("\t3 @healer · 3 s left\t", copied)
        window._go_to(START + 5500)
        self.assertIn("Major Slayer: 2 from 3; 3 own. Without it: 1.", window.moment_text())
        window._go_to(START + 6500)                         # the damage dealer is dead
        self.assertIn("Major Slayer: 2 from 3; 3 own.", window.moment_text())
        self.assertNotIn("Without it", window.moment_text())


class TestNonePickedIsTheWindowAsItWas(BuffTestCase):

    def _all(self, window):
        from PySide6.QtCore import Qt

        from gui.positions_window import COLUMNS
        model = window.model
        roles = (Qt.DisplayRole, Qt.AccessibleTextRole, Qt.ToolTipRole, Qt.CheckStateRole)
        return (window.grab().toImage(), window.moment_text(), window.canvas.accessibleDescription(),
                [model.headerData(c, Qt.Horizontal) for c in range(len(COLUMNS))],
                [[model.data(model.index(r, c), role) for role in roles]
                 for r in range(model.rowCount()) for c in range(len(COLUMNS))],
                [window.table.columnWidth(c) for c in range(len(COLUMNS))], window.minimumSizeHint())

    def test_pixel_for_pixel_and_word_for_word(self):
        """With buffs to pick and none picked the window is that of a fight
        with none to pick; and it is that again once one is put away."""
        for pct in (100, 200):
            from gui import text_size
            text_size.apply(pct)
            for into in (2500, 6000):
                with self.subTest(pct=pct, into=into):
                    bare = self._all(self._shown(row("Mine", (D, D, 0, 1), scope="self"), pick="", into=into))
                    window = self._shown(SLAYER, WARD, pick="", read=(read_back(),), into=into)
                    self.assertIsNone(window.canvas.buff())
                    self.assertEqual(self._all(window), bare)
                    window.set_buff("Major Slayer")
                    self._settle()
                    self.assertNotEqual(self._all(window)[0], bare[0])
                    window.set_buff("")
                    self._settle()
                    self.assertEqual(self._all(window), bare)


class TestTheGuide(unittest.TestCase):

    def test_it_says_how_to_pick_one_and_how_to_read_it(self):
        from gui.positions_window import BUFF_MENU
        text = (Path(__file__).resolve().parents[2] / "docs" / "user-guide.md").read_text(encoding="utf-8")
        part = text[text.index("\n## Positions\n"):]
        about = next(line for line in part.splitlines() if line.startswith("- **A buff**"))
        for words in (f"**Show** → **{BUFF_MENU}**", "`10 @name · 6 s left`", "`own · 12 s left`", "`not known`",
                      "the colour of the player who gave it", "next without that player's buff",
                      "the fight only", "long before the fight", "until the app is closed"):
            self.assertIn(words, about)
        self.assertNotIn("—", about)


if __name__ == "__main__":
    unittest.main()
