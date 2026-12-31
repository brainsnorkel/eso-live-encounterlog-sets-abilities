"""
Which boss rooms have a picture made from the game's 3D models (issue #562),
and where on its map each lies.

data/maps/rooms.json is written by scripts/extract_boss_rooms.py on the
maintainer's machine, with two pictures a room beside it in data/maps/rooms:
the room seen from above and in the isometric view's tilt. A row is

    "sunspire-lokkestiiz": {"maps": {"1649": [x0, x1, y0, y1]},
                            "tilted": [pad, high]}

*maps*: the room's square on each map the game shows for it, in shares of the
map, the unit of the log's places. *tilted*: where the square's diamond lies
on the tilted picture, both in shares of the picture's width: what is above
the diamond, for the walls and columns that stand behind the floor, and how
high the whole picture is. The diamond itself is as wide as the picture and
half as high.

A fight has the pictures of the rooms its players stood in, as a rule one. The
Chimera's group splits over up to four at a time, and both Yokedas are fought
at once in two courts. LEAST of the living players' places, one a second, have
to lie in them: a pull that ran through half the trial keeps the grey map,
because the pictures end where the rooms do. All 911 pulls of the maintainer's
logs that lasted and whose map has a room have it this way. The fitted view,
which one runner widens, gave a room to 114 fewer when 875 had one.

A room with floors one above another that the game shows on one map has a row
for each, and all but the last say how the group gets to the next one:

    "next": ["rockgrove-xalvakka-2", {"2005": [x0, x1, y0, y1]}]

the next floor's row, and the square of the stairs on the way to it. The log
gives no height, but the way there is a place: Xalvakka's group leaves her
first floor by one tower and her second by another. The next floor is drawn
from the moment half of the living players are at those stairs (HALF), and no
floor comes back. In the ten pulls of the maintainer's logs that is 7 to 10 s
after each of her two Escapes, and at no other time.

A way that one fight goes from room to room, 1.3 km long in Xoryn's hard mode,
is drawn as many squares, each overlapping the next, and so is the one place
too wide for a single sharp picture, Opulent Ordeal. Their rows share a word:

    "path": "xoryn"

A fight in two of them has them all (rooms_of), so the way ahead is there from
the start and a passage the group ran through in three seconds is no gap. One
that stays in a single square has that one: a pull in Xoryn's chamber alone
that the group loses, say. At a kill it walks out into the court behind, the
next square, and from A_ROOM of the places there on the fight has the whole
way.

No Qt here, so self_check can read the table.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import ability_icons

LEAST = 0.9     # of the living players' places that must lie in the rooms
A_ROOM = 0.01   # of the places a room has to hold to be one the fight used
HALF = 0.5      # of the living players at the stairs: the group is on the next floor
SEEN_MS = 8000  # a player the log has not placed for this long is not counted
FEWEST = 3      # players to count at a moment, or it says nothing


class Room(NamedTuple):
    key: str
    box: tuple          # (x0, x1, y0, y1) on the map asked about
    pad: float
    high: float
    next: str = ""          # the row of the floor the group goes on to
    way: tuple = ()         # the stairs to it, as box
    path: str = ""          # shared by the squares of one long way

    def picture(self, tilted: bool) -> Path:
        return rooms_dir() / f"{self.key}-{'tilted' if tilted else 'flat'}.webp"


def rooms_file() -> Path:
    return ability_icons.bundle_root() / "data" / "maps" / "rooms.json"


def rooms_dir() -> Path:
    return ability_icons.bundle_root() / "data" / "maps" / "rooms"


def rooms_of(map_id, places: list) -> list:
    """The rooms on this map a fight was fought in, by where its living
    players were, *places* as (x, y): the one with the most of them first, and
    of a room with floors the first floor. Then the rest of a path of which it
    used two. None when they hold too few."""
    rows = _table().get(str(map_id), ())
    above = {room.next for room in rows}
    rows = [room for room in rows if room.key not in above]
    left, used = list(places), []
    while left and rows:
        most = max(rows, key=lambda room: sum(_holds(room.box, place) for place in left))
        rest = [place for place in left if not _holds(most.box, place)]
        if len(left) - len(rest) < max(1, A_ROOM * len(places)):
            break
        used.append(most)
        rows.remove(most)
        left = rest
    paths = [room.path for room in used if room.path]
    ways = [room for room in rows if paths.count(room.path) > 1]
    used += ways
    left = [place for place in left if not any(_holds(room.box, place) for room in ways)]
    return used if len(places) - len(left) >= LEAST * len(places) else []


def has_rooms(map_id) -> bool:
    return str(map_id) in _table()


def floors_of(room: Room, map_id) -> list:
    """The floors of a room, the first one first: itself alone for most."""
    rows = {row.key: row for row in _table().get(str(map_id), ())}
    out = [room]
    while out[-1].next in rows and rows[out[-1].next] not in out:
        out.append(rows[out[-1].next])
    return out


def floor_times(floors: list, seconds: list, places: list) -> list:
    """When the group comes to each floor but the first: a time for each floor
    it came to. *places*: for each of these *seconds* (in ms, rising) where the
    living players are, as (x, y)."""
    times, at = [], 0
    for second, players in zip(seconds, places):
        if at + 1 >= len(floors):
            break
        there = sum(_holds(floors[at].way, place) for place in players)
        if len(players) >= FEWEST and there >= HALF * len(players):
            times.append(second)
            at += 1
    return times


def _holds(box, place) -> bool:
    x0, x1, y0, y1 = box
    return x0 <= place[0] <= x1 and y0 <= place[1] <= y1


def keys() -> list:
    """Every room of the table, each once."""
    return sorted({room.key for rooms in _table().values() for room in rooms})


@lru_cache(maxsize=1)
def _table() -> dict:
    """{map id: (Room, ...)}; empty without the file or with one that does
    not read, and without a row that is not as the module says."""
    try:
        with open(rooms_file(), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    table: dict = {}
    for key, row in (data.items() if isinstance(data, dict) else ()):
        try:
            pad, high = (float(value) for value in row["tilted"])
            boxes = _boxes(row["maps"])
            after, ways = row.get("next") or ("", {})
            ways = _boxes(ways)
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        for map_id, box in boxes.items():
            if pad >= 0 and high >= 0.5 + pad:
                way = ways.get(map_id, ())
                table.setdefault(map_id, []).append(
                    Room(key, box, pad, high, str(after) if way else "", way, str(row.get("path", ""))))
    return {map_id: tuple(rooms) for map_id, rooms in table.items()}


def _boxes(by_map: dict) -> dict:
    """{map id: (x0, x1, y0, y1)} of the boxes that are one; ValueError when
    a number is none."""
    boxes = {str(map_id): tuple(float(value) for value in box) for map_id, box in by_map.items()}
    return {map_id: box for map_id, box in boxes.items()
            if len(box) == 4 and box[0] < box[1] and box[2] < box[3]}
