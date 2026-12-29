"""
Credited DPS: what each buff and debuff added to the others' hits.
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
LENGTHENS, NO_VALUE, NOT_SEEN = "lengthens", "no value", "not seen"
BEFORE_MS = 10000  # copies this long before the first hit on a boss are read too: one could have been replaced since
SAME_MOMENT_MS = 50  # the log writes one copy's end and the next one's start this close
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
    for effect, start, end, caster, source, rank, _ability_id in stands:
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


def _own_source(ability_id: str, cast: tuple[str, str] | None) -> tuple[Source | None, str]:
    """What a copy under *ability_id* came from, by its id or, where many
    skills write that id, by its *cast* (ability id, name), and the ability
    that stands for it; None for an id everybody shares, and where the cast
    is not known."""
    if ability_id in SOURCES:
        return SOURCES[ability_id], ability_id
    if ability_id in STATUSES:
        if cast and cast[0] in STATUS_CASTS:
            return STATUS_CASTS[cast[0]], cast[0]
        return STATUSES[ability_id], ability_id
    if cast is None or ability_id in SHARED:
        return None, ""
    return Source(cast[1], SKILL), cast[0]


def _name_copies(effect: int, copies: list[tuple], naming: list[tuple], known: dict, cast_of) -> list[tuple]:
    """(copy, source, rank, the id whose time it runs, caster, the ability
    that stands for the source) for each of *copies*, one effect's on one
    unit as (copy, ability id, caster, source or None, that ability);
    *naming*: the copies there that only name, in the same form.

    A shared id's copy goes by the last of these that began while it was up:
    an id that only names, then a copy of the source's own by the same
    caster. Without either it goes by what the caster had the effect from
    most in the fight (*known*), then by its cast, and last by the effect."""
    out = []
    for copy, ability_id, caster, source, icon in copies:
        rank, clock = NAMED, ability_id
        if source is None:
            if ability_id in SHARED:
                rank = BY_SHARED_ID
                for others in (naming, copies):
                    beside = [(other.start, other_id, other_source)
                              for other, other_id, other_caster, other_source, _icon in others
                              if other_source is not None and other_caster == caster
                              and (copy.end is None or other.start < copy.end)
                              and (other.end is None or other.end > copy.start)
                              and (others is copies or other.applied + running_ms(other_id) > copy.start)]
                    if beside:
                        _start, clock, source = max(beside)
                        icon = clock
                        break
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
        source, icon = _own_source(ability_id, cast_of(caster, copy.cast) if caster is not None else None)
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
    *listed*, each with why: 'name' and 'why' (LENGTHENS, NO_VALUE or
    NOT_SEEN)."""
    worn = [name for _pieces, name, _mythic in row.get("sets") or ()]
    worn += [name for pieces, name in row.get("all_sets") or ()
             if pieces >= 2 and str((gear_set_db.get_set_info(name) or {}).get("set_type")).endswith("MONSTER")]
    out = []
    for name in dict.fromkeys(map(normal_set_name, worn)):
        if name not in listed:
            why = LENGTHENS if name in LENGTHENING else NOT_SEEN if name in set_names() else NO_VALUE
            out.append({"name": name, "why": why})
    return out


def fight_fields(tracker: EffectTracker, rows: list[dict], bosses: Collection[str], damage: FightDamage,
                 hit_ms: list[list[int]], fight: dict, record_of: Callable[[str], str],
                 caster_of: Callable[[str], str | None], cast_of: Callable[[str, str], tuple[str, str] | None],
                 game_version: str = "", permanent_debuffs: dict[str, list[str]] | None = None,
                 ) -> tuple[dict, dict[str, dict]]:
    """The fight's credit, for its entry: (the fight's, unit id -> a tank's
    or healer's). *rows*: the entry's players with their 'pen_crit' and
    role; *bosses*: the boss units; *hit_ms*: the entry's boss_hit_window;
    *fight*: the entry's 'pen_crit'; *record_of*: the unit id a player's
    figures are kept under; *caster_of* and *cast_of* as for standing();
    *permanent_debuffs*: what a Trial dummy keeps on itself, by unit.

    The fight's: 'on' ('boss', or '' when no boss was hit, and then nobody
    has figures), 'damage' (the players' on the bosses) and 'ms' (the time
    the group was hitting one, which the reader divides by). A player's:
    'own' (their hits without the others' buffs), 'credit', 'sources', the
    largest credit first, each {'name', 'kind' (credit_table.KINDS, '' for a
    source the log does not tell), 'ability_id', 'effects' (their names, the
    largest first), 'covered' (the share of the damage dealt while it was
    up), 'credit', 'loss'}, and 'sets', what else they wear
    (_unlisted_sets). All but 'covered' are damage."""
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
        return {"on": "", "damage": 0, "ms": 0}, {}
    entry = {"on": "boss", "damage": total, "ms": sum(end - start for start, end in hit_ms)}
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
