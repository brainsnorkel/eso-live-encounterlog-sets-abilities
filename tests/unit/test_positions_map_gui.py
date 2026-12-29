#!/usr/bin/env python3
"""The small map under the positions window's table (issue #417), offscreen:
what it shows and when there is none (gui.positions_map.place_of), its
rectangle, the room it takes, and Show's Map.

The fight is test_positions_window_gui's: the group stands in the middle of
its first map (test/arena001) until MAP_AT, then on the Floor
(test/floor001). The maps' walls are the tests' own (WALLS)."""

import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_positions_window_gui import (
    ADD,
    DEATH,
    DPS,
    MAP_AT,
    START,
    PositionsTestCase,
    effect,
    foe,
    merged,
    monster,
    session,
    split_and_states,
)

_app = None
ARENA, FLOOR = "test/arena001", "test/floor001"
ON_ARENA, ON_FLOOR = START + 1500, MAP_AT + 1500


def square(low, high):
    return ((low, low), (high, low), (high, high), (low, high), (low, low))


# The arena's walls all round and a crumb in them; the Floor's and a room
WALLS = {ARENA: (square(0.02, 0.98), square(0.10, 0.12)), FLOOR: (square(0.0, 1.0), square(0.6, 0.9))}


def maps(walls=None):
    """map_outlines.walls giving the tests' maps, *walls* or WALLS."""
    import map_outlines
    table = WALLS if walls is None else walls
    return mock.patch.object(map_outlines, "walls", lambda texture: table.get(texture, ()))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestWhatItShows(unittest.TestCase):
    """place_of, for a fight whose view is the box it is given."""

    def _place(self, fitted=(0.4, 0.6, 0.4, 0.6), walls=None, **more):
        from gui.positions_map import place_of
        with maps(walls):
            return place_of(ARENA, fitted, **more)

    def test_the_walls_without_the_crumbs(self):
        from gui.positions_map import ROOM
        place = self._place()
        self.assertEqual(place.walls, (square(0.02, 0.98),))
        room = ROOM * 0.96
        for got, want in zip(place.box, (0.02 - room, 0.98 + room, 0.02 - room, 0.98 + room)):
            self.assertAlmostEqual(got, want)

    def test_the_place_and_the_view_together(self):
        """A fight outside every wall, on a platform without one, say."""
        place = self._place(fitted=(0.5, 0.6, 1.0, 1.1))
        self.assertGreater(place.box[3], 1.1)
        self.assertLess(place.box[2], 0.02)

    def test_nothing_without_walls_or_a_view(self):
        self.assertIsNone(self._place(walls={}))
        self.assertIsNone(self._place(walls={ARENA: (square(0.10, 0.12),)}))  # crumbs alone
        self.assertIsNone(self._place(fitted=None))

    def test_a_crumb_is_smaller_than_a_twentieth_of_the_map(self):
        room = square(0.10, 0.16)
        place = self._place(walls={ARENA: (square(0.02, 0.98), room, square(0.5, 0.54))})
        self.assertEqual(place.walls, (square(0.02, 0.98), room))

    def test_nothing_where_the_view_is_most_of_the_place(self):
        """Half the place with the room round it, 1.08 x 0.96 here."""
        self.assertIsNotNone(self._place(fitted=(0.25, 0.76, 0.4, 0.5)))
        self.assertIsNone(self._place(fitted=(0.25, 0.78, 0.4, 0.5)))
        self.assertIsNone(self._place(fitted=(0.4, 0.5, 0.25, 0.78)))  # its height too

    def test_the_groups_usual_view_where_the_view_follows_it(self):
        """The whole fight crosses the place; the group's view does not."""
        whole = (0.05, 0.95, 0.05, 0.95)
        self.assertIsNone(self._place(fitted=whole))
        self.assertIsNotNone(self._place(fitted=whole, usual=0.2))
        self.assertIsNone(self._place(fitted=whole, usual=0.6))

    def test_the_usual_view_is_the_median(self):
        from gui.positions_trails import FollowView
        view = FollowView.__new__(FollowView)
        view._boxes = {3: [(0, side, 0, 0.01) for side in (0.1, 0.9, 0.2)]}
        self.assertEqual(view.usual_side(3), 0.2)
        self.assertIsNone(view.usual_side(0))  # the view holds still there

    def test_real_maps_have_one(self):
        """A boss's room of Dreadsail Reef, by the texture path as the log
        writes it, from the table the app ships."""
        from gui.positions_map import place_of
        place = place_of("Systres/DSR_Boss1_Map", (0.45, 0.55, 0.45, 0.55))
        self.assertGreater(len(place.walls), 0)


class SmallMapTestCase(PositionsTestCase):

    def setUp(self):
        global _app
        super().setUp()
        _app = _ensure_app()
        patch = maps(self.walls())
        patch.start()
        self.addCleanup(patch.stop)
        # The panel's columns as wide as PANEL_PX at 100% text, as the
        # text grows: the offscreen platform's fonts measure them anywhere
        # from 650 to 1,000 px
        from gui import text_size
        from gui.positions_panel import HitsPanel
        patch = mock.patch.object(HitsPanel, "columns_width",
                                  lambda panel: round(self.PANEL_PX * text_size.scale()))
        patch.start()
        self.addCleanup(patch.stop)

    def walls(self):
        return None

    # The table's side as wide as this: the small map stands beside the
    # panel (#446), which takes the width of its columns first, and the
    # fixture's table, of short names, is narrower than that. The
    # offscreen platform's screen is 800 px wide
    SIDE_PX = 540
    PANEL_PX = 300

    def _window(self, *args, size=(1120, 700), side=None, **kwargs):
        window = super()._window(*args, size=size, **kwargs)
        self._widen(window, side or self.SIDE_PX)
        return window

    def _widen(self, window, side):
        total = sum(window.splitter.sizes())
        window.splitter.setSizes([total - side, side])
        _app.processEvents()

    def _play(self, window, frames, each):
        """Play this many frames, 33 ms each, *each* called after every
        one."""
        window._wall_ms = lambda: 0.0
        window.play()
        for frame in range(1, frames):
            window._wall_ms = lambda at=frame * 33.0: at
            window._tick()
            _app.processEvents()
            each()
        window.pause()

    def _places(self, window):
        """The table's and the small map's places; None when it is hidden."""
        small = window.small_map
        return window.table.geometry(), None if small.isHidden() else small.geometry()

    def _panel_has_the_width(self, window):
        """No small map: the panel has the whole width under the table."""
        side, panel, table = window.table_side, window.panel, window.table
        self.assertIsNone(self._places(window)[1])
        self.assertEqual(panel.geometry().width(), side.width())
        self.assertEqual(panel.geometry().bottom(), side.rect().bottom())
        self.assertGreater(panel.geometry().top(), table.geometry().bottom())


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestInTheWindow(SmallMapTestCase):

    def test_beside_the_panel_under_the_table(self):
        """In the panel's bottom right corner, square; the panel keeps the
        width of its columns (#446)."""
        window = self._window(t=ON_ARENA)
        table, small = self._places(window)
        panel, side = window.panel.geometry(), window.table_side
        self.assertIsNotNone(small)
        self.assertFalse(table.intersects(small))
        self.assertFalse(panel.intersects(small))
        self.assertTrue(side.rect().contains(small))
        self.assertEqual(small.width(), small.height())
        self.assertGreaterEqual(small.height(), 110)
        self.assertEqual(small.bottom(), side.rect().bottom())
        self.assertEqual(small.right(), side.rect().right())
        self.assertGreaterEqual(panel.width(), window.panel.sizeHint().width())
        # Every row is seen, with no scroll bar
        self.assertEqual(window.table.verticalScrollBar().maximum(), 0)

    def test_the_panel_goes_first(self):
        """A table side too narrow for the panel's columns and the small
        map's least has no small map."""
        window = self._window(t=ON_ARENA)
        self.assertIsNotNone(self._places(window)[1])
        self._widen(window, window.panel.sizeHint().width() + 6 + 109)
        self._panel_has_the_width(window)
        self._widen(window, window.panel.sizeHint().width() + 6 + 110)
        self.assertEqual(self._places(window)[1].width(), 110)

    def test_the_rectangle_is_where_the_canvas_looks(self):
        window = self._window(t=ON_ARENA)
        small = window.small_map
        scale, ox, oy = small.transform()
        x0, x1, y0, y1 = window.canvas.visible_box()
        mark = small.mark()
        for got, want in zip(mark.getCoords(),
                             (ox + x0 * scale, oy + y0 * scale, ox + x1 * scale, oy + y1 * scale)):
            self.assertAlmostEqual(got, want, places=3)
        # Every drawn mark of the canvas stands in it
        for item in window.canvas.placed():
            state = item.unit.state
            self.assertTrue(mark.contains(ox + state.x * scale, oy + state.y * scale))

    def test_the_readers_view_moves_the_rectangle_and_nothing_else(self):
        window = self._window(t=ON_ARENA)
        place, before, where = window.small_map.place(), window.small_map.mark(), self._places(window)
        window.zoom_in()
        _app.processEvents()
        mark = window.small_map.mark()
        self.assertLess(mark.width(), before.width())
        window.canvas.pan_by(-60, 0)
        self.assertGreater(window.small_map.mark().left(), mark.left())
        self.assertIs(window.small_map.place(), place)
        self.assertEqual(self._places(window), where)

    def test_the_rectangle_is_never_lost(self):
        """Zoomed far in it keeps its least size; zoomed out it is cut at
        the picture's edge, and dragged away it stays there."""
        from PySide6.QtCore import QRectF

        from gui.positions_map import MARK_LEAST_PX
        window = self._window(t=ON_ARENA)
        small, canvas = window.small_map, window.canvas
        canvas.zoom_by(32)
        self.assertAlmostEqual(small.mark().width(), MARK_LEAST_PX)
        self.assertAlmostEqual(small.mark().height(), MARK_LEAST_PX)
        for dx, dy in ((-1e6, 0), (2e6, 0), (0, -1e6), (0, 2e6)):
            canvas.pan_by(dx, dy)
            self.assertTrue(QRectF(small.rect()).contains(small.mark()), (dx, dy))
            self.assertGreaterEqual(min(small.mark().width(), small.mark().height()), MARK_LEAST_PX - 0.01)
        canvas.reset_view()
        canvas.zoom_by(0.1)
        self.assertTrue(QRectF(small.rect()).contains(small.mark()))

    def test_it_follows_the_splitter_and_the_window(self):
        """The canvas then shows another part of the map at the same view."""
        window = self._window(t=ON_ARENA)
        window.resize(1300, 600)
        _app.processEvents()
        scale, ox, _oy = window.small_map.transform()
        x0, x1, _y0, _y1 = window.canvas.visible_box()
        self.assertAlmostEqual(window.small_map._drawn.left(), ox + x0 * scale, places=3)
        self.assertAlmostEqual(window.small_map._drawn.right(), ox + x1 * scale, places=3)

    def test_an_adds_row_does_not_move_it(self):
        from gui.positions_canvas import MARK_ADD
        window = self._window(t=ON_ARENA)
        rows, where = window.model.rowCount(), self._places(window)
        add = next(u.key for u in self._units_by_mark(window, MARK_ADD) if u.unit_key == ADD)
        window._on_canvas_clicked(add)
        _app.processEvents()
        self.assertEqual(window.model.rowCount(), rows + 1)
        self.assertEqual(self._places(window), where)
        # Room was kept for the first: the players' rows do not scroll away
        self.assertEqual(window.table.verticalScrollBar().maximum(), 0)
        # Past it the table scrolls
        units = window._table_units()
        with mock.patch.object(window, "_table_units", lambda: units + [
                units[-1]._replace(key=f"{k}@1", unit_key=str(k)) for k in range(500, 530)]):
            window._draw()
            _app.processEvents()
        self.assertEqual(self._places(window), where)
        self.assertGreater(window.table.verticalScrollBar().maximum(), 0)

    def test_the_least_and_the_most_height(self):
        """In a high and wide window it has no more than its most; made
        lower, it shrinks to its least and goes, and until then it stays
        in the panel's corner, off the table."""
        window = self._window(t=ON_ARENA)
        side, small, table = window.table_side, window.small_map, window.table
        side.resize(1000, 1400)   # past the offscreen screen's 800 px
        self.assertEqual(small.height(), 320)
        while not small.isHidden():
            least = small.height()
            place = small.geometry()
            self.assertFalse(place.intersects(table.geometry()))
            self.assertGreaterEqual(place.top(), window.panel.geometry().top())
            self.assertEqual(place.bottom(), side.rect().bottom())
            side.resize(side.width(), side.height() - 1)
        # LEAST_PX, or the panel's least lines beside it where they are
        # higher (macOS's 15 px font)
        from gui.positions_map import LEAST_PX, PANEL_LEAST_LINES
        line = window.panel.fontMetrics().height() + 4
        self.assertEqual(least, max(LEAST_PX, PANEL_LEAST_LINES * line))
        self.assertEqual(LEAST_PX, 110)

    def test_a_low_window(self):
        """In a low window the table keeps its least rows and the panel
        its least lines (#446), the small map beside them while they leave
        it its least, and the small map adds nothing to the window's least
        size."""
        from gui import text_size
        window = self._window(t=ON_ARENA)
        least = window.minimumSizeHint()
        units = window._table_units()
        trial = units + [units[-1]._replace(key=f"{k}@1", unit_key=str(k)) for k in range(500, 507)]
        with mock.patch.object(window, "_table_units", lambda: trial):  # 12 players, a boss
            window._draw()
            window.resize(1120, 700)
            self._widen(window, self.SIDE_PX)
            self.assertIsNotNone(self._places(window)[1])
            self.assertEqual(window.table.verticalScrollBar().maximum(), 0)
            window.resize(1120, least.height())
            _app.processEvents()
            table, panel, side = window.table, window.panel, window.table_side
            # Three whole rows over the sideways scroll bar
            least_table = (table.horizontalHeader().sizeHint().height() + 2 * table.frameWidth()
                           + 3 * table.verticalHeader().defaultSectionSize()
                           + table.horizontalScrollBar().sizeHint().height())
            self.assertGreaterEqual(table.height(), least_table)
            self.assertGreater(table.verticalScrollBar().maximum(), 0)
            self.assertEqual(panel.geometry().bottom(), side.rect().bottom())
            # Lower than the panel's least lines leave room for: the table
            # keeps its three rows, the bar not over the third
            side.resize(side.width(), least_table + 50)
            self.assertEqual(table.height(), least_table)
            # The small map comes back at its least once the table has all
            # its rows and the panel its least lines beside it, the boss
            # bars' lines to come kept. Those lines are lower than LEAST_PX
            # with a 14 px font, not with macOS's 15 px one
            from gui.positions_map import GAP_PX, LEAST_PX, PANEL_LEAST_LINES
            self.assertIsNone(self._places(window)[1])
            least_map = max(LEAST_PX, PANEL_LEAST_LINES * (panel.fontMetrics().height() + 4))
            edge = side.rows_height() + GAP_PX + least_map + side._kept
            side.resize(side.width(), edge)
            small = self._places(window)[1]
            self.assertIsNotNone(small)
            self.assertEqual(small.height(), least_map)
            self.assertFalse(small.intersects(table.geometry()))
            side.resize(side.width(), edge - 1)
            self.assertIsNone(self._places(window)[1])
            self.assertGreaterEqual(table.height(), least_table)
        window.resize(1120, 700)
        window._draw()
        _app.processEvents()
        self.assertIsNotNone(self._places(window)[1])
        window.outline_action.trigger()
        self.assertEqual(window.minimumSizeHint(), least)
        window.outline_action.trigger()
        with mock.patch.object(window, "_table_units", lambda: trial):
            text_size.apply(200)
            window.resize(1280, 648)
            window._draw()
            _app.processEvents()
            self._panel_has_the_width(window)

    def test_nothing_is_drawn_again_while_the_view_holds_still(self):
        """Playback: the lines are drawn once, and the widget is painted
        again only when the rectangle moves."""
        window = self._window(t=ON_ARENA)
        small = window.small_map
        small.grab()
        image = small._lines[1]
        window._wall_ms = lambda: 0.0
        window.play()
        with mock.patch.object(small, "update") as update:
            for frame in range(1, 20):
                window._wall_ms = lambda at=frame * 33.0: at
                window._tick()
            self.assertEqual(update.call_count, 0)
            window.zoom_in()
            self.assertEqual(update.call_count, 1)
        small.grab()
        self.assertIs(small._lines[1], image)

    def test_it_is_seen_in_both_themes(self):
        from PySide6.QtGui import QColor, QPalette

        from gui.positions_canvas import colors
        from gui.positions_map import MARK_COLORS
        from tests.unit.test_positions_ticks_gui import _near
        window = self._window(t=ON_ARENA)
        small = window.small_map
        for dark, window_colour, base in ((False, "#f3f3f3", "#ffffff"), (True, "#202020", "#2d2d2d")):
            palette = QPalette()
            palette.setColor(QPalette.Window, QColor(window_colour))
            palette.setColor(QPalette.Base, QColor(base))
            small.setPalette(palette)
            image = small.grab().toImage()
            self.assertEqual(image.pixelColor(2, 2).name(), base)
            self.assertGreater(_near(image, QColor(MARK_COLORS[dark])), 80)
            # A wall, its line blended into the surface
            ink, surface = colors(dark)["ink"], QColor(base)
            blend = QColor(*(round(i * 0.65 + s * 0.35) for i, s in
                             zip(ink.getRgb()[:3], surface.getRgb()[:3])))
            self.assertGreater(_near(image, blend, 40), 80)

    def test_what_a_screen_reader_is_told(self):
        window = self._window(t=ON_ARENA)
        small = window.small_map
        self.assertEqual(small.accessibleName(), "Small map")
        self.assertEqual(small.accessibleDescription(),
                         "Map of Arena: the rectangle marks the fight")
        window._go_to(ON_FLOOR)
        self.assertEqual(small.accessibleDescription(),
                         "Map of Floor: the rectangle marks the fight")

    def test_the_picture_is_the_moments_maps(self):
        window = self._window(t=ON_ARENA)
        first = window.small_map.place()
        self.assertEqual(first.walls, (square(0.02, 0.98),))
        window._go_to(ON_FLOOR)
        self.assertEqual(window.small_map.place().walls, WALLS[FLOOR])
        window._go_to(ON_ARENA)
        self.assertIs(window.small_map.place(), first)  # worked out once

    def test_playing_over_a_map_change_draws_the_new_maps_walls(self):
        """At every frame, also those between two descriptions: the walls
        of the map the canvas draws, with the rectangle where it looks."""
        from gui.positions_map import SmallMap
        window = self._window(t=DEATH - 400)
        small, seen = window.small_map, []
        small.grab()

        def check():
            frame = window.scene().frame
            seen.append(frame)
            self.assertEqual(small.place().walls, WALLS[FLOOR] if frame else WALLS[ARENA][:1])
            scale, ox, _oy = small.transform()
            x0, _x1, _y0, _y1 = window.canvas.visible_box()
            self.assertAlmostEqual(small.mark().left(), ox + x0 * scale, places=3)
        self._play(window, 30, check)
        self.assertEqual(set(seen), {0, 1})
        fresh = SmallMap()
        self.addCleanup(fresh.deleteLater)
        fresh.resize(small.size())
        fresh.setPalette(small.palette())
        fresh.set_place(small.place())
        fresh.set_view(window.canvas.visible_box())
        self.assertEqual(small.grab().toImage(), fresh.grab().toImage())

    def test_the_rectangle_moves_with_a_view_that_follows(self):
        """At every frame of playback, not once a second."""
        window = self._window(t=ON_ARENA)

        class Follow:
            def follows(self, frame):
                return True

            def box_at(self, frame, t):
                from gui.positions_tilt import Fit
                x = 0.3 + (t - ON_ARENA) / 1e5
                return Fit((x, x + 0.1, 0.4, 0.5))

            def usual_side(self, frame):
                return 0.1
        window._follow = Follow()
        lefts = []
        self._play(window, 15, lambda: lefts.append(window.small_map.mark().left()))
        self.assertEqual(len(set(lefts)), len(lefts))
        self.assertEqual(lefts, sorted(lefts))

    def test_the_window_compares_the_groups_usual_view(self):
        """The whole fight's box is most of the arena: the group's usual
        view decides."""
        from gui.positions_tilt import Fit
        from gui.positions_trails import FollowView
        for usual, shown in ((None, False), (0.2, True), (0.9, False)):
            with self.subTest(usual=usual),                     mock.patch("gui.positions_window.fit_boxes",
                               lambda states: {0: Fit((0.05, 0.95, 0.05, 0.95))}),                     mock.patch.object(FollowView, "usual_side", lambda view, frame, side=usual: side):
                self.assertEqual(self._places(self._window(t=ON_ARENA))[1] is not None, shown)

    def test_a_file_held_for_a_moment_is_asked_again(self):
        """map_outlines gives no walls when it cannot read its file."""
        import map_outlines
        with mock.patch.object(map_outlines, "walls", lambda texture: ()):
            window = self._window(t=ON_ARENA)
            self.assertIsNone(self._places(window)[1])
        window._step(100)
        self.assertIsNotNone(self._places(window)[1])

    def test_hidden_the_window_shows_none(self):
        window = self._window(t=ON_ARENA)
        window.hide()
        self.assertIsNone(window.small_map.place())
        self.assertEqual(window._places, {})


SECOND, SECOND_AT, SECOND_GONE_AT = "75", START + 2000, START + 3500


def boss_copies():
    """The session with a second Test Boss for a second and a half, as Reef
    Guardian's copies: a line more in the boss bars while it is there."""
    return merged(session(), [
        monster(1200, SECOND, "Test Boss", is_boss="T", monster_id="105634"),
        effect(SECOND_AT, foe(SECOND, "900000/1000000", "0.5200", "0.4000")),
        f"{SECOND_GONE_AT},UNIT_REMOVED,{SECOND}",
    ])


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestBossCopies(SmallMapTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.log, cls.path, cls.fights, cls.states = split_and_states(cls.root, boss_copies(),
                                                                     "copies.log")
        cls.entry = cls.fights[0]

    def test_a_line_more_in_the_boss_bars_does_not_move_it(self):
        """Not its place, its size or whether it is there, at any height of
        the window: the table gives way."""
        from PySide6.QtCore import QPoint
        shown = set()
        for height in range(320, 720, 12):
            window = self._window(t=SECOND_AT - 300, size=(1120, height))
            # Its place is asked here, not what it draws: 70 frames of the
            # map at 34 heights were most of the test (issue #519)
            window.canvas.setUpdatesEnabled(False)
            small, places, lines = window.small_map, set(), set()

            def look(window=window, small=small, places=places, lines=lines):
                lines.add(len(window.boss_bars.rows()))
                top = small.mapTo(window, QPoint(0, 0)).y()
                places.add(None if small.isHidden() else (top, small.height()))
            self._play(window, 70, look)
            self.assertEqual(lines, {1, 2})
            self.assertEqual(len(places), 1, (window.height(), places))
            shown |= {place is not None for place in places}
            window.close()
        self.assertEqual(shown, {True, False})   # both sides of its least height


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestAMapWithoutAnOutline(SmallMapTestCase):

    def walls(self):
        return {ARENA: WALLS[ARENA]}  # the Floor has none

    def test_the_panel_keeps_the_whole_width(self):
        window = self._window(t=ON_FLOOR)
        self._panel_has_the_width(window)
        window._go_to(ON_ARENA)
        self.assertIsNotNone(self._places(window)[1])
        window._go_to(ON_FLOOR)
        self.assertIsNone(self._places(window)[1])


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestShowsMap(SmallMapTestCase):
    """Show's switch."""

    def test_on_at_first_and_told_at_the_readers_click_alone(self):
        window = self._window(t=ON_ARENA)
        told = []
        window.outline_changed.connect(told.append)
        self.assertTrue(window.outline())
        self.assertIn(window.outline_action, window.show_menu.actions())
        window.outline_action.trigger()
        self.assertEqual(told, [False])
        self._panel_has_the_width(window)
        window.outline_action.trigger()
        self.assertEqual(told, [False, True])
        self.assertIsNotNone(self._places(window)[1])
        window.set_outline(False)   # the settings'
        self.assertEqual(told, [False, True])
        self.assertIsNone(self._places(window)[1])

    def test_off_it_reads_no_map(self):
        import map_outlines
        from gui.positions_window import PositionsWindow
        with mock.patch.object(map_outlines, "walls") as walls, \
                mock.patch.object(PositionsWindow, "outline", lambda self: False):
            window = self._window(t=ON_ARENA, unit=DPS)
            window._go_to(ON_FLOOR)
            self.assertEqual(walls.call_count, 0)

    def test_the_canvas_is_the_same_with_it_off(self):
        window = self._window(t=ON_ARENA)
        before = window.canvas.grab().toImage()
        window.outline_action.trigger()
        self.assertEqual(window.canvas.grab().toImage(), before)


if __name__ == "__main__":
    unittest.main()
