#!/usr/bin/env python3
"""The game's class icon beside each player's name (issue #509): the table
of classes against the engine's, the bundled pictures, the fight table's
class column, the Instance tab's Class column, the hover and the search,
and the word wherever no icon is drawn."""

import copy
import importlib.util
import json
import os
import re
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from build_session import fights

from ability_icons import icons_dir
from esolog_tail import CLASS_ABBR

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

REPO = Path(__file__).resolve().parents[2]
_app = None


def _ensure_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _extractor():
    spec = importlib.util.spec_from_file_location(
        "extract_ability_icons", REPO / "scripts" / "extract_ability_icons.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Pictures:
    """An icon cache that has the pictures it is given and no other."""

    def __init__(self, stems):
        self.stems = set(stems)

    def has(self, stem):
        return stem in self.stems


def _entry():
    """The shared session's fight (a Warden, a Nightblade, an Arcanist),
    with a Templar of pure class and two Class Mastery passives, a player
    whose class the log left 0, and a companion added."""
    entry = copy.deepcopy(fights()[0])
    base = entry.players[0]
    templar = dict(copy.deepcopy(base), unit_id="21", name="@templar", class_abbr="Templar",
                   masteries=["Illuminating Gaze", "Sun Sentinel"])
    unknown = dict(copy.deepcopy(base), unit_id="22", name="@unknown", class_abbr="?",
                   masteries=[])
    companion = dict(copy.deepcopy(base), unit_id="23", name="@brainsnorkel's Companion",
                     class_abbr="lvl 20", companion=True, masteries=[])
    entry.players = list(entry.players) + [templar, unknown, companion]
    return entry


def _shown(view) -> dict:
    """Shows *view*, wide enough for every line in any font, and gives what
    a page takes of its font. (One that is not shown lays nothing out: every
    page in it is 0 high.)"""
    from PySide6.QtGui import QFontMetrics
    view.resize(4000, 600)
    view.show()
    return {"base_pt": view.font().pointSizeF(), "line_px": QFontMetrics(view.font()).height()}


def _row_of(page: str, name: str) -> str:
    """The <tr> of the fight table that names *name*."""
    for row in re.findall(r"<tr>.*?</tr>", page, re.DOTALL):
        if name in row:
            return row
    raise AssertionError(f"no row for {name}")


class ClassTableTestCase(unittest.TestCase):

    def test_every_class_word_the_engine_writes_has_a_class(self):
        from gui import class_icons
        self.assertEqual(set(CLASS_ABBR.values()), set(class_icons.CLASSES))

    def test_both_sets_of_pictures_are_bundled_and_in_the_manifest(self):
        from gui import class_icons
        manifest = json.loads((icons_dir() / "manifest.json").read_text(encoding="utf-8"))
        for abbr in class_icons.CLASSES:
            for dark in (False, True):
                stem = class_icons.stem(abbr, dark)
                self.assertTrue((icons_dir() / f"{stem}.png").is_file(), stem)
                self.assertIn(stem, manifest["icons"])
        self.assertEqual(manifest["count"], len(manifest["icons"]))

    def test_light_is_the_keyboard_set_and_dark_the_gamepad_set(self):
        from gui import class_icons
        self.assertEqual(class_icons.stem("DK", False), "class_dragonknight")
        self.assertEqual(class_icons.stem("DK", True), "gp_class_dragonknight")
        self.assertEqual(class_icons.stem("Necro", True), "gp_class_necromancer")

    def test_a_word_that_is_no_class_has_no_icon(self):
        from gui import class_icons
        every = _Pictures(class_icons.stem(abbr, dark) for abbr in class_icons.CLASSES
                          for dark in (False, True))
        for word in ("?", "lvl 20", "", None, "dk"):
            self.assertIsNone(class_icons.stem(word, False), word)
            self.assertEqual(class_icons.icon_html(word, every, 20, False), "", word)

    def test_no_icon_without_the_cache_or_its_picture(self):
        from gui import class_icons
        self.assertEqual(class_icons.icon_html("DK", None, 20, False), "")
        self.assertEqual(class_icons.icon_html("DK", _Pictures(["gp_class_dragonknight"]), 20, False),
                         "")

    def test_the_icon_is_a_link_named_by_its_class(self):
        from gui import class_icons
        html = class_icons.icon_html("Necro", _Pictures(["class_necromancer"]), 20, False)
        self.assertIn('href="esolog:class/Necro"', html)
        self.assertIn('src="icon:class_necromancer"', html)
        self.assertIn('width="20" height="20"', html)
        self.assertIn('alt="Necromancer"', html)
        self.assertEqual(class_icons.tooltips()["esolog:class/Necro"], "<b>Necromancer</b>")
        self.assertEqual(class_icons.find_names()["esolog:class/Necro"], "Necromancer Necro")


class ExtractorTestCase(unittest.TestCase):

    def test_the_default_families_take_both_class_sets_and_no_other_class_art(self):
        extractor = _extractor()
        names = ["class\\class_warden.dds", "class\\gamepad\\gp_class_warden.dds",
                 "class_warden_flavor1.dds", "achievement_class_warden_levelhigh.dds",
                 "class_buff_arcanist_crux.dds", "ability_warden_001.dds"]
        rows = [(index, 100, extractor.ICON_DIR + name) for index, name in enumerate(names)]
        wanted = extractor.icon_positions(rows, extractor.DEFAULT_PREFIXES, extractor.DEFAULT_STEMS,
                                          (extractor.UPDATE_ICON_PATTERN,))
        self.assertEqual([names[i] for i in wanted],
                         ["class\\class_warden.dds", "class\\gamepad\\gp_class_warden.dds",
                          "ability_warden_001.dds"])


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class FightTableTestCase(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from gui.icon_cache import IconCache
        self.icons = IconCache()

    def _page(self, dark=False, icons="cache", **more):
        from gui.fight_render import render_html
        return render_html(_entry(), False, dark=dark,
                           icons=self.icons if icons == "cache" else icons, **more)

    def test_each_player_row_has_its_class_icon_and_not_the_word(self):
        page = self._page()
        row = _row_of(page, "@dualwield")
        self.assertIn('src="icon:class_nightblade"', row)
        self.assertNotRegex(row, r">\s*NB\s*<")
        self.assertIn('src="icon:class_warden"', _row_of(page, "@brainsnorkel<"))

    def test_the_dark_page_draws_the_gamepad_set(self):
        row = _row_of(self._page(dark=True), "@dualwield")
        self.assertIn('src="icon:gp_class_nightblade"', row)

    def test_the_class_column_comes_after_the_role_letter(self):
        row = _row_of(self._page(), "@dualwield")
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)
        self.assertIn("icon:class_nightblade", cells[1])
        self.assertIn("@dualwield", cells[2])

    def test_masteries_follow_the_name_without_the_class_word(self):
        row = _row_of(self._page(), "@templar")
        self.assertIn('src="icon:class_templar"', row)
        self.assertIn("Illuminating Gaze, Sun Sentinel", row)
        self.assertNotIn("Templar:", row)

    def test_an_unknown_class_and_a_companion_keep_their_words(self):
        page = self._page()
        unknown = _row_of(page, "@unknown")
        self.assertNotIn("esolog:class/", unknown)
        self.assertRegex(unknown, r"<span style='color:[^']+'>\?</span>")
        companion = _row_of(page, "Companion")
        self.assertNotIn("esolog:class/", companion)
        self.assertIn("lvl 20", companion)

    def test_every_row_has_a_class_cell_so_the_names_line_up(self):
        page = self._page()
        for name in ("@dualwield", "@unknown", "Companion"):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", _row_of(page, name), re.DOTALL)
            self.assertNotIn(name, cells[1], name)

    def test_without_pictures_the_table_is_as_before(self):
        page = self._page(icons=None)
        self.assertNotIn("esolog:class/", page)
        self.assertRegex(_row_of(page, "@dualwield"), r"<span style='color:[^']+'>NB</span>")
        self.assertIn("Templar:</span>", _row_of(page, "@templar"))

    def test_the_build_card_spans_every_column_after_the_role(self):
        """Detail view: the card under a row reaches the row's last column
        (the review of PR #512 found it one short of the class column)."""
        from gui.fight_render import render_html
        for icons in (self.icons, None):
            page = render_html(_entry(), True, icons=icons)
            row = _row_of(page, "@dualwield")
            cells = len(re.findall(r"<td[ >]", row))
            spans = [int(n) for n in re.findall(r"<tr><td></td><td colspan='(\d+)'", page)]
            self.assertTrue(spans, icons)
            self.assertEqual(set(spans), {cells - 1}, icons)

    def test_the_icon_makes_no_row_taller(self):
        """The class cell gives back its padding above and below, as the
        players' own icons do, so the table is no taller with the icons
        than with the words."""
        from gui.fight_view import FightView
        heights = []
        for icons in (self.icons, None):
            view = FightView(icons=self.icons)
            view.setHtml(self._page(icons=icons, **_shown(view)))
            _ensure_app().processEvents()
            heights.append(view.document().documentLayout().documentSize().height())
        self.assertGreater(heights[1], 100)
        self.assertLessEqual(heights[0], heights[1])
        self.assertIn("padding-top:0;padding-bottom:0", _row_of(self._page(), "@dualwield"))

    def test_the_plain_copy_keeps_the_class_words(self):
        from gui.fight_render import render_plain_text
        text = render_plain_text(_entry())
        self.assertIn("@dualwield NB", text)
        self.assertIn("@templar Templar", text)

    def test_the_view_finds_the_icon_by_its_class_and_hovers_its_name(self):
        from gui import class_icons
        from gui.fight_view import FightView
        view = FightView(icons=self.icons)
        view.setHtml(self._page())
        view.set_anchor_names(class_icons.find_names())
        view.set_tooltips(class_icons.tooltips())
        self.assertEqual(len(view.anchor_matches("nightblade")), 1)
        self.assertEqual(len(view.anchor_matches("Warden")), 1)
        # The word the icon took the place of finds it too (the review of
        # PR #512: 'NB' found the rows before the icons)
        self.assertEqual(len(view.anchor_matches("NB")), 1)
        self.assertEqual(len(view.anchor_matches("DK")), 0)
        view.highlighted.emit(__import__("PySide6.QtCore", fromlist=["QUrl"]).QUrl(
            "esolog:class/NB"))
        self.assertEqual(view.current_tooltip, "<b>Nightblade</b>")
        self.assertIn("Nightblade", view.accessible_text())


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class InstanceTableTestCase(unittest.TestCase):

    def test_the_class_column_draws_the_icons(self):
        _ensure_app()
        from gui.icon_cache import IconCache
        from gui.instance_render import render_instance_html
        block = fights()
        with_icons = render_instance_html(block, lambda fight: None, shown=block[0],
                                          icons=IconCache())
        self.assertIn('src="icon:class_nightblade"', with_icons)
        self.assertIn('href="esolog:class/Warden"', with_icons)
        words = render_instance_html(block, lambda fight: None, shown=block[0])
        self.assertNotIn("esolog:class/", words)
        self.assertRegex(words, r">NB</td>")

    def test_the_instance_table_is_no_taller_with_the_icons(self):
        _ensure_app()
        from gui.fight_view import FightView
        from gui.icon_cache import IconCache
        from gui.instance_render import render_instance_html
        block = fights()
        heights = []
        for icons in (IconCache(), None):
            view = FightView()
            view.setHtml(render_instance_html(block, lambda fight: None, shown=block[0],
                                              icons=icons, **_shown(view)))
            _ensure_app().processEvents()
            heights.append(view.document().documentLayout().documentSize().height())
        self.assertGreater(heights[1], 100)
        self.assertLessEqual(heights[0], heights[1])


if __name__ == "__main__":
    unittest.main()
