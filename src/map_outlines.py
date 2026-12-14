"""
The walls of the game's maps as lines, for drawing a fight on the ground it
was fought on (issue #416; the study is #386).

walls(texture) gives the lines of one map by the texture path its
MAP_CHANGED line names (fight_locator.MapFrame.texture). The points are
shares of the map, 0 to 1 from its left and top edge, the unit the log's
places are in, so a line and a player's place need no conversion between
them. A map the table does not have, a map without walls and a missing
file all give no lines, and what is drawn is then the fight alone.

The table, data/maps/outlines.json, is made from the game's own map art by
scripts/extract_map_outlines.py: every map in the client, about 2,480. It
holds the walls only, no art. It is one JSON file with a line for each map,

    "systres/dsr_boss1_map":[[812,640,3,-2,...],...],

where each list is a wall: whole numbers from 0 to GRID across the map, its
first point and then the step to each next one. A patch so shows in a diff
as the maps it changed, and the app reads its one line, in about 4 ms, without
parsing the other five megabytes.

This module does not import Qt, so self_check can read the table with it.
"""

import json
from functools import lru_cache
from pathlib import Path

import ability_icons

GRID = 2047     # the table's number for the right and the bottom edge of a map


def outlines_file() -> Path:
    return ability_icons.bundle_root() / "data" / "maps" / "outlines.json"


def map_key(texture: str) -> str:
    """The table's key for a texture path, which the log writes in mixed case."""
    return (texture or "").strip().lower()


def points(wall) -> tuple:
    """One wall of the table as ((x, y), ...) in shares of the map."""
    x = y = 0
    places = []
    for dx, dy in zip(wall[::2], wall[1::2]):
        x, y = x + dx, y + dy
        places.append((x / GRID, y / GRID))
    return tuple(places)


def walls(texture: str) -> tuple:
    """The walls of the map with this texture path, each a tuple of two or
    more (x, y) in shares of the map; a closed wall ends where it began. ()
    when there are none to draw. A file that cannot be read gives () too, but
    is asked again the next time: another program may have held it."""
    key = map_key(texture)
    try:
        return _walls(key) if key else ()
    except (OSError, ValueError, TypeError):
        return ()


@lru_cache(maxsize=32)
def _walls(key: str) -> tuple:
    name = json.dumps(key).encode() + b":"
    with open(outlines_file(), "rb") as handle:
        for line in handle:
            if line.startswith(name + b"["):
                table = json.loads(line[len(name):].rstrip().rstrip(b","))
                return tuple(points(wall) for wall in table)
    return ()
