#!/usr/bin/env python3
"""The raid addons' markers in the positions window (issue #532): Show's
Markers and what its items say, the reading the window asks for and never
does itself, who logged a fight and how hard it was, the ticks as the
settings keep them, and the words.

The fight is test_positions_window_gui's: zone 1196, on the map 1805 and
from MAP_AT on the map 1806, logged by '@tester' on 'Tank Char'. The world
is a made-up one (test_positions_markers.made_world): both maps are 100 m
square, 1805 from the world's corner and 1806 500 m east of it, so no place
is on both. The game's folders are the test's own, and what an addon saved
there is made up, as test_addon_markers makes it.

The window asks by its signal; a plain function of the test answers it, at
once, with what read_markers finds in those folders, as the main window does
from its thread (test_positions_wiring_gui has that)."""

import copy
import re
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import addon_markers as am
import crutch_markers
import map_world
from addon_markers import BREADCRUMBS, CRUTCH, ELMS, M0R, Found, Logger, Marker, Places
from tests.unit.dds_files import plain
from tests.unit.test_addon_markers import breadcrumbs, character, crumbs, elms, marker
from tests.unit.test_addon_markers import line as crumb
from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_positions_markers import made_world
from tests.unit.test_positions_markers_gui import grab, rgb
from tests.unit.test_positions_window_gui import (
    DEATH,
    DPS,
    MAP_AT,
    START,
    TANK,
    PositionsTestCase,
)

WORLD = {
    "zones": {"1196": [1.0, 1.0, 0, 0]},
    "maps": {"1805": [10_000, 10_000, 0, 0], "1806": [10_000, 10_000, 50_000, 0]},
    "floors": {},
    "rooms": {},
}
ON_ARENA, ON_FLOOR = START + 1500, MAP_AT + 1500   # a moment on each map
ME = Logger(character="Tank Char", handle="@tester")
KEY = "8796093000000001"            # what the game saves a character under: made up
BLUE_SQUARE, BLUE = 15, (0, 3, 220)  # an Elms Markers icon with no text, and its colour
ARENA_SPOT = (0.5, 0.3)             # where the arena's marker is, as shares of its map
NAMES = {ELMS: "Elms Markers", M0R: "M0R Markers", BREADCRUMBS: "Breadcrumbs", CRUTCH: "Crutch Alerts"}
OFF = dict.fromkeys(am.SOURCES, False)


def on_arena(x=ARENA_SPOT[0], y=ARENA_SPOT[1], number=BLUE_SQUARE) -> dict:
    """A saved Elms marker at a share of the map 1805."""
    return marker(round(x * 10_000), 200, round(y * 10_000), number)


def on_floor(x=0.6, y=0.6, number=BLUE_SQUARE) -> dict:
    """The same of the map 1806."""
    return marker(50_000 + round(x * 10_000), 200, round(y * 10_000), number)


def made(source, x=5000.0, z=3000.0, zone=1196) -> Marker:
    """A marker as a reader gives it, on the map 1805."""
    return Marker(source, zone, am.ICON, x, 0.0, z, size_cm=300.0, shape=am.SQUARE, rgba=(*BLUE, 255))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class MarkersWindowTestCase(PositionsTestCase):

    def setUp(self):
        super().setUp()
        from gui import positions_markers
        made_world(self, WORLD)
        for forget in (am.forget, positions_markers.forget):
            forget()
            self.addCleanup(forget)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        live = Path(folder.name) / "Elder Scrolls Online" / "live"
        for name in ("AddOns", "SavedVariables", "Logs"):
            (live / name).mkdir(parents=True)
        self.game = Places(live / "AddOns", live / "SavedVariables")
        self.asked = []       # every asking of a window, in order
        self.found = None     # {source: Found} to answer with, in place of the folders
        self.answering = True

    def _saved(self, *rows, size=192, name=ME.character, handle=ME.handle):
        """Elms Markers' file with *rows* in the fight's zone for the
        logging character, 3.3 m wide each."""
        elms(self.game, {handle: {KEY: character({1196: dict(enumerate(rows, 1))}, name=name,
                                                 selectedIconSize=size)}})

    def _answer(self, window, ask):
        from gui.positions_window import MarkersRead, read_markers
        if self.found is None:
            return read_markers(ask, self.game)
        nothing = Found(why=am.NOTHING_HERE)
        return MarkersRead(ask, self.game.addons,
                           {source: self.found.get(source, nothing) for source in ask.sources})

    def _made(self, ticks=None):
        """A window with no fight, its askings noted and answered."""
        from gui.positions_window import PositionsWindow
        window = PositionsWindow()
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        window.resize(1120, 700)

        def asked(ask):
            self.asked.append(ask)
            if self.answering:
                window.markers_read(self._answer(window, ask))
        window.markers_wanted.connect(asked)
        if ticks is not None:
            window.set_markers(ticks)
        return window

    def _open(self, window, entry=None, t=ON_ARENA, unit=DPS, load=True):
        from fight_reread import RereadEvent
        from gui.name_mask import NameMask
        entry = entry or self.entry
        window.open(entry, t, unit, dark=False, names=NameMask.for_entry(entry, False))
        if load:
            window.reread_done(RereadEvent("loaded", entry.locator, self.states))
        _ensure_app().processEvents()
        return window

    def _load(self, window, entry=None):
        """The fight's lines are in."""
        from fight_reread import RereadEvent
        window.reread_done(RereadEvent("loaded", (entry or self.entry).locator, self.states))
        _ensure_app().processEvents()
        return window

    def _shown(self, ticks=None, **more):
        """A window on the fight, its askings noted and answered."""
        return self._open(self._made(ticks), **more)

    def _item(self, window, source):
        return next(action for action in window.markers_menu.actions() if action.data() == source)

    def _menu(self, window):
        """Show's Markers as it is about to be shown."""
        window.markers_menu.aboutToShow.emit()
        _ensure_app().processEvents()

    def _counts(self, window):
        shown = window.canvas.markers()
        return None if shown is None else dict(shown.counts)

    def _pixel(self, window, spot=ARENA_SPOT):
        """The colour the canvas has where a place of the map is drawn."""
        canvas = window.canvas
        return rgb(grab(canvas), *canvas.projection().point(*spot))

    def _blue_near(self, window, spot=ARENA_SPOT, reach=40):
        """How many pixels within *reach* of where a place of the map is
        drawn have the marker's colour: a marker that stands on the tilted
        ground is drawn above its place."""
        canvas = window.canvas
        image = grab(canvas)
        x, y = (round(value) for value in canvas.projection().point(*spot))
        return sum(rgb(image, px, py) == BLUE
                   for px in range(max(0, x - reach), min(image.width(), x + reach))
                   for py in range(max(0, y - reach), min(image.height(), y + reach)))


# ---------------------------------------------------------------- the menu --

class TestTheMenu(MarkersWindowTestCase):

    def test_a_sub_menu_straight_after_isometric_view_with_an_item_for_each_addon(self):
        from gui.positions_window import MARKERS_MENU, MARKERS_MENU_TIP
        window = self._shown()
        actions = window.show_menu.actions()
        at = actions.index(window.markers_menu.menuAction())
        self.assertEqual(at, actions.index(window.isometric_action) + 1)
        self.assertEqual(actions.index(window.icon_menu.menuAction()), at + 1)
        self.assertEqual((window.markers_menu.title(), MARKERS_MENU), ("Markers", "Markers"))
        # The usual sentence alone, while no addon has been asked about: the
        # greyed items' reasons come under it once they are known (TestTheEntrySaysWhy)
        self.assertEqual(window.markers_menu.menuAction().toolTip(), MARKERS_MENU_TIP)
        self.assertEqual(self.asked, [])
        self.assertIn("your addons place in the world", MARKERS_MENU_TIP)
        items = window.markers_menu.actions()
        self.assertEqual([item.data() for item in items], list(am.SOURCES))
        self.assertEqual([item.text() for item in items],
                         ["Elms Markers", "M0R Markers", "Breadcrumbs", "Crutch Alerts"])
        self.assertEqual([item.text() for item in items], [am.SOURCE_NAMES[s] for s in am.SOURCES])
        self.assertTrue(all(item.isCheckable() and item.shortcut().isEmpty() for item in items))
        self.assertTrue(window.markers_menu.toolTipsVisible())

    def test_every_addon_is_off_in_a_window_told_nothing(self):
        window = self._shown()
        self.assertEqual(window.markers(), OFF)
        self.assertFalse(any(item.isChecked() for item in window.markers_menu.actions()))
        self.assertIsNone(window.canvas.markers())

    def test_with_no_fight_every_item_is_greyed_and_says_so(self):
        window = self._made({ELMS: True})
        self._menu(window)
        for item in window.markers_menu.actions():
            self.assertFalse(item.isEnabled())
            self.assertEqual(item.toolTip(), "No fight is shown")
        self.assertTrue(self._item(window, ELMS).isChecked())
        self.assertEqual(self.asked, [])

    def test_a_greyed_item_says_why_in_one_sentence_for_each_reason(self):
        said = {
            am.NO_FOLDER: "The game's AddOns folder was not found: see Settings, Display, Player icons",
            am.NO_FILE: "{addon} has saved no markers, or is not installed",
            am.UNREADABLE: "What {addon} saved could not be read",
            am.NOTHING_HERE: "{addon} has no markers for this character in this zone",
            am.SAME_NAME: "{addon} holds different markers here for two characters of this name, "
                          "so neither's are shown",
            am.SWITCHED_OFF: "The markers {addon} has for this zone are switched off in its settings, "
                             "or are for another difficulty",
        }
        # Two addons' markers are not one character's: M0R Markers saves for
        # the whole installation, and Crutch Alerts saves no markers, they
        # are in the addon's own files
        none_here = "{addon} has no markers in this zone"
        own = {M0R: {am.NOTHING_HERE: none_here},
               CRUTCH: {am.NO_FILE: "{addon} is not installed",
                        am.UNREADABLE: "The files of {addon} could not be read",
                        am.NOTHING_HERE: none_here}}
        window = self._shown()
        for why, words in said.items():
            self.found = dict.fromkeys(am.SOURCES, Found(why=why))
            self._menu(window)
            for source in am.SOURCES:
                with self.subTest(why=why, source=source):
                    item = self._item(window, source)
                    wanted = own.get(source, {}).get(why, words)
                    self.assertFalse(item.isEnabled())
                    self.assertEqual(item.toolTip(), wanted.format(addon=NAMES[source]))
                    self.assertEqual(item.toolTip().count(". "), 0)
        self.assertEqual(set(said), {am.NO_FOLDER, am.NO_FILE, am.UNREADABLE, am.NOTHING_HERE, am.SAME_NAME,
                                     am.SWITCHED_OFF})

    def test_only_the_addons_that_save_for_each_character_speak_of_this_character(self):
        """'for this character' sends a reader to look on another one:
        right for Elms Markers and Breadcrumbs, which save for each
        character, and wrong for M0R Markers, which saves for the whole
        installation, and for Crutch Alerts, whose places are the addon's
        own."""
        window = self._shown()
        self.found = dict.fromkeys(am.SOURCES, Found(why=am.NOTHING_HERE))
        self._menu(window)
        said = {source: self._item(window, source).toolTip() for source in am.SOURCES}
        self.assertEqual({source for source, words in said.items() if "this character" in words},
                         {ELMS, BREADCRUMBS})
        self.assertEqual(said[M0R], "M0R Markers has no markers in this zone")
        self.assertEqual(said[CRUTCH], "Crutch Alerts has no markers in this zone")

    def test_a_reason_not_known_reads_as_nothing_here(self):
        window = self._shown()
        self.found = dict.fromkeys(am.SOURCES, Found(why="something new"))
        self._menu(window)
        self.assertEqual(self._item(window, ELMS).toolTip(),
                         "Elms Markers has no markers for this character in this zone")
        self.assertEqual(self._item(window, BREADCRUMBS).toolTip(),
                         "Breadcrumbs has no markers for this character in this zone")
        self.assertEqual(self._item(window, M0R).toolTip(), "M0R Markers has no markers in this zone")
        self.assertEqual(self._item(window, CRUTCH).toolTip(), "Crutch Alerts has no markers in this zone")

    def test_the_reasons_as_the_folders_give_them(self):
        """Through the files: no file, a file that is no table, another
        character's markers, and two characters of the logger's name."""
        window = self._shown()
        item = self._item(window, ELMS)
        self._menu(window)
        self.assertEqual((item.isEnabled(), item.toolTip()),
                         (False, "Elms Markers has saved no markers, or is not installed"))
        saved = self.game.saved / "ElmsMarkers.lua"
        saved.write_bytes(b"return { }")
        self._menu(window)
        self.assertEqual(item.toolTip(), "What Elms Markers saved could not be read")
        saved.unlink()
        self._saved(on_arena(), name="Another Character")
        self._menu(window)
        self.assertEqual(item.toolTip(), "Elms Markers has no markers for this character in this zone")
        saved.unlink()
        elms(self.game, {ME.handle: {
            KEY: character({1196: {1: on_arena()}}, name=ME.character),
            "8796093000000002": character({1196: {1: on_arena(0.2, 0.2)}}, name=ME.character)}})
        self._menu(window)
        self.assertEqual(item.toolTip(), "Elms Markers holds different markers here for two characters "
                                         "of this name, so neither's are shown")
        self.assertFalse(item.isEnabled())

    def test_no_folder_as_the_main_window_would_find_it(self):
        """find_markers with nothing that says where the game is."""
        from gui.positions_window import find_markers
        window = self._made()
        self.answering = False
        self._open(window)
        self._menu(window)
        window.markers_read(find_markers(self.asked[-1]))
        for source in am.SOURCES:
            self.assertEqual(self._item(window, source).toolTip(),
                             "The game's AddOns folder was not found: see Settings, Display, Player icons")

    def test_an_item_with_markers_says_how_many_and_how_many_on_the_map_shown(self):
        self._saved(on_arena(), on_arena(0.4, 0.6), on_floor())
        window = self._shown()
        item = self._item(window, ELMS)
        self._menu(window)
        self.assertTrue(item.isEnabled())
        self.assertEqual(item.toolTip(), "3 markers in this zone, 2 on the map shown")
        window._go_to(ON_FLOOR)
        self._menu(window)
        self.assertEqual(item.toolTip(), "3 markers in this zone, 1 on the map shown")
        for other in (M0R, BREADCRUMBS, CRUTCH):
            self.assertFalse(self._item(window, other).isEnabled())

    def test_one_marker_and_none_on_the_map_shown(self):
        self._saved(on_floor())
        window = self._shown({ELMS: True})
        item = self._item(window, ELMS)
        self._menu(window)
        self.assertEqual((item.isEnabled(), item.isChecked()), (True, True))
        self.assertEqual(item.toolTip(), "1 marker in this zone, none on the map shown")
        self.assertIsNone(window.canvas.markers())
        self.assertNotIn("Markers:", window.canvas.accessibleDescription())

    def test_before_the_answer_an_item_says_it_is_looked_for(self):
        self._saved(on_arena())
        window = self._made()
        self.answering = False
        self._open(window)
        self._menu(window)
        item = self._item(window, CRUTCH)
        self.assertEqual((item.isEnabled(), item.toolTip()), (False, "Looking for markers from Crutch Alerts"))
        self.assertEqual(self._item(window, ELMS).toolTip(), "Looking for markers from Elms Markers")
        window.markers_read(self._answer(window, self.asked[-1]))
        self.assertTrue(self._item(window, ELMS).isEnabled())
        self.assertEqual(self._item(window, ELMS).toolTip(), "1 marker in this zone, 1 on the map shown")

    def test_a_greyed_item_keeps_its_tick_and_the_tick_is_told_on(self):
        """Ticked for a zone where the addon has markers, then a fight
        where it has none: greyed, still ticked, and still in what a later
        click saves."""
        self._saved(on_arena())
        window = self._shown({M0R: True})
        told = []
        window.markers_changed.connect(told.append)
        self._menu(window)
        greyed = self._item(window, M0R)
        self.assertEqual((greyed.isEnabled(), greyed.isChecked()), (False, True))
        self.assertTrue(window.markers()[M0R])
        self._item(window, ELMS).trigger()
        self.assertEqual(told, [{**OFF, M0R: True, ELMS: True}])
        self.assertEqual((greyed.isEnabled(), greyed.isChecked()), (False, True))


# ------------------------------------------- the greyed reasons, by keyboard --

TIP = "The markers your addons place in the world, drawn under the units"
EVERY_ADDON = "Elms Markers, M0R Markers, Breadcrumbs, Crutch Alerts"
LOOKING = "Looking for markers from {}"
NOT_INSTALLED = ["M0R Markers has saved no markers, or is not installed",
                 "Breadcrumbs has saved no markers, or is not installed", "Crutch Alerts is not installed"]


class TestTheEntrySaysWhy(MarkersWindowTestCase):
    """The keys do not land on a greyed item and a screen reader is not
    given its hover, so the Markers entry of Show says the greyed items'
    reasons itself: as its hover, and as the description of the menu."""

    def _says(self, window):
        """What the entry says: the menu's description, in sentences, as Qt
        hands it to a screen reader for the entry's sub-menu. Its hover
        says the same, the sentence and then a line for each reason."""
        from PySide6.QtGui import QAccessible
        said = window.markers_menu.accessibleDescription()
        hover = window.markers_menu.menuAction().toolTip().split("\n")
        self.assertEqual(hover[0], TIP)
        self.assertEqual(said, ". ".join(hover) + "." if hover[1:] else TIP)
        self.assertNotIn(".", "".join(line[-1:] for line in hover))     # a line ends without a full stop
        at = window.show_menu.actions().index(window.markers_menu.menuAction())
        entry = QAccessible.queryAccessibleInterface(window.show_menu).child(at)
        self.assertEqual(entry.text(QAccessible.Name), "Markers")
        self.assertEqual(entry.child(0).text(QAccessible.Name), "Markers")
        self.assertEqual(entry.child(0).text(QAccessible.Description), said)
        return said

    def _reasons(self, window):
        """The entry's words after its usual sentence, one for each
        sentence, with each greyed item's own hover found among them. An
        addon nothing was read for is spoken of only while it is being
        asked about: 'Looking for markers from ...' is then true."""
        words = self._says(window)
        greyed = [source for source in am.SOURCES if not self._item(window, source).isEnabled()]
        unasked = [source for source in greyed if source not in window.markers_awaited()
                   and self._item(window, source).toolTip() == LOOKING.format(NAMES[source])]
        said = [source for source in greyed if source not in unasked]
        if not said:
            self.assertEqual(words, TIP)
            return []
        self.assertTrue(words.startswith(TIP + ". ") and words.endswith("."), words)
        reasons = words[len(TIP) + 2:-1].split(". ")
        for source in said:
            why = self._item(window, source).toolTip()
            mine = [reason for reason in reasons if reason == why or reason.endswith(": " + why)]
            self.assertEqual(len(mine), 1, (source, words))
            self.assertIn(NAMES[source], mine[0])       # the addon is named, by the reason or before it
        for source in am.SOURCES:
            if source not in said:
                # Not spoken of: an item that can be ticked, and one nobody has asked about
                self.assertNotIn(NAMES[source], words)
        return reasons

    def _from_the_loop(self, window):
        """The window's askings answered from the event loop from here on,
        as the main window's thread answers them: after the call that
        asked has returned, and so after a menu that asked is shown."""
        from PySide6.QtCore import QTimer
        self.answering = False
        window.markers_wanted.connect(
            lambda ask: QTimer.singleShot(0, lambda: window.markers_read(self._answer(window, ask))))

    def _show(self, window):
        """Show as it is about to be shown."""
        window.show_menu.aboutToShow.emit()
        _ensure_app().processEvents()

    def test_with_nothing_greyed_it_says_the_usual_sentence(self):
        self.found = {source: Found((made(source),)) for source in am.SOURCES}
        window = self._shown()
        self._menu(window)
        self.assertTrue(all(item.isEnabled() for item in window.markers_menu.actions()))
        self.assertEqual(self._says(window), TIP)
        self.assertEqual(self._reasons(window), [])
        from gui.positions_window import MARKERS_MENU_TIP
        self.assertEqual(TIP, MARKERS_MENU_TIP)

    def test_one_addon_greyed(self):
        self.found = {source: Found((made(source),)) for source in am.SOURCES}
        self.found[BREADCRUMBS] = Found(why=am.NOTHING_HERE)
        window = self._shown()
        self._menu(window)
        self.assertEqual(self._says(window),
                         f"{TIP}. Breadcrumbs has no markers for this character in this zone.")
        self.assertEqual(self._reasons(window), [self._item(window, BREADCRUMBS).toolTip()])

    def test_the_greyed_ones_as_the_folders_give_them(self):
        """One addon with markers saved and three that are not installed:
        each greyed item's own sentence, in the menu's order."""
        self._saved(on_arena())
        window = self._shown()
        self._menu(window)
        self.assertTrue(self._item(window, ELMS).isEnabled())
        self.assertEqual(self._says(window),
                         f"{TIP}. M0R Markers has saved no markers, or is not installed. "
                         "Breadcrumbs has saved no markers, or is not installed. Crutch Alerts is not installed.")
        self.assertEqual(self._reasons(window),
                         [self._item(window, source).toolTip() for source in (M0R, BREADCRUMBS, CRUTCH)])

    def test_the_hover_has_a_line_for_each_reason(self):
        """As one line the hover of that ordinary case is 1,085 px wide in
        the hover's font, and Qt wraps none that fits the screen
        (markers_menu_words has the figures): the sentence, and under it a
        line for each greyed addon. With nothing greyed it is one line."""
        self._saved(on_arena())
        window = self._shown()
        self._menu(window)
        entry = window.markers_menu.menuAction()
        self.assertEqual(entry.toolTip(), f"{TIP}\nM0R Markers has saved no markers, or is not installed\n"
                                          "Breadcrumbs has saved no markers, or is not installed\n"
                                          "Crutch Alerts is not installed")
        self.assertNotIn("\n", window.markers_menu.accessibleDescription())
        window.hide()
        self.assertEqual(entry.toolTip(), f"{TIP}\n{EVERY_ADDON}: No fight is shown")
        self.found = {source: Found((made(source),)) for source in am.SOURCES}
        self._open(window)
        self._menu(window)
        self.assertEqual(entry.toolTip(), TIP)

    def test_all_greyed_for_each_reason_in_the_items_own_words(self):
        window = self._shown()
        for why in (am.NO_FILE, am.UNREADABLE, am.NOTHING_HERE, am.SAME_NAME, am.SWITCHED_OFF, "something new"):
            with self.subTest(why=why):
                self.found = dict.fromkeys(am.SOURCES, Found(why=why))
                self._menu(window)
                self.assertFalse(any(item.isEnabled() for item in window.markers_menu.actions()))
                # A reason that names its addon is said as it is, one for each addon
                self.assertEqual(self._reasons(window),
                                 [self._item(window, source).toolTip() for source in am.SOURCES])
        self.assertEqual(self._says(window),
                         f"{TIP}. Elms Markers has no markers for this character in this zone. "
                         "M0R Markers has no markers in this zone. "
                         "Breadcrumbs has no markers for this character in this zone. "
                         "Crutch Alerts has no markers in this zone.")

    def test_a_reason_that_names_no_addon_is_said_once_after_the_addons_names(self):
        """No fight, a fight that does not say who logged it, and no
        AddOns folder: the same sentence for all four, and not four times."""
        from fight_locator import GROUP, SELF
        window = self._made({ELMS: True})
        self.assertEqual(self._says(window), f"{TIP}. {EVERY_ADDON}: No fight is shown.")
        self.assertEqual(len(self._reasons(window)), 1)
        nobody = copy.copy(self.entry)
        nobody.locator = self.entry.locator._replace(units=tuple(
            unit._replace(kind=GROUP) if unit.kind == SELF else unit for unit in self.entry.locator.units))
        nobody.player_names = [dict(row, is_local=False) for row in self.entry.player_names]
        window.open(nobody, ON_ARENA, DPS, dark=False, names=None)
        _ensure_app().processEvents()
        self.assertEqual(self._says(window), f"{TIP}. {EVERY_ADDON}: This fight does not say who logged it, "
                                             "so whose markers to show is not known.")
        self.assertEqual(len(self._reasons(window)), 1)
        self.found = dict.fromkeys(am.SOURCES, Found(why=am.NO_FOLDER))
        self._open(window)
        self._menu(window)
        self.assertEqual(self._says(window), f"{TIP}. {EVERY_ADDON}: The game's AddOns folder was not found: "
                                             "see Settings, Display, Player icons.")
        # For three of the four, and one that can be ticked beside them
        self.found[M0R] = Found((made(M0R),))
        self._menu(window)
        self.assertEqual(self._says(window), f"{TIP}. Elms Markers, Breadcrumbs, Crutch Alerts: The game's AddOns "
                                             "folder was not found: see Settings, Display, Player icons.")
        self.assertEqual(len(self._reasons(window)), 1)

    def test_before_the_answer_it_says_what_is_looked_for_and_then_the_answer(self):
        self._saved(on_arena())
        window = self._made()
        self.answering = False
        self._open(window)
        self._menu(window)
        self.assertEqual(self._reasons(window), [f"Looking for markers from {NAMES[source]}" for source in am.SOURCES])
        window.markers_read(self._answer(window, self.asked[-1]))
        self.assertEqual(self._reasons(window),
                         ["M0R Markers has saved no markers, or is not installed",
                          "Breadcrumbs has saved no markers, or is not installed", "Crutch Alerts is not installed"])

    def test_an_addon_nobody_asked_about_is_not_said_to_be_looked_for(self):
        """A fight opened with one addon ticked, and Show never opened:
        that addon alone is asked about, and the entry says nothing of the
        others. It said 'Looking for markers from ...' of each, in Show,
        where a reader meets it before Markers is opened, with no reading
        under way. The same after the window is hidden and opened again."""
        self._saved(on_arena())
        window = self._shown({ELMS: True})
        entry = window.markers_menu.menuAction()
        for _ in range(2):
            self.assertEqual([ask.sources for ask in self.asked], [(ELMS,)])
            self.assertEqual(window.markers_awaited(), ())
            self.assertTrue(self._item(window, ELMS).isEnabled())
            self.assertEqual((self._says(window), entry.toolTip()), (TIP, TIP))
            self.assertEqual(self._reasons(window), [])
            # The items are as they were: greyed, and asked about as their menu opens
            for source in (M0R, BREADCRUMBS, CRUTCH):
                item = self._item(window, source)
                self.assertEqual((item.isEnabled(), item.toolTip()), (False, LOOKING.format(NAMES[source])))
            window.hide()
            del self.asked[:]
            self._open(window)

    def test_with_nothing_ticked_and_show_never_opened_it_says_the_usual_sentence(self):
        """A new install: nothing is asked about, so nothing is looked
        for, and the entry does not say that anything is."""
        self._saved(on_arena())
        window = self._shown()
        self.assertEqual(self.asked, [])
        self.assertFalse(any(item.isEnabled() for item in window.markers_menu.actions()))
        self.assertEqual((self._says(window), window.markers_menu.menuAction().toolTip()), (TIP, TIP))
        self.assertEqual(self._reasons(window), [])

    def test_an_addon_being_asked_about_is_said_to_be_looked_for_and_no_other(self):
        """The ticked addon's asking as a fight opens, before its answer:
        that addon is looked for, and the entry says so of it alone."""
        self._saved(on_arena())
        window = self._made({ELMS: True})
        self.answering = False
        self._open(window)
        self.assertEqual(window.markers_awaited(), (ELMS,))
        self.assertEqual(self._says(window), f"{TIP}. Looking for markers from Elms Markers.")
        self.assertEqual(self._reasons(window), ["Looking for markers from Elms Markers"])
        window.markers_read(self._answer(window, self.asked[-1]))
        self.assertEqual(window.markers_awaited(), ())
        self.assertEqual(self._says(window), TIP)

    def test_show_asks_about_every_addon_so_the_entry_has_the_reasons(self):
        """Show is where a reader meets the entry, so Show asks as it
        opens: the reasons are on the entry before Markers is opened."""
        self._saved(on_arena())
        window = self._shown()
        self._show(window)
        self.assertEqual([ask.sources for ask in self.asked], [am.SOURCES])
        self.assertEqual(self._reasons(window), NOT_INSTALLED)
        self.assertEqual(window.markers_menu.menuAction().toolTip(), "\n".join((TIP, *NOT_INSTALLED)))
        self.assertTrue(self._item(window, ELMS).isEnabled())
        # With no fight there is nothing to ask about
        window.hide()
        del self.asked[:]
        self._show(window)
        self.assertEqual(self.asked, [])
        self.assertEqual(self._says(window), f"{TIP}. {EVERY_ADDON}: No fight is shown.")

    def test_while_show_s_asking_is_under_way_every_addon_is_looked_for(self):
        self._saved(on_arena())
        window = self._made()
        self.answering = False
        self._open(window)
        self.assertEqual(self._says(window), TIP)
        self._show(window)
        self.assertEqual(window.markers_awaited(), am.SOURCES)
        self.assertEqual(self._reasons(window), [LOOKING.format(NAMES[source]) for source in am.SOURCES])
        window.markers_read(self._answer(window, self.asked[-1]))
        self.assertEqual(window.markers_awaited(), ())
        self.assertEqual(self._reasons(window), NOT_INSTALLED)

    def test_the_first_time_markers_opens_its_description_is_the_reasons(self):
        """The answer comes through the event loop, as the main window's
        thread gives it, so what the menu has at its Show event is what
        was known before it opened: that is what goes out with the opening
        menu to a screen reader. Show asked as it opened, so it is the
        reasons, the first time too. With the asking left to Markers' own
        opening it was 'Looking for markers from ...' four times, and the
        reasons only from the second open on."""
        from PySide6.QtCore import QEvent, QObject, QPoint, Qt
        from PySide6.QtTest import QTest

        class AtItsShowing(QObject):
            """A menu's description at each of its Show events."""

            def __init__(self, menu):
                super().__init__(menu)
                self.said = []
                menu.installEventFilter(self)

            def eventFilter(self, menu, event):
                if event.type() == QEvent.Show:
                    self.said.append(menu.accessibleDescription())
                return False

        self._saved(on_arena())
        window = self._made()
        self._from_the_loop(window)
        self._open(window)
        app = _ensure_app()
        heard = AtItsShowing(window.markers_menu)
        self.addCleanup(window.markers_menu.removeEventFilter, heard)
        window.show_menu.popup(window.mapToGlobal(QPoint(40, 40)))
        self.addCleanup(window.show_menu.hide)
        self.addCleanup(window.markers_menu.hide)
        app.processEvents()
        entry = window.markers_menu.menuAction()
        for _ in window.show_menu.actions():
            if window.show_menu.activeAction() is entry:
                break
            QTest.keyClick(window.show_menu, Qt.Key_Down)
            app.processEvents()
        self.assertIs(window.show_menu.activeAction(), entry)
        self.assertEqual(self._reasons(window), NOT_INSTALLED)     # on the entry, before Markers opens
        QTest.keyClick(window.show_menu, Qt.Key_Right)
        self.assertTrue(window.markers_menu.isVisible())
        self.assertEqual(heard.said, [f"{TIP}. " + ". ".join(NOT_INSTALLED) + "."])
        app.processEvents()                                        # the answer to Markers' own asking
        self.assertEqual([ask.sources for ask in self.asked], [am.SOURCES, am.SOURCES])
        self.assertEqual(window.markers_awaited(), ())
        self.assertEqual(self._reasons(window), NOT_INSTALLED)

    def test_with_show_up_the_next_fight_is_asked_about_in_full(self):
        """Show up, the entry in sight, and another fight comes (playing
        on does it): every addon is asked about for it, not the ticked
        ones alone, so the entry keeps a reason for each greyed addon.
        With Show closed the ticked ones alone are asked about."""
        from PySide6.QtCore import QPoint
        self._saved(on_arena())
        window = self._shown({ELMS: True})
        window.show_menu.popup(window.mapToGlobal(QPoint(40, 40)))
        self.addCleanup(window.show_menu.hide)
        _ensure_app().processEvents()
        self.assertTrue(window.show_menu.isVisible())
        self.assertFalse(window.markers_menu.isVisible())
        self.assertEqual(self._reasons(window), NOT_INSTALLED)
        other = copy.copy(self.entry)
        other.zone_id = "1263"
        del self.asked[:]
        self._open(window, other)
        self.assertEqual([ask.sources for ask in self.asked], [am.SOURCES])
        self.assertEqual(self._reasons(window),
                         ["Elms Markers has no markers for this character in this zone", *NOT_INSTALLED])
        window.show_menu.hide()
        del self.asked[:]
        self._open(window)
        self.assertEqual([ask.sources for ask in self.asked], [(ELMS,)])
        self.assertEqual(self._says(window), TIP)

    def test_the_reasons_follow_the_fight_shown(self):
        """Another fight, in a zone where the ticked addon has nothing:
        the entry says so at once, with the menu never opened for it, and
        says the first fight's again when that is opened. A hidden window
        has no fight."""
        self._saved(on_arena())
        window = self._shown({ELMS: True})
        self._menu(window)
        first = self._says(window)
        self.assertNotIn("Elms Markers", first)
        self.assertEqual(len(self._reasons(window)), 3)
        other = copy.copy(self.entry)
        other.zone_id = "1263"
        self._open(window, other)
        self.assertFalse(self._item(window, ELMS).isEnabled())
        self.assertIn("Elms Markers has no markers for this character in this zone", self._reasons(window))
        self.assertNotEqual(self._says(window), first)
        self._menu(window)
        self.assertEqual(self._says(window),
                         f"{TIP}. Elms Markers has no markers for this character in this zone. "
                         "M0R Markers has saved no markers, or is not installed. "
                         "Breadcrumbs has saved no markers, or is not installed. Crutch Alerts is not installed.")
        self._open(window)
        self._menu(window)
        self.assertEqual(self._says(window), first)
        window.hide()
        self.assertEqual(self._says(window), f"{TIP}. {EVERY_ADDON}: No fight is shown.")

    def test_with_the_menu_up_the_next_fight_s_reasons_replace_this_one_s(self):
        from PySide6.QtCore import QPoint
        self._saved(on_arena())
        window = self._shown()
        window.markers_menu.popup(window.mapToGlobal(QPoint(40, 40)))
        self.addCleanup(window.markers_menu.hide)
        _ensure_app().processEvents()
        self.assertTrue(window.markers_menu.isVisible())
        self.assertEqual(len(self._reasons(window)), 3)
        other = copy.copy(self.entry)
        other.zone_id = "1263"
        self._open(window, other)
        self.assertEqual(self._reasons(window),
                         [self._item(window, source).toolTip() for source in am.SOURCES])
        self.assertIn("Elms Markers has no markers for this character in this zone", self._says(window))

    def test_the_items_themselves_are_as_they_were(self):
        """Named by the addon alone, greyed with the tick kept and the
        reason in the hover: the entry's words are beside them, not in
        their place."""
        self._saved(on_arena())
        window = self._shown({M0R: True})
        self._menu(window)
        items = window.markers_menu.actions()
        self.assertEqual([item.text() for item in items], [NAMES[source] for source in am.SOURCES])
        self.assertEqual([item.isEnabled() for item in items], [True, False, False, False])
        self.assertEqual([item.isChecked() for item in items], [False, True, False, False])
        self.assertEqual(self._item(window, M0R).toolTip(), "M0R Markers has saved no markers, or is not installed")
        self.assertEqual(self._item(window, ELMS).toolTip(), "1 marker in this zone, 1 on the map shown")
        self.assertNotIn("1 marker", self._says(window))
        self.assertTrue(window.show_menu.toolTipsVisible())      # the entry's hover is shown by Show

    def test_the_keys_reach_the_entry_and_open_it_with_every_item_greyed(self):
        """What a reader without a mouse can do: Down to Markers, Right to
        open it. In the tests' style, as in the installed app's, no key
        then lands on a greyed item, whose hover is so out of reach, and
        the reasons are on the menu the keys did open."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QStyle
        window = self._shown()
        app = _ensure_app()
        window.show_menu.popup(window.mapToGlobal(QPoint(40, 40)))
        self.addCleanup(window.show_menu.hide)
        self.addCleanup(window.markers_menu.hide)
        app.processEvents()
        entry = window.markers_menu.menuAction()
        for _ in window.show_menu.actions():
            if window.show_menu.activeAction() is entry:
                break
            QTest.keyClick(window.show_menu, Qt.Key_Down)
            app.processEvents()
        self.assertIs(window.show_menu.activeAction(), entry)
        self.assertEqual([ask.sources for ask in self.asked], [am.SOURCES])     # Show asked as it opened
        QTest.keyClick(window.show_menu, Qt.Key_Right)
        app.processEvents()
        self.assertTrue(window.markers_menu.isVisible())
        self.assertEqual([ask.sources for ask in self.asked], [am.SOURCES, am.SOURCES])    # and Markers again
        self.assertFalse(any(item.isEnabled() for item in window.markers_menu.actions()))
        if not window.markers_menu.style().styleHint(QStyle.SH_Menu_AllowActiveAndDisabled):
            for _ in range(5):
                QTest.keyClick(window.markers_menu, Qt.Key_Down)
                app.processEvents()
                self.assertIsNone(window.markers_menu.activeAction())
        self.assertEqual(self._reasons(window), [self._item(window, source).toolTip() for source in am.SOURCES])

    def test_hide_names_has_no_bearing(self):
        """No player's name is in a reason: each is a sentence of the
        window's with an addon's name put in. So the entry says the same
        with Hide names on, for every state its items can have."""
        import string

        from gui import positions_window as pw
        from gui.name_mask import NameMask
        sentences = [pw.MARKERS_NO_FIGHT, pw.MARKERS_NO_LOGGER, pw.MARKERS_LOOKING, pw.MARKERS_NONE_HERE,
                     *pw.MARKERS_WHY.values(), *pw.MARKERS_WHY_M0R.values(), *pw.MARKERS_WHY_OWN.values()]
        for sentence in sentences:
            fields = {field for _text, field, _spec, _how in string.Formatter().parse(sentence) if field is not None}
            self.assertLessEqual(fields, {"addon"}, sentence)
        self.assertEqual({field for _text, field, _spec, _how in string.Formatter().parse(pw.MARKERS_WHY_OF)
                          if field is not None}, {"addons", "why"})
        people = {str(row.get(key) or "") for row in self.entry.player_names for key in ("name", "character")} - {""}
        self.assertTrue({ME.handle, ME.character} <= people and len(people) > 2)
        # Two characters of the logger's name with other markers here: the reason nearest to a name
        elms(self.game, {ME.handle: {
            KEY: character({1196: {1: on_arena()}}, name=ME.character),
            "8796093000000002": character({1196: {1: on_arena(0.2, 0.2)}}, name=ME.character)}})
        said = {}
        for hide in (False, True):
            window = self._made()
            said[hide] = [self._says(window)]
            window.open(self.entry, ON_ARENA, DPS, dark=False, names=NameMask.for_entry(self.entry, hide))
            self._load(window)
            said[hide].append(self._says(window))
            self.answering = False      # while the four are looked for
            self._menu(window)
            said[hide].append(self._says(window))
            self.assertEqual(said[hide][-1].count("Looking for markers from"), 4)
            self.answering = True
            self._menu(window)
            said[hide].append(self._says(window))
            self.assertIn("Elms Markers holds different markers here for two characters of this name", said[hide][-1])
            for why in (am.NO_FOLDER, am.NO_FILE, am.UNREADABLE, am.NOTHING_HERE, am.SWITCHED_OFF):
                self.found = dict.fromkeys(am.SOURCES, Found(why=why))
                self._menu(window)
                said[hide].append(self._says(window))
            self.found = None
        self.assertEqual(said[True], said[False])
        for words in said[True]:
            for name in people:
                self.assertNotIn(name.removeprefix("@").lower(), words.lower())

    def test_the_words_alone(self):
        from gui.positions_window import MARKERS_MENU_TIP, markers_menu_words
        self.assertEqual(markers_menu_words([]), MARKERS_MENU_TIP)
        self.assertEqual(markers_menu_words(()), MARKERS_MENU_TIP)
        self.assertEqual(markers_menu_words([("Breadcrumbs", "Breadcrumbs has no markers in this zone")]),
                         f"{TIP}. Breadcrumbs has no markers in this zone.")
        self.assertEqual(markers_menu_words([("Elms Markers", "No fight is shown")]),
                         f"{TIP}. Elms Markers: No fight is shown.")
        # In the order given; a reason shared is said where it first comes, after all it is the reason of
        mixed = [("Elms Markers", "No folder"), ("M0R Markers", "M0R Markers is not installed"),
                 ("Breadcrumbs", "No folder"), ("Crutch Alerts", "Looking for Crutch Alerts")]
        self.assertEqual(markers_menu_words(mixed),
                         f"{TIP}. Elms Markers, Breadcrumbs: No folder. M0R Markers is not installed. "
                         "Looking for Crutch Alerts.")
        # For the hover: the same, a line each and no full stop
        self.assertEqual(markers_menu_words(mixed, lines=True),
                         f"{TIP}\nElms Markers, Breadcrumbs: No folder\nM0R Markers is not installed\n"
                         "Looking for Crutch Alerts")
        self.assertEqual(markers_menu_words([], lines=True), MARKERS_MENU_TIP)
        self.assertEqual(markers_menu_words(mixed, lines=False), markers_menu_words(mixed))


# ---------------------------------------------------------- ticks and drawing --

class TestATick(MarkersWindowTestCase):

    def test_a_tick_draws_the_addons_markers_and_unticking_takes_them_away(self):
        self._saved(on_arena())
        window = self._shown()
        canvas = window.canvas
        bare = grab(canvas)
        self._menu(window)
        self.assertNotEqual(self._pixel(window), BLUE)
        self._item(window, ELMS).trigger()
        self.assertEqual(self._counts(window), {ELMS: 1})
        self.assertEqual(self._pixel(window), BLUE)
        self.assertNotEqual(grab(canvas), bare)
        self._item(window, ELMS).trigger()
        self.assertIsNone(canvas.markers())
        self.assertEqual(grab(canvas), bare)
        self.assertFalse(window.markers()[ELMS])

    def test_each_addon_is_a_switch_of_its_own(self):
        self._saved(on_arena())
        breadcrumbs(self.game, {ME.handle: {KEY: crumbs(
            {1196: {1: crumb(2000, 0, 2000, 8000, 0, 2000), 2: crumb(2000, 0, 8000, 8000, 0, 8000)}},
            name=ME.character)}})
        window = self._shown()
        self._menu(window)
        self._item(window, BREADCRUMBS).trigger()
        self.assertEqual(self._counts(window), {BREADCRUMBS: 2})
        self._item(window, ELMS).trigger()
        self.assertEqual(self._counts(window), {ELMS: 1, BREADCRUMBS: 2})
        self._item(window, BREADCRUMBS).trigger()
        self.assertEqual(self._counts(window), {ELMS: 1})
        self.assertEqual(window.markers(), {**OFF, ELMS: True})

    def test_drawn_flat_and_tilted(self):
        self._saved(on_arena())
        window = self._shown({ELMS: True})
        flat = grab(window.canvas)
        self.assertEqual(self._pixel(window), BLUE)
        window.isometric_action.trigger()
        self.assertEqual(self._counts(window), {ELMS: 1})
        self.assertGreater(self._blue_near(window), 50)
        self.assertNotEqual(grab(window.canvas), flat)
        self._item(window, ELMS).trigger()
        self.assertEqual(self._blue_near(window), 0)
        window.isometric_action.trigger()
        self.assertEqual(self._blue_near(window), 0)

    def test_the_readers_click_is_told_and_the_settings_are_not_told_back(self):
        self._saved(on_arena())
        window = self._shown()
        told = []
        window.markers_changed.connect(told.append)
        self._menu(window)
        self._item(window, ELMS).trigger()
        self.assertEqual(told, [{**OFF, ELMS: True}])
        self._item(window, ELMS).trigger()
        self.assertEqual(told, [{**OFF, ELMS: True}, OFF])
        window.set_markers({ELMS: True, CRUTCH: True})
        self.assertEqual(len(told), 2)
        self.assertEqual(window.markers(), {**OFF, ELMS: True, CRUTCH: True})
        self.assertTrue(self._item(window, CRUTCH).isChecked())
        self.assertEqual(self._counts(window), {ELMS: 1})

    def test_the_settings_ticks_come_before_any_fight(self):
        """As the main window gives them, at the window's making: nothing
        is asked for until a fight is opened, which then shows them."""
        self._saved(on_arena())
        window = self._made({ELMS: True})
        self.assertEqual(self.asked, [])
        self.assertIsNone(window.canvas.markers())
        self._open(window)
        self.assertEqual([ask.sources for ask in self.asked], [(ELMS,)])
        self.assertEqual(self._counts(window), {ELMS: 1})

    def test_what_the_settings_hold_that_is_no_tick(self):
        from gui.positions_window import marker_ticks
        for junk in (None, "", "elms", 1, True, [ELMS], (ELMS, True), 3.5, {"another addon": True},
                     {ELMS: "yes"}, {ELMS: 1}, {ELMS: None}, {ELMS: [True]}, {1: True}):
            with self.subTest(junk=junk):
                self.assertEqual(marker_ticks(junk), OFF)
        self.assertEqual(marker_ticks({ELMS: True, "another addon": True, CRUTCH: False}),
                         {**OFF, ELMS: True})
        self.assertEqual(list(marker_ticks({CRUTCH: True, ELMS: True})), list(am.SOURCES))
        window = self._made("all of them")
        self.assertEqual(window.markers(), OFF)
        self.assertFalse(any(item.isChecked() for item in window.markers_menu.actions()))


# ------------------------------------------------------------- the reading --

class Counted:
    """addon_markers.read and .places with each call noted, by plain
    functions that go on to the real ones."""

    def __init__(self, case):
        self.reads, self.looked = [], []
        read, places = am.read, am.places

        def noted_read(source, where, zone_id, logger, **more):
            self.reads.append((source, zone_id, logger, more))
            return read(source, where, zone_id, logger, **more)

        def noted_places(*args, **more):
            self.looked.append(args)
            return places(*args, **more)
        for name, noted in (("read", noted_read), ("places", noted_places)):
            patch = mock.patch.object(am, name, noted)
            patch.start()
            case.addCleanup(patch.stop)


class TestWhenTheFilesAreRead(MarkersWindowTestCase):

    def test_with_every_addon_off_nothing_is_asked_for_or_opened(self):
        """A fight opened, played, stepped to its other map and to another
        moment, redrawn in the other theme and hidden: no asking, no
        reading, no look for the folders, and the picture a window has
        that was never told of markers."""
        self._saved(on_arena(), on_floor())
        counted = Counted(self)
        plain = self._window(t=ON_ARENA)
        window = self._shown(OFF)
        self.assertEqual(grab(window.canvas), grab(plain.canvas))
        window._wall_ms = lambda: 0.0
        window.play()
        for at in (400.0, 900.0, 1500.0):
            window._wall_ms = lambda at=at: at
            window._tick()
        window.pause()
        for move in (lambda: window._go_to(ON_FLOOR), lambda: window._go_to(DEATH),
                     lambda: window.refresh(True), window.zoom_in, window.fit_view,
                     window.isometric_action.trigger, lambda: self._open(window, t=ON_FLOOR, unit=TANK)):
            move()
            _ensure_app().processEvents()
            self.assertIsNone(window.canvas.markers())
        window.hide()
        self.assertEqual((self.asked, counted.reads, counted.looked), ([], [], []))

    def test_a_fight_opened_asks_once_for_the_ticked_addons_and_no_frame_asks(self):
        self._saved(on_arena(), on_floor())
        counted = Counted(self)
        window = self._shown({ELMS: True, CRUTCH: True})
        self.assertEqual([ask.sources for ask in self.asked], [(ELMS, CRUTCH)])
        self.assertEqual([source for source, *_rest in counted.reads], [ELMS, CRUTCH])
        window._wall_ms = lambda: 0.0
        window.play()
        for at in (400.0, 900.0, 1500.0, 2600.0):
            window._wall_ms = lambda at=at: at
            window._tick()
        window.pause()
        window._go_to(ON_FLOOR)
        window._go_to(ON_ARENA)
        window.refresh(True)
        _ensure_app().processEvents()
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(len(counted.reads), 2)
        self.assertEqual(self._counts(window), {ELMS: 1})

    def test_a_tick_asks_for_the_ticked_addons_and_an_untick_for_none(self):
        self._saved(on_arena())
        self.found = dict.fromkeys(am.SOURCES, Found((made(ELMS),)))
        window = self._shown()
        self._menu(window)
        del self.asked[:]
        self._item(window, ELMS).trigger()
        self.assertEqual([ask.sources for ask in self.asked], [(ELMS,)])
        self._item(window, BREADCRUMBS).trigger()
        self.assertEqual([ask.sources for ask in self.asked], [(ELMS,), (ELMS, BREADCRUMBS)])
        self._item(window, ELMS).trigger()
        self.assertEqual(len(self.asked), 2)

    def test_an_item_not_known_to_have_markers_cannot_be_ticked(self):
        """Before the menu's answer, and for an addon with none."""
        self._saved(on_arena())
        window = self._made()
        self.answering = False
        self._open(window)
        self._menu(window)
        told = []
        window.markers_changed.connect(told.append)
        self._item(window, ELMS).trigger()
        self.assertEqual((window.markers(), told), (OFF, []))
        window.markers_read(self._answer(window, self.asked[-1]))
        self._item(window, M0R).trigger()
        self.assertEqual((window.markers(), told), (OFF, []))
        self._item(window, ELMS).trigger()
        self.assertEqual(told, [{**OFF, ELMS: True}])

    def test_the_menu_asks_for_every_addon_each_time_it_is_about_to_be_shown(self):
        window = self._shown()
        self._menu(window)
        self._menu(window)
        self.assertEqual([ask.sources for ask in self.asked], [am.SOURCES, am.SOURCES])

    def test_show_asks_for_every_addon_each_time_it_is_about_to_be_shown(self):
        """Show's Markers entry says why its greyed items are, and a
        reader meets it in Show, before Markers is opened: so every addon
        is asked about there, with none ticked too. Until Show is opened
        nothing is asked for or read."""
        self._saved(on_arena())
        counted = Counted(self)
        window = self._shown()
        self.assertEqual((self.asked, counted.reads, counted.looked), ([], [], []))
        window.show_menu.aboutToShow.emit()
        window.show_menu.aboutToShow.emit()
        self.assertEqual([ask.sources for ask in self.asked], [am.SOURCES, am.SOURCES])
        self.assertEqual([source for source, *_rest in counted.reads], [*am.SOURCES, *am.SOURCES])
        self.assertTrue(self._item(window, ELMS).isEnabled())

    def test_what_the_game_saved_since_is_seen_as_the_menu_opens(self):
        window = self._shown({ELMS: True})
        self.assertIsNone(window.canvas.markers())
        self.assertFalse(self._item(window, ELMS).isEnabled())
        self._saved(on_arena())
        self._menu(window)
        self.assertTrue(self._item(window, ELMS).isEnabled())
        self.assertEqual(self._counts(window), {ELMS: 1})

    def test_the_asking_names_the_fight_and_carries_no_widget(self):
        from gui.positions_window import MarkersAsk, MarkersFight
        window = self._shown({ELMS: True})
        (ask,) = self.asked
        self.assertEqual(ask, MarkersAsk((ELMS,), MarkersFight("1196", ME, True, None)))
        self.assertIs(type(ask), MarkersAsk)
        self.assertTrue(all(isinstance(part, (str, bool, type(None), tuple)) for part in (*ask.fight, ask.sources)))
        self.assertIsNotNone(window)

    def test_an_answer_to_an_older_asking_is_dropped(self):
        self._saved(on_arena())
        window = self._made({ELMS: True})
        self.answering = False
        self._open(window)
        self._menu(window)
        first, second = self.asked
        self.assertEqual((first.sources, second.sources), ((ELMS,), am.SOURCES))
        window.markers_read(self._answer(window, first))
        self.assertIsNone(window.canvas.markers())
        self.assertEqual(window.markers_found(), {})
        window.markers_read(self._answer(window, second))
        self.assertEqual(self._counts(window), {ELMS: 1})
        self.assertEqual(set(window.markers_found()), set(am.SOURCES))
        window.markers_read(self._answer(window, second))       # twice: the second is no one's
        window.markers_read(None)
        self.assertEqual(self._counts(window), {ELMS: 1})

    def test_an_asking_not_answered_yet_is_asked_again_with_the_next(self):
        """The menu's four, then a save of Settings before their answer: the
        newer asking is for all four still, since the older answer is
        dropped."""
        window = self._made({ELMS: True})
        self.answering = False
        self._open(window)
        self._menu(window)
        window.reread_markers()
        self.assertEqual([ask.sources for ask in self.asked], [(ELMS,), am.SOURCES, am.SOURCES])
        self.answering = True
        window.reread_markers()         # answered: the ticked addon alone from here on
        window.reread_markers()
        self.assertEqual([ask.sources for ask in self.asked][3:], [am.SOURCES, (ELMS,)])

    def test_an_answer_that_is_not_one_changes_nothing(self):
        from gui.positions_window import MarkersRead
        window = self._made({ELMS: True})
        self.answering = False
        self._open(window)
        (ask,) = self.asked
        window.markers_read(MarkersRead(ask, None, {ELMS: "markers", "another addon": Found((made(ELMS),))}))
        self.assertEqual(window.markers_found(), {})
        self.assertIsNone(window.canvas.markers())

    def test_a_hidden_window_drops_the_answer_and_the_next_open_asks_again(self):
        self._saved(on_arena())
        window = self._made({ELMS: True})
        self.answering = False
        self._open(window)
        window.hide()
        window.markers_read(self._answer(window, self.asked[0]))
        self.assertEqual(window.markers_found(), {})
        self.answering = True
        self._open(window)
        self.assertEqual(len(self.asked), 2)
        self.assertEqual(self._counts(window), {ELMS: 1})

    def test_a_window_the_system_minimised_keeps_them(self):
        """It keeps the fight and its moment, so its markers too: let go
        they were missing after a restore, which opens no fight anew."""
        from PySide6.QtGui import QHideEvent
        self._saved(on_arena())
        window = self._shown({ELMS: True})
        shown = window.canvas.markers()

        class Minimised(QHideEvent):
            def spontaneous(self):
                return True
        window.hideEvent(Minimised())
        self.assertIn(ELMS, window.markers_found())
        self.assertIs(window.canvas.markers(), shown)
        self.assertEqual(self._pixel(window), BLUE)

    def test_a_reading_that_fails_is_an_answer_all_the_same(self):
        from gui.positions_window import MarkersAsk, MarkersFight, find_markers

        def broken(*args, **more):
            raise OSError("the folder went")
        ask = MarkersAsk(am.SOURCES, MarkersFight("1196", ME, True, None))
        with mock.patch.object(am, "places", broken):
            read = find_markers(ask, "somewhere")
        self.assertIs(read.ask, ask)
        self.assertEqual(read.found, dict.fromkeys(am.SOURCES, Found(why=am.UNREADABLE)))
        self.assertIsNone(read.addons)

    def test_the_asking_finds_its_own_answer_in_the_folders_it_is_told_of(self):
        """What the main window calls on its thread: the folders beside
        the live log."""
        from gui.positions_window import MarkersAsk, MarkersFight
        self._saved(on_arena())
        ask = MarkersAsk((ELMS, M0R), MarkersFight("1196", ME, True, None))
        log = self.game.addons.parent / "Logs" / "Encounter.log"
        read = ask.find("", log, "")
        self.assertIs(read.ask, ask)
        self.assertEqual(read.addons, self.game.addons)
        self.assertEqual(len(read.found[ELMS].markers), 1)
        self.assertEqual(read.found[M0R], Found(why=am.NO_FILE))
        self.assertEqual(ask.find().found, dict.fromkeys((ELMS, M0R), Found(why=am.NO_FOLDER)))


# ------------------------------------------------------ the fight's cases --

class TestTheFightShown(MarkersWindowTestCase):

    def test_the_markers_follow_the_map_of_the_moment(self):
        self._saved(on_arena(), on_arena(0.4, 0.6), on_floor())
        window = self._shown({ELMS: True})
        self.assertEqual(self._counts(window), {ELMS: 2})
        on_the_arena = window.canvas.markers()
        window._go_to(ON_FLOOR)
        self.assertEqual(self._counts(window), {ELMS: 1})
        window._go_to(ON_ARENA)
        self.assertIs(window.canvas.markers(), on_the_arena)    # kept, not worked out again
        self.assertEqual(len(self.asked), 1)

    def test_playing_across_the_maps_change(self):
        self._saved(on_arena(), on_floor(0.2, 0.2), on_floor(0.25, 0.25))
        window = self._shown({ELMS: True}, t=MAP_AT - 400)
        self.assertEqual(self._counts(window), {ELMS: 1})
        window._wall_ms = lambda: 0.0
        window.play()
        window._wall_ms = lambda: 2200.0
        window._tick()
        self.assertTrue(window.is_playing())
        self.assertEqual(window.scene().frame, 1)
        self.assertEqual(self._counts(window), {ELMS: 2})
        window.pause()
        self.assertIn("Markers: 2 from Elms Markers.", window.canvas.accessibleDescription())

    def _worked_out(self):
        """The maps positions_markers works out and the pictures it looks
        for, noted by plain functions that go on to its own."""
        from gui import positions_markers
        noted, spots, picture = [], positions_markers.spots, positions_markers.picture

        def noted_spots(markers, zone_id, map_id, source=None):
            noted.append(("map", str(map_id)))
            return spots(markers, zone_id, map_id, source)

        def noted_picture(addons, path):
            noted.append(("picture", path))
            return picture(addons, path)
        for name, stand_in in (("spots", noted_spots), ("picture", noted_picture)):
            patch = mock.patch.object(positions_markers, name, stand_in)
            patch.start()
            self.addCleanup(patch.stop)
        return noted

    def test_every_map_of_the_fight_is_worked_out_before_a_frame_shows_it(self):
        """When the markers come, both maps at once: stepping and playing
        on to the other map works nothing out and looks for no picture."""
        self._saved(on_arena(), on_floor())
        noted = self._worked_out()
        window = self._shown({ELMS: True})
        self.assertEqual(noted, [("map", "1805"), ("map", "1806")])
        window._wall_ms = lambda: 0.0
        window.play()
        for at in (500.0, 1000.0, 3000.0, 6000.0):
            window._wall_ms = lambda at=at: at
            window._tick()
        window.pause()
        self.assertEqual(window.scene().frame, 1)
        window._go_to(ON_ARENA)
        window._go_to(ON_FLOOR)
        self.assertEqual(self._counts(window), {ELMS: 1})
        self.assertEqual(len(noted), 2)

    def test_the_maps_are_worked_out_when_the_lines_come_after_the_markers(self):
        self._saved(on_arena(), on_floor())
        noted = self._worked_out()
        window = self._shown({ELMS: True}, load=False)
        self.assertEqual(noted, [])
        self._load(window)
        self.assertEqual(noted, [("map", "1805"), ("map", "1806")])
        window._go_to(ON_FLOOR)
        self.assertEqual(len(noted), 2)

    def test_a_map_the_table_does_not_know_has_none(self):
        self._saved(on_arena(), on_floor())
        made_world(self, {**WORLD, "maps": {"1805": WORLD["maps"]["1805"]}})
        window = self._shown({ELMS: True})
        self.assertEqual(self._counts(window), {ELMS: 1})
        window._go_to(ON_FLOOR)
        self.assertIsNone(window.canvas.markers())
        self._menu(window)
        item = self._item(window, ELMS)
        self.assertEqual((item.isEnabled(), item.toolTip()), (True, "2 markers in this zone, none on the map shown"))
        self.assertNotIn("Markers:", window.canvas.accessibleDescription())

    def test_a_fight_opened_while_its_lines_are_read(self):
        """The markers are asked for at the open and drawn when the lines
        are in: no second reading for a zone where hard mode changes
        nothing."""
        self._saved(on_arena())
        window = self._shown({ELMS: True}, load=False)
        self.assertEqual(len(self.asked), 1)
        self.assertIsNone(window.canvas.markers())
        self.assertEqual(set(window.markers_found()), {ELMS})
        self._menu(window)
        self.assertEqual(self._item(window, ELMS).toolTip(), "1 marker in this zone")
        self._load(window)
        self.assertEqual(self._counts(window), {ELMS: 1})
        self.assertEqual([ask.sources for ask in self.asked], [(ELMS,), am.SOURCES])

    def test_a_fight_whose_lines_are_gone_draws_none(self):
        from fight_reread import RereadEvent
        self._saved(on_arena())
        window = self._shown({ELMS: True}, load=False)
        window.reread_done(RereadEvent("missing", self.entry.locator, error="not on disk"))
        self.assertIsNone(window.canvas.markers())
        self.assertTrue(self._item(window, ELMS).isEnabled())

    def test_the_next_fight_lets_go_of_this_ones_markers_at_once(self):
        """By the arrows, the picker or 'Play on into the next fight': a
        fight in another zone is never drawn with this one's, and its own
        are asked for."""
        self._saved(on_arena())
        window = self._made({ELMS: True})
        self._open(window)
        self.assertEqual(self._counts(window), {ELMS: 1})
        other = copy.copy(self.entry)
        other.zone_id = "1263"
        self.answering = False
        self._open(window, other)
        self.assertIsNone(window.canvas.markers())
        self.assertEqual(window.markers_found(), {})
        self.assertEqual(self.asked[-1].fight.zone_id, "1263")
        self.assertEqual(self._item(window, ELMS).toolTip(), "Looking for markers from Elms Markers")
        window.markers_read(self._answer(window, self.asked[0]))    # the first fight's, late
        self.assertEqual(window.markers_found(), {})
        window.markers_read(self._answer(window, self.asked[-1]))
        self.assertEqual(window.markers_found(), {ELMS: Found(why=am.NOTHING_HERE)})
        self.assertIsNone(window.canvas.markers())

    def test_the_same_fight_again_keeps_what_was_drawn_and_reads_again(self):
        self._saved(on_arena())
        window = self._shown({ELMS: True})
        drawn = window.canvas.markers()
        self._open(window, t=ON_ARENA + 400, unit=TANK)
        self.assertEqual(len(self.asked), 2)
        self.assertIs(window.canvas.markers(), drawn)      # the same markers: nothing made anew

    def test_a_theme_change_keeps_them(self):
        self._saved(on_arena())
        window = self._shown({ELMS: True})
        window.refresh(True)
        _ensure_app().processEvents()
        self.assertEqual(self._counts(window), {ELMS: 1})
        self.assertEqual(self._pixel(window), BLUE)
        self.assertEqual(len(self.asked), 1)

    def test_a_settings_replay_that_rebinds_the_fight_keeps_them(self):
        from gui.name_mask import NameMask
        self._saved(on_arena())
        window = self._shown({ELMS: True})
        again = copy.copy(self.entry)
        window.rebind(again, NameMask.for_entry(again, False))
        _ensure_app().processEvents()
        self.assertEqual(self._counts(window), {ELMS: 1})
        self.assertEqual(len(self.asked), 1)

    def test_the_settings_saved_reads_the_ticked_addons_again(self):
        window = self._shown({ELMS: True})
        self.assertIsNone(window.canvas.markers())
        self._saved(on_arena())
        window.reread_markers()
        self.assertEqual([ask.sources for ask in self.asked], [(ELMS,), (ELMS,)])
        self.assertEqual(self._counts(window), {ELMS: 1})

    def test_opening_another_fight_tells_a_reader_nothing_of_the_scene_before(self):
        """With markers shown, the fight before's go at the open. What a
        reader is told then is what a window with no markers tells: the new
        fight's words, and never the old scene against the new fight's
        clock."""
        self._saved(on_arena())
        other = copy.copy(self.entry)
        other.zone_id = "1263"
        start = self.entry.locator.start_ms
        other.locator = self.entry.locator._replace(start_ms=start + 600_000,
                                                    end_ms=self.entry.locator.end_ms + 600_000)
        told = {}
        for ticks in (OFF, {ELMS: True}):
            window = self._shown(ticks)
            self.assertEqual(window.canvas.markers() is not None, ticks is not OFF)
            said = told[ticks is not OFF] = []
            real = type(window.canvas).setAccessibleDescription

            def noted(words, said=said, real=real, canvas=window.canvas):
                said.append(words)
                real(canvas, words)
            window.canvas.setAccessibleDescription = noted
            window.open(other, start + 603_000, None, dark=False, names=None)
            del window.canvas.setAccessibleDescription
            self.assertIsNone(window.canvas.markers())
            window.close()
        self.assertEqual(told[True], told[False])
        self.assertEqual(len(told[True]), 1)
        self.assertNotIn("before the fight began", told[True][0])


class TestWithTheMenuUp(MarkersWindowTestCase):
    """Show's Markers really up, as a reader has it while the fight goes
    on under it: its items are for the fight and the map shown."""

    def _up(self, window):
        from PySide6.QtCore import QPoint
        window.markers_menu.popup(window.mapToGlobal(QPoint(40, 40)))
        self.addCleanup(window.markers_menu.hide)
        _ensure_app().processEvents()
        self.assertTrue(window.markers_menu.isVisible())

    def _said(self, window):
        return {source: (self._item(window, source).isEnabled(), self._item(window, source).toolTip())
                for source in am.SOURCES}

    def test_the_next_fight_is_asked_for_in_full(self):
        """Another difficulty, logger or zone, by the arrows or by playing
        on: every addon is asked about, not the ticked ones alone, and no
        item is left saying it is looked for."""
        self._saved(on_arena())
        window = self._shown()
        self._up(window)
        self.assertEqual(self._said(window)[ELMS], (True, "1 marker in this zone, 1 on the map shown"))
        normal = copy.copy(self.entry)
        normal.difficulty = "NORMAL"
        del self.asked[:]
        self._open(window, normal)
        self.assertEqual([ask.sources for ask in self.asked], [am.SOURCES])
        self.assertIs(self.asked[0].fight.veteran, False)
        said = self._said(window)
        self.assertEqual(said[ELMS], (True, "1 marker in this zone, 1 on the map shown"))
        self.assertFalse([words for _on, words in said.values() if words.startswith("Looking for")])

    def test_with_the_menu_closed_the_next_fight_asks_for_the_ticked_addons_alone(self):
        self._saved(on_arena())
        window = self._shown({CRUTCH: True})
        self._up(window)
        window.markers_menu.hide()
        normal = copy.copy(self.entry)
        normal.difficulty = "NORMAL"
        del self.asked[:]
        self._open(window, normal)
        self.assertEqual([ask.sources for ask in self.asked], [(CRUTCH,)])

    def test_opened_before_the_fight_s_lines_are_in_where_hard_mode_hangs_on_them(self):
        """The ordinary first use in such a zone: a fight opened, the menu
        opened at once, and the lines come after. They say the difficulty,
        so what the menu had read is dropped, and all of it is read
        again."""
        self._saved(on_arena())
        with mock.patch.dict(crutch_markers.HARD_MODE_HEALTH, {1196: 1_000_000}):
            window = self._open(self._made(), load=False)
            self._up(window)
            self.assertEqual([(ask.sources, ask.fight.hard_mode) for ask in self.asked], [(am.SOURCES, None)])
            self.assertTrue(self._item(window, ELMS).isEnabled())
            self._load(window)
            self.assertEqual([(ask.sources, ask.fight.hard_mode) for ask in self.asked],
                             [(am.SOURCES, None), (am.SOURCES, True)])
            said = self._said(window)
            self.assertEqual(said[ELMS], (True, "1 marker in this zone, 1 on the map shown"))
            self.assertFalse([words for _on, words in said.values() if words.startswith("Looking for")])

    def test_the_count_on_the_map_shown_follows_the_map(self):
        """Stepped to the other floor, and played on to it, with the menu
        up: the hover counts that floor's. Nothing is read for it."""
        self._saved(on_arena(), on_arena(0.4, 0.6), on_floor())
        window = self._shown({ELMS: True})
        item = self._item(window, ELMS)
        self._up(window)
        self.assertEqual(item.toolTip(), "3 markers in this zone, 2 on the map shown")
        asked = len(self.asked)
        window._go_to(ON_FLOOR)
        self.assertEqual(item.toolTip(), "3 markers in this zone, 1 on the map shown")
        self.assertEqual(self._counts(window), {ELMS: 1})
        window._go_to(MAP_AT - 400)
        self.assertEqual(item.toolTip(), "3 markers in this zone, 2 on the map shown")
        window._wall_ms = lambda: 0.0
        window.play()
        window._wall_ms = lambda: 2200.0
        window._tick()
        self.assertTrue(window.is_playing())
        self.assertEqual(window.scene().frame, 1)
        self.assertEqual(item.toolTip(), "3 markers in this zone, 1 on the map shown")
        window.pause()
        self.assertEqual(len(self.asked), asked)

    def test_with_the_menu_closed_a_frame_fills_no_item(self):
        """The items are filled as the menu opens: a frame on another map
        does not work them out for a menu nobody sees."""
        self._saved(on_arena(), on_arena(0.4, 0.6), on_floor())
        window = self._shown({ELMS: True})
        item = self._item(window, ELMS)
        self._menu(window)
        self.assertEqual(item.toolTip(), "3 markers in this zone, 2 on the map shown")
        filled, real = [], window._fill_marker_items

        def noted():
            filled.append(1)
            real()
        window._fill_marker_items = noted
        window._go_to(ON_FLOOR)
        window._go_to(ON_ARENA)
        self.assertEqual(filled, [])
        self._menu(window)
        self.assertEqual(len(filled), 2)        # as it opens, and when its answer comes


class TestThePicturesOfAReading(MarkersWindowTestCase):
    """An addon's pictures come with the answer, read where the saved files
    are read, and one that could not be opened is asked for again."""

    def setUp(self):
        super().setUp()
        folder = self.game.addons / "Made"
        folder.mkdir()
        (folder / "one.dds").write_bytes(plain(8, 8, lambda x, y: (255, 0, 0, 255)))
        self.pictured = Found((made(ELMS)._replace(picture="Made/one.dds"),))

    def _read(self, source, places, zone_id, logger, **more):
        return self.pictured if source == ELMS else Found(why=am.NOTHING_HERE)

    def test_the_answer_carries_them_and_the_window_opens_no_file(self):
        from gui import positions_markers
        from gui.positions_window import read_markers
        window = self._made({ELMS: True})
        self.answering = False
        self._open(window)
        with mock.patch.object(am, "read", self._read):
            answer = read_markers(self.asked[-1], self.game)
        self.assertEqual([Path(key).name for key in answer.pictures], ["one.dds"])
        self.assertIs(type(next(iter(answer.pictures.values()))[1]), positions_markers.Raw)
        self.assertEqual(len(positions_markers._arts), 0)
        opened, real = [], positions_markers._load

        def noted(file):
            opened.append(file)
            return real(file)
        with mock.patch.object(positions_markers, "_load", noted):
            window.markers_read(answer)
            shown = window.canvas.markers()
            self.assertIsNotNone(shown.art(shown.spots[0]))
            self.assertEqual(self._pixel(window), (255, 0, 0))
            window._go_to(ON_FLOOR)
            window._go_to(ON_ARENA)
        self.assertEqual(opened, [])

    def test_an_answer_without_them_still_draws_the_pictures(self):
        """As a test's own answer is, or one of a reader that names no
        picture: the window reads what it draws."""
        self.found = {ELMS: self.pictured}
        window = self._shown({ELMS: True})
        self.assertEqual(self._pixel(window), (255, 0, 0))

    def test_a_picture_that_could_not_be_opened_is_drawn_at_the_next_reading(self):
        held, real = [1], Path.read_bytes

        def read_bytes(path):
            if held and Path(path).name.lower() == "one.dds":
                raise PermissionError(13, "another program has it")
            return real(path)
        with mock.patch.object(Path, "read_bytes", read_bytes), mock.patch.object(am, "read", self._read):
            window = self._shown({ELMS: True})
            self.assertEqual(self._counts(window), {ELMS: 1})
            self.assertEqual(self._pixel(window), BLUE)             # its shape, for now
            first = window.canvas.markers()
            self._menu(window)                                      # read again, still held
            self.assertEqual(self._pixel(window), BLUE)
            del held[:]
            self._menu(window)
            self.assertEqual(self._pixel(window), (255, 0, 0))
            self.assertIsNot(window.canvas.markers(), first)
            drawn = window.canvas.markers()
            self._menu(window)                                      # settled: nothing is made anew
            self.assertIs(window.canvas.markers(), drawn)


# ----------------------------------------------- who logged, and how hard --

class TestWhoLogged(MarkersWindowTestCase):

    def test_the_logging_player_of_the_fight(self):
        from gui.positions_window import logger_of
        self.assertEqual(logger_of(self.entry), Logger(character="Tank Char", handle="@tester"))
        self.assertEqual(logger_of(self.entry).character_id, "")

    def test_the_locators_unit_and_then_the_players_row(self):
        from gui.positions_window import logger_of
        row = {"name": "@someone", "character": "A Character", "is_local": True, "group": 1}
        others = [{"name": "@other", "character": "Another Character", "is_local": False}]
        bare = types.SimpleNamespace(locator=None, player_names=[*others, row])
        self.assertEqual(logger_of(bare), Logger(character="A Character", handle="@someone"))
        both = copy.copy(self.entry)
        both.player_names = [row]
        self.assertEqual(logger_of(both), ME)      # the locator's first

    def test_a_logging_player_with_no_handle_is_found_by_the_name_alone(self):
        from gui.positions_window import logger_of
        row = {"name": "A Character", "character": "A Character", "is_local": True}
        self.assertEqual(logger_of(types.SimpleNamespace(player_names=[row])),
                         Logger(character="A Character", handle=""))

    def test_a_fight_with_no_logging_player(self):
        from fight_locator import GROUP, SELF
        from gui.positions_window import logger_of
        for entry in (types.SimpleNamespace(), types.SimpleNamespace(locator=None, player_names=None),
                      types.SimpleNamespace(player_names=[{"name": "@other", "character": "Another Character"}])):
            self.assertIsNone(logger_of(entry))
        nobody = copy.copy(self.entry)
        nobody.locator = self.entry.locator._replace(units=tuple(
            unit._replace(kind=GROUP) if unit.kind == SELF else unit for unit in self.entry.locator.units))
        nobody.player_names = [dict(row, is_local=False) for row in self.entry.player_names]
        self.assertIsNone(logger_of(nobody))

    def test_with_no_logging_player_nothing_is_read_and_each_item_says_why(self):
        from fight_locator import GROUP, SELF
        self._saved(on_arena())
        counted = Counted(self)
        nobody = copy.copy(self.entry)
        nobody.locator = self.entry.locator._replace(units=tuple(
            unit._replace(kind=GROUP) if unit.kind == SELF else unit for unit in self.entry.locator.units))
        nobody.player_names = [dict(row, is_local=False) for row in self.entry.player_names]
        window = self._made({ELMS: True})
        window.open(nobody, ON_ARENA, DPS, dark=False, names=None)
        _ensure_app().processEvents()
        self._menu(window)
        for item in window.markers_menu.actions():
            self.assertFalse(item.isEnabled())
            self.assertEqual(item.toolTip(), "This fight does not say who logged it, so whose markers "
                                             "to show is not known")
        self.assertTrue(self._item(window, ELMS).isChecked())
        self.assertEqual((self.asked, counted.reads, counted.looked), ([], [], []))
        self.assertIsNone(window.canvas.markers())


class TestHowHard(MarkersWindowTestCase):

    def _reads(self):
        """addon_markers.read's calls, noted by a plain function in its
        place that finds nothing."""
        calls = []

        def noted(source, places, zone_id, logger, **more):
            calls.append((source, places, zone_id, logger, more))
            return Found(why=am.NOTHING_HERE)
        patch = mock.patch.object(am, "read", noted)
        patch.start()
        self.addCleanup(patch.stop)
        return calls

    def test_the_zone_the_logger_and_the_difficulty_as_they_reach_the_reader(self):
        calls = self._reads()
        self._shown({ELMS: True, CRUTCH: True})
        self.assertEqual(calls, [
            (ELMS, self.game, "1196", ME, {"veteran": True, "hard_mode": None}),
            (CRUTCH, self.game, "1196", ME, {"veteran": True, "hard_mode": None})])

    def test_veteran_is_the_zones_line(self):
        from gui.positions_window import veteran_of
        self.assertIs(veteran_of(self.entry), True)
        for said, wanted in (("VETERAN", True), ("NORMAL", False), ("NONE", None), ("", None), (None, None),
                             ("veteran", None), (True, None)):
            self.assertIs(veteran_of(types.SimpleNamespace(difficulty=said)), wanted, said)
        self.assertIsNone(veteran_of(types.SimpleNamespace()))
        calls = self._reads()
        normal = copy.copy(self.entry)
        normal.difficulty = "NORMAL"
        self._open(self._made({CRUTCH: True}), normal)
        self.assertEqual([call[4] for call in calls], [{"veteran": False, "hard_mode": None}])

    def test_the_greatest_health_of_each_hostile_unit(self):
        from gui.positions_window import healths_of
        healths = healths_of(self.states)
        self.assertIn(1_000_000, healths)                 # the boss
        self.assertTrue(all(isinstance(health, int) for health in healths))
        self.assertNotIn(50_000, healths)                 # the tank's
        self.assertNotIn(18_000, healths)                 # the damage dealer's
        hostile = [track for track in self.states.tracks
                   if track.unit is not None and track.unit.kind in ("boss", "enemy") and len(track)]
        self.assertEqual(len(healths), len(hostile))
        self.assertGreater(len(healths), 1)

    def test_hard_mode_is_known_when_the_fights_lines_are_in(self):
        """In a zone where a set of Crutch Alerts hangs on it: asked first
        with hard mode unknown, and again once the boss's health says."""
        calls = self._reads()
        with mock.patch.dict(crutch_markers.HARD_MODE_HEALTH, {1196: 1_000_000}):
            window = self._shown({CRUTCH: True}, load=False)
            self.assertEqual([call[4] for call in calls], [{"veteran": True, "hard_mode": None}])
            self._load(window)
            self.assertEqual([call[4] for call in calls], [{"veteran": True, "hard_mode": None},
                                                           {"veteran": True, "hard_mode": True}])
            for move in (lambda: window._go_to(ON_FLOOR), lambda: window.refresh(True)):
                move()
            self.assertEqual(len(calls), 2)

    def test_not_hard_mode_when_no_unit_has_the_hard_bosss_health(self):
        calls = self._reads()
        with mock.patch.dict(crutch_markers.HARD_MODE_HEALTH, {1196: 1_000_001}):
            self._shown({CRUTCH: True})
        self.assertEqual(calls[-1][4], {"veteran": True, "hard_mode": False})

    def test_what_was_read_for_another_difficulty_is_let_go(self):
        """The markers read before the health was known are not drawn once
        it says hard mode: the answer for it is waited for."""
        with mock.patch.dict(crutch_markers.HARD_MODE_HEALTH, {1196: 1_000_000}):
            self.found = {CRUTCH: Found((made(CRUTCH),))}
            window = self._shown({CRUTCH: True}, load=False)
            self.assertEqual(set(window.markers_found()), {CRUTCH})
            self.answering = False
            self._load(window)
            self.assertEqual(window.markers_found(), {})
            self.assertIsNone(window.canvas.markers())
            self.assertIs(self.asked[-1].fight.hard_mode, True)
            window.markers_read(self._answer(window, self.asked[-1]))
            self.assertEqual(self._counts(window), {CRUTCH: 1})


# ---------------------------------------------------------------- the words --

class TestTheWords(MarkersWindowTestCase):

    def test_the_description_names_each_addon_drawn_and_how_many(self):
        self.found = {ELMS: Found((made(ELMS), made(ELMS, 4000.0), made(ELMS, 55_000.0))),
                      CRUTCH: Found((made(CRUTCH, 6000.0),))}
        window = self._shown()
        said = window.canvas.accessibleDescription()
        self.assertNotIn("Markers", said)
        self._menu(window)
        self._item(window, CRUTCH).trigger()
        self.assertTrue(window.canvas.accessibleDescription().endswith("Markers: 1 from Crutch Alerts."))
        self._item(window, ELMS).trigger()
        now = window.canvas.accessibleDescription()
        self.assertTrue(now.endswith("Markers: 2 from Elms Markers, 1 from Crutch Alerts."), now)
        self.assertEqual(window.table.accessibleDescription(), now)
        self.assertTrue(now.startswith(said.rstrip(".")))
        self._item(window, ELMS).trigger()
        self._item(window, CRUTCH).trigger()
        self.assertEqual(window.canvas.accessibleDescription(), said)

    def test_only_what_is_on_the_map_shown(self):
        self.found = {ELMS: Found((made(ELMS), made(ELMS, 52_000.0, 2000.0), made(ELMS, 52_500.0, 2500.0))),
                      BREADCRUMBS: Found((made(BREADCRUMBS, 52_000.0, 2500.0),))}
        window = self._shown({ELMS: True, BREADCRUMBS: True})
        self.assertTrue(window.canvas.accessibleDescription().endswith("Markers: 1 from Elms Markers."))
        window._go_to(ON_FLOOR)
        self.assertTrue(window.canvas.accessibleDescription().endswith(
            "Markers: 2 from Elms Markers, 1 from Breadcrumbs."))

    def _told(self, window):
        said = re.search(r"Markers: [^.]*", window.canvas.accessibleDescription())
        return said.group(0) if said else ""

    def test_only_what_is_in_the_picture(self):
        """A map has more than the fight's room. The words follow the view, as
        they do for the walls, in the isometric one by the slanted area it
        shows; the item's hover has the map's."""
        self._saved(on_arena(), on_arena(0.6, 0.6), on_arena(0.2, 0.8), on_arena(0.7, 0.25))
        window = self._shown({ELMS: True})
        canvas = window.canvas
        self.assertEqual(self._told(window), "Markers: 2 from Elms Markers")
        self.assertIn("Markers: 2 from Elms Markers.", window.moment_text())
        self._menu(window)
        self.assertEqual(self._item(window, ELMS).toolTip(), "4 markers in this zone, 4 on the map shown")
        window.isometric_action.trigger()
        x0, x1, y0, y1 = canvas.visible_box()
        self.assertTrue(x0 < 0.2 and 0.7 < x1 and y0 < 0.25 and 0.8 < y1)      # all four are in the bounds
        self.assertEqual(self._told(window), "Markers: 2 from Elms Markers")
        for _press in range(6):
            window.zoom_out_button.click()
        self.assertEqual(self._told(window), "Markers: 4 from Elms Markers")
        window.fit_view()
        self.assertEqual(self._told(window), "Markers: 2 from Elms Markers")
        canvas.zoom_by(30, canvas.point_of(TANK))       # in on a unit with no marker near it
        self.assertEqual(self._told(window), "")
        self.assertNotIn("Markers", window.moment_text())
        self.assertEqual(self._counts(window), {ELMS: 4})

    def test_a_text_that_hide_names_leaves_out_is_not_among_them(self):
        """A marker that is a text alone is not in the picture when the text
        names a player: the words go by the mask the canvas has."""
        from gui.name_mask import NameMask
        other = next(row["name"] for row in self.entry.player_names
                     if row["name"] and row["name"] != ME.handle).removeprefix("@")
        self.found = {M0R: Found((made(M0R), made(M0R, 4600.0)._replace(shape=am.NONE, text=f"MT{other}2")))}
        window = self._shown({M0R: True})
        self.assertEqual(self._told(window), "Markers: 2 from M0R Markers")
        for hide, told in ((True, "Markers: 1 from M0R Markers"), (False, "Markers: 2 from M0R Markers")):
            window.rebind(self.entry, NameMask.for_entry(self.entry, hide))
            self.assertEqual(self._told(window), told)

    def test_the_words_alone(self):
        from gui.positions_window import markers_words
        self.assertEqual(markers_words({ELMS: 14, CRUTCH: 6}), "Markers: 14 from Elms Markers, 6 from Crutch Alerts")
        self.assertEqual(markers_words({ELMS: 0, M0R: 1}), "Markers: 1 from M0R Markers")
        for none in (None, {}, {ELMS: 0}):
            self.assertEqual(markers_words(none), "")

    def test_ctrl_c_copies_them_with_the_moment(self):
        from PySide6.QtGui import QGuiApplication
        self._saved(on_arena())
        window = self._shown({ELMS: True})
        self._active(window)
        QGuiApplication.clipboard().setText("")
        self._press(window, "Ctrl+C")
        text = QGuiApplication.clipboard().text()
        self.assertIn("Markers: 1 from Elms Markers.\n", text)
        self.assertEqual(text, window.moment_text())
        self._item(window, ELMS).trigger()
        self._press(window, "Ctrl+C")
        self.assertNotIn("Markers:", QGuiApplication.clipboard().text())

    def test_a_tick_while_playing_plays_on_and_the_next_describing_frame_says_it(self):
        self._saved(on_arena())
        window = self._shown()
        self._menu(window)
        window._wall_ms = lambda: 0.0
        window.play()
        said = window.canvas.accessibleDescription()
        self._item(window, ELMS).trigger()
        self.assertTrue(window.is_playing())
        self.assertEqual(self._counts(window), {ELMS: 1})
        self.assertEqual(window.canvas.accessibleDescription(), said)
        window._wall_ms = lambda: 1100.0
        window._tick()
        self.assertIn("Markers: 1 from Elms Markers.", window.canvas.accessibleDescription())
        window.pause()


class TestTheGuideAndTheChangelog(unittest.TestCase):

    ROOT = Path(__file__).resolve().parents[2]

    def test_the_guide_says_what_markers_draws(self):
        """Where Show's choices are listed, after Isometric view as in the
        menu: whose markers, from where and how fresh, the greyed item, and
        that the choice is saved."""
        from gui.positions_window import ICON_MENU, ISOMETRIC_ITEM, MARKERS_MENU
        guide = (self.ROOT / "docs" / "user-guide.md").read_text(encoding="utf-8")
        show = next(line for line in guide.splitlines() if line.startswith("- **Show** picks"))
        about = show[show.index(f"**{MARKERS_MENU}** draws"):show.index(f"**{ICON_MENU}** makes")]
        for words in ("the markers your raid addons place in the world", "under the units",
                      "each addon a switch of its own",
                      "Elms Markers, M0R Markers, Breadcrumbs and Crutch Alerts",
                      "the character who logged the fight", "as the game last saved them",
                      "`/reloadui`", "is greyed out, and its hover says why",
                      # The reasons one step up, for a reader without a mouse (TestTheEntrySaysWhy)
                      ("as does the hover of Markers itself, which is also what a screen reader is given as "
                       "that menu's description"),
                      "All are off to begin with, and the choice is saved"):
            self.assertIn(words, about)
        self.assertEqual(about.count(". "), 8)
        # Whose they are, addon by addon: only two of the four keep them for each character
        whose = about[about.index("Elms Markers and Breadcrumbs keep"):about.index("They are read as")]
        self.assertIn("Elms Markers and Breadcrumbs keep markers for each character, and the ones shown are those "
                      "of the character who logged the fight", whose)
        self.assertIn("M0R Markers keeps one set on this computer, shown whoever logged the fight", whose)
        self.assertIn("Crutch Alerts' places come with the addon", whose)
        # What a reader may take for a fault: whose settings, the addon's own switch, and a size not read
        for words in ("for the account that logged the fight, or by its own defaults for an account not in that file",
                      "An addon ticked here shows its markers even while it is switched off in the game",
                      "drawn without the icon size set in OdySupportIcons",
                      "drawn for the whole fight, also those the addon shows in one phase of it only",
                      "the small map has no markers",
                      "An addon with no markers for the fight's zone, or with those switched off in its settings"):
            self.assertIn(words, about)
        # Floors over one another: the two rooms whose heights the map table has, and what is drawn elsewhere
        self.assertIn("Where one floor lies over another, a marker is drawn on the map of each", about)
        self.assertIn("Lord Falgravn's three floors and of the Reef Guardian's room and the cave under it, and there "
                      "a marker is on its own floor alone", about)
        self.assertEqual(sorted(map_world._table().floors), [1806, 1807, 1808, 2183, 2184])
        self.assertLess(show.index(f"**{ISOMETRIC_ITEM}** tilts"), show.index(f"**{MARKERS_MENU}** draws"))
        self.assertEqual(show.count(f"**{MARKERS_MENU}**"), 1)
        for name in am.SOURCE_NAMES.values():
            self.assertIn(name, about)

    def test_the_guide_says_which_labels_hide_names_leaves_out(self):
        """Under Hiding other players' names, with the rule's own number, what
        is not known for a name, and the way out."""
        from gui import positions_markers
        self.assertEqual(positions_markers.NAME_LEAST, 5)
        guide = (self.ROOT / "docs" / "user-guide.md").read_text(encoding="utf-8")
        part = guide[guide.index("\n## Hiding other players' names"):guide.index("\n## Settings")]
        about = next(line for line in part.splitlines() if line.startswith("- **Your raid addons' markers**"))
        for words in ("a word of five letters or more of either, is left out and its shape stays",
                      "a shorter part of a name, a nickname or a player who is not in the fight",
                      f"untick **{am.SOURCE_NAMES[M0R]}**"):
            self.assertIn(words, about)
        page = (self.ROOT / "docs" / "security.md").read_text(encoding="utf-8")
        self.assertIn("or a word of five letters or more of one", page)

    def test_the_guide_s_addons_folder_entry_speaks_of_the_markers_too(self):
        """A greyed item sends the reader to Settings, Display, Player
        icons for the AddOns folder: the guide's entry there says that the
        folder is the markers' too, and links to the replay."""
        from gui.positions_window import MARKERS_WHY
        self.assertIn("see Settings, Display, Player icons", MARKERS_WHY[am.NO_FOLDER])
        guide = (self.ROOT / "docs" / "user-guide.md").read_text(encoding="utf-8")
        entry = next(line for line in guide.splitlines() if line.startswith("- **Player icons**"))
        self.assertIn("*AddOns folder* is where the app looks for the addon, and for the raid addons whose "
                      "markers the [Fight replay](#positions) draws", entry)
        # Both folders the markers are read from, as Settings' own help names them
        self.assertIn(f"The app only reads the folder, and the {am.SAVED} folder beside it, where the game "
                      "keeps what those addons saved.", entry)
        self.assertNotIn("only reads the folder.", entry)
        self.assertIn("## Positions", guide.splitlines())      # where that link goes

    def test_the_security_page_says_when_the_addons_files_are_read(self):
        """docs/security.md, What the app takes in: the moments the window
        asks at, as TestWhenTheFilesAreRead and TestWithTheMenuUp have
        them. Show's own opening is one of them: the Markers entry says
        why its greyed items are, and a reader meets it there."""
        page = (self.ROOT / "docs" / "security.md").read_text(encoding="utf-8")
        ticked = ("The addons ticked under Show, Markers are read when a fight is opened there (once more if its "
                  "lines say another difficulty), when one is ticked and when Settings is saved.")
        every = ("All four are read each time the replay's Show menu is opened, again as its Markers menu is, and "
                 "when the fight changes while either is open")
        for words in (ticked, every, "With none ticked and Show never opened, none of these files is opened."):
            self.assertIn(words, page)
        self.assertNotIn("that menu never opened", page)     # when Markers alone asked

    def test_the_changelog_says_it(self):
        """In its fragment, and under a version's heading once a release
        has gathered it."""
        fragment = self.ROOT / "changelog.d" / "532-addon-markers.md"
        text = (fragment if fragment.exists() else self.ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        entry = next(line for line in text.splitlines() if line.startswith("- ") and "(#532)" in line)
        for words in ("**Fight replay: your raid addons' markers** (#532)", "**Show** → **Markers**",
                      "Elms Markers, M0R Markers, Breadcrumbs and Crutch Alerts",
                      "Elms Markers' and Breadcrumbs' are the ones of the character who logged the fight",
                      "M0R Markers' the set saved on this computer",
                      "Crutch Alerts' the places that come with the addon", "greyed out",
                      ("its hover says why, as does the hover of **Markers** itself, which is also what a screen "
                       "reader is given as that menu's description"), "off to begin with"):
            self.assertIn(words, entry)
        self.assertFalse(entry.endswith("."))


if __name__ == "__main__":
    unittest.main()
