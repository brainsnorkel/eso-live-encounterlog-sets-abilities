"""The engine's own start fails (issue #488): the window says that the log is
not being read and names crash.log, where it said "Starting…" and "No log
file" for good. An archive that cannot even begin costs the archive, not the
fights."""

import html
import sys
import unittest
from pathlib import Path
from unittest import mock

from engine_events import ArchiveEvent
from tests.unit.test_empty_state_gui import EmptyStateTestCase
from tests.unit.test_gui import HAVE_QT, GuiTestCase

FIXTURE = Path(__file__).resolve().parent.parent / 'fixtures' / 'golden_fight.log'
# As config.json holds them after an edit by hand
RULES_NO_TEXT = [1]
SIZE_NO_NUMBER = '1 GB'


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestTheEngineCannotStart(GuiTestCase):

    def setUp(self):
        super().setUp()
        self.log.write_bytes(FIXTURE.read_bytes())
        # What esolog_gui puts there writes crash.log
        patcher = mock.patch.object(sys, 'excepthook')
        self.crash_log = patcher.start()
        self.addCleanup(patcher.stop)
        self.fights, self.warnings, self.archive, self.waits = [], [], [], []

    def _connected(self):
        worker = self._worker()
        worker.fight_completed.connect(self.fights.append)
        worker.monitoring_restarting.connect(self.fights.clear)  # as the window does
        # A look clears the last monitor's split warning whether it had one or not
        worker.warning.connect(lambda source, message: (source, message) == ('split', None)
                               or self.warnings.append((source, message)))
        worker.archive_event.connect(self.archive.append)
        worker.waiting_for_log.connect(self.waits.append)
        self.addCleanup(lambda: worker._teardown())
        return worker

    def _assert_told_once(self, *said):
        ((source, message),) = self.warnings
        self.assertEqual(source, 'engine')
        self.assertTrue(message.startswith('The log is not being read, see crash.log: '), message)
        for words in said:
            self.assertIn(words, message)
        self.crash_log.assert_called_once()

    def test_a_fault_that_stays_is_told_once(self):
        self.config.set('tracking.rules', RULES_NO_TEXT)
        worker = self._connected()
        worker.start()
        self._assert_told_once('AttributeError at effect_rules.py:')
        self.assertTrue(worker._wait_timer.isActive())   # one more look
        worker._check_log_appeared()
        self._assert_told_once()
        self.assertFalse(worker._wait_timer.isActive())  # and no more
        self.assertFalse(worker._poll_timer.isActive())
        # The setting put right, and saved
        self.config.set('tracking.rules', '')
        worker.restart_monitoring()
        self.assertEqual(self.warnings[1:], [('engine', None)])
        self.assertEqual(len(self.fights), 2)
        self.assertTrue(worker._poll_timer.isActive())

    def test_a_fault_that_passes_is_got_over(self):
        gone = OSError(64, 'The specified network name is no longer available')
        worker = self._connected()
        with mock.patch('app_startup.build_analyzer', side_effect=gone):
            worker.start()
        self._assert_told_once('The specified network name is no longer available')
        worker._check_log_appeared()
        self.assertEqual(self.warnings[1:], [('engine', None)])
        self.assertEqual(len(self.fights), 2)            # each once
        self.assertTrue(worker._poll_timer.isActive())

    def test_a_restart_that_fails(self):
        worker = self._connected()
        worker.start()
        with mock.patch('gui.engine_worker.build_analyzer', side_effect=RuntimeError('@somebody')):
            worker.restart_monitoring()
        self._assert_told_once('RuntimeError')
        self.assertNotIn('@somebody', self.warnings[0][1])  # its own text can hold a name
        worker._check_log_appeared()
        self.assertEqual(self.warnings[1:], [('engine', None)])
        self.assertEqual(len(self.fights), 2)

    def test_a_second_restart_that_fails_says_so_again(self):
        worker = self._connected()
        worker.start()
        self.config.set('tracking.rules', RULES_NO_TEXT)
        worker.restart_monitoring()
        worker.restart_monitoring()
        self.assertEqual([bool(message) for _source, message in self.warnings], [True, False, True])

    def test_a_look_that_fails_before_the_log_goes_on_looking(self):
        """A folder that is away for a moment: the look is not the last."""
        self.log.unlink()
        worker = self._connected()
        worker.start()
        self.assertEqual(len(self.waits), 1)
        self.log.write_bytes(FIXTURE.read_bytes())
        with mock.patch('gui.engine_worker.resolve_log_path', side_effect=OSError(21, 'The device is not ready')):
            for _look in range(3):
                worker._check_log_appeared()
        self._assert_told_once('The device is not ready')
        self.assertTrue(worker._wait_timer.isActive())
        worker._check_log_appeared()
        self.assertEqual(len(self.fights), 2)
        self.assertEqual(self.warnings[1:], [('engine', None)])

    def test_a_log_gone_as_it_was_opened_is_waited_for(self):
        worker = self._connected()
        with mock.patch('app_startup.LogFileMonitor', side_effect=FileNotFoundError(2, 'No such file or directory')):
            worker.start()
        self._assert_told_once('No such file or directory')
        self.log.unlink()
        worker._check_log_appeared()
        self.assertEqual(self.warnings[1:], [('engine', None)])
        self.assertEqual(len(self.waits), 1)
        self.assertTrue(worker._wait_timer.isActive())

    def _assert_archive_failed(self):
        self.assertEqual([event.kind for event in self.archive], ['failed'])
        self.assertTrue(self.archive[0].reason.endswith(', see crash.log'), self.archive[0].reason)
        ((source, message),) = self.warnings
        self.assertEqual(source, 'archive')
        self.assertTrue(message.startswith('The log was not archived, see crash.log: '), message)
        self.crash_log.assert_called_once()

    def test_an_archive_that_cannot_begin_does_not_cost_the_fights(self):
        self.config.set('archive.size_threshold_mb', SIZE_NO_NUMBER)
        worker = self._connected()
        worker.start()
        self._assert_archive_failed()
        self.assertEqual(len(self.fights), 2)
        self.assertTrue(worker._poll_timer.isActive())

    def test_archive_now_that_cannot_begin(self):
        worker = self._connected()
        worker.start()
        self.config.set('archive.dir', [1])
        worker.archive_now()
        self._assert_archive_failed()
        self.assertTrue(worker._poll_timer.isActive())   # the log is read on


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestTheWindowSaysSo(EmptyStateTestCase):

    SAID = 'The log is not being read, see crash.log: AttributeError at effect_rules.py:784'

    def setUp(self):
        super().setUp()
        self.win = self._window()
        self.addCleanup(self.win.close)

    def _review(self):
        import review_load
        from app_startup import build_analyzer
        return review_load.replay_log(build_analyzer(self.config, []), FIXTURE, None)[1]

    def test_the_page_the_bar_and_the_line(self):
        self.win._on_warning('engine', self.SAID)
        page = self.win._last_placeholder
        self.assertIn('The app could not start reading Encounter.log', page)
        self.assertNotIn('Starting…', page)
        self.assertIn(html.escape(str(self.dir / 'crash.log')), page)
        self.assertEqual(self.win.freshness_label.text(), 'Log not read')
        # Not cut off the label, which is kept short
        self.assertIn('see crash.log', self.win.warning_label.text())
        # Hide names: the folder's path names the Windows user
        self.win.hide_names_action.setChecked(True)
        self.assertNotIn(html.escape(str(self.dir / 'crash.log')), self.win._last_placeholder)
        self.assertIn('crash.log', self.win._last_placeholder)
        # And read after all
        self.win._on_warning('engine', None)
        self.win._on_monitoring_started(str(self.log))
        self.assertEqual(self.win._empty_reason, 'monitoring')
        self.assertEqual(self.win.freshness_label.text(), 'No log file')
        self.assertFalse(self.win.warning_label.isVisibleTo(self.win))

    def test_a_fight_being_read_stays_on_the_pane(self):
        for entry in self._review():
            self.win._on_fight_completed(entry)
        self.win._on_warning('engine', self.SAID)
        self.assertIsNone(self.win._empty_reason)
        self.assertIsNotNone(self.win.history_list.current_entry())
        self.assertEqual(self.win.freshness_label.text(), 'Log not read')

    def test_back_to_live_says_it_too(self):
        """'Back to live monitoring' would say a log is being read."""
        self.win._on_review_loaded('some.log', self._review())
        self.win._on_warning('engine', self.SAID)
        self.assertIsNone(self.win._empty_reason)        # the review stays
        self.win._exit_review()
        self.assertEqual(self.win._empty_reason, 'stopped')

    def test_back_to_live_after_a_restart_that_failed(self):
        """Nothing is being replayed, though the hold for a replay is on."""
        self.win._on_review_loaded('some.log', self._review())
        self.win._on_monitoring_restarting()
        self.win._on_warning('engine', self.SAID)
        self.win._exit_review()
        self.assertEqual(self.win._empty_reason, 'stopped')

    def test_an_archive_that_is_made_ends_the_failed_ones_line(self):
        self.win._on_warning('archive', 'The log was not archived, see crash.log: ValueError')
        self.win._on_archive_event(ArchiveEvent('started', log_path=self.log))
        self.assertIn('not archived', self.win.warning_label.text())
        self.win._on_archive_event(ArchiveEvent('completed', log_path=self.log, archive_path=self.dir / 'a.zip'))
        self.assertFalse(self.win.warning_label.isVisibleTo(self.win))


if __name__ == '__main__':
    unittest.main()
