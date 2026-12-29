#!/usr/bin/env python3
"""Check the sizes of the maps in data/client/map_world.json against real
logs: a local tool, run after a game patch, once
scripts/extract_map_world.py has written the table again.

    python -X utf8 scripts/check_map_world.py [<folder | logs.tsv | log> ...]
        [--workers 12] [--table FILE] [--list]

With no log named, the app's split folder is read (its setting). A folder
gives every *.log in it; a .tsv lists logs (the path in the last column,
'#' lines skipped), as check_fight_reread.py reads one. The logs are read by
--workers processes, each log by one of them, the maps are judged by as
many, and zipped splits are not read. --table checks another file than the
bundled one, and --list prints a line for every map of the logs. Nothing is
written, and only counts, zone ids, map ids and game versions are printed,
never a name.

Design: the grid a map's places lie on. The log gives a unit's place as a
share of the map its MAP_CHANGED line names, with four decimals. The game
works that share out from a position in whole units of the map table, the
unit in which the map of Tamriel is 2,500,000 wide (src/map_world.py):

    share = (the position in whole units - the map's left edge) / the map's width

So the shares one map has in the logs lie on a grid with as many steps as
the map is wide, and a size is checked without a place whose answer is
known. For the shares x of one side and a size w, the mean of
exp(2 pi i x w) is 1 when the grid has w steps, and near 0 for another w.
The four decimals blur a true grid to sin(a) / a, with a = pi w / 10,000:
0.90 for a side of 2,500 steps and 0.64 for one of 5,000. A side's
strength here is the real part of that mean over what a true grid gives,
so about 1 for the table's size when it is right. The real part and not
the mean's size, because the map's edge is itself on a whole unit: a grid
of the right step that starts between two units is no pass. The mean says
how far off a size is and finds the size the logs suggest. What a side is
tested on is the grid's lines as four decimals write them
(written_share).

On a map that a room names (map_world, "Rooms the game moves") the grid is
in the frame the room is moved to. It has the whole part of the map's
width times the room's scale east steps across, and of its height times
the scale south down: 510 by 511 for map 1806, a floor of Lord Falgravn's
room, which the table has 460 wide. That is what is tested there, so a
room's scale is
checked with its map's size. A room that names no map leaves its zone's
maps as they are: its places are on the map's own grid.

The verdicts, for each map of a zone that the logs have places on:

- ok: both sides have the values their size needs, and neither is
  contradicted;
- fails: a side is contradicted. The lines say why, and give the size the
  logs suggest for that side (suggested() says how it is found), or say
  that they give none;
- not testable, too wide: a side has more than WIDEST (8,500) steps. A
  true grid's mean is 0.17 there and falls to 0 at 10,000 steps, where a
  step is one ten-thousandth and every place is on the grid;
- not testable, too few places: a side has fewer different values than
  its size needs. That is FEWEST (100) up to 5,800 steps: a hundred
  values next to one another tell a size 1% off
  (tests/unit/test_check_map_world.py), and fewer tell less. A wider
  side needs more, 600 at 7,500 steps (needed() says why);
- not in the table: the logs name a map the table has no size for.

A side with FEWEST values or more is contradicted in one of four ways
(asked):

- under EXACT (0.99) of its values are written lines of the table's
  grid. This and not the mean is the test: written_share() has a right
  size the mean fails and wrong sizes it passes;
- they are, and are all lines of a whole part of that grid as well, a
  half or a third: the table has a whole multiple of the size
  (whole_part);
- the grid has more than 5,000 steps and the values are lines of the
  grid of 10,000 less: four decimals give the two one mean
  (off_the_lesser);
- the side is too wide to test, and yet its values lie on a grid.

A map that cannot be tested is asked too, each side that has FEWEST
values: a wrong size in the table may be what made the map too wide, or
made it need more values than it has. It fails when a side is
contradicted, and is not testable when none is.

Only the different values of a side count, not how often each was
written, so a unit that stands still weighs as one place. A place more
than half a map off the map's edge is left out, and so is a unit the log
puts at 0, 0, which is how it writes a unit that has no place.

What the test cannot see:

- a size next to the true one, where the places are in the corner the
  map's edges start from: the lines of 5,000 and of 5,001 steps are
  written alike for the first quarter of the side;
- 10,000 less the true size where too few lines tell the two: next to
  5,000 steps (a grid of 5,015 has 30 lines that the one of 4,985 has
  not), and at 5,040, 5,200 and 6,000 (off_the_lesser);
- any wrong size on a side with fewer than FEWEST values, and a wrong
  size over WIDEST on a side that is truly that wide;
- where the map lies, beyond its edge being on a whole unit, and the
  zone's centimetres to a unit: map_world's docstring has the places
  those were measured on.

A strength has no upper bound here, and a right size is not always 1.
Where the steps divide 10,000 evenly every place is written exactly, so
the mean is 1 and the strength is 1 over what a true grid gives: 1.11
for a side of 2,500 steps, pi / 2 for one of 5,000. At a simple part of
10,000 the rounding is uneven all along the side: 4,000 steps give 0.86.
And next to a size that divides evenly it drifts slowly along the side,
so that a part of the side gives more or less than the whole: of 4,999
steps the first fifth gives 1.19, the middle three fifths 0.87 and all
of them 1.00. The weakest side measured, 0.92, has 4,985 steps.

Each client is judged by itself. A log's BEGIN_LOG line names the game's
version, and a map is judged by the logs of the newest version that have
enough of its places: a map the game changed is then not failed by the
logs from before. The report says how many maps were judged by which
version's logs. A map that fails on logs older than the table's client
may only have changed since: play it, or give it a line in KNOWN with
the reason.

Measured 2026-12-28 on the maintainer's 444 split logs (39.6 GB, clients
11.2 to 12.1) against the table of the client of 12.1.7, with this
script:

- The whole folder is read, with no cap on a log's lines or on a zone's
  logs: 393,150,266 places on 322 maps of 96 zones, in 35 to 82 s over
  ten runs with 12 workers on 24 processors, the slowest with other work
  on the machine, and judged in 13 to 26 s by as many. One
  worker read 12 of the logs, 1.0 GB, in 10 s, and one processor asks
  the sides that are too wide for a grid in 102 s.
- 200 maps could be tested and all 200 pass, 7 of them a room's own at
  the room's scale: 106 by the logs of 12.1, 72 by those of 12.0 and 22
  by those of 11.3. Of the 347,937 values of their 400 sides 8 are no
  written line of the table's grid, and the lowest share of a side is
  0.996. At a size a tenth or 1% larger or smaller no side has EXACT.
  The sides have a strength of 0.92 to 1.14, the 30 of more than 6,000
  steps, on 15 maps, 0.96 to 1.14, and all of them at a size a tenth
  larger or smaller -0.23 to 0.11.
- 122 could not be: 85 are too wide, 77 of them over 10,000 steps, and
  37 have too few places, one of them a room's own and 8 with a side
  over 6,000 steps. 141 of their sides have FEWEST values or more and
  were asked, 126 of them over WIDEST: nothing contradicts one. No log
  names a map the table lacks.
- The rooms' scales are tested with the sizes. Six of the seven own maps
  have a scale other than 1: at the table's own size 1.9% to 59.8% of a
  side's values are written lines, and at the size times the scale all
  are. And it is the whole part of that: with one step more, 10.3% at
  the most are, on the seven. An eighth own map, 2200, has 130 values on
  one side and 99 on the other, one too few: the one side is asked, and
  all its values are lines at the room's scale.
- It can fail. Against the table as it was before the rooms were read
  those six maps fail, and map 2200 by its one side, and the exit status
  is 1. The logs give the six 1,886 by 1,886, 1,983 by 2,027, 3,195 by
  3,153, 510 by 511, 567 by 569 and 638 by 640 steps, and that side of
  map 2200 1,274, which is what the rooms give now.
- A wrong size was given to one map at a time, both sides, for each of
  the 200 that pass. A tenth or 1% more or less, a half, twice and three
  times the size: all 200 fail. A thousandth more or less, one or two
  steps more: every map whose grid that changes fails, 185, 198 and
  199. 10,000 less the size: 199 fail, and the other has 4,985 steps.
  Each side that fails is given its right size but one: suggested()
  gives 5,369 for the 188 values of a side of 5,371 steps. It does on
  the right table too, where it gives the table's own size for the 399
  other sides that pass.
- main() exits 1 on a wrong size that makes a map too wide to test, with
  these places: map 1805 (5,901 steps) at twice its size, and map 685
  (8,252 steps) a tenth larger, each fail with the right size named.

The exit status is 1 when a map fails that is not in KNOWN, when a line
of KNOWN no longer fails, when no map could be tested at all, and when a
log could not be read, which may be the log with the map that fails;
else 0.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from itertools import pairwise
from multiprocessing import Pool
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "data" / "client" / "map_world.json"

STEPS = 10_000      # a place is written in ten-thousandths of its map
WIDEST = 8_500      # the steps a side may have and be tested: a true grid's mean is 0.17 there
LEAST = 20          # the fewest steps looked for when the logs are asked for a size
FEWEST = 100        # the different values a side needs at the least: needed() has the rest
PASS = 0.7          # of a true grid's strength: what needed() keeps a right size above
EXACT = 0.99        # the share of a side's values that are written lines of its grid (written_share)
DUE = 20            # the values off the grid of 10,000 less a side must be due, to fail for a tenth of them
SPREADS = 4        # how many of its own spreads a right size's strength must lie above PASS
LIKE = 0.85         # the strength of a size the logs suggest
SAMPLE = 2_500      # the values that size is looked for with: what a side of WIDEST steps needs
EDGE = STEPS // 2   # how far off the map a place may lie and count: half a map
OWN = 0.5           # map_world.OWN: how much of a room's box and the map it names lie on one another

OK, FAILS, WIDE, FEW, UNKNOWN = "ok", "fails", "too wide", "too few places", "not in the table"

# Why a side fails (contradicted)
OFF = "its values are not lines of the table's grid"
PART = "its values are lines of a whole part of the table's grid"
LESS = "its values are lines of the grid of 10,000 less the table's steps"
GRID = "its values lie on a grid, which a side as wide as the table's does not show"

# The maps that fail and are known to: {(zone id, map id): why, and on what
# evidence}. None is left since the rooms were read (the module has the
# figures). A line that no longer fails is to be taken out, and the run
# says so.
KNOWN: dict = {}

# Where a unit's state begins in a line of each kind, for the line's first
# unit and for its second (0 for none): the unit's id, with its place seven
# and eight fields on
STATES = {b"COMBAT_EVENT": (9, 19), b"EFFECT_CHANGED": (6, 16), b"BEGIN_CAST": (6, 16),
          b"HEALTH_REGEN": (3, 0)}
NOWHERE = b"0.0000"
_NUMBER = re.compile(r"[0-9]+")
_COS = [math.cos(2 * math.pi * turn / STEPS) for turn in range(STEPS)]


# ----------------------------------------------------------------- the grid --

def true_strength(steps: float) -> float:
    """The mean a true grid of *steps* steps gives once its places are
    written with four decimals."""
    angle = math.pi * steps / STEPS
    return math.sin(angle) / angle if angle else 1.0


def strength(values, steps: float) -> float:
    """How well *values*, places of one side in ten-thousandths of the
    map, lie on a grid of *steps* steps that starts at the map's edge: the
    real part of the mean of exp(2 pi i x steps), over what a true grid
    gives. About 1 for the grid's own size and about 0 for another."""
    turn = 2 * math.pi / STEPS
    mean = sum(math.cos(turn * ((value * steps) % STEPS)) for value in values) / len(values)
    return mean / true_strength(steps)


def written_share(values, steps: float) -> float:
    """The share of *values* that a grid of *steps* steps writes: a value
    is written when the nearest line of the grid, as a share of the map
    with four decimals, is that value. A line just half-way between two
    values counts for both.

    Design: the test of a side is its written lines, not its mean. A side
    is on the table's grid when EXACT (0.99) of its values are written
    lines of it, whatever its strength. The mean fails either way:

    - A right size can be weak. The mean takes the rounding for even,
      and next to a size that divides 10,000 evenly it is not. Made-up
      grids of every size from 2,900 to 6,000 steps were tried, a hundred
      lines in a row begun at every fiftieth line: 34 sizes have such a
      run with a strength under PASS, 3,332 to 3,335 (0.62 at the least)
      and 4,985 to 5,015 but for 5,000 (0.05 at the least, for 4,999 and
      5,001). A group that fought in one corner of such a map would fail
      a right size by its mean.
    - A wrong size can be strong. In the maintainer's logs map 1846
      (2,341 steps) has a strength of 0.76 to 0.80 at 2,339 and at 2,343
      steps, with 60.7% to 64.5% of its values on those grids. And the
      three maps of 5,254 and 5,371 steps have 0.86 to 0.91 at 10,000
      less their size, with 86.1% to 90.6% on it.

    Measured 2026-12-28 on the 400 sides that pass in the maintainer's
    logs: of their 347,937 values 8 are not written lines of the table's
    grid, 392 sides have none such and the lowest share is 0.996. At a
    size 1% or a tenth off, the same sides have the share chance gives,
    the steps over 10,000, give or take 0.10: under EXACT for every size
    up to WIDEST. The mean is still worked out: it says how far off a
    wrong size is, and suggested() looks for a size with it."""
    return sum(1 for value in values if _written(value, steps)) / len(values)


def _written(value: int, steps: float) -> bool:
    return abs(round(value * steps / STEPS) * STEPS / steps - value) <= 0.5 + 1e-9


def whole_part(values, steps: int) -> int | None:
    """The smallest whole part of *steps* (a half, a third and so on, of
    LEAST steps or more) whose grid writes EXACT of *values* too; None
    when no part does. Every line of a grid is a line of the grid with
    twice or three times the steps, so a table that gave a side a whole
    multiple of its true size has all its values on its grid. But then
    they are all on every k-th line, and the places of a real fight are
    not: a right side has about 1 / k of its values on such a part.

    Measured 2026-12-28 on the maintainer's logs: none of the 400 sides
    that pass has a whole part that writes them, nor has any of the 15
    sides of the maps with too few places that are asked."""
    for parts in range(int(steps) // LEAST, 1, -1):
        if steps % parts == 0 and written_share(values, steps // parts) >= EXACT:
            return int(steps // parts)
    return None


def off_the_lesser(values, steps: int) -> tuple[int, float]:
    """(how many of *values* are no written line of the grid of 10,000
    less *steps* steps, how many a grid of *steps* steps is due to have).

    Design: telling a size from 10,000 less it. Every written line of a
    grid of w steps, w under 5,000, is a written line of the grid of
    10,000 - w steps too (tried for every w from 20 to 4,999, and it
    follows from the sums: the line's rounding error is carried over
    times w / (10,000 - w), which is under 1). So a table that gave a
    side 10,000 less its true size would have every value on its grid,
    and the mean is the same for both. What tells the two is the lines
    the larger grid has more: about 2 - 10,000 / w of the lines of a
    grid of more than 5,000 steps are no line of the lesser one, spread
    evenly along the side (2 of 5,002 at 5,001 steps, 742 of 5,372 at
    5,371, 7,000 of 8,501 at 8,500). They are counted here, line by
    line, and the values are due their share. A side over 5,000 steps
    that is due DUE (20) or more such values and has a tenth of that or
    fewer is on the lesser grid, not on the table's. A tenth and not
    none, because a side has a stray value now and then (written_share).
    The other way round, a true size over 5,000 and a table that says
    10,000 less, written_share() tells, but for a true size of up to 5,025
    steps, under 1% of whose lines are no line of the lesser grid, and for
    5,040, 5,200 and 6,000, which have none such.

    Counted and not worked out, because a line just half-way between two
    values counts for both, and the lesser grid then has more values
    than lines. At 6,000 steps that is all the difference: the lines of
    4,000 steps are 2.5 apart, and its values are just those of 6,000.
    Nothing is due there, nor at 5,008, 5,040 and 5,200, and the two sizes
    are not told apart.

    Measured 2026-12-28 on the maintainer's logs: the 52 sides of more
    than 5,000 steps that pass have 25 to 2,409 such values where 26.0 to
    2,401.3 are due, 0.89 to 1.12 of what is due, and the 12 such sides
    with FEWEST values or more on maps with too few places 112 to 1,793
    where 117.4 to 1,807.1 are due, 0.95 to 1.01 of it."""
    if not STEPS // 2 < steps < STEPS:
        return 0, 0.0
    off = sum(1 for value in values if not _written(value, STEPS - steps))
    lines = {round(line * STEPS / steps) for line in range(int(steps) + 1)}
    more = sum(1 for line in lines if not _written(line, STEPS - steps))
    return off, len(values) * more / len(lines)


def needed(steps: float, least: int = FEWEST) -> int:
    """The different values a side of *steps* steps needs before it is
    judged, *least* or more. The wider the side, the more the four
    decimals move a place off its line, and the more the strength of a
    right size is spread about 1: over n values by the square root of
    v / n, where v is the mean of cos squared over the rounding,
    1/2 + sin(2 a) / (4 a), over the true grid's mean squared, less 1. A
    side needs values enough for PASS to lie SPREADS of that under 1:
    FEWEST up to 5,800 steps, 117 at 6,000, 600 at 7,500 and 2,432 at
    WIDEST. A wrong size needs fewer to stay under PASS: its mean is
    spread 1 / sqrt(2 n) about 0.

    Tried on made-up grids of 3,001, 5,901, 7,499 and 8,251 steps, 400
    draws each of just the values needed, on lines taken at random: the
    strength was spread by 0.014 at the first and 0.073 at the others,
    the rule giving 0.014 and 0.075, and the lowest of the 1,600 was
    0.71."""
    angle = math.pi * steps / STEPS
    if not angle:
        return least
    spread = (0.5 + math.sin(2 * angle) / (4 * angle)) / true_strength(steps) ** 2 - 1
    return max(least, math.ceil((SPREADS / (1 - PASS)) ** 2 * max(0.0, spread)))


def suggested(values) -> int | None:
    """The size the logs suggest for a side: the smallest whole number of
    steps from LEAST to WIDEST with a strength of LIKE or more, or the
    strongest of the sizes just after it; None when there is none. The
    smallest, because twice the true size is as strong. The sizes just
    after it, because places that fill a small part of the map are nearly
    as strong a few steps to either side of the true size: as many steps
    are looked at as the map is times as wide as that part.

    Four decimals cannot tell a grid of w steps from one of 10,000 - w:
    the two give the same mean. What can is how close two places lie. A
    grid of more than 5,000 steps has lines one ten-thousandth apart and a
    smaller one never has, so sizes over 5,000 are looked through first
    when two of the values are that close, and last when none are. The
    size is looked for with SAMPLE of the values or more, evenly taken,
    and no further than the size that many values are enough for
    (needed)."""
    values = sorted(values)
    if len(values) < 2:
        return None
    close = any(after - before == 1 for before, after in pairwise(values))
    sample = values[::max(1, len(values) // SAMPLE)]
    beside = STEPS // (values[-1] - values[0]) + 1
    halves = range(LEAST, STEPS // 2 + 1), range(STEPS // 2 + 1, WIDEST + 1)
    for sizes in (reversed(halves) if close else halves):
        best = None
        for steps in sizes:
            if (best is not None and steps > best[2] + beside) or needed(steps, 0) > len(sample):
                break
            got = sum([_COS[value * steps % STEPS] for value in sample]) / len(sample) / true_strength(steps)
            if got >= LIKE and (best is None or got > best[0]):
                best = (got, steps, steps if best is None else best[2])
        if best is not None:
            return best[1]
    return None


# ---------------------------------------------------------------- the table --

class Table(NamedTuple):
    """What the check needs of the file: each map's width and height by
    its id, for a room's own map the room's id and its scales east and
    south by (zone id, map id), and the file's date and client."""
    maps: dict
    own: dict
    date: str = ""
    client: str = ""


def read_table(path: Path) -> Table:
    """The file as src/map_world.py reads it: a map without a size is one
    the table does not have, a room's own map is one its box lies on
    (map_world, "A map the room's box lies on"), and of the rooms that
    name one map the room of the lowest id has it."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    try:
        rows = list(data["maps"].items())
    except (TypeError, KeyError, AttributeError) as error:
        raise ValueError("no table of maps in it") from error
    maps, squares, own = {}, {}, {}
    for key, row in rows:
        if _numbers(row, 4) and row[0] > 0 and row[1] > 0:
            maps[int(key)] = (row[0], row[1])
            squares[int(key)] = row
    zones = data.get("zones") if isinstance(data.get("zones"), dict) else {}
    rooms = data.get("rooms") if isinstance(data.get("rooms"), dict) else {}
    for key in sorted(rooms, key=int):
        row = rooms[key]
        if (_numbers(row, 12) and row[1] and row[10] > 0 and row[11] > 0
                and _on_its_map(row, zones.get(str(row[0])), squares.get(row[1]))):
            own.setdefault((row[0], row[1]), (int(key), row[10], row[11]))
    return Table(maps, own, str(data.get("generated") or ""), str(data.get("client") or ""))


def _numbers(row, count: int) -> bool:
    return (isinstance(row, list) and len(row) == count
            and all(type(number) in (int, float) and math.isfinite(number) for number in row))


def _on_its_map(room: list, zone, chart) -> bool:
    """map_world's rule of the same name: OWN or more of the smaller of
    the room's box and the square of the map it names lies on the other.
    A zone or a map the file has no row for cannot be asked."""
    if not (_numbers(zone, 4) and zone[0] > 0 and zone[1] > 0) or chart is None:
        return True
    (east, south, origin_x, origin_y), (width, height, left, top) = zone, chart
    west, east_end = origin_x + room[2] * east, origin_x + room[3] * east
    north, south_end = origin_y + room[4] * south, origin_y + room[5] * south
    wide = max(0.0, min(east_end, left + width) - max(west, left))
    high = max(0.0, min(south_end, top + height) - max(north, top))
    return wide * high >= OWN * min((east_end - west) * (south_end - north), width * height)


def grid_of(table: Table, zone: int, chart: int):
    """(the steps across, the steps down, the id of the room whose scale
    they were taken at or None) of the grid the table gives a map's places
    in a zone; None for a map it does not have."""
    size = table.maps.get(chart)
    if size is None:
        return None
    room = table.own.get((zone, chart))
    if room is None:
        return size[0], size[1], None
    return math.floor(size[0] * room[1]), math.floor(size[1] * room[2]), room[0]


# ----------------------------------------------------------------- the logs --

def scan(path) -> dict:
    """{(game version, zone id, map id): (the different values across, the
    different values down, the places read)} of one log, the values in
    ten-thousandths of the map. A place before a zone's first MAP_CHANGED
    line belongs to no map and is not read."""
    found = {}
    version, zone, here = "", 0, None
    with open(path, "rb") as handle:
        for raw in handle:
            first = raw.find(b",")
            second = raw.find(b",", first + 1)
            kind = raw[first + 1:second]
            at = STATES.get(kind)
            if at is not None:
                if here is None:
                    continue
                fields = raw.split(b",")
                one, other = at
                if len(fields) > one + 8:
                    across, down = fields[one + 7], fields[one + 8]
                    if across != NOWHERE or down != NOWHERE:
                        here[0].add(across)
                        here[1].add(down)
                        here[2] += 1
                    if other and len(fields) > other + 8:
                        across, down = fields[other + 7], fields[other + 8]
                        if across != NOWHERE or down != NOWHERE:
                            here[0].add(across)
                            here[1].add(down)
                            here[2] += 1
            elif kind == b"MAP_CHANGED" or kind == b"ZONE_CHANGED":
                try:
                    number = int(raw.split(b",", 3)[2])
                except (ValueError, IndexError):
                    continue
                if kind == b"ZONE_CHANGED":
                    zone, here = number, None
                else:
                    here = found.setdefault((version, zone, number), [set(), set(), 0])
            elif kind == b"BEGIN_LOG":
                version = raw.rstrip().rsplit(b",", 1)[-1].strip(b'"').decode("ascii", "replace")
                zone, here = 0, None
    return {key: (_values(across), _values(down), places) for key, (across, down, places) in found.items()}


def _values(texts) -> set:
    """The places of one side as ten-thousandths of the map, without those
    that are no number or more than half a map off the map."""
    values = set()
    for text in texts:
        try:
            value = round(float(text) * STEPS)
        except (ValueError, OverflowError):
            continue
        if -EDGE < value < STEPS + EDGE:
            values.add(value)
    return values


def logs_from(items) -> list:
    """The logs the command line names: every *.log of a folder, the logs
    a .tsv lists, or the file itself."""
    logs = []
    for item in items:
        path = Path(item)
        if path.is_dir():
            logs += sorted(path.glob("*.log"))
        elif path.suffix.lower() == ".tsv":
            with open(path, encoding="utf-8") as handle:
                logs += [Path(line.rstrip("\n").split("\t")[-1]) for line in handle
                         if line.strip() and not line.startswith("#")]
        else:
            logs.append(path)
    return logs


def _scan(path):
    """scan() for a worker: what the log holds, or the kind of error that
    stopped it."""
    try:
        return path, scan(path), ""
    except (OSError, ValueError) as error:
        return path, {}, type(error).__name__


def collect(logs: list, workers: int) -> tuple:
    """({(zone id, map id): {game version: [values across, values down,
    logs, places]}}, the logs that could not be read) over *logs*."""
    found, unread = {}, []
    paths = sorted(map(str, logs), key=lambda path: -os.path.getsize(path))
    if workers <= 1:
        results = map(_scan, paths)
        pool = None
    else:
        pool = Pool(workers)
        results = pool.imap_unordered(_scan, paths)
    try:
        for path, maps, error in results:
            if error:   # named by the first twelve letters of its file's name, a split's stamp: no name is printed
                unread.append(f"{Path(path).name[:12]}: {error}")
            for (version, zone, chart), (across, down, places) in maps.items():
                into = found.setdefault((zone, chart), {}).setdefault(version, [set(), set(), 0, 0])
                into[0] |= across
                into[1] |= down
                into[2] += 1
                into[3] += places
    finally:
        if pool is not None:
            pool.close()
            pool.join()
    return found, unread


# ------------------------------------------------------------- the verdicts --

class Side(NamedTuple):
    """One side of a map: the steps the table gives its grid, the
    different values the logs have, their strength on that grid and the
    share of them the grid writes (None when it was not measured), and,
    when the values contradict the table, the size the logs suggest and
    why the side fails (OFF, PART, LESS or GRID)."""
    steps: float
    values: int
    strength: float | None = None
    suggested: int | None = None
    written: float | None = None
    why: str = ""


class Verdict(NamedTuple):
    """What the logs say of one map of a zone: OK, FAILS, WIDE, FEW or
    UNKNOWN, the room whose scale the grid was taken at, the two sides,
    and the logs it was judged by, their count and their game version."""
    zone: int
    chart: int
    what: str
    room: int | None
    across: Side
    down: Side
    logs: int
    version: str


def newness(version: str) -> tuple:
    """A game version as numbers, to tell the newer of two: 'eso.live.12.1'
    is (12, 1)."""
    return tuple(int(number) for number in _NUMBER.findall(version))


def judge(table: Table, zone: int, chart: int, versions: dict) -> Verdict:
    """The verdict on one map from its places by game version (collect):
    by the logs of the newest version that have the values both sides
    need, or, where none has, by those of the version that has the most.

    A map is ok when both sides can be tested and neither is
    contradicted. A side with FEWEST values or more is asked on a map
    that cannot be tested as well, and the map fails when the side is
    contradicted: a wrong size in the table may be what made the map too
    wide, or made it need more values than it has."""
    def fewer(version):
        return min(len(versions[version][0]), len(versions[version][1]))

    grid = grid_of(table, zone, chart)
    need = (FEWEST, FEWEST) if grid is None or max(grid[:2]) > WIDEST else (needed(grid[0]), needed(grid[1]))
    newest = sorted(versions, key=newness, reverse=True)
    enough = [version for version in newest
              if len(versions[version][0]) >= need[0] and len(versions[version][1]) >= need[1]]
    version = enough[0] if enough else max(newest, key=fewer)
    across, down, logs = versions[version][:3]
    if grid is None:
        return Verdict(zone, chart, UNKNOWN, None, Side(0, len(across)), Side(0, len(down)), logs, version)
    sides = [Side(grid[0], len(across)), Side(grid[1], len(down))]
    what = WIDE if max(grid[0], grid[1]) > WIDEST else OK if enough else FEW
    for at, values in enumerate((across, down)):
        if len(values) >= FEWEST:
            sides[at] = asked(sides[at], values)
            if sides[at].why:
                what = FAILS
    return Verdict(zone, chart, what, grid[2], sides[0], sides[1], logs, version)


def asked(side: Side, values) -> Side:
    """A side with what its values, FEWEST or more, say of the table's
    grid: its two measures, and why it fails when they contradict it.

    - OFF: under EXACT of the values are written lines of the grid
      (written_share);
    - PART: they are, and are all lines of a whole part of it too
      (whole_part);
    - LESS: the grid has more than 5,000 steps and DUE or more values are
      due to be no line of the grid of 10,000 less, and a tenth of them
      or fewer are (off_the_lesser);
    - GRID: the side is over WIDEST, where every size looks alike, and
      yet the values lie on a grid: suggested() names a size and EXACT of
      them are written lines of it. Places on a side that wide are next
      to one another, and no grid of WIDEST steps or fewer writes more
      than its steps over 10,000 of such values.

    Measured 2026-12-28 on the maintainer's logs, the shipped table: of
    the 126 sides over WIDEST with FEWEST values or more, 110 of them
    over 10,000 steps, suggested() names a size for none."""
    steps = side.steps
    if steps > WIDEST:
        named = suggested(values)
        if named is None or written_share(values, named) < EXACT:
            return side
        return side._replace(suggested=named, why=GRID)
    side = side._replace(strength=strength(values, steps), written=written_share(values, steps))
    if side.written < EXACT:
        return side._replace(suggested=suggested(values), why=OFF)
    part = whole_part(values, steps)
    if part is not None:
        return side._replace(suggested=part, why=PART)
    off, due = off_the_lesser(values, steps)
    if due >= DUE and off <= due / 10:
        return side._replace(suggested=whole_part(values, STEPS - steps) or int(STEPS - steps), why=LESS)
    return side


def judged(table: Table, found: dict, workers: int = 1) -> list:
    """A Verdict for every map of collect()'s, by zone and map. With more
    than one worker each map is judged in a process of a pool: asking a
    side over WIDEST for a grid takes about a second, and the
    maintainer's logs have 126 such sides."""
    tasks = [(_only(table, zone, chart), zone, chart, found[zone, chart]) for zone, chart in sorted(found)]
    if workers <= 1 or len(tasks) < 2:
        return [judge(*task) for task in tasks]
    with Pool(min(workers, len(tasks))) as pool:
        return pool.starmap(judge, tasks, chunksize=1)


def _only(table: Table, zone: int, chart: int) -> Table:
    """The table's rows for one map of a zone, which is all a worker is
    sent."""
    return Table({chart: table.maps[chart]} if chart in table.maps else {},
                 {(zone, chart): table.own[zone, chart]} if (zone, chart) in table.own else {},
                 table.date, table.client)


# --------------------------------------------------------------- the report --

def _size(verdict: Verdict, table: Table) -> str:
    """The grid the table gives a map, as text."""
    steps = f"{verdict.across.steps:,} by {verdict.down.steps:,} steps"
    if verdict.room is None:
        return steps
    width, height = table.maps[verdict.chart]
    _room, east, south = table.own[verdict.zone, verdict.chart]
    return f"{width:,} by {height:,} at room {verdict.room}'s scales {east} and {south}, {steps}"


def _logs(verdict: Verdict) -> str:
    """The logs a map was judged by, as text."""
    return f"{verdict.logs:,} log{'' if verdict.logs == 1 else 's'} of {verdict.version or 'no version'}"


def _line(verdict: Verdict, table: Table) -> str:
    """One map's line of --list."""
    text = f"  zone {verdict.zone} map {verdict.chart}: {verdict.what}"
    if verdict.what != UNKNOWN:
        text += f", {_size(verdict, table)}"
    text += f"; {verdict.across.values:,} and {verdict.down.values:,} values"
    if verdict.what == FEW:
        text += f" of the {needed(verdict.across.steps):,} and {needed(verdict.down.steps):,} needed"
    if verdict.across.strength is not None or verdict.down.strength is not None:
        text += f", {_measures(verdict)}"
    return f"{text}, {_logs(verdict)}"


def _failure(verdict: Verdict, table: Table) -> str:
    """A failing map's lines: what the table gives, what the logs do, and
    why each side that fails does. A side the logs have nothing against
    is given as the table has it, and one with too few values to be
    asked says so."""
    def logs_say(side: Side) -> str:
        if not side.why:
            return f"{side.steps:,}" + ("" if side.values >= FEWEST else " (too few values to say)")
        return f"{side.suggested:,}" if side.suggested is not None else f"no grid of {LEAST} to {WIDEST:,} steps"

    text = (f"  zone {verdict.zone} map {verdict.chart}: the table gives {_size(verdict, table)};\n"
            f"    the logs give {logs_say(verdict.across)} by {logs_say(verdict.down)} "
            f"({_measures(verdict)} at the table's size, "
            f"{verdict.across.values:,} and {verdict.down.values:,} values, {_logs(verdict)})")
    for name, side in (("across", verdict.across), ("down", verdict.down)):
        if side.why:
            text += f"\n    {name}: {side.why}"
    return text


def _measures(verdict: Verdict) -> str:
    """The two measures of a map's two sides, as text, '-' for a side
    that was not measured. The share of the values that are written lines
    is cut, not rounded: 100% is all."""
    sides = verdict.across, verdict.down
    strengths = " and ".join("-" if side.strength is None else f"{side.strength:.2f}" for side in sides)
    shares = " and ".join("-" if side.written is None else f"{math.floor(side.written * 1000) / 10:g}%"
                          for side in sides)
    return f"strength {strengths}, written lines {shares}"


def report(verdicts: list, table: Table, known: dict | None = None, every: bool = False) -> tuple:
    """(the report's lines, the exit status): 1 when a map fails that is
    not in *known*, when a map of *known* does not fail, and when no map
    was tested."""
    known = KNOWN if known is None else known
    by = {what: [verdict for verdict in verdicts if verdict.what == what]
          for what in (OK, FAILS, WIDE, FEW, UNKNOWN)}
    out = []
    tested = by[OK] + by[FAILS]
    own = sum(1 for verdict in by[OK] if verdict.room is not None)
    strengths = [side.strength for verdict in by[OK] for side in (verdict.across, verdict.down)]
    out.append(f"ok: {len(by[OK]):,} maps" + (f", {own:,} of them a room's own at the room's scale" if own else "")
               + (f"; a side's strength is {min(strengths):.2f} to {max(strengths):.2f}" if strengths else ""))
    versions = {}
    for verdict in tested:
        versions[verdict.version] = versions.get(verdict.version, 0) + 1
    if versions:
        out.append("  judged by the logs of " + ", ".join(
            f"{version or 'no version'}: {versions[version]:,}"
            for version in sorted(versions, key=newness, reverse=True)))
    new = [verdict for verdict in by[FAILS] if (verdict.zone, verdict.chart) not in known]
    old = [verdict for verdict in by[FAILS] if (verdict.zone, verdict.chart) in known]
    out.append(f"fails: {len(new):,} maps")
    out += [_failure(verdict, table) for verdict in new]
    if known:
        out.append(f"known to fail (KNOWN): {len(old):,} maps")
        for verdict in old:
            out += [_failure(verdict, table), f"    known: {known[verdict.zone, verdict.chart]}"]
    failing = {(verdict.zone, verdict.chart) for verdict in by[FAILS]}
    stale = sorted(key for key in known if key not in failing)
    for zone, chart in stale:
        out.append(f"  zone {zone} map {chart} is in KNOWN and does not fail in these logs: take its line out, "
                   "or name the logs that have it")
    out.append(f"not testable: {len(by[WIDE]):,} maps too wide (a side over {WIDEST:,} steps), "
               f"{len(by[FEW]):,} with too few places (a side under the values its size needs, {FEWEST} or more)")
    sides = sum(1 for verdict in by[WIDE] + by[FEW] for side in (verdict.across, verdict.down)
                if side.values >= FEWEST)
    if sides:
        out.append(f"  {sides:,} of their sides have {FEWEST} values or more and were asked: nothing contradicts them")
    out.append(f"not in the table: {len(by[UNKNOWN]):,} maps"
               + (": " + ", ".join(f"{verdict.zone}/{verdict.chart}" for verdict in by[UNKNOWN])
                  if by[UNKNOWN] else ""))
    if every:
        out.append("every map of the logs:")
        out += [_line(verdict, table) for verdict in verdicts]
    if not tested:
        out.append("no map could be tested")
    return out, 1 if new or stale or not tested else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("logs", nargs="*",
                        help="a folder of logs, a .tsv that lists logs, or a log (default: the app's split folder)")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument("--table", type=Path, default=TABLE, help=f"the table to check (default {TABLE})")
    parser.add_argument("--list", action="store_true", help="a line for every map of the logs")
    args = parser.parse_args(argv)
    items = args.logs
    if not items:
        sys.path.insert(0, str(ROOT / "src"))
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from dedupe_splits import config_split_dir
        folder = config_split_dir()
        if folder is None or not folder.is_dir():
            sys.exit(f"No split folder ({folder}): name a folder of logs")
        items = [folder]
    try:
        table = read_table(args.table)
    except (OSError, ValueError) as error:
        sys.exit(f"{args.table} could not be read: {error}")
    logs = logs_from(items)
    missing = [log for log in logs if not log.is_file()]
    if missing or not logs:
        sys.exit(f"{len(missing):,} of the {len(logs):,} logs named are not there" if logs else "No log to read")
    start = time.time()
    found, unread = collect(logs, args.workers)
    took = time.time() - start
    verdicts = judged(table, found, args.workers)
    places = sum(version[3] for versions in found.values() for version in versions.values())
    print(f"{len(logs):,} logs, {sum(log.stat().st_size for log in logs) / 2 ** 30:.1f} GB: {places:,} places on "
          f"{len(found):,} maps of {len({zone for zone, _chart in found}):,} zones, read in {took:.0f} s "
          f"by {max(1, args.workers)} workers and judged in {time.time() - start - took:.0f} s")
    for line in unread:
        print(f"  not read: {line}")
    print(f"{args.table.name} of {table.date or 'no date'}, client {table.client or 'not named'}: "
          f"{len(table.maps):,} maps with a size, {len(table.own):,} of them a room's own")
    lines, status = report(verdicts, table, every=args.list)
    print("\n".join(lines))
    return 1 if status or unread else 0


if __name__ == "__main__":
    sys.exit(main())
