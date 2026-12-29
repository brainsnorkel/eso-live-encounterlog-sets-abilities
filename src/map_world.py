"""Where a place in the game's world lies on a map of the log.

An addon keeps a marker as a zone's id and the game's raw world position in
centimetres: x grows east, z grows south and y is the height
(addon_markers.Marker). The encounter log gives a place as a share of the
map its MAP_CHANGED line names, 0 to 1 from the map's left and top edge,
and no height. This module turns the first into the second.

Design: a world position on the log's map. The game's client has the two
tables the sum needs, and scripts/extract_map_world.py copies them into
data/client/map_world.json after a patch (it says where they are and how
they are read), with a third, of the rooms the game moves, which is
further down. The two are in one unit, in which the map of Tamriel is
2,500,000 wide:

- a zone has two scales, the units in one centimetre east and in one
  centimetre south, and an origin, where its world's (0, 0) lies;
- a map has a width, a height and the place of its left top corner.

So, for a marker at x and z in a zone, on a map:

    share across = (zone origin east  + x * zone scale east  - map left) / map width
    share down   = (zone origin south + z * zone scale south - map top)  / map height

and a map is ``width / scale / 100`` metres across. Nothing is turned or
mirrored: east in the world is right on the map and south is down. The two
ways are kept apart, because 33 of the 1,103 zones have unlike scales and
12 of the 2,648 maps are not square.

The map is asked for by the id on the MAP_CHANGED line, never by its
texture: 130 textures belong to several maps, and in 55 of them the maps
differ in size or place. The zone is the marker's own. The tables do not
say which zone a map is of, so the caller asks only about markers of the
zone the fight is in.

What was measured, on the client of 12.1.7 and the maintainer's logs and
saved markers (2026-12-28), with this module:

- Places with a known answer. The middle of three boss rooms that Crutch
  Alerts has as a world position, against the middle of where that boss
  stood in a log: 0.11, 0.36 and 0.73 m apart, on maps 1,077, 263 and
  709 m across. Maw of Lorkhaj's six cleansing pads, against the six units
  the log has there: 0.04 to 0.22 m, on a map 523 m across.
- A change of map. A player the log places within 1.5 s before a change of
  map and again within 1.5 s after it should be at one place in the world
  by both maps. Over 23 kinds of change in four trials, with 6 to 131 such
  players each, the middle gap is 3 to 6 cm in 12 kinds, 0.2 to 1.0 m in 7
  and 2.6 to 5.9 m in 4, where a door carries the player: three of those
  four give 3 cm to 1.0 m the other way round.
- A whole zone's markers. Of the markers the maintainer saved with Elms
  Markers, those within 1.5 m of where a player stood in a log of the
  zone: 141 of 152 in Kyne's Aegis, 121 of 130 in Lucent Citadel, 50 of 54
  in Sanity's Edge, 13 of 13 in Maw of Lorkhaj and 36 of 55 in Dreadsail
  Reef, with all 8 ends of the lines saved there with Breadcrumbs. Of the
  places in M0R Markers' own layouts, read with addon_markers.decode_m0r:
  81 of 84 in Kyne's Aegis and 65 of 68 in Lucent Citadel (44 to 69 and 28
  to 52 when moved 10 m). This is a coarse test, which shows only that
  nothing is turned, mirrored or tens of metres off: moved 3 m in any of
  eight directions the first three counts of saved markers are still 130
  to 138, 111 to 117 and 45 to 51, and in Dreadsail Reef 125 of the 625
  moves of up to 12 m each way count more than no move. Counting the
  players' places within 1 m of a saved marker instead, no move is the
  best of the 625 in Kyne's Aegis alone (16th to 236th in the other four).

A log's place has four decimals, which is 3 to 12 cm on maps 263 to
1,180 m across: a marker cannot be placed closer than that.

Floors. Where maps of one zone lie over the same ground at different
heights, the table gives each the heights its ground lies between, and
on_map leaves out a marker that is not between them. Two rooms have them:
Lord Falgravn's three floors in Kyne's Aegis, and the Reef Guardian's room
and the cave under it in Dreadsail Reef. The generating script says on
what evidence, and which other places it knows of and has none for. A map
without them takes a marker of any height.

Rooms the game moves. The client has a third table: 447 records, each a
zone, a box in the zone's world, two heights, an offset, a scale and, in
196 of them, a map. The file has the 421 that are of a zone: 192 name a
map, in 81 zones, and 229 name none, in 40. A room in such a box is kept
apart from its zone's ground. An addon is given the place in the box, the
raw one, and keeps that. The log, and the zone's other maps, have it at

    offset + the box's lower corner + (raw - the box's lower corner) * scale

east and south each with its own offset and scale (77 of the 421 have
scales more than a hundredth apart). The map a room names is in the raw
frame: on it the sums at the top hold as they are. That is so where the
room's box lies on that map, as it does for 191 of the 192. The other
room names a map of the ground it is drawn on, and is read as a room that
names no map (further down). So place() gives, for a marker and a map:

- in a room, on the map that room names: the sums at the top;
- in a room that names another map: no place, for the room is not on that
  map;
- in a room that names no map: the marker moved as above, and then the
  sums, on whatever map is asked about;
- in no room: the sums, as before;
- and on a map that a room names, a marker that is not in that room is
  first brought into the room's frame, by the room's move the other way
  round. That goes for a marker in a room with no map as well, after its
  own move.

A marker is in a room when the box holds its x and z, edges included, and
its height is one of the room's.

What that rests on (2026-12-28, the client of 12.1.7 and 444 logs, with
391,319,143 places, of the units each log had introduced, on 322 maps of 96
zones):

- The move. A unit the log places within 1.5 s before a change of map and
  within 1.5 s after it should be at one place. By the two tables alone
  and then with the room's move, the median gap is: in Kyne's Aegis, from
  the main map to the top floor of Lord Falgravn's room, 711.5 m and
  0.37 m (443 units); in Falkreath Hold 110 m and 0.58 m into its room (28
  units) and 110 m and 0.06 m out of it (21); on Tempest Island 278 to
  517 m and 0.04 to 5.1 m (16 units over six kinds of change); in zone
  1261, from map 1887 to map 1940, 4,000 m and 0.11 m (1 unit), and 1.0 m
  with the move the other way (4).
- The corner. Turning the scale about the box's higher corner, its middle
  or the zone's (0, 0) instead gives 15.8, 7.7 and 19.7 m in Kyne's Aegis
  and 58 to 1,828 m on Tempest Island. In The Cauldron the logs' 549,113
  places on the map are all inside the ten rooms' moved boxes with the
  lower corner, 418,890, 536,296 and 72,389 of them with the other three,
  410,572 with the offset and no scale, and none with no move or with the
  move the other way round.
- A spot in both frames. Code's Combat Alerts notes one spot of Lord
  Falgravn's room as the raw position and as the game's own. The room is
  three records with one box, one for each floor's map, whose offsets are
  40 cm apart. The move of the first gives the game's position to the
  centimetre and the other two do not, though the spot is on the middle
  floor, the second record's: the game moves a place by the first on
  every floor. Here a place in a room is not moved on the room's own map,
  which is to move it by that map's record (see the floors' corners,
  further down).
- A room's own map. The log's places lie on a grid of whole units. On the
  eight own maps the logs have enough places on (596 to 598, 1322, 1806 to
  1808 and 2200) the grid has floor(the map's width * the room's scale)
  steps each way, 510 by 511 for a map 460 wide, and not the table's
  width: the unit is the moved frame's and the place is the raw one, in
  that unit. With the table's rows as they are, the units above land the
  0.06 to 0.58 m given there. Map 1773 has no change of map in the logs
  and maps 1773 and 1940 are too wide for the grid to show.
  scripts/check_map_world.py tests seven of the eight after a patch, and
  one side of the eighth, map 2200, whose other side has 99 different
  values of the 100 the check asks for.
- A map the room's box lies on. By the two tables, the part of the
  smaller of a room's box and the square of the map it names that lies on
  the other is 0.80 or more for 191 of the 192 rooms, 0.99 or more for
  167 of them, and nothing for one. Room 367 of Crimson Cove (zone 138)
  names map 2700, which has the picture and the row of the dungeon's map
  990: the box lies wholly off both, and the box moved lies wholly on
  both. So that map is in the moved frame, as the zone's ground is.
  HarvestMap, an addon the maintainer has, saves the raw position of
  each thing it finds with the picture of the map it was found on. It
  has 15 under that picture, none of them in the room: all 15 are on map
  2700 by the two tables as they are and none when brought into the
  room's frame. A map is therefore a room's own when a half or more of
  the smaller of the two lies on the other (OWN), and room 367 is moved
  onto both maps as a room with no map is. No log here has zone 138.
- Rooms with no map. Nine zones of the logs have such rooms and one has
  places in them, The Cauldron: ten rooms, 1.17 to 1.46 times as large on
  the map and 1,355 to 1,758 m from their boxes. Of its 549,238 places in
  three logs, 549,113 are on the map and every one of those is inside a
  moved box, which they fill to its edges. By the two tables alone the
  boxes lie 1.27 to 2.31 map widths across, off the map. The grid in a
  moved box is of the map's whole units, so the game rounds after the
  move, and the grid says nothing of the scale. None of the 1,711 places
  in the marker files looked at is in a room with no map.
- Raw positions with a known answer. HarvestMap's saved file has 15,385
  positions in 209 zones, and 3,226 of the older ones also have the place
  LibGPS gave on the map of Tamriel. 24 are in a room with no map, in ten
  rooms of four zones. Ten of them are The Cauldron's, saved under its
  map's picture: none is on that map by the two tables alone and all ten
  are by place(). Five have a place on the map of Tamriel, in rooms 1,
  12, 87, 88 and 96 of zones 584, 643 and 1161: place() puts them 0.3 to
  1.4 m from it and the two tables alone 1,138 to 2,184 m. Three of
  those rooms have a scale other than 1, and turning it about another
  corner gives 218 to 2,542 m.
- A room on a map that is not its own. 105 of those 1,711 places are in a
  room that has a map, all in Lord Falgravn's: 68 saved with Elms Markers,
  9 in Crutch Alerts' files (the eight it marks there and one of its
  seasonal presents, which the app leaves out) and 28 of M0R Markers'
  layouts. The two tables alone had them off the main map's left edge, so
  they were not drawn there before either. Moved, they would lie on ground
  that is in use for itself: the log has 395,942 of the main map's
  26,243,916 places there, 18,361 of them within 3 s of a change to or from
  a floor, 133,284 more than 30 s from any, and 68,427 not a player's.
- Ground on a room's own map. The log goes on naming a floor's map for a
  player outside the room. Of the 8,074 places it gives a player outside
  the room's box on the top floor's map, 5,612 are on the main map when
  brought back by the room's move, 4,512 of them within 1.5 m of where a
  player stood there. Read as they are, 804 are on the main map and none
  is that near a player's place. So a place outside the room is in the
  moved frame on that map too, which is the last line of the list.
- The ground a room is drawn on. On a floor's map the ground of the main
  map that Lord Falgravn's room is drawn on (the 395,942 places above)
  has the place the room's own position has: two positions, one place. A
  marker saved on that ground, where the square of the top floor's map
  holds it, is drawn on that map, whose floor takes every height from
  181 m. That is where the log has a player who stands there while the
  floor's map is named (the line above). None of the 1,711 places is
  such a marker: the nearest is 6.9 m off that square.

Nothing that was drawn moved. For those 1,711 places on every map of their
zone that the logs have, 7,746 pairs, on_map() gives what it gave before
the rooms were read, 1,794 places. place() differs in 567 pairs, all in
Kyne's Aegis, and on_map() gives none of them a place before or after: the
105 places in the room have none on the main map now, and the other 154
are moved 6.2 to 8.5 map widths on each of the three floors' maps. Two of
those, at a height of 250 m, now lie on the square of the bottom floor's
map, whose floor ends at 111 m.

What stays open:

- The floors' corners. The places' grid gives the three floors' corners in
  the moved frame to the unit, and they are not where the move puts the
  table's: the rows as they are put a place 0.33, 0.28 and 0.34 m off at
  the middle of the three maps. Units that change floor land a median 0.33
  to 0.65 m apart (six kinds of change, 15 to 804 units), and 0.01 to
  0.25 m with the corners read from the grid. Those are one room's
  figures with no rule for the next room, and are not applied.
- Heights. 71 of the 421 rooms have a height on one side or on both. They
  are read as a floor's are, from the lower up to the higher, with 0 for
  no end: two pairs of rooms with one box and one move name the maps of
  two floors, and their heights meet (0 to 2,180 and 2,180 to 3,265; 0 to
  13,200 and 13,200 to 18,000). Four rooms lie between heights 13 to
  214 cm apart. HarvestMap's positions test it in one place, zone 849,
  where the boxes of three and of four rooms at different heights hold
  one position: the position at 65.5 m was saved under the map of the
  room from 57 to 80.9 m, and the one at 24.3 m under the map of the
  room that ends at 30.5 m. The logs have places in one room with a
  height, Falkreath Hold's, which ends at 222 m, and a log gives no height
  to test it by. No marker looked at is in such a room.
- Maps that lie on the box of a room with no map. By the two tables, 47
  maps that no room names hold a half or more of such a room's box and
  less than half of the box moved: 163 pairs, of 81 rooms in 16 zones.
  Maps 1912 and 1913 are little more than the box of rooms 122 and 123
  of zone 1208 (0.95 and 0.97 of the box is on the map, and is 0.97 and
  all of it), and The Cauldron's nine older maps (1960 to 1968) each
  hold the box of one or more of its ten rooms. A marker in such a room
  is moved on these maps as on any other and so is off them, where the
  two tables alone had it on them: HarvestMap's six positions of 2021
  under three of The Cauldron's older maps were on those maps and are
  not now. Whether the game has such a map in the raw frame today is not
  known. The map table names no room for any of them, and no log of the
  444 has one of them in the zone of such a room (seven are maps of theirs
  in other zones); they have The Cauldron on map 2042 alone.
- Boxes that share ground: 101 pairs of rooms of one zone, in 27 zones. A
  marker in several is in the smallest box, and among rooms of one size in
  the one that names the map asked about. Ten groups of rooms have one
  box: seven are told apart by the maps they name, as Lord Falgravn's
  three, two by their heights, and one is the same row twice, with no
  map. In 21 of the 24 pairs of a room with no map and a room with one,
  the first is drawn wholly inside the second, a room within a room. Not
  tested on a log.
- A marker's size. A room with no map is drawn larger or smaller than it
  is. Its markers are put in the right place at the size the map's own
  scale gives them: metres_across() is the map's.

What it cannot do. A zone, a map or a room newer than the table has no
row. A zone or a map gives None until the script is run again, and a new
room's markers are placed as its zone's ground.

The file is the app's own, read once and kept. A file that is missing gives
None for every place and is asked for again the next time; one that is not
what the script writes gives None from then on, and a row that is not four
numbers is a zone or a map the app does not know. A room's row that is not
its twelve numbers is left out alone, and a file with no rooms moves none.
This module does not import Qt, so self_check can read the table with it.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import ability_icons

MAX_FILE = 4 * 1024 * 1024  # the longest file read: the table has 0.16 MB
OWN = 0.5   # of the smaller of a room's box and the map it names, on the other, for the map to be the room's own


class Room(NamedTuple):
    """A room the game moves: the record's id, the id of the map that is
    the room's own (None for none, and for a room whose box does not lie
    on the map its record names), its box in the zone's raw world (lower
    x, higher x, lower z, higher z), the heights it lies between (None for
    no end), how far it is moved east and south, the scales east and
    south, and the box's area."""

    key: int
    chart: int | None
    box: tuple
    band: tuple
    offset: tuple
    scale: tuple
    area: float


class Table(NamedTuple):
    """The file's tables by id: a zone's (scale east, scale south, origin
    east, origin south), a map's (width, height, left, top), a map's
    floor, (from, up to) in centimetres of height with None for no end, a
    zone's rooms, the smallest box first, and by (zone id, map id) the
    room whose own map it is (the first by id where several name it)."""

    zones: dict
    maps: dict
    floors: dict
    rooms: dict
    own: dict


NOTHING = Table({}, {}, {}, {}, {})


def world_file() -> Path:
    return ability_icons.bundle_root() / "data" / "client" / "map_world.json"


def place(zone_id, map_id, x: float, y: float, z: float) -> tuple[float, float] | None:
    """Where the world position (x, y, z) of a zone lies on a map, as
    shares of the map across and down. It may lie outside 0 to 1, off the
    map's edge. None when the zone or the map is not known or a number is
    not finite, and for a position inside a room that has a map of its own
    when another map is asked about. The height plays no part but to tell
    which room the position is in (see on_map for floors)."""
    rows = _rows(zone_id, map_id)
    if rows is None or not _finite(x, y, z):
        return None
    table, zone, chart = _table(), _id(zone_id), _id(map_id)
    room = _room_of(table.rooms.get(zone, ()), chart, x, y, z)
    if room is None or room.chart != chart:
        if room is not None:
            if room.chart is not None:
                return None
            x, z = _moved(room, x, z)
        own = table.own.get((zone, chart))
        if own is not None:     # the map's row is in its room's raw frame
            x, z = _raw(own, x, z)
    (east, south, origin_x, origin_y), (width, height, left, top) = rows
    spot = (origin_x + x * east - left) / width, (origin_y + z * south - top) / height
    return spot if _finite(*spot) else None


def on_map(zone_id, map_id, x: float, y: float, z: float) -> tuple[float, float] | None:
    """place(), but only for a position that is on the map: inside its
    edges, and on its floor where maps lie over one another."""
    spot = place(zone_id, map_id, x, y, z)
    if spot is None or not (0.0 <= spot[0] <= 1.0 and 0.0 <= spot[1] <= 1.0):
        return None
    return spot if on_floor(map_id, y) else None


def on_floor(map_id, y: float) -> bool:
    """Whether a height is on the map's floor. Every finite height is, on a
    map that lies over no other."""
    if not _finite(y):
        return False
    low, high = _table().floors.get(_id(map_id), (None, None))
    return (low is None or y >= low) and (high is None or y < high)


def metres_across(zone_id, map_id) -> tuple[float, float] | None:
    """How wide and how high the map is in metres of the zone's world, None
    when the zone or the map is not known."""
    rows = _rows(zone_id, map_id)
    if rows is None:
        return None
    (east, south, _x, _y), (width, height, _left, _top) = rows
    size = width / east / 100.0, height / south / 100.0
    return size if _finite(*size) else None


def world(zone_id, map_id, across: float, down: float) -> tuple[float, float] | None:
    """The other way round: the raw world's x and z, in centimetres, of a
    place on a map given as shares of it. None when the zone or the map is
    not known or a number is not finite.

    A place has no height, and a moved room is drawn where its zone has
    ground as well, so two positions can have one place. This gives the
    room's: on a map that a room names, a place inside that room's box is
    the room's, and any other place that lies where a room with no map is
    moved to is taken to be in that room, the smallest such. A room that
    names another map is not looked for, since place() puts nothing of it
    there. place() of what this gives is the place again when the height
    asked with is one of the room's and no smaller room's box holds the
    position, and for ground when no room's box holds it."""
    rows = _rows(zone_id, map_id)
    if rows is None or not _finite(across, down):
        return None
    (east, south, origin_x, origin_y), (width, height, left, top) = rows
    x, z = (left + across * width - origin_x) / east, (top + down * height - origin_y) / south
    table, zone, chart = _table(), _id(zone_id), _id(map_id)
    rooms = table.rooms.get(zone, ())
    own = table.own.get((zone, chart))
    if own is not None:
        if any(room.chart == chart and _over(room, x, z) for room in rooms):
            return x, z
        x, z = _moved(own, x, z)
    for room in rooms:
        if room.chart is None and _over(room, *_raw(room, x, z)):
            x, z = _raw(room, x, z)
            break
    return (x, z) if _finite(x, z) else None


def _room_of(rooms: tuple, chart, x: float, y: float, z: float) -> Room | None:
    """The room a raw position is in: of the rooms whose box and heights
    hold it, the one with the smallest box, and among rooms of one size
    the one that names the map asked about."""
    found = None
    for room in rooms:      # the smallest box first
        if found is not None and room.area > found.area:
            break
        if _over(room, x, z) and _between(room, y):
            if room.chart == chart:
                return room
            found = found or room
    return found


def _over(room: Room, x: float, z: float) -> bool:
    """Whether the room's box holds a position, its edges included."""
    low_x, high_x, low_z, high_z = room.box
    return low_x <= x <= high_x and low_z <= z <= high_z


def _between(room: Room, y: float) -> bool:
    """Whether a height is one of the room's: from the lower up to the
    higher, as a floor's is."""
    low, high = room.band
    return (low is None or y >= low) and (high is None or y < high)


def _moved(room: Room, x: float, z: float) -> tuple[float, float]:
    """A raw position of the room as the log and the zone's other maps
    have it."""
    low_x, _high_x, low_z, _high_z = room.box
    return (room.offset[0] + low_x + (x - low_x) * room.scale[0],
            room.offset[1] + low_z + (z - low_z) * room.scale[1])


def _raw(room: Room, x: float, z: float) -> tuple[float, float]:
    """_moved the other way round."""
    low_x, _high_x, low_z, _high_z = room.box
    return (low_x + (x - room.offset[0] - low_x) / room.scale[0],
            low_z + (z - room.offset[1] - low_z) / room.scale[1])


def _rows(zone_id, map_id):
    """(the zone's row, the map's row), None unless both are known."""
    table = _table()
    zone, chart = table.zones.get(_id(zone_id)), table.maps.get(_id(map_id))
    return None if zone is None or chart is None else (zone, chart)


def _id(value) -> int | None:
    """An id as the tables have it. The log's line gives a map's as text."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and len(value) <= 10 and value.isascii() and value.isdigit():
        return int(value)
    return None


def _finite(*numbers) -> bool:
    try:
        return all(type(number) in (int, float) and math.isfinite(number) for number in numbers)
    except OverflowError:   # a whole number too long to be a float
        return False


def _table() -> Table:
    """The file's tables, NOTHING while the file cannot be opened."""
    try:
        return _read()
    except OSError:
        return NOTHING


@lru_cache(maxsize=1)
def _read() -> Table:
    path = world_file()
    if path.stat().st_size > MAX_FILE:
        return NOTHING
    try:
        data = json.loads(path.read_bytes())
    except (ValueError, RecursionError):
        return NOTHING
    if not isinstance(data, dict):
        return NOTHING
    zones, maps = _checked(data.get("zones"), _four), _checked(data.get("maps"), _four)
    return Table(zones, maps, _checked(data.get("floors"), _floor),
                 *_rooms(_checked(data.get("rooms"), _twelve), zones, maps))


def _checked(rows, check) -> dict:
    """{id: row} of the rows that are what they should be."""
    found = {}
    for key, row in rows.items() if isinstance(rows, dict) else ():
        row = check(row) if isinstance(row, list) else None
        if row is not None and _id(key) is not None:
            found[_id(key)] = row
    return found


def _four(row: list):
    """A zone's or a map's row: four finite numbers, the first two above
    nought, since the sums divide by them."""
    return tuple(row) if len(row) == 4 and _finite(*row) and row[0] > 0 and row[1] > 0 else None


def _floor(row: list):
    """A floor's row: where it starts and where it ends, either a finite
    number or None."""
    if len(row) != 2 or not all(end is None or _finite(end) for end in row):
        return None
    return None if None not in row and row[0] >= row[1] else tuple(row)


def _twelve(row: list):
    """A room's row as (its zone, the Room, with no id yet): the zone, the
    map (0 for none), the box's lower and higher x and its lower and
    higher z, the two heights (0 for no end), the move east and south and
    the scales east and south. A box with no size, a scale that is not
    above nought, since the way back divides by it, and heights with
    nothing between them are no room."""
    if len(row) != 12 or not _finite(*row):
        return None
    zone, chart, low_x, high_x, low_z, high_z, low, high, east, south, scale_east, scale_south = row
    if type(zone) is not int or type(chart) is not int or zone <= 0 or chart < 0:
        return None
    if not (low_x < high_x and low_z < high_z and scale_east > 0 and scale_south > 0):
        return None
    if low and high and low >= high:
        return None
    return zone, Room(0, chart or None, (low_x, high_x, low_z, high_z), (low or None, high or None),
                      (east, south), (scale_east, scale_south), (high_x - low_x) * (high_z - low_z))


def _rooms(rows: dict, zones: dict, maps: dict) -> tuple[dict, dict]:
    """({zone id: its rooms, the smallest box first and then the lowest
    id}, {(zone id, map id): the room that names the map}). A room whose
    box does not lie on the map it names is read as one with no map
    (_on_its_map)."""
    found, own = {}, {}
    for key in sorted(rows):
        zone, room = rows[key]
        room = room._replace(key=key)
        if room.chart is not None and not _on_its_map(room, zones.get(zone), maps.get(room.chart)):
            room = room._replace(chart=None)
        found.setdefault(zone, []).append(room)
        if room.chart is not None:
            own.setdefault((zone, room.chart), room)
    return {zone: tuple(sorted(rooms, key=lambda room: room.area)) for zone, rooms in found.items()}, own


def _on_its_map(room: Room, zone, chart) -> bool:
    """Whether the map a room names is a map of the room where it is, in
    the raw frame: OWN (a half) or more of the smaller of the room's box
    and the map's square lies on the other, by the zone's row and the
    map's. The module says why and on what figures. A zone or a map the
    file does not have cannot be asked, and the room keeps its map: no
    place is given on either."""
    if zone is None or chart is None:
        return True
    (east, south, origin_x, origin_y), (width, height, left, top) = zone, chart
    low_x, high_x, low_z, high_z = room.box
    west, east_end = origin_x + low_x * east, origin_x + high_x * east
    north, south_end = origin_y + low_z * south, origin_y + high_z * south
    wide = max(0.0, min(east_end, left + width) - max(west, left))
    high = max(0.0, min(south_end, top + height) - max(north, top))
    return wide * high >= OWN * min((east_end - west) * (south_end - north), width * height)
