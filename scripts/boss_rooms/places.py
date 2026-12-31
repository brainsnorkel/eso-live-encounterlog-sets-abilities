"""
Where players stood in the boss fights of the maintainer's logs.

The rooms are found with them: the floor is what can be reached from these
places on foot, and a model that many of them lie inside is one players walk
through (ground.py). What is kept is a place, its moment, the map and the
fight's number. No name, handle or unit id is, but for the bosses'. The file
stays on the maintainer's machine all the same (build/boss-rooms/).

A fight here is all between BEGIN_COMBAT and END_COMBAT, where the time from
the first hit on a boss to the last, and the places in it, are enough
(SHORTEST_MS, FEWEST). It is filed under the boss that was fought the longest.

A room has the places from that first hit to that last one: before and after
them the group is on its way, in other rooms as a rule. But the way is drawn as
well where one fight goes through several rooms, and at both ends of Xoryn's no
boss is hit (#653). So the whole combat's places are kept, with the times of the
two hits, and a room can ask for all of them (Room.whole). In 44 logs of Lucent
Citadel that is 2% more places, 2,276,130 of the same 361 fights.
"""

import collections
from pathlib import Path
from typing import NamedTuple

import numpy as np

import map_world

ONE_IN = 4              # of the log's hits is read: 6,000 places a fight are plenty
SHORTEST_MS = 15_000    # fights with less than this at the boss, or fewer places there, are left out
FEWEST = 50


class Pull(NamedTuple):
    """One fight on one map: *places* as rows of (x, z, ms) in the zone's
    world, centimetres, of the whole combat. *first* and *last*: when the boss
    was hit first and last, in ms. A places file from before #653 has neither,
    and its places are cut to them already."""
    log: str
    number: int
    map_id: int
    places: np.ndarray
    first: float = -np.inf
    last: float = np.inf

    def at_the_boss(self) -> np.ndarray:
        """The places from the first hit on a boss to the last."""
        when = self.places[:, 2]
        return self.places[(when >= self.first) & (when <= self.last)]


class Reader:
    """The fights of one log."""

    def __init__(self):
        self.zone = self.map_id = None
        self.players, self.bosses = set(), {}
        self.number = self.events = 0
        self.fights = []        # (zone, boss, number, {map: [(share across, share down, ms)]}, first, last)
        self._start(False)

    def _start(self, on: bool) -> None:
        self.on, self.places, self.hits = on, [], {}

    def read(self, line: bytes) -> None:
        cells = line.split(b",", 2)
        kind = cells[1].strip() if len(cells) > 1 else b""
        if kind == b"COMBAT_EVENT":
            self.events += 1
            if self.on and self.events % ONE_IN == 0:
                self._hit(line.split(b","))
        elif kind == b"UNIT_ADDED":
            self._unit(line)
        elif kind == b"BEGIN_COMBAT":
            self._start(True)
            self.number += 1
        elif kind == b"END_COMBAT":
            self.finish()
        elif kind == b"ZONE_CHANGED":
            self.zone = int(cells[2].split(b",")[0])
        elif kind == b"MAP_CHANGED":
            self.map_id = int(cells[2].split(b",")[0])

    def _unit(self, line: bytes) -> None:
        cells = line.split(b",")
        unit = cells[2]
        self.players.discard(unit)
        self.bosses.pop(unit, None)
        if cells[3] == b"PLAYER":
            self.players.add(unit)
        elif cells[7] == b"T" and b'"' in line:
            self.bosses[unit] = line.split(b'"')[1].decode("utf-8", "replace")

    def _hit(self, cells: list) -> None:
        """A hit's two units, each with its place: the source's state begins
        at cell 9, and the target's at 19, or is a * when it is the source."""
        if len(cells) < 19:
            return
        at, source = int(cells[0]), cells[9]
        target = cells[19] if len(cells) > 27 else b"*"
        boss = self.bosses.get(source) or self.bosses.get(cells[19] if len(cells) > 19 else b"*")
        if boss:
            self.hits[boss] = self.hits.get(boss, (at,))[0], at
        for unit, first in ((source, 16), (target, 26)):
            if unit in self.players:
                try:
                    self.places.append((at, self.map_id, float(cells[first]), float(cells[first + 1])))
                except ValueError:
                    pass

    def finish(self) -> None:
        """The fight is over."""
        if self.hits:
            first, last = min(a for a, _b in self.hits.values()), max(b for _a, b in self.hits.values())
            at_the_boss = sum(first <= place[0] <= last for place in self.places)
            if last - first > SHORTEST_MS and at_the_boss > FEWEST:
                by_map = collections.defaultdict(list)
                for at, map_id, across, down in self.places:
                    by_map[map_id].append((across, down, at))
                boss = max(self.hits, key=lambda name: round((self.hits[name][1] - self.hits[name][0]) / 1000))
                self.fights.append((self.zone, boss, self.number, dict(by_map), first, last))
        self._start(False)


def in_world(zone: int, map_id: int, shares: np.ndarray) -> np.ndarray | None:
    """(x, z, ms) of rows of (share across, share down, ms), None for a map
    the client's tables do not place. The way there is the same all over a
    map, so two of its points give it."""
    ends = [map_world.world(zone, map_id, share, share) for share in (0.45, 0.55)]
    if None in ends:
        return None
    (x0, z0), (x1, z1) = ends
    return np.column_stack([x0 + (x1 - x0) * (shares[:, 0] - 0.45) / 0.1,
                            z0 + (z1 - z0) * (shares[:, 1] - 0.45) / 0.1, shares[:, 2]])


def read(path: Path) -> list:
    """[(zone, boss, Pull)] of one log."""
    reader = Reader()
    with open(path, "rb", 1 << 20) as handle:
        for line in handle:
            reader.read(line)
    reader.finish()
    found = []
    for zone, boss, number, by_map, first, last in reader.fights:
        for map_id, rows in by_map.items():
            places = in_world(zone, map_id, np.array(rows))
            if places is not None:
                found.append((zone, boss, Pull(path.name, number, map_id, places, first, last)))
    return found


def of_room(pulls: dict, room, floor: int = 0, ways=()) -> tuple[np.ndarray, dict]:
    """The places in a room as rows of (x, z, the fight's number), and how
    many lie on each map: those at the boss, or of the whole combat where the
    room asks for it (Room.whole). *pulls* is {(zone, boss): [Pull]}. Of a room
    with floors: those of the *floor*, 0 the first, the *ways* being the
    stairs from each to the next."""
    x, _y, z = room.middle
    fights, rows, maps = {}, [np.zeros((0, 3))], collections.Counter()
    for boss in room.bosses:
        for pull in pulls.get((room.zone, boss), ()):
            if room.maps and pull.map_id not in room.maps:
                continue
            places = pull.places if room.whole else pull.at_the_boss()
            if ways and len(places):
                times = [-np.inf, *_climbs(places, ways), np.inf]
                places = places[(places[:, 2] >= times[floor]) & (places[:, 2] < times[floor + 1])]
            here = places[(abs(places[:, 0] - x) < room.half - 150) & (abs(places[:, 1] - z) < room.half - 150)]
            if len(here) < 20:
                continue
            number = fights.setdefault((pull.log, pull.number), len(fights))
            maps[pull.map_id] += len(here)
            rows.append(np.column_stack([here[:, :2], np.full(len(here), number)]))
    return np.concatenate(rows), dict(maps)


def _climbs(places: np.ndarray, ways) -> list:
    """When the group is at each of the stairs in turn: the first 2 s in which
    half the places lie within 13 m of them."""
    places = places[np.argsort(places[:, 2], kind="stable")]
    times, at, end = [], places[0, 2], places[-1, 2] + 1
    for x, z in ways:
        for start in np.arange(at, end, 2000):
            now = places[(places[:, 2] >= start) & (places[:, 2] < start + 2000)]
            if len(now) >= 6 and (np.hypot(now[:, 0] - x, now[:, 1] - z) < 1300).mean() >= 0.5:
                times.append(start)
                at = start + 1
                break
        else:
            times.append(end)
            at = end
    return times
