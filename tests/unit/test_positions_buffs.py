#!/usr/bin/env python3
"""The picked buff of the fight replay (issue #678), without a window: who
has it from whom, the givers' colours, the words of the table's cells and of
the description, and two letters for a buff with no icon. Every player here
is made up."""

import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT

ROWS = (("11", "@ash"), ("12", "@birch"), ("13", "@cedar"), ("14", "@dogwood"))


def roster(rows=ROWS):
    from gui.positions_canvas import Roster
    return Roster({unit: n for n, (unit, _name) in enumerate(rows, 1)}, {}, dict(rows), ())


def buff(*held, name="Major Slayer", icon=""):
    """A buff from (target, source, start, end) each."""
    from replay_buffs import Buff, Held
    return Buff(name, icon, tuple(Held(*h) for h in held), True)


def fight(*held, rows=ROWS, group=None, **about):
    from gui.positions_buffs import FightBuff
    return FightBuff(buff(*held, **about), roster(rows), group)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheMoment(unittest.TestCase):

    def test_it_is_the_fights_alone_its_last_ms_at_the_very_end(self):
        from gui.positions_buffs import moment_of
        self.assertEqual([moment_of(t, 1000) for t in (-1, 0, 999, 1000, 1001)],
                         [None, 0, 999, 999, None])
        self.assertIsNone(moment_of(0, 0))

    def test_who_has_it_by_their_row_the_longest_copy_first(self):
        one = fight(("@ash", "@birch", 0, 500), ("@ash", "@cedar", 100, 900),
                    ("@stranger", "@birch", 0, 900))
        self.assertEqual({unit: [h.source for h in held] for unit, held in one.held(200).items()},
                         {"11": ["@cedar", "@birch"]})
        self.assertEqual([h.source for h in one.held(0)["11"]], ["@birch"])
        self.assertEqual((one.held(900), one.held(None)), ({}, {}))

    def test_nothing_is_worked_out_again_until_somebody_gains_or_loses_it(self):
        one = fight(("@ash", "@birch", 100, 500), ("@cedar", "@birch", 300, 500))
        at = one.held(150)
        self.assertIs(one.held(299), at)
        self.assertEqual(set(one.held(300)), {"11", "13"})
        styles, muted = {}, None
        marks = one.marks(310, styles, muted)
        self.assertIs(one.marks(450, styles, muted), marks)

    def test_how_many_agrees_with_who(self):
        one = fight(("@ash", "@birch", 100, 500), ("@cedar", "@birch", 300, 600),
                    ("@stranger", "@birch", 0, 900))
        self.assertEqual([one.how_many(t) for t in (None, 99, 100, 300, 500, 600)], [0, 0, 1, 2, 1, 0])
        for t in range(0, 700, 50):
            self.assertEqual(one.how_many(t), len(one.held(t)))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTwoRowsOfOneName(unittest.TestCase):
    ROWS = (("11", "anon"), ("12", "@birch"), ("13", "anon"), ("14", ""))

    def test_neither_has_it_and_both_are_not_known_while_the_name_has_it(self):
        from gui.positions_buffs import NOT_KNOWN
        one = fight(("anon", "@birch", 100, 500), rows=self.ROWS)
        self.assertEqual((one.held(200), one.unsure(200)), ({}, ("11", "13")))
        self.assertEqual({unit: (cell.text, cell.has) for unit, cell in one.cells(200).items()},
                         {"11": (NOT_KNOWN, False), "13": (NOT_KNOWN, False)})
        # Nobody of the name has it: both are surely without it
        self.assertEqual((one.unsure(600), one.cells(600)), ((), {}))
        self.assertEqual((one.how_many(200), one.of), (1, 4))

    def test_as_a_giver_the_name_has_no_number_and_no_colour(self):
        from PySide6.QtGui import QColor
        one = fight(("@birch", "anon", 100, 500), rows=self.ROWS)
        self.assertEqual((one.givers, one.cells(200)["12"].text), ((), "anon · 1 s left"))
        muted = QColor("#777777")
        self.assertEqual(one.marks(200, {}, muted)["12"].outline, muted)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheColours(unittest.TestCase):

    def _styles(self, givers, ticked=None, dark=False, colorblind=False):
        from gui.positions_buffs import giver_styles
        from gui.positions_ticks import follow_of
        return giver_styles(givers, {unit: follow_of(slot, dark, colorblind)
                                     for unit, slot in (ticked or {}).items()}, dark, colorblind)

    def test_the_hues_in_turn_from_the_second(self):
        from gui.dps_graph import SERIES_COLORS
        for dark in (False, True):
            styles = self._styles(("11", "12"), dark=dark)
            self.assertEqual([style.colour.name() for style in styles.values()],
                             list(SERIES_COLORS[dark][1:3]))

    def test_a_ticked_giver_keeps_the_ticks_and_nobody_else_takes_it(self):
        styles = self._styles(("11", "12", "13"), ticked={"12": 0, "boss": 2})
        self.assertEqual({unit: style.slot for unit, style in styles.items()}, {"11": 1, "12": 0, "13": 3})

    def test_past_the_hues_the_double_stroke_and_never_blue(self):
        styles = list(self._styles([str(n) for n in range(10)]).values())
        self.assertEqual([style.slot for style in styles], [1, 2, 3, 4, 5, 6, 7, 9, 10, 11])
        self.assertEqual([style.double for style in styles], [False] * 7 + [True] * 3)
        looks = {(style.colour.name(), style.double) for style in styles}
        self.assertEqual(len(looks), 10)

    def test_the_colour_blind_set_is_all_told_apart_too(self):
        from gui.dps_graph import COLORBLIND_SERIES_COLORS
        styles = list(self._styles([str(n) for n in range(12)], colorblind=True).values())
        self.assertEqual(len({(style.colour.name(), style.double) for style in styles}), 12)
        self.assertNotIn(COLORBLIND_SERIES_COLORS[False][0], [s.colour.name() for s in styles])

    def test_the_outline_is_the_givers_and_ones_own_only_for_a_giver(self):
        from PySide6.QtGui import QColor
        one = fight(("@ash", "@birch", 0, 900), ("@birch", "@birch", 0, 900),
                    ("@cedar", "@cedar", 0, 900), ("@dogwood", "@left", 0, 900))
        muted = QColor("#777777")
        styles = self._styles(one.givers)
        marks = one.marks(100, styles, muted)
        self.assertEqual(one.givers, ("12",))
        self.assertEqual({unit: mark.outline for unit, mark in marks.items()},
                         {"11": styles["12"].colour, "12": styles["12"].colour, "13": None, "14": muted})


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheCells(unittest.TestCase):

    def test_from_whom_and_for_how_long(self):
        one = fight(("@ash", "@birch", 0, 6001), ("@ash", "@cedar", 0, 3000), ("@birch", "@birch", 0, 6000),
                    ("@cedar", "@left", 0, 6000), ("@dogwood", "", 0, 6000))
        cells = one.cells(0)
        self.assertEqual({unit: cell.text for unit, cell in cells.items()},
                         {"11": "2 @birch · 7 s left", "12": "own · 6 s left", "13": "@left · 6 s left",
                          "14": "giver not known · 6 s left"})
        self.assertEqual(cells["11"].tip, "Major Slayer\n2 @birch · 7 s left\n3 @cedar · 3 s left")
        self.assertTrue(all(cell.has and cell.spoken is None for cell in cells.values()))
        self.assertEqual(one.cells(5999)["12"].text, "own · 1 s left")

    def test_a_hidden_name_is_hidden_in_every_word(self):
        from gui.name_mask import NameMask
        one = fight(("@ash", "@birch", 0, 6000), ("@ash", "@cedar", 0, 5000), ("@cedar", "@ash", 0, 5000))
        mask = NameMask(True, keep={"@ash"})
        cells = one.cells(0, mask)
        said = "".join(part or "" for cell in cells.values() for part in cell[:3])
        self.assertNotIn("birch", said + "".join(one.widest(mask)))
        self.assertNotIn("cedar", said)
        self.assertEqual(cells["11"].spoken, "2 hidden name · 6 s left")
        self.assertEqual((cells["13"].text, cells["13"].spoken), ("1 @ash · 5 s left", None))

    def test_a_grouped_player_with_no_row_counts_as_in_the_fight_tabs_row(self):
        """The timeline measures a group buff against the grouped players,
        rows or not (timeline_strip.players_in_fight): the strip's figure
        is of the same players, and says how many of them have no number,
        since no icon stands for those."""
        group = {"@ash", "@birch", "@cedar", "@dogwood", "@norow"}
        one = fight(("@ash", "@cedar", 0, 900), ("@norow", "@cedar", 0, 500), ("@stranger", "@cedar", 0, 900),
                    group=group)
        self.assertEqual(one.of, 5)
        self.assertEqual([one.how_many(t) for t in (100, 600, 950)], [2, 1, 0])
        self.assertEqual([one.unrowed(t) for t in (100, 600, None)], [1, 0, 0])
        self.assertEqual(one.loose, 1)
        self.assertEqual(set(one.held(100)), {"11"})

    def test_a_player_back_on_another_character_is_one_of_the_group(self):
        """Two rows of one name in a group that is known are one person, as
        the Fight tab's row counts them: the bar is full when all have it.
        With no group known they may be two players the log does not name."""
        rows = (("11", "@ash"), ("12", "@ash"), ("13", "@cedar"), ("14", "@dogwood"))
        held = (("@ash", "@cedar", 0, 900), ("@cedar", "@cedar", 0, 900), ("@dogwood", "@cedar", 0, 900))
        one = fight(*held, rows=rows, group={"@ash", "@cedar", "@dogwood"})
        self.assertEqual((one.of, one.how_many(1)), (3, 3))
        self.assertEqual(fight(*held, rows=rows).of, 4)

    def test_with_no_group_known_the_rows_are_counted(self):
        one = fight(("@ash", "@cedar", 0, 900), ("@norow", "@cedar", 0, 500))
        self.assertEqual((one.of, one.how_many(100), one.unrowed(100), one.loose), (4, 1, 0, 0))

    def test_no_cell_is_longer_than_the_widest(self):
        one = fight(("@ash", "@dogwood", 0, 120_000), ("@birch", "@birch", 0, 9000), ("@cedar", "@left", 3, 9000))
        longest = max(len(text) for text in one.widest())
        self.assertEqual(set(one.widest()), {"4 @dogwood · 888 s left", "own · 888 s left", "@left · 888 s left"})
        for t in range(0, 120_000, 500):
            self.assertTrue(all(len(cell.text) <= longest for cell in one.cells(t).values()))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheWords(unittest.TestCase):

    def _unit(self, number, **about):
        from gui.positions_canvas import DRAWN, MARK_PLAYER
        unit = {"mark": MARK_PLAYER, "key": ROWS[number - 1][0], "number": number, "state": object(),
                "look": "", "where": DRAWN}
        return SimpleNamespace(**{**unit, **about})

    def _said(self, one, into, **about):
        from gui.positions_window import buff_words
        return buff_words(one, into, [self._unit(n, **about.get(f"n{n}", {})) for n in range(1, 5)])

    def test_by_number_who_from_whom_and_who_without(self):
        one = fight(("@ash", "@cedar", 0, 900), ("@birch", "@cedar", 0, 900), ("@cedar", "@cedar", 0, 900))
        self.assertEqual(self._said(one, 1),
                         "Major Slayer: 1 and 2 from 3; 3 own. Without it: 4")
        self.assertEqual(self._said(one, 950), "Major Slayer: nobody has it. Without it: 1, 2, 3 and 4")
        self.assertEqual(self._said(one, None), "Major Slayer: shown for the fight only")

    def test_only_the_living_are_without_it(self):
        from gui.positions_canvas import DEAD, LEFT
        one = fight(("@ash", "@left", 0, 900))
        self.assertEqual(self._said(one, 1, n2={"look": DEAD}, n3={"where": LEFT}, n4={"state": None}),
                         "Major Slayer: 1 from a giver with no number")

    def test_a_giver_with_no_row_is_not_called_a_player_and_one_with_no_name_is_not_known(self):
        """A name with no row may be a pet's on a row of the timeline, and
        a copy from no unit has no giver the log names: the cell says
        'giver not known' of it, and so do the words."""
        one = fight(("@ash", "", 0, 900), ("@birch", "@left", 0, 900), ("@cedar", "@gone", 0, 900),
                    ("@dogwood", "@dogwood", 0, 900))
        self.assertEqual(self._said(one, 1), "Major Slayer: 2 and 3 from givers with no number; "
                                             "1, giver not known; 4 own")
        self.assertEqual(one.cells(1)["11"].text, "giver not known · 1 s left")

    def test_a_name_two_players_share_is_not_nobody(self):
        rows = (("11", "@ash"), ("12", "@ash"), ("13", "@cedar"), ("14", "@dogwood"))
        one = fight(("@ash", "@cedar", 0, 900), rows=rows)
        self.assertEqual(self._said(one, 1), "Major Slayer: not known for 1 and 2. Without it: 3 and 4")
        self.assertEqual(self._said(one, 950), "Major Slayer: nobody has it. Without it: 1, 2, 3 and 4")
        both = fight(("@ash", "@cedar", 0, 900), ("@dogwood", "@cedar", 0, 900), rows=rows)
        self.assertEqual(self._said(both, 1),
                         "Major Slayer: 4 from 3. Without it: 3. Not known for 1 and 2")

    def test_one_of_the_group_with_no_number_who_has_it_is_told(self):
        group = {"@ash", "@birch", "@cedar", "@dogwood", "@norow", "@other"}
        one = fight(("@ash", "@cedar", 0, 900), ("@norow", "@cedar", 0, 900), ("@other", "@cedar", 0, 500),
                    group=group)
        self.assertEqual(self._said(one, 1), "Major Slayer: 1 from 3. Without it: 2, 3 and 4. "
                                             "2 players with no number have it")
        self.assertEqual(self._said(one, 600), "Major Slayer: 1 from 3. Without it: 2, 3 and 4. "
                                               "1 player with no number has it. "
                                               "1 player with no number is without it")
        only = fight(("@norow", "@cedar", 0, 900), group=group)
        self.assertEqual(self._said(only, 1), "Major Slayer: 1 player with no number has it. "
                                              "Without it: 1, 2, 3 and 4. "
                                              "1 player with no number is without it")
        self.assertEqual(self._said(only, 950), "Major Slayer: nobody has it. Without it: 1, 2, 3 and 4. "
                                                "2 players with no number are without it")

    def test_two_letters(self):
        from gui.positions_buffs import initials
        self.assertEqual([initials(name) for name in ("Lucent Echoes", "Pearlescent Ward", "Aura of Pride",
                                                      "Ward", "x", "(my) rule #2", "")],
                         ["LE", "PW", "AP", "Wa", "X", "M2", "?"])


if __name__ == "__main__":
    unittest.main()
