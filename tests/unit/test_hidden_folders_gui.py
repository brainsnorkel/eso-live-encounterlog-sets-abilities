#!/usr/bin/env python3
"""With Hide names on, the main window shows no folder of the reader's
(issue #567): the log's is in the Windows user's own, whose name it
gives. The page before the first fight, the message boxes, the status bar
and its lasting warning, offscreen."""

import contextlib
import os
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tests.unit.test_empty_state_gui import HAVE_QT, EmptyStateTestCase

USER = "Some Body"  # the folder that names the Windows user
GAME_LOGS = Path("Documents", "Elder Scrolls Online", "live", "Logs")
SPLIT = "261104200512-Sunspire-vet.log"


class HiddenFoldersTestCase(EmptyStateTestCase):
    """The log and its splits where the game keeps them, in USER's folder."""

    def setUp(self):
        super().setUp()
        self.splits = self.dir / USER / GAME_LOGS
        self.splits.mkdir(parents=True)
        self.log = self.splits / "Encounter.log"
        self.config.set("log_path", str(self.log))
        self.config.set("split.dir", None)

    @contextlib.contextmanager
    def _open(self, hide):
        self.config.set("privacy.hide_names", hide)
        win = self._window()
        try:
            yield win
        finally:
            win.close()

    def _refused(self, name=SPLIT):
        """What Python says of a file another program holds: the file's
        whole path is the end of it."""
        return PermissionError(13, "Permission denied", str(self.splits / name))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestThePageBeforeTheFirstFight(HiddenFoldersTestCase):

    def _page(self, win):
        """The page's text, what a screen reader is given of it, and the
        hover texts of its links."""
        view = win.fight_view
        return view.toPlainText(), view.accessible_text(), "\n".join(view._tooltips.values())

    def _assert_hidden(self, win, plain):
        for text in self._page(win):
            self.assertNotIn(USER, text)
        page, spoken, hover = self._page(win)
        self.assertIn(str(GAME_LOGS / "Encounter.log"), page)
        self.assertIn(str(GAME_LOGS / "Encounter.log"), spoken)
        self.assertIn(f"Open {plain.name} for review", hover)

    def _assert_whole(self, win, plain):
        page, spoken, hover = self._page(win)
        self.assertIn(str(self.log), page)
        self.assertIn(str(self.log), spoken)
        self.assertIn(f"Open {plain} for review", hover)

    def test_the_switch_on_from_the_start(self):
        """It is saved, so the next start has it on."""
        plain, _zipped = self._split_files()
        with self._open(hide=True) as win:
            win._on_waiting_for_log(str(self.log))
            self._assert_hidden(win, plain)

    def test_a_flip_redraws_the_page(self):
        plain, _zipped = self._split_files()
        with self._open(hide=False) as win:
            win._on_waiting_for_log(str(self.log))
            self._assert_whole(win, plain)
            win.hide_names_action.setChecked(True)
            self._assert_hidden(win, plain)
            win.hide_names_action.setChecked(False)
            self._assert_whole(win, plain)

    def test_a_flip_leaves_the_page_where_it_was_scrolled(self):
        """As a fight's page: the reader is looking at it, about to take
        the picture."""
        from PySide6.QtWidgets import QApplication
        self._split_files()
        with self._open(hide=False) as win:
            win.resize(700, 320)
            win.show()
            win._on_waiting_for_log(str(self.log))
            QApplication.processEvents()
            bar = win.fight_view.verticalScrollBar()
            self.assertGreater(bar.maximum(), 30, "the page fits the pane")
            bar.setValue(30)
            win.hide_names_action.setChecked(True)
            QApplication.processEvents()
            self.assertEqual(bar.value(), 30)

    def test_a_flip_does_not_list_the_folders_again(self):
        """On a disk that is asleep that takes seconds, with the whole path
        on the page until it is done."""
        import recent_activity
        plain, _zipped = self._split_files()
        with self._open(hide=False) as win:
            win._on_waiting_for_log(str(self.log))
            with mock.patch("recent_activity.scan", wraps=recent_activity.scan) as scan:
                win.hide_names_action.setChecked(True)
            scan.assert_not_called()
            self._assert_hidden(win, plain)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestAPathInAText(unittest.TestCase):

    def test_a_drive_on_its_own_stays(self):
        """It names nobody, and a message about a drive says nothing
        without it. An error's own words double the backslash."""
        from gui.name_mask import file_names_only
        for text in ("a.log: the Recycle Bin is set to delete at once on C:\\",
                     "[WinError 3] The system cannot find the path specified: 'Z:\\\\'",
                     "E:\\, D:\\ and C:\\."):
            self.assertEqual(file_names_only(text), text)
        self.assertEqual(file_names_only("C:\\.hidden\\a.log, D:\\'87\\b.log"), "a.log, b.log")

    def test_the_folders_go_and_the_rest_stays(self):
        """A share and a drive typed in small letters are paths as well, and
        what comes after a path is the reason for the message."""
        from gui.name_mask import file_names_only
        for where in (rf"C:\Users\{USER}\splits", rf"c:\users\{USER}\splits", rf"\\nas\homes\{USER}",
                      f"/home/{USER}/splits", f"D:/{USER}/splits"):
            path = f"{where}{'/' if '/' in where else chr(92)}{SPLIT}"
            for text, left in (
                    (f"Monitoring {path}", f"Monitoring {SPLIT}"),
                    (f"could not create {path}: {PermissionError(13, 'Permission denied', path)}",
                     f"could not create {SPLIT}: [Errno 13] Permission denied: '{SPLIT}'")):
                with self.subTest(text):
                    self.assertEqual(file_names_only(text), left)
        self.assertEqual(file_names_only("12 MB/s, 3 / 10"), "12 MB/s, 3 / 10")

    def test_an_error_of_two_files_names_both(self):
        """A rename that was refused, with the folder of each."""
        from gui.name_mask import file_names_only
        for folder in (f"D:\\\\{USER}\\\\splits\\\\", f"\\\\\\\\nas\\\\{USER}\\\\", f"/home/{USER}/splits/"):
            with self.subTest(folder):
                self.assertEqual(file_names_only(f"[Errno 13] denied: '{folder}a.log' -> '{folder}b.log'"),
                                 "[Errno 13] denied: 'a.log' -> 'b.log'")


class TestAPathFromTheGamesFolder(unittest.TestCase):

    @unittest.skipUnless(HAVE_QT, "PySide6 not installed")
    def test_what_is_left_of_it(self):
        from gui.name_mask import from_game_folder
        in_documents = str(GAME_LOGS / "Encounter.log")
        proton = ("steamapps", "compatdata", "306130", "pfx", "drive_c", "users", "steamuser")
        for folders, left in (
                ((USER, *GAME_LOGS.parts), in_documents),
                ((USER, "OneDrive", *GAME_LOGS.parts), in_documents),
                # An employer's name is as much the reader's as their own
                ((USER, "OneDrive - Some Company", *GAME_LOGS.parts), in_documents),
                ((USER, ".steam", "steam", *proton, *GAME_LOGS.parts), in_documents),
                # Typed by hand in Settings
                ((USER, "documents", "elder scrolls online", "live", "logs"),
                 str(Path("documents", "elder scrolls online", "live", "logs", "Encounter.log"))),
                # The Documents folder has another name, or there is none
                ((USER, "OneDrive", "Dokumente", *GAME_LOGS.parts[1:]),
                 str(Path(*GAME_LOGS.parts[1:], "Encounter.log"))),
                # The test server's
                ((USER, *GAME_LOGS.parts[:2], "pts", "Logs"),
                 str(Path(*GAME_LOGS.parts[:2], "pts", "Logs", "Encounter.log"))),
                # Kept somewhere else: any of its folders can be a name
                ((USER, "logs"), "Encounter.log"),
                # So can one below the game's that the game does not make
                (("Elder Scrolls Online", USER), "Encounter.log"),
                (("Elder Scrolls Online", USER, "live", "Logs"), "Encounter.log"),
                ((USER, *GAME_LOGS.parts, USER), "Encounter.log")):
            with self.subTest(folders=folders):
                self.assertEqual(from_game_folder(Path("C:/Users", *folders, "Encounter.log")), left)

    @unittest.skipUnless(HAVE_QT, "PySide6 not installed")
    def test_no_path_is_no_place(self):
        """The log's folder was not found: the page says so in words."""
        from gui.name_mask import from_game_folder
        self.assertEqual(from_game_folder(""), "")


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheMessages(HiddenFoldersTestCase):

    def _boxes(self, act):
        """The texts of the message boxes that *act* brings up."""
        texts = []
        with mock.patch("gui.main_window.QMessageBox") as box:
            box.warning.side_effect = box.information.side_effect = (
                lambda _parent, _title, text: texts.append(text))
            act()
        return texts

    def _assert_box(self, act, whole, name):
        """The one box *act*, given a window, brings up: *whole* paths with
        the switch off, and with it on *name* and no folder."""
        for hide in (False, True):
            with self.subTest(hide=hide), self._open(hide) as win:
                [text] = self._boxes(lambda win=win: act(win))
                if hide:
                    self.assertIn(name, text)
                    self.assertNotIn(USER, text)
                else:
                    self.assertIn(str(whole), text)

    def test_a_log_that_is_gone(self):
        """The path is in the error's own words as well."""
        gone = self.splits / SPLIT
        self._assert_box(lambda win: win._start_review(str(gone)), gone, SPLIT)

    def test_a_log_another_program_holds(self):
        from gui.review_runner import ReviewEvent
        held = self.splits / SPLIT
        event = ReviewEvent("failed", str(held), reason=f"PermissionError: {self._refused()}")
        self._assert_box(lambda win: win._on_review_event(event), held, SPLIT)

    def test_a_zip_that_cannot_be_listed(self):
        zipped = self.splits / f"{SPLIT}.zip"
        with zipfile.ZipFile(zipped, "w") as zf:
            zf.writestr(SPLIT, "")
        with mock.patch("gui.main_window.log_members", side_effect=self._refused(zipped.name)):
            self._assert_box(lambda win: win._request_review_of(str(zipped)), zipped, zipped.name)

    def test_a_zip_that_is_damaged(self):
        """Really damaged: zipfile's own error for it is no OSError, and it
        left the window without a word (issue #578). The one cut short was
        read as a plain log, "No completed fights found"."""
        zipped = self.splits / f"{SPLIT}.zip"
        with zipfile.ZipFile(zipped, "w") as zf:
            zf.writestr(SPLIT, "")
        raw = zipped.read_bytes()
        listed = raw.rfind(b"PK\x01\x02")
        for damage, data in (("its list of files", raw[:listed] + b"XXXX" + raw[listed + 4:]),
                             ("cut short", raw[:-10])):
            zipped.write_bytes(data)
            with self.subTest(damage), mock.patch("gui.review_runner.ReviewRunner.replay") as replay:
                self._assert_box(lambda win: win._request_review_of(str(zipped)), zipped, zipped.name)
                replay.assert_not_called()

    def test_nothing_is_loading_once_the_box_is_up(self):
        """The status bar went on saying so until the next message."""
        with self._open(hide=False) as win:
            self._boxes(lambda: win._request_review_of(str(self.splits / "gone.log")))
            self.assertEqual(win.statusBar().currentMessage(), "")

    def test_a_folder_that_is_a_whole_drive(self):
        """The box about the split folder names it, and a drive has no name
        but its letter."""
        from gui.review_runner import ReviewEvent
        event = ReviewEvent("failed", "E:\\", reason="PermissionError: [Errno 13] Permission denied: 'E:\\\\'")
        with self._open(hide=True) as win:
            [text] = self._boxes(lambda: win._on_review_event(event))
            if os.name == "nt":  # a share has no name either, and can be somebody's
                self.assertNotIn(USER, win._shown_path(f"\\\\nas\\{USER}\\"))
        self.assertEqual(text.count("E:\\"), 2, text)

    def test_a_log_with_no_finished_fight(self):
        log = self.splits / SPLIT
        self._assert_box(lambda win: win._on_review_loaded(str(log), []), log, SPLIT)

    def _assert_line(self, act, hidden):
        """The status bar's line after *act*, given a window: the folder is
        in it with the switch off, and with it on *hidden* is."""
        for hide in (False, True):
            with self.subTest(hide=hide), self._open(hide) as win:
                act(win)
                # Python has a path with an apostrophe in double quotes
                line = win.statusBar().currentMessage().replace('"', "'")
                if hide:
                    self.assertIn(hidden, line)
                    self.assertNotIn(USER, line)
                else:
                    self.assertIn(USER, line)

    def test_the_status_bars_errors(self):
        from engine_events import ArchiveEvent
        from split_retention import RetentionEvent
        skipped = f"{SPLIT}: {self._refused()}"
        for name, act, hidden in (
                ("the archive", lambda win: win._on_archive_event(
                    ArchiveEvent("skipped", reason=str(self._refused("Archives")))),
                 "Permission denied: 'Archives'"),
                ("a split left as it was", lambda win: win._on_retention_event(
                    RetentionEvent("completed", skipped=[skipped])),
                 f"1 left as they were: {SPLIT}: [Errno 13] Permission denied: '{SPLIT}'"),
                ("the tidying", lambda win: win._on_retention_event(
                    RetentionEvent("failed", reason=f"PermissionError: {self._refused('Logs')}")),
                 "Permission denied: 'Logs'"),
                ("the reading", lambda win: win._on_diagnostic(
                    f"poll error: {self._refused('Encounter.log')}"),
                 "Permission denied: 'Encounter.log'"),
                ("the score banner", lambda win: win._on_banner_finished(
                    None, f"Score banner: Windows PowerShell could not start: {self._refused('ocr.txt')}"),
                 "could not start: [Errno 13] Permission denied: 'ocr.txt'")):
            with self.subTest(name):
                self._assert_line(act, hidden)

    def test_the_tidying_that_could_not_start(self):
        with mock.patch("split_retention.settings_from_config", side_effect=self._refused("Logs")):
            self._assert_line(lambda win: win._start_retention(), "Permission denied: 'Logs'")

    def test_the_progress_of_one_log_of_several_in_a_zip(self):
        """The one log shown by its zip's path and its own name (log_open),
        on the bar for as long as it is read. The last step takes the line
        away, which it knows by the label."""
        import review_load
        from app_startup import build_analyzer
        zipped = self.splits / "raid-week.zip"
        with zipfile.ZipFile(zipped, "w") as zf:
            zf.writestr("monday.log", "")
            zf.writestr("tuesday.log", "")
        steps = []
        review_load.replay_log(build_analyzer(self.config, []), zipped, "monday.log",
                               progress=lambda *step: steps.append(step))
        label = steps[0][0]
        self.assertIn(str(zipped), label)
        for hide in (False, True):
            with self.subTest(hide=hide), self._open(hide) as win:
                win._on_parse_progress(label, 45, 100)
                line = win.statusBar().currentMessage()
                self.assertEqual(line, "Parsing raid-week.zip › monday.log  45%" if hide else f"{label}  45%")
                win._on_parse_progress(label, 100, 100)
                self.assertEqual(win.statusBar().currentMessage(), "")

    def test_monitoring_and_loading_with_the_switch_on_from_the_start(self):
        """It is saved, and these two lines come up at every start and for
        every log opened."""
        log = self.splits / SPLIT
        with self._open(hide=True) as win:
            win._on_monitoring_started(str(self.log))
            self.assertEqual(win.statusBar().currentMessage(), "Monitoring Encounter.log")
            log.write_text("", encoding="utf-8")
            win.request_review.disconnect(win._start_review)
            win._request_review_of(str(log))
            self.assertEqual(win.statusBar().currentMessage(), f"Loading {SPLIT}…")

    def test_the_lasting_warning_and_its_hover(self):
        """It stays for as long as the trouble does, so a flip draws it
        again, whole when the switch goes off. The path is in it twice, the
        second time in the error's own words."""
        where = self.splits / "261104200512-temp.log"
        with self._open(hide=False) as win:
            win._on_warning("split", f"Split file writing stopped: could not create {where}: {self._refused(where.name)}")
            for hide in (True, False, True):
                win.hide_names_action.setChecked(hide)
                label, hover = win.warning_label.text(), win.warning_label.toolTip()
                if hide:
                    self.assertIn(f"could not create {where.name}: [Errno 13] Permission denied", hover)
                    for text in (label, hover):
                        self.assertIn(f"could not create {where.name}: ", text)
                        self.assertNotIn(USER, text)
                else:  # the label is cut at 90 letters
                    self.assertIn(str(where), hover)

    def test_the_warning_of_a_split_folder_that_cannot_be_used(self):
        """Issue #608: the engine's words for it, with the folder's name left."""
        with self._open(hide=True) as win:
            win._on_warning("split", f"No split logs are written: could not use the folder {self.splits}:"
                                     " The system cannot find the path specified")
            for text in (win.warning_label.text(), win.warning_label.toolTip()):
                self.assertIn(f"could not use the folder {self.splits.name}: The system", text)
                self.assertNotIn(USER, text)

    def test_a_line_that_is_up_at_the_flip(self):
        from PySide6.QtCore import QTimer
        with self._open(hide=False) as win:
            win._on_monitoring_started(str(self.log))
            self.assertEqual(win.statusBar().currentMessage(), f"Monitoring {self.log}")
            win.hide_names_action.setChecked(True)
            self.assertEqual(win.statusBar().currentMessage(), "Monitoring Encounter.log")
            # And goes by itself, for "Last entry" to be seen again
            self.assertTrue([timer for timer in win.statusBar().findChildren(QTimer) if timer.isActive()])

    def test_a_line_with_no_path_is_left_as_it_is(self):
        """One shown until the next replaces it, too: shown again, it would
        go after 8 seconds (Qt times a line with a child of the bar)."""
        from PySide6.QtCore import QTimer
        with self._open(hide=False) as win:
            for line in ("Old split logs, 3 of 10: Zipping a.log", "Read 3 / 10, 1.2 GB"):
                win.statusBar().showMessage(line)
                win.hide_names_action.setChecked(True)
                self.assertEqual(win.statusBar().currentMessage(), line)
                self.assertEqual(win.statusBar().findChildren(QTimer), [])
                win.hide_names_action.setChecked(False)


if __name__ == "__main__":
    unittest.main()
