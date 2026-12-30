#!/usr/bin/env python3
"""The pane before the first fight (issue #191), offscreen: what the app is
doing, when Encounter.log was last archived, the Recent activity link with
the newest archives and splits under it, and a click on one of them running
Open log for review."""

import html
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

FIXTURE_LOG = Path(__file__).parent.parent / 'fixtures' / 'golden_fight.log'

_app = None


def _ensure_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _file(path: Path, when: datetime, data: bytes = b"x" * 2048) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    os.utime(path, (when.timestamp(), when.timestamp()))
    return path


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class EmptyStateTestCase(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.log = self.dir / 'Encounter.log'
        self.splits = self.dir / 'splits'
        self.splits.mkdir()
        from app_config import AppConfig
        self.config = AppConfig(path=self.dir / 'config.json')
        self.config.set('log_path', str(self.log))
        self.config.set('split.dir', str(self.splits))
        self.config.set('update.check_enabled', False)

    def tearDown(self):
        self.tmp.cleanup()

    def _window(self):
        from gui.main_window import MainWindow
        win = MainWindow(self.config)
        # Stop the real worker thread; tests drive slots directly
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        return win

    def _archives(self):
        """Two archives beside the log: the newer made on 2 Nov."""
        older = _file(self.dir / 'Encounter-261027194400.zip', datetime(2026, 10, 27, 21, 14))
        newer = _file(self.dir / 'Encounter-261102204800.zip', datetime(2026, 11, 2, 21, 0))
        return older, newer

    def _split_files(self):
        """Three splits, one zipped, and a temp split still being written."""
        import split_retention
        plain = self.splits / '261102195454-Lucent-Citadel-vet.log'
        plain.write_bytes(FIXTURE_LOG.read_bytes())
        _file(self.splits / '261101150312-Grahtwood.log', datetime(2026, 11, 1, 16, 0))
        zipped_src = self.splits / '261031205111-Moon-Hunter-Keep.log'
        zipped_src.write_bytes(FIXTURE_LOG.read_bytes())
        split_retention.zip_split(zipped_src)
        _file(self.splits / '261102204837-temp.log', datetime(2026, 11, 2, 20, 48))
        return plain, self.splits / (zipped_src.name + '.zip')


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestEmptyPane(EmptyStateTestCase):

    def test_monitoring_names_the_newest_archive_and_offers_recent_activity(self):
        older, _newer = self._archives()
        self._split_files()
        self.log.write_text('', encoding='utf-8')
        win = self._window()
        try:
            win._on_monitoring_started(str(self.log))
            text = win._last_placeholder
            self.assertIn('Monitoring Encounter.log. Fight summaries appear here as combat ends.',
                          text)
            self.assertIn('Encounter.log was last archived at 2 Nov 2026, 21:00: '
                          'Encounter-261102204800.zip, 2 KB, ending 2 Nov 2026, 20:48.', text)
            # The lists start open: they are the proof the reader came for
            self.assertIn('Recent activity ▾', text)
            self.assertIn("href='esolog:activity/hide'", text)
            self.assertIn(older.name, text)
            self.assertIn('Lucent Citadel', text)
            self.assertEqual(win._empty_reason, 'monitoring')
            self.assertEqual(win.freshness_label.text(), 'No log file')
        finally:
            win.close()

    def test_recent_activity_opens_and_closes_in_place(self):
        older, newer = self._archives()
        plain, zipped = self._split_files()
        win = self._window()
        try:
            win._on_monitoring_started(str(self.log))
            text = win._last_placeholder
            self.assertIn('Recent activity ▾', text)
            self.assertIn("href='esolog:activity/hide'", text)
            # One table, a header row, a counting row for each group
            self.assertEqual(text.count('<table'), 1)
            self.assertIn("<th align='left'>When</th><th align='left'>File</th>"
                          "<th align='right'>Size</th><th align='left'>Note</th>", text)
            self.assertIn('<b>Archives</b>: 2, 4 KB</td>', text)
            self.assertIn('<b>Split logs</b>: 3, ', text)
            self.assertNotIn('newest five', text)
            self.assertIn('Open log for review… on the toolbar', text)
            self.assertIn('ending 2 Nov 2026, 20:48', text)
            # Archives newest first, then the splits by session, newest first
            self.assertLess(text.index(newer.name), text.index(older.name))
            self.assertLess(text.index('Lucent Citadel · Veteran'), text.index('Grahtwood'))
            self.assertLess(text.index('Grahtwood'), text.index('Moon Hunter Keep'))
            self.assertIn('zipped', text)
            self.assertNotIn('temp', text)
            # Each file's link carries its place, and its hover the path
            from gui.activity_render import REVIEW_HREF, activity_paths
            paths = activity_paths(win._activity)
            self.assertEqual(paths[:2], [newer, older])
            self.assertEqual(paths[2], plain)
            self.assertEqual(paths[4], zipped)
            for index in range(len(paths)):
                self.assertIn(f"href='{REVIEW_HREF}{index}'", text)
            self.assertEqual(win.fight_view._tooltips[f'{REVIEW_HREF}2'],
                             f'Open {plain} for review')
            # The folders are on the hovers, not the page
            self.assertNotIn(str(self.splits), text)
            win._on_activity_requested('hide')
            text = win._last_placeholder
            self.assertIn('Recent activity ▸', text)
            self.assertNotIn('<b>Archives</b>', text)
            self.assertNotIn(older.name, text)
            self.assertNotIn('on the toolbar', text)
            win._on_activity_requested('show')
            self.assertIn(older.name, win._last_placeholder)
        finally:
            win.close()

    def test_a_click_on_a_file_requests_its_review(self):
        from PySide6.QtCore import QUrl

        from gui.activity_render import ACTIVITY_HREF, REVIEW_HREF
        _older, newer = self._archives()
        plain, zipped = self._split_files()
        win = self._window()
        try:
            # Only the request is under test: no review runs
            win.request_review.disconnect(win._start_review)
            requests = []
            win.request_review.connect(lambda p, m: requests.append((p, m)))
            win._on_monitoring_started(str(self.log))
            win.fight_view.anchorClicked.emit(QUrl(f'{ACTIVITY_HREF}show'))
            self.assertTrue(win._activity_open)
            win.fight_view.anchorClicked.emit(QUrl(f'{REVIEW_HREF}2'))
            win.fight_view.anchorClicked.emit(QUrl(f'{REVIEW_HREF}4'))
            win.fight_view.anchorClicked.emit(QUrl(f'{REVIEW_HREF}0'))
            win.fight_view.anchorClicked.emit(QUrl(f'{REVIEW_HREF}99'))  # nothing there
            # The zipped split and the archive open as their one log
            self.assertEqual(requests, [(str(plain), ''), (str(zipped), ''), (str(newer), '')])
            self.assertTrue(win.statusBar().currentMessage().startswith('Loading '))
            win.fight_view.anchorClicked.emit(QUrl(f'{ACTIVITY_HREF}hide'))
            self.assertFalse(win._activity_open)
            self.assertIn('Recent activity ▸', win._last_placeholder)
        finally:
            win.close()

    def _archived_and_deleted(self, win, archive):
        """The event the archiver sends when its archive deleted the log,
        as it reaches the window before the engine reports it is waiting."""
        from engine_events import ArchiveEvent
        win._on_archive_event(ArchiveEvent(kind='completed', log_path=self.log, archive_path=archive,
                                           done_bytes=1, total_bytes=1, original_deleted=True))

    def _reviewed(self):
        """A fight to review."""
        from fight_history import FightHistoryEntry
        entry = FightHistoryEntry()
        entry.boss_name, entry.zone_name = 'Ozezan the Inferno', 'Sunspire'
        entry.timestamp, entry.duration_s = '2026-09-05 20:22:57', 20.0
        return entry

    def test_waiting_after_this_sessions_archive_says_the_log_was_archived_and_deleted(self):
        _older, newer = self._archives()
        self.config.set('archive.delete_original', True)
        win = self._window()
        try:
            self._archived_and_deleted(win, newer)
            win._on_waiting_for_log(r'C:\Users\R&D <x>\Encounter.log')
            text = win._last_placeholder
            self.assertIn('Encounter.log was archived at 2 Nov 2026, 21:00, verified and deleted, '
                          'as set in Settings. Waiting for encounters.', text)
            self.assertIn('The archive is Encounter-261102204800.zip, 2 KB, ending 2 Nov 2026, '
                          '20:48. ESO starts a fresh log the next time encounter logging is on.',
                          text)
            self.assertNotIn('Waiting for Encounter.log…', text)
            self.assertNotIn('last archived at', text)  # said once
            # Where it is looked for and how to turn logging on, as before,
            # but after the lists: a reminder now, not a fix
            self.assertIn(r'<code>C:\Users\R&amp;D &lt;x&gt;\Encounter.log</code>', text)
            self.assertIn('>Always Logging</a> (from GitHub)', text)
            self.assertIn('>Easy Stalking</a> (ESOUI or Minion)', text)
            self.assertIn('not both', text)
            self.assertIn('Recent activity ▾', text)
            self.assertLess(text.index('Recent activity'), text.index('Expected at'))
            # The status bar agrees with the pane: plain, not red
            self.assertEqual(win.freshness_label.text(),
                             'Waiting for Encounter.log (archived 2 Nov 2026, 21:00)')
            self.assertEqual(win.freshness_label.styleSheet(), '')
            win._refresh_freshness_label()  # the ticker keeps it
            self.assertIn('archived', win.freshness_label.text())
            # And with a fight to review on the pane
            win._on_review_loaded('some.log', [self._reviewed()])
            win._refresh_freshness_label()
            self.assertEqual(win.freshness_label.text(),
                             'Waiting for Encounter.log (archived 2 Nov 2026, 21:00)')
            self.assertEqual(win.freshness_label.styleSheet(), '')
        finally:
            win.close()

    def test_waiting_with_an_old_archive_waits_as_before(self):
        """An archive from an earlier run, even with the delete setting on,
        does not explain a missing log: the page waits, in red."""
        self._archives()
        self.config.set('archive.delete_original', True)
        win = self._window()
        try:
            win._on_waiting_for_log(str(self.log))
            text = win._last_placeholder
            self.assertIn('Waiting for Encounter.log…', text)
            self.assertIn('Encounter.log was last archived at 2 Nov 2026, 21:00: '
                          'Encounter-261102204800.zip', text)
            self.assertNotIn('deleted', text)
            # The advice follows the first line, the lists come after
            self.assertLess(text.index('Expected at'), text.index('Recent activity'))
            self.assertEqual(win.freshness_label.text(), 'No log file')
            self.assertIn('c62828', win.freshness_label.styleSheet())
        finally:
            win.close()

    def test_the_folders_come_from_the_log_the_engine_named(self):
        """No log path in Settings and no log on disk: the folders are the
        expected log's, not an auto-detection that finds nothing (Linux)
        or walks the Logs folder (Windows)."""
        from unittest import mock
        _older, newer = self._archives()
        self.config.set('log_path', None)
        self.config.set('split.dir', None)
        win = self._window()
        try:
            self._archived_and_deleted(win, newer)
            with mock.patch('split_retention.resolve_log', side_effect=AssertionError('searched')):
                win._on_waiting_for_log(str(self.log))
            text = win._last_placeholder
            self.assertIn('verified and deleted', text)
            self.assertEqual(win._activity.archive_dir, self.dir)
            self.assertEqual(win._activity.split_dir, self.dir)
            self.assertIn('Waiting for Encounter.log (archived', win.freshness_label.text())
        finally:
            win.close()

    def test_a_bad_href_index_is_ignored(self):
        from PySide6.QtCore import QUrl

        from gui.activity_render import REVIEW_HREF, review_index_from_href
        self.assertIsNone(review_index_from_href(f'{REVIEW_HREF}²'))
        win = self._window()
        try:
            win.request_review.disconnect(win._start_review)
            requests = []
            win.request_review.connect(lambda p, m: requests.append((p, m)))
            win._on_monitoring_started(str(self.log))
            win.fight_view.anchorClicked.emit(QUrl(f'{REVIEW_HREF}²'))
            self.assertEqual(requests, [])
        finally:
            win.close()

    def test_nothing_archived_and_no_splits_shows_no_link(self):
        win = self._window()
        try:
            win._on_monitoring_started(str(self.log))
            text = win._last_placeholder
            self.assertIn('Monitoring Encounter.log.', text)
            self.assertNotIn('archived', text)
            self.assertNotIn('Recent activity', text)
            win._on_waiting_for_log('')
            text = win._last_placeholder
            self.assertIn('Waiting for Encounter.log…', text)
            # No folder of the game's was found: where it was looked for
            from esolog_tail import log_places
            self.assertIn('Looked for in:', text)
            self.assertNotIn('Expected at', text)
            for place in log_places():
                self.assertIn(html.escape(str(place)), text)
            self.assertNotIn('Recent activity', text)
        finally:
            win.close()

    def test_an_archive_just_made_goes_on_the_page(self):
        from engine_events import ArchiveEvent
        win = self._window()
        try:
            win._on_monitoring_started(str(self.log))
            self.assertNotIn('archived', win._last_placeholder)
            made = _file(self.dir / 'Encounter-261103090000.zip', datetime(2026, 11, 3, 9, 1))
            win._on_archive_event(ArchiveEvent(kind='completed', log_path=self.log,
                                               archive_path=made, done_bytes=1, total_bytes=1))
            text = win._last_placeholder
            self.assertIn('Encounter.log was last archived at 3 Nov 2026, 09:01: '
                          'Encounter-261103090000.zip', text)
            self.assertIn('Recent activity ▾', text)
        finally:
            win.close()

    def test_back_to_live_with_no_fights_names_the_archive(self):
        self._archives()
        win = self._window()
        try:
            win._exit_review()
            text = win._last_placeholder
            self.assertIn('Back to live monitoring. No fight has ended in this session yet.', text)
            self.assertIn('Encounter.log was last archived at 2 Nov 2026, 21:00:', text)
            self.assertEqual(win._empty_reason, 'back')
        finally:
            win.close()

    def test_back_to_live_with_no_fights_and_no_log_waits_for_it(self):
        """Issue #196: Back to live while the engine waits for the log
        draws the waiting page, where 'Back to live monitoring' said a log
        was being monitored."""
        win = self._window()
        try:
            win._on_waiting_for_log(str(self.log))
            win._on_review_loaded('some.log', [self._reviewed()])
            win._exit_review()
            text = win._last_placeholder
            self.assertIn('Waiting for Encounter.log…', text)
            self.assertIn(f'<code>{html.escape(str(self.log))}</code>', text)
            self.assertNotIn('Back to live monitoring', text)
            self.assertEqual(win._empty_reason, 'waiting')
            # Monitoring again: Back to live is back to the log
            win._on_monitoring_started(str(self.log))
            win._on_review_loaded('some.log', [self._reviewed()])
            win._exit_review()
            self.assertEqual(win._empty_reason, 'back')
        finally:
            win.close()

    def test_a_review_open_as_the_apps_archive_deletes_the_log(self):
        """Issue #196: the review stays on the pane, and the bar still
        says the log was archived, from an archive made since the page
        last listed the folder."""
        self.config.set('archive.delete_original', True)
        win = self._window()
        try:
            win._on_monitoring_started(str(self.log))
            win._on_review_loaded('some.log', [self._reviewed()])
            _older, newer = self._archives()
            self._archived_and_deleted(win, newer)
            win._on_waiting_for_log(str(self.log))
            self.assertTrue(win.fight_view.toPlainText().startswith('Ozezan the Inferno'))
            self.assertEqual(win.freshness_label.text(),
                             'Waiting for Encounter.log (archived 2 Nov 2026, 21:00)')
            self.assertEqual(win.freshness_label.styleSheet(), '')
            win._refresh_freshness_label()  # the ticker keeps it
            self.assertIn('archived', win.freshness_label.text())
            # Back to live: the page says it too
            win._exit_review()
            self.assertIn('Encounter.log was archived at 2 Nov 2026, 21:00, verified and deleted',
                          win._last_placeholder)
            self.assertEqual(win.freshness_label.text(),
                             'Waiting for Encounter.log (archived 2 Nov 2026, 21:00)')
        finally:
            win.close()

    def test_the_log_going_away_leaves_the_fight_read_on_the_pane(self):
        """Issue #199: the app's archive deletes the log mid-session (Archive
        now, with the original deleted) while the reader is on a fight. The
        fight stays on the pane, the bar saying the log was archived, and
        stays when ESO writes a log again. The waiting page took its place,
        and stayed after the log came back, since monitoring_started draws
        no page while fights are listed."""
        self.config.set('archive.delete_original', True)
        win = self._window()
        try:
            win._on_monitoring_started(str(self.log))
            win._on_fight_completed(self._reviewed())
            self.assertTrue(win.fight_view.toPlainText().startswith('Ozezan the Inferno'))
            _older, newer = self._archives()
            self._archived_and_deleted(win, newer)
            win._on_waiting_for_log(str(self.log))
            self.assertTrue(win.fight_view.toPlainText().startswith('Ozezan the Inferno'))
            self.assertIsNone(win._empty_reason)
            self.assertEqual(win.freshness_label.text(),
                             'Waiting for Encounter.log (archived 2 Nov 2026, 21:00)')
            self.assertEqual(win.freshness_label.styleSheet(), '')
            win._on_monitoring_started(str(self.log))
            self.assertTrue(win.fight_view.toPlainText().startswith('Ozezan the Inferno'))
        finally:
            win.close()

    def test_the_first_fight_replaces_the_page_and_closes_the_lists(self):
        import review_load
        from app_startup import build_analyzer
        self._archives()
        _shown, fights = review_load.replay_log(build_analyzer(self.config, []), FIXTURE_LOG)
        self.assertTrue(fights)
        win = self._window()
        try:
            win._on_monitoring_started(str(self.log))
            self.assertTrue(win._activity_open)
            win._on_activity_requested('hide')
            win._on_fight_completed(fights[0])
            self.assertIs(win.history_list.current_entry(), fights[0])
            self.assertIsNone(win._empty_reason)
            self.assertNotIn('Recent activity', win.fight_view.toPlainText())
            # Closed stays closed for the session: the next empty page starts so
            win._fights.clear()
            win.history_list.clear()
            win._on_monitoring_started(str(self.log))
            self.assertIn('Recent activity ▸', win._last_placeholder)
            win._on_activity_requested('show')
            win._on_fight_completed(fights[0])
            # An archive completing now leaves the fight on the pane
            from engine_events import ArchiveEvent
            made = _file(self.dir / 'Encounter-261103090000.zip', datetime(2026, 11, 3, 9, 1))
            win._on_archive_event(ArchiveEvent(kind='completed', log_path=self.log,
                                               archive_path=made, done_bytes=1, total_bytes=1))
            self.assertIs(win.history_list.current_entry(), fights[0])
            self.assertNotIn('archived', win.fight_view.toPlainText())
        finally:
            win.close()

    def test_the_review_dialog_still_asks_which_log_a_zip_holds(self):
        import zipfile
        from unittest import mock
        archive = self.dir / 'two.zip'
        with zipfile.ZipFile(archive, 'w') as zf:
            zf.writestr('a.log', 'x')
            zf.writestr('b.log', 'y')
        win = self._window()
        try:
            win.request_review.disconnect(win._start_review)
            requests = []
            win.request_review.connect(lambda p, m: requests.append((p, m)))
            with mock.patch('gui.main_window.QFileDialog.getOpenFileName',
                            return_value=(str(archive), '')), \
                    mock.patch('gui.main_window.QInputDialog.getItem',
                               return_value=('b.log', True)):
                win._open_review_dialog()
            self.assertEqual(requests, [(str(archive), 'b.log')])
        finally:
            win.close()


GAP = '\u2003\u2003'  # two em spaces before a menu row's time


def _wait_for(predicate, timeout_ms: int = 2000) -> bool:
    """Pump events until *predicate* holds, at most *timeout_ms*; whether
    it held (PySide's QTest has no qWaitFor)."""
    from PySide6.QtTest import QTest
    for _ in range(timeout_ms // 10):
        if predicate():
            return True
        QTest.qWait(10)
    return bool(predicate())


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestReviewMenu(EmptyStateTestCase):
    """The toolbar's Open log for review (issue #300): the newest split
    logs, then Open log file… for the dialog."""

    def _menu(self, win):
        """The menu's actions as it opens: rows (a path in their data), a
        separator, the file action."""
        win.review_menu.aboutToShow.emit()
        return win.review_menu.actions()

    def _rows(self, win):
        return [action for action in self._menu(win) if action.data()]

    def _requests(self, win):
        # Only the request is under test: no review runs
        win.request_review.disconnect(win._start_review)
        requests = []
        win.request_review.connect(lambda p, m: requests.append((p, m)))
        return requests

    def _evenings(self, count):
        """*count* splits, one an evening from 1 Nov 2026, the oldest
        written last (the splitter writes some old sessions out again long
        after: issue #85), so file time and session disagree."""
        paths = []
        for day in range(1, count + 1):
            paths.append(_file(self.splits / f'2611{day:02d}200000-Sunspire-vet.log',
                               datetime(2026, 11, day, 23, 0)))
        os.utime(paths[0], (datetime(2026, 12, 5).timestamp(),) * 2)
        return paths

    def test_the_rows_are_the_ten_newest_sessions_then_the_file_dialog(self):
        from PySide6.QtWidgets import QToolButton

        from recent_activity import MENU_COUNT
        paths = self._evenings(12)
        win = self._window()
        try:
            self.assertEqual(win.review_button.popupMode(), QToolButton.InstantPopup)
            self.assertIs(win.review_action.menu(), win.review_menu)
            actions = self._menu(win)
            rows = [action for action in actions if action.data()]
            self.assertEqual(MENU_COUNT, 10)
            # Newest session first, the one written last not among them
            self.assertEqual([row.data() for row in rows],
                             [str(path) for path in reversed(paths[2:])])
            # The time in the menu's second column, after a gap
            self.assertEqual(rows[0].text(), f'Sunspire · Veteran\t{GAP}12 Nov 2026, 20:00')
            self.assertEqual(rows[0].toolTip(), f'Open {paths[-1]} for review')
            self.assertTrue(actions[-2].isSeparator())
            self.assertIs(actions[-1], win.review_file_action)
            self.assertEqual(win.review_file_action.text(), 'Open log file…')
            # Made again at each opening: a split written since is on it
            newest = _file(self.splits / '261113200000-Rockgrove.log', datetime(2026, 11, 13, 22))
            rows = self._rows(win)
            self.assertEqual(len(rows), 10)
            self.assertEqual((rows[0].data(), rows[0].text()),
                             (str(newest), f'Rockgrove\t{GAP}13 Nov 2026, 20:00'))
        finally:
            win.close()

    def test_the_page_and_the_menu_name_a_split_alike(self):
        plain, zipped = self._split_files()
        win = self._window()
        try:
            texts = {row.data(): row.text() for row in self._rows(win)}
            # The temp split still waiting for its zone is not listed
            self.assertEqual(len(texts), 3)
            self.assertEqual(texts[str(plain)], f'Lucent Citadel · Veteran\t{GAP}2 Nov 2026, 19:54')
            self.assertEqual(texts[str(zipped)],
                             f'Moon Hunter Keep\t{GAP}31 Oct 2026, 20:51 · zipped')
            win._on_monitoring_started(str(self.log))
            self.assertIn('Lucent Citadel · Veteran', win._last_placeholder)
        finally:
            win.close()

    def test_a_row_requests_its_review_and_the_last_entry_opens_the_dialog(self):
        from unittest import mock
        plain, zipped = self._split_files()
        win = self._window()
        try:
            requests = self._requests(win)
            rows = {row.data(): row for row in self._rows(win)}
            rows[str(plain)].trigger()
            # A zipped split opens as its one log, as from the pane
            rows[str(zipped)].trigger()
            self.assertEqual(requests, [(str(plain), ''), (str(zipped), '')])
            self.assertTrue(win.statusBar().currentMessage().startswith('Loading '))
            with mock.patch('gui.main_window.QFileDialog.getOpenFileName',
                            return_value=('', '')) as chooser:
                self._menu(win)[-1].trigger()
            chooser.assert_called_once()
            self.assertEqual(len(requests), 2)
        finally:
            win.close()

    def test_with_no_split_the_menu_is_the_file_dialog_alone(self):
        self.config.set('split.dir', str(self.dir / 'not-there'))
        win = self._window()
        try:
            self.assertEqual(self._menu(win), [win.review_file_action])
        finally:
            win.close()

    def test_the_dialog_opens_in_the_split_folder(self):
        """The split folder set, else the log's own, else home: it took the
        folder above the split folder until issue #300."""
        from unittest import mock
        win = self._window()
        try:
            for split_dir, expected in ((str(self.splits), self.splits), ('', self.dir),
                                        (str(self.dir / 'not-there'), Path.home())):
                with self.subTest(split_dir=split_dir):
                    self.config.set('split.dir', split_dir)
                    with mock.patch('gui.main_window.QFileDialog.getOpenFileName',
                                    return_value=('', '')) as chooser:
                        win._open_review_dialog()
                    self.assertEqual(chooser.call_args[0][2], str(expected))
        finally:
            win.close()

    def test_with_nothing_set_the_menu_and_its_dialog_share_the_found_log_folder(self):
        """A first run: no log and no split folder in Settings, the engine
        not yet reporting its log. The menu lists the splits beside the
        log the app finds, the dialog under it opens there too, and the
        log is looked for once per opening (on Windows a look walks the
        Logs folder)."""
        from unittest import mock
        split = _file(self.dir / '261102195454-Lucent-Citadel-vet.log', datetime(2026, 11, 2, 23))
        self.config.set('log_path', '')
        self.config.set('split.dir', '')
        win = self._window()
        try:
            _ensure_app().processEvents()  # the stopped engine's last signals
            win._log_path = win._empty_expected = None
            with mock.patch('split_retention.resolve_log', return_value=self.log) as found:
                self.assertEqual([row.data() for row in self._rows(win)], [str(split)])
                self.assertEqual(found.call_count, 1)
                with mock.patch('gui.main_window.QFileDialog.getOpenFileName',
                                return_value=('', '')) as chooser:
                    win.review_file_action.trigger()
                self.assertEqual(chooser.call_args[0][2], str(self.dir))
            # No log found: one look, not one for the log and another for
            # its folder, and the menu is the dialog alone
            with mock.patch('split_retention.resolve_log', return_value=None) as found:
                self.assertEqual(self._menu(win), [win.review_file_action])
                self.assertEqual(found.call_count, 1)
        finally:
            win.close()

    def test_hide_names_leaves_a_rows_hover_its_file_name(self):
        """A path names the Windows user (issue #194): under Hide names the
        hover is the file's name alone, as the status bar's is."""
        plain, _zipped = self._split_files()
        win = self._window()
        try:
            win.hide_names_action.setChecked(True)
            rows = {row.data(): row for row in self._rows(win)}
            self.assertEqual(rows[str(plain)].toolTip(), f'Open {plain.name} for review')
        finally:
            win.close()

    def test_ctrl_o_opens_the_menu(self):
        from unittest import mock

        from PySide6.QtCore import QPoint
        from PySide6.QtTest import QTest

        from gui.keys import key_text, sequence
        self._split_files()
        win = self._window()
        try:
            self.assertEqual(win.review_action.shortcut(), sequence('Ctrl+O'))
            # As this platform writes it: ⌘O on macOS
            self.assertIn(f"({key_text('Ctrl+O')})", win.review_action.toolTip())
            # Wide enough for the whole toolbar (a small window puts the
            # button in its overflow)
            win.resize(1600, 800)
            win.show()
            self.assertTrue(QTest.qWaitForWindowExposed(win))
            win.activateWindow()
            self.assertTrue(QTest.qWaitForWindowActive(win))
            button = win.review_button
            self.assertTrue(_wait_for(button.isVisible))
            win.history_list.setFocus()
            combo = sequence('Ctrl+O')[0]
            # Where it opens, before Qt keeps it on the screen (the
            # offscreen one is 800 px wide): under its button, which is
            # well to the right of the window's body
            body = win.mapToGlobal(win.centralWidget().geometry().topLeft())
            under = button.mapToGlobal(button.rect().bottomLeft())
            self.assertGreater(under.x() - body.x(), 100)
            with mock.patch.object(win.review_menu, 'popup') as popup:
                QTest.keyClick(win.history_list, combo.key(), combo.keyboardModifiers())
            popup.assert_called_once_with(under)
            # In the toolbar's overflow, in a narrow window: at the top left
            # of the window's body
            win.resize(300, 600)
            self.assertTrue(_wait_for(lambda: not button.isVisible()))
            self.assertTrue(win.isActiveWindow())
            body = win.mapToGlobal(win.centralWidget().geometry().topLeft())
            self.assertNotEqual(body, QPoint())
            with mock.patch.object(win.review_menu, 'popup') as popup:
                QTest.keyClick(win.history_list, combo.key(), combo.keyboardModifiers())
            popup.assert_called_once_with(body)
            # And it opens, filled. Last: the offscreen platform does not
            # make the window active again after a real popup
            QTest.keyClick(win.history_list, combo.key(), combo.keyboardModifiers())
            self.assertTrue(win.review_menu.isVisible())
            self.assertEqual(len([a for a in win.review_menu.actions() if a.data()]), 3)
            win.review_menu.close()
        finally:
            win.close()

    def test_a_split_zipped_or_deleted_since_the_menu_opened(self):
        """The retention job zips or deletes an old split while the menu is
        open: a zipped one opens from its zip, a deleted one is answered in
        the status bar, not by a review failing on a missing file."""
        import split_retention
        plain, zipped = self._split_files()
        win = self._window()
        try:
            requests = self._requests(win)
            rows = {row.data(): row for row in self._rows(win)}
            split_retention.zip_split(plain)
            self.assertFalse(plain.exists())
            rows[str(plain)].trigger()
            self.assertEqual(requests, [(str(plain) + '.zip', '')])
            zipped.unlink()
            rows[str(zipped)].trigger()
            self.assertEqual(len(requests), 1)
            self.assertEqual(win.statusBar().currentMessage(),
                             f'{zipped} is gone: zipped or deleted since the list was made')
            win.hide_names_action.setChecked(True)
            rows[str(zipped)].trigger()
            self.assertTrue(win.statusBar().currentMessage().startswith(f'{zipped.name} is gone'))
        finally:
            win.close()


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestEmptyPageText(unittest.TestCase):
    """The page's text alone (gui.activity_render), with no window."""

    def test_links_are_told_apart_by_their_hrefs(self):
        from gui.activity_render import (
            ACTIVITY_HREF,
            REVIEW_HREF,
            activity_action_from_href,
            review_index_from_href,
        )
        self.assertEqual(activity_action_from_href(f'{ACTIVITY_HREF}show'), 'show')
        self.assertEqual(activity_action_from_href(f'{ACTIVITY_HREF}hide'), 'hide')
        self.assertIsNone(activity_action_from_href(f'{ACTIVITY_HREF}open'))
        self.assertIsNone(activity_action_from_href('esolog:build/12'))
        self.assertEqual(review_index_from_href(f'{REVIEW_HREF}7'), 7)
        self.assertIsNone(review_index_from_href(f'{REVIEW_HREF}seven'))
        self.assertIsNone(review_index_from_href(REVIEW_HREF))
        self.assertIsNone(review_index_from_href(''))

    def test_names_in_the_page_are_escaped(self):
        from gui.activity_render import empty_state_html
        from recent_activity import RecentActivity
        from split_retention import SplitFile
        split = SplitFile(path=Path('x/261101150312-R&D-<x>.log'), stamp='261101150312',
                          zone='R&D <x>', vet=False, zipped=False, size=10, reference=0.0)
        folder = Path('C:/a&b <c>')
        activity = RecentActivity(splits=[split], split_dir=folder)
        text = empty_state_html('monitoring', activity, dark=False, show_activity=True)
        self.assertIn('R&amp;D &lt;x&gt;', text)
        self.assertNotIn('<x>', text)
        # The folder is not on the page, only on the file's hover
        self.assertNotIn(html.escape(str(folder)), text)
        self.assertNotIn('<c>', text)
        # A list built by hand, with no count, still counts what it shows
        self.assertIn('<b>Split logs</b>: 1, 0 KB</td>', text)
