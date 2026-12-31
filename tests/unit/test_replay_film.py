#!/usr/bin/env python3
"""scripts/capture_replay_film.py films a real log's fight for the home page
(issue #677). What must hold for every film: no player's name in a picture,
the log's writer included, and the shots joined so that the film loops. The
fight here is the positions window tests' made-up one."""

import importlib.util
import os
import tempfile
import unittest
from argparse import ArgumentTypeError
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import _ensure_app
from tests.unit.test_positions_window_gui import (
    START,
    PositionsTestCase,
    session,
    split_and_states,
)

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "capture_replay_film", ROOT / "scripts" / "capture_replay_film.py")
film = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(film)


class TestShots(unittest.TestCase):

    def test_a_shot_is_two_times_into_the_fight(self):
        self.assertEqual(film.shot_ms("1:58-2:36"), (118_000, 156_000))
        self.assertEqual(film.shot_ms("7.5-10"), (7_500, 10_000))
        for wrong in ("2:36-1:58", "1:58", "1:58-", "a-b", ""):
            with self.subTest(wrong=wrong), self.assertRaises(ArgumentTypeError):
                film.shot_ms(wrong)

    def _joined(self, shots, fade):
        """The film's pictures, a blended one as 'under>over'."""
        with mock.patch.object(film, "blended", lambda under, over, share: f"{under}>{over}"):
            return list(film.joined([iter(shot.split()) for shot in shots], fade))

    def test_the_last_shot_leads_back_into_the_first(self):
        # The film starts at a3, the picture after the last it ends on
        self.assertEqual(self._joined(["a1 a2 a3 a4 a5 a6", "b1 b2 b3 b4 b5"], 2),
                         ["a3", "a4", "a5>b1", "a6>b2", "b3", "b4>a1", "b5>a2"])

    def test_one_shot_leads_back_into_itself(self):
        self.assertEqual(self._joined(["a1 a2 a3 a4 a5"], 2), ["a3", "a4>a1", "a5>a2"])


class TestNamesShown(unittest.TestCase):

    def test_a_name_is_found_whole_in_any_capitals_and_without_its_at_sign(self):
        names = {"@Some.One", "Dee"}
        self.assertEqual(film.names_shown(names, "3  @some.one: the last 5 s"), ["@Some.One"])
        self.assertEqual(film.names_shown(names, "Some.One's Companion, DEE"), ["@Some.One", "Dee"])
        self.assertEqual(film.names_shown(names, "a deed by Somebody"), [])


class TestTheFilmsWindow(PositionsTestCase):
    NAMES = frozenset({"@tester", "@mender", "@dealer", "@stranger",
                       "Tank Char", "Heal Char", "Dps Char", "Lead Leaver", "Stranger Char"})

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # @healer and @dps are words of the window's table too
        lines = [line.replace('"@healer"', '"@mender"').replace('"@dps"', '"@dealer"')
                 for line in session()]
        cls.log, cls.path, cls.fights, cls.states = split_and_states(cls.root, lines, "film.log")
        cls.entry = cls.fights[0]

    def _film_window(self):
        window = film.film_window(_ensure_app(), self.entry, self.states)
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        return window

    def test_every_player_is_looked_for(self):
        self.assertEqual(film.names_of(self.entry), self.NAMES)

    def test_the_logs_writer_is_hidden_too(self):
        # Hide names keeps them in the app's own window
        self.assertEqual(film.names_shown(self.NAMES, film.words_of(self._window(hide=True))),
                         ["@tester"])
        window = self._film_window()
        self.assertEqual(film.names_shown(self.NAMES, film.words_of(window)), [])
        self.assertTrue(all(window.names().hides(name) for name in self.NAMES))

    def test_the_pictures_follow_the_fight_at_the_speed_asked_for(self):
        window, seen = self._film_window(), []
        for picture in film.frames(_ensure_app(), window, 1000, 4, 5, fps=10):
            seen.append(window.moment() - START)
            self.assertEqual((picture.width(), picture.height()),
                             (window.width() * window.devicePixelRatioF(),
                              window.height() * window.devicePixelRatioF()))
        self.assertEqual(seen, [1000, 1500, 2000, 2500])

    def test_a_name_in_a_picture_stops_the_film(self):
        window = self._window(hide=True)
        with self.assertRaises(SystemExit) as stopped:
            next(film.frames(_ensure_app(), window, 1000, 4, 5))
        self.assertIn("names", str(stopped.exception.code))
        self.assertNotIn("tester", str(stopped.exception.code))

    def test_a_shot_past_the_fights_end_stops_the_film(self):
        # The fight is 12 s long; from its end on, Play would start it again
        window = self._film_window()
        for start in (11_000, 12_000, 15_000):
            with self.subTest(start=start), self.assertRaises(SystemExit) as stopped:
                next(film.frames(_ensure_app(), window, start, 30, 5))
            self.assertIn("ends within", str(stopped.exception.code))
        # 29 pictures after the first at 30 a second, at 5x: 4.83 s
        self.assertEqual(len(list(film.frames(_ensure_app(), window, 7_100, 30, 5))), 30)

    def test_the_first_picture_shown_says_one_time(self):
        """The film's still is that picture: its header and its clock agree."""
        window, fade = self._film_window(), 5
        said = [(window.fight_label.text(), window.clock.text())
                for _picture in film.frames(_ensure_app(), window, 1000, 8, 5, fade, fps=10)]
        header, clock = said[fade]
        self.assertEqual(clock, "0:03.5")
        self.assertIn(f"{clock} of", header)
        self.assertNotIn(said[fade - 1][1], said[fade - 1][0])


class TestTheFiles(unittest.TestCase):

    def test_a_still_that_cannot_be_written_stops_before_the_film(self):
        from PySide6.QtGui import QImage
        _ensure_app()
        picture = QImage(4, 4, QImage.Format_RGB32)
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(film.subprocess, "Popen") as started, \
                self.assertRaises(SystemExit) as stopped:
            film.encode("ffmpeg", [picture], Path(folder) / "a.mp4",
                        Path(folder) / "no such folder" / "a.webp", 31)
        self.assertIn("still", str(stopped.exception.code))
        started.assert_not_called()

    def test_a_film_too_large_leaves_the_last_one_as_it_was(self):
        def encode(_ffmpeg, _pictures, made, still, _quality):
            made.write_bytes(b"x" * (film.MAX_BYTES + 1))
            still.write_bytes(b"still")
            return 2, 2, 1

        with tempfile.TemporaryDirectory() as folder:
            out, log = Path(folder), Path(folder) / "a.log"
            log.write_text("", encoding="utf-8")
            (out / film.FILM).write_bytes(b"the last one")
            with mock.patch.object(film.sys, "platform", "win32"), \
                    mock.patch.multiple(film, start_app=mock.DEFAULT, film_window=mock.DEFAULT,
                                        find_ffmpeg=mock.DEFAULT, encode=encode,
                                        load_fight=lambda log, boss: (None, None)), \
                    self.assertRaises(SystemExit) as stopped:
                film.main(["--log", str(log), "--out", str(out)])
            self.assertIn("more than", str(stopped.exception.code))
            self.assertEqual((out / film.FILM).read_bytes(), b"the last one")
            self.assertFalse((out / film.STILL).exists())

    def test_a_shot_too_short_to_blend_is_refused_before_the_log_is_read(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "a.log"
            log.write_text("", encoding="utf-8")
            read = InterruptedError("the log is read")
            with mock.patch.object(film.sys, "platform", "win32"), \
                    mock.patch.multiple(film, start_app=mock.DEFAULT, find_ffmpeg=mock.DEFAULT,
                                        load_fight=mock.Mock(side_effect=read)):
                for shots, speed in (("1:58-2:00", "5"), ("1:58-2:36 5:36-5:38.4", "5"),
                                     ("0:01-0:01.4", "1")):
                    given = [part for shot in shots.split() for part in ("--shot", shot)]
                    with self.subTest(shots=shots), self.assertRaises(SystemExit) as stopped:
                        film.main(["--log", str(log), "--speed", speed, *given])
                    self.assertIn("too short", str(stopped.exception.code))
                # As long as the blend is enough, and so are the film's own shots
                for given in (["--shot", "1:58-2:00.5"], []):
                    with self.subTest(given=given), self.assertRaises(InterruptedError):
                        film.main(["--log", str(log), *given])

    def test_no_ffmpeg_is_said_before_anything_is_read(self):
        with mock.patch.object(film.shutil, "which", return_value=None), \
                self.assertRaises(SystemExit) as stopped:
            film.find_ffmpeg()
        self.assertIn("ffmpeg", str(stopped.exception.code))


if __name__ == "__main__":
    unittest.main()
