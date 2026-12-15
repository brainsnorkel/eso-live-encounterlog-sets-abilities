#!/usr/bin/env python3
"""A fight still in combat as the log stops is listed (issue #460): at
END_LOG, or at the last line of a log that is replayed, as it stood then.
The live tail never takes the end of the file for the end of the log.

The shapes follow the real logs: of 11,116 combats in 438 split logs, 15
never end, three of them at END_LOG and 12 in logs cut short.
"""

import tempfile
import unittest
from pathlib import Path

import pull_outcome
from esolog_tail import ESOLogAnalyzer, FightHistory
from review_load import replay_log
from tests.unit.test_fighting_on import fight_events, heal, player_died, regen
from tests.unit.test_fight_locator import digest, line_at
from tests.unit.test_hits_before_line import (
    BASE,
    BOSS_HITS,
    EPOCH,
    STRIKE,
    TRASH_FIGHT,
    Engine,
    _player,
    boss,
    boss_fight,
    builds,
    died_xp,
    fight,
    group_damage,
    hit,
    trash,
)

# The boss fight of BOSS_HITS, with no END_COMBAT: its last hit at 38 s
OPEN_BOSS = fight(28000, 41000, *BOSS_HITS)[:-1]
END_LOG = '41000,END_LOG'


def outcome(entry):
    return pull_outcome.outcome_text(entry.pull)


def replayed(lines):
    """The fights a review of a log of *lines* lists, and its locator's
    text: the log from the fight's BEGIN_COMBAT to its last line."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'Encounter.log'
        path.write_bytes(('\n'.join([*BASE, *lines]) + '\n').encode())
        analyzer = ESOLogAnalyzer()
        analyzer.fight_history = FightHistory()
        _shown, fights = replay_log(analyzer, path)
        data = path.read_bytes()
    return fights, data


class TestEndLog(unittest.TestCase):

    def test_the_fight_is_listed_as_it_stood(self):
        engine = Engine().feed([*TRASH_FIGHT, *OPEN_BOSS])
        self.assertEqual(len(engine.fights), 1)
        engine.feed([END_LOG])
        self.assertEqual(fight_events(engine), ['fight_completed', 'fight_completed'])
        entry = engine.fights[1]
        self.assertEqual((entry.boss_name, outcome(entry)),
                         ('Tideborn Taleria', 'Logging stopped 67%'))
        self.assertTrue(entry.pull['log_stopped'])
        # The figures a fight ended at that line by END_COMBAT has
        ended = Engine().feed(boss_fight()).fights[1]
        self.assertEqual(outcome(ended), 'Left 67%')
        self.assertNotIn('log_stopped', ended.pull)
        for slot in ('timestamp', 'duration_s', 'group_dps', 'group_boss_dps', 'deaths',
                     'damage_series', 'players', 'opener', 'time_dead'):
            self.assertEqual(getattr(entry, slot), getattr(ended, slot), slot)

    def test_a_logs_only_fight(self):
        engine = Engine().feed([*OPEN_BOSS, END_LOG])
        self.assertEqual([outcome(entry) for entry in engine.fights], ['Logging stopped 67%'])

    def test_half_the_group_dead_is_a_wipe(self):
        engine = Engine().feed([*OPEN_BOSS, player_died(38500, 2), player_died(38600, 3), END_LOG])
        entry = engine.fights[0]
        self.assertEqual((outcome(entry), entry.deaths), ('Wipe 67%', 2))
        self.assertEqual(entry.time_dead, {'2': 2500, '3': 2400})

    def test_the_boss_dead_is_a_kill(self):
        engine = Engine().feed([*OPEN_BOSS, hit(39000, 2, 670000, boss(0)),
                                died_xp(39001, 2, boss(0)), END_LOG])
        self.assertEqual(outcome(engine.fights[0]), 'Kill')

    def test_a_boss_under_two_percent_is_no_kill(self):
        lines = [*OPEN_BOSS, hit(39000, 2, 660000, boss(10000))]
        self.assertEqual(outcome(Engine().feed([*lines, END_LOG]).fights[0]),
                         'Logging stopped 1.0%')
        self.assertEqual(outcome(Engine().feed([*lines, '41000,END_COMBAT']).fights[0]), 'Kill')

    def test_a_fight_the_game_cut_in_two_stays_one(self):
        """Combat begun again at once on the same boss, and the log stopped
        in the second part: the entry sent at the first is brought up to
        date."""
        engine = Engine().feed([*OPEN_BOSS, '38500,END_COMBAT'])
        entry = engine.fights[0]
        self.assertEqual(outcome(entry), 'Left 67%')
        engine.feed(['38600,BEGIN_COMBAT', hit(40000, 2, 70000, boss(600000)), END_LOG])
        self.assertEqual(engine.fights, [entry])
        self.assertEqual((outcome(entry), group_damage(entry), entry.duration_s),
                         ('Logging stopped 60%', 270000, 13.0))
        self.assertEqual(fight_events(engine), ['fight_completed', 'fight_updated'])


    def test_logging_turned_off_and_on_within_a_fight(self):
        """The new session opens mid-fight, with its BEGIN_COMBAT among
        its first lines (#475): its part carries the pull on, and the first
        reads Cut."""
        engine = Engine().feed([*OPEN_BOSS, END_LOG, *begun_in_a_fight(EPOCH + 60000),
                                hit(5000, 2, 10000, boss(660000)),
                                hit(8000, 2, 260000, boss(400000)), '9000,END_COMBAT'])
        self.assertEqual([outcome(entry) for entry in engine.fights], ['Cut 67%', 'Left 40%'])


# The next session, after a crash: no END_LOG before it, its times anew
NEXT_SESSION = [f'5,BEGIN_LOG,{EPOCH + 600000},15,"NA Megaserver","en","eso.live.12.1"',
                *BASE[1:]]


class TestACrash(unittest.TestCase):
    """The game stopped in a fight with no END_LOG, and the next session
    follows in the same log (issue #476)."""

    def test_the_fight_is_listed_at_the_last_line_before_it(self):
        engine = Engine().feed([*TRASH_FIGHT, *OPEN_BOSS, regen(40000)])
        self.assertEqual(len(engine.fights), 1)
        engine.feed(NEXT_SESSION[:1])
        entry = engine.fights[1]
        self.assertEqual((outcome(entry), entry.duration_s), ('Logging stopped 67%', 12.0))
        # In its own session's clock, as at END_LOG at that line
        at_end_log = Engine().feed([*TRASH_FIGHT, *OPEN_BOSS, regen(40000),
                                    '40000,END_LOG']).fights[1]
        for slot in ('timestamp', 'duration_s', 'group_dps', 'deaths', 'time_dead', 'pull',
                     'session_stamp'):
            self.assertEqual(getattr(entry, slot), getattr(at_end_log, slot), slot)

    def test_the_next_sessions_fights_are_their_own(self):
        engine = Engine().feed([*OPEN_BOSS, *NEXT_SESSION, *TRASH_FIGHT])
        self.assertEqual([outcome(entry) or entry.boss_name for entry in engine.fights],
                         ['Logging stopped 67%', 'Dreadsail Deckhand'])
        engine.analyzer.finish()
        self.assertEqual(fight_events(engine), ['fight_completed', 'fight_completed'])

    def test_a_session_that_ended_its_fight_adds_nothing(self):
        for lines in ([*boss_fight()], [*OPEN_BOSS, END_LOG]):
            with self.subTest(end=lines[-1]):
                engine = Engine().feed(lines)
                before = fight_events(engine)
                engine.feed(NEXT_SESSION)
                self.assertEqual(fight_events(engine), before)

    def test_it_is_the_fight_an_end_log_there_lists(self):
        """Whatever the fight held, as at END_LOG on its last line."""
        def felled(ts):
            """The boss leaves player 2 at 0 health, with no death line."""
            return (f"{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,20000,0,{ts},{STRIKE},"
                    f"{boss(670000)},{_player(2, 0)}")

        shapes = {
            'deaths': [*OPEN_BOSS, player_died(38500, 2), player_died(38600, 3)],
            'at 0 health for 1.5 s': [*OPEN_BOSS, felled(38500)],
            'at 0 health for 0.5 s': [*OPEN_BOSS, felled(39500)],
            'cut in two': [*OPEN_BOSS, '38500,END_COMBAT', '38600,BEGIN_COMBAT',
                           hit(39000, 2, 70000, boss(600000))],
            'no enemy': fight(28000, 41000, heal(29000, 1, 2, 9000))[:-1],
            'after a fight fought on': [*TRASH_FIGHT, hit(21000, 2, 40000, trash(860000)),
                                        *OPEN_BOSS],
        }
        for name, lines in shapes.items():
            with self.subTest(name):
                crash = Engine().feed([*lines, regen(40000), NEXT_SESSION[0]])
                end_log = Engine().feed([*lines, regen(40000), '40000,END_LOG'])
                self.assertEqual([digest(entry) for entry in crash.fights],
                                 [digest(entry) for entry in end_log.fights])
                self.assertEqual(fight_events(crash), fight_events(end_log))

    def test_a_replay_of_the_whole_log(self):
        """The fight's locator is in its own session, to its last line."""
        last = regen(40000)
        fights, data = replayed([*OPEN_BOSS, last, *NEXT_SESSION, *TRASH_FIGHT])
        self.assertEqual([entry.boss_name for entry in fights],
                         ['Tideborn Taleria', 'Dreadsail Deckhand'])
        locator = fights[0].locator
        self.assertEqual((locator.start_ms, locator.end_ms), (28000, 40000))
        base = locator.session_offset
        self.assertTrue(data[base + locator.end_offset:].startswith(last.encode()))
        self.assertLess(base + locator.end_offset, fights[1].locator.session_offset)


def begun_in_a_fight(epoch):
    """The first lines of a session begun in a fight (issue #475), as in
    the 9 sessions of the maintainer's logs that are: the roster's
    UNIT_ADDED lines, BEGIN_COMBAT, the builds and the map, within a few
    milliseconds of BEGIN_LOG."""
    roster = [f"5,{line.split(',', 1)[1]}" for line in BASE[1:]]
    return [f'5,BEGIN_LOG,{epoch},15,"NA Megaserver","en","eso.live.12.1"', *roster[:8],
            '6,BEGIN_COMBAT', *builds(6, 1, 2, 3), *roster[8:],
            '30,MAP_CHANGED,1500,"Dreadsail Reef","dreadsail/reef"']


# The boss is already hurt
BEGUN_IN_A_FIGHT = [*begun_in_a_fight(EPOCH),
                    hit(600, 2, 100000, boss(500000)), hit(6000, 3, 100000, boss(400000))]


class TestASessionBegunInAFight(unittest.TestCase):

    def test_logging_stopped_in_it(self):
        engine = Engine(base=BEGUN_IN_A_FIGHT).feed(['6500,END_LOG'])
        (entry,) = engine.fights
        self.assertEqual((outcome(entry), entry.duration_s, group_damage(entry)),
                         ('Logging stopped 40%', 6.494, 200000))

    def test_a_replay_of_a_log_cut_short_in_it(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'Encounter.log'
            path.write_bytes(('\n'.join(BEGUN_IN_A_FIGHT) + '\n').encode())
            analyzer = ESOLogAnalyzer()
            analyzer.fight_history = FightHistory()
            _shown, fights = replay_log(analyzer, path)
            data = path.read_bytes()
        (entry,) = fights
        self.assertEqual(outcome(entry), 'Logging stopped 40%')
        located = entry.locator
        self.assertEqual((located.session_offset, located.session_epoch_ms), (0, EPOCH))
        self.assertEqual(line_at(data, located.begin_offset), b'6,BEGIN_COMBAT')
        self.assertTrue(line_at(data, located.end_offset).startswith(b'6000,COMBAT_EVENT'))

    def test_it_ended(self):
        engine = Engine(base=BEGUN_IN_A_FIGHT).feed(['6500,END_COMBAT'])
        self.assertEqual([outcome(entry) for entry in engine.fights], ['Left 40%'])


class TestNotListed(unittest.TestCase):
    """What is no fight still going stays off the list."""

    def test_a_fight_that_ended_is_not_listed_again(self):
        engine = Engine().feed([*boss_fight(), END_LOG])
        before = fight_events(engine)
        self.assertEqual(before, ['fight_completed', 'fight_completed'])
        engine.analyzer.finish()
        self.assertEqual(fight_events(engine), before)

    def test_an_open_fight_is_listed_once(self):
        engine = Engine().feed([*OPEN_BOSS, END_LOG])
        engine.analyzer.finish()
        engine.feed([f'5,BEGIN_LOG,{EPOCH + 600000},15,"NA Megaserver","en","eso.live.12.1"'])
        engine.analyzer.finish()
        self.assertEqual(fight_events(engine), ['fight_completed'])

    def test_the_group_between_fights(self):
        """Hits and heals after a fight set in_combat with no line."""
        engine = Engine().feed([*TRASH_FIGHT, heal(26000, 1, 2, 9000),
                                hit(27000, 2, 30000, boss(870000)), '27500,END_LOG'])
        engine.analyzer.finish()
        self.assertEqual(len(engine.fights), 1)

    def test_hits_in_a_zone_with_no_combat_begun(self):
        engine = Engine().feed([hit(9000, 2, 30000, boss(870000)), '9500,END_LOG'])
        self.assertEqual(engine.fights, [])

    def test_a_combat_with_no_enemy(self):
        """Held back as at END_COMBAT (#182)."""
        engine = Engine().feed([*fight(28000, 41000, heal(29000, 1, 2, 9000))[:-1], END_LOG])
        self.assertEqual(engine.fights, [])


class TestTheLogsLastLine(unittest.TestCase):
    """A log cut short, with no END_LOG."""

    def test_the_live_tail_waits_for_more(self):
        engine = Engine().feed([*OPEN_BOSS, regen(60000)])
        self.assertEqual(engine.fights, [])
        engine.feed(['61000,END_COMBAT'])
        self.assertEqual([outcome(entry) for entry in engine.fights], ['Left 67%'])

    def test_a_replay_lists_it_to_the_last_line(self):
        last = regen(40000)
        fights, data = replayed([*TRASH_FIGHT, *OPEN_BOSS, last])
        self.assertEqual([entry.boss_name for entry in fights],
                         ['Dreadsail Deckhand', 'Tideborn Taleria'])
        entry = fights[1]
        self.assertEqual((outcome(entry), entry.duration_s), ('Logging stopped 67%', 12.0))
        # The locator spans the fight to that line (fight_locator)
        locator = entry.locator
        self.assertEqual((locator.start_ms, locator.end_ms), (28000, 40000))
        base = locator.session_offset
        self.assertTrue(data[base + locator.begin_offset:].startswith(b'28000,BEGIN_COMBAT'))
        self.assertEqual(data[base + locator.end_offset:].decode().strip(), last)

    def test_the_last_lines_own_time(self):
        """The parser gives a BEGIN_CAST no time; the fight ends at the
        line's."""
        cast = (f"40000,BEGIN_CAST,0,F,900,12345,{regen(0).split('REGEN,50,')[1]},"
                f"{boss(670000)}")
        fights, _data = replayed([*OPEN_BOSS, cast])
        self.assertEqual(fights[0].duration_s, 12.0)

    def test_a_replay_of_a_whole_log_adds_nothing(self):
        fights, _data = replayed([*boss_fight(), hit(42000, 2, 1000, trash(1000))])
        self.assertEqual(len(fights), 2)
        self.assertNotIn('log_stopped', fights[1].pull)


# Trash (71) the group is still fighting as the log stops: no pull
OPEN_TRASH = fight(28000, 41000, hit(29000, 2, 50000, trash(950000)),
                   hit(38000, 3, 50000, trash(900000)))[:-1]


class TestAFightWithNoPull(unittest.TestCase):
    """A fight with no pull still says the log stopped in it (issue #474)."""

    def stopped(self, entry):
        return (entry.pull, entry.log_stopped, pull_outcome.fight_outcome_text(entry))

    def test_at_end_log(self):
        (entry,) = Engine().feed([*OPEN_TRASH, END_LOG]).fights
        self.assertEqual(self.stopped(entry), (None, True, 'Logging stopped'))

    def test_a_boss_nobody_had_hit(self):
        """The issue's own shape: the boss on the field, hitting the group,
        and none of its damage taken; the group on the trash."""
        struck = (f"30000,COMBAT_EVENT,DAMAGE,PHYSICAL,1,5000,0,30000,{STRIKE},"
                  f"{boss()},{_player(2, 15000)}")
        engine = Engine().feed([*OPEN_TRASH[:-1], struck, OPEN_TRASH[-1], END_LOG])
        (entry,) = engine.fights
        self.assertEqual(self.stopped(entry), (None, True, 'Logging stopped'))

    def test_a_fight_that_ended_says_nothing(self):
        (entry,) = Engine().feed([*TRASH_FIGHT, END_LOG]).fights
        self.assertEqual(self.stopped(entry), (None, False, ''))

    def test_at_a_replays_last_line_and_at_a_crash(self):
        fights, _data = replayed([*OPEN_TRASH, regen(40000)])
        self.assertEqual(self.stopped(fights[0]), (None, True, 'Logging stopped'))
        (entry,) = Engine().feed([*OPEN_TRASH, regen(40000), NEXT_SESSION[0]]).fights
        self.assertEqual(self.stopped(entry), (None, True, 'Logging stopped'))

    def test_a_pull_says_it_its_own_way(self):
        (entry,) = Engine().feed([*OPEN_BOSS, END_LOG]).fights
        self.assertTrue(entry.log_stopped)
        self.assertEqual(pull_outcome.fight_outcome_text(entry), 'Logging stopped 67%')
        (ended,) = Engine().feed(boss_fight()[len(TRASH_FIGHT):]).fights
        self.assertFalse(ended.log_stopped)

    def test_a_fight_the_game_cut_in_two(self):
        """The entry brought up to date says it of its second part."""
        engine = Engine().feed([*OPEN_TRASH, '38500,END_COMBAT'])
        (entry,) = engine.fights
        self.assertFalse(entry.log_stopped)
        engine.feed(['38600,BEGIN_COMBAT', hit(39000, 2, 50000, trash(850000)), END_LOG])
        self.assertEqual(engine.fights, [entry])
        self.assertEqual(self.stopped(entry), (None, True, 'Logging stopped'))


if __name__ == '__main__':
    unittest.main()
