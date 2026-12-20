#!/usr/bin/env python3
"""A split named for the zone that holds most of its session's combat, not
the zone of its first fight: a trial after a few open-world fights in one
logging session (2026-12-13, an Ossein Cage run in an Alik'r Desert split),
the name settled by the end of a fight, a session met again under whichever
name its file has, and a file that cannot be renamed left as it is."""

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from esolog_tail import (
    ESOLogAnalyzer,
    LogFileMonitor,
    LogSplitter,
    _handle_replay_log_splitting,
)

FIXTURE = Path(__file__).resolve().parent.parent / 'fixtures' / 'golden_fight.log'
_GOLDEN = FIXTURE.read_text(encoding='utf-8').splitlines()
_HIT = next(line for line in _GOLDEN if ',COMBAT_EVENT,' in line)

DESERT = ('104', "Alik'r Desert", 'NONE')
CAGE = ('1548', 'Ossein Cage', 'VETERAN')
HOUSE = ('1126', 'Elinhir Private Arena', 'NONE')


def _zone(zone):
    return [f'10,ZONE_CHANGED,{zone[0]},"{zone[1]}",{zone[2]}']


def _fight(hits):
    return ['20,BEGIN_COMBAT'] + [_HIT] * hits + ['30,END_COMBAT']


# House, two desert fights, then the trial, as the night of 2026-12-13 went
START = _GOLDEN[:1] + _zone(HOUSE) + _zone(DESERT) + _fight(5) + _fight(5) + _zone(CAGE)
SESSION = START + _fight(4) + _fight(8) + _fight(8) + ['40,END_LOG']


class ZoneNameCase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name) / 'splits'
        self.parser = ESOLogAnalyzer().log_parser

    def _splitter(self):
        splitter = LogSplitter(FIXTURE, split_dir=self.folder)
        self.addCleanup(splitter.cleanup)
        return splitter

    def _feed(self, splitter, lines):
        for line in lines:
            _handle_replay_log_splitting(splitter, self.parser.parse_line(line), line)

    def _zones(self):
        """The splits' names without their stamps."""
        return sorted(p.name.split('-', 1)[1] for p in self.folder.iterdir() if p.suffix == '.log')

    def _bytes(self):
        (split,) = [p for p in self.folder.iterdir() if p.suffix == '.log']
        return split.read_bytes()

    @staticmethod
    def _written(lines):
        return ''.join(line + '\r\n' for line in lines).encode('utf-8')


class TestNamedForTheMostCombat(ZoneNameCase):

    def test_a_trial_after_open_world_fights_names_the_split(self):
        self._feed(self._splitter(), SESSION)
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(SESSION))   # the whole session, in one file

    def test_the_name_follows_as_a_fight_ends(self):
        """Not at the session's end alone: the result strip offers the
        split's path as the trial ends, with logging still on."""
        splitter = self._splitter()
        self._feed(splitter, START + _fight(4))
        self.assertEqual(self._zones(), ["Alik'r-Desert.log"])     # 10 hits to 4
        self._feed(splitter, _fight(8)[:-1])
        self.assertEqual(self._zones(), ["Alik'r-Desert.log"])     # not in mid-fight
        self._feed(splitter, _fight(8)[-1:])
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])   # 10 hits to 12
        self.assertEqual(splitter.current_split_path, splitter.final_file_path)
        self.assertEqual([p.name.split('-', 1)[1] for p in splitter.split_files],
                         ['Ossein-Cage-vet.log'])

    def test_a_few_fights_elsewhere_after_the_trial_leave_the_name(self):
        lines = _GOLDEN[:1] + _zone(CAGE) + _fight(9) + _zone(DESERT) + _fight(3)
        self._feed(self._splitter(), lines + ['40,END_LOG'])
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])

    def test_a_zones_visits_add_up(self):
        lines = (_GOLDEN[:1] + _zone(DESERT) + _fight(5) + _zone(CAGE) + _fight(3)
                 + _zone(HOUSE) + _zone(CAGE) + _fight(3))
        self._feed(self._splitter(), lines + ['40,END_LOG'])
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])

    def test_hits_outside_combat_do_not_count(self):
        """The house's target dummies, with no BEGIN_COMBAT of their own."""
        lines = _GOLDEN[:1] + _zone(CAGE) + _fight(3) + _zone(HOUSE) + [_HIT] * 20
        self._feed(self._splitter(), lines + ['40,END_LOG'])
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])

    def test_a_session_that_ends_in_mid_fight_is_named_at_its_end(self):
        splitter = self._splitter()
        self._feed(splitter, START + _fight(30)[:-1])
        self.assertEqual(self._zones(), ["Alik'r-Desert.log"])
        splitter.end_encounter()
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])

    def test_the_live_monitor_does_the_same(self):
        log = Path(self.tmp.name) / 'Encounter.log'
        log.write_bytes(self._written(SESSION))
        monitor = LogFileMonitor(ESOLogAnalyzer(), log, tail_and_split=True, split_dir=self.folder)
        self.addCleanup(monitor.log_splitter.cleanup)
        monitor.last_position = 0
        monitor._process_new_lines()
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(SESSION))


class TestTheSessionMetAgain(ZoneNameCase):
    """One file per session still (issue #85), though the first fight's
    zone, which the replay reaches first, is no longer the file's name."""

    def test_a_complete_split_gains_nothing_under_either_name(self):
        self._feed(self._splitter(), SESSION)
        again = self._splitter()
        for line in SESSION:
            self._feed(again, [line])
            if self._temp():
                continue                                  # before the first fight
            self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(SESSION))

    def _temp(self):
        return any(p.name.endswith('-temp.log') for p in self.folder.iterdir())

    def test_a_split_cut_short_is_completed(self):
        first = self._splitter()
        self._feed(first, SESSION[:-6])
        first.close_for_waiting()                         # the app stopped mid-session
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self._feed(self._splitter(), SESSION)
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(SESSION))

    def test_a_replay_that_stops_early_does_not_take_the_name_back(self):
        self._feed(self._splitter(), SESSION)
        again = self._splitter()
        self._feed(again, START)                          # the desert's fights alone
        again.end_encounter()
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(SESSION))

    def test_a_split_an_older_version_named_for_its_first_fight_is_renamed(self):
        self._feed(self._splitter(), SESSION)
        (split,) = self.folder.glob('*-Ossein-Cage-vet.log')
        split.rename(split.with_name(split.name.replace('Ossein-Cage-vet', "Alik'r-Desert")))
        self._feed(self._splitter(), SESSION)
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(SESSION))

    def test_another_session_of_the_same_second_is_left_alone(self):
        self.folder.mkdir()
        self._feed(self._splitter(), SESSION)
        (split,) = self.folder.glob('*-Ossein-Cage-vet.log')
        other = SESSION[:1] + ['5,UNIT_REMOVED,9'] + SESSION[1:]
        split.write_bytes(self._written(other))
        self._feed(self._splitter(), SESSION)
        self.assertEqual(split.read_bytes(), self._written(other))
        self.assertEqual(len(self._zones()), 2)

    def test_a_name_given_by_hand_stands(self):
        first = self._splitter()
        self._feed(first, SESSION[:-1])
        first.close_for_waiting()
        (split,) = self.folder.glob('*-Ossein-Cage-vet.log')
        split.rename(split.with_name(split.name.replace('-vet', '-vet-for-guild')))
        self._feed(self._splitter(), SESSION)
        self.assertEqual(self._zones(), ['Ossein-Cage-vet-for-guild.log'])
        self.assertEqual(self._bytes(), self._written(SESSION))

    def _hold(self, name, times):
        """The folder's file of *name* refuses its first *times* opens, as
        one a scanner or a sync client is reading."""
        left = [times]

        def opened(path, *args, **kwargs):
            if str(path).endswith(name) and left[0]:
                left[0] -= 1
                raise PermissionError('in use')
            return open(path, *args, **kwargs)
        return mock.patch('esolog_tail.open', opened, create=True)

    def test_a_split_held_for_a_moment_is_still_met(self):
        first = self._splitter()
        self._feed(first, SESSION[:-6])
        first.close_for_waiting()
        with self._hold('-Ossein-Cage-vet.log', 2), mock.patch('esolog_tail.time.sleep'):
            self._feed(self._splitter(), SESSION)
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(SESSION))

    def test_a_split_held_throughout_leaves_no_second_copy(self):
        self._feed(self._splitter(), SESSION)
        again = self._splitter()
        with self._hold('-Ossein-Cage-vet.log', 99), mock.patch('esolog_tail.time.sleep'):
            self._feed(again, START)
        self._feed(again, SESSION[len(START):])
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(SESSION))

    def test_a_split_zipped_under_its_first_fights_zone_is_the_sessions(self):
        self._feed(self._splitter(), SESSION)
        (split,) = self.folder.glob('*.log')
        old = split.name.replace('Ossein-Cage-vet', "Alik'r-Desert")
        with zipfile.ZipFile(self.folder / f'{old}.zip', 'w') as z:
            z.write(split, old)
        split.unlink()
        self._feed(self._splitter(), SESSION)
        self.assertEqual(self._zones(), [])
        self.assertTrue((self.folder / f'{old}.zip').exists())

    def test_a_split_cut_off_just_before_its_first_fight_is_completed(self):
        """The file ends where the replay meets it: nothing to catch up with."""
        self._feed(self._splitter(), SESSION)
        (split,) = self.folder.glob('*.log')
        split.write_bytes(self._written(SESSION[:SESSION.index('20,BEGIN_COMBAT')]))
        self._feed(self._splitter(), SESSION)
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(SESSION))


class _FullDisk:
    """An open split on a disk with no room, until *full* is False."""

    def __init__(self, handle):
        self.handle, self.full = handle, True

    def write(self, text):
        return self.handle.write(text)

    def flush(self):
        if self.full:
            raise OSError(28, 'No space left on device')
        self.handle.flush()

    def close(self):
        self.flush()
        self.handle.close()


class TestWhenTheNameCannotChange(ZoneNameCase):

    def test_a_split_another_program_holds_keeps_its_name_and_its_lines(self):
        splitter = self._splitter()
        self._feed(splitter, START)
        with mock.patch.object(Path, 'rename', side_effect=PermissionError('in use')):
            self._feed(splitter, _fight(12))
        self.assertEqual(self._zones(), ["Alik'r-Desert.log"])
        self.assertIsNone(splitter.write_error)
        self._feed(splitter, _fight(1) + ['40,END_LOG'])   # free again: renamed then
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(),
                         self._written(START + _fight(12) + _fight(1) + ['40,END_LOG']))

    def test_a_file_already_under_the_name_is_not_replaced(self):
        splitter = self._splitter()
        self._feed(splitter, START)
        taken = splitter.final_file_path.with_name(
            splitter.final_file_path.name.replace("Alik'r-Desert", 'Ossein-Cage-vet'))
        taken.write_bytes(b'another session\r\n')
        self._feed(splitter, _fight(12) + ['40,END_LOG'])
        self.assertEqual(taken.read_bytes(), b'another session\r\n')
        self.assertEqual(self._zones(), ["Alik'r-Desert.log", 'Ossein-Cage-vet.log'])

    def test_a_full_disk_at_the_rename_is_reported_and_loses_no_line(self):
        splitter = self._splitter()
        self._feed(splitter, START)
        disk = splitter.file_handle = _FullDisk(splitter.file_handle)
        self._feed(splitter, _fight(12))
        self.assertEqual(self._zones(), ["Alik'r-Desert.log"])
        self.assertIn('No space left', splitter.write_error)
        disk.full = False
        splitter.flush()                                   # the failed batch's own
        self._feed(splitter, _fight(1) + ['40,END_LOG'])
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(),
                         self._written(START + _fight(12) + _fight(1) + ['40,END_LOG']))

    def test_a_split_that_does_not_open_again_keeps_the_lines_for_when_it_does(self):
        splitter = self._splitter()
        self._feed(splitter, START)
        with mock.patch('esolog_tail.open', side_effect=PermissionError('in use'), create=True):
            self._feed(splitter, _fight(12) + _fight(2)[:-1])
            splitter.flush()
            self.assertIn('in use', splitter.write_error)
        splitter.flush()                                   # the next poll
        self.assertIsNone(splitter.write_error)
        rest = ['30,END_COMBAT', '40,END_LOG']
        self._feed(splitter, rest)
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(START + _fight(12) + _fight(2)[:-1] + rest))

    def test_a_session_that_ends_with_its_split_still_shut_gets_its_last_line(self):
        splitter = self._splitter()
        self._feed(splitter, START)
        with mock.patch('esolog_tail.open', side_effect=PermissionError('in use'), create=True):
            self._feed(splitter, _fight(12))
        self._feed(splitter, ['40,END_LOG'])
        self.assertEqual(self._bytes(), self._written(START + _fight(12) + ['40,END_LOG']))

    def test_a_split_that_never_opens_again_ends_whole_up_to_the_rename(self):
        """The lines held are limited; the next replay adds the rest."""
        splitter = self._splitter()
        self._feed(splitter, START)
        with (mock.patch('esolog_tail.open', side_effect=PermissionError('in use'), create=True),
              mock.patch.object(LogSplitter, 'HELD_LINES', 5)):
            self._feed(splitter, _fight(12) + _fight(9))
        splitter.flush()
        self._feed(splitter, _fight(2) + ['40,END_LOG'])
        self.assertEqual(self._bytes(), self._written(START + _fight(12)))
        self.assertIn('in use', splitter.write_error)



BLACKREACH = ('1161', 'Blackreach: Greymoor Caverns', 'VETERAN')


class TestANameWindowsRefuses(ZoneNameCase):
    """Issue #489: a zone with a colon left the split as -temp.log, with
    every line after its first fight dropped; a rename that still fails
    keeps the session whole under its temp name, and says why."""

    def test_a_zone_with_a_colon_is_named_and_written_whole(self):
        session = _GOLDEN[:1] + _zone(BLACKREACH) + _fight(5) + _fight(5) + ['40,END_LOG']
        splitter = self._splitter()
        self._feed(splitter, session)
        self.assertEqual(self._zones(), ['Blackreach-Greymoor-Caverns-vet.log'])
        self.assertEqual(self._bytes(), self._written(session))
        self.assertIsNone(splitter.name_error)

    def test_a_split_that_cannot_be_named_keeps_every_line_under_its_temp_name(self):
        session = _GOLDEN[:1] + _zone(CAGE) + _fight(4) + _fight(4) + ['40,END_LOG']
        splitter = self._splitter()
        with mock.patch.object(Path, 'rename', side_effect=PermissionError('in use')):
            self._feed(splitter, session)
        self.assertEqual(self._zones(), ['temp.log'])
        self.assertEqual(self._bytes(), self._written(session))
        self.assertIn('in use', splitter.name_error)
        self.assertIsNone(splitter.write_error)

    def test_the_name_is_tried_again_as_the_fight_ends(self):
        start = _GOLDEN[:1] + _zone(CAGE)
        rest = [_HIT] * 4 + ['30,END_COMBAT'] + _fight(4) + ['40,END_LOG']
        splitter = self._splitter()
        self._feed(splitter, start)
        with mock.patch.object(Path, 'rename', side_effect=PermissionError('in use')):
            self._feed(splitter, ['20,BEGIN_COMBAT'])
        self.assertEqual(self._zones(), ['temp.log'])
        self.assertIsNotNone(splitter.name_error)
        self._feed(splitter, rest)
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log'])
        self.assertEqual(self._bytes(), self._written(start + ['20,BEGIN_COMBAT'] + rest))
        self.assertIsNone(splitter.name_error)

    def test_the_next_session_named_clears_the_reason(self):
        session = _GOLDEN[:1] + _zone(CAGE) + _fight(4) + ['40,END_LOG']
        splitter = self._splitter()
        with mock.patch.object(Path, 'rename', side_effect=PermissionError('in use')):
            self._feed(splitter, session)
        self.assertIsNotNone(splitter.name_error)
        an_hour_on = session[0].replace(',1755729685851,', ',1755733285851,')
        self._feed(splitter, [an_hour_on] + session[1:])
        self.assertEqual(self._zones(), ['Ossein-Cage-vet.log', 'temp.log'])
        self.assertIsNone(splitter.name_error)


    def test_a_split_that_cannot_be_taken_over_leaves_the_temp_file_whole(self):
        """The review of PR #517: the session's own split, held so it cannot
        be continued, left the temp file deleted and made again empty."""
        session = _GOLDEN[:1] + _zone(CAGE) + _fight(4) + _fight(4) + ['40,END_LOG']
        self._feed(self._splitter(), session)
        (split,) = [p for p in self.folder.iterdir() if p.suffix == '.log']
        cut = self._written(session[:-6])      # a crash after the first fight
        split.write_bytes(cut)
        splitter = self._splitter()
        with mock.patch.object(LogSplitter, '_continue_existing',
                               side_effect=PermissionError('held')):
            self._feed(splitter, session)
        self.assertEqual(split.read_bytes(), cut)
        (temp,) = [p for p in self.folder.iterdir() if p.name.endswith('-temp.log')]
        self.assertEqual(temp.read_bytes(), self._written(session))
        self.assertIn('held', splitter.name_error)


if __name__ == '__main__':
    unittest.main()
