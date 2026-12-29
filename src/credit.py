"""
Credited DPS: what each buff and debuff added to the others' hits.
"""

from __future__ import annotations

from collections.abc import Iterable
from math import exp, expm1, log
from typing import NamedTuple

from credit_table import ARMOUR, CRIT, DAMAGE, EFFECTS, TAKEN, Source

# Resistance over this is the share of a hit that a target takes off
# (docs/reference/damage-and-mitigation.md)
ARMOUR_CONSTANT = 50000
# How a copy counts, the lower one first: under its source's own id, under
# the id everybody shares, and one that somebody else's took the place of,
# for as long as it would still have run
NAMED, BY_SHARED_ID, REPLACED, REPLACED_SHARED = range(4)
OWN, FIRST, REST = range(3)  # who brought an effect: the attacker, tanks and healers, the others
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


class _State:
    """The copies on a unit at one time, and what they come to for every hit
    under them. A fight has far fewer of these than seconds: they are worked
    out once each, and a hit only adds its damage and prices to them."""
    __slots__ = ("alone", "damage", "flat", "given", "held", "points", "prices", "steep")

    def __init__(self, points, given, alone, held):
        self.points = points  # by part and group: _slot
        self.given = given  # [(price's place, effect, thing, points)] of the others' effects
        self.held = held  # every thing that was up
        # thing -> (armour, critical damage, the logarithm of the rest) that nobody else had up
        self.alone = alone
        self.steep = [(thing, *worth) for thing, worth in alone.items() if worth[0] or worth[1]]
        # What the damage under this state would lose without a thing whose
        # effects are worth the same on every hit
        self.flat = {thing: -expm1(-worth[2]) for thing, worth in alone.items() if not (worth[0] or worth[1])}
        self.damage = 0
        self.prices = [0.0] * 7


def _slot(part: int, group: int) -> int:
    return 3 * part + group


def _by_second(stands: Iterable[Stand], seconds: Iterable[int], things: dict) -> dict[int, frozenset]:
    """second -> the copies that stood in it, as (effect, caster, thing,
    rank), for each log second in *seconds*. A copy counts in the seconds
    whose middle it covers. *things* numbers the (caster, source) pairs."""
    edges: dict[int, list[tuple[tuple, int]]] = {}
    for effect, start, end, caster, source, rank in stands:
        begin, stop = (start + 499) // 1000, (end - 501) // 1000 + 1
        if begin < stop:
            copy = (effect, caster, things.setdefault((caster, source), len(things)), rank)
            edges.setdefault(begin, []).append((copy, 1))
            edges.setdefault(stop, []).append((copy, -1))
    out: dict[int, frozenset] = {}
    up: dict[tuple, int] = {}
    turns = sorted(edges)
    at, now = 0, frozenset()
    for second in sorted(seconds):
        changed = False
        while at < len(turns) and turns[at] <= second:
            for copy, step in edges[turns[at]]:
                count = up.get(copy, 0) + step
                if count:
                    up[copy] = count
                else:
                    del up[copy]
            at, changed = at + 1, True
        if changed:
            now = frozenset(up)
        out[second] = now
    return out


def _state(copies: frozenset, attacker: str | None, first: frozenset[str], values: list[float]) -> _State:
    """What *copies* come to for the hits of *attacker*, None for anybody who
    has none among them: whose each effect is, by the module's rules."""
    by_effect: dict[int, dict[str | None, list[tuple[int, int]]]] = {}
    for effect, caster, thing, rank in copies:
        by_effect.setdefault(effect, {}).setdefault(caster, []).append((rank, thing))
    points = [0.0] * 12
    given, held = [], set()
    alone: dict[int, list[float]] = {}
    taken = []
    # Any order gives the same sums; a fixed one gives them to the last digit
    for effect, by_caster in sorted(by_effect.items()):
        standing = {caster for caster, ranked in by_caster.items() if min(ranked)[0] < REPLACED}
        if not standing:
            continue  # a replaced copy alone: the effect was not there
        part, value = EFFECTS[effect].part, values[effect]
        # One caster's best copies: a shared id's name counts for nothing beside
        # the source's own id, nor does a replaced copy beside one that stands
        its_best = {caster: [thing for rank, thing in ranked if rank == min(ranked)[0]]
                    for caster, ranked in by_caster.items()}
        for its in its_best.values():
            held.update(its)
        if attacker is not None and attacker in standing:
            group, casters = OWN, ()
        else:
            casters = [caster for caster in by_caster if caster in first]
            group = FIRST if casters else REST
            casters = casters or standing
        points[_slot(part, group)] += value
        for caster in casters:
            its = its_best[caster]
            price = _PLAIN if part == DAMAGE else 2 * part + group - 1
            given.extend((price, effect, thing, value / len(casters) / len(its)) for thing in its)
        # What only one thing held up goes with it
        [holder, *others] = its_best
        if not others and holder is not None and holder != attacker and len(its_best[holder]) == 1:
            worth = alone.setdefault(its_best[holder][0], [0.0, 0.0, 0.0])
            if part == TAKEN:
                taken.append((worth, value))
            else:
                worth[2 if part == DAMAGE else part] += value
    # Damage taken is all on the target, so its sum is known here
    total = sum(points[_slot(TAKEN, group)] for group in (OWN, FIRST, REST))
    without: dict[int, list] = {}
    for worth, value in taken:
        without.setdefault(id(worth), [worth, 0.0])[1] += value
    for worth, value in without.values():
        worth[2] += log((100 + total) / (100 + total - value))
    return _State(points, given, alone, held)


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
    seconds: dict[str, set[int]] = {}
    for bosses in damage.values():
        for boss, buckets in bosses.items():
            seconds.setdefault(boss, set()).update(buckets)
    boss_copies = {boss: _by_second(on_bosses.get(boss, ()), wanted, things) for boss, wanted in seconds.items()}
    boss_things = set(things.values())
    casters: dict[frozenset, set] = {}
    states: dict[tuple[frozenset, str | None], _State] = {}

    def state(copies: frozenset, attacker: str) -> _State:
        its = casters.get(copies)
        if its is None:
            its = casters[copies] = {copy[1] for copy in copies}
        key = copies, attacker if attacker in its else None
        found = states.get(key)
        if found is None:
            found = states[key] = _state(copies, key[1], first, values)
        return found

    own: dict[str, float] = {}
    losses: dict[int, float] = {}
    twice: dict[int, int] = {}
    total = 0
    for attacker, bosses in damage.items():
        mine = _by_second(on_players.get(attacker, ()), set().union(*bosses.values()), things)
        rows: dict[tuple[frozenset, frozenset], int] = {}
        for boss, buckets in bosses.items():
            theirs = boss_copies[boss]
            for second, dealt in buckets.items():
                key = mine[second], theirs[second]
                rows[key] = rows.get(key, 0) + dealt
        pen, crit, cap, share = attackers[attacker]
        kept = 0.0
        for (my_copies, boss_copies_then), dealt in rows.items():
            me, boss = state(my_copies, attacker), state(boss_copies_then, attacker)
            total += dealt
            kept += _row(dealt, me, boss, armour - pen, crit, cap, share, losses)
            if not me.held.isdisjoint(boss.held):
                for thing in me.held & boss.held:
                    twice[thing] = twice.get(thing, 0) + dealt
        own[attacker] = kept
    parts = {key: Part() for key in things}
    by_thing = list(parts.values())
    for one in states.values():
        for thing in one.held:
            by_thing[thing].covered += one.damage
        for thing, lost in one.flat.items():
            by_thing[thing].loss += one.damage * lost
        for price, effect, thing, points in one.given:
            part, credit = by_thing[thing], one.prices[price] * points
            part.credit += credit
            part.effects[effect] = part.effects.get(effect, 0.0) + credit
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
        for thing, armour_points, crit_points, rest in one.steep:
            if thing in joint:
                continue
            if armour_points:
                rest += a2 - reach(armour_all - armour_points)
            if crit_points:
                rest -= critical(crit_all - crit_points)
            losses[thing] = losses.get(thing, 0.0) - dealt * expm1(-rest)
    for thing in joint:
        both = [x + y for x, y in zip(me.alone[thing], boss.alone[thing])]
        lost = both[2] + a2 - reach(armour_all - both[ARMOUR]) - critical(crit_all - both[CRIT])
        # the flat ones are added for the whole state
        losses[thing] = losses.get(thing, 0.0) - dealt * (
            expm1(-lost) + me.flat.get(thing, 0.0) + boss.flat.get(thing, 0.0))
    return dealt * exp(-gain) if gain > 0 else dealt
