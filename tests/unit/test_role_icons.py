#!/usr/bin/env python3
"""The role as an icon (issue #556, gui.role_icons): the three drawings and
the pictures made of them, the link a page draws one with, the four tables
that have them (the fight's, Healing, Deaths and Instance), their hover, the
search, its highlight and what a screen reader hears; and the letter wherever
there is no icon to draw: a companion, a role the app does not know, a page
without pictures, and every copy, a selection's too.

The fight replay's own use of them is in test_positions_badge_gui."""

import copy
import os
import re
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from build_session import fights

from tests.unit.test_companions import _companion, _companion_added
from tests.unit.test_fight_deaths_render import _entry as deaths_entry
from tests.unit.test_fight_tabs_gui import FightTabsTestCase
from tests.unit.test_group_healing_tab import _page_fight
from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_healing_done import COMPANION_HEAL, heal
from tests.unit.test_hits_before_line import _player

ROLES = ("T", "H", "D")
NO_ICON = ("C", "U", "", None, "t", "Tank")


def _entry():
    """The shared session's fight, with a player of each role, one whose
    role the app does not know (#323), one who left and a companion."""
    entry = copy.deepcopy(fights()[0])
    base = entry.players[0]

    def like(unit_id, name, role, **more):
        return dict(copy.deepcopy(base), unit_id=unit_id, name=name, role=role, masteries=[], **more)
    entry.players = [
        like("21", "@tank", "T"), like("22", "@healer", "H"), like("23", "@damage", "D"),
        like("24", "@unknown", "U"), like("25", "@gone", "H", left=True),
        like("26", "@brainsnorkel's Companion", "C", companion=True)]
    return entry


def _with_roles(entry, **roles):
    """*entry*, whose log gave its players no role, with these by name."""
    for player in entry.players:
        player["role"] = roles.get(str(player["name"]).lstrip("@"), player["role"])
    return entry


def _healed(*lines, **options):
    """The Healing tab's fight: @templar a healer, @third a tank."""
    return _with_roles(_page_fight(*lines, **options), templar="H", third="T", brainsnorkel="D")


def _row_of(page: str, name: str) -> str:
    """The first <tr> of *page* that names *name*."""
    for row in re.findall(r"<tr>.*?</tr>", page, re.DOTALL):
        if name in row:
            return row
    raise AssertionError(f"no row for {name}")


def _cells(row: str) -> list:
    return re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)


def _words(cell: str) -> str:
    return re.sub(r"<[^>]+>", "", cell).strip()


def _role_middle(view, name: str, column: int) -> float:
    """Where the middle of the role lies, across, in the table row of *view*
    that names *name*: the icon's, or the letter's."""
    from PySide6.QtGui import QTextCursor
    cursor = view.document().find(name)
    while cursor.currentTable() is None:   # named above the table as well
        cursor = view.document().find(name, cursor)
    table = cursor.currentTable()
    cell = table.cellAt(table.cellAt(cursor).row(), column)
    ends = [QTextCursor(end) for end in (cell.firstCursorPosition(), cell.lastCursorPosition())]
    return sum(view.cursorRect(end).left() for end in ends) / 2


def _found(view, text: str) -> list:
    """The search's highlight on every icon of *view* that *text* finds, as
    the window asks for it."""
    from PySide6.QtGui import QColor, QTextCharFormat
    from PySide6.QtWidgets import QTextEdit
    amber = QTextCharFormat()
    amber.setBackground(QColor("#ffd54f"))
    amber.setForeground(QColor("#000000"))
    selections = []
    for cursor in view.anchor_matches(text):
        selection = QTextEdit.ExtraSelection()
        selection.cursor, selection.format = cursor, amber
        selections.append(selection)
    return selections


def _view(case, pt: float, icons):
    """(a view on the screen in a font of *pt* points, what its pages take
    of that font). One that is not shown lays nothing out: any page in it
    is 0 high. It is wide enough for every line in any font: an icon is a
    few pixels wider than a letter, and in a narrow view a line more wraps
    for that."""
    from PySide6.QtGui import QFont, QFontMetrics

    from gui.fight_view import FightView
    view = FightView(icons=icons)
    case.addCleanup(view.deleteLater)
    font = QFont(view.font())
    font.setPointSizeF(pt)
    view.setFont(font)
    view.resize(4000, 900)
    view.show()
    return view, {"base_pt": pt, "line_px": QFontMetrics(font).height()}


def _height(view, page: str) -> float:
    view.setHtml(page)
    _ensure_app().processEvents()
    return view.document().documentLayout().documentSize().height()


def _as_high_as_with_letters(case, page_of, icons) -> None:
    """At 100 and 200% text the page *page_of*(look) gives is no higher than
    with a letter in the place of each role's icon."""
    for pt in (9.0, 18.0):
        view, look = _view(case, pt, icons)
        with mock.patch("gui.role_icons.icon_html", return_value=""):
            letters = _height(view, page_of(look))
        case.assertGreater(letters, 100)
        case.assertLessEqual(_height(view, page_of(look)), letters, pt)
        # An icon is a little over the line, and its cell gives back the
        # padding for it. On a runner with no fonts some rows are as high
        # either way, so the cells are asked as well
        cells = re.findall(r'<td[^>]*>(?=<a href="esolog:role/)', page_of(look))
        case.assertGreater(len(cells), 0)
        for cell in cells:
            case.assertRegex(cell, r"padding(:0'|-top:0;padding-bottom:0;)")


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestThePictures(unittest.TestCase):

    def setUp(self):
        _ensure_app()

    def test_three_roles_have_a_drawing_and_nothing_else_has(self):
        from gui import role_icons
        self.assertEqual(tuple(role_icons.NAMES), ROLES)
        for role in ROLES:
            box = role_icons.path(role).boundingRect()
            self.assertTrue(0 <= box.left() and box.right() <= role_icons.GRID, (role, box))
            self.assertTrue(0 <= box.top() and box.bottom() <= role_icons.GRID, (role, box))
        for role in NO_ICON:
            self.assertIsNone(role_icons.path(role), role)
            self.assertIsNone(role_icons.placed(role, 0, 0, 16), role)
            self.assertIsNone(role_icons.image(role, "#1565c0", 16), role)

    def test_a_drawing_is_put_in_the_square_it_is_given(self):
        from gui import role_icons
        for role in ROLES:
            drawn, there = role_icons.path(role).boundingRect(), role_icons.placed(role, 100, 50, 32).boundingRect()
            self.assertAlmostEqual(there.left(), 100 + 2 * drawn.left(), places=6)
            self.assertAlmostEqual(there.top(), 50 + 2 * drawn.top(), places=6)
            self.assertAlmostEqual(there.width(), 2 * drawn.width(), places=6)

    def test_a_picture_is_the_drawing_in_its_colour_at_the_screens_pixels(self):
        from PySide6.QtGui import QColor

        from gui import role_icons
        pictures = {}
        for role, inside in (("T", (8, 8)), ("H", (8, 8)), ("D", (8, 8))):
            for px in (16, 20, 32):
                for dpr in (1.0, 1.5, 2.0):
                    image = role_icons.image(role, "#1565c0", px, dpr)
                    self.assertEqual((image.width(), image.height()), (round(px * dpr),) * 2)
                    self.assertEqual(image.devicePixelRatio(), dpr)
                    x, y = (round(v * px * dpr / role_icons.GRID) for v in inside)
                    self.assertEqual(image.pixelColor(x, y), QColor("#1565c0"), (role, px, dpr))
                    self.assertEqual(image.pixelColor(0, 0).alpha(), 0, (role, px, dpr))
                    pictures[role, px, dpr] = image
        for px in (16, 20, 32):
            self.assertEqual(len({bytes(pictures[role, px, 1.0].constBits()) for role in ROLES}), 3)
        # Kept for the session, one for each role, colour, size and ratio
        self.assertIs(role_icons.image("T", "#1565C0", 16, 1.0), pictures["T", 16, 1.0])
        self.assertIsNot(role_icons.image("T", "#c62828", 16, 1.0), pictures["T", 16, 1.0])

    def test_a_picture_can_have_a_ground(self):
        """Which the search draws a found one on."""
        from PySide6.QtGui import QColor

        from gui import role_icons
        for role in ROLES:
            image = role_icons.image(role, "#000000", 16, 1.0, "#ffd54f")
            self.assertEqual(image.pixelColor(8, 8), QColor("#000000"))
            self.assertEqual(image.pixelColor(0, 0), QColor("#ffd54f"))
            self.assertEqual(role_icons.image(role, "#000000", 16).pixelColor(0, 0).alpha(), 0)

    def test_a_bad_size_or_colour_draws_nothing(self):
        from gui import role_icons
        self.assertIsNone(role_icons.image("T", "#1565c0", 0))
        self.assertIsNone(role_icons.image("T", "#1565c0", -4))
        self.assertIsNone(role_icons.image("T", "no colour", 16))


class TestTheLink(unittest.TestCase):

    def test_it_is_named_by_its_role_and_asks_for_its_picture(self):
        from gui import role_icons
        link = role_icons.icon_html("H", object(), 20, "#2e7d32")
        self.assertIn('href="esolog:role/H"', link)
        self.assertIn('src="role:H?color=2e7d32&amp;px=20"', link)
        self.assertIn('width="20" height="20"', link)
        self.assertIn('alt="Healer"', link)
        self.assertEqual(role_icons.address("H", "#2e7d32", 20), "role:H?color=2e7d32&px=20")
        self.assertEqual(role_icons.address("H", "#000000", 20, "#ffd54f"), "role:H?color=000000&px=20&on=ffd54f")
        self.assertEqual(role_icons.tooltips(), {
            "esolog:role/T": "<b>Tank</b>", "esolog:role/H": "<b>Healer</b>", "esolog:role/D": "<b>DPS</b>"})
        self.assertEqual(role_icons.find_names(), {
            "esolog:role/T": "Tank", "esolog:role/H": "Healer", "esolog:role/D": "DPS"})

    def test_there_is_none_without_pictures_or_for_another_role(self):
        from gui import role_icons
        for role in ROLES:
            self.assertEqual(role_icons.icon_html(role, None, 20, "#2e7d32"), "")
        for role in NO_ICON:
            self.assertEqual(role_icons.icon_html(role, object(), 20, "#2e7d32"), "", role)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheFightTable(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from gui.icon_cache import IconCache
        self.icons = IconCache()

    def _page(self, dark=False, icons="cache", detailed=False, **more):
        from gui.fight_render import render_html
        return render_html(_entry(), detailed, dark=dark,
                           icons=self.icons if icons == "cache" else icons, **more)

    def test_each_players_row_begins_with_their_roles_icon_in_its_colour(self):
        from gui.fight_render import _theme
        for dark in (False, True):
            page, roles = self._page(dark), _theme(dark)["roles"]
            for name, role in (("@tank", "T"), ("@healer", "H"), ("@damage", "D")):
                cells = _cells(_row_of(page, name))
                self.assertIn(f'src="role:{role}?color={roles[role].lstrip("#")}&amp;px=', cells[0], name)
                self.assertEqual(_words(cells[0]), "", name)
                self.assertIn("esolog:class/", cells[1], name)
                self.assertIn(name, cells[2])

    def test_it_is_as_large_as_the_class_icon_beside_it(self):
        for line_px in (0, 16, 32):
            row = _row_of(self._page(line_px=line_px), "@tank")
            role, icon = re.findall(r'<img src="(?:role|icon):[^"]*" width="(\d+)" height="(\d+)"', row)[:2]
            self.assertEqual(role, icon)
            self.assertEqual(role[0], role[1])

    def test_a_player_who_left_has_it_in_the_muted_colour(self):
        from gui.fight_render import _theme
        for dark in (False, True):
            cell = _cells(_row_of(self._page(dark), "@gone"))[0]
            self.assertIn(f'role:H?color={_theme(dark)["muted"].lstrip("#")}&amp;', cell)

    def test_a_companion_and_a_role_the_app_does_not_know_keep_their_letters(self):
        page = self._page()
        for name, letter in (("Companion", "C"), ("@unknown", "U")):
            cell = _cells(_row_of(page, name))[0]
            self.assertEqual(cell, letter, name)

    def test_without_pictures_every_row_has_its_letter(self):
        page = self._page(icons=None)
        self.assertNotIn("role:", page)
        self.assertNotIn("esolog:role/", page)
        self.assertEqual([_cells(_row_of(page, name))[0] for name in (
            "@tank", "@healer", "@damage", "@unknown", "@gone", "Companion")], ["T", "H", "D", "U", "H", "C"])

    def test_the_letters_stand_in_the_icons_column(self):
        """In the middle of it, at 100 and 200% text. (At its left edge
        they stood 5 to 7 px off, and 10 at 200%.)"""
        for pt in (9.0, 18.0):
            view, look = _view(self, pt, self.icons)
            _height(view, self._page(**look))
            icon = _role_middle(view, "@tank", 0)
            for name in ("@unknown", "Companion"):
                self.assertAlmostEqual(_role_middle(view, name, 0), icon, delta=1.5, msg=(pt, name))

    def test_the_copies_keep_the_letters(self):
        """A paste carries text alone, in both of Copy fight's forms, for
        Discord and plain."""
        from gui.fight_render import render_plain_text
        from gui.name_mask import DiscordMask, NameMask
        entry = _entry()
        for mask in (DiscordMask, NameMask):
            text = render_plain_text(entry, names=mask.for_entries([entry], False))
            for name, letter in (("@tank", "T"), ("@healer", "H"), ("@damage", "D"), ("@unknown", "U")):
                line = next(line for line in text.splitlines() if name in line)
                self.assertTrue(line.startswith(f"[{letter}] "), line)
            self.assertNotIn("role", text)

    def test_a_selection_has_the_letters_and_the_class_words(self):
        """What the context menu's Copy, Ctrl+Insert and a drag take off
        the page: an icon is no text, and no other program can load its
        address."""
        from PySide6.QtGui import QTextCursor

        from gui.fight_view import FightView
        view = FightView(icons=self.icons)
        self.addCleanup(view.deleteLater)
        view.setHtml(self._page())
        before = view.toHtml()
        view.selectAll()
        data = view.createMimeDataFromSelection()
        lines = data.text().split("\n")
        for name, letter in (("@tank", "T"), ("@healer", "H"), ("@damage", "D"), ("@unknown", "U"), ("@gone", "H")):
            row = next(k for k, line in enumerate(lines) if line.startswith(name))
            self.assertEqual(lines[row - 2:row], [letter, "Warden"], name)
        self.assertNotIn("role:", data.html())
        self.assertNotIn("class_", data.html())
        for word in (">T<", ">H<", ">D<", ">Warden<"):
            self.assertIn(word, data.html())
        # The page has its icons still, and a selection of words is Qt's own
        self.assertEqual(view.toHtml(), before)
        cursor = view.document().find("@healer")
        for picked in (cursor, QTextCursor(view.document())):
            view.setTextCursor(picked)
            data = view.createMimeDataFromSelection()
            self.assertEqual((data.text(), "role:" in data.html()), (picked.selectedText(), False))

    def test_a_found_icon_is_black_on_the_searchs_amber(self):
        """At any theme's colours: laid over the icon, half see-through as
        Qt has it, the amber left 1.2:1 to 2.1:1 of it. A class icon has
        Qt's."""
        from PySide6.QtGui import QColor, QTextFormat

        from gui import role_icons
        for dark in (False, True):
            view, look = _view(self, 9.0, self.icons)
            _height(view, self._page(dark, **look))
            view.set_anchor_names(role_icons.find_names())
            before = view.toHtml()
            for text, count in (("Tank", 1), ("Healer", 2), ("DPS", 1)):
                view.set_search_selections(_found(view, text))
                shown = view.extraSelections()
                self.assertEqual(len(shown), count)
                for selection in shown:
                    self.assertRegex(selection.format.stringProperty(QTextFormat.Property.ImageName),
                                     rf"^role:{text[0]}\?color=000000&px=\d+&on=ffd54f$")
                    self.assertFalse(selection.format.hasProperty(QTextFormat.Property.BackgroundBrush))
                    start = view.textCursor()
                    start.setPosition(selection.cursor.selectionStart())
                    side = int(selection.cursor.charFormat().toImageFormat().width())
                    box = view.cursorRect(start)
                    picture = view.viewport().grab().toImage()
                    colours = [picture.pixelColor(box.left() + x, box.top() + y).name()
                               for x in range(side) for y in range(side)]
                    self.assertGreater(colours.count("#ffd54f"), side * side / 4, (dark, text))
                    self.assertGreater(colours.count("#000000"), side, (dark, text))
            self.assertEqual(view.toHtml(), before)
            view.set_anchor_names({"esolog:class/Warden": "Warden"})
            view.set_search_selections(_found(view, "Warden"))
            self.assertEqual({selection.format.background().color().name() for selection in view.extraSelections()},
                             {QColor("#ffd54f").name()})
            view.set_search_selections([])
            self.assertEqual(view.extraSelections(), [])

    def test_no_row_is_taller_for_it(self):
        _as_high_as_with_letters(self, lambda look: self._page(**look), self.icons)

    def test_the_view_draws_finds_names_and_reads_it(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QColor, QImage, QTextDocument

        from gui import role_icons
        from gui.fight_view import FightView
        view = FightView(icons=self.icons)
        self.addCleanup(view.deleteLater)
        view.setHtml(self._page())
        view.set_anchor_names(role_icons.find_names())
        view.set_tooltips(role_icons.tooltips())
        picture = view.loadResource(QTextDocument.ImageResource, QUrl("role:T?color=1565c0&px=20"))
        self.assertIsInstance(picture, QImage)
        self.assertEqual(picture.pixelColor(10, 10), QColor("#1565c0"))
        with mock.patch.object(view, "devicePixelRatioF", lambda: 2.0):
            sharp = view.loadResource(QTextDocument.ImageResource, QUrl("role:T?color=1565c0&px=20"))
        self.assertEqual((sharp.width(), sharp.height(), sharp.devicePixelRatio()), (40, 40, 2.0))
        for bad in ("role:C?color=1565c0&px=20", "role:T?px=20", "role:T?color=1565c0",
                    "role:T?color=1565c0&px=x"):
            # One clear pixel, as for any picture the app has not
            blank = view.loadResource(QTextDocument.ImageResource, QUrl(bad))
            self.assertEqual((blank.width(), blank.height()), (1, 1), bad)
        # @healer and @gone; by the word, or the start of it
        self.assertEqual(len(view.anchor_matches("healer")), 2)
        self.assertEqual(len(view.anchor_matches("Tan")), 1)
        view.highlighted.emit(QUrl("esolog:role/D"))
        self.assertEqual(view.current_tooltip, "<b>DPS</b>")
        read = view.accessible_text()
        for word in ("Tank", "Healer", "DPS"):
            self.assertIn(word, read)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheOtherTables(FightTabsTestCase):

    def _icons(self):
        from gui.icon_cache import IconCache
        return IconCache()

    def test_the_instance_tab(self):
        from gui.instance_render import render_instance_html
        block = [_with_roles(entry, dualwield="D") for entry in fights()]
        page = render_instance_html(block, lambda fight: None, shown=block[0], icons=self._icons())
        self.assertRegex(_cells(_row_of(page, "@dualwield"))[1], r'^<a href="esolog:role/D"')
        # A role the app does not know keeps its letter here too
        self.assertEqual(_words(_cells(_row_of(page, "@brainsnorkel"))[1]), "U")
        words = render_instance_html(block, lambda fight: None, shown=block[0])
        self.assertNotIn("esolog:role/", words)
        self.assertEqual(_words(_cells(_row_of(words, "@dualwield"))[1]), "D")

    def test_the_healing_tab_has_a_column_for_it(self):
        from gui.group_healing_render import render_group_healing_html
        entry = _healed(heal(16000, _companion(95), _player(2), 2500, ability=COMPANION_HEAL),
                        before=[_companion_added(3000, 95, 1)])
        page = render_group_healing_html(entry, icons=self._icons())
        cells = _cells(_row_of(page, "@templar"))
        self.assertRegex(cells[1], r'^<a href="esolog:role/H"')
        self.assertEqual(_words(cells[2]), "@templar")
        # Every row has as many cells as the head, so the names line up; and
        # the row over it as many columns, so each word is over its own
        rows = re.findall(r"<tr>.*?</tr>", page, re.DOTALL)
        at = next(k for k, row in enumerate(rows) if ">Player<" in row)
        over, head = rows[at - 1:at + 1]
        titles = [_words(cell) for cell in _cells(head)]
        spans = [int(span) for span in re.findall(r"<td colspan='(\d+)'", over)]
        self.assertEqual([_words(cell) for cell in _cells(over)], ["", "Healing", "Shields"])
        self.assertEqual([titles.index("HPS"), titles.index("Absorbed"), len(titles)],
                         [sum(spans[:n]) for n in (1, 2, 3)])
        for name in ("@templar", "@third", "Companion", ">Group<"):
            self.assertEqual(len(_cells(_row_of(page, name))), len(_cells(head)), name)
        self.assertEqual(_cells(_row_of(page, "Companion"))[1], "")
        words = render_group_healing_html(entry)
        self.assertNotIn("esolog:role/", words)
        self.assertEqual(_words(_cells(_row_of(words, "@templar"))[1]), "H")

    def test_the_deaths_tab(self):
        from gui.fight_deaths_render import render_fight_deaths_html
        page = render_fight_deaths_html(deaths_entry(), icons=self._icons())
        self.assertRegex(_cells(_row_of(page, "@tester"))[1], r'^<a href="esolog:role/D"')
        self.assertRegex(_cells(_row_of(page, "@friend"))[1], r'^<a href="esolog:role/H"')
        # A player the fight's table does not list has no role to show
        self.assertEqual(_cells(_row_of(page, "@passerby"))[1], "")
        words = render_fight_deaths_html(deaths_entry())
        self.assertNotIn("esolog:role/", words)
        self.assertEqual(_words(_cells(_row_of(words, "@friend"))[1]), "H")

    def _pages(self) -> tuple:
        """What draws each of the three tabs, given how it looks."""
        from gui.fight_deaths_render import render_fight_deaths_html
        from gui.group_healing_render import render_group_healing_html
        from gui.instance_render import render_instance_html
        block = [_with_roles(entry, brainsnorkel="T", dualwield="D", anon="H") for entry in fights()]
        healed, died, icons = _healed(), deaths_entry(), self._icons()
        # An ability's own icon makes a row of the Deaths tab's as tall
        died.death_recaps = [dict(recap, icon="") for recap in died.death_recaps]
        return (lambda look: render_instance_html(block, lambda fight: None, shown=block[0], icons=icons, **look),
                lambda look: render_group_healing_html(healed, icons=icons, **look),
                lambda look: render_fight_deaths_html(died, icons=icons, **look))

    def test_it_is_in_the_roles_colour_and_the_letter_is_gone(self):
        from gui.fight_render import _theme
        for dark in (False, True):
            colours = {role: colour.lstrip("#") for role, colour in _theme(dark)["roles"].items()}
            for page_of in self._pages():
                cells = [cell for cell in _cells(page_of({"dark": dark})) if "esolog:role/" in cell]
                asked = [re.search(r'src="role:([THD])\?color=([0-9a-f]{6})&amp;', cell).groups() for cell in cells]
                self.assertGreaterEqual(len(set(asked)), 2)
                self.assertEqual(asked, [(role, colours[role]) for role, _colour in asked], dark)
                self.assertEqual({_words(cell) for cell in cells}, {""})

    def test_a_letter_on_the_healing_tab_stands_in_the_icons_column(self):
        """As in the fight's table. (On Deaths and Instance the column is
        as wide as its head, or wider, and the letter stays at its left.)"""
        from gui.group_healing_render import render_group_healing_html
        icons, healed = self._icons(), _with_roles(_healed(), third="U")
        for pt in (9.0, 18.0):
            view, look = _view(self, pt, icons)
            _height(view, render_group_healing_html(healed, icons=icons, **look))
            self.assertAlmostEqual(_role_middle(view, "@third", 1), _role_middle(view, "@templar", 1), delta=1.5)

    def test_no_table_is_taller_for_it(self):
        for page_of in self._pages():
            _as_high_as_with_letters(self, page_of, self._icons())

    def test_it_is_as_large_as_the_line_asks(self):
        """As a class icon is, at any text size; from the font's where no
        line is given."""
        from gui.player_icons import side_for
        for page_of in self._pages():
            for look, line in (({"line_px": 16}, 16), ({"line_px": 32}, 32), ({"base_pt": 18.0}, 32)):
                sizes = set(re.findall(r'<img src="role:[^"]*px=(\d+)" width="(\d+)" height="(\d+)"', page_of(look)))
                self.assertEqual(sizes, {(str(side_for(line)),) * 3}, look)

    def test_the_hover_and_the_search_work_on_every_tab(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QFontMetrics, QTextFormat

        from gui.player_icons import side_for
        entry = _healed()
        entry.death_recaps = [dict(recap, unit_id="2", name="@templar") for recap in
                              deaths_entry().death_recaps[:1]]
        win = self._window(entry)
        for view in (win.fight_view, win.healing_view, win.deaths_view, win.instance_view):
            if view is win.fight_view:   # in a pane of its own, with what stands over it
                win.fight_tabs.setCurrentIndex(0)
            else:
                win.fight_tabs.setCurrentWidget(view)
            self._settle()
            tab = win.fight_tabs.currentIndex()
            self.assertTrue(view.isVisible(), view.accessibleName())
            self.assertIn("esolog:role/H", view.toHtml(), view.accessibleName())
            view.highlighted.emit(QUrl("esolog:role/H"))
            self.assertEqual(view.current_tooltip, "<b>Healer</b>", view.accessibleName())
            self.assertGreaterEqual(len(view.anchor_matches("Healer")), 1, view.accessibleName())
            self.assertIn("Healer", view.accessible_text(), view.accessibleName())
            win.search_field.setText("healer")
            found = [selection.format.stringProperty(QTextFormat.Property.ImageName)
                     for selection in view.extraSelections() if selection.cursor.charFormat().isImageFormat()]
            self.assertGreaterEqual(len(found), 1, view.accessibleName())
            for address in found:
                self.assertRegex(address, r"^role:H\?color=000000&px=\d+&on=ffd54f$")
            win.search_field.setText("")
            if view is not win.fight_view:   # whose line is its largest glyph's
                side = side_for(QFontMetrics(view.font()).height())
                self.assertRegex(view.toHtml(), rf'src="role:H\?color=[0-9a-f]{{6}}&amp;px={side}"')
            # A click on it goes nowhere: the same page, no window
            before = view.toPlainText()
            view.anchorClicked.emit(QUrl("esolog:role/H"))
            self._settle()
            self.assertEqual((win.fight_tabs.currentIndex(), view.toPlainText()), (tab, before))
        self.assertIsNone(win._player_window)
        # In the compact view the fight table has them too
        win.fight_tabs.setCurrentIndex(0)
        win.detail_action.setChecked(False)
        self._settle()
        self.assertGreaterEqual(len(win.fight_view.anchor_matches("Healer")), 1)
        win.fight_view.highlighted.emit(QUrl("esolog:role/H"))
        self.assertEqual(win.fight_view.current_tooltip, "<b>Healer</b>")


if __name__ == "__main__":
    unittest.main()
