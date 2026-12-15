#!/usr/bin/env python3
"""The positions window's ticked units (issue #302), offscreen: the rules
(gui.positions_ticks), the checkbox in a row's first cell, the trail in a
colour of its own and the name beside the mark, the adds picked on the
picture, and what a reader is told.

The fight is the engine's own: test_positions_view_gui's session (the
healer walking, then thrown across the room) with two adds of one name,
Reef Guard. The first walks from START + 1000 and is removed at
GUARD_GONE_AT; the second's first state is at GUARD_NEXT_AT."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_positions_view_gui import AFTER, walking
from tests.unit.test_positions_window_gui import (
    ADD,
    BOSS,
    DPS,
    HEALER,
    LEAVER,
    PET,
    START,
    TANK,
    PositionsTestCase,
    _icon_image,
    _palette,
    effect,
    foe,
    merged,
    monster,
    session,
    split_and_states,
    state,
)

_app = None
GUARD, GUARD_NEXT = "86", "87"
GUARD_STEPS, GUARD_STEP_MS = 36, 50
GUARD_WALKED = START + 1000 + GUARD_STEPS * GUARD_STEP_MS    # the first guard's last step
GUARD_GONE_AT, GUARD_NEXT_AT = START + 3000, START + 3500
GUARD_KEY, GUARD_NEXT_KEY = f"{GUARD}@1200", f"{GUARD_NEXT}@1200"
ADD_KEY, BOSS_KEY = f"{ADD}@1200", f"{BOSS}@1200"
assert GUARD_WALKED < GUARD_GONE_AT < GUARD_NEXT_AT < AFTER


def guarded():
    """The session (see the module)."""
    walk = [effect(START + 1000 + GUARD_STEP_MS * k,
                   foe(GUARD, "8000/8000", f"{0.55 + 0.0005 * ((k + 1) // 2):.4f}",
                       f"{0.60 + 0.0005 * (k // 2):.4f}"))
            for k in range(GUARD_STEPS + 1)]
    return merged(walking(), [
        monster(1200, GUARD, "Reef Guard"),
        monster(1200, GUARD_NEXT, "Reef Guard"),
        *walk,
        f"{GUARD_GONE_AT},UNIT_REMOVED,{GUARD}",
        effect(GUARD_NEXT_AT, foe(GUARD_NEXT, "8000/8000", "0.4000", "0.6500")),
    ])


def _unit(key, mark, name, number=None, where=None, t=None):
    """A UnitAt made by hand."""
    from fight_reread import State
    from gui.positions_canvas import ALIVE, DRAWN, UnitAt
    state = None if t is None else State(t, 0.5, 0.5, 0.0, 100, 100, 0, 0, 0, 0, 0, 0, 0, 0)
    return UnitAt(key, key, mark, number, "D", name, state, 0, where or DRAWN, ALIVE)


def _near(image, colour, within=24) -> int:
    """How many pixels of *image* are *colour*, each channel *within*."""
    from PySide6.QtGui import QImage
    image = image.convertToFormat(QImage.Format_RGB32)
    data = memoryview(bytes(image.constBits())).cast("B")
    want = (colour.blue(), colour.green(), colour.red())
    return sum(1 for k in range(0, len(data), 4)
               if all(abs(data[k + c] - want[c]) <= within for c in range(3)))


# ------------------------------------------------------------- the rules --

@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheRules(unittest.TestCase):

    def test_what_a_tick_is_kept_by(self):
        from companions import ANON
        from gui import positions_canvas as pc
        from gui import positions_ticks as ticks
        self.assertEqual(ticks.identity(_unit("1", pc.MARK_PLAYER, "@one", 1)), ("players", "@one"))
        self.assertEqual(ticks.identity(_unit("4", pc.MARK_LOOSE, "Lead Leaver")),
                         ("players", "Lead Leaver"))
        self.assertEqual(ticks.identity(_unit("70@1", pc.MARK_BOSS, "Lord Falgravn")),
                         ("enemies", "Lord Falgravn"))
        self.assertEqual(ticks.identity(_unit("80@1", pc.MARK_ADD, " Reef Guard ")),
                         ("enemies", "Reef Guard"))
        # Nothing but players, bosses and adds; no unit without a name of its own
        for mark in (pc.MARK_PET, pc.MARK_COMPANION, pc.MARK_UNKNOWN, pc.MARK_OTHER):
            self.assertIsNone(ticks.identity(_unit("9", mark, "Named")))
        self.assertIsNone(ticks.identity(_unit("80@1", pc.MARK_ADD, "")))
        self.assertIsNone(ticks.identity(_unit("1", pc.MARK_PLAYER, ANON, 1)))
        self.assertEqual(ticks.identity(_unit("80@1", pc.MARK_ADD, ANON)), ("enemies", ANON))

    def test_a_lettered_anon_is_ticked_for_its_logging_session_and_never_saved(self):
        """anon-a is one player (#308), for the logging session only: the
        tick is kept with the session's stamp and stays out of the
        settings, where it would tick whoever is anon-a another night."""
        from gui import positions_canvas as pc
        from gui import positions_ticks as ticks
        night, next_night = "261104200512", "261105190000"
        member, other = (_unit("3", pc.MARK_PLAYER, "anon-a", 3),
                         _unit("4", pc.MARK_LOOSE, "anon-b"))
        named = _unit("1", pc.MARK_PLAYER, "@one", 1)
        self.assertEqual(ticks.identity(member, night), ("players", "anon-a", night))
        self.assertEqual(ticks.identity(other, night), ("players", "anon-b", night))
        # A checkbox whatever the session; plain anon has none in any
        self.assertIsNotNone(ticks.identity(member))
        self.assertIsNone(ticks.identity(_unit("3", pc.MARK_PLAYER, "anon", 3), night))
        # An add of that name is an add, saved like any other
        add = ticks.identity(_unit("80@1", pc.MARK_ADD, "anon-a"), night)
        self.assertEqual(add, ("enemies", "anon-a"))
        self.assertEqual([ticks.saved(ident) for ident in (add, ("players", "@one"),
                                                           ticks.identity(member, night))],
                         [True, True, False])
        ticked = ticks.Ticks()
        ticked.session = night
        self.assertTrue(ticked.set(member, True))
        self.assertFalse(ticked.set(member, True))
        self.assertTrue(ticked.set(named, True))
        self.assertEqual((ticked.has(member), ticked.has(other), len(ticked)), (True, False, 2))
        self.assertEqual(ticked.to_config(), {"players": ["@one"], "enemies": []})
        self.assertEqual(ticked.enemy_names(), frozenset())
        self.assertEqual(sorted(ticked.followed([member, other, named], False)), ["1", "3"])
        # On another unit id in the session's next zone: the same player
        self.assertTrue(ticked.has(_unit("9", pc.MARK_PLAYER, "anon-a", 2)))
        # Another night's anon-a is someone else; a handle's tick goes on
        ticked.session = next_night
        self.assertEqual((ticked.has(member), ticked.has(named)), (False, True))
        self.assertEqual(sorted(ticked.followed([member, named], False)), ["1"])
        self.assertFalse(ticked.clear([member]))
        # Back in the first session the tick is there still, and unticks
        ticked.session = night
        self.assertTrue(ticked.has(member))
        self.assertTrue(ticked.clear([member, other]))
        self.assertEqual((ticked.has(member), len(ticked)), (False, 1))

    def test_a_tick_that_is_not_saved_is_not_counted_among_the_names_kept(self):
        from gui import positions_canvas as pc
        from gui.positions_ticks import KEPT, Ticks
        member = _unit("3", pc.MARK_PLAYER, "anon-a", 3)
        ticked = Ticks()
        ticked.session = "261104200512"
        ticked.set(member, True)
        for n in range(KEPT):
            ticked.set(_unit(str(n), pc.MARK_PLAYER, f"@p{n}", n), True)
        # KEPT saved names and the member: none is dropped yet
        self.assertEqual((len(ticked), len(ticked.to_config()["players"])), (KEPT + 1, KEPT))
        self.assertTrue(ticked.has(_unit("0", pc.MARK_PLAYER, "@p0", 0)))
        ticked.set(_unit("x", pc.MARK_PLAYER, "@late", 0), True)
        # The oldest saved name goes, never the member's tick
        self.assertFalse(ticked.has(_unit("0", pc.MARK_PLAYER, "@p0", 0)))
        self.assertTrue(ticked.has(member))
        self.assertEqual(len(ticked.to_config()["players"]), KEPT)
        self.assertNotIn("anon-a", ticked.to_config()["players"])

    def test_no_two_of_the_first_slots_look_alike(self):
        """Eight hues and two strokes, or the colour-blind seven: 16 and 14
        slots each of its own look, on both themes."""
        from gui import positions_ticks as ticks
        for dark in (False, True):
            for colorblind, slots in ((False, 16), (True, 14)):
                with self.subTest(dark=dark, colorblind=colorblind):
                    self.assertEqual(ticks.hues(dark, colorblind), slots // 2)
                    looks = [ticks.follow_of(slot, dark, colorblind) for slot in range(slots)]
                    self.assertEqual(len({(look.colour.name(), look.double) for look in looks}),
                                     slots)
                    self.assertEqual([look.slot for look in looks], list(range(slots)))

    def test_the_hues_are_the_dps_graphs_and_the_second_stroke_is_double(self):
        from gui import positions_ticks as ticks
        from gui.dps_graph import series_color
        plain = [ticks.follow_of(slot, False) for slot in range(16)]
        self.assertEqual([look.colour for look in plain],
                         [series_color(slot, False) for slot in range(16)])
        self.assertEqual([look.double for look in plain], [False] * 8 + [True] * 8)
        # The colour-blind set: neighbours differ in stroke as well as hue
        safe = [ticks.follow_of(slot, True, True) for slot in range(14)]
        self.assertEqual([look.colour for look in safe],
                         [series_color(slot, True, True) for slot in range(14)])
        self.assertEqual([look.double for look in safe], [False, True] * 7)

    def test_slots_are_kept_and_a_clash_goes_to_the_earlier_tick(self):
        from gui.positions_ticks import assign_slots
        slots = {}
        self.assertEqual(assign_slots(["a", "b", "c"], slots), {"a": 0, "b": 1, "c": 2})
        # b gone: a and c keep theirs, and a new name takes the lowest free
        self.assertEqual(assign_slots(["a", "c", "d"], slots), {"a": 0, "c": 2, "d": 1})
        self.assertEqual(slots, {"a": 0, "b": 1, "c": 2, "d": 1})
        # b and d meet with one slot: the earlier tick keeps it
        self.assertEqual(assign_slots(["b", "d"], slots), {"b": 1, "d": 0})
        self.assertEqual(slots["d"], 0)
        self.assertEqual(assign_slots(["a", "a"], {}), {"a": 0})

    def test_ticking_and_unticking(self):
        from gui import positions_canvas as pc
        from gui.positions_ticks import Ticks
        one, boss, pet = (_unit("1", pc.MARK_PLAYER, "@one", 1), _unit("70@1", pc.MARK_BOSS, "Boss"),
                          _unit("90@1", pc.MARK_PET, "Pet"))
        ticked = Ticks()
        self.assertEqual((len(ticked), ticked.has(one)), (0, False))
        self.assertTrue(ticked.set(one, True))
        self.assertFalse(ticked.set(one, True))      # ticked already
        self.assertFalse(ticked.set(pet, True))      # cannot be ticked
        self.assertTrue(ticked.set(boss, True))
        self.assertEqual((len(ticked), ticked.has(one), ticked.has(boss), ticked.has(pet)),
                         (2, True, True, False))
        self.assertEqual(ticked.to_config(), {"players": ["@one"], "enemies": ["Boss"]})
        self.assertEqual(ticked.enemy_names(), frozenset({"Boss"}))
        self.assertTrue(ticked.clear([one, pet]))
        self.assertFalse(ticked.clear([one, pet]))
        self.assertEqual(ticked.to_config(), {"players": [], "enemies": ["Boss"]})

    def test_the_settings_value_round_trips_and_a_damaged_one_is_read_as_far_as_it_goes(self):
        from gui.positions_ticks import Ticks
        stored = {"players": ["@one", "@two"], "enemies": ["Lord Falgravn"]}
        self.assertEqual(Ticks.from_config(stored).to_config(), stored)
        for damaged in (None, [], "ticks", 3, {"players": "@one"}, {"enemies": None}):
            self.assertEqual(Ticks.from_config(damaged).to_config(), {"players": [], "enemies": []})
        self.assertEqual(Ticks.from_config({"players": ["@one", 3, "", " @one ", None, "@two"],
                                            "other": ["x"]}).to_config(),
                         {"players": ["@one", "@two"], "enemies": []})

    def test_only_the_newest_names_of_a_kind_are_kept(self):
        from gui import positions_canvas as pc
        from gui.positions_ticks import KEPT, Ticks
        ticked = Ticks(enemies=["Old Boss"])
        for n in range(KEPT + 2):
            ticked.set(_unit(str(n), pc.MARK_PLAYER, f"@p{n}", n), True)
        stored = ticked.to_config()
        self.assertEqual(len(stored["players"]), KEPT)
        self.assertEqual((stored["players"][0], stored["players"][-1]), ("@p2", f"@p{KEPT + 1}"))
        self.assertEqual(stored["enemies"], ["Old Boss"])  # the other kind is not counted
        # Gone from the ticks themselves, not only from what is saved
        self.assertEqual(len(ticked), KEPT + 1)
        self.assertEqual([ticked.has(_unit(str(n), pc.MARK_PLAYER, f"@p{n}", n)) for n in range(3)],
                         [False, False, True])
        # A longer list in the file (written by hand) is cut at the next save
        long = Ticks.from_config({"enemies": [f"Add {n}" for n in range(KEPT + 3)]})
        self.assertEqual(long.to_config()["enemies"], [f"Add {n}" for n in range(3, KEPT + 3)])

    def test_a_name_has_one_colour_and_keeps_it_when_another_is_unticked(self):
        from gui import positions_canvas as pc
        from gui.positions_ticks import Ticks
        one, two = _unit("1", pc.MARK_PLAYER, "@one", 1), _unit("2", pc.MARK_PLAYER, "@two", 2)
        guards = [_unit("80@1", pc.MARK_ADD, "Reef Guard"), _unit("81@1", pc.MARK_ADD, "Reef Guard")]
        other = _unit("82@1", pc.MARK_ADD, "Other Add")
        units = [one, two, *guards, other]
        ticked = Ticks()
        self.assertEqual(ticked.followed(units, False), {})
        for unit in (one, two, guards[0]):
            ticked.set(unit, True)
        followed = ticked.followed(units, False)
        self.assertEqual(sorted(followed), ["1", "2", "80@1", "81@1"])
        self.assertEqual([followed[key].slot for key in ("1", "2", "80@1", "81@1")], [0, 1, 2, 2])
        self.assertEqual(followed["80@1"], followed["81@1"])
        ticked.set(one, False)
        after = ticked.followed(units, False)
        self.assertEqual((after["2"], after["80@1"]), (followed["2"], followed["80@1"]))
        ticked.set(other, True)                      # the lowest slot free
        self.assertEqual(ticked.followed(units, False)["82@1"].slot, 0)
        # A fight without the others: the slot is the name's own still
        self.assertEqual(ticked.followed([two], False)["2"].slot, 1)
        # Unticked, a name gives its slot up: ticked again it takes the lowest free
        ticked.set(guards[0], False)
        ticked.set(two, False)
        ticked.set(guards[0], True)
        self.assertEqual(ticked.followed(units, False)["80@1"].slot, 1)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheWords(unittest.TestCase):

    def _scene(self, selected="3"):
        from gui import positions_canvas as pc
        units = (_unit("1", pc.MARK_PLAYER, "@one", 1), _unit("3", pc.MARK_PLAYER, "@three", 3))
        return pc.Scene(0, 0, "Map", None, units, (), selected)

    def test_whose_trails_in_words(self):
        from gui import positions_trails as tr
        from gui.positions_window import trail_words
        scene = self._scene()
        self.assertEqual(trail_words(scene, 10_000, tr.WHOSE_SELECTED), "Trail: 3's last 10 s")
        self.assertEqual(trail_words(scene, 10_000, tr.WHOSE_SELECTED, ticked=["1"]),
                         "Trails: 1's and 3's last 10 s")
        self.assertEqual(trail_words(scene, 10_000, tr.WHOSE_SELECTED,
                                     ticked=["1", "Lord Falgravn", "Lord Falgravn"]),
                         "Trails: 1's, Lord Falgravn's and 3's last 10 s")
        # The selected unit stood still, or there is none: the ticked units' first
        self.assertEqual(trail_words(scene, 10_000, tr.WHOSE_SELECTED, moved=False, ticked=["1"]),
                         "Trail: 1's last 10 s. No trail: 3 has not moved in the last 10 s")
        self.assertEqual(trail_words(self._scene(None), 30_000, tr.WHOSE_SELECTED,
                                     ticked=["1", "Reef Guard"]),
                         "Trails: 1's and Reef Guard's last 30 s")
        self.assertEqual(trail_words(self._scene(None), 10_000, tr.WHOSE_SELECTED),
                         "No trail: no unit selected")
        self.assertEqual(trail_words(scene, 10_000, tr.WHOSE_EVERY, ticked=["1", "Reef Guard"]),
                         "Trails: every player's last 10 s, 3's strongest, "
                         "1's and Reef Guard's in colour")
        # Off: no trail, the names still on the picture
        self.assertEqual(trail_words(scene, tr.TRAIL_OFF, tr.WHOSE_SELECTED), "")
        self.assertEqual(trail_words(scene, tr.TRAIL_OFF, tr.WHOSE_EVERY, ticked=["1", "Reef Guard"]),
                         "Named on the picture: 1 and Reef Guard")

    def test_one_sides_trails_in_words(self):
        from gui import positions_canvas as pc
        from gui import positions_trails as tr
        from gui.positions_window import trail_words
        three = _unit("3", pc.MARK_PLAYER, "@three", 3)
        boss = _unit("70@1", pc.MARK_BOSS, "Lord Falgravn")

        def words(whose, selected, units=(three, boss), **kw):
            return trail_words(pc.Scene(0, 0, "Map", None, units, (), selected), 10_000, whose, **kw)
        friendly, enemies = tr.WHOSE_FRIENDLY, tr.WHOSE_ENEMIES
        every = "Friendly trails only: every player's last 10 s"
        self.assertEqual(words(friendly, "3", ticked=["1"]), f"{every}, 3's strongest, 1's in colour")
        self.assertEqual(words(friendly, "70@1", moved=False), every)
        self.assertEqual(words(friendly, "3", moved=False), every)
        every = "Enemy trails only: every enemy's last 10 s"
        self.assertEqual(words(enemies, "70@1"), f"{every}, Lord Falgravn's strongest")
        self.assertEqual(words(enemies, "3", moved=False), every)
        self.assertEqual(words(enemies, None, moved=False), every)
        # Show leaves them out, or none has come yet
        self.assertEqual(words(enemies, "3", (three,), moved=False),
                         "Enemy trails only: no enemy is on the picture")
        self.assertEqual(words(friendly, None, (boss,), moved=False),
                         "Friendly trails only: no player is on the picture")

    def test_a_friend_with_no_number_is_in_one_sides_words(self):
        """The review of #470: a pet, or a player with no row, has a trail
        under Friendly trails only when it is selected or ticked."""
        from gui import positions_canvas as pc
        from gui import positions_trails as tr
        from gui.positions_window import UNNUMBERED, trail_words
        three = _unit("3", pc.MARK_PLAYER, "@three", 3)
        pet, stranger = _unit("8", pc.MARK_PET, "Pet"), _unit("5", pc.MARK_LOOSE, "Stranger")

        def words(selected, units, **kw):
            return trail_words(pc.Scene(0, 0, "Map", None, units, (), selected), 10_000,
                               tr.WHOSE_FRIENDLY, **kw)
        every = "Friendly trails only: every player's last 10 s"
        self.assertEqual(words("8", (three, pet)), f"{every}, the selected unit's strongest")
        self.assertEqual(words("8", (three, pet), moved=False), every)
        self.assertEqual(words("8", (pet,)), f"{every}, the selected unit's strongest")
        self.assertEqual(words(None, (stranger,), moved=False, ticked=[UNNUMBERED]),
                         f"{every}, {UNNUMBERED}'s in colour")
        # Drawn, but with no trail: neither selected nor ticked
        self.assertEqual(words(None, (stranger, pet), moved=False),
                         "Friendly trails only: no player is on the picture")

    def test_a_unit_in_the_descriptions_words_is_never_a_players_name(self):
        from gui import positions_canvas as pc
        from gui.positions_window import listed, who_of
        self.assertEqual(who_of(_unit("1", pc.MARK_PLAYER, "@one", 4)), "4")
        self.assertEqual(who_of(_unit("70@1", pc.MARK_BOSS, "Lord Falgravn")), "Lord Falgravn")
        self.assertEqual(who_of(_unit("80@1", pc.MARK_ADD, "Reef Guard")), "Reef Guard")
        self.assertIsNone(who_of(_unit("5", pc.MARK_LOOSE, "@stranger")))
        self.assertEqual([listed(words) for words in ([], ["1"], ["1", "3"], ["1", "3", "Boss"])],
                         ["", "1", "1 and 3", "1, 3 and Boss"])

    def test_the_adds_with_a_row(self):
        from gui import positions_canvas as pc
        from gui.positions_window import add_rows
        here = _unit("80@1", pc.MARK_ADD, "Reef Guard", t=5)
        away = _unit("81@1", pc.MARK_ADD, "Reef Guard", where=pc.OTHER_MAP, t=6)
        gone = _unit("82@1", pc.MARK_ADD, "Reef Guard", where=pc.GONE, t=9)
        later = _unit("83@1", pc.MARK_ADD, "Reef Guard", where=pc.NOT_YET)
        other = _unit("84@1", pc.MARK_ADD, "Other Add", t=5)
        boss = _unit("70@1", pc.MARK_BOSS, "Reef Guard", t=5)
        units = [boss, here, away, gone, later, other]
        self.assertEqual(add_rows(units, frozenset()), [])
        # Of a ticked name: the ones there at the moment, on this map or another
        self.assertEqual(add_rows(units, {"Reef Guard"}), [here, away])
        # None there: the one last seen keeps the name's row, else the first
        sooner = _unit("79@1", pc.MARK_ADD, "Reef Guard", where=pc.GONE, t=4)
        self.assertEqual(add_rows([gone, later], {"Reef Guard"}), [gone])
        self.assertEqual(add_rows([sooner, gone, later], {"Reef Guard"}), [gone])
        self.assertEqual(add_rows([later], {"Reef Guard"}), [later])
        # ...unless a boss has the name: its row unticks it, and the adds
        # of the name have rows while they are there
        self.assertEqual(add_rows([boss, sooner, gone, later], {"Reef Guard"}), [])
        self.assertEqual(add_rows([boss, here, gone], {"Reef Guard"}), [here])
        # ...a boss, not a pet or a player of the name: their rows untick no enemy
        for mark in (pc.MARK_PET, pc.MARK_PLAYER):
            other_kind = _unit("90@1", mark, "Reef Guard", 9, t=5)
            self.assertEqual(add_rows([other_kind, gone, later], {"Reef Guard"}), [gone])
        # A name is matched as a tick keeps it, trimmed: here and on the picture
        spaced = _unit("91@1", pc.MARK_ADD, " Reef Guard ", t=5)
        self.assertEqual(add_rows([spaced], {"Reef Guard"}), [spaced])
        off = {pc.MARK_ADD: False}
        self.assertEqual(pc._where(spaced, 0, off, 5, frozenset({"Reef Guard"})), pc.DRAWN)
        self.assertEqual(pc._where(spaced, 0, off, 5), pc.HIDDEN)
        # The selected add after them, once, and never one Show leaves out
        self.assertEqual(add_rows(units, {"Reef Guard"}, "84@1"), [here, away, other])
        self.assertEqual(add_rows(units, {"Reef Guard"}, "80@1"), [here, away])
        self.assertEqual(add_rows(units, frozenset(), "70@1"), [])
        hidden = _unit("85@1", pc.MARK_ADD, "Hidden Add", where=pc.HIDDEN, t=5)
        self.assertEqual(add_rows([hidden], frozenset(), "85@1"), [])

    def test_a_ticked_player_with_no_number_is_told_without_their_name(self):
        from gui import positions_canvas as pc
        from gui.positions_window import UNNUMBERED, ticked_who
        self.assertEqual(ticked_who(_unit("5", pc.MARK_LOOSE, "@stranger")), UNNUMBERED)
        self.assertEqual(ticked_who(_unit("1", pc.MARK_PLAYER, "@one", 4)), "4")
        self.assertIsNone(ticked_who(_unit("90@1", pc.MARK_PET, "Pet")))

    def test_only_the_rows_that_left_go_and_only_the_ones_that_came_come(self):
        """The rows that stay keep the view's hold on them (a persistent
        index): the selection, a row being pressed."""
        from PySide6.QtCore import QPersistentModelIndex

        from gui import positions_canvas as pc
        from gui.positions_window import PositionsTable
        one, two = _unit("1", pc.MARK_PLAYER, "@one", 1), _unit("2", pc.MARK_PLAYER, "@two", 2)
        first, second, last = (_unit(key, pc.MARK_ADD, name, t=5)
                               for key, name in (("80@1", "Reef Guard"), ("81@1", "Reef Guard"),
                                                 ("84@1", "Other Add")))
        model = PositionsTable()
        changes = []
        model.modelReset.connect(lambda: changes.append("reset"))
        model.rowsInserted.connect(lambda _parent, a, b: changes.append(("in", a, b)))
        model.rowsRemoved.connect(lambda _parent, a, b: changes.append(("out", a, b)))
        self.assertTrue(model.set_units([one, two, first, last]))
        held = QPersistentModelIndex(model.index(3, 0))
        changes.clear()
        # One guard went and the next came, before the last row
        self.assertTrue(model.set_units([one, two, second, last]))
        self.assertEqual(changes, [("out", 2, 2), ("in", 2, 2)])
        self.assertEqual((held.isValid(), held.row()), (True, 3))
        self.assertTrue(model.set_units([one, last]))
        self.assertEqual((held.isValid(), held.row()), (True, 1))
        self.assertEqual([unit.key for unit in model.units()], ["1", "84@1"])
        self.assertTrue(model.set_units([one, two, first, second, last]))
        self.assertEqual((held.isValid(), held.row()), (True, 4))
        self.assertEqual([unit.key for unit in model.units()], ["1", "2", "80@1", "81@1", "84@1"])
        self.assertFalse(model.set_units([one, two, first, second, last]))
        self.assertNotIn("reset", changes)
        # The same rows in another order, or none of them: anew
        changes.clear()
        self.assertTrue(model.set_units([last, one]))
        self.assertTrue(model.set_units([second]))
        self.assertEqual(changes, ["reset", "reset"])
        self.assertFalse(held.isValid())


# ------------------------------------------------------------ the window --

@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TicksTestCase(PositionsTestCase):

    @classmethod
    def setUpClass(cls):
        global _app
        _app = _ensure_app()
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmp.name)
        cls.log, cls.path, cls.fights, cls.states = split_and_states(cls.root, guarded())
        cls.entry = cls.fights[0]

    def setUp(self):
        global _app
        super().setUp()
        _app = _ensure_app()

    def _told(self, window):
        """Each value the window tells the main window to save."""
        told = []
        window.ticks_changed.connect(told.append)
        return told

    def _cell(self, window, key):
        from gui.positions_window import NUMBER_COL
        return window.model.index(window.model.row_of(key), NUMBER_COL)

    def _checked(self, window, key):
        from PySide6.QtCore import Qt
        return window.model.data(self._cell(window, key), Qt.CheckStateRole) == Qt.Checked

    def _checkbox(self, window, key):
        """The middle of the checkbox of *key*'s row, in the table's viewport."""
        from PySide6.QtWidgets import QStyle, QStyleOptionViewItem
        index = self._cell(window, key)
        option = QStyleOptionViewItem()
        window.table.itemDelegate().initStyleOption(option, index)
        option.rect = window.table.visualRect(index)
        return window.table.style().subElementRect(QStyle.SE_ItemViewItemCheckIndicator, option,
                                                   window.table).center()

    def _rows(self, window):
        return [unit.key for unit in window.model.units()]


class TestTheCheckbox(TicksTestCase):

    def test_every_row_has_one_in_its_first_cell(self):
        from PySide6.QtCore import Qt

        from gui.positions_window import COLUMNS, NUMBER_COL, TICK_TIP
        window = self._window(t=AFTER, unit=HEALER)
        model = window.model
        self.assertEqual(self._rows(window), [DPS, TANK, HEALER, LEAVER, "5", BOSS_KEY])
        for row in range(model.rowCount()):
            for column in range(len(COLUMNS)):
                index = model.index(row, column)
                first = column == NUMBER_COL
                self.assertEqual(bool(model.flags(index) & Qt.ItemIsUserCheckable), first)
                self.assertEqual(model.data(index, Qt.CheckStateRole),
                                 Qt.Unchecked if first else None)
            self.assertEqual(model.data(model.index(row, NUMBER_COL), Qt.ToolTipRole), TICK_TIP)
        self.assertIn("Ctrl+T", TICK_TIP.replace("⌘", "Ctrl+"))
        self.assertEqual(window.ticked(), {})

    def test_a_click_on_it_ticks_the_unit(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        window = self._window(t=AFTER, unit=HEALER)
        told = self._told(window)
        QTest.mouseClick(window.table.viewport(), Qt.LeftButton, Qt.NoModifier,
                         self._checkbox(window, DPS))
        self.assertEqual(list(window.ticked()), [DPS])
        self.assertTrue(self._checked(window, DPS))
        self.assertFalse(self._checked(window, HEALER))
        self.assertEqual(told, [{"players": ["@dps"], "enemies": []}])
        # ...and again unticks it
        QTest.mouseClick(window.table.viewport(), Qt.LeftButton, Qt.NoModifier,
                         self._checkbox(window, DPS))
        self.assertEqual(window.ticked(), {})
        self.assertFalse(self._checked(window, DPS))
        self.assertEqual(told[-1], {"players": [], "enemies": []})

    def test_a_click_on_it_leaves_the_table_where_the_reader_scrolled_it(self):
        """Held still as well: the table used to scroll to the selected
        row, taking the row clicked from under the pointer."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        window = self._window(t=AFTER, unit=HEALER)
        rows = self._rows(window)
        window._on_canvas_clicked(rows[0])
        table, bar = window.table, window.table.verticalScrollBar()
        table.setFixedHeight(table.horizontalHeader().height() + table.rowHeight(0) * 2)
        _app.processEvents()
        bar.setValue(bar.maximum())
        self.assertGreater(bar.value(), 0)
        last = rows[-1]
        self.assertNotEqual(last, window.selected())
        QTest.mouseClick(table.viewport(), Qt.LeftButton, Qt.NoModifier, self._checkbox(window, last))
        self.assertEqual(list(window.ticked()), [last])
        self.assertEqual(bar.value(), bar.maximum())
        self.assertEqual(window.selected(), rows[0])

    def test_the_model_asks_and_keeps_no_tick_of_its_own(self):
        from PySide6.QtCore import Qt

        from gui.positions_window import NAME_COL
        window = self._window(t=AFTER, unit=HEALER)
        asked = []
        window.model.tick_requested.connect(lambda key, on: asked.append((key, on)))
        model = window.model
        self.assertTrue(model.setData(self._cell(window, TANK), Qt.Checked, Qt.CheckStateRole))
        self.assertTrue(model.setData(self._cell(window, TANK), Qt.Unchecked, Qt.CheckStateRole))
        self.assertEqual(asked, [(TANK, True), (TANK, False)])
        # No other cell, and no other role
        self.assertFalse(model.setData(model.index(0, NAME_COL), Qt.Checked, Qt.CheckStateRole))
        self.assertFalse(model.setData(self._cell(window, TANK), "x", Qt.EditRole))
        self.assertEqual(len(asked), 2)

    def test_ctrl_t_ticks_the_selected_unit_and_again_unticks_it(self):
        window = self._window(t=AFTER, unit=HEALER)
        told = self._told(window)
        self._active(window)
        self._press(window, "Ctrl+T")
        self.assertEqual(list(window.ticked()), [HEALER])
        self.assertTrue(self._checked(window, HEALER))
        self._press(window, "Ctrl+T")
        self.assertEqual(window.ticked(), {})
        self.assertEqual(told, [{"players": ["@healer"], "enemies": []},
                                {"players": [], "enemies": []}])

    def test_ctrl_t_with_no_unit_selected_does_nothing(self):
        window = self._window(t=AFTER, unit=None)
        told = self._told(window)
        window.toggle_tick()
        self.assertEqual((window.ticked(), told), ({}, []))

    def test_space_on_the_checkbox_is_still_play_and_pause(self):
        """Space in the table plays (#232); a checkable cell under it does
        not take the key."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        window = self._window(t=AFTER, unit=HEALER)
        self._active(window)
        window.table.setFocus()
        window.table.setCurrentIndex(self._cell(window, HEALER))
        QTest.keyClick(window.table, Qt.Key_Space)
        self.assertTrue(window.is_playing())
        self.assertEqual(window.ticked(), {})
        window.pause()

    def test_a_ticked_units_picture_takes_the_trails_colour(self):
        """The table is the picture's legend: the cell's picture in the
        trail's colour, and on a selected row in the highlighted text's, as
        every row's is."""
        from PySide6.QtGui import QIcon
        window = self._window(t=AFTER, unit=HEALER)
        unit = self._unit(window, DPS)
        plain = _icon_image(window.model.icon_of(unit))
        window.set_ticked(DPS, True)
        colour = window.ticked()[DPS].colour
        self.assertEqual(window.model.ticked(), {DPS: colour.name()})
        ticked = _icon_image(window.model.icon_of(unit))
        self.assertEqual(_near(plain, colour, 8), 0)
        self.assertGreater(_near(ticked, colour, 8), 10)
        self.assertEqual(_near(_icon_image(window.model.icon_of(unit), QIcon.Selected), colour, 8), 0)


class TestTheInstalledLook(TicksTestCase):
    """What only Qt's windows11 style showed (the installed app's; the
    tests draw Fusion): the number cut off beside the checkbox, and the
    selected row's picture white on the style's pale wash."""

    def _short_style(self, by):
        """A style that lays the number out *by* px narrower than the
        size it hints, beside a checkbox, as the windows11 style does."""
        from PySide6.QtWidgets import QProxyStyle, QStyle, QStyleOptionViewItem

        class Short(QProxyStyle):
            def subElementRect(self, element, option, widget=None):
                rect = super().subElementRect(element, option, widget)
                if (element == QStyle.SE_ItemViewItemText
                        and isinstance(option, QStyleOptionViewItem)
                        and option.features & QStyleOptionViewItem.HasCheckIndicator):
                    rect.setLeft(rect.left() + by)
                return rect
        return Short()

    def _number_room(self, window):
        """(the room the style gives a ticked row's number, the room '99' needs)."""
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QFontMetrics
        from PySide6.QtWidgets import QStyle, QStyleOptionViewItem

        from gui.positions_window import NUMBER_COL, TEMPLATES
        table = window.table
        option = QStyleOptionViewItem()
        table.initViewItemOption(option)
        table.itemDelegate().initStyleOption(option, self._cell(window, DPS))
        option.rect = QRect(0, 0, table.columnWidth(NUMBER_COL) - 1, table.rowHeight(0))
        style = table.style()
        margin = style.pixelMetric(QStyle.PM_FocusFrameHMargin, option, table) + 1
        return (style.subElementRect(QStyle.SE_ItemViewItemText, option, table).width(),
                QFontMetrics(table.font()).horizontalAdvance(TEMPLATES[NUMBER_COL]) + 2 * margin)

    def test_the_number_fits_beside_the_checkbox(self):
        window = self._window(t=AFTER, unit=HEALER)
        room, needed = self._number_room(window)
        self.assertGreaterEqual(room, needed)

    def test_the_number_fits_where_the_style_hints_too_little(self):
        from gui import text_size
        from gui.positions_window import NUMBER_COL
        for pct in (100, 200):
            with self.subTest(pct=pct):
                text_size.apply(pct)
                window = self._window(t=AFTER, unit=HEALER)
                plain = window.table.columnWidth(NUMBER_COL)
                by = 2 * plain                           # short at any text size
                style = self._short_style(by)
                self.addCleanup(window.table.setStyle, None)
                window.table.setStyle(style)
                room, needed = self._number_room(window)
                self.assertLess(room, needed)            # as the windows11 style had it
                window._fit_table()
                room, needed = self._number_room(window)
                self.assertEqual(room, needed)           # no wider than the number asks
                self.assertGreater(window.table.columnWidth(NUMBER_COL), plain)
                self.assertLessEqual(window.table.columnWidth(NUMBER_COL), plain + by)

    def test_a_row_is_as_high_as_its_checkbox(self):
        from PySide6.QtWidgets import QStyle

        from gui import text_size
        text_size.apply(80)
        window = self._window(t=AFTER, unit=HEALER)
        box = window.table.style().pixelMetric(QStyle.PM_IndicatorHeight, None, window.table)
        self.assertGreaterEqual(window.table.rowHeight(0), box + 2)

    def test_a_row_is_as_high_as_a_tall_checkbox_whatever_its_first_row_holds(self):
        """The style's checkbox is asked for, not only the first row's
        size: that row may be a player with no checkbox, or not there yet."""
        from PySide6.QtWidgets import QProxyStyle, QStyle

        class Tall(QProxyStyle):
            def pixelMetric(self, metric, option=None, widget=None):
                if metric == QStyle.PM_IndicatorHeight:
                    return 60
                return super().pixelMetric(metric, option, widget)
        window = self._window(t=AFTER, unit=HEALER, load=False)
        self.assertEqual(window.model.rowCount(), 0)
        style = Tall()
        self.addCleanup(window.table.setStyle, None)
        window.table.setStyle(style)
        window._fit_table()
        self.assertEqual(window.table.verticalHeader().defaultSectionSize(), 62)

    def test_the_contrast_measure(self):
        from PySide6.QtGui import QColor

        from gui.positions_window import contrast_of
        from tests.unit.colour_measure import contrast
        self.assertAlmostEqual(contrast_of(QColor("#000000"), QColor("#ffffff")), 21.0, places=3)
        self.assertEqual(contrast_of(QColor("#777777"), QColor("#777777")), 1.0)
        for a, b in (("#f5f5f5", "#ffffff"), ("#393939", "#2d2d2d"), ("#308cc6", "#ffffff")):
            self.assertAlmostEqual(contrast_of(QColor(a), QColor(b)), contrast(a, b), places=3)
            self.assertAlmostEqual(contrast_of(QColor(b), QColor(a)), contrast(a, b), places=3)

    def test_the_selected_rows_fill_is_read_from_the_style(self):
        """Fusion paints the palette's highlight, and the picture on it is
        the highlighted text's colour."""
        from PySide6.QtGui import QColor, QPalette

        from gui.positions_window import (
            WASH_CONTRAST,
            contrast_of,
            selected_fill,
            selected_ink,
        )
        window = self._window(t=AFTER, unit=HEALER)
        palette = _palette("#1e1e1e")
        for role, value in ((QPalette.Base, "#2d2d2d"), (QPalette.Highlight, "#4cc2ff"),
                            (QPalette.HighlightedText, "#000000")):
            palette.setColor(role, QColor(value))
        window.table.setPalette(palette)
        self.assertEqual(selected_fill(window.table).name(), "#4cc2ff")
        self.assertEqual(selected_ink(window.table), "#000000")
        # The installed look's washes are far under the line, a highlight far over
        self.assertLess(contrast_of(QColor("#f5f5f5"), QColor("#ffffff")), WASH_CONTRAST)
        self.assertLess(contrast_of(QColor("#393939"), QColor("#2d2d2d")), WASH_CONTRAST)
        self.assertGreater(contrast_of(QColor("#308cc6"), QColor("#ffffff")), WASH_CONTRAST)

    def test_on_a_wash_the_selected_rows_picture_keeps_its_own_colour(self):
        """The windows11 style marks a selected row with #f5f5f5 on white
        and its highlighted text is white: the picture drawn in that was
        not to be seen. On a wash the picture is the row's own, in the ink
        or, ticked, in its trail's colour."""
        from unittest import mock

        from PySide6.QtGui import QColor, QIcon

        from gui import positions_window as pw
        from gui.positions_canvas import colors
        with mock.patch.object(pw, "selected_fill", return_value=QColor("#f5f5f5")):
            window = self._window(t=AFTER, unit=HEALER)
            self.assertIsNone(pw.selected_ink(window.table))
            window.set_ticked(DPS, True)
            healer, dps = self._unit(window, HEALER), self._unit(window, DPS)
            for unit, colour in ((healer, colors(False)["ink"]), (dps, window.ticked()[DPS].colour)):
                icon = window.model.icon_of(unit)
                selected = _icon_image(icon, QIcon.Selected)
                self.assertEqual(selected, _icon_image(icon))
                self.assertGreater(_near(selected, colour, 8), 10)
                self.assertEqual(_near(selected, QColor("#ffffff"), 8), 0)

    def test_the_style_is_asked_once_a_palette(self):
        from unittest import mock

        from PySide6.QtGui import QColor

        from gui import positions_window as pw
        window = self._window(t=AFTER, unit=HEALER)
        with mock.patch.object(pw, "selected_fill", return_value=QColor("#308cc6")) as asked:
            for _ in range(3):
                window._go_to(window.moment() + 100)
            self.assertEqual(asked.call_count, 0)        # asked when the window opened
            window.table.setPalette(_palette("#1e1e1e"))
            window._go_to(window.moment() + 100)
            window._go_to(window.moment() + 100)
            self.assertEqual(asked.call_count, 1)


class TestWhatIsDrawn(TicksTestCase):

    def test_a_ticked_unit_has_its_trail_whoever_is_selected(self):
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        self.assertEqual([u.key for u in window.canvas.trail_units()], [HEALER])
        window._on_canvas_clicked(GUARD_KEY)
        window.set_ticked(GUARD_KEY, True)
        window._on_canvas_clicked(DPS)
        self.assertEqual([u.key for u in window.canvas.trail_units()], [GUARD_KEY, DPS])
        strokes = {unit.key: stroke for unit, stroke in window.canvas.trail_strokes()}
        self.assertTrue(strokes[GUARD_KEY].paths)
        self.assertEqual(window.canvas.followed(), window.ticked())

    def test_the_trail_is_in_the_ticks_colour(self):
        """The first tick's hue is the DPS graph's first; nothing of it is
        on the picture before the tick, and with the trail off only the
        label's bar is."""
        from gui import positions_trails as tr
        from gui.dps_graph import series_color
        window = self._window(t=GUARD_WALKED, unit=GUARD_KEY)
        hue = series_color(0, False)
        self.assertEqual(_near(window.canvas.grab().toImage(), hue), 0)
        window.set_ticked(GUARD_KEY, True)
        self.assertEqual(window.ticked()[GUARD_KEY], (hue, False, 0))
        window._on_canvas_clicked(HEALER)
        with_trail = _near(window.canvas.grab().toImage(), hue)
        window.set_trail(length=tr.TRAIL_OFF)
        bar_only = _near(window.canvas.grab().toImage(), hue)
        self.assertGreater(bar_only, 20)
        # The trail's own share follows the canvas's scale, and so the
        # platform's font (the table's first share is its rows' width,
        # #446): 13 to 31 pixels at table widths of 300 to 700 px
        self.assertGreater(with_trail, bar_only + 8)

    def test_selected_as_well_it_keeps_its_colour(self):
        from gui.dps_graph import series_color
        window = self._window(t=GUARD_WALKED, unit=GUARD_KEY)
        window.set_ticked(GUARD_KEY, True)
        self.assertEqual(window.selected(), GUARD_KEY)
        self.assertEqual([u.key for u in window.canvas.trail_units()], [GUARD_KEY])
        self.assertGreater(_near(window.canvas.grab().toImage(), series_color(0, False)), 40)

    def test_under_every_player_the_ticked_are_over_the_grey_and_under_the_selected(self):
        from gui import positions_trails as tr
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        window.set_trail(whose=tr.WHOSE_EVERY)
        window.set_ticked(DPS, True)
        window._on_canvas_clicked(GUARD_KEY)
        window.set_ticked(GUARD_KEY, True)
        window._on_canvas_clicked(HEALER)
        keys = [u.key for u in window.canvas.trail_units()]
        # The tank is off the map, so not drawn: no trail
        self.assertEqual(keys, [DPS, GUARD_KEY, HEALER])
        window.set_ticked(DPS, False)
        self.assertEqual([u.key for u in window.canvas.trail_units()], [DPS, GUARD_KEY, HEALER])
        self.assertNotIn(DPS, window.ticked())

    def test_its_name_is_beside_its_mark_with_the_bar_and_the_selected_units_in_bold(self):
        from gui import positions_trails as tr
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        window.set_ticked(DPS, True)
        canvas = window.canvas
        self.assertEqual([item.unit.key for item in canvas.labelled()], [DPS, HEALER])
        drawn, bold, widths = [], [], {}
        real = canvas._paint_label

        def label(painter, colours, item, r, taken=(), follow=None, strong=True):
            drawn.append((item.unit.key, follow, strong))
            box = real(painter, colours, item, r, taken, follow, strong)
            bold.append((item.unit.key, painter.font().bold()))   # the font the name was drawn in
            widths[(item.unit.key, follow is not None)] = box.width()
            return box
        canvas._paint_label = label
        try:
            canvas.grab()
            self.assertEqual(drawn, [(DPS, window.ticked()[DPS], False), (HEALER, None, True)])
            self.assertEqual(bold, [(DPS, False), (HEALER, True)])
            # With the trail off the name stays
            window.set_trail(length=tr.TRAIL_OFF)
            drawn.clear()
            canvas.grab()
            self.assertEqual([key for key, _follow, _strong in drawn], [DPS, HEALER])
            # Ticked and selected: one label, bold, with the bar
            window._on_canvas_clicked(DPS)
            drawn.clear()
            canvas.grab()
            self.assertEqual(drawn, [(DPS, window.ticked()[DPS], True)])
            # The bar has room of its own beside the name
            window.set_ticked(DPS, False)
            canvas.grab()
            self.assertGreater(widths[(DPS, True)], widths[(DPS, False)])
        finally:
            del canvas._paint_label

    def test_the_bar_of_a_double_stroke_is_split_down_its_middle(self):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QImage, QPainter

        from gui import positions_canvas as pc
        from gui.positions_ticks import follow_of
        from gui.text_size import scaled_px
        window = self._window(t=AFTER, unit=HEALER)
        colours = pc.colors(False)
        single, double = follow_of(0, False, True), follow_of(1, False, True)
        self.assertEqual((single.double, double.double), (False, True))
        middle_x = 1 + scaled_px(pc.LABEL_BAR_PX) // 2
        middles = []
        for follow in (single, double):
            image = QImage(40, 20, QImage.Format_ARGB32_Premultiplied)
            image.fill(QColor("#123456"))
            painter = QPainter(image)
            window.canvas._paint_bar(painter, colours, QRectF(0, 0, 40, 20), follow)
            painter.end()
            self.assertEqual(image.pixelColor(1, 10).name(), QColor(follow.colour).name())
            middles.append(image.pixelColor(middle_x, 10).name())
        self.assertEqual(middles, [QColor(single.colour).name(), QColor(colours["base"]).name()])

    def test_the_strokes_are_worked_out_again_when_the_ticks_change(self):
        """At the same scene and view: the strokes are kept by both."""
        from gui.positions_ticks import follow_of
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        canvas = window.canvas
        self.assertEqual([unit.key for unit, _stroke in canvas.trail_strokes()], [HEALER])
        canvas.set_followed({GUARD_KEY: follow_of(0, False)})
        self.assertEqual([unit.key for unit, _stroke in canvas.trail_strokes()], [GUARD_KEY, HEALER])
        canvas.set_followed({})
        self.assertEqual([unit.key for unit, _stroke in canvas.trail_strokes()], [HEALER])

    def test_a_ticked_bosss_name_is_drawn_once_with_the_bar(self):
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        window.set_ticked(BOSS_KEY, True)
        canvas = window.canvas
        self.assertEqual([item.unit.key for item in canvas.labelled()], [HEALER])
        bars = []
        real = canvas._paint_bar

        def bar(painter, colours, box, follow):
            bars.append(follow)
            return real(painter, colours, box, follow)
        canvas._paint_bar = bar
        try:
            canvas.grab()
            self.assertEqual(bars, [window.ticked()[BOSS_KEY]])
        finally:
            del canvas._paint_bar

    def test_a_ticked_player_is_never_in_a_pile(self):
        from fight_reread import State
        from gui.positions_canvas import (
            ALIVE,
            DRAWN,
            MARK_PLAYER,
            PositionsCanvas,
            Scene,
            UnitAt,
        )
        from gui.positions_ticks import follow_of
        places = [(0.5, 0.5), (0.505, 0.5), (0.51, 0.505), (0.9, 0.2)]
        units = tuple(UnitAt(str(n), str(n), MARK_PLAYER, n, "D", f"@p{n}",
                             State(0, x, y, 0.0, 100, 100, 0, 0, 0, 0, 0, 0, 0, 0), 0, DRAWN,
                             ALIVE)
                      for n, (x, y) in enumerate(places, start=1))
        canvas = PositionsCanvas()
        self.addCleanup(canvas.deleteLater)
        canvas.resize(400, 400)
        canvas.set_scene(Scene(0, 0, "Map", (0.0, 1.0, 0.0, 1.0), units, (), None))
        self.assertEqual([m.unit.key for m in canvas.piles()[0].members], ["1", "2", "3"])
        canvas.set_followed({"2": follow_of(0, False)})
        singles, piles = canvas.layout()
        self.assertEqual([m.unit.key for m in piles[0].members], ["1", "3"])
        self.assertIn("2", {item.unit.key for item in singles})
        # Drawn over the others, under the selected unit only
        self.assertEqual(canvas.placed()[-1].unit.key, "2")
        self.assertEqual([item.unit.key for item in canvas.labelled()], ["2"])
        self.assertFalse(canvas.grab().isNull())
        canvas.set_followed({})
        self.assertEqual(len(canvas.piles()[0].members), 3)

    def test_a_ticked_boss_stays_under_the_players_who_stand_on_it(self):
        """Ticked, a unit is over its own kind only: over every kind, the
        boss's hexagon covered the melee players and took their clicks."""
        from PySide6.QtCore import QPointF

        from fight_reread import State
        from gui.positions_canvas import (
            ALIVE,
            DRAWN,
            MARK_ADD,
            MARK_BOSS,
            MARK_PLAYER,
            PositionsCanvas,
            Scene,
            UnitAt,
        )
        from gui.positions_ticks import follow_of

        def unit(key, mark, x, y, number=None):
            return UnitAt(key, key, mark, number, "D", key,
                          State(0, x, y, 0.0, 100, 100, 0, 0, 0, 0, 0, 0, 0, 0), 0, DRAWN, ALIVE)
        units = (unit("1", MARK_PLAYER, 0.5, 0.5, 1), unit("2", MARK_PLAYER, 0.8, 0.8, 2),
                 unit("boss", MARK_BOSS, 0.5, 0.5), unit("add", MARK_ADD, 0.2, 0.2),
                 unit("other", MARK_ADD, 0.3, 0.2))
        canvas = PositionsCanvas()
        self.addCleanup(canvas.deleteLater)
        canvas.resize(400, 400)
        canvas.set_scene(Scene(0, 0, "Map", (0.0, 1.0, 0.0, 1.0), units, (), None))
        canvas.set_followed({"boss": follow_of(0, False), "add": follow_of(1, False),
                             "1": follow_of(2, False)})
        order = [item.unit.key for item in canvas.placed()]
        self.assertEqual(order, ["other", "add", "boss", "2", "1"])
        canvas.set_followed({"boss": follow_of(0, False)})
        centre = next(item.point for item in canvas.placed() if item.unit.key == "1")
        self.assertEqual(canvas.unit_at(QPointF(centre).toPoint()).unit.key, "1")

    def test_each_tick_takes_the_next_hue_and_keeps_it(self):
        window = self._window(t=AFTER, unit=HEALER)
        for key in (HEALER, DPS, BOSS_KEY):
            window.set_ticked(key, True)
        self.assertEqual({key: look.slot for key, look in window.ticked().items()},
                         {HEALER: 0, DPS: 1, BOSS_KEY: 2})
        window.set_ticked(HEALER, False)
        self.assertEqual({key: look.slot for key, look in window.ticked().items()},
                         {DPS: 1, BOSS_KEY: 2})
        window.set_ticked("5", True)                 # the stranger: the slot freed
        self.assertEqual(window.ticked()["5"].slot, 0)
        # Another moment, the same colours
        window._go_to(GUARD_WALKED)
        self.assertEqual({key: look.slot for key, look in window.ticked().items()},
                         {DPS: 1, BOSS_KEY: 2, "5": 0})

    def test_the_colour_blind_set_and_its_double_stroke(self):
        from gui.dps_graph import series_color
        window = self._window(t=GUARD_WALKED, unit=GUARD_KEY)
        # The canvas 480 px wide, whatever the table's columns take (#446)
        total = sum(window.splitter.sizes())
        window.splitter.setSizes([480, total - 480])
        window.set_ticked(HEALER, True)
        window.set_ticked(GUARD_KEY, True)
        plain = window.ticked()
        self.assertEqual([plain[key].double for key in (HEALER, GUARD_KEY)], [False, False])
        guard = series_color(1, False, True)
        before = _near(window.canvas.grab().toImage(), guard)
        window.set_colorblind(True)
        safe = window.ticked()
        self.assertEqual([(safe[key].colour, safe[key].double) for key in (HEALER, GUARD_KEY)],
                         [(series_color(0, False, True), False), (series_color(1, False, True), True)])
        self.assertEqual(window.canvas.followed(), safe)
        self.assertEqual(window.model.ticked()[GUARD_KEY], series_color(1, False, True).name())
        # The guard's trail is drawn in it. How much of it is in the colour
        # itself follows the canvas's scale, and so the platform's font (the
        # table's first share is its rows' width, #446): 13 to 38 pixels at
        # table widths of 300 to 700 px, none before the switch; the canvas
        # is held at 480 px above
        self.assertGreater(_near(window.canvas.grab().toImage(), guard), before + 8)
        window.set_colorblind(True)                  # no change, nothing drawn again
        self.assertEqual(window.ticked(), safe)

    def test_the_double_stroke_leaves_the_trails_oldest_stretch_one_thin_line(self):
        """A doubled trail is drawn again down its middle in the canvas's
        colour, at DOUBLE_LEAST_PX or wider, over every taper band but the
        oldest: that one stays the thin line (a wide stroke along a whole
        fight was 14 ms a trail to paint). Only where it is a solid line:
        a gap's dashes are one line."""
        from PySide6.QtGui import QPainterPath

        from gui import positions_canvas as pc
        from gui import positions_trails as tr
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        window.set_colorblind(True)
        window.set_ticked(DPS, True)
        window._on_canvas_clicked(GUARD_KEY)
        window.set_ticked(GUARD_KEY, True)
        window._on_canvas_clicked(None)
        self.assertEqual([window.ticked()[key].double for key in (DPS, GUARD_KEY)], [False, True])
        canvas = window.canvas
        # A trail of every taper band, solid, and a gap's dashes in the
        # oldest and in a newer one (the fight here is too short for them)
        path = QPainterPath()
        path.moveTo(0.5, 0.5)
        path.lineTo(0.6, 0.6)
        newest = tr.TAPER_BANDS - 1
        paths = {(tr.SOLID, band): path for band in range(tr.TAPER_BANDS)}
        paths.update({(tr.DASHED, 0): path, (tr.DASHED, newest): path})
        pens = []

        class Painter:
            """A painter that notes each path's pen."""

            def __getattr__(self, name):
                return lambda *args, **kwargs: None

            def setPen(self, pen):
                self.pen = pen

            def drawPath(self, _path):
                pens.append((self.pen.color().name(), round(self.pen.widthF(), 2),
                             bool(self.pen.dashPattern())))
        colours = pc.colors(False)
        base = colours["base"].name()
        gap = round(pc.DOUBLE_LEAST_PX * pc.DOUBLE_GAP, 2)
        for key, doubled in ((GUARD_KEY, True), (DPS, False)):
            with self.subTest(doubled=doubled):
                canvas.trail_strokes = lambda key=key: [(self._unit(window, key), tr.Stroke(paths))]
                self.addCleanup(canvas.__dict__.pop, "trail_strokes", None)
                pens.clear()
                canvas._paint_trails(Painter(), colours)
                hue = window.ticked()[key].colour.name()
                mine = [(width, dashed) for colour, width, dashed in pens if colour == hue]
                gaps = [(width, dashed) for colour, width, dashed in pens if colour == base]
                self.assertEqual(len(mine), len(paths))
                # The oldest band: one thin line, its dashes at their least width
                self.assertEqual(mine[:2], [(pc.TRAIL_THINNEST_PX, False), (pc.GAP_LEAST_PX, True)])
                if doubled:
                    # ...each newer band again down its middle where it is a
                    # solid line; a gap's dashes stay one line, or the solid
                    # second pass would rub out what lies between them
                    self.assertEqual(mine[2:], [(pc.DOUBLE_LEAST_PX, False)] * newest
                                     + [(pc.TRAIL_WIDEST_PX, True)])
                    self.assertEqual(gaps, [(gap, False)] * newest)
                else:
                    self.assertEqual(max(width for width, _dashed in mine), pc.TRAIL_WIDEST_PX)
                    self.assertEqual(gaps, [])

    def test_a_dark_canvas_takes_the_dark_hues(self):
        """The theme is the canvas's own palette, as its other colours'
        is; a theme switch draws the window again (refresh)."""
        from gui.dps_graph import series_color
        window = self._window(t=AFTER, unit=HEALER)
        window.set_ticked(HEALER, True)
        self.assertEqual(window.ticked()[HEALER].colour, series_color(0, False))
        window.canvas.setPalette(_palette("#1e1e1e"))
        window.refresh(True)
        self.assertEqual(window.ticked()[HEALER].colour, series_color(0, True))
        self.assertEqual(window.canvas.followed(), window.ticked())
        self.assertEqual(window.model.ticked(), {HEALER: series_color(0, True).name()})


class TestAdds(TicksTestCase):

    def test_a_ticked_add_keeps_its_row_and_unticked_loses_it(self):
        from gui.positions_window import NAME_COL, ROLE_COL, cell_text
        window = self._window(t=START + 2000, unit=HEALER)
        self.assertIsNone(window.model.row_of(GUARD_KEY))
        window._on_canvas_clicked(GUARD_KEY)
        row = window.model.row_of(GUARD_KEY)
        self.assertEqual(row, window.model.rowCount() - 1)
        unit = window.model.unit_at(row)
        self.assertEqual((cell_text(unit, NAME_COL), cell_text(unit, ROLE_COL)),
                         ("Reef Guard", "Add"))
        self.assertFalse(self._checked(window, GUARD_KEY))
        window.toggle_tick()
        self.assertTrue(self._checked(window, GUARD_KEY))
        window._on_canvas_clicked(HEALER)
        self.assertIsNotNone(window.model.row_of(GUARD_KEY))     # ticked: the row stays
        window.set_ticked(GUARD_KEY, False)
        self.assertIsNone(window.model.row_of(GUARD_KEY))

    def test_a_tick_is_by_name_so_every_add_of_the_name_is_ticked(self):
        window = self._window(t=START + 2000, unit=GUARD_KEY)
        told = self._told(window)
        window.toggle_tick()
        self.assertEqual(told, [{"players": [], "enemies": ["Reef Guard"]}])
        first = window.ticked()[GUARD_KEY]
        # The first removed and the next not there yet: one row keeps the name
        window._on_canvas_clicked(HEALER)
        window._go_to(GUARD_GONE_AT + 200)
        self.assertEqual(self._rows(window)[-1], GUARD_KEY)
        self.assertNotIn(GUARD_NEXT_KEY, self._rows(window))
        self.assertTrue(self._checked(window, GUARD_KEY))
        # The next one there: its row, ticked, in the same colour
        window._go_to(GUARD_NEXT_AT + 100)
        self.assertEqual(self._rows(window)[-1], GUARD_NEXT_KEY)
        self.assertNotIn(GUARD_KEY, self._rows(window))
        self.assertTrue(self._checked(window, GUARD_NEXT_KEY))
        self.assertEqual(window.ticked()[GUARD_NEXT_KEY], first)
        self.assertIn(GUARD_NEXT_KEY, [item.unit.key for item in window.canvas.labelled()])
        # Unticked from that row: the name, so the first one's too
        window.set_ticked(GUARD_NEXT_KEY, False)
        self.assertEqual(window.ticked(), {})
        window._go_to(START + 2000)
        self.assertIsNone(window.model.row_of(GUARD_KEY))

    def test_a_ticked_add_is_drawn_though_show_leaves_adds_out(self):
        from gui.positions_canvas import DRAWN, HIDDEN, MARK_ADD
        window = self._window(t=START + 2000, unit=GUARD_KEY)
        window.toggle_tick()
        window._on_canvas_clicked(HEALER)
        window.set_shown(MARK_ADD, False)
        self.assertEqual(self._unit(window, GUARD_KEY).where, DRAWN)
        self.assertEqual(self._unit(window, ADD_KEY).where, HIDDEN)
        self.assertIn(GUARD_KEY, [u.key for u in window.canvas.trail_units()])
        self.assertIsNotNone(window.model.row_of(GUARD_KEY))
        # An add that is selected and not ticked is left out, row and all
        window._selected = ADD_KEY
        window._draw()
        self.assertIsNone(window.model.row_of(ADD_KEY))

    def test_a_pet_cannot_be_ticked(self):
        from gui.positions_canvas import MARK_PET
        window = self._window(t=START + 2000, unit=HEALER)
        window.set_shown(MARK_PET, True)
        told = self._told(window)
        window.set_ticked(f"{PET}@1200", True)
        window.set_ticked("no such unit", True)
        self.assertEqual((window.ticked(), told), ({}, []))

    def test_the_rows_come_and_go_at_the_tables_end_with_no_reset(self):
        """The players' and the bosses' rows stay as they are while an
        add's comes or goes: the reader's row and place are kept."""
        window = self._window(t=START + 2000, unit=HEALER)
        changes = []
        model = window.model
        model.modelReset.connect(lambda: changes.append("reset"))
        model.rowsInserted.connect(lambda _parent, first, last: changes.append(("in", first, last)))
        model.rowsRemoved.connect(lambda _parent, first, last: changes.append(("out", first, last)))
        rows = model.rowCount()
        window._on_canvas_clicked(GUARD_KEY)
        self.assertEqual(changes, [("in", rows, rows)])
        window.table.setCurrentIndex(model.index(model.row_of(TANK), 0))
        self.assertEqual(changes, [("in", rows, rows), ("out", rows, rows)])
        self.assertEqual(window.selected(), TANK)
        self.assertTrue(window.table.selectionModel().isRowSelected(model.row_of(TANK)))
        self.assertEqual(window.table.currentIndex().row(), model.row_of(TANK))

    def test_a_click_on_a_checkbox_ticks_and_selects_nothing(self):
        """Qt gives a press on a checkbox to the checkbox alone: the
        selected unit stays, so a selected add's row is still there to be
        ticked after another row's box was."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        window = self._window(t=START + 2000, unit=GUARD_KEY)
        QTest.mouseClick(window.table.viewport(), Qt.LeftButton, Qt.NoModifier,
                         self._checkbox(window, DPS))
        self.assertEqual(list(window.ticked()), [DPS])
        self.assertEqual(window.selected(), GUARD_KEY)
        QTest.mouseClick(window.table.viewport(), Qt.LeftButton, Qt.NoModifier,
                         self._checkbox(window, GUARD_KEY))
        # The name's other unit with it, though it is not there yet
        self.assertEqual(sorted(window.ticked()), sorted([DPS, GUARD_KEY, GUARD_NEXT_KEY]))
        self.assertEqual(window.ticked()[GUARD_KEY].slot, 1)

    def test_a_press_on_a_checkbox_that_slips_still_selects_nothing(self):
        """A hand moves a pixel between the press and the release. The
        view takes a move with the button down for a drag across rows,
        with no threshold, and selected the row under it."""
        from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtTest import QTest
        window = self._window(t=START + 2000, unit=GUARD_KEY)
        viewport = window.table.viewport()

        def move(pos, buttons):
            at = QPointF(pos)
            _app.sendEvent(viewport, QMouseEvent(QEvent.MouseMove, at, QPointF(viewport.mapToGlobal(pos)),
                                                 Qt.NoButton, buttons, Qt.NoModifier))
        box = self._checkbox(window, DPS)
        self.assertTrue(window.table.in_checkbox(box))
        QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, box)
        move(box + QPoint(1, 0), Qt.LeftButton)
        move(box, Qt.LeftButton)
        QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, box)
        self.assertEqual(list(window.ticked()), [DPS])
        self.assertEqual(window.selected(), GUARD_KEY)
        self.assertIsNotNone(window.model.row_of(GUARD_KEY))
        # A press beside the checkbox is the table's own: a drag selects
        name = window.table.visualRect(window.model.index(window.model.row_of(TANK), 1)).center()
        self.assertFalse(window.table.in_checkbox(name))
        QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, name)
        self.assertEqual(window.selected(), TANK)
        over = window.table.visualRect(window.model.index(window.model.row_of(DPS), 1)).center()
        move(over, Qt.LeftButton)
        QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, over)
        self.assertEqual(window.selected(), DPS)

    def test_an_adds_row_leaves_the_columns_as_the_reader_set_them(self):
        """A row coming or going at the table's end fits no column again:
        at every click on an add, and while a fight with ticked adds
        played, the columns jumped and the widths the reader had dragged
        were lost. The name's column alone grows, once, for a name longer
        than any it was fitted for."""
        from gui.positions_window import HEALTH_COL, NAME_COL
        # Opened on the add: every column is fitted with its row there
        window = self._window(t=START + 2000, unit=GUARD_KEY)
        table, model = window.table, window.model

        def widths():
            return [table.columnWidth(column) for column in range(model.columnCount())]
        window._on_canvas_clicked(HEALER)                       # the add's row goes
        table.setColumnWidth(HEALTH_COL, table.columnWidth(HEALTH_COL) + 37)   # the reader's drags
        table.setColumnWidth(NAME_COL, 40)
        before = widths()
        window._on_canvas_clicked(GUARD_KEY)                    # ...and comes: a name fitted before
        self.assertEqual(widths(), before)
        window._on_canvas_clicked(HEALER)
        self.assertEqual(widths(), before)
        # A name longer than any before widens its column to fit, once
        window._adds_fitted = 0
        window._on_canvas_clicked(GUARD_KEY)
        needed = table.sizeHintForIndex(model.index(model.row_of(GUARD_KEY), NAME_COL)).width()
        self.assertGreater(needed, 40)
        self.assertIn(table.columnWidth(NAME_COL), (needed, needed + 1))
        table.setColumnWidth(NAME_COL, 40)                      # the reader narrows it
        window._on_canvas_clicked(HEALER)
        window._on_canvas_clicked(GUARD_KEY)
        self.assertEqual(widths(), before)
        # Other players and bosses: every column is fitted again
        window._fitted_for = None
        window._go_to(START + 2100)
        self.assertGreater(table.columnWidth(NAME_COL), 40)

    def test_an_adds_picture_is_the_canvass_triangle(self):
        from gui.positions_canvas import colors
        window = self._window(t=START + 2000, unit=GUARD_KEY)
        hostile = colors(False)["hostile"]
        unit = self._unit(window, GUARD_KEY)
        self.assertGreater(_near(_icon_image(window.model.icon_of(unit)), hostile, 8), 10)
        self.assertEqual(_near(_icon_image(window.model.icon_of(self._unit(window, DPS))),
                               hostile, 8), 0)


class TestPlayingAndTelling(TicksTestCase):

    def test_played_the_rows_follow_and_the_selected_row_stays_selected(self):
        """One guard goes and the next comes while the fight plays: its
        row goes and the next one's comes, before the selected add's, the
        last. That one stays selected, and the table is not scrolled to
        it: the reader may be reading another row."""
        from tests.unit.test_positions_playback_gui import FakeClock
        window = self._window(t=START + 2000, unit=GUARD_KEY, size=(760, 600))
        window.toggle_tick()
        window._on_canvas_clicked(ADD_KEY)           # selected, not ticked: the last row
        clock = FakeClock()
        window._wall_ms = clock
        resets = []
        window.model.modelReset.connect(lambda: resets.append(1))
        window.play()
        self.assertEqual(self._rows(window)[-2:], [GUARD_KEY, ADD_KEY])
        # A frame that does not describe draws the ticked unit and leaves the table
        clock.now += 300
        self.assertFalse(window._tick())
        self.assertIn(GUARD_KEY, window.canvas.followed())
        # The reader has scrolled the table sideways, to its last columns
        sideways = window.table.horizontalScrollBar()
        self.assertGreater(sideways.maximum(), 0)
        sideways.setValue(sideways.maximum())
        clock.now += GUARD_NEXT_AT + 200 - window.moment()
        self.assertTrue(window._tick())
        self.assertEqual(sideways.value(), sideways.maximum())
        self.assertTrue(window.is_playing())
        self.assertEqual(self._rows(window)[-2:], [GUARD_NEXT_KEY, ADD_KEY])
        self.assertIn(GUARD_NEXT_KEY, window.canvas.followed())
        row = window.model.row_of(ADD_KEY)
        self.assertTrue(window.table.selectionModel().isRowSelected(row))
        self.assertEqual(window.table.currentIndex().row(), row)
        self.assertEqual(resets, [])
        # A tick while it plays: it plays on
        window.set_ticked(DPS, True)
        self.assertTrue(window.is_playing())
        self.assertIn(DPS, window.canvas.followed())
        window.pause()

    def test_rows_put_anew_while_it_plays_keep_the_selection_and_the_scroll(self):
        """The same rows in another order are put anew, which drops the
        view's selection and scrolls it to its top; selecting a row again
        scrolls to that one. A frame of playback selects the selected row
        again and puts the table back where the reader had it."""
        from unittest import mock
        window = self._window(t=AFTER, unit=HEALER)
        rows = self._rows(window)
        window._on_canvas_clicked(rows[-1])
        table, bar = window.table, window.table.verticalScrollBar()
        table.setFixedHeight(table.horizontalHeader().height() + table.rowHeight(0) * 2)
        _app.processEvents()
        bar.setValue(bar.maximum())
        self.assertGreater(bar.value(), 0)
        units = window._table_units()
        resets = []
        window.model.modelReset.connect(lambda: resets.append(1))
        with mock.patch.object(window, "_table_units", lambda: list(reversed(units))):
            window._draw(sync_table=False)
        self.assertEqual(resets, [1])
        row = window.model.row_of(rows[-1])
        self.assertEqual(row, 0)
        self.assertEqual(window.selected(), rows[-1])
        self.assertTrue(table.selectionModel().isRowSelected(row))
        self.assertEqual(bar.value(), bar.maximum())

    def test_stepped_the_selected_add_stays_selected_as_the_rows_before_it_change(self):
        """The rows' own going is never read as the reader's choice: a
        single-selection view selects the neighbour of a current row that
        is removed, and that made the boss the selected unit."""
        window = self._window(t=START + 2000, unit=GUARD_KEY)
        window.toggle_tick()
        window._on_canvas_clicked(ADD_KEY)
        for t in (GUARD_NEXT_AT + 200, START + 2000, GUARD_GONE_AT + 100):
            window._go_to(t)
            self.assertEqual(window.selected(), ADD_KEY)
            row = window.model.row_of(ADD_KEY)
            self.assertEqual(row, window.model.rowCount() - 1)
            self.assertTrue(window.table.selectionModel().isRowSelected(row))

    def _trails(self, window):
        return [u.key for u in window.canvas.trail_units()]

    def test_friendly_trails_only_leaves_out_an_enemy_ticked_or_selected(self):
        from gui import positions_trails as tr
        window = self._window(t=GUARD_WALKED, unit=GUARD_KEY)
        window.set_ticked(GUARD_KEY, True)
        window.set_ticked(BOSS_KEY, True)
        window.set_trail(whose=tr.WHOSE_FRIENDLY)
        self.assertEqual(self._trails(window), [DPS, HEALER])
        # Its tick, its colour and its name on the picture stay
        self.assertLessEqual({GUARD_KEY, BOSS_KEY}, set(window.ticked()))
        window._on_canvas_clicked(HEALER)
        self.assertIn(GUARD_KEY, [item.unit.key for item in window.canvas.labelled()])
        self.assertEqual(self._trails(window), [DPS, HEALER])
        window._on_canvas_clicked(DPS)               # the selected one on top
        self.assertEqual(self._trails(window), [HEALER, DPS])

    def test_enemy_trails_only_draws_every_boss_and_add_and_no_player(self):
        from gui import positions_trails as tr
        from gui.positions_canvas import DRAWN, MARK_ADD, MARK_BOSS
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        window.set_ticked(DPS, True)
        window.set_trail(whose=tr.WHOSE_ENEMIES)
        enemies = [u.key for u in window.scene().units
                   if u.mark in (MARK_BOSS, MARK_ADD) and u.where == DRAWN]
        self.assertIn(BOSS_KEY, enemies)
        self.assertIn(GUARD_KEY, enemies)
        self.assertEqual(sorted(self._trails(window)), sorted(enemies))
        self.assertIn(DPS, window.ticked())
        strokes = {unit.key: stroke for unit, stroke in window.canvas.trail_strokes()}
        self.assertTrue(strokes[GUARD_KEY].paths)
        window._on_canvas_clicked(GUARD_KEY)
        self.assertEqual(self._trails(window)[-1], GUARD_KEY)
        # An add that Show leaves out has none
        window._on_canvas_clicked(HEALER)
        window._show_actions[MARK_ADD].trigger()
        self.assertNotIn(GUARD_KEY, self._trails(window))
        self.assertIn(BOSS_KEY, self._trails(window))

    def test_a_side_is_kept_at_every_length_and_while_playing(self):
        from gui import positions_trails as tr
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        window.set_trail(whose=tr.WHOSE_ENEMIES)
        for length in tr.TRAIL_LENGTHS[1:]:
            window.set_trail(length=length)
            self.assertIn(GUARD_KEY, self._trails(window))
            self.assertNotIn(HEALER, self._trails(window))
        window.play()
        window._draw(sync_table=False, describe=False)
        self.assertIn(GUARD_KEY, self._trails(window))
        self.assertNotIn(HEALER, self._trails(window))
        window.pause()
        window.set_trail(length=tr.TRAIL_OFF)
        self.assertEqual(self._trails(window), [])

    def test_an_unannounced_unit_is_of_neither_side_and_a_pet_a_friend(self):
        from gui import positions_canvas as pc
        from gui import positions_trails as tr
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        canvas, scene = window.canvas, window.scene()
        units = (*scene.units, _unit("9", pc.MARK_UNKNOWN, "", t=GUARD_WALKED),
                 _unit("8", pc.MARK_PET, "Pet", t=GUARD_WALKED))
        given = {}
        for whose in (tr.WHOSE_FRIENDLY, tr.WHOSE_ENEMIES):
            canvas.set_trails(window._trails, 10_000, whose, START)
            for selected in (HEALER, "8", "9"):
                canvas.set_scene(scene._replace(units=units, selected=selected))
                given[whose, selected] = {"8", "9"} & set(self._trails(window))
        self.assertEqual({k: v for k, v in given.items() if v}, {(tr.WHOSE_FRIENDLY, "8"): {"8"}})

    def test_a_bosss_trail_is_wider_than_an_adds(self):
        from gui import positions_canvas as pc
        from gui import positions_trails as tr
        window = self._window(t=GUARD_WALKED, unit=None)
        window.set_trail(whose=tr.WHOSE_ENEMIES)
        canvas = window.canvas
        units = {unit.key: unit for unit in canvas.trail_units()}
        self.assertEqual(canvas.trail_widest(units[BOSS_KEY]), pc.TRAIL_WIDEST_PX)
        self.assertEqual(canvas.trail_widest(units[GUARD_KEY]), pc.TRAIL_EVERY_WIDEST_PX)
        window.set_ticked(GUARD_KEY, True)
        self.assertEqual(canvas.trail_widest(units[GUARD_KEY]), pc.TRAIL_WIDEST_PX)

    def test_show_offers_the_sides_and_says_the_one_picked(self):
        from gui import positions_trails as tr
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        items = {a.text(): a for a in window.show_menu.actions()}
        items["Enemy trails only"].trigger()
        self.assertEqual(window.trail(), (tr.TRAIL_DEFAULT, tr.WHOSE_ENEMIES))
        self.assertFalse(items["Trail of the selected unit"].isChecked())
        for said in (window.show_button.toolTip(), window.show_button.accessibleDescription()):
            self.assertIn("enemies only, last 10 s", said)
        self.assertIn("Enemy trails only: every enemy's last 10 s.",
                      window.canvas.accessibleDescription())
        items["Friendly trails only"].trigger()
        self.assertEqual(window.trail(), (tr.TRAIL_DEFAULT, tr.WHOSE_FRIENDLY))
        self.assertIn("friendly only, last 10 s", window.show_button.toolTip())
        self.assertIn("Friendly trails only: every player's last 10 s, 3's strongest.",
                      window.canvas.accessibleDescription())

    def test_the_description_lists_whose_trails_and_never_a_players_name(self):
        from gui import positions_trails as tr
        window = self._window(t=GUARD_WALKED, unit=GUARD_KEY, hide=True)
        window.toggle_tick()
        window.set_ticked(DPS, True)                 # stood still: no line, not listed
        window._on_canvas_clicked(HEALER)
        words = window.canvas.accessibleDescription()
        self.assertIn("Trails: Reef Guard's and 3's last 10 s.", words)
        self.assertEqual(window.table.accessibleDescription(), words)
        window.set_trail(whose=tr.WHOSE_EVERY)
        self.assertIn("Trails: every player's last 10 s, 3's strongest, Reef Guard's in colour.",
                      window.canvas.accessibleDescription())
        window.set_trail(length=tr.TRAIL_OFF)
        self.assertIn("Named on the picture: 1 and Reef Guard.", window.canvas.accessibleDescription())
        for name in ("@dps", "@healer", "Dps Char"):
            self.assertNotIn(name, window.canvas.accessibleDescription())
        self.assertFalse(window.canvas.grab().isNull())

    def test_the_selected_unit_ticked_as_well_is_told_once(self):
        window = self._window(t=GUARD_WALKED, unit=GUARD_KEY)
        window.toggle_tick()
        window._on_canvas_clicked(HEALER)
        window.toggle_tick()
        self.assertIn(HEALER, window.ticked())
        self.assertIn("Trails: Reef Guard's and 3's last 10 s.", window.canvas.accessibleDescription())

    def test_a_ticked_player_with_no_number_is_in_the_description(self):
        """The stranger has no row in the fight table, so no number: drawn
        with a name and a trail, they are not passed over in words."""
        from gui import positions_canvas as pc
        from gui import positions_trails as tr
        window = self._window(t=AFTER, unit=HEALER)
        window.set_ticked("5", True)
        window.set_trail(length=tr.TRAIL_OFF)
        for t in range(START, AFTER + 1, 250):
            window._go_to(t)
            if next(unit.where for unit in window._scene.units if unit.key == "5") == pc.DRAWN:
                break
        else:
            self.fail("the stranger is never drawn")
        words = window.canvas.accessibleDescription()
        self.assertIn("Named on the picture: an unnumbered player.", words)
        self.assertNotIn("@stranger", words)

    def test_the_selected_unit_stood_still_the_ticked_ones_trail_is_told_first(self):
        window = self._window(t=GUARD_WALKED, unit=GUARD_KEY)
        window.toggle_tick()
        window._on_canvas_clicked(DPS)
        self.assertTrue(window.canvas.accessibleDescription().endswith(
            "Trail: Reef Guard's last 10 s. No trail: 1 has not moved in the last 10 s. Map: Arena."))

    def test_untick_everyone_here_leaves_the_ticks_of_other_fights(self):
        from gui.positions_window import CLEAR_TICKS
        window = self._window(t=AFTER, unit=HEALER)
        action = window.clear_ticks_action
        self.assertEqual((action.text(), action.isEnabled()), (CLEAR_TICKS, False))
        self.assertIs(window.show_menu.actions()[-1], action)
        window.set_ticks({"players": ["@elsewhere"], "enemies": ["Other Boss"]})
        self.assertFalse(action.isEnabled())         # none of them is in this fight
        told = self._told(window)
        window.set_ticked(HEALER, True)
        window.set_ticked(BOSS_KEY, True)
        self.assertTrue(action.isEnabled())
        action.trigger()
        self.assertEqual(window.ticked(), {})
        self.assertFalse(action.isEnabled())
        self.assertEqual(told[-1], {"players": ["@elsewhere"], "enemies": ["Other Boss"]})
        action.trigger()                             # nothing to untick: nothing told
        window.clear_ticks()
        self.assertEqual(len(told), 3)

    def test_the_ticks_given_are_drawn_and_not_told_back(self):
        window = self._window(t=GUARD_WALKED, unit=HEALER)
        told = self._told(window)
        window.set_ticks({"players": ["@dps", "@nobody"], "enemies": ["Reef Guard", "Test Boss"]})
        self.assertEqual(told, [])
        self.assertEqual(sorted(window.ticked()), sorted([DPS, GUARD_KEY, GUARD_NEXT_KEY, BOSS_KEY]))
        self.assertTrue(self._checked(window, DPS))
        self.assertTrue(self._checked(window, GUARD_KEY))
        self.assertTrue(window.clear_ticks_action.isEnabled())
        # A change tells all of them, the ones of other fights too
        window.set_ticked(DPS, False)
        self.assertEqual(told, [{"players": ["@nobody"], "enemies": ["Reef Guard", "Test Boss"]}])

    def test_before_the_fight_is_read_nothing_is_ticked_and_nothing_breaks(self):
        window = self._window(t=AFTER, unit=HEALER, load=False)
        window.set_ticks({"players": ["@healer"], "enemies": []})
        window.set_colorblind(True)
        window.toggle_tick()
        window.clear_ticks()
        window.set_ticked(HEALER, True)
        self.assertEqual(window.ticked(), {})
        self.assertFalse(window.clear_ticks_action.isEnabled())
        from fight_reread import RereadEvent
        window.reread_done(RereadEvent("loaded", self.entry.locator, self.states))
        self.assertEqual(list(window.ticked()), [HEALER])


# -------------------------------------------- an anonymous member (#308) --

ANON_A, ANON_B = "6", "7"


def lettered():
    """test_positions_window_gui's session with two anonymous members of
    the group, whom the engine names anon-a and anon-b, each with a state
    in the fight."""
    def anon(unit, session_id):
        return (f'1100,UNIT_ADDED,{unit},PLAYER,F,{session_id},0,F,117,7,"","",0,50,3000,0,'
                f'PLAYER_ALLY,T')
    return merged(session(), [
        anon(ANON_A, 60),
        anon(ANON_B, 61),
        effect(START + 600, state(ANON_A, x="0.4200", y="0.5200")),
        effect(START + 700, state(ANON_B, x="0.4400", y="0.5400")),
    ])


class TestALetteredMember(TicksTestCase):

    @classmethod
    def setUpClass(cls):
        global _app
        _app = _ensure_app()
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmp.name)
        cls.log, cls.path, cls.fights, cls.states = split_and_states(cls.root, lettered())
        cls.entry = cls.fights[0]

    def _names(self, window):
        return {unit.key: unit.name for unit in window.scene().units}

    def test_they_have_a_checkbox_and_the_tick_is_not_among_those_saved(self):
        window = self._window(t=START + 3000, unit=HEALER)
        names = self._names(window)
        self.assertEqual((names[ANON_A], names[ANON_B]), ("anon-a", "anon-b"))
        self.assertTrue(self.entry.session_stamp)
        for key in (ANON_A, ANON_B):
            self.assertTrue(window.model.tickable(window.model.row_of(key)), key)
        told = self._told(window)
        window.set_ticked(ANON_A, True)
        window.set_ticked(DPS, True)
        self.assertEqual(sorted(window.ticked()), sorted([ANON_A, DPS]))
        self.assertTrue(self._checked(window, ANON_A))
        self.assertFalse(self._checked(window, ANON_B))
        self.assertEqual(told, [{"players": [], "enemies": []},
                                {"players": ["@dps"], "enemies": []}])
        # Untick everyone here unticks them as well
        window.clear_ticks_action.trigger()
        self.assertEqual(window.ticked(), {})
        self.assertFalse(self._checked(window, ANON_A))

    def test_the_tick_is_the_logging_sessions(self):
        import copy

        from fight_reread import RereadEvent
        window = self._window(t=START + 3000, unit=HEALER)
        window.set_ticked(ANON_A, True)
        window.set_ticked(DPS, True)
        # The same fight of another logging session: its anon-a is someone
        # else, and the handle is who it was
        other = copy.copy(self.entry)
        other.session_stamp = "270101000000"
        window.open(other, START + 3000, HEALER, dark=False)
        window.reread_done(RereadEvent("loaded", other.locator, self.states))
        self.assertEqual(self._names(window)[ANON_A], "anon-a")
        self.assertEqual(list(window.ticked()), [DPS])
        self.assertFalse(self._checked(window, ANON_A))
        # Back in the session it was ticked in
        window.open(self.entry, START + 3000, HEALER, dark=False)
        window.reread_done(RereadEvent("loaded", self.entry.locator, self.states))
        self.assertEqual(sorted(window.ticked()), sorted([ANON_A, DPS]))

    def test_hide_names_leaves_the_lettered_name(self):
        from gui.positions_window import NAME_COL
        window = self._window(t=START + 3000, unit=HEALER, hide=True)
        row = window.model.row_of(ANON_A)
        self.assertEqual(window.model.data(window.model.index(row, NAME_COL)), "anon-a")


if __name__ == "__main__":
    unittest.main()
