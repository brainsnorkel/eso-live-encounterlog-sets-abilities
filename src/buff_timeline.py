"""
Buff/debuff timeline recording (buff-timeline spec).

Records the active intervals of a handful of raid-defining effects with
cast/receive attribution, for the built-in rows of the per-fight timeline
strip (the tracked-effect rules bring the rest, effect_rules). Recording is
always on since the strip became the only view of the rules (issue #25);
the analyzer's track_buff_timeline gate remains for tests.

Interval times are raw log-relative milliseconds; snapshot_fight() clips them
to a fight's [start, end] window and rebases them to fight-relative ms.

Each caster's copy of an effect on a unit is an interval of its own, as in
the tracked effects (issue #336): which line opens, refreshes or ends a copy
is effect_rules.copy_change's, and a unit's death or removal, a zone change
for hostiles and pets, and a player's death are taken as EffectTracker takes
them.

Two ids for one cast (issue #358): the game writes a cast of Major Berserk or
Major Vulnerability under an id of its own and, within 5 ms, under one the
effect shares whoever gave it (SHARED_IDS). Over 432 logs of 2026:
- Where nothing else keeps Major Berserk up, the shared copy's FADED comes
  with the source's 99 times in 100. 332 times it never came, and the bar ran
  on into later fights. The damage says the buff was over: it is 10% more
  damage done, and the receivers' next hits were 0.945 of the ones before (110
  such moments), as at a FADED of both (0.940, 13,970 moments). So a source's
  FADED ends its caster's shared copy (_end_shared).
- Not every shared copy: while another source stands, the shared id writes an
  UPDATED at the fade, and the next hits are as large as before (1.003, 253
  moments). That UPDATED speaks of the other source, so it opens no copy:
  the 74 that opened so had nothing to end them.
- Werewolf form is such a source, Major Berserk for as long as it lasts, and
  is followed by its own id, 267420. Its shared copy is no guide: it outlasts
  every other, so another caster's FADED ends it as a stale one, or as one a
  death turned loose (copy_change), and a form taken while another's copy is
  up gets no GAINED. 0.54.0 missed 19,609 s of Major Berserk, most of it so.
- A form taken again as the last one ends is written first, and the old form's
  FADED up to 68 ms after it. The cast numbers tell them apart, as for two
  other sources' casts (10 fades in all), so a source's FADED ends only the
  cast it names.
- The two are one bar: a bar is the time a caster's effect was on a receiver,
  under whichever of its ids (_join).
Major Courage, Major Force and Major Slayer have a source's id beside the
shared one too (issue #359). Their sources are not drawn, since a source's own
FADED goes missing as well, but a source's FADED ends its caster's bar as it
does in the tracked effects: effect_rules.SharedEnds, for both.
A bar of Major Vulnerability can end early in one order no log has shown: the
shared id's FADED and UPDATED just before the source's FADED, with a source
the strip does not follow still up. The UPDATED is taken for the source about
to fade.
The rows on the boss (issue #422): Major Vulnerability and the taunt say 'boss'
beside their label, but took every unit that had the effect. Of the fights in
which a boss was hit, an add had the taunt too in 1,733 of 2,286 and Major
Vulnerability in 1,029 of 1,588. In the veteran trial fights of 30 s or more
the taunt's row read 95% of the time the group was hitting a boss, where the
bosses had it for 89% and each of them, as the rule measures it, for 86%;
Major Vulnerability's read 46% for 43%. So in a fight with a boss the two are
read on the bosses alone (BOSS_EFFECTS), and a fight in which only adds had
the effect has no such bars.

Of 3,114 fights with Major Berserk, the row's label was over 10 points off the
sources' own time in 961 as 0.53.0 read it, in 390 as 0.54.0 did, and in none
this way.
"""

from collections import defaultdict
from typing import Callable, Container, Dict, List, Optional

from effect_rules import (
    PLAYER_KINDS,
    SAME_MOMENT_MS,
    SHARED_ID,
    SOURCE_IDS,
    STALE_FACTOR,
    Interval,
    SharedEnds,
    copy_change,
)

# Effect name -> ability IDs observed in live logs. A named buff can be
# applied by several distinct ability IDs (different sources/sets).
TRACKED_TIMELINE_EFFECTS: Dict[str, set] = {
    "Major Slayer": {"93109"},
    "Major Force": {"61747"},
    "Major Courage": {"109966"},
    # 61745 is the shared id (SHARED_IDS); the others are sources, each named
    # Major Berserk by the game: 263306 a Dragonknight's cast on the group,
    # 267420 werewolf form, and other casts and sets
    "Major Berserk": {"61745"} | SOURCE_IDS["61745"],
    "Powerful Assault": {"61771"},
    "Major Vulnerability": {"106754", "122389", "167061"},
    # The debuff a taunt puts on the enemy: one id whatever skill taunted
    "Taunt": {"38254"},
}

# The effects whose rows are the boss's: in a fight with a boss, what an add
# had of them is left out (snapshot_fight)
BOSS_EFFECTS = {"Major Vulnerability", "Taunt"}

# The id the game writes for the effect itself, beside its source's own, for
# the effects whose sources are drawn too
SHARED_IDS = {"Major Berserk": "61745", "Major Vulnerability": "106754"}

# Adjacent intervals for the same (source, target) closer than this are one
# logical application (UPDATED refreshes can produce FADED/GAINED flickers).
MERGE_GAP_MS = 500

# Runaway guard: hours without a fight's end can't grow the list of one
# caster's intervals on one receiver past this. No fight comes near it: the
# busiest row of 432 logs has 368 bars in all. Until issue #358 an interval
# merged only with the last of the whole effect, so Major Force written afresh
# each second on a whole group made up to 9,616, and a limit of 2,000 for the
# effect dropped the start of the fight.
MAX_INTERVALS_PER_PAIR = 2000


def _join(spans: List[list], start: int, end: int) -> None:
    """Add [start, end] to *spans*, one caster's on one receiver in order of
    time, merging it with those it overlaps or follows within MERGE_GAP_MS.
    No span ends after *end*."""
    while spans and start - spans[-1][1] <= MERGE_GAP_MS:
        last = spans.pop()
        start, end = min(start, last[0]), max(end, last[1])
    spans.append([start, end])


class BuffTimelineRecorder:
    """Accumulates effect intervals from EFFECT_CHANGED events."""

    def __init__(self):
        self._id_to_effect: Dict[str, str] = {
            ability_id: effect
            for effect, ids in TRACKED_TIMELINE_EFFECTS.items()
            for ability_id in ids
        }
        # (effect, target_id, ability_id) -> {source_id: [start_ms, kind, cast_id, seen_ms, firm]}
        self._open: Dict[tuple, Dict[str, list]] = {}
        # For a source that is not drawn, the ends it gives (_source_faded)
        self._shared_ends = SharedEnds()
        # ability id -> the longest a copy of it has lasted (copy_change)
        self._longest: Dict[str, int] = {}
        # effect -> (source_id, target_id) -> [[start_ms, end_ms], ...] (closed)
        self._closed: Dict[str, Dict[tuple, List[list]]] = defaultdict(dict)

    def reset(self) -> None:
        """Drop all state (a new BEGIN_LOG restarts the ms timestamp domain)."""
        self._open.clear()
        self._shared_ends.clear()
        self._longest.clear()
        self._closed.clear()

    def record(self, effect_type: str, ability_id: str,
               source_id: str, target_id: str, timestamp_ms: int,
               target_kind: Optional[str] = None,
               cast_id: Optional[str] = None) -> None:
        """An EFFECT_CHANGED line; *target_kind* is the engine's kind of the
        target ('self', 'group', 'pet', 'boss', 'enemy' or None), which
        zone_changed reads, and *cast_id* the line's castTrackId, the same on
        every line of a cast (0 under a shared id). An UPDATED with no copy
        open means we attached mid-effect (or missed the GAINED): it opens
        one."""
        ability_id = str(ability_id)
        effect = self._id_to_effect.get(ability_id)
        source_id = str(source_id or "")
        if effect is None:
            if (ability_id in SHARED_ID and not self._shared_ends.of_earlier_cast(
                    effect_type, ability_id, source_id, str(target_id), cast_id)
                    and effect_type == "FADED"):
                self._source_faded(SHARED_ID[ability_id], source_id, str(target_id), timestamp_ms)
            return
        key = (effect, str(target_id), ability_id)
        shared = ability_id == SHARED_IDS.get(effect)
        copies = self._open.get(key, {})
        if ability_id in SOURCE_IDS:  # a copy its source ended may be back
            self._shared_ends.goes_on(key, copies, effect_type, source_id, timestamp_ms)
        if (shared and effect_type == "UPDATED" and source_id not in copies
                and any(start < timestamp_ms - SAME_MOMENT_MS
                        for start in self._sources_since(effect, key[1]))):
            return  # it speaks of a source that was up already
        if (effect in SHARED_IDS and not shared and effect_type == "FADED"
                and source_id in copies and copies[source_id][2] != cast_id):
            return  # the end of the caster's cast before this one
        ending, opening = copy_change(copies, effect_type, source_id, timestamp_ms,
                                      self._longest, key[2])
        for caster in ending:
            self._append(effect, copies.pop(caster)[0], timestamp_ms, caster, key[1])
            if not shared:
                self._end_shared(effect, caster, key[1], timestamp_ms,
                                 named=caster == source_id)
        if opening == "refresh":
            copy = copies[source_id]
            copy[2:4] = cast_id, timestamp_ms
            if effect_type == "GAINED" and source_id:
                copy[4] = True
        elif opening is not None:
            copies[source_id] = [timestamp_ms, target_kind, cast_id, timestamp_ms,
                                 opening == "firm"]
        if copies:
            self._open[key] = copies
        else:
            self._open.pop(key, None)

    def _source_faded(self, shared_id: str, source_id: str, target_id: str,
                      timestamp_ms: int) -> None:
        """A source the strip does not draw faded: its caster's copy under
        the effect's shared id ends with it (SharedEnds)."""
        key = (self._id_to_effect[shared_id], target_id, shared_id)
        copies = self._open.get(key, {})
        copy = self._shared_ends.source_faded(key, copies, source_id, timestamp_ms)
        if copy is not None:
            self._append(key[0], copy[0], timestamp_ms, source_id, target_id)
            if not copies:
                del self._open[key]

    def _sources_since(self, effect: str, target_id: str) -> List[int]:
        """When each copy of *effect* open on the unit under a source's own
        id began."""
        return [copy[0]
                for ability_id in TRACKED_TIMELINE_EFFECTS[effect] - {SHARED_IDS.get(effect)}
                for copy in self._open.get((effect, target_id, ability_id), {}).values()]

    def _end_shared(self, effect: str, source_id: str, target_id: str,
                    timestamp_ms: int, named: bool) -> None:
        """A source's copy ended: its caster's copy under the effect's
        shared id ends too, and the two are one bar (_join). It stays if the
        shared id was refreshed at this moment, its own start being none,
        and no source is up to account for that. It also
        stays if the FADED did not name its caster (*named*) and it is
        neither loose nor stale itself, as copy_change has it. Should
        its own FADED follow (82 times in 432 logs, all Major
        Berserk), it names a caster with no copy, which ends every shared
        copy on the unit (copy_change): none was open then, and one opened by
        a source keeps the source's."""
        key = (effect, target_id, SHARED_IDS.get(effect))
        copies = self._open.get(key, {})
        copy = copies.get(source_id)
        if copy is None or (timestamp_ms - copy[3] <= SAME_MOMENT_MS < timestamp_ms - copy[0]
                            and not self._sources_since(effect, target_id)):
            return
        stale_ms = STALE_FACTOR * self._longest.get(key[2], 0)
        if not named and copy[4] and not 0 < stale_ms < timestamp_ms - copy[3]:
            return
        self._append(effect, copies.pop(source_id)[0], timestamp_ms, source_id, target_id)
        if not copies:
            del self._open[key]

    def forget_unit(self, unit_id: str, timestamp_ms: int) -> None:
        """The unit died or was removed: every copy on it ends here."""
        unit_id = str(unit_id)
        for key in [key for key in self._open if key[1] == unit_id]:
            for caster, copy in self._open.pop(key).items():
                self._append(key[0], copy[0], timestamp_ms, caster, unit_id)
        self._shared_ends.forget_unit(unit_id)

    def zone_changed(self, timestamp_ms: int) -> None:
        """Unit ids are handed out afresh: copies on anything but a player
        end here."""
        for key in list(self._open):
            copies = self._open[key]
            for caster in [caster for caster, copy in copies.items()
                           if copy[1] not in PLAYER_KINDS]:
                self._append(key[0], copies.pop(caster)[0], timestamp_ms, caster, key[1])
            if not copies:
                del self._open[key]
        self._shared_ends.zone_changed(lambda copy: copy[1] in PLAYER_KINDS)

    def player_died(self, unit_id: str) -> None:
        """A player died: the copies on them turn loose
        (EffectTracker.player_died)."""
        unit_id = str(unit_id)
        for key, copies in self._open.items():
            if key[1] == unit_id:
                for copy in copies.values():
                    copy[-1] = False
        self._shared_ends.player_died(unit_id)

    def _append(self, effect: str, start: int, end: int,
                source_id: str, target_id: str) -> None:
        if end <= start:
            return
        spans = self._closed[effect].setdefault((source_id, target_id), [])
        _join(spans, start, end)
        if len(spans) > MAX_INTERVALS_PER_PAIR:
            spans.pop(0)

    def snapshot_fight(self, fight_start_ms: int, fight_end_ms: int,
                       resolve_name: Callable[[str], str],
                       bosses: Optional[Container[str]] = None) -> Optional[dict]:
        """Timeline data for one fight window, or None if nothing overlaps.
        *bosses*: the unit ids of the bosses, for a fight with one, where
        BOSS_EFFECTS are read on them alone.

        Returns {'duration_ms': int, 'effects': {effect: [interval, ...]}}
        where each interval is {'start_ms', 'end_ms' (fight-relative),
        'source', 'target' (display names)}.
        """
        if fight_end_ms <= fight_start_ms:
            return None

        effects: Dict[str, List[dict]] = {}
        for effect in TRACKED_TIMELINE_EFFECTS:
            rows = []
            pairs = {pair: list(spans)
                     for pair, spans in self._closed.get(effect, {}).items()}
            for key, copies in self._open.items():
                if key[0] == effect:
                    for source_id, copy in copies.items():
                        _join(pairs.setdefault((source_id, key[1]), []), copy[0],
                              max(copy[0], fight_end_ms))
            for (source_id, target_id), spans in pairs.items():
                if bosses is not None and effect in BOSS_EFFECTS and target_id not in bosses:
                    continue
                for start, end in spans:
                    if end <= fight_start_ms or start >= fight_end_ms:
                        continue
                    # Read as the dict it was ({start_ms, end_ms, source,
                    # target}), in slots (effect_rules.Interval, issue #110)
                    rows.append(Interval(
                        max(start, fight_start_ms) - fight_start_ms,
                        min(end, fight_end_ms) - fight_start_ms,
                        target=resolve_name(target_id),
                        source=resolve_name(source_id),
                    ))
            if rows:
                rows.sort(key=lambda r: (r["start_ms"], r["end_ms"]))
                effects[effect] = rows

        if not effects:
            return None
        return {"duration_ms": fight_end_ms - fight_start_ms, "effects": effects}

    def prune_before(self, timestamp_ms: int) -> None:
        """Free closed intervals that ended before *timestamp_ms*."""
        for effect, pairs in self._closed.items():
            kept = {pair: [span for span in spans if span[1] > timestamp_ms]
                    for pair, spans in pairs.items()}
            self._closed[effect] = {pair: spans for pair, spans in kept.items() if spans}


def extract_effect_fields(fields: List[str]) -> Optional[tuple]:
    """(effect_type, ability_id, source_id, target_id) from EFFECT_CHANGED
    entry fields, or None if the shape is unexpected.

    Layout (after line offset + event type): [0] changeType, [3] abilityId,
    [4] first field of the 10-field source unit state, [14] '*' (self-target)
    or the first field of the target unit state.
    """
    if len(fields) < 5:
        return None
    effect_type = fields[0]
    ability_id = str(fields[3])
    source_id = str(fields[4])
    target_id = source_id
    if len(fields) > 14 and fields[14] != "*":
        target_id = str(fields[14])
    return effect_type, ability_id, source_id, target_id
