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
        # The fights listed before it are no reason not to look again
        self.assertTrue(worker._wait_timer.isActive())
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

    def test_a_log_that_was_away_ends_it_too(self):
        """Back as it was, it is read on by the same monitor."""
        worker = self._connected()
        worker.start()
        away = self.log.rename(self.dir / 'away')
        worker._poll()
        with mock.patch('gui.engine_worker.resolve_log_path', side_effect=OSError(21, 'The device is not ready')):
            worker._check_log_appeared()
        self._assert_told_once()
        away.rename(self.log)
        monitor = worker.monitor
        worker._check_log_appeared()
        self.assertIs(worker.monitor, monitor)
        self.assertEqual(self.warnings[1:], [('engine', None)])
        self.assertEqual(len(self.fights), 2)

    def test_the_old_log_back_after_another_could_not_be_opened(self):
        """Its split was closed for the other log, so it is read afresh, the
        list replaced: read on, it would write no split and say nothing."""
        splits = self.dir / 'splits'
        self.config.set('split.enabled', True)
        self.config.set('split.dir', str(splits))
        still_open = FIXTURE.read_bytes().split(b'150000,END_LOG')[0]  # an END_LOG closes the split
        self.log.write_bytes(still_open)
        worker = self._connected()
        worker.start()
        away = self.log.rename(self.dir / 'away')
        worker._poll()
        self.log.write_bytes(still_open.replace(b'BEGIN_LOG,1', b'BEGIN_LOG,2', 1))
        with mock.patch('gui.engine_worker.LogFileMonitor', side_effect=FileNotFoundError(2, 'No such file or directory')):
            worker._check_log_appeared()
        self._assert_told_once('No such file or directory')
        self.log.unlink()
        away.rename(self.log)
        worker._check_log_appeared()
        with open(self.log, 'ab') as log:
            log.write(b'151000,MAP_CHANGED,1,"Written since","since"\r\n')
        worker._poll()
        worker._teardown()                               # closes the split
        self.assertEqual([b'Written since' in split.read_bytes() for split in splits.glob('*.log')], [True])
        self.assertEqual(len(self.fights), 2)            # each once
        self.assertEqual(self.warnings[1:], [('engine', None)])

    def test_a_log_that_took_anothers_place_is_read_on_after_it_was_away(self):
        """Read afresh, it would empty the list of the first log's fights."""
        worker = self._connected()
        worker.start()
        self.log.unlink()
        worker._poll()
        self.log.write_bytes(FIXTURE.read_bytes().replace(b'BEGIN_LOG,1', b'BEGIN_LOG,2', 1))
        worker._check_log_appeared()
        self.assertEqual(len(self.fights), 4)            # both logs'
        away = self.log.rename(self.dir / 'away')
        worker._poll()
        away.rename(self.log)
        worker._check_log_appeared()
        self.assertEqual(len(self.fights), 4)
        self.assertTrue(worker._poll_timer.isActive())

    def test_with_no_log_yet_a_fault_that_stays_is_still_told(self):
        """The app is often started before the game. "Monitoring starts when
        the file appears" would not be true."""
        self.log.unlink()
        self.config.set('tracking.rules', RULES_NO_TEXT)
        worker = self._connected()
        worker.start()
        for _look in range(3):
            worker._check_log_appeared()
        self._assert_told_once('AttributeError')
        self.assertEqual(self.waits, [])
        self.log.write_bytes(FIXTURE.read_bytes())
        worker._check_log_appeared()
        self._assert_told_once()
        self.assertFalse(worker._wait_timer.isActive())

    def test_a_fault_after_the_fights_lists_none_twice(self):
        worker = self._connected()
        with mock.patch('esolog_tail.LogFileMonitor._emit_initial_log_status', side_effect=[RuntimeError(), None]):
            worker.start()
            self._assert_told_once('RuntimeError')
            self.assertEqual(len(self.fights), 2)
            self.assertFalse(worker._wait_timer.isActive())  # no second look
        # A restart reads them again, the list emptied
        worker.restart_monitoring()
        self.assertEqual(len(self.fights), 2)
        self.assertEqual(self.warnings[1:], [('engine', None)])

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

    def test_the_archives_line_does_not_show_the_exceptions_text(self):
        """It can hold a name, as the engine's can."""
        worker = self._connected()
        with mock.patch('log_archiver.LogArchiver.should_auto_archive', side_effect=RuntimeError('@somebody')):
            worker.start()
        self._assert_archive_failed()
        self.assertNotIn('@somebody', self.warnings[0][1])
        self.assertNotIn('@somebody', self.archive[0].reason)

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
        self.assertIn('Encounter.log is not being read', page)
        self.assertNotIn('Starting…', page)
        self.assertIn('close the app first', page)       # its close writes config.json
        self.assertIn(f'<code>{html.escape(str(self.dir))}</code>', page)
        self.assertEqual(self.win.freshness_label.text(), 'Log not read')
        # Not cut off the label, which is kept short
        self.assertIn('see crash.log', self.win.warning_label.text())
        # Hide names: the folder's path names the Windows user
        self.win.hide_names_action.setChecked(True)
        self.assertNotIn(html.escape(str(self.dir)), self.win._last_placeholder)
        self.assertIn('crash.log', self.win._last_placeholder)
        # And read after all
        self.win._on_warning('engine', None)
        self.win._on_monitoring_started(str(self.log))
        self.assertEqual(self.win._empty_reason, 'monitoring')
        self.assertEqual(self.win.freshness_label.text(), 'No log file')
        self.assertFalse(self.win.warning_label.isVisibleTo(self.win))

    def test_the_page_is_drawn_whatever_the_folders_are_set_to(self):
        """The setting that stopped the engine is one the page reads too."""
        for setting in ('split.dir', 'archive.dir'):
            with self.subTest(setting):
                self.win._empty_reason = None
                self.config.set(setting, [1])
                self.win._on_warning('engine', self.SAID)
                self.assertEqual(self.win._empty_reason, 'stopped')
                self.assertIn('Encounter.log is not being read', self.win._last_placeholder)
                self.config.set(setting, None)

    def test_the_bar_does_not_go_on_saying_the_log_is_live(self):
        """After a restart that failed the log's last status is still known."""
        from datetime import datetime

        from log_freshness import LogStatus
        self.win._on_log_status(LogStatus(log_path=self.log, latest_entry_time=datetime.now(), source='exact'))
        self.assertIn('last entry', self.win.freshness_label.text())
        live = self.win.freshness_label.styleSheet()
        self.win._on_warning('engine', self.SAID)
        self.assertEqual(self.win.freshness_label.text(), 'Log not read')
        self.assertNotEqual(self.win.freshness_label.styleSheet(), live)
        self.win._on_warning('engine', None)
        self.assertIn('last entry', self.win.freshness_label.text())

    def test_the_bar_while_the_log_is_missing(self):
        """Neither "No log file" nor the archive that explains one."""
        archive, _newer = self._archives()
        self.win._archive_that_deleted_log = archive
        self.win._on_waiting_for_log(str(self.log))
        self.assertIn('Waiting for Encounter.log (archived', self.win.freshness_label.text())
        self.win._on_warning('engine', self.SAID)
        self.assertEqual(self.win.freshness_label.text(), 'Log not read')
        self.win._archive_that_deleted_log = None
        self.win._refresh_freshness_label()
        self.assertEqual(self.win.freshness_label.text(), 'Log not read')

    def test_it_comes_before_the_other_warnings(self):
        """The label is cut short, and the page points at it."""
        self.win._on_warning('archive', 'The log was not archived, see crash.log: ValueError at log_archiver.py:273')
        self.win._on_warning('engine', self.SAID)
        self.assertTrue(self.win.warning_label.text().startswith('⚠ The log is not being read'))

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

    def test_the_page_is_drawn_when_the_log_cannot_be_looked_for(self):
        """What stopped the engine stops the page's own look too: up to
        Python 3.13, a log folder this user may not open."""
        self.config.set('log_path', None)
        with mock.patch('esolog_tail._find_eso_log_file', side_effect=PermissionError(13, 'Permission denied')):
            self.win._on_warning('engine', self.SAID)
        self.assertIn('Encounter.log is not being read', self.win._last_placeholder)
        self.assertEqual(self.win.freshness_label.text(), 'Log not read')

    def test_a_replay_that_fails_after_its_fights_ends_there(self):
        """The page would say that no fights are listed, beside them."""
        fights = self._review()
        self.win._on_monitoring_restarting()
        for entry in fights:
            self.win._on_fight_completed(entry)
        self.assertIsNone(self.win.history_list.current_entry())  # held for the replay's end
        self.win._on_warning('engine', self.SAID)
        self.assertIs(self.win.history_list.current_entry(), fights[-1])
        self.assertIsNone(self.win._empty_reason)
        self.assertEqual(self.win.freshness_label.text(), 'Log not read')

    def test_back_to_live_after_a_replay_that_failed_so(self):
        """Not "Replaying the session…" for good."""
        fights = self._review()
        self.win._on_review_loaded('some.log', self._review())
        self.win._on_monitoring_restarting()
        for entry in fights:
            self.win._on_fight_completed(entry)
        self.win._on_warning('engine', self.SAID)
        self.win._exit_review()
        self.assertIs(self.win.history_list.current_entry(), fights[-1])

    def test_a_replay_that_fails_before_its_fights_is_still_to_come(self):
        """The second look may bring them, and none is selected as it comes."""
        self.win._on_monitoring_restarting()
        self.win._on_warning('engine', self.SAID)
        fights = self._review()
        self.win._on_fight_completed(fights[0])
        self.assertIsNone(self.win.history_list.current_entry())
        self.win._on_fight_completed(fights[1])
        self.win._on_warning('engine', None)
        self.win._on_monitoring_started(str(self.log))
        self.assertIs(self.win.history_list.current_entry(), fights[1])

    def test_a_reviews_banner_does_not_say_the_log_is_monitored(self):
        self.win._on_review_loaded('some.log', self._review())
        self.assertIn('live monitoring continues', self.win.banner.text())
        self.win._on_warning('engine', self.SAID)        # as the review is read
        self.assertNotIn('live monitoring continues', self.win.banner.text())
        self.assertIn('Encounter.log is not being read', self.win.banner.text())
        self.win._on_review_loaded('other.log', self._review())  # and one opened since
        self.assertIn('Encounter.log is not being read', self.win.banner.text())
        self.win._on_warning('engine', None)
        self.assertIn('live monitoring continues', self.win.banner.text())

    def test_an_archive_that_is_made_ends_the_failed_ones_line(self):
        self.win._on_warning('archive', 'The log was not archived, see crash.log: ValueError')
        self.win._on_archive_event(ArchiveEvent('started', log_path=self.log))
        self.assertIn('not archived', self.win.warning_label.text())
        self.win._on_archive_event(ArchiveEvent('completed', log_path=self.log, archive_path=self.dir / 'a.zip'))
        self.assertFalse(self.win.warning_label.isVisibleTo(self.win))


if __name__ == '__main__':
    unittest.main()
