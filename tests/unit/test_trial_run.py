#!/usr/bin/env python3
"""Which run of a trial each fight is in (fight_blocks, A new instance): a
group that resets on a death goes back into a new Sunspire, whose fights are
a block of their own, and a walk back into the run in progress keeps the
block. The lines are as the game wrote them in the Sunspire night of
2026-12-22 and the relogs of 2026-02 to 2026-12."""

import tempfile
import unittest
from pathlib import Path

from esolog_tail import ESOLogAnalyzer, FightHistory, LogFileMonitor
from fight_blocks import blocks

EPOCH = 1797932654035
FIRST_RUN, SECOND_RUN = '1797936463843', '1797936685828'
PLAYER = '1,20000/20000,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5'
BOSS = '70,900000/1000000,0/0,0/0,0/0,0/0,0,0.6,0.4,2.3'


def _session(epoch=EPOCH):
    return [f'5,BEGIN_LOG,{epoch},15,"NA Megaserver","en","eso.live.12.1"']


def _enter(ts, *trial, difficulty='VETERAN'):
    """The zone's line, the *trial* lines the game writes with it, and the
    units, which every zone lists anew."""
    return [f'{ts},ZONE_CHANGED,1121,"Sunspire",{difficulty}',
            *(f'{ts + 5 + n},{line}' for n, line in enumerate(trial)),
            f'{ts + 10},UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Coworker","@me",1001,50,3225,0,PLAYER_ALLY,T',
            f'{ts + 11},UNIT_ADDED,70,MONSTER,F,0,1000000,T,0,0,"Lokkestiiz","",0,50,160,0,HOSTILE,F']


def _leave(ts):
    """Out by way of Craglorn and a house, with no fight in either."""
    return [f'{ts},ZONE_CHANGED,888,"Craglorn",NONE',
            f'{ts + 100},ZONE_CHANGED,1126,"Elinhir Private Arena",NONE']


def _fight(ts):
    return [f'{ts},BEGIN_COMBAT',
            f'{ts + 1000},COMBAT_EVENT,DAMAGE,PHYSICAL,1,100000,0,900,12345,{PLAYER},{BOSS}',
            f'{ts + 9000},END_COMBAT']


FRESH = 'TRIAL_INIT,12,F,F,0,0,F,0'


def _fights(lines):
    analyzer = ESOLogAnalyzer()
    analyzer.fight_history = FightHistory()
    for line in lines:
        entry = analyzer.log_parser.parse_line(line)
        if entry is not None:
            analyzer.process_log_entry(entry)
    return analyzer.fight_history.fights


def _shape(fights):
    return [len(block) for block in blocks(fights)]


class TestWhichRunAFightIsIn(unittest.TestCase):

    def test_a_reset_on_death_is_a_new_instance(self):
        fights = _fights(
            _session()
            + _enter(1000, FRESH) + [f'2000,BEGIN_TRIAL,12,{FIRST_RUN}']
            + _fight(10000) + _fight(30000)
            + _leave(50000)
            + _enter(60000, FRESH) + [f'61000,BEGIN_TRIAL,12,{SECOND_RUN}']
            + _fight(70000))
        self.assertEqual([fight.trial_run for fight in fights], [FIRST_RUN, FIRST_RUN, SECOND_RUN])
        self.assertEqual(_shape(fights), [2, 1])

    def test_a_walk_back_into_the_run_in_progress_is_not(self):
        fights = _fights(
            _session()
            + _enter(1000, FRESH) + [f'2000,BEGIN_TRIAL,12,{FIRST_RUN}'] + _fight(10000)
            + _leave(50000)
            + _enter(60000, f'TRIAL_INIT,12,T,F,{FIRST_RUN},0,F,0') + _fight(70000))
        self.assertEqual([fight.trial_run for fight in fights], [FIRST_RUN, FIRST_RUN])
        self.assertEqual(_shape(fights), [2])

    def test_the_run_goes_on_through_a_new_session(self):
        # A relog, or /encounterlog turned off and on, in the instance
        first = _session() + _enter(1000, FRESH) + [f'2000,BEGIN_TRIAL,12,{FIRST_RUN}'] + _fight(10000)
        again = _enter(6, f'TRIAL_INIT,12,T,F,{FIRST_RUN},1322895,F,0') + _fight(10000)
        self.assertEqual(_shape(_fights(first + _session(EPOCH + 1500000) + again)), [2])
        other = _enter(6, FRESH) + [f'2000,BEGIN_TRIAL,12,{SECOND_RUN}'] + _fight(10000)
        self.assertEqual(_shape(_fights(first + _session(EPOCH + 1500000) + other)), [1, 1])

    def test_a_normal_trial_has_no_run(self):
        # The game writes no TRIAL_ line there: two visits stay one block
        fights = _fights(_session() + _enter(1000, difficulty='NORMAL') + _fight(10000)
                         + _leave(50000) + _enter(60000, difficulty='NORMAL') + _fight(70000))
        self.assertEqual([fight.trial_run for fight in fights], ['', ''])
        self.assertEqual(_shape(fights), [2])

    def test_a_run_does_not_outlive_its_zone(self):
        fights = _fights(_session() + _enter(1000, FRESH) + [f'2000,BEGIN_TRIAL,12,{FIRST_RUN}']
                         + _fight(10000) + ['50000,ZONE_CHANGED,888,"Craglorn",NONE']
                         + _enter(50000)[1:] + _fight(60000))
        self.assertEqual([fight.trial_run for fight in fights], [FIRST_RUN, ''])

    def test_a_completed_run_walked_back_into_is_not_in_progress(self):
        fights = _fights(_session() + _enter(1000, 'TRIAL_INIT,12,F,T,0,2198282,F,0') + _fight(10000))
        self.assertEqual(fights[0].trial_run, '')

    def test_the_preamble_sweep_knows_the_run(self):
        # The sweep for a session that is not replayed whole
        # (LogFileMonitor._load_latest_session) reads no fights, and the
        # next one is in the run whose BEGIN_TRIAL it passed
        lines = (_session() + _enter(1000, FRESH) + [f'2000,BEGIN_TRIAL,12,{FIRST_RUN}']
                 + _fight(10000))
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / 'Encounter.log'
            log.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            analyzer = ESOLogAnalyzer()
            monitor = LogFileMonitor(analyzer, log)
            analyzer.trial_run = ''  # as if the attach had replayed nothing
            monitor._backfill_session_preamble()
            self.assertEqual(analyzer.trial_run, FIRST_RUN)


if __name__ == '__main__':
    unittest.main()
