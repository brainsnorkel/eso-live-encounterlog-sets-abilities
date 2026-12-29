"""
Credited DPS: what each tank's and healer's sets and skills added to the
others' hits on the bosses (issues #572 and #576). Engine side, no Qt.

Design. A tank with Major Breach, Crusher and Lucent Echoes up makes every
hit of the group larger, and their own DPS shows none of it. After a boss
fight this module splits the group's damage on the bosses into what each
player's hits would have been without the others' buffs (*own*) and what
each buff and debuff added to the hits of others (*credit*, given to who
brought it). A player's credited DPS is their own hits plus their credit.
Over the whole group the two add up to the damage dealt: nothing counts
twice and nothing is left over. For now only the players the app shows as
tanks and healers get a record (CREDITED_ROLES), but the sum works out
everybody's.

Two figures stand beside each other for each source, since they answer two
questions. Credit is the source's part of what all the buffs added
together. *Loss* is how much less the others would have dealt without this
one thing, all else as it was. Losses do not add up. Of two players with
Major Breach on the boss neither is a loss, since the other's is still
there, and a debuff that comes on top of armour already gone has some
credit and little loss.

The formula is the one in docs/reference/damage-and-mitigation.md: what is
left of the target's armour, the critical damage up to the player's cap,
the damage taken, and a factor for each buff to the damage done or to weapon
and spell damage. A hit's gain is shared by four rules:

1. What a player brings to their own hits is theirs, whoever else has it up.
2. The rest is split by the size of each effect: between the parts of the
   formula by the logarithm of their factors, so that two effects of the same
   factor get the same whatever the order they are thought of in, and inside
   armour, critical damage and damage taken by points.
3. Where armour or critical damage runs out, or damage taken adds up, the
   player's own points go first, then the tanks' and healers', then the
   damage dealers'. Where a tank or healer and a damage dealer have the same
   debuff up it is the tank's or healer's, since bringing it is their part
   of the group's work.
4. The game keeps one copy of many debuffs, the newest. So a damage dealer
   whose skill puts Major Breach on the boss again and again takes the place
   of the tank's. A tank's or healer's copy that somebody else's replaced
   keeps its credit for as long as it would have run (credit_table.
   running_ms from its last application), on the hits where some copy of the
   effect does stand. Two tanks or healers with one effect share it evenly.

Whose a copy is and what it came from (standing): a pet's copy is its
owner's. A companion's is nobody's, because its damage has a row of its own,
and neither is one of a caster the log does not name; such copies still
fill up armour and the rest. The source is told by the copy's id where one
set or skill alone writes it, then by the cast that applied it, then by an
id beside it that only names, then by what its caster had the effect from
most in the fight. Only a copy with none of these goes by the effect's
name. What a set gives its wearer at all times (pen_crit's *gives*) is the
wearer's own, and a Trial dummy's own debuffs are nobody's.

What is taken as it comes on average, because the log or the finished fight
does not have it hit by hit:

- time goes by the log's seconds, as the damage on each target does. A copy
  counts in the seconds whose middle it covers;
- a player's share of critical damage over the fight stands for each second;
- the factors are the study's (credit_table), one for all players, and Touch
  of Z'en is worth 4.5 points;
- a player's own penetration and critical damage are the Pen and crit tab's
  for the front bar with the default stars. What a reader picks in Settings
  does not change the credit;
- Crusher is the Infused one with Torug's Pact, 2,108, whatever the caster's
  weapon says.

Measured against a study that did the same hit by hit, with factors that
follow each player's own buffs: 143 veteran boss fights of 22 split logs,
versions 11.2 to 12.1. In the 113 trial fights the credit of a tank or
healer who added over 1% (431 of them in all) is off by 4.8% of itself in the
middle case and by 15.5% in one of ten; in the 87 where both also saw the
same roles by 4.5% and 12.8%. In 23 fights of two to four players with the
same roles it is 3.2% and 11.2%. Without rule 4's running times a trial
version of this sum was off by 6.8% and 24.7%, because the tracker shows a
replaced copy as ended. The study is no truth either: it missed that an
Arcanist with Inspired Scholarship on a bar has Major Brutality and
Sorcery at all times (id 183049), and gave a tank's Igneous Weapons credit
for those hits.

Speed. A fight has thousands of copies and far fewer different moments. So
each effect's copies on a unit are swept once, in order of time, into a
number for how the effect stood (_form); a second is the set of those
numbers, the same sets come back again and again, and each is worked out
once (_State). A hit then only adds its damage and six prices to two
states, and the prices are paid out to the sources at the end.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable, Collection, Iterable
from math import exp, expm1, log
from typing import NamedTuple

import pen_crit
from credit_table import (
    ARMOUR,
    CRIT,
    DAMAGE,
    EFFECTS,
    INDEX,
    LENGTHENING,
    NAMING,
    NOT_TOLD_APART,
    RULE_PREFIX,
    SET,
    SHARED,
    SKILL,
    SOURCES,
    STATUS_CASTS,
    STATUSES,
    TAKEN,
    Source,
    meanings,
    running_ms,
    set_names,
)
from damage_stats import FightDamage
from effect_rules import PLAYER_KINDS, Copy, EffectTracker
from gear_set_database import gear_set_db
from player_build import normal_set_name

# Resistance over this is the share of a hit that a target takes off
# (docs/reference/damage-and-mitigation.md)
ARMOUR_CONSTANT = 50000
# How a copy counts, the lower one first: under its source's own id, under
# the id everybody shares, and one that somebody else's took the place of,
# for as long as it would still have run
NAMED, BY_SHARED_ID, REPLACED, REPLACED_SHARED = range(4)
OWN, FIRST, REST = range(3)  # who brought an effect: the attacker, tanks and healers, the others
# Only these get credit for now, and they come before the others where
# armour, critical damage or damage taken runs out (issue #572)
CREDITED_ROLES = ("T", "H")
# The Champion Point stars taken as given, Settings' defaults: what a reader
# picks there does not change the credit
STARS = ("piercing", "fighting_finesse")
# Why a set a player wears has no row of its own (_unlisted_sets)
LENGTHENS, NO_VALUE, NOT_SEEN, NOT_TOLD = "lengthens", "no value", "not seen", "not told apart"
BEFORE_MS = 10000  # copies this long before the first hit on a boss are read too: one could have been replaced since
SAME_MOMENT_MS = 50  # the log writes one copy's end and the next one's start this close
FOREVER = float("inf")
_PLAIN = 6  # the price of a DAMAGE effect in _State.prices: one for both groups


class Attacker(NamedTuple):
    """What a player brings to every hit of theirs, buffs aside."""
    pen: float  # penetration
    crit: float  # critical damage in percent, the base 50 included
    cap: float  # and what it stops at
    share: float  # the share of their boss damage that was critical


class Stand(NamedTuple):
    """One caster's copy of an effect on one unit, as the sum reads it."""
    effect: int  # its place in EFFECTS
    start: int  # log milliseconds
    end: int
    caster: str | None  # the player's record, None for nobody known
    source: Source
    rank: int  # NAMED to REPLACED_SHARED
    ability_id: str = ""  # one that stands for the source, for its icon


class Part:
    """What one source of one player's did."""
    __slots__ = ("covered", "credit", "effects", "loss")

    def __init__(self):
        self.credit = 0.0
        self.loss = 0.0
        self.covered = 0  # the damage dealt while it was up
        self.effects: dict[int, float] = {}  # the credit by effect


class Shares(NamedTuple):
    """share_out's answer, all of it in damage."""
    damage: int
    own: dict[str, float]  # attacker -> their hits without the others' buffs
    parts: dict[tuple[str | None, Source], Part]


class _Worth(NamedTuple):
    """What one effect on a unit comes to for one attacker's hits: whose it
    is, by the module's rules."""
    slot: int  # its place in _State.points
    value: float
    price: int  # its place in _State.prices
    given: tuple[tuple[int, float], ...]  # (thing, points) of the others' effect
    held: tuple[int, ...]  # every thing that had it up
    alone: int | None  # the only thing that did, not the attacker's


class _State:
    """The effects on a unit at one time, and what they come to for every hit
    under them. A fight has far fewer of these than seconds: they are worked
    out once each, and a hit only adds its damage and prices to them."""
    __slots__ = ("alone", "damage", "flat", "held", "points", "prices", "steep", "worths")

    def __init__(self, worths: list[_Worth]):
        self.worths = [worth for worth in worths if worth.given]
        self.points = points = [0.0] * 12  # by part and group: _slot
        self.held: set[int] = set()
        # thing -> what goes with it, in points by part
        self.alone: dict[int, list[float]] = {}
        for slot, value, _price, _given, held, alone in worths:
            points[slot] += value
            self.held.update(held)
            if alone is not None:
                self.alone.setdefault(alone, [0.0] * 4)[slot // 3] += value
        # Damage taken is all on the target, so its sum is known here
        taken = 100 + sum(points[_slot(TAKEN, group)] for group in (OWN, FIRST, REST))
        for gone in self.alone.values():
            if gone[TAKEN]:
                gone[DAMAGE] += log(taken / (taken - gone[TAKEN]))
        self.steep = [(thing, gone) for thing, gone in self.alone.items() if gone[ARMOUR] or gone[CRIT]]
        # What the damage under this state would lose without a thing whose
        # effects are worth the same on every hit
        self.flat = {thing: -expm1(-gone[DAMAGE]) for thing, gone in self.alone.items()
                     if not (gone[ARMOUR] or gone[CRIT])}
        self.damage = 0
        self.prices = [0.0] * 7


def _slot(part: int, group: int) -> int:
    return 3 * part + group


def _form(effect: int, copies: Iterable[tuple]) -> tuple | None:
    """How *effect* stands on a unit with *copies* of it, as (caster, rank,
    thing): (effect, ((caster, whether replaced, its things), ...)), or None
    where every copy is a replaced one: the effect was not there. Of one
    caster's copies only the best count: a shared id's name is nothing beside
    the source's own id, nor is a replaced copy beside one that stands."""
    best: dict[str | None, tuple[int, list[int]]] = {}
    for caster, rank, thing in copies:
        its = best.get(caster)
        if its is None or rank < its[0]:
            best[caster] = rank, [thing]
        elif rank == its[0]:
            its[1].append(thing)
    if all(rank >= REPLACED for rank, _things in best.values()):
        return None
    return effect, tuple(sorted(((caster, rank >= REPLACED, tuple(sorted(things)))
                                 for caster, (rank, things) in best.items()), key=lambda its: its[0] or ""))


def _by_second(stands: Iterable[Stand], seconds: Iterable[int], things: dict, forms: dict) -> dict[int, frozenset]:
    """second -> the effects that stood in it, for each log second in
    *seconds*, each as the number *forms* gives its _form. A copy counts in
    the seconds whose middle it covers. *things* numbers the (caster, source)
    pairs."""
    edges: dict[int, list[tuple]] = {}
    for effect, start, end, caster, source, rank, _ability_id in stands:
        begin, stop = (start + 499) // 1000, (end - 501) // 1000 + 1
        if begin < stop:
            copy = caster, rank, things.setdefault((caster, source), len(things))
            edges.setdefault(begin, []).append((effect, copy, 1))
            edges.setdefault(stop, []).append((effect, copy, -1))
    out: dict[int, frozenset] = {}
    up: dict[int, dict[tuple, int]] = {}
    standing: dict[int, int] = {}
    turns = sorted(edges)
    at, now = 0, frozenset()
    for second in sorted(seconds):
        if at < len(turns) and turns[at] <= second:
            changed = set()
            while at < len(turns) and turns[at] <= second:
                for effect, copy, step in edges[turns[at]]:
                    copies = up.setdefault(effect, {})
                    count = copies.get(copy, 0) + step
                    if count:
                        copies[copy] = count
                    else:
                        del copies[copy]
                    changed.add(effect)
                at += 1
            for effect in changed:
                form = _form(effect, up[effect])
                if form is None:
                    standing.pop(effect, None)
                else:
                    standing[effect] = forms.setdefault(form, len(forms))
            now = frozenset(standing.values())
        out[second] = now
    return out


def _worth(form: tuple, attacker: str | None, first: frozenset[str], values: list[float]) -> _Worth:
    """What the effect of *form* comes to for the hits of *attacker*, None
    for anybody who does not have it up themselves."""
    effect, by_caster = form
    part, value = EFFECTS[effect].part, values[effect]
    held = tuple(thing for _caster, _gone, its in by_caster for thing in its)
    if attacker is not None:
        return _Worth(_slot(part, OWN), value, 0, (), held, None)
    givers = [its for caster, _gone, its in by_caster if caster in first]
    group = FIRST if givers else REST
    givers = givers or [its for _caster, gone, its in by_caster if not gone]
    given = tuple((thing, value / len(givers) / len(its)) for its in givers for thing in its)
    # What only one thing held up goes with it
    alone = held[0] if len(held) == 1 and by_caster[0][0] is not None else None
    return _Worth(_slot(part, group), value, _PLAIN if part == DAMAGE else 2 * part + group - 1, given, held, alone)


def share_out(damage: dict[str, dict[str, dict[int, int]]], on_players: dict[str, Iterable[Stand]],
              on_bosses: dict[str, Iterable[Stand]], attackers: dict[str, Attacker], first: frozenset[str],
              armour: int = 18200, large: bool = True) -> Shares:
    """Whose the damage on the bosses is. *damage*: attacker -> boss -> log
    second -> damage; *on_players* and *on_bosses*: the copies on each;
    *first*: the tanks and healers, who come before the others; *armour*:
    the bosses' resistance; *large*: a group of five or more. The attackers'
    own hits and everybody's credit add up to the damage."""
    values = [effect.value if large else effect.small for effect in EFFECTS]
    values = [log(value) if effect.part == DAMAGE else value for effect, value in zip(EFFECTS, values)]
    things: dict[tuple[str | None, Source], int] = {}
    numbers: dict[tuple, int] = {}
    seconds: dict[str, set[int]] = {}
    for bosses in damage.values():
        for boss, buckets in bosses.items():
            seconds.setdefault(boss, set()).update(buckets)
    boss_forms = {boss: _by_second(on_bosses.get(boss, ()), wanted, things, numbers)
                  for boss, wanted in seconds.items()}
    mine = {attacker: _by_second(on_players.get(attacker, ()), set().union(*bosses.values()), things, numbers)
            for attacker, bosses in damage.items()}
    forms = list(numbers)
    # Who has each of them up themselves, a tank or healer also while somebody else's stands in for theirs
    holders = [frozenset(caster for caster, gone, _its in by_caster if not gone or caster in first)
               for _effect, by_caster in forms]
    casters: dict[frozenset, frozenset] = {}
    worths: dict[tuple[int, str | None], _Worth] = {}
    states: dict[tuple[frozenset, str | None], _State] = {}

    def worth(number: int, attacker: str | None) -> _Worth:
        key = number, attacker if attacker in holders[number] else None
        found = worths.get(key)
        if found is None:
            found = worths[key] = _worth(forms[number], key[1], first, values)
        return found

    def state(up: frozenset, attacker: str) -> _State:
        its = casters.get(up)
        if its is None:
            its = casters[up] = frozenset().union(*(holders[number] for number in up))
        key = up, attacker if attacker in its else None
        found = states.get(key)
        if found is None:
            found = states[key] = _State([worth(number, key[1]) for number in sorted(up)])
        return found

    own: dict[str, float] = {}
    losses: dict[int, float] = {}
    twice: dict[int, int] = {}
    total = 0
    for attacker, bosses in damage.items():
        on_me = mine[attacker]
        rows: dict[tuple[frozenset, frozenset], int] = {}
        for boss, buckets in bosses.items():
            on_it = boss_forms[boss]
            for second, dealt in buckets.items():
                key = on_me[second], on_it[second]
                rows[key] = rows.get(key, 0) + dealt
        pen, crit, cap, share = attackers[attacker]
        kept = 0.0
        for (up, up_there), dealt in rows.items():
            me, boss = state(up, attacker), state(up_there, attacker)
            total += dealt
            kept += _row(dealt, me, boss, armour - pen, crit, cap, share, losses)
            for thing in me.held & boss.held:
                twice[thing] = twice.get(thing, 0) + dealt
        own[attacker] = kept
    parts = {key: Part() for key in things}
    by_thing = list(parts.values())
    paid: dict[int, float] = {}
    for one in states.values():
        for thing in one.held:
            by_thing[thing].covered += one.damage
        for thing, lost in one.flat.items():
            by_thing[thing].loss += one.damage * lost
        for its in one.worths:
            paid[id(its)] = paid.get(id(its), 0.0) + one.prices[its.price]
    for (number, _attacker), its in worths.items():
        effect, price = forms[number][0], paid.get(id(its), 0.0)
        for thing, points in its.given:
            part = by_thing[thing]
            part.credit += price * points
            part.effects[effect] = part.effects.get(effect, 0.0) + price * points
    for thing, dealt in twice.items():
        by_thing[thing].covered -= dealt
    for thing, lost in losses.items():
        by_thing[thing].loss += lost
    return Shares(total, own, {key: part for key, part in parts.items() if part.covered})


def _row(dealt: int, me: _State, boss: _State, gap: float, crit: float, cap: float, share: float,
         losses: dict[int, float]) -> float:
    """Add *dealt* damage under one state of the attacker's and one of the
    boss's to both; the part of it that is the attacker's own. *gap*: the
    boss's armour less the attacker's penetration."""
    mine, theirs = me.points, boss.points
    armour_own = mine[0] + theirs[0]
    armour_first = armour_own + mine[1] + theirs[1]
    armour_all = armour_first + mine[2] + theirs[2]
    crit_own = mine[3] + theirs[3]
    crit_first = crit_own + mine[4] + theirs[4]
    crit_all = crit_first + mine[5] + theirs[5]
    taken_own = 100 + theirs[6]
    taken_first = taken_own + theirs[7]
    taken_all = taken_first + theirs[8]
    top = 100 + min(cap, crit + crit_all)

    def reach(points: float) -> float:
        return log(1 - max(0.0, gap - points) / ARMOUR_CONSTANT)

    def critical(points: float) -> float:
        return log(1 - share + share * (100 + min(cap, crit + points)) / top)

    a0 = reach(armour_own)
    a1 = reach(armour_first) if armour_first > armour_own else a0
    a2 = reach(armour_all) if armour_all > armour_first else a1
    c0 = critical(crit_own)
    c1 = critical(crit_first) if crit_first > crit_own else c0
    t0, t1, t2 = log(taken_own), log(taken_first), log(taken_all)
    gain = a2 - a0 - c0 + t2 - t0 + mine[10] + theirs[10] + mine[11] + theirs[11]
    me.damage += dealt
    boss.damage += dealt
    if gain > 0:
        scale = -dealt * expm1(-gain) / gain
        for price, worth, points in ((0, a1 - a0, armour_first - armour_own), (1, a2 - a1, armour_all - armour_first),
                                     (2, c1 - c0, crit_first - crit_own), (3, -c1, crit_all - crit_first),
                                     (4, t1 - t0, taken_first - taken_own), (5, t2 - t1, taken_all - taken_first),
                                     (_PLAIN, 1.0, 1.0)):
            if points:
                worth *= scale / points
                me.prices[price] += worth
                boss.prices[price] += worth
    joint = me.alone.keys() & boss.alone.keys() if me.alone and boss.alone else ()
    for one in (me, boss):
        for thing, gone in one.steep:
            if thing in joint:
                continue
            rest = gone[DAMAGE]
            if gone[ARMOUR]:
                rest += a2 - reach(armour_all - gone[ARMOUR])
            if gone[CRIT]:
                rest -= critical(crit_all - gone[CRIT])
            losses[thing] = losses.get(thing, 0.0) - dealt * expm1(-rest)
    for thing in joint:
        both = [x + y for x, y in zip(me.alone[thing], boss.alone[thing])]
        lost = both[DAMAGE] + a2 - reach(armour_all - both[ARMOUR]) - critical(crit_all - both[CRIT])
        # the flat ones are added for the whole state
        losses[thing] = losses.get(thing, 0.0) - dealt * (
            expm1(-lost) + me.flat.get(thing, 0.0) + boss.flat.get(thing, 0.0))
    return dealt * exp(-gain) if gain > 0 else dealt


def _own_source(ability_id: str, caster: str | None, cast_id: str, cast_of) -> tuple[Source | None, str]:
    """What *caster*'s copy under *ability_id* came from, by its id or, where
    many skills write that id, by its cast (*cast_of*, as for standing()),
    and the ability that stands for it; None for an id everybody shares, and
    where the cast is not known."""
    if ability_id in SOURCES:
        return SOURCES[ability_id], ability_id
    if ability_id in SHARED:
        return None, ""
    cast = cast_of(caster, cast_id) if caster is not None else None
    if ability_id in STATUSES:
        if cast and cast[0] in STATUS_CASTS:
            return STATUS_CASTS[cast[0]], cast[0]
        return STATUSES[ability_id], ability_id
    return (Source(cast[1], SKILL), cast[0]) if cast else (None, "")


class _Beside:
    """The copies on one unit that say what an effect came from, by caster and
    in the order they began: (start, id, source, the end, the latest end so
    far)."""

    def __init__(self, copies: Iterable[tuple[int, str, Source, float, str | None]]):
        self.by_caster: dict[str | None, list[tuple]] = {}
        for start, ability_id, source, end, caster in sorted(copies, key=lambda its: its[:3]):
            its = self.by_caster.setdefault(caster, [])
            its.append((start, ability_id, source, end, max(end, its[-1][4]) if its else end))

    def last(self, caster: str | None, start: int, end: float) -> tuple | None:
        """The one of *caster*'s that began last of those up between *start*
        and *end*."""
        its = self.by_caster.get(caster, ())
        at = bisect_left(its, (end,))
        while at and its[at - 1][4] > start:
            at -= 1
            if its[at][3] > start:
                return its[at]
        return None


def _name_copies(effect: int, copies: list[tuple], naming: list[tuple], known: dict, cast_of) -> list[tuple]:
    """(copy, source, rank, the id whose time it runs, caster, the ability
    that stands for the source) for *copies*, one effect's on one unit as
    (copy, ability id, caster, source or None, that ability); *naming*: the
    copies there that only name, in the same form.

    A shared id's copy goes by the last of these that began while it was up:
    an id that only names, then a copy of the source's own by the same
    caster. Without either it goes by what the caster had the effect from
    most in the fight (*known*), then by its cast, and last by the effect.
    One that such a copy of the source's own covers says nothing more and is
    left out."""
    named = _Beside((copy.start, ability_id, source, FOREVER if copy.end is None else copy.end, caster)
                    for copy, ability_id, caster, source, _icon in copies if source is not None)
    names = _Beside((copy.start, ability_id, source,
                     min(FOREVER if copy.end is None else copy.end,
                         copy.applied + (running_ms(ability_id) or FOREVER)), caster)
                    for copy, ability_id, caster, source, _icon in naming if source is not None)
    out = []
    for copy, ability_id, caster, source, icon in copies:
        rank, clock = NAMED, ability_id
        if source is None:
            if ability_id in SHARED:
                rank = BY_SHARED_ID
                end = FOREVER if copy.end is None else copy.end
                its_own = named.last(caster, copy.start, end)
                if its_own is not None and its_own[0] <= copy.start and its_own[3] >= end:
                    continue
                found = names.last(caster, copy.start, end) or its_own
                if found is not None:
                    _start, clock, source, *_rest = found
                    icon = clock
            if source is None:
                times = known.get((caster, effect))
                source = max(times, key=times.get) if times else None
            if source is None:
                cast = cast_of(caster, copy.cast) if caster is not None else None
                source, icon = ((Source(cast[1], SKILL), cast[0]) if cast else
                                (Source(EFFECTS[effect].name, ""), ability_id))
        out.append((copy, source, rank, clock, caster, icon))
    return out


def standing(tracker: EffectTracker, start_ms: int, end_ms: int, game_version: str,
             unit_of: Callable[[Copy], str | None], caster_of: Callable[[str], str | None],
             cast_of: Callable[[str, str], tuple[str, str] | None],
             ) -> tuple[dict[str, list[Stand]], dict[str, list[Stand]]]:
    """The copies of the followed effects that were up between *start_ms* and
    *end_ms*, by unit: (on the players, on the bosses). *unit_of*: the unit a
    copy counts on, None for one that does not matter; *caster_of*: whose a
    unit's copies are, None for nobody known; *cast_of*: a player's cast by
    its castTrackId, as (ability id, name).

    Where a copy ended as somebody else's of the same effect began on the
    unit, it is followed by a REPLACED one for the time it had left: from
    its last application, as long as its id runs (running_ms)."""
    ids = {at: rule.name[len(RULE_PREFIX):] for at, rule in enumerate(tracker.rules)
           if rule.name.startswith(RULE_PREFIX)}
    effect_of = meanings(game_version)
    groups: dict[tuple[int, str], tuple[list, list]] = {}
    known: dict[tuple[str | None, int], dict[Source, int]] = {}
    for copy in tracker.copies_in(ids, start_ms, end_ms):
        unit = unit_of(copy)
        ability_id = ids[copy.index]
        effect = effect_of.get(ability_id)
        only_names = effect is None and ability_id in NAMING
        if unit is None or (effect is None and not only_names):
            continue
        if only_names:
            effect = INDEX[NAMING[ability_id]]
        caster = caster_of(copy.source)
        source, icon = _own_source(ability_id, caster, copy.cast, cast_of)
        groups.setdefault((effect, unit), ([], []))[only_names].append((copy, ability_id, caster, source, icon))
        if source is not None and caster is not None:
            times = known.setdefault((caster, effect), {})
            times[source] = times.get(source, 0) + (end_ms if copy.end is None else copy.end) - copy.start
    on_players: dict[str, list[Stand]] = {}
    on_bosses: dict[str, list[Stand]] = {}
    for (effect, unit), (copies, naming) in groups.items():
        if not copies:
            continue
        stands = (on_players if EFFECTS[effect].scope == "group" else on_bosses).setdefault(unit, [])
        starts = sorted((copy.start, caster or "") for copy, _id, caster, _source, _icon in copies)
        for copy, source, rank, clock, caster, icon in _name_copies(effect, copies, naming, known, cast_of):
            end = end_ms if copy.end is None else copy.end
            stands.append(Stand(effect, copy.start, end, caster, source, rank, icon))
            if copy.end is None or caster is None:
                continue
            until = copy.applied + running_ms(clock)
            if until <= copy.end + SAME_MOMENT_MS:
                continue
            for start, other in starts[bisect_left(starts, (copy.end - SAME_MOMENT_MS, "")):]:
                if start > copy.end + SAME_MOMENT_MS:
                    break
                if other != caster:
                    stands.append(Stand(effect, copy.end, until, caster, source, rank + REPLACED, icon))
                    break
    return on_players, on_bosses


def _attacker(own: dict, fight: dict, share: float) -> Attacker:
    """A player's own penetration and critical damage as their Pen and crit
    tab has them with the default stars: the front bar's, and what Fated
    Fortune gave on average, which only its Arcanist ever has. *own*: the
    row's 'pen_crit', *fight*: the entry's."""
    pen = (own.get("static_pen") or [0])[pen_crit.FRONT]
    crit = pen_crit.CRIT_BASE + (own.get("static_crit") or [0])[pen_crit.FRONT]
    for star in pen_crit.assumed_rows(dict.fromkeys(STARS, True), bool(fight.get("instanced")), fight.get("group_size")):
        pen += (star.get("pen") or [0])[pen_crit.FRONT]
        crit += (star.get("crit") or [0])[pen_crit.FRONT]
    crit += sum(source["crit"] for source in own.get("sources") or () if source["name"] == "Fated Fortune")
    return Attacker(pen, crit, own.get("crit_cap") or pen_crit.CRIT_CAP, share)


def _unlisted_sets(row: dict, listed: set[str]) -> list[dict]:
    """The sets a player wears enough of that are not among the sources
    *listed*, each with why: 'name' and 'why'. LENGTHENS: it makes others'
    effects last longer, and its part is in their rows. NOT_SEEN: what it
    gives was not up on anyone who hit a boss, or on a boss. NOT_TOLD: it
    gives a buff or debuff counted here, and the log does not say when that
    came from the set, so its part is in the row of the skill that set it
    off or of the effect. NO_VALUE: the table has no figure for what it
    does, or it is its wearer's alone and in their own damage."""
    worn = [name for _pieces, name, _mythic in row.get("sets") or ()]
    worn += [name for pieces, name in row.get("all_sets") or ()
             if pieces >= 2 and str((gear_set_db.get_set_info(name) or {}).get("set_type")).endswith("MONSTER")]
    out = []
    for name in dict.fromkeys(map(normal_set_name, worn)):
        if name not in listed:
            why = (LENGTHENS if name in LENGTHENING else NOT_SEEN if name in set_names() else
                   NOT_TOLD if name in NOT_TOLD_APART else NO_VALUE)
            out.append({"name": name, "why": why})
    return out


def fight_fields(tracker: EffectTracker, rows: list[dict], bosses: Collection[str], damage: FightDamage,
                 fight: dict, record_of: Callable[[str], str],
                 caster_of: Callable[[str], str | None], cast_of: Callable[[str, str], tuple[str, str] | None],
                 game_version: str = "", permanent_debuffs: dict[str, list[str]] | None = None,
                 ) -> tuple[dict, dict[str, dict]]:
    """The fight's credit, for its entry: (the fight's, unit id -> a tank's
    or healer's). *rows*: the entry's players with their 'pen_crit' and
    role; *bosses*: the boss units; *fight*: the entry's 'pen_crit';
    *record_of*: the unit id a player's figures are kept under; *caster_of*
    and *cast_of* as for standing(); *permanent_debuffs*: what a Trial dummy
    keeps on itself, by unit.

    The fight's: 'on' ('boss', or '' when no boss was hit, and then nobody
    has figures) and 'damage' (the players' on the bosses). For a DPS, divide
    by the entry's boss_dps_time_s, the group's first hit on a boss to its
    last, as the group's boss DPS in the app does (damage_stats.dps, a
    second at least: a boss hit once has a time of 0). A player's: 'own' (their
    hits without the others' buffs), 'credit' (the sum of their sources'),
    'sources', the largest credit first, each {'name', 'kind'
    (credit_table.KINDS, '' for a source the log does not tell),
    'ability_id', 'effects' (their names, the largest first), 'covered' (the
    share of the damage dealt while it was up), 'credit', 'loss'}, and
    'sets', what else they wear (_unlisted_sets). All but 'covered' are
    damage."""
    players = {row["unit_id"]: row for row in rows if not row.get("companion")}
    dealt = {}
    for who in players:
        buckets = damage.player(who).target_buckets
        hit = {boss: {second: hit for second, hit in buckets[boss].items() if hit > 0}
               for boss in bosses if boss in buckets}
        if any(hit.values()):
            dealt[who] = hit
    total = sum(sum(seconds.values()) for hit in dealt.values() for seconds in hit.values())
    if not total:
        return {"on": "", "damage": 0}, {}
    entry = {"on": "boss", "damage": total}
    first = frozenset(who for who, row in players.items() if row.get("role") in CREDITED_ROLES)
    if not first:
        return entry, {}

    seconds = [second for hit in dealt.values() for buckets in hit.values() for second in buckets]
    start_ms, end_ms = 1000 * min(seconds), 1000 * (max(seconds) + 1)

    def unit_of(copy: Copy) -> str | None:
        if copy.kind in PLAYER_KINDS:
            who = record_of(copy.target)
            return who if who in dealt else None
        return copy.target if copy.target in bosses else None

    on_players, on_bosses = standing(tracker, start_ms - BEFORE_MS, end_ms, game_version, unit_of, caster_of, cast_of)
    for who in dealt:
        # The game writes no line for what a set gives its wearer at all times
        for buff, set_name in ((players[who].get("pen_crit") or {}).get("gives") or {}).items():
            if buff in INDEX:
                on_players.setdefault(who, []).append(
                    Stand(INDEX[buff], start_ms, end_ms, who, Source(set_name, SET), NAMED))
    for boss, names in (permanent_debuffs or {}).items():
        on_bosses.setdefault(boss, []).extend(
            Stand(INDEX[name], start_ms, end_ms, None, Source(name, ""), NAMED) for name in names)
    attackers = {}
    for who in dealt:
        figures = damage.player(who)
        attackers[who] = _attacker(players[who].get("pen_crit") or {}, fight,
                                   figures.boss_crit_damage / figures.boss_damage if figures.boss_damage else 0.0)
    shares = share_out(dealt, on_players, on_bosses, attackers, first, fight.get("cap") or pen_crit.PEN_CAP_INSTANCED,
                       fight.get("group_size") == "large")
    ability_ids: dict[tuple[str | None, Source], str] = {}
    for stands in (*on_players.values(), *on_bosses.values()):
        for stand in stands:
            if stand.ability_id:
                ability_ids.setdefault((stand.caster, stand.source), stand.ability_id)
    sources: dict[str, list[dict]] = {who: [] for who in first}
    for (caster, source), part in shares.parts.items():
        if caster in first:
            sources[caster].append({
                "name": source.name, "kind": source.kind, "ability_id": ability_ids.get((caster, source), ""),
                "effects": [EFFECTS[effect].name for effect in sorted(part.effects, key=lambda e: (-part.effects[e], e))],
                "covered": round(part.covered / total, 4), "credit": round(part.credit), "loss": round(part.loss)})
    out = {}
    for who, its in sources.items():
        its.sort(key=lambda source: (-source["credit"], -source["covered"], source["name"]))
        out[who] = {"own": round(shares.own.get(who, 0.0)), "credit": sum(source["credit"] for source in its),
                    "sources": its, "sets": _unlisted_sets(players[who], {source["name"] for source in its})}
    return entry, out
