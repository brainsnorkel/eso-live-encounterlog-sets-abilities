"""
The walls of the game's maps as lines (issue #416; the study is #386) and the
ground between them in flat grey (#438), for drawing a fight on the ground it
was fought on.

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

shade_file(texture) names the grey picture of a map, made by the same script
(scripts/map_tracer/shade.py): a file of 6 KB for each map where groups fight.
Those are the trials, arenas, the Infinite Archive, the Night Market and the
group dungeons, 346 maps and 2 MB. All 2,480 would be 12 MB, nearly all of it
overland maps and delves, where the maintainer's logs hold ten boss fights of
3,143. Its greys run from 0 to 255, with bare paper at SHADE_PAPER.

This module does not import Qt, so self_check can read the table with it.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

import ability_icons

GRID = 2047             # the table's number for the right and the bottom edge of a map
SHADE_PAPER = 180       # the grey of bare paper in a map's picture
_KEY = re.compile(r"[a-z0-9_]+/[a-z0-9_ .'-]+")     # what a log can name a file by: one folder, one map


def outlines_file() -> Path:
    return ability_icons.bundle_root() / "data" / "maps" / "outlines.json"


def shades_dir() -> Path:
    return ability_icons.bundle_root() / "data" / "maps" / "shades"


def shade_file(texture: str) -> Path | None:
    """The grey picture of the map with this texture path, None when it has
    none."""
    key = map_key(texture)
    path = shades_dir() / f"{key}.webp" if _KEY.fullmatch(key) else None
    return path if path is not None and path.is_file() else None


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
