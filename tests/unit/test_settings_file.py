#!/usr/bin/env python3
"""config.json itself (issue #491): a file that is damaged or held when it is
read, a save that fails, and two copies of the app, or a player with an editor,
at the one file. test_wrong_settings.py has the values of the wrong kind."""

import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import app_config
from app_config import DEFAULTS, HELD, AppConfig
from log_archiver import LogArchiver
from split_retention import (
    WEEK_SECONDS,
    run_retention,
    settings_from_config,
    settings_usable,
)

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

    def test_an_older_copy_that_cannot_be_read_does_not_stand_in_the_way(self):
        older = self.folder / "config.json.bad-250101000000"
        older.write_bytes(b"older")
        with self.failing("read_bytes", only=older.name):
            config = self.config(TEXT[:-10])
            config.set("display.text_scale", 120)
            self.assertTrue(config.save())
        self.assertEqual(older.read_bytes(), b"older")
        (name,) = [name for name in self.kept() if name != older.name]
        self.assertEqual((self.folder / name).read_bytes(), TEXT[:-10])

    def test_a_copy_of_the_same_second_is_left_alone(self):
        with mock.patch.object(app_config.time, "strftime", return_value="260101000000"):
            self.config(b"{first")
            config = self.config(b"{second")
            self.assertFalse(config.save())
        self.assertEqual((self.folder / "config.json.bad-260101000000").read_bytes(), b"{first")
        self.assertEqual(self.path.read_bytes(), b"{second")
        self.assertTrue(config.save())  # another second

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

    def test_none_runs_on_a_value_put_right_by_hand_as_the_app_runs(self):
        """The file is right, and this copy still holds the default."""
        now, log = time.time(), self.folder / "Encounter.log"
        log.write_bytes(FIXTURE.read_bytes())
        for weeks in (60, 110, 0.01):
            split = self.folder / f"{time.strftime('%y%m%d%H%M%S', time.localtime(now - weeks * WEEK_SECONDS))}-Sunspire-vet.log"
            split.write_bytes(b"x")
            os.utime(split, (now - weeks * WEEK_SECONDS,) * 2)

        def binned(config):
            gone = []
            run_retention(settings_from_config(config), lambda event: None, now=now, trash=gone.append)
            return len(gone)

        def settings(weeks, folder):
            return {"log_path": str(log), "split": {"delete_enabled": True, "delete_after_weeks": weeks},
                    "archive": {"dir": folder, "delete_original": True}}

        for weeks in (104, "2 years"):
            with self.subTest(weeks=weeks):
                config = self.config(settings("104 weeks", ["x"]))
                self.path.write_text(json.dumps(settings(weeks, str(self.folder / "right"))), encoding="utf-8")
                config.set("window.geometry", "x")
                config.save()
                self.assertEqual(self.stored()["split"]["delete_after_weeks"], weeks)
                self.assertEqual(binned(config), 0)
                self.assertIsNone(LogArchiver(config).archive(log))
                self.assertTrue(log.exists())
                self.assertIn("split.delete_after_weeks", config.stand_ins())
                self.assertEqual(binned(self.config()), 1 if weeks == 104 else 0)  # the next start

    def ages(self):
        """What the next start deletes and zips by, and whether it deletes the log."""
        settings = settings_from_config(self.config())
        return settings.delete_weeks, settings.zip_weeks, self.config().get("archive.delete_original")

    def test_two_choices_do_not_meet_in_a_job_that_deletes(self):
        """One copy switches the jobs on, for what it shows; the other, which
        shows them off, chooses what they go by, and is not asked."""
        on = {"split.delete_enabled": True, "split.zip_enabled": True, "archive.delete_original": True}
        weeks = DEFAULTS["split"]["delete_after_weeks"], DEFAULTS["split"]["zip_after_weeks"]
        for other, value, left in (("split.dir", "D:/b", (None, None, True)),
                                   ("split.delete_after_weeks", 2, (None, weeks[1], True)),
                                   ("split.zip_after_weeks", 1, (weeks[0], None, True)),
                                   ("archive.dir", "D:/b", (*weeks, False)),
                                   ("archive.size_threshold_mb", 100, (*weeks, False)),
                                   ("log_path", "D:/b.log", (None, None, False)),
                                   ("split.enabled", False, (*weeks, True)),
                                   ("display.text_scale", 120, (*weeks, True))):
            for first in ("the switches", "the other"):
                with self.subTest(other=other, first=first):
                    one, two = self.config(MINE), self.config()
                    choices = [(one, on), (two, {other: value})]
                    for config, chosen in choices if first == "the switches" else reversed(choices):
                        for key, new in chosen.items():
                            config.set(key, new)
                        config.save()
                    # The one that had to do it says so, and so does the next start
                    said = (two if first == "the switches" else one).noted
                    self.assertEqual(len(said), 3 - sum(map(bool, left)))
                    self.assertTrue(all("switched off now" in job for job in said))
                    self.assertEqual(self.config().noted, said)
                    for config in (one, two, one):  # and it stays so
                        config.set("window.geometry", "x")
                        config.save()
                    self.assertEqual(self.ages(), left)
                    self.assertEqual(self.config().get(other), value)

    def test_a_held_file_s_job_is_not_given_another_folder(self):
        text = json.dumps({**MINE, "split": {"dir": "D:/a", "delete_enabled": True}}).encode()
        for chosen, weeks in (({"split.dir": "D:/b"}, None), ({"privacy.hide_names": True}, 52),
                              ({"split.dir": "D:/b", "split.delete_enabled": True}, None)):
            with self.subTest(chosen=chosen), self.failing("read_bytes", only="config.json"):
                config = self.config(text)
            for key, value in chosen.items():
                config.set(key, value)
            config.confirmed()
            config.save()
            self.assertEqual(self.ages()[0], weeks)
            self.assertEqual(bool(config.noted), weeks is None)
            self.assertEqual(self.config().get("log_path"), "D:/my.log")

    def test_a_job_chosen_with_all_it_goes_by_stays_on(self):
        """In either copy, or by hand, in whatever form the file has it."""
        one, two = self.config(MINE), self.config()
        one.set("split.delete_enabled", True)
        one.set("split.dir", "D:/b")
        one.save()
        two.set("display.text_scale", 120)
        two.save()
        self.assertEqual((self.ages()[0], two.noted), (52, []))
        for split in ({"delete_enabled": 1}, {"delete_enabled": "yes", "delete_after_weeks": "60"},
                      {"delete_enabled": True, "delete_after_weeks": "60 weeks"}):
            with self.subTest(split=split):
                config = self.config(MINE)
                self.path.write_text(json.dumps({**MINE, "split": split}), encoding="utf-8")
                config.set("display.text_scale", 130)
                config.save()
                config.save()
                self.assertEqual(self.stored()["split"]["delete_enabled"], split["delete_enabled"])
                self.assertEqual(config.noted, [])
        # An empty text is no age, nor is 60.0, and so nobody has the job on
        for age in ("", 60.0):
            config = self.config({**MINE, "split": {"delete_enabled": True, "delete_after_weeks": age}})
            other = self.config({**MINE, "split": {"delete_after_weeks": age}})
            config.save()
            self.path.write_text(json.dumps({**MINE, "split": {"delete_enabled": True, "delete_after_weeks": age}}),
                                 encoding="utf-8")
            for key in ("split.delete_enabled", "split.delete_after_weeks"):  # a Save in Settings, which has it off
                other.set(key, other.get(key))
            other.confirmed()
            other.save()
            self.assertIsNone(self.ages()[0])
        # What this copy has of the file is in another form than the file's
        split = {"delete_enabled": "on", "delete_after_weeks": "60", "dir": "D:/a"}
        for changed in ({"dir": "D:/b"}, {"delete_after_weeks": None}, {"delete_enabled": 1, "dir": ""}):
            with self.subTest(changed=changed):
                config = self.config({**MINE, "split": split})
                self.path.write_text(json.dumps({**MINE, "split": {**split, **changed}}), encoding="utf-8")
                config.save()
                self.assertEqual((config.noted, self.ages()[0]), ([], 60 if "delete_after_weeks" not in changed else 52))

    def test_a_job_switched_off_by_a_save_stays_off_until_it_is_chosen(self):
        """Also in the copy that has it on, when the file is as it was."""
        one, two = self.config(MINE), self.config()
        two.set("split.dir", "D:/b")
        two.save()
        one.set("split.delete_enabled", True)
        one.save()
        self.assertFalse(self.stored()["split"]["delete_enabled"])
        self.assertFalse(one.get("split.delete_enabled"))  # as it says
        now = self.stored()
        now["split"]["dir"] = "D:/splits"  # as the first has it
        self.path.write_text(json.dumps(now), encoding="utf-8")
        one.save()
        self.assertIsNone(self.ages()[0])

    def test_no_job_goes_on_in_the_window_that_says_it_is_off(self):
        """And a Save there for something else does not start it again."""
        one, two = self.config({**MINE, "split": {"dir": "D:/a"}}), self.config()
        two.set("split.dir", "D:/b")
        two.set("archive.size_threshold_mb", 300)
        two.save()
        one.set("split.delete_enabled", True)
        one.set("archive.delete_original", True)
        with self.failing("replace"):
            self.assertFalse(one.save())
        self.assertTrue(one.get("split.delete_enabled"))  # nothing is off yet
        one.save()
        self.assertEqual(len(one.noted), 2)
        for _ in range(2):
            self.assertIsNone(settings_from_config(one).delete_weeks)
            self.assertFalse(one.get("archive.delete_original"))
            for key in ("split.delete_enabled", "split.dir", "archive.delete_original"):  # as Settings does
                one.set(key, one.get(key))
            one.set("display.text_scale", 120)
            one.confirmed()
            one.save()
            self.assertEqual((one.noted, self.ages()[0], self.config().get("split.dir")), ([], None, "D:/b"))

    def test_a_job_switched_off_is_said_once(self):
        """Also where another copy had it on: a Save in Settings answers it."""
        one, two = self.config(MINE), self.config()
        one.set("split.delete_enabled", True)
        one.save()
        two.set("split.dir", "D:/b")
        two.save()
        self.assertEqual(len(two.noted), 1)
        two.confirmed()
        for _ in range(2):
            two.save()
        self.assertEqual((two.noted, self.config().noted, self.ages()[0]), ([], [], None))

    def test_a_mistyped_switch_stays_as_it_was_typed(self):
        for typed in ("word", 2):
            config = self.config({**MINE, "split": {"dir": "D:/a", "delete_enabled": typed}})
            config.set("log_path", "D:/b.log")
            config.save()
            self.assertEqual((self.stored()["split"]["delete_enabled"], config.noted), (typed, []))

    def test_a_job_switched_off_by_a_save_can_be_switched_on(self):
        one, two = self.config(MINE), self.config()
        one.set("split.delete_enabled", True)
        one.save()
        two.set("split.dir", "D:/b")
        two.save()
        self.assertIsNone(self.ages()[0])
        two.set("split.delete_enabled", True)
        two.confirmed()
        two.save()
        self.assertEqual((self.ages()[0], two.noted, self.config().noted), (52, [], []))
        self.assertNotIn(app_config.NOTE, self.stored())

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

    def test_a_save_in_settings_puts_there_what_settings_showed(self):
        """Over a value put right by hand as well: Settings said so, and its
        jobs go by what it showed from then on."""
        for saved_before in (False, True):
            with self.subTest(saved_before=saved_before):
                config = self.config({"split": {"dir": 7, "zip_after_weeks": 9}})
                self.path.write_text(json.dumps({"split": {"dir": "D:/right", "zip_after_weeks": 8}}), encoding="utf-8")
                if saved_before:
                    config.save()
                config.set("split.dir", None)  # the default in place of the 7
                config.set("split.zip_after_weeks", 9)
                config.confirmed()
                config.save()
                self.assertIsNone(self.stored()["split"]["dir"])
                self.assertEqual(self.stored()["split"]["zip_after_weeks"], 8)  # no stand-in, and not changed

    def test_a_save_in_settings_changes_only_what_was_changed(self):
        one, two = self.config(TEXT), self.config()
        one.set("log_path", "D:/first.log")
        one.save()
        two.set("log_path", "D:/my.log")  # as Settings shows it there
        two.set("split.dir", "D:/second")
        two.confirmed()
        two.save()
        self.assertEqual((self.stored()["log_path"], self.stored()["split"]["dir"]), ("D:/first.log", "D:/second"))

    def test_another_form_of_the_same_value_is_no_choice(self):
        """Settings has null rules as an empty text, and a 1 as true."""
        for key, stored, row, other in (("tracking.rules", None, "", "Major Force = 61747 on group"),
                                        ("tracking.rules", "", None, "Major Force = 61747 on group"),
                                        ("privacy.hide_names", 1, True, False),
                                        ("pen_crit.piercing", None, False, True),
                                        ("split.zip_after_weeks", None, 4, 9),
                                        ("log_path", "", None, "D:/other.log")):
            with self.subTest(key=key, stored=stored):
                section, _, name = key.rpartition(".")
                one = self.config({section: {name: stored, "version": 8}} if section else {name: stored})
                two = self.config()
                one.set(key, other)
                one.save()
                two.set(key, row)
                two.set("display.text_scale", 120)
                two.save()
                self.assertEqual(self.config().get(key), other)
        # The default rules where there were none are a choice
        one = self.config({"tracking": {"rules": None, "version": DEFAULTS["tracking"]["version"]}})
        two = self.config()
        two.set("tracking.rules", "Major Force = 61747 on group")
        two.save()
        one.set("tracking.rules", DEFAULTS["tracking"]["rules"])
        one.save()
        self.assertEqual(self.config().get("tracking.rules"), DEFAULTS["tracking"]["rules"])

    def test_a_file_corrected_by_hand_while_the_app_runs_stays_corrected(self):
        config = self.config({"split": {"dir": 7}, "archive": 7, "pen_crit": {"cap": "word"}, "banner": {"dir": [1]}})
        self.path.write_bytes(json.dumps({"split": {"dir": "D:/new"}, "archive": {"dir": "D:/a"}, "log_path": "D:/new.log",
                                          "pen_crit": {}, "banner": {"dir": [1]}}).encode())
        config.save()
        stored = self.stored()
        self.assertEqual((stored["split"]["dir"], stored["archive"]["dir"], stored["log_path"]),
                         ("D:/new", "D:/a", "D:/new.log"))
        self.assertNotIn("cap", stored["pen_crit"])  # taken out
        # The defaults stand in for them here until the next start
        self.assertEqual(sorted(config.wrong), ["archive", "banner.dir", "pen_crit.cap", "split.dir"])
        self.assertEqual(list(AppConfig(path=self.path).wrong), ["banner.dir"])
        self.assertEqual(stored["banner"]["dir"], [1])
        config.save()
        self.assertEqual(self.stored(), stored)

    def test_a_section_the_app_sets_whole_is_its_choice_of_all_in_it(self):
        """Also of what another copy has chosen in it, once this one knows."""
        one, two = self.config(MINE), self.config()
        two.set("graph", {"timeline": "above", "rows": {"a": True}})
        two.set("positions.markers", {**DEFAULTS["positions"]["markers"], "elms": True})
        two.save()
        one.save()
        self.assertEqual(self.stored()["graph"]["timeline"], "above")
        one.set("graph", {"timeline": "below", "rows": {}})
        one.set("positions.markers", {**DEFAULTS["positions"]["markers"], "m0r": True})
        one.save()
        self.assertEqual(self.stored()["graph"], {"timeline": "below", "rows": {}})
        self.assertEqual((self.stored()["positions"]["markers"]["elms"],
                          self.stored()["positions"]["markers"]["m0r"]), (False, True))

    def test_the_rules_and_their_version_are_one(self):
        """A text under another version is given rules at the next start, or
        not given those it lacks."""
        old, mine = "Major Force = 61747 on group", "Major Slayer = 93109 on group"
        version = DEFAULTS["tracking"]["version"]
        with self.failing("read_bytes", only="config.json"):
            config = self.config({"tracking": {"version": 5, "rules": old}})
        config.save()
        self.assertEqual(self.stored()["tracking"], {"version": 5, "rules": old})
        config.set("tracking.rules", mine)  # a Save in Settings
        config.set("tracking.version", version)
        config.save()
        self.assertEqual(self.stored()["tracking"], {"version": version, "rules": mine})
        self.assertEqual(self.config().get("tracking.rules"), mine)
        # The version alone is nobody's choice
        config = self.config({"tracking": {"version": 5, "rules": None}})
        self.path.write_text(json.dumps({"tracking": {"version": 5, "rules": mine}}), encoding="utf-8")
        config.save()
        config.set("tracking.version", version)
        config.save()
        self.assertEqual(self.stored()["tracking"], {"version": 5, "rules": mine})
        # The same text, by another copy and as this version's
        self.path.write_text(json.dumps({"tracking": {"version": 5, "rules": mine}}), encoding="utf-8")
        one, two = self.config(), self.config()
        two.save()
        two.set("tracking.rules", mine)
        two.save()
        one.save()
        self.assertEqual(self.stored()["tracking"], {"version": version, "rules": mine})
        # An old text edited by hand before this version has saved
        for tracking in ({"version": 5, "rules": mine}, {"rules": mine}):
            with self.subTest(tracking=tracking):
                config = self.config({"tracking": {**tracking, "rules": old}})
                self.path.write_text(json.dumps({"tracking": tracking}), encoding="utf-8")
                config.save()
                self.assertEqual(self.stored()["tracking"], tracking)
                self.assertIn("Major Breach", self.config().get("tracking.rules"))

    def test_a_save_that_failed_holds_nothing_of_the_file(self):
        """Somebody else's value was there for a moment only."""
        config = self.config({**MINE, "log_path": "one"})
        self.path.write_text(json.dumps({**MINE, "log_path": "two"}), encoding="utf-8")
        with self.failing("replace"):
            self.assertFalse(config.save())
        self.path.write_text(json.dumps({**MINE, "log_path": "one"}), encoding="utf-8")
        self.assertTrue(config.save())
        self.assertEqual(self.stored()["log_path"], "one")

    def test_a_damaged_file_put_right_as_the_app_runs(self):
        """It is the next start's. Unless Settings is saved: its rows were all
        defaults that stood in, and what it showed is what counts."""
        for settings_saved in (False, True):
            with self.subTest(settings_saved=settings_saved):
                config = self.config(TEXT[:-10])
                self.path.write_bytes(TEXT)
                if settings_saved:
                    config.set("split.dir", config.get("split.dir"))
                    config.confirmed()
                config.save()
                self.assertEqual(self.stored()["split"]["dir"], None if settings_saved else "D:/splits")
                self.assertEqual(self.stored()["log_path"], "D:/my.log")
                self.assertIs(config.usable("split"), settings_saved)

    def test_what_is_taken_out_by_hand_stays_out(self):
        config = self.config({**MINE, "banner": {"dir": "D:/b"}, "newer": 1})
        config.save()
        now = self.stored()
        del now["log_path"], now["newer"], now["split"]["dir"]
        now["banner"] = {}
        self.path.write_text(json.dumps(now), encoding="utf-8")
        for _ in range(2):
            config.save()
            self.assertEqual(self.stored(), now)
        config.set("log_path", "D:/other.log")  # until it is chosen again
        config.save()
        self.assertEqual(self.stored(), {**now, "log_path": "D:/other.log"})

    def test_a_null_is_not_a_setting_left_out(self):
        """For a switch it is off, and for the rules none."""
        config = self.config({"log_path": "a"})
        self.path.write_text('{"log_path": "a", "update": {"check_enabled": null}, "tracking": {"rules": null}}',
                             encoding="utf-8")
        config.save()
        self.assertIsNone(self.stored()["update"]["check_enabled"])
        self.assertIsNone(self.stored()["tracking"]["rules"])

    def test_an_editor_in_the_middle_of_its_write_is_waited_for(self):
        """The file is empty, then whole, or held and then another."""
        new = json.dumps({**MINE, "log_path": "D:/new.log"}).encode()
        config = self.config(MINE)
        self.path.write_bytes(b"")
        self.slept.side_effect = lambda _seconds: self.path.write_bytes(new)
        self.assertTrue(config.save())
        self.assertEqual((self.stored()["log_path"], config.noted, self.kept()), ("D:/new.log", [], []))
        config = self.config(MINE)
        with self.failing("replace", times=1):
            self.assertTrue(config.save())
        self.assertEqual(self.stored()["log_path"], "D:/new.log")

    def test_an_archive_leaves_a_section_spoilt_by_hand_as_it_is(self):
        """The size at the last archive is the app's note, no choice of the
        player's: it does not put the defaults over what is being typed."""
        config = self.config(MINE)
        self.path.write_text(json.dumps({**MINE, "archive": ["D:/archives"]}), encoding="utf-8")
        config.save()
        config.set("archive.size_at_last_archive", 4)
        self.path.write_text(json.dumps({**MINE, "archive": ["D:/archives", 2]}), encoding="utf-8")
        config.save()
        self.assertEqual(self.stored()["archive"], ["D:/archives", 2])
        self.path.write_text(json.dumps({**MINE, "archive": ["D:/archives"]}), encoding="utf-8")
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
        if config.data["split"]["dir"]:
            # The engine writes this log's split there: not into a real D:/splits
            config.data["split"]["dir"] = str(self.folder / "splits")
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

    def test_a_damaged_file_put_right_by_hand_is_not_saved_over_in_settings(self):
        from gui.settings_dialog import SettingsDialog
        said = []

        def exec_(dialog):
            said.append(dialog.stand_ins.text())
            dialog.recap_window.setValue(7)
            return SettingsDialog.Accepted
        window = self.window(self.config(TEXT[:-10]))
        window.set_text_size(100)
        self.path.write_bytes(TEXT)
        with mock.patch.object(SettingsDialog, "exec", exec_):
            window._open_settings()
            window._open_settings()
        self.assertIn("only the ones you change", said[0])
        self.assertIn("start the app again to use it", window.warning_label.toolTip())
        self.assertIn("Encounter.log is not archived by itself", window.warning_label.toolTip())
        self.assertEqual((self.stored()["split"]["dir"], self.stored()["death_recap"]["window_s"]), ("D:/splits", 7))

    def test_a_damaged_file_that_only_the_app_has_written_is_none_put_right(self):
        config = self.config(TEXT[:-10])
        for _ in range(2):
            config.look_again()
            self.assertIn("the default settings are used. It is kept", config.unread)
            config.save()
        self.path.unlink()
        config.look_again()
        self.assertNotIn(config.unread, app_config.LEFT_ALONE)
        good = self.config(MINE)
        self.path.write_text(json.dumps({**MINE, "log_path": "D:/b.log"}), encoding="utf-8")
        good.look_again()
        self.assertEqual(good.unread, "")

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

    def test_it_says_that_the_file_was_damaged_as_the_app_ran(self):
        """The settings in use are written, so a comma too many is not what
        the next start finds, and the player hears where the edit went."""
        from gui.settings_dialog import SettingsDialog
        window = self.window(self.config(MINE))
        self.path.write_bytes(TEXT.replace(b'"D:/my.log"', b'"D:/typed.log",'))
        window.set_text_size(100)
        window._ticker.timeout.emit()
        (name,) = [name for name in self.kept() if ".bad-" in name]
        self.assertIn("damaged while the app ran", window.warning_label.toolTip())
        self.assertIn(name, window.warning_label.toolTip())
        self.assertNotIn("not archived", window.warning_label.toolTip())  # the app has its settings
        with mock.patch.object(SettingsDialog, "exec", lambda dialog: SettingsDialog.Accepted):
            window._open_settings()
        self.assertTrue(window.warning_label.isHidden())

    def test_what_the_save_at_the_close_found_is_said_by_the_next_start(self):
        """An edit made while the app is open is read by the save that closes
        it, and nobody is there for what that has to say."""
        window = self.window(self.config(MINE))
        self.path.write_bytes(TEXT.replace(b'"D:/my.log"', b'"D:/typed.log",'))
        window.close()
        (name,) = [name for name in self.kept() if ".bad-" in name]
        after = self.window(self.config())
        self.assertIn("damaged while the app ran", after.warning_label.toolTip())
        self.assertIn(name, after.warning_label.toolTip())
        after.close()
        self.assertEqual(self.config().noted, [])  # and by that one alone
        self.assertNotIn(app_config.NOTE, self.stored())

    def test_another_copy_leaves_a_note_for_the_start_that_reads_it(self):
        """The one that wrote it is closed, and nobody has read it."""
        one, two = self.config(MINE), self.config()
        self.path.write_bytes(TEXT[:-10])
        one.save()
        (note,) = one.noted
        two.set("split.dir", "D:/b")
        two.save()
        two.confirmed()  # which answers what this copy has said, and that is nothing
        two.save()
        self.assertEqual((two.noted, self.stored()[app_config.NOTE]), ([], [note]))
        three = self.config()
        two.save()
        three.save()
        two.save()
        self.assertEqual((three.noted, self.config().noted), ([note], []))
        # Said again when it is so again
        for _ in range(2):
            self.path.write_bytes(TEXT[:-10])
            three.save()
            self.assertEqual((three.noted, self.stored()[app_config.NOTE]), ([note], [note]))
        three.save()
        self.assertEqual(self.config().noted, [note])

    def test_all_that_is_found_in_a_run_is_said(self):
        config = self.config(MINE)
        for damage in (b"{one", b"{two"):
            self.path.write_bytes(damage)
            with mock.patch.object(app_config.time, "strftime", return_value=damage[1:].decode()):
                config.save()
        self.assertEqual([note.split("bad-")[1][:3] for note in config.noted], ["one", "two"])
        self.assertEqual(self.config().noted, config.noted)

    def test_the_start_after_a_damaged_one_says_so_too(self):
        """It finds the defaults in the file, which nobody chose."""
        config = self.config(TEXT[:-10])
        said = config.unread
        config.save()
        config.save()
        self.assertEqual((config.unread, config.noted), (said, []))  # once here
        after = self.config()
        self.assertEqual((after.unread, after.noted), ("", [said]))
        # But not once Settings was saved
        config = self.config(TEXT[:-10])
        config.save()
        config.confirmed()
        config.save()
        self.assertEqual((config.unread, config.noted, self.config().noted), ("", [], []))
        config = self.config(TEXT[:-10])
        config.confirmed()
        config.save()
        self.assertEqual((config.noted, self.config().noted), ([], []))

    def test_a_file_held_at_the_start_and_damaged_since(self):
        """What is written then is the defaults, not "the settings in use"."""
        with self.failing("read_bytes", only="config.json"):
            config = self.config(TEXT)
        self.path.write_bytes(TEXT[:-10])
        config.save()
        (name,) = self.kept()
        self.assertIn("the default settings are used", config.unread)
        self.assertIn(name, config.unread)
        self.assertEqual((config.noted, self.config().noted), ([], [config.unread]))

    def test_a_file_held_at_the_start_and_read_by_a_save_is_known(self):
        """So a Save in Settings goes on leaving it alone, damaged since or not."""
        with self.failing("read_bytes", only="config.json"):
            config = self.config(TEXT)
        config.set("window.geometry", "x")
        config.save()
        self.path.write_bytes(TEXT[:-10])
        config.save()
        (note,) = config.noted
        self.assertIn("as the app last knew it", note)
        self.assertEqual((config.unread, self.stored()["log_path"]), (HELD, "D:/my.log"))
        config.set("log_path", None)  # its row is blank here
        config.confirmed()
        config.save()
        self.assertEqual(self.stored()["log_path"], "D:/my.log")

    def test_a_note_lasts_for_its_run_and_the_next(self):
        """However often either of them saves."""
        config = self.config(MINE)
        self.path.write_bytes(TEXT[:-10])
        config.save()
        (found,) = config.noted
        self.assertIn("damaged while the app ran", found)
        config.set("split.dir", "D:/b")
        config.save()
        self.assertEqual(self.stored()[app_config.NOTE], [found])
        after = self.config()
        after.save()
        self.assertEqual((after.noted, app_config.NOTE in self.stored()), ([found], False))
        after.save()
        self.assertEqual((after.noted, self.config().noted), ([found], []))

    def test_a_note_of_the_wrong_kind_is_none(self):
        for note in (None, 7, "x", {"a": 1}, [7]):
            self.assertEqual(self.config({**MINE, app_config.NOTE: note}).noted, [])

    def test_settings_does_not_say_saved_when_it_was_not(self):
        from gui.settings_dialog import SettingsDialog
        window = self.window(self.config({}))

        def chosen(weeks):
            def run(dialog):
                dialog.recap_window.setValue(weeks)  # one the engine reads
                return SettingsDialog.Accepted
            return run
        for run, restarts in ((lambda dialog: SettingsDialog.Accepted, False), (chosen(7), True)):
            for works in (False, True):
                window.config.set("death_recap.window_s", 3)
                with self.subTest(restarts=restarts, works=works), \
                        mock.patch.object(SettingsDialog, "exec", run), \
                        mock.patch.object(window, "_start_retention"), \
                        self.failing("replace", only="" if works else f"config.json.{os.getpid()}.tmp"):
                    window._open_settings()
                    said = window.statusBar().currentMessage()
                    self.assertEqual(said.startswith("Settings saved"), works, said)
                    self.assertEqual("not saved" in said, not works, said)
                    self.assertEqual("restarting" in said, restarts, said)

    def test_settings_says_which_rows_hold_a_default_for_another_value(self):
        from gui.settings_dialog import SettingsDialog
        with self.failing("read_bytes", only="config.json"):
            held = self.config(TEXT)
        for config, words in ((held, ("could not be used", "only the ones you change")),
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
