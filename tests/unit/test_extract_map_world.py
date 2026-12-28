#!/usr/bin/env python3
"""The command that reads where the game's zones and maps lie in its world
and which rooms it moves (scripts/extract_map_world.py): the three tables'
layouts, how the tables are found, the file and the report, with made-up
tables and a made-up client. CI has neither the game nor the extractor."""

import contextlib
import io
import itertools
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import extract_map_world as world

SHIPPED = REPO / "data" / "client" / "map_world.json"
TAMRIEL = (27, "tamriel/Tamriel", world.TAMRIEL_ROW, 0)
FLOOR_MAPS = [(key, f"made/floor{key}", (460, 460, 1000, 2000), 1805) for key in sorted(world.FLOORS)]
# The file table as the extractor dumps it with -m: the heading, then a row
# for each file
HEADING = (" Index ,    ID1    , FileIndex ,   Unk1    ,    Size   ,   ZSize   ,    Hash   ,"
           "   Offset  , ZTyp, Arch,  Unk2 , Filename")


def table(rows, count=None, magic=world.MAGIC) -> bytes:
    """A table as the extractor writes it with --extractsubfile combined."""
    body = b""
    for row in rows:
        packed = zlib.compress(row)
        body += struct.pack(">3I", len(row), len(row), len(packed)) + packed
    return magic + struct.pack(">3I", 23, len(rows) if count is None else count, 171) + body


def zone(zone_id, east, south, origin_east, origin_south, lead=b"\x00" * 133, floats="<2f") -> bytes:
    """A record of the zone table: the scales as little-endian floats, the
    origins as big-endian signed whole numbers, after names of any length."""
    return (struct.pack(">I", zone_id) + lead + b"\x00\x00\x00\x01" + struct.pack(floats, east, south)
            + struct.pack(">2i", origin_east, origin_south) + world.ZONE_MARK + b"\x00" * 7)


def chart(map_id, texture, box, parent=0) -> bytes:
    """A record of the map table."""
    name = texture.encode()
    return (struct.pack(">I", map_id) + b"\x00" * 21 + struct.pack(">H", len(name)) + name + b"\x00"
            + b"\x03\x03\x01\x00" + struct.pack(">2I2i", *box) + b"\x00" * 9 + struct.pack(">I", parent)
            + b"\x00" * 12)


def charts(*rows) -> dict:
    return world.maps_of([chart(*row) for row in rows])


def room(room_id, zone_id, box, chart_id=0, heights=(0, 0), move=(0, 0, 0), scales=(1.0, 1.0, 1.0)) -> bytes:
    """A record of the table of rooms: 81 bytes. *box* is the lower and the
    higher x and then z, *move* the offsets east, up and south, *scales*
    the same three."""
    return (struct.pack(">I", room_id) + b"\x00" * 10 + b"\x01" + b"\x00" * 10
            + struct.pack(">I9i", zone_id, *box, *heights, *move) + struct.pack("<3f", *scales)
            + struct.pack(">I", chart_id))


ROOMS = (room(3, 1, (100, 300, -50, 900), 1, (0, 2500), (5000, 77, -6000), (1.25, 0.0, 0.5)),
         room(4, 2, (0, 1000, 0, 1000), 0, (0, 0), (-400, 0, 400), (2.0, 1.0, 2.0)))
ROOM_ROWS = {3: (1, 1, 100, 300, -50, 900, 0, 2500, 5000, -6000, 1.25, 0.5),
             4: (2, 0, 0, 1000, 0, 1000, 0, 0, -400, 400, 2.0, 2.0)}


def line(index, number, part, offset, archive=0, size=0x2C6B2) -> str:
    return (f"{index:7d}, 0x00000000, {number:#010x}, {part:#010x}, {size:#010x}, 0x0001791E, 0x7C362D51, "
            f"{offset:#010x}, 0x00, {archive:#04x}, 0x0004, ")


def listing(records: int) -> int:
    """The size of the row that lists a table's records."""
    return 30 + 8 * records


def quiet(call, *args, **more):
    """(what the call gave, what it printed)."""
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
        result = call(*args, **more)
    return result, out.getvalue()


class TestTables(unittest.TestCase):

    def test_records_of_a_table(self):
        rows = [b"one", b"", b"three" * 500]
        self.assertEqual(world.records(table(rows)), rows)
        self.assertEqual(world.records(table([])), [])

    def test_what_is_not_a_table(self):
        whole = table([b"one", b"two"])
        for name, data in (("empty", b""), ("short", whole[:15]), ("another file", table([b"one"], magic=b"\x00" * 4)),
                           ("fewer records than it says", table([b"one"], count=2)),
                           ("more records than it says", table([b"one", b"two"], count=1)),
                           ("cut in a record", whole[:-3]), ("cut in a heading", whole + b"\x00\x00"),
                           ("not packed", world.MAGIC + struct.pack(">3I", 23, 1, 171)
                            + struct.pack(">3I", 3, 3, 3) + b"abc"),
                           ("a length that is not the record's", world.MAGIC + struct.pack(">3I", 23, 1, 171)
                            + struct.pack(">3I", 9, 9, len(zlib.compress(b"abc"))) + zlib.compress(b"abc"))):
            with self.subTest(name), self.assertRaises(ValueError):
                world.records(data)

    def test_a_record_that_unpacks_too_long_is_not_read(self):
        with mock.patch.object(world, "MAX_RECORD", 100):
            self.assertEqual(world.records(table([b"x" * 100])), [b"x" * 100])
            with self.assertRaises(ValueError):
                world.records(table([b"x" * 101]))
            with self.assertRaises(ValueError):
                world.records(table([b"x" * 100_000]))

    def test_a_zone_s_four_numbers(self):
        """The scales are little-endian floats and the origins big-endian
        whole numbers with a sign, in one record."""
        record = zone(1196, 0.05, 0.05, 1_010_112, 15_931)
        self.assertEqual(record[141:149].hex(), "cdcc4c3dcdcc4c3d")     # 0.05, low byte first
        self.assertEqual(record[149:157].hex(), "000f69c000003e3b")     # 1,010,112 and 15,931, high byte first
        self.assertEqual(world.zone_row(record), (1196, (0.05, 0.05, 1_010_112, 15_931)))
        self.assertEqual(world.zone_row(zone(7, 0.25, 0.5, -350_000, -1)), (7, (0.25, 0.5, -350_000, -1)))

    def test_a_zone_s_numbers_are_found_wherever_the_names_end(self):
        for lead in (b"", b"\x00" * 16, b"a name of a zone" * 9):
            with self.subTest(len(lead)):
                self.assertEqual(world.zone_row(zone(5, 1.0, 1.0, 0, 0, lead=lead)), (5, (1.0, 1.0, 0, 0)))

    def test_what_is_not_a_zone_s_record(self):
        good = zone(5, 0.05, 0.05, 10, 20)
        for name, record in (("no mark", good.replace(world.ZONE_MARK, b"\x00" * 8)),
                             ("the mark twice", good + good[4:]),
                             ("no 1 before the scales", good.replace(b"\x00\x00\x00\x01", b"\x00\x00\x00\x02")),
                             ("the mark too near the start", good[140:]),
                             ("scales high byte first", zone(5, 0.05, 0.05, 10, 20, floats=">2f")),
                             ("a scale of nought", zone(5, 0.0, 0.05, 10, 20)),
                             ("a scale below nought", zone(5, 0.05, -0.05, 10, 20)),
                             ("a scale that is no number", zone(5, float("nan"), 0.05, 10, 20)),
                             ("a scale without end", zone(5, 0.05, float("inf"), 10, 20)),
                             ("empty", b"")):
            with self.subTest(name):
                self.assertIsNone(world.zone_row(record))

    def test_the_mark_twice_is_one_zone_when_only_one_follows_a_1(self):
        record = zone(5, 0.05, 0.05, 10, 20) + world.ZONE_MARK
        self.assertEqual(world.zone_row(record), (5, (0.05, 0.05, 10, 20)))

    def test_a_scale_is_written_short(self):
        (as_read,) = struct.unpack("<f", struct.pack("<f", 0.05))
        self.assertEqual(repr(as_read), "0.05000000074505806")
        for number in (0.05, 0.177515, 0.01914, 1.0, 3.58928, 0.00284, 0.056792):
            with self.subTest(number):
                (as_read,) = struct.unpack("<f", struct.pack("<f", number))
                self.assertEqual(world.short(as_read), number)
                self.assertEqual(struct.pack("<f", world.short(as_read)), struct.pack("<f", number))

    def test_a_map_s_row(self):
        """Width and height have no sign, left and top have one, all high
        byte first."""
        record = chart(1805, "skyrim/AMap001", (5901, 5901, 1_012_332, 17_695), parent=1719)
        self.assertEqual(world.map_row(record),
                         (1805, world.MapRow("skyrim/AMap001", 1719, (5901, 5901, 1_012_332, 17_695))))
        self.assertEqual(world.map_row(chart(*TAMRIEL)), (27, world.MapRow("tamriel/Tamriel", 0, world.TAMRIEL_ROW)))
        self.assertEqual(world.map_row(chart(7, "a/b", (1, 2, -3, -350_000)))[1].box, (1, 2, -3, -350_000))
        low_byte_first = record.replace(struct.pack(">2I2i", 5901, 5901, 1_012_332, 17_695),
                                        struct.pack("<2I2i", 5901, 5901, 1_012_332, 17_695))
        self.assertEqual(world.map_row(low_byte_first)[1].box, (219_611_136, 219_611_136, 1_819_414_272, 524_615_680))

    def test_a_map_with_no_picture(self):
        """Five maps of the client have none; four of them have no size."""
        self.assertEqual(world.map_row(chart(19, "", (100, 200, -3, 4), parent=27)),
                         (19, world.MapRow("", 27, (100, 200, -3, 4))))
        self.assertEqual(world.map_row(chart(1853, "", (0, 0, 0, 0)))[1].box, (0, 0, 0, 0))

    def test_what_is_not_a_map_s_record(self):
        good = chart(5, "a/b", (1, 1, 0, 0))
        for name, record in (("empty", b""), ("cut", good[:40]), ("cut in the name", good[:28]),
                             ("no end to the name", good[:30] + b"x" + good[31:]),
                             ("a name longer than the record", good[:25] + b"\xff\xff" + good[27:])):
            with self.subTest(name):
                self.assertIsNone(world.map_row(record))

    def test_the_two_tables_are_told_by_what_is_in_them(self):
        zones = [zone(key, 0.05, 0.05, key, -key) for key in range(1, 21)]
        maps = [chart(1, "glenumbra/glenumbra_base", (10, 10, 0, 0), 27), chart(*TAMRIEL)]
        self.assertEqual(world.sort_of(table(zones)), (world.ZONES, zones))
        self.assertEqual(world.sort_of(table(maps)), (world.MAPS, maps))
        for name, data in (("not a table", b"anything"), ("an empty table", table([])),
                           ("another table", table([b"\x00" * 300] * 20)),
                           ("maps without Tamriel", table(maps[:1])),
                           ("too few zones", table(zones[:8] + [b"\x00" * 300] * 2))):
            with self.subTest(name):
                self.assertEqual(world.sort_of(data), ("", []))
        nine_in_ten = zones[:18] + [b"\x00" * 300] * 2
        self.assertEqual(world.sort_of(table(nine_in_ten))[0], world.ZONES)
        self.assertEqual(world.sort_of(table([chart(27, "Tamriel/TAMRIEL", (1, 1, 0, 0))]))[0], world.MAPS)

    def test_a_room_s_twelve_numbers(self):
        """The zone, the map, the box, the heights, the move east and
        south and the two scales. What moves and scales the height is not
        kept."""
        self.assertEqual(len(ROOMS[0]), world.ROOM_LENGTH)
        self.assertEqual(world.room_row(ROOMS[0]), (3, ROOM_ROWS[3]))
        self.assertEqual(world.room_row(ROOMS[1]), (4, ROOM_ROWS[4]))
        box = (-2_000_000_000, 2_000_000_000, -5, -4)
        self.assertEqual(world.room_row(room(4_000_000_000, 4_000_000_001, box, 4_000_000_002)),
                         (4_000_000_000, (4_000_000_001, 4_000_000_002, *box, 0, 0, 0, 0, 1.0, 1.0)))

    def test_a_room_s_scale_is_written_short(self):
        _key, row = world.room_row(room(1, 1, (0, 1, 0, 1), scales=(1.108728, 1.0, 0.0226)))
        self.assertEqual(row[-2:], (1.108728, 0.0226))

    def test_what_is_not_a_room_s_record(self):
        good = room(1, 1, (0, 10, 0, 10))
        self.assertIsNotNone(world.room_row(good))
        self.assertIsNotNone(world.room_row(room(1, 1, (5, 5, 7, 7))))      # no size: read, and left out later
        self.assertIsNotNone(world.room_row(room(1, 1, (0, 10, 0, 10), scales=(0.001, 0.0, 1000.0))))
        for name, record in (("nothing", b""), ("a byte short", good[:-1]), ("a byte long", good + b"\x00"),
                             ("all noughts", b"\x00" * 81), ("a box turned round", room(1, 1, (10, 0, 0, 10))),
                             ("and the other way", room(1, 1, (0, 10, 10, 0))),
                             ("a scale of nought", room(1, 1, (0, 10, 0, 10), scales=(0.0, 1.0, 1.0))),
                             ("a scale below it", room(1, 1, (0, 10, 0, 10), scales=(1.0, 1.0, -1.0))),
                             ("a scale too small", room(1, 1, (0, 10, 0, 10), scales=(0.0009, 1.0, 1.0))),
                             ("a scale too large", room(1, 1, (0, 10, 0, 10), scales=(1.0, 1.0, 1001.0))),
                             ("no number", room(1, 1, (0, 10, 0, 10), scales=(float("nan"), 1.0, 1.0))),
                             ("no end", room(1, 1, (0, 10, 0, 10), scales=(1.0, 1.0, float("inf")))),
                             ("a zone's record", zone(1, 0.05, 0.05, 1, 2)),
                             ("a map's record", chart(1, "a/b", (10, 10, 0, 0)))):
            with self.subTest(name):
                self.assertIsNone(world.room_row(record))

    def test_rooms_that_are_not_read_are_named(self):
        rooms, unread = world.rooms_of([*ROOMS, struct.pack(">I", 99) + b"\x00" * 77, b"\x00"])
        self.assertEqual(rooms, ROOM_ROWS)
        self.assertEqual(unread, [99, -1])

    def test_the_rooms_that_go_into_the_file(self):
        """Those of a zone and, where they name one, a map of the client,
        with a box that has a size."""
        zones, maps = {1: (0.05, 0.05, 0, 0), 2: (1.0, 1.0, 0, 0)}, charts((1, "a/b", (10, 10, 0, 0)))
        rooms = dict(world.room_row(record) for record in (
            *ROOMS, room(5, 0, (0, 10, 0, 10)), room(6, 0, (0, 0, 0, 0), 1), room(7, 1, (5, 5, 0, 10)),
            room(8, 2, (0, 10, 7, 7), 1), room(9, 3, (0, 10, 0, 10)), room(10, 1, (0, 10, 0, 10), 2),
            room(11, 2, (0, 10, 0, 10), 1)))
        kept, lost = world.rooms_kept(rooms, zones, maps)
        self.assertEqual(kept, {**ROOM_ROWS, 11: (2, 1, 0, 10, 0, 10, 0, 0, 0, 0, 1.0, 1.0)})
        self.assertEqual(lost, [9, 10])     # a zone and a map that the client does not have
        self.assertEqual(world.rooms_kept({}, zones, maps), ({}, []))

    def test_the_table_of_rooms_is_told_by_what_is_in_it(self):
        rooms = [room(key, 1 + key % 3, (key, key + 100, -key, 50)) for key in range(1, 21)]
        self.assertEqual(world.sort_of(table(rooms)), (world.ROOMS, rooms))
        self.assertEqual(world.sort_of(table(rooms[:18] + [b"\x00" * 81] * 2))[0], world.ROOMS)
        for name, data in (("too few rooms", table(rooms[:8] + [b"\x00" * 81] * 2)),
                           ("records of that length that are no rooms", table([b"\x00" * 81] * 20)),
                           ("an empty table", table([]))):
            with self.subTest(name):
                self.assertEqual(world.sort_of(data), ("", []))
        zones = [zone(key, 0.05, 0.05, key, -key) for key in range(1, 21)]
        self.assertEqual(world.sort_of(table(zones))[0], world.ZONES)

    def test_zones_that_are_not_read_are_named(self):
        zones, unread = world.zones_of([zone(3, 0.05, 0.05, 1, 2), struct.pack(">I", 99) + b"\x00" * 90, b"\x00"])
        self.assertEqual(zones, {3: (0.05, 0.05, 1, 2)})
        self.assertEqual(unread, [99, -1])

    def test_the_unit_is_checked_on_the_map_of_tamriel(self):
        world.check(charts(TAMRIEL))
        for name, maps in (("no Tamriel", charts((1, "a/b", (1, 1, 0, 0)))),
                           ("another width", charts((27, "tamriel/Tamriel", (2_000_000, 2_500_000, 0, -350_000))))):
            with self.subTest(name), self.assertRaises(SystemExit):
                world.check(maps)


class TestFinding(unittest.TestCase):

    LINES = (HEADING,
             line(78, 0x32, world.RECORDS, 0x900),              # the zones' older row
             line(79, 0x32, world.RECORDS + 1, 0x950, size=listing(13)),    # with three zones more
             line(5000, 0x32, 0x40005C61, 0x100, archive=0x26),  # the same number in another archive
             line(1295766, 0x32, world.RECORDS, 0x300),         # the zones' row that is read
             line(1295767, 0x32, world.RECORDS + 1, 0x350, size=listing(10)),
             line(1295798, 0x48, world.RECORDS, 0x500),
             line(110, 0x48, world.RECORDS, 0xA00),
             line(1296238, 0x12F, world.RECORDS, 0xB00),        # the rooms
             line(0, 0, world.RECORDS, 0xE),
             line(1295799, 0x48, world.RECORDS + 1, 0xC00, size=listing(7)),
             line(111, 0x48, world.RECORDS + 1, 0xC50, size=listing(9) + 1),    # a list of no whole count
             line(1296239, 0x12F, world.RECORDS + 1, 0xD00, size=listing(4)),
             "not a row of the table", "")

    def setUp(self):
        self.rows = world.archive_rows(self.LINES)
        self.zones = [zone(key, 0.05, 0.05, key, -key) for key in range(1, 11)]
        self.maps = [chart(*TAMRIEL), chart(5, "a/b", (10, 10, 0, 0), 27)]
        self.rooms = list(ROOMS)
        self.asked = []

    def test_the_rows_of_archive_0_in_the_order_they_lie_in_it(self):
        self.assertEqual([row.index for row in self.rows],
                         [0, 1295766, 1295767, 1295798, 78, 79, 110, 1296238, 1295799, 111, 1296239])
        self.assertEqual(self.rows[1], world.Row(1295766, 0x32, world.RECORDS, 0x300, 0x2C6B2))
        self.assertEqual(self.rows[2], world.Row(1295767, 0x32, world.LISTED, 0x350, 110))

    def test_how_many_records_each_copy_of_a_table_has(self):
        """By the row after its records, which lists them in 30 bytes and 8
        for each: the copy that is read first, then the one that is not."""
        self.assertEqual(world.copies(self.rows, 0x32), [10, 13])
        self.assertEqual(world.copies(self.rows, 0x48), [7, None])       # a list of 103 bytes tells no count
        self.assertEqual(world.copies(self.rows, 0x12F), [4])
        self.assertEqual(world.copies(self.rows, 0x99), [])
        self.assertEqual((world.LISTED, world.LIST_HEAD, world.LIST_EACH), (world.RECORDS + 1, 30, 8))
        # The row after the records is the list only when it is one of that table, and long enough
        rows = world.archive_rows((line(7, 0x32, world.RECORDS, 0x10), line(8, 0x33, world.LISTED, 0x20, size=38),
                                   line(20, 0x32, world.RECORDS, 0x30), line(21, 0x32, world.RECORDS, 0x40, size=38),
                                   line(30, 0x32, world.RECORDS, 0x50), line(31, 0x32, world.LISTED, 0x60, size=22),
                                   line(40, 0x32, world.RECORDS, 0x70), line(42, 0x32, world.LISTED, 0x80, size=38),
                                   line(50, 0x32, world.RECORDS, 0x90), line(51, 0x32, world.LISTED, 0xA0, size=30)))
        self.assertEqual(world.copies(rows, 0x32), [0, None, None, None, None, None])

    def test_the_report_of_the_copies(self):
        maps = [chart(*TAMRIEL), *(chart(key, "a/b", (10, 10, 0, 0), 27) for key in range(1, 7))]
        rooms = [room(key, 1, (key, key + 100, -key, 50)) for key in range(1, 5)]
        found = {world.ZONES: self.zones, world.MAPS: maps, world.ROOMS: rooms}
        _nothing, said = quiet(world.tell_copies, self.rows, found)
        self.assertEqual(said.splitlines(), [
            "the table of zones: 10 records read, and the client's copies of it have 10 and 13",
            "the table of maps: 7 records read, and the client's copies of it have 7 and a number it does not tell",
            "the table of rooms: 4 records read, and the client's copies of it have 4"])

    def test_rows_that_have_another_count_are_not_called_the_tables_copies(self):
        """A table found elsewhere in the archive: the rows at its last
        number are another table's."""
        found = {world.ZONES: self.zones[:9], world.MAPS: self.maps, world.ROOMS: self.rooms}
        self.assertEqual((len(self.maps), len(self.rooms)), (2, 2))
        _nothing, said = quiet(world.tell_copies, self.rows, found)
        ending = "): its copies were not counted"
        self.assertEqual(said.splitlines(), [
            "the table of zones: 9 records read, which no row at its last number, 0x32, has (10 and 13" + ending,
            "the table of maps: 2 records read, which no row at its last number, 0x48, has (7 and a number it does "
            + "not tell" + ending,
            "the table of rooms: 2 records read, which no row at its last number, 0x12f, has (4" + ending])
        _nothing, said = quiet(world.tell_copies, [], found)
        self.assertEqual(said.splitlines()[0],
                         "the table of zones: 9 records read, and no row is at its last number, 0x32")

    def test_a_table_s_place_is_counted_by_where_it_lies(self):
        """Not by its Index: the later row first."""
        self.assertEqual(world.counters(self.rows, 0x32), [1, 4])
        self.assertEqual(world.counters(self.rows, 0x48), [3, 6])
        self.assertEqual(world.counters(self.rows, 0x12F), [7])
        self.assertEqual(world.counters(self.rows, 0x99), [])

    def test_where_each_table_was_last_seen(self):
        self.assertEqual(world.LAST_SEEN, {world.ZONES: 0x32, world.MAPS: 0x48, world.ROOMS: 0x12F})

    def _one(self, files):
        def one(counter):
            self.asked.append(counter)
            return files.get(counter, [])
        return one

    def _never(self):
        self.fail("the whole archive was read")

    def test_each_table_where_it_was_last_seen(self):
        files = {1: [(1295766, table(self.zones))], 3: [(1295798, table(self.maps))],
                 7: [(1296238, table(self.rooms))]}
        found, _said = quiet(world.find_tables, self.rows, self._one(files), self._never)
        self.assertEqual(found, {world.ZONES: self.zones, world.MAPS: self.maps, world.ROOMS: self.rooms})
        self.assertEqual(self.asked, [1, 3, 7])

    def test_the_other_row_of_a_table_is_asked_for_when_the_first_cannot_be_read(self):
        files = {1: [(1295766, b"a file the extractor could not read")], 4: [(78, table(self.zones))],
                 3: [(1295798, table(self.maps))], 7: [(1296238, table(self.rooms))]}
        found, _said = quiet(world.find_tables, self.rows, self._one(files), self._never)
        self.assertEqual(found[world.ZONES], self.zones)
        self.assertEqual(self.asked, [1, 4, 3, 7])

    def test_a_table_that_has_moved_is_looked_for_in_the_whole_archive(self):
        files = {3: [(1295798, table(self.maps))], 7: [(1296238, table(self.rooms))]}
        archive = [(1295798, table(self.maps)), (7, b"another file"), (79, table([b"\x00" * 300] * 5)),
                   (1295767, table(self.zones)), (1296238, table(self.rooms))]
        found, said = quiet(world.find_tables, self.rows, self._one(files), lambda: iter(archive))
        self.assertEqual(found, {world.ZONES: self.zones, world.MAPS: self.maps, world.ROOMS: self.rooms})
        self.assertIn("the table of zones is not where it was", said)
        self.assertIn("the table of zones is number 0x32 now", said)
        self.assertNotIn("the table of maps is number", said)
        self.assertNotIn("the table of rooms is number", said)

    def test_the_table_of_rooms_that_has_moved(self):
        files = {1: [(1295766, table(self.zones))], 3: [(1295798, table(self.maps))],
                 7: [(1296238, table([b"\x00" * 81] * 5))]}
        archive = [(1295766, table(self.zones)), (110, table(self.rooms)), (1296238, table([b"\x00" * 81] * 5))]
        found, said = quiet(world.find_tables, self.rows, self._one(files), lambda: iter(archive))
        self.assertEqual(found, {world.ZONES: self.zones, world.MAPS: self.maps, world.ROOMS: self.rooms})
        self.assertIn("the table of rooms is not where it was", said)
        self.assertIn("the table of rooms is number 0x48 now: put that in LAST_SEEN", said)

    def test_every_table_gone_from_its_number(self):
        with mock.patch.object(world, "LAST_SEEN", {world.ZONES: 0x777, world.MAPS: 0x778, world.ROOMS: 0x779}):
            archive = [(1295766, table(self.zones)), (110, table(self.maps)), (1296238, table(self.rooms))]
            found, said = quiet(world.find_tables, self.rows, self._one({}), lambda: iter(archive))
        self.assertEqual(self.asked, [])
        self.assertEqual(found, {world.ZONES: self.zones, world.MAPS: self.maps, world.ROOMS: self.rooms})
        self.assertIn("the table of zones is number 0x32 now: put that in LAST_SEEN", said)
        self.assertIn("the table of maps is number 0x48 now: put that in LAST_SEEN", said)
        self.assertIn("the table of rooms is number 0x12f now: put that in LAST_SEEN", said)

    def test_no_such_table_or_two_of_them_stops_the_run(self):
        files = {3: [(1295798, table(self.maps))], 7: [(1296238, table(self.rooms))]}
        for name, archive in (("none", [(7, b"another file")]),
                              ("two", [(78, table(self.zones)), (1295766, table(self.zones))])):
            with self.subTest(name), self.assertRaises(SystemExit) as stopped:
                quiet(world.find_tables, self.rows, self._one(files), lambda archive=archive: iter(archive))
            self.assertIn("look like the table of zones", str(stopped.exception))
        files = {1: [(1295766, table(self.zones))], 3: [(1295798, table(self.maps))]}
        for name, archive in (("none", [(7, b"another file")]),
                              ("two", [(78, table(self.rooms)), (1296238, table(self.rooms))])):
            with self.subTest(name, table="rooms"), self.assertRaises(SystemExit) as stopped:
                quiet(world.find_tables, self.rows, self._one(files), lambda archive=archive: iter(archive))
            self.assertIn("look like the table of rooms", str(stopped.exception))

    def test_only_tables_of_a_sane_length_are_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "000"
            folder.mkdir()
            (folder / "12.EsoFileData").write_bytes(b"a table")
            (folder / "12_Uncompressed.EsoFileData").write_bytes(b"the same, unpacked")
            (folder / "13.EsoIdData").write_bytes(b"its index")
            (folder / "14.dat").write_bytes(b"unreadable")
            (folder / "15.EsoFileData").write_bytes(b"x" * 50)
            with mock.patch.object(world, "MAX_TABLE", 40):
                self.assertEqual(list(world.Client.tables(Path(tmp))), [(12, b"a table")])
            self.assertEqual(list(world.Client.tables(Path(tmp) / "none")), [])

    def test_the_client_s_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(world.client_version(Path(tmp)), "")
            stamp = Path(tmp) / "depot" / "_databuild" / "databuild.stamp"
            stamp.parent.mkdir(parents=True)
            stamp.write_text("4000.win.1234567.live.1234567\n2026/11/06:05:13:00\n12.1.7\n", encoding="utf-8")
            self.assertEqual(world.client_version(Path(tmp)), "eso.live.12.1.7")
            stamp.write_text("4000.win.1234567.pts.1234567\r\n2026/11/06:05:13:00\r\n12.2.0\r\n", encoding="utf-8")
            self.assertEqual(world.client_version(Path(tmp)), "eso.pts.12.2.0")
            for text in ("", "one line", "4000.win.1.live.1\ndate\nnot.a.version\n", "a.b\ndate\n12.1.7\n",
                         "4000.win.1.9.1\ndate\n12.1.7\n"):
                with self.subTest(text):
                    stamp.write_text(text, encoding="utf-8")
                    self.assertEqual(world.client_version(Path(tmp)), "")


class TestFile(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "client" / "map_world.json"
        self.rows = world.rows_of({1196: (0.05, 0.05, 1_010_112, 15_931), 2: (1.0, 1.0, 0, 0)},
                                  charts((1805, "a/b", (5901, 5901, 1_012_332, 17_695)), TAMRIEL),
                                  {1806: (18_100, None), 1808: (None, 11_100)},
                                  {40: ROOM_ROWS[4], 3: ROOM_ROWS[3]})

    def test_what_the_file_holds(self):
        world.write(self.path, self.rows, "eso.live.12.1.7", "2026-12-28")
        self.assertEqual(world.read(self.path), {
            "generated": "2026-12-28", "client": "eso.live.12.1.7",
            "zones": {"2": [1.0, 1.0, 0, 0], "1196": [0.05, 0.05, 1_010_112, 15_931]},
            "maps": {"27": [2_500_000, 2_500_000, 0, -350_000], "1805": [5901, 5901, 1_012_332, 17_695]},
            "floors": {"1806": [18_100, None], "1808": [None, 11_100]},
            "rooms": {"3": [1, 1, 100, 300, -50, 900, 0, 2500, 5000, -6000, 1.25, 0.5],
                      "40": [2, 0, 0, 1000, 0, 1000, 0, 0, -400, 400, 2.0, 2.0]}})

    def test_a_line_for_each_row_sorted_by_id(self):
        world.write(self.path, self.rows, "eso.live.12.1.7", "2026-12-28")
        self.assertEqual(self.path.read_bytes().decode().split("\n"), [
            "{", '"generated":"2026-12-28",', '"client":"eso.live.12.1.7",',
            '"zones":{', '"2":[1.0,1.0,0,0],', '"1196":[0.05,0.05,1010112,15931]', "},",
            '"maps":{', '"27":[2500000,2500000,0,-350000],', '"1805":[5901,5901,1012332,17695]', "},",
            '"floors":{', '"1806":[18100,null],', '"1808":[null,11100]', "},",
            '"rooms":{', '"3":[1,1,100,300,-50,900,0,2500,5000,-6000,1.25,0.5],',
            '"40":[2,0,0,1000,0,1000,0,0,-400,400,2.0,2.0]', "}", "}", ""])
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_a_file_with_no_rows(self):
        world.write(self.path, world.rows_of({}, {}, {}), "", "")
        self.assertEqual(world.read(self.path),
                         {"generated": "", "client": "", "zones": {}, "maps": {}, "floors": {}, "rooms": {}})
        self.assertEqual(world.rows_of({}, {}, {}, {}), world.rows_of({}, {}, {}))

    def test_a_file_that_is_not_there_or_not_the_script_s(self):
        self.assertEqual(world.read(self.path), {})
        self.path.parent.mkdir(parents=True)
        for text in ("", "{", "[1, 2]", '"text"'):
            with self.subTest(text):
                self.path.write_text(text, encoding="utf-8")
                self.assertEqual(world.read(self.path), {})

    def test_the_shipped_file_is_what_the_script_writes(self):
        """Byte for byte but for the line endings git gives it, so a run
        that finds nothing new leaves no change to commit."""
        data = world.read(SHIPPED)
        self.assertEqual(sorted(data), ["client", "floors", "generated", "maps", "rooms", "zones"])
        world.write(self.path, {name: data[name] for name in ("zones", "maps", "floors", "rooms")},
                    data["client"], data["generated"])
        self.assertEqual(self.path.read_bytes(), SHIPPED.read_bytes().replace(b"\r\n", b"\n"))

    def test_the_shipped_file_s_rooms_are_what_the_script_keeps(self):
        """Each is of a zone of the file and names no map or one of the
        file's, has a box with a size, and scales a record's may have."""
        data = world.read(SHIPPED)
        rooms = {int(key): tuple(row) for key, row in data["rooms"].items()}
        zones = {int(key): tuple(row) for key, row in data["zones"].items()}
        maps = {int(key): row for key, row in data["maps"].items()}
        self.assertEqual(world.rooms_kept(rooms, zones, maps), (rooms, []))
        for key, row in rooms.items():
            self.assertEqual(len(row), 12, key)
            self.assertTrue(all(world.ROOM_SCALES[0] <= scale <= world.ROOM_SCALES[1] for scale in row[10:]), key)
            self.assertEqual((world.short(row[10]), world.short(row[11])), row[10:], key)

    def test_the_shipped_file_has_the_script_s_floors(self):
        data = world.read(SHIPPED)
        self.assertEqual(data["floors"], {str(key): list(band) for key, band in world.FLOORS.items()})
        self.assertEqual(data["maps"][str(world.TAMRIEL)], list(world.TAMRIEL_ROW))
        self.assertRegex(data["client"], r"^eso\.live\.\d+\.\d+\.\d+$")
        self.assertRegex(data["generated"], r"^\d{4}-\d\d-\d\d$")


class TestFloors(unittest.TestCase):

    def test_a_floor_has_a_bottom_below_its_top(self):
        for key, (low, high) in world.FLOORS.items():
            with self.subTest(key):
                self.assertIsInstance(key, int)
                self.assertTrue(low is None or high is None or low < high)
                self.assertFalse(low is None and high is None)

    # The maps of each room that has floors, from the top down
    ROOMS = ((1806, 1807, 1808),    # Kyne's Aegis, Lord Falgravn
             (2183, 2184))          # Dreadsail Reef, the Reef Guardian

    def test_the_floors_of_one_room_leave_no_height_out_and_share_none(self):
        """Where one floor ends the next begins, and the top and the bottom
        have no end."""
        self.assertEqual(sorted(world.FLOORS), sorted(key for room in self.ROOMS for key in room))
        for room in self.ROOMS:
            with self.subTest(room):
                floors = [world.FLOORS[key] for key in room]
                self.assertEqual((floors[0][1], floors[-1][0]), (None, None))
                for upper, lower in itertools.pairwise(floors):
                    self.assertEqual(upper[0], lower[1])
                    self.assertIsNotNone(upper[0])

    def test_where_the_floors_are_cut(self):
        """Half way between the heights measured in Lord Falgravn's room,
        and under the Reef Guardian's at the line the module gives."""
        self.assertEqual(world.FLOORS, {1806: (18_100, None), 1807: (11_100, 18_100), 1808: (None, 11_100),
                                        2183: (37_000, None), 2184: (None, 37_000)})


class TestPairs(unittest.TestCase):

    def test_the_part_of_the_smaller_map_that_lies_on_the_other(self):
        self.assertEqual(world.shared((10, 10, 0, 0), (10, 10, 0, 0)), 1.0)
        self.assertEqual(world.shared((10, 10, 0, 0), (10, 10, 5, 0)), 0.5)
        self.assertEqual(world.shared((10, 10, 0, 0), (4, 4, 2, 2)), 1.0)
        self.assertEqual(world.shared((10, 10, 0, 0), (10, 10, 10, 0)), 0.0)
        self.assertEqual(world.shared((10, 10, 0, 0), (10, 10, 50, 50)), 0.0)
        self.assertEqual(world.shared((10, 20, -5, -5), (10, 10, -5, 5)), 1.0)

    def test_maps_that_lie_over_one_another(self):
        maps = charts(
            (1, "z/main", (1000, 1000, 0, 0), 27),
            (2, "z/floor1", (100, 100, 200, 200), 1),       # three floors of one room
            (3, "z/floor2", (110, 110, 195, 195), 1),
            (4, "z/floor3", (120, 120, 190, 190), 1),
            (5, "z/room", (40, 40, 220, 220), 1),           # a small map of a room on floor 1
            (6, "z/next", (100, 100, 300, 200), 1),         # a neighbour that only touches floor 1
            (7, "z/FLOOR1", (100, 100, 200, 200), 1),       # floor 1 again under another id
            (8, "z/half", (100, 100, 250, 200), 1),         # half on floor 1
            (9, "z/elsewhere", (100, 100, 200, 200), 50),   # the same square under another parent
            (10, "z/nosize", (0, 0, 200, 200), 1),
            (11, "z/whole", (900, 990, 50, 5), 1),          # nearly all of its parent
        )
        self.assertEqual(world.lying_over(maps), [(1, 11), (2, 3), (2, 4), (3, 4), (3, 7), (4, 7)])

    def test_no_maps_no_pairs(self):
        self.assertEqual(world.lying_over({}), [])
        self.assertEqual(world.lying_over(charts(TAMRIEL)), [])


class TestReport(unittest.TestCase):

    MAPS = (TAMRIEL, (1, "z/main", (1000, 1000, 0, 0), 27), (2, "z/floor1", (100, 100, 200, 200), 1),
            (3, "z/floor2", (110, 110, 195, 195), 1), (4, "z/nosize", (0, 0, 0, 0), 1), *FLOOR_MAPS)

    def _told(self, maps, before=None, unread=(), **more):
        return quiet(world.tell, {1: (1.0, 1.0, 0, 0)}, list(unread), charts(*maps), before or {}, "eso.live.1.2.3",
                     **more)

    def _before(self, maps):
        return world.rows_of({}, charts(*maps), {})

    def test_a_first_run(self):
        look, said = self._told(self.MAPS)
        self.assertFalse(look)
        self.assertIn(f"1 zones and {len(self.MAPS)} maps in the client eso.live.1.2.3\n", said)
        self.assertIn("1 maps have no size and are unknown to the app, ids:\n  4\n", said)
        self.assertIn("1 pairs of maps lie over one another and have no floors, 0 of them with a map that is new "
                      "or has moved (--pairs lists them all)\n", said)
        self.assertNotIn("z/floor1", said)

    def test_floors_that_have_their_rows_are_not_reported(self):
        """The maps of FLOORS lie on one another here, as those of one room
        do in the client, and are no pair that wants looking at."""
        self.assertEqual(len(world.lying_over(charts(*FLOOR_MAPS))), len(FLOOR_MAPS) * (len(FLOOR_MAPS) - 1) // 2)
        self.assertGreaterEqual(len(FLOOR_MAPS), 3)
        _look, said = self._told(self.MAPS, every_pair=True)
        self.assertIn("1 pairs of maps lie over one another and have no floors:\n  2/3  z/floor1 | z/floor2\n", said)
        self.assertNotIn("made/floor", said)

    def test_a_run_that_finds_nothing_new(self):
        look, said = self._told(self.MAPS, self._before(self.MAPS))
        self.assertFalse(look)
        self.assertIn("maps in the client eso.live.1.2.3: 0 maps new or moved, 0 gone\n", said)
        self.assertIn("0 of them with a map that is new or has moved (--pairs lists them all)", said)

    def test_a_pair_with_a_map_that_is_new_or_has_moved_is_listed(self):
        before = self._before([*(row for row in self.MAPS if row[0] != 3), (99, "z/old", (5, 5, 0, 0), 1)])
        _look, said = self._told(self.MAPS, before)
        self.assertIn(": 1 maps new or moved, 1 gone\n", said)
        self.assertIn("1 pairs of maps lie over one another and have no floors, 1 of them with a map that is new "
                      "or has moved:\n  2/3  z/floor1 | z/floor2\n", said)
        moved = self._before([(3, "z/floor2", (110, 110, 196, 195), 1) if row[0] == 3 else row for row in self.MAPS])
        self.assertIn("  2/3  z/floor1 | z/floor2\n", self._told(self.MAPS, moved)[1])

    def test_somebody_has_to_look(self):
        look, said = self._told(self.MAPS, unread=[40, 7])
        self.assertTrue(look)
        self.assertIn("2 zone records could not be read, ids:\n  7, 40\n", said)
        look, said = self._told(self.MAPS[:-1])
        self.assertTrue(look)
        self.assertIn(f"1 maps have a line in FLOORS and are not in the client, ids:\n  {FLOOR_MAPS[-1][0]}\n", said)

    def _rooms_told(self, kept, before=None, unread=(), lost=(), more=0):
        """*more* rooms are in the client and go into no file."""
        rooms = {**kept, **{1000 + key: ROOM_ROWS[4] for key in range(more)}}
        return quiet(world.tell_rooms, rooms, kept, list(unread), list(lost),
                     world.rows_of({}, {}, {}, before) if before is not None else {})

    def test_the_rooms_of_a_first_run(self):
        look, said = self._rooms_told(ROOM_ROWS, more=3)
        self.assertFalse(look)
        self.assertEqual(said, "5 rooms in the client, 2 of them with a zone and a box, 1 with a map of their own\n")
        self.assertEqual(self._rooms_told(ROOM_ROWS, before={}, more=3)[1], said)   # a file with no rooms yet

    def test_the_rooms_of_a_run_that_finds_nothing_new(self):
        look, said = self._rooms_told(ROOM_ROWS, ROOM_ROWS)
        self.assertFalse(look)
        self.assertEqual(said, "2 rooms in the client, 2 of them with a zone and a box, 1 with a map of their own"
                               ": 0 rooms new or changed, 0 gone\n")

    def test_rooms_that_are_new_have_changed_or_have_gone(self):
        before = {3: (*ROOM_ROWS[3][:-1], 0.75), 9: ROOM_ROWS[4], 10: ROOM_ROWS[4]}
        _look, said = self._rooms_told(ROOM_ROWS, before)
        self.assertIn(": 2 rooms new or changed, 2 gone\n", said)

    def test_somebody_has_to_look_at_the_rooms(self):
        look, said = self._rooms_told(ROOM_ROWS, unread=[40, 7])
        self.assertTrue(look)
        self.assertIn("4 rooms in the client, 2 of them with a zone and a box", said)
        self.assertIn("2 room records could not be read, ids:\n  7, 40\n", said)
        look, said = self._rooms_told(ROOM_ROWS, lost=[12, 5], more=2)
        self.assertTrue(look)
        self.assertIn("2 rooms have a zone or a map that is not in the client and are left out, ids:\n  5, 12\n", said)


class FakeClient:
    """The installed game, for main(): its tables where they were last seen."""

    zones = tuple(zone(key, 0.05, 0.05, key, -key) for key in range(1, 11))
    maps = (TAMRIEL, (1, "z/main", (1000, 1000, 0, 0), 27), *FLOOR_MAPS)
    rooms = (*ROOMS, room(5, 0, (0, 10, 0, 10)), room(6, 1, (5, 5, 0, 10)))    # of no zone, and with no width

    def __init__(self, exe, mnf, temp):
        self.rows = world.archive_rows(TestFinding.LINES)

    def one(self, counter):
        return {1: [(1295766, table(self.zones))],
                3: [(1295798, table([chart(*row) for row in self.maps]))],
                7: [(1296238, table(self.rooms))]}.get(counter, [])

    def everything(self):
        raise AssertionError("the whole archive was read")


class TestRun(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name) / "game"
        stamp = self.game / "depot" / "_databuild" / "databuild.stamp"
        stamp.parent.mkdir(parents=True)
        stamp.write_text("4000.win.1234567.live.1234567\n2026/11/06:05:13:00\n12.1.7\n", encoding="utf-8")
        self.out = Path(tmp.name) / "out" / "map_world.json"
        for name, value in (("find_extractor", lambda given: Path("extractor.exe")),
                            ("find_eso_dir", lambda given: self.game)):
            patch = mock.patch.object(world.icons, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def _run(self, client=FakeClient, *args):
        with mock.patch.object(world, "Client", client):
            return quiet(world.main, ["--out", str(self.out), *args])

    def test_a_run_writes_the_file(self):
        code, said = self._run()
        self.assertEqual(code, 0, said)
        data = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(data["client"], "eso.live.12.1.7")
        self.assertRegex(data["generated"], r"^\d{4}-\d\d-\d\d$")
        self.assertEqual(data["zones"]["10"], [0.05, 0.05, 10, -10])
        self.assertEqual(len(data["zones"]), 10)
        self.assertEqual(data["maps"]["27"], list(world.TAMRIEL_ROW))
        self.assertEqual(data["floors"], {str(key): list(band) for key, band in world.FLOORS.items()})
        self.assertEqual(len(FakeClient.maps), 2 + len(world.FLOORS))
        self.assertIn(f"10 zones and {len(FakeClient.maps)} maps in the client eso.live.12.1.7\n", said)
        self.assertEqual(data["rooms"], {str(key): list(row) for key, row in ROOM_ROWS.items()})
        self.assertIn("4 rooms in the client, 2 of them with a zone and a box, 1 with a map of their own\n", said)
        self.assertEqual(list(data), ["generated", "client", "zones", "maps", "floors", "rooms"])
        # The copy of each table that is not read is counted next to the one that is
        self.assertIn("the table of zones: 10 records read, and the client's copies of it have 10 and 13\n", said)
        self.assertIn("the table of maps: 7 records read, and the client's copies of it have 7 and a number", said)
        self.assertIn("the table of rooms: 4 records read, and the client's copies of it have 4\n", said)

    def test_a_run_that_finds_nothing_new_leaves_the_file_as_it_is(self):
        self._run()
        text = self.out.read_text(encoding="utf-8").replace(
            json.loads(self.out.read_text(encoding="utf-8"))["generated"], "2001-02-03")
        self.out.write_text(text, encoding="utf-8", newline="\n")
        code, said = self._run()
        self.assertEqual(code, 0, said)
        self.assertEqual(self.out.read_text(encoding="utf-8"), text)
        self.assertIn("0 maps new or moved, 0 gone", said)
        self.assertIn("0 rooms new or changed, 0 gone", said)

    def test_a_file_from_before_the_rooms_gets_them_and_a_new_date(self):
        self._run()
        data = json.loads(self.out.read_text(encoding="utf-8"))
        data["generated"] = "2001-02-03"
        del data["rooms"]
        self.out.write_text(json.dumps(data), encoding="utf-8")
        code, said = self._run()
        self.assertEqual(code, 0, said)
        after = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertNotEqual(after["generated"], "2001-02-03")
        self.assertEqual(sorted(after["rooms"]), ["3", "4"])
        self.assertEqual({name: after[name] for name in ("zones", "maps", "floors")},
                         {name: data[name] for name in ("zones", "maps", "floors")})

    def test_a_room_that_changed_gives_the_file_a_new_date(self):
        self._run()
        data = json.loads(self.out.read_text(encoding="utf-8"))
        data["generated"] = "2001-02-03"
        data["rooms"]["4"][8] = -401
        data["rooms"]["77"] = data["rooms"]["4"]
        self.out.write_text(json.dumps(data), encoding="utf-8")
        code, said = self._run()
        self.assertEqual(code, 0, said)
        after = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertNotEqual(after["generated"], "2001-02-03")
        self.assertEqual(after["rooms"], {str(key): list(row) for key, row in ROOM_ROWS.items()})
        self.assertIn("1 rooms new or changed, 1 gone", said)

    def test_a_room_of_a_map_that_is_not_in_the_client_is_left_out_and_said(self):
        class Lost(FakeClient):     # ten more rooms of no zone: nine records in ten have to be rooms
            rooms = (*FakeClient.rooms, *(room(100 + key, 0, (0, 10, 0, 10)) for key in range(10)),
                     room(8, 1, (0, 10, 0, 10), 999), struct.pack(">I", 9) + b"\x00" * 77)
        code, said = self._run(Lost)
        self.assertEqual(code, 1)
        self.assertIn("16 rooms in the client, 2 of them with a zone and a box", said)
        self.assertIn("1 room records could not be read, ids:\n  9\n", said)
        self.assertIn("1 rooms have a zone or a map that is not in the client and are left out, ids:\n  8\n", said)
        self.assertEqual(sorted(json.loads(self.out.read_text(encoding="utf-8"))["rooms"]), ["3", "4"])

    def test_a_client_with_no_table_of_rooms_writes_nothing(self):
        class Without(FakeClient):
            rooms = ()

            def everything(self):
                return iter([(1295766, table(self.zones))])
        with self.assertRaises(SystemExit) as stopped:
            self._run(Without)
        self.assertIn("0 tables in the archive look like the table of rooms", str(stopped.exception))
        self.assertFalse(self.out.exists())

    def test_a_row_that_changed_gives_the_file_a_new_date(self):
        self._run()
        data = json.loads(self.out.read_text(encoding="utf-8"))
        data["generated"] = "2001-02-03"
        data["maps"]["1"] = [999, 1000, 0, 0]
        self.out.write_text(json.dumps(data), encoding="utf-8")
        code, said = self._run()
        self.assertEqual(code, 0, said)
        after = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertNotEqual(after["generated"], "2001-02-03")
        self.assertEqual(after["maps"]["1"], [1000, 1000, 0, 0])
        self.assertIn("1 maps new or moved, 0 gone", said)

    def test_a_floor_whose_map_has_gone_is_left_out_and_said(self):
        class Fewer(FakeClient):
            maps = FakeClient.maps[:-1]
        code, said = self._run(Fewer)
        self.assertEqual(code, 1)
        self.assertIn("maps have a line in FLOORS and are not in the client", said)
        self.assertEqual(sorted(json.loads(self.out.read_text(encoding="utf-8"))["floors"]),
                         [str(row[0]) for row in FLOOR_MAPS[:-1]])

    def test_a_client_in_another_unit_writes_nothing(self):
        class Other(FakeClient):
            maps = ((27, "tamriel/Tamriel", (1_000_000, 1_000_000, 0, 0), 0),)
        with self.assertRaises(SystemExit) as stopped:
            self._run(Other)
        self.assertIn("the tables' unit has changed", str(stopped.exception))
        self.assertFalse(self.out.exists())

    def test_the_client_s_version_is_kept_when_the_client_does_not_tell(self):
        self._run()
        (self.game / "depot" / "_databuild" / "databuild.stamp").unlink()
        self._run()
        self.assertEqual(json.loads(self.out.read_text(encoding="utf-8"))["client"], "eso.live.12.1.7")


if __name__ == "__main__":
    unittest.main()
