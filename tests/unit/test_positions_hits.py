"""gui.positions_hits without Qt (#446): which row a key reads, how the
sources are named and how the healers are counted. The window's own tests
(test_positions_window_gui.TestWhatHitThem) read a real fight."""

import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from fight_locator import ENEMY, PLAYER, FightUnit
from gui.positions_hits import FightHits, totals_of

START = 1_000


def unit(kind, key, name):
    return FightUnit((key,), kind, key, "", name, "", "", None, None)


class FakeHits:
    """Hits with events by row; none to index for the hps."""

    def __init__(self, by_row):
        self.by_row = by_row
        self.asked = []

    def __len__(self):
        return 0

    def events(self, row, from_ms, to_ms):
        self.asked.append(row)
        return [event for event in self.by_row.get(row, ()) if from_ms <= event[0] <= to_ms]


class FakeStates:
    """A fight's states: *units* in the locator, and *names* (unit id ->
    [(from ms, name)], the later the newer) as the unit table has them."""

    def __init__(self, units, hits, names):
        self.locator = SimpleNamespace(start_ms=START, units=units)
        self.hits = hits
        self.names = names

    def track_of(self, unit_id, t_ms=None):
        held = [(since, name) for since, name in self.names.get(str(unit_id), ())
                if t_ms is None or since <= t_ms]
        if not held:
            return None
        return SimpleNamespace(unit=SimpleNamespace(name=max(held)[1]))


def event(t, result, hit, source, overflow="0", ability="100"):
    return (t, result, str(hit), overflow, "1", ability, source, "50/100", "GENERIC", False)


class TestFightHits(unittest.TestCase):

    def test_healers_are_told_apart_by_unit_id(self):
        """Two healers who both read 'anon' are two; a pure overheal is
        no healing, and its healer none."""
        hits = FakeHits({0: [event(START + 100, "HEAL", 1000, "11"),
                             event(START + 200, "HEAL", 2000, "12"),
                             event(START + 300, "HEAL", 0, "13", overflow="500")]})
        names = {"11": [(0, "anon")], "12": [(0, "anon")], "13": [(0, "Third")]}
        fight = FightHits(FakeStates([unit(PLAYER, "1", "Tank")], hits, names))
        totals = totals_of(fight.window("1", START + 1000))
        self.assertEqual(totals.healed, 3000)
        self.assertEqual(totals.healers, 2)
        self.assertEqual(totals.overheal, 500)

    def test_a_players_key_reads_their_row(self):
        """An add whose unit id is a player's record id comes after them
        in the table: the key still reads the player's row, the add's
        before it or after it."""
        for units, row in (([unit(ENEMY, "7", "Add"), unit(PLAYER, "7", "Tank")], 1),
                           ([unit(PLAYER, "7", "Tank"), unit(ENEMY, "7", "Add")], 0)):
            hits = FakeHits({row: [event(START + 100, "DAMAGE", 4000, "20")]})
            fight = FightHits(FakeStates(units, hits, {"20": [(0, "Boss")]}))
            totals = totals_of(fight.window("7", START + 1000))
            self.assertEqual(hits.asked, [row])
            self.assertEqual(totals.taken, 4000)

    def test_a_source_is_named_as_it_was_at_the_window_end(self):
        """The game hands unit id 30 on to a later add: hits before then
        are the first add's, as the death recap had them."""
        hits = FakeHits({0: [event(START + 100, "DAMAGE", 4000, "30"),
                             event(START + 20_100, "DAMAGE", 1000, "30")]})
        names = {"30": [(0, "First Add"), (START + 10_000, "Later Add")]}
        fight = FightHits(FakeStates([unit(PLAYER, "1", "Tank")], hits, names))
        self.assertEqual([row["source"] for row in fight.window("1", START + 1000).rows],
                         ["First Add"])
        self.assertEqual([row["source"] for row in fight.window("1", START + 21_000).rows],
                         ["Later Add"])
        # An id the table has no row for at the time: its last unit; none: ''
        self.assertEqual(fight.unit_name("30", -1), "Later Add")
        self.assertEqual(fight.unit_name("99", START), "")
        self.assertEqual(fight.unit_name("0", START), "")


if __name__ == "__main__":
    unittest.main()
