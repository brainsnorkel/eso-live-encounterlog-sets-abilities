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
  with the source's 99 times in 100. 374 times it never came, and the bar ran
  on into later fights. The damage says the buff was over: it is 10% more
  damage done, and the receivers' next hits were 0.945 of the ones before (110
  such moments), as at a FADED of both (0.940, 13,970 moments). So a source's
  FADED ends the shared copy that opened with it (_end_shared).
- Not every shared copy: while another source stands, the shared id writes an
  UPDATED at the fade, and the next hits are as large as before (1.003, 253
  moments).
- Werewolf form is such a source, Major Berserk for as long as it lasts, and
  is followed by its own id, 267420. Its shared copy is no guide: it outlasts
  every other, so another caster's FADED ends it as a stale one, or as one a
  death turned loose (copy_change), and a form taken while another's copy is
  up gets no GAINED. 0.54.0 missed 18,559 s of the form's Major Berserk so.
- The two are one bar: a bar is the time a caster's effect was on a receiver,
  under whichever of its ids (_join).
Of 3,114 fights with Major Berserk, the row's label was over 10 points off the
sources' own time in 952 as 0.53.0 read it, in 400 as 0.54.0 did, and in 4
this way.
"""

from collections import defaultdict
from typing import Callable, Dict, List, Optional

from effect_rules import PLAYER_KINDS, Interval, copy_change

# Effect name -> ability IDs observed in live logs. A named buff can be
# applied by several distinct ability IDs (different sources/sets).
TRACKED_TIMELINE_EFFECTS: Dict[str, set] = {
    "Major Slayer": {"93109"},
    "Major Force": {"61747"},
    "Major Courage": {"109966"},
    # 61745 is the shared id (SHARED_IDS); the others are sources: 263306 a
    # Dragonknight's cast on the group, 267420 werewolf form, 36973 and 62195
    # other casts
    "Major Berserk": {"61745", "263306", "36973", "62195", "267420"},
    "Powerful Assault": {"61771"},
    "Major Vulnerability": {"106754", "122389", "167061"},
    # The debuff a taunt puts on the enemy: one id whatever skill taunted
    "Taunt": {"38254"},
}

# The id the game writes for the effect itself, beside its source's own
SHARED_IDS = {"Major Berserk": "61745", "Major Vulnerability": "106754"}

# A shared copy and a source's that opened within this are one cast
SAME_CAST_MS = 50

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
        # (effect, target_id, ability_id) -> {source_id: [start_ms, kind, seen_ms, firm]}
        self._open: Dict[tuple, Dict[str, list]] = {}
        # ability id -> the longest a copy of it has lasted (copy_change)
        self._longest: Dict[str, int] = {}
        # effect -> (source_id, target_id) -> [[start_ms, end_ms], ...] (closed)
        self._closed: Dict[str, Dict[tuple, List[list]]] = defaultdict(dict)

    def reset(self) -> None:
        """Drop all state (a new BEGIN_LOG restarts the ms timestamp domain)."""
        self._open.clear()
        self._longest.clear()
        self._closed.clear()

    def record(self, effect_type: str, ability_id: str,
               source_id: str, target_id: str, timestamp_ms: int,
               target_kind: Optional[str] = None) -> None:
        """An EFFECT_CHANGED line; *target_kind* is the engine's kind of the
        target ('self', 'group', 'pet', 'boss', 'enemy' or None), which
        zone_changed reads. An UPDATED with no copy open means we attached
        mid-effect (or missed the GAINED): it opens one."""
        effect = self._id_to_effect.get(str(ability_id))
        if effect is None:
            return
        source_id = str(source_id or "")
        key = (effect, str(target_id), str(ability_id))
        copies = self._open.get(key, {})
        ending, opening = copy_change(copies, effect_type, source_id, timestamp_ms,
                                      self._longest, key[2])
        for caster in ending:
            start = copies.pop(caster)[0]
            self._append(effect, start, timestamp_ms, caster, key[1])
            if key[2] != SHARED_IDS.get(effect):
                self._end_shared(effect, start, caster, key[1])
        if opening == "refresh":
            copy = copies[source_id]
            copy[2] = timestamp_ms
            if effect_type == "GAINED" and source_id:
                copy[3] = True
        elif opening is not None:
            copies[source_id] = [timestamp_ms, target_kind, timestamp_ms, opening == "firm"]
        if copies:
            self._open[key] = copies
        else:
            self._open.pop(key, None)

    def _end_shared(self, effect: str, start: int, source_id: str, target_id: str) -> None:
        """A source's copy, open since *start*, ended: the caster's copy of
        the effect's shared id that opened with it ends too, with no bar of
        its own, since the source's covers the same time. Should its own
        FADED follow (82 times in 432 logs), it names a caster with no copy,
        which ends every shared copy on the unit (copy_change): none was open
        then, and one opened by a source keeps the source's."""
        key = (effect, target_id, SHARED_IDS.get(effect))
        copies = self._open.get(key, {})
        if source_id in copies and abs(copies[source_id][0] - start) <= SAME_CAST_MS:
            del copies[source_id]
            if not copies:
                del self._open[key]

    def forget_unit(self, unit_id: str, timestamp_ms: int) -> None:
        """The unit died or was removed: every copy on it ends here."""
        unit_id = str(unit_id)
        for key in [key for key in self._open if key[1] == unit_id]:
            for caster, (start, _kind, _seen, _firm) in self._open.pop(key).items():
                self._append(key[0], start, timestamp_ms, caster, unit_id)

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

    def player_died(self, unit_id: str) -> None:
        """A player died: the copies on them turn loose
        (EffectTracker.player_died)."""
        unit_id = str(unit_id)
        for key, copies in self._open.items():
            if key[1] == unit_id:
                for copy in copies.values():
                    copy[-1] = False

    def _append(self, effect: str, start: int, end: int,
                source_id: str, target_id: str) -> None:
        if end <= start:
            return
        spans = self._closed[effect].setdefault((source_id, target_id), [])
        _join(spans, start, end)
        if len(spans) > MAX_INTERVALS_PER_PAIR:
            spans.pop(0)

    def snapshot_fight(self, fight_start_ms: int, fight_end_ms: int,
                       resolve_name: Callable[[str], str]) -> Optional[dict]:
        """Timeline data for one fight window, or None if nothing overlaps.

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
