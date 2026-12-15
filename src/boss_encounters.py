"""Stable names for known multi-boss encounters (issue #354).

The engine resolves the named bosses damaged in this fight by monster id,
before the pull's damage-share filter. One member identifies its pair;
another named boss makes the fight ambiguous and keeps the old title.
Legacy history rows lack monster ids, so explicit, zone-scoped member names
identify their encounter without rewriting the stored individual boss.
No member's damage, health or death is inferred. The list names the fights,
and the kill or wipe verdict asks about every member of it (pull_outcome,
issue #382). That rule was made for twins that get up again while the other
lives: check a pair's verdicts against its logs before adding it here.

Why a name of their own: the title was the boss that took more damage,
which is close to a coin toss. Of the maintainer's fights with both twins
over the pull's 10% line, Lucent Citadel's 64 were titled Zilyesset 38
times and Count Ryelaz 26, and one night of 22 Maw of Lorkhaj pulls read
Vashai on 10 rows and S'kinrai on 12. Their veteran kills were filed 24 and
17, and 4 and 2.

Why a list and not a rule: joining whatever bosses a pull names would also
join chain pulls of separate bosses, a boss with its next phase and a boss
with its helpers. Over 430 split logs (10,468 fights), 435 fights in 49 sets
of names had two or more bosses over the 10% line. Equal maximum health
finds every pair of twins, and trios, arena waves and others with them.

The monster ids are the logs' own: each twin kept one id in every log read,
50 splits of the two trials, veteran only. With these two pairs the replay of
435 logs (9,986 fights) titled 98 fights after a pair, all of them fights
one twin had named before, and changed no other title.

Ossein Cage's Jynorah and Skorkhif came later, from five veteran pulls in
as many logs of March to December 2026, all kills: three were titled Jynorah
and two Skorkhif. Neither was seen to get up again: each has one death line,
2.7 to 10.4 s from its twin's. They are here because the verdict of one
boss is wrong for them too: with the twin that took more damage dead and
the group wiped by the other, the pull would read as a kill, as Ossein
Cage's Shapers of Flesh did. No log has such a wipe, and the five kills stay
kills, each twin last seen at 0. They are not their trial's last boss.
A twin of theirs that died out of the log's sight, last seen above 2% with
no death line, leaves the pull ``Left`` or ``Lost sight`` on purpose: the log
did not show that kill, and a group that walked away looks the same.

Dreadsail Reef's Lylanar and Turlassil (issue #462) are its first bosses, not
its last, and one encounter: 134 fights in 27 logs of January to November
2026, one of them normal, with the same two ids at both difficulties. The
maintainer's history had 107 of their fights, 56 filed under Lylanar and 51
under Turlassil, and their 19 veteran kills 13 and 6. Each of the 20 kills
has one death line per twin, 3.4 to 22.7 s apart, both last seen at 0.
Neither got up again after a death line. Part way through 63 of the fights
one of them heals to 65%, once, and in the normal kill it did so from 0 with
no death line before it. In one pull Lylanar died with Turlassil at 3.6%,
the twelve players died and the pair was pulled again 36 s later: a wipe
already, since Turlassil had taken more damage, but the other way round it
would have read as a kill. The replay of those logs named 109 fights after
the pair, copies of one log among them, and changed no verdict.

Halls of Fabrication's Hunter-Killer Negatrix and Hunter-Killer Positrox
(issue #462) are its first bosses: 7 logs of January to September 2026, two
of them normal. The maintainer's history filed their 7 veteran kills 6 under
Positrox and 1 under Negatrix, and 3 of the 7 were wipes: Positrox down (two
with a death line, one at 0 with none), Negatrix at 35 to 78%, and 11 or 12
of the 12 players dead. A twin left standing as the group wipes goes back to
full health. With the pair here those three read as wipes; the six kills in
the logs, four of them veteran, have both twins at 0, and a death line of
each 35 to 92 s apart in the veteran ones. Neither got up again after its
death line. The replay of those logs named 18 fights after the pair.
Their title is their own, Hunter-Killers Negatrix and Positrox: the members' names
joined are 49 characters, which the fight list cuts to 'Hunter-Killer
Negatri…' in its default width, as if it were Negatrix alone, and to
'Hunter-Killer …' at 200% text. The maintainer chose the short form.

Hel Ra Citadel's Yokeda Rok'dun (54388) and Yokeda Kai (57200) are not here,
on purpose. The game splits the group between the two, and the log sees
little of the half the writer is not in: of 8 runs in 9 logs, all kills, 5
saw one Yokeda's death line and last saw the other at 40 to 58% with none.
As a pair they would read as Left, since a twin last seen up with no death
line is no kill (pull_outcome, Known twins), and they are titled after the
writer's Yokeda as before.
"""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class BossEncounter:
    key: str
    zone_id: str
    members: tuple[tuple[str, str], ...]
    # A title of the pair's own, where the members' names joined are too long
    title: str = ""

    @property
    def name(self) -> str:
        return self.title or " and ".join(name for _monster_id, name in self.members)


ENCOUNTERS = (
    BossEncounter("lucent-citadel-twins", "1478",
                  (("121166", "Count Ryelaz"), ("121469", "Zilyesset"))),
    BossEncounter("maw-of-lorkhaj-twins", "725",
                  (("60374", "Vashai"), ("60375", "S'kinrai"))),
    BossEncounter("ossein-cage-twins", "1548",
                  (("125497", "Jynorah"), ("125521", "Skorkhif"))),
    BossEncounter("dreadsail-reef-twins", "1344",
                  (("107011", "Lylanar"), ("107180", "Turlassil"))),
    BossEncounter("halls-of-fabrication-hunter-killers", "975",
                  (("76597", "Hunter-Killer Negatrix"), ("76664", "Hunter-Killer Positrox")),
                  "Hunter-Killers Negatrix and Positrox"),
)


def in_zone(zone_id: str) -> bool:
    """Whether the list has an encounter of the zone."""
    return any(encounter.zone_id == zone_id for encounter in ENCOUNTERS)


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
