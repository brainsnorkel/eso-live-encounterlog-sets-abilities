#!/usr/bin/env python3
"""Settings of the wrong kind in a config.json edited by hand (issue #491):
the default stands in for each, what was typed stays in the file until the
setting is given a new value, and the window says which they are."""

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from app_config import BY_HAND, DEFAULTS, WHOLE_FROM, AppConfig
from app_startup import run_startup_sequence
from log_archiver import LogArchiver
from recycle_bin import TRASH_NAME
from split_retention import WEEK_SECONDS, run_retention, settings_from_config

FIXTURE = Path(__file__).parents[1] / "fixtures" / "golden_fight.log"

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    HAS_QT = True
except ImportError:
    HAS_QT = False

# One of each kind JSON can hold, and the numbers no spin box can
VALUES = ("word", "7", 7, 7.5, -1, True, None, [1], ["word"], {"a": 1}, 10 ** 30,
          float("inf"), float("nan"), "")


def leaves(node, above=""):
    """Every setting and every section of *node*, by its dotted key."""
    for name, value in node.items():
        yield above + name
        if isinstance(value, dict):
            yield from leaves(value, f"{above}{name}.")


def nested(key, value) -> dict:
    """{'split': {'dir': value}} for 'split.dir'."""
    for name in reversed(key.split(".")):
        value = {name: value}
    return value


def default(key):
    """The default of the setting or section *key*."""
    node = DEFAULTS
    for name in key.split("."):
        node = node[name]
    return node


class _Folder(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.path = self.folder / "config.json"
        self.log = self.folder / "Encounter.log"
        self.log.write_bytes(FIXTURE.read_bytes())

    def config(self, settings) -> AppConfig:
        self.path.write_text(json.dumps(settings), encoding="utf-8")
        return AppConfig(path=self.path)

    def stored(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))


class TestReading(_Folder):

    def _default(self, key, value):
        """*value* is not used for *key*: its default is, and it is named."""
        with self.subTest(key=key, value=value):
            config = self.config(nested(key, value))
            self.assertEqual(config.get(key), default(key))
            self.assertEqual(list(config.wrong), [key])

    def _read(self, key, value, expected):
        with self.subTest(key=key, value=value):
            config = self.config(nested(key, value))
            self.assertEqual(config.get(key), expected)
            self.assertIs(type(config.get(key)), type(expected))
            self.assertEqual(config.wrong, {})

    def test_the_defaults_themselves_are_all_usable(self):
        config = self.config(DEFAULTS)
        self.assertEqual(config.data, DEFAULTS)
        self.assertEqual(config.wrong, {})

    def test_a_path_or_a_text_is_text(self):
        for key in ("log_path", "split.dir", "archive.dir", "banner.dir", "addons.dir",
                    "tracking.rules", "update.channel"):
            for value in (7, 7.5, True, False, 0, [], ["a"], {}, {"a": 1}):
                self._default(key, value)

    def test_a_number_is_one_the_app_can_hold(self):
        for key in ("archive.size_threshold_mb", "split.zip_after_weeks", "split.delete_after_weeks",
                    "pen_crit.force_of_nature_per_effect", "death_recap.window_s", "display.text_scale"):
            for value in ("word", "nan", "inf", [1], {"a": 1}, True, False, -1, "-1", 2 ** 31,
                          10 ** 400, float("inf"), float("-inf"), float("nan")):
                self._default(key, value)
            self._read(key, 7, 7)
            self._read(key, "7", 7)  # as it was read up to 0.85.1
            self._read(key, 2 ** 31 - 1, 2 ** 31 - 1)
            # What deletes and archives is not cut to a smaller number
            whole = key.startswith(("archive", "split"))
            for value, expected in ((7.5, 7.5), (0.5, 0.5), (7.0, 7)):
                if whole:
                    self._default(key, value)
                else:
                    self._read(key, value, expected)
            # Five thousand to some, and 5 to float()
            for value in ("5.000", "5,000", "7.5", "7.0", "1e1"):
                self._default(key, value)
            if key.startswith("split"):
                self._default(key, 0)
                self._default(key, "0")
                self._read(key, 1, 1)
            else:
                self._read(key, 0, 0)

    def test_a_switch_written_as_text_is_what_it_says(self):
        for key in ("archive.delete_original", "update.check_enabled", "privacy.hide_names"):
            for value, expected in (("false", False), ("False ", False), ("true", True),
                                    ("TRUE", True), (0, 0), (1, 1), (True, True), (False, False),
                                    ("yes", True), ("On", True), ("1", True),
                                    ("no", False), ("OFF", False), ("0", False)):
                self._read(key, value, expected)
            for value in ("word", "y", 2, -1, float("nan"), [1], [], {}, {"a": 1}):
                self._default(key, value)

    def test_the_cap_is_auto_or_a_number(self):
        for value, expected in (("auto", "auto"), (18200, 18200), ("9100", 9100)):
            self._read("pen_crit.cap", value, expected)
        for value in ("word", [1], {"a": 1}, True, float("inf")):
            self._default("pen_crit.cap", value)

    def test_a_setting_left_empty_is_not_a_wrong_one(self):
        """null is read as it was, and an empty text as null where text is not
        what the setting takes. Not for what deletes and archives: the
        archive's size raised on one, which left the log alone."""
        for key in leaves(DEFAULTS):
            if isinstance(default(key), dict):
                continue
            self._read(key, None, None)
            if key in WHOLE_FROM:
                self._default(key, "")
            elif key != "tracking.rules":  # an empty text of an old version is given the new rules
                text = key != "pen_crit.cap" and (default(key) is None or isinstance(default(key), str))
                self._read(key, "", "" if text else None)
        config = self.config({"tracking": {"rules": "", "version": DEFAULTS["tracking"]["version"]}})
        self.assertEqual((config.get("tracking.rules"), config.wrong), ("", {}))

    def test_a_section_that_is_none_is_the_default_section(self):
        for value in ("word", "", 7, [1], True):
            self._default("split", value)
        config = self.config({"split": None})
        self.assertEqual(config.get("split"), DEFAULTS["split"])
        self.assertEqual(config.wrong, {})

    def test_the_settings_beside_a_wrong_one_are_kept(self):
        config = self.config({"split": {"dir": 7, "enabled": True}, "log_path": "a.log", "newer": [1]})
        self.assertEqual((config.get("split.dir"), config.get("split.enabled"), config.get("log_path"),
                          config.get("newer")), (None, True, "a.log", [1]))
        self.assertEqual(config.wrong, {"split.dir": 7})

    def test_the_defaults_are_not_changed_by_what_is_read(self):
        before = json.dumps(DEFAULTS)
        config = self.config({"split": 7, "positions": {"ticked": {"players": ["a"]}}})
        config.set("split.dir", "a")
        config.get("positions.ticked.enemies").append("b")
        self.assertEqual(json.dumps(DEFAULTS), before)

    def test_what_the_app_keeps_for_itself_is_not_named(self):
        """Nobody chose these in Settings, so there is nothing to put right."""
        for key, value in (("window", 7), ("window.geometry", 7), ("positions", "word"),
                           ("positions.ticked", 7), ("positions.ticked.players", "word"),
                           ("graph", [1]), ("graph.rows", 7), ("graph.timeline", 10 ** 30),
                           ("history.backfill_offered", "word"), ("history.backfill_offered", "yes"),
                           ("update.skip_version", 7), ("tracking.version", "word")):
            with self.subTest(key=key):
                config = self.config(nested(key, value))
                self.assertEqual(config.get(key), default(key))
                self.assertEqual(config.wrong, {})

    def test_the_archive_marker_may_pass_two_gigabytes(self):
        """It is a log's size in bytes; put back to 0, it would have the
        same log archived again at every start."""
        for size in (2 ** 31, 5 * 2 ** 30):
            self._read("archive.size_at_last_archive", size, size)

    def test_an_archive_marker_that_is_none_is_named(self):
        """The one the app keeps for itself that a job goes by: the default,
        0, makes all of the log new since the last archive."""
        for value in ("word", [1], -1, True):
            self._default("archive.size_at_last_archive", value)

    def test_a_setting_only_a_hand_edit_makes_is_checked_too(self):
        """Settings has no row for it, so the defaults do not have it either."""
        key = "update.check_interval_min"
        self.assertIsNone(AppConfig(path=self.path).get(key))
        for value, expected in ((5, 5), ("5", 5), (100000, 100000), (None, None)):
            self._read(key, value, expected)
        for value in ("word", [1], -1, True, float("inf")):
            with self.subTest(value=value):
                config = self.config(nested(key, value))
                self.assertEqual((config.get(key), config.wrong), (None, {key: value}))
                config.save()
                self.assertEqual(self.stored()["update"]["check_interval_min"], value)
        self.assertEqual(list(BY_HAND), [key])

    def test_usable_asks_after_settings_and_sections(self):
        config = self.config({"split": {"dir": 7}, "archive": "word"})
        for keys, expected in ((("split.dir",), False), (("split",), False), (("split.enabled",), True),
                               (("archive",), False), (("archive.dir",), False), (("log_path",), True),
                               (("log_path", "split"), False), ((), True)):
            with self.subTest(keys=keys):
                self.assertIs(config.usable(*keys), expected)

    def test_a_review_s_copy_has_the_same(self):
        config = self.config({"split": {"dir": 7}})
        copy = config.snapshot()
        self.assertEqual(copy.wrong, {"split.dir": 7})
        copy.wrong.clear()
        self.assertEqual(config.wrong, {"split.dir": 7})


class TestSaving(_Folder):

    def test_a_wrong_value_stays_in_the_file(self):
        """Closing the app saves: what was typed is there to be put right."""
        rules = ["Major Force | uptime", "Major Slayer | uptime"]
        config = self.config({"tracking": {"rules": rules}, "split": {"dir": 7}, "pen_crit": "word"})
        config.set("window.geometry", "abcd")
        config.save()
        stored = self.stored()
        self.assertEqual((stored["tracking"]["rules"], stored["split"]["dir"], stored["pen_crit"]),
                         (rules, 7, "word"))
        self.assertEqual(stored["window"]["geometry"], "abcd")
        self.assertEqual(sorted(AppConfig(path=self.path).wrong), ["pen_crit", "split.dir", "tracking.rules"])
        # The app itself goes on with the defaults
        self.assertEqual(config.get("pen_crit"), DEFAULTS["pen_crit"])

    def test_until_it_is_given_a_new_one(self):
        config = self.config({"split": {"dir": 7, "zip_after_weeks": "word"}})
        config.set("split.dir", "D:/splits")
        self.assertEqual(config.wrong, {"split.zip_after_weeks": "word"})
        config.save()
        self.assertEqual(self.stored()["split"]["dir"], "D:/splits")
        self.assertEqual(self.stored()["split"]["zip_after_weeks"], "word")

    def test_a_setting_of_a_wrong_section_puts_the_section_right(self):
        config = self.config({"split": "word", "archive": 7})
        config.set("split.enabled", True)
        self.assertEqual(config.wrong, {"archive": 7})
        config.save()
        self.assertEqual(self.stored()["split"], {**DEFAULTS["split"], "enabled": True})

    def test_what_the_app_notes_for_itself_does_not(self):
        """An archive's size at the first start, or a release skipped, had the
        defaults saved over the section that was typed."""
        typed = {"archive": ["D:/archives"], "update": "beta", "tracking": 7}
        config = self.config(typed)
        for key in ("archive.size_at_last_archive", "update.skip_version", "tracking.version"):
            config.set(key, 5)
        self.assertEqual(config.wrong, typed)
        config.save()
        self.assertEqual({name: self.stored()[name] for name in typed}, typed)
        config = self.config({"archive": {"size_at_last_archive": "word", "dir": 7}})
        config.set("archive.size_at_last_archive", 5)  # its own it does end
        self.assertEqual(config.wrong, {"archive.dir": 7})

    def test_a_setting_whose_name_begins_the_same_is_another(self):
        config = self.config({"split": {"dir": 7}, "log_path": [1]})
        config.set("split.dir_other", 1)
        config.set("log_path_other", 1)
        self.assertEqual(config.wrong, {"split.dir": 7, "log_path": [1]})


class TestWhatItCost(_Folder):

    def _grown(self, megabytes):
        """The log has grown by *megabytes* since its last archive."""
        return mock.patch.object(LogArchiver, "growth_since_last_archive",
                                 return_value=megabytes * 1024 * 1024)

    def test_an_archive_size_left_empty_is_the_default(self):
        archiver = LogArchiver(self.config({"archive": {"size_threshold_mb": None}}))
        with self._grown(1024):
            self.assertFalse(archiver.should_auto_archive(self.log))
        with self._grown(1025):
            self.assertTrue(archiver.should_auto_archive(self.log))

    def test_no_log_is_archived_by_a_default_that_stands_in(self):
        """The size meant was 5 GB: the default is 1, and the log is deleted
        once it is archived."""
        for wrong in ({"size_threshold_mb": "5 GB"}, {"size_threshold_mb": "5,000"},
                      {"size_threshold_mb": [5000]}, {"size_threshold_mb": 10 ** 11},
                      {"size_threshold_mb": "1.5"}, {"size_threshold_mb": 1.5}, {"size_threshold_mb": ""},
                      {"size_threshold_mb": "5.000"}, {"size_threshold_mb": 5.0},
                      {"size_at_last_archive": "word"}, {"size_at_last_archive": [1]},
                      {"size_threshold_mb": 5000, "dir": [1]}):
            with self.subTest(wrong=wrong), self._grown(2000):
                config = self.config({"log_path": str(self.log),
                                      "archive": {"delete_original": True, "size_threshold_mb": 1, **wrong}})
                self.assertIsNone(run_startup_sequence(config, [], attach_monitor=False).archive_path)
                self.assertTrue(self.log.exists())
        with self._grown(2000):
            config = self.config({"log_path": [1], "archive": {"size_threshold_mb": 1}})
            self.assertFalse(LogArchiver(config).should_auto_archive(self.log))
            # The size put right, it is archived and deleted, as asked
            config = self.config({"log_path": str(self.log),
                                  "archive": {"delete_original": True, "size_threshold_mb": "5 GB"}})
            config.set("archive.size_threshold_mb", 1500)
            self.assertIsNotNone(run_startup_sequence(config, [], attach_monitor=False).archive_path)
            self.assertFalse(self.log.exists())

    def test_archive_now_does_not_choose_another_folder_or_log(self):
        for settings, named in (({"archive": {"dir": [1], "delete_original": True}}, "archive.dir"),
                                ({"log_path": 7, "archive": {"delete_original": True}}, "log_path")):
            with self.subTest(named=named):
                said = []
                archiver = LogArchiver(self.config(settings))
                archiver.add_listener(mock.Mock(on_archive_event=said.append))
                self.assertIsNone(archiver.archive(self.log))
                self.assertTrue(self.log.exists())
                self.assertEqual([event.kind for event in said], ["skipped"])
                self.assertTrue(said[0].reason.endswith(f"value for {named}"), said[0].reason)
                self.assertEqual(list(self.folder.glob("*.zip")), [])
        # Its size and the last archive's have no say when a player asks for it
        archiver = LogArchiver(self.config({"archive": {"size_threshold_mb": "word", "size_at_last_archive": [1]}}))
        self.assertIsNotNone(archiver.archive(self.log))
        self.assertEqual(list(archiver.config.wrong), ["archive.size_threshold_mb"])

    def test_a_log_is_not_deleted_by_a_switch_that_says_false(self):
        out = self.folder / "archives"
        out.mkdir()
        for value in ("false", "no", "word", [1]):
            with self.subTest(value=value):
                self.log.write_bytes(FIXTURE.read_bytes())
                archiver = LogArchiver(self.config({"archive": {"dir": str(out), "delete_original": value}}))
                self.assertIsNotNone(archiver.archive(self.log))
                self.assertTrue(self.log.exists())

    def test_no_split_is_moved_or_zipped_by_a_default_that_stands_in(self):
        """The run itself, on files of its own and with a bin that only takes
        their names. Up to 0.85.1 an age it could not read ended the run."""
        now = time.time()

        def split(folder, weeks):
            folder.mkdir(exist_ok=True)
            stamp = time.strftime("%y%m%d%H%M%S", time.localtime(now - weeks * WEEK_SECONDS))
            path = folder / f"{stamp}-Sunspire-vet.log"
            path.write_bytes(b"x")
            os.utime(path, (now - weeks * WEEK_SECONDS,) * 2)
            return path.name

        def run(settings):
            binned = []
            done = run_retention(settings_from_config(self.config(settings)), lambda event: None,
                                 now=now, trash=lambda path: binned.append(path.name))
            return sorted(binned), done.zipped if done else 0

        logs, chosen = self.folder / "logs", self.folder / "chosen"
        names = [split(logs, weeks) for weeks in (60, 8 / 7, 0.01)]
        split(chosen, 0.01)
        log = logs / "Encounter.log"
        log.write_bytes(b"")
        on = {"delete_enabled": True, "delete_after_weeks": 10}
        # The bin does take what is due
        self.assertEqual(run({"log_path": str(log), "split": on}), (names[:1], 0))
        self.assertEqual(run({"log_path": str(log), "split": {**on, "delete_after_weeks": 1}}),
                         (sorted(names[:2]), 0))
        self.assertEqual(run({"log_path": str(log), "split": {**on, "dir": str(chosen)}}), ([], 0))
        for wrong in ({"dir": [str(chosen)]}, {"dir": 7}, {"delete_after_weeks": "104 weeks"},
                      {"delete_after_weeks": "1.5"}, {"delete_after_weeks": 1.5}, {"delete_after_weeks": "0.5"},
                      {"delete_after_weeks": 0}, {"delete_after_weeks": "0"}, {"delete_after_weeks": -1},
                      {"delete_after_weeks": "1.000"}, {"delete_after_weeks": 1.0},
                      {"delete_after_weeks": 10 ** 10}, {"delete_after_weeks": ""}, {"zip_after_weeks": "1.5", "zip_enabled": True},
                      {"zip_after_weeks": 1.5, "zip_enabled": True, "delete_enabled": False}):
            with self.subTest(wrong=wrong):
                self.assertEqual(run({"log_path": str(log), "split": {**on, **wrong}}), ([], 0))
        self.assertEqual(run({"log_path": [str(log)], "split": {**on, "dir": str(logs)}}), ([], 0))

    def test_splits_are_not_deleted_by_an_age_that_is_none(self):
        """Up to 0.85.1 -1 was an age every split had passed, and true was
        one week. Nor by the default in its place: two years were meant, or
        never, and it is one."""
        for value in (-1, True, "word", "104 weeks", [104], 10 ** 10):
            with self.subTest(value=value):
                config = self.config({"log_path": str(self.log),
                                      "split": {"delete_enabled": True, "delete_after_weeks": value}})
                self.assertFalse(settings_from_config(config).active)
                config.set("split.delete_after_weeks", 104)
                self.assertEqual(settings_from_config(config).delete_weeks, 104)

    def test_nor_by_a_folder_that_is_none(self):
        """The log's own folder is the default, and its splits are others."""
        split = {"delete_enabled": True, "delete_after_weeks": 10, "zip_enabled": True}
        for settings in ({"log_path": str(self.log), "split": {**split, "dir": [1]}},
                         {"log_path": [1], "split": split},
                         {"log_path": str(self.log), "split": {**split, "zip_after_weeks": "word"}}):
            with self.subTest(settings=settings):
                self.assertFalse(settings_from_config(self.config(settings)).active)
        # Something wrong elsewhere is no reason to stop
        chosen = settings_from_config(self.config(
            {"log_path": str(self.log), "split": split, "archive": 7, "display": "word"}))
        self.assertEqual((chosen.zip_weeks, chosen.delete_weeks), (4, 10))

    def test_the_engine_starts_on_every_kind_of_value(self):
        for key in leaves(DEFAULTS):
            if key == "log_path":
                continue  # its default looks for this machine's own log
            for value in VALUES:
                with self.subTest(key=key, value=value):
                    run_startup_sequence(self.config({"log_path": str(self.log), **nested(key, value)}), [])


@unittest.skipUnless(HAS_QT, "PySide6 not installed")
class TestTheWindow(_Folder):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def window(self, settings):
        from gui.main_window import MainWindow
        window = MainWindow(self.config({"log_path": str(self.log), "update": {"check_enabled": False},
                                         **settings}))
        self.addCleanup(window.close)
        return window

    def _settings(self, window, answer):
        from gui.settings_dialog import SettingsDialog
        with mock.patch.object(SettingsDialog, "exec", lambda dialog: getattr(SettingsDialog, answer)):
            window._open_settings()

    def test_settings_opens_on_every_kind_of_value(self):
        from gui.settings_dialog import SettingsDialog
        for key in leaves(DEFAULTS):
            if key.split(".")[0] in ("window", "positions", "graph", "history"):
                continue  # not in Settings
            for value in ("word", [1], 10 ** 30, float("inf"), -1):
                with self.subTest(key=key, value=value):
                    SettingsDialog(self.config(nested(key, value))).deleteLater()

    def test_the_window_opens_and_names_them(self):
        window = self.window({"split": {"dir": [1]}, "tracking": {"rules": ["a"]}})
        said = window.warning_label.toolTip()
        self.assertIn("config.json", window.warning_label.text())
        self.assertIn("split.dir", said)
        self.assertIn("tracking.rules", said)
        self.assertFalse(window.warning_label.isHidden())

    def test_the_window_opens_with_a_log_path_that_is_a_list(self):
        self.assertIn("log_path", self.window({"log_path": [1]}).warning_label.toolTip())

    def test_the_jobs_that_wait_are_named(self):
        archive, splits = "Encounter.log is not archived by itself", f"moved to the {TRASH_NAME}"
        on = {"delete_enabled": True}
        for settings, waiting in (({"archive": {"size_threshold_mb": "5 GB"}}, [archive]),
                                  ({"split": {"delete_after_weeks": "word", **on}}, [splits]),
                                  ({"split": {"zip_after_weeks": "word", "zip_enabled": True}}, [splits]),
                                  ({"split": {"delete_after_weeks": "word"}}, []),
                                  ({"log_path": [1], "split": on}, [splits, archive]),
                                  ({"display": {"text_scale": "word"}, "split": on}, [])):
            with self.subTest(settings=settings):
                said = self.window(settings).warning_label.toolTip()
                self.assertIn("unusable value", said)
                self.assertEqual([job for job in (splits, archive) if job in said], waiting)

    def test_an_archive_puts_the_size_at_the_last_one_right(self):
        window = self.window({"archive": {"size_at_last_archive": "word"}})
        self.assertIn("size_at_last_archive", window.warning_label.toolTip())
        window.config.set("archive.size_at_last_archive", 5)
        window._on_archive_event(mock.Mock(kind="completed", original_deleted=False, kept_reason="",
                                           archive_path=self.folder / "a.zip"))
        self.assertTrue(window.warning_label.isHidden())

    def test_a_full_disk_is_said_before_it(self):
        """The label is cut at 90 characters, and this one lasts (issue #490)."""
        window = self.window({"split": {"dir": [1]}})
        window._on_warning("lines", "3 lines of the log could not be read")
        self.assertTrue(window.warning_label.text().startswith("⚠ 3 lines"))
        window._on_warning("split", "Split file writing stopped: no space left on the disk")
        self.assertTrue(window.warning_label.text().startswith("⚠ Split file writing stopped"))

    def test_a_save_that_starts_the_deleting_again_asks(self):
        """It was on in the file, and deleted nothing for want of an age."""
        from gui.settings_dialog import SettingsDialog
        for weeks, asks in ((52, False), ("word", True)):
            with self.subTest(weeks=weeks):
                dialog = SettingsDialog(self.config({
                    "log_path": str(self.log),
                    "split": {"delete_enabled": True, "delete_after_weeks": weeks}}))
                self.addCleanup(dialog.deleteLater)
                self.assertIs(dialog._delete_needs_asking(), asks)

    def test_nothing_is_said_of_settings_that_are_right(self):
        self.assertTrue(self.window({}).warning_label.isHidden())

    def test_closing_keeps_the_window_s_place(self):
        """Up to 0.85.1 the close stopped halfway, the engine's thread left
        running."""
        window = self.window({"window": "word"})
        window.close()
        self.assertFalse(window.worker_thread.isRunning())
        self.assertIsInstance(self.stored()["window"]["geometry"], str)

    def test_a_save_in_settings_puts_them_right(self):
        window = self.window({"split": {"dir": [1]}})
        self._settings(window, "Rejected")
        self.assertFalse(window.warning_label.isHidden())
        self._settings(window, "Accepted")
        self.assertTrue(window.warning_label.isHidden())
        self.assertIsNone(self.stored()["split"]["dir"])

    def test_rules_written_in_settings_are_not_added_to(self):
        """The rules in the file are none and of an old version: the ones
        written in their place are of this one."""
        from gui.settings_dialog import SettingsDialog
        for rules in (["a"], None, 7):
            with self.subTest(rules=rules):
                config = self.config({"tracking": {"rules": rules, "version": 5}})
                dialog = SettingsDialog(config)
                self.addCleanup(dialog.deleteLater)
                dialog.rules_edit.setPlainText("Major Slayer = 93109 on group")
                dialog.apply_to_config()
                config.save()
                self.assertEqual(AppConfig(path=self.path).get("tracking.rules"), "Major Slayer = 93109 on group")

    def test_a_save_that_starts_the_deleting_again_can_be_refused(self):
        """accept() itself, with the question answered no and then yes."""
        from gui import settings_dialog
        old = time.time() - 60 * WEEK_SECONDS
        split = self.folder / f"{time.strftime('%y%m%d%H%M%S', time.localtime(old))}-Sunspire-vet.log"
        newest = self.folder / f"{time.strftime('%y%m%d%H%M%S')}-Sunspire-vet.log"
        for path, when in ((split, old), (newest, time.time())):
            path.write_bytes(b"x")
            os.utime(path, (when, when))
        config = self.config({"log_path": str(self.log),
                              "split": {"delete_enabled": True, "delete_after_weeks": "104 weeks"}})
        dialog = settings_dialog.SettingsDialog(config)
        self.addCleanup(dialog.deleteLater)
        with mock.patch.object(dialog, "confirm_delete", return_value=False) as asked:
            dialog.accept()
            self.assertEqual((asked.call_count, dialog.result()), (1, 0))
            asked.return_value = True
            dialog.accept()
            self.assertEqual((asked.call_count, dialog.result()), (2, 1))

    def test_a_save_counts_for_a_setting_without_a_row(self):
        """The banner's rows are on Windows only: elsewhere the warning would
        have stayed for good."""
        from gui.settings_dialog import SettingsDialog
        config = self.config({"split": {"dir": 7}, "banner": {"dir": 7}})
        dialog = SettingsDialog(config)
        self.addCleanup(dialog.deleteLater)
        if hasattr(dialog, "banner_enabled"):
            del dialog.banner_enabled
        dialog.apply_to_config()
        config.save()
        self.assertEqual(config.wrong, {})
        self.assertIsNone(self.stored()["banner"]["dir"])

    def test_the_text_size_and_hide_names_put_their_own_right(self):
        window = self.window({"display": {"text_scale": "word"}, "privacy": {"hide_names": "word"}})
        window.set_text_size(100)
        window._watch_settings()  # the second's tick
        self.assertNotIn("text_scale", window.warning_label.toolTip())
        self.assertIn("hide_names", window.warning_label.toolTip())
        window.hide_names_action.trigger()
        window._watch_settings()
        self.assertTrue(window.warning_label.isHidden())


if __name__ == "__main__":
    unittest.main()
