"""
The trial completion banner, captured from the screen after END_TRIAL (issue #167).

Design: The score banner. When a trial or a veteran arena completes, the game
shows "COMPLETED: SUNSPIRE (VETERAN)" with the final score, the time, the
vitality bonus and the revives used, for ten seconds (TRIAL_COMPLETE_LIFESPAN_MS
in the game's centerscreenannouncehandlers.lua; one handler,
EVENT_RAID_TRIAL_COMPLETE, serves trials and arenas alike). Keeping a picture
of it is the traditional record of a run. The log writes END_TRIAL at the same
moment (the engine's _handle_end_trial), so the app can take the picture
itself, on Windows: it grabs the game's monitor once a second, reads each grab
with Windows' own text recognition, and keeps a grab in which the run's score
appears, cropped to the banner, as a PNG. Two things together make the capture
*verified*: the digits of the log's finalScore must be read off the picture,
whatever the client language, and the line that holds them must lie where the
game's window is the one on top (verify_on_screen). The game's own timer text
(trial_result.duration_text) is the fallback for a score the recognition split
badly. No banner is saved when no grab verifies (the game in exclusive
fullscreen, alt-tabbed away, no recognition language installed, the banner
never shown, its score hidden or misread) or when the game has no window on
screen; the app's diagnostic line says so. Grabs that did show something of
the banner are then kept apart for the user to choose from (Chris,
2026-12-13; banner_choices has the design).

Whose window (issue #261): the score alone proved too little. ESO Log Tail
writes the run's score and time on its own result strip (trial_result.
result_text) within seconds of END_TRIAL, so a burst that read every monitor
verified the app's own window on the second monitor, at +3.1 to +8.5 s, and
kept a picture of that monitor, in three runs of 2026-11-20 and 2026-11-21;
the game's banner was first read cleanly at +21.8 and +26.9 s in the two runs
that kept it. No text rule tells the strip from the banner for good, since
both state the same facts. So the burst finds the game's window
(game_window.find_game_window), reads its monitor alone and of that only the
top-centre of the game's client area (game_region), and asks for each line
that would verify which window is on top at the line's middle
(game_window.window_at): a line in any other window, the app's own or another
program's, does not verify, and banner.log says where it was read. The answer
has to hold for the moment of the grab, which is a few tenths of a second
before the line's place is known, so what lies over the game is noted before
the grab and again after the read (game_window.stack_over) and a grab counts
only when nothing moved in between. With no game window the burst keeps
nothing and never reads another monitor instead (Chris, 2026-12-04). It looks
for the window again every second, since a minimised game can come back and
a game in a window can be moved.

When the banner comes (issue #183): it waits in the game's announcement queue
behind higher priorities (champion points, experience, objectives, quest
updates; 3.5 s each), so a trial's showed 0.5 to 4 s after END_TRIAL and
Maelstrom Arena's about 25 s after it, at the end of an arena that queues
several. The burst therefore runs until END_TRIAL's own time plus
BURST_UNTIL_S, and for at least BURST_MIN_SECONDS when the line is read late
(burst_seconds): Vateshran Hollows' line, read 1 s late, was given only 15 s
and its banner came after; Maelstrom's, read 21.5 s late, was caught as it
appeared.

Keeping a whole banner: the banner is drawn in left to right over 1,700 ms
(CenterScreenLargeTextWipe in centerscreenannounce.xml) and drawn out over
2,000 ms at the end, so the first grab that verifies can hold part of it (the
Maelstrom file of 2026-11-01 stops at "Vita"). After it, FOLLOW_UP_GRABS more
are taken of the same monitor, a second apart, and the most complete one is
kept (more_complete): the one that reads the vitality bonus's digits, then the
one whose stats row reaches furthest right, a later one on a tie.

Why text recognition rather than a fixed rectangle: the banner's position is
in the game's UI units (230 from the top, centred, in centerscreenannounce.xml),
which scale with the resolution and the UI scale setting, so the crop comes
from the boxes the recognition returns for the title and the stats row. The
banner is centred on the game's window, so the crop is made symmetric about
the window's centre line: the left edge the words give fixes the right edge
too, which keeps the vitality icon and the revives count the recognition never
reads, and the undrawn part of a banner caught mid-wipe. Only the top-centre
of the game's client area (REGION_WIDTH_FRACTION by REGION_HEIGHT_FRACTION,
centred; game_region) is read and only the banner band is kept, so the group
frames and the chat stay out of the picture and the Hide names switch needs
no change. For a borderless game the client area is the monitor; for a game
in a window it is where the window lies, cut to the monitor.

Text level with the banner (issue #289): the part read holds more of the
game's own picture than the banner. In the first three trial banners kept
from a 3840x2160 screen (2026-11-02, 2026-11-11, 2026-12-05) the group
frames lay at its left edge and an addon's panel at its right, 3 px from the
title's end, and once a line of chat ended where the stats row begins, a row
higher. Every line that ended above the stats line counted as the title, so
the band reached the frames and, mirrored, the far edge: all three pictures
are 2304 px wide, the whole part read, where the banner takes about 1,000,
and other players' names are in them. So a line counts as the banner's by
where it lies about the centre line (banner_lines). The title is centred, so
the lines in its place that cross the centre line say how far it reaches
(_across). The stats row reaches further than a short title does: 1.14 times
as far under "LUCENT CITADEL" and 1.35 times under "SUNSPIRE", the shortest
trial name. So the row's lines (_row) are the stats line, which verified,
what leads up to it from the left (_row_left), and those wholly within the
row's room of the centre line. What leads up to the score is its label,
which the recognition read apart from its number in two of the three: 9 px
before it and 4.9 to 6.3 stats-line heights long. A line is followed when it
ends within ROW_GAP heights of what was taken so far and is no longer than
ROW_PIECE heights. A line of chat one row lower than in November would end
where the row begins, but it comes from the chat's own left edge, 11.6
heights or more away. The row is followed whatever was read of the title: a
banner without its label is cut, which is worse than a picture too wide, and
a piece of a title read in parts says too little of how far the row lies.
The row's room is as far as those lines reach, a tenth more allowed
(REACH_SLACK), or ROW_OVER_TITLE times the title's reach, whichever is
further: it takes in the rest of a row that the frame of the player's target
split, and the row right of a score whose label was not read. The gaps
between the lines decide nothing there: the gap the target's frame left
inside the row (127 px) is as wide as the one before the addon's line on the
same row (144 px, the unread revives count within it). The furthest the
row's lines and the title reach is the banner's reach (_reach), and a line
in the title's place is the banner's when it lies wholly within it, a tenth
more allowed: a title read in pieces, a title still drawing in. The band is
as wide as those lines, mirrored about the centre line as before. The row is not
centred as a whole: where its label was read whole its words began 495 and
507 px left of the centre line, and they ended, the revives count included,
about 435 px right of it twice (0/36, not read, measured on the picture) and
502 px once (31/36), so the left edge mirrored and padded covers the right.
What the game draws within the banner's own width stays in the picture: the
target's frame over the stats row in all three, the panel's edge under the
revives count. What the rule does not tell apart: a line across the centre
line in the title's place counts as the title whatever it is (the target's
health did once, and widened nothing); text the recognition joins to the
stats line is trusted with it; and a short line of other text on the stats
row counts as the row's when it lies within the row's room, or a word's gap
before the row. The burst asks whose window each line around the stats line
lies in (lines_around) and applies the rule to the game's own lines, so
another window's text sets no reach. By this rule the three pictures are
1,020 to 1,088 px wide.

What each burst saw goes into banner.log beside crash.log (burst_log_text,
append_burst_log): the run, when END_TRIAL was written and read, the game's
window as found (its program, monitor and client area) or that none was, the
outcome line, and one line per grab with the monitor, frame, how many lines
were read and whether the score or the time matched, or was read in another
window. Of the recognised text only the
lines holding a digit are kept in full (the stats line, the timer); other
announcements pass through the region, so the rest is only counted (Chris,
2026-11-01), and no pictures: those a miss keeps to choose from are in a
folder of their own (banner_choices), and the log says which grabs they are.
The newest BANNER_LOG_BURSTS bursts are kept.

Whose text the log keeps (issue #268): the part read is the game's, but a
window lying over the game there is read with it, a browser or a chat program
the player went to after the run, and the user guide asks for banner.log on a
public issue. So a line's text is written only when the line was read where
the game's window is on top, or in ESO Log Tail's own window, whose result
strip is the run's own facts and whose appearance in the log is what proved
issue #261; a line with a digit read in another program's window, or in a
grab the windows changed under, is counted and not written (Chris,
2026-12-04). The recognition can join the text of one row across a window's
edge into a single line, so the line's middle is not enough: every window
above the game whose rectangle meets the line's box is asked about, as for
the picture below, and the line counts as the game's only when the game is
on top at each point asked (read_in). What a click-through overlay draws over
the game counts as the game's, here as in the picture: the question of which
window is on top looks through it. "ESO Log Tail's own" is any window of its
process, a file dialog it has open among them. A log from before that rule
may hold such text, so it is not carried over (Chris, 2026-12-04): each
block's header ends with BANNER_LOG_MARK and the file starts with
BANNER_LOG_HEADER, blocks without the mark are dropped when the app starts
(tidy_burst_log) and at each capture, and a GrabRecord cannot be made without
saying whose window each line was read in.

A banner partly under another window (issue #266): the score is asked about
at one point, the middle of the line that verified, so a window over another
part of the banner does not stop the capture, and its content used to go into
the picture with the band, names from the app's own fight list among it.
The grab is still kept, cut down to the part no other window covers (Chris,
2026-12-04: a picture is always kept, though it can be a fragment). The band
is made from the lines read in the game's window alone (banner_lines), so
another window's text neither widens nor raises it. Then each window above
the game whose rectangle meets the band (game_window.stack_over) is asked
about at five points of the part it meets (probe_points): where the game's
window is on top at all five, the window is see-through there (an overlay)
and is left alone; otherwise that part counts as covered, and the picture is
the largest rectangle of the band that holds the verified point and meets no
covered part (clear_part). A window over the title alone is not met by that
band, which then holds the stats row only; so when no title line was read in
the game's window, the windows are asked about over the place the title
would have (title_place) as well, and a banner with one there counts as cut.
A covered part that holds the verified point itself cannot be cut out (a
window see-through there and solid elsewhere): it stays in the picture, which
is said to have a window over it (COVER_LEFT, said before a cut made
elsewhere in the same picture). Of the first verified grab and its
follow-ups the one kept is chosen in this order (banner_burst._better): one
with no window left in it; one whose banner lost nothing to a window, or
only the band's padding (the band without it, crop_rect's *padded*, is
still whole), before one that lost more; one with its title before one
without; the more complete; and of two as complete, the uncut one. A cut
alone does not decide, because each grab's cover is judged over its own
band and a grab without its title has a smaller one: a window resting just
under the stats row trims every whole banner and misses a title-less one.
banner.log and the status bar say when a banner was cut or has a window left
in it. A click-through overlay is not among the windows asked
about (stack_over leaves those out, as the question of which window is on top
looks through them): what such a window draws over the banner cannot be told
from the windows and stays in the picture.

Why Windows PowerShell: Windows.Media.Ocr is a WinRT API that Windows
PowerShell 5.1 (on every Windows 10 and 11) can call, so no package is needed;
pwsh 7 cannot, lacking the WinRT projection. One process serves a whole
burst, fed file paths on its standard input, which saves the 1.3 s start per
grab. The paths must be long paths: the WinRT StorageFile refuses 8.3 short
names. The engine is the user's profile language, or the first installed
recognition language; none at all is the unverified case.

Why Desktop Duplication (desktop_duplication) rather than Qt's screen grab:
on an HDR desktop every 8-bit grab comes out washed-out, the desktop being
composed in linear scRGB. Duplication hands the FP16 desktop over as it is,
and gui.banner_burst.frame_to_image turns it into sRGB: divide by the display's SDR white level
(DisplayConfig's DISPLAYCONFIG_SDR_WHITE_LEVEL, in units of 80 nits), so the
brightness Windows shows SDR white at lands on white, then Qt's colour-space
conversion from linear to sRGB. Qt's grab (QScreen.grabWindow) is the fallback
when duplication is refused, as it is in a remote session.
"""
from __future__ import annotations

import datetime as _dt
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from trial_result import POINTS_PER_VITALITY, duration_text

__all__ = [
    "BANNER_LOG_BURSTS",
    "BANNER_LOG_HEADER",
    "BANNER_LOG_MARK",
    "BURST_INTERVAL_MS",
    "BURST_MIN_SECONDS",
    "BURST_UNTIL_S",
    "COVER_CUT",
    "COVER_LEFT",
    "FOLLOW_UP_GRABS",
    "IN_FLUX",
    "IN_GAME",
    "IN_OTHER",
    "IN_OWN",
    "LIVE_WINDOW_S",
    "BannerTarget",
    "GrabRecord",
    "OcrLine",
    "OcrSession",
    "append_burst_log",
    "banner_file_name",
    "banner_lines",
    "burst_log_text",
    "burst_seconds",
    "clear_part",
    "completeness",
    "crop_rect",
    "display_sdr_white",
    "existing_banner",
    "game_region",
    "has_digit",
    "lines_around",
    "long_path",
    "matches",
    "more_complete",
    "number_tokens",
    "ocr_available",
    "parse_ocr_output",
    "probe_points",
    "read_in",
    "reason",
    "region_rect",
    "row_indices",
    "tidy_burst_log",
    "title_lines",
    "title_place",
    "verify",
    "verify_on_screen",
]

# The burst: one grab a second (Chris, 2026-11-01) until END_TRIAL's own
# time plus BURST_UNTIL_S (Chris, 2026-11-01: an arena's banner came about
# 25 s after it and stays 10 s), and never less than BURST_MIN_SECONDS
BURST_UNTIL_S = 45
BURST_MIN_SECONDS = 15
BURST_INTERVAL_MS = 1000
# Grabs taken after the first verified one, for a banner still drawing in
FOLLOW_UP_GRABS = 2
# A result older than this when it reaches the GUI is a replayed one (the
# session replayed at attach, a split opened for review): no capture
LIVE_WINDOW_S = 90
# One further ahead of the clock than this has a damaged time (is_live)
CLOCK_AHEAD_S = 24 * 3600
# The part of the screen read: the central share of the width, the top share
# of the height. The banner sits 230 UI units from the top, centred.
REGION_WIDTH_FRACTION = 0.60
REGION_HEIGHT_FRACTION = 0.45
# Padding round the recognised band, as shares of the band's width (each
# side) and of its height (above and below)
PAD_SIDE = 0.04
PAD_VERTICAL = 0.40
# The bursts banner.log keeps
BANNER_LOG_BURSTS = 50
# A title line is taken into the band when its bottom lies within this many
# stats-line heights above the stats line
TITLE_REACH = 3.0
# How much further from the centre line than the title the stats row can
# reach (issue #289): 1.14 times as far under "LUCENT CITADEL" and 1.35 under
# "SUNSPIRE", the shortest trial name, in three banners at 3840x2160
ROW_OVER_TITLE = 1.5
# A line of the stats row left of the stats line leads up to it, and is the
# row's own, when the gap between them is within this many stats-line heights
# (issue #289: 9 px between "Final Score" and its number, 26 px between two
# stats, the line 26 to 36 px high, in the same three banners)
ROW_GAP = 1.5
# and when it is no longer than this many stats-line heights: "Final Score"
# is 4.9 to 6.3 of them long there, and a line of chat that reaches it from
# the chat's own left edge 11.6 or more
ROW_PIECE = 8.0
# A line beside the banner counts as the banner's when it lies within the
# banner's reach of the centre line, and this share more (issue #289)
REACH_SLACK = 0.10
# scRGB's reference white: an FP16 value of 1.0 on an HDR desktop
SDR_REFERENCE_NITS = 80.0


@dataclass
class OcrLine:
    """One line the recognition read: its text and its box in the image's
    pixels."""
    text: str
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h


@dataclass
class BannerTarget:
    """What the capture looks for and names the file after: the run the
    END_TRIAL line recorded."""
    name: str
    is_vet: bool
    score: int
    duration_ms: int
    ended_epoch: float
    trial_id: int = 0
    vitality: int | None = None
    vitality_max: int | None = None

    @classmethod
    def from_result(cls, result, fallback_epoch: float | None = None) -> BannerTarget | None:
        """The target for a trial_result dict, else None. The run ended at
        the END_TRIAL line's own moment, which the engine puts on the dict
        as 'ended_epoch'; *fallback_epoch* (or now) stands in when the
        log's start was unknown."""
        if not result:
            return None
        ended = result.get("ended_epoch")
        if not ended:
            ended = fallback_epoch if fallback_epoch else time.time()
        return cls(
            name=str(result.get("name") or "Trial"),
            is_vet=bool(result.get("is_vet")),
            score=int(result.get("score") or 0),
            duration_ms=int(result.get("duration_ms") or 0),
            ended_epoch=float(ended),
            trial_id=int(result.get("trial_id") or 0),
            vitality=result.get("vitality"),
            vitality_max=result.get("vitality_max"),
        )

    @classmethod
    def from_entry(cls, entry) -> BannerTarget | None:
        """The target for a fight entry carrying a trial_result, else None.
        Without the line's own moment on the result, the fight's log start
        plus its duration stands in, then the wall clock the engine stamped
        (ended_at)."""
        result = getattr(entry, "trial_result", None)
        if not result:
            return None
        start = _parse_timestamp(getattr(entry, "timestamp", ""))
        if start is not None:
            fallback = start + float(getattr(entry, "duration_s", 0.0) or 0.0)
        else:
            fallback = float(getattr(entry, "ended_at", 0.0) or 0.0)
        return cls.from_result(result, fallback_epoch=fallback)

    @property
    def key(self) -> tuple:
        """What identifies the run: the result alone, which never changes,
        where the fight's span can (a fight the game cut in two is rebuilt
        longer when it really ends)."""
        return (self.trial_id, self.score, self.duration_ms)

    @property
    def file_name(self) -> str:
        return banner_file_name(self.name, self.is_vet, self.score, self.ended_epoch)

    @property
    def time_text(self) -> str:
        return duration_text(self.duration_ms)

    @property
    def bonus_text(self) -> str | None:
        """The vitality bonus as the banner writes it ('35000'), if known."""
        if self.vitality is None:
            return None
        return str(int(self.vitality) * POINTS_PER_VITALITY)

    def is_live(self, now: float | None = None) -> bool:
        """Whether the result is fresh enough for the banner to be on screen.

        A line is read after it is written, so a moment to come means one
        of two things. The clock was put right since the log began: a PC
        that starts hours fast until Windows sets its time. Such a run is
        live, up to CLOCK_AHEAD_S ahead. Or a time in the log is damaged:
        BEGIN_LOG's with a digit too many can still be a date, centuries
        from now, and made every run of such a log fresh, however old. Such
        a run is not live, though a group playing on in that log then gets
        no banner: an old log and a new one look the same here."""
        now = time.time() if now is None else now
        return -CLOCK_AHEAD_S <= now - self.ended_epoch <= LIVE_WINDOW_S


def burst_seconds(ended_epoch: float, now: float | None = None) -> float:
    """How long a burst starting *now* runs: until END_TRIAL's own time
    *ended_epoch* plus BURST_UNTIL_S, and at least BURST_MIN_SECONDS. Never
    longer than BURST_UNTIL_S, whatever moment the line gives: it was
    written before it was read (BannerTarget.is_live)."""
    now = time.time() if now is None else now
    return max(float(BURST_MIN_SECONDS), min(ended_epoch, now) + BURST_UNTIL_S - now)


def _parse_timestamp(text: str) -> float | None:
    try:
        return _dt.datetime.strptime(str(text), "%Y-%m-%d %H:%M:%S").timestamp()  # noqa: DTZ007  local, as the engine writes it
    except (ValueError, TypeError):
        return None


_BAD_NAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def banner_file_name(name: str, is_vet: bool, score: int, ended_epoch: float) -> str:
    """'Sunspire Veteran 253117 2026-11-01 2131.png': trial, difficulty, score,
    local date and time the run ended."""
    when = _dt.datetime.fromtimestamp(ended_epoch).strftime("%Y-%m-%d %H%M")  # noqa: DTZ006  local, like the fight list
    clean = re.sub(r"\s+", " ", _BAD_NAME_CHARS.sub(" ", name)).strip() or "Trial"
    return f"{clean} {'Veteran' if is_vet else 'Normal'} {score} {when}.png"


def reason(exc: OSError) -> str:
    """Why a banner could not be written, without the path that str(exc)
    gives: the folder names the Windows user, and this is said in the status
    bar under Hide names and in banner.log, which goes on public issues.
    strerror has no path but in one case: when Python finds no temporary
    folder, it lists the ones it tried."""
    if isinstance(exc, shutil.SameFileError):
        return "it is the banner's own file"
    return without_paths(exc.strerror or str(exc))


# A path in another program's words: from its drive or share on, with the
# quote or bracket before it and what follows it, up to the two fields that
# PowerShell ends an error with. Where the path itself ends cannot be told: it
# can have spaces, PowerShell breaks its lines at the width of its window,
# inside a path too, and it writes a long one as "C:\Users\Some Bo...ame.ps1"
_PATH_ON = re.compile(r"""['"(\[]*(?:(?<![A-Za-z])[A-Za-z]\s?:\s?[\\/]|\\\s?\\).*?"""
                      r"(?=\s\+ (?:CategoryInfo|FullyQualifiedErrorId)\b|$)", re.DOTALL)


def without_paths(text: str) -> str:
    """*text*, an error in Windows' or PowerShell's own words, with "…" for
    each path in it and what follows that (issue #577). It leaves less than
    gui.name_mask.file_names_only, which keeps the file's name, since here a
    path may not be whole. Of seven ways to make PowerShell fail over a file
    in the temporary folder, all named the user before this, and none after
    it, with the error's id still there."""
    return _PATH_ON.sub("…", text)


def existing_banner(folder: Path | None, target: BannerTarget) -> Path | None:
    """The banner already saved for *target* in *folder*, if any (the history
    is rebuilt from the log at every start, so the link is found again by
    the file's name)."""
    if folder is None:
        return None
    path = Path(folder) / target.file_name
    return path if path.is_file() else None


# ---- verification and crop ----

# A thousands gap the recognition or the game puts in a number: a space,
# comma or point before a group of exactly three digits ('253 117',
# '253,117'); '1 253117' is two numbers
_DIGIT_GAP = re.compile(r"(?<=\d)[ ,.](?=\d{3}\b)")
_TIME_TOKEN = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?")


def number_tokens(text: str) -> list[str]:
    """The numbers in *text*, with the spaces, commas and points the
    recognition puts between digit groups removed ('253 117' -> '253117')."""
    return re.findall(r"\d+", _DIGIT_GAP.sub("", text))


def matches(lines: Sequence[OcrLine], target: BannerTarget) -> list[tuple[int, str]]:
    """Every line whose text is *target*'s, as (index, how), the score's
    lines before the timer's: ('score') the run's final score read as a
    number on the line, or ('time') the run's timer text on a line that also
    carries a word."""
    score = str(target.score)
    found = [(i, "score") for i, line in enumerate(lines) if score in number_tokens(line.text)]
    timer = target.time_text
    found += [(i, "time") for i, line in enumerate(lines)
              if timer in _TIME_TOKEN.findall(line.text) and re.search(r"[A-Za-z]{3,}", line.text)]
    return found


def verify(lines: Sequence[OcrLine], target: BannerTarget) -> tuple[int, str] | None:
    """The first of matches(): the line whose text is *target*'s and how,
    None when there is none. The text alone: for a grab of the screen, where
    the app's own result strip states the same score, see verify_on_screen."""
    found = matches(lines, target)
    return found[0] if found else None


# Whose window a line of a grab lies in, as verify_on_screen's *owner* answers
IN_GAME = "game"
IN_OWN = "own"
IN_OTHER = "other"
IN_FLUX = "flux"
# What became of another window over part of a verified grab's banner
COVER_CUT = "cut"    # the picture was cut clear of it
COVER_LEFT = "left"  # it could not be cut out and may be in the picture
_READ_WHERE = {
    IN_OWN: "in ESO Log Tail's own window",
    IN_OTHER: "in another program's window",
    IN_FLUX: "while the windows over the game were changing",
}


def read_in(answers: Sequence[str]) -> str:
    """Whose window a line counts as read in for banner.log (issue #268),
    from the answers at its middle and at the points asked about in every
    part of its box that a window above the game meets: the game's only
    when every one is the game's; ESO Log Tail's own when every one is the
    game's or the app's; otherwise another program's, some of the line's
    text being that window's. IN_FLUX when the grab was not steady."""
    if IN_FLUX in answers:
        return IN_FLUX
    if all(answer == IN_GAME for answer in answers):
        return IN_GAME
    return IN_OWN if all(answer in (IN_GAME, IN_OWN) for answer in answers) else IN_OTHER


def verify_on_screen(lines: Sequence[OcrLine], target: BannerTarget, owner) -> tuple[tuple[int, str] | None, str]:
    """verify() for a grab of the screen (issue #261): of the lines whose
    text is *target*'s, the first that lies in the game's window proves the
    picture is the run's banner. *owner* says whose window a line lies in:
    IN_GAME, IN_OWN (ESO Log Tail's, whose result strip shows the same score
    and time), IN_OTHER, or IN_FLUX when it cannot be told, the windows over
    the game having moved between the grab and its reading. Returns (the
    line's index and how, or None; and, when nothing verified although a
    line's text matched, where that line was read, for banner.log, else
    '')."""
    elsewhere = ""
    for index, how in matches(lines, target):
        where = owner(lines[index])
        if where == IN_GAME:
            return (index, how), ""
        if not elsewhere:
            elsewhere = f"the {how} was read {_READ_WHERE.get(where, _READ_WHERE[IN_OTHER])}"
    return None, elsewhere


def _above(lines: Sequence[OcrLine], stats_index: int) -> list[int]:
    """The lines in the title's place above the stats line *stats_index*,
    whatever they are: those that end above it, within TITLE_REACH of its
    height."""
    stats = lines[stats_index]
    reach = stats.h * TITLE_REACH
    return [i for i, line in enumerate(lines)
            if i != stats_index and line.bottom <= stats.y and stats.y - line.bottom <= reach]


def row_indices(lines: Sequence[OcrLine], stats_index: int) -> list[int]:
    """The lines on the stats line's row, itself included: those whose
    vertical middle lies within its box (the recognition can split a row)."""
    stats = lines[stats_index]
    return [i for i, line in enumerate(lines) if stats.y <= line.y + line.h / 2 <= stats.bottom]


def lines_around(lines: Sequence[OcrLine], stats_index: int) -> list[int]:
    """The indices of the lines in the banner's place around the stats line
    *stats_index*, whatever they are, itself included: its row and the
    title's place above it. The burst asks whose window each lies in, and
    banner_lines then says which of the game's own are the banner's."""
    return sorted({*row_indices(lines, stats_index), *_above(lines, stats_index)})


def _far(line: OcrLine, centre_x: int) -> int:
    """How far from the centre line *centre_x* *line* reaches, on the side
    it reaches further."""
    return max(centre_x - line.x, line.right - centre_x)


def _within(line: OcrLine, centre_x: int, limit: int) -> bool:
    """Whether *line* lies wholly within *limit* of the centre line."""
    return centre_x - limit <= line.x and line.right <= centre_x + limit


def _slack(reach: int) -> int:
    """*reach* and REACH_SLACK more."""
    return reach + int(reach * REACH_SLACK)


def _across(lines: Sequence[OcrLine], stats_index: int, centre_x: int) -> int:
    """How far from the centre line *centre_x* the title reaches (issue
    #289): the furthest of the lines in the title's place that cross that
    line, as the centred title does. 0 when none does."""
    return max((_far(lines[i], centre_x) for i in _above(lines, stats_index)
                if lines[i].x <= centre_x <= lines[i].right), default=0)


def _row_left(lines: Sequence[OcrLine], stats_index: int) -> list[int]:
    """The lines of the stats row that lead up to the stats line (issue
    #289): from the stats line leftwards, each line that ends within ROW_GAP
    of the stats line's height of what was taken so far, up to the first
    that is longer than ROW_PIECE of that height. What leads up to the score
    is its label, a short piece; a line of chat that ends where the row
    begins came all the way from the chat's own left edge."""
    stats = lines[stats_index]
    start, gap, longest, taken = stats.x, stats.h * ROW_GAP, stats.h * ROW_PIECE, []
    left = sorted((i for i in row_indices(lines, stats_index) if lines[i].x < stats.x),
                  key=lambda i: lines[i].right, reverse=True)
    for i in left:
        if start - lines[i].right > gap or lines[i].w > longest:
            break
        taken.append(i)
        start = min(start, lines[i].x)
    return taken


def _row(lines: Sequence[OcrLine], stats_index: int, centre_x: int) -> list[int]:
    """The lines of the stats row that are the banner's (issue #289), the
    stats line among them: those wholly within the row's room of the centre
    line. The recognition often reads "Final Score", or the rest of the row,
    apart from the stats line. The stats line verified, so it is the row's
    own, and so is what leads up to it from the left (_row_left), whatever
    was read of the title: without its label a banner is cut. So the room is
    as far as those lines reach, REACH_SLACK more allowed, or ROW_OVER_TITLE
    times as far as the title across the centre line does (_across),
    whichever is further. Within it the gaps between the lines decide
    nothing: the frame of the player's target leaves a gap inside the row
    as wide as the one before an addon's line."""
    led = _row_left(lines, stats_index)
    own = _slack(max(_far(lines[i], centre_x) for i in (stats_index, *led)))
    room = max(own, int(_across(lines, stats_index, centre_x) * ROW_OVER_TITLE))
    return [i for i in row_indices(lines, stats_index) if _within(lines[i], centre_x, room)]


def _reach(lines: Sequence[OcrLine], stats_index: int, centre_x: int) -> int:
    """How far from the centre line *centre_x* the banner's own text reaches
    (issue #289): its row's lines (_row) and the title across the line
    (_across)."""
    return max(_across(lines, stats_index, centre_x),
               *(_far(lines[i], centre_x) for i in _row(lines, stats_index, centre_x)))


def title_lines(lines: Sequence[OcrLine], stats_index: int, centre_x: int) -> list[int]:
    """The indices of the title line(s) of the stats line *stats_index*: of
    the lines in the title's place (_above), those wholly within the
    banner's reach of its centre line *centre_x*, REACH_SLACK more allowed
    (_reach; issue #289), which the ones that cross that line are by the
    reach's making. In a grab of the screen they are whatever was read
    there, another window's text too."""
    allowed = _slack(_reach(lines, stats_index, centre_x))
    return [i for i in _above(lines, stats_index) if _within(lines[i], centre_x, allowed)]


def banner_lines(lines: Sequence[OcrLine], stats_index: int, centre_x: int) -> list[int]:
    """The indices of the lines the banner is made of around the stats line
    *stats_index*, in order and itself included: the lines of its row that
    are the banner's by where they lie about the centre line *centre_x*
    (_row; completeness) and the title line(s) above it (title_lines;
    crop_rect). A line of another window can set how far the banner seems
    to reach, so for a grab of the screen the burst gives the lines read in
    the game's window alone (lines_around; issue #266)."""
    return sorted({*_row(lines, stats_index, centre_x), *title_lines(lines, stats_index, centre_x)})


def crop_rect(lines: Sequence[OcrLine], stats_index: int, width: int, height: int,
              centre_x: int | None = None, padded: bool = True) -> tuple[int, int, int, int]:
    """The band to keep, in the image's pixels: as high as the stats line
    and the title line(s) above it (title_lines), as wide as the banner's
    lines (banner_lines), padded, and made symmetric about *centre_x*, the
    banner's centre line (by default the image's middle, which region_rect
    makes the screen's), clamped to the image. With *padded* False, the same
    band without its padding, the banner's own extent: by it the burst tells
    a cut that took padding alone from one that took part of the banner
    (issue #266)."""
    stats = lines[stats_index]
    centre = width // 2 if centre_x is None else int(centre_x)
    x0, y0, x1, y1 = stats.x, stats.y, stats.right, stats.bottom
    for i in banner_lines(lines, stats_index, centre):
        x0, x1 = min(x0, lines[i].x), max(x1, lines[i].right)
    for i in title_lines(lines, stats_index, centre):
        y0, y1 = min(y0, lines[i].y), max(y1, lines[i].bottom)
    band_w, band_h = x1 - x0, y1 - y0
    pad_side, pad_vertical = (int(band_w * PAD_SIDE), int(band_h * PAD_VERTICAL)) if padded else (0, 0)
    half = max(centre - x0, x1 - centre) + pad_side
    x0, x1 = centre - half, centre + half
    y0 -= pad_vertical
    y1 += pad_vertical
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(width, x1), min(height, y1)
    return x0, y0, max(1, x1 - x0), max(1, y1 - y0)


def clear_part(band: tuple[int, int, int, int], covers: Sequence[tuple[int, int, int, int]],
               point: tuple[int, int]) -> tuple[int, int, int, int]:
    """The part of *band* to keep when other windows lie over some of it
    (issue #266): the largest rectangle within *band* that holds *point*
    and meets none of *covers*, the wider one of two as large. All are
    (left, top, right, bottom); *point* is the middle of the line that
    verified, where the game's window is known to be on top, so a cover that
    holds it is passed over (the game shows through it there). *band* itself
    when nothing covers it, or when *point* is not in it."""
    left, top, right, bottom = band
    px, py = point
    cut = [(max(c[0], left), max(c[1], top), min(c[2], right), min(c[3], bottom)) for c in covers]
    cut = [c for c in cut if c[0] < c[2] and c[1] < c[3] and not (c[0] <= px < c[2] and c[1] <= py < c[3])]
    if not cut:
        return band
    xs = sorted({left, right, *(x for c in cut for x in (c[0], c[2]))})
    ys = sorted({top, bottom, *(y for c in cut for y in (c[1], c[3]))})
    best, best_key = band, None
    for x0 in xs:
        for x1 in xs:
            if not x0 <= px < x1:
                continue
            for y0 in ys:
                for y1 in ys:
                    if not y0 <= py < y1:
                        continue
                    if any(x0 < c[2] and c[0] < x1 and y0 < c[3] and c[1] < y1 for c in cut):
                        continue
                    key = ((x1 - x0) * (y1 - y0), x1 - x0)
                    if best_key is None or key > best_key:
                        best, best_key = (x0, y0, x1, y1), key
    return best


def probe_points(rect: tuple[int, int, int, int]) -> list[tuple[int, int]]:
    """Five points of *rect* (left, top, right, bottom) at which the burst
    asks which window is on top, to tell whether a window whose rectangle
    lies over the banner hides it there: its middle and its four corners,
    two pixels in."""
    left, top, right, bottom = rect
    dx, dy = min(2, (right - left - 1) // 2), min(2, (bottom - top - 1) // 2)
    return [((left + right) // 2, (top + bottom) // 2),
            *((x, y) for x in (left + dx, right - 1 - dx) for y in (top + dy, bottom - 1 - dy))]


def title_place(band: tuple[int, int, int, int], stats_top: int, stats_height: int,
                top: int) -> tuple[int, int, int, int]:
    """Where the title would lie above a band made without one (issue #266):
    the band's width, from TITLE_REACH of the stats line's height above the
    stats line down to the band's top, not above *top* (the top of the part
    read). All on one scale, (left, top, right, bottom); empty when the band
    already reaches that high."""
    return band[0], max(top, stats_top - int(stats_height * TITLE_REACH)), band[2], band[1]


def _stats_row(lines: Sequence[OcrLine], stats_index: int) -> list[OcrLine]:
    """The lines on the stats line's row (row_indices)."""
    return [lines[i] for i in row_indices(lines, stats_index)]


def completeness(lines: Sequence[OcrLine], stats_index: int, target: BannerTarget) -> tuple[bool, int, int]:
    """How much of the banner a verified grab holds: whether its stats row
    reads the vitality bonus's digits (beside the score's own), how far right
    the row reaches (the banner is drawn in and out from the left), and the
    row's height, the slack more_complete allows."""
    row = _stats_row(lines, stats_index)
    tokens = [token for line in row for token in number_tokens(line.text)]
    score = str(target.score)
    if score in tokens:
        tokens.remove(score)
    bonus = target.bonus_text
    return (bonus is not None and bonus in tokens,
            max(line.right for line in row),
            lines[stats_index].h)


def more_complete(new: tuple[bool, int, int], old: tuple[bool, int, int]) -> bool:
    """Whether a later grab's completeness *new* is to be kept over *old*:
    the one that reads the bonus wins, then the later one unless its row
    ends clearly further left (by more than a row's height). A tie goes to
    the later grab, past more of a banner drawing in."""
    if new[0] != old[0]:
        return new[0]
    return new[1] >= old[1] - max(new[2], old[2])


def region_rect(width: int, height: int) -> tuple[int, int, int, int]:
    """The part of a screen of *width* x *height* that is read."""
    w = int(width * REGION_WIDTH_FRACTION)
    h = int(height * REGION_HEIGHT_FRACTION)
    return (width - w) // 2, 0, w, h


def game_region(client: tuple[int, int, int, int], monitor: tuple[int, int, int, int],
                width: int, height: int) -> tuple[int, int, int, int, int] | None:
    """The part of a grab of the game's monitor that is read, and the game's
    centre line in it: (x, y, w, h) in the grab's pixels and centre_x in the
    part's own (issue #261). *client* is the game's client area and
    *monitor* its monitor, both (left, top, right, bottom) on the screen;
    the grab is the monitor's picture, *width* x *height*. The part is
    region_rect of the client area, cut to the grab, so for a borderless
    game it is the screen's top-centre as before, and for a game in a window
    it follows the window; centre_x is then crop_rect's centre, the middle
    of the part only while none of it was cut off. None when no part of it
    is on the monitor."""
    left, top, right, bottom = client
    x, y, w, h = region_rect(right - left, bottom - top)
    x += left - monitor[0]
    y += top - monitor[1]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(width, x + w), min(height, y + h)
    if x1 <= x0 or y1 <= y0:
        return None
    return x0, y0, x1 - x0, y1 - y0, (left + right) // 2 - monitor[0] - x0


# ---- banner.log: what each burst saw ----

@dataclass
class GrabRecord:
    """One read grab, for banner.log: when (seconds after END_TRIAL's own
    time), from which monitor, the frame's format and size ('bgra8
    3840x2160'), the lines read, what verified it ('score', 'time' or
    None), and for a grab that did not verify although a line's text
    matched, where that line was read (verify_on_screen's second answer).
    *wheres* says whose window each line was read in (IN_GAME, IN_OWN,
    IN_OTHER or IN_FLUX; '' for a line that was not asked about), which
    decides whose text the log keeps: it has no default, so that no record
    keeps text by omission. *cover* says what became of another window over
    part of a verified grab's banner (issue #266): COVER_CUT when the
    picture was cut clear of it, COVER_LEFT when it could not be (whatever
    else was cut), '' when there was none."""
    at_s: float
    source: str
    frame: str
    lines: list[OcrLine]
    wheres: Sequence[str]
    match: str | None = None
    elsewhere: str = ""
    cover: str = ""


def has_digit(text: str) -> bool:
    """Whether a recognised line is one banner.log keeps in full: the stats
    line, the timer."""
    return any(ch.isdigit() for ch in text)


def _clock(epoch: float, with_date: bool = False) -> str:
    """Local time to the tenth of a second."""
    when = _dt.datetime.fromtimestamp(epoch)  # noqa: DTZ006  local, like the file names
    text = when.strftime("%Y-%m-%d %H:%M:%S" if with_date else "%H:%M:%S")
    return f"{text}.{when.microsecond // 100000}"


def burst_log_text(target: BannerTarget, acted_epoch: float, seconds: float, outcome: str,
                   grabs: Sequence[GrabRecord], kept: int | None = None, window: str = "",
                   offered: Sequence[int] = ()) -> str:
    """One burst's block for banner.log: a '=== ' header naming the run,
    when END_TRIAL was written and when the app acted on it, *window* (the
    game's window as found, or that none was; left out when empty), the
    outcome line the status bar showed, then a line per grab with the
    recognised lines that hold a digit under it, the rest only counted. Of
    the lines with a digit, only those read in the game's window or in ESO
    Log Tail's own are written; those read in another program's window, or
    while the windows over the game were changing, are counted too (issue
    #268). The header ends with BANNER_LOG_MARK, by which append_burst_log
    knows the block as this version's. *kept* is the index in *grabs* of
    the grab saved, *offered* those of the grabs kept to choose from
    (banner_choices)."""
    vet = " vet" if target.is_vet else ""
    late = acted_epoch - target.ended_epoch
    out = [(f"=== {_clock(target.ended_epoch, with_date=True)} {target.name}{vet}:"
            f" score {target.score}, time {target.time_text} {BANNER_LOG_MARK}"),
           (f"END_TRIAL written at {_clock(target.ended_epoch)}, acted on at {_clock(acted_epoch)}"
            f" ({late:+.1f} s); grabs for {seconds:.0f} s, to {late + seconds:+.1f} s")]
    if window:
        out.append(window)
    out.append(outcome)
    for i, grab in enumerate(grabs):
        digits = [j for j, line in enumerate(grab.lines) if has_digit(line.text)]
        wheres = grab.wheres
        written = [j for j in digits if wheres[j] in (IN_GAME, IN_OWN)]
        left_out = ""
        if len(written) < len(digits):
            unsteady = sum(1 for j in digits if wheres[j] == IN_FLUX)
            others = len(digits) - len(written) - unsteady
            parts = ([f"{others} in other windows"] if others else []) \
                + ([f"{unsteady} read while the windows were changing"] if unsteady else [])
            left_out = f" ({', '.join(parts)}, not kept)"
        verdict = f"matched the {grab.match}" if grab.match else "no match"
        if grab.elsewhere and not grab.match:
            verdict += f" ({grab.elsewhere})"
        if i == kept:
            verdict += ", kept"
        if i in offered:
            verdict += ", offered to choose from"
        if grab.match and grab.cover:
            verdict += (", part of the banner under another window" if i != kept
                        else ", cut to the part no other window covered" if grab.cover == COVER_CUT
                        else ", another window over part of the banner could not be cut out")
        out.append(f"{grab.at_s:+.1f} s {grab.source} {grab.frame}: {len(grab.lines)} lines,"
                   f" {len(digits)} with digits{left_out}; {verdict}")
        out.extend(f"    {grab.lines[j].text}" for j in written)
    return "\n".join(out) + "\n"


# What banner.log may hold, by number: 2 is the rule of issue #268. Every
# block's header line ends with the mark and the file starts with a line
# saying the rule. A block without the mark was written by a version that
# kept the digit lines of any window in the part read, and is not carried
# over (Chris, 2026-12-04); the mark is on each block, not on the file alone,
# because an earlier version run again (a beta user back on Stable) adds its
# blocks under the first line and leaves that line where it is. A later
# change to what the log may hold raises the number
BANNER_LOG_MARK = "[banner.log 2]"
BANNER_LOG_HEADER = ("banner.log 2: of the text read, only lines that hold a digit and were read in the game's"
                     " window or in ESO Log Tail's own are kept\n")


# An outcome line with a path in it, which names the Windows user: an error of
# the recognition as the versions before issue #577 wrote it. All after the
# error's name goes, since the path's own front can be cut off. So any
# backslash counts, one of this version's own errors about a registry key
# too: it is then in the log until the next start or capture. These lines are
# mended where they stand: to raise the number would drop every block for them
_ERROR_WITH_A_PATH = re.compile(
    r"(?m)^(Score banner: (?:Windows PowerShell could not start|unexpected reply from the recognition"
    r"|Windows PowerShell ended without answering \(exit [^)]*\))):.*(?:\\|\b[A-Za-z]:/).*$")

# The banner folder that could not be made, as v0.46.2 to v0.54.0 wrote it:
# "cannot make C:\Users\<name>\Documents\...\Banners ([WinError 183] ...:
# 'C:\\Users\\...')". The two wordings of today have no path
_FOLDER_BY_ITS_PATH = re.compile(
    r"(?m)^Score banner: cannot make (?!the banner folder \(|a temporary folder \().*$")


def _own_blocks(text: str) -> list[str]:
    """The bursts' blocks of a log's *text* that this version wrote: those
    whose header line ends with BANNER_LOG_MARK. The paths that an earlier
    version left in them are taken out."""
    text = _ERROR_WITH_A_PATH.sub(r"\1", text)
    text = _FOLDER_BY_ITS_PATH.sub("Score banner: cannot make the banner folder", text)
    return [block if block.endswith("\n") else block + "\n"
            for block in re.split(r"(?m)^(?==== )", text)
            if block.startswith("=== ") and block.split("\n", 1)[0].rstrip().endswith(BANNER_LOG_MARK)]


def _read_log(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
    except OSError:
        return None


def _write_log(path: Path, blocks: Sequence[str]) -> bool:
    """The log at *path* as BANNER_LOG_HEADER and *blocks*, written beside
    it and moved into place; no file at all for no blocks. False when it
    cannot be written."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        if not blocks:
            path.unlink(missing_ok=True)
            return True
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(BANNER_LOG_HEADER + "".join(blocks), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return False
    return True


def append_burst_log(path: Path, block: str, keep: int = BANNER_LOG_BURSTS) -> bool:
    """Add one burst's *block* to the log at *path*, keeping the newest
    *keep* bursts under BANNER_LOG_HEADER. Blocks an earlier version wrote
    (_own_blocks) are dropped. False when the file cannot be written: the
    log never stops a capture."""
    path = Path(path)
    blocks = _own_blocks(_read_log(path) or "")
    blocks.append(block if block.endswith("\n") else block + "\n")
    return _write_log(path, blocks[-keep:])


def tidy_burst_log(path: Path) -> bool:
    """Drop from the log at *path* the blocks an earlier version wrote,
    which may hold the text of other programs' windows (issue #268): run
    when the app starts, so the file is clean whether or not another
    capture ever follows (the capture turned off, no further trial). A log
    with none of this version's blocks is removed. True when the file was
    changed. A path in an error of an earlier version goes too (issue
    #577)."""
    path = Path(path)
    old = _read_log(path)
    if old is None:
        return False
    blocks = _own_blocks(old)
    if blocks and old == BANNER_LOG_HEADER + "".join(blocks):
        return False
    return _write_log(path, blocks)


# ---- Windows text recognition through Windows PowerShell ----

_POWERSHELL = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                           "System32", "WindowsPowerShell", "v1.0", "powershell.exe")

# Reads image paths from its standard input, one a line, and answers each
# with FILE, LINE... and END records (ERROR in place of the lines when a file
# could not be read); NOENGINE and exit code 2 when Windows has no
# recognition language installed.
OCR_SCRIPT = r"""
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType=WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($engine -eq $null) {
    foreach ($lang in [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages) {
        $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
        if ($engine -ne $null) { break }
    }
}
if ($engine -eq $null) { [Console]::Out.WriteLine("NOENGINE"); exit 2 }
[Console]::Out.WriteLine("READY`t" + $engine.RecognizerLanguage.LanguageTag)
while ($null -ne ($path = [Console]::In.ReadLine())) {
    if ($path -eq "") { continue }
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    [Console]::Out.WriteLine("FILE`t" + $path)
    try {
        $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($path)) ([Windows.Storage.StorageFile])
        $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
        $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
        foreach ($line in $result.Lines) {
            $rects = @($line.Words | ForEach-Object { $_.BoundingRect })
            if ($rects.Count -eq 0) { continue }
            $x = ($rects | Measure-Object -Property X -Minimum).Minimum
            $y = ($rects | Measure-Object -Property Y -Minimum).Minimum
            $x2 = ($rects | ForEach-Object { $_.X + $_.Width } | Measure-Object -Maximum).Maximum
            $y2 = ($rects | ForEach-Object { $_.Y + $_.Height } | Measure-Object -Maximum).Maximum
            $text = $line.Text -replace "[`t`r`n]", " "
            [Console]::Out.WriteLine("LINE`t" + $text + "`t" + [int]$x + "`t" + [int]$y + "`t" + [int]($x2 - $x) + "`t" + [int]($y2 - $y))
        }
        $bitmap.Dispose()
        $stream.Dispose()
    } catch {
        $message = $_.Exception.Message -replace "[`t`r`n]", " "
        [Console]::Out.WriteLine("ERROR`t" + $message)
    }
    [Console]::Out.WriteLine("END`t" + $sw.ElapsedMilliseconds)
    [Console]::Out.Flush()
}
"""


def ocr_available() -> bool:
    """Whether this machine can run the recognition: Windows, with Windows
    PowerShell where every Windows 10 and 11 keeps it."""
    return sys.platform == "win32" and os.path.isfile(_POWERSHELL)


def long_path(path: str) -> str:
    """*path* with any 8.3 short name (NEBULA~1) expanded: the WinRT
    StorageFile refuses short names."""
    if sys.platform != "win32":
        return path
    import ctypes
    buffer = ctypes.create_unicode_buffer(32768)
    n = ctypes.windll.kernel32.GetLongPathNameW(str(path), buffer, len(buffer))
    return buffer.value if 0 < n < len(buffer) else str(path)


def parse_ocr_output(records: Sequence[str]) -> tuple[list[OcrLine], str | None, int | None]:
    """The lines, the error and the milliseconds from the records of one
    FILE...END block."""
    lines: list[OcrLine] = []
    error = None
    elapsed = None
    for record in records:
        parts = record.rstrip("\r\n").split("\t")
        if parts[0] == "LINE" and len(parts) >= 6:
            try:
                lines.append(OcrLine(parts[1], int(parts[2]), int(parts[3]), int(parts[4]), int(parts[5])))
            except ValueError:
                continue
        elif parts[0] == "ERROR":
            error = parts[1] if len(parts) > 1 else "unknown error"
        elif parts[0] == "END":
            try:
                elapsed = int(parts[1])
            except (IndexError, ValueError):
                elapsed = None
    return lines, error, elapsed


class OcrError(RuntimeError):
    """The recognition process could not start or has no language. Its text
    goes to the status bar and into banner.log, which goes on public issues,
    so it has no path in it, whoever raises it (issue #577). The
    recognition's own ERROR answers named none for nine kinds of picture it
    could not read. PowerShell's errors can."""

    def __init__(self, text: str):
        super().__init__(without_paths(text))


class OcrSession:
    """One Windows PowerShell process reading image files on request. Make
    one per burst, read(path) as often as wanted, close() at the end. Use
    from one thread."""

    def __init__(self, powershell: str | None = None):
        self.language: str | None = None
        self.last_elapsed_ms: int | None = None
        exe = powershell or _POWERSHELL
        if sys.platform != "win32" or not os.path.isfile(exe):
            raise OcrError("Windows PowerShell is not available")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        # PowerShell's errors go to a file, not a pipe that could fill and
        # stall it, and not nowhere: a process that ends without answering
        # (a Constrained Language Mode or AppLocker policy refusing the
        # WinRT types, a policy refusing the Bypass) is reported with them
        self._stderr_path: str | None = None
        self._proc = None
        try:
            fd, self._stderr_path = tempfile.mkstemp(prefix="esolog-ocr-", suffix=".txt")
            with os.fdopen(fd, "w", encoding="utf-8") as stderr_file:
                self._proc = subprocess.Popen(
                    [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", "-"],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr_file,
                    text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=flags)
        except OSError as exc:
            self.close()
            raise OcrError(f"Windows PowerShell could not start: {reason(exc)}") from exc
        assert self._proc.stdin is not None and self._proc.stdout is not None
        # With -Command -, PowerShell runs each statement of its standard
        # input as it arrives. The script's last statement is the read
        # loop, which then takes the paths from the same stream
        self._proc.stdin.write(OCR_SCRIPT + "\n")
        self._proc.stdin.flush()
        ready = self._read_line()
        if ready is None:
            code = self._proc.poll()
            errors = self._stderr_tail()
            self.close()
            raise OcrError(f"Windows PowerShell ended without answering (exit {code})"
                           + (f": {errors}" if errors else ""))
        if ready.startswith("NOENGINE"):
            self.close()
            raise OcrError("Windows has no text recognition language installed")
        if not ready.startswith("READY"):
            self.close()
            raise OcrError(f"unexpected reply from the recognition: {ready[:80]}")
        self.language = ready.split("\t")[1] if "\t" in ready else None

    def _stderr_tail(self, limit: int = 300) -> str:
        """The last part of what the process wrote to its standard error,
        with its paths taken out first: the cut could fall inside one."""
        if not self._stderr_path:
            return ""
        try:
            with open(self._stderr_path, encoding="utf-8", errors="replace") as f:
                text = " ".join(f.read().split())
        except OSError:
            return ""
        return without_paths(text)[-limit:]

    def kill(self) -> None:
        """End the process now (a read that hangs): the pending read then
        returns, and read() raises OcrError."""
        proc = self._proc
        if proc is not None and proc.poll() is None:
            proc.kill()

    def _read_line(self) -> str | None:
        line = self._proc.stdout.readline()
        return line.rstrip("\r\n") if line else None

    def read(self, path: str) -> list[OcrLine]:
        """The text lines on the image at *path* (any path form; made long
        here). Raises OcrError when the process is gone."""
        if self._proc is None or self._proc.poll() is not None:
            raise OcrError("the recognition process has ended")
        try:
            self._proc.stdin.write(long_path(os.path.abspath(path)) + "\n")
            self._proc.stdin.flush()
        except (OSError, ValueError) as exc:
            raise OcrError(f"the recognition process is gone: {exc}") from exc
        records: list[str] = []
        while True:
            line = self._read_line()
            if line is None:
                raise OcrError("the recognition process ended mid-read")
            records.append(line)
            if line.startswith("END"):
                break
        lines, error, elapsed = parse_ocr_output(records)
        self.last_elapsed_ms = elapsed
        if error and not lines:
            raise OcrError(error)
        return lines

    def close(self) -> None:
        proc = getattr(self, "_proc", None)
        if proc is not None:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except OSError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
            self._proc = None
        stderr_path = getattr(self, "_stderr_path", None)
        if stderr_path:
            self._stderr_path = None
            try:
                os.remove(stderr_path)
            except OSError:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()


# ---- the display's HDR state and SDR white level ----

def display_sdr_white(device_name: str | None = None) -> tuple[bool, float]:
    """(advanced colour on, SDR white level in nits) for the display whose
    GDI name is *device_name* (\\\\.\\DISPLAY1, as DXGI and DisplayConfig both
    call it), or for the first active display; (False, 80.0) when the API
    is unavailable or the display is not found."""
    if sys.platform != "win32":
        return False, SDR_REFERENCE_NITS
    try:
        return _query_display_config(device_name)
    except (OSError, AttributeError, ValueError):
        return False, SDR_REFERENCE_NITS


def _query_display_config(device_name: str | None) -> tuple[bool, float]:
    import ctypes
    from ctypes import wintypes

    QDC_ONLY_ACTIVE_PATHS = 2
    GET_SOURCE_NAME = 1
    GET_ADVANCED_COLOR_INFO = 9
    GET_SDR_WHITE_LEVEL = 11

    class LUID(ctypes.Structure):
        _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]

    class SourceInfo(ctypes.Structure):
        _fields_ = [("adapterId", LUID), ("id", wintypes.UINT), ("modeInfoIdx", wintypes.UINT),
                    ("statusFlags", wintypes.UINT)]

    class Rational(ctypes.Structure):
        _fields_ = [("Numerator", wintypes.UINT), ("Denominator", wintypes.UINT)]

    class TargetInfo(ctypes.Structure):
        _fields_ = [("adapterId", LUID), ("id", wintypes.UINT), ("modeInfoIdx", wintypes.UINT),
                    ("outputTechnology", wintypes.UINT), ("rotation", wintypes.UINT),
                    ("scaling", wintypes.UINT), ("refreshRate", Rational),
                    ("scanLineOrdering", wintypes.UINT), ("targetAvailable", wintypes.BOOL),
                    ("statusFlags", wintypes.UINT)]

    class PathInfo(ctypes.Structure):
        _fields_ = [("sourceInfo", SourceInfo), ("targetInfo", TargetInfo), ("flags", wintypes.UINT)]

    class ModeInfo(ctypes.Structure):
        _fields_ = [("infoType", wintypes.UINT), ("id", wintypes.UINT), ("adapterId", LUID),
                    ("data", ctypes.c_byte * 48)]

    class Header(ctypes.Structure):
        _fields_ = [("type", wintypes.UINT), ("size", wintypes.UINT), ("adapterId", LUID),
                    ("id", wintypes.UINT)]

    class SourceName(ctypes.Structure):
        _fields_ = [("header", Header), ("viewGdiDeviceName", wintypes.WCHAR * 32)]

    class AdvancedColorInfo(ctypes.Structure):
        _fields_ = [("header", Header), ("value", wintypes.UINT), ("colorEncoding", wintypes.UINT),
                    ("bitsPerColorChannel", wintypes.UINT)]

    class SdrWhiteLevel(ctypes.Structure):
        _fields_ = [("header", Header), ("SDRWhiteLevel", wintypes.ULONG)]

    user32 = ctypes.windll.user32
    n_paths, n_modes = wintypes.UINT(), wintypes.UINT()
    if user32.GetDisplayConfigBufferSizes(QDC_ONLY_ACTIVE_PATHS, ctypes.byref(n_paths), ctypes.byref(n_modes)):
        return False, SDR_REFERENCE_NITS
    paths = (PathInfo * max(1, n_paths.value))()
    modes = (ModeInfo * max(1, n_modes.value))()
    if user32.QueryDisplayConfig(QDC_ONLY_ACTIVE_PATHS, ctypes.byref(n_paths), paths,
                                 ctypes.byref(n_modes), modes, None):
        return False, SDR_REFERENCE_NITS

    def info(struct_type, kind, adapter, ident):
        s = struct_type()
        s.header.type = kind
        s.header.size = ctypes.sizeof(struct_type)
        s.header.adapterId = adapter
        s.header.id = ident
        return s if user32.DisplayConfigGetDeviceInfo(ctypes.byref(s)) == 0 else None

    for i in range(n_paths.value):
        src, tgt = paths[i].sourceInfo, paths[i].targetInfo
        if device_name:
            name = info(SourceName, GET_SOURCE_NAME, src.adapterId, src.id)
            if name is None or name.viewGdiDeviceName != device_name:
                continue
        colour = info(AdvancedColorInfo, GET_ADVANCED_COLOR_INFO, tgt.adapterId, tgt.id)
        white = info(SdrWhiteLevel, GET_SDR_WHITE_LEVEL, tgt.adapterId, tgt.id)
        enabled = bool(colour.value & 2) if colour is not None else False
        nits = white.SDRWhiteLevel / 1000.0 * SDR_REFERENCE_NITS if white is not None else SDR_REFERENCE_NITS
        return enabled, nits
    return False, SDR_REFERENCE_NITS
