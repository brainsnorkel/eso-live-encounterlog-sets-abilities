"""
Re-reading one fight's unit states from disk (issue #214), for a view that
shows the fight paused at a moment: where everyone stood, with their health
and pools. The engine keeps no unit's place for a whole session. It keeps a
locator on each fight's entry (fight_locator), and this module reads that
fight's lines back by it. No Qt, and the engine is never imported.

What it reads. Unit states, and the maps they are drawn on. A state is the
ten fields the log writes for a unit: its id, health, magicka, stamina,
ultimate, werewolf and shield, then its place and heading. They are read
where the engine reads them: the source and target of COMBAT_EVENT,
EFFECT_CHANGED and BEGIN_CAST, and HEALTH_REGEN's unit. Three are skipped.
A target of ``*`` is the source again. Unit id 0 is no unit. The 1/1
placeholder (health 1 of 1 at place 0, 0) is what the log writes for a unit
it knows nothing about. A member far off the map, in another zone or
instance, is kept as written; on_map tells such a place. Casts are not
read. The game hands a cast's track id on to later casts, so a second count
would disagree with the engine's, and the cast rule is the casts step's.

The range. It runs from LEAD_MS before BEGIN_COMBAT to TAIL_MS after
END_COMBAT: the opener's and the waiting hits' window before the fight and
the late-death grace after it (fight_locator). The group fighting on after
END_COMBAT (#162) is not in it, as the fight's clock, deaths and recaps
are not. The locator stores no range. The reader reads back from
the BEGIN_COMBAT line to the first line whose time is start - LEAD_MS or
later. It never reads past the zone's ZONE_CHANGED line, where unit ids
start over, or the session's BEGIN_LOG, and a ZONE_CHANGED met in the
lead-in drops what was read before it. It reads on past END_COMBAT to the
first line later than end + TAIL_MS. It stops early at the next
BEGIN_COMBAT, ZONE_CHANGED, BEGIN_LOG or END_LOG: the next fight's
BEGIN_COMBAT came within the tail in 801 of the 8,932 fights of the 391
split logs. A fight the game
cut in two is read whole, its first END_COMBAT and second BEGIN_COMBAT
included. When the bytes end first, as in a live log, the read ends there
with tail_seen False, and a last line still being written is not read.

Finding and checking the bytes. The places are tried in order: the
reviewed file and the session's splits by its stamp (session_splits),
plain before zipped (a zip's member streams from its start and cannot
seek); the live log among the plain files when the line at the engine's
hint, or its first line, is the session's BEGIN_LOG, else after them all,
since it would be searched back whole; then the archives. In each the
session's BEGIN_LOG is found: at offset 0 in
a split, at the engine's hint in the live log, else by a search back from
the end for its exact token ``,BEGIN_LOG,<unix ms>,``. The offsets are then
checked before they are trusted. That line must be the session's BEGIN_LOG,
the line at the BEGIN_COMBAT offset must be exactly ``<start>,BEGIN_COMBAT``,
and the line at the zone offset a ZONE_CHANGED. A split written before
0.19.0 lacks the lines the parser rejects, a median 7.7 KB before a fight,
so offsets from the live log land late in it, and the split of a session's
later instance (LogSplitter) lacks the ones before it. A place that holds
the session and does not pass is searched by time, before the next place is
tried: a bisection on line times in a plain file (times never go back within
a session), one pass over a zip's member. Up to 0.86.0 the offsets were
tried in every place first; a fight of a session's second instance would
then come out of an archive of the whole log, some GB of it read from the
start, with its own split at hand (the review of PR #621). A fight with no
BEGIN_COMBAT line, in a session that opens mid-fight, is always found by
time. found_by says which way it went.

Who is who. Identity is the engine's, frozen in the locator's unit table;
nothing here works it out again. A unit id at a time names the table row
that lists the id and whose window, since_ms to until_ms with both ends
in, holds the time. The latest arrival wins, so an id the game handed to a
new unit names each unit in turn. All of a row's ids make one track, so a
player back on a new unit id stays one track. An id that names no row at
that time gets an unknown track of its own: anchors, hazards, objects whose
UNIT_ADDED the parser rejects.

Frames. The log's coordinates are fractions of the map last named by a
MAP_CHANGED line. Frame 0 is the map the locator names for the lead-in's
start, and each MAP_CHANGED line in the range starts the next frame, in
file order: states written after the line, even in its millisecond, are of
the new map.

What it keeps. Each track keeps one state a millisecond, the last line of
the millisecond winning (a damage line shows the health after its own
hit), and drops a state equal to the one before, keeping instead when it
was last written (seen). A unit standing still at full pools is written
again and again unchanged, so the time of its state is not when the log
last said where it was: over seven boss fights of Kyne's Aegis and
Sanity's Edge, 25 to 88% of the player-seconds whose state was over a
second old had a line for that player within the second, and every one in
Sanity's Edge's lead-ins did. So a moment's age counts from seen, and a
unit is stale only when no line has written it. The states are packed in
columns: time, place, heading, health, magicka and stamina with their
maxima, ultimate, shield, frame and seen. Each column of all tracks is one
immutable bytes object read through read-only memoryviews, so a result is
cheap to hold and safe to hand from the reading thread to the UI.

The hits (issue #446). Beside the states, every COMBAT_EVENT whose
result the death recap keeps (death_recap.RECAP_RESULTS: damage, heals,
shields, dodges) and whose target is one of the engine's players is kept
(Hits): a target of ``*`` is the source, as for the engine, and a
companion or pet is no player, as the engine's player_of has none. Each
hit keeps its time, which part of the range its line is in (the lead-in,
the fight or the tail: a line in BEGIN_COMBAT's or END_COMBAT's
millisecond is told by its place in the file), the result, damage type,
amount and overflow, cast and ability ids, the source's unit id and row,
the player's row and their health after it. The Fight replay window
builds from them what was hitting and healing a player at any moment, by
the death recap's own rules (death_recap.recap_rows), and names the
abilities from the fight's entry (hit_abilities): the log names an
ability once a session, on a line the read never reaches, and the engine
adds a name met first in the tail to the entry's as the hit comes. A player
whose unit the game added again in the tail is no player here, as every
unit added then is unknown (see the unit table above): the hits on them in
the tail are not kept, though the engine keeps them; none of the 742
deaths below met it.
scripts/check_replay_hits.py checks them against the engine. On 14 splits
of every kind of content (390 fights, 2,549 player rows): every one of
the 742 deaths gave its recap's rows field for field (time, kind, result,
source, ability, amount, overflow, absorbed, health), and every player's
damage taken, absorbed and healing received over the fight equalled the
engine's, as did every player's healing done (the Healing tab's), heals
by their pets in; until the part was kept, heals in BEGIN_COMBAT's or
END_COMBAT's millisecond on the line's other side made 6 of them differ.
The entry named all 13,419 abilities met, the 30 first met in the tail,
after the entry was built, among them. The 784,125 hits took 40 MB beside
137 MB of states, 51 bytes a hit, about 100 KB a fight.

The portals (issue #568, portals). An EFFECT_CHANGED line of an effect
that puts a player in a boss's portal is kept as when each player's row was
inside (FightStates.inside). For the enemies the log has no such line. The
players' hits on each enemy are counted, those of a player who is inside
apart from the rest, and an enemy with more of the first is inside too, for as
long as it is there. An enemy no player in the log hits is not said to be
inside. Measured on nine Cloudrest logs and two of Sunspire:

- The enemies' hits on players say it worse. What an enemy outside left on a
  player ticks on for some seconds after they went in, and a Nocturnal
  Creeper no logged player hit was taken for one inside by that alone.
- The count starts with the fight and not with the first portal. With the
  logger inside the log has no hit from outside, and one late hit on
  Nahviintaas had three pulls take him for one of his own servants. The
  portals add 2 to 4% to a read, most of it this count: 16.3 s for the 70
  fights of three logs without them and 16.8 s with them, 44 ms at most for
  one fight.
- A player who leaves the game inside has no fade: their stay ends with their
  UNIT_REMOVED line, or they were inside still when they came back.
- A hit is counted with how many portal lines its player had by then, and is
  judged when all are read: a player whose first line is the fade was inside
  from the start.

The explosions of Tideborn Taleria's Deluge (issue #605, deluge) are worked out
from the same lines as the engine's finding, and so are the same
(FightStates.deluge).

The buffs (issue #678, replay_buffs). Most of the group's buffs have no row
on the fight's timeline, so each buff of replay_buffs.READ is read back from
the EFFECT_CHANGED lines on the fight's players (FightStates.buffs): who had
it, from whom and for how long, in ms into the fight and clipped to it. The
lines are kept as they pass and worked out at the end by the engine's own
tracker (effect_rules.EffectTracker), one rule on the group a buff, so that
recasts, refreshes, missing fades, deaths and removals go by one set of
rules. What a pet or a companion gave is its owner's, also once it is gone;
a giver who is nobody's is "".

- The lead-in is read for what it says of the pull, and shows nothing itself.
- A copy gained before the range has no GAINED in it. A giver whose first line
  is a fade had a copy on that player from the range's start. One whose
  first line is a refresh is taken to have had one only if that is the very
  first line of the buff on the player and no other giver's fade says the
  same: the game writes a new giver's cast as a refresh while another's copy
  is up, and the engine passes it over. Taking every such refresh for a copy
  gave 0.14% of the time to players without the buff in two logs, and none
  with this rule. Nothing is said of a player who came or left in the range
  before the line.
- A fade in the tail counts for that too: the copy was up all through.
- A fade that names no unit (unit 0) tells of such a copy only as the first
  line of the buff on that player. After another giver's line it is the end
  of that giver's copy, which the game also writes so, and the tracker ends
  every copy at it. Taken for a copy of nobody's, it gave one Sunspire log
  766 player-seconds of Major Protection that the engine does not have,
  against 958 that it has (the review of the pull request, on a log not
  among the 12). With the rule, eight other Sunspire logs have nothing too
  much, and the three of them read both ways miss nothing more for it.

scripts/check_replay_buffs.py holds them against the engine with the same
buffs as rules. It was run with all 30 buffs of replay_buffs.BUFFS, on 12
splits of October to December 2026 (nine trials, a dungeon, an arena and an
Infinite Archive run; 327 fights), and four of them were left out of what is
read for what it showed (replay_buffs.NOT_READ). In player-seconds over the
30 buffs, 1,145,774 of them by the engine:

- Who has it: 4.8% is missed (55,332 s) and 0.01% is too much. All but about
  100 s of the miss is the range's limit: a copy gained before it and not
  written again in it is not known. Those are effects that stand for minutes:
  37% of Minor Protection, 27% of Lucent Echoes (a row of the timeline by
  default), 18% of Major Brutality, 11% of Aura of Pride, 8.4% of Minor
  Courage, 7.1% of Minor Force; Major Protection misses 2.2%, Major Resolve
  1.8%, and 11 of the 30 nothing. By log it is 3 to 7% in the trials, 9% in
  the dungeon and 13 to 14% in the arena and the Archive, whose fights are
  short. Without the copies told by their first lines it would be 7.7%. The
  PLAYER_INFO lines at the pull name only Lucent Echoes of these (12% of what
  two logs missed), and no giver, so they are not read for it. A player who
  has a buff for the whole fight and is shown without it is the wrong answer
  to what the replay is asked, so the four that miss over a tenth are not
  read: Minor Protection, Lucent Echoes, Major Brutality and Aura of Pride.
  The 26 that are read miss 1.8% (17,348 of 985,910 s).
- From whom: 2.6% of the time is another giver's than the engine's (2.1%
  for the 26 read), 24% for Minor Courage and 11% for Major Brutality and
  Minor Protection. Of the copies up at the pull that a fade told of, the
  engine has the same giver for 2,766 of 2,803; of those a refresh told of,
  for 247 of 505. In the rest the engine still holds an older giver's copy,
  from before the range, which the refreshes of the one named here came on
  top of.
- How long a copy of an id can last, by which the tracker ends one whose
  fade was missed, is learnt here from the range as it is read and not from
  the log. Learning it from the whole range first would win 31 s.
- No fight of the 12 logs began within 10 s of its zone's line, which drops
  the lead-in's buffs with the rest; the engine keeps a player's.

The 26 make a read 17% longer, 12.9 s to 15.0 s for the 327 fights, far more
than the portals: in three trials one line in six was of such a buff (of the
30), and about two thirds of the time goes to the tracker once the lines are
read. For the 40 boss fights of 30 s or more with ten or more players the
median went from 168 to 210 ms, and the longest from 516 to 682. Leaving the
four out won nothing that could be measured. What would: not reading a buff
the fight's timeline has a row for (replay_buffs.choices takes the row), about
45% of the buffs' lines in three trials with the default rules. It is not
done.

Measured on the 21-split sample (846 MB, 545 fights;
scripts/check_fight_reread.py). The offsets held in all 545 fights, and
with every offset spoiled by 13 bytes all 545 were found by time with
identical states. Of 17,167 tracks built from the engine's own fields and
identity at each line, 17,154 were byte-identical. The other 13, in 8
fights, held 49 states of companions the engine had not yet linked to their
owner, which the table already names. Of 7.71 million state occurrences
the table named the engine's unit for all but those 49, and the owner for
all but 824 (0.011%): pets after their owner field dropped to 0, which the
table keeps and the engine forgets. A state costs 48 bytes, against 441 as
tuples; a 12-player boss fight's result was a median 609 KB, 2.2 MB at
most (46,368 states), and with the hits it is 823 KB and 3.3 MB. Every
fight of three splits zipped as split retention zips them read the same
from the zip, by offset and by time.

Read alone from its split, a 12-player boss fight took a median 95 ms by
offset (p90 229 ms, at most 402 ms for a 316 s Lord Falgravn kill) and 145
ms by time. Keeping the hits made those 115 ms (p90 280 ms, at most 490)
and 172 ms, measured on the 20 of the sample's splits still on disk: the
one gone, of Vateshran Hollows, is a solo arena, with no 12-player fight.
The figures that follow are from before the hits. That kill took 396 ms
from a two-session live log with the hint, 455 ms without it, and 643 ms from its zip, whose member streams from
its start to the fight 92 MB in. Reading in 4 MB chunks needs at most 19 MB
from a plain file and 27 MB from a zip. RereadRunner reads on a thread of
its own, not the review's, whose one job can run for minutes, and a cancel
is seen between chunks.
"""

from __future__ import annotations

import contextlib
import csv
import os
import threading
import zipfile
import zlib
from array import array
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NamedTuple

import deluge
import log_open
import portals
import replay_buffs
import session_splits
from death_recap import DEATH_RESULTS, KILLING_HIT_RESULTS, RECAP_RESULTS
from effect_rules import MERGE_GAP_MS, SOURCE_IDS, EffectTracker, Rule
from eso_log_structures import plain_line
from fight_locator import (
    BOSS,
    ENEMY,
    GROUP,
    LEAD_MS,
    PLAYER,
    SELF,
    TAIL_MS,
    FightLocator,
    FightUnit,
    MapFrame,
)

# A coordinate further than this outside 0..1 is not on its map: a member
# in another zone or instance, written as far fractions of this map
FAR_LIMIT = 4.0
# Bytes read at a time forward (a cancel is seen between them), back from
# BEGIN_COMBAT for the lead-in, and when searching or skipping
CHUNK = 4 << 20
BACK_CHUNK = 256 << 10
SCAN_CHUNK = 1 << 20
# Frame 0 when the locator names no map for the lead-in's start
UNKNOWN_MAP = MapFrame("", "", "")
# Every track's columns: (name, array typecode). *seen* is the time of the
# last line that wrote the state, its own or a repeat (see the module)
STATE_COLUMNS = (("t", "i"), ("x", "f"), ("y", "f"), ("heading", "f"), ("health", "i"),
                 ("health_max", "i"), ("magicka", "i"), ("magicka_max", "i"),
                 ("stamina", "i"), ("stamina_max", "i"), ("ultimate", "h"), ("shield", "i"),
                 ("frame", "H"), ("seen", "i"))
# The hits and heals on players kept beside the states (see the module):
# (name, array typecode). *result* is an index into HIT_RESULTS and
# *damage_type* into Hits.damage_types; *source* is the raw unit id that
# did it, *source_row* its track's row (-1 for unit 0); *target* the
# player's row; *health* the player's after it; *part* LEAD, FIGHT or
# TAIL, which part of the range its line is in (see the module)
HIT_COLUMNS = (("t", "i"), ("part", "B"), ("result", "B"), ("damage_type", "B"), ("hit", "i"),
               ("overflow", "i"), ("cast", "q"), ("ability", "i"), ("source", "q"),
               ("source_row", "i"), ("target", "i"), ("health", "i"), ("health_max", "i"))
HIT_NAMES = tuple(name for name, _code in HIT_COLUMNS)
# Every result the death recap keeps (death_recap.RECAP_RESULTS), coded
HIT_RESULTS = tuple(sorted(RECAP_RESULTS))
_HIT_CODES = {name.encode("ascii"): code for code, name in enumerate(HIT_RESULTS)}
# The table rows a hit on whom is kept: the engine's players (its
# player_of), not their companions or pets
PLAYER_KINDS = frozenset({SELF, GROUP, PLAYER})
# Why a place did not give the fight
NOT_HERE = "session not in the file"
STALE = "offsets do not hold"
NO_BEGIN = "fight has no BEGIN_COMBAT line"
NO_FIGHT = "fight not found by time in the session"
NOT_KNOWN = "session not known (no BEGIN_LOG seen)"

_FOREVER = 1 << 62
_ZERO = b"0.0000"
_LEAD, _FIGHT, _TAIL = LEAD, FIGHT, TAIL = 0, 1, 2
_PORTALS = frozenset(b"%d" % ability for ability in portals.PORTALS)
_DELUGES = frozenset(b"%d" % ability for ability in deluge.MARKS)
_ERUPTIONS = frozenset(b"%d" % ability for ability in deluge.EXPLOSIONS)
_FOES = frozenset({BOSS, ENEMY})
_NEVER_IN = ((0, False),)   # a unit's portal lines when it has none
_DAMAGE = frozenset(result.encode("ascii") for result in KILLING_HIT_RESULTS)
# The buffs read back (see the module): each a rule on the group, as the
# engine's tracker takes them, and the ids whose lines are kept, a buff's own
# and those whose fade ends a copy of it
_BUFF_RULES = [Rule(name, frozenset(map(str, ids))) for name, ids, _icon in replay_buffs.READ]
_BUFF_IDS = frozenset(b"%d" % ability for _name, ids, _icon in replay_buffs.READ for ability in ids)
_BUFF_LINES = _BUFF_IDS | {source.encode("ascii") for ability in _BUFF_IDS
                           for source in SOURCE_IDS.get(ability.decode("ascii"), ())}
# Every effect whose lines are read for more than the states in them
_WATCHED = _BUFF_LINES | _PORTALS | _DELUGES
_DEATHS = frozenset(result.encode("ascii") for result in DEATH_RESULTS)
_DIED, _REMOVED, _ADDED = b"DIED", b"REMOVED", b"ADDED"

# One state of a track, a row of STATE_COLUMNS
State = NamedTuple("State", [(name, float if code == "f" else int)
                             for name, code in STATE_COLUMNS])


class Cancelled(Exception):
    """The read was asked to stop."""


class NotOnDisk(Exception):
    """No place gave the fight; *reasons*: (place, why) for each tried."""

    def __init__(self, reasons: Sequence[tuple]):
        self.reasons = tuple(reasons)
        super().__init__("; ".join(f"{place.kind} {place.path.name}: {why}"
                                   for place, why in self.reasons) or "no place to read")


class _Stale(Exception):
    """A zip's BEGIN_COMBAT line was not at its offset."""


class Place(NamedTuple):
    """A file that may hold the fight: *kind* 'review', 'split', 'live' or
    'archive'; *member* a zip's log (its only one when None); *hint* the
    session's BEGIN_LOG offset in it, when known."""
    path: Path
    kind: str
    member: str | None = None
    hint: int | None = None


def places_for(locator: FightLocator, *, reviewed=None, member: str | None = None,
               split_dir=None, live_log=None, archives: Sequence = ()) -> list[Place]:
    """The places to try for the fight (see the module for their order):
    the reviewed file (with its zip *member*), the session's splits in
    *split_dir* by its stamp, those of the part of the session the fight is
    in (the whole one first), the live log and the
    archives (``Encounter-*.zip``)."""
    hint = locator.session_offset
    found = [Place(Path(reviewed), "review", member, hint)] if reviewed else []
    if split_dir is not None and locator.session_stamp:
        (session,) = session_splits.splits_holding(
            [(locator.session_stamp, locator.start_ms)], split_dir)
        found += [Place(split.path, "split", None, 0) for split in session.files]
    if live_log:
        found.append(Place(Path(live_log), "live", None, hint))
    found += [Place(Path(path), "archive", None, hint) for path in archives]
    unique: dict = {}
    for place in found:
        unique.setdefault((os.path.normcase(os.path.abspath(place.path)), place.member), place)

    def rank(place: Place) -> int:
        zipped = log_open.is_zip(place.path)
        if place.kind in ("review", "split"):
            return 1 if zipped else 0
        return 0 if not zipped and _holds_at_hint(place, locator.session_epoch_ms) else 2

    return sorted(unique.values(), key=rank)


def _holds_at_hint(place: Place, epoch: int | None) -> bool:
    """Whether a plain file's line at the place's hint, or its first line,
    is the session's BEGIN_LOG: two short reads, where a miss would cost a
    search back through the whole file."""
    if epoch is None:
        return False
    try:
        with open(place.path, "rb") as f:
            return any(_is_session(_line_at(f, at), epoch)
                       for at in dict.fromkeys((place.hint, 0)) if at is not None)
    except OSError:
        return False


def on_map(x: float, y: float) -> bool:
    """Whether a place can be drawn on its frame (see FAR_LIMIT)."""
    return -FAR_LIMIT <= x <= 1 + FAR_LIMIT and -FAR_LIMIT <= y <= 1 + FAR_LIMIT


# ------------------------------------------------------------ the result --

class _Table:
    """The unit table's ids, as bytes, to their rows' (since, until, row)."""

    def __init__(self, units: Sequence[FightUnit]):
        rows: dict[bytes, list] = {}
        for index, unit in enumerate(units):
            window = (-_FOREVER if unit.since_ms is None else unit.since_ms,
                      _FOREVER if unit.until_ms is None else unit.until_ms, index)
            for unit_id in unit.ids:
                rows.setdefault(str(unit_id).encode("ascii", "replace"), []).append(window)
        # Most ids name one row: one lookup and its window
        self.single = {uid: found[0] for uid, found in rows.items() if len(found) == 1}
        self.rows = rows

    def row(self, uid: bytes, t: int) -> int | None:
        """The row *uid* names at *t*, None when none does."""
        best = None
        for since, until, index in self.rows.get(uid, ()):
            if since <= t <= until and (best is None or since >= best[0]):
                best = (since, index)
        return None if best is None else best[1]


class Track:
    """One unit's states: *unit* its FightUnit row (None for an unknown
    unit), *ids* the unit ids it holds, and a read-only memoryview for each
    of STATE_COLUMNS (track.t, track.x, ...)."""
    __slots__ = ("_columns", "_hi", "_lo", "_row", "ids", "unit")

    def __init__(self, unit, ids, row, columns, lo, hi):
        self.unit, self.ids, self._row = unit, ids, row
        self._columns, self._lo, self._hi = columns, lo, hi

    def __len__(self) -> int:
        return self._hi - self._lo

    def at(self, t_ms: int) -> int:
        """The index of the last state at or before *t_ms*, -1 if none."""
        return bisect_right(self.t, t_ms) - 1

    def row(self, index: int) -> State:
        if not 0 <= index < len(self):
            raise IndexError(index)
        return State(*(self._columns[name][self._lo + index] for name, _code in STATE_COLUMNS))


for _name, _code in STATE_COLUMNS:
    setattr(Track, _name, property(lambda self, name=_name: self._columns[name][self._lo:self._hi]))


class FightStates:
    """A fight re-read, immutable. *tracks*: one per table row that has
    states, in the table's order, then the unknown units by first sight;
    *frames*: a MapFrame per frame index; *found_by*: 'offset' or 'scan';
    *source*: the file read; *range_start_ms*: the time of the range's
    first line; *tail_seen*: whether the read ended at the tail's end
    rather than the bytes'; *hits*: the hits and heals on its players
    (Hits); *portal*: when each row was in a boss's portal, {row: ((from,
    to), ...)}, for an enemy inside its whole time (see the module);
    *deluge*: the explosions of Taleria's Deluge whose player is certain
    (deluge.Explosion, each unit the FightUnit.key of its row); *buffs*:
    the buffs of replay_buffs.BUFFS read back from the fight's lines
    (replay_buffs.Buff, issue #678)."""

    def __init__(self, locator, table, tracks, columns, frames, **about):
        self.locator, self.start_ms, self.end_ms = locator, locator.start_ms, locator.end_ms
        self.tracks, self.frames = tuple(tracks), tuple(frames)
        self.found_by = self.source = self.range_start_ms = self.tail_seen = self.hits = None
        self.lines = self.skipped = self.bytes_read = 0
        self.portal: dict = {}
        self.deluge: tuple = ()
        self.buffs: tuple = ()
        self.__dict__.update(about)
        self._table, self._columns = table, columns
        self._by_row = {track._row: track for track in self.tracks if track._row >= 0}
        self._unknown = {track.ids[0].encode("ascii", "replace"): track
                         for track in self.tracks if track._row < 0}

    @property
    def state_count(self) -> int:
        return len(self._columns["t"])

    def track_of(self, unit_id, t_ms: int | None = None) -> Track | None:
        """The track *unit_id* is part of at *t_ms* (see the module); with
        no time, that of the latest-arriving row naming it that has
        states, else its unknown track; None when it has no states."""
        uid = str(unit_id).encode("ascii", "replace")
        if t_ms is not None:
            row = self._table.row(uid, t_ms)
            return self._unknown.get(uid) if row is None else self._by_row.get(row)
        held = [(since, index) for since, _until, index in self._table.rows.get(uid, ())
                if index in self._by_row]
        return self._by_row[max(held)[1]] if held else self._unknown.get(uid)

    def inside(self, track: Track, t_ms: int) -> bool:
        """Whether the unit of *track* is in a boss's portal at *t_ms*."""
        return any(since <= t_ms < until for since, until in self.portal.get(track._row, ()))

    def moment(self, t_ms: int) -> list[tuple[Track, State, int]]:
        """(track, its last state at or before *t_ms*, the ms since a line
        last wrote that state, 0 when one wrote it at or after *t_ms*) for
        each track that has one."""
        found = []
        for track in self.tracks:
            index = track.at(t_ms)
            if index >= 0:
                state = track.row(index)
                found.append((track, state, t_ms - min(state.seen, t_ms)))
        return found

    def nbytes(self) -> int:
        """The bytes of every column, the hits' with them."""
        return (sum(view.nbytes for view in self._columns.values())
                + (self.hits.nbytes() if self.hits is not None else 0))


# ------------------------------------------------------------ extraction --

class Hits:
    """The hits and heals on the fight's players, immutable: a read-only
    memoryview for each of HIT_COLUMNS (hits.column('t'), ...), grouped by
    the player hit and in file order within each."""
    __slots__ = ("_by_target", "_columns", "damage_types")

    def __init__(self, columns, by_target, damage_types):
        self._columns, self._by_target = columns, by_target
        self.damage_types = damage_types

    def __len__(self) -> int:
        return len(self._columns["t"])

    def column(self, name: str) -> memoryview:
        return self._columns[name]

    def span(self, target: int, from_ms: int, to_ms: int) -> range:
        """The indices of the hits on the player of row *target* from
        *from_ms* to *to_ms*, both ends in."""
        lo, hi = self._by_target.get(target, (0, 0))
        t = self._columns["t"]
        return range(bisect_left(t, from_ms, lo, hi), bisect_right(t, to_ms, lo, hi))

    def events(self, target: int, from_ms: int, to_ms: int) -> list[tuple]:
        """The hits on the player of row *target* from *from_ms* to
        *to_ms*, each as death_recap's recorder keeps an event:
        (time, result, hit, overflow, cast, ability, source unit id,
        'health/max', damage type, False). All but the time are strings,
        as the log's fields are."""
        c, types = self._columns, self.damage_types
        return [(c["t"][k], HIT_RESULTS[c["result"][k]], str(c["hit"][k]), str(c["overflow"][k]),
                 str(c["cast"][k]), str(c["ability"][k]), str(c["source"][k]),
                 f"{c['health'][k]}/{c['health_max'][k]}", types[c["damage_type"][k]], False)
                for k in self.span(target, from_ms, to_ms)]

    def nbytes(self) -> int:
        return sum(view.nbytes for view in self._columns.values())


class _Builder:
    """A track's columns as read, and its state waiting for the rest of its
    millisecond: [t, frame, the nine raw fields after the unit id, the time
    of the last line that wrote it]."""
    __slots__ = ("columns", "last", "pending")

    def __init__(self):
        self.pending = self.last = None
        self.columns = [array(code) for _name, code in STATE_COLUMNS]


def _append(builder: _Builder, pending: list) -> bool:
    """Append *pending* unless it equals the last state, which then was
    seen as late as it was; False when its fields do not parse."""
    t, frame, raw, seen = pending
    columns = builder.columns
    if builder.last == (frame, raw):
        columns[-1][-1] = max(columns[-1][-1], seen)
        return True
    size = len(columns[0])
    try:
        hp, _, hp_max = raw[0].partition(b"/")
        mg, _, mg_max = raw[1].partition(b"/")
        st, _, st_max = raw[2].partition(b"/")
        for column, value in zip(columns, (
                t, float(raw[6]), float(raw[7]), float(raw[8]), int(hp), int(hp_max or 0),
                int(mg), int(mg_max or 0), int(st), int(st_max or 0),
                int(raw[3].partition(b"/")[0]), int(raw[5]), frame, seen)):
            column.append(value)
    except (ValueError, IndexError, OverflowError):
        for column in columns:
            del column[size:]
        return False
    builder.last = (frame, raw)
    return True


class _Text(dict):
    """A line's fields as text, each decoded once."""

    def __missing__(self, field: bytes) -> str:
        text = self[field] = field.decode("ascii", "replace")
        return text


class _Names:
    """The players' names by the unit ids a buff's lines name."""

    def __init__(self, locator: FightLocator, table: _Table):
        players = {unit.key: unit.name for unit in locator.units if unit.kind in PLAYER_KINDS}
        self.rows = {uid.decode("ascii", "replace"): found for uid, found in table.rows.items()}
        self.names = [unit.name if unit.kind in PLAYER_KINDS else players.get(unit.owner, "")
                      for unit in locator.units]

    def player(self, unit_id: str, t: int) -> str:
        """The player *unit_id* is at *t*, or is a pet or a companion of; ''
        for any other unit. One that has left is who it was: what a pet gave
        outlasts it."""
        rows = self.rows.get(unit_id) if unit_id != "0" else None
        if not rows:
            return ""
        if len(rows) > 1:
            rows = [max(rows, key=lambda row: (row[0] <= t, row[0] if row[0] <= t else -row[0]))]
        return self.names[rows[0][2]]


class _Extractor:
    """Reads the range from whole lines fed in file order: the lead-in up
    to the fight's BEGIN_COMBAT line (or, with none, its start time), the
    fight up to its END_COMBAT line, then the tail."""

    def __init__(self, locator: FightLocator, table: _Table):
        self.locator, self.table, self.rows = locator, table, len(locator.units)
        self.begin = None if locator.begin_offset is None else b"%d" % locator.start_ms
        self.end = b"%d" % locator.end_ms
        self.phase = _LEAD
        self.done = self.tail_seen = False
        self.lines = self.skipped = 0
        self.range_start_ms = None
        self.frames = [locator.map_at_lead or UNKNOWN_MAP]
        self.builders: dict = {}
        self.unknown: dict = {}
        self.tail_added: set = set()  # unit ids added after END_COMBAT
        # The hits on players (HIT_COLUMNS), and the damage types' codes
        self.hits = [array(code) for _name, code in HIT_COLUMNS]
        self.damage_types: dict[bytes, int] = {}
        self.players = frozenset(index for index, unit in enumerate(locator.units)
                                 if unit.kind in PLAYER_KINDS)
        # Who the portals' effects are put on and taken off, and the hits of
        # each player on each enemy, by how many of those lines came before
        self.portal_events: dict[int, list] = {}
        self.portal_hits: Counter = Counter()
        self.deluge = deluge.Deluge()
        self.foes = frozenset(index for index, unit in enumerate(locator.units) if unit.kind in _FOES)
        # The lines of the buffs on players, (time, change, cast, player,
        # ability, source), with the players' deaths, removals and arrivals
        # among them, and how many came before END_COMBAT
        self.buff_lines: list[tuple] = []
        self.buff_end: int | None = None

    def feed(self, data: bytes) -> bool:
        """The whole lines in *data*; False once the range is over."""
        if self.done:
            return False
        single, resolve, rows = self.table.single, self.table.row, self.rows
        builders, unknown, frame = self.builders, self.unknown, len(self.frames) - 1
        tail_added = self.tail_added
        phase, first_ms, begin, end = self.phase, self.range_start_ms, self.begin, self.end
        start_ms, stop_after = self.locator.start_ms, self.locator.end_ms + TAIL_MS
        lines = data.splitlines()
        hits, players, damage_types = self.hits, self.players, self.damage_types
        portal_events, portal_hits, foes = self.portal_events, self.portal_hits, self.foes
        buff_lines = self.buff_lines

        def index_of(uid, t):
            hit = None if uid in tail_added else single.get(uid)
            if hit is not None and hit[0] <= t <= hit[1]:
                return hit[2]
            index = None if uid in tail_added else resolve(uid, t)
            if index is None:
                index = unknown.get(uid)
                if index is None:
                    index = unknown[uid] = rows + len(unknown)
            return index

        def on_player(t, parts, code):
            # The player hit: the target, or the source for a target of *
            at = 19 if len(parts) >= 29 and parts[19] != b"*" else 9
            target = index_of(parts[at], t)
            if target not in players:
                return
            source = parts[9]
            try:
                health, _, health_max = parts[at + 1].partition(b"/")
                values = (t, phase, code, damage_types.setdefault(parts[3], len(damage_types)),
                          int(parts[5]), int(parts[6]), int(parts[7]), int(parts[8]),
                          int(source), -1 if source == b"0" else index_of(source, t), target,
                          int(health), int(health_max or 0))
            except (ValueError, IndexError, OverflowError):
                self.skipped += 1
                return
            for column, value in zip(hits, values):
                column.append(value)

        def portal(t, parts):
            uid = parts[16] if parts[16] != b"*" else parts[6]
            index = index_of(uid, t)
            if index in players:
                portal_events.setdefault(index, []).append((t, parts[2] != b"FADED"))

        def drowned(t, cast, uid, x, y, result=""):
            index = index_of(uid, t)
            if index in players:
                with contextlib.suppress(ValueError):
                    self.deluge.line(t, cast, index, float(x), float(y), result)

        def across(t, source, target):
            player, foe = index_of(source, t), index_of(target, t)
            if player in players and foe in foes:
                portal_hits[foe, player, len(portal_events.get(player, ()))] += 1

        def state(t, parts, at):
            uid = parts[at]
            raw = parts[at + 1:at + 10]
            if uid == b"0" or (raw[0] == b"1/1" and raw[6] == _ZERO and raw[7] == _ZERO):
                return
            index = index_of(uid, t)
            b = builders.get(index)
            if b is None:
                b = builders[index] = _Builder()
            pending = b.pending
            if pending is None:
                b.pending = [t, frame, raw, t]
            elif pending[1] != frame or raw != pending[2]:
                if pending[0] == t and pending[1] == frame:
                    pending[2], pending[3] = raw, t
                else:
                    if not _append(b, pending):
                        self.skipped += 1
                    b.pending = [t, frame, raw, t]
            else:
                pending[3] = t  # the same state written again

        for line in lines:
            parts = line.split(b",")
            head = parts[0]
            if not head.isdigit() or len(parts) < 2:
                self.skipped += bool(line)
                continue
            t = int(head)
            if t > stop_after:
                self.done = self.tail_seen = True
                break
            if first_ms is None:
                first_ms = t
            if phase == _LEAD and begin is None and t >= start_ms:
                phase = _FIGHT
            kind = parts[1]
            if kind == b"COMBAT_EVENT":
                if len(parts) >= 19:
                    state(t, parts, 9)
                if len(parts) >= 29 and parts[19] != b"*":
                    state(t, parts, 19)
                # As the engine's recap: a target field (19, '*' or a state)
                code = _HIT_CODES.get(parts[2]) if len(parts) >= 20 else None
                if code is not None:
                    on_player(t, parts, code)
                elif parts[2] in _DEATHS and len(parts) >= 20:
                    # As the engine: the target dies, or the source with none
                    uid = parts[19] if parts[-1] != b"*" else parts[9]
                    if index_of(uid, t) in players:
                        buff_lines.append((t, _DIED, b"", uid, b"", b""))
                if len(parts) >= 29 and parts[2] in _DAMAGE and parts[19] != b"*":
                    across(t, parts[9], parts[19])
                if len(parts) >= 29 and parts[8] in _ERUPTIONS:
                    drowned(t, parts[7], parts[19], parts[26], parts[27], parts[2].decode("ascii", "replace"))
            elif kind == b"EFFECT_CHANGED" or kind == b"BEGIN_CAST":
                if len(parts) >= 17 and parts[5] in _WATCHED and kind == b"EFFECT_CHANGED":
                    ability = parts[5]
                    if ability in _BUFF_LINES:
                        uid = parts[16] if parts[16] != b"*" else parts[6]
                        if index_of(uid, t) in players:
                            buff_lines.append((t, parts[2], parts[4], uid, ability, parts[6]))
                    if ability in _PORTALS:
                        portal(t, parts)
                    if ability in _DELUGES and len(parts) >= 26 and parts[2] in (b"GAINED", b"FADED"):
                        drowned(t, parts[4], parts[16], parts[23], parts[24],
                                "" if parts[2] == b"FADED" else "GAINED")
                if len(parts) >= 16:
                    state(t, parts, 6)
                if len(parts) >= 26 and parts[16] != b"*":
                    state(t, parts, 16)
            elif kind == b"HEALTH_REGEN":
                if len(parts) >= 13:
                    state(t, parts, 3)
            elif kind == b"MAP_CHANGED":
                fields = next(csv.reader([plain_line(line.decode("utf-8", "replace"))]))
                self.frames.append(MapFrame(*(fields[2:5] + ["", "", ""])[:3]))
                frame = len(self.frames) - 1
            elif kind == b"BEGIN_COMBAT":
                if phase == _LEAD and head == begin:
                    phase = _FIGHT
                elif phase == _TAIL:
                    self.done = self.tail_seen = True
                    break
            elif kind == b"END_COMBAT":
                if phase == _FIGHT and head == end:
                    phase = _TAIL
                    self.buff_end = len(buff_lines)
            elif kind == b"UNIT_REMOVED":
                # Out of the portal with it: no fade is written then, nor
                # for the buffs on it
                gone = resolve(parts[2], t) if len(parts) > 2 and parts[2] not in tail_added else None
                if gone in players:
                    buff_lines.append((t, _REMOVED, b"", parts[2], b"", b""))
                if portal_events.get(gone, _NEVER_IN)[-1][1]:
                    portal_events[gone].append((t, False))
            elif kind == b"UNIT_ADDED":
                # The table was frozen at END_COMBAT: a unit added in the
                # tail is not in it, though its id may be one a row names
                # (a unit id handed out again), so it reads as unknown
                if phase == _TAIL and len(parts) > 2:
                    tail_added.add(parts[2])
                elif len(parts) > 3 and parts[3] == b"PLAYER":
                    buff_lines.append((t, _ADDED, b"", parts[2], b"", b""))
            elif kind == b"ZONE_CHANGED" and phase == _LEAD:
                # The lead-in crossed into this zone: what came before it
                # is the zone before's, whose unit ids start over here
                self.frames = [UNKNOWN_MAP]
                builders, unknown = self.builders, self.unknown = {}, {}
                for column in (*hits, buff_lines):
                    del column[:]
                self.deluge = deluge.Deluge()
                frame, first_ms = 0, t
            elif kind in (b"ZONE_CHANGED", b"BEGIN_LOG", b"END_LOG") and not (
                    kind == b"BEGIN_LOG" and self.lines == 0 and line is lines[0]):
                # The session's own BEGIN_LOG may open the range; another
                # session or zone ends it (in the lead-in: no fight here)
                self.done = self.tail_seen = True
                break
        self.phase, self.range_start_ms = phase, first_ms
        self.lines += len(lines)
        return not self.done

    def _hits(self) -> Hits:
        """The hits read, grouped by the player hit, frozen."""
        target = self.hits[HIT_NAMES.index("target")]
        order = sorted(range(len(target)), key=target.__getitem__)   # stable: file order kept
        by_target: dict[int, tuple[int, int]] = {}
        for at, k in enumerate(order):
            lo, _hi = by_target.get(target[k], (at, at))
            by_target[target[k]] = (lo, at + 1)
        frozen = {}
        for (name, code), column in zip(HIT_COLUMNS, self.hits):
            frozen[name] = memoryview(array(code, [column[k] for k in order]).tobytes()).cast(code)
        types = [""] * len(self.damage_types)
        for name, code in self.damage_types.items():
            types[code] = name.decode("ascii", "replace")
        return Hits(frozen, by_target, tuple(types))

    def _portal(self) -> dict:
        """When each row was in a boss's portal (see the module)."""
        if not self.portal_events:
            return {}
        first, last = self.range_start_ms or 0, self.locator.end_ms + TAIL_MS + 1
        found = {row: portals.stays(events, first, last) for row, events in self.portal_events.items()}
        balance: Counter = Counter()   # an enemy's hits from inside less those from outside
        for (foe, player, before), hits in self.portal_hits.items():
            balance[foe] += hits if portals.on_after(self.portal_events.get(player, ()), before) else -hits
        found.update((foe, ((first, last),)) for foe, more in balance.items() if more > 0)
        return found

    def _buffs(self) -> tuple:
        """The buffs on the players and who gave them (see the module)."""
        start, end = self.locator.start_ms, self.locator.end_ms
        text, who = _Text(), _Names(self.locator, self.table)
        tracker = EffectTracker(_BUFF_RULES)
        for target, ability, source in self._before():
            tracker.record("GAINED", text[ability], text[target], 1, min(self.range_start_ms, start),
                           GROUP, text[source])
        record = tracker.record
        for t, how, cast, target, ability, source in self.buff_lines[:self.buff_end]:
            if ability:
                record(text[how], text[ability], text[target], 1, t, GROUP, text[source], text[cast])
            elif how == _REMOVED:
                tracker.forget_unit(text[target], t)
            elif how == _DIED:
                tracker.player_died(text[target])
        found = []
        for index, (name, _ids, icon) in enumerate(replay_buffs.READ):
            # One bar for a giver's copies on a player, whichever id or pet
            # of theirs each is from, as the strip's (effect_rules._bars)
            bars: dict[tuple, list] = {}
            for since, until, _stacks, target, _kind, source in tracker.spans_in(index, start, end):
                own = bars.setdefault((who.player(target, since), who.player(source, since)), [])
                if own and since - own[-1][1] <= MERGE_GAP_MS:
                    own[-1][1] = max(own[-1][1], until)
                else:
                    own.append([since, until])
            if bars:
                found.append(replay_buffs.Buff(name, icon, tuple(sorted(
                    (replay_buffs.Held(*names, since - start, until - start)
                     for names, own in bars.items() for since, until in own),
                    key=lambda held: held.start_ms)), False))
        return tuple(found)

    def _before(self) -> list[tuple]:
        """The copies that were up as the range began, as the first lines of
        each effect on each player tell (see the module): (player's unit id,
        ability, source)."""
        seen: set[tuple] = set()          # every line's player, ability and source
        led: set[tuple] = set()           # every line's player and ability
        faded: dict[tuple, list] = {}     # (player, ability) -> the sources whose first line is a fade
        updated: dict[tuple, bytes] = {}  # -> the source of its very first line, when that is a refresh
        came: set[bytes] = set()          # the players who came or left in the range
        for line in self.buff_lines:
            copy = line[3:]
            if copy in seen:
                continue
            how, target = line[1], line[3]
            if how == _DIED:
                continue
            seen.add(copy)
            if how == _REMOVED or how == _ADDED:
                came.add(target)
            elif target not in came and copy[1] in _BUFF_IDS:
                on = copy[:2]
                if how == b"FADED":
                    # Unit 0's fade after another's line ends that one's copy
                    # (effect_rules.copy_change): no copy of nobody's
                    if copy[2] != b"0" or on not in led:
                        faded.setdefault(on, []).append(copy[2])
                elif how == b"UPDATED" and on not in led:
                    updated[on] = copy[2]
                led.add(on)
        for on, source in updated.items():
            faded.setdefault(on, [source])
        return [(*on, source) for on, sources in faded.items() for source in sources]

    def _explosions(self) -> tuple:
        def keys(rows):
            return tuple(self.locator.units[row].key for row in rows)
        return tuple(each._replace(unit=keys((each.unit,))[0], hit=keys(each.hit), killed=keys(each.killed),
                                   shared=keys(each.shared)) for each in self.deluge.explosions())

    def finish(self, **about) -> FightStates:
        """The states read, frozen."""
        columns = {name: array(code) for name, code in STATE_COLUMNS}
        ids_of = {index: uid.decode("ascii", "replace") for uid, index in self.unknown.items()}
        tracks = []
        for index in sorted(self.builders):
            b = self.builders[index]
            if b.pending is not None and not _append(b, b.pending):
                self.skipped += 1
            if b.columns[0]:
                lo = len(columns["t"])
                for (name, _code), column in zip(STATE_COLUMNS, b.columns):
                    columns[name].extend(column)
                unit = self.locator.units[index] if index < self.rows else None
                tracks.append((unit, tuple(unit.ids) if unit else (ids_of[index],),
                               index if unit else -1, lo, len(columns["t"])))
        frozen = {name: memoryview(column.tobytes()).cast(column.typecode)
                  for name, column in columns.items()}
        return FightStates(self.locator, self.table,
                           [Track(*track[:3], frozen, *track[3:]) for track in tracks],
                           frozen, self.frames, hits=self._hits(), portal=self._portal(),
                           deluge=self._explosions(), buffs=self._buffs(),
                           range_start_ms=self.range_start_ms,
                           tail_seen=self.tail_seen, lines=self.lines, skipped=self.skipped,
                           **about)


def _pump(read, extractor: _Extractor, cancel, at: int, verify=None) -> int:
    """Feed *extractor* the whole lines *read* gives, from offset *at*,
    until the range or the bytes end (a last line without its newline is
    not read). *verify*: (offset, line), a line that must start at that
    offset, checked as the bytes pass it. The bytes read."""
    carry, total = b"", 0
    while True:
        _check(cancel)
        chunk = read(CHUNK)
        if not chunk:
            break
        total += len(chunk)
        data = carry + chunk
        cut = data.rfind(b"\n") + 1
        if verify is not None and verify[0] < at + cut:
            i, line = verify[0] - at, verify[1]
            if i < 0 or (i and data[i - 1] != 10) or not (
                    data.startswith(line + b"\r\n", i) or data.startswith(line + b"\n", i)):
                raise _Stale()
            verify = None
        carry, at = data[cut:], at + cut
        if cut and not extractor.feed(data[:cut]):
            break
    if verify is not None:
        raise _Stale()
    return total


def _check(cancel) -> None:
    if cancel is not None and cancel.is_set():
        raise Cancelled()


def _time(line: bytes) -> int | None:
    head = line[:24].split(b",", 1)[0]
    return int(head) if head.isdigit() else None


def _kind(line: bytes) -> bytes:
    parts = line.split(b",", 2)
    return parts[1].rstrip(b"\r\n") if len(parts) > 1 else b""


def _is_session(line: bytes, epoch: int) -> bool:
    parts = line.split(b",", 3)
    return (len(parts) > 3 and parts[0].isdigit() and parts[1] == b"BEGIN_LOG"
            and parts[2] == b"%d" % epoch)


# ---------------------------------------------------------- plain files --

def _line_at(f, offset: int) -> bytes:
    """The line that starts at *offset*, b'' when none does."""
    if offset < 0:
        return b""
    if offset:
        f.seek(offset - 1)
        if f.read(1) != b"\n":
            return b""
    f.seek(offset)
    return f.readline(4096)


def _find_base(f, hint: int | None, epoch: int, cancel=None) -> int | None:
    """The session's BEGIN_LOG line in a plain file: at the hint, the first
    line, or the last line holding its token, searched back from the end."""
    for guess in (hint, 0):
        if guess is not None and _is_session(_line_at(f, guess), epoch):
            return guess
    token = b",BEGIN_LOG,%d," % epoch
    end = pos = f.seek(0, 2)
    while pos > 0:
        _check(cancel)
        start = max(0, pos - SCAN_CHUNK)
        f.seek(start)
        # A token across the boundary is found, and one at pos not twice
        at = f.read(min(end, pos + len(token) - 1) - start).rfind(token)
        if at == -1:
            pos = start
            continue
        pos = start + at
        f.seek(max(0, pos - 64))
        head = f.read(pos - max(0, pos - 64))
        line = pos - len(head) + head.rfind(b"\n") + 1
        if _is_session(_line_at(f, line), epoch):
            return line
    return None


def _session_end(f, base: int, cancel=None) -> int:
    """The next BEGIN_LOG line after *base*, or the end of the file."""
    f.seek(base)
    data_at, carry = base + len(f.readline()), b""
    while chunk := f.read(SCAN_CHUNK):
        _check(cancel)
        data = carry + chunk
        at = data.find(b",BEGIN_LOG,")
        if at != -1:
            return data_at + data.rfind(b"\n", 0, at) + 1
        keep = data.rfind(b"\n") + 1
        data_at, carry = data_at + keep, data[keep:]
    return data_at + len(carry)


def _first_at(f, lo: int, hi: int, target: int) -> int:
    """The first line in [lo, hi) of time *target* or later (*hi* when
    none); *lo* is a line start and times never go back in between, so
    this bisects, then walks the last stretch."""
    while hi - lo > 65536:
        mid = (lo + hi) // 2
        f.seek(mid)
        pos = mid + len(f.readline())
        if pos >= hi:
            break
        line = f.readline()
        if (_time(line) or -1) >= target:
            hi = pos
        else:
            lo = pos + len(line)
    f.seek(lo)
    while lo < hi and (line := f.readline()):
        if (_time(line) or -1) >= target:
            return lo
        lo += len(line)
    return hi


def _find_begin(f, base: int, locator: FightLocator, cancel=None) -> int | None:
    """The fight's BEGIN_COMBAT line by time in the session at *base*, or
    with none its first line at its start."""
    end = _session_end(f, base, cancel)
    at = _first_at(f, base, end, locator.start_ms)
    if at >= end or locator.begin_offset is None:
        return None if at >= end else at
    f.seek(at)
    while at < end and _time(line := f.readline()) == locator.start_ms:
        if line.rstrip(b"\r\n") == b"%d,BEGIN_COMBAT" % locator.start_ms:
            return at
        at += len(line)
    return None


def _lead_start(f, floor: int, at: int, from_ms: int, cancel=None) -> int:
    """The first line in [floor, at] of time *from_ms* or later, read back
    from *at* in chunks; *floor* and *at* are line starts, at's own time
    late enough."""
    pos, back = at, BACK_CHUNK
    while pos > floor:
        _check(cancel)
        start = max(floor, pos - back)
        f.seek(start)
        data = f.read(pos - start)
        first = data.find(b"\n") + 1 if start > floor else 0
        if start > floor and first == len(data):
            # The chunk's only newline ends it: the line before pos is longer
            # than the chunk, so read further back
            back *= 2
            continue
        back = BACK_CHUNK
        offset = start + first
        for line in data[first:].split(b"\n")[:-1]:
            if (_time(line) or -1) >= from_ms:
                break
            offset += len(line) + 1
        if offset > start + first or start == floor:
            return offset
        pos = offset  # the chunk's first whole line is late enough: further back
    return floor


def _read_plain(place: Place, locator: FightLocator, table: _Table, cancel, scan: bool):
    with open(place.path, "rb") as f:
        base = _find_base(f, place.hint, locator.session_epoch_ms, cancel)
        if base is None:
            return None, NOT_HERE
        floor = base
        if scan:
            begin = _find_begin(f, base, locator, cancel)
            if begin is None:
                return None, NO_FIGHT
        elif locator.begin_offset is None:
            return None, NO_BEGIN
        else:
            begin = base + locator.begin_offset
            if _line_at(f, begin).rstrip(b"\r\n") != b"%d,BEGIN_COMBAT" % locator.start_ms:
                return None, STALE
            if locator.zone_offset is not None:
                floor = base + locator.zone_offset
                if floor > begin or _kind(_line_at(f, floor)) != b"ZONE_CHANGED":
                    return None, STALE
        start = _lead_start(f, floor, begin, locator.start_ms - LEAD_MS, cancel)
        f.seek(start)
        extractor = _Extractor(locator, table)
        read = _pump(f.read, extractor, cancel, start)
    if extractor.phase == _LEAD:
        return None, NO_FIGHT
    return extractor.finish(found_by="scan" if scan else "offset", source=str(place.path),
                            bytes_read=read), ""


# ------------------------------------------------------------------ zips --

class _Stream:
    """A zip's member read forward, its position counted, with bytes put
    back: a member cannot seek."""

    def __init__(self, f, cancel):
        self.f, self.cancel, self.pos, self.back = f, cancel, 0, b""

    def read(self, n: int) -> bytes:
        _check(self.cancel)
        if self.back:
            out, self.back = self.back[:n], self.back[n:]
        else:
            out = self.f.read(n)
        self.pos += len(out)
        return out

    def push(self, data: bytes) -> None:
        self.back = data + self.back
        self.pos -= len(data)

    def line(self) -> bytes:
        """The line at the position, which stays."""
        data = self.read(4096)
        self.push(data)
        return data.split(b"\n", 1)[0]

    def to_line(self, token: bytes, offset: int = 0) -> bool:
        """Stand at *offset*, or with a *token* at the first line holding
        it; False when the bytes end first."""
        carry = b""
        while not token and self.pos < offset:
            if not self.read(min(SCAN_CHUNK, offset - self.pos)):
                return False
        while token:
            chunk = self.read(SCAN_CHUNK)
            if not chunk:
                return False
            data = carry + chunk
            at = data.find(token)
            if at != -1:
                self.push(data[data.rfind(b"\n", 0, at) + 1:])
                return True
            carry = data[data.rfind(b"\n") + 1:]
        return self.pos == offset


def _skip_to_time(stream: _Stream, from_ms: int) -> bool:
    """From the session's BEGIN_LOG line, stand at the first line of time
    *from_ms* or later; False when the session or the bytes end first. A
    chunk whose last line is still too early is passed over whole: times
    never go back within a session."""
    carry, own = b"", True
    while chunk := stream.read(SCAN_CHUNK):
        data = carry + chunk
        cut = data.rfind(b"\n") + 1
        body, carry = data[:cut], data[cut:]
        later = body.find(b",BEGIN_LOG,", body.find(b"\n") + 1 if own and body else 0)
        own = own and not body
        limit = len(body) if later == -1 else body.rfind(b"\n", 0, later) + 1
        last = _time(body[body.rfind(b"\n", 0, limit - 1) + 1:limit]) if limit else None
        if later == -1 and (last is None or last < from_ms):
            continue
        at = _first_in(body, limit, from_ms)
        if at < limit:
            stream.push(body[at:] + carry)
            return True
        if later != -1:
            return False
    return False


def _first_in(data: bytes, end: int, from_ms: int) -> int:
    """The first line of *data*'s whole lines before *end* whose time is
    *from_ms* or later (*end* when none): a bisection, then a walk."""
    lo, hi = 0, end
    while hi - lo > 4096:
        at = data.find(b"\n", (lo + hi) // 2, hi) + 1
        if not at or at >= hi:
            break
        if (_time(data[at:at + 24]) or -1) >= from_ms:
            hi = at
        else:
            lo = at
    while lo < hi:
        if (_time(data[lo:lo + 24]) or -1) >= from_ms:
            return lo
        lo = data.find(b"\n", lo, hi) + 1 or hi
    return hi


def _read_zip(place: Place, locator: FightLocator, table: _Table, cancel, scan: bool):
    """The same from a zip's log member: at the hint, else searched from
    the member's start; the BEGIN_COMBAT line is checked as it passes."""
    epoch = locator.session_epoch_ms
    if not scan and locator.begin_offset is None:
        return None, NO_BEGIN
    for hint in ((place.hint, None) if place.hint else (None,)):
        with log_open.open_log_bytes(place.path, place.member) as (f, _size, label):
            stream = _Stream(f, cancel)
            if not (stream.to_line(b"" if hint else b",BEGIN_LOG,%d," % epoch, hint or 0)
                    and _is_session(stream.line(), epoch)):
                continue
            base = stream.pos
            verify = None if scan else (base + locator.begin_offset,
                                        b"%d,BEGIN_COMBAT" % locator.start_ms)
            if not _skip_to_time(stream, locator.start_ms - LEAD_MS):
                return None, NO_FIGHT if scan else STALE
            extractor = _Extractor(locator, table)
            try:
                _pump(stream.read, extractor, None, stream.pos, verify)
            except _Stale:
                return None, STALE
            if extractor.phase == _LEAD:
                return None, NO_FIGHT
            return extractor.finish(found_by="scan" if scan else "offset", source=label,
                                    bytes_read=stream.pos), ""
    return None, NOT_HERE


# --------------------------------------------------------------- reading --

def read_fight(locator: FightLocator, places: Sequence[Place],
               cancel: threading.Event | None = None) -> FightStates:
    """The fight's states from the first place that gives it, by its
    offsets or, where they do not hold, by time. Raises NotOnDisk when none
    does, Cancelled when *cancel* is set."""
    if locator.session_epoch_ms is None:
        raise NotOnDisk([(place, NOT_KNOWN) for place in places])
    table = _Table(locator.units)
    reasons: dict = {}
    for place in places:
        for scan in (False, True):
            _check(cancel)
            try:
                reader = _read_zip if log_open.is_zip(place.path) else _read_plain
                states, why = reader(place, locator, table, cancel, scan)
            except FileNotFoundError:
                states, why = None, "no such file"
            except (OSError, zipfile.BadZipFile, log_open.NoLogInZip, EOFError,
                    zlib.error) as exc:
                states, why = None, f"unreadable ({exc})"
            if states is not None:
                return states
            reasons[place] = f"{reasons[place]}; {why}" if scan else why
            if why not in (STALE, NO_BEGIN):
                break
    raise NotOnDisk(list(reasons.items()))


# ------------------------------------------------------------ the thread --

class RereadEvent(NamedTuple):
    """*kind*: 'loaded' (with *states*), 'missing' or 'failed' (with
    *error*), or 'cancelled'; *locator*: the request's, by which the
    receiver drops an answer it no longer wants."""
    kind: str
    locator: FightLocator
    states: FightStates | None = None
    error: str = ""


class RereadRunner:
    """Reads on one thread of its own, 'fight-reread', not the review
    runner's, which a review keeps busy for minutes. A request cancels the
    read running and replaces one waiting. The thread holds no Qt object:
    it reports through *notify*, called on it, which the window turns into
    a signal of an object on the UI thread."""

    def __init__(self):
        self._lock = threading.Condition()
        self._waiting = self._cancel = self._thread = None
        self._busy = self._closed = False

    def request(self, locator: FightLocator, places: Sequence[Place],
                notify: Callable[[RereadEvent], None]) -> None:
        with self._lock:
            if self._closed:
                raise RuntimeError("the runner is closed")
            self.cancel()
            self._waiting = (locator, tuple(places), notify)
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="fight-reread",
                                                daemon=True)
                self._thread.start()
            self._lock.notify_all()

    def cancel(self) -> None:
        """Stop the read running, and drop one waiting."""
        with self._lock:
            self._waiting = None
            if self._cancel is not None:
                self._cancel.set()

    def wait(self, timeout: float | None = None) -> bool:
        """Until no read runs or waits; False on a timeout."""
        with self._lock:
            return self._lock.wait_for(lambda: not (self._waiting or self._busy), timeout)

    def close(self, timeout: float | None = None) -> None:
        """Cancel, and end the thread."""
        with self._lock:
            self._closed = True
            self.cancel()
            self._lock.notify_all()
        if self._thread is not None:
            self._thread.join(timeout)

    def _run(self) -> None:
        while True:
            with self._lock:
                self._lock.wait_for(lambda: self._waiting or self._closed)
                if self._closed:
                    return
                (locator, places, notify), self._waiting = self._waiting, None
                cancel = self._cancel = threading.Event()
                self._busy = True
            try:
                event = RereadEvent("loaded", locator, read_fight(locator, places, cancel))
            except Cancelled:
                event = RereadEvent("cancelled", locator)
            except NotOnDisk as exc:
                event = RereadEvent("missing", locator, error=str(exc))
            except Exception as exc:  # noqa: BLE001 - reported, never raised on the thread
                event = RereadEvent("failed", locator, error=f"{type(exc).__name__}: {exc}")
            try:
                # The thread outlives a receiver that fails (a window's
                # bridge already deleted raises RuntimeError)
                with contextlib.suppress(Exception):
                    notify(event)
            finally:
                # Nothing of the read is kept while the thread waits: the
                # loop's names would hold the last answer's states (up to
                # 2.2 MB for a boss fight) after its window dropped them
                event = locator = places = notify = cancel = None
                with self._lock:
                    self._busy = False
                    self._lock.notify_all()
