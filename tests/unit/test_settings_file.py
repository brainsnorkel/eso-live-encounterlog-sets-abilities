#!/usr/bin/env python3
"""config.json itself (issue #491): a file that is damaged or held when it is
read, a save that fails, and two copies of the app, or a player with an editor,
at the one file. test_wrong_settings.py has the values of the wrong kind."""

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import app_config
from app_config import DEFAULTS, HELD, AppConfig
from log_archiver import LogArchiver
from split_retention import settings_from_config, settings_usable

FIXTURE = Path(__file__).parents[1] / "fixtures" / "golden_fight.log"

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    HAS_QT = True
except ImportError:
    HAS_QT = False

MINE = {"log_path": "D:/my.log", "split": {"dir": "D:/splits", "enabled": True},
        "tracking": {"version": DEFAULTS["tracking"]["version"], "rules": "mine = 1 on group\n"}}
TEXT = json.dumps(MINE, indent=2).encode()
DAMAGED = {"cut short": TEXT[:-10], "a comma too many": TEXT.replace(b'"D:/my.log"', b'"D:/my.log",'),
           "a list": b"[1, 2]", "a word": b'"word"', "not UTF-8": b"\xff\xfe" + TEXT}


class _Folder(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.path = self.folder / "config.json"
        # No test waits for a held file
        patch = mock.patch.object(app_config.time, "sleep")
        self.slept = patch.start()
        self.addCleanup(patch.stop)

    def config(self, content=None) -> AppConfig:
        if content is not None:
            self.path.write_bytes(content if isinstance(content, bytes) else json.dumps(content).encode())
        return AppConfig(path=self.path)

    def stored(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def kept(self) -> list:
        """The files beside config.json."""
        return sorted(p.name for p in self.folder.iterdir() if p != self.path)

    def failing(self, method, times=10 ** 6, error=None, only=None):
        """Path.*method* raising *error* the first *times* times it is asked
        of a file of this folder, or of the one named *only*."""
        real, left = getattr(Path, method), [times]
        error = error or PermissionError(13, "Permission denied")

        def call(path, *args, **kwargs):
            if path.parent == self.folder and (only is None or path.name == only) and left[0] > 0:
                left[0] -= 1
                raise error
            return real(path, *args, **kwargs)
        return mock.patch.object(Path, method, call)


class TestADamagedFile(_Folder):

    def test_it_is_kept_and_the_app_starts_on_the_defaults(self):
        for what, content in DAMAGED.items():
            with self.subTest(what):
                for name in self.kept():
                    (self.folder / name).unlink()
                config = self.config(content)
                self.assertEqual(config.data, DEFAULTS)
                (name,) = self.kept()
                self.assertRegex(name, r"^config\.json\.bad-\d{12}$")
                self.assertIn(name, config.unread)
                self.assertEqual((self.folder / name).read_bytes(), content)
                self.assertEqual(self.path.read_bytes(), content)  # until something is saved
                config.set("window.geometry", "x")
                self.assertTrue(config.save())
                self.assertEqual(self.stored()["window"]["geometry"], "x")
                self.assertEqual(self.kept(), [name])
                self.assertEqual((self.folder / name).read_bytes(), content)

    def test_the_same_one_is_kept_once(self):
        """The app ended before its first save starts on it again."""
        self.config(TEXT[:-10])
        with mock.patch.object(app_config.time, "strftime", lambda _format: "270101000000"):
            again = self.config()
            self.assertEqual(len(self.kept()), 1)
            self.assertIn(self.kept()[0], again.unread)
            self.config(TEXT[:-11])
        self.assertEqual(len(self.kept()), 2)

    def test_one_left_empty_by_a_crash_is_not_worth_keeping(self):
        for content in (b"", b"\0" * 400, b"\r\n"):
            with self.subTest(content=content[:4]):
                config = self.config(content)
                self.assertIn("damaged", config.unread)
                self.assertEqual(self.kept(), [])
                self.assertTrue(config.save())

    def test_it_is_not_written_over_when_no_copy_can_be_made(self):
        damaged = TEXT[:-10]
        with mock.patch("builtins.open", side_effect=OSError(28, "No space left on device")):
            config = self.config(damaged)
            self.assertIn("damaged", config.unread)
            self.assertNotIn("kept", config.unread)
            self.assertFalse(config.save())
        self.assertEqual(self.path.read_bytes(), damaged)
        self.assertIn("copy", config.unsaved)
        self.assertTrue(config.save())  # there is room again
        self.assertEqual([(self.folder / name).read_bytes() for name in self.kept()], [damaged])

    def test_a_copy_cut_short_is_not_left(self):
        real = open

        class Full:
            def __init__(self, *args):
                self.file = real(*args)

            def __enter__(self):
                return self

            def __exit__(self, *_):
                self.file.close()

            def write(self, data):
                self.file.write(data[:5])
                raise OSError(28, "No space left on device")

        with mock.patch("builtins.open", Full):
            self.config(TEXT[:-10])
        self.assertEqual(self.kept(), [])

    def test_a_byte_order_mark_is_no_damage(self):
        """Notepad can put one in front."""
        config = self.config(b"\xef\xbb\xbf" + TEXT)
        self.assertEqual((config.get("log_path"), config.unread, self.kept()), ("D:/my.log", "", []))

    def test_one_damaged_while_the_app_runs_is_kept_too(self):
        config = self.config(TEXT)
        self.path.write_bytes(TEXT[:-10])
        self.assertTrue(config.save())
        self.assertEqual(self.stored()["log_path"], "D:/my.log")
        (name,) = self.kept()
        self.assertEqual((self.folder / name).read_bytes(), TEXT[:-10])

    def test_a_first_start_has_nothing_to_say(self):
        config = self.config()
        self.assertEqual((config.unread, config.unsaved, config.data), ("", "", DEFAULTS))
        self.assertTrue(config.save())
        self.assertEqual(self.stored(), DEFAULTS)


class TestAHeldFile(_Folder):

    def test_it_is_read_once_it_is_let_go(self):
        with self.failing("read_bytes", times=5):
            config = self.config(TEXT)
        self.assertEqual((config.get("log_path"), config.unread), ("D:/my.log", ""))
        self.assertEqual(self.slept.call_count, 5)

    def test_it_is_not_written_over(self):
        with self.failing("read_bytes"):
            config = self.config(TEXT)
            self.assertEqual((config.unread, config.data), (HELD, DEFAULTS))
            config.set("window.geometry", "x")
            self.assertFalse(config.save())
        self.assertEqual(self.path.read_bytes(), TEXT)
        self.assertEqual(config.unsaved, "Permission denied")
        # Let go, it takes what this run changed and keeps the rest
        self.assertTrue(config.save())
        self.assertEqual(self.stored()["window"]["geometry"], "x")
        self.assertEqual((self.stored()["log_path"], self.stored()["split"]["dir"], self.stored()["tracking"]),
                         ("D:/my.log", "D:/splits", MINE["tracking"]))
        self.assertEqual((config.unsaved, config.unread, self.kept()), ("", HELD, []))

    def test_a_save_in_settings_does_not_put_the_defaults_over_it(self):
        """Settings gives every setting its value: those left at the default
        are no choice against the file's own."""
        with self.failing("read_bytes"):
            config = self.config(TEXT)
        config.set("split.dir", "D:/other")
        config.set("log_path", None)
        config.confirmed()
        config.save()
        self.assertEqual((self.stored()["split"]["dir"], self.stored()["log_path"]), ("D:/other", "D:/my.log"))
        self.assertEqual(config.unread, HELD)

    def test_a_file_that_is_gone_is_not_waited_for(self):
        self.config()
        self.slept.assert_not_called()


class TestNoJobGoesByTheDefaults(_Folder):
    """All of them stand in for the player's own, which may keep a log of
    5 GB where the default archives one of 1 (the module's docstring)."""

    def _held(self):
        with self.failing("read_bytes", only="config.json"):
            return self.config(TEXT)

    def test_none_runs_until_the_file_or_settings_says(self):
        log = self.folder / "Encounter.log"
        log.write_bytes(FIXTURE.read_bytes())
        for what, config in (("damaged", self.config(TEXT[:-10])), ("held", self._held())):
            with self.subTest(what), mock.patch.object(LogArchiver, "growth_since_last_archive",
                                                       return_value=2 ** 40):
                said = []
                archiver = LogArchiver(config)
                archiver.add_listener(mock.Mock(on_archive_event=said.append))
                self.assertFalse(archiver.should_auto_archive(log))
                self.assertIsNone(archiver.archive(log))
                self.assertEqual([(event.kind, event.reason) for event in said], [("skipped", config.unread)])
                config.set("split.delete_enabled", True)
                config.set("split.dir", str(self.folder))
                self.assertFalse(settings_from_config(config).active)
                self.assertFalse(settings_usable(config.snapshot()))
                config.confirmed()  # a Save in Settings
                self.assertIs(archiver.should_auto_archive(log), what == "damaged")
                self.assertIs(settings_from_config(config).active, what == "damaged")

    def test_a_file_that_is_read_or_not_there_holds_nothing_up(self):
        for content in (None, TEXT):
            self.assertTrue(self.config(content).usable("archive", "split", "log_path"))


class TestASaveThatFails(_Folder):

    def test_it_says_why_and_leaves_the_file_as_it_was(self):
        config = self.config(TEXT)
        config.set("log_path", "D:/other.log")
        with self.failing("replace"):
            self.assertFalse(config.save())
        self.assertEqual(config.unsaved, "Permission denied")
        self.assertEqual((self.path.read_bytes(), self.kept()), (TEXT, []))
        self.assertTrue(config.save())
        self.assertEqual((self.stored()["log_path"], config.unsaved), ("D:/other.log", ""))

    def test_a_file_held_for_a_moment_is_tried_again(self):
        config = self.config(TEXT)
        with self.failing("replace", times=2):
            self.assertTrue(config.save())
        self.assertEqual(config.unsaved, "")

    def test_a_full_disk(self):
        config = self.config(TEXT)
        with mock.patch.object(app_config.os, "fsync", side_effect=OSError(28, "No space left on device")):
            self.assertFalse(config.save())
        self.assertEqual((config.unsaved, self.path.read_bytes(), self.kept()),
                         ("No space left on device", TEXT, []))

    def test_what_a_failed_save_had_to_say_is_not_lost_to_another_copy(self):
        config, other = self.config(TEXT), self.config()
        config.set("log_path", "D:/other.log")
        with self.failing("replace"):
            config.save()
        other.set("log_path", "D:/third.log")
        other.save()
        config.save()
        self.assertEqual(self.stored()["log_path"], "D:/other.log")

    def test_two_threads_save_one_after_the_other(self):
        """The window's and the engine's (an archive notes the log's size)."""
        config = self.config(TEXT)
        results, inside, most = [], [], []

        def fsync(_file):
            inside.append(1)
            threading.Event().wait(0.002)
            most.append(len(inside))
            inside.pop()
        patch = mock.patch.object(app_config.os, "fsync", fsync)
        patch.start()
        self.addCleanup(patch.stop)

        def work(name):
            for number in range(25):
                config.set(f"window.{name}", number)
                results.append(config.save())
        threads = [threading.Thread(target=work, args=(name,)) for name in ("geometry", "splitter")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual((set(results), max(most), self.kept()), ({True}, 1, []))
        self.assertEqual((self.stored()["window"]["geometry"], self.stored()["window"]["splitter"]), (24, 24))


class TestTwoAtOneFile(_Folder):

    def test_each_copy_of_the_app_keeps_its_own_choices(self):
        one, two = self.config(TEXT), self.config()
        one.set("log_path", "D:/first.log")
        one.save()
        two.set("window.geometry", "x")
        two.save()
        one.set("split.dir", "D:/first")
        one.save()
        two.save()
        stored = self.stored()
        self.assertEqual((stored["log_path"], stored["split"]["dir"], stored["window"]["geometry"]),
                         ("D:/first.log", "D:/first", "x"))
        # Each goes on with what it started with
        self.assertEqual((two.get("log_path"), two.get("split.dir")), ("D:/my.log", "D:/splits"))
        self.assertIsNone(one.get("window.geometry"))

    def test_the_later_choice_of_one_setting_wins(self):
        one, two = self.config(TEXT), self.config()
        for config, value in ((one, "a"), (two, "b"), (one, "c"), (two, "d"), (one, "e")):
            config.set("log_path", value)
            config.save()
            self.assertEqual(self.stored()["log_path"], value)

    def test_a_choice_saved_once_is_not_made_again(self):
        """This copy's next save is over something else: what was chosen
        elsewhere since stays, the value from before both among it."""
        one, two = self.config(TEXT), self.config()
        one.set("log_path", "D:/first.log")
        one.save()
        two.set("log_path", "D:/second.log")
        two.save()
        one.save()
        self.assertEqual(self.stored()["log_path"], "D:/second.log")
        one.set("split.dir", "D:/first")
        one.save()
        self.path.write_text(json.dumps({**self.stored(), "split": MINE["split"]}), encoding="utf-8")
        one.save()
        self.assertEqual(self.stored()["split"]["dir"], "D:/splits")

    def test_a_section_given_as_a_whole_is_a_choice_of_all_in_it(self):
        one, two = self.config(TEXT), self.config()
        two.set("graph", {"timeline": "below", "rows": {"a": True}})
        two.save()
        one.set("graph", {"timeline": "above", "rows": {"b": False}})
        one.save()
        self.assertEqual(self.stored()["graph"], {"timeline": "above", "rows": {"b": False}})

    def test_a_save_in_settings_leaves_a_correction_made_by_hand(self):
        config = self.config({"split": {"dir": 7}})
        self.path.write_text(json.dumps({"split": {"dir": "D:/right"}}), encoding="utf-8")
        config.set("split.dir", None)  # as Settings shows it, the default in place of the 7
        config.confirmed()
        config.save()
        self.assertEqual(self.stored()["split"]["dir"], "D:/right")

    def test_a_save_in_settings_changes_only_what_was_changed(self):
        one, two = self.config(TEXT), self.config()
        one.set("log_path", "D:/first.log")
        one.save()
        two.set("log_path", "D:/my.log")  # as Settings shows it there
        two.set("split.dir", "D:/second")
        two.confirmed()
        two.save()
        self.assertEqual((self.stored()["log_path"], self.stored()["split"]["dir"]), ("D:/first.log", "D:/second"))

    def test_a_file_corrected_by_hand_while_the_app_runs_stays_corrected(self):
        config = self.config({"split": {"dir": 7}, "archive": 7, "pen_crit": {"cap": "word"}, "banner": {"dir": [1]}})
        self.path.write_bytes(json.dumps({"split": {"dir": "D:/new"}, "archive": {"dir": "D:/a"}, "log_path": "D:/new.log",
                                          "pen_crit": {}, "banner": {"dir": [1]}}).encode())
        config.save()
        stored = self.stored()
        self.assertEqual((stored["split"]["dir"], stored["archive"]["dir"], stored["log_path"], stored["pen_crit"]["cap"]),
                         ("D:/new", "D:/a", "D:/new.log", "auto"))
        self.assertEqual(config.wrong, {"banner.dir": [1]})
        self.assertEqual(stored["banner"]["dir"], [1])
        config.save()
        self.assertEqual(self.stored(), stored)

    def test_an_archive_leaves_a_section_spoilt_by_hand_as_it_is(self):
        """The size at the last archive is the app's note, no choice of the
        player's: it does not put the defaults over what is being typed."""
        config = self.config(MINE)
        self.path.write_text(json.dumps({**MINE, "archive": ["D:/archives"]}), encoding="utf-8")
        config.save()
        for size in (5, 6):
            config.set("archive.size_at_last_archive", size)
            config.save()
            self.assertEqual(self.stored()["archive"], ["D:/archives"])
        config.set("archive.dir", "D:/other")
        config.save()
        self.assertEqual(self.stored()["archive"]["dir"], "D:/other")

    def test_a_section_spoilt_by_hand_and_put_right(self):
        config = self.config(TEXT)
        for split in ({"dir": "D:/b"}, "word", {"dir": "D:/c"}, "word"):
            now = self.stored()
            now["split"] = split
            self.path.write_text(json.dumps(now), encoding="utf-8")
            self.assertTrue(config.save())
            stored = self.stored()["split"]
            self.assertEqual(stored if split == "word" else stored["dir"], split if split == "word" else split["dir"])
        config.set("split.dir", "D:/mine")
        config.save()
        self.assertEqual(self.stored()["split"], {**DEFAULTS["split"], "enabled": True, "dir": "D:/mine"})

    def test_a_key_of_a_newer_version_and_a_rule_with_a_dot_are_kept(self):
        config, newer = self.config(TEXT), self.config()
        newer.set("later.thing", {"a.b": 1})
        newer.set("graph", {"timeline": "above", "rows": {"Dr. Who": True}})
        newer.save()
        config.save()
        self.assertEqual((self.stored()["later"], self.stored()["graph"]),
                         ({"thing": {"a.b": 1}}, {"timeline": "above", "rows": {"Dr. Who": True}}))

    def test_not_a_number_is_the_same_each_time(self):
        """It equals nothing, itself included: taken for another copy's
        choice, it would outlast the Save that puts it right."""
        config = self.config({"display": {"text_scale": float("nan")}})
        config.save()
        config.set("display.text_scale", 100)
        config.save()
        self.assertEqual(self.stored()["display"]["text_scale"], 100)

    def test_true_is_not_one(self):
        one, two = self.config({"split": {"enabled": 1}}), self.config()
        one.set("split.enabled", True)
        one.save()
        two.save()
        self.assertIs(self.stored()["split"]["enabled"], True)


@unittest.skipUnless(HAS_QT, "PySide6 not installed")
class TestTheWindow(_Folder):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def window(self, config):
        from gui.main_window import MainWindow
        log = self.folder / "Encounter.log"
        log.write_bytes(FIXTURE.read_bytes())
        config.data["log_path"] = str(log)
        config.data["update"]["check_enabled"] = False
        window = MainWindow(config)
        self.addCleanup(window.close)
        return window

    def test_it_says_that_the_file_is_damaged_until_settings_is_saved(self):
        from gui.settings_dialog import SettingsDialog
        window = self.window(self.config(TEXT[:-10]))
        self.assertIn("config.json.bad-", window.warning_label.toolTip())
        self.assertIn("Encounter.log is not archived by itself", window.warning_label.toolTip())
        with mock.patch.object(SettingsDialog, "exec", lambda dialog: SettingsDialog.Accepted):
            window._open_settings()
        self.assertTrue(window.warning_label.isHidden())

    def test_it_says_that_the_file_was_held_for_as_long_as_it_runs(self):
        from gui.settings_dialog import SettingsDialog
        with self.failing("read_bytes", only="config.json"):
            window = self.window(self.config(TEXT))
        with mock.patch.object(SettingsDialog, "exec", lambda dialog: SettingsDialog.Accepted):
            window._open_settings()
        self.assertIn(HELD, window.warning_label.toolTip())
        self.assertEqual(self.stored()["split"]["dir"], "D:/splits")

    def test_it_says_that_a_save_failed_and_tries_again(self):
        from gui.main_window import UNSAVED_RETRY_S
        window = self.window(self.config({}))
        with self.failing("replace", only=f"config.json.{os.getpid()}.tmp"):
            window.set_text_size(110)
            window._ticker.timeout.emit()
            self.assertIn("could not be saved", window.warning_label.toolTip())
            self.assertIn("Permission denied", window.warning_label.toolTip())
            for _ in range(UNSAVED_RETRY_S - 1):
                window._ticker.timeout.emit()
            self.assertFalse(window.warning_label.isHidden())
        for _ in range(UNSAVED_RETRY_S - 1):
            window._ticker.timeout.emit()
        self.assertFalse(window.warning_label.isHidden())  # not tried each second
        window._ticker.timeout.emit()
        self.assertTrue(window.warning_label.isHidden())
        self.assertEqual(self.stored()["display"]["text_scale"], 110)
        window.set_text_size(100)

    def test_settings_says_which_rows_hold_a_default_for_another_value(self):
        from gui.settings_dialog import SettingsDialog
        with self.failing("read_bytes", only="config.json"):
            held = self.config(TEXT)
        for config, words in ((held, ("could not be opened", "only the ones you change")),
                              (self.config(TEXT[:-10]), ("damaged", "every setting")),
                              (self.config({"split": {"dir": 7}, "log_path": [1]}), ("log_path, split.dir",)),
                              (self.config(MINE), ())):
            with self.subTest(words=words):
                dialog = SettingsDialog(config)
                self.addCleanup(dialog.deleteLater)
                self.assertEqual(dialog.stand_ins.isHidden(), not words)
                for word in words:
                    self.assertIn(word, dialog.stand_ins.text())
                self.assertEqual(dialog.accessibleDescription(), dialog.stand_ins.text())

    def test_the_note_has_room_of_its_own(self):
        """The pages keep the height they open at without it."""
        from gui.settings_dialog import SettingsDialog
        heights = []
        for settings in (MINE, {**MINE, "split": {"dir": 7}}):
            dialog = SettingsDialog(self.config(settings))
            self.addCleanup(dialog.deleteLater)
            dialog.show()
            self.app.processEvents()
            heights.append((dialog.height(), dialog.tabs.height()))
            dialog.hide()
        self.assertGreater(heights[1][0], heights[0][0])
        self.assertAlmostEqual(heights[1][1], heights[0][1], delta=2)

    def test_nothing_is_saved_again_that_was_saved(self):
        window = self.window(self.config({}))
        window.config.save()
        with mock.patch.object(window.config, "save") as save:
            for _ in range(100):
                window._watch_settings()
        save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
