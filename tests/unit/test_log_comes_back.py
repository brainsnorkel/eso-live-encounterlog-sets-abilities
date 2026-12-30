"""A log that goes away and comes back, or is cut short and written on,
lists each fight once (issue #486): every fight of its session was listed
twice. Back as it was, it is read on from where it was; cut or changed, it
is read again as it is now, the list replaced, as at a Settings save. A log
replaced by another is still read from its start."""

import unittest
from pathlib import Path

from tests.unit.test_gui import HAVE_QT, GuiTestCase

FIXTURE = Path(__file__).resolve().parent.parent / 'fixtures' / 'golden_fight.log'
GOLDEN = FIXTURE.read_text(encoding='utf-8').splitlines()


def session(hours: int = 0) -> bytes:
    """The golden log (two fights) as the game writes it, its start *hours* on."""
    first = GOLDEN[0].split(',')
    first[2] = str(int(first[2]) + hours * 3_600_000)
    return ('\r\n'.join([','.join(first), *GOLDEN[1:]]) + '\r\n').encode('utf-8')


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestTheLogComesBack(GuiTestCase):

    def _started(self, content: bytes):
        self.log.write_bytes(content)
        worker = self._worker()
        self.fights = []
        self.restarts = 0
        worker.fight_completed.connect(self.fights.append)
        self.warnings = []
        worker.warning.connect(lambda source, message: self.warnings.append((source, message)))

        def restarting():
            # The window empties its list as a restart begins
            self.fights.clear()
            self.restarts += 1
        worker.monitoring_restarting.connect(restarting)
        worker.start()
        self.addCleanup(lambda: worker._teardown())
        for timer in (worker._poll_timer, worker._wait_timer):
            timer.stop()  # the test polls
        return worker

    def _away_and_back(self, worker, content: bytes):
        self.log.unlink()
        worker._poll()                              # gone: waits for it
        self.log.write_bytes(content)
        worker._check_log_appeared()

    def test_gone_for_a_moment_then_back_as_it_was(self):
        worker = self._started(session())
        monitor = worker.monitor
        self._away_and_back(worker, session())
        worker._poll()
        self.assertIs(worker.monitor, monitor)       # read on, not again
        self.assertEqual((len(self.fights), self.restarts), (2, 0))
        self.log.write_bytes(session() + session(1))
        worker._poll()                              # and reads what comes next
        self.assertEqual(len(self.fights), 4)

    def test_a_log_that_ended_says_so_again_when_it_is_back(self):
        # The window forgets the state as the log goes, and no line comes
        # after END_LOG to tell it again (issue #635)
        content = session() + b'999999,END_LOG\r\n'
        worker = self._started(content)
        said = []
        worker.log_status.connect(said.append)
        self._away_and_back(worker, content)
        worker._poll()
        self.assertEqual(self.restarts, 0)
        self.assertEqual([(s.ended, s.source) for s in said], [(True, 'exact')])

    def test_back_cut_and_written_on_is_read_again_as_it_is(self):
        """The review of PR #518: a log back with its session's start but
        not its lines where they were is listed afresh, not twice."""
        kept = b''.join(session().splitlines(keepends=True)[:3])
        worker = self._started(session())
        self._away_and_back(worker, kept + session(1))
        self.assertEqual(self.restarts, 1)
        self.assertEqual(len(self.fights), 2)        # session(1)'s, once

    def test_cut_short_then_written_on(self):
        worker = self._started(session())
        self.log.write_bytes(session()[:2000])      # mid-line, as a sync may leave it
        worker._poll()
        self.assertEqual(self.restarts, 1)
        self.log.write_bytes(session())
        worker._poll()
        self.assertEqual(len(self.fights), 2)
        self.log.write_bytes(session() + session(1))
        worker._poll()
        self.assertEqual(len(self.fights), 4)

    def test_cut_short_then_written_on_afresh(self):
        """The review of PR #518: a new session written where the log was
        cut is read whole, at once, however short the file."""
        worker = self._started(session() + session(1))
        kept = b''.join(session().splitlines(keepends=True)[:3])
        self.log.write_bytes(kept + session(2)[:500])
        worker._poll()
        self.log.write_bytes(kept + session(2))
        worker._poll()
        self.assertEqual(len(self.fights), 2)        # session(2)'s

    def test_a_log_that_cannot_be_read_for_a_moment_changes_nothing(self):
        """The review of PR #518: a sharing violation is not another log."""
        from unittest import mock
        worker = self._started(session())
        position = worker.monitor.last_position
        self.log.write_bytes(session()[:2000])
        with mock.patch.object(type(worker.monitor), '_read_first_line', return_value=None):
            worker._poll()
        self.assertEqual((worker.monitor.last_position, self.restarts), (position, 0))
        self.log.write_bytes(b'')                   # emptied while a sync writes it
        worker._poll()
        self.assertEqual((worker.monitor.last_position, self.restarts), (position, 0))

    def test_replaced_by_a_shorter_log_is_read_from_its_start(self):
        worker = self._started(session() + session(1))
        self.assertEqual(len(self.fights), 2)       # the latest session alone
        self.log.write_bytes(session(2))
        worker._poll()
        self.assertEqual((len(self.fights), self.restarts), (4, 0))

    def test_back_as_another_log_is_read(self):
        self.config.set('split.enabled', True)
        self.config.set('split.dir', str(self.dir / 'splits'))
        # No END_LOG: the session's split is still open as the log goes
        open_session = b''.join(line for line in session().splitlines(keepends=True)
                                if b',END_LOG' not in line)
        worker = self._started(open_session)
        old_splitter = worker.monitor.log_splitter
        self.assertIsNotNone(old_splitter.file_handle)
        self._away_and_back(worker, session(2))
        self.assertEqual((len(self.fights), self.restarts), (4, 0))
        self.assertIsNot(worker.monitor.log_splitter, old_splitter)
        self.assertIsNone(old_splitter.file_handle)  # closed, its lock given up

    def test_a_split_folder_that_comes_back_with_another_log(self):
        """Issue #488: the new monitor tries the folder again, and the old
        one's warning goes with it."""
        splits = self.dir / 'splits'
        splits.write_text('a file where the folder should be', encoding='utf-8')
        self.config.set('split.enabled', True)
        self.config.set('split.dir', str(splits))
        worker = self._started(session())
        self.assertEqual(len(self.fights), 2)
        self.assertEqual([source for source, message in self.warnings if message], ['split'])
        # Another log, the folder still not to be used: the warning stands
        self._away_and_back(worker, session(2))
        self.assertEqual(len(self.fights), 4)
        self.assertEqual((self.warnings[-1][0], bool(self.warnings[-1][1])), ('split', True))
        splits.unlink()
        self._away_and_back(worker, session(4))
        self.assertEqual(len(self.fights), 6)
        self.assertEqual(self.warnings[-1], ('split', None))
        self.assertEqual(len(list(splits.glob('*.log'))), 1)


if __name__ == '__main__':
    unittest.main()
