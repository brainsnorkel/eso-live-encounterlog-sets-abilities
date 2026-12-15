#!/usr/bin/env python3
"""The fight's group in its roster (issue #499): each of the entry's
player_names says whether that player was at the fight and grouped with the
logging player, or was them, rows or not, so that the buff timeline hatches
a group buff against the group and not against the zone's other players.

The log's lines are made as test_anon_names makes them."""

import unittest

from tests.unit.test_anon_names import _anon, _companion, _fight, _hit, _run


class TestTheGroupInTheRoster(unittest.TestCase):

    def test_the_roster_marks_the_group_at_the_fight(self):
        # Unit 1 logs; 3 and 4 are grouped, and 4 has no PLAYER_INFO, so no
        # row; 5 is a stranger who hit the boss too; 80 is 1's companion
        analyzer = _run([_anon(3000, 3, 7), _anon(3001, 4, 8), _anon(3002, 5, 20, grouped="F"),
                         _companion(3003, 80, 1)]
                        + _fight(10000, (1, 3), body=[_hit(10500, 4), _hit(10600, 5)]))
        fight = analyzer.fight_history.fights[-1]
        self.assertEqual({p["unit_id"] for p in fight.players if not p.get("companion")}, {"1", "3"})
        group = {p["name"]: p["group"] for p in fight.player_names}
        self.assertEqual(group, {"@brainsnorkel": True, "anon-a": True, "anon-b": True, "anon": False})

    def test_the_strip_counts_the_group_alone(self):
        from gui.timeline_strip import players_in_fight
        # Two lettered members and an unnamed stranger: the group is the
        # three, the stranger's 'anon' is none of their names
        analyzer = _run([_anon(3000, 3, 7), _anon(3001, 4, 8), _anon(3002, 5, 20, grouped="F")]
                        + _fight(10000, (1, 3, 4), body=[_hit(10600, 5)]))
        fight = analyzer.fight_history.fights[-1]
        self.assertEqual(players_in_fight(fight.player_names), {"@brainsnorkel", "anon-a", "anon-b"})
        # One unnamed member, so no letters, and a stranger anon as well: a
        # buff on the stranger would read as on the member, so not known
        analyzer = _run([_anon(3000, 3, 7), _anon(3001, 5, 20, grouped="F")]
                        + _fight(10000, (1, 3), body=[_hit(10600, 5)]))
        self.assertIsNone(players_in_fight(analyzer.fight_history.fights[-1].player_names))


if __name__ == "__main__":
    unittest.main()
