#!/usr/bin/env python3
"""
Read from the installed game where its zones and its maps lie in its world,
so that the app can put on a map what an addon keeps as a place in the
world: data/client/map_world.json (src/map_world.py reads it and has the
sums).

    python scripts/extract_map_world.py           read the client, write the file
    python scripts/extract_map_world.py --pairs   and list every pair of maps that lie over one another
                                                  and have no floors

Design: places in the world, from the client's own tables. An addon keeps a
marker as a zone's id and the game's world position in centimetres. The
encounter log gives a place as a share of the map its MAP_CHANGED line
names. Three of the tables in archive 0 of depot\\eso.mnf join the two:

- the zone table: for each zone, how many units one centimetre of its
  world is, east and south, and where its world's (0, 0) lies in those
  units;
- the map table: for each map, its width, its height and its left top
  corner in the same units. In them the map of Tamriel, map 27, is
  2,500,000 wide and starts at (0, -350,000). LibGPS, the library addons
  convert map places with, has the same width as its
  DEFAULT_TAMRIEL_SIZE;
- the table of rooms: for each room the game keeps apart from its zone's
  ground, the zone, the room's box in the zone's world, how far and at
  what scale the game moves what is in it and, for some, the map that is
  the room's own (further down).

Every zone and every map that the extractor reads goes into the file,
whatever it is a map of, and every room of a zone: on the client of
December 2026 (12.1.7) 1,103 zones, 2,648 maps and 421 rooms, in 164 KB,
where a list of the maps wanted would have to be kept by hand. That is not
all the client has: it holds a second, larger copy of each table, which
the extractor cannot read (the second trap below). Four of the maps have
no size (1853, 2630, 2650 and 2863) and the app takes them for maps it
does not know. The texture
names stay out: the app asks by the map's id, because 130 textures belong
to several maps and in 55 of them the maps differ in size or place.

Finding the tables. The archive holds 475 tables the extractor can read and
names none of them, so a table is known by what is in it and not by a
number: the map table is the one with a map of the texture tamriel/Tamriel,
the zone table the one where nine records in ten hold a zone's four
numbers (zone_row), and the table of rooms the one where nine in ten are a
room's (room_row): 81 bytes, with a box whose corners are in order and two
scales between a thousandth and a thousand. All 447 of its records are,
and 3 of the 2,110 records of the three other tables whose records are 81
bytes long. Each is looked for first where it was last seen, its FileIndex
in the client's file table (LAST_SEEN: 0x32, 0x48 and 0x12f on the client
of 12.1.7), which takes one extractor run of 3 s for each, and the whole
run 14 to 21 s. A table that is not there is looked for in the whole archive,
and the report then names the number to put in LAST_SEEN: such a run took
46 s and 3.2 GB of temporary files when there were two tables to find.
With three, and the rooms' number put wrong on purpose, it took 61 s in
one run and 148 s in another, on a machine busy with other work, named
0x12f and wrote the same file, byte for byte. Of the 474 tables of up to 16 MB exactly one
passes each of the three tests; the one longer table is not read (all
measured 2026-12-28).

Two traps in the file table:

- The extractor's -s and -e count the files of archive 0 in the order they
  lie in it (the Offset column), not by the Index column, and not by the
  Index plus a constant, which is what holds in the archives of pictures
  (extract_ability_icons.calibrate_offset). The file that comes out is
  named by its Index, and its content is checked in any case.
- Each number has two rows of records. The extractor writes one of them as
  a table and the other as a file it cannot read (.dat): Index 78 and
  1,295,766 for the zones. The later is asked for first, and the other
  only when that one does not give the table. The two are not one table
  twice. The row after each lists its records, in 30 bytes and 8 more for
  each: 8,854, 21,214 and 3,606 bytes for the three tables that are read,
  which is their 1,103 zones, 2,648 maps and 447
  rooms. By the same sum the copies that are not read have 1,372, 2,722
  and 479 records: 269 zones, 74 maps and 32 rooms more. What those are
  cannot be said, nor whether the rows that both have agree. No map of
  the maintainer's 444 logs is missing from the file
  (scripts/check_map_world.py), and a marker in a room that only the
  other copy has would be placed as ground. Every run prints the counts
  (tell_copies), so that a patch that moves them apart is seen.

The layout, found by looking at the bytes. A table as the extractor writes
it with --extractsubfile combined is sixteen bytes (fa fa eb eb, a version,
the count of records, the table's kind) and then, for each record, its
length twice, its packed length and that many bytes of zlib. Whole numbers
are big-endian. A map's record has the length of its texture name at byte
25, the name, a zero byte, four bytes, then width, height, left and top,
and its parent map's id 30 bytes after the name. A zone's record holds the
number 1, the two scales as little-endian floats, the two origins as signed
whole numbers and the numbers 5 and 50 (ZONE_MARK), at a place that moves
with the names before it, so the record is searched for them. Both layouts
had been worked out twice before, in two studies whose scripts did not see
each other's. This script agrees with both on every one of the 1,103 zones
and on every map each of them read, 2,648 and 2,643. A room's record is 81
bytes: its id, 21 bytes that are not read, then from byte 25 the zone's
id, the box's lower and higher x and its lower and higher z, two heights
and the offsets east, up and south, all signed whole numbers, three
scales as little-endian floats at byte 65 and the map's id at byte 77.
That layout was worked out once before, by a review of this script, and
room_row agrees with it on every field of the 447 records.

Rooms the game moves (the third table). Of its 447 records, 421 are of a
zone, 192 of them naming a map, and go into the file as twelve numbers
each. The other 26 are of zone 0, three of them with a box of no size, and
stay out. No record names a zone or a map that the other two
tables do not have: one that did would be left out and listed in the
report. The offset and the scale of the height are not kept, since the log
has no height: the offset is not nought in 23 of the 447 records (21 of
the 421 of a zone) and the scale is not 1 in 16, and 0 in eight of those,
which is why a record is not known by it. Nor are the 21 bytes after the id, the last four of which
look like the time the record was made. Two heights are kept: 71 of the
421 rooms have one or both, and two pairs of rooms with one box and one
move are told apart by them and by the map each names. src/map_world.py
has the sums, what they were measured on and what is not tested.

Floors that lie over one another (FLOORS). The log has no height. Where
maps of one zone lie over the same ground at different heights, a marker's
east and south alone put it on each of them, so the file gives such a map
the heights its ground lies between, and the app draws a marker there only
when it is between them. A row is added only on evidence, which is written
here. Two rooms have rows: Lord Falgravn's in Kyne's Aegis, and the Reef
Guardian's in Dreadsail Reef, further down. Lord Falgravn's room has three
floors (maps 1806, 1807 and 1808, which are 92, 102 and 115 m across and
lie on one another). Measured 2026-12-28 on the maintainer's saved markers
and logs:

- The 68 markers saved in that room lie at three heights: 216.7 to 217.2 m
  (44 of them), 145.7 m (10) and 70.7 to 77.1 m (14), with 71 and 69 m of
  nothing between them.
- The client calls the three maps' pictures Floor001, Floor002 and
  Floor003, and a fight goes through them in that order: in 34 logs the
  map changes inside a fight from 1806 to 1807 51 times and from 1807 to
  1808 45 times (from 1806 to 1808 16 times, from 1808 to 1806 25 times,
  from 1808 to 1807 once and from 1807 to 1806 never).
- The first is the top: map 1806. All 44 markers of that height lie within
  1 m of where a player stood on 1806, in three logs; 27 of them do on
  1807 and 26 on 1808. It is also the map a group arrives on: all 31
  changes from the trial's main map are to 1806.
- The second is the middle: map 1807. Crutch Alerts has eight places it
  calls the second floor, all at 145.7 m. On 1807 a tenth of the players'
  places in the log are within 1 m of a saved marker of that height
  (10.3%, against 5.7% on 1806 and 2.8% on 1808), and the middle of the
  boss's places there is 1.7 m from where Crutch Alerts has the main tank
  on the second floor (5.8 m on 1806 and 8.5 m on 1808).
- That leaves the lowest for the third, map 1808. The players' places in
  the three logs looked at do not show it by themselves: the six markers in
  the middle of that height have 6.2% of them within 1 m on 1808 and 12.4%
  on 1807, and the other eight stand in a ring 35 to 38 m out, where no
  player stood within 2 m on any of the three maps. All 444 logs together
  do: the six have 5.0% on 1808, 3.1% on 1807 and 2.4% on 1806, and a
  player stood within 2 m of five of the eight on 1808, of one on 1807 and
  of none on 1806.

The floors are cut half way between those heights, at 181 m and 111 m. The
top floor takes everything above and the bottom one everything below, so a
marker hung in the air over the top floor is still on it. With them each
of the 68 markers and of the eight places is on one map only.

The map table has a number of its own on those three maps, 103, 104 and
105, which looks like the floor and is not: it is the id of the map's
record in the table of rooms. 215 maps have a number there, 20 bytes from
the record's end. For 193 of them the room of that id names the map back,
19 have 1 or 256, which is something else, and 3 (maps 108, 2021 and 2082)
have a number that is no room's. The other way round, 196 rooms name a
map, no two the same one, and three of those maps (1344, 1747 and 2475) do
not name the room. The file takes a room's map from the room's record
alone.

The three maps' sizes are right, and are not to be mended by the places of
a log. Those lie on a grid of 510 by 511, 567 by 569 and 638 by 640 steps
where the table has the maps 460, 512 and 576 wide, as if it were a tenth
too small. The grid is in the frame the room is moved to, 1.1087 and 1.112
times as large: its steps are the whole part of the map's width times the
room's scale (460 * 1.1087 is 510.0 and 460 * 1.1120 is 511.5), as they
are on the five other maps of a room that the logs have enough places on.
A marker is kept in the frame before the move, where the table's sizes
hold. Tried on 443 units the log has on the main map and within 1.5 s on
the top floor, a median 25.1 m from its middle: with the table's rows they
are a median 0.37 m from where the log has them (a quarter of them within
0.34 m and three quarters within 0.42 m), and with rows fitted to the grid
2.71 m (1.92 and 4.30 m).

Dreadsail Reef's two. The Reef Guardian's room and the cave under it are
maps 2183 and 2184, whose pictures the client calls b2 and b2under: one
square 269 m across, their corners 0.4 m apart, and a fight goes from each
to the other (11 and 9 changes inside a fight in two logs). Measured
2026-12-28:

- The maintainer's 13 markers there are all at 398.0 m, and all are on the
  ground of 2183: each is within 2.3 m of one of the 119,600 places that
  four logs give a player on that map, 12 of them within 1.5 m. On 2184,
  with 15,371 places in two logs, six are within 0.7 m and the other seven
  are 7.5 to 39.8 m from any place a player stood.
- Another addon has to tell the two grounds apart in the game and does it
  by the player's height: Qcell's Dreadsail Reef Helper (2.0.3) draws its
  line at 370 m and notes the room at 390 to 400 m and the cave at 360 m.
  The six places it keeps for the room, at 401 m, are within 1.1 m of a
  player's place on 2183; on 2184 four of them are 6.8 to 41 m from any.
- Its six places in the cave, at 361 m, do not tell the maps apart by
  themselves: four are within 0.7 m of a player's place on 2183 and three
  within 0.6 m on 2184. That 2184 is the lower ground rests on its
  picture's name and on that addon's line.

So the room is cut from the cave at 370 m, 28 m under the markers and 9 m
over the cave's places. Before these rows every marker there was drawn on
both maps, seven of the 13 on 2184 where no player stood in the two logs
looked at.

What has no row for want of evidence: every other pair the report counts,
and pairs that overlap by less than it asks for, as Asylum Sanctorium's
atrium and its upper level do (1391 and 1392: 82% of the second is on the
first; found by the second review of #550). A marker on one of those shows
on both maps, until somebody finds at what height the one ground ends and
the other begins.

The report of pairs. So that the next such place is noticed, the script
finds the maps that lie over one another: two maps with one parent map, or
a map and its parent, not of the same texture, where nine tenths of the
smaller lie on the larger and the smaller has a quarter of its area or
more. That is how stacked floors look in the table, and so do rooms drawn
twice. A map with a small map of one of its rooms is not counted, nor are
neighbours whose squares only touch: of the 322 maps in the maintainer's
logs, 168 pairs of one zone share some ground. On the client of 12.1.7 the
rule finds 944 pairs, 940 of them without floors. Eight of those are
between two maps of the maintainer's logs: Aetherian Archive's middle and
bottom (645 and 646), two of Red Petal Bastion's inside maps (2046 and
2097), Dragonstar Arena's ninth round and its crypt (691 and 681), and five
among the maps of Elden Hollow and Elden Root, Fungal Grotto and Crypt of
Hearts. A run lists the pairs without floors that have a map that is new or
has moved since the file was written, and --pairs lists all 940.

The file is one line for a zone, a map, a floor or a room, sorted by id, so
that a patch shows as the rows it changed. Its date is that of the last
change to a row; the client's version is that of the client last read. A
second run on one client writes the same bytes. The game
folder is only read. Needs what extract_ability_icons.py needs, whose
helpers this script uses, and nothing else.
"""

import argparse
import itertools
import json
import math
import os
import shutil
import struct
import sys
import tempfile
import time
import zlib
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import extract_ability_icons as icons
from extract_ability_icons import log

OUT = ROOT / "data" / "client" / "map_world.json"

ZONES, MAPS, ROOMS = "zones", "maps", "rooms"
# The number each table has in the archive (the file table's FileIndex), as
# last seen: where it is looked for first
LAST_SEEN = {ZONES: 0x32, MAPS: 0x48, ROOMS: 0x12F}
RECORDS = 0x60000000            # the file table's mark of a row that holds a table's records
LISTED = RECORDS + 1            # and of the row after it, which lists them:
LIST_HEAD, LIST_EACH = 30, 8    # in so many bytes, and so many more for each record
MAGIC = b"\xfa\xfa\xeb\xeb"
MAX_TABLE = 16 * 1024 * 1024    # the longest table read: the three wanted have 0.03 to 0.3 MB
MAX_RECORD = 1024 * 1024        # and the longest record, unpacked: theirs have up to 2 KB
ZONE_MARK = bytes.fromhex("0000000500000032")   # what follows a zone's four numbers
ROOM_LENGTH = 81                # of a room's record, in bytes
ROOM_SCALES = (0.001, 1000.0)   # what a room's scale lies between: the client's are 0.0226 to 33.0
TAMRIEL = 27
TAMRIEL_ROW = (2_500_000, 2_500_000, 0, -350_000)
OVER = 0.9          # of the smaller map on the larger, for the two to lie over one another
ALIKE = 0.25        # and the smaller's area as a part of the larger's

# Maps that lie over other maps of their zone: the heights their ground lies
# between, in centimetres, from the lower one up to the higher one, None for
# no end. The evidence for each row is in the module's text
FLOORS = {
    1806: (18_100, None),       # Kyne's Aegis, Lord Falgravn: the ruins the fight starts in
    1807: (11_100, 18_100),     # the barrow under them
    1808: (None, 11_100),       # the vault at the bottom
    2183: (37_000, None),       # Dreadsail Reef, the Reef Guardian: the room
    2184: (None, 37_000),       # and the cave under it
}


class MapRow(NamedTuple):
    """A map of the client: its texture and its parent map's id, for the
    report, and its width, height, left and top, for the file."""
    texture: str
    parent: int
    box: tuple


class Row(NamedTuple):
    """A row of the client's file table that is in archive 0: the Index a
    file is named by, the number of the table it is a part of, what part,
    where it lies in the archive, and its size in bytes."""
    index: int
    table: int
    part: int
    offset: int
    size: int = 0


# ---------------------------------------------------------------- the tables --

def records(data: bytes) -> list:
    """The records of a table as the extractor writes it (the module has
    the layout). ValueError for anything else."""
    if len(data) < 16 or data[:4] != MAGIC:
        raise ValueError("not a table")
    (count,) = struct.unpack_from(">I", data, 8)
    found, at = [], 16
    try:
        while at < len(data):
            length, _again, packed = struct.unpack_from(">3I", data, at)
            unpacker = zlib.decompressobj()
            record = unpacker.decompress(data[at + 12:at + 12 + packed], MAX_RECORD + 1)
            if not unpacker.eof or len(record) != length or length > MAX_RECORD:
                raise ValueError("a record that is cut short, or of another length than it says")
            found.append(record)
            at += 12 + packed
    except (struct.error, zlib.error) as error:
        raise ValueError(f"not a table of packed records: {error}") from None
    if len(found) != count:
        raise ValueError(f"{len(found)} records where the table says {count}")
    return found


def zone_row(record: bytes):
    """(zone id, (scale east, scale south, origin east, origin south)) of a
    record of the zone table, None for a record that does not hold the four
    numbers exactly once."""
    at, found = record.find(ZONE_MARK), []
    while at != -1:
        if at >= 20 and record[at - 20:at - 16] == b"\x00\x00\x00\x01":
            found.append(at)
        at = record.find(ZONE_MARK, at + 1)
    if len(found) != 1:
        return None
    east, south = struct.unpack_from("<2f", record, found[0] - 16)
    origin = struct.unpack_from(">2i", record, found[0] - 8)
    if not (math.isfinite(east) and math.isfinite(south) and east > 0 and south > 0):
        return None
    return struct.unpack_from(">I", record)[0], (short(east), short(south), *origin)


def map_row(record: bytes):
    """(map id, MapRow) of a record of the map table, None for a record
    that is not laid out as they are."""
    try:
        (map_id,) = struct.unpack_from(">I", record)
        (length,) = struct.unpack_from(">H", record, 25)
        end = 27 + length
        if record[end] != 0:
            return None
        box = struct.unpack_from(">2I2i", record, end + 5)
        (parent,) = struct.unpack_from(">I", record, end + 30)
    except (struct.error, IndexError):
        return None
    return map_id, MapRow(record[27:end].decode("ascii", "replace"), parent, box)


def short(number: float) -> float:
    """A scale as the shortest number that is the same four-byte float, so
    0.05 and not 0.05000000074505806."""
    packed = struct.pack("<f", number)
    for digits in range(1, 10):
        text = f"{number:.{digits}g}"
        if struct.pack("<f", float(text)) == packed:
            return float(text)
    return number


def room_row(record: bytes):
    """(room id, (zone id, map id, lower x, higher x, lower z, higher z,
    lower height, higher height, offset east, offset south, scale east,
    scale south)) of a record of the table of rooms, None for a record
    that is not laid out as they are. The map's id is 0 for a room with no
    map of its own, and a height of 0 is no end on that side. The offset
    and the scale of the height are not kept: the log has no height."""
    if len(record) != ROOM_LENGTH:
        return None
    (room_id,) = struct.unpack_from(">I", record)
    zone, low_x, high_x, low_z, high_z, low, high, east, _up, south = struct.unpack_from(">I9i", record, 25)
    scale_east, _scale_up, scale_south = struct.unpack_from("<3f", record, 65)
    (chart,) = struct.unpack_from(">I", record, 77)
    if low_x > high_x or low_z > high_z or not all(
            math.isfinite(scale) and ROOM_SCALES[0] <= scale <= ROOM_SCALES[1]
            for scale in (scale_east, scale_south)):
        return None
    return room_id, (zone, chart, low_x, high_x, low_z, high_z, low, high, east, south,
                     short(scale_east), short(scale_south))


def rooms_of(table: list) -> tuple:
    """({room id: its twelve numbers}, the ids of the records not read)."""
    rooms, unread = {}, []
    for record in table:
        row = room_row(record)
        if row is None:
            unread.append(struct.unpack_from(">I", record)[0] if len(record) >= 4 else -1)
        else:
            rooms[row[0]] = row[1]
    return rooms, unread


def rooms_kept(rooms: dict, zones: dict, maps: dict) -> tuple:
    """({room id: row} of the rooms that go into the file, the ids of the
    rooms left out because the client's other two tables do not have their
    zone or the map they name). A record of zone 0 is a room of no zone,
    and one whose box has no size holds nothing: both are left out without
    a word."""
    kept, lost = {}, []
    for key, row in rooms.items():
        zone, chart, low_x, high_x, low_z, high_z = row[:6]
        if zone == 0 or low_x == high_x or low_z == high_z:
            continue
        if zone in zones and (chart == 0 or chart in maps):
            kept[key] = row
        else:
            lost.append(key)
    return kept, lost


def zones_of(table: list) -> tuple:
    """({zone id: its four numbers}, the ids of the records not read)."""
    zones, unread = {}, []
    for record in table:
        row = zone_row(record)
        if row is None:
            unread.append(struct.unpack_from(">I", record)[0] if len(record) >= 4 else -1)
        else:
            zones[row[0]] = row[1]
    return zones, unread


def maps_of(table: list) -> dict:
    """{map id: MapRow} of the records that are laid out as a map's."""
    return dict(row for row in map(map_row, table) if row is not None)


def sort_of(data: bytes) -> tuple:
    """(ZONES, MAPS or ROOMS, its records) when *data* is one of the three
    tables, ("", []) for any other file."""
    try:
        table = records(data)
    except ValueError:
        return "", []
    for row in map(map_row, table):
        if row is not None and row[1].texture.lower() == "tamriel/tamriel":
            return MAPS, table
    for name, row_of in ((ZONES, zone_row), (ROOMS, room_row)):
        if table and sum(row_of(record) is not None for record in table) >= 0.9 * len(table):
            return name, table
    return "", []


def check(maps: dict) -> None:
    """Stop unless the map of Tamriel is what every other number is
    measured in: a client where it is not needs somebody to look."""
    tamriel = maps.get(TAMRIEL)
    if tamriel is None or tamriel.box != TAMRIEL_ROW:
        sys.exit(f"map {TAMRIEL}, Tamriel, should be {TAMRIEL_ROW} and is "
                 f"{tamriel.box if tamriel else 'not there'}: the tables' unit has changed")


# -------------------------------------------------------------- the client --

def archive_rows(lines) -> list:
    """The rows of archive 0 in the file table the extractor dumps with -m,
    in the order they lie in the archive: a row's place in the list is what
    the extractor's -s and -e call it."""
    rows = []
    for line in lines:
        cells = [cell.strip() for cell in line.split(",", 11)]
        try:
            if len(cells) == 12 and int(cells[9], 16) == 0:
                rows.append(Row(int(cells[0]), int(cells[2], 16), int(cells[3], 16), int(cells[7], 16),
                                int(cells[4], 16)))
        except ValueError:      # the heading
            continue
    return sorted(rows, key=lambda row: row.offset)


def counters(rows: list, table: int) -> list:
    """What -s and -e call the rows that hold the records of the table with
    this number, the latest row first: that is the one the extractor has
    been able to read."""
    held = [(row.index, place) for place, row in enumerate(rows)
            if row.table == table and row.part == RECORDS]
    return [place for _index, place in sorted(held, reverse=True)]


def copies(rows: list, table: int) -> list:
    """How many records each copy of the table with this number has, the
    latest row first as counters() has them, None for a copy that does
    not tell. The row after a copy's records lists them (LISTED), in 30
    bytes and 8 more for each record (the module, "Two traps")."""
    by_index = {row.index: row for row in rows}
    counts = []
    for row in sorted((row for row in rows if row.table == table and row.part == RECORDS), reverse=True):
        listed = by_index.get(row.index + 1)
        told = (listed is not None and listed.table == table and listed.part == LISTED
                and listed.size >= LIST_HEAD and (listed.size - LIST_HEAD) % LIST_EACH == 0)
        counts.append((listed.size - LIST_HEAD) // LIST_EACH if told else None)
    return counts


def find_tables(rows: list, one, everything) -> dict:
    """{ZONES: its records, MAPS: its records, ROOMS: its records}.
    one(counter) gives the files one extractor run wrote and everything()
    those of the whole archive, each as (the file's Index, its bytes)."""
    found = {}
    for name, number in LAST_SEEN.items():
        for counter in counters(rows, number):
            for _index, data in one(counter):
                kind, table = sort_of(data)
                if kind:
                    found.setdefault(kind, table)
            if name in found:
                break
    missing = [name for name in LAST_SEEN if name not in found]
    if missing:
        log(f"the table of {' and of '.join(missing)} is not where it was: reading the whole archive")
        number_of = {row.index: row.table for row in rows}
        seen = {}
        for index, data in everything():
            kind, table = sort_of(data)
            if kind:
                seen.setdefault(kind, []).append((index, table))
        for name in missing:
            if len(seen.get(name, ())) != 1:
                sys.exit(f"{len(seen.get(name, ()))} tables in the archive look like the table of {name}")
            index, found[name] = seen[name][0]
            log(f"the table of {name} is number {number_of.get(index, -1):#x} now: put that in LAST_SEEN")
    return found


class Client:
    """The tables of the installed game."""

    def __init__(self, exe: Path, mnf: Path, temp: Path):
        self.exe, self.mnf, self.temp = exe, mnf, temp
        listing = temp / "mnf.txt"
        icons.run_extractor(exe, [str(mnf), str(temp / "list") + os.sep, "-k", "-m", str(listing)], temp)
        with open(listing, encoding="utf-8", errors="replace") as handle:
            self.rows = archive_rows(handle)

    @staticmethod
    def tables(folder: Path):
        """(Index, bytes) of each table the extractor wrote into *folder*."""
        for index, path in sorted(icons.numbered_outputs(folder).items()):
            if path.suffix.lower() == ".esofiledata" and path.stat().st_size <= MAX_TABLE:
                yield index, path.read_bytes()

    def one(self, counter: int) -> list:
        folder = self.temp / f"t{counter}"
        icons.run_extractor(self.exe, [str(self.mnf), str(folder) + os.sep, "-s", str(counter),
                                       "-e", str(counter), "--extractsubfile", "combined"], self.temp)
        return list(self.tables(folder))

    def everything(self):
        folder = self.temp / "all"
        icons.run_extractor(self.exe, [str(self.mnf), str(folder) + os.sep, "-a", "0",
                                       "--extractsubfile", "combined"], self.temp, timeout=3600)
        return self.tables(folder)


def client_version(eso_dir: Path) -> str:
    """The client's version in the form a log names one, with the third
    number that a log leaves out, 'eso.live.12.1.7', from the client's own
    record of its data (depot/_databuild/databuild.stamp, as
    export_esobuild_assets.read_databuild reads it); '' when it has none."""
    try:
        lines = (eso_dir / "depot" / "_databuild" / "databuild.stamp").read_text(
            encoding="utf-8", errors="replace").split()
    except OSError:
        return ""
    build = lines[0].split(".") if lines else []
    numbers = lines[2].split(".") if len(lines) >= 3 else []
    if len(build) != 5 or not build[3].isalpha() or not numbers or not all(n.isdigit() for n in numbers):
        return ""
    return f"eso.{build[3]}.{lines[2]}"


# ----------------------------------------------------------------- the file --

def read(path: Path) -> dict:
    """The file as it is, {} when there is none or it cannot be read."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def rows_of(zones: dict, maps: dict, floors: dict, rooms: dict | None = None) -> dict:
    """What the file holds of the tables, as JSON has it."""
    return {ZONES: {str(key): list(row) for key, row in zones.items()},
            MAPS: {str(key): list(row.box) for key, row in maps.items()},
            "floors": {str(key): list(band) for key, band in floors.items()},
            ROOMS: {str(key): list(row) for key, row in (rooms or {}).items()}}


def write(path: Path, rows: dict, client: str, date: str) -> None:
    """Write the file: a line for each zone, map, floor and room, sorted
    by id."""
    def block(name):
        lines = [f'"{key}":{json.dumps(rows[name][key], separators=(",", ":"))}'
                 for key in sorted(rows[name], key=int)]
        return f'"{name}":{{\n' + ",\n".join(lines) + "\n}"
    text = ("{\n" + f'"generated":{json.dumps(date)},\n"client":{json.dumps(client)},\n'
            + ",\n".join(block(name) for name in (ZONES, MAPS, "floors", ROOMS)) + "\n}\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    half = path.with_suffix(".tmp")     # a run cut short here leaves the old file whole
    half.write_bytes(text.encode())
    os.replace(half, path)


# --------------------------------------------------------------- the report --

def shared(one: tuple, other: tuple) -> float:
    """The part of the smaller map that lies on the other, 0 to 1."""
    wide = min(one[2] + one[0], other[2] + other[0]) - max(one[2], other[2])
    high = min(one[3] + one[1], other[3] + other[1]) - max(one[3], other[3])
    if wide <= 0 or high <= 0:
        return 0.0
    return wide * high / min(one[0] * one[1], other[0] * other[1])


def lying_over(maps: dict) -> list:
    """The pairs of maps that lie over one another, as (map id, map id),
    lower id first (the module says which pairs count)."""
    sized = {key: row for key, row in maps.items() if row.box[0] > 0 and row.box[1] > 0}
    children = {}
    for key, row in sized.items():
        children.setdefault(row.parent, []).append(key)
    near = []
    for parent, keys in children.items():
        near.extend(itertools.combinations(sorted(keys), 2))
        if parent in sized:
            near.extend(tuple(sorted((parent, key))) for key in keys if key != parent)
    pairs = set()
    for one, other in near:
        a, b = sized[one], sized[other]
        small, large = sorted((a.box[0] * a.box[1], b.box[0] * b.box[1]))
        if (a.texture.lower() != b.texture.lower() and small >= ALIKE * large
                and shared(a.box, b.box) >= OVER):
            pairs.add((one, other))
    return sorted(pairs)


def tell_rooms(rooms: dict, kept: dict, unread: list, lost: list, before: dict) -> bool:
    """Print the report's lines on the rooms. Whether somebody has to look:
    a record that was not read, or a room of a zone or a map that the
    client's other tables do not have."""
    was = before.get(ROOMS) if isinstance(before.get(ROOMS), dict) else {}
    fresh = sum(1 for key, row in kept.items() if was.get(str(key)) != list(row))
    gone = len(set(was) - {str(key) for key in kept})
    log(f"{len(rooms) + len(unread):,} rooms in the client, {len(kept):,} of them with a zone and a box, "
        f"{sum(1 for row in kept.values() if row[1]):,} naming a map"
        + (f": {fresh:,} rooms new or changed, {gone:,} gone" if was else ""))
    for ids, what in ((sorted(unread), "room records could not be read"),
                      (sorted(lost), "rooms have a zone or a map that is not in the client and are left out")):
        if ids:
            log(f"{len(ids):,} {what}, ids:")
            log(f"  {', '.join(map(str, ids))}")
    return bool(unread or lost)


def tell_copies(rows: list, found: dict) -> None:
    """Print, for each of the three tables, how many records were read
    and how many the file table gives each of its copies, the one that is
    not read with them (the module, "Two traps"): a patch that moves the
    two apart is then seen. The rows counted are those at the table's
    number in LAST_SEEN. When none of them has as many records as were
    read, the table was found elsewhere or its row lists it no more, and
    the line says so and does not call them its copies: with the rooms'
    number put wrong on purpose (0x130), the rows there have 107 and 142
    records, where 447 rooms were read."""
    for name, number in LAST_SEEN.items():
        read, counts = len(found[name]), copies(rows, number)
        said = " and ".join("a number it does not tell" if count is None else f"{count:,}" for count in counts)
        if read in counts:
            log(f"the table of {name}: {read:,} records read, and the client's copies of it have {said}")
        elif counts:
            log(f"the table of {name}: {read:,} records read, which no row at its last number, {number:#x}, has "
                f"({said}): its copies were not counted")
        else:
            log(f"the table of {name}: {read:,} records read, and no row is at its last number, {number:#x}")


def tell(zones: dict, unread: list, maps: dict, before: dict, client: str, every_pair: bool = False) -> bool:
    """Print the report. Whether somebody has to look: a zone that was not
    read, or a floor of a map that is not in the client."""
    was = before.get(MAPS) if isinstance(before.get(MAPS), dict) else {}
    fresh = {key for key, row in maps.items() if was and was.get(str(key)) != list(row.box)}
    gone = set(was) - {str(key) for key in maps}
    log(f"{len(zones):,} zones and {len(maps):,} maps in the client{' ' + client if client else ''}"
        + (f": {len(fresh):,} maps new or moved, {len(gone):,} gone" if was else ""))
    unsized = sorted(key for key, row in maps.items() if row.box[0] <= 0 or row.box[1] <= 0)
    lost = sorted(key for key in FLOORS if key not in maps)
    for ids, what in ((sorted(unread), "zone records could not be read"),
                      (unsized, "maps have no size and are unknown to the app"),
                      (lost, "maps have a line in FLOORS and are not in the client")):
        if ids:
            log(f"{len(ids):,} {what}, ids:")
            log(f"  {', '.join(map(str, ids))}")
    pairs = [pair for pair in lying_over(maps) if not (pair[0] in FLOORS and pair[1] in FLOORS)]
    shown = pairs if every_pair else [pair for pair in pairs if fresh & set(pair)]
    if every_pair:
        ending = ":"
    else:
        ending = (f", {len(shown):,} of them with a map that is new or has moved"
                  + (":" if shown else " (--pairs lists them all)"))
    log(f"{len(pairs):,} pairs of maps lie over one another and have no floors{ending}")
    for one, other in shown:
        log(f"  {one}/{other}  {maps[one].texture} | {maps[other].texture}")
    return bool(unread or lost)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pairs", action="store_true",
                        help="list every pair of maps that lie over one another and have no floors")
    parser.add_argument("--eso-dir", default="", help="ESO install folder (contains depot\\eso.mnf)")
    parser.add_argument("--extractor", default="", help="path to EsoExtractData.exe")
    parser.add_argument("--out", default=str(OUT), help=f"the file to write (default {OUT})")
    args = parser.parse_args(argv)
    start = time.time()
    exe, eso_dir = icons.find_extractor(args.extractor), icons.find_eso_dir(args.eso_dir)
    out = Path(args.out)
    before = read(out)
    temp = Path(tempfile.mkdtemp(prefix="eso-world-"))
    try:
        client = Client(exe, eso_dir / "depot" / "eso.mnf", temp)
        found = find_tables(client.rows, client.one, client.everything)
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    tell_copies(client.rows, found)
    (zones, unread), maps = zones_of(found[ZONES]), maps_of(found[MAPS])
    check(maps)
    rooms, unread_rooms = rooms_of(found[ROOMS])
    kept, lost = rooms_kept(rooms, zones, maps)
    version = client_version(eso_dir)
    rows = rows_of(zones, maps, {key: band for key, band in FLOORS.items() if key in maps}, kept)
    same = all(before.get(name) == rows[name] for name in rows)
    # the date is the rows', not the run's: a run that finds nothing new leaves the file as it is
    write(out, rows, version or str(before.get("client") or ""),
          str(before.get("generated") or "") if same else datetime.now().astimezone().strftime("%Y-%m-%d"))
    look = tell(zones, unread, maps, before, version, args.pairs)
    look = tell_rooms(rooms, kept, unread_rooms, lost, before) or look
    log(f"{time.time() - start:.0f} s in all")
    return 1 if look else 0


if __name__ == "__main__":
    sys.exit(main())
