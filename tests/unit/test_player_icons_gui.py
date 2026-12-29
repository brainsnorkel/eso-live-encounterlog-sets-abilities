#!/usr/bin/env python3
"""The players' own icons as the app draws them (issue #384), offscreen,
over an addon made for the test: who may have one, and that Hide names
leaves no trace of the others'; the picture, its plate, its muted and its
resting form; the fight and Instance pages' column, that a page is no
taller for it and what a screen reader hears; the clock that moves them;
the positions window's canvas and table; the player window's header; the
settings, what they say of the folder found, and their use at once."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dds_files import BLUE, CLEAR, GREEN, RED, install, plain, sheet

from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_hide_names_gui import _entry
from tests.unit.test_instance_render import _listed, _night
from tests.unit.test_player_window_gui import PlayerWindowTestCase
from tests.unit.test_positions_walls_gui import lattice
from tests.unit.test_positions_window_gui import (
    DEATH,
    DPS,
    HEALER,
    TANK,
    PositionsTestCase,
)

WHITE = (255, 255, 255, 255)


def solid(colour, side=8):
    return plain(side, side, lambda x, y: colour)


def moving(*colours, fps=10):
    return (sheet(colours, len(colours)), len(colours), 1, fps)


class Icons:
    """A test with an installed addon of its own (setUp)."""

    def use(self, still=None, moving=None, **settings):
        from gui import player_icons
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.addCleanup(player_icons.configure)  # none found again
        self.addons = Path(root.name) / "live" / "AddOns"
        install(self.addons, still=still, moving=moving)
        player_icons.configure(chosen=str(self.addons), **settings)
        return player_icons


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestWhoHasOne(Icons, unittest.TestCase):

    def setUp(self):
        _ensure_app()

    def test_a_listed_handle_alone_has_one(self):
        icons = self.use(still={"@me": solid(RED), "Plain": solid(RED)})
        self.assertTrue(icons.has_icon("@me"))
        for name in ("@ME", "@you", "@me's Companion", "Plain", "anon", "", None):
            self.assertFalse(icons.has_icon(name), name)

    def test_a_hidden_name_has_none_and_ones_own_stays(self):
        from gui.name_mask import NameMask
        icons = self.use(still={"@me": solid(RED), "@friend": solid(RED)})
        names = NameMask(True, keep=["@me"])
        self.assertTrue(icons.has_icon("@me", names))
        self.assertFalse(icons.has_icon("@friend", names))

    def test_none_with_the_setting_off_in_high_contrast_or_without_the_file(self):
        icons = self.use(still={"@me": solid(RED), "@gone": solid(RED), "@odd": b"no picture"})
        (self.addons / "LibCustomIcons" / "icons" / "misc" / "s1.dds").unlink()
        self.assertFalse(icons.has_icon("@gone"))
        self.assertFalse(icons.has_icon("@odd"))
        with mock.patch.object(icons, "high_contrast", return_value=True):
            self.assertFalse(icons.has_icon("@me"))
        icons.configure(show=False, chosen=str(self.addons))
        self.assertFalse(icons.has_icon("@me"))
        self.assertEqual(icons.state(), ())

    def test_a_player_with_both_has_the_still_one_while_icons_are_still(self):
        icons = self.use(still={"@me": solid(RED)}, moving={"@me": moving(GREEN, BLUE)})
        self.assertTrue(icons.face("@me", None, 16, False).moves)
        for still in (lambda: icons.set_still(True),
                      lambda: icons.configure(animate=False, chosen=str(self.addons))):
            still()
            face = icons.face("@me", None, 16, False)
            self.assertFalse(face.moves)
            self.assertEqual(icons.image(face).pixelColor(8, 8).name(), "#ff0000")
            icons.set_still(False)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestThePicture(Icons, unittest.TestCase):

    def setUp(self):
        _ensure_app()

    def test_it_keeps_its_proportions_at_the_screens_ratio(self):
        icons = self.use(still={"@me": plain(8, 4, lambda x, y: RED)})
        image = icons.image(icons.face("@me", None, 20, False), 1.5)
        self.assertEqual((image.width(), image.height(), image.devicePixelRatio()), (30, 30, 1.5))
        self.assertEqual(image.pixelColor(15, 15).name(), "#ff0000")
        self.assertEqual(image.pixelColor(15, 3).alpha(), 0)

    def test_a_still_surface_shows_a_frame_of_the_moving_one(self):
        """The positions table is the key to the canvas: one picture on both."""
        icons = self.use(still={"@me": solid(RED)}, moving={"@me": moving(GREEN, BLUE)})
        face = icons.face("@me", None, 16, False)._replace(moves=False)
        self.assertEqual(icons.image(face).pixelColor(8, 8).name(), "#00ff00")

    def test_a_first_drawing_decodes_a_frame_once(self):
        import player_icon_book
        icons = self.use(still={"@me": plain(8, 8, lambda x, y: RED if x < 4 else CLEAR)})
        with mock.patch.object(player_icon_book.Picture, "frame", autospec=True,
                               side_effect=player_icon_book.Picture.frame) as decoded:
            icons.image(icons.face("@me", None, 16, False))
        self.assertEqual(decoded.call_count, 1)

    def test_a_picture_the_page_would_swallow_has_a_plate(self):
        def ring(colour):
            return plain(8, 8, lambda x, y: colour if 2 <= x < 6 and 2 <= y < 6 else CLEAR)
        icons = self.use(still={"@white": ring(WHITE), "@black": ring((20, 20, 20, 255)),
                                "@red": ring(RED), "@page": solid(WHITE)})

        def corner(name, dark):
            return icons.image(icons.face(name, None, 16, dark)).pixelColor(8, 1)
        self.assertEqual(corner("@white", False).name(), icons.PLATE[False])
        self.assertEqual(corner("@white", True).alpha(), 0)
        self.assertEqual(corner("@black", True).name(), icons.PLATE[True])
        self.assertEqual(corner("@black", False).alpha(), 0)
        self.assertEqual((corner("@red", False).alpha(), corner("@red", True).alpha()), (0, 0))
        self.assertEqual(corner("@page", False).name(), "#ffffff")  # opaque: its own ground

    def test_muted_is_grey_fainter_and_still(self):
        icons = self.use(moving={"@me": moving(RED, GREEN)})
        face = icons.face("@me", None, 16, False, muted=True)
        self.assertFalse(face.moves)
        colour = icons.image(face).pixelColor(8, 8)
        self.assertLess(max(colour.red(), colour.green(), colour.blue())
                        - min(colour.red(), colour.green(), colour.blue()), 4)
        self.assertAlmostEqual(colour.alphaF(), icons.MUTED_OPACITY, delta=0.02)

    def test_it_plays_by_the_clock_and_rests_at_a_frame_that_shows(self):
        icons = self.use(moving={"@me": moving(CLEAR, CLEAR, GREEN, BLUE, fps=10)})
        face = icons.face("@me", None, 16, False)
        self.assertEqual([icons.frame_now(face, t) for t in (0.0, 0.15, 0.39, 0.4)], [0, 1, 3, 0])
        resting = face._replace(moves=False)
        self.assertEqual(icons.frame_now(resting), 2)
        self.assertEqual(icons.image(resting).pixelColor(8, 8).name(), "#00ff00")

    def test_the_drawn_frames_kept_are_bounded(self):
        icons = self.use(moving={"@me": moving(*[RED, GREEN, BLUE] * 4)})
        face = icons.face("@me", None, 16, False)
        with mock.patch.object(icons, "CACHE_BYTES", 5 * 16 * 16 * 4):
            for frame in range(12):
                icons.image(face, 1.0, frame)
        self.assertEqual(len(icons._drawn), 5)
        self.assertEqual(icons._drawn_bytes, sum(i.sizeInBytes() for i in icons._drawn.values()))

    def test_an_icon_of_the_book_before_is_drawn_empty(self):
        icons = self.use(still={"@me": solid(RED)})
        face = icons.face("@me", None, 16, False)
        icons.configure()
        self.assertEqual(icons.image(face).pixelColor(8, 8).alpha(), 0)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class PageCase(Icons, unittest.TestCase):

    def setUp(self):
        _ensure_app()

    def _page(self, hide=False, entry=None, detailed=True, **options):
        from gui.fight_render import render_html
        from gui.name_mask import NameMask
        entry = entry or _entry()
        return render_html(entry, detailed, names=NameMask.for_entry(entry, hide), line_px=16,
                           **options)

    def _view(self, page, width=900):
        from gui.fight_view import FightView
        view = FightView()
        self.addCleanup(view.deleteLater)
        self.addCleanup(view.close)
        view.resize(width, 700)
        view.setHtml(page)
        view.show()
        return view


class TestThePages(PageCase):

    def _instance(self, hide=False):
        from gui.instance_render import render_instance_html
        from gui.name_mask import NameMask
        block = _night()
        _fights, index_of = _listed(block)
        return render_instance_html(block, index_of, names=NameMask.for_entries(block, hide),
                                    line_px=16)

    def _without(self, page, hide=False):
        from gui import player_icons
        player_icons.configure()
        return page(hide)

    def test_with_nobodys_to_show_the_pages_are_as_they_were(self):
        for page in (self._page, self._instance):
            plain_page = self._without(page)
            self.use(still={"@nobody": solid(RED)})
            self.assertEqual(page(), plain_page)

    def test_hide_names_leaves_no_trace_of_the_others(self):
        for page in (self._page, self._instance):
            hidden = self._without(page, hide=True)
            icons = self.use(still={"@friend": solid(RED), "@tank": solid(RED), "@heal": solid(RED)})
            self.assertEqual(page(True), hidden)
            self.assertNotEqual(page(False), self._without(page))
            # With one's own, the page is the same whoever else has one
            icons = self.use(still={"@me": solid(RED)})
            alone = self._addresses_out(page(True))
            self.use(still={"@me": solid(RED), "@friend": solid(RED), "@tank": solid(RED)})
            self.assertEqual(self._addresses_out(page(True)), alone)
            self.assertEqual(len(icons.faces_in(page(True))), 1)

    def _addresses_out(self, page):
        import re
        return re.sub(r"picon:\d+", "picon:", page)

    def test_the_icon_is_a_cell_before_the_name_and_empty_for_the_rest(self):
        icons = self.use(still={"@friend": solid(RED)})
        page = self._page()
        self.assertEqual(len(icons.faces_in(page)), 1)
        self.assertEqual(page.count("padding-top:0;padding-bottom:0"), len(_entry().players))
        self.assertIn("colspan='6'", page)
        self.assertNotIn("colspan='5'", page)

    def test_one_who_left_is_muted(self):
        icons = self.use(still={"@friend": solid(RED)})
        entry = _entry()
        entry.players = [dict(p, left=True) if p["name"] == "@friend" else p for p in entry.players]
        self.assertEqual([f.muted for f in icons.faces_in(self._page(entry=entry)).values()], [True])

    def test_two_players_never_share_an_address(self):
        icons = self.use(still={"@me": solid(RED), "@friend": solid(GREEN)})
        first = icons.html(icons.face("@me", None, 20, False))
        self.assertNotEqual(first, icons.html(icons.face("@friend", None, 20, False)))
        self.assertEqual(first, icons.html(icons.face("@me", None, 20, False)))
        # Nor a picture of the addon before an update
        (self.addons / "LibCustomIcons" / "LibCustomIcons.addon").write_text(
            "## Version: 2\nicons/misc.lua\n", encoding="utf-8")
        icons.configure(chosen=str(self.addons))
        self.assertNotEqual(first, icons.html(icons.face("@me", None, 20, False)))

    def test_a_row_is_no_taller_for_an_icon_at_any_text_size(self):
        from PySide6.QtGui import QFont, QFontMetrics

        from gui.fight_render import render_html
        from gui.fight_view import FightView
        base = QFont("Segoe UI", 9)
        for pct in (80, 100, 150, 200):
            heights = []
            for icons in ({}, {"@me": solid(RED), "@friend": solid(RED)}):
                self.use(still=icons)
                view = FightView()
                self.addCleanup(view.deleteLater)
                font = QFont(base)
                font.setPointSizeF(9 * pct / 100)
                view.setFont(font)
                view.resize(1400, 700)
                view.setHtml(render_html(_entry(), False, base_pt=font.pointSizeF(),
                                         line_px=QFontMetrics(font).height()))
                heights.append(view.document().size().height())
            self.assertEqual(heights[0], heights[1], f"{pct}%")

    def test_the_build_cards_spare_width_stays_out_of_the_icons_column(self):
        from gui.fight_render import build_href
        self.use(still={"@friend": solid(RED)})
        view = self._view(self._page(), width=1200)
        strip = view.icons_strip()
        name = view._text_anchor_cursor(build_href("2"))
        self.assertIsNotNone(name)
        name.setPosition(name.selectionStart())
        self.assertLess(view.cursorRect(name).left() - strip.right(), 12)

    def test_a_screen_reader_and_tab_meet_nothing_of_it(self):
        plain_view = self._view(self._without(self._page))
        heard, links = plain_view.accessible_text(), [link[0] for link in plain_view._links()]
        self.use(still={"@me": solid(RED), "@friend": solid(RED)})
        view = self._view(self._page())
        self.assertEqual(view.accessible_text(), heard)
        self.assertEqual([link[0] for link in view._links()], links)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestThePagesClock(PageCase):
    """The view's clock over a page with a moving icon."""

    def setUp(self):
        super().setUp()
        from gui.fight_view import set_reduce_motion
        self.addCleanup(set_reduce_motion, False)

    def _moving_view(self, **settings):
        icons = self.use(moving={"@me": moving(RED, GREEN)}, **settings)
        return icons, self._view(self._page())

    def _shown(self, view):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QImage, QTextDocument
        address = next(iter(view._faces))
        return QImage(view.document().resource(QTextDocument.ImageResource, QUrl(address)))

    def test_it_runs_only_while_shown_with_one_that_moves(self):
        _icons, view = self._moving_view()
        self.assertTrue(view._icons_clock.isActive())
        view.hide()
        self.assertFalse(view._icons_clock.isActive())
        view.show()
        self.assertTrue(view._icons_clock.isActive())
        view.setHtml("<p>No players</p>")
        self.assertFalse(view._icons_clock.isActive())
        view.setHtml(self._page())
        self.assertTrue(view._icons_clock.isActive())
        view.clear()
        self.assertFalse(view._icons_clock.isActive())

    def test_no_clock_for_still_icons_or_reduced_motion(self):
        from gui.fight_view import set_reduce_motion
        _icons, view = self._moving_view(animate=False)
        self.assertFalse(view._icons_clock.isActive())
        set_reduce_motion(True)
        _icons, view = self._moving_view()
        self.assertFalse(view._icons_clock.isActive())

    def test_a_step_swaps_the_frame_and_paints_the_column_alone(self):
        from PySide6.QtCore import QEvent, QObject
        icons, view = self._moving_view()
        view._icons_clock.stop()
        painted = []

        class Paints(QObject):
            def eventFilter(self, _widget, event):
                if event.type() == QEvent.Paint:
                    painted.append(event.rect())
                return False
        paints = Paints()
        view.viewport().installEventFilter(paints)
        app = _ensure_app()
        app.processEvents()
        with mock.patch.object(icons, "frame_now", return_value=0):
            view._icons_step()
            app.processEvents()
            self.assertEqual(self._shown(view).pixelColor(10, 10).name(), "#ff0000")
            painted.clear()
            view._icons_step()  # the same frame: nothing
            app.processEvents()
            self.assertEqual(painted, [])
        with mock.patch.object(icons, "frame_now", return_value=1):
            view._icons_step()
            app.processEvents()
        self.assertEqual(self._shown(view).pixelColor(10, 10).name(), "#00ff00")
        self.assertEqual(len(painted), 1)
        self.assertLess(painted[0].width(), 40)
        with (mock.patch.object(view.window(), "isMinimized", return_value=True),
              mock.patch.object(icons, "frame_now", return_value=0)):
            view._icons_step()
        self.assertEqual(self._shown(view).pixelColor(10, 10).name(), "#00ff00")

    def test_a_page_redrawn_goes_on_moving(self):
        """Qt keeps a stepped icon's picture over setHtml and asks the view
        for it no more, so the page is read for its icons."""
        _icons, view = self._moving_view()
        view._icons_step()
        view.setHtml(self._page())
        self.assertEqual(len(view._faces), 1)
        self.assertTrue(view._icons_clock.isActive())


class TestThePositions(Icons, PositionsTestCase):

    def _canvas_image(self, window):
        return window.canvas.grab().toImage()

    def test_an_icon_stands_above_its_players_mark_which_stays(self):
        bare = self._window(t=DEATH - 500, unit=None)
        before, picture = [(p.unit.key, p.point) for p in bare.canvas.placed()], self._canvas_image(bare)
        self.use(still={"@tester": solid(RED), "@healer": solid(GREEN)})
        window = self._window(t=DEATH - 500, unit=None)
        # The same canvas: a face before each name may widen the table's
        # first share (its rows' width, #446), and with it move every mark
        window.splitter.setSizes(bare.splitter.sizes())
        _ensure_app().processEvents()
        self.assertEqual(window.canvas.size(), bare.canvas.size())
        self.assertEqual([(p.unit.key, p.point) for p in window.canvas.placed()], before)
        boxes = {item.unit.key: (item, box) for item, _face, box in window.canvas.icon_boxes()}
        self.assertTrue(boxes)
        for key, (item, box) in boxes.items():
            self.assertIn(key, (TANK, HEALER))
            self.assertEqual(box.width(), 2 * window.canvas.radius())
            self.assertLess(abs(box.center().x() - item.point.x()), 1.01)
            self.assertFalse(box.contains(item.point))
            # The icon is the player's for the pointer, where no mark is
            self.assertEqual(window.canvas.unit_at(box.center()).unit.key, key)
            self.assertEqual(window.canvas.unit_at(item.point).unit.key, key)
        self.assertNotEqual(self._canvas_image(window), picture)

    def _boxes(self, window):
        return {item.unit.key: (item, box) for item, _face, box in window.canvas.icon_boxes()}

    def test_show_makes_the_icons_bigger_and_nothing_else(self):
        self.use(still={"@tester": solid(RED), "@healer": solid(GREEN)})
        window = self._window(t=DEATH - 500, unit=None)
        told = []
        window.icon_size_changed.connect(told.append)
        marks = [(p.unit.key, p.point) for p in window.canvas.placed()]
        table, normal = window.model.face_side(), self._boxes(window)
        self.assertTrue(normal)
        sizes = {a.text(): a for a in window.icon_menu.actions()}
        self.assertEqual(list(sizes), ["Normal", "1.5 times", "2 times", "3 times", "4 times"])
        self.assertTrue(sizes["Normal"].isChecked())
        self.assertIn(window.icon_menu.menuAction(), window.show_menu.actions())
        for words, size in (("1.5 times", 150), ("2 times", 200), ("3 times", 300), ("4 times", 400)):
            sizes[words].trigger()
            self.assertEqual((window.icon_size(), told[-1]), (size, size))
            self.assertFalse(sizes["Normal"].isChecked())
            boxes = self._boxes(window)
            self.assertEqual(set(boxes), set(normal))
            for key, (item, box) in boxes.items():
                self.assertEqual(box.width(), round(normal[key][1].width() * size / 100))
                # Clear of its own mark still
                self.assertFalse(box.contains(item.point))
                self.assertGreaterEqual(abs(box.center().y() - item.point.y()) - box.height() / 2,
                                        window.canvas.radius())
        self.assertEqual([(p.unit.key, p.point) for p in window.canvas.placed()], marks)
        self.assertEqual(window.model.face_side(), table)

    def test_a_bigger_icon_grows_with_the_text(self):
        from gui import text_size
        self.use(still={"@healer": solid(GREEN)})
        window = self._window(t=DEATH - 500, unit=HEALER)
        window.set_icon_size(200)
        with mock.patch.object(text_size, "scale", return_value=2.0):
            radius = window.canvas.radius()
            side = self._boxes(window)[HEALER][1].width()
        self.assertEqual(side, 4 * radius)

    def test_a_mark_under_a_bigger_icon_keeps_its_click(self):
        from gui import positions_canvas as pc
        self.use(still={"@healer": solid(GREEN)})
        window = self._window(t=DEATH - 500, unit=HEALER)
        window.set_icon_size(300)
        canvas, scene = window.canvas, window.canvas.scene()
        box = self._boxes(window)[HEALER][1]
        self.assertEqual(canvas.unit_at(box.center()).unit.key, HEALER)
        scale, ox, oy = canvas.transform()
        boss = next(u for u in scene.units if u.mark == pc.MARK_BOSS)
        moved = boss._replace(where=pc.DRAWN, state=boss.state._replace(
            x=(box.center().x() - ox) / scale, y=(box.center().y() - oy) / scale))
        canvas.set_scene(scene._replace(units=tuple(
            moved if u.key == boss.key else u for u in scene.units)))
        self.assertEqual(canvas.unit_at(box.center()).unit.key, boss.key)

    def test_a_drag_from_an_icon_pans_and_a_click_on_it_selects(self):
        """Nine times the area at 3 times the size: a press on it is the
        picture's until it is let go where it was pressed."""
        from PySide6.QtCore import QPointF, Qt

        from tests.unit.test_positions_view_gui import mouse
        self.use(still={"@healer": solid(GREEN)})
        window = self._window(t=DEATH - 500, unit=HEALER)
        window.set_icon_size(300)
        canvas, told = window.canvas, []
        canvas.unit_clicked.connect(told.append)
        at = self._boxes(window)[HEALER][1].center()
        mouse(canvas, "press", at)
        self.assertEqual(told, [])
        mouse(canvas, "move", at + QPointF(-40, 0))
        mouse(canvas, "release", at + QPointF(-40, 0), buttons=Qt.NoButton)
        self.assertGreater(canvas.shift()[0], 0)
        self.assertEqual(told, [])
        at = self._boxes(window)[HEALER][1].center()
        mouse(canvas, "press", at)
        mouse(canvas, "release", at, buttons=Qt.NoButton)
        self.assertEqual(told, [HEALER])
        mouse(canvas, "double", at)
        self.assertTrue(canvas.view_is_fitted())
        # A mark is picked at the press, as before
        mouse(canvas, "press", canvas.point_of(HEALER))
        self.assertEqual(told, [HEALER, HEALER])

    def test_a_big_moving_icons_frames_are_kept_small(self):
        """The review of #470: at 3 times, 200% text and a pixel ratio of 2 a
        frame took 147 KB, so twelve icons' did not fit the cache; at 4
        times the same."""
        icons = self.use(moving={"@healer": moving(RED, RED)}, still={"@tester": solid(BLUE)})
        window = self._window(t=DEATH - 500, unit=HEALER)
        for size, side in ((300, 48), (400, 64)):
            with self.subTest(size=size):
                self._check_kept_small(icons, window, size, side)

    def _check_kept_small(self, icons, window, size, side):
        from PySide6.QtGui import QImage, QPainter

        from gui import positions_canvas as pc
        window.set_icon_size(size)
        canvas = window.canvas
        with (mock.patch.object(icons, "image", wraps=icons.image) as asked,
              mock.patch.object(canvas, "devicePixelRatioF", return_value=2.0)):
            image = QImage(canvas.size(), QImage.Format_RGB32)
            image.fill(0xffffff)
            painter = QPainter(image)
            canvas._paint_icons(painter, canvas.layout()[0])
            painter.end()
        edges = {call.args[0].icon.moves: call.args[0].side * 2 for call in asked.call_args_list}
        self.assertEqual(edges[True], pc.ICON_KEPT_PX)
        # As big on the picture as its square all the same
        box = self._boxes(window)[HEALER][1]
        self.assertEqual(box.width(), side)
        for point in (box.topLeft(), box.center(), box.bottomRight()):
            x = min(max(round(point.x()), round(box.left()) + 3), round(box.right()) - 4)
            y = min(max(round(point.y()), round(box.top()) + 3), round(box.bottom()) - 4)
            self.assertEqual(image.pixelColor(x, y).name(), "#ff0000")

    def test_a_bigger_icon_at_the_edge_is_whole(self):
        """A player pinned at the side has the mark's margin, less than half
        an icon three or four times as wide."""
        self.use(still={"@healer": solid(GREEN)})
        window = self._window(t=DEATH - 500, unit=HEALER)
        canvas, scene = window.canvas, window.canvas.scene()
        for size, x in ((300, -5.0), (300, 5.0), (400, -5.0), (400, 5.0)):
            window.set_icon_size(size)
            canvas.set_scene(scene._replace(units=tuple(
                u._replace(state=u.state._replace(x=x)) if u.key == HEALER else u
                for u in scene.units)))
            item, box = self._boxes(window)[HEALER]
            self.assertTrue(item.pinned)
            self.assertGreaterEqual(box.left(), 0)
            self.assertLessEqual(box.right(), canvas.width())

    def test_a_bigger_icon_in_a_low_picture_is_whole(self):
        """The review of #492: an icon with no room above its mark went
        below it and off the picture's foot, up to 71 px of it at 4 times
        and 200% text in the canvas's least height, which does not grow
        with the text."""
        from gui import positions_canvas as pc
        from gui import text_size
        self.use(still={"@healer": solid(GREEN)})
        window = self._window(t=DEATH - 500, unit=HEALER)
        canvas, scene = window.canvas, window.canvas.scene()
        canvas.resize(*pc.CANVAS_LEAST)
        with mock.patch.object(text_size, "scale", return_value=2.0):
            for size in (300, 400):
                window.set_icon_size(size)
                scale, _ox, oy = canvas.transform()
                for at in range(0, canvas.height() + 1, 10):
                    canvas.set_scene(scene._replace(units=tuple(
                        u._replace(where=pc.DRAWN, state=u.state._replace(y=(at - oy) / scale))
                        if u.key == HEALER else u for u in scene.units)))
                    box = self._boxes(window)[HEALER][1]
                    self.assertEqual(box.width(), 2 * canvas.radius() * size / 100)
                    self.assertGreaterEqual(box.top(), 0, (size, at))
                    self.assertLessEqual(box.bottom(), canvas.height(), (size, at))

    def test_a_still_icon_at_4_times_is_drawn_whole_and_twelve_fit_the_cache(self):
        from PySide6.QtGui import QImage, QPainter

        from gui import text_size
        icons = self.use(still={"@healer": solid(GREEN)})
        window = self._window(t=DEATH - 500, unit=HEALER)
        window.set_icon_size(400)
        canvas = window.canvas
        with (mock.patch.object(text_size, "scale", return_value=2.0),
              mock.patch.object(icons, "image", wraps=icons.image) as asked,
              mock.patch.object(canvas, "devicePixelRatioF", return_value=2.0)):
            image = QImage(canvas.size(), QImage.Format_RGB32)
            painter = QPainter(image)
            canvas._paint_icons(painter, canvas.layout()[0])
            painter.end()
        (drawn,) = [call for call in asked.call_args_list if not call.args[0].icon.moves]
        frame = icons.image(*drawn.args)
        self.assertEqual(frame.width(), 256)
        self.assertLessEqual(12 * frame.sizeInBytes(), icons.CACHE_BYTES)

    def test_the_settings_size_is_taken_untold_and_an_odd_one_is_the_normal(self):
        window = self._window(t=DEATH - 500, unit=None)
        told = []
        window.icon_size_changed.connect(told.append)
        window.set_icon_size(400)
        self.assertEqual(window.icon_size(), 400)
        for odd in (None, "big", 7, 1e9, [], True, "200", 500):
            window.set_icon_size(200)
            self.assertEqual(window.icon_size(), 200)
            self.assertTrue(next(a for a in window.icon_menu.actions()
                                 if a.text() == "2 times").isChecked())
            window.set_icon_size(odd)
            self.assertEqual(window.icon_size(), 100, odd)
        self.assertEqual(told, [])

    def test_the_size_is_offered_only_where_icons_are_shown(self):
        window = self._window(t=DEATH - 500, unit=None)
        window.show_menu.aboutToShow.emit()
        self.assertFalse(window.icon_menu.menuAction().isEnabled())
        self.use(still={"@healer": solid(GREEN)})
        window.show_menu.aboutToShow.emit()
        self.assertTrue(window.icon_menu.menuAction().isEnabled())

    def test_the_size_says_why_it_is_off(self):
        window = self._window(t=DEATH - 500, unit=None)
        item = window.icon_menu.menuAction()
        window.show_menu.aboutToShow.emit()
        self.assertIn("Settings", item.toolTip())
        self.use(still={"@healer": solid(GREEN)})
        window.show_menu.aboutToShow.emit()
        self.assertNotIn("Settings", item.toolTip())

    def test_no_wall_runs_over_an_icon(self):
        """The room's walls (#418) are under the icons."""
        from gui.positions_walls import Walls
        self.use(still={"@tester": solid(RED), "@healer": solid(GREEN)})
        canvas = self._window(t=DEATH - 500, unit=None).canvas
        boxes = [box.toRect() for _item, _face, box in canvas.icon_boxes()]
        self.assertTrue(boxes)
        bare = canvas.grab().toImage()
        canvas.set_walls(Walls(lattice(5 / canvas.transform()[0], canvas.visible_box())))
        walled = canvas.grab().toImage()
        self.assertNotEqual(walled, bare)
        for box in boxes:
            self.assertEqual(walled.copy(box), bare.copy(box))

    def test_the_dead_are_muted_and_icons_rest_while_paused(self):
        icons = self.use(moving={"@dps": moving(RED, GREEN), "@tester": moving(RED, GREEN)})
        window = self._window(t=DEATH + 200, unit=None)
        faces = {item.unit.key: face for item, face, _box in window.canvas.icon_boxes()}
        self.assertTrue(faces[DPS].muted)
        self.assertFalse(faces[TANK].muted)
        self.assertFalse(window.canvas._moving)
        with mock.patch.object(icons, "frame_now", wraps=icons.frame_now) as asked:
            self._canvas_image(window)
        self.assertTrue(all(not call.args[0].moves for call in asked.call_args_list))
        window.play()
        self.assertTrue(window.canvas._moving)
        window.pause()
        self.assertFalse(window.canvas._moving)

    def test_the_tables_names_have_it_still_in_line_and_the_rows_as_high(self):
        from PySide6.QtCore import Qt

        from gui.positions_window import NAME_COL, NUMBER_COL
        bare = self._window()
        self.assertIsNone(bare.model.data(bare.model.index(0, NAME_COL), Qt.DecorationRole))
        height, marks = bare.table.rowHeight(0), bare.table.iconSize()
        self.use(moving={"@tester": moving(RED, GREEN)})
        window = self._window()
        self.assertEqual((window.table.rowHeight(0), window.table.iconSize()), (height, marks))
        side = window.model.face_side()
        self.assertEqual(side, window.table.fontMetrics().height())
        colours = {}
        for row, unit in enumerate(window.model.units()):
            icon = window.model.data(window.model.index(row, NAME_COL), Qt.DecorationRole)
            image = icon.pixmap(side, side).toImage()
            colours[unit.key] = image.pixelColor(side // 2, side // 2)
            self.assertIsNotNone(window.model.data(window.model.index(row, NUMBER_COL),
                                                   Qt.DecorationRole))
        self.assertEqual(colours.pop(TANK).name(), "#ff0000")
        self.assertEqual({c.alpha() for c in colours.values()}, {0})

    def test_hide_names_leaves_no_trace(self):
        bare = self._canvas_image(self._window(hide=True))
        self.use(still={"@healer": solid(RED), "@dps": solid(RED)})
        window = self._window(hide=True)
        self.assertEqual(window.canvas.icon_boxes(), [])
        self.assertEqual(window.model.face_side(), 0)
        self.assertEqual(self._canvas_image(window), bare)


class TestTheWindows(Icons, PlayerWindowTestCase):

    def _with(self, win, **settings):
        """The main window's own settings, as a save would leave them."""
        for key, value in settings.items():
            win.config.set(key.replace("__", "."), value)
        win._read_player_icons()
        win._follow_player_icons()

    def test_the_player_windows_header_follows_the_player(self):
        from gui.fight_render import build_href
        self.use(still={"@friend": solid(RED)})
        win = self._window(_entry(), show=True)
        self._with(win, addons__dir=str(self.addons))
        window = self._click(win, build_href("2"))
        self.assertTrue(window.face.isVisible())
        self.assertEqual(window.face.pixmap().deviceIndependentSize().height(),
                         window.picker.sizeHint().height())
        self.assertEqual((window.face.accessibleName(), window.face.text()), ("", ""))
        self._click(win, build_href("1"))
        self.assertFalse(window.face.isVisible())
        self._click(win, build_href("2"))
        win.hide_names_action.trigger()
        self.assertFalse(window.face.isVisible())

    def test_settings_apply_at_once_to_every_open_page(self):
        self.use(moving={"@me": moving(RED, GREEN)})
        win = self._window(_entry(), show=True)
        self.assertEqual(win.fight_view._faces, {})
        self._with(win, addons__dir=str(self.addons))
        self.assertEqual([f.moves for f in win.fight_view._faces.values()], [True])
        self.assertTrue(win.fight_view._icons_clock.isActive())
        self._with(win, display__animate_player_icons=False)
        self.assertEqual([f.moves for f in win.fight_view._faces.values()], [False])
        self._with(win, display__player_icons=False)
        self.assertEqual(win.fight_view._faces, {})

    def test_the_folder_beside_the_live_log_is_found(self):
        self.use(still={"@me": solid(RED)})
        win = self._window(_entry())
        win.config.set("log_path", None)
        win._log_path = None
        self._with(win)
        self.assertEqual(win.fight_view._faces, {})
        win._on_monitoring_started(str(self.addons.parent / "Logs" / "Encounter.log"))
        self.assertEqual(len(win.fight_view._faces), 1)

    def test_the_folder_beside_a_log_still_to_come_is_found(self):
        self.use(still={"@me": solid(RED)})
        win = self._window(_entry())
        win.config.set("log_path", None)
        win._log_path = None
        self._with(win)
        win._on_waiting_for_log(str(self.addons.parent / "Logs" / "Encounter.log"))
        self.assertEqual(len(win.fight_view._faces), 1)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestSettings(Icons, unittest.TestCase):

    def setUp(self):
        _ensure_app()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        from app_config import AppConfig
        self.root = Path(tmp.name)
        self.config = AppConfig(path=self.root / "config.json")

    def _dialog(self, **options):
        from gui.settings_dialog import SettingsDialog
        dialog = SettingsDialog(self.config, **options)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def _said(self, dialog):
        return dialog.addons_status.text().replace("\u200b", "")

    def test_on_by_default_and_saved(self):
        dialog = self._dialog()
        self.assertTrue(dialog.player_icons.isChecked() and dialog.animate_icons.isChecked())
        dialog.player_icons.setChecked(False)
        dialog.animate_icons.setChecked(False)
        dialog.addons_dir.edit.setText("D:/game/AddOns")
        dialog.apply_to_config()
        self.assertEqual([self.config.get(key) for key in
                          ("display.player_icons", "display.animate_player_icons", "addons.dir")],
                         [False, False, "D:/game/AddOns"])

    def test_animate_is_on_offer_only_while_it_does_something(self):
        dialog = self._dialog()
        self.assertTrue(dialog.animate_icons.isEnabled())
        dialog.reduce_motion.setChecked(True)
        self.assertFalse(dialog.animate_icons.isEnabled())
        self.assertTrue(dialog.animate_icons.isChecked())  # the choice is kept
        dialog.reduce_motion.setChecked(False)
        dialog.player_icons.setChecked(False)
        self.assertFalse(dialog.animate_icons.isEnabled())
        self.assertTrue(dialog.player_icons.isEnabled())

    def test_it_says_what_was_found_and_where(self):
        self.use(still={"@me": solid(RED), "@you": solid(RED)})
        log = self.addons.parent / "Logs" / "Encounter.log"
        dialog = self._dialog(live_log=str(log))
        self.assertEqual(self._said(dialog),
                         "Found LibCustomIcons 2026-11-30, with icons for 2 players, in\n"
                         f"{self.addons / 'LibCustomIcons'}")
        self.assertIn("with icons for 2 players", dialog.addons_dir.edit.accessibleDescription())
        # Another folder typed, and looked in once the typing stops
        empty = self.root / "empty"
        empty.mkdir()
        dialog.addons_dir.edit.setText(str(empty))
        self.assertTrue(dialog._look_again.isActive())
        dialog._look_for_addon()
        self.assertIn("No LibCustomIcons in this folder", self._said(dialog))

    def test_it_says_why_there_are_none(self):
        self.assertIn("AddOns folder was not found", self._said(self._dialog()))
        (self.root / "live" / "AddOns").mkdir(parents=True)
        log = str(self.root / "live" / "Logs" / "Encounter.log")
        said = self._said(self._dialog(live_log=log))
        self.assertIn("LibCustomIcons is not installed", said)
        self.assertIn(str(self.root / "live" / "AddOns"), said)
        install(self.root / "live" / "AddOns")
        self.assertIn("could not be read", self._said(self._dialog(live_log=log)))

    def test_a_folder_chosen_for_the_markers_is_not_called_a_wrong_one(self):
        """The raid addons' markers are looked for in the same folder. Told to
        clear the field, a reader without LibCustomIcons lost them again."""
        live = self.root / "live"
        (live / "AddOns" / "M0RMarkers").mkdir(parents=True)
        (live / "SavedVariables").mkdir()
        self.config.set("addons.dir", str(live / "AddOns"))
        none = ("No LibCustomIcons in this folder, so no icons are shown. Clear the field to go back to the "
                "folder the app finds itself.")
        self.assertEqual(self._said(self._dialog()), none)          # a folder of that name is no addon yet
        (live / "AddOns" / "M0RMarkers" / "M0RMarkers.txt").write_text("## Title: M0R", encoding="utf-8")
        self.assertEqual(self._said(self._dialog()),
                         "No LibCustomIcons in this folder, so no icons are shown. Found for the Fight replay's "
                         "markers: M0R Markers.")
        (live / "SavedVariables" / "ElmsMarkers.lua").write_text("ElmsMarkersSavedVariables = { }", encoding="utf-8")
        said = self._said(self._dialog())
        self.assertTrue(said.endswith("Found for the Fight replay's markers: Elms Markers, M0R Markers."), said)
        # The folder above it and an addon's own folder mean the same one, as the markers' reader takes them
        for chosen in (live, live / "AddOns" / "M0RMarkers"):
            self.config.set("addons.dir", str(chosen))
            self.assertEqual(self._said(self._dialog()), said)
        self.config.set("addons.dir", str(live / "AddOns"))
        # With the icons' addon there it says what it always said
        install(live / "AddOns", still={"@me": solid(RED)})
        self.assertTrue(self._said(self._dialog()).startswith("Found LibCustomIcons 2026-11-30, with icons for 1 players"))

    def test_looking_changes_nothing_shown(self):
        icons = self.use(still={"@me": solid(RED)})
        state = icons.state()
        self._dialog()
        self.assertEqual(icons.state(), state)

    def test_the_folder_s_help_names_the_markers_and_both_folders_read(self):
        """The AddOns folder is where the raid addons' markers are found as
        well (issue #532), by the same field (addon_markers.places), and
        they are saved in the folder beside it. The help under the field
        says both, by the window's own title and the folder's own name, to
        the eye and, as the field's and the box's description, to a screen
        reader."""
        from PySide6.QtWidgets import QLabel

        import addon_markers
        from gui import positions_window, settings_dialog
        text = settings_dialog.PLAYER_ICONS_HELP
        self.assertIn("The AddOns folder is where the app looks for the addon, and for the raid "
                      f"addons whose markers the {positions_window.TITLE} draws.", text)
        self.assertTrue(text.endswith(f"The app only reads that folder and the {addon_markers.SAVED} "
                                      "folder beside it."))
        self.assertNotIn("only reads this folder", text)   # which named one folder of the two
        # What is said of the icons alone was moved in front of the folder's
        # part, whole: who sees whose icon under Hide names, and high contrast
        self.assertIn(" While names are hidden, only your own icon shows. Off while the system is set to "
                      "high contrast. The AddOns folder is where", text)
        # One window, one name: its title, where the icons are listed too
        self.assertTrue(text.startswith("Beside players' names in the fight table, the Instance tab, the player "
                                        f"window and the {positions_window.TITLE}. "))
        self.assertNotIn("positions window", text)
        dialog = self._dialog()
        self.assertEqual([label.text() for label in dialog.findChildren(QLabel)].count(text), 1)
        for control in (dialog.addons_dir.edit, dialog.player_icons):
            self.assertIn(text, control.accessibleDescription())


class TestAbout(unittest.TestCase):

    @unittest.skipUnless(HAVE_QT, "PySide6 not installed")
    def test_the_addons_authors_are_credited(self):
        from gui.about import credits_html
        page = credits_html()
        self.assertIn("by m00nyONE and seadotarley", page)
        self.assertIn("href='https://github.com/m00nyONE/LibCustomIcons'", page)
        readme = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
        self.assertIn("addon by m00nyONE and seadotarley", readme)


if __name__ == "__main__":
    unittest.main()
