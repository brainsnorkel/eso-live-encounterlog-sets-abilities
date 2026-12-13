"""Stable names for known multi-boss encounters (issue #354).

The engine resolves the named bosses damaged in this fight by monster id,
before the pull's damage-share filter. One member identifies its pair;
another named boss makes the fight ambiguous and keeps the old title.
Legacy history rows lack monster ids, so explicit, zone-scoped member names
identify their encounter without rewriting the stored individual boss.
This is naming only: no member's damage, health or death is inferred.
"""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class BossEncounter:
    key: str
    zone_id: str
    members: tuple[tuple[str, str], ...]

    @property
    def name(self) -> str:
        return " and ".join(name for _monster_id, name in self.members)


ENCOUNTERS = (
    BossEncounter("lucent-citadel-twins", "1478",
                  (("121166", "Count Ryelaz"), ("121469", "Zilyesset"))),
    BossEncounter("maw-of-lorkhaj-twins", "725",
                  (("60374", "Vashai"), ("60375", "S'kinrai"))),
)


def from_monsters(zone_id: str, monster_ids: Iterable[str]) -> BossEncounter | None:
    """The encounter of all the fight's named, damaged bosses, or None."""
    seen = set(monster_ids)
    if seen:
        for encounter in ENCOUNTERS:
            if encounter.zone_id == zone_id and seen <= {mid for mid, _ in encounter.members}:
                return encounter
    return None


def from_names(zone_id: str, names: Iterable[str]) -> BossEncounter | None:
    """Resolve legacy history names; mixed encounters keep their old key."""
    seen = {name.casefold() for name in names if name}
    if seen:
        for encounter in ENCOUNTERS:
            if encounter.zone_id == zone_id and seen <= {
                    name.casefold() for _, name in encounter.members}:
                return encounter
    return None


def from_key(zone_id: str, key: str) -> BossEncounter | None:
    for encounter in ENCOUNTERS:
        if encounter.key == key and encounter.zone_id == zone_id:
            return encounter
    return None


def from_pull(pull: dict | None) -> BossEncounter | None:
    """The engine-resolved identity, never inferred from a live pull's names."""
    if not pull:
        return None
    return from_key(str(pull.get("zone") or "").partition("|")[0],
                    str(pull.get("encounter_id") or ""))
