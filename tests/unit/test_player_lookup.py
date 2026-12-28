#!/usr/bin/env python3
"""Whose unit an id is, asked about once a line (issue #521).

The answer comes from two dicts (CombatEncounter.player_of), so a line costs
the same in a group of 12 and among hundreds. The lookup this replaced went
through the fight's players one by one.
"""

import unittest

from engine_events import RecordingListener
from esolog_tail import CombatEncounter, ESOLogAnalyzer, FightHistory

ABILITY = 12345
PET = 80


class CountedPlayers(dict):
    """The fight's players, counting each time they are gone through."""

    walks = 0

    def _walk(self, view):
        self.walks += 1
        return view

    def __iter__(self):
        return self._walk(super().__iter__())

    def keys(self):
        return self._walk(super().keys())

    def values(self):
        return self._walk(super().values())

    def items(self):
        return self._walk(super().items())


def _state(unit_id):
    return f"{unit_id},20000/20000,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"


def _boss(health):
    return f"70,{health}/10000000,0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"


def _event(ts, result, source, target, value=1000):
    return f"{ts},COMBAT_EVENT,{result},PHYSICAL,1,{value},0,900,{ABILITY},{source},{target}"


def _hit(ts, unit_id, damage):
    return _event(ts, "DAMAGE", _state(unit_id), _boss(9000000), damage)


def _effect(ts, unit_id, target):
    return f"{ts},EFFECT_CHANGED,GAINED,1,900,{ABILITY},{_state(unit_id)},{target}"


# Two players, a boss, and the second player's pet
START = [
    '5,BEGIN_LOG,1759600000000,15,"NA Megaserver","en","eso.live.12.1"',
    '1000,ZONE_CHANGED,1344,"Dreadsail Reef",VETERAN',
    '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Coworker","@brainsnorkel",1001,50,3225,0,PLAYER_ALLY,T',
    '2000,UNIT_ADDED,2,PLAYER,F,2,0,F,6,1,"Templar Friend","@templar",1002,50,2547,0,PLAYER_ALLY,T',
    '2500,UNIT_ADDED,70,MONSTER,F,0,10000000,T,0,0,"Tideborn Taleria","",0,50,160,0,HOSTILE,F',
    f'2600,ABILITY_INFO,{ABILITY},"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
    f'2700,UNIT_ADDED,{PET},MONSTER,F,0,9000,F,0,0,"Skeletal Archer","",0,50,160,2,NPC_ALLY,F',
    "10000,BEGIN_COMBAT",
    *(f"10001,PLAYER_INFO,{unit_id},[45549],[1],[],[{ABILITY}],[{ABILITY}]" for unit_id in (1, 2)),
]
# What a fight is made of, by who does it to whom; 71 is a unit no line has
# added
LINES = {
    "a player hits the boss": _hit(11000, 2, 5000),
    "a pet hits the boss": _hit(11100, PET, 700),
    "the boss hits a player": _event(11200, "DAMAGE", _boss(8000000), _state(2)),
    "a unit nobody knows hits the boss": _hit(11300, 71, 10),
    "the boss hits a unit nobody knows": _event(11400, "DAMAGE", _boss(8000000), _state(71)),
    "a player heals another": _event(11500, "HOT_TICK", _state(1), _state(2)),
    "a pet heals a player": _event(11600, "HOT_TICK", _state(PET), _state(2)),
    "a player is given a resource": _event(11700, "POWER_ENERGIZE", _state(2), "*"),
    "a player casts": f"11800,BEGIN_CAST,0,F,901,{ABILITY},{_state(2)},{_boss(8000000)}",
    "the boss casts": f"11900,BEGIN_CAST,1000,F,902,{ABILITY},{_boss(8000000)},{_state(2)}",
    "a cast ends": f"12000,END_CAST,COMPLETED,901,{ABILITY}",
    "an effect on a player": _effect(12100, 1, _state(2)),
    "an effect on the boss": _effect(12200, 2, _boss(8000000)),
    "a player's health": "12300,HEALTH_REGEN,300," + _state(2),
    "the boss dies": _event(12400, "DIED", _state(2), _boss(0)),
    "a player dies": _event(12500, "DIED", _boss(0), _state(2).replace("20000/", "0/", 1)),
}


def _analyzer():
    analyzer = ESOLogAnalyzer()
    analyzer.fight_history = FightHistory()
    analyzer.add_listener(RecordingListener())
    return analyzer


def _read(analyzer, line):
    analyzer.process_log_entry(analyzer.log_parser.parse_line(line))


class TestNoLineGoesThroughThePlayers(unittest.TestCase):

    def test_no_line_of_a_fight_goes_through_the_players(self):
        analyzer = _analyzer()
        for line in START:
            _read(analyzer, line)
        players = analyzer.current_encounter.players = CountedPlayers(analyzer.current_encounter.players)
        # The first lines of a fight settle who opened it and that it met an
        # enemy, so each is read twice, the second time as one among many
        for line in LINES.values():
            _read(analyzer, line)
        for what, line in LINES.items():
            with self.subTest(what):
                players.walks = 0
                _read(analyzer, line)
                self.assertEqual(players.walks, 0)
        self.assertIs(analyzer.current_encounter.players, players)

    def test_the_lines_reach_the_lookup(self):
        """The fight above shows nothing if its lines are read by no one."""
        analyzer = _analyzer()
        for line in [*START, *LINES.values(), "30000,END_COMBAT"]:
            _read(analyzer, line)
        rows = {row["name"]: row for row in analyzer.fight_history.fights[0].players}
        self.assertEqual(rows["@templar"]["damage"]["total"], 5700)  # the pet's 700 too
        self.assertEqual(rows["@brainsnorkel"]["damage"]["total"], 0)


class TestWhoseUnitItIs(unittest.TestCase):

    def setUp(self):
        self.encounter = CombatEncounter()
        self.encounter.add_player("1", "Coworker", "@brainsnorkel")
        self.encounter.add_player("2", "Templar Friend", "@templar")
        self.first, self.second = self.encounter.players.values()

    def test_a_players_own_unit(self):
        self.assertIs(self.encounter.player_of("2"), self.second)
        self.assertIsNone(self.encounter.player_of("3"))

    def test_the_unit_they_came_back_on_beside_their_own(self):
        self.encounter.alias_player(self.second, "5", 1000)
        self.assertIs(self.encounter.player_of("5"), self.second)
        self.assertIs(self.encounter.player_of("2"), self.second)

    def test_a_unit_id_handed_to_a_monster_is_no_players(self):
        self.encounter.alias_player(self.second, "5", 1000)
        self.encounter.release_player_id("5", 2000)
        self.assertIsNone(self.encounter.player_of("5"))
        self.assertIs(self.encounter.player_of("2"), self.second)
        self.encounter.release_player_id("2", 3000)
        self.assertIsNone(self.encounter.player_of("2"))

    def test_a_unit_id_given_to_another_player_is_theirs(self):
        # In no log yet: the one who has it now, not the one who had it
        self.encounter.alias_player(self.second, "5", 1000)
        self.encounter.player_left("5", 2000)
        self.encounter.add_player("5", "Third", "@third")
        self.encounter.add_damage_to_player("5", 700)
        self.assertEqual(self.encounter.player_damage, {"5": 700})


if __name__ == "__main__":
    unittest.main()
