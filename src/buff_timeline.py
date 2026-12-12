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
    # 61745 is the primary aura in live logs; 263306/36973 are alternate
    # applicators; 62195 kept for older logs
    "Major Berserk": {"61745", "263306", "36973", "62195"},
    "Powerful Assault": {"61771"},
    "Major Vulnerability": {"106754", "122389", "167061"},
    # The debuff a taunt puts on the enemy: one id whatever skill taunted
    "Taunt": {"38254"},
}

# Adjacent intervals for the same (source, target) closer than this are one
# logical application (UPDATED refreshes can produce FADED/GAINED flickers).
MERGE_GAP_MS = 500

# Runaway guard: a very long fight can't grow an effect's list past this.
MAX_INTERVALS_PER_EFFECT = 2000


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
        # effect -> [[start_ms, end_ms, source_id, target_id], ...] (closed)
        self._closed: Dict[str, List[list]] = defaultdict(list)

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
            self._append(effect, copies.pop(caster)[0], timestamp_ms, caster, key[1])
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
        intervals = self._closed[effect]
        if intervals:
            last = intervals[-1]
            if (last[2] == source_id and last[3] == target_id
                    and 0 <= start - last[1] <= MERGE_GAP_MS):
                last[1] = max(last[1], end)
                return
        if len(intervals) >= MAX_INTERVALS_PER_EFFECT:
            intervals.pop(0)
        intervals.append([start, end, source_id, target_id])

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
            candidates = list(self._closed.get(effect, []))
            for key, copies in self._open.items():
                if key[0] == effect:
                    candidates.extend([start, fight_end_ms, source, key[1]]
                                      for source, (start, _kind, _seen, _firm) in copies.items())
            for start, end, source_id, target_id in candidates:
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
        for effect in list(self._closed):
            kept = [iv for iv in self._closed[effect] if iv[1] > timestamp_ms]
            if kept:
                self._closed[effect] = kept
            else:
                del self._closed[effect]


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
