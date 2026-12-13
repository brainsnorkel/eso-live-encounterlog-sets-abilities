"""
The grabs of a missed score banner, kept for the user to choose from.

Design: Choosing a banner. The capture (banner_capture, gui.banner_burst)
saves a picture as a run's banner only when the run's exact score or time is
read off it. In three of the ten runs its log held on 2026-12-13 the banner
was on screen and the score was never read whole: 116058 came out as "11605"
in three grabs, 104417 as "10441" in two, 73450 as "734!" once. Every grab was
deleted, so nobody could see what was in the way. Chris's answer, 2026-12-13:
keep the best candidates, let the user pick one, show why each was not good
enough, and keep what is not chosen for seven days. The app still never claims
that a picture it could not confirm is the banner; the user does.

What a grab read is set against what the log says of the run (read_banner):
the trial's name, the score, the time, the vitality bonus and the revives. A
sign is what hardly occurs on screen but in the banner, and one is enough for
the grab to be offered. With its points, by which the offers are ranked:

- the trial's name in capitals on a line across the game's centre line, 4;
- the score one digit out (a digit missing, extra or wrong), 4, or two digits
  short and the rest unbroken ("734" of 73450), 3;
- the time, exactly, 3;
- the revives, exactly ("22/24"), 2;
- the vitality bonus, exactly, when it is not 0, 2;
- "Final Score", "Total Time" or both of "Vitality" and "Bonus", which only an
  English client shows, 1.

The time, the revives or the bonus one digit out, and one of those two words
alone (an addon's "Set Bonus"), add a point beside a sign and are none
themselves. Tried on the text of those ten runs, the signs came while
the banner was showing and at no other time. Two looser rules did not pass: a
bonus two digits out took the "100" that stood on screen for a whole burst,
and the "+15000" of the points message. A score two digits out in any way is
as loose: a "100" that stands on screen is so of 21050, in every grab, and the
four pictures were then all of it. A bonus of 0 is shown as read and counts
for nothing, since a lone 0 is anywhere.

The trial's name is matched by its letters alone (title_share), since the
recognition reads a title badly: "COMPLÜED: I-14RA CITADEL" holds 9 of the 12
letters of Hel Ra Citadel in runs of three or more. At 70% the titles of six
real screenshots pass (the seventh's was not read at all). It must be in
capitals too, as the game writes it: an addon made for a trial has the trial's
name on its panel all the run long, and was read in one of the ten runs. The
titles came out with 12% small letters at most, and every other line that held
a trial's name, that panel and those of 386 more screenshots, with 75% or more.

pick takes the most points first, of equal ones the later, and none within
CHOICE_GAP_S of one taken, so the pictures come from different moments: most
runs show the banner twice, some 3 and 18 s after the end.

A picture is cut about one place, so only what was read there counts: the row
with the most points, its lines taken together, since the recognition splits a
row into pieces that each say less than the run's time on an addon's timer.
The title adds its points to the row it is over (banner_capture.title_lines).
Read anywhere else it stands against the row, and is taken when the row does
not show more: it says where the banner is, and an exact time alone does not.

The crop (choice_band) is a confirmed banner's where it can be. But part of
the row was not read, so the row's extent is not known from its text: the band
reaches at least HALF_WIDTH row heights to each side of the game's centre line
(the row ends 502 px from it in pictures whose row is 25 to 27 px high), up by
TITLE_ABOVE of them when no title was read, and down by ROW_BELOW of the
title's heights when the title alone was. The row's height is that of the
shortest line that showed something of the banner: a row read in one piece
comes out 35 to 39 px high, and a group frame's number on the same row is 15.
On seven real banners at 3840x2160 the band held the whole banner whether the
row and title, the left piece, the right piece or the title alone was read,
1,080 to 1,986 px wide, where a confirmed one's is 1,020 to 1,088.

Only lines read wholly in the game's window are judged (the burst's rule for
banner.log, issue #268), and the picture is cut clear of every other window.

On disk (store, find, expire) a run's pictures are a folder of their own in
banner-choices, beside banner.log: not in the banner folder, which can be a
synced or shared one, since nobody has said yet that these are to be kept. The
folder is named as the run's banner file would be, so a run is matched to its
pictures as it is to its banner, after a restart and in a reviewed log. The
list of its pictures (choices.json) is written last, and a folder without one
is not offered. Nothing is renamed: Windows refuses that to a folder while a
virus scanner or a backup has a new picture in it open, and every picture of
the run was lost with it.
They can show other players' names, so what is not chosen, and what is past
CHOICE_DAYS, is deleted outright, not moved to the Recycle Bin.
"""
from __future__ import annotations

import difflib
import itertools
import json
import re
import shutil
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import banner_capture as bc

__all__ = [
    "CHOICES_MAX",
    "CHOICE_DAYS",
    "CHOICE_GAP_S",
    "PARTLY",
    "READ",
    "UNREAD",
    "Choices",
    "Fact",
    "Picture",
    "Reading",
    "choice_band",
    "discard",
    "expire",
    "fact_text",
    "find",
    "pick",
    "read_banner",
    "store",
    "title_share",
    "verdict",
]

# The pictures offered for one run, and the seconds between any two of them
CHOICES_MAX = 4
CHOICE_GAP_S = 2.5
# How long they are kept when none is chosen (Chris, 2026-12-13)
CHOICE_DAYS = 7
# What the title is worth: more than any one sign but the score
TITLE_POINTS = 4
# The share of the trial name's letters a line must hold to be the title
TITLE_LIKE = 0.7
# and the share of its letters that can be small ones
TITLE_SMALL = 0.5
# The shortest run of letters title_share counts
TITLE_RUN = 3
# The band's least reach from the centre line, in row heights; also how far
# from it a line can lie and still be the row's (banner_capture.REACH_SLACK
# more allowed)
HALF_WIDTH = 20.0
# From the row's top up to the title's, in row heights, and from the title's
# top to below the row, in title heights: 83 to 88 px and 123 at most, with
# the row 26 px high and the title 39
TITLE_ABOVE = 3.6
ROW_BELOW = 3.5
# The row's height as a share of the title's: 26 px to 39
ROW_TO_TITLE = 2 / 3

# How a fact of the run was read in a grab
READ = "read"
PARTLY = "partly"
UNREAD = "unread"

TITLE, SCORE, TIME, BONUS, REVIVES = "Title", "Score", "Time", "Vitality bonus", "Revives"

_TIMER = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?")
_COUNT = re.compile(r"(?<!\d)\d{1,2}/\d{2}(?!\d)")
_WORDS = re.compile(r"final\s*score|total\s*time|vitality|bonus", re.IGNORECASE)
_OWN_WORDS = re.compile(r"final\s*score|total\s*time|vitality.*bonus", re.IGNORECASE)


@dataclass(frozen=True)
class Fact:
    """One thing the log says of the run, and how a grab read it: its name,
    what the banner writes (*expected*), what was read ('' for nothing) and
    READ, PARTLY or UNREAD."""
    name: str
    expected: str
    read: str = ""
    state: str = UNREAD


@dataclass(frozen=True)
class Reading:
    """What one grab read of the run's banner: the facts in the banner's
    order (the bonus left out when the vitality is not known, the revives
    when it or its maximum is not); the line to crop about, by its index,
    and whether it is of the stats row (*on_row*) or the title, the row not
    having been read; the row's height; and the points (see the module)."""
    facts: tuple[Fact, ...]
    anchor: int
    on_row: bool
    row_height: float
    weight: int


@dataclass
class _Found:
    """What one line reads of the stats row: name of the fact -> (points,
    read, state), whether the banner's words are on it, and whether any of
    it is a sign by itself."""
    facts: dict[str, tuple[int, str, str]]
    words: bool
    sign: bool

    @property
    def points(self) -> int:
        return sum(points for points, _read, _state in self.facts.values()) + self.words


def _distance(a: str, b: str) -> int:
    """The edits (a character put in, left out or changed) from *a* to *b*."""
    before = list(range(len(b) + 1))
    for i, one in enumerate(a, 1):
        row = [i]
        for j, other in enumerate(b, 1):
            row.append(min(before[j] + 1, row[-1] + 1, before[j - 1] + (one != other)))
        before = row
    return before[-1]


def title_share(text: str, name: str) -> float:
    """How much of the trial's *name* the line *text* holds, 0 to 1: the
    letters in runs of TITLE_RUN or more that the two share in order, case
    and everything that is no letter aside, so that it holds for a client in
    any language."""
    line, wanted = (("".join(ch for ch in each.casefold() if ch.isalpha())) for each in (text, name))
    if not wanted:
        return 0.0
    blocks = difflib.SequenceMatcher(None, line, wanted, autojunk=False).get_matching_blocks()
    return sum(block.size for block in blocks if block.size >= TITLE_RUN) / len(wanted)


def _is_title(text: str, name: str) -> bool:
    """Whether the line *text* is the banner's title for the trial *name*:
    it holds the name and is in capitals, as the game writes it. In a script
    that has none, the name alone decides."""
    cased = [ch for ch in text if ch.lower() != ch.upper()]
    return (title_share(text, name) >= TITLE_LIKE
            and sum(ch.islower() for ch in cased) <= len(cased) * TITLE_SMALL)


def _expected(target: bc.BannerTarget) -> dict[str, str]:
    """What the banner of *target* writes, by fact, in its order."""
    facts = {TITLE: target.name, SCORE: str(target.score), TIME: target.time_text}
    if target.bonus_text is not None:
        facts[BONUS] = target.bonus_text
        if target.vitality_max is not None:
            facts[REVIVES] = f"{int(target.vitality)}/{target.vitality_max}"
    return facts


def _read_row_line(text: str, expected: dict[str, str]) -> _Found:
    """What one line reads of the stats row. The timers and the a/b counts
    are taken out before its numbers are looked at, so that '0/36' gives
    neither a 0 nor a 36."""
    found: dict[str, tuple[int, str, str]] = {}
    sign = False
    for name, pattern, worth in ((TIME, _TIMER, 3), (REVIVES, _COUNT, 2)):
        wanted = expected.get(name)
        if wanted is None:
            continue
        for token in pattern.findall(text):
            if token == wanted:
                found[name] = (worth, token, READ)
                sign = True
            elif name not in found and _distance(token, wanted) == 1:
                found[name] = (1, token, PARTLY)
    tokens = bc.number_tokens(_COUNT.sub(" ", _TIMER.sub(" ", text)))
    score, bonus = expected[SCORE], expected.get(BONUS)
    best = 3  # one edit more than counts
    for token in tokens:
        if token == bonus or len(token) < max(3, len(score) - 2):
            continue
        out = _distance(token, score)
        if out == 2 and token not in score:
            continue
        if out < best:
            best = out
            found[SCORE] = (5 - out, token, PARTLY if out else READ)
            sign = True
    if bonus in tokens:
        worth = 0 if bonus == "0" else 2
        found[BONUS] = (worth, bonus, READ)
        sign = sign or worth > 0
    elif bonus is not None and bonus != "0":
        near = next((token for token in tokens if token != score and len(token) == len(bonus)
                     and _distance(token, bonus) == 1), None)
        if near is not None:
            found[BONUS] = (1, near, PARTLY)
    return _Found(found, bool(_WORDS.search(text)), sign or bool(_OWN_WORDS.search(text)))


def _read_row(lines: Sequence[bc.OcrLine], read: dict[int, _Found], anchor: int,
              expected: dict[str, str]) -> tuple[dict[str, Fact], int, float]:
    """What the row of the line *anchor* shows, of what each line *read*: the
    facts found, their points and the row's height."""
    row = [i for i in bc.row_indices(lines, anchor) if i in read and (read[i].facts or read[i].words)]
    facts, weight = {}, int(any(read[i].words for i in row))
    for name, wanted in expected.items():
        best = max((read[i].facts[name] for i in row if name in read[i].facts), default=None,
                   key=lambda found: found[0])
        if best is not None:
            points, text, state = best
            weight += points
            facts[name] = Fact(name, wanted, text, state)
    return facts, weight, min(lines[i].h for i in row)


def read_banner(lines: Sequence[bc.OcrLine], target: bc.BannerTarget, centre_x: int) -> Reading | None:
    """What *lines* read of *target*'s banner, None when nothing in them is
    a sign of it (see the module). *lines* are those read in the game's
    window, *centre_x* its centre line. A line is the stats row's when it
    lies within HALF_WIDTH of its own heights of that line, the title's when
    it crosses it."""
    expected = _expected(target)

    def near_centre(line: bc.OcrLine) -> bool:
        reach = line.h * HALF_WIDTH * (1 + bc.REACH_SLACK)
        return centre_x - reach <= line.x and line.right <= centre_x + reach

    read = {i: _read_row_line(line.text, expected) for i, line in enumerate(lines) if near_centre(line)}
    titles = [i for i, line in enumerate(lines)
              if line.x <= centre_x <= line.right and _is_title(line.text, target.name)]
    blank = {name: Fact(name, wanted) for name, wanted in expected.items()}
    titled = {TITLE: Fact(TITLE, target.name, target.name, READ)}
    readings = []  # the title's first, which of equal points is taken
    if titles:
        anchor = max(titles, key=lambda i: title_share(lines[i].text, target.name))
        readings.append(Reading(tuple({**blank, **titled}.values()), anchor, False,
                                lines[anchor].h * ROW_TO_TITLE, TITLE_POINTS))
    # Of one row's lines the one that says the most comes first
    for anchor in sorted((i for i, found in read.items() if found.sign), key=lambda i: -read[i].points):
        facts, weight, row_height = _read_row(lines, read, anchor, expected)
        if not set(titles).isdisjoint(bc.title_lines(lines, anchor, centre_x)):
            facts, weight = {**facts, **titled}, weight + TITLE_POINTS
        readings.append(Reading(tuple({**blank, **facts}.values()), anchor, True, row_height, weight))
    return max(readings, key=lambda reading: reading.weight, default=None)


def pick(offers: Sequence, limit: int = CHOICES_MAX, gap_s: float = CHOICE_GAP_S) -> list:
    """The grabs to offer out of *offers*, the best first: the most points,
    of equal ones the later, at most *limit* and none within *gap_s* of one
    taken. Each has its time, at_s, and its reading."""
    taken: list = []
    for offer in sorted(offers, key=lambda each: (each.reading.weight, each.at_s), reverse=True):
        if len(taken) >= limit:
            break
        if all(abs(offer.at_s - other.at_s) >= gap_s for other in taken):
            taken.append(offer)
    return taken


def choice_band(lines: Sequence[bc.OcrLine], reading: Reading, width: int, height: int,
                centre_x: int) -> tuple[int, int, int, int]:
    """The part of a grab to offer, (x, y, w, h) in the part read, which is
    *width* x *height*: wide and high enough for the whole banner though
    only some of it was read (see the module), padded as a confirmed
    banner's is (banner_capture.crop_rect)."""
    anchor, least = lines[reading.anchor], HALF_WIDTH * reading.row_height
    if reading.on_row:
        x, top, w, h = bc.crop_rect(lines, reading.anchor, width, height, centre_x=centre_x, padded=False)
        bottom = top + h
        half = max(centre_x - x, x + w - centre_x, least)
        if not any(fact.name == TITLE and fact.state == READ for fact in reading.facts):
            # Whatever else was read there, the name on a target's frame say
            top = min(top, anchor.y - TITLE_ABOVE * reading.row_height)
    else:
        top, bottom = anchor.y, anchor.y + ROW_BELOW * anchor.h
        half = max(max(centre_x - anchor.x, anchor.right - centre_x) * bc.ROW_OVER_TITLE, least)
    pad_side, pad_vertical = 2 * half * bc.PAD_SIDE, (bottom - top) * bc.PAD_VERTICAL
    x0, x1 = max(0, int(centre_x - half - pad_side)), min(width, int(centre_x + half + pad_side))
    y0, y1 = max(0, int(top - pad_vertical)), min(height, int(bottom + pad_vertical))
    return x0, y0, max(1, x1 - x0), max(1, y1 - y0)


def verdict(facts: Sequence[Fact]) -> str:
    """Why a grab was not taken for the run's banner: its score."""
    score = next((fact for fact in facts if fact.name == SCORE), None)
    if score is None or score.state == UNREAD:
        return "Not confirmed: the score could not be read"
    if score.state == READ:
        # The capture takes the line as it was read, where the digits run on
        # from a timer's or a count's; _read_row_line takes those out first
        return "Not confirmed: the score was only read together with other digits"
    return f"Not confirmed: the score was read as {score.read}, not {score.expected}"


def fact_text(fact: Fact) -> str:
    """One fact as the window shows it: '22/24', 'read 11605, expected
    116058' or 'not read, expected 13:37'."""
    if fact.state == READ:
        return fact.expected
    read = f"read {fact.read}" if fact.state == PARTLY else "not read"
    return f"{read}, expected {fact.expected}"


# ---- the pictures on disk ----

_LIST = "choices.json"
_LIST_VERSION = 1


@dataclass(frozen=True)
class Picture:
    """One picture to choose: its file, the seconds after the run's end at
    which it was taken, and what it read of the run."""
    path: Path
    at_s: float
    facts: tuple[Fact, ...]


@dataclass(frozen=True)
class Choices:
    """One run's pictures, the best first, and the folder that holds them."""
    folder: Path
    pictures: tuple[Picture, ...]


def _folder(root: Path, target: bc.BannerTarget) -> Path:
    return Path(root) / Path(target.file_name).stem


def store(root: Path, target: bc.BannerTarget,
          pictures: Sequence[tuple[float, tuple[Fact, ...], Callable[[Path], bool]]],
          now: float | None = None) -> Choices | None:
    """Keep *pictures* (when each was taken, what it read, and what writes
    it as a PNG at the path it is given) for *target* under *root*, in the
    place of any kept for the run before. None when not one could be."""
    folder = _folder(root, target)
    kept = []
    try:
        shutil.rmtree(folder, ignore_errors=True)  # all but a file another program has open
        folder.mkdir(parents=True, exist_ok=True)
        free = (name for name in map("{}.png".format, itertools.count(1)) if not (folder / name).exists())
        for at_s, facts, write in pictures:
            name = next(free)
            try:
                written = write(folder / name)
            except OSError:
                written = False
            if written:
                kept.append((name, at_s, facts))
        if kept:
            listed = {"version": _LIST_VERSION, "kept_at": time.time() if now is None else now,
                      "pictures": [{"file": name, "at_s": at_s,
                                    "facts": [[fact.name, fact.expected, fact.read, fact.state] for fact in facts]}
                                   for name, at_s, facts in kept]}
            (folder / _LIST).write_text(json.dumps(listed, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        kept = []
    if not kept:
        shutil.rmtree(folder, ignore_errors=True)
        return None
    return Choices(folder, tuple(Picture(folder / name, at_s, tuple(facts)) for name, at_s, facts in kept))


def _listed(folder: Path) -> dict | None:
    """A folder's list, None when it is missing, damaged or of another
    version."""
    try:
        listed = json.loads((folder / _LIST).read_text(encoding="utf-8"))
        return listed if listed["version"] == _LIST_VERSION and float(listed["kept_at"]) else None
    except (OSError, ValueError, TypeError, KeyError):
        return None


def _is_old(folder: Path, now: float) -> bool:
    """Whether *folder* is past its days: from the time in its list, or its
    own when that cannot be read. A time still to come, as a clock set back
    leaves behind, is as far off as one gone by."""
    listed = _listed(folder)
    try:
        kept_at = float(listed["kept_at"]) if listed is not None else folder.stat().st_mtime
    except OSError:
        return False
    return abs(now - kept_at) > CHOICE_DAYS * 86400


def find(root: Path, target: bc.BannerTarget, now: float | None = None) -> Choices | None:
    """The pictures kept for *target* under *root*; None when there are
    none, they are past their days, or the folder is damaged."""
    folder = _folder(root, target)
    listed = _listed(folder)
    if listed is None or _is_old(folder, time.time() if now is None else now):
        return None
    pictures = []
    try:
        for each in listed["pictures"]:
            name = str(each["file"])
            if re.fullmatch(r"\d+\.png", name) and (folder / name).is_file():
                facts = tuple(Fact(*map(str, fact)) for fact in each["facts"])
                pictures.append(Picture(folder / name, float(each["at_s"]), facts))
    except (OSError, ValueError, TypeError, KeyError):
        return None
    return Choices(folder, tuple(pictures)) if pictures else None


def discard(choices: Choices) -> bool:
    """Delete a run's pictures; whether they are gone."""
    shutil.rmtree(choices.folder, ignore_errors=True)
    return not choices.folder.exists()


def expire(root: Path, now: float | None = None) -> int:
    """Delete the folders under *root* that are past their days; how many
    went."""
    now = time.time() if now is None else now
    try:
        folders = [each for each in Path(root).iterdir() if each.is_dir()]
    except OSError:
        return 0
    gone = 0
    for folder in folders:
        if _is_old(folder, now):
            shutil.rmtree(folder, ignore_errors=True)
            gone += not folder.exists()
    return gone
