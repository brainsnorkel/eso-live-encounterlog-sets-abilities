"""
The group's healing and damage shields by who gave them (the fight's
Healing tab): whose shield absorbed a hit, and a fight's heals and absorbs
on its players added up by the player, companion or other unit they came
from. Engine side, no Qt.

Design: Who cast a shield. A heal's line names its healer. A damage
shield's does not: DAMAGE_SHIELDED is written on the hit the shield
stopped, with the attacker as its source, the shielded unit as its target
and the *shield's* ability as its ability (death_recap). The caster is on
another line, the EFFECT_CHANGED that put the shield on the target: source
the caster, target the shielded unit, the same ability id. So the engine
keeps, for every player, who last put each effect on them (EffectCasters,
from every GAINED and UPDATED on a player unit), and an absorb is credited
to the caster kept for its target and its ability.

Measured on 101 of the maintainer's split logs, one or more for each zone
(2026-12-05; 91,404 absorb lines on players, 316M absorbed against 601M of
healing that landed and 6.19B of overheal): 99.97% of the amount absorbed
had exactly one caster's effect of that ability live on the target at the
absorb's line. Two casters' effects of one ability were live at once on 3
lines (the later cast is credited), the effect had faded up to 0.8 s
before the absorb on 6 (the caster kept is still theirs: nothing is
forgotten at FADED), and 7 lines (0.02% of the amount) named an ability no
effect line had put on the target. Those last are kept as absorbed by an
unknown caster, so the absorbed total is whole. By caster, 53% of the
amount was absorbed by another player's shield, 46% by the player's own,
1.2% by a pet's.

No table of shield abilities is needed: the absorb's own line says which
ability the shield is, and the caster is looked up then. The memory is the
players' effects of one zone session (unit ids start over in the next),
a few hundred abilities for each player seen; past MOST_TARGETS players
(a city, Cyrodiil) the longest-kept half is dropped, the logging player's
group left in: it is seen first in a zone, and its shields are the ones
the page is about.

A pet's owner is read as the effect is noted and kept with the caster, not
looked up at the absorb: UNIT_REMOVED takes a pet's owner with it, and a
ward can outlast the pet that cast it.

Design: The group's healing by source. Every heal and every absorb on a
player is kept from the receiver's side (damage_kinds.TakenTally: healers
and shielders, by unit and ability). summary() turns a fight's tallies
round once more, as damage_kinds.healing_done does for one player, into one
row for each source and one for each ability, each amount counted once:

- a player's heals and shields are their row's, whatever unit they are on;
- a pet's are its owner's ('via' pet);
- a companion's are its own row's, and its owner's instead under Settings'
  companions.accrue_to_owner, as the fight pane's healing figure has it;
- a source's amounts on themselves ('own') are kept apart from those on
  other players: the two together are a player's healing done, the figure
  the maintainer chose for the fight pane and the Healing done tab (issue
  #275, as Combat Metrics has healing out), and the part on other players
  alone is what tells a healer from a tank keeping themselves up;
- a source with no row of the fight's (the unit the log leaves unnamed, a
  monster, a player whose build never reached the log, a shield with no
  caster known) is added up under 'outside', so the rows and it together
  are the whole;
- a source with no row counts only for what it gave a member of the group
  (a player with a row, or one the log marks as grouped with the logging
  player). The tallies are kept for every player unit the log shows, and
  outside an instance those are mostly strangers: over the 77 fights of a
  split of the Alik'r Desert (2026-11-04), 2,442,492 of the 2,702,658
  healing logged was passers-by healing themselves and each other, and
  260,166 was on the group. A row's own heals and
  shields count whoever they are on, a stranger too, as its healing figure
  on the fight pane does.
"""

from collections.abc import Callable, Iterable

# The shielder key of an absorb whose shield no effect line put on the target
UNKNOWN_CASTER = "?"

HEAL_FIELDS = ("landed", "overheal", "hits", "hot", "direct")
SHIELD_FIELDS = ("absorbed", "hits")


class EffectCasters:
    """Who last put each effect on each player unit: target unit id ->
    ability id -> caster (see the module notes). A caster that was a pet
    when it cast is kept with its owner and its companion row key: the
    shield can outlast the pet, and a unit that is gone has no owner to
    look up at the absorb.

    *keep* says which targets a trim never drops (the logging player's
    group, whose shields the page is about); it is asked only at a trim."""

    MOST_TARGETS = 2048

    def __init__(self, keep: Callable[[str], bool] | None = None):
        self._by_target: dict[str, dict] = {}
        self._keep = keep

    def note(self, target_id: str, ability_id: str, caster_id: str,
             pet_owner: str = "", companion: str = "") -> None:
        """An effect gained or refreshed on the player unit *target_id*, by
        *caster_id*: a pet of *pet_owner* when that is given, and a
        companion with the row key *companion*."""
        casters = self._by_target.get(target_id)
        if casters is None:
            if len(self._by_target) >= self.MOST_TARGETS:
                self._trim()
            casters = self._by_target[target_id] = {}
        casters[ability_id] = (caster_id, pet_owner, companion) if pet_owner else caster_id

    def _trim(self) -> None:
        """Drop the longest-kept half, the targets *keep* names left in."""
        keep = self._keep
        loose = [target for target in self._by_target if keep is None or not keep(target)]
        for old in loose[:self.MOST_TARGETS // 2]:
            del self._by_target[old]

    def caster_of(self, target_id: str, ability_id: str) -> tuple[str, str, str]:
        """(the unit that last put *ability_id* on *target_id*, its owner if
        it was a pet then, its companion row key), each '' when there is
        none."""
        casters = self._by_target.get(target_id)
        kept = casters.get(ability_id) if casters else None
        if not kept:
            return "", "", ""
        return (kept, "", "") if isinstance(kept, str) else kept

    def reset(self) -> None:
        """A new zone or log session: unit ids start over."""
        self._by_target.clear()


def _zero(fields) -> dict:
    return dict.fromkeys(fields, 0)


def _source_row(key: str) -> dict:
    return {"id": key, "heal": _zero(HEAL_FIELDS), "own_heal": _zero(HEAL_FIELDS),
            "shield": _zero(SHIELD_FIELDS), "own_shield": _zero(SHIELD_FIELDS)}


def _resolve(giver_id: str, row: dict, record_of: Callable[[str], str],
             companions: bool) -> tuple[str, str, bool]:
    """(source key, via, a companion's own row?) for a healer or shielder
    row of a tally: the record of a player, the owner's for a pet, the
    companion's row key for a companion unless *companions* counts it for
    its owner."""
    if row["pet_owner"]:
        if row.get("companion"):
            if not companions:
                return str(row["companion"]), "", True
            return str(record_of(row["pet_owner"])), "companion", False
        return str(record_of(row["pet_owner"])), "pet", False
    return str(giver_id), "", False


def summary(tallies: dict, rows: Iterable[str], record_of: Callable[[str], str],
            name_of: Callable[[str], str], icon_of: Callable[[str], str],
            companions: bool = False, group: Iterable[str] | None = None) -> dict:
    """A fight's heals and shield absorbs on its players by where they came
    from (see the module notes): *tallies* is the fight's receiver record id
    -> TakenTally, *rows* the ids of the fight's rows (player record ids and
    companion row keys), *record_of* takes a unit to its record,
    *companions* is Settings' companions.accrue_to_owner, and *group* the
    record ids of the group's players, with a row or not; None counts every
    receiver as one.

    Returns:

    - 'landed', 'overheal', 'hits', 'hot', 'direct': every heal counted
      (the rows' on anyone, any other source's on the group); 'absorbed',
      'shield_hits': every shield absorb likewise;
    - 'sources': one dict for each row that healed or shielded anyone, by
      healing done (to others and on themselves together), then by what
      their shields absorbed: 'id', and 'heal', 'own_heal' (HEAL_FIELDS
      each), 'shield', 'own_shield' (SHIELD_FIELDS each);
    - 'outside': the same four sums for every source with no row, and
      'unknown', the amount absorbed by a shield with no caster known;
    - 'abilities': the heals by ability and via, by amount landed: 'id',
      'name', 'icon', 'via', the HEAL_FIELDS, and 'by', [[source id,
      landed], ...], largest first, '' for the sources outside;
    - 'shields': the absorbs by ability and via: 'id', 'name', 'icon',
      'via', 'absorbed', 'hits' and 'by' likewise."""
    row_ids = {str(row) for row in rows}
    members = None if group is None else row_ids | {str(unit) for unit in group}
    totals = {**_zero(HEAL_FIELDS), "absorbed": 0, "shield_hits": 0}
    sources: dict[str, dict] = {}
    outside = {**_source_row(""), "unknown": 0}
    abilities: dict[tuple[str, str], dict] = {}
    shields: dict[tuple[str, str], dict] = {}

    def source_for(key: str) -> dict:
        if key not in row_ids:
            return outside
        source = sources.get(key)
        if source is None:
            source = sources[key] = _source_row(key)
        return source

    def ability_row(table: dict, ability_id: str, via: str, fields) -> dict:
        kept = table.get((ability_id, via))
        if kept is None:
            kept = table[(ability_id, via)] = {"id": ability_id, "via": via, **_zero(fields),
                                               "by": {}}
        return kept

    for receiver, tally in tallies.items():
        receiver = str(receiver)
        # What a source with no row gave a player outside the group is no
        # part of the fight's healing
        in_group = members is None or receiver in members
        for healer_id, row in tally.healers.items():
            key, via, companion_row = _resolve(healer_id, row, record_of, companions)
            if not in_group and key not in row_ids:
                continue
            own = key == receiver and not companion_row
            source = source_for(key)
            into = source["own_heal" if own else "heal"]
            for field in HEAL_FIELDS:
                into[field] += row[field]
                totals[field] += row[field]
            by = key if source is not outside else ""
            for ability_id, heals in row["abilities"].items():
                kept = ability_row(abilities, ability_id, via, HEAL_FIELDS)
                for field in HEAL_FIELDS:
                    kept[field] += heals[field]
                if heals["landed"]:
                    kept["by"][by] = kept["by"].get(by, 0) + heals["landed"]
        for shielder_id, row in tally.shielders.items():
            if shielder_id == UNKNOWN_CASTER:
                key, via, companion_row = UNKNOWN_CASTER, "", False
            else:
                key, via, companion_row = _resolve(shielder_id, row, record_of, companions)
            if not in_group and key not in row_ids:
                continue
            if shielder_id == UNKNOWN_CASTER:
                outside["unknown"] += row["absorbed"]
            own = key == receiver and not companion_row
            source = source_for(key)
            into = source["own_shield" if own else "shield"]
            into["absorbed"] += row["absorbed"]
            into["hits"] += row["hits"]
            totals["absorbed"] += row["absorbed"]
            totals["shield_hits"] += row["hits"]
            by = key if source is not outside else ""
            for ability_id, absorbs in row["abilities"].items():
                kept = ability_row(shields, ability_id, via, SHIELD_FIELDS)
                kept["absorbed"] += absorbs["absorbed"]
                kept["hits"] += absorbs["hits"]
                kept["by"][by] = kept["by"].get(by, 0) + absorbs["absorbed"]

    def listed(table: dict, amount: str) -> list[dict]:
        out = [{**row, "name": name_of(row["id"]), "icon": icon_of(row["id"]),
                "by": sorted(([key, given] for key, given in row["by"].items()),
                             key=lambda pair: (-pair[1], pair[0]))}
               for row in table.values()]
        out.sort(key=lambda r: (-r[amount], -r.get("overheal", 0), r["name"], r["via"], r["id"]))
        return out

    source_rows = sorted(sources.values(), key=lambda s: (
        -(s["heal"]["landed"] + s["own_heal"]["landed"]),
        -(s["shield"]["absorbed"] + s["own_shield"]["absorbed"]),
        -s["heal"]["landed"], -s["shield"]["absorbed"], s["id"]))
    del outside["id"]
    return {**totals, "sources": source_rows, "outside": outside,
            "abilities": listed(abilities, "landed"), "shields": listed(shields, "absorbed")}
