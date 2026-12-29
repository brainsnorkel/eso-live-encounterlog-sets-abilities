#!/usr/bin/env python3
"""What ends an update that is still downloading (offscreen, issue #389).

Through the window, the poller and download_file, against a local server
that sends half a file and holds the rest until the test lets it go. Only
the check against GitHub and the start of the installer are stand-ins.
"""

import hashlib
import http.server
import os
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import update_check
from tests.unit.test_gui import HAVE_QT, GuiTestCase, _ensure_app
from update_check import CheckResult, UpdateInfo

PAYLOAD = os.urandom(1024 * 1024)   # four of download_file's chunks
NAME = 'esolog-tail-windows-setup-9.9.9.exe'


class _HeldServer(http.server.ThreadingHTTPServer):
    """Sends half the payload at once and the rest when the request's gate
    opens, its last quarter not before ``last_quarter`` is set; a request
    beyond the gates given is not held."""

    def __init__(self):
        # As it is made a server looks up this machine's full name, which it
        # has no use for here. The first look-up of a run took 35 s on
        # GitHub's macOS runners (issue #519)
        with patch('socket.getfqdn', return_value='localhost'):
            super().__init__(('127.0.0.1', 0), _HeldReply)
        self.gates = []
        self.last_quarter = threading.Event()
        self.last_quarter.set()
        self.requests = 0


class _HeldReply(http.server.BaseHTTPRequestHandler):

    def do_GET(self):
        number = self.server.requests
        self.server.requests += 1
        self.send_response(200)
        self.send_header('Content-Length', str(len(PAYLOAD)))
        self.end_headers()
        half, last = len(PAYLOAD) // 2, len(PAYLOAD) * 3 // 4
        try:
            self.wfile.write(PAYLOAD[:half])
            if number < len(self.server.gates):
                self.server.gates[number].wait(10)
            self.wfile.write(PAYLOAD[half:last])
            self.server.last_quarter.wait(10)
            self.wfile.write(PAYLOAD[last:])
        except OSError:
            pass   # the app hung up on a download it gave up

    def log_message(self, *_args):
        pass


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestUpdateInProgress(GuiTestCase):

    def setUp(self):
        super().setUp()
        self.app = _ensure_app()
        self.gate = threading.Event()
        self.server = _HeldServer()
        self.server.gates.append(self.gate)
        # Looked at every 10 ms for the shutdown, which waits for the next look:
        # the half second of the default was most of each test (issue #519)
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.info = UpdateInfo(
            version='9.9.9', tag='v9.9.9', notes='', page_url='', installer_name=NAME,
            installer_url=f'http://127.0.0.1:{self.server.server_port}/{NAME}',
            installer_size=len(PAYLOAD),
            installer_sha256=hashlib.sha256(PAYLOAD).hexdigest())
        # The temp folder of the download, so what is left in it can be seen
        self.temp = self.dir / 'temp'
        self.temp.mkdir()
        self.file = self.temp / NAME
        self.checks = 0
        for patcher in (patch('gui.main_window.HAS_INSTALLER', True),
                        # No check of the schedule's own in the middle of a test
                        patch('gui.update_poller.FIRST_CHECK_MS', 10 * 60 * 1000),
                        patch.object(tempfile, 'gettempdir', return_value=str(self.temp)),
                        patch.object(update_check, 'check_for_update', self._check)):
            patcher.start()
            self.addCleanup(patcher.stop)
        popen = patch('subprocess.Popen')
        self.popen = popen.start()
        self.addCleanup(popen.stop)

        from gui.main_window import MainWindow
        self.config.set('update.check_enabled', True)
        self.win = MainWindow(self.config)
        self.win.worker_thread.quit()
        self.win.worker_thread.wait(3000)
        self.real_close = self.win.close
        self.closed = []
        self.win.close = lambda: self.closed.append(True)
        self.poller = self.win.update_poller

    def tearDown(self):
        self.gate.set()
        self.server.last_quarter.set()
        self.real_close()
        self._wait(lambda: not self._threads())
        super().tearDown()

    def _check(self, *_args, **_kwargs):
        self.checks += 1
        return CheckResult(info=self.info)

    def _wait(self, until, timeout=5.0):
        end = time.time() + timeout
        while time.time() < end:
            self.app.processEvents()
            if until():
                return True
            time.sleep(0.005)
        return until()

    @staticmethod
    def _threads():
        return [t for t in threading.enumerate() if t.name == 'esolog-update-download']

    def _settle(self):
        """The server sends the rest; every download thread ends and reports."""
        self.gate.set()
        self.assertTrue(self._wait(lambda: not self._threads()), 'a download never ended')
        self._wait(lambda: False, timeout=0.1)

    def _bar(self):
        return self.win.progress_bar.isVisibleTo(self.win)

    def _offer(self):
        self.poller.check_now()
        self.assertTrue(self._wait(self.win.update_button.isEnabled))

    def _start_download(self):
        """Offered and clicked, with half the file here and the bar showing it."""
        self._offer()
        self.win.update_button.click()
        self.assertTrue(self._wait(
            lambda: self._bar() and self.win.progress_bar.value() == 500))

    def _save_settings(self, **changes):
        before = self.win._update_settings_key()
        for key, value in changes.items():
            self.config.set(f'update.{key}', value)
        self.win._apply_update_settings(before)

    def _assert_given_up(self):
        """No bar from the moment it was given up, and once the rest of the
        file has come nothing is installed, shown or left behind."""
        self.assertFalse(self._bar())
        self.assertNotIn('Downloading', self.win.statusBar().currentMessage())
        self._settle()
        self.popen.assert_not_called()
        self.assertEqual(self.closed, [])
        self.assertFalse(self._bar())
        self.assertNotIn('Update', self.win.statusBar().currentMessage())
        self.assertFalse(self.file.exists())

    def test_a_version_skipped_while_it_downloads_is_not_installed(self):
        from gui.update_popup import SKIP_HREF, UpdateNotesPopup
        self._start_download()
        self.win._show_update_notes()
        self.app.processEvents()
        popup = next(w for w in self.app.topLevelWidgets() if isinstance(w, UpdateNotesPopup))
        popup._on_link(SKIP_HREF)
        self._assert_given_up()
        self.assertFalse(self.win.update_action.isVisible())

    def test_a_version_about_fetched_ends_with_a_skip_too(self):
        """No toolbar button offers it: it was skipped once already, then
        updated to from About (issue #450)."""
        self.config.set('update.skip_version', '9.9.9')
        self.win._start_update(self.info)
        self.assertTrue(self._wait(
            lambda: self._bar() and self.win.progress_bar.value() == 500))
        self.assertIsNone(self.win._update)
        self.win._skip_update('9.9.8')     # another version's notes
        self.assertEqual(self.poller.state().downloading, '9.9.9')
        self.win._skip_update('9.9.9')
        self._assert_given_up()

    def test_a_download_given_up_does_not_run_to_its_end(self):
        """It stops at the next chunk: the server still holds the last
        quarter when the thread ends."""
        self.server.last_quarter.clear()
        self._start_download()
        self.win._skip_update('9.9.9')
        self._assert_given_up()
        self.assertFalse(self.server.last_quarter.is_set())

    def test_progress_on_its_way_does_not_bring_the_bar_back(self):
        """Sent by the thread before the skip, read by the window after it."""
        sent = threading.Event()

        def download_file(_url, _path, progress, **_expected):
            progress(1, 2)
            sent.set()
            self.gate.wait(5)
            return update_check.DOWNLOAD_FAILED

        self._offer()
        with patch.object(update_check, 'download_file', download_file):
            self.win.update_button.click()
            self.assertTrue(sent.wait(5))   # no event is handled meanwhile
            self.win._skip_update('9.9.9')
            self._wait(lambda: False, timeout=0.1)
            self._assert_given_up()

    def test_turning_the_checks_off_ends_the_download(self):
        self._start_download()
        self._save_settings(check_enabled=False)
        self._assert_given_up()

    def test_leaving_the_channel_ends_the_download(self):
        """The offer is withdrawn (issue #134), and what it was fetching goes
        with it: someone who leaves Beta must not be given the beta."""
        self._save_settings(channel='beta')
        self._start_download()
        self._save_settings(channel='stable')
        self._assert_given_up()

    def test_a_second_download_waits_for_the_first_to_end(self):
        """Both would write the one path in the temp folder."""
        self._start_download()
        self._save_settings(channel='beta')
        self._offer()                      # checks go on, and offer it again
        self.win.update_button.click()     # the first is still held by the server
        self.assertEqual(len(self._threads()), 1)
        self.assertIn('try again in a moment', self.win.statusBar().currentMessage())
        self.assertTrue(self.win.update_button.isEnabled())
        self._settle()
        self.popen.assert_not_called()
        self.win.update_button.click()
        self.assertTrue(self._wait(lambda: self.popen.called))
        self.popen.assert_called_once_with([str(self.file)], close_fds=True)
        self.assertEqual(self.file.read_bytes(), PAYLOAD)
        self.assertEqual(self.closed, [True])

    def test_settings_saved_on_the_same_channel_leave_the_download_alone(self):
        """A save with the checks on forgets a skipped version, which restarts
        the checks but takes nothing back: the update clicked goes on."""
        self.config.set('update.skip_version', '9.9.8')
        self._start_download()
        self._save_settings(skip_version=None)
        checks = self.checks
        self.poller.check_now()            # no check beside a download
        self._wait(lambda: False, timeout=0.1)
        self.assertEqual(self.checks, checks)
        self.assertFalse(self.win.update_button.isEnabled())
        self._settle()
        self.popen.assert_called_once()
        self.assertEqual(self.closed, [True])
        self.assertEqual(self.server.requests, 1)

    def test_given_up_after_the_last_byte_is_still_given_up(self):
        """The file is whole and checked, its report waiting for the UI
        thread, when the version is skipped."""
        self._start_download()
        self.gate.set()
        for thread in self._threads():
            thread.join(5)                 # no event is handled meanwhile
        self.assertTrue(self.file.exists())
        self.win._skip_update('9.9.9')
        self._assert_given_up()

    def test_closing_the_app_keeps_the_installer_it_handed_over(self):
        """Closing stops the poller, which gives up a download in progress;
        one that has been handed over is no longer in progress, and the
        installer is running from its file."""
        self._start_download()
        self._settle()
        self.popen.assert_called_once()
        self.poller.stop()
        self._wait(lambda: False, timeout=0.1)
        self.assertEqual(self.file.read_bytes(), PAYLOAD)


if __name__ == '__main__':
    unittest.main()
