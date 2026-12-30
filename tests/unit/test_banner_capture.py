#!/usr/bin/env python3
"""The trial completion banner (issue #167): the verification of a grab by
the run's score, the crop from the recognition's boxes, the file's name and
its lookup, the desktop frame conversion (an HDR frame scaled by the SDR
white level), the Windows recognition on the Sunspire fixture where it is
available, and the Settings group on Windows only. For arenas (issue #183):
the burst's length from END_TRIAL's own time, the symmetric crop, the most
complete grab kept, banner.log, and a dry run of the burst's thread. For the
game's window (issue #261): a line verifies only in the game's window, the
part read follows the window, and the burst reads the game's monitor alone,
or nothing when the game has no window. For a banner partly under another
window (issue #266): the picture cut down to the part no window covers, a
whole grab kept before a cut one. For banner.log (issue #268): only the
lines read in the game's window or the app's own are written, and an earlier
version's log is started afresh. For text the game draws level with the
banner (issue #289): the band made from the banner's own lines, by where
they lie about the game's centre line, on three real banners' boxes."""

import datetime
import os
import struct
import sys
import tempfile
import time
import typing
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import banner_capture as bc
from banner_capture import BannerTarget, OcrLine

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "banner_sunspire.png"

# The fixture's two lines as the Windows recognition reads them (2026-11-01)
TITLE = OcrLine("COMPLETED: SUNSPIRE (VETERAN)", 166, 37, 577, 35)
STATS = OcrLine("Final score 253117 Total Time 22:31 Vitality Bonus 35000", 74, 101, 654, 27)

RESULT = {'trial_id': 12, 'name': 'Sunspire', 'is_vet': True, 'duration_ms': 1351407,
          'score': 253117, 'vitality': 35, 'vitality_max': 36}


def _target(**overrides):
    values = {"name": "Sunspire", "is_vet": True, "score": 253117, "duration_ms": 1351407,
              "ended_epoch": datetime.datetime(2026, 11, 1, 21, 31, 5).timestamp()}  # noqa: DTZ001  local time
    values.update(overrides)
    return BannerTarget(**values)


class VerifyTests(unittest.TestCase):
    def test_score_on_the_stats_line_verifies(self):
        self.assertEqual(bc.verify([TITLE, STATS], _target()), (1, "score"))

    def test_score_split_by_the_recognition_still_matches(self):
        line = OcrLine("Final Score 253 117 Total Time 22:31", 0, 0, 10, 10)
        self.assertEqual(bc.verify([line], _target()), (0, "score"))
        line = OcrLine("Final Score 253,117", 0, 0, 10, 10)
        self.assertEqual(bc.verify([line], _target()), (0, "score"))

    def test_another_number_is_not_the_score(self):
        line = OcrLine("Final Score 2531170 Total Time 22:31", 0, 0, 10, 10)
        self.assertEqual(bc.verify([line], _target()), (0, "time"))
        line = OcrLine("Final Score 25311 Total Time 22:32", 0, 0, 10, 10)
        self.assertIsNone(bc.verify([line], _target()))

    def test_timer_text_is_the_fallback_only_beside_words(self):
        self.assertEqual(bc.verify([OcrLine("Total Time 22:31 Vitality", 0, 0, 1, 1)], _target()), (0, "time"))
        self.assertIsNone(bc.verify([OcrLine("22:31", 0, 0, 1, 1)], _target()))
        self.assertIsNone(bc.verify([OcrLine("Total Time 2:31 Vitality", 0, 0, 1, 1)], _target()))

    def test_a_desktop_without_the_banner_does_not_verify(self):
        lines = [OcrLine("File Edit", 44, 13, 56, 10), OcrLine("drwxr-xr-x 1 253117", 443, 447, 73, 8)]
        self.assertIsNone(bc.verify(lines, _target(score=99999)))
        # the score itself anywhere on screen does count: that is the check
        self.assertEqual(bc.verify(lines, _target()), (1, "score"))


    def test_the_timer_fallback_reads_the_rounded_timer(self):
        # Maelstrom Arena's banner showed 44:10 for 2,649,500 ms (issue #183)
        target = _target(score=557196, duration_ms=2649500)
        self.assertEqual(bc.verify([OcrLine("Final Score 55719 Total Time 44:10 Vita", 0, 0, 1, 1)], target),
                         (0, "time"))
        self.assertIsNone(bc.verify([OcrLine("Final Score 55719 Total Time 44:09 Vita", 0, 0, 1, 1)], target))


def _line(text):
    return OcrLine(text, 0, 0, 10, 10)


class OwnWindowTests(unittest.TestCase):
    """The app's own result strip states the run's score and time (issue
    #261): its lines as the recognition read them off the second monitor
    (banner.log, 2026-11-02 to 2026-11-21) match by their text, so a line
    proves the banner only in the game's window."""

    # (the strip's line as read, the run's score, its timer in ms, how the text matches)
    STRIPS = (
        ("Lucent Citadel vet Vitality 0/36 64,030", 64030, 1_000_000, "score"),
        ("Lucent Citadel vet • Vitality 14/36 • 95,241 • 28:54", 95241, 1_734_000, "score"),
        ("Lucent Citadel vet • Vitality 0/36 • 135,846 • 1:03:27", 135846, 3_807_000, "score"),
        ("Vateshran Hollows vet Vitality 13/15 263,276 31:35", 263276, 1_895_000, "time"),
    )

    def test_the_strips_text_matches_which_is_why_the_window_decides(self):
        for text, score, duration_ms, how in self.STRIPS:
            target = _target(score=score, duration_ms=duration_ms)
            self.assertEqual(bc.verify([_line(text)], target), (0, how), text)

    def test_the_strip_never_verifies_in_the_apps_own_window(self):
        for text, score, duration_ms, how in self.STRIPS:
            target = _target(score=score, duration_ms=duration_ms)
            found, elsewhere = bc.verify_on_screen([_line(text)], target, lambda line: bc.IN_OWN)
            self.assertIsNone(found, text)
            self.assertEqual(elsewhere, f"the {how} was read in ESO Log Tail's own window")

    def test_a_six_digit_score_joined_to_the_vitality_matches_nothing(self):
        # the accident that hid the strip until 2026-11-20: '0/36 135,846' reads as 36135846
        target = _target(score=135846, duration_ms=3_807_000)
        line = _line("Lucent Citadel vet Vitality 0/36 135,846")
        self.assertEqual(bc.verify_on_screen([line], target, lambda line: bc.IN_OWN), (None, ""))

    def test_another_programs_window_does_not_verify_either(self):
        found, elsewhere = bc.verify_on_screen([STATS], _target(), lambda line: bc.IN_OTHER)
        self.assertIsNone(found)
        self.assertEqual(elsewhere, "the score was read in another program's window")

    def test_the_banner_in_the_games_window_verifies_beside_the_strip(self):
        strip = OcrLine("Sunspire vet • Vitality 35/36 • 253,117 • 22:31", 900, 300, 400, 20)
        lines = [strip, TITLE, STATS]
        found, elsewhere = bc.verify_on_screen(
            lines, _target(), lambda line: bc.IN_OWN if line is strip else bc.IN_GAME)
        self.assertEqual((found, elsewhere), ((2, "score"), ""))

    def test_the_timer_in_the_game_verifies_when_the_score_is_only_in_the_strip(self):
        strip = OcrLine("Sunspire vet • Vitality 35/36 • 253,117 • 22:31", 900, 300, 400, 20)
        banner = OcrLine("Final Score 2531 17 Total Time 22:31 Vitality", 74, 101, 654, 27)
        found, _elsewhere = bc.verify_on_screen(
            [strip, banner], _target(), lambda line: bc.IN_OWN if line is strip else bc.IN_GAME)
        self.assertEqual(found, (1, "time"))

    def test_matches_lists_the_scores_lines_before_the_timers(self):
        timer = _line("Total Time 22:31 Vitality")
        self.assertEqual(bc.matches([timer, STATS], _target()), [(1, "score"), (0, "time"), (1, "time")])
        self.assertEqual(bc.matches([_line("File Edit")], _target()), [])


# Maelstrom Arena's banner in a 3840x2160 screen's region (2304 wide, centre
# 1152), as a grab mid-wipe reads it and as the whole banner does
M_TITLE_PART = OcrLine("COMPLETED: MAELSTROM A", 830, 74, 470, 70)
M_STATS_PART = OcrLine("Final Score 557196 Total Time 44:10 Vita", 760, 202, 640, 54)
M_TITLE = OcrLine("COMPLETED: MAELSTROM ARENA (VETERAN)", 830, 74, 644, 70)
# the revives count, never read, runs on to 1544, the mirror of 760
M_STATS = OcrLine("Final Score 557196 Total Time 44:10 Vitality Bonus 11000", 760, 202, 690, 54)


def _maelstrom(**overrides):
    values = {"name": "Maelstrom Arena", "score": 557196, "duration_ms": 2649500, "trial_id": 6, "vitality": 11}
    values.update(overrides)
    return _target(**values)


class BurstTimingTests(unittest.TestCase):
    """The burst runs until END_TRIAL's own time plus 45 s, and at least
    15 s (issue #183)."""

    def test_until_end_trial_plus_45_seconds(self):
        ended = 1_762_000_000.0
        self.assertEqual(bc.burst_seconds(ended, now=ended), 45)
        self.assertEqual(bc.burst_seconds(ended, now=ended + 1), 44)       # Vateshran's line, read 1 s late
        self.assertEqual(bc.burst_seconds(ended, now=ended + 21.5), 23.5)  # Maelstrom's, 21.5 s late

    def test_at_least_fifteen_seconds(self):
        ended = 1_762_000_000.0
        self.assertEqual(bc.burst_seconds(ended, now=ended + 40), 15)
        self.assertEqual(bc.burst_seconds(ended, now=ended + 80), 15)

    def test_never_longer_than_from_a_line_just_written(self):
        """A line cannot be read before it is written: a moment to come is a
        clock put right since the log began, or a damaged date."""
        ended = 1_762_000_000.0
        self.assertEqual(bc.burst_seconds(ended, now=ended - 30), 45)
        self.assertEqual(bc.burst_seconds(ended * 10, now=ended), 45)


class CropTests(unittest.TestCase):
    def test_band_takes_the_title_and_pads(self):
        # union (74,37)-(743,128): 669 wide, 91 tall; 4% each side, made
        # symmetric about the middle (437), 40% above and below, clamped to
        # the fixture's 874x136
        self.assertEqual(bc.crop_rect([TITLE, STATS], 1, 874, 136), (48, 1, 778, 135))

    def test_the_band_without_its_padding(self):
        # the banner's own extent: the union made symmetric about the middle (437), nothing added
        self.assertEqual(bc.crop_rect([TITLE, STATS], 1, 874, 136, padded=False), (74, 37, 726, 91))

    def test_a_half_drawn_banner_is_cut_to_the_whole_ones_width(self):
        # The left edge fixes the right: centred on the screen's centre
        # line, the crop of a grab mid-wipe reaches past where the whole
        # banner's words and its revives count end
        x, _y, w, _h = bc.crop_rect([M_TITLE_PART, M_STATS_PART], 1, 2304, 972)
        self.assertEqual(x + w / 2, 1152)
        self.assertLess(x, M_STATS_PART.x)
        self.assertGreaterEqual(x + w, max(M_TITLE.right, M_STATS.right, 2 * 1152 - M_STATS.x))
        # the old crop, 12% past the last word read, ended mid-banner
        self.assertLess(M_STATS_PART.right + int(0.12 * 640), 2 * 1152 - M_STATS.x)

    def test_the_words_reaching_past_the_mirror_widen_both_sides(self):
        # Words further right of the centre than the left edge is left of
        # it: the crop still holds them, and stays centred
        line = OcrLine("Final Score 557196 Total Time 44:10", 1000, 200, 600, 50)
        x, _y, w, _h = bc.crop_rect([line], 0, 2304, 972)
        self.assertEqual(x + w / 2, 1152)
        self.assertGreaterEqual(x + w, line.right)
        self.assertLess(x, line.x)

    def test_an_explicit_centre(self):
        x, _y, w, _h = bc.crop_rect([TITLE, STATS], 1, 874, 136, centre_x=460)
        self.assertEqual(x + w / 2, 460)

    def test_a_far_line_above_is_left_out(self):
        far = OcrLine("Chat line", 100, 2, 300, 10)   # 89 px above, more than 3 x 27
        near = OcrLine("COMPLETED: SUNSPIRE", 166, 60, 577, 35)
        _x, y, _w, _h = bc.crop_rect([far, near, STATS], 2, 874, 200)
        self.assertEqual(y, 60 - int((128 - 60) * bc.PAD_VERTICAL))
        self.assertGreater(y, far.bottom)

    def test_lines_below_the_stats_are_left_out(self):
        below = OcrLine("Something", 100, 140, 300, 10)
        self.assertEqual(bc.crop_rect([TITLE, STATS, below], 1, 874, 300), bc.crop_rect([TITLE, STATS], 1, 874, 300))

    def test_region_is_the_top_centre(self):
        self.assertEqual(bc.region_rect(3840, 2160), (768, 0, 2304, 972))
        self.assertEqual(bc.region_rect(1920, 1080), (384, 0, 1152, 486))


def _read(*boxes):
    """Lines as the recognition read them in a saved banner picture, moved
    400 px down to where the band lies in the region that is read."""
    return [OcrLine(text, x, y + 400, w, h) for text, x, y, w, h in boxes]


# Three real banners at 3840x2160 (the region 2304 wide, its centre 1152) as
# the Windows recognition read them, with the players' names changed (issue
# #289). The game drew the group frames at the region's left edge and an
# addon's panel at its right, level with the banner; the frame of the player's
# target lies over the middle of the stats row.
# 2026-12-05, Lucent Citadel: the stats row read in three pieces
LUCENT = _read(
    ("/ (100%)", 1, 50, 96, 22),                                         # 0 a group frame
    ("'rd (Some Name)", 0, 87, 129, 23),                                 # 1 a group frame
    ("(100%)", 48, 148, 48, 21),                                         # 2 a group frame, 4 px under the row
    ("Group Setup Warnings - Combat Results", 1566, 0, 372, 18),         # 3 the panel's caption
    ("COMPLETED: LUC T CITADEL (VETERAN)", 709, 44, 874, 46),            # 4 the title
    ("JPLICATE DETECTIONS:", 1586, 50, 217, 17),                         # 5 the panel, 3 px right of the title
    ("Some Passive (CP): Name One, Name-", 1589, 78, 499, 23),           # 6 the panel
    ("26,483 (100%)", 1101, 107, 106, 18),                               # 7 the target's health
    ("53213 Total Ti", 833, 124, 212, 30),                               # 8 the stats line
    ("inal Score", 678, 127, 146, 27),                                   # 9 its label, 9 px left of it
    ("J54/j$aIity Bonus O", 1172, 127, 273, 38),                         # 10 the rest of the row
    ("Some Name - Conqueror", 997, 175, 316, 22),                        # 11 the target's name
    ("Two", 1565, 109, 65, 17),                                          # 12 the panel
    ("Major Resolve (Frost Cloak) (Skill): Name-Two,", 1589, 137, 499, 23),  # 13 the panel, on the stats row
    ("Name Three - Some Set (Set): Name-", 1566, 167, 528, 22),          # 14 the panel
)
LUCENT_STATS, LUCENT_TITLE, LUCENT_FRAMES, LUCENT_PANEL = 8, 4, (0, 1, 2), (3, 5, 6, 12, 13, 14)
# 2026-11-02, Lucent Citadel: the score read apart from its label and from
# the rest of the row; a line of chat ends where the row begins, a row higher
CHAT = _read(
    ("(100%)", 48, 48, 48, 22),                                          # 0 a group frame
    ("Name)", 23, 85, 40, 23),                                           # 1 a group frame
    ("24k (100%)", 17, 145, 79, 22),                                     # 2 a group frame
    ("COMPLETED: LUCENT CITADEL VETERAN)", 709, 42, 874, 46),            # 3 the title
    ("JPLICATE DETECTIONS:", 1586, 48, 217, 17),                         # 4 the panel
    ("someone said a thing in the chat lmao", 184, 74, 467, 29),         # 5 chat, level with the title's foot
    ("Some Set (Set): Name One, Name Two", 1589, 76, 409, 23),           # 6 the panel
    ("36,004 (100%)", 1101, 105, 106, 18),                               # 7 the target's health, across the centre line
    ("final Score", 645, 122, 163, 30),                                  # 8 the label
    ("Total TinV1fOW7PMitaIitykBonus0 er", 937, 125, 537, 45),           # 9 the rest of the row
    ("135846", 817, 126, 94, 26),                                        # 10 the stats line: the score alone
    ("<Guild>", 1284, 161, 103, 26),                                     # 11 under the row
    ("Merchant", 1110, 173, 90, 17),                                     # 12 under the row
)
CHAT_STATS = 10
# 2026-11-11, Sunspire: the stats row read as one line, revives count and all
SUNSPIRE = _read(
    ("th Name)", 0, 0, 86, 20),                                          # 0 a group frame
    ("(Name)", 12, 95, 55, 23),                                          # 1 a group frame
    ("Group Setup Warnings - Combat Results", 1566, 4, 372, 22),         # 2 the panel's caption
    ("COMPLETED: SUNSPIRE (VETERAN)", 779, 44, 735, 53),                 # 3 the title
    ("MISSING BUFFS:", 1566, 58, 156, 17),                               # 4 the panel
    ("• Frost Cloak (Major Resolve)", 1575, 86, 265, 23),                # 5 the panel
    ("26,625 (100%)", 1101, 115, 106, 18),                               # 6 the target's health
    ("Final Score 246196 us 31000 S 31/36", 657, 129, 997, 36),          # 7 the stats line
    ("Some Name - Some Title", 1029, 183, 248, 25),                      # 8 the target's name
    ("x", 2089, 3, 21, 20),                                              # 9 the panel's close button
)
SUNSPIRE_STATS = 7


class BesideTheBannerTests(unittest.TestCase):
    """Text the game draws level with the banner (issue #289): group frames,
    an addon's panel, chat. The band is made from the banner's own lines:
    the stats line, its row to its left, the lines in the title's place that
    cross the centre line, and what lies within their reach of that line."""

    def _band(self, lines, stats):
        x, y, w, h = bc.crop_rect(lines, stats, 2304, 972)
        self.assertEqual(x + w / 2, 1152)
        return x, y, x + w, y + h

    def test_the_three_real_banners_are_cut_to_the_banner(self):
        # each was saved 2304 wide, the whole region, by the lines beside the title
        for name, lines, stats, x, w in (("Lucent Citadel, December", LUCENT, LUCENT_STATS, 642, 1020),
                                         ("Lucent Citadel, November", CHAT, CHAT_STATS, 608, 1088),
                                         ("Sunspire", SUNSPIRE, SUNSPIRE_STATS, 611, 1082)):
            with self.subTest(banner=name):
                band = bc.crop_rect(lines, stats, 2304, 972)
                self.assertEqual((band[0], band[2]), (x, w))
                self.assertEqual(band[0] + band[2] / 2, 1152)

    def test_the_band_holds_the_banners_lines_and_no_group_frame(self):
        left, top, right, bottom = self._band(LUCENT, LUCENT_STATS)
        for index in (LUCENT_TITLE, LUCENT_STATS, 9, 10):
            line = LUCENT[index]
            self.assertTrue(left <= line.x and line.right <= right and top <= line.y and line.bottom <= bottom, line)
        for index in LUCENT_FRAMES:
            self.assertLess(LUCENT[index].right, left)
        # the title's own height above and below, not the panel's caption 44 px above it
        title, stats = LUCENT[LUCENT_TITLE], LUCENT[LUCENT_STATS]
        height = stats.bottom - title.y
        self.assertEqual((top, bottom), (title.y - int(height * bc.PAD_VERTICAL), stats.bottom + int(height * bc.PAD_VERTICAL)))

    def test_only_the_lines_that_are_the_banners_are_its_title(self):
        self.assertEqual(bc.title_lines(LUCENT, LUCENT_STATS, 1152), [LUCENT_TITLE])
        self.assertEqual(bc.title_lines(SUNSPIRE, SUNSPIRE_STATS, 1152), [3])
        # the target's health lies across the centre line in the title's place: taken, and widens nothing
        self.assertEqual(bc.title_lines(CHAT, CHAT_STATS, 1152), [3, 7])

    def test_the_row_takes_the_label_and_not_the_panels_line(self):
        self.assertEqual(bc.banner_lines(LUCENT, LUCENT_STATS, 1152), [LUCENT_TITLE, 8, 9, 10])
        self.assertEqual(bc.banner_lines(CHAT, CHAT_STATS, 1152), [3, 7, 8, 9, 10])
        self.assertEqual(bc.banner_lines(SUNSPIRE, SUNSPIRE_STATS, 1152), [3, SUNSPIRE_STATS])
        # so the row is as complete as its own words reach, not as the panel's line does
        own = [LUCENT[i] for i in bc.banner_lines(LUCENT, LUCENT_STATS, 1152)]
        rank = bc.completeness(own, own.index(LUCENT[LUCENT_STATS]), _target(score=53213))
        self.assertEqual(rank[1], LUCENT[10].right)

    def test_a_score_read_alone_is_joined_to_its_label(self):
        # the stats line is the six digits; the label 9 px left of it gives the row's left edge
        left, _top, right, _bottom = self._band(CHAT, CHAT_STATS)
        self.assertLess(left, CHAT[8].x)
        self.assertLess(CHAT[5].x, left)                # the chat line begins outside it
        self.assertLess(right, CHAT[4].right)           # and the panel's heading ends outside it

    def test_a_line_of_chat_on_the_stats_row_is_not_the_rows(self):
        # the chat of the November banner, a line lower: it ends where "final Score" begins
        chat = OcrLine("and then someone answered in the chat", 184, 524, 440, 29)
        lines = [*CHAT, chat]
        self.assertEqual(bc.banner_lines(lines, CHAT_STATS, 1152), bc.banner_lines(CHAT, CHAT_STATS, 1152))
        self.assertEqual(bc.crop_rect(lines, CHAT_STATS, 2304, 972), bc.crop_rect(CHAT, CHAT_STATS, 2304, 972))
        # nor is one that overlaps the label, or one that ends a word's gap before it
        for x, w in ((184, 470), (184, 452)):
            with self.subTest(ends=x + w):
                lines = [*CHAT, OcrLine("and then someone answered in the chat", x, 524, w, 29)]
                self.assertEqual(bc.crop_rect(lines, CHAT_STATS, 2304, 972), bc.crop_rect(CHAT, CHAT_STATS, 2304, 972))

    def test_the_row_reaches_half_again_as_far_as_the_title_and_no_further(self):
        title = OcrLine("COMPLETED: SUNSPIRE (VETERAN)", 852, 430, 600, 46)   # 300 either side of the centre line
        stats = OcrLine("253117", 1040, 500, 100, 26)                         # 112 left of it
        label, far_label = OcrLine("Final Score", 702, 500, 300, 26), OcrLine("Final Score", 701, 500, 301, 26)
        rest, far_rest = OcrLine("Total Time 22:31", 1200, 500, 402, 26), OcrLine("Total Time 22:31", 1200, 500, 403, 26)
        self.assertEqual(bc.banner_lines([title, stats, label, rest], 1, 1152), [0, 1, 2, 3])
        self.assertEqual(bc.banner_lines([title, stats, far_label, far_rest], 1, 1152), [0, 1])
        # the band is as wide as the row's own lines
        x, _y, w, _h = bc.crop_rect([title, stats, label, rest], 1, 2304, 972)
        self.assertEqual((x, x + w), (1152 - 450 - 36, 1152 + 450 + 36))      # 4% of 900 a side

    def test_without_a_title_the_row_is_followed_left_through_a_words_gap(self):
        stats = OcrLine("253117 Total Time 22:31", 1000, 500, 300, 30)    # 152 left of the centre line, 148 right
        label = OcrLine("Final Score", 800, 500, 190, 30)                 # 10 px left of the score
        first = OcrLine("x", 730, 500, 40, 30)                            # 30 px left of the label
        frame = OcrLine("24k (100%)", 600, 500, 80, 30)                   # 50 px left of that: over 1.5 x 30
        self.assertEqual(bc.banner_lines([frame, first, label, stats], 3, 1152), [1, 2, 3])
        self.assertEqual(bc.banner_lines([frame, label, stats], 2, 1152), [1, 2])   # the gap is to what was taken so far
        self.assertEqual(bc.banner_lines([first, stats], 1, 1152), [1])             # 230 px from the score itself
        high = OcrLine("Final Score", 800, 460, 190, 30)                  # a row higher
        self.assertEqual(bc.banner_lines([high, stats], 1, 1152), [1])
        # the band begins at the label
        x, _y, _w, _h = bc.crop_rect([frame, label, stats], 2, 2304, 972)
        self.assertLess(x, label.x)
        self.assertLess(frame.right, x)
        # right of the stats line nothing is followed: only what lies within its own reach, a tenth more (167)
        near, past = OcrLine("35000", 1250, 500, 69, 30), OcrLine("35000", 1250, 500, 70, 30)
        self.assertEqual(bc.banner_lines([stats, near], 0, 1152), [0, 1])
        self.assertEqual(bc.banner_lines([stats, past], 0, 1152), [0])

    def test_a_narrow_line_across_the_centre_line_is_no_title_to_go_by(self):
        # the target's health in the title's place, 53 px either side of the centre line: half again
        # its reach is far short of the label, which leads up to the score and is the row's all the same
        stats = OcrLine("135846", 817, 526, 94, 26)
        label = OcrLine("final Score", 645, 522, 163, 30)
        health = OcrLine("36,004 (100%)", 1099, 505, 106, 18)
        self.assertEqual(bc.banner_lines([stats, label, health], 0, 1152), [0, 1, 2])

    def test_what_leads_up_to_the_score_is_no_longer_than_eight_of_its_heights(self):
        stats = OcrLine("253117 Total Time 22:31", 1000, 500, 300, 30)    # 152 left of the centre line, 148 right
        short = OcrLine("Final Score in all", 750, 500, 240, 30)          # eight heights long, 10 px left of the score
        longer = OcrLine("Final Score in all", 749, 500, 241, 30)
        self.assertEqual(bc.banner_lines([short, stats], 1, 1152), [0, 1])
        self.assertEqual(bc.banner_lines([longer, stats], 1, 1152), [1])
        # a longer line ends the following: what lies before it is not the row's either
        first = OcrLine("x", 700, 500, 40, 30)
        self.assertEqual(bc.banner_lines([first, short, stats], 2, 1152), [0, 1, 2])
        self.assertEqual(bc.banner_lines([first, longer, stats], 2, 1152), [2])

    def test_a_long_line_that_ends_where_the_row_begins_is_not_followed(self):
        # the November banner with its title not read and its line of chat a row lower, ending 6 px
        # right of where "final Score" begins or a word's gap before it: 17 stats-line heights long
        lines = [line for i, line in enumerate(CHAT) if i not in (3, 5, 7)]
        stats = lines.index(CHAT[CHAT_STATS])
        whole = bc.crop_rect(lines, stats, 2304, 972)
        self.assertEqual((whole[0], whole[2]), (612, 1080))
        for w in (467, 440):
            with self.subTest(ends=184 + w):
                chat = OcrLine("and then someone answered in the chat", 184, 524, w, 29)
                self.assertEqual(bc.banner_lines([*lines, chat], stats, 1152), bc.banner_lines(lines, stats, 1152))
                self.assertEqual(bc.crop_rect([*lines, chat], stats, 2304, 972), whole)
        # what the rule cannot tell from the label: a short line a word's gap before the row is followed
        short = OcrLine("lmao", 560, 524, 60, 29)
        self.assertIn(len(lines), bc.banner_lines([*lines, short], stats, 1152))
        self.assertLess(bc.crop_rect([*lines, short], stats, 2304, 972)[0], short.x)

    def test_with_no_title_the_row_right_of_a_score_read_alone_counts_by_its_labels_reach(self):
        # the label leads up to the score and begins 495 px left of the centre line, so the rest of the
        # row, ending 502 px right of it, is the row's (544 allowed) though the score alone reaches 335
        label = OcrLine("Final Score", 657, 529, 153, 30)
        stats = OcrLine("246196", 817, 529, 94, 26)
        rest = OcrLine("Total Time 24:26 Vitality Bonus 31000 S 31/36", 937, 529, 717, 36)
        going = OcrLine("Total Time", 937, 529, 160, 36)                  # a second later, the banner drawing out
        ranks = []
        for last in (rest, going):
            lines = [label, stats, last]
            kept = bc.banner_lines(lines, 1, 1152)
            self.assertEqual(kept, [0, 1, 2])
            ranks.append(bc.completeness([lines[i] for i in kept], kept.index(1), _target(score=246196, vitality=31)))
        self.assertEqual(ranks, [(True, rest.right, 26), (False, going.right, 26)])
        self.assertFalse(bc.more_complete(ranks[1], ranks[0]))
        # with the label not read either, nothing says how far the row lies but the score itself (368)
        self.assertEqual(bc.banner_lines([stats, rest], 0, 1152), [0])

    def test_under_the_shortest_title_a_row_read_a_little_wide_does_not_take_the_chat(self):
        # Sunspire's row read from 14 px further left, or to 8 px further right, reaches as far as half
        # again its title does; a line of chat on the row ends 19 to 33 px before it
        title = SUNSPIRE[3]
        chat = OcrLine("and then someone answered in the chat", 184, 531, 440, 29)
        for x, right in ((657, 1654), (643, 1654), (657, 1662)):
            with self.subTest(x=x, right=right):
                stats = OcrLine("Final Score 246196 us 31000 S 31/36", x, 529, right - x, 36)
                self.assertEqual(bc.banner_lines([title, stats, chat], 1, 1152), [0, 1])
                self.assertEqual(bc.crop_rect([title, stats, chat], 1, 2304, 972),
                                 bc.crop_rect([title, stats], 1, 2304, 972))

    def test_a_title_in_three_pieces_keeps_the_label_and_the_titles_ends(self):
        # the November banner's title read in three: the middle piece crosses the centre line and reaches
        # 268 px from it, and half again that (402) is short of the label (507), which leads up to the score
        pieces = _read(("COMPLETED:", 709, 42, 231, 46), ("LUCENT CITADEL (V", 960, 42, 460, 46),
                       ("ETERAN)", 1440, 42, 143, 46))
        lines = [*(line for i, line in enumerate(CHAT) if i != 3), *pieces]
        stats = lines.index(CHAT[CHAT_STATS])
        self.assertEqual(bc.title_lines(lines, stats, 1152), [6, 12, 13, 14])     # the target's health and the three
        self.assertEqual(bc.crop_rect(lines, stats, 2304, 972), bc.crop_rect(CHAT, CHAT_STATS, 2304, 972))

    def test_a_title_in_pieces_about_the_centre_line_keeps_the_banner_whole(self):
        # the November banner with something over the middle of its title: no line across the centre
        # line, and the label that leads up to the score reaches far enough (507) to take both pieces in
        pieces = _read(("COMPLETED: LUCEN", 709, 42, 391, 46), ("ITADEL VETERAN)", 1200, 42, 383, 46))
        lines = [*(line for i, line in enumerate(CHAT) if i not in (3, 7)), *pieces]
        stats = lines.index(CHAT[CHAT_STATS])
        first, second = len(lines) - 2, len(lines) - 1
        self.assertEqual(bc.title_lines(lines, stats, 1152), [first, second])
        band = bc.crop_rect(lines, stats, 2304, 972)
        self.assertEqual(band, bc.crop_rect(CHAT, CHAT_STATS, 2304, 972))
        # and with a third piece across the centre line, too short to say how far the row lies
        middle = _read(("T C", 1100, 42, 90, 46))
        lines = [*lines, *middle]
        self.assertEqual(bc.title_lines(lines, stats, 1152), [first, second, first + 2])
        self.assertEqual(bc.crop_rect(lines, stats, 2304, 972), band)

    def test_a_score_read_alone_under_a_short_title_keeps_the_rest_of_its_row(self):
        # the label not read at all: the title (373 from the centre line) still says how far the row can lie
        title = OcrLine("COMPLETED: SUNSPIRE (VETERAN)", 779, 444, 735, 53)
        stats = OcrLine("246196", 817, 529, 94, 26)
        rest = OcrLine("Total Time 24:26 Vitality Bonus 31000 S 31/36", 937, 529, 717, 36)
        lines = [title, stats, rest]
        self.assertEqual(bc.banner_lines(lines, 1, 1152), [0, 1, 2])
        rank = bc.completeness(lines, 1, _target(score=246196, vitality=31))
        self.assertEqual(rank, (True, rest.right, 26))
        left, _top, right, _bottom = self._band(lines, 1)
        self.assertGreater(right, rest.right)
        self.assertEqual(left, 2 * 1152 - right)

    def test_a_title_read_in_two_pieces_is_taken_whole(self):
        # something over the title's middle: neither piece reaches the centre line (1152), both lie
        # within the row's reach of it (492)
        stats = OcrLine("Final Score 253117 Total Time 22:31 Vitality Bonus 35000", 660, 520, 900, 30)
        first = OcrLine("COMPLETED: SUN", 780, 440, 300, 46)
        second = OcrLine("RE (VETERAN)", 1230, 440, 285, 46)
        frame = OcrLine("(Some Name)", 12, 450, 100, 23)
        lines = [frame, first, second, stats]
        self.assertEqual(bc.title_lines(lines, 3, 1152), [1, 2])
        _left, top, _right, _bottom = self._band(lines, 3)
        self.assertLess(top, first.y)

    def test_a_title_still_drawing_in_is_taken(self):
        # the wipe has not reached the centre line yet
        stats = OcrLine("Final Score 557196 Total", 760, 202, 400, 54)
        title = OcrLine("COMPLETED: MAE", 830, 74, 290, 70)
        self.assertEqual(bc.title_lines([title, stats], 1, 1152), [0])

    def test_a_title_longer_than_the_row_sets_the_reach(self):
        stats = OcrLine("Final Score 253117", 900, 520, 260, 30)
        title = OcrLine("COMPLETED: HALLS OF FABRICATION (VETERAN)", 640, 440, 1024, 46)
        piece = OcrLine("Vitality Bonus 35000", 1400, 520, 240, 30)        # ends 488 right of the centre line
        left, _top, right, _bottom = self._band([title, stats, piece], 1)
        self.assertLessEqual(left, title.x)
        self.assertGreaterEqual(right, title.right)
        self.assertEqual(bc.banner_lines([title, stats, piece], 1, 1152), [0, 1, 2])

    def test_a_piece_just_past_the_reach_is_the_banners_and_widens_the_band(self):
        # the revives count read apart, ending 7 px further right than the row begins left
        stats = OcrLine("Final Score 246196 Total Time 24:26 Vitality Bonus 31000", 657, 529, 840, 30)
        count = OcrLine("31/36", 1580, 529, 74, 30)
        self.assertEqual(bc.banner_lines([stats, count], 0, 1152), [0, 1])
        _left, _top, right, _bottom = self._band([stats, count], 0)
        self.assertGreater(right, count.right)
        # a line that begins within the reach and ends well past it is not
        panel = OcrLine("Major Resolve (Frost Cloak) (Skill): Name", 1589, 529, 499, 23)
        self.assertEqual(bc.banner_lines([stats, panel], 0, 1152), [0])
        self.assertEqual(bc.crop_rect([stats, panel], 0, 2304, 972), bc.crop_rect([stats], 0, 2304, 972))

    def test_the_slack_is_a_tenth_of_the_reach(self):
        stats = OcrLine("Final Score 253117", 952, 500, 300, 30)           # 200 left of the centre line, 100 right
        inside = OcrLine("35000", 1300, 500, 72, 30)                       # ends 220 right of it
        outside = OcrLine("35000", 1300, 500, 73, 30)                      # ends 221 right of it
        self.assertEqual(bc.banner_lines([stats, inside], 0, 1152), [0, 1])
        self.assertEqual(bc.banner_lines([stats, outside], 0, 1152), [0])
        above = OcrLine("COMPLETED", 932, 440, 100, 40)                    # begins 220 left of it
        self.assertEqual(bc.title_lines([above, stats], 1, 1152), [0])
        beyond = OcrLine("COMPLETED", 931, 440, 100, 40)
        self.assertEqual(bc.title_lines([beyond, stats], 1, 1152), [])

    def test_the_stats_line_reaching_right_gives_the_reach_too(self):
        # the score not read and the timer verifying: the stats line begins 152 px left of the
        # centre line and ends 448 px right of it, and a piece of the title lies right of the line
        stats = OcrLine("Total Time 44:10 Vitality Bonus 11000", 1000, 500, 600, 30)
        piece = OcrLine("ARENA (VETERAN)", 1250, 430, 300, 46)
        self.assertEqual(bc.title_lines([piece, stats], 1, 1152), [0])

    def test_the_rule_is_about_the_games_centre_line_not_the_pictures(self):
        # a game in a window whose centre line lies at x 700 of the part read
        title = OcrLine("COMPLETED: SUNSPIRE (VETERAN)", 400, 40, 600, 40)
        stats = OcrLine("Final Score 253117 Total Time 22:31", 420, 100, 500, 28)
        other = OcrLine("a line beside the title", 1100, 44, 500, 20)      # across the picture's middle (1152)
        lines = [title, stats, other]
        self.assertEqual(bc.title_lines(lines, 1, 700), [0])
        self.assertEqual(bc.title_lines(lines, 1, 1152), [0, 2])           # as the picture's middle would have it
        x, _y, w, _h = bc.crop_rect(lines, 1, 2304, 972, centre_x=700)
        self.assertEqual(x + w / 2, 700)
        self.assertLess(x + w, other.right)


class ClearPartTests(unittest.TestCase):
    """A banner partly under another window (issue #266): the lines the
    banner is made of, the points asked about, and the part of the band
    that is kept."""

    BAND = (0, 0, 200, 50)
    POINT = (60, 25)  # the middle of the line that verified

    def test_nothing_over_the_band_keeps_it_whole(self):
        self.assertEqual(bc.clear_part(self.BAND, [], self.POINT), self.BAND)
        self.assertEqual(bc.clear_part(self.BAND, [(300, 0, 400, 50), (0, 60, 200, 90)], self.POINT), self.BAND)

    def test_a_window_over_one_side_is_cut_off(self):
        self.assertEqual(bc.clear_part(self.BAND, [(150, -10, 300, 100)], self.POINT), (0, 0, 150, 50))
        self.assertEqual(bc.clear_part(self.BAND, [(-50, -10, 20, 100)], self.POINT), (20, 0, 200, 50))

    def test_a_window_over_the_top_or_the_bottom_is_cut_off(self):
        self.assertEqual(bc.clear_part(self.BAND, [(-10, -10, 300, 12)], self.POINT), (0, 12, 200, 50))
        self.assertEqual(bc.clear_part(self.BAND, [(0, 40, 200, 80)], self.POINT), (0, 0, 200, 40))

    def test_a_window_over_a_corner_leaves_the_larger_part(self):
        # right of it 160x50, below it 200x30
        self.assertEqual(bc.clear_part(self.BAND, [(0, 0, 40, 20)], (100, 40)), (40, 0, 200, 50))
        # right of it 100x50, below it 200x10
        self.assertEqual(bc.clear_part(self.BAND, [(0, 0, 100, 40)], (150, 45)), (100, 0, 200, 50))
        # a point right of it is in the 100x50 part; one under it only in the 200x10 part
        self.assertEqual(bc.clear_part(self.BAND, [(0, 0, 100, 40)], (50, 45)), (0, 40, 200, 50))

    def test_of_two_parts_as_large_the_wider_is_kept(self):
        self.assertEqual(bc.clear_part((0, 0, 100, 100), [(50, 50, 100, 100)], (25, 25)), (0, 0, 100, 50))

    def test_windows_on_both_sides(self):
        self.assertEqual(bc.clear_part(self.BAND, [(0, 0, 30, 50), (170, 0, 200, 50)], self.POINT), (30, 0, 170, 50))

    def test_a_small_window_inside_the_band(self):
        # left of it 120x50; the strip above it does not hold the point
        self.assertEqual(bc.clear_part(self.BAND, [(120, 10, 140, 40)], self.POINT), (0, 0, 120, 50))

    def test_a_cover_that_holds_the_verified_point_is_passed_over(self):
        self.assertEqual(bc.clear_part(self.BAND, [(50, 20, 70, 30)], self.POINT), self.BAND)
        self.assertEqual(bc.clear_part(self.BAND, [(50, 20, 70, 30), (150, 0, 200, 50)], self.POINT),
                         (0, 0, 150, 50))

    def test_a_point_outside_the_band_leaves_it_as_it_is(self):
        self.assertEqual(bc.clear_part(self.BAND, [(150, 0, 200, 50)], (500, 500)), self.BAND)

    def test_the_part_kept_holds_the_point_and_meets_no_cover(self):
        covers = [(0, 0, 45, 18), (130, 30, 260, 70), (90, 0, 95, 6)]
        left, top, right, bottom = bc.clear_part(self.BAND, covers, self.POINT)
        self.assertTrue(left <= self.POINT[0] < right and top <= self.POINT[1] < bottom)
        for c in covers:
            self.assertFalse(left < c[2] and c[0] < right and top < c[3] and c[1] < bottom, c)
        self.assertEqual((left, top, right, bottom), (0, 18, 130, 50))  # 130x32, the largest of them

    def test_the_points_asked_about_a_covered_part(self):
        self.assertEqual(bc.probe_points((10, 20, 110, 60)),
                         [(60, 40), (12, 22), (12, 57), (107, 22), (107, 57)])
        self.assertEqual(set(bc.probe_points((5, 5, 6, 6))), {(5, 5)})  # one pixel: every point is that pixel
        for x, y in bc.probe_points((5, 5, 8, 7)):
            self.assertTrue(5 <= x < 8 and 5 <= y < 7)

    def test_the_lines_the_banner_is_made_of(self):
        far = OcrLine("Quest Updated", 800, 0, 300, 10)                  # ends more than three row heights above
        piece = OcrLine("11000", 1500, 210, 60, 40)                      # on the stats row, split off by the recognition
        below = OcrLine("Maelstrom Arena vet", 800, 300, 400, 30)
        lines = [far, M_TITLE, M_STATS_PART, piece, below]
        self.assertEqual(bc.title_lines(lines, 2, 1152), [1])
        self.assertEqual(bc.banner_lines(lines, 2, 1152), [1, 2, 3])
        self.assertEqual(bc.banner_lines([M_STATS], 0, 1152), [0])
        # the lines whose window is asked about first: the row and the title's place, whatever is there
        beside = OcrLine("24k (100%)", 2, 100, 90, 30)                   # a group frame level with the title
        self.assertEqual(bc.lines_around([*lines, beside], 2), [1, 2, 3, 5])
        self.assertEqual(bc.banner_lines([*lines, beside], 2, 1152), [1, 2, 3])

    def test_where_the_title_would_lie_above_a_band_without_one(self):
        band = (104, 36, 296, 54)  # the stats row's alone: the row at y 40, 10 high
        self.assertEqual(bc.title_place(band, 40, 10, 0), (104, 10, 296, 36))
        self.assertEqual(bc.title_place(band, 40, 10, 20), (104, 20, 296, 36))  # not above the part read
        place = bc.title_place(band, 40, 10, 50)  # none of it within the part read: empty
        self.assertGreaterEqual(place[1], place[3])

    def test_whose_window_a_line_counts_as_read_in(self):
        game, own, other, flux = bc.IN_GAME, bc.IN_OWN, bc.IN_OTHER, bc.IN_FLUX
        self.assertEqual(bc.read_in([game, game, game]), game)
        self.assertEqual(bc.read_in([own, own, own]), own)
        self.assertEqual(bc.read_in([game, own, game]), own)     # part of it under the app's own window: still kept
        self.assertEqual(bc.read_in([game, game, other]), other)  # part of it under another program's window
        self.assertEqual(bc.read_in([game]), game)                # no window over any part of its box
        self.assertEqual(bc.read_in([other, game, game]), other)
        self.assertEqual(bc.read_in([own, other, own]), other)
        self.assertEqual(bc.read_in([flux, flux, flux]), flux)

    def test_a_line_with_a_digit(self):
        self.assertTrue(bc.has_digit("Total Time 44:10"))
        self.assertFalse(bc.has_digit("Quest Updated"))


class GameRegionTests(unittest.TestCase):
    """The part of the game's monitor that is read follows the game's
    client area (issue #261)."""

    def test_a_borderless_game_is_the_screens_top_centre_as_before(self):
        screen = (0, 0, 3840, 2160)
        self.assertEqual(bc.game_region(screen, screen, 3840, 2160), (768, 0, 2304, 972, 1152))
        self.assertEqual(bc.game_region(screen, screen, 3840, 2160)[:4], bc.region_rect(3840, 2160))

    def test_a_second_monitors_own_origin_is_taken_off(self):
        # the game fills a monitor to the left of the primary
        monitor = (-2560, 0, 0, 1440)
        self.assertEqual(bc.game_region(monitor, monitor, 2560, 1440), (512, 0, 1536, 648, 768))

    def test_a_game_in_a_window_is_read_where_the_window_lies(self):
        # a 1600x900 client area at (200, 120) on a 3840x2160 monitor
        x, y, w, h, centre = bc.game_region((200, 120, 1800, 1020), (0, 0, 3840, 2160), 3840, 2160)
        self.assertEqual((x, y, w, h), (200 + 320, 120, 960, 405))
        self.assertEqual(x + centre, 1000)   # the window's middle, not the screen's 1920
        self.assertEqual(centre, w // 2)

    def test_a_window_reaching_off_the_monitor_is_cut_and_keeps_its_centre(self):
        # the client area starts 400 px left of the monitor's edge
        x, y, w, h, centre = bc.game_region((-400, 0, 1200, 900), (0, 0, 1920, 1080), 1920, 1080)
        self.assertEqual((x, y, w, h), (0, 0, 880, 405))
        self.assertEqual(centre, 400)        # the window's middle on the screen, not the part's 440

    def test_a_window_whose_top_centre_is_off_the_monitor_has_no_part(self):
        self.assertIsNone(bc.game_region((2000, 0, 3600, 900), (0, 0, 1920, 1080), 1920, 1080))
        self.assertIsNone(bc.game_region((0, -900, 1600, -10), (0, 0, 1920, 1080), 1920, 1080))


class CompletenessTests(unittest.TestCase):
    """Which verified grab is kept: the one reading the vitality bonus, then
    the one whose stats row reaches furthest right, a later one on a tie."""

    def test_the_whole_banner_reads_the_bonus(self):
        self.assertEqual(bc.completeness([M_TITLE, M_STATS], 1, _maelstrom()), (True, M_STATS.right, 54))
        self.assertEqual(bc.completeness([M_TITLE_PART, M_STATS_PART], 1, _maelstrom()),
                         (False, M_STATS_PART.right, 54))

    def test_a_row_the_recognition_split_counts_whole(self):
        left = OcrLine("Final Score 557196 Total Time 44:10", 760, 202, 450, 54)
        right = OcrLine("Vitality Bonus 11000", 1240, 204, 210, 50)
        self.assertEqual(bc.completeness([M_TITLE, left, right], 1, _maelstrom()), (True, 1450, 54))

    def test_the_score_itself_is_not_the_bonus(self):
        line = OcrLine("Final Score 11000 Total Time 44:10", 760, 202, 450, 54)
        self.assertFalse(bc.completeness([line], 0, _maelstrom(score=11000, vitality=11))[0])
        line = OcrLine("Final Score 11000 Total Time 44:10 Vitality Bonus 11000", 760, 202, 690, 54)
        self.assertTrue(bc.completeness([line], 0, _maelstrom(score=11000, vitality=11))[0])
        # no vitality known: never read
        self.assertFalse(bc.completeness([M_STATS], 0, _maelstrom(vitality=None))[0])

    def test_more_complete(self):
        self.assertTrue(bc.more_complete((True, 900, 50), (False, 1400, 50)))
        self.assertFalse(bc.more_complete((False, 1400, 50), (True, 900, 50)))
        self.assertTrue(bc.more_complete((False, 1400, 50), (False, 1000, 50)))
        # a tie, or a pixel's jitter, goes to the later grab
        self.assertTrue(bc.more_complete((True, 1449, 54), (True, 1450, 54)))
        # a later grab clearly shorter (drawing out) does not
        self.assertFalse(bc.more_complete((True, 1300, 54), (True, 1450, 54)))

    def test_the_target_knows_the_bonus(self):
        self.assertEqual(_maelstrom().bonus_text, "11000")
        self.assertIsNone(_target().bonus_text)
        self.assertEqual(BannerTarget.from_result(dict(RESULT)).bonus_text, "35000")


class BannerLogTests(unittest.TestCase):
    """banner.log: what each burst saw, the newest bursts kept (issue #183)."""

    def _block(self, outcome="Score banner saved: x.png", kept=1):
        target = _maelstrom(ended_epoch=datetime.datetime(2026, 11, 1, 14, 47, 58, 500000).timestamp())  # noqa: DTZ001  local time
        grabs = [
            bc.GrabRecord(21.6, r"\\.\DISPLAY2", "bgra8 3840x2160", [OcrLine("Quest Updated", 0, 0, 1, 1)], [""]),
            bc.GrabRecord(22.6, r"\\.\DISPLAY2", "bgra8 3840x2160", [M_TITLE_PART, M_STATS_PART],
                          ["", bc.IN_GAME], "score"),
        ]
        return bc.burst_log_text(target, target.ended_epoch + 21.5, 23.5, outcome, grabs, kept)

    def test_a_bursts_block(self):
        lines = self._block().splitlines()
        self.assertEqual(lines[0], "=== 2026-11-01 14:47:58.5 Maelstrom Arena vet: score 557196, time 44:10"
                                   " [banner.log 2]")
        self.assertEqual(lines[1], "END_TRIAL written at 14:47:58.5, acted on at 14:48:20.0 (+21.5 s);"
                                   " grabs for 24 s, to +45.0 s")
        self.assertEqual(lines[2], "Score banner saved: x.png")
        self.assertEqual(lines[3], r"+21.6 s \\.\DISPLAY2 bgra8 3840x2160: 1 lines, 0 with digits; no match")
        self.assertEqual(lines[4], r"+22.6 s \\.\DISPLAY2 bgra8 3840x2160: 2 lines, 1 with digits;"
                                   " matched the score, kept")
        # only the lines holding a digit are kept in full
        self.assertEqual(lines[5:], ["    Final Score 557196 Total Time 44:10 Vita"])
        self.assertNotIn("Quest Updated", self._block())
        self.assertNotIn("kept", self._block(kept=None))

    def test_the_games_window_and_a_line_read_elsewhere(self):
        target = _maelstrom(ended_epoch=datetime.datetime(2026, 11, 1, 14, 47, 58, 500000).timestamp())  # noqa: DTZ001  local time
        strip = OcrLine("Maelstrom Arena vet • Vitality 11/15 • 557,196 • 44:10", 0, 0, 1, 1)
        grabs = [
            bc.GrabRecord(3.1, r"\\.\DISPLAY2", "bgra8 3840x2160", [strip], [bc.IN_OWN], None,
                          "the score was read in ESO Log Tail's own window"),
            bc.GrabRecord(22.6, r"\\.\DISPLAY2", "bgra8 3840x2160", [M_TITLE, M_STATS], ["", bc.IN_GAME], "score"),
        ]
        window = r"Game window: eso64.exe on \\.\DISPLAY2, client 3840x2160 at (0,0); found at +0.4 s"
        lines = bc.burst_log_text(target, target.ended_epoch, 45, "Score banner saved: x.png", grabs, 1,
                                  window).splitlines()
        self.assertEqual(lines[2], window)
        self.assertEqual(lines[3], "Score banner saved: x.png")
        self.assertEqual(lines[4], r"+3.1 s \\.\DISPLAY2 bgra8 3840x2160: 1 lines, 1 with digits;"
                                   " no match (the score was read in ESO Log Tail's own window)")
        self.assertEqual(lines[6], r"+22.6 s \\.\DISPLAY2 bgra8 3840x2160: 2 lines, 1 with digits;"
                                   " matched the score, kept")

    # ---- whose text is kept (issue #268) ----

    def _grab_line(self, record, kept=None):
        target = _maelstrom(ended_epoch=datetime.datetime(2026, 11, 1, 14, 47, 58, 500000).timestamp())  # noqa: DTZ001  local time
        return bc.burst_log_text(target, target.ended_epoch, 45, "outcome", [record], kept).splitlines()[3:]

    def test_only_the_games_and_the_apps_own_lines_are_written(self):
        strip = OcrLine("Maelstrom Arena vet • Vitality 11/15 • 557,196 • 44:10", 0, 0, 1, 1)
        theirs = OcrLine("Order 4471 shipped to 12 Elm Street", 0, 0, 1, 1)
        words = OcrLine("Quest Updated", 0, 0, 1, 1)
        record = bc.GrabRecord(22.6, r"\\.\DISPLAY2", "bgra8 3840x2160", [M_TITLE, M_STATS, strip, theirs, words],
                               ["", bc.IN_GAME, bc.IN_OWN, bc.IN_OTHER, ""], "score")
        lines = self._grab_line(record, kept=0)
        self.assertEqual(lines[0], r"+22.6 s \\.\DISPLAY2 bgra8 3840x2160: 5 lines, 3 with digits"
                                   " (1 in other windows, not kept); matched the score, kept")
        self.assertEqual(lines[1:], [f"    {M_STATS.text}", f"    {strip.text}"])

    def test_a_grab_the_windows_changed_under_keeps_no_text(self):
        record = bc.GrabRecord(3.1, r"\\.\DISPLAY2", "bgra8 3840x2160", [M_TITLE, M_STATS, M_STATS_PART],
                               ["", bc.IN_FLUX, bc.IN_FLUX], None,
                               "the score was read while the windows over the game were changing")
        line = (r"+3.1 s \\.\DISPLAY2 bgra8 3840x2160: 3 lines, 2 with digits"
                " (2 read while the windows were changing, not kept);"
                " no match (the score was read while the windows over the game were changing)")
        self.assertEqual(self._grab_line(record), [line])

    def test_both_kinds_left_out_are_counted_apart(self):
        theirs = OcrLine("Order 4471", 0, 0, 1, 1)
        record = bc.GrabRecord(3.1, "m", "f", [M_STATS, theirs, theirs], [bc.IN_FLUX, bc.IN_OTHER, bc.IN_OTHER])
        line = ("+3.1 s m f: 3 lines, 3 with digits (2 in other windows, 1 read while the windows were"
                " changing, not kept); no match")
        self.assertEqual(self._grab_line(record), [line])

    def test_no_line_is_written_by_omission(self):
        """A record cannot be made without saying whose window each line was
        read in, and a line that was not asked about is not written."""
        with self.assertRaises(TypeError):
            bc.GrabRecord(3.1, "m", "f", [M_TITLE, M_STATS])
        record = bc.GrabRecord(3.1, "m", "f", [M_TITLE, M_STATS], ["", ""])
        self.assertEqual(self._grab_line(record),
                         ["+3.1 s m f: 2 lines, 1 with digits (1 in other windows, not kept); no match"])

    def test_a_grab_offered_to_choose_from_is_said(self):
        record = bc.GrabRecord(6.5, "m", "f", [M_STATS], [bc.IN_GAME])
        target = _maelstrom()
        lines = bc.burst_log_text(target, target.ended_epoch, 45, "outcome", [record, record],
                                  offered=(1,)).splitlines()
        self.assertEqual([line for line in lines if line.startswith("+")],
                         ["+6.5 s m f: 1 lines, 1 with digits; no match",
                          "+6.5 s m f: 1 lines, 1 with digits; no match, offered to choose from"])

    def test_a_cut_banner_is_said(self):
        matched = "+22.6 s m f: 1 lines, 1 with digits; matched the score"
        cut = bc.GrabRecord(22.6, "m", "f", [M_STATS], [bc.IN_GAME], "score", cover=bc.COVER_CUT)
        self.assertEqual(self._grab_line(cut, kept=0)[0],
                         f"{matched}, kept, cut to the part no other window covered")
        self.assertEqual(self._grab_line(cut)[0], f"{matched}, part of the banner under another window")
        left = bc.GrabRecord(22.6, "m", "f", [M_STATS], [bc.IN_GAME], "score", cover=bc.COVER_LEFT)
        self.assertEqual(self._grab_line(left, kept=0)[0],
                         f"{matched}, kept, another window over part of the banner could not be cut out")
        self.assertEqual(self._grab_line(left)[0], f"{matched}, part of the banner under another window")

    def test_the_log_starts_with_what_it_keeps(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "banner.log"
            self.assertTrue(bc.append_burst_log(path, self._block(outcome="outcome 0")))
            self.assertTrue(bc.append_burst_log(path, self._block(outcome="outcome 1")))
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith(bc.BANNER_LOG_HEADER + "=== "))
            self.assertEqual(text.count(bc.BANNER_LOG_HEADER), 1)
            self.assertIn("outcome 0", text)
            self.assertIn("outcome 1", text)

    def test_a_log_from_before_the_rule_is_started_afresh(self):
        """An earlier version's banner.log may hold the text of other
        programs' windows: it has no first line saying what is kept, and
        the first capture after the upgrade drops it (Chris, 2026-12-04)."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "banner.log"
            path.write_text("=== 2026-11-20 21:14:02.0 Sunspire vet: score 253117, time 22:31\n"
                            "Score banner saved: x.png\n"
                            "+3.1 s m f: 2 lines, 1 with digits; no match\n"
                            "    Order 4471 shipped to 12 Elm Street\n", encoding="utf-8")
            self.assertTrue(bc.append_burst_log(path, self._block(outcome="the new one")))
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith(bc.BANNER_LOG_HEADER))
            self.assertNotIn("Order 4471", text)
            self.assertNotIn("Sunspire", text)
            self.assertEqual(text.count("=== "), 1)
            self.assertIn("the new one", text)

    def test_an_earlier_versions_blocks_under_the_first_line_are_dropped(self):
        """An earlier version run again (a beta user back on Stable) adds
        its blocks and leaves the first line where it is: the first line
        does not vouch for them, each block's own mark does."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "banner.log"
            self.assertTrue(bc.append_burst_log(path, self._block(outcome="ours, first")))
            with path.open("a", encoding="utf-8") as log:
                log.write("=== 2026-11-21 20:02:11.0 Sunspire vet: score 253117, time 22:31\n"
                          "+3.1 s m f: 2 lines, 1 with digits; no match\n"
                          "    Order 4471 shipped to 12 Elm Street\n")
            self.assertIn("Order 4471", path.read_text(encoding="utf-8"))
            self.assertTrue(bc.append_burst_log(path, self._block(outcome="ours, second")))
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("Order 4471", text)
            self.assertNotIn("Sunspire", text)
            self.assertIn("ours, first", text)
            self.assertIn("ours, second", text)
            self.assertEqual(text.count("=== "), 2)
            self.assertEqual(text.count(bc.BANNER_LOG_HEADER), 1)

    def test_the_log_is_tidied_when_the_app_starts(self):
        """Without waiting for a capture: an earlier version's log goes, a
        mixed one keeps this version's blocks, a clean one is left as it
        is, and no log is no error."""
        old = ("=== 2026-11-20 21:14:02.0 Sunspire vet: score 253117, time 22:31\n"
               "    Order 4471 shipped to 12 Elm Street\n")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "banner.log"
            self.assertFalse(bc.tidy_burst_log(path))
            path.write_text(old, encoding="utf-8")
            self.assertTrue(bc.tidy_burst_log(path))
            self.assertFalse(path.exists())
            self.assertTrue(bc.append_burst_log(path, self._block(outcome="ours")))
            clean = path.read_text(encoding="utf-8")
            self.assertFalse(bc.tidy_burst_log(path))
            self.assertEqual(path.read_text(encoding="utf-8"), clean)
            with path.open("a", encoding="utf-8") as log:
                log.write(old)
            self.assertTrue(bc.tidy_burst_log(path))
            self.assertEqual(path.read_text(encoding="utf-8"), clean)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["banner.log"])

    def test_a_path_an_earlier_version_wrote_is_taken_out(self):
        """At the app's start and at a capture, and the rest of the log
        stays: its blocks, the monitors' names in the grabs and in an
        outcome, and an error of this version, which has no backslash
        but for one that is no file's (issue #577)."""
        here = r"C:\Users\Some Body\AppData\Local\Temp"
        doubled = here.replace("\\", "\\\\")
        ended = "Windows PowerShell ended without answering (exit 1)"
        now = f"{ended}: Get-Content : Cannot find path … + FullyQualifiedErrorId : PathNotFound"
        no_folder = "cannot make the banner folder ([WinError 183] Cannot create a file when that file already exists)"
        no_temp = "cannot make a temporary folder ([WinError 3] The system cannot find the path specified)"
        monitors = (r"the score was not seen on any monitor; nothing kept (\\.\DISPLAY2: desktop lost;"
                    r" \\.\DISPLAY1 is not an output)")
        errors = [(f"Windows PowerShell could not start: [Errno 2] No such file or directory: '{doubled}\\\\esolog-ocr-1.txt'",
                   "Windows PowerShell could not start"),
                  (f"{ended}: Cannot find path '{here}\\x.ps1' because it does not exist. + CategoryInfo", ended),
                  # Cut to its last 300 characters, inside the path
                  (f"{ended}: Some Body\\AppData\\x.ps1' because it does not exist. + CategoryInfo", ended),
                  (f"unexpected reply from the recognition: {here}\\x", "unexpected reply from the recognition"),
                  (f"{ended}: Could not load file:///C:/Users/Some Body/x.dll", ended),
                  # v0.46.2 to v0.54.0, with the folder twice
                  (f"cannot make {here}\\Banners ([WinError 183] Cannot create a file: '{doubled}\\\\Banners')",
                   "cannot make the banner folder"),
                  *((line, line) for line in (now, no_folder, no_temp, monitors))]
        for tidy in (True, False):
            with self.subTest(at_the_start=tidy), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "banner.log"
                blocks = [self._block(outcome=f"Score banner: {error}") for error, _left in errors]
                path.write_text(bc.BANNER_LOG_HEADER + "".join(blocks), encoding="utf-8")
                left = [self._block(outcome=f"Score banner: {said}") for _error, said in errors]
                if tidy:
                    self.assertTrue(bc.tidy_burst_log(path))
                    self.assertFalse(bc.tidy_burst_log(path))
                else:
                    self.assertTrue(bc.append_burst_log(path, self._block()))
                    left.append(self._block())
                self.assertEqual(path.read_text(encoding="utf-8"), bc.BANNER_LOG_HEADER + "".join(left))

    def test_the_newest_bursts_are_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "banner.log"
            for i in range(5):
                self.assertTrue(bc.append_burst_log(path, self._block(outcome=f"outcome {i}"), keep=3))
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith(bc.BANNER_LOG_HEADER))
            self.assertEqual(text.count("=== "), 3)
            self.assertNotIn("outcome 1", text)
            self.assertIn("outcome 2", text)
            self.assertTrue(text.rstrip().endswith("Vita"))
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["banner.log"])

    def test_an_unwritable_log_is_no_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / "config"
            blocker.write_text("a file where the folder should be", encoding="utf-8")
            self.assertFalse(bc.append_burst_log(blocker / "banner.log", self._block()))
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["config"])


class NamingTests(unittest.TestCase):
    def test_file_name(self):
        when = datetime.datetime(2026, 11, 1, 21, 31, 5).timestamp()  # noqa: DTZ001  local time
        self.assertEqual(bc.banner_file_name("Sunspire", True, 253117, when),
                         "Sunspire Veteran 253117 2026-11-01 2131.png")
        self.assertEqual(bc.banner_file_name("Kyne's Aegis", False, 1000, when),
                         "Kyne's Aegis Normal 1000 2026-11-01 2131.png")
        self.assertEqual(bc.banner_file_name('Trial: <odd>/name', True, 1, when),
                         "Trial odd name Veteran 1 2026-11-01 2131.png")

    def test_target_from_entry_ends_at_start_plus_duration(self):
        from fight_history import FightHistoryEntry
        entry = FightHistoryEntry()
        entry.trial_result = dict(RESULT)
        entry.timestamp = "2026-11-01 21:08:33"
        entry.duration_s = 1351.4
        target = BannerTarget.from_entry(entry)
        self.assertIsNotNone(target)
        start = datetime.datetime(2026, 11, 1, 21, 8, 33).timestamp()  # noqa: DTZ001  local time
        self.assertAlmostEqual(target.ended_epoch, start + 1351.4, places=3)
        self.assertEqual(target.file_name, "Sunspire Veteran 253117 2026-11-01 2131.png")
        self.assertEqual(target.time_text, "22:31")
        self.assertTrue(target.is_live(now=target.ended_epoch + bc.LIVE_WINDOW_S))
        self.assertFalse(target.is_live(now=target.ended_epoch + bc.LIVE_WINDOW_S + 1))
        # Hours ahead of the clock is a clock put right since the log
        # began; further ahead is a damaged date, of a log of any age
        self.assertTrue(target.is_live(now=target.ended_epoch - 5 * 3600))
        self.assertTrue(target.is_live(now=target.ended_epoch - bc.CLOCK_AHEAD_S))
        self.assertFalse(target.is_live(now=target.ended_epoch - bc.CLOCK_AHEAD_S - 1))

    def test_target_from_result_uses_the_lines_moment_and_the_run_as_key(self):
        result = dict(RESULT, ended_epoch=1761999065.0)
        a = BannerTarget.from_result(result)
        self.assertEqual(a.ended_epoch, 1761999065.0)
        self.assertEqual(a.key, (12, 253117, 1351407))
        # the same run on a fight entry: the key and the file do not move
        # with the fight's span (a fight the game cut in two grows later)
        from fight_history import FightHistoryEntry
        entry = FightHistoryEntry()
        entry.trial_result = dict(result)
        entry.timestamp = "2026-11-01 21:08:33"
        entry.duration_s = 100.0
        b = BannerTarget.from_entry(entry)
        self.assertEqual((b.key, b.file_name), (a.key, a.file_name))
        entry.duration_s = 1351.4
        self.assertEqual(BannerTarget.from_entry(entry).file_name, a.file_name)
        self.assertIsNone(BannerTarget.from_result(None))

    def test_target_falls_back_to_the_engine_clock(self):
        from fight_history import FightHistoryEntry
        entry = FightHistoryEntry()
        entry.trial_result = dict(RESULT)
        entry.timestamp = "Unknown Time"
        entry.ended_at = 1700000000.0
        self.assertEqual(BannerTarget.from_entry(entry).ended_epoch, 1700000000.0)
        entry.trial_result = None
        self.assertIsNone(BannerTarget.from_entry(entry))

    def test_existing_banner_is_found_by_name(self):
        target = _target()
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(bc.existing_banner(Path(tmp), target))
            (Path(tmp) / target.file_name).write_bytes(b"png")
            self.assertEqual(bc.existing_banner(Path(tmp), target), Path(tmp) / target.file_name)
        self.assertIsNone(bc.existing_banner(None, target))


class OcrOutputTests(unittest.TestCase):
    def test_records_parse(self):
        records = ["FILE\tC:\\x.png", "LINE\tFinal score 253117\t74\t101\t654\t27",
                   "LINE\tbad\tx\ty\tw\th", "END\t164"]
        lines, error, elapsed = bc.parse_ocr_output(records)
        self.assertEqual(len(lines), 1)
        self.assertEqual((lines[0].text, lines[0].x, lines[0].h), ("Final score 253117", 74, 27))
        self.assertIsNone(error)
        self.assertEqual(elapsed, 164)
        lines, error, elapsed = bc.parse_ocr_output(["FILE\tC:\\x.png", "ERROR\tno such file", "END\t3"])
        self.assertEqual(lines, [])
        self.assertEqual(error, "no such file")


class ErrorsWithoutPathsTests(unittest.TestCase):
    """What the recognition says of an error goes into banner.log, which
    goes on public issues, and a path in it names the Windows user (issue
    #577). Some Body is the user here."""

    def test_a_temporary_file_that_cannot_be_made(self):
        with tempfile.TemporaryDirectory() as tmp:
            gone = Path(tmp) / "Some Body" / "Temp"
            with patch.object(tempfile, "tempdir", str(gone)), patch.object(sys, "platform", "win32"), \
                    self.assertRaises(bc.OcrError) as caught:
                bc.OcrSession(powershell=sys.executable)
        said = str(caught.exception)
        self.assertRegex(said, r"^Windows PowerShell could not start: \w.*\w$")
        self.assertNotIn("Some Body", said)
        self.assertNotIn("esolog-ocr-", said)

    def test_what_is_left_of_a_text(self):
        """The first is PowerShell's own for a file that is not there. It
        breaks its lines at the width of its window, in a path as well, and
        writes a long path as its two ends. What says which error it was
        stays."""
        category, error_id = " + CategoryInfo : ObjectNotFound: ", " + FullyQualifiedErrorId : PathNotFound,GetContent"
        for text, left in (
                (r"Get-Content : Cannot find path 'C:\Users\Some Body\AppData\Lo cal\x.ps1' because it does not exist."
                 r" At line:1 char:1 + Get-Content 'C:\Users\Some Bo ... + ~~~" + category
                 + r"(C:\Users\Some Bo...ng-name-of-it.ps1:String) [Get-Content], ItemNotFoundEx ception" + error_id,
                 "Get-Content : Cannot find path …" + category + "…" + error_id),
                (r"Access to C:\ Users\Some Body\x.ps1 is denied", "Access to …"),
                (r"Access to C: \Users\Some Body\x.ps1 is denied", "Access to …"),
                (r"Access to c:/Users/Some Body/x.ps1 is denied", "Access to …"),
                (r"Access to \\nas\Some Body\x.ps1 is denied", "Access to …"),
                (r"No usable temporary directory found in ['C:\\Users\\Some Body\\Temp', 'c:\\temp']",
                 "No usable temporary directory found in …")):
            with self.subTest(text):
                self.assertEqual(bc.without_paths(text), left)
                self.assertEqual(str(bc.OcrError(text)), left)
                self.assertEqual(bc.reason(OSError(2, text)), left)

    def test_a_text_without_a_path_stays(self):
        for text in ("Windows has no text recognition language installed",
                     'Exception calling "Wait" with "1" argument(s): "One or more errors occurred."',
                     ("types in this language mode. At line:14 char:26 + if ($engine -eq $null) { exit 2 ... + ~~~"
                     " + CategoryInfo : InvalidOperation: (:) [], RuntimeException"
                     " + FullyQualifiedErrorId : MethodInvocationNotSupportedInConstrainedLanguage"),
                     "see https://go.microsoft.com/fwlink", ""):
            with self.subTest(text):
                self.assertEqual(bc.without_paths(text), text)

    def test_the_end_of_powershells_errors_does_not_start_in_a_path(self):
        """Only the last 300 characters are said: a path cut there has no
        drive left to know it by."""
        session = bc.OcrSession.__new__(bc.OcrSession)
        session._proc = None
        with tempfile.TemporaryDirectory() as tmp:
            errors = Path(tmp) / "errors.txt"
            session._stderr_path = str(errors)
            for after in range(200, 260, 5):
                errors.write_text(r"Access to 'C:\Users\Some Body\AppData\Local\Temp\x.ps1' is denied. " + "y" * after
                                  + "\n    + FullyQualifiedErrorId : NoAccess", encoding="utf-8")
                with self.subTest(after=after):
                    self.assertEqual(session._stderr_tail(), "Access to … + FullyQualifiedErrorId : NoAccess")


@unittest.skipUnless(bc.ocr_available(), "Windows text recognition")
class WindowsRecognitionTests(unittest.TestCase):
    """The real recognition on the fixture: skipped where Windows has no
    recognition language (the session then cannot start)."""

    def test_fixture_verifies_by_its_score(self):
        try:
            session = bc.OcrSession()
        except bc.OcrError as exc:
            self.skipTest(str(exc))
        with session:
            lines = session.read(str(FIXTURE))
        found = bc.verify(lines, _target())
        self.assertIsNotNone(found, [l.text for l in lines])
        self.assertEqual(found[1], "score")
        _x, _y, w, h = bc.crop_rect(lines, found[0], 874, 136)
        self.assertGreater(w, 500)
        self.assertGreater(h, 60)


class FrameConversionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A QApplication, as the GUI tests make: a QGuiApplication here
        # would be the instance the later widget tests find, and abort them
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        from gui.banner_burst import frame_to_image
        cls.frame_to_image = staticmethod(frame_to_image)

    def test_bgra8_frame_keeps_its_colours(self):
        import desktop_duplication as dd
        # one pixel: B=10, G=20, R=30, A=255
        frame = dd.Frame(1, 1, dd.FORMAT_B8G8R8A8_UNORM, bytes([10, 20, 30, 255]))
        image = self.frame_to_image(frame)
        colour = image.pixelColor(0, 0)
        self.assertEqual((colour.red(), colour.green(), colour.blue()), (30, 20, 10))

    def test_fp16_frame_is_scaled_by_the_sdr_white_and_gamma_encoded(self):
        import desktop_duplication as dd
        # left: SDR white at 200 nits (2.5 x 80); right: 0.5 linear
        row = struct.pack("<4e", 2.5, 2.5, 2.5, 1.0) + struct.pack("<4e", 0.5, 0.5, 0.5, 1.0)
        frame = dd.Frame(2, 1, dd.FORMAT_R16G16B16A16_FLOAT, row)
        image = self.frame_to_image(frame, sdr_white_nits=200.0)
        self.assertEqual(image.pixelColor(0, 0).red(), 255)
        self.assertEqual(image.pixelColor(1, 0).red(), 124)   # sRGB of 0.2
        unscaled = self.frame_to_image(frame, sdr_white_nits=80.0)
        self.assertEqual(unscaled.pixelColor(1, 0).red(), 188)  # sRGB of 0.5

    def test_sdr_white_lookup_answers_on_every_platform(self):
        enabled, nits = bc.display_sdr_white()
        self.assertIsInstance(enabled, bool)
        self.assertGreaterEqual(nits, 80.0)
        with patch.object(sys, "platform", "linux"):
            self.assertEqual(bc.display_sdr_white(), (False, 80.0))


class SettingsGroupTests(unittest.TestCase):
    """The Score banner group is a Windows-only section of Settings."""

    def _dialog(self, platform):
        from PySide6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        from app_config import AppConfig
        from gui.settings_dialog import SettingsDialog
        config = AppConfig(Path(self.tmp.name) / "config.json")
        with patch.object(sys, "platform", platform):
            return SettingsDialog(config), config

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    @unittest.skipUnless(sys.platform == "win32", "the dialog's Startup group reads the registry on win32")
    def test_group_on_windows_saves_its_fields(self):
        dialog, config = self._dialog("win32")
        try:
            self.assertTrue(hasattr(dialog, "banner_enabled"))
            self.assertFalse(dialog.banner_enabled.isChecked())  # off by default
            dialog.banner_enabled.setChecked(True)
            dialog.banner_dir.edit.setText(r"D:\shots")
            dialog.apply_to_config()
            self.assertTrue(config.get("banner.enabled"))
            self.assertEqual(config.get("banner.dir"), r"D:\shots")
        finally:
            dialog.deleteLater()

    def test_no_group_elsewhere(self):
        dialog, config = self._dialog("linux")
        try:
            self.assertFalse(hasattr(dialog, "banner_enabled"))
            dialog.apply_to_config()
            self.assertFalse(config.get("banner.enabled"))
        finally:
            dialog.deleteLater()


class EngineEventTests(unittest.TestCase):
    """The engine reports END_TRIAL as it reads the line, with the line's
    own moment, before the fight that carries the result is delivered."""

    EPOCH_MS = 1761996000000

    def _listener(self, lines):
        from engine_events import RecordingListener
        from esolog_tail import ESOLogAnalyzer
        from fight_history import FightHistory
        analyzer = ESOLogAnalyzer()
        analyzer.fight_history = FightHistory()
        listener = RecordingListener()
        analyzer.add_listener(listener)
        for line in lines:
            entry = analyzer.log_parser.parse_line(line)
            if entry is not None:
                analyzer.process_log_entry(entry)
        return listener

    def test_trial_result_is_sent_as_the_line_is_read(self):
        listener = self._listener([
            f'5,BEGIN_LOG,{self.EPOCH_MS},15,"NA Megaserver","en","eso.live.12.1"',
            '1000,ZONE_CHANGED,1121,"Sunspire",VETERAN',
            '39033,END_TRIAL,12,1351407,T,253117,35000',
        ])
        events = listener.of_kind("trial_result")
        self.assertEqual(len(events), 1)
        result = events[0][1]
        self.assertEqual((result["score"], result["name"], result["is_vet"]), (253117, "Sunspire", True))
        self.assertAlmostEqual(result["ended_epoch"], self.EPOCH_MS / 1000 + 39.033, places=3)
        target = BannerTarget.from_result(result)
        self.assertEqual(target.key, (12, 253117, 1351407))
        self.assertAlmostEqual(target.ended_epoch, result["ended_epoch"], places=3)

    def test_a_start_with_a_digit_too_many_is_not_fresh(self):
        """BEGIN_LOG's time with 14 digits is a date, five centuries from
        now: every run of that log, however old, counted as fresh, and its
        burst was to grab the screen each second until then."""
        now = time.time()
        for start, fresh in ((int(now * 1000), True), (int(now * 1000) * 10 + 7, False)):
            listener = self._listener([
                f'5,BEGIN_LOG,{start},15,"NA Megaserver","en","eso.live.12.1"',
                '1000,ZONE_CHANGED,1121,"Sunspire",VETERAN',
                '1033,END_TRIAL,12,1351407,T,253117,35000',
            ])
            target = BannerTarget.from_result(listener.of_kind("trial_result")[0][1])
            self.assertEqual(target.is_live(now=now + 2), fresh, start)

    def test_a_start_that_is_no_date_is_taken_as_now(self):
        """With no moment to go by the run counts as fresh, as a live one
        would otherwise be lost, and its burst is of the usual length."""
        listener = self._listener([
            f'5,BEGIN_LOG,{10 ** 17},15,"NA Megaserver","en","eso.live.12.1"',
            '1000,ZONE_CHANGED,1121,"Sunspire",VETERAN',
            '1033,END_TRIAL,12,1351407,T,253117,35000',
        ])
        result = listener.of_kind("trial_result")[0][1]
        self.assertIsNone(result["ended_epoch"])
        target = BannerTarget.from_result(result)
        self.assertTrue(target.is_live())
        self.assertLessEqual(bc.burst_seconds(target.ended_epoch), bc.BURST_UNTIL_S)

    def test_a_failed_run_sends_nothing(self):
        listener = self._listener([
            f'5,BEGIN_LOG,{self.EPOCH_MS},15,"NA Megaserver","en","eso.live.12.1"',
            '1000,ZONE_CHANGED,1121,"Sunspire",VETERAN',
            '39033,END_TRIAL,12,1351407,F,0,0',
        ])
        self.assertEqual(listener.of_kind("trial_result"), [])


class BannerInTheGuiTests(unittest.TestCase):
    """The captured banner in the app: the result row's cue, the result
    strip's links and the pane's signal for them, and a banner attached to
    a fight already listed reaching the pane and the windows open on it."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _entry(self, banner=None):
        from fight_history import FightHistoryEntry
        entry = FightHistoryEntry()
        entry.boss_name = "Nahviintaas"
        entry.zone_name = "Sunspire"
        entry.zone_id = "1121"
        entry.difficulty = "VETERAN"
        entry.is_vet = True
        entry.timestamp = "2026-11-01 21:08:33"
        entry.duration_s = 1351.4
        entry.group_dps = 150000.0
        entry.trial_result = dict(RESULT)
        entry.banner_path = banner
        return entry

    def test_result_row_shows_the_cue_once_captured(self):
        from gui.fight_list import KIND_ROLE, FightList
        from gui.fight_list import RESULT as RESULT_KIND
        lst = FightList()
        try:
            entry = self._entry()
            row = lst.add_fight(entry)
            result_row = lst.item(row + 1)
            self.assertEqual(result_row.data(KIND_ROLE), RESULT_KIND)
            self.assertNotIn("banner", result_row.text())
            entry.banner_path = Path("C:/x/Sunspire Veteran 253117 2026-11-01 2131.png")
            lst.update_fight(entry)
            self.assertTrue(lst.item(row + 1).text().endswith("· banner saved"))
        finally:
            lst.deleteLater()

    def test_result_strip_links_only_with_a_banner(self):
        from gui.fight_render import BANNER_HREF, render_html
        without = render_html(self._entry(), detailed=False)
        self.assertNotIn(BANNER_HREF, without)
        with_banner = render_html(self._entry(Path("C:/x/b.png")), detailed=False)
        for action in ("open", "save", "copy"):
            self.assertIn(f"{BANNER_HREF}{action}", with_banner)
        self.assertIn("Score banner", with_banner)

    def test_pane_reports_the_banner_action(self):
        from PySide6.QtCore import QUrl

        from gui.fight_render import BANNER_HREF
        from gui.fight_view import FightView
        view = FightView()
        try:
            seen = []
            view.banner_requested.connect(seen.append)
            view._on_anchor_clicked(QUrl(f"{BANNER_HREF}copy"))
            view._on_anchor_clicked(QUrl(f"{BANNER_HREF}open"))
            self.assertEqual(seen, ["copy", "open"])
        finally:
            view.deleteLater()

    def _main_window(self, folder):
        """The app's window, its log, and so its Banners folder, in *folder*;
        its engine thread stopped."""
        from app_config import AppConfig
        from gui.main_window import MainWindow
        config = AppConfig(path=folder / "config.json")
        config.set("log_path", str(folder / "Encounter.log"))
        config.set("update.check_enabled", False)
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        return win

    def test_an_earlier_versions_log_is_cleared_when_the_app_starts(self):
        """banner.log beside the settings, as a version before the rule of
        issue #268 wrote it (any window's text), goes when the app's window
        is made, with no capture needed; one this version wrote stays."""
        old = ("=== 2026-11-20 21:14:02.0 Sunspire vet: score 253117, time 22:31\n"
               "    Order 4471 shipped to 12 Elm Street\n")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            log = folder / "banner.log"
            log.write_text(old, encoding="utf-8")
            win = self._main_window(folder)
            try:
                self.assertFalse(log.exists())
            finally:
                win.close()
            target = _maelstrom(ended_epoch=time.time() - 30)
            block = bc.burst_log_text(target, target.ended_epoch + 21.5, 23.5, "No score banner was seen", [], 0)
            self.assertTrue(bc.append_burst_log(log, block))
            ours = log.read_text(encoding="utf-8")
            with log.open("a", encoding="utf-8") as file:
                file.write(old)
            win = self._main_window(folder)
            try:
                self.assertEqual(log.read_text(encoding="utf-8"), ours)
            finally:
                win.close()

    def test_a_banner_found_at_monitoring_start_redraws_the_fight_on_screen(self):
        """The fights replayed at attach come before the log is known, so
        their banners are looked for again at monitoring start (here the
        file is written only after the listing): the fight on screen is
        redrawn with the banner's links, as for any change to a listed
        fight (MainWindow._fight_changed, issue #196), where the pane kept
        the page drawn without them."""
        from gui.fight_render import BANNER_HREF
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            win = self._main_window(folder)
            try:
                entry = self._entry()
                win._on_fight_completed(entry)
                win.history_list.select_fight(0)
                self.assertNotIn(BANNER_HREF, win.fight_view.toHtml())
                banner = folder / "Banners" / BannerTarget.from_entry(entry).file_name
                banner.parent.mkdir()
                banner.write_bytes(b"png")
                win._on_monitoring_started(str(folder / "Encounter.log"))
                self.assertEqual(entry.banner_path, banner)
                self.assertIn(f"{BANNER_HREF}open", win.fight_view.toHtml())
            finally:
                win.close()

    def test_a_banner_the_burst_reports_reaches_the_windows_on_its_fight(self):
        """The burst saves the banner after the fight was listed: the pane
        takes its links, and the DPS graph tab on screen is drawn again, as
        for any change to a listed fight (MainWindow._fight_changed, issue
        #196)."""
        from types import SimpleNamespace

        from gui.dps_graph import DpsGraphPanel
        from gui.fight_render import BANNER_HREF
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            win = self._main_window(folder)
            try:
                entry = self._entry()
                target = BannerTarget.from_entry(entry)
                # The burst _on_trial_result started for the run, still at
                # work when the fight arrives, which hands it the fight
                # (_attach_banner); cancel is for the window's close
                win._banner_burst = SimpleNamespace(target=target, entry=None, cancel=lambda: None)
                win._on_fight_completed(entry)
                win.history_list.select_fight(0)
                self.assertIs(win._banner_burst.entry, entry)
                win._show_graph()
                banner = folder / "Banners" / target.file_name
                banner.parent.mkdir()
                banner.write_bytes(b"png")
                with patch.object(DpsGraphPanel, "draw", autospec=True) as told:
                    win._on_banner_finished(banner, "Score banner saved")
                self.assertEqual(entry.banner_path, banner)
                self.assertIn(f"{BANNER_HREF}open", win.fight_view.toHtml())
                self.assertEqual(told.call_count, 1)
                self.assertIs(told.call_args.args[0], win.dps_panel)
                self.assertIs(told.call_args.args[1], entry)
            finally:
                win.close()

    # ---- a banner chosen from the grabs of a miss (banner_choices) ----

    def _choices(self, folder, entry, now=None):
        """Two made-up pictures kept for *entry*'s run, beside the config."""
        import banner_choices
        facts = (banner_choices.Fact("Score", "253117", "25311", banner_choices.PARTLY),)

        def writes(content):
            return lambda path: bool(path.write_bytes(content))

        return banner_choices.store(folder / "banner-choices", BannerTarget.from_entry(entry),
                                    [(6.5, facts, writes(b"first")), (18.4, facts, writes(b"second"))], now=now)

    def _answer(self, pick=None, none=False):
        """The dialog answered without being shown; what it was opened with."""
        from gui import banner_choice_dialog
        opened = []

        def exec_(dialog):
            opened.append(dialog.choices)
            dialog.picked = dialog.choices.pictures[pick] if pick is not None else None
            dialog.none_of_these = none
            return 0

        patcher = patch.object(banner_choice_dialog.BannerChoiceDialog, "exec", exec_)
        patcher.start()
        self.addCleanup(patcher.stop)
        return opened

    def _links(self, win):
        from gui.fight_render import BANNER_HREF
        html = win.fight_view.toHtml()
        return [action for action in ("open", "save", "copy", "choose") if f"{BANNER_HREF}{action}" in html]

    def _result_row(self, win):
        from gui.fight_list import KIND_ROLE
        from gui.fight_list import RESULT as RESULT_KIND
        rows = [win.history_list.item(row) for row in range(win.history_list.count())]
        return next(item.text() for item in rows if item.data(KIND_ROLE) == RESULT_KIND)

    def _with_window(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            win = self._main_window(folder)
            try:
                body(win, folder)
            finally:
                win.close()

    def test_a_miss_gives_the_result_its_link(self):
        from types import SimpleNamespace

        def body(win, folder):
            entry = self._entry()
            target = BannerTarget.from_entry(entry)
            win._banner_burst = SimpleNamespace(target=target, entry=None, choices=None, cancel=lambda: None)
            win._on_fight_completed(entry)
            win.history_list.select_fight(0)
            self.assertEqual(self._links(win), [])
            win._banner_burst.choices = self._choices(folder, entry)
            win._on_banner_finished(None, "Score banner: not confirmed")
            self.assertEqual(self._links(win), ["choose"])
            self.assertIn("Choose a score banner…", win.fight_view.toPlainText())
            self.assertTrue(self._result_row(win).endswith(" · banner to choose"))
            self.assertIsNone(win._banner_burst)

        self._with_window(body)

    def test_a_miss_with_nothing_to_choose_gives_none(self):
        from types import SimpleNamespace

        def body(win, _folder):
            entry = self._entry()
            win._banner_burst = SimpleNamespace(target=BannerTarget.from_entry(entry), entry=None, choices=None,
                                                cancel=lambda: None)
            win._on_fight_completed(entry)
            win.history_list.select_fight(0)
            win._on_banner_finished(None, "Score banner: the score was not seen")
            self.assertEqual(self._links(win), [])
            self.assertNotIn("banner", self._result_row(win))

        self._with_window(body)

    def test_choosing_saves_the_picture_as_the_banner(self):
        def body(win, folder):
            entry = self._entry()
            kept = self._choices(folder, entry)
            win._on_fight_completed(entry)  # found beside the config, as after a restart
            win.history_list.select_fight(0)
            self.assertEqual(self._links(win), ["choose"])
            opened = self._answer(pick=1)
            win._show_banner("choose")
            self.assertEqual(opened, [kept])
            banner = folder / "Banners" / BannerTarget.from_entry(entry).file_name
            self.assertEqual(banner.read_bytes(), b"second")
            self.assertEqual([each.name for each in banner.parent.iterdir()], [banner.name])
            self.assertFalse(kept.folder.exists())
            self.assertEqual(entry.banner_path, banner)
            self.assertIsNone(entry.banner_choices)
            self.assertEqual(self._links(win), ["open", "save", "copy"])
            self.assertEqual(win.statusBar().currentMessage(), f"Score banner saved: {banner.name}")
            self.assertTrue(self._result_row(win).endswith(" · banner saved"))

        self._with_window(body)

    def test_none_of_these_deletes_them(self):
        def body(win, folder):
            entry = self._entry()
            kept = self._choices(folder, entry)
            win._on_fight_completed(entry)
            win.history_list.select_fight(0)
            self._answer(none=True)
            win._show_banner("choose")
            self.assertFalse(kept.folder.exists())
            self.assertFalse((folder / "Banners").exists())
            self.assertEqual(self._links(win), [])
            self.assertIn("deleted", win.statusBar().currentMessage())

        self._with_window(body)

    def test_deciding_later_keeps_them(self):
        def body(win, folder):
            entry = self._entry()
            kept = self._choices(folder, entry)
            win._on_fight_completed(entry)
            win.history_list.select_fight(0)
            self._answer()
            win._show_banner("choose")
            self.assertEqual(len(list(kept.folder.glob("*.png"))), 2)
            self.assertEqual(self._links(win), ["choose"])

        self._with_window(body)

    def test_a_banner_folder_that_cannot_be_written_keeps_the_choices(self):
        def body(win, folder):
            entry = self._entry()
            kept = self._choices(folder, entry)
            win._on_fight_completed(entry)
            win.history_list.select_fight(0)
            (folder / "Banners").write_bytes(b"a file where the folder should be")
            self._answer(pick=0)
            win._show_banner("choose")
            said = win.statusBar().currentMessage()
            self.assertTrue(said.startswith("Could not save the banner: "))
            self.assertNotIn(folder.name, said)  # the folder names the Windows user
            self.assertTrue(kept.folder.exists())
            self.assertIsNone(entry.banner_path)
            self.assertEqual(self._links(win), ["choose"])

        self._with_window(body)

    def test_a_save_that_fails_is_said_without_a_path(self):
        """Over the banner's own file, and into a folder that is not there."""
        from PySide6.QtWidgets import QFileDialog

        def body(win, folder):
            entry = self._entry()
            banner = folder / "banner.png"
            banner.write_bytes(b"png")
            entry.banner_path = banner
            for target, said in ((banner, "it is the banner's own file"),
                                 (folder / "none" / "x.png", "No such file or directory")):
                with patch.object(QFileDialog, "getSaveFileName", lambda *_args, to=target: (str(to), "")):
                    win._banner_action(entry, "save")
                self.assertEqual(win.statusBar().currentMessage(), f"Could not save the banner: {said}")

        self._with_window(body)

    def test_a_copy_that_breaks_off_leaves_no_banner(self):
        """Half a picture under the banner's name would be taken for the
        run's banner from then on."""
        import shutil

        def half(source, target):
            Path(target).write_bytes(Path(source).read_bytes()[:3])
            raise OSError("the disk is full")

        def body(win, folder):
            entry = self._entry()
            self._choices(folder, entry)
            win._on_fight_completed(entry)
            win.history_list.select_fight(0)
            self._answer(pick=0)
            with patch.object(shutil, "copyfile", half):
                win._show_banner("choose")
            self.assertEqual(win.statusBar().currentMessage(), "Could not save the banner: the disk is full")
            self.assertEqual(list((folder / "Banners").iterdir()), [])
            self.assertEqual(self._links(win), ["choose"])

        self._with_window(body)

    def test_pictures_gone_before_the_click(self):
        import shutil

        def body(win, folder):
            entry = self._entry()
            kept = self._choices(folder, entry)
            win._on_fight_completed(entry)
            win.history_list.select_fight(0)
            shutil.rmtree(kept.folder)
            opened = self._answer(pick=0)
            win._show_banner("choose")
            self.assertEqual(opened, [])
            self.assertEqual(win.statusBar().currentMessage(),
                             "The pictures to choose from are gone (they are kept for 7 days)")
            self.assertEqual(self._links(win), [])

        self._with_window(body)

    def test_choosing_in_a_review_gives_the_live_fight_its_banner_too(self):
        def body(win, folder):
            live, reviewed = self._entry(), self._entry()
            self._choices(folder, live)
            win._on_fight_completed(live)
            win._on_review_loaded("Sunspire.log", [reviewed])
            win.history_list.select_fight(0)
            self.assertIs(win.history_list.current_entry(), reviewed)
            self.assertEqual(self._links(win), ["choose"])
            self._answer(pick=0)
            win._show_banner("choose")
            self.assertEqual(self._links(win), ["open", "save", "copy"])
            self.assertEqual(live.banner_path, reviewed.banner_path)
            self.assertIsNotNone(live.banner_path)
            self.assertIsNone(live.banner_choices)

        self._with_window(body)

    def test_a_reviewed_log_shows_its_saved_banner(self):
        """The live list holds the log's latest session alone, so a review
        is the way back to an earlier run."""
        def body(win, folder):
            entry = self._entry()
            banner = folder / "Banners" / BannerTarget.from_entry(entry).file_name
            banner.parent.mkdir()
            banner.write_bytes(b"png")
            win._on_review_loaded("Sunspire.log", [entry])
            win.history_list.select_fight(0)
            self.assertEqual(entry.banner_path, banner)
            self.assertEqual(self._links(win), ["open", "save", "copy"])

        self._with_window(body)

    def test_a_review_does_not_take_the_fight_from_a_running_burst(self):
        from types import SimpleNamespace

        def body(win, _folder):
            live, reviewed = self._entry(), self._entry()
            win._banner_burst = SimpleNamespace(target=BannerTarget.from_entry(live), entry=None, choices=None,
                                                cancel=lambda: None)
            win._on_fight_completed(live)
            win._on_review_loaded("Sunspire.log", [reviewed])
            self.assertIs(win._banner_burst.entry, live)

        self._with_window(body)

    def test_pictures_past_their_days_go_with_their_link(self):
        import banner_choices

        def body(win, folder):
            entry = self._entry()
            kept = self._choices(folder, entry)
            win._on_fight_completed(entry)
            win.history_list.select_fight(0)
            win._expire_banner_choices()
            self.assertEqual(self._links(win), ["choose"])
            later = time.time() + 8 * 86400
            with patch.object(banner_choices.time, "time", lambda: later):
                win._expire_banner_choices()
            self.assertFalse(kept.folder.exists())
            self.assertEqual(self._links(win), [])

        self._with_window(body)

    def test_old_pictures_are_deleted_when_the_app_starts(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            kept = self._choices(folder, self._entry(), now=time.time() - 8 * 86400)
            win = self._main_window(folder)
            try:
                self.assertFalse(kept.folder.exists())
            finally:
                win.close()

    def _bursts_started(self, results):
        """The choices folder each burst was given, for *results* reaching
        one window in turn, and the folder the window's settings are in."""
        from gui import banner_burst
        made = []
        folders = []

        class Burst:
            def __init__(self, target, folder, parent=None, log_path=None, choices_root=None):
                self.target, self.entry = target, None
                self.finished = self
                made.append(choices_root)

            def connect(self, slot):
                pass

            def start(self):
                pass

            def cancel(self):
                pass

        def body(win, folder):
            win.config.set("banner.enabled", True)
            folders.append(folder)
            with patch.object(banner_burst, "BannerBurst", Burst), patch.object(sys, "platform", "win32"):
                for result in results:
                    win._on_trial_result(result)

        self._with_window(body)
        return made, folders[0]

    def test_the_burst_is_given_the_folder_for_its_best_grabs(self):
        made, folder = self._bursts_started([{**RESULT, "ended_epoch": time.time()}])
        self.assertEqual(made, [folder / "banner-choices"])

    def test_a_capture_that_cannot_start_leaves_room_for_the_next(self):
        """It has ended before start() returns. The window that had not
        noted it by then would wait for it and start no other."""
        def body(win, folder):
            win.config.set("banner.enabled", True)
            with patch.object(sys, "platform", "win32"), patch.object(tempfile, "tempdir", str(folder / "none")):
                win._on_trial_result({**RESULT, "ended_epoch": time.time()})
            self.assertIn("cannot make a temporary folder", win.statusBar().currentMessage())
            self.assertIsNone(win._banner_burst)

        self._with_window(body)

    def test_a_run_of_another_time_starts_no_burst(self):
        now = time.time()
        for ended in (now * 10, now - 3600):
            self.assertEqual(self._bursts_started([{**RESULT, "ended_epoch": ended}])[0], [], ended)


GAME_MONITOR = r"\\.\DISPLAY9"
APP_MONITOR = r"\\.\DISPLAY8"
# The app's own monitor is drawn white, so the fake recognition can tell
# whose picture it was handed
APP_MONITOR_FILL = 0xFFFFFFFF


class _FakeSource:
    """A monitor for the dry run: a 400x200 frame each grab, black for the
    game's monitor (its top-centre region is 240x90, centre 120) and white
    for the app's. OPENED lists the monitors a burst opened, CLOSED those
    it closed; ON_GRAB, when set, is called as each picture is taken."""

    OPENED: typing.ClassVar[list] = []
    CLOSED: typing.ClassVar[list] = []
    ON_GRAB: typing.ClassVar = None

    def __init__(self, info, notes):
        self.name = info.device_name
        self.dead = False
        self.last_format = "bgra8"
        self.OPENED.append(self.name)

    def grab(self):
        from PySide6.QtGui import QImage
        if _FakeSource.ON_GRAB is not None:
            _FakeSource.ON_GRAB()
        image = QImage(400, 200, QImage.Format.Format_RGB32)
        image.fill(APP_MONITOR_FILL if self.name == APP_MONITOR else 0)
        return image

    def close(self):
        self.CLOSED.append(self.name)


class _DeadSource(_FakeSource):
    """A monitor that Desktop Duplication refuses (a remote session)."""

    def __init__(self, info, notes):
        super().__init__(info, notes)
        self.dead = True
        notes.append(f"{self.name}: DuplicateOutput failed")


class _FakeSession:
    """The recognition for the dry run: what round n's grab of the game's
    monitor 'reads' comes from SCRIPT, by the grab's file name
    (grab-NN-i.png), or is EVERY_ROUND where SCRIPT has no entry. A picture
    of the app's monitor (white) reads APP_STRIP in every round. SIZES
    keeps each picture's size."""

    SCRIPT: typing.ClassVar[dict] = {}
    EVERY_ROUND: typing.ClassVar[list] = []
    APP_STRIP: typing.ClassVar[list] = []
    SIZES: typing.ClassVar[list] = []

    def __init__(self, *args, **kwargs):
        pass

    def read(self, path):
        from PySide6.QtGui import QImage
        image = QImage(str(path))
        self.SIZES.append((image.width(), image.height()))
        if image.pixel(0, 0) == APP_MONITOR_FILL:
            return list(self.APP_STRIP)
        return list(self.SCRIPT.get(int(Path(path).name.split("-")[1]), self.EVERY_ROUND))

    def kill(self):
        pass

    def close(self):
        pass


class _NoRecognition:
    def __init__(self, *args, **kwargs):
        raise bc.OcrError("Windows has no text recognition language installed")


# The Maelstrom banner in the fake region: drawing in, whole, drawing out
DRAWING_IN = [OcrLine("COMPLETED: MAELSTROM A", 50, 20, 50, 12),
              OcrLine("Final Score 557196 Total Time 44:10 Vita", 30, 40, 90, 10)]
WHOLE = [OcrLine("COMPLETED: MAELSTROM ARENA (VETERAN)", 50, 20, 140, 12),
         OcrLine("Final Score 557196 Total Time 44:10 Vitality Bonus 11000", 30, 40, 150, 10)]
DRAWING_OUT = [OcrLine("Final Score 557196 Total Time", 30, 40, 70, 10)]
# The whole banner with the score's last digit unread: nothing verifies
NEAR = [OcrLine("COMPLETED: MAELSTROM ARENA (VETERAN)", 50, 20, 140, 12),
        OcrLine("Final Score 55719 Total Time Vitality Bonus 11000", 30, 40, 150, 10)]
# and less of it: the banner's words alone
NEAR_WORDS = [OcrLine("Final Score Total Time", 30, 40, 70, 10)]
# ESO Log Tail's own result strip for the same run, low in the region (y 75 on)
STRIP = [OcrLine("Maelstrom Arena vet • Vitality 11/15 • 557,196 • 44:10", 20, 75, 200, 10)]
STRIP_FROM_Y = 70
# The banner with another program's window over its right end, from x 250 of
# the screen (170 of the region): the game's lines stop there, and a line of
# the window's own is read beside the title
COVER_FROM_X = 250
COVERED = [OcrLine("COMPLETED: MAELSTROM ARENA (V", 50, 20, 120, 12),
           OcrLine("Final Score 557196 Total Time 44:10 Vitality B", 30, 40, 140, 10),
           OcrLine("Inbox 12 unread", 180, 30, 50, 10)]
# What the game itself draws level with the banner (issue #289): a group
# frame at the region's left edge and an addon's panel at its right, a line
# of each beside the title and the panel's second on the stats row
BESIDE = [OcrLine("24k (100%)", 2, 22, 20, 8),
          OcrLine("MISSING BUFFS:", 200, 22, 36, 8),
          OcrLine("Major Resolve 9", 200, 41, 36, 8)]


class BurstDryRunTests(unittest.TestCase):
    """The burst's own thread, with fake monitors, a fake recognition and a
    fake game window: the banner appearing late, the follow-up grabs, the
    grab kept, the crop saved and banner.log written, on each outcome; and
    for the game's window (issue #261) the game's monitor alone read, a
    line in another window refused, nothing read without a window, the
    window followed where it moves, and a grab refused when what lay over
    the game changed while it was read."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        import desktop_duplication as dd
        import game_window as gw
        from gui import banner_burst
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.log = self.dir / "config" / "banner.log"
        self.folder = self.dir / "Banners"
        # Two monitors: the app's, listed first as the primary was in the
        # captures that went wrong, and the game's, which the game fills
        outputs = [dd.OutputInfo(0, 0, APP_MONITOR, -400, 0, 0, 200),
                   dd.OutputInfo(0, 1, GAME_MONITOR, 0, 0, 400, 200)]
        self.game = gw.GameWindow(0xE50, 4242, "eso64.exe", GAME_MONITOR, (0, 0, 400, 200), (0, 0, 400, 200))
        self.own = gw.TopWindow(0xA99, os.getpid())
        self.find = lambda: self.game
        self.at = lambda x, y: gw.TopWindow(self.game.hwnd, self.game.pid)
        self.real_source = banner_burst._Source  # the reader itself, for the test of its own notes
        # What lies over the game, asked for before each grab and after each
        # read with a matching line: nothing, the game where it was found
        self.over = lambda hwnd, area: gw.Stack(self.game.client, ())
        self.preferred = []  # the window each look said it had taken before
        self.asked = []      # the screen points whose top window was asked for
        self.areas = []      # the windows and parts of the screen whose cover was asked for

        def find_game_window(prefer=0):
            self.preferred.append(prefer)
            return self.find()

        def window_at(x, y):
            self.asked.append((x, y))
            return self.at(x, y)

        def stack_over(hwnd, area):
            self.areas.append((hwnd, area))
            return self.over(hwnd, area)

        _FakeSource.OPENED = []
        _FakeSource.CLOSED = []
        _FakeSource.ON_GRAB = None
        _FakeSession.EVERY_ROUND = []
        _FakeSession.APP_STRIP = STRIP
        _FakeSession.SIZES = []
        for patcher in (patch.object(banner_burst, "_Source", _FakeSource),
                        patch.object(dd, "list_outputs", lambda: outputs),
                        patch.object(gw, "find_game_window", find_game_window),
                        patch.object(gw, "window_at", window_at),
                        patch.object(gw, "stack_over", stack_over),
                        patch.object(bc, "OcrSession", _FakeSession),
                        patch.object(banner_burst, "SETTLE_S", 0.001),
                        patch.object(bc, "BURST_INTERVAL_MS", 5)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.burst = None
        self.choices_root = None  # where a miss keeps its best grabs; None: nowhere (banner_choices)
        self.choices = None       # what the burst kept there

    def tearDown(self):
        from PySide6.QtCore import QEvent
        if self.burst is not None:
            self.burst.cancel()
            self.burst.deleteLater()
        for _ in range(3):
            self.app.processEvents()
            self.app.sendPostedEvents(None, QEvent.DeferredDelete)
        self.tmp.cleanup()

    def _run(self, target, script, wait_s=10.0):
        from gui.banner_burst import BannerBurst
        _FakeSession.SCRIPT = script
        self.burst = BannerBurst(target, self.folder, log_path=self.log, choices_root=self.choices_root)
        seen = []

        def finished(path, message):
            self.choices = self.burst.choices
            seen.append((path, message))

        self.burst.finished.connect(finished)
        self.burst.start()
        temp = self.burst._temp
        deadline = time.monotonic() + wait_s
        while not seen and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.005)
        self.assertTrue(seen, "the burst never reported")
        self.burst = None  # it deletes itself once its thread ends
        deadline = time.monotonic() + 5
        while temp.exists() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.005)
        self.assertFalse(temp.exists(), "the temporary grabs were left behind")
        return seen[0]

    def _log_grabs(self):
        return [line for line in self.log.read_text(encoding="utf-8").splitlines() if line.startswith("+")]

    def test_the_whole_banner_is_kept_not_the_first_match(self):
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {2: DRAWING_IN, 3: WHOLE, 4: DRAWING_OUT})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertTrue(message.startswith("Score banner saved"))
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        # the whole banner's band, symmetric about the region's centre (120):
        # x 30..190 padded 6 a side and mirrored, 24..216; y 20..50 padded 12
        self.assertEqual((saved.width(), saved.height()), (192, 54))
        grabs = self._log_grabs()
        self.assertEqual(len(grabs), 5)  # two blank, the first match and two follow-ups
        self.assertTrue(grabs[0].endswith("no match"))
        self.assertTrue(grabs[2].endswith("matched the score"))
        self.assertTrue(grabs[3].endswith("matched the score, kept"))
        self.assertTrue(grabs[4].endswith("matched the score"))
        self.assertIn(r"\\.\DISPLAY9 bgra8 400x200", grabs[0])
        self.assertIn(message, self.log.read_text(encoding="utf-8"))

    def test_nothing_seen_keeps_nothing_and_logs_the_grabs(self):
        target = _maelstrom(ended_epoch=time.time() - 100)
        with patch.object(bc, "BURST_MIN_SECONDS", 0.05):
            path, message = self._run(target, {})
        self.assertIsNone(path)
        self.assertIn("nothing kept", message)
        self.assertFalse(self.folder.exists())
        grabs = self._log_grabs()
        self.assertTrue(grabs)
        self.assertTrue(all(line.endswith("no match") for line in grabs))
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["config"])

    # ---- a miss's best grabs, kept to choose from (banner_choices) ----

    def _miss(self, script, every_round=(), seconds=0.05):
        """A burst that confirms nothing, with a folder for its best grabs."""
        import banner_choices
        self.choices_root = self.dir / "config" / "banner-choices"
        _FakeSession.EVERY_ROUND = list(every_round)
        target = _maelstrom(ended_epoch=time.time() - 100, vitality_max=15)
        with patch.object(bc, "BURST_MIN_SECONDS", seconds), patch.object(banner_choices, "CHOICE_GAP_S", 0.001):
            path, message = self._run(target, script)
        self.assertIsNone(path)
        self.assertFalse(self.folder.exists())  # nothing in the banner folder until one is chosen
        return target, message

    def test_a_miss_keeps_the_best_grabs_to_choose_from(self):
        import banner_choices
        target, message = self._miss({}, every_round=NEAR, seconds=0.3)
        count = len(self.choices.pictures)
        self.assertTrue(1 <= count <= banner_choices.CHOICES_MAX)
        self.assertRegex(message, r"^Score banner: not confirmed in \d+ grabs?; "
                                  rf"{count} pictures? to choose from under the run's result, for 7 days$")
        self.assertEqual(banner_choices.find(self.choices_root, target), self.choices)
        best = self.choices.pictures[0]
        self.assertEqual({fact.name: fact.state for fact in best.facts},
                         {"Title": "read", "Score": "partly", "Time": "unread", "Vitality bonus": "read",
                          "Revives": "unread"})
        from PySide6.QtGui import QImage
        picture = QImage(str(best.path))
        # 20 row heights of 10 to each side is past the region's 240; y 20..50 padded 12
        self.assertEqual((picture.width(), picture.height()), (240, 54))
        grabs = self._log_grabs()
        self.assertEqual(sum(line.endswith("no match, offered to choose from") for line in grabs), count)
        self.assertIn(message, self.log.read_text(encoding="utf-8"))

    def test_the_grab_that_read_the_most_comes_first(self):
        self._miss({0: NEAR_WORDS, 1: NEAR, 2: NEAR_WORDS}, seconds=0.5)
        self.assertEqual([fact.state for fact in self.choices.pictures[0].facts][:2], ["read", "partly"])

    def test_a_recognition_that_dies_keeps_what_it_had_read(self):
        """The near misses of the grabs before it are still the only pictures
        there will be."""
        read = _FakeSession.read

        def dies(session, path):
            if int(Path(path).name.split("-")[1]) >= 2:
                raise bc.OcrError("the text recognition stopped")
            return read(session, path)

        with patch.object(_FakeSession, "read", dies):
            target, message = self._miss({0: NEAR, 1: NEAR}, seconds=5)
        import banner_choices
        self.assertEqual(message, "Score banner: the text recognition stopped; 2 pictures to choose from under"
                                  " the run's result, for 7 days")
        self.assertEqual(banner_choices.find(self.choices_root, target), self.choices)
        self.assertEqual(sum(line.endswith("offered to choose from") for line in self._log_grabs()), 2)

    def test_a_recognition_that_dies_after_the_banner_keeps_the_banner(self):
        """Dead while the two follow-up grabs are read: the one confirmed is
        saved, and nothing is left to choose."""
        read = _FakeSession.read

        def dies(session, path):
            if int(Path(path).name.split("-")[1]) >= 2:
                raise bc.OcrError("the text recognition stopped")
            return read(session, path)

        self.choices_root = self.dir / "config" / "banner-choices"
        target = _maelstrom(ended_epoch=time.time() - 1)
        with patch.object(_FakeSession, "read", dies):
            path, message = self._run(target, {0: NEAR, 1: WHOLE})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertTrue(message.startswith("Score banner saved"), message)
        self.assertIsNone(self.choices)
        self.assertFalse(self.choices_root.exists())
        self.assertTrue(self._log_grabs()[1].endswith("matched the score, kept"))

    def test_a_banner_folder_that_cannot_be_made_is_said_without_its_path(self):
        """The folder names the Windows user, and the line is in banner.log,
        which the guide asks people to attach to an issue."""
        self.folder.write_bytes(b"a file where the folder should be")
        path, message = self._run(_maelstrom(ended_epoch=time.time() - 1), {0: WHOLE})
        self.assertIsNone(path)
        self.assertTrue(message.startswith("Score banner: cannot make the banner folder ("), message)
        self.assertNotIn(str(self.dir), message)
        self.assertNotIn(self.dir.name, message)

    def test_one_picture_is_said_as_one(self):
        _target, message = self._miss({0: NEAR})
        self.assertIn("; 1 picture to choose from under", message)

    def test_nothing_of_the_banner_offers_nothing(self):
        _target, message = self._miss({0: [OcrLine("Quest Updated", 60, 20, 100, 10)]})
        self.assertIsNone(self.choices)
        self.assertIn("the score was not seen in the game's window", message)
        self.assertIn("nothing kept", message)
        self.assertFalse(self.choices_root.exists())
        self.assertNotIn("offered", self.log.read_text(encoding="utf-8"))

    def test_a_confirmed_banner_offers_nothing(self):
        self.choices_root = self.dir / "config" / "banner-choices"
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {0: NEAR, 1: NEAR, 2: WHOLE})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertTrue(message.startswith("Score banner saved"))
        self.assertIsNone(self.choices)
        self.assertFalse(self.choices_root.exists())

    def test_another_programs_text_is_never_offered(self):
        import game_window as gw
        self.at = lambda x, y: gw.TopWindow(0xB0B, 99999)
        self._miss({}, every_round=NEAR)
        self.assertIsNone(self.choices)

    def test_a_line_joined_across_a_windows_edge_is_not_offered(self):
        """The recognition can join a row's text across the edge of another
        window: the row's middle is the game's, and some of its words are
        not (issue #268). The title, clear of the window, still offers the
        grab, and nothing of the row is told."""
        import game_window as gw
        cover = gw.WindowAbove(0xB0B, 99999, (230, 38, 400, 200))  # region x 150 on, under the title
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover,))
        self.at = lambda x, y: (gw.TopWindow(0xB0B, 99999) if x >= 230 and y >= 38
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        self._miss({}, every_round=NEAR)
        self.assertEqual([fact.state for fact in self.choices.pictures[0].facts], ["read"] + ["unread"] * 4)

    def test_a_window_over_part_of_the_banner_is_cut_out_of_the_offer(self):
        self._cover_the_right_end()
        self._miss({}, every_round=[COVERED[0], OcrLine("Final Score 55719", 30, 40, 100, 10), COVERED[2]])
        from PySide6.QtGui import QImage
        picture = QImage(str(self.choices.pictures[0].path))
        # the window begins at x 170 of the region, where the picture ends
        self.assertEqual((picture.width(), picture.height()), (170, 54))

    def test_a_window_that_cannot_be_cut_out_means_no_offer(self):
        """A window see-through at the row's middle and solid beside it: the
        picture could show it, so it is not kept."""
        import game_window as gw
        cover = gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover,))
        theirs, ours = gw.TopWindow(0xB0B, 99999), gw.TopWindow(self.game.hwnd, self.game.pid)
        self.at = lambda x, y: ours if 8 <= y <= 60 and 100 <= x <= 300 else theirs
        self._miss({}, every_round=NEAR)
        self.assertIsNone(self.choices)

    def test_an_unsteady_grab_is_not_offered(self):
        import game_window as gw
        self.over = lambda hwnd, area: gw.Stack((10, 10, 410, 210), ())
        self._miss({}, every_round=NEAR)
        self.assertIsNone(self.choices)

    def test_pictures_that_cannot_be_kept_are_said(self):
        self.log.parent.mkdir()
        (self.dir / "config" / "banner-choices").write_bytes(b"a file where the folder should be")
        _target, message = self._miss({}, every_round=NEAR)
        self.assertIsNone(self.choices)
        self.assertIn("nothing kept; the pictures could not be kept to choose from", message)
        self.assertNotIn("offered", self.log.read_text(encoding="utf-8"))

    def test_no_recognition_is_logged(self):
        target = _maelstrom(ended_epoch=time.time() - 1)
        with patch.object(bc, "OcrSession", _NoRecognition):
            path, message = self._run(target, {})
        self.assertIsNone(path)
        text = self.log.read_text(encoding="utf-8")
        self.assertIn(message, text)
        self.assertIn("no text recognition language", text)
        self.assertEqual(self._log_grabs(), [])

    def test_no_folder_for_the_grabs_is_said_and_logged(self):
        """The error left start(), so the burst never ended: the window
        waited for it and started no other (found with issue #577)."""
        from PySide6.QtCore import QEvent
        from shiboken6 import isValid

        from gui.banner_burst import BannerBurst
        burst = BannerBurst(_maelstrom(ended_epoch=time.time() - 1), self.folder, log_path=self.log)
        seen = []
        burst.finished.connect(lambda path, message: seen.append((path, message)))
        with patch.object(tempfile, "tempdir", str(self.dir / "Some Body" / "Temp")):
            burst.start()
        self.app.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertFalse(isValid(burst), "the burst was left behind")
        [(path, message)] = seen
        self.assertIsNone(path)
        self.assertRegex(message, r"^Score banner: cannot make a temporary folder \(\w.*\w\)$")
        self.assertNotIn("Some Body", message)
        text = self.log.read_text(encoding="utf-8")
        self.assertIn(message, text)
        self.assertRegex(text, r"acted on at \d\d:\d\d:\d\d\.\d \(\+[1-4]\.\d s\); grabs for 4\d s")

    def test_a_cancelled_burst_is_logged(self):
        from gui.banner_burst import BannerBurst
        _FakeSession.SCRIPT = {}
        burst = BannerBurst(_maelstrom(ended_epoch=time.time() - 1), self.folder, log_path=self.log)
        burst.start()
        time.sleep(0.05)
        burst.cancel()
        burst.deleteLater()
        self.assertIn("cancelled, the window closed", self.log.read_text(encoding="utf-8"))

    # ---- the game's window (issue #261) ----

    def test_the_apps_strip_on_the_other_monitor_is_never_read(self):
        """The captures of 2026-11-20 and 2026-11-21: the app's result strip
        on the other monitor from the first round, the game's banner whole
        only in round 3. The game's monitor alone is opened, and its grab
        is the one kept."""
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {2: DRAWING_IN, 3: WHOLE, 4: DRAWING_OUT})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertEqual(_FakeSource.OPENED, [GAME_MONITOR])
        grabs = self._log_grabs()
        self.assertEqual(len(grabs), 5)
        self.assertTrue(all(GAME_MONITOR in line for line in grabs))
        self.assertTrue(grabs[0].endswith("no match"))
        self.assertTrue(grabs[3].endswith("matched the score, kept"))
        text = self.log.read_text(encoding="utf-8")
        self.assertNotIn(STRIP[0].text, text)
        self.assertIn(rf"Game window: eso64.exe on {GAME_MONITOR}, client 400x200 at (0,0); found at +", text)
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 54))
        self.assertEqual(saved.pixel(0, 0), 0xFF000000)  # the game's picture, not the app's white monitor

    def test_the_apps_window_over_the_game_does_not_verify(self):
        """One monitor, the app in front of the game: its strip states the
        score from the first round and is refused; the banner, read later
        where the game is on top, is kept."""
        self.at = lambda x, y: self.own if y >= STRIP_FROM_Y else type(self.own)(self.game.hwnd, self.game.pid)
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {0: STRIP, 1: STRIP, 2: STRIP + WHOLE})
        self.assertEqual(path, self.folder / target.file_name)
        grabs = self._log_grabs()
        self.assertTrue(grabs[0].endswith("no match (the score was read in ESO Log Tail's own window)"))
        self.assertTrue(grabs[1].endswith("no match (the score was read in ESO Log Tail's own window)"))
        self.assertTrue(grabs[2].endswith("matched the score, kept"))
        # the strip's middle and the stats line's, in the region at (80, 0) of the screen
        self.assertIn((80 + 20 + 100, 75 + 5), self.asked)
        self.assertIn((80 + 30 + 75, 40 + 5), self.asked)
        # and what lies over the game was asked for that part of the screen, of the game's window
        self.assertEqual(set(self.areas), {(self.game.hwnd, (80, 0, 320, 90))})
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 54))  # the banner's band, the strip below it left out

    def test_a_score_only_ever_in_another_window_keeps_nothing(self):
        import game_window as gw
        self.at = lambda x, y: gw.TopWindow(0xB0B, 99999)
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 100)
        with patch.object(bc, "BURST_MIN_SECONDS", 0.05):
            path, message = self._run(target, {})
        self.assertIsNone(path)
        self.assertIn("the score was not seen in the game's window", message)
        self.assertRegex(message, r"the run's score or time was read in another window in \d+ grabs?[;)]")
        self.assertNotIn("were changing", message)
        self.assertFalse(self.folder.exists())
        grabs = self._log_grabs()
        self.assertTrue(grabs)
        self.assertTrue(all(line.endswith("no match (the score was read in another program's window)")
                            for line in grabs))

    def test_no_game_window_keeps_nothing_and_reads_no_monitor(self):
        self.find = lambda: None
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 100)
        with patch.object(bc, "BURST_MIN_SECONDS", 0.05):
            path, message = self._run(target, {})
        self.assertIsNone(path)
        self.assertEqual(message, "Score banner: the game's window was not found on screen; nothing kept")
        self.assertEqual(_FakeSource.OPENED, [])
        self.assertEqual(_FakeSession.SIZES, [])
        self.assertEqual(self._log_grabs(), [])
        self.assertRegex(self.log.read_text(encoding="utf-8"), r"(?m)^Game window: none found in \d+ looks$")
        self.assertFalse(self.folder.exists())

    def test_a_game_window_that_comes_back_is_found(self):
        """A minimised game is not found; restored, it is, and the burst
        goes on from there, asking for that window again each second."""
        looks = []

        def find():
            looks.append(1)
            return self.game if len(looks) > 3 else None

        self.find = find
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertEqual(len(looks), 4 + bc.FOLLOW_UP_GRABS)  # looked for every round
        self.assertEqual(self.preferred, [0, 0, 0, 0] + [self.game.hwnd] * bc.FOLLOW_UP_GRABS)
        self.assertEqual(_FakeSource.OPENED, [GAME_MONITOR])  # its monitor's reader opened once
        self.assertEqual(len(self._log_grabs()), 1 + bc.FOLLOW_UP_GRABS)
        self.assertIn("; found at +", self.log.read_text(encoding="utf-8"))

    def test_a_game_in_a_window_is_read_where_it_lies(self):
        """A 200x100 client area at (100, 20) of the game's monitor, itself
        at (400, 0) of the desktop: the part read is the window's
        top-centre, the top window is asked for at the line's place on the
        desktop, and the crop is symmetric about the window's middle."""
        import desktop_duplication as dd
        import game_window as gw
        self.game = gw.GameWindow(0xE50, 4242, "eso64.exe", GAME_MONITOR, (400, 0, 800, 200), (500, 20, 700, 120))
        outputs = [dd.OutputInfo(0, 0, APP_MONITOR, 0, 0, 400, 200),
                   dd.OutputInfo(0, 1, GAME_MONITOR, 400, 0, 800, 200)]
        banner = [OcrLine("COMPLETED: MAELSTROM ARENA (VETERAN)", 20, 5, 80, 8),
                  OcrLine("Final Score 557196 Total Time 44:10 Vitality Bonus 11000", 10, 20, 100, 8)]
        _FakeSession.EVERY_ROUND = banner
        target = _maelstrom(ended_epoch=time.time() - 1)
        with patch.object(dd, "list_outputs", lambda: outputs):
            path, _message = self._run(target, {})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertEqual(set(_FakeSession.SIZES), {(120, 45)})
        # the part's corner is (400 + 140, 20) on the desktop; the stats line's middle (60, 24) in it,
        # and the title's middle (60, 9) for the band
        self.assertEqual(self.asked[0], (600, 44))
        self.assertEqual(set(self.asked), {(600, 44), (600, 29)})
        self.assertIn("client 200x100 at (500,20)", self.log.read_text(encoding="utf-8"))
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        # x 10..110 padded 4 a side about the window's middle (60): 6..114; y 5..28 padded 9, cut at 0
        self.assertEqual((saved.width(), saved.height()), (108, 37))

    def test_a_window_cut_by_the_monitors_edge_is_cropped_about_its_own_middle(self):
        """The client area starts 60 px left of the game's monitor: the part
        read is cut to 100 px, and the crop stays symmetric about the
        window's centre line (40 in the part), not the part's middle (50)."""
        import desktop_duplication as dd
        import game_window as gw
        self.game = gw.GameWindow(0xE50, 4242, "eso64.exe", GAME_MONITOR, (400, 0, 800, 200), (340, 20, 540, 120))
        outputs = [dd.OutputInfo(0, 0, APP_MONITOR, 0, 0, 400, 200),
                   dd.OutputInfo(0, 1, GAME_MONITOR, 400, 0, 800, 200)]
        _FakeSession.EVERY_ROUND = [OcrLine("COMPLETED: MAELSTROM ARENA (VETERAN)", 10, 5, 70, 8),
                                    OcrLine("Final Score 557196 Total Time 44:10 Vitality Bonus 11000", 5, 20, 90, 8)]
        target = _maelstrom(ended_epoch=time.time() - 1)
        with patch.object(dd, "list_outputs", lambda: outputs):
            path, _message = self._run(target, {})
        self.assertEqual(set(_FakeSession.SIZES), {(100, 45)})
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        # x 5..95: 55 to the right of the centre line (40) plus 3 of padding, mirrored and cut at 0
        self.assertEqual((saved.width(), saved.height()), (98, 37))

    def test_a_monitor_that_does_not_duplicate_is_grabbed_through_qt(self):
        """A remote session: the game's screen, and that screen alone, is
        grabbed through Qt on the UI thread."""
        from PySide6.QtGui import QColor, QPixmap

        from gui import banner_burst
        shown = []

        class Screen:
            def name(self):
                return "Fake"

            def grabWindow(self, _window):
                pixmap = QPixmap(400, 200)
                pixmap.fill(QColor(0, 0, 0))
                return pixmap

        def screen_showing(monitor):
            shown.append(monitor)
            return Screen()

        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        with patch.object(banner_burst, "_Source", _DeadSource), \
                patch.object(banner_burst, "screen_showing", screen_showing):
            path, _message = self._run(target, {})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertEqual(_FakeSource.OPENED, [GAME_MONITOR])
        self.assertEqual(set(shown), {self.game.monitor})
        grabs = self._log_grabs()
        self.assertTrue(grabs)
        self.assertTrue(all("Qt Fake qt 400x200" in line for line in grabs))
        self.assertEqual(set(self.areas), {(self.game.hwnd, (80, 0, 320, 90))})

    def test_a_qt_grab_is_refused_when_what_lay_over_the_game_changed(self):
        """The Qt grab carries what lay over the game when it was taken (on
        the UI thread); the thread asks again after the read. A window that
        was there at the first grab and is gone at its read: no match."""
        import threading

        from PySide6.QtGui import QColor, QPixmap

        import game_window as gw
        from gui import banner_burst

        class Screen:
            def name(self):
                return "Fake"

            def grabWindow(self, _window):
                pixmap = QPixmap(400, 200)
                pixmap.fill(QColor(0, 0, 0))
                return pixmap

        ui_thread = threading.get_ident()
        covered = gw.Stack(self.game.client, (gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 200)),))
        ui_looks = []

        def over(hwnd, area):
            if threading.get_ident() == ui_thread:
                ui_looks.append(1)
                if len(ui_looks) <= 2:
                    return covered  # as the fallback starts and before the first Qt grab
            return gw.Stack(self.game.client, ())

        self.over = over
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        with patch.object(banner_burst, "_Source", _DeadSource), \
                patch.object(banner_burst, "screen_showing", lambda monitor: Screen()):
            path, _message = self._run(target, {})
        self.assertEqual(path, self.folder / target.file_name)  # the later grabs, nothing over the game, verify
        grabs = self._log_grabs()
        # the first: the window gone at its read. The tick after may come before the thread has
        # noted that, and is then refused as too soon after the change; one of the next verifies
        self.assertTrue(grabs[0].endswith("(the score was read while the windows over the game were changing)"))
        self.assertTrue(any(line.endswith("matched the score, kept") for line in grabs[1:]))

    def test_a_qt_grab_taken_too_soon_after_a_change_is_handed_over_as_not_steady(self):
        """The UI thread cannot wait as the burst's thread does: its grab
        goes to the thread marked steady only when what lies over the game
        has been the same for SETTLE_S, and the thread refuses the others."""
        from types import SimpleNamespace

        from PySide6.QtGui import QColor, QPixmap

        import game_window as gw
        from gui import banner_burst

        class Screen:
            def name(self):
                return "Fake"

            def grabWindow(self, _window):
                pixmap = QPixmap(400, 200)
                pixmap.fill(QColor(0, 0, 0))
                return pixmap

        handed = []
        worker = SimpleNamespace(game=self.game, through_qt=True, steady=banner_burst._Steady(),
                                 submit_grab=handed.append, note=lambda text: None)
        burst = banner_burst.BannerBurst(_maelstrom(ended_epoch=time.time() - 1), self.folder)
        burst._worker = worker
        covered = gw.Stack(self.game.client, (gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 200)),))
        try:
            with patch.object(banner_burst, "screen_showing", lambda monitor: Screen()), \
                    patch.object(banner_burst, "SETTLE_S", 30.0):
                # listed like this a minute ago, by the thread
                worker.steady.note(banner_burst.listed(self.game, self.over(0, None)), time.monotonic() - 60)
                burst._qt_tick()
                self.over = lambda hwnd, area: covered  # a window arrives
                burst._qt_tick()
                burst._qt_tick()  # still there a tick later, and still less than SETTLE_S after it came
                self.assertEqual([grab.steady for grab in handed], [True, False, False])
                self.assertEqual([grab.before for grab in handed][1:], [covered, covered])
                worker.game = None  # the thread's look found no game: no grab, and the time starts again when it does
                burst._qt_tick()
                self.assertEqual(len(handed), 3)
        finally:
            burst._worker = None
            burst._timer.stop()
            burst.deleteLater()

    def test_qt_showing_no_screen_for_the_games_monitor_is_said(self):
        from gui import banner_burst
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 100)
        # The burst must outlast the Qt fallback's first tick, SETTLE_S
        # (0.5 s) after it starts: a 0.05 s burst ended first on a slow
        # macOS runner, with 0 grabs and nothing said
        with patch.object(banner_burst, "_Source", _DeadSource), \
                patch.object(banner_burst, "screen_showing", lambda monitor: None), \
                patch.object(bc, "BURST_MIN_SECONDS", banner_burst.SETTLE_S + 1.5):
            path, message = self._run(target, {})
        self.assertIsNone(path)
        self.assertIn("grabbing through Qt; Qt shows no screen where the game's monitor is", message)
        self.assertEqual(message.count("Qt shows no screen"), 1)  # said once, however many grabs
        self.assertEqual(self._log_grabs(), [])

    # ---- the window during the burst (the review of the fix) ----

    def test_a_window_that_left_between_the_grab_and_the_read_does_not_verify(self):
        """Another window covered the banner's place when the monitor was
        grabbed and was gone when the read came back: the top window then
        asked about is the game's, but the picture shows the other window.
        The grab is refused; the next, with nothing over the game before
        or after, verifies."""
        import game_window as gw
        covered = gw.Stack(self.game.client, (gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 200)),))
        now = [covered]
        self.over = lambda hwnd, area: now[0]
        # it leaves as the first picture is taken: what lay over the game has to be asked before that
        _FakeSource.ON_GRAB = lambda: now.__setitem__(0, gw.Stack(self.game.client, ()))
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {})
        self.assertEqual(path, self.folder / target.file_name)
        grabs = self._log_grabs()
        self.assertEqual(len(grabs), 2 + bc.FOLLOW_UP_GRABS)
        self.assertTrue(grabs[0].endswith("no match (the score was read while the windows over the game were"
                                          " changing)"))
        self.assertTrue(all("matched the score" in line for line in grabs[1:]))
        # and none of that grab's text is in the log (issue #268): it may show the other window
        self.assertIn("2 lines, 1 with digits (1 read while the windows were changing, not kept);", grabs[0])
        text = self.log.read_text(encoding="utf-8")
        self.assertEqual(text.count(WHOLE[1].text), 1 + bc.FOLLOW_UP_GRABS)

    def test_a_window_that_arrived_between_the_grab_and_the_read_does_not_verify(self):
        import game_window as gw
        covered = gw.Stack(self.game.client, (gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 200)),))
        clear = gw.Stack(self.game.client, ())
        answers = [clear, clear, covered]  # a moment before the first grab, just before it, after its read
        self.over = lambda hwnd, area: answers.pop(0) if answers else gw.Stack(self.game.client, ())
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {})
        self.assertEqual(path, self.folder / target.file_name)
        grabs = self._log_grabs()
        self.assertIn("while the windows over the game were changing", grabs[0])
        # it is gone again at the next round: SETTLE_S is waited out there, and the grab counts
        self.assertTrue(all("matched the score" in line for line in grabs[1:]))

    def test_a_window_that_left_just_before_the_grab_does_not_verify(self):
        """The window was over the game when the burst first listed it and
        gone from the list taken after SETTLE_S, just before the grab: what
        lies over the game has not been the same for that long, the picture
        can still show the window (a screen refresh behind, or Windows
        still drawing it out). The grab is refused and none of its text
        kept; the next verifies."""
        import game_window as gw
        covered = gw.Stack(self.game.client, (gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 200)),))
        answers = [covered]  # the burst's first list alone
        self.over = lambda hwnd, area: answers.pop(0) if answers else gw.Stack(self.game.client, ())
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {})
        self.assertEqual(path, self.folder / target.file_name)
        grabs = self._log_grabs()
        self.assertEqual(len(grabs), 2 + bc.FOLLOW_UP_GRABS)
        self.assertIn("(1 read while the windows were changing, not kept); no match (the score was read while the"
                      " windows over the game were changing)", grabs[0])
        self.assertTrue(all("matched the score" in line for line in grabs[1:]))

    def test_a_window_that_moved_while_the_points_were_asked_about_does_not_verify(self):
        """Nothing over the game before the grab or after the read; while
        the lines' places are asked about a window arrives. The answers may
        be about either arrangement: the grab is refused and none of its
        text kept."""
        import game_window as gw
        clear = gw.Stack(self.game.client, ())
        covered = gw.Stack(self.game.client, (gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 200)),))
        answers = [clear, clear, clear, covered]  # a moment before, before, after the read, after the questions
        self.over = lambda hwnd, area: answers.pop(0) if answers else clear
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {})
        self.assertEqual(path, self.folder / target.file_name)
        grabs = self._log_grabs()
        self.assertIn("(1 read while the windows were changing, not kept); no match (the score was read while the"
                      " windows over the game were changing)", grabs[0])
        self.assertTrue(self.asked)  # the points were asked about, and their answers not used
        self.assertTrue(all("matched the score" in line for line in grabs[1:]))
        self.assertEqual(self.log.read_text(encoding="utf-8").count(WHOLE[1].text), 1 + bc.FOLLOW_UP_GRABS)

    def test_a_grab_waits_until_the_windows_have_lain_still_for_a_while(self):
        """A burst's first grab comes SETTLE_S after its first list, and so
        does the grab of a round in which a window was found gone: Windows
        goes on drawing a change after the lists show it. A round with
        nothing changed takes its grab at once."""
        from gui import banner_burst
        rounds, events = [], []

        def find():
            rounds.append(1)
            return self.game

        self.find = find
        self._cover_the_right_end(when=lambda: len(rounds) == 1)
        inner = self.over

        def over(hwnd, area):
            events.append(("list", len(rounds), time.monotonic()))
            return inner(hwnd, area)

        self.over = over
        _FakeSource.ON_GRAB = lambda: events.append(("grab", len(rounds), time.monotonic()))
        target = _maelstrom(ended_epoch=time.time() - 1)
        with patch.object(banner_burst, "SETTLE_S", 0.15):
            self._run(target, {0: COVERED, 1: WHOLE, 2: WHOLE})
        lists_before, waited = {}, {}
        for number in (1, 2, 3):
            grabbed = next(at for what, n, at in events if what == "grab" and n == number)
            before = [at for what, n, at in events if what == "list" and n == number and at <= grabbed]
            lists_before[number], waited[number] = len(before), grabbed - before[0]
        self.assertEqual(lists_before, {1: 2, 2: 2, 3: 1})
        self.assertGreaterEqual(waited[1], 0.14)
        self.assertGreaterEqual(waited[2], 0.14)
        grabs = self._log_grabs()
        self.assertTrue(grabs[0].endswith("matched the score, part of the banner under another window"))
        self.assertTrue(grabs[1].endswith("matched the score"))  # waited for, so it counts
        self.assertTrue(grabs[2].endswith("matched the score, kept"))

    def test_a_game_found_again_is_given_time_before_its_grab(self):
        """The game's window is not found for one round (minimised) and is
        back the next: Windows draws it growing over whatever lay behind,
        so that round's grab waits SETTLE_S as a burst's first does. The
        round after takes its grab at once."""
        rounds, events = [], []

        def find():
            rounds.append(1)
            return None if len(rounds) == 2 else self.game

        self.find = find
        inner = self.over

        def over(hwnd, area):
            events.append(("list", len(rounds)))
            return inner(hwnd, area)

        self.over = over
        _FakeSource.ON_GRAB = lambda: events.append(("grab", len(rounds)))
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {2: WHOLE, 3: WHOLE, 4: WHOLE})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertNotIn(("grab", 2), events)
        self.assertEqual([events[:events.index(("grab", number))].count(("list", number)) for number in (1, 3, 4)],
                         [2, 2, 1])

    def test_since_when_the_windows_have_lain_still(self):
        from gui import banner_burst
        with patch.object(banner_burst, "SETTLE_S", 0.5):
            steady = banner_burst._Steady()
            self.assertTrue(steady.note("a", 100.0))   # the first list
            self.assertAlmostEqual(steady.remaining(100.2), 0.3)
            self.assertFalse(steady.note("a", 100.4))  # the same again: the time runs on
            self.assertEqual(steady.remaining(100.5), 0.0)
            self.assertEqual(steady.remaining(107.0), 0.0)
            self.assertTrue(steady.note("b", 107.0))   # a change starts it again
            self.assertAlmostEqual(steady.remaining(107.1), 0.4)
            self.assertTrue(steady.note(None, 108.0))  # no game found
            self.assertTrue(steady.note("b", 108.2))   # found again: from then
            self.assertAlmostEqual(steady.remaining(108.2), 0.5)
        # what is compared: the window, the part of the screen read of it, what lies over it
        import game_window as gw
        clear = gw.Stack(self.game.client, ())
        moved = gw.GameWindow(0xE50, 4242, "eso64.exe", GAME_MONITOR, (0, 0, 400, 200), (100, 20, 300, 120))
        other = gw.GameWindow(0xE51, 4343, "eso64.exe", GAME_MONITOR, (0, 0, 400, 200), (0, 0, 400, 200))
        covered = gw.Stack(self.game.client, (gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 200)),))
        same = banner_burst.listed(self.game, clear)
        self.assertEqual(same, banner_burst.listed(self.game, gw.Stack(self.game.client, ())))
        for game, stack in ((moved, clear), (other, clear), (self.game, covered), (self.game, None)):
            self.assertNotEqual(same, banner_burst.listed(game, stack))

    def test_a_game_window_not_where_it_was_found_does_not_verify(self):
        """The game's window lies elsewhere at the grab than where the look
        found it (dragged in between), and stays there: the part cut is not
        the window's, so nothing verifies however the top window answers."""
        import game_window as gw
        self.over = lambda hwnd, area: gw.Stack((10, 10, 410, 210), ())
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 100)
        with patch.object(bc, "BURST_MIN_SECONDS", 0.05):
            path, message = self._run(target, {})
        self.assertIsNone(path)
        self.assertRegex(message, r"read while the windows over the game were changing in \d+ grabs?[;)]")
        self.assertNotIn("in another window", message)  # not said of a grab that may have been the game's
        self.assertTrue(all("while the windows over the game were changing" in line for line in self._log_grabs()))
        self.assertEqual(self.asked, [])  # the top window is not even asked for

    def test_a_game_window_gone_at_the_read_does_not_verify(self):
        self.over = lambda hwnd, area: None  # closed or minimised: nothing can be said
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 100)
        with patch.object(bc, "BURST_MIN_SECONDS", 0.05):
            path, _message = self._run(target, {})
        self.assertIsNone(path)
        self.assertTrue(all("while the windows over the game were changing" in line for line in self._log_grabs()))

    def test_a_window_that_stays_over_the_game_is_left_to_the_top_window_question(self):
        """The app's window lies over the lower part of what is read and
        does not move: the grabs are steady, so each line is judged by the
        window on top at its place, the strip refused and the banner kept."""
        import game_window as gw
        resting = gw.WindowAbove(self.own.hwnd, self.own.pid, (0, STRIP_FROM_Y, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (resting,))
        self.at = lambda x, y: self.own if y >= STRIP_FROM_Y else gw.TopWindow(self.game.hwnd, self.game.pid)
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {0: STRIP, 1: STRIP + WHOLE})
        self.assertEqual(path, self.folder / target.file_name)
        grabs = self._log_grabs()
        self.assertTrue(grabs[0].endswith("(the score was read in ESO Log Tail's own window)"))
        self.assertTrue(grabs[1].endswith("matched the score, kept"))

    def test_a_game_window_that_moves_is_read_where_it_is_each_second(self):
        """Borderless for two rounds, then a 200x100 window at (100, 20):
        the part read, the top-window question and the log's line follow."""
        import game_window as gw
        moved = gw.GameWindow(0xE50, 4242, "eso64.exe", GAME_MONITOR, (0, 0, 400, 200), (100, 20, 300, 120))
        looks = []

        def find():
            looks.append(1)
            if len(looks) > 2:
                self.game = moved
            return self.game

        self.find = find
        banner = [OcrLine("COMPLETED: MAELSTROM ARENA (VETERAN)", 20, 5, 80, 8),
                  OcrLine("Final Score 557196 Total Time 44:10 Vitality Bonus 11000", 10, 20, 100, 8)]
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {n: banner for n in range(2, 9)})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertEqual(_FakeSession.SIZES[:2], [(240, 90), (240, 90)])
        self.assertEqual(set(_FakeSession.SIZES[2:]), {(120, 45)})
        # the part's corner is (140, 20) on the desktop; the stats line's middle (60, 24) in it,
        # and the title's middle
        self.assertEqual(set(self.asked), {(200, 44), (200, 29)})
        self.assertEqual(self.preferred[0], 0)
        self.assertEqual(set(self.preferred[1:]), {0xE50})
        self.assertEqual(_FakeSource.OPENED, [GAME_MONITOR])  # the same monitor: its reader is kept
        self.assertIn("client 200x100 at (100,20)", self.log.read_text(encoding="utf-8"))
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (108, 37))  # about the moved window's middle

    def test_with_two_clients_the_one_first_taken_is_asked_for_all_burst_long(self):
        """The client first taken is off screen for two looks and the other
        is found meanwhile: the first is still the one asked for, so the
        burst is back on it when it returns."""
        import game_window as gw
        first = self.game
        other = gw.GameWindow(0xE51, 4343, "eso64.exe", GAME_MONITOR, (0, 0, 400, 200), (0, 0, 400, 200))
        looks = []

        def find():
            looks.append(1)
            self.game = other if len(looks) in (2, 3) else first
            return self.game

        self.find = find
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {5: WHOLE, 6: WHOLE, 7: WHOLE})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertEqual(self.preferred[0], 0)
        self.assertEqual(set(self.preferred[1:]), {first.hwnd})  # never the other client's
        self.assertEqual({hwnd for hwnd, _area in self.areas[-2:]}, {first.hwnd})

    def test_a_monitor_that_does_not_duplicate_is_named_once(self):
        """A game that comes back to a monitor that cannot be duplicated
        gets a new reader each time; the reason is said once."""
        import desktop_duplication as dd

        def refuse(_info):
            raise dd.DuplicationError("DuplicateOutput failed")

        notes = []
        info = dd.OutputInfo(0, 1, GAME_MONITOR, 0, 0, 400, 200)
        with patch.object(dd, "DesktopDuplicator", refuse):
            readers = [self.real_source(info, notes) for _ in range(3)]
        self.assertTrue(all(reader.dead for reader in readers))
        self.assertEqual(notes, [f"{GAME_MONITOR}: DuplicateOutput failed"])

    def test_a_game_moved_to_another_monitor_is_read_there(self):
        """On one monitor for two rounds, then on the other: the first
        monitor's reader is closed, the other's opened, and the banner read
        there is kept."""
        import game_window as gw
        moved = gw.GameWindow(0xE50, 4242, "eso64.exe", APP_MONITOR, (-400, 0, 0, 200), (-400, 0, 0, 200))
        looks = []

        def find():
            looks.append(1)
            if len(looks) > 2:
                self.game = moved
            return self.game

        self.find = find
        _FakeSession.APP_STRIP = WHOLE  # what the other monitor's picture reads: the banner, once the game is there
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, _message = self._run(target, {})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertEqual(_FakeSource.OPENED, [GAME_MONITOR, APP_MONITOR])
        self.assertEqual(_FakeSource.CLOSED, [GAME_MONITOR, APP_MONITOR])
        grabs = self._log_grabs()
        self.assertEqual(len(grabs), 3 + bc.FOLLOW_UP_GRABS)
        self.assertTrue(all(GAME_MONITOR in line and line.endswith("no match") for line in grabs[:2]))
        self.assertTrue(all(APP_MONITOR in line and "matched the score" in line for line in grabs[2:]))
        # the stats line's middle and the title's, in the region at (-320, 0)
        self.assertEqual(set(self.asked), {(-320 + 30 + 75, 45), (-320 + 50 + 70, 26)})
        self.assertIn(rf"Game window: eso64.exe on {APP_MONITOR}", self.log.read_text(encoding="utf-8"))
        from PySide6.QtGui import QImage
        self.assertEqual(QImage(str(path)).pixel(0, 0), APP_MONITOR_FILL)  # that monitor's picture

    # ---- a banner partly under another window (issue #266) ----

    def _cover_the_right_end(self, when=lambda: True):
        """Another program's window over the screen from x 250 on (x 170 of
        the region), while *when* says so."""
        import game_window as gw
        theirs = gw.TopWindow(0xB0B, 99999)
        cover = gw.WindowAbove(0xB0B, 99999, (COVER_FROM_X, 0, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover,) if when() else ())
        self.at = lambda x, y: (theirs if when() and x >= COVER_FROM_X
                                else gw.TopWindow(self.game.hwnd, self.game.pid))

    def test_a_banner_partly_under_another_window_is_kept_cut_clear_of_it(self):
        """The picture is the band of the game's own lines (the window's
        line beside the title does not widen it), cut where the window
        begins; the status bar and banner.log say so."""
        self._cover_the_right_end()
        _FakeSession.EVERY_ROUND = COVERED
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(path, self.folder / target.file_name)
        self.assertEqual(message, f"Score banner saved: {target.file_name} (cut: another window covered part of it)")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        # the game's lines span x 30..170: padded 5 a side about the centre (120), 25..215, which is
        # 105..295 on the screen and is cut at 250; y 20..50 padded 12
        self.assertEqual((saved.width(), saved.height()), (145, 54))
        grabs = self._log_grabs()
        self.assertEqual(len(grabs), 1 + bc.FOLLOW_UP_GRABS)
        self.assertTrue(all("3 lines, 2 with digits (1 in other windows, not kept); matched the score" in line
                            for line in grabs))
        self.assertTrue(all(line.endswith("matched the score, part of the banner under another window")
                            for line in grabs[:-1]))
        self.assertTrue(grabs[-1].endswith("matched the score, kept, cut to the part no other window covered"))
        # the part the window and the band share was asked about: its middle, where the window is on top
        self.assertIn(bc.probe_points((COVER_FROM_X, 8, 295, 62))[0], self.asked)

    def test_the_parts_of_a_band_under_other_windows(self):
        import game_window as gw
        from gui.banner_burst import covered_parts
        band = (100, 10, 300, 60)
        stack = gw.Stack(self.game.client, (gw.WindowAbove(1, 11, (250, 0, 400, 200)),    # over its right end
                                            gw.WindowAbove(2, 12, (300, 0, 400, 200)),    # beside it
                                            gw.WindowAbove(3, 13, (0, 60, 400, 200)),     # below it
                                            gw.WindowAbove(4, 14, (0, 0, 120, 30))))      # over its top left corner
        self.at = lambda x, y: gw.TopWindow(0xB0B, 99999)  # never the game's
        self.assertEqual(covered_parts(stack, band, self.game), [(250, 10, 300, 60), (100, 10, 120, 30)])
        self.assertEqual(covered_parts(None, band, self.game), [])
        self.at = lambda x, y: gw.TopWindow(self.game.hwnd, self.game.pid)  # see-through, all of them
        self.assertEqual(covered_parts(stack, band, self.game), [])

    def test_a_grab_with_nothing_over_the_banner_is_kept_before_a_cut_one(self):
        """The window is over the banner's right end in the first round
        and gone from the second on: a whole banner is kept, not the cut
        one."""
        rounds = []

        def find():
            rounds.append(1)
            return self.game

        self.find = find
        self._cover_the_right_end(when=lambda: len(rounds) == 1)
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {0: COVERED, 1: WHOLE, 2: WHOLE})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 54))
        grabs = self._log_grabs()
        self.assertTrue(grabs[0].endswith("matched the score, part of the banner under another window"))
        self.assertTrue(grabs[1].endswith("matched the score"))
        self.assertTrue(grabs[2].endswith("matched the score, kept"))

    def test_a_whole_first_grab_stays_kept_when_the_later_ones_are_cut(self):
        """Nothing over the banner in the first round; from the second on a
        window is on top at a corner of the band and takes its right end,
        every line still read whole. The later grabs are as complete as the
        first, and the first stays kept."""
        import game_window as gw
        rounds = []

        def find():
            rounds.append(1)
            return self.game

        def at(x, y):
            if len(rounds) > 1 and x >= COVER_FROM_X and y < 12:
                return gw.TopWindow(0xB0B, 99999)
            return gw.TopWindow(self.game.hwnd, self.game.pid)

        self.find = find
        self.at = at
        cover = gw.WindowAbove(0xB0B, 99999, (COVER_FROM_X, 0, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover,) if len(rounds) > 1 else ())
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        grabs = self._log_grabs()
        self.assertTrue(grabs[0].endswith("matched the score, kept"))
        self.assertTrue(all(line.endswith("matched the score, part of the banner under another window")
                            for line in grabs[1:]))
        from PySide6.QtGui import QImage
        self.assertEqual(QImage(str(path)).width(), 192)

    def test_a_see_through_window_over_the_banner_cuts_nothing(self):
        """An overlay whose rectangle covers the screen but which the top
        window question looks through (the game answers at every point):
        the banner is whole."""
        import game_window as gw
        overlay = gw.WindowAbove(0x0E1, 777, (0, 0, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (overlay,))
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 54))
        self.assertTrue(self._log_grabs()[-1].endswith("matched the score, kept"))
        # the band, (104, 8) to (296, 62) on the screen, was asked about all the same
        for point in bc.probe_points((104, 8, 296, 62)):
            self.assertIn(point, self.asked)

    def test_a_window_on_top_at_one_corner_of_its_part_still_cuts(self):
        """A window whose rectangle meets the band and which is on top only
        near the band's top right corner (the rest of it see-through): every
        line is read in the game's window, the middle of the shared part is
        the game's, and the part is cut off all the same."""
        import game_window as gw
        theirs = gw.TopWindow(0xB0B, 99999)
        cover = gw.WindowAbove(0xB0B, 99999, (COVER_FROM_X, 0, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover,))
        self.at = lambda x, y: (theirs if x >= COVER_FROM_X and y < 12
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertIn("(cut: another window covered part of it)", message)
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (146, 54))  # the band, 104..296 on the screen, cut at 250

    def test_a_window_with_no_text_over_the_title_is_a_cut_banner_too(self):
        """The same window showing a picture or an empty toolbar: nothing is
        read in the title's place, and the windows are asked about there."""
        import game_window as gw
        cover = gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 36))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover,))
        self.at = lambda x, y: (gw.TopWindow(0xB0B, 99999) if y < 36
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        _FakeSession.EVERY_ROUND = [WHOLE[1]]
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name} (cut: another window covered part of it)")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 18))
        # the place the title would have, (104, 10) to (296, 36) on the screen, was asked about
        self.assertIn(bc.probe_points((104, 10, 296, 36))[0], self.asked)

    def test_another_windows_line_does_not_make_a_group_frame_the_title(self):
        """A window over the title whose own text lies across the centre
        line and reaches further than the banner, and a group frame's line
        in the game's window beside it (issue #289). By the reach of every
        line read the frame's line would be the banner's title; by the
        game's own lines it is not, so the title's place is asked about and
        the banner counts as cut."""
        import game_window as gw
        cover = gw.WindowAbove(0xB0B, 99999, (100, 0, 400, 36))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover,))
        self.at = lambda x, y: (gw.TopWindow(0xB0B, 99999) if x >= 100 and y < 36
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        # in the region (the screen's x less 80): the window's line 30..230, 110 from the centre
        # line (120); the frame's 12..18, 108 from it; the stats line's own reach is 90
        _FakeSession.EVERY_ROUND = [OcrLine("A long line of the other window's own", 30, 20, 200, 10),
                                    OcrLine("24k", 12, 22, 6, 8), WHOLE[1]]
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name} (cut: another window covered part of it)")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 18))

    def test_another_windows_line_does_not_bring_a_panels_line_into_the_row(self):
        """The same window over the title in all three rounds; the row reads
        as far as "Vitality Bonus" in the first and to "Total Time" in the
        next two, and an addon's panel has a line on the row further right
        (issue #289). By the reach of the other window's line the panel's
        would be the row's; by the game's own lines it is not, so the
        first grab is the more complete and stays kept."""
        import game_window as gw
        cover = gw.WindowAbove(0xB0B, 99999, (100, 0, 400, 36))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover,))
        self.at = lambda x, y: (gw.TopWindow(0xB0B, 99999) if x >= 100 and y < 36
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        other, panel = OcrLine("A long line of the other window's own", 30, 20, 200, 10), BESIDE[2]
        longer = [other, OcrLine("Final Score 557196 Total Time 44:10 Vitality Bonus", 30, 40, 140, 10), panel]
        shorter = [other, OcrLine("Final Score 557196 Total Time", 30, 40, 70, 10), panel]
        target = _maelstrom(ended_epoch=time.time() - 1)
        _path, message = self._run(target, {0: longer, 1: shorter, 2: shorter})
        self.assertTrue(message.startswith(f"Score banner saved: {target.file_name}"))
        grabs = self._log_grabs()
        self.assertIn(", kept", grabs[0])
        self.assertNotIn(", kept", grabs[2])

    def test_a_title_not_read_with_nothing_over_its_place_is_no_cut(self):
        """The recognition misses the title, or the banner is drawing out;
        a window stands to the side of the band with a line of its own in
        the title's row. Nothing lies over the banner: no cut is said."""
        import game_window as gw
        beside = gw.WindowAbove(0xB0B, 99999, (300, 0, 400, 36))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (beside,))
        self.at = lambda x, y: (gw.TopWindow(0xB0B, 99999) if x >= 300 and y < 36
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        _FakeSession.EVERY_ROUND = [OcrLine("Tab 3", 224, 22, 14, 10), WHOLE[1]]
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 18))

    def test_a_grab_with_its_title_is_kept_before_a_later_one_without(self):
        """The whole banner in the first round; in the next two the title is
        not read and nothing lies over it. The stats rows are as complete,
        and the first stays kept."""
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {0: WHOLE, 1: [WHOLE[1]], 2: [WHOLE[1]]})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        self.assertTrue(self._log_grabs()[0].endswith("matched the score, kept"))
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 54))

    def test_the_games_own_text_beside_the_banner_does_not_widen_the_picture(self):
        """Group frames and an addon's panel level with the banner, in the
        game's own window (issue #289): the picture is the banner's band, as
        with nothing beside it, not the whole width that was read (240)."""
        _FakeSession.EVERY_ROUND = [*BESIDE, *WHOLE]
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 54))

    def test_text_beside_the_title_is_no_title(self):
        """The whole banner in the first round; in the next two the title is
        not read, and the group frame's and the panel's lines still lie in
        its row (issue #289). They do not stand in for the title: the first
        grab stays kept."""
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {0: [*BESIDE, *WHOLE], 1: [*BESIDE, WHOLE[1]], 2: [*BESIDE, WHOLE[1]]})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        self.assertTrue(self._log_grabs()[0].endswith("matched the score, kept"))
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 54))

    def test_a_panels_line_on_the_stats_row_does_not_make_a_shorter_banner_the_more_complete(self):
        """The first round reads the row as far as "Vitality Bonus"; in the
        next two the banner is drawing out and the row ends at "Total Time".
        An addon's panel has a line on the same row, further right than any
        of the banner (issue #289). How far the row reaches is the banner's
        own lines', so the first grab stays kept."""
        panel = BESIDE[2]
        longer = [WHOLE[0], OcrLine("Final Score 557196 Total Time 44:10 Vitality Bonus", 30, 40, 140, 10), panel]
        shorter = [WHOLE[0], OcrLine("Final Score 557196 Total Time", 30, 40, 70, 10), panel]
        target = _maelstrom(ended_epoch=time.time() - 1)
        _path, message = self._run(target, {0: longer, 1: shorter, 2: shorter})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        self.assertTrue(self._log_grabs()[0].endswith("matched the score, kept"))

    def test_a_window_see_through_at_the_score_and_solid_elsewhere_is_said(self):
        """A window over the whole band that shows the game at the stats
        line's middle and is solid near a corner of the band: the part it
        covers holds the verified point and cannot be cut out. The picture
        is kept whole and said to have a window over it; a grab with
        nothing over it would be kept before it."""
        import game_window as gw
        over_all = gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (over_all,))
        self.at = lambda x, y: (gw.TopWindow(0xB0B, 99999) if x >= 290 and y < 12
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name}"
                                  " (another window over part of it could not be cut out)")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 54))
        grabs = self._log_grabs()
        self.assertTrue(grabs[-1].endswith("kept, another window over part of the banner could not be cut out"))
        self.assertTrue(grabs[0].endswith("matched the score, part of the banner under another window"))
        self.assertEqual(self.log.read_text(encoding="utf-8").count(f"    {WHOLE[1].text}\n"), len(grabs))

    def test_a_window_left_in_is_said_before_a_cut_elsewhere(self):
        """Two windows: one solid over the banner's right end, cut off; one
        over the whole band that shows the game at the score and is solid
        near the band's top left corner, which cannot be cut out. The
        picture is cut at the first and said to have a window left in it."""
        import game_window as gw
        theirs = gw.TopWindow(0xB0B, 99999)
        over_all = gw.WindowAbove(0xB0C, 99998, (0, 0, 400, 200))
        cover = gw.WindowAbove(0xB0B, 99999, (COVER_FROM_X, 0, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover, over_all))
        self.at = lambda x, y: (theirs if x >= COVER_FROM_X or (x < 110 and y < 12)
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name}"
                                  " (another window over part of it could not be cut out)")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (146, 54))  # the band, 104..296 on the screen, cut at 250
        self.assertTrue(self._log_grabs()[-1].endswith(
            "kept, another window over part of the banner could not be cut out"))

    def test_which_of_two_verified_grabs_is_kept(self):
        """A window left in the picture last of all; then a banner that lost
        nothing, or padding alone, before one that lost more; then the
        title; then the more complete; and of two as complete, the uncut
        one, two alike going to the later grab."""
        from gui.banner_burst import _better, _Candidate, _Judged

        def grab(cover="", lost=False, titled=True, rank=(True, 180, 10)):
            judged = _Judged((1, "score"), "", bc.IN_GAME, [], rank=rank, cover=cover, lost=lost, titled=titled)
            return _Candidate("p", judged, 0)

        poor = {"titled": False, "rank": (False, 60, 10)}
        whole, trimmed = grab(), grab(bc.COVER_CUT)  # trimmed: cut in the band's padding alone
        cut, left = grab(bc.COVER_CUT, lost=True), grab(bc.COVER_LEFT)
        for better, worse in ((whole, cut), (trimmed, cut), (cut, left), (whole, left),
                              (grab(bc.COVER_CUT, lost=True, **poor), left),  # whatever the rest
                              (grab(**poor), cut),
                              # a cut by itself does not decide: the title comes first
                              (grab(bc.COVER_CUT, rank=(False, 60, 10)), grab(titled=False)),
                              # nor before the more complete: a trimmed whole banner, an uncut one without its bonus
                              (trimmed, grab(rank=(False, 180, 10))),
                              (whole, trimmed)):  # as complete as each other: the uncut one
            self.assertTrue(_better(better, worse))
            self.assertFalse(_better(worse, better))
        self.assertTrue(_better(grab(), grab()))
        self.assertTrue(_better(grab(bc.COVER_CUT), grab(bc.COVER_CUT)))
        self.assertFalse(_better(grab(rank=(True, 60, 10)), grab()))  # its row ends clearly further left

    def test_a_whole_banner_trimmed_by_a_window_below_is_kept_before_its_stats_row_alone(self):
        """A window rests with its top edge just under the stats row (the
        app's own, as players keep it): it takes padding from the band of a
        whole banner and does not reach the smaller band of a grab whose
        title was not read. The whole banner stays kept, trimmed; the later
        grabs, uncut, hold the stats row alone."""
        import game_window as gw
        resting = gw.WindowAbove(self.own.hwnd, self.own.pid, (0, 55, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (resting,))
        self.at = lambda x, y: self.own if y >= 55 else gw.TopWindow(self.game.hwnd, self.game.pid)
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {0: WHOLE, 1: [WHOLE[1]], 2: [WHOLE[1]]})
        self.assertEqual(message, f"Score banner saved: {target.file_name} (cut: another window covered part of it)")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 47))  # the band, y 8..62, cut at the window's top
        grabs = self._log_grabs()
        self.assertTrue(grabs[0].endswith("matched the score, kept, cut to the part no other window covered"))
        self.assertTrue(all(line.endswith("matched the score") for line in grabs[1:]))

    def test_a_whole_banner_trimmed_at_its_side_is_kept_before_a_half_drawn_one(self):
        """A window beside the banner takes two pixels of the whole
        banner's padding; the banner then draws out, and the half-drawn
        one's narrower band is not reached. The whole one stays kept."""
        import game_window as gw
        beside = gw.WindowAbove(0xB0B, 99999, (294, 0, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (beside,))
        self.at = lambda x, y: (gw.TopWindow(0xB0B, 99999) if x >= 294
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        drawing_out = [OcrLine("COMPLETED: MAELSTR", 50, 20, 60, 12),
                       OcrLine("Final Score 557196 Total Time", 30, 40, 70, 10)]
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {0: WHOLE, 1: drawing_out, 2: drawing_out})
        self.assertEqual(message, f"Score banner saved: {target.file_name} (cut: another window covered part of it)")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (190, 54))  # the band, 104..296 on the screen, cut at 294
        grabs = self._log_grabs()
        self.assertTrue(grabs[0].endswith("matched the score, kept, cut to the part no other window covered"))
        self.assertTrue(all(line.endswith("matched the score") for line in grabs[1:]))  # nothing over those

    def test_a_whole_banner_is_kept_before_one_a_window_took_part_of_though_that_reads_more(self):
        """The first grab is whole, with the vitality bonus not read; then a
        window lies over the banner's left end, and what shows beside it
        reads the bonus too. The later grabs are the more complete by what
        was read, and the whole one stays kept."""
        import game_window as gw
        rounds = []

        def find():
            rounds.append(1)
            return self.game

        self.find = find
        cover = gw.WindowAbove(0xB0B, 99999, (0, 0, 150, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover,) if len(rounds) > 1 else ())
        self.at = lambda x, y: (gw.TopWindow(0xB0B, 99999) if len(rounds) > 1 and x < 150
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        first = [WHOLE[0], OcrLine("Final Score 557196 Total Time 44:10 Vitality Bonus", 30, 40, 150, 10)]
        beside = [OcrLine("ETED: MAELSTROM ARENA (VETERAN)", 75, 20, 115, 12),
                  OcrLine("re 557196 Total Time 44:10 Vitality Bonus 11000", 75, 40, 105, 10)]
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {0: first, 1: beside, 2: beside})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 54))
        grabs = self._log_grabs()
        self.assertTrue(grabs[0].endswith("matched the score, kept"))
        self.assertTrue(all(line.endswith("matched the score, part of the banner under another window")
                            for line in grabs[1:]))

    def test_a_window_over_the_title_and_another_in_the_padding_is_a_banner_that_lost_its_title(self):
        """No title read, a window over the title's place, and another
        window trimming the stats row's padding: the title's place is asked
        about although the band was cut already."""
        import game_window as gw
        from gui import banner_burst
        seen = []
        real = banner_burst._better
        over_title = gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 34))
        below = gw.WindowAbove(0xB0C, 99998, (0, 52, 400, 200))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (over_title, below))
        self.at = lambda x, y: (gw.TopWindow(0xB0B, 99999) if y < 34 or y >= 52
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        _FakeSession.EVERY_ROUND = [WHOLE[1]]
        target = _maelstrom(ended_epoch=time.time() - 1)
        with patch.object(banner_burst, "_better", lambda new, old: seen.append((new, old)) or real(new, old)):
            _path, message = self._run(target, {})
        self.assertIn("(cut: another window covered part of it)", message)
        self.assertTrue(seen)
        self.assertTrue(all(new.judged.lost and old.judged.lost for new, old in seen))
        # the part of the title's place under the window, (104, 10) to (296, 34) on the screen, was asked about
        self.assertIn(bc.probe_points((104, 10, 296, 34))[0], self.asked)

    def test_a_window_over_the_title_alone_is_a_cut_banner(self):
        """Another window lies over the banner's title and ends above the
        stats row: its text is read in the title's place, the band is the
        stats row's alone and no window meets it, and the picture is still
        said to be cut."""
        import game_window as gw
        theirs = gw.TopWindow(0xB0B, 99999)
        cover = gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 36))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (cover,))
        self.at = lambda x, y: theirs if y < 36 else gw.TopWindow(self.game.hwnd, self.game.pid)
        _FakeSession.EVERY_ROUND = [OcrLine("Settings 2 of 7", 60, 22, 80, 10), WHOLE[1]]
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name} (cut: another window covered part of it)")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        # the stats row, x 30..180 padded 6 a side about the centre and y 40..50 padded 4
        self.assertEqual((saved.width(), saved.height()), (192, 18))
        text = self.log.read_text(encoding="utf-8")
        self.assertIn("2 lines, 2 with digits (1 in other windows, not kept); matched the score, kept,"
                      " cut to the part no other window covered", text)
        self.assertNotIn("Settings 2 of 7", text)

    def test_a_window_above_a_banner_whose_title_was_read_is_no_cut(self):
        """The title was read in the game's window, close above the stats
        row, and another window ends just above the band: it lies where a
        title further up would have been, which is asked about only when no
        title was read. Nothing is over the banner, and no cut is said."""
        import game_window as gw
        above = gw.WindowAbove(0xB0B, 99999, (0, 0, 400, 38))
        self.over = lambda hwnd, area: gw.Stack(self.game.client, (above,))
        self.at = lambda x, y: (gw.TopWindow(0xB0B, 99999) if y < 38
                                else gw.TopWindow(self.game.hwnd, self.game.pid))
        _FakeSession.EVERY_ROUND = [OcrLine(WHOLE[0].text, 50, 48, 140, 8), OcrLine(WHOLE[1].text, 30, 60, 150, 10)]
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        # y 48..70 padded 8: the band is 40..78 of the screen, and the window ends at 38
        self.assertEqual((saved.width(), saved.height()), (192, 38))
        self.assertTrue(all(y >= 40 for _x, y in self.asked), self.asked)

    # ---- whose text banner.log keeps (issue #268) ----

    def test_a_line_without_a_digit_is_not_asked_about(self):
        """Its text is never written, so the windows are not asked whose it
        is: only the banner's own lines are, the title among them."""
        aside = OcrLine("Quest Updated", 200, 80, 60, 8)
        _FakeSession.EVERY_ROUND = [*WHOLE, aside]
        target = _maelstrom(ended_epoch=time.time() - 1)
        self._run(target, {})
        self.assertTrue(all("3 lines, 1 with digits; matched the score" in line for line in self._log_grabs()))
        # the stats line's middle and the title's, in the region at x 80
        self.assertEqual(set(self.asked), {(80 + 30 + 75, 45), (80 + 50 + 70, 26)})

    def test_the_log_keeps_the_games_lines_and_the_apps_own_and_no_other_programs(self):
        """Under the banner lie the app's own window (its result strip) and
        another program's; one line of that program's is read whole, another
        joined by the recognition to text of the game's beside it. Both are
        counted and neither is written."""
        import game_window as gw
        theirs = gw.TopWindow(0xB0B, 99999)
        resting = (gw.WindowAbove(self.own.hwnd, self.own.pid, (0, STRIP_FROM_Y, 400, 200)),
                   gw.WindowAbove(0xB0B, 99999, (80, 63, 200, STRIP_FROM_Y)),
                   gw.WindowAbove(0xB0C, 99998, (296, 63, 306, STRIP_FROM_Y)))  # a small one, 10 px wide
        self.over = lambda hwnd, area: gw.Stack(self.game.client, resting)

        def at(x, y):
            if y >= STRIP_FROM_Y:
                return self.own
            if y >= 63 and (80 <= x < 200 or 296 <= x < 306):
                return theirs
            return gw.TopWindow(self.game.hwnd, self.game.pid)

        self.at = at
        whole_line = OcrLine("Invoice 20931 due", 2, 63, 40, 6)
        joined = OcrLine("Unread 14 Total Time 9", 60, 63, 120, 6)  # its middle is the game's, its left end is not
        # the game's at its middle (290 on the screen) and at both ends, with the small window in between
        around = OcrLine("Group 4 Chat 77 new", 185, 63, 50, 6)
        _FakeSession.EVERY_ROUND = [*WHOLE, *STRIP, whole_line, joined, around]
        target = _maelstrom(ended_epoch=time.time() - 1)
        path, message = self._run(target, {})
        self.assertEqual(message, f"Score banner saved: {target.file_name}")
        text = self.log.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(bc.BANNER_LOG_HEADER))
        grabs = self._log_grabs()
        self.assertTrue(all("6 lines, 5 with digits (3 in other windows, not kept); matched the score" in line
                            for line in grabs))
        self.assertEqual(text.count(f"    {WHOLE[1].text}\n"), len(grabs))
        self.assertEqual(text.count(f"    {STRIP[0].text}\n"), len(grabs))
        self.assertNotIn("Invoice", text)
        self.assertNotIn("Unread", text)
        self.assertNotIn("Chat 77", text)
        self.assertEqual(self.asked.count((290, 66)), len(grabs))  # that line's middle was the game's
        from PySide6.QtGui import QImage
        saved = QImage(str(path))
        self.assertEqual((saved.width(), saved.height()), (192, 54))  # neither window meets the band

    def test_the_first_capture_after_the_upgrade_starts_the_log_afresh(self):
        self.log.parent.mkdir(parents=True)
        self.log.write_text("=== 2026-11-20 21:14:02.0 Sunspire vet: score 253117, time 22:31\n"
                            "    Order 4471 shipped to 12 Elm Street\n", encoding="utf-8")
        _FakeSession.EVERY_ROUND = WHOLE
        target = _maelstrom(ended_epoch=time.time() - 1)
        self._run(target, {})
        text = self.log.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(bc.BANNER_LOG_HEADER + "=== "))
        self.assertNotIn("Order 4471", text)
        self.assertEqual(text.count("=== "), 1)


class ScreenShowingTests(unittest.TestCase):
    """The Qt screen that shows a monitor, found by its rectangle."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_the_screen_holding_the_monitors_middle(self):
        from gui.banner_burst import screen_showing
        screen = self.app.primaryScreen()
        g, ratio = screen.geometry(), screen.devicePixelRatio()
        monitor = (g.x(), g.y(), g.x() + int(g.width() * ratio), g.y() + int(g.height() * ratio))
        self.assertIs(screen_showing(monitor), screen)
        far = (g.x() - 90000, g.y(), g.x() - 80000, g.y() + 100)
        self.assertIsNone(screen_showing(far))


if __name__ == "__main__":
    unittest.main()
