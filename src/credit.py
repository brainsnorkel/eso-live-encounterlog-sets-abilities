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
   Crusher alone is worth more from one player than from another, by their
   glyph. Of two tanks' or healers' the stronger takes all (issue #640), but
   no log had two up: a Crusher keeps its place until its 5 seconds are over,
   whoever else has the glyph. In some 3,900 changes from one caster to
   another on 200 veteran logs, no copy ended early as the next one began,
   the stronger glyph's no more than the weaker's. So none counts as
   replaced: its id runs 5.1 seconds by the game's data, and the tenth over
   would give the old one a second of the next one's. Beside a stronger one
   that is not a tank's or healer's, such as a Trial dummy's own, theirs has
   what their glyph takes off, and the other the rest.

Whose a copy is and what it came from (standing): a pet's copy is its
owner's. A companion's is nobody's, because its damage has a row of its own,
and neither is one of a caster the log does not name; such copies still
fill up armour and the rest. The source is told by the copy's id where one
set or skill alone writes it, then by the cast that applied it, then by an
id beside it that only names, then by what its caster had the effect from
most in the fight. Only a copy with none of these goes by the effect's
name. Where a player has one buff from two things at once, as from Saxhleel
Champion and the Aggressive Horn that set it off, each has it for as long as
its own id runs, and they share the time both do.

Some of a player's own buffs have no line. What a set gives its wearer at all
times is in a table (AT_ALL_TIMES). What a player had before the log or the
fight began is in the PLAYER_INFO line, which names no caster: an id that
only its holder ever puts on is theirs (OWN_ONLY), and Lucent Echoes is of
who wears the set. Read as nobody's, a tank's Igneous Weapons had two to nine
times the credit in the four fights of one log, for hits of players with
Inspired Scholarship. A Trial dummy's own debuffs are nobody's. A wearer of
Lucent Echoes gets nothing from it, whoever cast the copy, so none stands on
them (pen_crit.NOT_FOR_WEARERS, issue #695).

What is taken as it comes on average, because the log or the finished fight
does not have it hit by hit:

- time goes by the log's seconds, as the damage on each target does. A copy
  counts in the seconds whose middle it covers, and one that ended with the
  boss's death to the end of that second, since every hit in it came before;
- a copy goes by its last application. Of a status effect that a skill and
  something else keep up in turn the whole goes to the last: 4% of the time
  of Concussed, 1% of Chilled. That moves credit between two rows of one
  player, and the player's own is right;
- a player's share of critical damage over the fight stands for each second;
- the factors are the study's (credit_table), one for all players, and Touch
  of Z'en is worth 4.3 points, or 2.0 in a group of two to four;
- a player's own penetration and critical damage are the Pen and crit tab's
  for the front bar, or under Oakensoul Ring the bar in use (issue #585),
  with the default stars. What a reader picks in Settings does not change
  the credit;
- a player's Crusher is the strongest glyph on their weapons, as in the Pen
  and crit tab (pen_crit.crusher_weapons), and an Infused one without Torug's
  Pact, 2,108, where the log does not have their build or shows no such
  glyph in it.

Measured against a study that did the same hit by hit, with factors that
follow each player's own buffs: 143 veteran boss fights of 22 split logs,
versions 11.2 to 12.1. In the 113 trial fights the credit of a tank or
healer who added over 1% (415 of them in all) is off by 3.5% of itself in the
middle case and by 13.0% in one of ten; in the 93 where both also saw the
same roles by 3.3% and 10.5%. With the table's values before issue #640 the
113 were off by 4.8% and 15.9%, and mostly too high. Without rule 4's running
times a trial version of this sum, with those values too, was off by 6.8% and
24.7%, because the tracker shows a replaced copy as ended.

That is a check of the sum, and only in part one of the values: the study's
factors come from the same pairs of hits as the table's.

The study is no truth in three things. Its factors are from before version 0.8
of the paper (issue #680), the table's are that version's: with the values of
version 0.7 the middle case was 3.4%. It counts every Crusher as 2,108, so the
13 of its 128 rows for one that is not Infused are now 0.79 of the study's in
the middle case, and were 1.01. And it did not read the PLAYER_INFO lines, so
it missed that an Arcanist with Inspired Scholarship on a bar has Major
Brutality and Sorcery at all times, and gave Igneous Weapons and Molten
Armaments credit for those hits. Without the sources of that buff the 113
fights are off by 3.3% and 10.2%, and 23 fights of two to four players with
the same roles by 2.5% and 7.3%; with them those are off by 3.0% and 33.4%.

Speed. A fight has thousands of copies and far fewer different moments. So
each effect's copies on a unit are swept once, in order of time, into a
number for how the effect stood (_form); a second is the set of those
numbers, the same sets come back again and again, and each is worked out
once (_State). A hit then only adds its damage and six prices to two
states, and the prices are paid out to the sources at the end.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from math import exp, expm1, log
from types import MappingProxyType
from typing import NamedTuple

import pen_crit
from credit_table import (
    ARMOUR,
    AT_ALL_TIMES,
    CRIT,
    DAMAGE,
    EFFECTS,
    INDEX,
    LENGTHENING,
    NAMING,
    NOT_TOLD_APART,
    OWN_ONLY,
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
CRUSHER = INDEX["Crusher"]  # the one effect whose value is its caster's (share_out's crushers)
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
        self.covered = 0  # the damage that had it: on a boss or on the attacker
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


def _worth(form: tuple, attacker: str | None, first: frozenset[str], value: float,
           by_whom: Mapping[str | None, float]) -> _Worth:
    """What the effect of *form* comes to for the hits of *attacker*, None
    for anybody who does not have it up themselves. *value*: a copy's, but
    for the casters in *by_whom*, whose copies have a value of their own."""
    effect, by_caster = form
    part = EFFECTS[effect].part
    held = tuple(thing for _caster, _gone, its in by_caster for thing in its)
    values = {caster: by_whom.get(caster, value) for caster, _gone, _its in by_caster}
    value = max(values.values())
    if attacker is not None:
        return _Worth(_slot(part, OWN), value, 0, (), held, None)
    copies = [(caster, its) for caster, _gone, its in by_caster if caster in first]
    group = FIRST if copies else REST
    copies = copies or [(caster, its) for caster, gone, its in by_caster if not gone]
    most = max(values[caster] for caster, _its in copies)

    def even(points: float, givers: list[tuple[int, ...]]) -> tuple[tuple[int, float], ...]:
        return tuple((thing, points / len(givers) / len(its)) for its in givers for thing in its)

    given = even(most, [its for caster, its in copies if values[caster] == most])
    if most < value:  # somebody else's is stronger
        given += even(value - most, [its for caster, _gone, its in by_caster if values[caster] == value])
    # What only one thing held up goes with it
    alone = held[0] if len(held) == 1 and by_caster[0][0] is not None else None
    return _Worth(_slot(part, group), value, _PLAIN if part == DAMAGE else 2 * part + group - 1, given, held, alone)


def share_out(damage: dict[str, dict[str, dict[int, int]]], on_players: dict[str, Iterable[Stand]],
              on_bosses: dict[str, Iterable[Stand]], attackers: dict[str, Attacker], first: frozenset[str],
              armour: int = 18200, large: bool = True,
              crushers: Mapping[str | None, float] = MappingProxyType({})) -> Shares:
    """Whose the damage on the bosses is. *damage*: attacker -> boss -> log
    second -> damage; *on_players* and *on_bosses*: the copies on each;
    *first*: the tanks and healers, who come before the others; *armour*:
    the bosses' resistance; *large*: a group of five or more; *crushers*: a
    player -> what their Crusher takes off, where that is known. The
    attackers' own hits and everybody's credit add up to the damage."""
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
            effect = forms[number][0]
            found = worths[key] = _worth(forms[number], key[1], first, values[effect],
                                         crushers if effect == CRUSHER else {})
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
    __slots__ = ("by_caster",)

    def __init__(self, copies: Iterable[tuple[int, str, Source, float, str | None]]):
        self.by_caster: dict[str | None, list[tuple]] = {}
        for start, ability_id, source, end, caster in sorted(copies, key=lambda its: its[:3]):
            its = self.by_caster.setdefault(caster, [])
            its.append((start, ability_id, source, end, max(end, its[-1][4]) if its else end))

    def last(self, caster: str | None, start: int, end: float) -> tuple | None:
        """The one of *caster*'s that began last of those up between *start*
        and *end*."""
        return next(self.back(caster, start, end), None)

    def back(self, caster: str | None, start: int, end: float) -> Iterator[tuple]:
        """Those of *caster*'s that were up between *start* and *end*, the
        one that began last first."""
        its = self.by_caster.get(caster, ())
        at = bisect_left(its, (end,))
        while at and its[at - 1][4] > start:
            at -= 1
            if its[at][3] > start:
                yield its[at]


def _parted(copy: Copy, names: list[tuple]) -> Iterator[tuple[Copy, tuple]]:
    """A shared id's *copy* with several *names* (_Beside.back) of different
    sources, as a copy for each: for as long as that one ran, and to where
    the next begins, or to the end, where none of them did."""
    last = FOREVER if copy.end is None else copy.end
    parts = [[max(name[0], copy.start), min(name[3], last), name] for name in reversed(names)]
    parts[0][0] = copy.start
    longest = parts[0]
    for part in parts[1:]:
        longest[1] = max(longest[1], part[0])
        if part[1] >= longest[1]:
            longest = part
    longest[1] = last
    for start, end, name in parts:
        yield copy._replace(start=start, end=None if end == FOREVER else end), name


def _name_copies(effect: int, copies: list[tuple], naming: list[tuple], known: dict, cast_of) -> list[tuple]:
    """(copy, source, rank, the id whose time it runs, caster, the ability
    that stands for the source) for *copies*, one effect's on one unit as
    (copy, ability id, caster, source or None, that ability); *naming*: the
    copies there that only name, in the same form.

    A shared id's copy goes by the ids that only name and were up with it by
    the same caster, each for its own time (_parted), then by the last copy
    of a source's own there. Without either it goes by what the caster had
    the effect from most in the fight (*known*), then by its cast, and last
    by the effect. One that such a copy of the source's own covers says
    nothing more and is left out."""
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
                beside = list(names.back(caster, copy.start, end))
                if len({name[2] for name in beside}) > 1:
                    out.extend((part, name[2], rank, name[1], caster, name[1]) for part, name in _parted(copy, beside))
                    continue
                found = beside[0] if beside else its_own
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
             wearers: Mapping[str, Sequence[str]] = MappingProxyType({}),
             gone: Mapping[str, int | None] = MappingProxyType({}),
             geared: Collection[str] = frozenset(),
             ) -> tuple[dict[str, list[Stand]], dict[str, list[Stand]]]:
    """The copies of the followed effects that were up between *start_ms* and
    *end_ms*, by unit: (on the players, on the bosses). *unit_of*: the unit a
    copy counts on, None for one that does not matter; *caster_of*: whose a
    unit's copies are, None for nobody known; *cast_of*: a player's cast by
    its castTrackId, as (ability id, name); *wearers*: a set's name -> the
    players who wear it; *gone*: a boss -> when it died, None for one that
    did not.

    Where a copy ended as somebody else's of the same effect began on the
    unit, it is followed by a REPLACED one for the time it had left: from
    its last application, as long as its id runs (running_ms). Not so a
    Crusher, which always runs to its end."""
    ids = {at: rule.name[len(RULE_PREFIX):] for at, rule in enumerate(tracker.rules)
           if rule.name.startswith(RULE_PREFIX)}
    effect_of = meanings(game_version)
    groups: dict[tuple[int, str], tuple[list, list]] = {}
    known: dict[tuple[str | None, int], dict[Source, int]] = {}
    followed = tracker.copies_in(ids, start_ms, end_ms)
    # Who gets nothing of a set's buff for wearing the set (issue #695): the
    # *wearers*, and who has a copy of their own and no gear in the log (is not
    # in *geared*)
    shut_out = {name: set(wearers.get(name, ())) for name in pen_crit.NOT_FOR_WEARERS}
    for copy in followed:
        effect = effect_of.get(ids[copy.index])
        name = None if effect is None else EFFECTS[effect].name
        if (name in shut_out and copy.source and (unit := unit_of(copy)) is not None and unit not in geared
                and caster_of(copy.source) == unit):
            shut_out[name].add(unit)
    for copy in followed:
        unit = unit_of(copy)
        ability_id = ids[copy.index]
        effect = effect_of.get(ability_id)
        only_names = effect is None and ability_id in NAMING
        if unit is None or (effect is None and not only_names):
            continue
        if only_names:
            effect = INDEX[NAMING[ability_id]]
        casters: Sequence[str | None] = (caster_of(copy.source),)
        if not copy.source and copy.kind in PLAYER_KINDS:
            # A PLAYER_INFO line's, which names no caster
            if ability_id in OWN_ONLY:
                casters = (unit,)
            elif ability_id in SOURCES:
                casters = wearers.get(SOURCES[ability_id].name) or casters
        if unit in shut_out.get(EFFECTS[effect].name, ()):
            continue
        for caster in casters:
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
        death = gone.get(unit)
        for copy, source, rank, clock, caster, icon in _name_copies(effect, copies, naming, known, cast_of):
            end = end_ms if copy.end is None else copy.end
            died = death is not None and abs(end - death) <= SAME_MOMENT_MS
            if died:
                end = 1000 * (end // 1000 + 1)
            stands.append(Stand(effect, copy.start, end, caster, source, rank, icon))
            if copy.end is None or died or caster is None or effect == CRUSHER:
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
    tab has them with the default stars: the front bar's (under Oakensoul
    Ring the bar in use's, which pen_crit.player_rows puts in its place),
    and what Fated Fortune gave on average, which only its Arcanist ever
    has. *own*: the row's 'pen_crit', *fight*: the entry's."""
    pen = (own.get("static_pen") or [0])[pen_crit.FRONT]
    crit = pen_crit.CRIT_BASE + (own.get("static_crit") or [0])[pen_crit.FRONT]
    for star in pen_crit.assumed_rows(dict.fromkeys(STARS, True), bool(fight.get("instanced")), fight.get("group_size")):
        pen += (star.get("pen") or [0])[pen_crit.FRONT]
        crit += (star.get("crit") or [0])[pen_crit.FRONT]
    crit += sum(source["crit"] for source in own.get("sources") or () if source["name"] == "Fated Fortune")
    return Attacker(pen, crit, own.get("crit_cap") or pen_crit.CRIT_CAP, share)


def _worn(row: dict) -> list[str]:
    """The sets a player wears enough of, a monster set's two among them."""
    worn = [name for _pieces, name, _mythic in row.get("sets") or ()]
    worn += [name for pieces, name in row.get("all_sets") or ()
             if pieces >= 2 and str((gear_set_db.get_set_info(name) or {}).get("set_type")).endswith("MONSTER")]
    return list(dict.fromkeys(map(normal_set_name, worn)))


def _unlisted_sets(worn: Iterable[str], listed: set[str], stronger: bool = False) -> list[dict]:
    """The sets a player has on (*worn*) that are not among the sources
    *listed*, each with why: 'name' and 'why'. LENGTHENS: it makes others'
    effects last longer, and its part is in their rows. NOT_SEEN: what it
    gives was not up on anybody else who hit a boss, or on a boss.
    NOT_TOLD: it gives a buff or debuff counted here, and the log does not
    say when that came from the set, so its part is in the row of the skill
    that set it off or of the effect; or it is Torug's Pact, and the player
    has a Crusher that it makes *stronger*. NO_VALUE: the table has no figure for
    what it does, or it is its wearer's alone and in their own damage."""
    out = []
    for name in worn:
        if name not in listed:
            why = (LENGTHENS if name in LENGTHENING else NOT_SEEN if name in set_names() else
                   NOT_TOLD if name in NOT_TOLD_APART or stronger and name == "Torug's Pact" else NO_VALUE)
            out.append({"name": name, "why": why})
    return out


def fight_fields(tracker: EffectTracker, rows: list[dict], bosses: Mapping[str, int | None], damage: FightDamage,
                 fight: dict, record_of: Callable[[str], str],
                 caster_of: Callable[[str], str | None], cast_of: Callable[[str, str], tuple[str, str] | None],
                 game_version: str = "", permanent_debuffs: dict[str, list[str]] | None = None,
                 crushers: Mapping[str | None, float] = MappingProxyType({}),
                 set_wearers: Mapping[str, Sequence[str]] = MappingProxyType({}),
                 geared: Collection[str] = frozenset(),
                 ) -> tuple[dict, dict[str, dict]]:
    """The fight's credit, for its entry: (the fight's, unit id -> a tank's
    or healer's). *rows*: the entry's players with their 'pen_crit' and
    role; *bosses*: the boss units and when each died, None for one that did
    not; *fight*: the entry's 'pen_crit';
    *record_of*: the unit id a player's figures are kept under; *caster_of*
    and *cast_of* as for standing(); *permanent_debuffs*: what a Trial dummy
    keeps on itself, by unit; *crushers*: a player -> what the Crusher of
    their glyph takes off, for those whose build has one; *set_wearers*: for
    each set of pen_crit.NOT_FOR_WEARERS, the players whose gear has it
    (pen_crit.wears_the_set). The rows' list of sets counts each version
    apart and both bars' weapons together, which is not the same players.
    *geared*: the players whose gear the log gives, whom it alone decides.

    The fight's: 'on' ('boss', or '' when no boss was hit, and then nobody
    has figures) and 'damage' (the players' on the bosses). For a DPS, divide
    by the entry's boss_dps_time_s, the group's first hit on a boss to its
    last, as the group's boss DPS in the app does (damage_stats.dps, a
    second at least: a boss hit once has a time of 0). A player's: 'own' (their
    hits without the others' buffs), 'credit' (the sum of their sources'),
    'sources', what was up on somebody else or on a boss, the largest credit
    first, each {'name', 'kind' (credit_table.KINDS, '' for a source the log
    does not tell), 'ability_id', 'effects' (their names, the largest first,
    also where they were worth nothing because the others had them
    already), 'covered' (the share of the damage that had it: of a debuff
    what was dealt to a boss with it on, of a buff what the players who had
    it dealt), 'credit', 'loss'}, and 'sets', what else they wear
    (_unlisted_sets).
    All but 'covered' are damage."""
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

    worn = {who: _worn(row) for who, row in players.items()}
    wearers: dict[str, list[str]] = {}
    for who, names in worn.items():
        for name in names:
            wearers.setdefault(name, []).append(who)
    wearers.update((name, [who for who in set_wearers.get(name, ()) if who in players])
                   for name in pen_crit.NOT_FOR_WEARERS)
    on_players, on_bosses = standing(
        tracker, start_ms - BEFORE_MS, end_ms, game_version, unit_of, caster_of, cast_of, wearers, bosses, geared)
    for who in dealt:
        on_players.setdefault(who, []).extend(
            Stand(INDEX[buff], start_ms, end_ms, who, Source(name, SET), NAMED)
            for name in worn[who] for buff in AT_ALL_TIMES.get(name, ()))
    for boss, names in (permanent_debuffs or {}).items():
        on_bosses.setdefault(boss, []).extend(
            Stand(INDEX[name], start_ms, end_ms, None, Source(name, ""), NAMED) for name in names)
    attackers = {}
    for who in dealt:
        figures = damage.player(who)
        attackers[who] = _attacker(players[who].get("pen_crit") or {}, fight,
                                   figures.boss_crit_damage / figures.boss_damage if figures.boss_damage else 0.0)
    shares = share_out(dealt, on_players, on_bosses, attackers, first, fight.get("cap") or pen_crit.PEN_CAP_INSTANCED,
                       fight.get("group_size") == "large", crushers)
    ability_ids: dict[tuple[str | None, Source], str] = {}
    gave: dict[tuple[str | None, Source], set[int]] = {}  # to somebody else, or on a boss
    for unit, stands in (*on_players.items(), *on_bosses.items()):
        for stand in stands:
            if stand.caster != unit:
                gave.setdefault((stand.caster, stand.source), set()).add(stand.effect)
            if stand.ability_id:
                ability_ids.setdefault((stand.caster, stand.source), stand.ability_id)
    sources: dict[str, list[dict]] = {who: [] for who in first}
    for (caster, source), part in shares.parts.items():
        if caster in first and (caster, source) in gave:
            effects = sorted(gave[caster, source], key=lambda e, its=part.effects: (-its.get(e, 0.0), e))
            sources[caster].append({
                "name": source.name, "kind": source.kind, "ability_id": ability_ids.get((caster, source), ""),
                "effects": [EFFECTS[effect].name for effect in effects],
                "covered": round(part.covered / total, 4), "credit": round(part.credit), "loss": round(part.loss)})
    out = {}
    for who, its in sources.items():
        its.sort(key=lambda source: (-source["credit"], -source["covered"], source["name"]))
        out[who] = {"own": round(shares.own.get(who, 0.0)), "credit": sum(source["credit"] for source in its),
                    "sources": its, "sets": _unlisted_sets(
                        worn[who], {source["name"] for source in its},
                        crushers.get(who, 0) > EFFECTS[CRUSHER].value and any("Crusher" in source["effects"] for source in its))}
    return entry, out
