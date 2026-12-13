#!/usr/bin/env python3
"""What skipping a version does to the checks (offscreen, issue #398).

Through the window, the poller and check_for_update. Only GitHub's two
endpoints are stand-ins; they answer 304 to the ETag of a list that has not
changed, as GitHub does, and can hold an answer back.
"""

import threading
import time
import unittest
from unittest.mock import patch

import update_check
from tests.unit.test_gui import HAVE_QT, GuiTestCase, _ensure_app
from update_check import FetchResult


def _release(version):
    return {'tag_name': f'v{version}', 'prerelease': True, 'assets': [
        {'name': f'esolog-tail-{kind}-{version}{suffix}', 'browser_download_url': 'u'}
        for kind, suffix in (('windows-setup', '.exe'), ('linux-x86_64', '.tar.gz'),
                             ('macos-arm64', '.zip'))]}


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestSkippedVersions(GuiTestCase):

    def setUp(self):
        super().setUp()
        self.app = _ensure_app()
        self.releases = [_release('99.9.9'), _release('99.9.8'), _release('99.9.7'),
                         _release('0.0.1')]
        self.answers = threading.Event()   # cleared: an answer is held back
        self.answers.set()
        self.etags = []
        self.limited_until = None          # set: GitHub refuses until then
        # No check of the schedule's own in the middle of a test: three
        # seconds is not long on a busy machine
        for patcher in (patch('gui.update_poller.FIRST_CHECK_MS', 10 * 60 * 1000),
                        patch.object(update_check, 'fetch_releases', self._fetch_releases),
                        patch.object(update_check, 'fetch_latest_release', self._fetch_latest)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.config.set('update.check_enabled', True)
        self.config.set('update.channel', 'beta')
        self.windows = []

    def tearDown(self):
        self.answers.set()
        for window in self.windows:
            window.close()
        super().tearDown()

    def _answer(self, etag, **body):
        self.etags.append(etag)
        tag = '"' + ' '.join(r['tag_name'] for r in self.releases) + '"'
        self.answers.wait(5)
        if self.limited_until:
            return FetchResult(retry_at=self.limited_until, error='rate limited (429)')
        if etag == tag:
            return FetchResult(not_modified=True, etag=etag)
        return FetchResult(etag=tag, **body)

    def _fetch_releases(self, etag=None):
        return self._answer(etag, releases=self.releases)

    def _fetch_latest(self, etag=None):
        return self._answer(etag, release={**self.releases[0], 'prerelease': False})

    def _window(self):
        """A window as at the start of the app, its first check made."""
        from gui.main_window import MainWindow
        win = MainWindow(self.config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        self.windows.append(win)
        self._next_check(win)
        return win

    def _pump(self, until, timeout=5.0):
        end = time.time() + timeout
        while time.time() < end:
            self.app.processEvents()
            if until():
                return True
            time.sleep(0.005)
        return until()

    def _next_check(self, win):
        """The check the timer would make, from request to result."""
        outcomes = []
        heard = win.update_poller.checked.connect(outcomes.append)
        win.update_poller._tick()
        self.assertTrue(self._pump(lambda: outcomes), 'the check never reported')
        win.update_poller.checked.disconnect(heard)

    def _let_the_check_end(self, win):
        """One held back, whose result may be dropped without a report."""
        self.answers.set()
        self.assertTrue(self._pump(lambda: not win.update_poller._checking))

    def _offered(self, win):
        return win._update.version if win._update is not None else None

    def _skip(self, win, version):
        self.assertEqual(self._offered(win), version)
        win._skip_update(version)
        self.assertIsNone(self._offered(win))

    def test_beta_offers_the_release_below_a_skipped_one_at_the_next_check(self):
        """The maintainer's decision of 2026-12-14: a bad beta skipped does
        not hide a good one. The list has not changed, so a conditional
        request would be answered 304 and say nothing."""
        win = self._window()
        self._skip(win, '99.9.9')
        self._next_check(win)
        self.assertEqual(self._offered(win), '99.9.8')
        # And the checks are conditional again after that one
        self._next_check(win)
        self.assertIsNotNone(self.etags[-1])

    def test_a_second_skip_does_not_bring_the_first_back(self):
        win = self._window()
        self._skip(win, '99.9.9')
        self._next_check(win)
        self._skip(win, '99.9.8')
        self._next_check(win)
        self._skip(win, '99.9.7')
        self._next_check(win)
        # All three, and 0.0.1 is older than the app
        self.assertIsNone(self._offered(win))

    def test_skips_outlast_the_app(self):
        from app_config import AppConfig
        win = self._window()
        self._skip(win, '99.9.9')
        self._next_check(win)
        self._skip(win, '99.9.8')
        self.config = AppConfig(path=self.config.path)   # as the next start reads it
        self.assertEqual(self._offered(self._window()), '99.9.7')

    def test_a_skip_saved_by_an_older_version_still_holds(self):
        """Up to 0.59.0 the setting held one version."""
        self.config.set('update.skip_version', '99.9.9')
        win = self._window()
        self.assertEqual(self._offered(win), '99.9.8')
        self._skip(win, '99.9.8')
        self._next_check(win)
        self.assertEqual(self._offered(win), '99.9.7')

    def test_a_check_running_at_the_skip_does_not_offer_it_again(self):
        for channel in ('beta', 'stable'):
            self.config.set('update.channel', channel)
            self.config.set('update.skip_version', None)
            win = self._window()
            self.releases = [_release('99.9.9'), _release('99.9.8'), _release('0.0.2')]
            self.answers.clear()
            win.update_poller._tick()      # asked before the skip
            self._skip(win, '99.9.9')
            self._let_the_check_end(win)
            self.assertIsNone(self._offered(win), channel)
            self._next_check(win)
            self.assertEqual(self._offered(win), {'beta': '99.9.8', 'stable': None}[channel])
            self.releases = [_release('99.9.9'), _release('99.9.8')]

    def test_a_check_dropped_by_a_skip_still_tells_of_a_rate_limit(self):
        win = self._window()
        self.answers.clear()
        win.update_poller._tick()          # asked before the skip
        self.limited_until = time.time() + 600
        self._skip(win, '99.9.9')
        self._let_the_check_end(win)
        asked = len(self.etags)
        win.update_poller._tick()
        self._pump(lambda: False, timeout=0.1)
        self.assertEqual(len(self.etags), asked)

    def test_no_check_is_made_straight_after_a_skip(self):
        """One may be due the next second, and would put another version
        where the button just was. The next is a whole interval away."""
        win = self._window()
        win.update_poller._first.start(30)
        win.update_poller._timer.start(30)
        asked = len(self.etags)
        self._skip(win, '99.9.9')
        self._pump(lambda: False, timeout=0.3)
        self.assertEqual(len(self.etags), asked)
        self.assertIsNone(self._offered(win))
        self.assertTrue(win.update_poller._timer.isActive())
        self.assertEqual(win.update_poller._timer.interval(), win.update_poller.interval_ms())

    def test_a_skip_with_the_checks_off_does_not_start_them(self):
        win = self._window()
        win.update_poller.stop()
        win.update_poller.skips_changed()
        self.assertFalse(win.update_poller._timer.isActive())

    def test_settings_saved_with_the_checks_on_forget_every_skip(self):
        win = self._window()
        self._skip(win, '99.9.9')
        self._next_check(win)
        self._skip(win, '99.9.8')
        before = win._update_settings_key()
        self.config.set('update.skip_version', None)   # what the dialog's save does
        win._apply_update_settings(before)
        self._next_check(win)
        self.assertEqual(self._offered(win), '99.9.9')


if __name__ == '__main__':
    unittest.main()
