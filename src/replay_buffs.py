"""
A buff in the Fight replay (issue #678): which buffs a fight offers, who has
one at a moment and from whom. No Qt, and the engine is never imported.

The question it answers. The uptime line says how long the group had a buff
and how much of the group had it. It does not say who was without it when it
mattered, nor whose cast it was. The Fight replay window knows where
everyone stood. With one buff picked there, its icon stands above each
player who has it, outlined in the colour of the player who gave it, and the
table names that giver by number and name. No circle is drawn for a buff's
reach: what a cast reaches differs from buff to buff (below), and the icons
show whom it did reach.

Why a cast falls short is not one rule. Measured on the 263 veteran trial
boss fights of 30 s or more with ten or more players in the 46 logs since
October 2026 (the survey lake). A cast is one giver's GAINED lines within
100 ms; it reached whoever has a GAINED or UPDATED line of it then::

                                 casts   reached six   fewer
    Roaring Opportunist, one       849       621        225 (27%)
    Roaring Opportunist, two        76        28         48 (63%)
    Master Architect, one           36        27          9 (25%)
    Master Architect, two          365       171        194 (53%)
    War Machine, two                45        24         21 (47%)
    Powerful Assault, one        2,619     2,173        443 (17%)
    Powerful Assault, two          641       137        504 (79%)

With two givers a cast is short far more often, and the reason is the other
giver's copy, not the distance. No receiver of such a cast held another
giver's copy (0 of about 22,000): the game passes over a player who has the
buff. In 184 of Master Architect's 194 short casts with two givers, those
reached and those who held it already were six or more, and in 453 of
Powerful Assault's 504 nobody alive within its 12 m was without it. 46% of
the holders a Master Architect cast passed over lost the buff before the new
cast's end, a median 10.2 s early. So the picture has to show who holds
whose copy and for how long, which is what the icon's outline and the
table's seconds left are for.

Other buffs are given in other ways, and one look has to serve them all.
Major Resolve came from a median five givers a fight (nine at most), 39% of
its gains a player's own, while a Warden's Frost Cloak reached nine others on
average. Major Courage from a werewolf's Feeding Frenzy reached 8.2, Spell
Power Cure's one player 77% of the time, Olorime's 45%. 32% of Major
Protection's gains came from a pet or companion: such a copy is said to be
its owner's. On 2 to 12% of the gains of Minor Courage, Minor Berserk, Minor
Resolve and Major Protection the player had another giver's copy already: of
two copies on one player the one that lasts longest is the one shown
(holders), and the other is there to be listed.

Which buffs a fight offers (choices). First the rows of the fight's own
timeline that are measured on the group, with their bars as the engine
measured them: what the strip shows is what the replay shows, and a rule of
the player's own with a name the table below lacks is offered too, without
an icon. Then the buffs that the fight's lines were read back for (READ,
fight_reread), when somebody has one from another player: most of them have
no row, since the default rules keep to what a group is asked to hold. A row
of a buff that the table gives several ids may be of a rule with one of them:
the default rule for Powerful Assault has the id the others get, and a wearer
would stand without the icon while they have the set's buff. Such a row takes
from the read the copies of each player and giver it has none of.

What a read cannot know (NOT_READ). The read starts 10 s before the fight,
so a copy gained earlier and not written again until the fight is over is
not in it, and its player would stand there without the icon for the whole
fight: the wrong answer to the very question asked. Held against the engine
on 12 split logs (327 fights, scripts/check_replay_buffs.py), the read
missed 37% of the players' time with Minor Protection, 27% with Lucent
Echoes, 18% with Major Brutality and 11% with Aura of Pride, effects that
stand for minutes without a line. Those four are not read back. They are
offered where the timeline has a row for them (Lucent Echoes has one by
default), which the engine measured over the whole log. Of the other 26 the
read missed 1.8% (17,348 of 985,910 player-seconds), 8.4% at most (Minor
Courage); and for 2.1% of the time it names another giver than the engine
does, 24% of Minor Courage's, where two players keep one buff up and the
log does not say whose copy a refresh belongs to.

The table (BUFFS). A named buff is written under many ids: the one the game
writes whoever gives it, and one for each skill or set that gives it (18 for
Minor Protection in those fights). Over the players' time with the buff,
any id of the name standing, the first id alone covered 97 to 100% for all
but three, which have the ids that make it whole: Minor Endurance (80%;
99.9% with 227123 and 217662), Aura of Pride (84%; 163359 is the wearer's
own copy) and Powerful Assault (95.6%; 61763 is the wearer's own). A new
skill's id that the table lacks costs little for that reason. Left out are
the buffs that nobody gave another player in those fights (0 to 1% of their
time): Minor Slayer, Major Savagery, Major Evasion, Major Intellect, Major
Endurance, Empower, Major and Minor Mending, Minor Aegis; and Major and
Minor Sorcery and Prophecy, which stood for under an hour of the 263
fights. An icon is one bundled with the app (data/icons/abilities); three
buffs have none that is theirs, and are drawn by their initials.

Times are ms into the fight, a copy held from its start to just before its
end, as the timeline's bars are. Names are those the fight's entry gives:
a player's display name, so the Hide names mask is the caller's to apply.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import NamedTuple

# name -> (its ability ids, the one the game writes whoever gives it first;
# the stem of its icon, "" when the app bundles none that is the buff's own)
BUFFS: dict[str, tuple[tuple[int, ...], str]] = {
    "Major Courage": ((109966,), "ability_buff_major_courage"),
    "Minor Courage": ((147417,), "ability_buff_minor_courage"),
    "Major Force": ((61747,), "ability_buff_major_force"),
    "Minor Force": ((61746,), "ability_buff_minor_force"),
    "Major Berserk": ((61745,), "ability_buff_major_berserk"),
    "Minor Berserk": ((61744,), "ability_buff_minor_berserk"),
    "Major Slayer": ((93109,), "ability_buff_major_slayer"),
    "Powerful Assault": ((61771, 61763), "ability_healer_019"),
    "Lucent Echoes": ((220015,), ""),
    "Pearlescent Ward": ((172621,), ""),
    "Aura of Pride": ((163401, 163359), ""),
    "Major Brutality": ((61665,), "ability_buff_major_brutality"),
    "Minor Brutality": ((61662,), "ability_buff_minor_brutality"),
    "Minor Savagery": ((61666,), "ability_buff_minor_savagery"),
    "Major Heroism": ((61709,), "ability_buff_major_heroism"),
    "Minor Heroism": ((61708,), "ability_buff_minor_heroism"),
    "Major Resolve": ((61694,), "ability_buff_major_resolve"),
    "Minor Resolve": ((61693,), "ability_buff_minor_resolve"),
    "Major Protection": ((61722,), "ability_buff_major_protection"),
    "Minor Protection": ((61721,), "ability_buff_minor_protection"),
    "Major Vitality": ((61713,), "ability_buff_major_vitality"),
    "Minor Vitality": ((61549,), "ability_buff_minor_vitality"),
    "Minor Toughness": ((88490,), "ability_buff_minor_toughness"),
    "Minor Evasion": ((61715,), "ability_buff_minor_evasion"),
    "Minor Intellect": ((61706,), "ability_buff_minor_intellect"),
    "Minor Endurance": ((61704, 227123, 217662), "ability_buff_minor_endurance"),
    "Major Fortitude": ((61698,), "ability_buff_major_fortitude"),
    "Minor Fortitude": ((61697,), "ability_buff_minor_fortitude"),
    "Major Expedition": ((61736,), "ability_buff_major_expedition"),
    "Minor Expedition": ((61735,), "ability_buff_minor_expedition"),
}

# The buffs a read of the fight's lines would miss for over a tenth of the
# time a player has them (see the module): shown from a timeline row alone
NOT_READ = frozenset({"Minor Protection", "Lucent Echoes", "Major Brutality", "Aura of Pride"})

# (name, ids, icon) of each buff read back from a fight's lines, in the
# table's order
READ = tuple((name, ids, icon) for name, (ids, icon) in BUFFS.items() if name not in NOT_READ)

# What the engine's timeline calls a unit the log does not name (unit 0)
_NO_UNIT = "unknown"

_BY_NAME = {name.casefold(): (name, icon) for name, (_ids, icon) in BUFFS.items()}


class Held(NamedTuple):
    """One giver's copy of a buff on one unit: *target* has it from
    *source* ("" when the log names none) from *start_ms* to just before
    *end_ms*, ms into the fight."""
    target: str
    source: str
    start_ms: int
    end_ms: int


class Buff(NamedTuple):
    """A buff a fight offers: its *name*, its *icon*'s stem ("" for none),
    every copy *held* in the fight, and whether it is a *row* of the
    fight's timeline (else it was read back from the log)."""
    name: str
    icon: str
    held: tuple[Held, ...]
    row: bool


def known(name: str) -> tuple[str, str] | None:
    """(the table's name, its icon) for a buff of BUFFS, whatever the case
    *name* is written in; None for any other."""
    return _BY_NAME.get(name.casefold())


def choices(tracked: Iterable[dict], read: Sequence[Buff] = ()) -> list[Buff]:
    """The buffs a fight offers, in the order to list them (see the
    module): *tracked* the entry's timeline items, *read* the buffs read
    back from its lines. A row names its givers as the engine's timeline
    does: a pet by its own name, where a buff read back has its owner's."""
    offered, taken = [], {}
    for item in tracked:
        name = item.get("name") or ""
        intervals = item.get("intervals") or ()
        if (item.get("units") or item.get("scope")) != "group" or not item.get("shown", True):
            continue
        if not intervals or name.casefold() in taken:
            continue
        taken[name.casefold()] = len(offered)
        held = tuple(Held(iv.target, "" if iv.source == _NO_UNIT else iv.source, iv.start_ms, iv.end_ms)
                     for iv in intervals)
        offered.append(Buff(name, (known(name) or ("", ""))[1], held, True))
    for buff in read:
        at = taken.get(buff.name.casefold())
        if at is not None:
            row = offered[at]
            if row.row and len(BUFFS.get(buff.name, ((), ""))[0]) > 1:
                # The row's rule may lack an id (see the module): the copies
                # of a player and a giver it has none of come from the read.
                # By the read's name, the table's: a rule may be written in
                # another case
                pairs = {(held.target, held.source) for held in row.held}
                offered[at] = row._replace(held=row.held + tuple(
                    held for held in buff.held if (held.target, held.source) not in pairs))
        elif any(h.source and h.source != h.target for h in buff.held):
            taken[buff.name.casefold()] = len(offered)
            offered.append(buff)
    return offered


def holders(buff: Buff, t_ms: int) -> dict[str, tuple[Held, ...]]:
    """Who has *buff* at *t_ms*: each unit's copies, the one that lasts
    longest first, and of two that end together another player's before
    the unit's own. The first is the one to show."""
    found: dict[str, list[Held]] = {}
    for held in buff.held:
        if held.start_ms <= t_ms < held.end_ms:
            found.setdefault(held.target, []).append(held)
    return {target: tuple(sorted(copies, key=lambda h: (-h.end_ms, h.source == h.target)))
            for target, copies in found.items()}


def givers(buff: Buff) -> list[str]:
    """Those who gave *buff* to another unit, by when each first did."""
    first: dict[str, int] = {}
    for held in buff.held:
        if held.source and held.source != held.target:
            first[held.source] = min(held.start_ms, first.get(held.source, held.start_ms))
    return sorted(first, key=first.__getitem__)


def counts(buff: Buff, players: Iterable[str]) -> list[list[int]]:
    """How many of *players* have *buff* over the fight: [start_ms, end_ms,
    how many] for each stretch somebody has it, a player with two copies
    counted once."""
    players = set(players)
    spans: dict[str, list[tuple[int, int]]] = {}
    for held in buff.held:
        if held.target in players and held.end_ms > held.start_ms:
            spans.setdefault(held.target, []).append((held.start_ms, held.end_ms))
    edges: dict[int, int] = {}
    for own in spans.values():
        own.sort()
        start, end = own[0]
        for lo, hi in own[1:]:
            if lo > end:
                edges[start] = edges.get(start, 0) + 1
                edges[end] = edges.get(end, 0) - 1
                start, end = lo, hi
            else:
                end = max(end, hi)
        edges[start] = edges.get(start, 0) + 1
        edges[end] = edges.get(end, 0) - 1
    out: list[list[int]] = []
    have, since = 0, 0
    for t in sorted(edges):
        if have and t > since:
            if out and out[-1][1] == since and out[-1][2] == have:
                out[-1][1] = t
            else:
                out.append([since, t, have])
        have, since = have + edges[t], t
    return out
