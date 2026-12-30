"""Lasting problems reach the window (issue #111): a split file that cannot
be written, and the log failing to read poll after poll, are warnings shown
until they clear, not diagnostics that pass in four seconds."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from engine_events import RecordingListener
from esolog_tail import ESOLogAnalyzer, FightHistory, LogFileMonitor, LogSplitter
from tests.unit.test_gui import HAVE_QT, GuiTestCase, _ensure_app

FIXTURE = Path(__file__).resolve().parent.parent / 'fixtures' / 'golden_fight.log'


class _FullDisk:
    """A file handle whose writes fail, as on a full disk."""

    def write(self, text):
        raise OSError(28, 'No space left on device')

    def flush(self):
        pass

    def close(self):
        pass


class _FlushFails(_FullDisk):
    """Writes into the buffer go through; the flush to disk fails, which is
    how a full disk usually shows."""

    def write(self, text):
        pass

    def flush(self):
        raise OSError(28, 'No space left on device')


class TestSplitterThatCannotStart(unittest.TestCase):
    """It costs the split logs, not the fights, and says so (issues #608 and
    #488). The monitor was not made, so no fight was listed, and the window
    said "No log file"."""

    def _monitor(self, folder: Path, split_dir: Path, empty=False):
        log = folder / 'Encounter.log'
        log.write_bytes(b'' if empty else FIXTURE.read_bytes())
        recorder = RecordingListener()
        analyzer = ESOLogAnalyzer()
        analyzer.fight_history = FightHistory()
        analyzer.add_listener(recorder)
        monitor = LogFileMonitor(analyzer, log, tail_and_split=True, split_dir=split_dir)
        self.assertEqual(len(analyzer.fight_history.fights), 0 if empty else 2)
        return monitor, analyzer, recorder

    def test_a_split_folder_that_cannot_be_made(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / 'splits'
            blocker.write_text('a file where the folder should be', encoding='utf-8')
            splits = blocker / 'here'
            monitor, analyzer, recorder = self._monitor(Path(tmp), splits)
            ((_kind, source, said),) = recorder.of_kind('warning')
            self.assertEqual(source, 'split')
            self.assertTrue(said.startswith(
                f'No split logs are written: could not use the folder {splits}: '), said)
            # The log is read on, and the warning is not said again
            with open(monitor.log_file, 'ab') as log:
                log.write(FIXTURE.read_bytes())
            monitor._process_new_lines()
            self.assertEqual(len(analyzer.fight_history.fights), 4)
            self.assertEqual(len(recorder.of_kind('warning')), 1)

    def test_it_is_said_before_the_log_has_a_line(self):
        """In time for the session to come: it gets no split."""
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'splits').write_text('a file', encoding='utf-8')
            _monitor, _analyzer, recorder = self._monitor(Path(tmp), Path(tmp) / 'splits', empty=True)
        self.assertEqual([event[1] for event in recorder.of_kind('warning')], ['split'])

    def test_anything_else_it_raises(self):
        """Its own text is not shown: it can hold a name (unread_lines)."""
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
                LogSplitter, '_scan_existing_splits', side_effect=RuntimeError('@somebody')):
            _monitor, _analyzer, recorder = self._monitor(Path(tmp), Path(tmp) / 'splits')
            # The folder is free for another copy of the app
            self.assertFalse((Path(tmp) / 'splits' / LogSplitter.LOCK_NAME).exists())
        ((_kind, _source, said),) = recorder.of_kind('warning')
        self.assertIn('RuntimeError', said)
        self.assertNotIn('@somebody', said)


class TestSplitWriteWarning(unittest.TestCase):

    def test_a_failing_flush_warns_and_a_good_one_clears(self):
        lines = [line for line in FIXTURE.read_text(encoding='utf-8').splitlines()
                 if ',END_LOG' not in line]
        # After BEGIN_COMBAT, where the split is renamed and reopened (which
        # would replace the failing handle)
        third = next(i for i, line in enumerate(lines) if ',BEGIN_COMBAT' in line) + 3
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'Encounter.log'
            log.write_bytes(b'')
            recorder = RecordingListener()
            analyzer = ESOLogAnalyzer()
            analyzer.fight_history = FightHistory()
            analyzer.add_listener(recorder)
            monitor = LogFileMonitor(analyzer, log, tail_and_split=True,
                                     split_dir=Path(tmp) / 'splits')
            splitter = monitor.log_splitter

            def batch(part):
                with open(log, 'a', encoding='utf-8') as f:
                    f.write(''.join(line + '\n' for line in part))
                monitor._process_new_lines()

            try:
                batch(lines[:third])  # the split file is open from here
                # ...and before END_COMBAT, which closes the split
                end = next(i for i, line in enumerate(lines) if ',END_COMBAT' in line)
                real, splitter.file_handle = splitter.file_handle, _FlushFails()
                batch(lines[third:end - 1])
                warnings = recorder.of_kind('warning')
                self.assertEqual(len(warnings), 1)
                self.assertIn('No space left on device', warnings[0][2])
                splitter.file_handle = real
                batch(lines[end - 1:])
                self.assertEqual(recorder.of_kind('warning')[-1], ('warning', 'split', None))
            finally:
                splitter.cleanup()

    def test_warned_once_and_cleared_when_writing_works_again(self):
        lines = [line for line in FIXTURE.read_text(encoding='utf-8').splitlines()
                 if ',END_LOG' not in line]
        # The failing handle goes in after BEGIN_COMBAT (where the split is
        # renamed and reopened) and out before END_COMBAT (which closes it):
        # either would replace it, on some platforms and not others
        start = next(i for i, line in enumerate(lines) if ',BEGIN_COMBAT' in line) + 3
        end = next(i for i, line in enumerate(lines) if ',END_COMBAT' in line)
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'Encounter.log'
            log.write_bytes(b'')
            recorder = RecordingListener()
            analyzer = ESOLogAnalyzer()
            analyzer.fight_history = FightHistory()
            analyzer.add_listener(recorder)
            monitor = LogFileMonitor(analyzer, log, tail_and_split=True,
                                     split_dir=Path(tmp) / 'splits')
            splitter = monitor.log_splitter
            try:
                def batch(part):
                    with open(log, 'a', encoding='utf-8') as f:
                        f.write(''.join(line + '\n' for line in part))
                    monitor._process_new_lines()

                batch(lines[:start])
                self.assertEqual(recorder.of_kind('warning'), [])
                real, splitter.file_handle = splitter.file_handle, _FullDisk()
                batch(lines[start:end - 2])
                batch(lines[end - 2:end - 1])  # still failing: no second warning
                warnings = recorder.of_kind('warning')
                self.assertEqual(len(warnings), 1)
                self.assertEqual(warnings[0][1], 'split')
                self.assertIn('No space left on device', warnings[0][2])
                splitter.file_handle = real
                batch(lines[end - 1:])
                self.assertEqual(recorder.of_kind('warning')[-1], ('warning', 'split', None))
            finally:
                splitter.cleanup()


    def test_a_split_left_unnamed_warns_until_it_is_named(self):
        """Issue #489: a rename that fails keeps the session in its temp
        file and says so; the rename tried again at END_COMBAT clears it."""
        from unittest import mock
        lines = [line for line in FIXTURE.read_text(encoding='utf-8').splitlines()
                 if ',END_LOG' not in line]
        begin = next(i for i, line in enumerate(lines) if ',BEGIN_COMBAT' in line)
        end = next(i for i, line in enumerate(lines) if ',END_COMBAT' in line)
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'Encounter.log'
            log.write_bytes(b'')
            recorder = RecordingListener()
            analyzer = ESOLogAnalyzer()
            analyzer.fight_history = FightHistory()
            analyzer.add_listener(recorder)
            monitor = LogFileMonitor(analyzer, log, tail_and_split=True,
                                     split_dir=Path(tmp) / 'splits')
            splitter = monitor.log_splitter
            try:
                def batch(part):
                    with open(log, 'a', encoding='utf-8') as f:
                        f.write(''.join(line + '\n' for line in part))
                    monitor._process_new_lines()

                batch(lines[:begin])
                with mock.patch.object(Path, 'rename', side_effect=PermissionError('in use')):
                    batch(lines[begin:end])
                warnings = recorder.of_kind('warning')
                self.assertEqual(len(warnings), 1)
                self.assertEqual(warnings[0][1], 'split')
                self.assertTrue(warnings[0][2].startswith('Split file not named: '))
                self.assertIn('in use', warnings[0][2])
                batch(lines[end:])
                self.assertEqual(recorder.of_kind('warning')[-1], ('warning', 'split', None))
                self.assertFalse(any(p.name.endswith('-temp.log')
                                     for p in (Path(tmp) / 'splits').iterdir()))
            finally:
                splitter.cleanup()


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestPollWarning(GuiTestCase):

    def test_three_failed_polls_warn_and_a_good_one_clears(self):
        worker = self._worker()
        warnings = []
        worker.warning.connect(lambda source, message: warnings.append((source, message)))

        class Monitor:
            log_file = FIXTURE
            last_position = FIXTURE.stat().st_size
            fail = True

            def _process_new_lines(self):
                if self.fail:
                    raise MemoryError()

        worker.monitor = Monitor()
        for _ in range(worker.POLL_FAILURES_WARN + 2):
            worker._poll()
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0][0], 'poll')
        self.assertIn('keeps failing', warnings[0][1])
        worker.monitor.fail = False
        worker._poll()
        worker._poll()
        self.assertEqual(warnings[-1], ('poll', None))
        self.assertEqual(len(warnings), 2)

    def test_one_failed_poll_is_no_warning(self):
        worker = self._worker()
        warnings = []
        worker.warning.connect(lambda source, message: warnings.append((source, message)))

        class Monitor:
            log_file = FIXTURE
            last_position = FIXTURE.stat().st_size
            calls = 0

            def _process_new_lines(self):
                self.calls += 1
                if self.calls == 1:
                    raise OSError('busy')

        worker.monitor = Monitor()
        worker._poll()
        worker._poll()
        self.assertEqual(warnings, [])


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestWarningLabel(GuiTestCase):

    def test_label_shows_until_cleared(self):
        from gui.main_window import MainWindow
        _ensure_app()
        win = MainWindow(self.config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        try:
            self.assertFalse(win.warning_label.isVisibleTo(win))
            win._on_warning('split', 'Split file writing stopped: disk full')
            win._on_warning('poll', 'Reading the log keeps failing: MemoryError')
            self.assertTrue(win.warning_label.isVisibleTo(win))
            self.assertIn('disk full', win.warning_label.toolTip())
            self.assertIn('MemoryError', win.warning_label.toolTip())
            # A status message does not hide it (it is a permanent widget)
            win.statusBar().showMessage('something else', 4000)
            self.assertTrue(win.warning_label.isVisibleTo(win))
            win._on_warning('split', None)
            self.assertNotIn('disk full', win.warning_label.toolTip())
            win._on_warning('poll', None)
            self.assertFalse(win.warning_label.isVisibleTo(win))
        finally:
            win.close()


    def test_a_restart_drops_the_old_monitors_split_warning(self):
        """The review of PR #517: the new monitor never clears a warning the
        old one gave, so the restart does; the poll warning is not the
        split's and stays."""
        from gui.main_window import MainWindow
        _ensure_app()
        win = MainWindow(self.config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        try:
            win._on_warning('split', 'Split file not named: in use')
            win._on_warning('poll', 'Reading the log keeps failing: MemoryError')
            win._on_monitoring_restarting()
            self.assertNotIn('split', win._warnings)
            self.assertIn('poll', win._warnings)
        finally:
            win.close()


if __name__ == '__main__':
    unittest.main()
