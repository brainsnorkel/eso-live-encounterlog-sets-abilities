"""
An Infinite Archive run, followed from the log: the arc, the cycle and the
stage each of its fights was fought in (issue #454).

The game writes its own lines for the Archive, which /encounterlog format
does not list. Measured on the maintainer's logs, 34 runs on game versions
11.2 to 12.1, 7 of them solo and 27 with a second player (2026-12-15):

    ENDLESS_DUNGEON_BEGIN,1,<start, Unix ms>,F|T     33 lines
    ENDLESS_DUNGEON_STAGE_END,1,<the run's start>    1,151
    ENDLESS_DUNGEON_END,1,<duration ms>,<score>,F    10
    ENDLESS_DUNGEON_INIT,1,0,T                       5, all on 12.1
    ENDLESS_DUNGEON_INIT,1,<the run's start>,F       3, all on 12.1

and ENDLESS_DUNGEON_BUFF_ADDED and _REMOVED for the logging player's Verses
and Visions. These are the lines of the app's split logs, where the runs
are. The splits of versions before 12.1 hold no INIT line, and the game's
own logs do (see below). No line gives the arc, the cycle or the stage: they are
counted. A run is three stages a cycle, the third its cycle boss, and five
cycles an arc, the fifteenth stage the arc's boss, so with n stages ended a
fight is in arc n // 15 + 1, cycle n % 15 // 3 + 1, stage n % 3 + 1.

The count holds against the map the stage is fought on, which the log does
name (MAP_CHANGED's texture): of the 1,126 stage ends in the 33 runs whose
beginning is in the log, the 303 that the count makes a cycle boss's were
all on u40_tomeHold_Boss1, the 71 it makes an arc boss's all on
u40_tomeHold_Boss2, and the other 752 on neither. So a stage end the count
and its map disagree on means lines of the run were not read, and a fight
that begins from there on has no place (ArchiveRuns.stage_end): no place is
better than a wrong one. The fights listed before it keep theirs.

A fight has the place the count gives as it begins: the stage's end is
written while its last combat is still open in 223 of the 1,151, END_COMBAT
a median 5 s after it, so the count at the fight's end would put those
fights a stage late. Through the engine the 34 logs give 2,701 fights in
the Archive, and of the 2,644 with a place every one that began on Boss1
(309) has a cycle boss's and every one on Boss2 (79) an arc boss's; none
began in the millisecond of a stage end. An ordinary stage is about 3
fights (7 at most), a boss's stage 1 (4 at most, the pulls after a wipe). A
side room (u40_tomeHold_Secret*) ends no stage, and its fights, 26 of them,
have the place of the stage they came before.

Which run: every stage end repeats its run's start, which is the run's key,
and a run whose beginning was not read has no count. One log of the 34
starts in the middle of a run, and how far that run had come is in no line
of it: its 57 fights get no place.

A run stops without a word more often than not: its end is written for 10
of the 34, at its last wipe or when the players end it themselves, and a
fight begun after that line is in no run (none of the 2,701 was, nor did
one begin before its run's first line). The other 24 just stop, and the
next fights in the Archive can be another run's, one already in progress
that no BEGIN is written for: a group member's.

So a place is told only while every stage end since the run's beginning
can have been read, and a ZONE_CHANGED or a new logging session ends that
for the run followed (ArchiveRuns.leave, new_session):

- The fights after the line can be another run's, and the run left would
  give them its place until that run's first stage end names it.
- They can be the same run's with stages ended meanwhile that no line was
  written for, the log off or the player out of the zone while a second
  player went on. The count is then short, and the maps catch that only at
  the next boss: a count short by a cycle's three stages passes every
  cycle boss's map, one short by an arc's fifteen every map there is. A
  first version went on counting from the old total and would have told
  such a run a wrong cycle for up to an arc.

Neither line falls inside any of the 34 runs (each log enters the zone
once, and no run crosses a session), so no fight of them lost a place to
this. A run gone back into, after a crash or with logging turned off and
on, has its later fights listed without a place. Its cycle and stage,
though not its arc, could be found again at the bosses' maps, which is not
built, as it is not for the run that the log begins in the middle of.

ENDLESS_DUNGEON_INIT says which run the Archive is in: none (the run
followed is forgotten), the one followed (nothing changes), or another,
which has no count. In the splits it was read after a ZONE_CHANGED or
another INIT with no run, and after a BUFF_ADDED inside a run. The 159 logs
still in the game's own folder (2026-12-15, 8 runs) hold twelve, on game
versions 11.2 and 11.3 as well as 12.1 and in two shapes more: 1,0,T four
times, 1,<the run's start>,F four times, 1,<the run's start>,T twice and
1,<a number of seven digits>,F twice, both on entering the Archive with no
run followed. What the flag and the seven digits say is not known; any
value but the run followed's start is another run to the tracker. Fed
those logs' lines, it loses no told count to an INIT: the six written
inside a run all name that run. No run of those logs is in two sessions
either, or has a ZONE_CHANGED between two of its lines.

That leaves another's run joined without leaving the zone and with no INIT
written: its fights have the old run's place until its first stage ends.
What makes the game write the line is not known.

A run's BEGIN is written as the run starts. Its start, a Unix time, is
within 2.1 s of the line's own time on the session's clock (BEGIN_LOG's
Unix ms and the line's ms) on each of the splits' 34 BEGIN lines, -1,478 to
+2,061 ms with the median at 418, and within 0.8 s on the 9 of the game's
own logs. So a BEGIN that near its run's start begins the count, the run
followed's too (begins_now): the app reads a session again with the same
engine when the log file was gone at one look (gui.engine_worker), and by
the key alone the second reading had no count, the new session having
ended the first one's. A BEGIN far from its run's start would be a run
named again with stages done. None was read; it gets no count.

Still to come from the same lines (issue #454): the run's score and length,
its wipes, and the Verses and Visions picked.
"""

from bisect import bisect_right

# The Infinite Archive's zone id (ZONE_CHANGED), a string as the log has it
ZONE_ID = "1436"

STAGES_PER_CYCLE = 3
CYCLES_PER_ARC = 5
STAGES_PER_ARC = STAGES_PER_CYCLE * CYCLES_PER_ARC

# The maps the bosses are fought on, by the last part of the texture
# MAP_CHANGED names, in lower case: a cycle's boss and an arc's
BOSS_MAPS = {"u40_tomehold_boss1": "cycle", "u40_tomehold_boss2": "arc"}

# How far a run's start can be from the time of its BEGIN line for the line
# to be the run's beginning: about five times the furthest measured (see
# the module), and under the shortest stage of the game's own logs, 27 s
BEGIN_SLACK_MS = 10000


def is_archive(zone_id) -> bool:
    return str(zone_id or "") == ZONE_ID


def boss_of_map(texture) -> str | None:
    """'cycle' or 'arc' for a boss's map, '' for any other, by its
    *texture*; None for no map."""
    if not texture:
        return None
    return BOSS_MAPS.get(str(texture).replace("\\", "/").rsplit("/", 1)[-1].lower(), "")


def begins_now(run, epoch_ms, at_ms: int) -> bool | None:
    """Whether a BEGIN line read at *at_ms* of a session that began at
    *epoch_ms* (BEGIN_LOG's Unix ms) is written as its *run* starts, the
    run's key being its start in Unix ms; None when the session's clock or
    the key does not tell."""
    try:
        return abs(int(run) - (int(epoch_ms) + at_ms)) <= BEGIN_SLACK_MS
    except (TypeError, ValueError):
        return None


def boss_of_count(done: int) -> str:
    """Whose stage the *done*-th was: 'arc' for an arc's boss, 'cycle' for
    a cycle's, '' for an ordinary one."""
    if done % STAGES_PER_ARC == 0:
        return "arc"
    return "cycle" if done % STAGES_PER_CYCLE == 0 else ""


def place(run, done: int) -> dict:
    """Where a fight begun with *done* stages of *run* ended is: the run's
    key and its arc, cycle and stage, each counted from 1."""
    return {"run": run, "arc": done // STAGES_PER_ARC + 1,
            "cycle": done % STAGES_PER_ARC // STAGES_PER_CYCLE + 1,
            "stage": done % STAGES_PER_CYCLE + 1}


def place_of(entry) -> dict | None:
    """The place of a fight's entry; None for a fight outside a run."""
    return getattr(entry, "archive", None) or None


def cycle_of(entry) -> tuple | None:
    """What the fights of one cycle share, the run and its arc and cycle;
    None for a fight outside a run."""
    where = place_of(entry)
    return (where["run"], where["arc"], where["cycle"]) if where else None


def same_cycle(first, second) -> bool:
    """Whether two fights' entries can be of one cycle of one run: False
    only when both have a place and the two differ. A fight with no place
    says nothing, so it parts no two pulls of a boss (pull_outcome.runs): a
    boss's wipe and its kill are one run when the count was lost between
    them."""
    a, b = cycle_of(first), cycle_of(second)
    return a is None or b is None or a == b


def cycle_text(where: dict) -> str:
    """'Arc 1 · Cycle 3'."""
    return f"Arc {where['arc']} · Cycle {where['cycle']}"


# What stands where a cycle's words would, above the fights of a run whose
# count is not told any more
NO_PLACE_TEXT = "Arc and cycle not known"


def place_text(where: dict) -> str:
    """'Arc 1 · Cycle 3 · Stage 2'."""
    return f"{cycle_text(where)} · Stage {where['stage']}"


class ArchiveRuns:
    """The run the log is in, from its lines (see the module). The times
    are the lines' own, milliseconds from the session's start."""

    def __init__(self):
        self._forget()

    def _forget(self):
        self.run = None        # the run's start in Unix ms, its key
        self._began_at = None  # when its BEGIN was read; None: its count is not known
        self._ends = []        # the times of its stage ends
        self._ended_at = None  # when its end was written, if it was
        self._lost_at = None   # from when its count is not told

    def _follow(self, run) -> None:
        """Follow *run*, with no count: its stage ends were not all read."""
        self._forget()
        self.run = run

    def begin(self, run, at_ms: int, now: bool | None = None) -> None:
        """ENDLESS_DUNGEON_BEGIN: a run starts, with no stage ended, when
        the line is written as it starts (*now*, begins_now): the run
        followed too, its session read again. A line far from its run's
        start names a run with stages done, which has no count unless it is
        the one followed. Where the time does not tell (None), the line
        begins any run but the one followed."""
        if now is None:
            now = run != self.run
        if now:
            self._follow(run)
            self._began_at = at_ms
        elif run != self.run:
            self._follow(run)

    def stage_end(self, run, at_ms: int, boss: str | None = None) -> None:
        """ENDLESS_DUNGEON_STAGE_END: one more stage of *run* is done, on a
        map that is *boss* (boss_of_map; None when the map is not known). A
        run other than the one followed began before what was read, and
        how many of its stages were done by then is not known. A stage end
        whose map is not the one the count asks for is where the count
        stops being told to a fight."""
        if run != self.run:
            self._follow(run)
        self._ends.append(at_ms)
        if (self._began_at is not None and self._lost_at is None and boss is not None
                and boss != boss_of_count(len(self._ends))):
            self._lost_at = at_ms

    def init(self, run) -> None:
        """ENDLESS_DUNGEON_INIT: the Archive is in *run*, '0' for none. The
        run followed is forgotten for none and dropped for another, whose
        count is not known; for itself nothing changes."""
        if not run or str(run) == "0":
            self._forget()
        elif run != self.run:
            self._follow(run)

    def end(self, at_ms: int) -> None:
        """ENDLESS_DUNGEON_END: the run is over."""
        if self.run is not None and self._ended_at is None:
            self._ended_at = at_ms

    def leave(self, at_ms: int) -> None:
        """ZONE_CHANGED at *at_ms*: the count of the run followed is not
        told to a fight that begins from here on (see the module). One
        begun before keeps its place."""
        if self.run is not None and self._lost_at is None:
            self._lost_at = at_ms

    def new_session(self) -> None:
        """BEGIN_LOG: the times start again, and the run followed has no
        count from here on (see the module). Its key is kept, so that the
        run named again is not taken for a new one at its first stage where
        the time of its BEGIN does not tell (begin)."""
        self._follow(self.run)

    def place_at(self, at_ms: int) -> dict | None:
        """The place of a fight that began at *at_ms*; None outside a run,
        in one whose count is not known, and from where a run's count is
        not told any more (its end, a stage end against its map, a zone
        change)."""
        if self.run is None or self._began_at is None or at_ms < self._began_at:
            return None
        if any(limit is not None and at_ms >= limit
               for limit in (self._ended_at, self._lost_at)):
            return None
        return place(self.run, bisect_right(self._ends, at_ms))
