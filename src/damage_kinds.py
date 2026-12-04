"""
The kinds of damage: direct or over time, area or single target, Martial or
Magical, and what shields, blocks, heals and overheal did (issue #73).
Engine side, no Qt. The death recap and the build window draw the same
summary from the same rules, so a reader learns one vocabulary.

Design. The Warfare champion point stars act on four splits of a hit, and
the encounter log carries three of them on every COMBAT_EVENT line:

- **Direct or over time** is the result: DAMAGE, CRITICAL_DAMAGE and
  BLOCKED_DAMAGE are direct, DOT_TICK and DOT_TICK_CRITICAL are over time
  (Master-at-Arms and Thaumaturge for damage dealt, Ironclad and Enduring
  Resolve for damage taken). FALL_DAMAGE is neither and is named "fall".
- **Martial or Magical** is the damage type: PHYSICAL, BLEED, POISON and
  DISEASE are Martial (Mighty, Hardy), MAGIC, FIRE, COLD and SHOCK are
  Magical (War Mage, Elemental Aegis). OBLIVION belongs to neither and no
  star reduces it; DROWN, GENERIC, NONE, EARTH and any type a later patch
  adds are "untyped" and shown under the log's own word, never refused.
  Over 87 of Chris's split logs (11.6 million combat lines, 6,831 player
  deaths; 2026-10-27) the damage that reached players' health was 885M
  Magical, 411M Martial, 44M Oblivion and 20M fall, drowning or untyped,
  89% of it direct and 11% ticks; the death lines by type were MAGIC 1,434,
  PHYSICAL 1,391, SHOCK 1,257, FIRE 1,053, OBLIVION 770, COLD 587, POISON
  243, GENERIC 59, BLEED 17, DISEASE 17, DROWN 3. EARTH appeared on five
  hits, NONE on REFLECTED lines and on the zero-value DAMAGE line the game
  writes beside a DAMAGE_SHIELDED line when a shield took the whole hit.
- **Blocked, absorbed, avoided.** A BLOCKED_DAMAGE hit value is what got
  through the block and counts as direct damage; how much the block
  prevented is not in the log, so it is never stated. A DAMAGE_SHIELDED
  line is what a shield absorbed and is never added to the damage that
  reached health (shields absorbed 726M on players in the survey, more than
  any one damage type reached health). DODGED and MISS are counted, not
  summed. IMMUNE and REFLECTED are not counted.
- **Healing.** HEAL and CRITICAL_HEAL are direct heals, HOT_TICK and
  HOT_TICK_CRITICAL heals over time (Focused Mending, Swift Renewal); the hit
  value is healing received and the overflow is overheal (1.17B received against 12.4B
  overheal in the survey; 3.1M of 3.6M heal lines were pure overheal).
  HEAL_ABSORBED is healing a healing-absorb effect ate. The killing blow's
  overflow is overkill (written on 6,039 of 6,398 killing blows; a blow
  written as BLOCKED_DAMAGE or FALL_DAMAGE carries none).

**Area or single target is not in the log** (Biting Aura and Deadly Aim,
Unassailable and Duelist's Rebuff), and is read from the cast id. Every
hostile hit on a player in the survey carried a non-zero castTrackId, and
grouping hits by (source unit, cast id) separates the mechanics that kill
groups from the attacks that pick one player: Maelstrom's 147 casts struck
up to 12 players each, Grievous Pulse's 38 casts struck more than one player
every time, Oppressive Bolts' 266 casts 98% of the time; Piercing Hailstone,
Venom Injection, Temporal Splinters, Swipe, Claw and Clash struck one unit
per cast, always. So a hit is area when its cast struck two or more distinct
units in the fight, counting hits before and after it; a hit of a cast that
struck one unit is area when a cast of the same ability struck two or more
earlier in the zone session (a repeat pull of the same boss); for a player's
or pet's own ability with no such evidence the bundled table of player
skills' target kinds decides (data/skills/ability_targets.json, Area, Cone
and Ground against Enemy, from UESP's skill table); otherwise single target.
Monster abilities never consult the table: UESP's target field calls
Oppressive Bolts and other group-wide mechanics "Enemy", and knew only 74%
of the hostile damage in the survey, so for monsters the log is the better
judge. The rule that classed a hit is kept beside it, so a reader can be
told "this cast hit 8 players" or "no cast of this ability struck two
players this session". Melee against ranged is not attempted: the log has no
range, its unit positions are normalised map coordinates whose scale differs
by map, and no Warfare star reads it.

A session's cast index and a fight's damage-taken tallies cost a few
dictionaries: the (source, cast) map is cleared at each fight's end, the
per-ability memory with the zone session (unit ids start over), and a cast's
pending amounts are dropped the moment it hits a second target.
"""

import json
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from ability_icons import bundle_root

# ----------------------------------------------------------------- results --

DIRECT_RESULTS = frozenset(("DAMAGE", "CRITICAL_DAMAGE", "BLOCKED_DAMAGE"))
DOT_RESULTS = frozenset(("DOT_TICK", "DOT_TICK_CRITICAL"))
FALL_RESULT = "FALL_DAMAGE"
# Results whose hit value reached health and is classed here
HEALTH_RESULTS = DIRECT_RESULTS | DOT_RESULTS | {FALL_RESULT}
# The results the cast index reads for the area rule: a cast's hits on units
CAST_RESULTS = DIRECT_RESULTS | DOT_RESULTS
SHIELDED_RESULT = "DAMAGE_SHIELDED"
BLOCKED_RESULT = "BLOCKED_DAMAGE"
AVOIDED_RESULTS = frozenset(("DODGED", "MISS"))
DIRECT_HEAL_RESULTS = frozenset(("HEAL", "CRITICAL_HEAL"))
HOT_RESULTS = frozenset(("HOT_TICK", "HOT_TICK_CRITICAL"))
HEAL_RESULTS = DIRECT_HEAL_RESULTS | HOT_RESULTS
HEAL_ABSORBED_RESULT = "HEAL_ABSORBED"

# ------------------------------------------------------------ damage types --

MARTIAL_TYPES = frozenset(("PHYSICAL", "BLEED", "POISON", "DISEASE"))
MAGICAL_TYPES = frozenset(("MAGIC", "FIRE", "COLD", "SHOCK"))
OBLIVION_TYPE = "OBLIVION"
# The game's words for the log's types, where they differ
TYPE_LABELS = {"COLD": "frost", "MAGIC": "magic", "FIRE": "fire", "SHOCK": "shock",
               "PHYSICAL": "physical", "BLEED": "bleed", "POISON": "poison",
               "DISEASE": "disease", "OBLIVION": "oblivion", "DROWN": "drowning",
               "GENERIC": "untyped", "NONE": "untyped"}
FALL_LABEL = "fall"

# The three sides a summary draws: (left, right) of each split, and the
# words the windows write beside the bars: damage over time is DoT, the
# game's own word and the one the recap's Result column uses (issue #95)
SPLITS = (("direct", "dot"), ("area", "single"), ("martial", "magical"))
SIDE_LABELS = {"direct": "direct", "dot": "DoT", "area": "area",
               "single": "single target", "martial": "Martial", "magical": "Magical"}


def time_kind(result: str) -> str:
    """'direct', 'dot', 'fall' or '' for a result that is not damage."""
    if result in DIRECT_RESULTS:
        return "direct"
    if result in DOT_RESULTS:
        return "dot"
    if result == FALL_RESULT:
        return "fall"
    return ""


def school(damage_type: str) -> str:
    """'martial', 'magical', 'oblivion' or 'other'."""
    if damage_type in MARTIAL_TYPES:
        return "martial"
    if damage_type in MAGICAL_TYPES:
        return "magical"
    if damage_type == OBLIVION_TYPE:
        return "oblivion"
    return "other"


def type_label(damage_type: str, result: str = "") -> str:
    """The word a reader sees for a damage type: the game's where it differs
    ('frost'), the log's own in lower case for a type the tables do not know
    ('earth'), 'fall' for fall damage whatever its type field says."""
    if result == FALL_RESULT:
        return FALL_LABEL
    damage_type = str(damage_type or "")
    return TYPE_LABELS.get(damage_type, damage_type.lower() or "untyped")


def classify(result: str, damage_type: str) -> dict:
    """The kinds of one damage line: {'time': 'direct'|'dot'|'fall'|'',
    'school': 'martial'|'magical'|'oblivion'|'other', 'type': label}."""
    return {"time": time_kind(result), "school": school(damage_type),
            "type": type_label(damage_type, result)}


# ------------------------------------------------- player skills' targets --

_target_table: dict[str, str] | None = None


def target_table_path() -> Path:
    """The bundled table, under ability_icons.bundle_root() as every bundled
    table is: sys._MEIPASS in a frozen build, the repository from source.

    Until issue #237 the path was built from this module's own ``__file__``,
    which in a PyInstaller build is the folder above the bundled data
    (dist/esolog-gui/data/ for dist/esolog-gui/_internal/data/). No release
    from 0.15.0 to 0.44.0 found the table, so area_rule never reached its
    'table' rule, and a player's area skill counted as single target until
    a cast struck two units. self_check reads the table in every build CI
    makes."""
    return bundle_root() / "data" / "skills" / "ability_targets.json"


def _load_targets(path: Path | None = None) -> dict[str, str]:
    """ability id -> 'area' | 'single' from the bundled table (or the one
    at *path*); {} without it."""
    if path is None:
        path = target_table_path()
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    table: dict[str, str] = {}
    for kind in ("area", "single"):
        for ability_id in data.get(kind) or []:
            table[str(ability_id)] = kind
    return table


def table_target(ability_id, path: Path | None = None) -> str | None:
    """'area' or 'single' for a player skill the bundled table knows, else
    None. The table is read once; *path* reads another (tests)."""
    global _target_table
    if path is not None:
        return _load_targets(path).get(str(ability_id))
    if _target_table is None:
        _target_table = _load_targets()
    return _target_table.get(str(ability_id))


def reset_target_table() -> None:
    """Forget the loaded table (tests swap the file)."""
    global _target_table
    _target_table = None


# -------------------------------------------------------------- cast index --

class CastIndex:
    """Which units each cast struck, for the area rule (see the module
    docstring). (source, cast id) -> units struck lives for a fight;
    ability -> most units struck on one cast lives for the zone session."""

    def __init__(self):
        self._casts: dict[tuple[str, str], set[str]] = {}
        self._session_max: dict[str, int] = {}
        # (source, cast) -> callbacks for the moment the cast strikes its
        # second unit, so a tally can move the cast's damage to area
        self._watchers: dict[tuple[str, str], list[Callable[[], None]]] = {}

    def new_fight(self) -> None:
        """A fight ended: its casts are done, the session memory stays."""
        self._casts.clear()
        self._watchers.clear()

    def reset(self) -> None:
        """New zone or log session: unit ids and abilities start over."""
        self.new_fight()
        self._session_max.clear()

    def note_hit(self, source_id: str, cast_id: str, ability_id: str, target_id: str) -> int:
        """Record that *source_id*'s cast *cast_id* struck *target_id*; the
        number of distinct units it has struck in the fight."""
        key = (str(source_id), str(cast_id))
        units = self._casts.get(key)
        if units is None:
            units = self._casts[key] = set()
        before = len(units)
        units.add(str(target_id))
        count = len(units)
        ability_id = str(ability_id)
        if count > self._session_max.get(ability_id, 0):
            self._session_max[ability_id] = count
        if before < 2 <= count:
            for callback in self._watchers.pop(key, ()):
                callback()
        return count

    def targets_of(self, source_id: str, cast_id: str) -> int:
        return len(self._casts.get((str(source_id), str(cast_id)), ()))

    def session_max(self, ability_id: str) -> int:
        return self._session_max.get(str(ability_id), 0)

    def watch(self, source_id: str, cast_id: str, callback: Callable[[], None]) -> None:
        """Call *callback* once when the cast strikes a second unit (nothing
        if it already has: the caller checks targets_of first)."""
        self._watchers.setdefault((str(source_id), str(cast_id)), []).append(callback)


def area_rule(targets_hit: int, session_max: int, player_source: bool,
              ability_id: str, table: str | None = None) -> tuple[bool, str]:
    """(area?, rule) for a hit: 'cast' (this cast struck 2+ units),
    'session' (an earlier cast of the ability did), 'table' (a player
    skill's listed target kind), 'none' (nothing says area: single)."""
    if targets_hit >= 2:
        return True, "cast"
    if session_max >= 2:
        return True, "session"
    if player_source:
        kind = table if table is not None else table_target(ability_id)
        if kind == "area":
            return True, "table"
        if kind == "single":
            return False, "table"
    return False, "none"


def area_of(index: CastIndex | None, source_id: str, cast_id: str, ability_id: str,
            player_source: bool) -> tuple[bool, str, int]:
    """The area rule read from *index*: (area?, rule, units the cast struck)."""
    if index is None:
        area, rule = area_rule(0, 0, player_source, ability_id)
        return area, rule, 0
    targets = index.targets_of(source_id, cast_id)
    area, rule = area_rule(targets, index.session_max(ability_id), player_source, ability_id)
    return area, rule, targets


# ------------------------------------------------------------ taken tally --

class TakenTally:
    """What one player took and was healed for over a fight, by kind, with
    the abilities that hurt them (see summary() for the dict it becomes)."""

    def __init__(self):
        self.total = 0
        self.time = Counter()       # direct / dot / fall
        self.school = Counter()     # martial / magical / oblivion / other
        self.types = Counter()      # type label -> damage
        self.area = 0
        self.single = 0
        self.rules = Counter()      # 'cast' / 'session' / 'table' / 'none' -> damage
        self.blocked_through = 0
        self.absorbed = 0
        self.avoided = 0
        self.healed = 0
        self.heal_direct = 0
        self.heal_hot = 0
        self.overheal = 0
        self.heal_absorbed = 0
        self.overkill = 0
        self.first_ms: int | None = None
        self.last_ms: int | None = None
        # ability id -> its row; (source, cast) -> [(ability id, amount)]
        # counted as single until the cast hits a second target
        self.abilities: dict[str, dict] = {}
        self._pending: dict[tuple[str, str], list[tuple[str, int]]] = {}
        # For the damage taken window (issue #98): every result line
        # counted, the same hits split by the unit that did them (source
        # unit id -> row with its own ability rows), and the healing by the
        # unit that healed (healer unit id -> row with its ability rows).
        # The engine fills these; a tally built from recap rows
        # (summary_of_rows) names no units and leaves them empty
        self.results = Counter()
        self.sources: dict[str, dict] = {}
        self.healers: dict[str, dict] = {}
        # What shields absorbed for the player, by the unit whose shield it
        # was (shielder unit id -> row with its ability rows), for the
        # fight's Healing tab (healing_sources); 'absorbed' above is their sum
        self.shielders: dict[str, dict] = {}

    def _row(self, ability_id: str) -> dict:
        row = self.abilities.get(ability_id)
        if row is None:
            row = self.abilities[ability_id] = {
                "damage": 0, "direct": 0, "dot": 0, "fall": 0, "area": 0, "single": 0,
                "types": Counter(), "sources": Counter(), "hits": 0, "max": 0}
        return row

    def _source_row(self, source_id: str, boss: bool) -> dict:
        row = self.sources.get(source_id)
        if row is None:
            row = self.sources[source_id] = {
                "damage": 0, "hits": 0, "max": 0, "boss": bool(boss), "abilities": {}}
        elif boss:
            row["boss"] = True
        return row

    @staticmethod
    def _source_ability(source_row: dict, ability_id: str) -> dict:
        row = source_row["abilities"].get(ability_id)
        if row is None:
            row = source_row["abilities"][ability_id] = {
                "damage": 0, "hits": 0, "max": 0, "direct": 0, "dot": 0, "fall": 0,
                "area": 0, "single": 0, "types": Counter()}
        return row

    def _healer_row(self, healer_id: str, self_source: bool, pet_owner: str,
                    companion: str = "") -> dict:
        row = self.healers.get(healer_id)
        if row is None:
            row = self.healers[healer_id] = {
                "landed": 0, "overheal": 0, "hits": 0, "direct": 0, "hot": 0,
                "self": bool(self_source), "pet_owner": str(pet_owner or ""),
                "companion": str(companion or ""), "abilities": {}}
        return row

    def note_damage(self, ts: int, result: str, damage_type: str, hit: int,
                    ability_id: str, source_id: str, area: bool, rule: str,
                    index: CastIndex | None = None, cast_id: str = "", *,
                    source_boss: bool = False) -> None:
        """A damage line that reached health (HEALTH_RESULTS); *source_boss*
        when the unit that did it is a boss of the fight."""
        kinds = classify(result, damage_type)
        ability_id = str(ability_id)
        source_id = str(source_id)
        self.total += hit
        self.time[kinds["time"]] += hit
        self.school[kinds["school"]] += hit
        self.types[kinds["type"]] += hit
        self.results[result] += 1
        if result == BLOCKED_RESULT:
            self.blocked_through += hit
        if self.first_ms is None or ts < self.first_ms:
            self.first_ms = ts
        if self.last_ms is None or ts > self.last_ms:
            self.last_ms = ts
        row = self._row(ability_id)
        row["damage"] += hit
        row["hits"] += 1
        row["max"] = max(row["max"], hit)
        row[kinds["time"]] += hit
        row["types"][kinds["type"]] += hit
        row["sources"][source_id] += hit
        source = self._source_row(source_id, source_boss)
        source["damage"] += hit
        source["hits"] += 1
        source["max"] = max(source["max"], hit)
        by_source = self._source_ability(source, ability_id)
        by_source["damage"] += hit
        by_source["hits"] += 1
        by_source["max"] = max(by_source["max"], hit)
        by_source[kinds["time"]] += hit
        by_source["types"][kinds["type"]] += hit
        self.rules[rule] += hit
        if area:
            self.area += hit
            row["area"] += hit
            by_source["area"] += hit
        else:
            self.single += hit
            row["single"] += hit
            by_source["single"] += hit
            if index is not None and rule == "none" and kinds["time"] != "fall":
                key = (str(source_id), str(cast_id))
                pending = self._pending.get(key)
                if pending is None:
                    pending = self._pending[key] = []
                    index.watch(source_id, cast_id, lambda key=key: self._cast_became_area(key))
                pending.append((ability_id, hit))

    def _cast_became_area(self, key: tuple[str, str]) -> None:
        """The cast hit a second target: its earlier hits were area."""
        source = self.sources.get(key[0])
        for ability_id, hit in self._pending.pop(key, ()):
            self.single -= hit
            self.area += hit
            self.rules["none"] -= hit
            self.rules["cast"] += hit
            row = self.abilities.get(ability_id)
            if row is not None:
                row["single"] -= hit
                row["area"] += hit
            by_source = source["abilities"].get(ability_id) if source else None
            if by_source is not None:
                by_source["single"] -= hit
                by_source["area"] += hit

    def note_other(self, result: str, hit: int, overflow: int, *, source_id: str = "",
                   ability_id: str = "", self_source: bool = False,
                   pet_owner: str = "", companion: str = "") -> None:
        """A recap-result line that did not reach health: a shield absorb,
        an avoided hit, a heal (received and overheal), an absorbed heal.

        A heal with a *source_id* is kept by healer and ability for the
        damage taken window: *self_source* when the player healed
        themselves, *pet_owner* the owner's unit id when a pet did it (the
        log names no pet, so the row is named after its owner), *companion*
        the row key when that pet is a companion (healing_done leaves a
        companion's heals to its own row). Without a source the heal counts
        in the totals alone."""
        self.results[result] += 1
        if result == SHIELDED_RESULT:
            self.absorbed += hit
        elif result in AVOIDED_RESULTS:
            self.avoided += 1
        elif result in HEAL_RESULTS:
            self.healed += hit
            self.overheal += overflow
            hot = result in HOT_RESULTS
            if hot:
                self.heal_hot += hit
            else:
                self.heal_direct += hit
            if source_id:
                healer = self._healer_row(str(source_id), self_source, pet_owner, companion)
                healer["landed"] += hit
                healer["overheal"] += overflow
                healer["hits"] += 1
                healer["hot" if hot else "direct"] += hit
                row = healer["abilities"].get(str(ability_id))
                if row is None:
                    row = healer["abilities"][str(ability_id)] = {
                        "landed": 0, "overheal": 0, "hits": 0, "direct": 0, "hot": 0}
                row["landed"] += hit
                row["overheal"] += overflow
                row["hits"] += 1
                row["hot" if hot else "direct"] += hit
        elif result == HEAL_ABSORBED_RESULT:
            self.heal_absorbed += hit

    def note_shield(self, hit: int, shielder_id: str, ability_id: str, *,
                    self_source: bool = False, pet_owner: str = "",
                    companion: str = "") -> None:
        """Whose shield absorbed *hit* of a hit on the player, and which
        ability the shield is: kept by shielder and ability beside the
        'absorbed' total note_other counts from the same line. The keys are
        a healer row's (see note_other); *shielder_id* is
        healing_sources.UNKNOWN_CASTER when no effect line named the caster."""
        row = self.shielders.get(shielder_id)
        if row is None:
            row = self.shielders[shielder_id] = {
                "absorbed": 0, "hits": 0, "self": bool(self_source),
                "pet_owner": str(pet_owner or ""), "companion": str(companion or ""),
                "abilities": {}}
        row["absorbed"] += hit
        row["hits"] += 1
        by_ability = row["abilities"].get(str(ability_id))
        if by_ability is None:
            by_ability = row["abilities"][str(ability_id)] = {"absorbed": 0, "hits": 0}
        by_ability["absorbed"] += hit
        by_ability["hits"] += 1

    def note_overkill(self, overflow: int) -> None:
        self.overkill += overflow

    def snapshot(self, name_of: Callable[[str], str], icon_of: Callable[[str], str],
                 unit_name_of: Callable[[str], str], top: int | None = None) -> dict:
        """Plain dicts for a fight entry (read on the GUI thread): the
        totals by kind and the abilities by damage (the *top* of them when
        given), each with its kinds, its types and the source that did most
        of it; the same damage by source ('sources', see _sources_snapshot)
        and the healing by healer ('healers', see _healers_snapshot) for the
        damage taken window; every result line counted ('results')."""
        rows = []
        for ability_id, row in self.abilities.items():
            source_id = row["sources"].most_common(1)[0][0] if row["sources"] else ""
            rows.append({
                "id": ability_id, "name": name_of(ability_id), "icon": icon_of(ability_id),
                "damage": row["damage"], "hits": row["hits"], "direct": row["direct"],
                "dot": row["dot"], "fall": row["fall"], "area": row["area"],
                "single": row["single"], "types": dict(row["types"]),
                "source": unit_name_of(source_id) if source_id else "", "max": row["max"],
            })
        rows.sort(key=lambda r: (-r["damage"], r["name"]))
        return {
            "total": self.total, "direct": self.time["direct"], "dot": self.time["dot"],
            "fall": self.time["fall"], "area": self.area, "single": self.single,
            "martial": self.school["martial"], "magical": self.school["magical"],
            "oblivion": self.school["oblivion"], "other": self.school["other"],
            "types": dict(self.types), "rules": dict(self.rules),
            "blocked_through": self.blocked_through, "absorbed": self.absorbed,
            "avoided": self.avoided, "healed": self.healed, "heal_direct": self.heal_direct,
            "heal_hot": self.heal_hot, "overheal": self.overheal,
            "heal_absorbed": self.heal_absorbed, "overkill": self.overkill,
            "first_ms": self.first_ms, "last_ms": self.last_ms,
            "abilities": rows[:top], "ability_count": len(rows),
            "results": dict(self.results),
            "sources": self._sources_snapshot(name_of, icon_of, unit_name_of),
            "healers": self._healers_snapshot(name_of, icon_of, unit_name_of),
        }

    def _sources_snapshot(self, name_of, icon_of, unit_name_of) -> list[dict]:
        """The damage by the units that did it, grouped by (name, boss):
        several adds of one name are one row with their count ('units'),
        and the unit the log leaves unnamed (id 0: the environment, fall
        damage, some set procs) is the 'unnamed' row. Bosses first, then by
        damage; each group's abilities by damage."""
        groups: dict[tuple[str, bool], dict] = {}
        for source_id, source in self.sources.items():
            unnamed = source_id == "0"
            name = "" if unnamed else unit_name_of(source_id)
            key = (name, source["boss"])
            group = groups.get(key)
            if group is None:
                group = groups[key] = {
                    "name": name, "boss": source["boss"], "unnamed": unnamed, "units": 0,
                    "damage": 0, "hits": 0, "max": 0, "abilities": {}}
            group["units"] += 1
            group["damage"] += source["damage"]
            group["hits"] += source["hits"]
            group["max"] = max(group["max"], source["max"])
            for ability_id, row in source["abilities"].items():
                merged = group["abilities"].get(ability_id)
                if merged is None:
                    merged = group["abilities"][ability_id] = {
                        "id": ability_id, "name": name_of(ability_id), "icon": icon_of(ability_id),
                        "damage": 0, "hits": 0, "max": 0, "direct": 0, "dot": 0, "fall": 0,
                        "area": 0, "single": 0, "types": Counter()}
                for field in ("damage", "hits", "direct", "dot", "fall", "area", "single"):
                    merged[field] += row[field]
                merged["max"] = max(merged["max"], row["max"])
                merged["types"].update(row["types"])
        out = []
        for group in groups.values():
            abilities = sorted(group["abilities"].values(),
                               key=lambda r: (-r["damage"], r["name"]))
            for row in abilities:
                row["types"] = dict(row["types"])
            group["abilities"] = abilities
            out.append(group)
        out.sort(key=lambda g: (not g["boss"], -g["damage"], g["name"]))
        return out

    def _healers_snapshot(self, name_of, icon_of, unit_name_of) -> list[dict]:
        """The healing by the unit that did it, by amount received: a pet's
        row is named after its owner and marked 'pet'; the unit the log
        leaves unnamed is the 'unnamed' row; each healer's abilities by
        amount received."""
        out = []
        for healer_id, healer in self.healers.items():
            unnamed = healer_id == "0"
            named_id = healer["pet_owner"] or healer_id
            abilities = [{"id": ability_id, "name": name_of(ability_id), "icon": icon_of(ability_id),
                          **row} for ability_id, row in healer["abilities"].items()]
            abilities.sort(key=lambda r: (-r["landed"], -r["overheal"], r["name"]))
            out.append({
                "name": "" if unnamed else unit_name_of(named_id), "self": healer["self"],
                "pet": bool(healer["pet_owner"]), "unnamed": unnamed,
                "landed": healer["landed"], "overheal": healer["overheal"], "hits": healer["hits"],
                "direct": healer["direct"], "hot": healer["hot"], "abilities": abilities,
            })
        out.sort(key=lambda h: (-h["landed"], -h["overheal"], h["name"]))
        return out


# ------------------------------------------------------------ healing done --

HEAL_FIELDS = ("landed", "overheal", "hits", "hot", "direct")


def _heal_sum() -> dict:
    return dict.fromkeys(HEAL_FIELDS, 0)


def _add_heals(into: dict, row: dict) -> None:
    for field in HEAL_FIELDS:
        into[field] += row[field]


def healing_done(tallies: dict, healer: str, record_of: Callable[[str], str],
                 name_of: Callable[[str], str], icon_of: Callable[[str], str],
                 unit_name_of: Callable[[str], str], companions: bool = False) -> dict:
    """What one player's heals did in a fight, from the healer's side (the
    player window's Healing done tab, issues #242 and #275): the healing
    that landed on players, the player themselves included, with its
    overheal, hits and HoT or direct split, by ability ('abilities') and by
    the player healed ('targets', the player's own row marked 'own'), and
    the two parts of the total: on other players ('others') and on
    themselves ('own').

    Design. Every heal on a player is kept already from the receiver's
    side, by healer and ability (TakenTally.healers, for Healing received),
    for any player unit, with a row of the fight's or not (a player whose
    build never reached the log is still healed). Turning those rows round
    as the fight's entry is built gives each healer's view at no cost per
    line. *tallies* is the fight's receiver record id -> TakenTally, and
    *healer* the player's record id:

    - a player's heals are kept under their record, whatever unit they are on;
    - a pet's heals (a Twilight Matriarch's) are its owner's, *record_of*
      taking the owner's unit to the record, and the ability rows say 'pet';
    - a companion's heals are its own row's (companions.py), and the
      owner's too only with *companions* (Settings' companions.accrue_to_owner),
      then marked 'companion';
    - heals on the healer, by themselves or their pet, are 'own', and the
      rest 'others': 'others' counts as the row's healing to others does
      (CombatEncounter.add_healing_to_player), the figure the role guess
      and the tank rule read, which stays what reached the rest of the
      group.

    Heals on themselves count (issue #275). Until 0.46 the view was the
    heals on others alone, with the heals on themselves one total beside
    it. Combat Metrics sums both as healing out (LibCombat adds its
    HEAL_SELF events to healingOutTotal), and most of a healer's heals on
    themselves are their group heals landing on the caster: over the
    maintainer's 421 split logs (2026-12-05; 3,176 boss fights of 30 s or
    more), Combat Prayer, Echoing Vigor, Illustrious Healing, Radiating
    Regeneration and Energy Orb were 60% of a trial healer's, so each of
    those abilities' rows left part of the skill out. The heals on
    themselves were a median 12% of a trial healer's healing done (p10 3%,
    p90 27%), 82% of a tank's and all of a DPS's; without them the view
    was empty for 71% of trial DPS rows, 36% of tank rows and over nine
    solo rows in ten, most of whom had healed themselves.

    A heal is a player's own when the log names them its source. That
    takes in a synergy they took (Blood Feast, Harvest, Healing
    Combustion; Undaunted Command in 41% of trial tank rows), a potion and
    a lifesteal effect, whoever's skill offered it, as Combat Metrics has
    it. Not in the view: a companion's heals on itself and heals on pets,
    which no tally keeps (the tallies are the players').

    The pure overheal lines (hit 0) count too, so the overheal is a share of
    every heal: in the survey of #73, 3.1M of 3.6M heal lines were all
    overheal. On themselves it is about what it is on others (92% against
    91% for a trial healer, 81% against 90% for a tank). Replayed over the
    maintainer's 421 split logs before and after #275 (2026-12-05; 9,701
    fights), 'others' equalled the row's figure and the view as it was for
    all 63,016 player rows, 'own' was unchanged, and the whole equalled its
    two parts, its abilities' sum and its targets' sum; 38,257 rows had
    heals on themselves. No other field of any entry changed, the replay
    took no longer, and the slot is about 4% of the entries' size (2%
    before, the entries 1.8% larger)."""
    healer = str(healer)
    others = _heal_sum()
    own = _heal_sum()
    abilities: dict[tuple[str, str], dict] = {}
    targets: dict[str, dict] = {}
    for receiver, tally in tallies.items():
        receiver = str(receiver)
        for healer_id, row in tally.healers.items():
            if row["pet_owner"]:
                via = "companion" if row.get("companion") else "pet"
                if via == "companion" and not companions:
                    continue
                if record_of(row["pet_owner"]) != healer:
                    continue
            elif healer_id == healer:
                via = ""
            else:
                continue
            _add_heals(own if receiver == healer else others, row)
            target = targets.get(receiver)
            if target is None:
                target = targets[receiver] = {"id": receiver, "own": receiver == healer,
                                              **_heal_sum()}
            _add_heals(target, row)
            for ability_id, heals in row["abilities"].items():
                kept = abilities.get((ability_id, via))
                if kept is None:
                    kept = abilities[(ability_id, via)] = {"id": ability_id, "via": via,
                                                           **_heal_sum()}
                _add_heals(kept, heals)
    ability_rows = [{**row, "name": name_of(row["id"]), "icon": icon_of(row["id"])}
                    for row in abilities.values()]
    ability_rows.sort(key=lambda r: (-r["landed"], -r["overheal"], r["name"], r["via"]))
    target_rows = [{**row, "name": unit_name_of(row["id"])} for row in targets.values()]
    target_rows.sort(key=lambda r: (-r["landed"], -r["overheal"], r["name"]))
    total = _heal_sum()
    _add_heals(total, others)
    _add_heals(total, own)
    return {**total, "others": others, "own": own, "abilities": ability_rows,
            "targets": target_rows}


# ----------------------------------------------------------------- summary --

def _side_pct(left: int, right: int) -> tuple[int, int]:
    whole = left + right
    if whole <= 0:
        return 0, 0
    left_pct = round(100.0 * left / whole)
    return left_pct, 100 - left_pct


def summary_of_taken(taken: dict) -> dict:
    """The summary dict from a TakenTally snapshot (the player's 'taken'
    key): see summary_of_rows for the shape."""
    types = Counter(taken.get("types") or {})
    outside = {}
    for label, amount in types.items():
        if label not in {type_label(t) for t in MARTIAL_TYPES | MAGICAL_TYPES} and amount:
            outside[label] = amount
    sides = {
        "time": (int(taken.get("direct") or 0), int(taken.get("dot") or 0)),
        "target": (int(taken.get("area") or 0), int(taken.get("single") or 0)),
        "school": (int(taken.get("martial") or 0), int(taken.get("magical") or 0)),
    }
    return {
        "total": int(taken.get("total") or 0),
        "sides": sides,
        "pcts": {key: _side_pct(*pair) for key, pair in sides.items()},
        "types": types.most_common(),
        "outside": outside,
        "rules": dict(taken.get("rules") or {}),
        "blocked_through": int(taken.get("blocked_through") or 0),
        "absorbed": int(taken.get("absorbed") or 0),
        "avoided": int(taken.get("avoided") or 0),
        "healed": int(taken.get("healed") or 0),
        "heal_direct": int(taken.get("heal_direct") or 0),
        "heal_hot": int(taken.get("heal_hot") or 0),
        "overheal": int(taken.get("overheal") or 0),
        "heal_absorbed": int(taken.get("heal_absorbed") or 0),
        "overkill": int(taken.get("overkill") or 0),
    }


def rows_have_kinds(rows: list[dict]) -> bool:
    """Whether recap rows were recorded with their kinds (a row from before
    the change has no 'damage_type')."""
    return all("damage_type" in row for row in rows if row.get("kind") == "damage")


def summary_of_rows(rows: list[dict], overheal: int | None = None) -> dict:
    """The summary dict from a death recap's rows: the damage that reached
    health in the window as a total and three sides with their percentages
    (time: direct/dot, target: area/single, school: martial/magical), the
    damage types largest first, the amounts outside the two schools
    (oblivion, fall, drowning, untyped), what got through while blocking,
    what shields absorbed, hits avoided, healing received (direct and over
    time) against overheal, absorbed healing and the killing blow's overkill.
    *overheal* is the recap's own sum when it kept one (pure overheals are
    not rows); else the rows' heal overflow is summed."""
    tally = TakenTally()
    row_overheal = 0
    for row in rows:
        kind = row.get("kind")
        result = str(row.get("result", ""))
        amount = int(row.get("amount") or 0)
        if kind == "damage":
            tally.note_damage(0, result, str(row.get("damage_type", "")), amount,
                              str(row.get("ability_id", "")), str(row.get("source", "")),
                              bool(row.get("area")), str(row.get("area_rule") or "none"))
            tally.absorbed += int(row.get("absorbed") or 0)
            if not row.get("health") and row.get("overflow"):
                tally.overkill = max(tally.overkill, int(row["overflow"]))
        elif kind == "absorbed":
            tally.absorbed += amount
        elif kind == "avoided":
            tally.avoided += 1
        elif kind == "heal":
            tally.note_other(result, amount, int(row.get("overflow") or 0))
            row_overheal += int(row.get("overflow") or 0)
        elif kind == "heal_absorbed":
            tally.heal_absorbed += amount
    snapshot = tally.snapshot(lambda a: a, lambda a: "", lambda u: u, top=0)
    if overheal is not None:
        snapshot["overheal"] = int(overheal)
    return summary_of_taken(snapshot)


# ------------------------------------------------------------ Warfare stars --

# Each side of each split, for damage dealt, damage taken and healing: the
# Warfare stars that act on it, with the game's tooltip text at the top
# stage (UESP, Online:Warfare) and the star's ESO-Hub page. The app never
# says which stars a player has: the log does not carry them.
# Every star's page sits under /champion-points/star/<slug>, whatever its
# constellation (ESO-Hub's sitemap_en_ChampionPointsStar.xml, 2026-10-27:
# the 19 slugs below are listed there as written)
ESOHUB_CP = "https://eso-hub.com/en/champion-points/star/"


def _star(name: str, text: str, slug: str) -> dict:
    return {"name": name, "text": text, "url": ESOHUB_CP + slug}


STARS: dict[tuple[str, str], list[dict]] = {
    ("dealt", "direct"): [_star("Master-at-Arms", "Increases your damage done with direct damage attacks by 6%.", "master-at-arms")],
    ("dealt", "dot"): [_star("Thaumaturge", "Increases your damage done with damage over time effects by 6%.", "thaumaturge")],
    ("dealt", "area"): [_star("Biting Aura", "Increases your damage done with area of effect attacks by 6%.", "biting-aura")],
    ("dealt", "single"): [_star("Deadly Aim", "Increases your damage done with single target attacks by 6%.", "deadly-aim")],
    ("dealt", "martial"): [_star("Mighty", "Grants 100 Weapon and Spell Damage to Martial attacks (Physical, Poison, Disease, Bleed).", "mighty")],
    ("dealt", "magical"): [_star("War Mage", "Grants 100 Weapon and Spell Damage to Magical attacks (Magic, Flame, Frost, Shock).", "war-mage")],
    ("taken", "direct"): [_star("Ironclad", "Reduces your damage taken by direct damage attacks by 6%.", "ironclad")],
    ("taken", "dot"): [_star("Enduring Resolve", "Reduces your damage taken by damage over time attacks by 6%.", "enduring-resolve")],
    ("taken", "area"): [_star("Unassailable", "Reduces your damage taken by area of effect attacks by 6%.", "unassailable")],
    ("taken", "single"): [_star("Duelist's Rebuff", "Reduces your damage taken by single target attacks by 6%.", "duelists-rebuff")],
    ("taken", "martial"): [_star("Hardy", "Reduces the damage you take from Martial attacks (Physical, Poison, Disease, Bleed) by 2%.", "hardy")],
    ("taken", "magical"): [_star("Elemental Aegis", "Reduces the damage you take from Magical attacks (Magic, Flame, Frost, Shock) by 2%.", "elemental-aegis")],
    ("heal", "direct"): [_star("Focused Mending", "Increases your Healing Done with single target heals by 10%.", "focused-mending")],
    ("heal", "dot"): [_star("Swift Renewal", "Increases your Healing Done with healing over time effects by 10%.", "swift-renewal")],
    ("heal", "landed"): [_star("Blessed", "Increases your Healing Done by 2%.", "blessed"),
                         _star("Quick Recovery", "Increases your Healing Taken by 2%.", "quick-recovery")],
    ("heal", "overheal"): [_star("Enlivening Overflow", "Overhealing yourself or an ally restores Magicka and Stamina to them, up to 150, for 6 seconds, once every 12 seconds per target.", "enlivening-overflow")],
}
# Every hit from a monster is "non-player" damage, so this star joins every
# damage-taken side
PREPARATION = _star("Preparation", "Reduces your damage taken from non-player attacks by 10%.", "preparation")


def stars_for(scope: str, side: str) -> list[dict]:
    """The Warfare stars for one side of one split: *scope* 'dealt', 'taken'
    or 'heal'; *side* a SIDE_LABELS key, or 'landed' / 'overheal' for the
    healing line. Damage taken always adds Preparation."""
    stars = list(STARS.get((scope, side), ()))
    if scope == "taken" and stars:
        stars.append(PREPARATION)
    return stars
