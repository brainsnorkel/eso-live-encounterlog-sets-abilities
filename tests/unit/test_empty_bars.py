#!/usr/bin/env python3
"""A member the game gives no bars for as combat starts (issue #279).

The lines have the shape of the real ones (presence.py): the member's unit
stays in the log, and their PLAYER_INFO has both bars empty, often with no
gear, and their long-term effects as ever. They keep what an earlier line
gave, and until a line gives bars again they are listed in the fights they
take part in.
"""

import unittest

from engine_events import RecordingListener
from esolog_tail import ESOLogAnalyzer, FightHistory
from presence import line_replaces

EPOCH = 1759600000000
BOSS_HEALTH = 10000000
ABILITY = 12345
OTHER_ABILITY = 23456
# Two foods of the bundled table (build_issues)
FOOD = 61257
OTHER_FOOD = 84720
GEAR = '[[HEAD,95044,T,16,ARMOR_DIVINES,LEGENDARY,270,MAGICKA,T,16,LEGENDARY]]'
OTHER_GEAR = '[[CHEST,215597,T,16,ARMOR_DIVINES,LEGENDARY,809,MAGICKA,T,16,LEGENDARY]]'


def _state(unit_id):
    return f"{unit_id},20000/20000,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"


def _boss(health, unit_id=70):
    return f"{unit_id},{health}/{BOSS_HEALTH},0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"


def _hit(ts, unit_id, damage, boss_health_after=9000000):
    return (f"{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,{damage},0,900,{ABILITY},"
            f"{_state(unit_id)},{_boss(boss_health_after)}")


def _heal(ts, unit_id, value, target=1):
    return (f"{ts},COMBAT_EVENT,HEAL,MAGIC,1,{value},0,901,{ABILITY},"
            f"{_state(unit_id)},{_state(target)}")


def _struck(ts, unit_id, damage):
    """The boss hits the player."""
    return (f"{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,{damage},0,902,{OTHER_ABILITY},"
            f"{_boss(9000000)},{_state(unit_id)}")


def _cast(ts, unit_id, track=700):
    return f"{ts},BEGIN_CAST,0,F,{track},{ABILITY},{_state(unit_id)},{_boss(9000000)}"


def _meal(ts, unit_id, change, ability_id=None):
    """A food effect on the player themselves: the log writes '*' for the
    target."""
    return (f"{ts},EFFECT_CHANGED,{change},1,4021668,{FOOD if ability_id is None else ability_id},"
            f"{_state(unit_id)},*")


def _added(ts, unit_id, name="Templar Friend", handle="@templar", character="1002"):
    return (f'{ts},UNIT_ADDED,{unit_id},PLAYER,F,2,0,F,6,1,"{name}",'
            f'"{handle}",{character},50,2547,0,PLAYER_ALLY,T')


def _info(ts, unit_id, front=(ABILITY,), back=(ABILITY,), gear=GEAR, effects=(45549,)):
    bar = lambda ids: "[" + ",".join(str(i) for i in ids) + "]"
    return (f"{ts},PLAYER_INFO,{unit_id},{bar(effects)},{bar([1] * len(effects))},"
            f"{gear},{bar(front)},{bar(back)}")


def _no_bars(ts, unit_id, gear=GEAR, effects=(45549,)):
    return _info(ts, unit_id, front=(), back=(), gear=gear, effects=effects)


def _fight(start, end, infos, body):
    return [f"{start},BEGIN_COMBAT"] + infos + body + [f"{end},END_COMBAT"]


ZONE = '1000,ZONE_CHANGED,1344,"Dreadsail Reef",VETERAN'
LOGGER = '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Coworker","@brainsnorkel",1001,50,3225,0,PLAYER_ALLY,T'
BOSS = f'2500,UNIT_ADDED,70,MONSTER,F,0,{BOSS_HEALTH},T,0,0,"Tideborn Taleria","",0,50,160,0,HOSTILE,F'
BASE = [
    f'5,BEGIN_LOG,{EPOCH},15,"NA Megaserver","en","eso.live.12.1"',
    ZONE, LOGGER, _added(2000, 2), BOSS,
    f'2600,ABILITY_INFO,{ABILITY},"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
    f'2600,ABILITY_INFO,{OTHER_ABILITY},"Other Ability","/esoui/art/icons/ability_weapon_002.dds",F,F',
]

# The first fight, in which the log describes both players
DESCRIBED = _fight(10000, 30000, [_info(10001, 1), _info(10001, 2)],
                   [_hit(11000, 1, 100000), _hit(11000, 2, 50000)])


def _analyzer(lines):
    analyzer = ESOLogAnalyzer()
    analyzer.fight_history = FightHistory()
    analyzer.add_listener(RecordingListener())
    for line in BASE + lines:
        entry = analyzer.log_parser.parse_line(line)
        if entry is not None:
            analyzer.process_log_entry(entry)
    return analyzer


def _run(lines):
    return _analyzer(lines).fight_history.fights


def _row(fight, name='@templar'):
    return next((p for p in fight.players if p['name'] == name), None)


def _bars(row):
    return ([slot['id'] for slot in row['front_bar_slots']],
            [slot['id'] for slot in row['back_bar_slots']])


class TestLineReplaces(unittest.TestCase):

    def test_what_a_line_gives_is_taken(self):
        self.assertTrue(line_replaces({'Other Ability'}, {'Damage Ability'}))
        self.assertTrue(line_replaces([['HEAD']], {}))

    def test_a_line_that_gives_none_leaves_what_is_held(self):
        self.assertFalse(line_replaces(set(), {'Damage Ability'}))
        self.assertFalse(line_replaces([], {'HEAD': ['HEAD']}))

    def test_none_given_and_none_held_is_none(self):
        self.assertTrue(line_replaces(set(), set()))
        self.assertTrue(line_replaces([], {}))


class TestNoBarsAfterALineWithBars(unittest.TestCase):

    def test_the_member_who_fights_has_their_row_and_their_bars(self):
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)],
            [_hit(41000, 1, 100000), _hit(41000, 2, 60000)]))
        row = _row(fights[1])
        self.assertIsNotNone(row)
        self.assertEqual(row['dps'], 60000.0)
        self.assertEqual(_bars(row), ([str(ABILITY)], [str(ABILITY)]))
        self.assertEqual(row['front_bar'], _row(fights[0])['front_bar'])
        self.assertNotIn('no_build', row)
        # The rows add up to the group's figure again
        self.assertEqual(sum(p['dps'] for p in fights[1].players), fights[1].group_dps)

    def test_the_gear_given_with_no_bars_is_taken(self):
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2, gear=OTHER_GEAR)],
            [_hit(41000, 2, 60000)]))
        self.assertEqual([piece['slot'] for piece in _row(fights[0])['gear']], ['HEAD'])
        self.assertEqual([piece['slot'] for piece in _row(fights[1])['gear']], ['CHEST'])

    def test_no_gear_either_keeps_the_gear(self):
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2, gear='[]')],
            [_hit(41000, 2, 60000)]))
        row = _row(fights[1])
        self.assertEqual(_bars(row), ([str(ABILITY)], [str(ABILITY)]))
        self.assertEqual(row['gear'], _row(fights[0])['gear'])
        self.assertTrue(row['gear'])

    def test_the_effects_are_the_new_lines(self):
        analyzer = _analyzer(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2, effects=(45549, 61259))],
            [_hit(41000, 2, 60000)]))
        self.assertEqual(analyzer.current_encounter.players['2'].long_term_effects, ['45549', '61259'])

    def test_a_member_who_does_nothing_in_it_stays_off_the_list(self):
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)], [_hit(41000, 1, 100000)]))
        self.assertEqual([p['name'] for p in fights[1].players], ['@brainsnorkel'])
        # nor are they one of the group there (issue #430)
        self.assertEqual([fight.pull['players'] for fight in fights], [2, 1])

    def test_a_member_who_fights_is_one_of_the_group(self):
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)],
            [_hit(41000, 1, 100000), _hit(41000, 2, 60000)]))
        self.assertEqual([fight.pull['players'] for fight in fights], [2, 2])

    def test_a_heal_on_another_player_is_acting(self):
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)],
            [_hit(41000, 1, 100000), _heal(42000, 2, 5000)]))
        row = _row(fights[1])
        self.assertIsNotNone(row)
        self.assertEqual((row['dps'], row['healing']), (0, 5000))

    def test_a_cast_is_acting(self):
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)],
            [_hit(41000, 1, 100000), _cast(42000, 2)]))
        row = _row(fights[1])
        self.assertIsNotNone(row)
        self.assertEqual(row['dps'], 0)
        self.assertEqual(_bars(row), ([str(ABILITY)], [str(ABILITY)]))

    def test_what_an_ally_does_to_them_is_not_taking_part(self):
        """A heal on the member does not put them in the fight."""
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)],
            [_hit(41000, 1, 100000), _heal(42000, 1, 5000, target=2)]))
        self.assertIsNone(_row(fights[1]))

    def test_a_hit_they_take_is_taking_part(self):
        """One the boss hits was there, whatever they did (one of the 124
        members who neither cast nor hit was struck, and died)."""
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)],
            [_hit(41000, 1, 100000), _struck(42000, 2, 9000)]))
        row = _row(fights[1])
        self.assertIsNotNone(row)
        self.assertEqual((row['dps'], row['taken']['total']), (0, 9000))
        self.assertEqual(_bars(row), ([str(ABILITY)], [str(ABILITY)]))

    def test_back_on_a_character_the_session_knows(self):
        """A member who went to another character and came back: the line
        with no bars leaves them the session's skills, and they are listed
        when they take part, as anyone it is written for."""
        swap = [_added(31000, 5, name="Other Char", character="1003"), _added(32000, 6)]
        idle = _run(DESCRIBED + swap + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 6)], [_hit(41000, 1, 100000)]))
        self.assertNotIn('6', [p['unit_id'] for p in idle[1].players])
        fought = _run(DESCRIBED + swap + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 6)],
            [_hit(41000, 1, 100000), _hit(41000, 6, 60000)]))
        row = next(p for p in fought[1].players if p['unit_id'] == '6')
        self.assertEqual(row['dps'], 60000.0)
        self.assertNotIn('no_build', row)

    def test_a_cast_before_the_fight_is_not_acting_in_it(self):
        fights = _run(DESCRIBED + [_cast(35000, 2)] + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)], [_hit(41000, 1, 100000)]))
        self.assertIsNone(_row(fights[1]))

    def test_each_fight_is_judged_by_itself(self):
        fights = _run(
            DESCRIBED
            + _fight(40000, 60000, [_info(40001, 1), _no_bars(40001, 2)], [_hit(41000, 1, 100000)])
            + _fight(70000, 90000, [_info(70001, 1), _no_bars(70001, 2)], [_hit(71000, 2, 80000)])
            + _fight(100000, 120000, [_info(100001, 1), _no_bars(100001, 2)], [_hit(101000, 1, 100000)]))
        self.assertIsNone(_row(fights[1]))
        self.assertEqual(_row(fights[2])['dps'], 80000.0)
        self.assertEqual(_bars(_row(fights[2])), ([str(ABILITY)], [str(ABILITY)]))
        self.assertIsNone(_row(fights[3]))

    def test_a_fight_with_no_line_for_them_is_judged_the_same(self):
        """The game stops writing a line for a member who is no longer in
        the group: what the last line said of them stands."""
        fights = _run(
            DESCRIBED
            + _fight(40000, 60000, [_info(40001, 1), _no_bars(40001, 2)], [_hit(41000, 1, 100000)])
            + _fight(70000, 90000, [_info(70001, 1)], [_hit(71000, 1, 100000)])
            + _fight(100000, 120000, [_info(100001, 1)], [_hit(101000, 2, 80000)]))
        self.assertIsNone(_row(fights[2]))
        self.assertEqual(_row(fights[3])['dps'], 80000.0)

    def test_a_fight_the_game_cut_in_two_keeps_who_fought_its_first_part(self):
        """The game ends combat and begins it again in mid-fight, and writes
        every member's line again: one with no bars then took the row of a
        member who had fought from the start (Saint Olms, 2026-01-24)."""
        fights = _run(DESCRIBED + [
            '40000,BEGIN_COMBAT', _info(40001, 1), _info(40001, 2),
            _hit(41000, 1, 100000), _hit(41000, 2, 60000), '50000,END_COMBAT',
            '50036,BEGIN_COMBAT', _info(50037, 1), _no_bars(50037, 2),
            _hit(51000, 1, 100000), '60000,END_COMBAT'])
        self.assertEqual(len(fights), 2)
        row = _row(fights[1])
        self.assertIsNotNone(row)
        self.assertEqual(row['dps'], 60000.0)
        self.assertEqual(_bars(row), ([str(ABILITY)], [str(ABILITY)]))

    def test_bars_given_again_list_them_like_anyone(self):
        fights = _run(
            DESCRIBED
            + _fight(40000, 60000, [_info(40001, 1), _no_bars(40001, 2)], [_hit(41000, 1, 100000)])
            + _fight(70000, 90000, [_info(70001, 1), _info(70001, 2)], [_hit(71000, 1, 100000)]))
        self.assertIsNone(_row(fights[1]))
        self.assertEqual(_row(fights[2])['dps'], 0)

    def test_bars_given_again_replace_the_ones_kept(self):
        fights = _run(
            DESCRIBED
            + _fight(40000, 60000, [_info(40001, 1), _no_bars(40001, 2)], [_hit(41000, 2, 60000)])
            + _fight(70000, 90000,
                     [_info(70001, 1), _info(70001, 2, front=(OTHER_ABILITY,), back=(OTHER_ABILITY,))],
                     [_hit(71000, 2, 80000)]))
        self.assertEqual(_bars(_row(fights[2])), ([str(OTHER_ABILITY)], [str(OTHER_ABILITY)]))
        self.assertEqual(_row(fights[2])['front_bar'], ['Other Ability'])

    def test_back_on_a_new_unit_id_they_keep_them(self):
        """A member who came back in the zone is the same record
        (presence.py, rule 3), so the bars are the record's."""
        fights = _run(
            DESCRIBED + ['31000,UNIT_REMOVED,2', _added(32000, 5)]
            + _fight(40000, 60000, [_info(40001, 1), _no_bars(40001, 5)], [_hit(41000, 5, 60000)]))
        row = _row(fights[1])
        self.assertEqual((row['unit_id'], row['dps']), ('5', 60000.0))
        self.assertEqual(_bars(row), ([str(ABILITY)], [str(ABILITY)]))


class TestTheirMeal(unittest.TestCase):
    """The game writes a meal's fade as it lets go of a member, and their
    line with no bars then lists none: the meal the line before listed is
    kept, and the rules on a meal (build_issues) are judged on it."""

    FED_FIRST = _fight(10000, 30000, [_info(10001, 1), _info(10001, 2, effects=(45549, FOOD))],
                       [_hit(11000, 1, 100000), _hit(11000, 2, 50000)])

    def _meal_rules(self, row):
        return [f['rule'] for f in row['build_issues'] if f['rule'] in ('no-food', 'food-ran-out')]

    def test_a_line_with_no_bars_and_no_food_keeps_the_meal(self):
        fights = _run(self.FED_FIRST + [_meal(31000, 2, 'FADED')] + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)], [_hit(41000, 2, 60000)]))
        row = _row(fights[1])
        self.assertTrue(row['food'])
        self.assertEqual(row['food'], _row(fights[0])['food'])
        self.assertEqual(self._meal_rules(row), [])

    def test_the_rest_of_the_list_is_the_new_lines(self):
        analyzer = _analyzer(self.FED_FIRST + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2, effects=(45550,))],
            [_hit(41000, 2, 60000)]))
        self.assertEqual(analyzer.current_encounter.players['2'].long_term_effects,
                         ['45550', str(FOOD)])

    def test_it_is_kept_from_one_such_line_to_the_next(self):
        fights = _run(
            self.FED_FIRST
            + _fight(40000, 60000, [_info(40001, 1), _no_bars(40001, 2)], [_hit(41000, 1, 100000)])
            + _fight(70000, 90000, [_info(70001, 1), _no_bars(70001, 2)], [_hit(71000, 2, 80000)]))
        row = _row(fights[2])
        self.assertEqual(row['food'], _row(fights[0])['food'])
        self.assertEqual(self._meal_rules(row), [])

    def test_a_food_the_line_lists_is_theirs(self):
        analyzer = _analyzer(self.FED_FIRST + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2, effects=(45549, OTHER_FOOD))],
            [_hit(41000, 2, 60000)]))
        self.assertEqual(analyzer.current_encounter.players['2'].long_term_effects,
                         ['45549', str(OTHER_FOOD)])
        fights = analyzer.fight_history.fights
        row = _row(fights[1])
        self.assertTrue(row['food'])
        self.assertNotEqual(row['food'], _row(fights[0])['food'])
        self.assertEqual(self._meal_rules(row), [])

    def test_a_line_with_bars_and_no_food_has_none(self):
        """As before: the member the game holds has what their line lists."""
        fights = _run(self.FED_FIRST + [_meal(31000, 2, 'FADED')] + _fight(
            40000, 60000, [_info(40001, 1), _info(40001, 2)], [_hit(41000, 2, 60000)]))
        row = _row(fights[1])
        self.assertIsNone(row['food'])
        self.assertEqual(self._meal_rules(row), ['no-food'])

    def test_a_member_with_no_meal_before_has_none(self):
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)], [_hit(41000, 2, 60000)]))
        row = _row(fights[1])
        self.assertIsNone(row['food'])
        self.assertEqual(self._meal_rules(row), ['no-food'])

    def test_announced_again_in_the_fight_it_is_not_a_meal_eaten(self):
        """The game announces the member's effects again once it holds
        them: the meal among them was up all along."""
        fights = _run(self.FED_FIRST + [_meal(31000, 2, 'FADED')] + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)],
            [_meal(42000, 2, 'GAINED'), _hit(43000, 2, 60000)]))
        self.assertEqual(self._meal_rules(_row(fights[1])), [])

    def test_in_a_fight_cut_in_two_the_fade_before_the_line_is_forgotten(self):
        """A member who fought the first part, whose meal the log wrote as
        faded before the line with no bars: the game let go of them."""
        fights = _run(self.FED_FIRST + [
            '40000,BEGIN_COMBAT', _info(40001, 1), _info(40001, 2, effects=(45549, FOOD)),
            _hit(41000, 1, 100000), _hit(41000, 2, 60000), _meal(45000, 2, 'FADED'),
            '50000,END_COMBAT',
            '50036,BEGIN_COMBAT', _info(50037, 1), _no_bars(50037, 2),
            _hit(51000, 1, 100000), '60000,END_COMBAT'])
        self.assertEqual(len(fights), 2)
        row = _row(fights[1])
        self.assertTrue(row['food'])
        self.assertEqual(self._meal_rules(row), [])

    def test_a_line_with_bars_there_still_reads_it_as_run_out(self):
        """As before (build_issues): the member the game holds, whose line
        lists no food after the fade, is out of it."""
        fights = _run(self.FED_FIRST + [
            '40000,BEGIN_COMBAT', _info(40001, 1), _info(40001, 2, effects=(45549, FOOD)),
            _hit(41000, 1, 100000), _hit(41000, 2, 60000), _meal(45000, 2, 'FADED'),
            '50000,END_COMBAT',
            '50036,BEGIN_COMBAT', _info(50037, 1), _info(50037, 2),
            _hit(51000, 1, 100000), '60000,END_COMBAT'])
        self.assertEqual(self._meal_rules(_row(fights[1])), ['food-ran-out'])

    def test_a_fade_after_the_line_is_judged_like_anyones(self):
        fights = _run(self.FED_FIRST + _fight(
            40000, 60000, [_info(40001, 1), _no_bars(40001, 2)],
            [_hit(41000, 2, 60000), _meal(45000, 2, 'FADED')]))
        self.assertEqual(self._meal_rules(_row(fights[1])), ['food-ran-out'])


class TestWhatIsTakenAsWritten(unittest.TestCase):

    def test_an_idle_member_whose_line_has_bars_is_listed(self):
        """As before: the rule on acting is for a member the game was not
        holding as combat started."""
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _info(40001, 2)], [_hit(41000, 1, 100000)]))
        self.assertEqual(_row(fights[1])['dps'], 0)

    def test_one_bar_given_and_the_other_empty_is_a_one_bar_build(self):
        fights = _run(DESCRIBED + _fight(
            40000, 60000, [_info(40001, 1), _info(40001, 2, front=(OTHER_ABILITY,), back=())],
            [_hit(41000, 2, 60000)]))
        self.assertEqual(_bars(_row(fights[1])), ([str(OTHER_ABILITY)], []))

    def test_bars_with_no_gear_after_gear_keep_the_gear(self):
        fights = _run(DESCRIBED + _fight(
            40000, 60000,
            [_info(40001, 1), _info(40001, 2, front=(OTHER_ABILITY,), back=(OTHER_ABILITY,), gear='[]')],
            [_hit(41000, 2, 60000)]))
        row = _row(fights[1])
        self.assertEqual(_bars(row), ([str(OTHER_ABILITY)], [str(OTHER_ABILITY)]))
        self.assertEqual(row['gear'], _row(fights[0])['gear'])

    def test_a_member_no_line_has_described_stays_off_the_list(self):
        """As before: with no bars from any line there is no build to show
        (the member who fights so is issue #307)."""
        fights = _run(_fight(
            10000, 30000, [_info(10001, 1), _no_bars(10001, 2, gear='[]')],
            [_hit(11000, 1, 100000), _hit(11000, 2, 50000)]))
        self.assertEqual([p['name'] for p in fights[0].players], ['@brainsnorkel'])

    def test_described_later_they_are_listed_from_then(self):
        fights = _run(
            _fight(10000, 30000, [_info(10001, 1), _no_bars(10001, 2, gear='[]')],
                   [_hit(11000, 2, 50000)])
            + _fight(40000, 60000, [_info(40001, 1), _info(40001, 2)], [_hit(41000, 2, 60000)]))
        self.assertIsNone(_row(fights[0]))
        self.assertEqual(_row(fights[1])['dps'], 60000.0)


class TestInANewZone(unittest.TestCase):

    def test_the_member_the_session_knows_has_their_row(self):
        """The session's record brings their skills' names and gear into the
        new zone; a line with no bars there no longer takes them away."""
        fights = _run(DESCRIBED + [
            '100000,ZONE_CHANGED,1344,"Dreadsail Reef",VETERAN',
            LOGGER.replace('2000,', '100500,', 1), _added(100500, 2), BOSS.replace('2500,', '100600,', 1),
        ] + _fight(110000, 130000, [_info(110001, 1), _no_bars(110001, 2, gear='[]')],
                   [_hit(111000, 1, 100000), _hit(111000, 2, 60000)]))
        row = _row(fights[1])
        self.assertIsNotNone(row)
        self.assertEqual(row['dps'], 60000.0)
        self.assertNotIn('no_build', row)
        self.assertTrue(row['gear'])

    def test_the_meal_kept_goes_with_them(self):
        """The session's record takes the effects with the meal kept, so a
        second line with no bars and no food, in the new zone, still has
        it."""
        fights = _run(
            TestTheirMeal.FED_FIRST
            + _fight(40000, 60000, [_info(40001, 1), _no_bars(40001, 2)], [_hit(41000, 2, 60000)])
            + ['100000,ZONE_CHANGED,1344,"Dreadsail Reef",VETERAN',
               LOGGER.replace('2000,', '100500,', 1), _added(100500, 2),
               BOSS.replace('2500,', '100600,', 1)]
            + _fight(110000, 130000, [_info(110001, 1), _no_bars(110001, 2, gear='[]')],
                     [_hit(111000, 2, 60000)]))
        row = _row(fights[2])
        self.assertTrue(row['food'])
        self.assertEqual(row['food'], _row(fights[0])['food'])
        self.assertNotIn('no-food', [f['rule'] for f in row['build_issues']])


if __name__ == '__main__':
    unittest.main()
