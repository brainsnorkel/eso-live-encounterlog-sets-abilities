#!/usr/bin/env python3
"""The Recent changes window (gui/changes_dialog, issue #290): headlines
first, the entries in full on request, its place kept across the switch,
and the button on About that opens it."""

import os
import sys
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QCoreApplication, QEvent, Qt
    from PySide6.QtWidgets import QApplication, QMessageBox
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

import change_history
from change_history import ISSUE_URL, RECENT_RELEASES, Entry, Release, parse
from version import __version__

SAMPLE = parse("""
## [0.3.0] - 2026-12-05

### Added
- **A Healing tab for the fight** (#278): a sixth tab in the main window.

### Fixed
- **`banner.log` keeps no text** (#268): lines with a digit went in.

## [0.2.0] - 2026-11-21

### Changed
- **Full subclass names** (#216): the pane names both lines.
""")


def _long(count: int = 12) -> tuple:
    """*count* releases, each a few headlines with a paragraph of detail."""
    detail = "it now reads the line as written, and the figure follows. " * 12
    return tuple(
        Release(f"1.{number}.0", "2027-01-01",
                (("Changed", tuple(Entry(f"**Change {letter} of 1.{number}.0** (#{number + 1}): "
                                         f"{detail}") for letter in "abc")),))
        for number in range(count, 0, -1))


def _freed():
    """Run the deletions asked for with deleteLater()."""
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestChangesDialog(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _dialog(self, releases=SAMPLE, version="0.3.0"):
        from gui.changes_dialog import ChangesDialog
        return ChangesDialog(version, releases)   # freed by conftest after the test

    def _shown(self, dialog):
        dialog.resize(640, 400)
        dialog.show()
        for _ in range(5):
            self.app.processEvents()
        return dialog

    def test_it_opens_on_the_headlines(self):
        dialog = self._dialog()
        self.assertEqual(dialog.windowTitle(), "Recent changes")
        self.assertFalse(dialog.details.isChecked())
        text = dialog.page.toPlainText()
        self.assertIn("0.3.0 · 5 December 2026 · the version you have", text)
        self.assertIn("0.2.0 · 21 November 2026", text)
        self.assertIn("A Healing tab for the fight (#278)", text)
        self.assertIn("banner.log keeps no text (#268)", text)
        self.assertNotIn("a sixth tab", text)
        self.assertEqual(dialog.intro.text(), "You have ESO Log Tail 0.3.0. What the newest "
                                              "2 releases changed, newest first.")

    def test_show_details_gives_the_entries_in_full_and_back(self):
        dialog = self._dialog()
        dialog.details.setChecked(True)
        text = dialog.page.toPlainText()
        self.assertIn("A Healing tab for the fight (#278): a sixth tab in the main window.", text)
        self.assertIn("the pane names both lines", text)
        dialog.details.setChecked(False)
        self.assertNotIn("a sixth tab", dialog.page.toPlainText())

    def test_a_word_in_angle_brackets_costs_the_entry_nothing(self):
        """Qt's markdown reader drops such a word as HTML, and the rest of
        the entry with it, unless raw HTML is off. One the entry escaped
        itself shows the same, without its backslash."""
        releases = parse("## [1.0.0] - 2027-01-01\n### Fixed\n"
                         "- **A row reads <none>** (#5): it read <owner> before, under <1% "
                         "of fights & 3 > 2, `<kept>` as written\n"
                         "  - and a nested <b>line</b> (#7)\n"
                         "- **Escaped \\<already>** (#6): it read \\<owner> then\n"
                         "- **The next entry** (#8): still here\n")
        dialog = self._dialog(releases=releases, version="1.0.0")
        text = dialog.page.toPlainText()
        self.assertIn("A row reads <none> (#5)", text)
        self.assertIn("Escaped <already> (#6)", text)
        self.assertIn("The next entry (#8)", text)
        dialog.details.setChecked(True)
        text = dialog.page.toPlainText()
        self.assertIn("A row reads <none> (#5): it read <owner> before, under <1% of fights "
                      "& 3 > 2, <kept> as written", text)
        self.assertIn("and a nested <b>line</b> (#7)", text)
        self.assertIn("Escaped <already> (#6): it read <owner> then", text)
        self.assertIn("The next entry (#8): still here", text)

    def test_a_link_inside_an_entry_stays_one_link(self):
        releases = parse("## [1.0.0]\n- **Guide** (#5): see [issue #12](https://example.com/12) "
                         "and the rest\n")
        dialog = self._dialog(releases=releases, version="1.0.0")
        dialog.details.setChecked(True)
        self.assertIn("Guide (#5): see issue #12 and the rest", dialog.page.toPlainText())
        html = dialog.page.toHtml()
        self.assertIn('href="https://example.com/12"', html)
        self.assertNotIn(f'href="{ISSUE_URL}12"', html)

    def test_a_relative_link_does_not_replace_the_page(self):
        """Only a link with a scheme is opened, in the browser. Left to
        itself the page would load the path a relative link names."""
        from PySide6.QtCore import QUrl
        releases = parse("## [1.0.0]\n- **Guide** (#5): see [the guide](docs/user-guide.md)\n")
        dialog = self._dialog(releases=releases, version="1.0.0")
        self.assertFalse(dialog.page.openLinks())
        self.assertTrue(dialog.page.openExternalLinks())
        dialog.details.setChecked(True)
        before = dialog.page.toPlainText()
        dialog.page.anchorClicked.emit(QUrl("docs/user-guide.md"))
        self.app.processEvents()
        self.assertEqual(dialog.page.toPlainText(), before)
        self.assertEqual(dialog.page.source(), QUrl())

    def test_issue_numbers_and_the_full_changelog_open_in_the_browser(self):
        dialog = self._dialog()
        self.assertTrue(dialog.page.openExternalLinks())
        self.assertIn(f'href="{ISSUE_URL}278"', dialog.page.toHtml())
        self.assertTrue(dialog.full_link.openExternalLinks())
        self.assertIn("/blob/v0.3.0/CHANGELOG.md'>full changelog on GitHub</a>",
                      dialog.full_link.text())
        self.assertTrue(dialog.full_link.text().startswith("Older releases: the "))
        # Reached from the keyboard, as the page's links are
        self.assertTrue(dialog.full_link.textInteractionFlags() & Qt.LinksAccessibleByKeyboard)

    def test_tab_reaches_the_switch_before_the_pages_links(self):
        """Show details, the page (and through it its links), the full
        changelog, Close: the switch is not behind every issue link."""
        from PySide6.QtWidgets import QDialogButtonBox
        dialog = self._dialog()

        def stops():
            first = widget = dialog.details
            while True:
                if widget.focusPolicy() & Qt.TabFocus:
                    yield widget
                widget = widget.nextInFocusChain()
                if widget is first:
                    return

        self.assertEqual(list(stops()), [dialog.details, dialog.page, dialog.full_link,
                                         dialog.buttons.button(QDialogButtonBox.Close)])

    def test_a_build_without_its_changelog_says_so_and_keeps_the_link(self):
        from gui.changes_dialog import NO_HISTORY
        dialog = self._dialog(releases=(), version="0.5.0")
        self.assertEqual(dialog.page.toPlainText().strip(), NO_HISTORY)
        self.assertFalse(dialog.details.isEnabled())
        self.assertEqual(dialog.intro.text(), "You have ESO Log Tail 0.5.0.")
        self.assertIn("/blob/main/CHANGELOG.md'>full changelog on GitHub</a>",
                      dialog.full_link.text())
        self.assertTrue(dialog.full_link.text().startswith("The "))

    def test_one_release_is_not_called_releases(self):
        dialog = self._dialog(releases=SAMPLE[:1])
        self.assertIn("What the newest release changed", dialog.intro.text())

    def test_each_release_but_the_first_has_a_gap_over_its_heading(self):
        from gui.changes_dialog import LIST_INDENT_PX, RELEASE_GAP_PX
        from gui.text_size import scaled_px
        dialog = self._dialog(releases=_long(4))
        for details in (False, True):
            dialog.details.setChecked(details)
            blocks = list(dialog._release_blocks())
            self.assertEqual([block.text()[:5] for block in blocks],
                             ["1.4.0", "1.3.0", "1.2.0", "1.1.0"])
            self.assertEqual([block.blockFormat().topMargin() >= RELEASE_GAP_PX
                              for block in blocks], [False, True, True, True])
            self.assertEqual(dialog.page.document().indentWidth(), scaled_px(LIST_INDENT_PX))

    def test_the_page_keeps_its_release_across_the_switch(self):
        dialog = self._shown(self._dialog(releases=_long()))
        bar = dialog.page.verticalScrollBar()
        self.assertEqual(dialog.top_release(), 0)
        dialog.show_release(7)
        self.app.processEvents()
        self.assertEqual(dialog.top_release(), 7)
        self.assertGreater(bar.value(), 0)
        bar.setValue(bar.value() + 30)       # a little way into the release
        self.assertEqual(dialog.top_release(), 7)
        before = bar.value()
        dialog.details.setChecked(True)
        self.app.processEvents()
        self.assertEqual(dialog.top_release(), 7)
        # Its heading is at the top of the view, far below where it was
        layout = dialog.page.document().documentLayout()
        heading = list(dialog._release_blocks())[7]
        self.assertEqual(heading.text()[:5], "1.5.0")
        self.assertEqual(bar.value(), int(layout.blockBoundingRect(heading).top()))
        self.assertGreater(bar.value(), before * 2)
        dialog.details.setChecked(False)
        self.app.processEvents()
        self.assertEqual(dialog.top_release(), 7)

    def test_near_the_end_the_switch_comes_back_to_the_release_being_read(self):
        """The headlines stop short of the top for the last releases, so
        the view's top is in an earlier one: the release scrolled to is
        remembered while the bar has not moved."""
        dialog = self._shown(self._dialog(releases=_long()))
        bar = dialog.page.verticalScrollBar()
        dialog.details.setChecked(True)
        self.app.processEvents()
        dialog.show_release(11)                # the last, in full
        self.app.processEvents()
        self.assertEqual(dialog.top_release(), 11)
        dialog.details.setChecked(False)       # headlines: the bar is at its end
        self.app.processEvents()
        self.assertEqual(bar.value(), bar.maximum())
        self.assertLess(dialog.top_release(), 11)
        dialog.details.setChecked(True)
        self.app.processEvents()
        self.assertEqual(dialog.top_release(), 11)
        # Once the reader scrolls, the view's top is what counts again
        dialog.details.setChecked(False)
        self.app.processEvents()
        bar.setValue(0)
        dialog.details.setChecked(True)
        self.app.processEvents()
        self.assertEqual(dialog.top_release(), 0)

    def test_at_the_top_the_switch_stays_at_the_top(self):
        dialog = self._shown(self._dialog(releases=_long()))
        dialog.details.setChecked(True)
        self.app.processEvents()
        self.assertEqual(dialog.page.verticalScrollBar().value(), 0)

    def test_by_default_it_shows_the_bundled_changelogs_newest_releases(self):
        from gui.changes_dialog import ChangesDialog
        dialog = ChangesDialog(__version__)
        self.assertEqual(dialog.releases, change_history.load()[:RECENT_RELEASES])
        self.assertEqual(len(list(dialog._release_blocks())), RECENT_RELEASES)
        first = next(dialog._release_blocks()).text()
        self.assertTrue(first.startswith(f"{__version__} · "), first)
        self.assertTrue(first.endswith(" · the version you have"), first)

    def test_show_changes_frees_the_window_once_closed(self):
        from gui import changes_dialog
        seen = []

        def close_at_once(dialog):
            seen.append(dialog.windowTitle())
            return 0

        with mock.patch.object(changes_dialog.ChangesDialog, "exec", close_at_once):
            changes_dialog.show_changes(None, __version__)
        self.assertEqual(seen, ["Recent changes"])
        _freed()
        self.assertEqual([widget for widget in self.app.topLevelWidgets()
                          if isinstance(widget, changes_dialog.ChangesDialog)], [])


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheButtonOnAbout(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_about_has_the_button_and_ok_takes_enter_and_esc(self):
        from gui.about import CHANGES_BUTTON, about_box
        box, changes = about_box(None, "0.4.0", "Update channel: Beta")
        try:
            if sys.platform != "darwin":   # a message box has no title on macOS
                self.assertEqual(box.windowTitle(), "About ESO Log Tail")
            self.assertIn("ESO Log Tail 0.4.0", box.text())
            self.assertIn("Update channel: Beta", box.text())
            self.assertEqual(CHANGES_BUTTON, "Recent changes…")
            self.assertEqual(changes.text(), CHANGES_BUTTON)
            self.assertEqual(sorted(button.text() for button in box.buttons()),
                             ["OK", CHANGES_BUTTON])
            ok = box.button(QMessageBox.Ok)
            self.assertIs(box.defaultButton(), ok)
            self.assertIs(box.escapeButton(), ok)
        finally:
            box.deleteLater()
            _freed()

    def _about(self, press):
        """show_about with *press* (given the box) standing in for the
        user: (the calls that opened Recent changes, the boxes left)."""
        from gui import about

        def run(box):
            press(box)
            return 0

        with mock.patch.object(QMessageBox, "exec", run), \
                mock.patch("gui.changes_dialog.show_changes") as opened:
            about.show_about(None, "0.4.0", "Update channel: Beta")
        _freed()
        left = [widget for widget in self.app.topLevelWidgets()
                if isinstance(widget, QMessageBox)]
        return opened.call_args_list, left

    def test_the_button_opens_recent_changes_for_the_running_version(self):
        from gui.about import CHANGES_BUTTON
        calls, left = self._about(lambda box: next(
            button for button in box.buttons() if button.text() == CHANGES_BUTTON).click())
        self.assertEqual(calls, [mock.call(None, "0.4.0")])
        self.assertEqual(left, [])

    def test_ok_and_esc_open_nothing(self):
        calls, left = self._about(lambda box: box.button(QMessageBox.Ok).click())
        self.assertEqual(calls, [])
        self.assertEqual(left, [])
        calls, left = self._about(lambda box: box.reject())
        self.assertEqual(calls, [])
        self.assertEqual(left, [])

    def test_the_toolbars_about_reaches_it(self):
        """MainWindow._show_about hands over the window and the version."""
        import tempfile
        from pathlib import Path
        from app_config import AppConfig
        from gui.main_window import MainWindow
        with tempfile.TemporaryDirectory() as tmp:
            config = AppConfig(path=Path(tmp) / "config.json")
            config.set("log_path", str(Path(tmp) / "Encounter.log"))
            config.set("update.check_enabled", False)
            win = MainWindow(config)
            win.worker_thread.quit()
            win.worker_thread.wait(3000)
            try:
                with mock.patch("gui.about.show_about") as shown:
                    win._show_about()
                shown.assert_called_once_with(
                    win, __version__, "Updates: not checked (turned off in Settings)")
            finally:
                win.close()


if __name__ == "__main__":
    unittest.main()
