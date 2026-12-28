#!/usr/bin/env python3
"""Damage and healing by a player's pet count as that player's.

The log names a summoned unit's owner (ownerUnitId) in UNIT_ADDED and in
UNIT_CHANGED. The engine used to ignore the field and credit pet damage to
nobody. The lines here have the shape of Chris's trial logs: a pet is a
MONSTER with reaction NPC_ALLY, loses its owner when it expires, and the
game hands its unit id out again later.
"""

import unittest

from engine_events import RecordingListener
from esolog_tail import COMBAT_RESUME_MS, ESOLogAnalyzer, FightHistory

EPOCH = 1759600000000
BOSS_HEALTH = 1000000
PET_HEALTH = 45478
ABILITY = 12345


def _player(unit_id, health=20000):
    return (f"{unit_id},{health}/20000,26657/26657,13021/13021,"
            f"500/500,1000/1000,0,0.2,0.5,5.5")


def _boss(health, unit_id=70):
    return f"{unit_id},{health}/{BOSS_HEALTH},0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"


def _pet(unit_id):
    return f"{unit_id},{PET_HEALTH}/{PET_HEALTH},0/0,0/0,0/0,0/0,0,0.3,0.4,1.0"


def _unit_added(ts, unit_id, name, owner, reaction='NPC_ALLY'):
    return (f'{ts},UNIT_ADDED,{unit_id},MONSTER,F,0,{PET_HEALTH},F,0,0,"{name}","",'
            f'0,50,160,{owner},{reaction},F')


def _unit_changed(ts, unit_id, name, owner, reaction='NPC_ALLY'):
    return f'{ts},UNIT_CHANGED,{unit_id},0,0,"{name}","",0,50,160,{owner},{reaction},F'


def _event(ts, result, value, source, target):
    return (f"{ts},COMBAT_EVENT,{result},PHYSICAL,1,{value},0,900,{ABILITY},"
            f"{source},{target}")


def _hit(ts, source, damage, boss_health_after):
    return _event(ts, 'DAMAGE', damage, source, _boss(boss_health_after))


BASE = [
    f'5,BEGIN_LOG,{EPOCH},15,"NA Megaserver","en","eso.live.12.1"',
    '1000,ZONE_CHANGED,1344,"Dreadsail Reef",VETERAN',
    '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Coworker","@brainsnorkel",1001,50,3225,0,PLAYER_ALLY,T',
    '2000,UNIT_ADDED,2,PLAYER,F,2,0,F,6,1,"Templar Friend","@templar",1002,50,2547,0,PLAYER_ALLY,T',
    '2000,UNIT_ADDED,3,PLAYER,F,3,0,F,2,7,"Third Wheel","@third",1003,50,1800,0,PLAYER_ALLY,T',
    f'2500,UNIT_ADDED,70,MONSTER,F,0,{BOSS_HEALTH},T,0,0,"Tideborn Taleria","",0,50,160,0,HOSTILE,F',
    f'2600,ABILITY_INFO,{ABILITY},"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
]
# Player 1's Blighted Blastbones, summoned before the pull
PET = _unit_added(3000, 90, 'Blighted Blastbones', 1)

# A twenty-second fight: player 2 hits once, the pet hits once. Each dps
# figure divides by the span of its own hits, a second at least (see
# damage_stats), so a lone hit reads as its value per second
FIGHT_START = [
    '10000,BEGIN_COMBAT',
    *[f'10001,PLAYER_INFO,{unit},[45549],[1],[],[12345],[12345]' for unit in (1, 2, 3)],
]
PLAYER_HIT = _hit(11000, _player(2), 300000, 700000)
PET_HIT = _hit(12000, _pet(90), 100000, 600000)
FIGHT_END = ['30000,END_COMBAT']


def _run(lines):
    analyzer = ESOLogAnalyzer()
    analyzer.fight_history = FightHistory()
    analyzer.add_listener(RecordingListener())
    for line in BASE + lines:
        entry = analyzer.log_parser.parse_line(line)
        if entry is not None:
            analyzer.process_log_entry(entry)
    return analyzer


def _dps(fight):
    return {p['unit_id']: p['dps'] for p in fight.players}


class TestPetDamage(unittest.TestCase):

    def test_a_pets_damage_counts_as_its_owners(self):
        analyzer = _run([PET] + FIGHT_START + [PLAYER_HIT, PET_HIT] + FIGHT_END)
        fight = analyzer.fight_history.fights[0]
        self.assertEqual(_dps(fight), {'1': 100000.0, '2': 300000.0, '3': 0.0})
        self.assertEqual(fight.group_dps, 400000.0)  # both hits, a second apart

    def test_a_pet_summoned_during_the_fight(self):
        analyzer = _run(FIGHT_START + [
            PLAYER_HIT,
            _unit_added(11500, 90, 'Blighted Blastbones', 1),
            PET_HIT,
        ] + FIGHT_END)
        self.assertEqual(_dps(analyzer.fight_history.fights[0]), {'1': 100000.0, '2': 300000.0, '3': 0.0})

    def test_the_pets_hit_can_open_the_fight(self):
        analyzer = _run([PET] + FIGHT_START + [PET_HIT, PLAYER_HIT] + FIGHT_END)
        opener = analyzer.fight_history.fights[0].opener
        # Credited to its owner, and named with the pet (fight_opener)
        self.assertEqual((opener['unit_id'], opener['via'], opener['owner_id']), ('1', 'pet', '1'))
        self.assertEqual((opener['name'], opener['pet']), ('@brainsnorkel', 'Blighted Blastbones'))

    def test_a_pet_from_before_the_pull_is_still_the_players_in_the_next_fight(self):
        later = 30000 + COMBAT_RESUME_MS + 60000
        analyzer = _run([PET] + FIGHT_START + [PLAYER_HIT] + FIGHT_END + [
            f'{later},BEGIN_COMBAT',
            *[f'{later + 1},PLAYER_INFO,{unit},[45549],[1],[],[12345],[12345]' for unit in (1, 2, 3)],
            _hit(later + 2000, _pet(90), 100000, 600000),
            _hit(later + 3000, _player(2), 100000, 500000),
            f'{later + 20000},END_COMBAT',
        ])
        first, second = analyzer.fight_history.fights
        self.assertEqual(_dps(first), {'1': 0.0, '2': 300000.0, '3': 0.0})
        self.assertEqual(_dps(second), {'1': 100000.0, '2': 100000.0, '3': 0.0})

    def test_a_bosss_summons_are_nobodys_pet(self):
        analyzer = _run([
            _unit_added(3000, 91, 'Storm Atronach', 70, reaction='HOSTILE'),
        ] + FIGHT_START + [PLAYER_HIT] + FIGHT_END)
        self.assertEqual(analyzer.current_encounter.pet_ownership, {})

    def test_an_expired_pet_loses_its_owner(self):
        analyzer = _run([PET] + FIGHT_START + [
            PET_HIT,
            _unit_changed(13000, 90, 'Blighted Blastbones', 0, reaction='HOSTILE'),
        ] + FIGHT_END)
        self.assertEqual(analyzer.current_encounter.pet_ownership, {})
        # The hit it landed while it had an owner stays with player 1
        self.assertEqual(_dps(analyzer.fight_history.fights[0])['1'], 100000.0)

    def test_a_unit_id_handed_out_again_is_not_the_pet(self):
        analyzer = _run([PET] + FIGHT_START + [
            PET_HIT,
            '13000,UNIT_REMOVED,90',
            _unit_added(14000, 90, 'Dreadsail Deckhand', 0, reaction='HOSTILE'),
        ] + FIGHT_END)
        self.assertEqual(analyzer.current_encounter.pet_ownership, {})

    def test_a_pet_removed_without_a_change_line_is_forgotten(self):
        analyzer = _run([PET] + FIGHT_START + ['13000,UNIT_REMOVED,90'] + FIGHT_END)
        self.assertEqual(analyzer.current_encounter.pet_ownership, {})

    def test_a_pets_healing_of_another_player_counts_as_its_owners(self):
        analyzer = _run([
            _unit_added(3000, 92, 'Glyphic of the Tides', 1),
        ] + FIGHT_START + [
            PLAYER_HIT,
            _event(12000, 'HEAL', 5000, _pet(92), _player(2)),
            # Healing its own owner is a self-heal, as for players
            _event(13000, 'HEAL', 5000, _pet(92), _player(1)),
        ] + FIGHT_END)
        self.assertEqual(analyzer.current_encounter.player_healing, {'1': 5000})


# A Resonating Glyphic as the log writes it (issue #535): added as its
# caster's NPC_ALLY, HOSTILE 58 ms later with the same owner, 150,000 health
GLYPHIC = [
    _unit_added(10500, 95, 'Resonating Glyphic', 1),
    _unit_changed(10558, 95, 'Resonating Glyphic', 1, reaction='HOSTILE'),
]


def _unit(unit_id, health, max_health):
    return f"{unit_id},{health}/{max_health},0/0,0/0,0/0,0/0,0,0.3,0.4,1.0"


# Players 2 and 3 hit it, as area damage does: 105,000 between them
GLYPHIC_HITS = [
    _event(11200, 'DAMAGE', 60000, _player(2), _unit(95, 90000, 150000)),
    _event(11400, 'DAMAGE', 45000, _player(3), _unit(95, 45000, 150000)),
]


# The same, before the fight's line: player 2's cast strikes the Glyphic half
# a second before BEGIN_COMBAT
GLYPHIC_BEFORE_THE_LINE = [
    _unit_added(8000, 95, 'Resonating Glyphic', 1),
    _unit_changed(8058, 95, 'Resonating Glyphic', 1, reaction='HOSTILE'),
    _event(9500, 'DAMAGE', 60000, _player(2), _unit(95, 90000, 150000)),
]


class TestAPlayersOwnHostileUnitIsNoEnemy(unittest.TestCase):
    """A unit a player owned is never an enemy of the group, hostile or not
    (CombatEncounter.group_enemy)."""

    def _fight(self):
        analyzer = _run(FIGHT_START + GLYPHIC + [PLAYER_HIT] + GLYPHIC_HITS + FIGHT_END)
        return analyzer, analyzer.fight_history.fights[0]

    def test_hits_on_it_are_nobodys_damage(self):
        _, fight = self._fight()
        self.assertEqual({p['unit_id']: p['damage']['total'] for p in fight.players},
                         {'1': 0, '2': 300000, '3': 0})
        self.assertEqual(fight.group_dps, 300000.0)  # the one hit on the boss

    def test_it_is_in_nobodys_targets(self):
        _, fight = self._fight()
        self.assertEqual({p['unit_id']: [row['name'] for row in p['damage']['targets']]
                          for p in fight.players},
                         {'1': [], '2': ['Tideborn Taleria'], '3': []})

    def test_it_is_not_one_of_the_fights_enemies(self):
        analyzer, _ = self._fight()
        units = analyzer.current_encounter.fight_units()
        self.assertEqual({unit: kind for unit, (kind, _, _) in units.items()
                          if kind in ('boss', 'enemy')}, {'70': 'boss'})

    def test_a_cast_that_strikes_it_and_an_enemy_is_still_an_area_cast(self):
        # Player 2's cast struck the boss and the Glyphic: two units, so the
        # hit on the boss is area damage (damage_kinds), though the hit on
        # the Glyphic is not counted
        _, fight = self._fight()
        kinds = next(p['damage']['kinds'] for p in fight.players if p['unit_id'] == '2')
        self.assertEqual((kinds['area'], kinds['single']), (300000, 0))

    def test_a_cast_that_strikes_it_before_the_line_is_still_an_area_cast(self):
        # The fight's line empties the cast index, and the hits that waited
        # for the line put their casts back (waiting_hits). A hit on the
        # Glyphic does not wait, as it counts for nobody, yet its cast is put
        # back too: the same cast's hit on the boss, after the line, is area
        analyzer = _run(GLYPHIC_BEFORE_THE_LINE + FIGHT_START + [PLAYER_HIT] + FIGHT_END)
        fight = analyzer.fight_history.fights[0]
        kinds = next(p['damage']['kinds'] for p in fight.players if p['unit_id'] == '2')
        self.assertEqual((kinds['area'], kinds['single']), (300000, 0))
        self.assertEqual(fight.group_dps, 300000.0)  # and still nobody's damage

    def test_its_cast_from_longer_ago_than_a_line_takes_hits_from_is_forgotten(self):
        # The Glyphic is hit 16.5 s before the line: a line takes the hits
        # of its last ten seconds, and puts back no older cast
        analyzer = _run([
            _unit_added(3000, 95, 'Resonating Glyphic', 1),
            _unit_changed(3058, 95, 'Resonating Glyphic', 1, reaction='HOSTILE'),
            _event(3500, 'DAMAGE', 60000, _player(2), _unit(95, 90000, 150000)),
            '20000,BEGIN_COMBAT',
            *[f'20001,PLAYER_INFO,{unit},[45549],[1],[],[12345],[12345]' for unit in (1, 2, 3)],
            _hit(21000, _player(2), 300000, 700000),
            '40000,END_COMBAT',
        ])
        fight = analyzer.fight_history.fights[0]
        kinds = next(p['damage']['kinds'] for p in fight.players if p['unit_id'] == '2')
        self.assertEqual((kinds['area'], kinds['single']), (0, 300000))

    def test_the_hits_left_out_are_kept_for_the_damage_window(self):
        # What each player's hits on it came to, so that the Damage done tab
        # can say they are not counted
        _, fight = self._fight()
        self.assertEqual({p['unit_id']: p['damage'].get('left_out') for p in fight.players},
                         {'1': None,
                          '2': [{'name': 'Resonating Glyphic', 'damage': 60000, 'hits': 1}],
                          '3': [{'name': 'Resonating Glyphic', 'damage': 45000, 'hits': 1}]})

    def test_a_pets_hit_on_it_is_left_out_on_its_owners_row(self):
        # Player 1's pet hits the Glyphic, and a shield on it absorbs a
        # second hit: damage, and no hit, as in the tab's tables
        analyzer = _run([PET] + FIGHT_START + GLYPHIC + [
            PLAYER_HIT,
            _event(11300, 'DAMAGE', 20000, _pet(90), _unit(95, 130000, 150000)),
            _event(11350, 'DAMAGE_SHIELDED', 5000, _pet(90), _unit(95, 130000, 150000)),
        ] + FIGHT_END)
        fight = analyzer.fight_history.fights[0]
        self.assertEqual({p['unit_id']: p['damage'].get('left_out') for p in fight.players},
                         {'1': [{'name': 'Resonating Glyphic', 'damage': 25000, 'hits': 1}],
                          '2': None, '3': None})

    def test_every_kind_of_hit_on_it_is_in_the_note(self):
        # As the tab counts damage: a crit, a tick and what got through a
        # block are hits, and what a shield absorbed is damage and no hit
        results = ('DAMAGE', 'CRITICAL_DAMAGE', 'DOT_TICK', 'DOT_TICK_CRITICAL',
                   'BLOCKED_DAMAGE', 'DAMAGE_SHIELDED')
        analyzer = _run(FIGHT_START + GLYPHIC + [PLAYER_HIT] + [
            _event(11100 + i, result, 1000, _player(2), _unit(95, 90000, 150000))
            for i, result in enumerate(results)] + FIGHT_END)
        fight = analyzer.fight_history.fights[0]
        left_out = next(p['damage']['left_out'] for p in fight.players if p['unit_id'] == '2')
        self.assertEqual(left_out, [{'name': 'Resonating Glyphic', 'damage': 6000, 'hits': 5}])

    def test_the_note_has_an_entry_for_each_name_the_largest_first(self):
        # Two Glyphics are one entry, by their name; an expired pet the
        # group hit as it turned hostile is another, and the larger is first
        analyzer = _run([PET] + FIGHT_START + GLYPHIC + [
            _unit_added(10600, 96, 'Resonating Glyphic', 3),
            _unit_changed(10658, 96, 'Resonating Glyphic', 3, reaction='HOSTILE'),
            PLAYER_HIT,
            _event(11200, 'DAMAGE', 60000, _player(2), _unit(95, 90000, 150000)),
            _event(11300, 'DAMAGE', 30000, _player(2), _unit(96, 120000, 150000)),
            _unit_changed(13000, 90, 'Blighted Blastbones', 0, reaction='HOSTILE'),
            _event(13001, 'DAMAGE', 95000, _player(2), _pet(90)),
        ] + FIGHT_END)
        fight = analyzer.fight_history.fights[0]
        left_out = next(p['damage']['left_out'] for p in fight.players if p['unit_id'] == '2')
        self.assertEqual(left_out, [{'name': 'Blighted Blastbones', 'damage': 95000, 'hits': 1},
                                    {'name': 'Resonating Glyphic', 'damage': 90000, 'hits': 2}])

    def test_a_hit_on_it_before_the_line_is_in_no_fights_note(self):
        # A hit on an enemy from before the line waits for the fight and
        # counts in it; a hit on the Glyphic is nobody's, and no fight's
        analyzer = _run(GLYPHIC_BEFORE_THE_LINE + FIGHT_START + [PLAYER_HIT] + FIGHT_END)
        fight = analyzer.fight_history.fights[0]
        self.assertEqual([p['damage'].get('left_out') for p in fight.players], [None, None, None])

    def test_a_hit_on_it_between_two_parts_of_a_fight_is_in_the_note(self):
        # The game ends combat and begins it again half a second later, the
        # boss still alive and just hit: one fight (COMBAT_RESUME_MS), which
        # has the group's hits between the two lines, and so has its note
        analyzer = _run(FIGHT_START + GLYPHIC + [
            PLAYER_HIT,
            _hit(29800, _player(2), 100000, 600000),
            '30000,END_COMBAT',
            _event(30200, 'DAMAGE', 60000, _player(2), _unit(95, 90000, 150000)),
            '30500,BEGIN_COMBAT',
            _hit(31000, _player(2), 100000, 500000),
            '50000,END_COMBAT',
        ])
        fights = analyzer.fight_history.fights
        self.assertEqual([[p['damage']['total'] for p in fight.players if p['unit_id'] == '2']
                          for fight in fights], [[500000]])
        self.assertEqual({p['unit_id']: p['damage'].get('left_out') for p in fights[0].players},
                         {'1': None,
                          '2': [{'name': 'Resonating Glyphic', 'damage': 60000, 'hits': 1}],
                          '3': None})

    def _fought_on(self, *glyphic_hits):
        # The logging player is out of combat at 30 s and the group hits the
        # boss until 31 s: the fight takes those hits (FIGHT_ON_MS). Then a
        # second fight. Player 2's row of the first
        lines = [_hit(30500, _player(2), 100000, 500000),
                 _hit(31000, _player(2), 100000, 400000), *glyphic_hits]
        analyzer = _run(FIGHT_START + GLYPHIC + [
            PLAYER_HIT,
            _event(11200, 'DAMAGE', 60000, _player(2), _unit(95, 90000, 150000)),
            _hit(29800, _player(2), 100000, 600000),
            '30000,END_COMBAT',
            *sorted(lines, key=lambda line: int(line.split(',')[0])),
            '60000,BEGIN_COMBAT',
            _hit(61000, _player(2), 100000, 300000),
            '80000,END_COMBAT',
        ])
        fights = analyzer.fight_history.fights
        rows = [next(p for p in fight.players if p['unit_id'] == '2') for fight in fights]
        self.assertEqual([row['damage']['total'] for row in rows], [600000, 100000])
        self.assertNotIn('left_out', rows[1]['damage'])
        return rows[0]['damage']['left_out']

    def test_a_hit_on_it_as_the_group_fights_on_is_in_the_note(self):
        left_out = self._fought_on(
            _event(30600, 'DAMAGE', 70000, _player(2), _unit(95, 20000, 150000)))
        self.assertEqual(left_out, [{'name': 'Resonating Glyphic', 'damage': 130000, 'hits': 2}])

    def test_a_hit_on_it_until_the_group_has_stopped_is_in_the_note(self):
        # 2.5 s after the group's last hit on the boss, within FIGHT_ON_MS:
        # one on the way to the next pull is in this fight's note too
        left_out = self._fought_on(
            _event(33500, 'DAMAGE', 70000, _player(2), _unit(95, 20000, 150000)))
        self.assertEqual(left_out, [{'name': 'Resonating Glyphic', 'damage': 130000, 'hits': 2}])

    def test_a_hit_on_it_once_the_group_has_stopped_is_in_no_note(self):
        left_out = self._fought_on(
            _event(34500, 'DAMAGE', 70000, _player(2), _unit(95, 20000, 150000)))
        self.assertEqual(left_out, [{'name': 'Resonating Glyphic', 'damage': 60000, 'hits': 1}])

    def test_a_hit_on_it_just_after_a_combat_a_death_lists_late(self):
        # A combat that met no enemy is held back, and a player's death just
        # after it lists it (LATE_DEATH_GRACE_MS), with the group's hits
        # since it ended, and so with those on the Glyphic
        analyzer = _run(FIGHT_START + GLYPHIC + [
            _event(11200, 'DAMAGE', 60000, _player(2), _unit(95, 90000, 150000)),
            '30000,END_COMBAT',
            _event(30100, 'DAMAGE', 70000, _player(2), _unit(95, 20000, 150000)),
            _event(30500, 'DIED', 0, _unit(81, 0, 0), _player(3, 0)),
        ])
        fights = analyzer.fight_history.fights
        self.assertEqual([[p['damage'].get('left_out') for p in fight.players
                           if p['unit_id'] == '2'] for fight in fights],
                         [[[{'name': 'Resonating Glyphic', 'damage': 130000, 'hits': 2}]]])

    def test_a_hit_on_it_does_not_carry_the_fight_on(self):
        # The boss is dead and the Glyphic still stands when combat ends.
        # Combat starts again half a second later, on another enemy: a new
        # fight, since no enemy of the first one is alive
        analyzer = _run(FIGHT_START + [
            _hit(11000, _player(2), 300000, 0),
            _unit_added(27000, 95, 'Resonating Glyphic', 1),
            _unit_changed(27058, 95, 'Resonating Glyphic', 1, reaction='HOSTILE'),
            _event(29000, 'DAMAGE', 60000, _player(2), _unit(95, 90000, 150000)),
            '30000,END_COMBAT',
            _unit_added(30300, 71, 'Dreadsail Deckhand', 0, reaction='HOSTILE'),
            '30500,BEGIN_COMBAT',
            *[f'30501,PLAYER_INFO,{unit},[45549],[1],[],[12345],[12345]' for unit in (1, 2, 3)],
            _event(31000, 'DAMAGE', 50000, _player(2), _unit(71, 40000, 90000)),
            '50000,END_COMBAT',
        ])
        self.assertEqual([[p['damage']['total'] for p in fight.players if p['unit_id'] == '2']
                          for fight in analyzer.fight_history.fights], [[300000], [50000]])

    def test_an_expired_pet_that_dies_is_not_one_of_the_fights_enemies(self):
        # A pet at its end, as the log writes it: HOSTILE with owner 0, and
        # its own DIED in the same millisecond
        analyzer = _run([PET] + FIGHT_START + [
            PLAYER_HIT,
            _unit_changed(13000, 90, 'Blighted Blastbones', 0, reaction='HOSTILE'),
            _event(13000, 'DIED', 0, _pet(90), '*'),
        ] + FIGHT_END)
        units = analyzer.current_encounter.fight_units()
        self.assertEqual({unit: kind for unit, (kind, _, _) in units.items()
                          if kind in ('boss', 'enemy')}, {'70': 'boss'})

    def test_a_bosss_summon_is_still_an_enemy(self):
        # Owned, but by no player: the rule is about players' units only
        analyzer = _run(FIGHT_START + [
            _unit_added(10500, 91, 'Storm Atronach', 70, reaction='HOSTILE'),
            PLAYER_HIT,
            _event(11200, 'DAMAGE', 60000, _player(3), _unit(91, 30000, 90000)),
        ] + FIGHT_END)
        fight = analyzer.fight_history.fights[0]
        self.assertEqual({p['unit_id']: p['damage']['total'] for p in fight.players},
                         {'1': 0, '2': 300000, '3': 60000})


if __name__ == '__main__':
    unittest.main()
