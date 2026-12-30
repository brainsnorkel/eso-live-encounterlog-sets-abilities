#!/usr/bin/env python3
"""Tests for the update poller (offscreen): the schedule, the thread
hand-off to the UI thread, each outcome of a check, and the download."""

import hashlib
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QThread
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

import update_check
from update_check import CheckResult, UpdateInfo

_app = None


def _ensure_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _info(version='9.9.9', **installer):
    return UpdateInfo(**{
        'version': version, 'tag': f'v{version}', 'installer_url': 'u',
        'installer_name': 'n', 'notes': '', 'page_url': '',
        'published': '2026-10-26T00:23:57Z', **installer})


def _pump(until, timeout=5.0):
    """Run the event loop until *until()* holds or *timeout* passes."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        _app.processEvents()
        if until():
            return True
        time.sleep(0.01)
    return until()


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestUpdatePoller(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        self.tmp = tempfile.TemporaryDirectory()
        from app_config import AppConfig
        self.config = AppConfig(path=Path(self.tmp.name) / 'config.json')
        from gui.update_poller import UpdatePoller
        self.poller = UpdatePoller(self.config, '0.14.2')
        self.available, self.threads, self.outcomes = [], [], []
        self.gone, self.ready, self.failed, self.progress = [], [], [], []
        self.poller.update_available.connect(
            lambda i: (self.available.append(i),
                       self.threads.append(QThread.currentThread())))
        self.poller.update_gone.connect(lambda: self.gone.append(True))
        self.poller.checked.connect(self.outcomes.append)
        self.poller.update_ready.connect(self.ready.append)
        self.poller.update_failed.connect(self.failed.append)
        self.poller.download_progress.connect(
            lambda label, done, total: self.progress.append((label, done, total)))

    def tearDown(self):
        self.poller.stop()
        self.poller.deleteLater()
        _app.processEvents()
        self.tmp.cleanup()

    def _check(self, result):
        """One check with check_for_update returning *result*; the mock."""
        seen = len(self.outcomes)
        with patch.object(update_check, 'check_for_update',
                          return_value=result) as fn:
            if not self.poller.is_running():
                self.poller.start()
            self.poller.check_now()
            self.assertTrue(_pump(lambda: len(self.outcomes) > seen),
                            'the check never reported')
        return fn

    def test_interval_follows_config(self):
        self.assertEqual(self.poller.interval_ms(), 15 * 60 * 1000)
        self.config.set('update.check_interval_min', 7)
        self.assertEqual(self.poller.interval_ms(), 7 * 60 * 1000)
        self.config.set('update.check_interval_min', 'junk')
        self.assertEqual(self.poller.interval_ms(), 15 * 60 * 1000)
        self.config.set('update.check_interval_min', float('inf'))
        self.assertEqual(self.poller.interval_ms(), 15 * 60 * 1000)

    def test_an_interval_longer_than_a_timer_can_hold_does_not_raise(self):
        """It kept the window from opening (issue #491)."""
        self.config.set('update.check_interval_min', 35792)
        self.poller.start()
        self.assertEqual(self.poller._timer.interval(), 35791 * 60 * 1000)
        self.poller.stop()

    def test_available_arrives_on_the_ui_thread(self):
        fn = self._check(CheckResult(info=_info(), etag='"abc"'))
        fn.assert_called_once_with('0.14.2', None, None, channel='stable')
        self.assertEqual([i.version for i in self.available], ['9.9.9'])
        self.assertIs(self.threads[0], _app.thread())
        self.assertEqual(self.outcomes[-1], 'update check: 9.9.9 available')

    def test_not_modified_changes_nothing_and_sends_the_etag(self):
        self._check(CheckResult(info=_info(), etag='"abc"'))
        fn = self._check_tick(CheckResult(not_modified=True))
        fn.assert_called_once_with('0.14.2', None, '"abc"', channel='stable')
        self.assertEqual(len(self.available), 1)
        self.assertEqual(self.gone, [])
        self.assertEqual(self.outcomes[-1], 'update check: not modified')

    def _check_tick(self, result):
        """A scheduled tick (the ETag kept), unlike check_now()."""
        seen = len(self.outcomes)
        with patch.object(update_check, 'check_for_update',
                          return_value=result) as fn:
            self.poller._tick()
            self.assertTrue(_pump(lambda: len(self.outcomes) > seen))
        return fn

    def test_a_newer_release_is_offered_again(self):
        self._check(CheckResult(info=_info('9.9.9')))
        self._check_tick(CheckResult(info=_info('9.9.10')))
        self.assertEqual([i.version for i in self.available], ['9.9.9', '9.9.10'])

    def test_nothing_newer_after_an_offer_is_gone(self):
        self._check(CheckResult(info=_info()))
        self._check_tick(CheckResult())
        self.assertEqual(self.gone, [True])
        # And only once: a further up-to-date check says nothing new
        self._check_tick(CheckResult())
        self.assertEqual(self.gone, [True])

    def test_skipped_version_is_passed_to_the_check(self):
        self.config.set('update.skip_version', '9.9.9')
        fn = self._check(CheckResult())
        fn.assert_called_once_with('0.14.2', '9.9.9', None, channel='stable')

    def test_the_configured_channel_is_passed_to_the_check(self):
        self.config.set('update.channel', 'beta')
        fn = self._check(CheckResult())
        fn.assert_called_once_with('0.14.2', None, None, channel='beta')
        self.config.set('update.channel', 'junk')
        fn = self._check(CheckResult())
        fn.assert_called_once_with('0.14.2', None, None, channel='stable')

    def test_a_channel_change_sends_no_etag(self):
        # The channels ask different endpoints (issue #134); a Settings
        # save, the only way the channel changes, restarts the poller
        self._check(CheckResult(etag='"stable-1"'))
        self.config.set('update.channel', 'beta')
        self.poller.start()
        fn = self._check_tick(CheckResult(etag='"beta-1"'))
        fn.assert_called_once_with('0.14.2', None, None, channel='beta')

    def test_leaving_beta_withdraws_its_offer_at_once(self):
        # Not when the first Stable check succeeds: offline or rate limited,
        # that may be an hour or never, and one click would install the beta
        self.config.set('update.channel', 'beta')
        self._check(CheckResult(info=_info('0.15.0')))
        self.config.set('update.channel', 'stable')
        self.poller.start()   # what a Settings save does
        self.assertEqual(self.gone, [True])
        self._check(CheckResult(error='timed out'))
        self.assertEqual(self.gone, [True])
        self.assertEqual(len(self.available), 1)

    def test_a_restart_on_the_same_channel_keeps_the_offer(self):
        self._check(CheckResult(info=_info('0.15.0')))
        self.poller.start()
        self.assertEqual(self.gone, [])

    def test_rate_limit_wait_skips_the_next_tick(self):
        self._check(CheckResult(error='rate limited (403)',
                                retry_at=time.time() + 600))
        with patch.object(update_check, 'check_for_update',
                          return_value=CheckResult(info=_info())) as fn:
            self.poller._tick()
            _pump(lambda: False, timeout=0.3)
            # Nor for the user's own request (issue #450): GitHub would
            # refuse it, and the schedule's checks with it for longer
            self.poller.check_now()
            _pump(lambda: False, timeout=0.3)
        fn.assert_not_called()
        self.assertEqual(self.available, [])
        self.poller._wait_until = time.time() - 1
        self._check(CheckResult(info=_info()))
        self.assertEqual(len(self.available), 1)

    def test_a_failure_reports_and_changes_nothing(self):
        self._check(CheckResult(error='timed out'))
        self.assertEqual(self.available, [])
        self.assertEqual(self.gone, [])
        self.assertIn('timed out', self.poller.last_outcome)

    def test_stop_drops_a_late_result(self):
        gate = threading.Event()

        def slow(*_args, **_kwargs):
            gate.wait(5)
            return CheckResult(info=_info())

        with patch.object(update_check, 'check_for_update', side_effect=slow):
            self.poller.start()
            self.poller.check_now()
            self.poller.stop()
            gate.set()
            _pump(lambda: False, timeout=0.5)
        self.assertEqual(self.available, [])
        self.assertEqual(self.outcomes, [])

    def test_download_reports_progress_and_ready(self):
        src = Path(self.tmp.name) / 'setup.exe'
        src.write_bytes(b'installer-bytes')
        self.assertTrue(self.poller.download(_info(
            installer_url=src.as_uri(), installer_name='esolog-test-setup.exe',
            installer_size=15,
            installer_sha256=hashlib.sha256(b'installer-bytes').hexdigest())))
        self.assertTrue(_pump(lambda: self.ready or self.failed))
        self.assertEqual(self.failed, [])
        self.assertTrue(self.ready[0].endswith('esolog-test-setup.exe'))
        self.assertEqual(Path(self.ready[0]).read_bytes(), b'installer-bytes')
        self.assertEqual(self.progress[0], ('Downloading esolog-test-setup.exe', 0, 0))
        self.assertEqual(self.progress[-1], ('Downloading esolog-test-setup.exe', 1, 1))
        Path(self.ready[0]).unlink()

    def test_download_failure_reports(self):
        missing = (Path(self.tmp.name) / 'missing.exe').as_uri()
        self.assertTrue(self.poller.download(_info(
            installer_url=missing, installer_name='esolog-test-missing.exe')))
        self.assertTrue(_pump(lambda: self.ready or self.failed))
        self.assertEqual(self.ready, [])
        self.assertIn('download failed', self.failed[0])

    def test_a_download_unlike_the_offer_is_never_ready(self):
        """Issue #387: the offer's size and its checksum each refuse a file,
        which is deleted, and the reason says what to do."""
        src = Path(self.tmp.name) / 'setup.exe'
        src.write_bytes(b'installer-bytes')
        dest = Path(tempfile.gettempdir()) / 'esolog-test-damaged.exe'
        for unlike in ({'installer_size': 16}, {'installer_sha256': '0' * 64}):
            self.failed.clear()
            self.assertTrue(self.poller.download(_info(
                installer_url=src.as_uri(), installer_name=dest.name, **unlike)))
            self.assertTrue(_pump(lambda: self.ready or self.failed))
            self.assertEqual(self.ready, [], unlike)
            self.assertIn('download was damaged', self.failed[0])
            self.assertIn('try again', self.failed[0])
            self.assertFalse(dest.exists(), unlike)

    def test_download_refused_while_busy(self):
        gate = threading.Event()

        def slow(*_args, **_kwargs):
            gate.wait(5)
            return CheckResult()

        with patch.object(update_check, 'check_for_update', side_effect=slow):
            self.poller.start()
            self.poller.check_now()
            self.assertFalse(self.poller.download(_info()))
            gate.set()
            _pump(lambda: self.outcomes)


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestWhatTheLastCheckFound(unittest.TestCase):
    """UpdatePoller.state(), which About shows, and a check it asks for
    (issue #450)."""

    def setUp(self):
        _ensure_app()
        self.tmp = tempfile.TemporaryDirectory()
        from app_config import AppConfig
        self.config = AppConfig(path=Path(self.tmp.name) / 'config.json')
        from gui.update_poller import UpdatePoller
        self.poller = UpdatePoller(self.config, '0.14.2')
        self.changes = []
        self.poller.state_changed.connect(lambda: self.changes.append(self.poller.state()))
        self.gate = threading.Event()
        self.gate.set()
        self.result = CheckResult()
        self.requests = []
        for patcher in (patch('gui.update_poller.FIRST_CHECK_MS', 10 * 60 * 1000),
                        patch.object(update_check, 'check_for_update', self._answer)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.gate.set()
        self.poller.stop()
        self.poller.deleteLater()
        _app.processEvents()
        self.tmp.cleanup()

    def _answer(self, version, skip, etag, channel):
        self.requests.append((etag, channel))
        result = self.result
        self.gate.wait(5)
        return result

    def _check(self, result=None):
        self.result = result or CheckResult(etag='"a"')
        self.poller.check_now()
        self.assertTrue(_pump(lambda: not self.poller.state().checking))
        return self.poller.state()

    def test_nothing_is_known_before_the_first_check(self):
        self.poller.start()
        state = self.poller.state()
        self.assertIsNone(state.checked_at)
        self.assertIsNone(state.found)
        self.assertFalse(state.checking or state.failed or state.busy)
        self.assertTrue(state.automatic)

    def test_a_check_says_when_it_was_and_what_it_found(self):
        self.poller.start()
        self.changes.clear()
        before = time.time()
        state = self._check()
        self.assertGreaterEqual(state.checked_at, before)
        self.assertIsNone(state.found)
        self.assertTrue(self.changes[0].checking)
        self.assertFalse(self.changes[-1].checking)
        state = self._check(CheckResult(info=_info()))
        self.assertEqual(state.found.version, '9.9.9')
        self.assertFalse(state.skipped)

    def test_a_failure_keeps_what_the_last_good_check_said(self):
        self.poller.start()
        good = self._check(CheckResult(info=_info()))
        state = self._check(CheckResult(error='timed out'))
        self.assertTrue(state.failed)
        self.assertEqual(state.checked_at, good.checked_at)
        self.assertEqual(state.found.version, '9.9.9')
        # An unchanged reply is a good check too, of the same release
        state = self._check(CheckResult(not_modified=True))
        self.assertFalse(state.failed)
        self.assertGreater(state.checked_at, good.checked_at)
        self.assertEqual(state.found.version, '9.9.9')

    def test_a_skipped_release_is_found_and_not_offered(self):
        offered = []
        self.poller.update_available.connect(offered.append)
        self.config.set('update.skip_version', '9.9.9')
        self.poller.start()
        state = self._check(CheckResult(skipped=_info()))
        self.assertEqual(state.found.version, '9.9.9')
        self.assertTrue(state.skipped)
        self.assertEqual(offered, [])

    def test_a_check_works_with_the_automatic_ones_off(self):
        offered = []
        self.poller.update_available.connect(offered.append)
        self.config.set('update.channel', 'beta')
        state = self._check(CheckResult(info=_info()))
        self.assertEqual(self.requests, [(None, 'beta')])
        self.assertFalse(state.automatic)
        self.assertEqual(state.found.version, '9.9.9')
        self.assertEqual(len(offered), 1)
        # Once, and no schedule with it
        self.assertFalse(self.poller.is_running())
        self.assertFalse(self.poller._timer.isActive())
        self.poller._tick()
        self.assertEqual(len(self.requests), 1)

    def test_many_presses_are_one_request_at_a_time(self):
        self.poller.start()
        self.gate.clear()
        for _ in range(5):
            self.poller.check_now()
        self.assertTrue(_pump(lambda: self.requests))
        self.assertTrue(self.poller.state().checking)
        self.gate.set()
        self.assertTrue(_pump(lambda: not self.poller.state().checking))
        self.assertEqual(len(self.requests), 1)

    def test_a_press_after_a_check_costs_github_nothing(self):
        """The ETag goes with it: an unchanged release is answered 304,
        which does not count against the hour's 60 requests."""
        self.poller.start()
        self._check(CheckResult(etag='"a"'))
        self._check(CheckResult(not_modified=True))
        self.assertEqual([etag for etag, _channel in self.requests], [None, '"a"'])

    def test_a_limit_says_until_when(self):
        self.poller.start()
        until = time.time() + 600
        state = self._check(CheckResult(error='rate limited (403)', retry_at=until))
        self.assertTrue(state.failed)
        self.assertAlmostEqual(state.limited_until, until, delta=1)
        self.poller.check_now()
        self.assertFalse(self.poller.state().checking)
        self.assertEqual(len(self.requests), 1)
        self.poller._wait_until = time.time() - 1
        self.assertIsNone(self.poller.state().limited_until)

    def test_a_skip_during_a_check_does_not_leave_it_checking(self):
        self.poller.start()
        self.gate.clear()
        self.result = CheckResult(info=_info())
        self.poller._tick()
        self.poller.skips_changed()
        self.gate.set()
        self.assertTrue(_pump(lambda: self.changes and not self.changes[-1].checking),
                        'nobody was told that the check ended')
        self.assertIsNone(self.poller.state().found)

    def test_a_press_during_a_check_from_before_a_skip_is_answered(self):
        """That check's result is dropped, so another is made for the press."""
        self.poller.start()
        self.gate.clear()
        self.poller.check_now()
        self.assertTrue(_pump(lambda: self.requests))
        self.poller.skips_changed()
        self.poller.check_now()
        self.gate.set()
        self.assertTrue(_pump(lambda: self.poller.state().checked_at is not None))
        self.assertEqual(len(self.requests), 2)

    def test_a_skip_during_a_check_the_user_asked_for_is_followed_by_one(self):
        """In About, the notes of the release found before are open while the
        check runs, and Check is greyed: it cannot be pressed again."""
        self.poller.start()
        self.gate.clear()
        self.poller.check_now()
        self.assertTrue(_pump(lambda: self.requests))
        self.poller.skips_changed()
        self.gate.set()
        self.assertTrue(_pump(lambda: self.poller.state().checked_at is not None))
        self.assertEqual(len(self.requests), 2)
        # The schedule's own waits for its next turn, as before
        self.gate.clear()
        self.poller._tick()
        self.assertTrue(_pump(lambda: len(self.requests) == 3))
        self.poller.skips_changed()
        self.gate.set()
        self.assertTrue(_pump(lambda: not self.poller.state().checking))
        _pump(lambda: False, timeout=0.2)
        self.assertEqual(len(self.requests), 3)

    def test_a_failure_is_the_channels_it_was_on(self):
        self._check(CheckResult(error='timed out'))   # the automatic checks off
        self.assertTrue(self.poller.state().failed)
        self.config.set('update.channel', 'beta')
        self.poller.stop()                            # what a Settings save does
        self.assertFalse(self.poller.state().failed)

    def test_what_one_channel_said_is_not_shown_for_the_other(self):
        self.config.set('update.channel', 'beta')
        self.poller.start()
        self._check(CheckResult(info=_info()))
        self.config.set('update.channel', 'stable')
        self.poller.start()
        state = self.poller.state()
        self.assertIsNone(state.found)
        self.assertIsNone(state.checked_at)
        self.assertEqual(state.channel, 'stable')

    def test_turning_the_checks_off_ends_the_state_of_a_running_one(self):
        self.poller.start()
        self.gate.clear()
        self.poller.check_now()
        self.poller.stop()
        self.assertFalse(self.changes[-1].checking)
        self.assertFalse(self.changes[-1].automatic)

    def test_a_download_shows_until_it_has_ended(self):
        def download_file(*_args, **_kwargs):
            self.gate.wait(5)
            return update_check.DOWNLOAD_FAILED

        self.gate.clear()
        with patch.object(update_check, 'download_file', download_file):
            self.assertTrue(self.poller.download(_info(installer_name='esolog-test.exe')))
            self.assertEqual(self.changes[-1].downloading, '9.9.9')
            self.assertTrue(self.changes[-1].busy)
            self.poller.give_up_download()
            # Nothing is downloading any more, but its thread has not ended
            # and no other download can start
            self.assertIsNone(self.changes[-1].downloading)
            self.assertTrue(self.changes[-1].busy)
            self.gate.set()
            self.assertTrue(_pump(lambda: not self.changes[-1].busy))

    def test_leaving_the_channel_ends_a_download_nobody_offered(self):
        """One started from About with the checks off, or of a skipped
        version, is on no toolbar button; it goes with the channel all the
        same."""
        def download_file(*_args, **_kwargs):
            self.gate.wait(5)
            return update_check.DOWNLOAD_FAILED

        self.gate.clear()
        self.config.set('update.channel', 'beta')
        with patch.object(update_check, 'download_file', download_file):
            self.poller.download(_info(installer_name='esolog-test.exe'))
            self.poller.start()   # Settings saved on the same channel
            self.assertEqual(self.poller.state().downloading, '9.9.9')
            self.config.set('update.channel', 'stable')
            self.poller.start()
            self.assertIsNone(self.poller.state().downloading)
            self.gate.set()
            self.assertTrue(_pump(lambda: not self.poller.state().busy))


if __name__ == '__main__':
    unittest.main()
