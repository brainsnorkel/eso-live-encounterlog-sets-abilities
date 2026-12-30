#!/usr/bin/env python3
"""The raid addons' markers on the positions canvas (gui.positions_markers),
the part that needs no window: which of a fight's markers lie on a map and how
large, what a marker of nonsense becomes, a text as it is drawn, what a Layer
keeps and counts, and the colours' rule.

The world is a made-up one: a table of map_world's shape with rows of its own,
read by map_world as the app's is. Every marker, name and number is made up."""

import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import addon_markers as am
import map_world
from addon_markers import Marker

try:
    from gui import positions_markers as pm
    HAVE_QT = True
except ImportError:    # no PySide6
    pm, HAVE_QT = None, False

ZONE, OTHER_ZONE, NO_ZONE = 9001, 9002, 9009
MAP, LONG, LOWER, UPPER, NO_MAP = 77, 79, 81, 82, 99
# The centimetre of both zones is the table's unit. Map 77 is 100 m square
# from the world's (0, 0), so a share of it is the position / 10,000; map 79
# is 200 m by 100 m; maps 81 and 82 are two floors of one room, the upper one
# from a height of 1,000
WORLD = {
    "zones": {"9001": [1.0, 1.0, 0, 0], "9002": [1.0, 1.0, 0, 0]},
    "maps": {"77": [10_000, 10_000, 0, 0], "79": [20_000, 10_000, 0, 0],
             "81": [10_000, 10_000, 0, 0], "82": [10_000, 10_000, 0, 0]},
    "floors": {"81": [None, 1000], "82": [1000, None]},
    "rooms": {},
}
RED, BLUE = (200, 30, 30, 255), (30, 60, 220, 255)


def made_world(case, table=None) -> None:
    """For the length of the test *case*, map_world reads the made-up table
    (WORLD, or *table*) and not the app's."""
    folder = tempfile.TemporaryDirectory()
    case.addCleanup(folder.cleanup)
    path = Path(folder.name) / "map_world.json"
    path.write_text(json.dumps(WORLD if table is None else table), encoding="utf-8")
    patch = mock.patch.object(map_world, "world_file", lambda: path)
    patch.start()
    case.addCleanup(patch.stop)
    map_world._read.cache_clear()
    case.addCleanup(map_world._read.cache_clear)


def icon(x, y, shape=am.CIRCLE, rgba=RED, text="", size=1000.0, flat=False, picture="", source=am.ELMS,
         height=0.0, zone=ZONE, turn=0.0):
    """A marker at the share (x, y) of map 77."""
    return Marker(source, zone, am.ICON, x * 10_000, height, y * 10_000, size_cm=size, flat=flat,
                  shape=shape, rgba=rgba, text=text, picture=picture, turn=turn)


def line(first, last, rgba=RED, width=100.0, heights=(0.0, 0.0), zone=ZONE):
    """A line between two shares of map 77."""
    return Marker(am.BREADCRUMBS, zone, am.LINE, first[0] * 10_000, heights[0], first[1] * 10_000,
                  end=(last[0] * 10_000, heights[1], last[1] * 10_000), size_cm=width, flat=True, rgba=rgba)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class WorldTestCase(unittest.TestCase):

    def setUp(self):
        made_world(self)

    def assertNear(self, found, wanted, places=9):
        self.assertEqual(len(found), len(wanted))
        for one, other in zip(found, wanted):
            self.assertAlmostEqual(one, other, places=places)


class TestWhere(WorldTestCase):

    def test_an_icon_where_the_world_puts_it_and_as_wide_as_it_is(self):
        """2,500 cm east and 7,500 south on a map of 100 m is a quarter
        across and three quarters down; 2 m wide is a fiftieth of it."""
        marker = Marker(am.ELMS, ZONE, am.ICON, 2500.0, 40.0, 7500.0, size_cm=200.0, shape=am.SQUARE,
                        rgba=BLUE, text="3")
        (spot,) = pm.spots([marker], ZONE, MAP)
        self.assertNear((spot.x, spot.y, spot.x2, spot.y2), (0.25, 0.75, 0.25, 0.75))
        self.assertNear((spot.wide, spot.high, spot.size), (0.02, 0.02, 0.02))
        self.assertEqual((spot.source, spot.kind, spot.shape, spot.rgba, spot.text, spot.picture, spot.lies),
                         (am.ELMS, am.ICON, am.SQUARE, BLUE, "3", "", False))

    def test_a_map_that_is_not_square(self):
        """On a map of 200 m by 100 m a marker of 2 m is a hundredth of the
        width and a fiftieth of the height."""
        (spot,) = pm.spots([Marker(am.ELMS, ZONE, am.ICON, 5000.0, 0.0, 5000.0, size_cm=200.0)], ZONE, LONG)
        self.assertNear((spot.x, spot.y), (0.25, 0.5))
        self.assertNear((spot.wide, spot.high), (0.01, 0.02))
        self.assertAlmostEqual(spot.size, math.sqrt(0.01 * 0.02))

    def test_the_map_s_id_and_the_zone_s_as_the_log_writes_them(self):
        """MapFrame.map_id and a fight's zone id are text."""
        marker = icon(0.5, 0.5)
        self.assertEqual(pm.spots([marker], "9001", "77"), pm.spots([marker], ZONE, MAP))
        self.assertEqual(len(pm.spots([marker], "9001", "77")), 1)

    def test_off_the_map_is_not_drawn(self):
        for x, y in ((1.2, 0.5), (-0.01, 0.5), (0.5, 1.001), (0.5, -3.0), (40.0, 40.0)):
            with self.subTest(x=x, y=y):
                self.assertEqual(pm.spots([icon(x, y)], ZONE, MAP), ())
        self.assertEqual(len(pm.spots([icon(0.0, 1.0), icon(0.999, 0.001)], ZONE, MAP)), 2)

    def test_an_icon_is_on_the_floor_it_is_as_high_as(self):
        low, high = icon(0.5, 0.5, height=400.0), icon(0.5, 0.5, height=1500.0)
        self.assertEqual([spot.rgba for spot in pm.spots([low, high], ZONE, LOWER)], [RED])
        self.assertEqual(len(pm.spots([low], ZONE, LOWER)), 1)
        self.assertEqual(pm.spots([high], ZONE, LOWER), ())
        self.assertEqual(pm.spots([low], ZONE, UPPER), ())
        self.assertEqual(len(pm.spots([high], ZONE, UPPER)), 1)
        # A map that lies over no other has every height
        self.assertEqual(len(pm.spots([low, high], ZONE, MAP)), 2)

    def test_a_map_or_a_zone_the_table_does_not_have(self):
        """A moment on a map the log did not name has an id of none."""
        marker = icon(0.5, 0.5)
        for zone, chart in ((ZONE, NO_MAP), (NO_ZONE, MAP), (ZONE, None), (ZONE, ""), (None, MAP),
                            (ZONE, "seventy"), ("", MAP), (9001.0, MAP)):
            with self.subTest(zone=zone, chart=chart):
                self.assertEqual(pm.spots([marker], zone, chart), ())

    def test_a_marker_of_another_zone_is_left_out(self):
        here, there = icon(0.5, 0.5), icon(0.5, 0.5, zone=OTHER_ZONE)
        self.assertEqual(len(pm.spots([here, there], ZONE, MAP)), 1)
        self.assertEqual(len(pm.spots([here, there], OTHER_ZONE, MAP)), 1)

    def test_what_lies_and_what_stands(self):
        found = pm.spots([icon(0.5, 0.5), icon(0.5, 0.5, flat=True), icon(0.5, 0.5, shape=am.RING),
                          line((0.2, 0.2), (0.4, 0.4))], ZONE, MAP)
        self.assertEqual([spot.lies for spot in found], [False, True, True, True])

    def test_the_source_the_caller_names(self):
        marker = icon(0.5, 0.5, source=am.CRUTCH)
        self.assertEqual(pm.spots([marker], ZONE, MAP)[0].source, am.CRUTCH)
        self.assertEqual(pm.spots([marker], ZONE, MAP, am.M0R)[0].source, am.M0R)


class TestLines(WorldTestCase):

    def test_a_line_on_the_map(self):
        (spot,) = pm.spots([line((0.2, 0.3), (0.6, 0.9), BLUE, width=50.0)], ZONE, MAP)
        self.assertNear((spot.x, spot.y, spot.x2, spot.y2), (0.2, 0.3, 0.6, 0.9))
        self.assertNear((spot.wide, spot.high), (0.005, 0.005))
        self.assertEqual((spot.kind, spot.lies, spot.shape, spot.rgba, spot.text), (am.LINE, True, am.NONE, BLUE, ""))

    def test_a_line_with_some_part_on_the_map_is_drawn_and_one_with_none_is_not(self):
        # One end outside, and both ends outside with the middle inside
        self.assertEqual(len(pm.spots([line((0.5, 0.5), (1.5, 0.5)), line((-0.5, 0.5), (1.5, 0.5)),
                                       line((-0.2, 0.3), (0.3, -0.2))], ZONE, MAP)), 3)
        # Wholly outside: beside the map, and past a corner
        self.assertEqual(pm.spots([line((1.2, 0.1), (1.2, 0.9)), line((-0.3, 0.2), (0.2, -0.3)),
                                   line((1.5, 1.5), (3.0, 3.0))], ZONE, MAP), ())

    def test_a_long_line_is_cut_a_map_side_past_the_edges(self):
        (spot,) = pm.spots([line((-10.0, 0.5), (30.0, 0.5))], ZONE, MAP)
        self.assertNear((spot.x, spot.y, spot.x2, spot.y2), (-pm.REACH, 0.5, 1.0 + pm.REACH, 0.5))
        (spot,) = pm.spots([line((0.5, 0.5), (0.5, -40.0))], ZONE, MAP)
        self.assertNear((spot.x, spot.y, spot.x2, spot.y2), (0.5, 0.5, 0.5, -pm.REACH))

    def test_both_ends_of_a_line_are_on_the_floor(self):
        ends = ((0.2, 0.2), (0.8, 0.8))
        on_lower = line(*ends, heights=(100.0, 900.0))
        through = line(*ends, heights=(100.0, 1500.0))
        on_upper = line(*ends, heights=(1000.0, 1500.0))
        self.assertEqual(len(pm.spots([on_lower, through, on_upper], ZONE, LOWER)), 1)
        self.assertEqual(len(pm.spots([on_lower], ZONE, LOWER)), 1)
        self.assertEqual(len(pm.spots([on_upper], ZONE, UPPER)), 1)
        self.assertEqual(pm.spots([through], ZONE, UPPER), ())
        self.assertEqual(pm.spots([through], ZONE, LOWER), ())

    def test_a_line_with_no_other_end(self):
        for end in (None, (1.0, 2.0), "there", [1.0, 2.0, 3.0], (1.0, None, 3.0), (math.nan, 0.0, 5000.0),
                    (math.inf, 0.0, 5000.0)):
            with self.subTest(end=end):
                marker = Marker(am.BREADCRUMBS, ZONE, am.LINE, 5000.0, 0.0, 5000.0, end=end)
                self.assertEqual(pm.spots([marker], ZONE, MAP), ())


class TestClipped(unittest.TestCase):

    @unittest.skipUnless(HAVE_QT, "PySide6 not installed")
    def test_the_part_of_a_line_in_a_square(self):
        cut = pm.clipped
        self.assertEqual(cut((0.2, 0.3), (0.8, 0.9), 0.0, 1.0), ((0.2, 0.3), (0.8, 0.9)))
        self.assertEqual(cut((-1.0, 0.5), (3.0, 0.5), 0.0, 1.0), ((0.0, 0.5), (1.0, 0.5)))
        self.assertEqual(cut((0.5, 2.0), (0.5, -2.0), 0.0, 1.0), ((0.5, 1.0), (0.5, 0.0)))
        (ax, ay), (bx, by) = cut((-0.5, 0.0), (0.5, 1.0), 0.0, 1.0)
        self.assertEqual((ax, ay, bx, by), (0.0, 0.5, 0.5, 1.0))
        self.assertIsNone(cut((1.5, 0.0), (1.5, 1.0), 0.0, 1.0))
        self.assertIsNone(cut((-0.3, 0.2), (0.2, -0.3), 0.0, 1.0))
        self.assertIsNone(cut((2.0, 2.0), (3.0, 3.0), 0.0, 1.0))
        # A line with no length is a point: kept inside, none outside
        self.assertEqual(cut((0.5, 0.5), (0.5, 0.5), 0.0, 1.0), ((0.5, 0.5), (0.5, 0.5)))
        self.assertIsNone(cut((1.5, 0.5), (1.5, 0.5), 0.0, 1.0))


class TestNonsense(WorldTestCase):
    """A saved-variables file is whatever its addon, or anyone, wrote."""

    def test_a_place_that_is_no_number_is_no_marker(self):
        for x, y, z in ((math.nan, 0.0, 5000.0), (5000.0, math.nan, 5000.0), (5000.0, 0.0, math.inf),
                        (-math.inf, 0.0, 5000.0), ("5000", 0.0, 5000.0), (None, 0.0, 5000.0), (1e300, 0.0, 5000.0)):
            with self.subTest(x=x, y=y, z=z):
                self.assertEqual(pm.spots([Marker(am.ELMS, ZONE, am.ICON, x, y, z)], ZONE, MAP), ())

    def test_a_size_that_is_none_is_the_least_and_a_huge_one_the_most(self):
        for size in (math.nan, -5.0, 0, None, "wide", True, -math.inf):
            with self.subTest(size=size):
                (spot,) = pm.spots([icon(0.5, 0.5, size=size)], ZONE, MAP)
                self.assertEqual((spot.wide, spot.high), (0.0, 0.0))
        for size in (1e30, math.inf, pm.MOST_CM * 2):
            with self.subTest(size=size):
                (spot,) = pm.spots([icon(0.5, 0.5, size=size)], ZONE, MAP)
                self.assertNear((spot.wide, spot.high), (1.0, 1.0))      # MOST_CM is this map's 100 m

    def test_a_colour_that_is_none_is_white_and_one_out_of_range_is_brought_in(self):
        for rgba in (None, "red", (1, 2, 3), (1, 2, 3, 4, 5), (math.nan, 0, 0, 255), ("255", 0, 0, 255), 7):
            with self.subTest(rgba=rgba):
                (spot,) = pm.spots([icon(0.5, 0.5, rgba=rgba)], ZONE, MAP)
                self.assertEqual(spot.rgba, am.WHITE)
        (spot,) = pm.spots([icon(0.5, 0.5, rgba=(300, -4, 12.9, 1e9))], ZONE, MAP)
        self.assertEqual(spot.rgba, (255, 0, 12, 255))
        self.assertTrue(all(type(part) is int for part in spot.rgba))

    def test_a_marker_that_cannot_be_seen_is_left_out(self):
        self.assertEqual(pm.spots([icon(0.5, 0.5, rgba=(255, 0, 0, 0)),
                                   line((0.1, 0.1), (0.9, 0.9), rgba=(255, 0, 0, 0))], ZONE, MAP), ())
        self.assertEqual(len(pm.spots([icon(0.5, 0.5, rgba=(255, 0, 0, 1))], ZONE, MAP)), 1)

    def test_a_shape_the_app_does_not_know_is_the_circle(self):
        for shape in ("blob", "", None, 7, ("ring",)):
            with self.subTest(shape=shape):
                (spot,) = pm.spots([icon(0.5, 0.5, shape=shape)], ZONE, MAP)
                self.assertEqual(spot.shape, am.CIRCLE)
        for shape in am.SHAPES:
            self.assertEqual(pm.spots([icon(0.5, 0.5, shape=shape)], ZONE, MAP)[0].shape, shape)

    def test_a_text_of_any_length_and_a_text_that_is_none(self):
        (spot,) = pm.spots([icon(0.5, 0.5, text="x" * 200)], ZONE, MAP)
        self.assertEqual((len(spot.text), spot.text[-1]), (pm.LETTERS_MOST, "…"))
        for text in (None, 7, b"MT", ["MT"], "", "   ", "\n\n", "\x00\x07"):
            with self.subTest(text=text):
                self.assertEqual(pm.spots([icon(0.5, 0.5, text=text)], ZONE, MAP)[0].text, "")

    def test_a_picture_s_path_that_is_none(self):
        for picture in (None, 7, "", "a" * (pm.PATH_MOST + 1), ["x.dds"]):
            with self.subTest(picture=picture):
                self.assertEqual(pm.spots([icon(0.5, 0.5, picture=picture)], ZONE, MAP)[0].picture, "")
        self.assertEqual(pm.spots([icon(0.5, 0.5, picture="Made/one.dds")], ZONE, MAP)[0].picture,
                         "Made/one.dds")

    def test_what_is_no_marker_and_a_kind_that_is_none(self):
        things = [None, "marker", 7, {"x": 1}, (am.ELMS, ZONE, am.ICON, 5000.0, 0.0, 5000.0),
                  Marker(am.ELMS, ZONE, "blob", 5000.0, 0.0, 5000.0), Marker(am.ELMS, ZONE, None, 5000.0, 0.0, 5000.0),
                  Marker(am.ELMS, None, am.ICON, 5000.0, 0.0, 5000.0), Marker(am.ELMS, "zone", am.ICON, 5000.0, 0.0, 5000.0)]
        self.assertEqual(pm.spots(things, ZONE, MAP), ())
        self.assertEqual(len(pm.spots([*things, icon(0.5, 0.5)], ZONE, MAP)), 1)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestSaid(unittest.TestCase):

    def test_a_text_as_it_is_drawn(self):
        said = pm.said
        self.assertEqual(said("MT"), "MT")
        self.assertEqual(said("  Stack   here \t now "), "Stack here now")
        self.assertEqual(said("Group 1\r\nleft side"), "Group 1\nleft side")
        self.assertEqual(said("\n\n one \n\n\n two \n"), "one\ntwo")
        self.assertEqual(said("a\x00b\x1fc"), "a b c")
        self.assertEqual(said("1\n2\n3\n4\n5"), "1\n2\n3")
        self.assertEqual(said("ö → ✓"), "ö → ✓")

    def test_a_long_line_ends_in_an_ellipsis(self):
        exactly = "x" * pm.LETTERS_MOST
        self.assertEqual(pm.said(exactly), exactly)
        cut = pm.said(exactly + "y")
        self.assertEqual((len(cut), cut), (pm.LETTERS_MOST, "x" * (pm.LETTERS_MOST - 1) + "…"))
        long = pm.said("word " * 4000)
        self.assertLessEqual(len(long), pm.LETTERS_MOST)
        self.assertTrue(long.endswith("…"))
        self.assertEqual(len(pm.said("\n".join(["y" * 300] * 50)).split("\n")), pm.LINES_MOST)


class TestLayer(WorldTestCase):

    def _markers(self):
        return {am.CRUTCH: [icon(0.5, 0.5, source=am.CRUTCH), icon(4.0, 4.0, source=am.CRUTCH)],
                am.ELMS: [icon(0.2, 0.2), icon(0.3, 0.3), icon(0.3, 0.3, zone=OTHER_ZONE)],
                am.BREADCRUMBS: [line((0.1, 0.1), (0.2, 0.2))],
                am.M0R: []}

    def test_how_many_each_source_has_in_the_zone_and_on_a_map(self):
        layer = pm.Layer(self._markers(), ZONE)
        # Every marker of the zone, on a map or on none; the sources in addon_markers' order
        self.assertEqual(layer.totals, {am.ELMS: 2, am.BREADCRUMBS: 1, am.CRUTCH: 2})
        self.assertEqual(list(layer.totals), [am.ELMS, am.BREADCRUMBS, am.CRUTCH])
        shown = layer.on_map(MAP)
        self.assertEqual(shown.counts, {am.ELMS: 2, am.BREADCRUMBS: 1, am.CRUTCH: 1})
        self.assertEqual(list(shown.counts), [am.ELMS, am.BREADCRUMBS, am.CRUTCH])
        self.assertEqual(len(shown.spots), 4)
        self.assertTrue(shown)
        self.assertEqual(list(layer.markers), [am.ELMS, am.M0R, am.BREADCRUMBS, am.CRUTCH])
        self.assertEqual(am.SOURCES, (am.ELMS, am.M0R, am.BREADCRUMBS, am.CRUTCH))

    def test_a_map_with_none_of_them(self):
        layer = pm.Layer(self._markers(), ZONE)
        for chart in (NO_MAP, None, ""):
            with self.subTest(chart=chart):
                shown = layer.on_map(chart)
                self.assertFalse(shown)
                self.assertEqual((shown.spots, shown.counts), ((), {}))

    def test_no_markers_at_all(self):
        for markers in (None, {}, {am.ELMS: []}, {am.ELMS: ()}):
            with self.subTest(markers=markers):
                layer = pm.Layer(markers, ZONE)
                self.assertEqual(layer.totals, {})
                self.assertFalse(layer.on_map(MAP))

    def test_what_addon_markers_found_will_do_for_its_markers(self):
        found = am.Found((icon(0.2, 0.2), icon(0.4, 0.4)), "")
        layer = pm.Layer({am.ELMS: found}, ZONE)
        self.assertEqual(layer.totals, {am.ELMS: 2})
        self.assertEqual(layer.on_map(MAP).counts, {am.ELMS: 2})

    def test_a_marker_is_its_source_s_as_the_caller_says(self):
        layer = pm.Layer({am.M0R: [icon(0.5, 0.5, source=am.ELMS)]}, ZONE)
        self.assertEqual(layer.on_map(MAP).counts, {am.M0R: 1})

    def test_a_map_is_worked_out_once(self):
        """A moment asks for its map again and is given the same answer: a
        frame converts nothing."""
        layer = pm.Layer(self._markers(), "9001")
        asked = []
        place, across = map_world.place, map_world.metres_across

        def counted_place(*args):
            asked.append("place")
            return place(*args)

        def counted_across(*args):
            asked.append("across")
            return across(*args)
        with mock.patch.object(map_world, "place", counted_place), \
                mock.patch.object(map_world, "metres_across", counted_across):
            first = layer.on_map("77")
            self.assertTrue(asked)
            del asked[:]
            for _ in range(3):
                self.assertIs(layer.on_map("77"), first)
                self.assertIs(layer.on_map(77), first)       # the id as a number is the same map
            self.assertEqual(asked, [])
            self.assertIsNot(layer.on_map(LOWER), first)
            self.assertTrue(asked)

    def test_whether_a_later_reading_is_still_this_layer(self):
        markers = self._markers()
        layer = pm.Layer(markers, ZONE, "C:/made/AddOns")
        self.assertTrue(layer.holds(self._markers(), ZONE, "C:/made/AddOns"))
        self.assertTrue(layer.holds(self._markers(), "9001", Path("C:/made/AddOns")))
        self.assertFalse(layer.holds(self._markers(), OTHER_ZONE, "C:/made/AddOns"))
        self.assertFalse(layer.holds(self._markers(), ZONE, "C:/other/AddOns"))
        self.assertFalse(layer.holds(self._markers(), ZONE))
        moved = self._markers()
        moved[am.ELMS][0] = icon(0.21, 0.2)
        self.assertFalse(layer.holds(moved, ZONE, "C:/made/AddOns"))
        fewer = self._markers()
        del fewer[am.CRUTCH]
        self.assertFalse(layer.holds(fewer, ZONE, "C:/made/AddOns"))
        # A marker of another zone is none of this fight's
        more = self._markers()
        more[am.ELMS].append(icon(0.9, 0.9, zone=OTHER_ZONE))
        self.assertTrue(layer.holds(more, ZONE, "C:/made/AddOns"))

    def test_no_picture_is_looked_for_without_a_folder_or_a_path(self):
        opened = []
        with mock.patch.object(pm, "picture_file", lambda *args: opened.append(args)):
            pm.Layer({am.ELMS: [icon(0.5, 0.5), icon(0.4, 0.4, picture="Made/one.dds")]}, ZONE).on_map(MAP)
            pm.Layer({am.ELMS: [icon(0.5, 0.5)]}, ZONE, "C:/made/AddOns").on_map(MAP)
        self.assertEqual(opened, [(None, "Made/one.dds")])
        self.assertIsNone(pm.picture_file(None, "Made/one.dds"))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestColours(unittest.TestCase):
    """The edge's rule in numbers (WCAG 2): the grounds are the grey map's
    tones and the paper of both themes."""

    def _grounds(self):
        """What a marker can lie on in each theme: the paper and the grey
        map, the floors of the bosses' rooms, and those with the blue of a
        Deluge on them."""
        from PySide6.QtGui import QColor

        from gui import positions_canvas, positions_room
        from gui.positions_shade import tones
        found = []
        for dark, bases in ((False, ("#ffffff",)), (True, ("#2d2d2d", "#000000"))):
            grounds = [c.getRgb()[:3] for base in bases for c in tones(positions_canvas.colors(dark, base), dark)]
            floor = {QColor(value).getRgb()[:3] for value in positions_room.tables(dark)[0]}
            blue = QColor(positions_canvas.BLAST_GROUNDS[dark]).getRgb()[:3]
            much = positions_canvas.BLAST_TINT
            grounds += sorted(floor) + [tuple(round(a + (b - a) * share) for a, b in zip(point, blue, strict=True))
                                        for point in sorted(floor) for share in (much, much / 2)]
            found.append(grounds)
        return found

    def test_luminance_and_contrast(self):
        self.assertEqual((pm.luminance((0, 0, 0)), pm.luminance((255, 255, 255))), (0.0, 1.0))
        self.assertAlmostEqual(pm.contrast((0, 0, 0), (255, 255, 255)), 21.0)
        self.assertAlmostEqual(pm.contrast((255, 255, 255), (0, 0, 0)), 21.0)
        self.assertEqual(pm.contrast((90, 90, 90), (90, 90, 90)), 1.0)
        self.assertAlmostEqual(pm.contrast((255, 255, 255), (118, 118, 118)), 4.54, places=2)

    def test_the_grounds_are_what_the_rule_was_worked_out_for(self):
        light, dark = self._grounds()
        self.assertGreaterEqual(min(map(pm.luminance, light)), 0.564)
        self.assertLessEqual(max(map(pm.luminance, dark)), 0.067)
        self.assertEqual(max(light, key=pm.luminance), (255, 255, 255))
        self.assertEqual(max(dark, key=pm.luminance), (73, 73, 73))

    def test_every_colour_reads_by_itself_or_by_its_edge_on_every_ground(self):
        steps = (*range(0, 256, 15), 128, 26)
        greys = [(n, n, n) for n in range(256)]
        colours = greys + [(red, green, blue) for red in steps for green in steps for blue in steps]
        for dark, grounds in enumerate(self._grounds()):
            hardest = min(grounds, key=pm.luminance), max(grounds, key=pm.luminance)
            for colour in colours:
                edge = pm.edge_of(colour, dark)
                self.assertIn(edge, (pm.DARK, pm.LIGHT))
                # The edge can be told from its shape
                self.assertGreaterEqual(pm.contrast(colour, edge), 3.0, (dark, colour))
                for ground in hardest:
                    best = max(pm.contrast(colour, ground), pm.contrast(edge, ground))
                    self.assertGreaterEqual(best, 3.0, (dark, colour, ground))

    def test_only_a_colour_between_the_two_lines_has_another_edge_in_each_theme(self):
        for colour, light, dark in (((255, 255, 255), pm.DARK, pm.DARK), ((0, 0, 0), pm.LIGHT, pm.LIGHT),
                                    ((255, 230, 0), pm.DARK, pm.DARK), ((0, 0, 200), pm.LIGHT, pm.LIGHT),
                                    ((255, 0, 0), pm.DARK, pm.LIGHT), ((0, 128, 255), pm.DARK, pm.LIGHT)):
            self.assertEqual((pm.edge_of(colour, False), pm.edge_of(colour, True)), (light, dark), colour)

    def test_white_has_the_dark_edge_and_black_the_light_one(self):
        self.assertEqual(pm.edge_of((255, 255, 255)), pm.DARK)
        self.assertEqual(pm.edge_of((255, 255, 255, 40)), pm.DARK)
        self.assertEqual(pm.edge_of((0, 0, 0)), pm.LIGHT)
        self.assertEqual(pm.edge_of((255, 230, 0)), pm.DARK)
        self.assertEqual(pm.edge_of((0, 0, 200)), pm.LIGHT)
        # A white digit: its edge against the light map's lightest tone, its ink against the dark map's
        self.assertGreaterEqual(pm.contrast(pm.DARK, (255, 255, 255)), 17.0)
        self.assertGreaterEqual(pm.contrast((255, 255, 255), (54, 54, 54)), 12.0)

    def test_a_text_on_a_shape_reads_on_it(self):
        steps = range(0, 256, 15)
        for red in steps:
            for green in steps:
                for blue in steps:
                    colour = (red, green, blue)
                    self.assertGreaterEqual(pm.contrast(pm.ink_on(colour), colour), 3.0, colour)
        self.assertEqual((pm.ink_on((255, 255, 255)), pm.ink_on((155, 0, 0))), (pm.DARK, pm.LIGHT))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestSizes(unittest.TestCase):

    def test_a_ring_s_stroke_is_a_share_of_it_and_a_hairline_at_least(self):
        self.assertEqual(pm.ring_stroke(100.0, 1.0), pm.RING_SHARE)
        self.assertAlmostEqual(pm.ring_stroke(10.0, 1.0) * 10.0, pm.HAIR_PX)
        self.assertAlmostEqual(pm.ring_stroke(10.0, 1.5) * 10.0, pm.HAIR_PX * 1.5)
        # Lying on the tilted ground it is squeezed to half, and is a hairline still
        self.assertAlmostEqual(pm.ring_stroke(10.0, 1.0, True) * 10.0, 2 * pm.HAIR_PX)
        self.assertGreater(pm.ring_stroke(0.0, 1.0), 0.5)       # no ring at all: a dot, and no error

    def test_the_least_sizes_are_a_player_s_body_and_its_number(self):
        from gui.positions_canvas import RADIUS_PX
        self.assertEqual(pm.LEAST_PX, 2 * RADIUS_PX)
        self.assertGreaterEqual(pm.TEXT_LEAST_PX, 9.4)
        self.assertLess(pm.DOT_PX, pm.LEAST_PX)
        self.assertGreaterEqual(pm.HAIR_PX, 1.0)

    def test_the_ground_s_squeeze_is_a_half(self):
        self.assertAlmostEqual(pm.SQUEEZE, 0.5)

    def test_the_settings_key(self):
        self.assertEqual(pm.CONFIG_KEY, "positions.markers")


if __name__ == "__main__":
    unittest.main()
