#!/usr/bin/env python3
"""A session's split cut where another instance begins: two dungeons and a
trial in one logging session (2026-12-30, Oathsworn Pit and Moon Hunter Keep
inside a Sunspire split) are a file each, every file a log of its own with
the session's BEGIN_LOG and the definitions the game wrote before the cut;
where the session is not cut; the session met again; and each fight's own
file found among its session's (session_splits)."""

import importlib.util
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import fight_reread
import split_retention
from esolog_tail import (
    ESOLogAnalyzer,
    FightHistory,
    LogFileMonitor,
    LogSplitter,
    _handle_replay_log_splitting,
)
from fight_locator import FightLocator
from recent_activity import recent_splits
from session_splits import earlier_split, split_now, splits_for, splits_holding

FIXTURE = Path(__file__).resolve().parent.parent / 'fixtures' / 'golden_fight.log'
_GOLDEN = FIXTURE.read_text(encoding='utf-8').splitlines()
BEGIN = _GOLDEN[0]
_HIT = next(line for line in _GOLDEN if ',COMBAT_EVENT,' in line).split(',', 1)[1]

PIT = ('1470', 'Oathsworn Pit', 'NORMAL')
KEEP = ('1052', 'Moon Hunter Keep', 'VETERAN')
SPIRE = ('1121', 'Sunspire', 'VETERAN')
SPIRE_NORMAL = ('1121', 'Sunspire', 'NORMAL')
WOOD = ('383', 'Grahtwood', 'NONE')


def _zone(at, zone):
    return [f'{at},ZONE_CHANGED,{zone[0]},"{zone[1]}",{zone[2]}']


def _fight(at, hits):
    return [f'{at},BEGIN_COMBAT'] + [f'{at + 1},{_HIT}'] * hits + [f'{at + 9},END_COMBAT']


def _define(at, ability, name='Name'):
    return [f'{at},ABILITY_INFO,{ability},"{name}","/esoui/art/icons/a.dds",F,T',
            f'{at},EFFECT_INFO,{ability},BUFF,NONE,NEVER']


# The night of 2026-12-30, in small
IN_PIT = _zone(10, PIT) + _define(11, 501) + _fight(20, 4) + _define(30, 502)
AFTER_PIT = _zone(40, WOOD) + _define(41, 503)
IN_KEEP = _zone(50, KEEP) + _define(51, 504) + _fight(60, 6)
AFTER_KEEP = _zone(70, WOOD)
IN_SPIRE = _zone(80, SPIRE) + _fight(90, 9)
OUT_AND_BACK = _zone(100, WOOD) + _zone(110, SPIRE) + _fight(120, 9) + ['130,END_LOG']
SESSION = [BEGIN] + IN_PIT + AFTER_PIT + IN_KEEP + AFTER_KEEP + IN_SPIRE + OUT_AND_BACK

KNOWN_BY_KEEP = _define(11, 501) + _define(30, 502) + _define(41, 503)
PARTS = {
    'Oathsworn-Pit.log': [BEGIN] + IN_PIT + AFTER_PIT,
    'Moon-Hunter-Keep-vet.log': [BEGIN] + KNOWN_BY_KEEP + IN_KEEP + AFTER_KEEP,
    'Sunspire-vet.log': [BEGIN] + KNOWN_BY_KEEP + _define(51, 504) + IN_SPIRE + OUT_AND_BACK,
}


def _bytes(lines):
    return ''.join(line + '\r\n' for line in lines).encode('utf-8')


class PartCase(unittest.TestCase):

    def setUp(self):
        self.maxDiff = None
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

    def _files(self):
        """The folder's logs by their names without the stamp."""
        return {p.name.split('-', 1)[1]: p.read_bytes()
                for p in self.folder.iterdir() if p.suffix == '.log'}

    def _parts(self, parts=None):
        return {name: _bytes(lines) for name, lines in (parts or PARTS).items()}

    def _path(self, name):
        return self.folder / f'{split_retention.session_stamp(int(BEGIN.split(",")[2]))}-{name}'


class TestAFileForEachInstance(PartCase):

    def test_two_dungeons_and_a_trial_are_three_files(self):
        self._feed(self._splitter(), SESSION)
        self.assertEqual(self._files(), self._parts())

    def test_every_file_begins_with_the_sessions_begin_log(self):
        """So its times and its name's stamp are the session's."""
        self._feed(self._splitter(), SESSION)
        self.assertEqual({data.split(b'\r\n', 1)[0] for data in self._files().values()},
                         {BEGIN.encode()})
        self.assertEqual({p.name[:12] for p in self.folder.glob('*.log')},
                         {split_retention.session_stamp(int(BEGIN.split(',')[2]))})

    def test_an_ability_defined_twice_keeps_both_lines(self):
        """The game defines an id again under another text (13 of them in
        the session of 2026-12-30)."""
        first, second = _define(11, 501, 'One'), _define(12, 501, 'Two')
        session = ([BEGIN] + _zone(10, PIT) + first + second + _fight(20, 2)
                   + _zone(50, KEEP) + _fight(60, 2) + ['70,END_LOG'])
        self._feed(self._splitter(), session)
        self.assertEqual(self._files()['Moon-Hunter-Keep-vet.log'],
                         _bytes([BEGIN] + first + second + session[-6:]))

    def test_the_live_monitor_does_the_same(self):
        log = Path(self.tmp.name) / 'Encounter.log'
        log.write_bytes(_bytes(SESSION))
        monitor = LogFileMonitor(ESOLogAnalyzer(), log, tail_and_split=True, split_dir=self.folder)
        self.addCleanup(monitor.log_splitter.cleanup)
        self.assertEqual(self._files(), self._parts())

    def test_open_world_fights_before_a_trial_are_a_file_of_their_own(self):
        session = ([BEGIN] + _zone(10, WOOD) + _fight(20, 5) + _zone(50, SPIRE) + _fight(60, 2)
                   + ['70,END_LOG'])
        self._feed(self._splitter(), session)
        self.assertEqual(self._files(), self._parts({
            'Grahtwood.log': session[:9], 'Sunspire-vet.log': [BEGIN] + session[9:]}))

    def test_the_other_difficulty_is_another_instance(self):
        session = ([BEGIN] + _zone(10, SPIRE_NORMAL) + _fight(20, 5) + _zone(50, SPIRE)
                   + _fight(60, 2) + ['70,END_LOG'])
        self._feed(self._splitter(), session)
        self.assertEqual(sorted(self._files()), ['Sunspire-vet.log', 'Sunspire.log'])

    def test_the_file_begins_where_the_instance_was_first_entered(self):
        """On 2026-12-30 the group waited in Sunspire for 20 minutes, left
        and came back before the first fight: all of it is the trial's."""
        run = _zone(10, SPIRE) + _define(11, 501) + _fight(20, 5) + _zone(35, WOOD)
        keep = (_zone(40, KEEP) + _define(41, 502) + _zone(45, WOOD) + _zone(50, KEEP) + _zone(55, KEEP)
                + _fight(60, 2) + ['70,END_LOG'])
        self._feed(self._splitter(), [BEGIN] + run + keep)
        self.assertEqual(self._files(), self._parts({
            'Sunspire-vet.log': [BEGIN] + run,
            'Moon-Hunter-Keep-vet.log': [BEGIN] + _define(11, 501) + keep}))

    def test_but_after_the_last_fight_before_it(self):
        """A look before that fight is of the run it was made in."""
        run = (_zone(10, SPIRE) + _fight(20, 5) + _zone(40, KEEP) + _define(41, 501) + _zone(45, WOOD)
               + _fight(50, 1))
        keep = _zone(70, KEEP) + _fight(80, 2) + ['90,END_LOG']
        self._feed(self._splitter(), [BEGIN] + run + keep)
        self.assertEqual(self._files(), self._parts({
            'Sunspire-vet.log': [BEGIN] + run,
            'Moon-Hunter-Keep-vet.log': [BEGIN] + _define(41, 501) + keep}))

    def test_a_trial_come_back_to_after_a_dungeon_is_a_second_file(self):
        session = ([BEGIN] + _zone(10, SPIRE) + _fight(20, 5) + _zone(50, KEEP) + _fight(60, 2)
                   + _zone(80, SPIRE) + _fight(90, 3) + ['99,END_LOG'])
        parts = self._parts({'Sunspire-vet.log': session[:9],
                             'Moon-Hunter-Keep-vet.log': [BEGIN] + session[9:14],
                             'Sunspire-vet-1.log': [BEGIN] + session[14:]})
        for _ in range(3):                                 # and no -2 the next times
            self._feed(self._splitter(), session)
            self.assertEqual(self._files(), parts)
        self._feed(self._splitter(), session[:-3])         # stopped in the last part
        self.assertEqual(self._files(), parts)


class TestWhereItIsNotCut(PartCase):

    def _one_file(self, session, name):
        self._feed(self._splitter(), session)
        self.assertEqual(self._files(), {name: _bytes(session)})

    def test_leaving_a_trial_and_coming_back(self):
        self._one_file([BEGIN] + IN_SPIRE + OUT_AND_BACK, 'Sunspire-vet.log')

    def test_fights_in_the_open_world_after_a_trial(self):
        self._one_file([BEGIN] + _zone(10, SPIRE) + _fight(20, 5) + _zone(50, WOOD) + _fight(60, 2)
                       + ['70,END_LOG'], 'Sunspire-vet.log')

    def test_an_instance_looked_into_before_any_fight(self):
        self._one_file([BEGIN] + _zone(10, PIT) + _zone(20, WOOD) + _zone(30, SPIRE)
                       + _fight(40, 5) + ['70,END_LOG'], 'Sunspire-vet.log')

    def test_an_instance_left_without_a_fight_stays_with_the_run_before(self):
        self._one_file([BEGIN] + _zone(10, SPIRE) + _fight(20, 5) + _zone(50, KEEP) + ['70,END_LOG'],
                       'Sunspire-vet.log')

    def test_an_instance_looked_into_on_the_way_back_to_the_trial(self):
        """The review of PR #621: the look made a second file of the trial."""
        self._one_file([BEGIN] + _zone(10, SPIRE) + _fight(20, 5) + _zone(50, KEEP) + _zone(60, SPIRE)
                       + _fight(70, 2) + ['80,END_LOG'], 'Sunspire-vet.log')

    def test_an_instance_looked_into_before_fights_in_the_open_world(self):
        self._one_file([BEGIN] + _zone(10, SPIRE) + _fight(20, 5) + _zone(50, KEEP) + _zone(60, WOOD)
                       + _fight(70, 2) + ['80,END_LOG'], 'Sunspire-vet.log')


class TestTheSessionMetAgain(PartCase):
    """A restart, a crash or a Settings save replays the session (#85)."""

    def test_complete_files_gain_nothing(self):
        for _ in range(2):
            self._feed(self._splitter(), SESSION)
            self.assertEqual(self._files(), self._parts())

    def test_stopped_anywhere_it_is_completed(self):
        for stop in range(1, len(SESSION)):
            with self.subTest(stop=stop), tempfile.TemporaryDirectory() as tmp:
                self.folder = Path(tmp)
                first = LogSplitter(FIXTURE, split_dir=self.folder)
                self._feed(first, SESSION[:stop])
                first.close_for_waiting()
                again = LogSplitter(FIXTURE, split_dir=self.folder)
                self._feed(again, SESSION)
                again.cleanup()
                self.assertEqual(self._files(), self._parts())

    def test_complete_files_keep_the_time_they_were_written(self):
        """The recent splits and split retention go by it: the way to the
        next instance is written to a file again, and taken out again."""
        import os
        self._feed(self._splitter(), SESSION)
        times = {}
        for at, name in enumerate(PARTS):
            times[name] = 1_900_000_000 + at
            os.utime(self._path(name), (times[name],) * 2)
        self._feed(self._splitter(), SESSION)
        self.assertEqual(self._files(), self._parts())
        self.assertEqual({name: int(self._path(name).stat().st_mtime) for name in PARTS}, times)

    def test_a_file_an_older_version_left_before_the_first_fight_there(self):
        """The app was updated between the way in and the first fight."""
        self.folder.mkdir()
        self._path('Oathsworn-Pit.log').write_bytes(
            _bytes([BEGIN] + IN_PIT + AFTER_PIT + IN_KEEP[:3]))
        self._feed(self._splitter(), SESSION)
        self.assertEqual(self._files(), self._parts())

    def test_a_whole_session_an_older_version_wrote_stays_whole(self):
        self.folder.mkdir()
        self._path('Sunspire-vet.log').write_bytes(_bytes(SESSION))
        self._feed(self._splitter(), SESSION)
        self.assertEqual(self._files(), {'Sunspire-vet.log': _bytes(SESSION)})

    def test_an_update_in_mid_session_cuts_from_the_next_instance_on(self):
        """The older version's file holds the first two; the third is its own."""
        before = [BEGIN] + IN_PIT + AFTER_PIT + IN_KEEP
        self.folder.mkdir()
        self._path('Moon-Hunter-Keep-vet.log').write_bytes(_bytes(before))
        for _ in range(2):
            self._feed(self._splitter(), SESSION)
            self.assertEqual(self._files(), {
                'Moon-Hunter-Keep-vet.log': _bytes(before + AFTER_KEEP),
                'Sunspire-vet.log': _bytes(PARTS['Sunspire-vet.log'])})


class TestAFileThatCannotBeClosed(PartCase):
    """The cut closes one file and begins another: where the first cannot be
    left, the session goes on in it, and no line is lost."""

    UP_TO_KEEP = [BEGIN] + IN_PIT + AFTER_PIT

    def test_a_file_that_kept_its_temporary_name_is_not_written_over(self):
        splitter = self._splitter()
        with mock.patch.object(Path, 'rename', side_effect=PermissionError('in use')):
            self._feed(splitter, SESSION)
        self.assertEqual(self._files(), {'temp.log': _bytes(SESSION)})
        self.assertIn('in use', splitter.name_error)

    def test_a_full_disk_keeps_the_file_open(self):
        splitter = self._splitter()
        self._feed(splitter, self.UP_TO_KEEP + IN_KEEP[:3])
        with mock.patch.object(splitter, 'file_handle', wraps=splitter.file_handle) as handle:
            handle.flush.side_effect = OSError(28, 'No space left on device')
            self._feed(splitter, IN_KEEP[3:5])
            handle.close.assert_not_called()
            self.assertIn('No space left', splitter.write_error)
        self._feed(splitter, IN_KEEP[5:])
        splitter.end_encounter()
        self.assertEqual(self._files(), {'Moon-Hunter-Keep-vet.log': _bytes(self.UP_TO_KEEP + IN_KEEP)})

    def _refused_once(self, refuse):
        """The session with *refuse* in force at the Moon Hunter Keep cut."""
        splitter = self._splitter()
        self._feed(splitter, self.UP_TO_KEEP + IN_KEEP[:3])
        with refuse(splitter):
            self._feed(splitter, IN_KEEP[3:4])                  # BEGIN_COMBAT
        self.assertFalse(self._path('temp.log').exists())
        self._feed(splitter, IN_KEEP[4:] + AFTER_KEEP + IN_SPIRE + OUT_AND_BACK)
        self.assertEqual(self._files(), {
            'Moon-Hunter-Keep-vet.log': _bytes(self.UP_TO_KEEP + IN_KEEP + AFTER_KEEP),
            'Sunspire-vet.log': _bytes(PARTS['Sunspire-vet.log'])})

    def test_a_next_file_that_cannot_be_made_leaves_the_session_in_this_one(self):
        """The review of PR #621: the whole instance was in no file."""
        real = open

        def refuse(path, *args, **kwargs):
            if str(path).endswith('-temp.log'):
                raise PermissionError('in use')
            return real(path, *args, **kwargs)
        self._refused_once(lambda _: mock.patch('esolog_tail.open', side_effect=refuse, create=True))

    def test_a_file_that_cannot_be_cut_keeps_its_lines(self):
        """And the copy made of them for the next file goes."""
        def refuse(splitter):
            handle = mock.Mock(wraps=splitter.file_handle)
            handle.truncate.side_effect = PermissionError('in use')
            return mock.patch.object(splitter, 'file_handle', handle)
        self._refused_once(refuse)

    @staticmethod
    def _no_append():
        """Another program has the files open, for reading alone."""
        real = open

        def refuse(path, mode='r', *args, **kwargs):
            if mode == 'a':
                raise PermissionError('in use')
            return real(path, mode, *args, **kwargs)
        return mock.patch('esolog_tail.open', side_effect=refuse, create=True)

    def test_a_finished_file_in_use_while_the_session_is_read_again(self):
        """The second review of PR #621: every later instance was in no
        file, though the program let go of it before the next one."""
        self._feed(self._splitter(), SESSION)
        splitter = self._splitter()
        upto = SESSION.index('60,BEGIN_COMBAT')
        with self._no_append():
            self._feed(splitter, SESSION[:upto])
            self.assertIn('in use', splitter.write_error)
        self._feed(splitter, SESSION[upto:])
        self.assertEqual(self._files(), self._parts())
        self.assertIsNone(splitter.write_error)

    def test_a_file_neither_named_nor_opened_goes_on_when_it_can_be(self):
        splitter = self._splitter()
        with mock.patch.object(Path, 'rename', side_effect=PermissionError('in use')), self._no_append():
            self._feed(splitter, self.UP_TO_KEEP[:self.UP_TO_KEEP.index('29,END_COMBAT')])
        self._feed(splitter, SESSION[self.UP_TO_KEEP.index('29,END_COMBAT'):])
        self.assertEqual(self._files(), self._parts())

    def test_a_second_visit_that_kept_its_temporary_name_gets_the_next_free_one(self):
        """The second review of PR #621: its plain name is the first visit's
        for good, so it and the next instance stayed in the -temp.log."""
        visits = ([BEGIN] + _zone(10, SPIRE) + _fight(20, 5) + _zone(50, KEEP) + _fight(60, 2)
                  + _zone(80, SPIRE))
        splitter = self._splitter()
        self._feed(splitter, visits)
        with mock.patch.object(Path, 'rename', side_effect=PermissionError('in use')):
            self._feed(splitter, ['90,BEGIN_COMBAT'])
        self._feed(splitter, _fight(90, 3)[1:] + _zone(100, PIT) + _fight(110, 1) + ['130,END_LOG'])
        self.assertEqual(self._files(), self._parts({
            'Sunspire-vet.log': visits[:9],
            'Moon-Hunter-Keep-vet.log': [BEGIN] + visits[9:14],
            'Sunspire-vet-1.log': [BEGIN] + _zone(80, SPIRE) + _fight(90, 3),
            'Oathsworn-Pit.log': [BEGIN] + _zone(100, PIT) + _fight(110, 1) + ['130,END_LOG']}))

    def test_but_no_copy_of_its_own_file_gets_one(self):
        """Its own file on the disk is in use: the copy written meanwhile
        keeps its temporary name, and goes at the session's end."""
        self._feed(self._splitter(), SESSION)
        splitter = self._splitter()
        with (mock.patch.object(LogSplitter, '_session_file', return_value=None),
              mock.patch.object(LogSplitter, '_handle_rename_conflict', return_value=False)):
            self._feed(splitter, SESSION[:SESSION.index('40,ZONE_CHANGED,383,"Grahtwood",NONE')])
        self.assertEqual(sorted(self._files()), sorted([*PARTS, 'temp.log']))
        splitter.end_encounter()

    def test_lines_held_for_a_file_that_will_not_open_are_not_dropped(self):
        splitter = self._splitter()
        start = [BEGIN] + _zone(10, SPIRE) + _fight(20, 1) + _zone(30, WOOD)
        self._feed(splitter, start)
        with mock.patch('esolog_tail.open', side_effect=PermissionError('in use'), create=True):
            # Renamed for Grahtwood as its fight ends
            self._feed(splitter, _fight(40, 5) + _zone(60, KEEP) + ['65,BEGIN_COMBAT'])
        self._feed(splitter, ['70,END_COMBAT', '75,END_LOG'])
        self.assertEqual(self._files(), {'Grahtwood.log': _bytes(
            start + _fight(40, 5) + _zone(60, KEEP) + ['65,BEGIN_COMBAT', '70,END_COMBAT', '75,END_LOG'])})


class TestTwoPartsOfOneSize(PartCase):
    """Copilot's review of PR #621: the parts of a session share its stamp
    and the lines they open with, so two of one size are not copies."""

    DEN = ('1471', 'Oathsworn Den', 'NORMAL')

    def setUp(self):
        super().setUp()
        self.session = ([BEGIN] + _zone(10, PIT) + _fight(20, 4) + _zone(50, self.DEN) + _fight(60, 4))
        self._write()
        self.whole = self._files()
        self.pit, self.den = self._path('Oathsworn-Pit.log'), self._path('Oathsworn-Den.log')
        self.assertEqual(self.pit.stat().st_size, self.den.stat().st_size)

    def _write(self):
        splitter = self._splitter()
        self._feed(splitter, self.session)
        splitter.cleanup()

    def test_one_written_beside_the_others_zip_is_kept(self):
        """It was deleted: a zipped split was known by its size alone."""
        split_retention.zip_split(self.pit)
        self.den.unlink()
        self._write()
        self.assertEqual(self._files().get('Oathsworn-Den.log'), self.whole['Oathsworn-Den.log'])

    def test_a_copy_of_a_zipped_split_is_still_known(self):
        split_retention.zip_split(self.pit)
        copy = self._path('Oathsworn-Pit-1.log')
        copy.write_bytes(self.whole['Oathsworn-Pit.log'])
        self.assertTrue(self._splitter()._is_copy_of_another(copy))
        self.assertFalse(self._splitter()._is_copy_of_another(self.den))


class TestTheFightsOwnFile(PartCase):

    def setUp(self):
        super().setUp()
        self._feed(self._splitter(), SESSION)
        self.stamp = split_retention.session_stamp(int(BEGIN.split(',')[2]))

    def _names(self, sessions):
        return [[split.path.name.split('-', 1)[1] for split in session.files] for session in sessions]

    def test_each_fight_finds_the_file_that_holds_it(self):
        for ms, name in ((20, 'Oathsworn-Pit.log'), (60, 'Moon-Hunter-Keep-vet.log'),
                         (90, 'Sunspire-vet.log'), (120, 'Sunspire-vet.log')):
            self.assertEqual(self._names(splits_holding([(self.stamp, ms)], self.folder)), [[name]])

    def test_a_zipped_part_too(self):
        for path in list(self.folder.glob('*.log')):
            split_retention.zip_split(path)
        self.assertEqual(self._names(splits_holding([(self.stamp, 60)], self.folder)),
                         [['Moon-Hunter-Keep-vet.log.zip']])

    def test_an_instances_fights_list_their_file_once(self):
        self.assertEqual(self._names(splits_holding([(self.stamp, 90), (self.stamp, 120)], self.folder)),
                         [['Sunspire-vet.log']])

    def test_fights_in_two_parts_list_both(self):
        self.assertEqual(self._names(splits_holding([(self.stamp, 60), (self.stamp, 20)], self.folder)),
                         [['Moon-Hunter-Keep-vet.log'], ['Oathsworn-Pit.log']])

    def test_a_fight_whose_file_is_gone_is_offered_no_other_instances(self):
        """The review of PR #621: it was offered the file before it."""
        self._path('Sunspire-vet.log').unlink()
        self._gone(90)
        self._path('Moon-Hunter-Keep-vet.log').unlink()
        self._gone(60)                                          # nor the last file left
        self.assertEqual(self._names(splits_holding([(self.stamp, 20)], self.folder)),
                         [['Oathsworn-Pit.log']])

    def test_nor_is_one_before_the_first_file_left(self):
        self._path('Oathsworn-Pit.log').unlink()
        self._gone(20)
        self._path('Moon-Hunter-Keep-vet.log').unlink()
        split_retention.zip_split(self._path('Sunspire-vet.log'))
        self._gone(20)

    def test_nor_one_in_a_file_that_kept_its_temporary_name(self):
        self._path('Sunspire-vet.log').rename(self._path('temp.log'))
        self._gone(90)

    def _gone(self, ms):
        (session,) = splits_holding([(self.stamp, ms)], self.folder)
        self.assertEqual((session.files, session.missing), ((), True))

    def test_a_listed_fight_is_on_the_disk(self):
        """The engine lists a fight before the batch it is in is flushed,
        and the page looks for its file then."""
        with tempfile.TemporaryDirectory() as tmp:
            self.folder = Path(tmp)
            splitter = LogSplitter(FIXTURE, split_dir=self.folder)
            self._feed(splitter, SESSION[:SESSION.index('60,BEGIN_COMBAT') + 1])
            self.assertEqual(self._names(splits_holding([(self.stamp, 60)], self.folder)),
                             [['Moon-Hunter-Keep-vet.log']])
            splitter.cleanup()

    def test_so_it_is_when_read_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.folder = Path(tmp) / 'splits'
            log = Path(tmp) / 'Encounter.log'
            log.write_bytes(b'')
            monitor = LogFileMonitor(ESOLogAnalyzer(), log, tail_and_split=True, split_dir=self.folder)
            for line in SESSION[:SESSION.index('60,BEGIN_COMBAT') + 1]:     # one batch
                monitor._process_one_line(line)
            self.assertEqual(self._names(splits_holding([(self.stamp, 60)], self.folder)),
                             [['Moon-Hunter-Keep-vet.log']])
            monitor.log_splitter.cleanup()

    def test_a_fight_with_no_time_gets_the_sessions_files(self):
        self.assertEqual(splits_holding([(self.stamp, None)], self.folder),
                         splits_for([self.stamp], self.folder))
        (unknown,) = splits_holding([('', 20)], self.folder)
        self.assertFalse(unknown.known)

    def test_an_older_versions_whole_file_holds_what_no_later_part_does(self):
        self._path('Oathsworn-Pit.log').write_bytes(_bytes(SESSION[:-20]))
        self._path('Moon-Hunter-Keep-vet.log').unlink()
        self.assertEqual(self._names(splits_holding([(self.stamp, 60)], self.folder)),
                         [['Oathsworn-Pit.log']])

    def test_a_damaged_zip_goes_last(self):
        self._path('Sunspire-vet-1.log.zip').write_bytes(b'x' * 100_000)
        self.assertEqual(self._names(splits_holding([(self.stamp, 90)], self.folder)),
                         [['Sunspire-vet.log', 'Sunspire-vet-1.log.zip']])

    def test_the_earlier_split_is_the_part_of_that_instance(self):
        later = str(int(self.stamp) + 100)                 # a minute on
        found = earlier_split(later, 'Oathsworn Pit', False, self.folder)
        self.assertEqual(found.path, self._path('Oathsworn-Pit.log'))
        self.assertIsNone(earlier_split(later, 'Oathsworn Pit', True, self.folder))

    def test_the_earlier_split_of_two_visits_is_the_last(self):
        """The one a new session goes on from, not the larger."""
        self._path('Sunspire-vet-1.log').write_bytes(
            _bytes([BEGIN] + _zone(200, SPIRE) + _fight(210, 1)))
        found = earlier_split(str(int(self.stamp) + 100), 'Sunspire', True, self.folder)
        self.assertEqual(found.path, self._path('Sunspire-vet-1.log'))

    def test_a_part_renamed_since_is_followed_by_a_fights_time(self):
        """The review of PR #621: "That log is not there now"."""
        keep, wood = self._path('Moon-Hunter-Keep-vet.log'), self._path('Grahtwood.log')
        (session,) = splits_holding([(self.stamp, 60)], self.folder)
        keep.rename(wood)
        self.assertEqual(split_now(keep, session.at_ms), wood)
        split_retention.zip_split(wood)
        self.assertEqual(split_now(keep, session.at_ms), Path(f'{wood}.zip'))
        Path(f'{wood}.zip').unlink()
        self.assertIsNone(split_now(keep, session.at_ms))

    def test_a_link_whose_name_another_part_has_now(self):
        """The second review of PR #621: the first visit's file was renamed
        for open-world fights, and the second visit's took the name."""
        keep, wood = self._path('Moon-Hunter-Keep-vet.log'), self._path('Grahtwood.log')
        keep.rename(wood)
        keep.write_bytes(_bytes([BEGIN] + _zone(200, KEEP) + _fight(210, 1)))
        self.assertEqual(split_now(keep, 60), wood)
        self.assertEqual(split_now(keep, 210), keep)

    def test_a_second_visits_link_does_not_open_the_first(self):
        first, second = self._path('Sunspire-vet.log'), self._path('Sunspire-vet-1.log')
        second.write_bytes(_bytes([BEGIN] + _zone(200, SPIRE) + _fight(210, 1)))
        split_retention.zip_split(second)
        for at_ms in (None, 210):
            self.assertEqual(split_now(second, at_ms), Path(f'{second}.zip'))
        Path(f'{second}.zip').unlink()
        for at_ms in (None, 210):
            self.assertIsNone(split_now(second, at_ms))
        self.assertTrue(first.exists())

    def test_a_part_zipped_since_is_followed_and_no_other_part_offered(self):
        pit = self._path('Oathsworn-Pit.log')
        split_retention.zip_split(pit)
        self.assertEqual(split_now(pit), Path(f'{pit}.zip'))
        Path(f'{pit}.zip').unlink()
        self.assertIsNone(split_now(pit))

    def test_the_newest_part_heads_the_recent_splits(self):
        import os
        for at, name in enumerate(PARTS):                  # written in this order
            os.utime(self._path(name), (2_000_000_000 + at,) * 2)
        self.assertEqual([split.path.name.split('-', 1)[1] for split in recent_splits(self.folder)],
                         ['Sunspire-vet.log', 'Moon-Hunter-Keep-vet.log', 'Oathsworn-Pit.log'])


class TestTheReplayReadsTheFightsOwnFile(PartCase):
    """The offsets of a fight count from the session's start, which a later
    part does not hold: the fight is found in it by time."""

    # The fixture's BEGIN_LOG is at 1000 ms, and times never go back in a log
    LATER = [BEGIN] + [f'{2000 + int(at)},{rest}'
                       for at, _comma, rest in (line.partition(',') for line in SESSION[1:])]

    def setUp(self):
        super().setUp()
        self._feed(self._splitter(), self.LATER)

    def _read(self, zone_ms, ms, archives):
        begin = int(BEGIN.split(',')[2])
        whole = _bytes(self.LATER)
        locator = FightLocator(
            split_retention.session_stamp(begin), begin, 0, whole.index(b'%d,ZONE_CHANGED' % zone_ms),
            whole.index(b'%d,BEGIN_COMBAT' % ms), whole.index(b'%d,END_COMBAT' % (ms + 9)),
            ms, ms + 9, None, ())
        places = fight_reread.places_for(locator, split_dir=self.folder, archives=archives)
        states = fight_reread.read_fight(locator, places)
        return Path(states.source).name.split('-', 1)[1], states.found_by

    def test_not_an_archive_of_the_whole_log(self):
        """The review of PR #621: an archive of some GB was read through for
        each fight of a second instance, with its split on the disk."""
        archive = Path(self.tmp.name) / 'Encounter-261230235959.zip'
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('Encounter.log', _bytes(self.LATER))
        self.assertEqual(self._read(2010, 2020, [archive]), ('Oathsworn-Pit.log', 'offset'))
        self.assertEqual(self._read(2050, 2060, [archive]), ('Moon-Hunter-Keep-vet.log', 'scan'))
        split_retention.zip_split(self._path('Moon-Hunter-Keep-vet.log'))
        source, found_by = self._read(2050, 2060, [archive])
        self.assertTrue(source.startswith('Moon-Hunter-Keep-vet.log'), source)
        self.assertEqual(found_by, 'scan')


class TestAPartIsALogOfItsOwn(PartCase):

    def _fights(self, log):
        analyzer = ESOLogAnalyzer()
        analyzer.fight_history = FightHistory()
        LogFileMonitor(analyzer, log)
        return analyzer.fight_history.fights

    def test_it_reads_as_the_session_did(self):
        """The fixture's fight in a second instance: its part gives the
        fight the session gives, abilities named before the cut and all."""
        first_zone = next(i for i, line in enumerate(_GOLDEN) if ',ZONE_CHANGED,' in line)
        body = _GOLDEN[first_zone:]
        defined = [line for line in body if ',ABILITY_INFO,' in line or ',EFFECT_INFO,' in line]
        rest = [line for line in body if line not in set(defined)]
        early = ['4' + line[line.index(','):] for line in defined]
        session = [BEGIN] + _zone(3, PIT) + early + _fight(5, 2) + rest
        whole = Path(self.tmp.name) / 'whole.log'
        whole.write_bytes(_bytes(session))
        self._feed(self._splitter(), [line for line in session if self.parser.parse_line(line)])
        (part,) = [p for p in self.folder.glob('*.log') if 'Oathsworn' not in p.name]
        self.assertTrue(defined)
        fights, own = self._fights(whole), self._fights(part)
        self.assertTrue(own)
        self.assertEqual([f.timestamp for f in own], [f.timestamp for f in fights[-len(own):]])
        self.assertEqual([[p.get('name') for p in f.players] for f in own],
                         [[p.get('name') for p in f.players] for f in fights[-len(own):]])


class TestTheChecksOverSplits(PartCase):
    """The scripts that read a folder of splits know a session's parts."""

    @staticmethod
    def _script(name):
        spec = importlib.util.spec_from_file_location(name, FIXTURE.parents[2] / 'scripts' / f'{name}.py')
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module                         # its dataclasses look there
        try:
            spec.loader.exec_module(module)
        finally:
            del sys.modules[name]
        return module

    def test_the_live_check_puts_the_parts_together_as_the_session(self):
        self._feed(self._splitter(), SESSION)
        together = self._script('check_live_against_review').session_bytes
        self.assertEqual(together(self.folder), _bytes(SESSION))

    def test_the_data_check_tells_parts_with_the_same_head_apart(self):
        """Two late parts of a long session begin with the same definitions,
        more of them than the head that is hashed to know a copy by."""
        many = [line for i in range(6000) for line in _define(11, 10_000 + i)]
        session = ([BEGIN] + _zone(10, PIT) + many + _fight(20, 1) + _zone(40, KEEP) + _fight(50, 1)
                   + _zone(60, SPIRE) + _fight(70, 1) + ['80,END_LOG'])
        self._feed(self._splitter(), session)
        check = self._script('check_data_staleness')
        keep, spire = (self._path(name) for name in ('Moon-Hunter-Keep-vet.log', 'Sunspire-vet.log'))
        size = check.HEAD_BYTES
        self.assertEqual(keep.read_bytes()[:size], spire.read_bytes()[:size])
        self.assertNotEqual(check.head_hash(keep), check.head_hash(spire))


if __name__ == '__main__':
    unittest.main()
