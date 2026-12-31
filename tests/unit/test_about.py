#!/usr/bin/env python3
"""The About dialog (issues #450 and #451): the update line in each state,
its buttons, its size, the keyboard, and the credits against the README's."""

import os
import re
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QGuiApplication, QPalette
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLabel
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

import update_check
from tests.unit.test_gui import GuiTestCase, _ensure_app
from update_check import CheckResult, UpdateInfo

README = Path(__file__).resolve().parents[2] / 'README.md'
HOME_PAGE = README.parent / 'site' / 'index.html'
NOON = time.mktime((2026, 12, 15, 12, 0, 0, 0, 0, -1))


def _info(version='9.9.9'):
    return UpdateInfo(version=version, tag=f'v{version}', installer_url='u', installer_name='n',
                      notes='', page_url='https://example.org/release',
                      published='2026-12-15T00:23:57Z')


def _pump(until, timeout=5.0):
    app = _ensure_app()
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if until():
            return True
        time.sleep(0.005)
    return until()


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestWords(unittest.TestCase):
    """Each state of the poller in words."""

    def _says(self, **state):
        from gui.about import update_detail, update_headline
        from gui.update_poller import UpdateState
        state = UpdateState(**{'channel': 'beta', 'automatic': True, **state})
        detail = re.sub(r'<[^>]+>', '', update_detail(state, NOON))
        return update_headline(state, NOON), detail

    def test_each_state(self):
        quarter_to = NOON - 15 * 60
        for state, headline, detail in (
                ({}, 'Not checked yet.', 'Channel: Beta. Change in Settings'),
                ({'checking': True}, 'Checking…', 'Channel: Beta. Change in Settings'),
                ({'checked_at': quarter_to}, 'No newer release on the Beta channel.',
                 'Checked at 11:45. Channel: Beta. Change in Settings'),
                ({'checked_at': quarter_to, 'channel': 'stable'},
                 'No newer release on the Stable channel.',
                 'Checked at 11:45. Channel: Stable. Change in Settings'),
                ({'checked_at': quarter_to, 'found': _info()},
                 '9.9.9 is available, released 15 December 2026.',
                 'Checked at 11:45. Channel: Beta. Change in Settings'),
                ({'checked_at': quarter_to, 'found': _info(), 'skipped': True},
                 '9.9.9 is available, released 15 December 2026. You chose not to be shown it.',
                 'Checked at 11:45. Channel: Beta. Change in Settings'),
                ({'checked_at': quarter_to, 'failed': True}, 'Could not check with GitHub.',
                 'Last checked at 11:45. Channel: Beta. Change in Settings'),
                ({'failed': True}, 'Could not check with GitHub.',
                 'Channel: Beta. Change in Settings'),
                ({'checked_at': quarter_to, 'failed': True, 'limited_until': NOON + 600},
                 'GitHub takes no more checks from this address until 12:10.',
                 'Last checked at 11:45. Channel: Beta. Change in Settings'),
                ({'downloading': '9.9.9', 'checked_at': quarter_to, 'found': _info()},
                 'Downloading 9.9.9…', 'Checked at 11:45. Channel: Beta. Change in Settings'),
                ({'automatic': False}, 'Not checked yet.',
                 'Automatic checks are off (channel: Beta). Change in Settings')):
            with self.subTest(headline, **state):
                self.assertEqual(self._says(**state), (headline, detail))

    def test_a_check_of_another_day_names_the_day(self):
        self.assertIn('Last checked on 14 December 2026 at 12:00.',
                      self._says(checked_at=NOON - 24 * 3600, failed=True)[1])

    def test_a_limit_past_midnight_names_the_day(self):
        self.assertEqual(
            self._says(failed=True, limited_until=NOON + 12.5 * 3600)[0],
            'GitHub takes no more checks from this address until 16 December 2026 at 00:30.')

    def test_the_details_for_a_bug_report(self):
        from gui.about import details_text
        from gui.update_poller import UpdateState
        text = details_text('0.64.0', UpdateState(channel='beta', automatic=False),
                            ('eso.live.12.1', '2026-12-14', []))
        lines = text.splitlines()
        self.assertEqual(lines[0], 'ESO Log Tail 0.64.0')
        self.assertEqual(lines[1], 'Update channel: Beta, automatic checks off')
        self.assertTrue(lines[2].startswith('System: '))
        self.assertEqual(lines[3], 'Game data: 12.1, built 2026-12-14')
        # Nothing that says whose computer it is
        import getpass
        import socket
        for name in (getpass.getuser(), socket.gethostname(), str(Path.home())):
            if len(name) > 3:
                self.assertNotIn(name.lower(), text.lower())


class _AboutCase(GuiTestCase):

    def setUp(self):
        super().setUp()
        self.app = _ensure_app()
        self.gate = threading.Event()
        self.gate.set()
        self.result = CheckResult()
        self.requests = 0
        for patcher in (patch('gui.update_poller.FIRST_CHECK_MS', 10 * 60 * 1000),
                        patch.object(update_check, 'check_for_update', self._answer)):
            patcher.start()
            self.addCleanup(patcher.stop)
        from gui.update_poller import UpdatePoller
        self.config.set('update.channel', 'beta')
        self.poller = UpdatePoller(self.config, '0.64.0')

    def tearDown(self):
        self.gate.set()
        self.poller.stop()
        self.poller.deleteLater()
        super().tearDown()

    def _answer(self, *_args, **_kwargs):
        self.requests += 1
        result = self.result
        self.gate.wait(5)
        return result

    def _dialog(self, has_installer=True):
        from gui.about import AboutDialog
        dialog = AboutDialog('0.64.0', self.poller, has_installer)
        dialog.show()
        dialog.activateWindow()
        self.app.processEvents()
        return dialog

    def _press_check(self, dialog, result=None):
        self.result = result or CheckResult()
        dialog.check_button.click()
        self.assertTrue(_pump(lambda: not self.poller.state().checking))


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestUpdateLine(_AboutCase):

    def test_a_check_from_the_button(self):
        dialog = self._dialog()
        self.assertIn('Not checked yet.', dialog.update_line.text())
        self.assertFalse(dialog.found_row.isVisible())
        self.gate.clear()
        dialog.check_button.click()
        self.assertIn('Checking…', dialog.update_line.text())
        self.assertFalse(dialog.check_button.isEnabled())
        self.gate.set()
        self.assertTrue(_pump(dialog.check_button.isEnabled))
        self.assertIn('No newer release on the Beta channel.', dialog.update_line.text())
        self.assertEqual(dialog.check_button.accessibleDescription(),
                         'No newer release on the Beta channel.')

    def test_what_is_known_already_shows_as_it_opens(self):
        self.result = CheckResult(info=_info())
        self.poller.check_now()
        self.assertTrue(_pump(lambda: self.poller.state().found))
        dialog = self._dialog()
        self.assertIn('9.9.9 is available', dialog.update_line.text())
        self.assertEqual(self.requests, 1)

    def test_a_failure_is_never_no_newer_release(self):
        dialog = self._dialog()
        self._press_check(dialog)
        self._press_check(dialog, CheckResult(error='<urlopen error>'))
        self.assertIn('Could not check with GitHub.', dialog.update_line.text())
        self.assertIn('Last checked at', dialog.update_line.text())
        self.assertNotIn('No newer', dialog.update_line.text())
        self.assertTrue(dialog.check_button.isEnabled())

    def test_a_limit_greys_the_button_until_it_ends(self):
        dialog = self._dialog()
        self._press_check(dialog, CheckResult(error='rate limited (403)',
                                              retry_at=time.time() + 600))
        self.assertIn('no more checks from this address until', dialog.update_line.text())
        self.assertFalse(dialog.check_button.isEnabled())
        self.assertTrue(dialog._limit.isActive())
        self.poller._wait_until = time.time() - 1
        dialog._limit.timeout.emit()
        self.assertTrue(dialog.check_button.isEnabled())
        self.assertFalse(dialog._limit.isActive())

    def test_check_never_becomes_the_button_that_installs(self):
        """A second click after the answer checks again."""
        dialog = self._dialog()
        self._press_check(dialog, CheckResult(info=_info()))
        self.assertEqual(dialog.check_button.text(), 'Check for updates')
        self.assertIsNot(dialog.check_button, dialog.update_button)
        self._press_check(dialog, CheckResult(info=_info()))
        self.assertTrue(dialog.isVisible())
        self.assertIsNone(dialog.after)
        self.assertEqual(self.requests, 2)

    def test_the_update_button_closes_about_with_the_release(self):
        for has_installer, label in ((True, 'Update to 9.9.9'), (False, 'Get 9.9.9')):
            dialog = self._dialog(has_installer)
            self._press_check(dialog, CheckResult(info=_info()))
            self.assertTrue(dialog.update_button.isVisible())
            self.assertEqual(dialog.update_button.text(), label)
            dialog.update_button.click()
            self.assertFalse(dialog.isVisible())
            self.assertEqual(dialog.after.version, '9.9.9')

    def test_enter_presses_the_button_it_is_on(self):
        dialog = self._dialog()
        dialog.check_button.setFocus()
        QTest.keyClick(dialog.check_button, Qt.Key_Return)
        self.assertEqual(self.requests, 1)
        self.assertTrue(_pump(lambda: not self.poller.state().checking))
        self._press_check(dialog, CheckResult(info=_info()))
        dialog.update_button.setFocus()
        QTest.keyClick(dialog.update_button, Qt.Key_Return)
        self.assertEqual(dialog.after.version, '9.9.9')

    def test_a_check_does_not_take_the_link_from_the_keyboard(self):
        """The schedule's check draws the line again while Tab is on its link."""
        from gui.about import TO_SETTINGS
        dialog = self._dialog()
        dialog.tabs.tabBar().setFocus()
        while self.app.focusWidget() is not dialog.update_line:
            QTest.keyClick(self.app.focusWidget(), Qt.Key_Tab)
        self.poller.check_now()
        self.assertTrue(_pump(lambda: not self.poller.state().checking))
        self.assertIn('No newer release', dialog.update_line.text())
        QTest.keyClick(dialog.update_line, Qt.Key_Return)
        self.assertEqual(dialog.after, TO_SETTINGS)

    def test_a_skipped_release_is_offered_and_said_to_be_skipped(self):
        self.config.set('update.skip_version', '9.9.9')
        dialog = self._dialog()
        self._press_check(dialog, CheckResult(skipped=_info()))
        self.assertIn('You chose not to be shown it.', dialog.update_line.text())
        self.assertTrue(dialog.update_button.isEnabled())

    def test_the_notes_open_and_can_skip(self):
        from gui.update_popup import SKIP_HREF, UpdateNotesPopup
        dialog = self._dialog()
        skipped = []
        dialog.skip_requested.connect(skipped.append)
        self._press_check(dialog, CheckResult(info=_info()))
        from gui.about import NOTES_HREF
        dialog.notes_link.linkActivated.emit(NOTES_HREF)
        popup = dialog.findChild(UpdateNotesPopup)
        self.assertIsNotNone(popup)
        popup._on_link(SKIP_HREF)
        self.assertEqual(skipped, ['9.9.9'])
        self.assertTrue(dialog.isVisible())

    def test_the_settings_link_closes_about_for_them(self):
        from gui.about import SETTINGS_HREF, TO_SETTINGS
        dialog = self._dialog()
        dialog.update_line.linkActivated.emit(SETTINGS_HREF)
        self.assertFalse(dialog.isVisible())
        self.assertEqual(dialog.after, TO_SETTINGS)

    def test_about_goes_when_the_app_closes_for_the_installer(self):
        dialog = self._dialog()
        self.poller.update_ready.emit('setup.exe')
        self.assertFalse(dialog.isVisible())
        self.assertIsNone(dialog.after)

    def test_closed_during_a_check(self):
        """The result still reaches the toolbar, and nothing the dialog."""
        offered = []
        self.poller.update_available.connect(offered.append)
        dialog = self._dialog()
        self.gate.clear()
        self.result = CheckResult(info=_info())
        dialog.check_button.click()
        dialog.reject()
        dialog.deleteLater()
        self.app.sendPostedEvents(None, QEvent.DeferredDelete)
        self.gate.set()
        self.assertTrue(_pump(lambda: offered))


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestDialog(_AboutCase):

    def tearDown(self):
        from gui import text_size
        text_size.apply(100)
        super().tearDown()

    def test_it_fits_a_small_screen_with_its_buttons_in_view(self):
        """1366 x 768 less the taskbar and a title bar, at 100% text; at 200%
        it can be made that small."""
        from gui import text_size
        for pct in (100, 200):
            text_size.apply(pct)
            dialog = self._dialog()
            self._press_check(dialog, CheckResult(info=_info()))
            self.app.processEvents()
            if pct == 100:
                self.assertLessEqual(dialog.height(), 690)
                self.assertLessEqual(dialog.width(), 1366)
            self.assertLessEqual(dialog.minimumSizeHint().height(), 690, pct)
            self.assertLessEqual(dialog.minimumSizeHint().width(), 1366, pct)
            for button in (dialog.changes_button, dialog.copy_button, dialog.close_button):
                self.assertTrue(dialog.rect().contains(button.geometry()), button.text())
            dialog.close()

    def test_tab_reaches_every_control_and_link(self):
        self.poller.start()
        dialog = self._dialog()
        self._press_check(dialog, CheckResult(info=_info()))
        dialog.close_button.setFocus()
        seen = set()
        for _ in range(30):
            widget = self.app.focusWidget()
            seen.add(widget)
            QTest.keyClick(widget, Qt.Key_Tab)
        for control in (dialog.home_link, dialog.update_line, dialog.check_button, dialog.update_button,
                        dialog.notes_link, dialog.links, dialog.changes_button,
                        dialog.copy_button, dialog.close_button, dialog.tabs.tabBar()):
            self.assertIn(control, seen)
        # Tab steps through a label's links from the first, Enter opens the
        # one it is on, and Shift+Tab comes back by the last
        opened = []
        dialog.links.setOpenExternalLinks(False)
        dialog.links.linkActivated.connect(opened.append)
        dialog.update_button.setFocus()
        while self.app.focusWidget() is not dialog.links:
            QTest.keyClick(self.app.focusWidget(), Qt.Key_Tab)
        while self.app.focusWidget() is dialog.links:
            QTest.keyClick(dialog.links, Qt.Key_Return)
            QTest.keyClick(dialog.links, Qt.Key_Tab)
        from gui.about import GUIDE_URL, ISSUES_URL, LICENSE_URL, REPO_URL
        self.assertEqual(opened, [GUIDE_URL, ISSUES_URL, REPO_URL, LICENSE_URL])
        dialog.changes_button.setFocus()
        for _ in range(3):
            if self.app.focusWidget() is not dialog.links:
                QTest.keyClick(self.app.focusWidget(), Qt.Key_Backtab, Qt.ShiftModifier)
        QTest.keyClick(dialog.links, Qt.Key_Return)
        self.assertEqual(opened[4:], [LICENSE_URL])
        self.assertTrue(dialog.isVisible())

    def test_the_home_pages_address_is_under_the_name(self):
        """Read as it is typed, and opened from the keyboard; the README and
        the home page give the same one, and the site is built for it."""
        from gui.about import HOME_PAGE as address
        dialog = self._dialog()
        opened = []
        dialog.home_link.setOpenExternalLinks(False)
        dialog.home_link.linkActivated.connect(opened.append)
        dialog.home_link.setFocus(Qt.TabFocusReason)
        self.assertEqual(dialog.home_link.selectedText(), address)
        QTest.keyClick(dialog.home_link, Qt.Key_Return)
        self.assertEqual(opened, [f'https://{address}/'])
        self.assertTrue(dialog.isVisible())
        self.assertIn(f'[{address}](https://{address}/)', README.read_text(encoding='utf-8'))
        self.assertIn(f'<a href="https://{address}/">{address}</a>',
                      HOME_PAGE.read_text(encoding='utf-8'))
        self.assertIn(f'SITE_URL = "https://{address}/"',
                      (README.parent / 'scripts' / 'build_site.py').read_text(encoding='utf-8'))

    def test_the_focus_comes_back_to_check(self):
        dialog = self._dialog()
        dialog.check_button.setFocus()
        self.gate.clear()
        dialog.check_button.click()
        self.assertIs(self.app.focusWidget(), dialog.update_line)
        # A second Enter does not reach Close, the dialog's default button
        QTest.keyClick(dialog.update_line, Qt.Key_Return)
        self.assertTrue(dialog.isVisible())
        self.gate.set()
        self.assertTrue(_pump(dialog.check_button.isEnabled))
        self.assertIs(self.app.focusWidget(), dialog.check_button)
        # One the schedule makes takes the focus from nobody
        dialog.update_line.setFocus()
        self.poller.check_now()
        self.assertTrue(_pump(lambda: self.requests == 2 and dialog.check_button.isEnabled()))
        self.assertIs(self.app.focusWidget(), dialog.update_line)

    def test_esc_and_enter_close_it(self):
        for key in (Qt.Key_Escape, Qt.Key_Return):
            dialog = self._dialog()
            QTest.keyClick(self.app.focusWidget(), key)
            self.assertFalse(dialog.isVisible())
            self.assertIsNone(dialog.after)

    def test_copy_details(self):
        dialog = self._dialog()
        dialog.copy_button.click()
        self.assertIn('ESO Log Tail 0.64.0', QGuiApplication.clipboard().text())
        self.assertEqual(dialog.copy_button.text(), 'Copied')
        dialog._copied.timeout.emit()
        self.assertEqual(dialog.copy_button.text(), 'Copy details')

    def test_recent_changes_opens_over_about(self):
        dialog = self._dialog()
        with patch('gui.changes_dialog.show_changes') as opened:
            dialog.changes_button.click()
        opened.assert_called_once_with(dialog, '0.64.0')
        self.assertTrue(dialog.isVisible())

    def test_no_text_is_set_in_a_colour_of_its_own(self):
        """The grey of the old box had a contrast of 3.6:1 in light and
        4.2:1 in dark."""
        from gui.about import credits_html
        dialog = self._dialog()
        pages = [label.text() for label in dialog.findChildren(QLabel)]
        pages += [credits_html(), dialog.game_data.toPlainText()]
        for page in pages:
            self.assertNotIn('color', page)
        for label in dialog.findChildren(QLabel):
            self.assertEqual(label.palette().color(QPalette.WindowText),
                             dialog.palette().color(QPalette.WindowText))

    def test_the_game_data_page(self):
        dialog = self._dialog()
        text = dialog.game_data.toPlainText()
        self.assertIn('Built for game version', text)
        self.assertIn('Set names (game client)', text)


class TestCredits(unittest.TestCase):

    @staticmethod
    def _readme_credits():
        text = README.read_text(encoding='utf-8')
        return text[text.index('## Credits'):]

    @unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
    def test_about_and_the_readme_credit_the_same(self):
        from gui.about import credits_html
        about = set(re.findall(r"href='([^']+)'", credits_html()))
        readme = set(re.findall(r'\]\((https?://[^)]+)\)', self._readme_credits()))
        self.assertEqual(about, readme)
        self.assertGreater(len(about), 10)

    @unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
    def test_the_people_are_named_in_both(self):
        from gui.about import credits_html
        for page in (credits_html(), self._readme_credits()):
            for name in ('Solinur', 'Baertram', 'Scootworks', 'm00nyONE and seadotarley',
                         'sheumais', 'LunaCairu', 'Hyperioxes', 'SparkRip', 'CC-BY-SA 2.5',
                         'ZeniMax Media Inc.', 'not the property of this application'):
                self.assertIn(name, page)
            # They come with the app; only the custom player icons are the user's own
            self.assertNotIn('your own game installation', page)
            self.assertNotIn('your own ESO installation', page)

    @unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
    def test_the_sponsor_comes_first_and_for_the_same_things_everywhere(self):
        """In the app, the README and the home page's footer. The address
        has no www: that host answered with an error on 2026-12-31."""
        from gui.about import credits_html
        home = HOME_PAGE.read_text(encoding='utf-8')
        for page in (credits_html(), self._readme_credits(), home[home.index('<footer>'):]):
            # The whole address, up to what ends a link in HTML or Markdown
            self.assertEqual(re.findall(r'''[^'"(]*flatmapit[^'")]*''', page),
                             ['https://flatmapit.com'])
            sponsor = page.index('https://flatmapit.com')
            self.assertLess(sponsor, page.index('ZeniMax'))
            self.assertLess(sponsor, page.index('https://eso-hub.com'))
            self.assertIn('FlatMap IT', page)
            self.assertIn('development, application signing and hosting services', page)


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestFromTheWindow(GuiTestCase):

    def setUp(self):
        super().setUp()
        _ensure_app()
        from gui.main_window import MainWindow
        self.win = MainWindow(self.config)
        self.win.worker_thread.quit()
        self.win.worker_thread.wait(3000)

    def tearDown(self):
        self.win.close()
        super().tearDown()

    def _about(self, act):
        """About from the toolbar, *act* (given the dialog) for the user."""
        from gui.about import AboutDialog

        def run(dialog):
            act(dialog)
            return 0

        action = next(a for a in self.win.findChildren(type(self.win.copy_action))
                      if a.text() == 'About…')
        with patch.object(AboutDialog, 'exec', run):
            action.trigger()

    def test_closed_it_does_nothing_more(self):
        with patch.object(self.win, '_start_update') as start, \
                patch.object(self.win, '_open_settings') as settings:
            self._about(lambda dialog: dialog.reject())
        start.assert_not_called()
        settings.assert_not_called()

    def test_it_is_freed_once_closed(self):
        """On this thread: left to the garbage collector it could be freed
        on the engine's, which aborts the app."""
        from gui.about import AboutDialog
        app = _ensure_app()
        freed = []

        def check_and_close(dialog):
            dialog.destroyed.connect(lambda: freed.append(True))
            dialog.check_button.click()
            self.assertTrue(_pump(lambda: not self.win.update_poller.state().checking))
            dialog.reject()

        with patch.object(update_check, 'check_for_update', return_value=CheckResult()):
            self._about(check_and_close)
            app.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertEqual(freed, [True])
            self.assertEqual([w for w in app.topLevelWidgets() if isinstance(w, AboutDialog)], [])
            # And the poller goes on without it
            self.win.update_poller.check_now()
            self.assertTrue(_pump(lambda: not self.win.update_poller.state().checking))

    def test_settings_open_on_the_page_of_the_channel(self):
        from gui.about import SETTINGS_HREF
        from gui.settings_dialog import PAGES, SettingsDialog
        shown = []

        def run(dialog):
            shown.append((PAGES[dialog.tabs.currentIndex()],
                          dialog.page_of(dialog.update_channel)))
            return SettingsDialog.Rejected

        with patch.object(SettingsDialog, '_last_page', 3), \
                patch.object(SettingsDialog, 'exec', run):
            self._about(lambda dialog: dialog._on_link(SETTINGS_HREF))
        self.assertEqual(shown, [('General', 'General')])

    def test_an_update_no_button_offers_is_fetched(self):
        """Found with the automatic checks off, then skipped."""
        self.config.set('update.skip_version', '9.9.9')
        with patch('gui.main_window.HAS_INSTALLER', True), \
                patch.object(update_check, 'check_for_update',
                             return_value=CheckResult(skipped=_info())), \
                patch.object(self.win.update_poller, 'download', return_value=True) as fetched:
            def update(dialog):
                dialog.check_button.click()
                self.assertTrue(_pump(lambda: self.win.update_poller.state().found))
                dialog.update_button.click()
            self._about(update)
        self.assertEqual(fetched.call_args.args[0].version, '9.9.9')
        self.assertFalse(self.win.update_action.isVisible())

    def test_a_release_found_there_shows_on_the_toolbar(self):
        with patch.object(update_check, 'check_for_update',
                          return_value=CheckResult(info=_info())):
            def check(dialog):
                dialog.check_button.click()
                self.assertTrue(_pump(lambda: self.win._update is not None))
                dialog.reject()
            self._about(check)
        self.assertTrue(self.win.update_action.isVisible())
        self.assertIn('9.9.9 available', self.win.windowTitle())

    def test_skipping_from_the_notes_takes_the_toolbars_offer_too(self):
        with patch.object(update_check, 'check_for_update',
                          return_value=CheckResult(info=_info())):
            def skip(dialog):
                dialog.check_button.click()
                self.assertTrue(_pump(lambda: self.win._update is not None))
                dialog.skip_requested.emit('9.9.9')
                self.assertIn('You chose not to be shown it.', dialog.update_line.text())
                dialog.reject()
            self._about(skip)
        self.assertFalse(self.win.update_action.isVisible())


if __name__ == '__main__':
    unittest.main()
