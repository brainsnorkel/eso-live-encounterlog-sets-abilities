"""A log that goes away and comes back, or is cut short and written on, is
read on from where it was, not read again (issue #486): every fight of its
session was listed twice. A log replaced by another is still read from its
start. The engine worker sends no fight twice, behind that."""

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
        worker.fight_completed.connect(self.fights.append)
        worker.start()
        self.addCleanup(worker._teardown)
        for timer in (worker._poll_timer, worker._wait_timer):
            timer.stop()  # the test polls
        return worker

    def test_gone_for_a_moment_then_back_as_it_was(self):
        worker = self._started(session())
        self.assertEqual(len(self.fights), 2)
        away = self.log.rename(self.dir / 'away')
        worker._poll()                              # gone: waits for it
        away.rename(self.log)
        worker._check_log_appeared()                # back: goes on
        worker._poll()
        self.assertEqual(len(self.fights), 2)
        self.log.write_bytes(session() + session(1))
        worker._poll()                              # and reads what comes next
        self.assertEqual(len(self.fights), 4)

    def test_cut_short_then_written_on(self):
        worker = self._started(session())
        self.log.write_bytes(session()[:2000])
        worker._poll()
        self.log.write_bytes(session())
        worker._poll()
        self.assertEqual(len(self.fights), 2)
        self.log.write_bytes(session() + session(1))
        worker._poll()
        self.assertEqual(len(self.fights), 4)

    def test_replaced_by_a_shorter_log_is_read_from_its_start(self):
        worker = self._started(session() + session(1))
        self.assertEqual(len(self.fights), 2)       # the latest session alone
        self.log.write_bytes(session(2))
        worker._poll()
        self.assertEqual(len(self.fights), 4)

    def test_back_as_another_log_is_read(self):
        self.config.set('split.enabled', True)
        self.config.set('split.dir', str(self.dir / 'splits'))
        # No END_LOG: the session's split is still open as the log goes
        open_session = b''.join(line for line in session().splitlines(keepends=True)
                                if b',END_LOG' not in line)
        worker = self._started(open_session)
        old_splitter = worker.monitor.log_splitter
        self.assertIsNotNone(old_splitter.file_handle)
        away = self.log.rename(self.dir / 'away')
        worker._poll()
        away.unlink()
        self.log.write_bytes(session(2))
        worker._check_log_appeared()
        self.assertEqual(len(self.fights), 4)
        self.assertIsNot(worker.monitor.log_splitter, old_splitter)
        self.assertIsNone(old_splitter.file_handle)  # closed, its lock given up

    def test_a_session_whose_begin_log_was_never_read_is_not_held(self):
        worker = self._started(b''.join(session().splitlines(keepends=True)[1:]))
        self.assertFalse(worker.monitor.holds_its_session())


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestAFightIsSentOnce(GuiTestCase):

    def test_a_fight_sent_again_is_refused_until_a_restart(self):
        fights = self._reviewed()['fights']
        worker = self._worker()
        sent = []
        worker.fight_completed.connect(sent.append)
        worker.start()
        self.addCleanup(worker._teardown)
        for entry in fights + fights:
            worker.listener.on_fight_completed(entry)
        self.assertEqual(sent, fights)
        worker.restart_monitoring()                  # a Settings replay: all again
        for entry in fights:
            worker.listener.on_fight_completed(entry)
        self.assertEqual(sent, fights + fights)


class TestListedKey(unittest.TestCase):

    def test_an_entry_without_a_locator_has_none(self):
        from fight_blocks import listed_key
        from fight_history import FightHistoryEntry
        self.assertIsNone(listed_key(FightHistoryEntry()))


if __name__ == '__main__':
    unittest.main()
