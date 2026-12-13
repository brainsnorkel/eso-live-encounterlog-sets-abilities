"""The grabs of a missed score banner that the user can choose from
(banner_choices): what each read of the run, which are offered, the part of
the picture kept, and the seven days they stay on disk.

The boxes are measured on real completion banners at 3840x2160 (the part read
is 2304x972, the game's centre line at 1152); the texts are made up."""
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import banner_choices as choices
from banner_capture import BannerTarget, OcrLine, matches
from banner_choices import PARTLY, READ, UNREAD

WIDTH, HEIGHT, CENTRE = 2304, 972, 1152
TITLE = OcrLine("COMPLÜED: I-14RA CITADEL", 833, 533, 626, 47)
LEFT = OcrLine("Final Score 11605", 664, 624, 258, 26)
RIGHT = OcrLine("22/24", 1575, 621, 79, 26)
FRAME = OcrLine("769", 1655, 636, 28, 15)  # a group frame's number on the same row
TARGET_NAME = OcrLine("The Warrior", 1060, 592, 180, 20)  # on the target's frame, between title and row


def _target(**overrides):
    fields = {"name": "Hel Ra Citadel", "is_vet": True, "score": 116058, "duration_ms": 817000,
              "ended_epoch": time.time(), "trial_id": 1, "vitality": 22, "vitality_max": 24}
    return BannerTarget(**{**fields, **overrides})


def _centred(text, width=300, height=26):
    return OcrLine(text, CENTRE - width // 2, 600, width, height)


def _states(reading):
    return {fact.name: (fact.state, fact.read) for fact in reading.facts}


class ReadingTests(unittest.TestCase):
    def _read(self, *lines, **target):
        return choices.read_banner(list(lines), _target(**target), CENTRE)

    def test_a_score_one_digit_short(self):
        reading = self._read(TITLE, LEFT, RIGHT)
        self.assertEqual([fact.name for fact in reading.facts],
                         ["Title", "Score", "Time", "Vitality bonus", "Revives"])
        self.assertEqual([fact.expected for fact in reading.facts],
                         ["Hel Ra Citadel", "116058", "13:37", "22000", "22/24"])
        states = _states(reading)
        self.assertEqual(states["Title"][0], READ)
        self.assertEqual(states["Score"], (PARTLY, "11605"))
        self.assertEqual(states["Time"], (UNREAD, ""))
        self.assertEqual(states["Vitality bonus"], (UNREAD, ""))
        self.assertEqual(states["Revives"], (READ, "22/24"))
        self.assertTrue(reading.on_row)
        self.assertEqual(reading.anchor, 1)
        self.assertEqual(reading.row_height, 26)
        self.assertEqual(reading.weight, 4 + 4 + 2 + 1)  # title, score, revives, "Final Score"

    def test_a_score_two_digits_out_counts_less(self):
        one = self._read(_centred("11605"))
        two = self._read(_centred("1160"))
        self.assertEqual((one.weight, two.weight), (4, 3))

    def test_a_score_two_digits_short_is_an_unbroken_piece_of_it(self):
        """Two digits of five leave three, and numbers of three stand on the
        screen for a whole burst: one that only shares digits with the score
        pushed the one picture of the banner out."""
        for score, text, seen in ((73450, "734", True), (73450, "450", True), (116058, "6058", True),
                                  (21050, "100", False), (73450, "740", False), (53213, "533", False),
                                  (73450, "73999", False), (73450, "7345099", False)):
            with self.subTest(score=score, text=text):
                reading = self._read(_centred(text), score=score)
                self.assertEqual(reading is not None, seen)
                if seen:
                    self.assertEqual((_states(reading)["Score"], reading.weight), ((PARTLY, text), 3))

    def test_a_score_read_in_two_groups(self):
        self.assertEqual(_states(self._read(_centred("Final Score 116 05")))["Score"][0], UNREAD)
        self.assertEqual(_states(self._read(_centred("Final Score 116 053")))["Score"], (PARTLY, "116053"))

    def test_no_sign_of_the_banner_gives_none(self):
        for text in ("769", "100", "+15000 POINTS REWARDED", "1/10", "The Warrior: 22", "12:00", ""):
            with self.subTest(text=text):
                self.assertIsNone(self._read(_centred(text)))
        self.assertIsNone(self._read())

    def test_a_bonus_of_nothing_is_no_sign(self):
        nothing_left = {"score": 73450, "duration_ms": 2654000, "vitality": 0, "vitality_max": 36}
        self.assertIsNone(self._read(_centred("0"), **nothing_left))
        self.assertIsNone(self._read(_centred("+0"), **nothing_left))
        reading = self._read(_centred("Vitality Bonus 0 0/35"), **nothing_left)
        states = _states(reading)
        self.assertEqual(states["Vitality bonus"], (READ, "0"))
        self.assertEqual(states["Revives"], (PARTLY, "0/35"))
        self.assertEqual(reading.weight, 2)  # the words, and the revives one digit out

    def test_the_count_of_revives_is_no_bonus(self):
        reading = self._read(_centred("Total Time 0/36"), vitality=0, vitality_max=36)
        self.assertEqual(_states(reading)["Vitality bonus"], (UNREAD, ""))

    def test_near_misses_show_but_do_not_count_alone(self):
        for text in ("22/34", "3:37", "23000"):
            with self.subTest(text=text):
                self.assertIsNone(self._read(_centred(text)))

    def test_a_time_with_its_first_digit_lost(self):
        reading = self._read(_centred("2:59 Vitality Bonus 0"), duration_ms=1979000, vitality=0)
        self.assertEqual(_states(reading)["Time"], (PARTLY, "2:59"))

    def test_the_exact_time_is_a_sign(self):
        self.assertEqual(self._read(_centred("13:37")).weight, 3)

    def test_the_title_alone(self):
        reading = self._read(TITLE)
        self.assertFalse(reading.on_row)
        self.assertEqual(reading.weight, 4)
        self.assertAlmostEqual(reading.row_height, 47 * 2 / 3)
        self.assertEqual({state for state, _read in list(_states(reading).values())[1:]}, {UNREAD})

    def test_a_title_off_the_centre_line_is_not_the_banners(self):
        self.assertIsNone(self._read(OcrLine("Hel Ra Citadel", 20, 60, 130, 18)))  # the quest tracker's

    def test_a_title_is_in_capitals(self):
        """An addon made for a trial writes the trial's name on its panel, all
        the run long; the game writes the banner's title in capitals."""
        for text in ("Hel Ra Citadel Helper 1.2.6", "Hel Ra Citadel", "hel ra citadel"):
            with self.subTest(text):
                panel = OcrLine(text, 1000, 533, 300, 26)
                self.assertIsNone(self._read(panel))
                self.assertEqual(_states(self._read(panel, LEFT))["Title"], (UNREAD, ""))
        # A letter or two read small is still one
        self.assertIsNotNone(self._read(OcrLine("COMPLETED: HEL RA CITAdEl", 833, 533, 626, 47)))

    def test_a_title_in_a_script_without_capitals(self):
        self.assertIsNotNone(self._read(OcrLine("完了: サンスパイア", 833, 533, 626, 47), name="サンスパイア"))

    def test_the_row_that_read_the_most_is_the_banners(self):
        """Read in pieces, none of them worth what an addon's line is."""
        row = (OcrLine("Final Score", 664, 624, 162, 26), OcrLine("22000", 1380, 624, 90, 26), RIGHT)
        timer = OcrLine("13:37", 1100, 900, 100, 26)
        for lines in ((TITLE, *row, timer), (*row, timer)):
            with self.subTest(len(lines)):
                reading = self._read(*lines)
                self.assertIn(lines[reading.anchor], row)
                self.assertEqual(_states(reading)["Time"], (UNREAD, ""))
                self.assertEqual(_states(reading)["Revives"], (READ, "22/24"))

    def test_a_title_counts_only_over_its_row(self):
        """The picture is cut about the row, so a title elsewhere is not in
        it: the title's own place is the banner's, unless the row shows more."""
        for other in ("13:37", "22/24", "Vitality Bonus"):
            with self.subTest(other):
                reading = self._read(TITLE, OcrLine(other, 1052, 900, 200, 26))
                self.assertEqual((reading.anchor, reading.on_row, reading.weight), (0, False, choices.TITLE_POINTS))
                self.assertEqual(_states(reading)["Title"][0], READ)
                self.assertEqual({state for state, _read in list(_states(reading).values())[1:]}, {UNREAD})
        reading = self._read(TITLE, OcrLine("Final Score 11605", 1002, 900, 300, 26))
        self.assertEqual((reading.anchor, reading.on_row), (1, True))
        self.assertEqual(_states(reading)["Title"], (UNREAD, ""))

    def test_one_common_word_is_no_sign(self):
        """An addon's 'Set Bonus' is no banner; it is worth its point beside
        a sign."""
        for text in ("Set Bonus active", "BONUS", "Vitality"):
            with self.subTest(text):
                self.assertIsNone(self._read(_centred(text)))
        for text in ("Final Score", "Total Time", "Vitality Bonus"):
            with self.subTest(text):
                self.assertEqual(self._read(_centred(text)).weight, 1)
        self.assertEqual(self._read(_centred("Bonus 22000")).weight, 2 + 1)

    def test_a_row_line_far_from_the_centre_is_not_the_banners(self):
        self.assertIsNone(self._read(OcrLine(LEFT.text, 20, 624, 258, 26)))

    def test_a_group_frames_number_does_not_set_the_row_height(self):
        self.assertEqual(self._read(RIGHT, FRAME).row_height, 26)

    def test_what_is_not_known_of_the_run_is_left_out(self):
        self.assertEqual([fact.name for fact in self._read(TITLE, vitality=None, vitality_max=None).facts],
                         ["Title", "Score", "Time"])
        self.assertEqual([fact.name for fact in self._read(TITLE, vitality_max=None).facts],
                         ["Title", "Score", "Time", "Vitality bonus"])

    def test_title_share(self):
        share = choices.title_share
        self.assertGreaterEqual(share("COMPLETED: HEL RKCITÄDEL", "Hel Ra Citadel"), choices.TITLE_LIKE)
        self.assertGreaterEqual(share(TITLE.text, "Hel Ra Citadel"), choices.TITLE_LIKE)
        self.assertLess(share("The Warrior", "Hel Ra Citadel"), choices.TITLE_LIKE)
        self.assertEqual(share("ЗАВЕРШЕНО: СОЛНЕЧНЫЙ ШПИЛЬ", "Солнечный Шпиль"), 1.0)
        self.assertEqual(share("COMPLETED", ""), 0.0)

    def test_the_target_takes_the_maximum_from_the_result(self):
        target = BannerTarget.from_result({"name": "Hel Ra Citadel", "vitality": 22, "vitality_max": 24})
        self.assertEqual((target.vitality, target.vitality_max), (22, 24))


class PickTests(unittest.TestCase):
    def _offers(self, *pairs):
        return [SimpleNamespace(at_s=at_s, reading=SimpleNamespace(weight=weight)) for at_s, weight in pairs]

    def _picked(self, *pairs):
        return [offer.at_s for offer in choices.pick(self._offers(*pairs))]

    def test_the_best_from_different_moments(self):
        offers = [(4.5, 6), (5.5, 2), (6.5, 9), (7.5, 6), (22.0, 2)]
        self.assertEqual(self._picked(*offers), [6.5, 22.0])
        self.assertEqual(self._picked((3.4, 1), *offers), [6.5, 22.0, 3.4])

    def test_the_later_of_equals_and_four_at_most(self):
        self.assertEqual(self._picked(*((3.0 * n, 2) for n in range(10))), [27.0, 24.0, 21.0, 18.0])

    def test_none_of_none(self):
        self.assertEqual(choices.pick([]), [])


class BandTests(unittest.TestCase):
    def _band(self, *lines):
        lines = list(lines)
        reading = choices.read_banner(lines, _target(), CENTRE)
        return choices.choice_band(lines, reading, WIDTH, HEIGHT, CENTRE)

    def test_the_band_holds_the_whole_banner(self):
        """Whatever part of it was read: the row reaches x 664 to 1654 and
        the title and the row y 539 to 650."""
        for name, lines in {"all": (TITLE, LEFT, RIGHT), "left": (LEFT,), "right": (RIGHT,),
                            "right beside a group frame": (RIGHT, FRAME), "title": (TITLE,),
                            "row, a target's name over it": (LEFT, RIGHT, TARGET_NAME),
                            "title and a timer elsewhere": (TITLE, OcrLine("13:37", 1100, 900, 100, 26))}.items():
            with self.subTest(read=name):
                x, y, w, h = self._band(*lines)
                self.assertLessEqual(x, 664)
                self.assertGreaterEqual(x + w, 1654)
                self.assertLessEqual(y, 539)
                self.assertGreaterEqual(y + h, 650)
                self.assertLessEqual(w, 1400)
                self.assertGreaterEqual(min(x, y), 0)
                self.assertLessEqual(x + w, WIDTH)
                self.assertLessEqual(y + h, HEIGHT)
                self.assertAlmostEqual(x + w / 2, CENTRE, delta=1)

    def test_the_band_stays_in_the_part_read(self):
        low = OcrLine("22/24", CENTRE - 40, HEIGHT - 27, 79, 26)
        _x, y, _w, h = self._band(low)
        self.assertEqual(y + h, HEIGHT)
        narrow = choices.choice_band([LEFT], choices.read_banner([LEFT], _target(), CENTRE), 1300, HEIGHT, CENTRE)
        self.assertEqual(narrow[0] + narrow[2], 1300)


class WordingTests(unittest.TestCase):
    def test_the_verdict(self):
        read = choices.read_banner([TITLE, LEFT], _target(), CENTRE)
        self.assertEqual(choices.verdict(read.facts), "Not confirmed: the score was read as 11605, not 116058")
        unread = choices.read_banner([TITLE], _target(), CENTRE)
        self.assertEqual(choices.verdict(unread.facts), "Not confirmed: the score could not be read")

    def test_the_verdict_on_a_score_read_with_other_digits(self):
        """Not taken for the score in a capture (banner_capture.matches), as
        its digits run on from the time's, but it is the score."""
        line = _centred("13:37 116,058")
        self.assertEqual(matches([line], _target()), [])
        read = choices.read_banner([line], _target(), CENTRE)
        self.assertEqual(choices.verdict(read.facts),
                         "Not confirmed: the score was only read together with other digits")

    def test_the_verdict_on_a_list_without_a_score(self):
        self.assertEqual(choices.verdict(()), "Not confirmed: the score could not be read")

    def test_fact_text(self):
        facts = {fact.name: choices.fact_text(fact)
                 for fact in choices.read_banner([TITLE, LEFT, RIGHT], _target(), CENTRE).facts}
        self.assertEqual(facts, {"Title": "Hel Ra Citadel", "Score": "read 11605, expected 116058",
                                 "Time": "not read, expected 13:37", "Vitality bonus": "not read, expected 22000",
                                 "Revives": "22/24"})


DAY = 86400.0
NOW = 1_797_000_000.0


class StoreTests(unittest.TestCase):
    """The pictures on disk: a folder a run, for seven days."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "banner-choices"
        self.target = _target()
        self.facts = choices.read_banner([TITLE, LEFT, RIGHT], self.target, CENTRE).facts

    @staticmethod
    def _writes(content):
        def write(path):
            path.write_bytes(content)
            return True
        return write

    def _store(self, *pictures, now=NOW):
        pictures = pictures or ((6.5, self.facts, self._writes(b"one")), (18.4, self.facts[:3], self._writes(b"two")))
        return choices.store(self.root, self.target, pictures, now=now)

    def _find(self, days=0.0, target=None):
        return choices.find(self.root, target or self.target, now=NOW + days * DAY)

    def _folder(self):
        return self.root / Path(self.target.file_name).stem

    def test_stored_pictures_are_found_again(self):
        stored = self._store()
        found = self._find()
        self.assertEqual(found, stored)
        self.assertEqual(found.folder, self._folder())
        self.assertTrue(found.folder.name.startswith("Hel Ra Citadel Veteran 116058 "))
        self.assertEqual([picture.at_s for picture in found.pictures], [6.5, 18.4])
        self.assertEqual([picture.path.read_bytes() for picture in found.pictures], [b"one", b"two"])
        self.assertEqual([picture.facts for picture in found.pictures], [self.facts, self.facts[:3]])

    def test_another_runs_pictures_are_not_found(self):
        self._store()
        self.assertIsNone(self._find(target=_target(score=116059)))

    def test_seven_days(self):
        self._store()
        self.assertIsNotNone(self._find(days=6.9))
        self.assertEqual(choices.expire(self.root, now=NOW + 6.9 * DAY), 0)
        self.assertIsNone(self._find(days=7.1))
        self.assertTrue(self._folder().exists())
        self.assertEqual(choices.expire(self.root, now=NOW + 7.1 * DAY), 1)
        self.assertFalse(self._folder().exists())

    def test_a_clock_set_back_does_not_keep_them_for_ever(self):
        self._store(now=NOW + 400 * DAY)
        self.assertEqual(choices.expire(self.root, now=NOW), 1)

    def test_a_second_capture_of_the_run_takes_the_firsts_place(self):
        self._store()
        self._store((3.0, self.facts, self._writes(b"new")))
        self.assertEqual([picture.path.read_bytes() for picture in self._find().pictures], [b"new"])

    def test_a_picture_held_open_by_another_program(self):
        """A virus scanner or a backup opens a file as soon as it is there,
        and Windows renames no folder with an open file in it."""
        held = []

        def write(path):
            path.write_bytes(b"one")
            held.append(path.open("rb"))
            return True

        try:
            stored = self._store((6.5, self.facts, write), (18.4, self.facts, self._writes(b"two")))
            self.assertIsNotNone(stored)
            self.assertEqual(self._find(), stored)
            self.assertEqual([picture.path.read_bytes() for picture in stored.pictures], [b"one", b"two"])
            # A second capture of the run, the first's picture still held
            again = self._store((3.0, self.facts, self._writes(b"new")))
            self.assertEqual([picture.path.read_bytes() for picture in again.pictures], [b"new"])
            self.assertEqual(self._find(), again)
            self.assertEqual(held[0].read(), b"one")  # not written over while it is read
        finally:
            for file in held:
                file.close()

    def test_pictures_without_their_list_yet_are_not_offered(self):
        """The list is written last, so the app killed while it stores leaves
        no list, and a second capture killed so does not offer the first's."""
        self._store()

        def killed(path):
            self.assertIsNone(self._find())
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self._store((3.0, self.facts, killed))
        self.assertIsNone(self._find())

    def test_discard(self):
        stored = self._store()
        self.assertTrue(choices.discard(stored))
        self.assertFalse(stored.folder.exists())
        self.assertIsNone(self._find())
        self.assertTrue(choices.discard(stored))  # gone already is what was wanted

    def test_a_damaged_folder_is_ignored_and_cleared(self):
        outside = self.root.parent / "x.png"
        outside.write_bytes(b"not one of them")
        good = {"version": 1, "kept_at": NOW, "pictures": [{"file": "1.png", "at_s": 6.5, "facts": []}]}
        for name, text in {
            "no list": None,
            "half a list": json.dumps(good)[:40],
            "not a list": "[]",
            "no pictures": json.dumps({**good, "pictures": []}),
            "a picture elsewhere": json.dumps({**good, "pictures": [{"file": "..\\..\\x.png", "at_s": 1, "facts": []}]}),
            "a picture up the tree": json.dumps({**good, "pictures": [{"file": "../../x.png", "at_s": 1, "facts": []}]}),
            "no time": json.dumps({"version": 1, "pictures": good["pictures"]}),
            "facts of another shape": json.dumps({**good, "pictures": [{"file": "1.png", "at_s": 1, "facts": [3]}]}),
            "the picture gone": json.dumps({**good, "pictures": [{"file": "9.png", "at_s": 1, "facts": []}]}),
            "a later version": json.dumps({**good, "version": 2}),
        }.items():
            with self.subTest(name):
                folder = self._folder()
                folder.mkdir(parents=True)
                (folder / "1.png").write_bytes(b"one")
                if text is not None:
                    (folder / "choices.json").write_text(text, encoding="utf-8")
                os.utime(folder, (NOW, NOW))
                self.assertIsNone(self._find())
                self.assertEqual(choices.expire(self.root, now=NOW + 6.9 * DAY), 0)
                self.assertEqual(choices.expire(self.root, now=NOW + 7.1 * DAY), 1)
                self.assertFalse(folder.exists())
        self.assertTrue(outside.exists())

    def test_a_picture_that_cannot_be_written(self):
        def refuses(path):
            return False

        def raises(path):
            raise OSError("the disk is full")

        stored = self._store((6.5, self.facts, refuses), (18.4, self.facts, self._writes(b"two")))
        self.assertEqual([picture.at_s for picture in stored.pictures], [18.4])
        self.assertTrue(choices.discard(stored))
        for write in (refuses, raises):
            self.assertIsNone(self._store((6.5, self.facts, write)))
            self.assertEqual(list(self.root.iterdir()), [])
        self.assertIsNone(choices.store(self.root, self.target, [], now=NOW))

    def test_a_root_that_cannot_be_made(self):
        self.root.write_bytes(b"a file where the folder should be")
        self.assertIsNone(self._store())
        self.assertIsNone(self._find())
        self.assertEqual(choices.expire(self.root, now=NOW), 0)

    def test_a_root_that_does_not_exist(self):
        self.assertIsNone(self._find())
        self.assertEqual(choices.expire(self.root, now=NOW), 0)


if __name__ == "__main__":
    unittest.main()
