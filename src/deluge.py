"""
Who exploded with Rapid Deluge on Tideborn Taleria's platform, and whom it hit
(issue #605).

Taleria marks five players, on normal four. Some six seconds later the mark
ends. Whoever is swimming then is safe, and whoever is not explodes and hits
everybody near. The log gives every one of those hits to Taleria and never says
whose mark it was. This module works it out from two ids, for the engine (a
finding on the player) and for the fight replay (a circle where they exploded).

Measured on 2026-12-30 on 22 of the maintainer's logs of the veteran trial,
game versions 11.1 to 12.1: 195 rounds of five marks, 100 of them with an
explosion, 63 deaths.

What the lines say, with the ids of veteran. 174960 is the mark, on each player
from 0.6 s after the cast to 6.6 s after it, for all of a round within some 0.1
s. Its FADED line has the player's own place. 174966 is the explosion, cold
damage, a line for each unit hit with its place, and one more for a death. The
marks and the hits of a round have one cast id, and no two rounds of a fight
have the same. Every mark given has its FADED line, in all 195 rounds. An
explosion hits each player once, the one who explodes too (140 of 142), and its
hits are 0 or 1 ms older than the end of that player's mark (55 of 56 rounds
that leave no choice).

Its reach is 19 m, by the game's own data (a radius of 1900 for each of the
three explosions below, in UESP's table of the mined abilities), and the logs
say the same: for every reach from 12 to 30 m the marked players were looked for
whose circles say best who was hit how often. At 19.0 m most rounds come out
without a fault and 5 hits of some 800 stay unexplained, at 17 m 47. The damage
is the same close by and at the edge, 11,800 at the median.

Who it was: the choice with the fewest faults. For every choice among the
marked, count the players hit more or less often than that choice says, each hit
within TOGETHER_MS of the end of the mark of the one it is from. Several choices
can be as good, of players who stood close together. Then one with more players
off the platform than another goes, those in every choice left out of the count,
and only a player in all that stay is named. That names 134 who exploded, in 96
of the 100 rounds, with 61 of the 63 deaths.

- Naming nobody is a choice too, whose faults are all the hits. Unless another
  has fewer nobody is named: hits that no mark explains are no one's fault.
- While a mark of the round has not ended nobody is named, as its player may be
  the one: a fight can end in between.
- Hits on pets and companions are left out (21 of 1,023). The engine is the one
  that knows them.
- Only the lines above are used. With the places of the players who were not hit
  the answer is no better.
- By the circles alone somebody was certain in 80 rounds, and with the times in
  90.
- "Off the platform": the log has no height. The game's model of the room
  has the ground's: over ground more than 60 cm below the platform's, which is
  under water there, 12 marks of 703 ended with an explosion, and on the
  platform's level 93 of 117, the rest nearly all at its edge. The platform is
  round, so its middle and PLATFORM_M do. The water begins 28 to 32 m from the
  middle, and between the two nobody is said to be on it or off it. One edge at
  31 m named somebody in 99 rounds, but a step decided who.

Normal and hard mode. Each has ids of its own, by the game's names for them. The
logs have three fights on normal, with four rounds of four marks, three of them
with explosions, some 5,000 a hit. The rest is the same: hits at up to 18.1 m
from the mark they are of, none at 19.1 m or more. They have none on hard mode, by
her health. The third pair of ids is hard mode's by their order alone.

The finding. A player has one for the fight if an explosion of theirs hit
somebody else. Far from everybody is the other right place for it: 18 of the
134 hit nobody. It is about play and not about a build, so it is on the row
under a key of its own (play_issues), and the app shows it in its own window
and leaves it out of what it copies for others: it says of a player that others
died of what they did. Somebody whom two explosions hit is dead of both, some
milliseconds apart: the death is counted for each, and the text says so.
"""

from __future__ import annotations

from collections.abc import Iterable
from itertools import combinations
from math import dist
from typing import NamedTuple

# On normal, on veteran and, by their order, on hard mode
MARKS = (174959, 174960, 174961)            # Rapid Deluge, on a player
EXPLOSIONS = (174964, 174966, 174969)       # Deluge Eruption

REACH_M = 19.0
TOGETHER_MS = 10        # at most, from the end of a mark to the hits of its explosion
FAULTS_MOST = 3         # a round that no choice explains better than this names nobody

# The one map the fight is on: how far it goes, and where the platform's middle
# lies, as shares of it. map_world has the same (a test asks).
MAP = "2182"
MAP_M = 263.13
MIDDLE = (0.47196, 0.58750)
PLATFORM_M = (28.0, 32.0)   # from the middle: nearer is on it, further is in the water


class Explosion(NamedTuple):
    """One player's, for certain. Units are as the caller named them."""
    t: int
    unit: object
    x: float            # shares of the map
    y: float
    hit: tuple          # the others it hit
    killed: tuple       # those of them who died in that round, of Deluge
    shared: tuple       # those of the killed whom another explosion of the round hit too


class Round(NamedTuple):
    """The marks and hits of one cast."""
    given: set          # the units marked
    ends: dict          # unit: (t, x, y) of their mark's end
    hits: dict          # unit: [(t, x, y), ...]
    deaths: dict        # unit: t


class Deluge:
    """The lines of a fight that have to do with it, and what they say."""

    def __init__(self):
        self.rounds: dict = {}      # by cast id

    def _round(self, cast) -> Round:
        found = self.rounds.get(cast)
        if found is None:
            found = self.rounds[cast] = Round(set(), {}, {}, {})
        return found

    def mark_given(self, cast, unit) -> None:
        self._round(cast).given.add(unit)

    def mark_ended(self, t: int, cast, unit, x: float, y: float) -> None:
        self._round(cast).ends.setdefault(unit, (t, x, y))

    def hit(self, t: int, cast, unit, x: float, y: float) -> None:
        self._round(cast).hits.setdefault(unit, []).append((t, x, y))

    def died(self, t: int, cast, unit) -> None:
        self._round(cast).deaths.setdefault(unit, t)

    def line(self, t: int, cast, unit, x: float, y: float, result: str = "") -> None:
        """A line of the log on *unit*: the end of a mark, or with *result* its
        beginning (GAINED) or one of an explosion."""
        if result == "GAINED":
            self.mark_given(cast, unit)
        elif not result:
            self.mark_ended(t, cast, unit, x, y)
        elif result == "DAMAGE":
            self.hit(t, cast, unit, x, y)
        elif result == "DIED":
            self.died(t, cast, unit)

    def explosions(self) -> tuple[Explosion, ...]:
        """In the order they came."""
        found = [explosion for each in self.rounds.values() for explosion in explosions(each)]
        return tuple(sorted(found, key=lambda explosion: explosion.t))


def _metres(place: Iterable) -> tuple[float, float]:
    x, y = place
    return x * MAP_M, y * MAP_M


def _together(a: int, b: int) -> bool:
    return abs(a - b) <= TOGETHER_MS


def _faults(choice, places: dict, ends: dict, hits: dict) -> int:
    """How many hits these players' explosions leave unexplained, and how
    many players in reach of one were not hit by it."""
    faults = 0
    for unit, place in places.items():
        left = [hit[0] for hit in hits.get(unit, ())]
        for one in choice:
            if dist(place, places[one]) <= REACH_M:
                its = next((t for t in left if _together(t, ends[one][0])), None)
                if its is None:
                    faults += 1
                else:
                    left.remove(its)
        faults += len(left)
    return faults


def choices(of: Round) -> list[frozenset]:
    """Who may have exploded: the sets of players that explain the hits best.
    None while a mark of the round has not ended, and none when naming nobody
    leaves no more unexplained."""
    ends, hits = of.ends, of.hits
    if of.given - ends.keys():
        return []
    places = {unit: _metres(them[-1][1:]) for unit, them in hits.items()}
    places.update((unit, _metres(end[1:])) for unit, end in ends.items())
    may = sorted(ends, key=lambda unit: ends[unit][0]) if hits else []
    found = {choice: _faults(choice, places, ends, hits)
             for many in range(1, len(may) + 1) for choice in combinations(may, many)}
    fewest = min(found.values(), default=0)
    if not found or fewest > FAULTS_MOST or fewest >= sum(map(len, hits.values())):
        return []
    best = [choice for choice, faults in found.items() if faults == fewest]
    middle, in_all = _metres(MIDDLE), frozenset.intersection(*map(frozenset, best))

    def off(choice, edge: float) -> int:
        return sum(dist(places[unit], middle) > edge for unit in choice if unit not in in_all)
    inner, outer = PLATFORM_M
    # How many are off it at the most, in the choice with the fewest
    fewest_off = min(off(choice, inner) for choice in best)
    return [frozenset(choice) for choice in best if off(choice, outer) <= fewest_off]


def explosions(of: Round) -> list[Explosion]:
    """The explosions of one cast whose player is certain."""
    best = choices(of)
    if not best:
        return []

    def hit_by(one) -> tuple:
        """Whom else *one*'s explosion hit: those in its reach who have a hit
        of that moment."""
        end, place = of.ends[one], _metres(of.ends[one][1:])
        return tuple(unit for unit, them in of.hits.items() if unit != one and any(
            _together(each[0], end[0]) and dist(_metres(each[1:]), place) <= REACH_M for each in them))
    hit = {one: hit_by(one) for one in frozenset.union(*best)}
    found = []
    for one in frozenset.intersection(*best):
        killed = tuple(unit for unit in hit[one] if unit in of.deaths)
        shared = tuple(unit for unit in killed if any(unit in hit[other] for other in hit if other != one))
        found.append(Explosion(*of.ends[one][:1], one, *of.ends[one][1:], hit[one], killed, shared))
    return found


RULE = "deluge"
TITLE = "Exploded with Deluge near others"
DETAIL = ("Tideborn Taleria marks players with Rapid Deluge. After six seconds it explodes on each of them "
          f"who is not swimming, and hits everybody within {REACH_M:.0f} m. When you have it, jump off the "
          f"platform and swim before it ends, or be more than {REACH_M:.0f} m from everybody.")
HOW = ("The log does not say whose explosion a hit is from. This is worked out from where everybody was, and "
       "nobody is named when it could be one of two.")


def _count(many: int, one: str, more: str) -> str:
    return f"{many or 'no'} {one if many == 1 else more}"


def _toll(hit: int, killed: int) -> str:
    return f"{_count(hit, 'hit', 'hits')}, {_count(killed, 'death', 'deaths')}"


def _at(explosion: Explosion, start_ms: int) -> str:
    """'3:12 (7 hits, 2 deaths, 1 of them in reach of another explosion too)'"""
    seconds = max(explosion.t - start_ms, 0) // 1000
    toll = _toll(len(explosion.hit), len(explosion.killed))
    shared, killed = len(explosion.shared), len(explosion.killed)
    if shared:
        toll += ("" if killed == 1 else ", all" if shared == killed else f", {shared} of them")
        toll += " hit by another explosion too"
    return f"{seconds // 60}:{seconds % 60:02d} ({toll})"


def findings(of: Deluge, start_ms: int) -> dict:
    """{unit: the finding on them} for the players who exploded near others
    in the fight that began at *start_ms*, made as those of build_issues,
    with *short*, its title without this fight's numbers."""
    mine: dict = {}
    for explosion in of.explosions():
        if explosion.hit:
            mine.setdefault(explosion.unit, []).append(explosion)
    found = {}
    for unit, them in mine.items():
        toll = _toll(sum(len(each.hit) for each in them), sum(len(each.killed) for each in them))
        times = {1: "", 2: " twice"}.get(len(them), f" {len(them)} times")
        found[unit] = {
            "rule": RULE, "title": f"{TITLE}{times}: {toll}", "short": TITLE,
            "detail": f"{DETAIL} In this fight: {', '.join(_at(each, start_ms) for each in them)}. {HOW}",
            "set": "", "skill": ""}
    return found
