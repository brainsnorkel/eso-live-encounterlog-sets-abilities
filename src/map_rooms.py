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

A fight has the room's picture when its fitted view lies on the room (LEAST of
it). A pull that ran through half the trial does not, and keeps the grey map:
the pictures end where the room does.

No Qt here, so self_check can read the table.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import ability_icons

LEAST = 0.9     # of the fight's fitted box that must lie in the room's square


class Room(NamedTuple):
    key: str
    box: tuple          # (x0, x1, y0, y1) on the map asked about
    pad: float
    high: float

    def picture(self, tilted: bool) -> Path:
        return rooms_dir() / f"{self.key}-{'tilted' if tilted else 'flat'}.webp"


def rooms_file() -> Path:
    return ability_icons.bundle_root() / "data" / "maps" / "rooms.json"


def rooms_dir() -> Path:
    return ability_icons.bundle_root() / "data" / "maps" / "rooms"


def room_of(map_id, fitted) -> Room | None:
    """The room a fight with this *fitted* box (x0, x1, y0, y1) on this map
    was fought in, the one that holds most of the box; None for no room."""
    if fitted is None:
        return None
    best = max(((_held(fitted, room.box), room) for room in _table().get(str(map_id), ())),
               key=lambda pair: pair[0], default=(0.0, None))
    return best[1] if best[0] >= LEAST else None


def _held(inner, outer) -> float:
    """The share of the box *inner* that lies in *outer*."""
    share = 1.0
    for low, high, start, end in ((*inner[:2], *outer[:2]), (*inner[2:], *outer[2:])):
        if high <= low:
            share *= 1.0 if start <= low <= end else 0.0
        else:
            share *= max(0.0, min(high, end) - max(low, start)) / (high - low)
    return share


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
            boxes = {str(map_id): tuple(float(value) for value in box)
                     for map_id, box in row["maps"].items()}
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        for map_id, box in boxes.items():
            if len(box) == 4 and box[0] < box[1] and box[2] < box[3] and pad >= 0 and high >= 0.5 + pad:
                table.setdefault(map_id, []).append(Room(key, box, pad, high))
    return {map_id: tuple(rooms) for map_id, rooms in table.items()}
