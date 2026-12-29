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


def _pet(ts, owner=2):
    return (f'{ts},UNIT_ADDED,{PET},MONSTER,F,0,9000,F,0,0,"Skeletal Archer","",0,50,160,{owner},'
            'NPC_ALLY,F')


SECOND = '{ts},UNIT_ADDED,{unit_id},PLAYER,F,2,0,F,6,1,"Templar Friend","@templar",1002,50,2547,0,PLAYER_ALLY,T'
# Two players, a boss, and the second player's pet
START = [
    '5,BEGIN_LOG,1759600000000,15,"NA Megaserver","en","eso.live.12.1"',
    '1000,ZONE_CHANGED,1344,"Dreadsail Reef",VETERAN',
    '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Coworker","@brainsnorkel",1001,50,3225,0,PLAYER_ALLY,T',
    SECOND.format(ts=2000, unit_id=2),
    '2500,UNIT_ADDED,70,MONSTER,F,0,10000000,T,0,0,"Tideborn Taleria","",0,50,160,0,HOSTILE,F',
    f'2600,ABILITY_INFO,{ABILITY},"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
    _pet(2700),
    "10000,BEGIN_COMBAT",
    *(f"10001,PLAYER_INFO,{unit_id},[45549],[1],[],[{ABILITY}],[{ABILITY}]" for unit_id in (1, 2)),
]


def _lines(second=2):
    """What a fight is made of, by who does it to whom: 1 and *second* are
    the players' units, 71 is a unit no line has added."""
    them = _state(second)
    return {
        "a player hits the boss": _hit(11000, second, 5000),
        "a pet hits the boss": _hit(11100, PET, 700),
        "the boss hits a player": _event(11200, "DAMAGE", _boss(8000000), them),
        "a unit nobody knows hits the boss": _hit(11300, 71, 10),
        "the boss hits a unit nobody knows": _event(11400, "DAMAGE", _boss(8000000), _state(71)),
        "a player heals another": _event(11500, "HOT_TICK", _state(1), them),
        "another heals them": _event(11550, "HOT_TICK", them, _state(1)),
        "a pet heals a player": _event(11600, "HOT_TICK", _state(PET), _state(1)),
        "a player is given a resource": _event(11700, "POWER_ENERGIZE", them, "*"),
        "a player casts": f"11800,BEGIN_CAST,0,F,901,{ABILITY},{them},{_boss(8000000)}",
        "the boss casts": f"11900,BEGIN_CAST,1000,F,902,{ABILITY},{_boss(8000000)},{them}",
        "a cast ends": f"12000,END_CAST,COMPLETED,901,{ABILITY}",
        "an effect on a player": _effect(12100, 1, them),
        "an effect on the boss": _effect(12200, second, _boss(8000000)),
        "an effect on a pet": _effect(12250, 1, _state(PET)),
        "a player's health": "12300,HEALTH_REGEN,300," + them,
        "a pet is summoned": _pet(12350, second),
        "a player dies": _event(12400, "DIED", _boss(8000000), them.replace("20000/", "0/", 1)),
        "the boss dies": _event(12500, "DIED", _state(1), _boss(0)),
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
        for line in _lines().values():
            _read(analyzer, line)
        for what, line in _lines().items():
            with self.subTest(what):
                players.walks = 0
                _read(analyzer, line)
                self.assertEqual(players.walks, 0)
        self.assertIs(analyzer.current_encounter.players, players)

    def test_the_lines_reach_the_lookup(self):
        """The fight above shows nothing if its lines are read by no one."""
        analyzer = _analyzer()
        for line in [*START, *_lines().values(), "30000,END_COMBAT"]:
            _read(analyzer, line)
        rows = {row["name"]: row for row in analyzer.fight_history.fights[0].players}
        self.assertEqual(rows["@templar"]["damage"]["total"], 5700)  # the pet's 700 too
        self.assertEqual(rows["@brainsnorkel"]["damage"]["total"], 0)


def _told(analyzer):
    """What the lines so far have told of the fight's players."""
    enc = analyzer.current_encounter
    return {
        "damage": dict(enc.player_damage), "healing": dict(enc.player_healing),
        "taken": sorted(enc.taken), "abilities": {key: set(used) for key, used in enc.abilities_used.items()},
        "pools": {key: (player.max_health, player.max_magicka, player.max_stamina)
                  for key, player in enc.players.items()},
        "deaths": analyzer.fight_deaths, "enemies hit": dict(analyzer._enemy_last_hit),
        "pets": dict(enc.pet_ownership),
    }


class TestBackOnANewUnitId(unittest.TestCase):

    def test_every_line_counts_for_them_as_before(self):
        stayed, returned = _analyzer(), _analyzer()
        for line in START:
            _read(stayed, line)
            _read(returned, line)
        _read(returned, "10500,UNIT_REMOVED,2")
        _read(returned, SECOND.format(ts=10900, unit_id=5))
        there, back = _lines(2), _lines(5)
        for what in there:
            with self.subTest(what):
                before = _told(stayed)
                _read(stayed, there[what])
                _read(returned, back[what])
                self.assertEqual(_told(returned), _told(stayed))
                if what in ("a player hits the boss", "another heals them", "a player casts", "a player dies"):
                    self.assertNotEqual(_told(stayed), before)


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
        self.assertTrue(self.encounter.is_friendly_unit("5"))

    def test_a_unit_id_handed_to_a_monster_is_no_players(self):
        self.encounter.alias_player(self.second, "5", 1000)
        self.encounter.release_player_id("5", 2000)
        self.assertIsNone(self.encounter.player_of("5"))
        self.assertIs(self.encounter.player_of("2"), self.second)
        self.encounter.release_player_id("2", 3000)
        self.assertIsNone(self.encounter.player_of("2"))

    # No log has given one player's unit id to another yet. It is then the
    # player's who got it last, whatever the order of the list

    def test_a_newcomer_on_the_id_a_player_had_come_back_on(self):
        self.encounter.alias_player(self.second, "5", 1000)
        self.encounter.player_left("5", 2000)
        self.encounter.add_player("5", "Third", "@third")
        self.encounter.add_damage_to_player("5", 700)
        self.assertEqual(self.encounter.player_damage, {"5": 700})

    def test_a_player_back_on_the_id_another_left(self):
        for back, gone in ((self.first, self.second), (self.second, self.first)):
            with self.subTest(back=back.name):
                self.setUp()
                back, gone = (self.encounter.players[each.unit_id] for each in (back, gone))
                self.encounter.track_pet_ownership("80", gone.unit_id)
                self.encounter.player_left(gone.unit_id, 1000)
                self.encounter.player_left(back.unit_id, 1000)
                self.encounter.alias_player(back, gone.unit_id, 2000)
                self.assertIs(self.encounter.player_of(gone.unit_id), back)
                self.assertEqual((back.left_at, gone.left_at), (None, 1000))
                # The pet is still the one's who left
                self.encounter.add_damage_to_player("80", 700)
                self.assertEqual(self.encounter.player_damage, {gone.unit_id: 700})

    def test_a_player_who_came_back_is_there_whoever_gets_their_first_id(self):
        def a_monster():
            self.encounter.release_player_id("2", 3000)

        def another_player():
            self.encounter.player_left("1", 2000)
            self.encounter.alias_player(self.first, "2", 3000)

        for gets_it in (a_monster, another_player):
            with self.subTest(gets_it.__name__):
                self.setUp()
                self.encounter.player_left("2", 500)
                self.encounter.alias_player(self.second, "5", 1000)
                gets_it()
                self.assertIsNone(self.second.left_at)
                self.encounter.start_fight_roster()
                self.assertIs(self.encounter.players["5"], self.second)
                self.assertIs(self.encounter.player_of("5"), self.second)

    def test_a_player_back_on_their_first_id_after_another_had_it(self):
        self.encounter.player_left("2", 500)
        self.encounter.player_left("1", 500)
        self.encounter.alias_player(self.first, "2", 1000)
        self.encounter.player_left("2", 2000)
        self.encounter.alias_player(self.second, "2", 3000)
        self.assertIs(self.encounter.player_of("2"), self.second)
        self.assertIsNone(self.second.left_at)
        self.assertEqual(self.first.left_at, 2000)

    def test_a_newcomer_on_the_first_id_of_a_player_who_came_back(self):
        # Their record gives way to the newcomer's, who never had unit 5
        self.encounter.alias_player(self.second, "5", 1000)
        self.encounter.add_player("2", "Third", "@third")
        self.assertEqual(self.encounter.player_of("2").name, "Third")
        self.assertIsNone(self.encounter.player_of("5"))

    def test_a_pet_of_a_player_whose_first_id_went_to_a_monster(self):
        self.encounter.alias_player(self.second, "5", 1000)
        self.encounter.release_player_id("2", 2000)
        self.encounter.track_pet_ownership("80", "5")
        self.assertTrue(self.encounter.is_friendly_unit("80"))
        self.encounter.add_damage_to_player("80", 700)
        self.encounter.add_healing_to_player("80", "1", 300)
        self.assertEqual(self.encounter.player_damage, {"2": 700})
        self.assertEqual(self.encounter.player_healing, {"2": 300})

    def test_a_hit_is_a_pets_only_when_its_unit_is(self):
        self.encounter.alias_player(self.second, "5", 1000)
        self.encounter.track_pet_ownership("80", "5")
        players = self.encounter.players = CountedPlayers(self.encounter.players)
        casts = _analyzer().cast_index
        for unit_id, a_pets in (("2", False), ("5", False), ("80", True)):
            with self.subTest(unit_id=unit_id):
                hit = self.encounter.add_damage_to_player(unit_id, 100)[1]
                # And one from before the fight's line (waiting_hits)
                waiting = self.encounter.read_hit(unit_id, "900", str(ABILITY), casts)[1]
                self.assertEqual(hit, (self.second, None, a_pets))
                self.assertEqual(waiting, hit)
        self.assertEqual(players.walks, 0)


if __name__ == "__main__":
    unittest.main()
