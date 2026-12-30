#!/usr/bin/env python3
"""The fight's Healing tab: the page (gui.group_healing_render), drawn from
fights the engine made of log lines, and the tab in the main window: where
it sits, its Alt letter, the page drawn for the list's fight, a name opening
that player's Healing done tab, the search and Hide names on it."""

import html
import os
import re
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fight_history import FightHistoryEntry
from tests.unit.test_companions import _companion, _companion_added
from tests.unit.test_fight_tabs_gui import FightTabsTestCase
from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_healing_done import (
    COMPANION_HEAL,
    HOT_B,
    PET,
    PET_HEAL,
    STRANGER,
    heal,
)
from tests.unit.test_healing_sources import BARRIER, WARD, _fight, absorb, effect
from tests.unit.test_hits_before_line import _player

MANY = 80100  # the first of a run of small heals' ability ids


def _page_fight(*more, **options):
    """A 30 s fight: @templar heals the others and themselves, with a third
    of one heal overflowing, and puts a barrier on the group; @third heals
    and wards only themselves; the logging player does neither."""
    return _fight(
        heal(12000, _player(2), _player(1), 6000, 2000),
        heal(13000, _player(2), _player(3), 3000, 0, "HOT_TICK", HOT_B),
        heal(14000, _player(2), _player(2), 1000),
        heal(15000, _player(3), _player(3), 600, 400),
        effect(11500, "GAINED", BARRIER, _player(2), _player(1)),
        effect(11500, "GAINED", BARRIER, _player(2)),
        effect(11600, "GAINED", WARD, _player(3)),
        absorb(12000, _player(1), 4000),
        absorb(12500, _player(2), 500),
        absorb(13500, _player(3), 300, WARD),
        *more, **options)


def _cells(page, marker):
    """The text of each cell of the first row of *page* that holds *marker*."""
    row = next(r for r in page.split("<tr>") if marker in r)
    return [html.unescape(re.sub(r"<[^>]+>", "", cell)).strip()
            for cell in re.findall(r"<td[^>]*>(.*?)</td>", row)]


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestThePage(unittest.TestCase):

    def setUp(self):
        _ensure_app()

    def _text(self, page):
        from PySide6.QtGui import QTextDocument
        document = QTextDocument()
        document.setHtml(page)
        return document.toPlainText()

    def test_the_headline_is_the_healing_its_rate_the_overheal_and_the_shields(self):
        from gui.group_healing_render import render_group_healing_html
        text = self._text(render_group_healing_html(_page_fight()))
        # 6,000 + 3,000 + 1,000 + 600 landed in 30 s; 2,400 of 13,000 overflowed
        self.assertIn("10,600 healing on the group · 353 a second of the 30s fight · 18% of all "
                      "healing on the group was overheal", text)
        # 4,000 + 500 + 300 absorbed, 45% as much as the 10,600
        self.assertIn("4,800 absorbed by damage shields · 160 a second · 45% as much as the "
                      "healing", text)

    def test_the_players_are_ranked_by_healing_done_with_their_heals_on_themselves(self):
        from gui.group_healing_render import render_group_healing_html
        page = render_group_healing_html(_page_fight())
        text = self._text(page)
        self.assertLess(text.index("@templar"), text.index("@third"))
        # 10,000 healed in 30 s; 94% of the players' 10,600; 2,000 of their
        # 12,000 overflowed; 9,000 on others; shields 4,500, 4,000 for others
        self.assertEqual(_cells(page, "@templar")[3:],
                         ["333", "10,000", "94%", "17%", "9,000", "4,500", "4,000"])
        self.assertEqual(_cells(page, "@templar")[0], "1")
        # Only on themselves: counted, with nothing to others
        self.assertEqual(_cells(page, "@third")[3:], ["20", "600", "6%", "40%", "–", "300", "–"])
        # Nobody healed or shielded by the logging player: no row for them
        self.assertNotIn("@brainsnorkel", text)
        self.assertNotIn("Other sources", text)

    def test_the_groups_line_is_the_headlines_figures(self):
        from gui.group_healing_render import GROUP_ROW, render_group_healing_html
        page = render_group_healing_html(_page_fight())
        self.assertEqual(_cells(page, f">{GROUP_ROW}<")[3:],
                         ["353", "10,600", "", "18%", "9,000", "4,800", "4,000"])

    def test_a_name_links_to_that_players_healing_done_tab(self):
        from gui.fight_render import healing_done_href
        from gui.group_healing_render import (
            group_healing_tooltips,
            render_group_healing_html,
        )
        entry = _page_fight()
        page = render_group_healing_html(entry)
        self.assertIn(f'href="{healing_done_href("2")}"', page)
        tips = group_healing_tooltips(entry)
        self.assertEqual(set(tips), {healing_done_href("2"), healing_done_href("3")})
        self.assertIn("<b>@templar</b>: 10,000 healing done, 333 a second", tips[healing_done_href("2")])
        self.assertIn("9,000 of it on other players", tips[healing_done_href("2")])
        self.assertIn("Their shields absorbed 4,500, 4,000 of it for other players",
                      tips[healing_done_href("2")])

    def test_an_anonymous_player_lettered_or_not_has_the_class_after_the_name(self):
        """'anon' is anyone, and a letter alone (#308) does not say who of
        the group it is: the row and the casters add the class, the hover
        the role too. A handle has neither."""
        from gui.fight_render import healing_done_href
        from gui.group_healing_render import (
            group_healing_tooltips,
            render_group_healing_html,
        )
        entry = _page_fight()
        self.assertNotIn("@templar (", self._text(render_group_healing_html(entry)))
        rows = {str(p["unit_id"]): p for p in entry.players}
        rows["2"].update(name="anon-a", class_abbr="Templar", role="H")
        rows["3"].update(name="anon", class_abbr="Sorc", role="D")
        page = render_group_healing_html(entry)
        text = self._text(page)
        self.assertIn("anon-a (Templar)", text)
        self.assertIn("anon (Sorc)", text)
        # Each one's own row, by its link: the role, then the name
        self.assertEqual(_cells(page, healing_done_href("2"))[1:3], ["H", "anon-a (Templar)"])
        self.assertEqual(_cells(page, healing_done_href("3"))[1:3], ["D", "anon (Sorc)"])
        self.assertEqual(_cells(page, "Mending Light")[-1],
                         "anon-a (Templar) 92% · anon (Sorc) 8%")
        tips = group_healing_tooltips(entry)
        self.assertIn("<b>anon-a (H, Templar)</b>: 10,000 healing done",
                      tips[healing_done_href("2")])
        self.assertIn("<b>anon (D, Sorc)</b>: 600 healing done", tips[healing_done_href("3")])

    def test_the_abilities_are_one_row_a_name_with_who_cast_them(self):
        from gui.group_healing_render import render_group_healing_html
        page = render_group_healing_html(_page_fight())
        # Mending Light: 2's 6,000 and 1,000 and 3's 600; 2,400 of 10,000 overflowed
        self.assertEqual(_cells(page, "Mending Light")[1:],
                         ["Mending Light", "7,600", "72%", "3", "24%", "direct",
                          "@templar 92% · @third 8%"])
        self.assertEqual(_cells(page, "Soothing Rain")[1:],
                         ["Soothing Rain", "3,000", "28%", "1", "0%", "HoT", "@templar"])
        self.assertEqual(_cells(page, "Reviving Barrier")[1:],
                         ["Reviving Barrier", "4,500", "94%", "2", "@templar"])
        self.assertEqual(_cells(page, "Hardened Ward")[1:],
                         ["Hardened Ward", "300", "6%", "1", "@third"])
        text = self._text(page)
        self.assertLess(text.index("Healing by ability"), text.index("Shields by ability"))
        self.assertLess(text.index("Shields by ability"), text.index("Reviving Barrier"))

    def test_an_ability_that_only_overflowed_is_named_under_the_table(self):
        from gui.group_healing_render import render_group_healing_html
        page = render_group_healing_html(_page_fight(
            heal(16000, PET, _player(1), 0, 900, ability=PET_HEAL)))
        text = self._text(page)
        self.assertIn("All overheal: Pet Salve (pet)", text)
        self.assertNotIn(">Pet Salve", "".join(r for r in page.split("<tr>") if "<td" in r))

    def test_the_abilities_under_one_percent_are_one_line(self):
        from gui.group_healing_render import FOLD_LEAST, render_group_healing_html
        infos = [f'2600,ABILITY_INFO,{MANY + i},"Small Heal {i}","/esoui/art/icons/x.dds",F,F'
                 for i in range(FOLD_LEAST)]
        small = [heal(17000 + i, _player(3), _player(3), 10 + i, ability=MANY + i)
                 for i in range(FOLD_LEAST)]
        page = render_group_healing_html(_page_fight(*small, before=infos))
        text = self._text(page)
        self.assertIn("3 more under 1% each, 33 healed together: Small Heal 2 12 · Small Heal 1 11 "
                      "· Small Heal 0 10", text)
        self.assertEqual(sum(1 for r in page.split("<tr>") if "Small Heal" in r and "<td" in r
                             and "more under" not in r), 0)
        # Two of them stay rows: a line for two saves nothing
        page = render_group_healing_html(_page_fight(*small[:2], before=infos))
        self.assertNotIn("more under 1%", self._text(page))
        self.assertEqual(_cells(page, "Small Heal 1")[1:4], ["Small Heal 1", "11", "<1%"])

    def test_a_share_under_one_percent_is_text_not_a_tag(self):
        """'<1%' escaped, or Qt reads it as the start of a tag (the review
        of PR #247)."""
        from gui.group_healing_render import render_group_healing_html
        page = render_group_healing_html(_page_fight(heal(16000, _player(1), _player(1), 40)))
        self.assertIn("&lt;1%", page)
        self.assertNotIn("<1%", page)
        self.assertIn("<1%", self._text(page))
        self.assertEqual(_cells(page, "@brainsnorkel")[5], "<1%")

    def test_what_has_no_row_is_other_sources_and_the_whole_still_adds_up(self):
        from gui.group_healing_render import (
            OTHER_NOTE,
            OTHER_SOURCES,
            render_group_healing_html,
        )
        page = render_group_healing_html(_page_fight(
            heal(16000, _player(4), _player(1), 400, 100), before=[STRANGER]))
        self.assertEqual(_cells(page, f">{OTHER_SOURCES}<")[3:],
                         ["13", "400", "–", "20%", "400", "–", "–"])
        self.assertEqual(_cells(page, ">Group<")[4], "11,000")
        # The stranger is no part of the players' figure the shares are of
        self.assertEqual(_cells(page, "@templar")[5], "94%")
        text = self._text(page)
        self.assertIn(OTHER_NOTE, text)
        self.assertIn("@templar 88% · @third 8% · other sources 5%", text)
        self.assertNotIn(OTHER_NOTE, self._text(render_group_healing_html(_page_fight())))

    def test_a_companion_is_a_row_with_no_share_and_no_link(self):
        from gui.group_healing_render import COMPANION_MARK, render_group_healing_html
        lines = (heal(16000, _companion(95), _player(2), 2500, ability=COMPANION_HEAL),)
        before = [_companion_added(3000, 95, 1)]
        entry = _page_fight(*lines, before=before)
        page = render_group_healing_html(entry)
        cells = _cells(page, COMPANION_MARK)
        self.assertEqual(cells[1:3], ["", f"@brainsnorkel's Companion {COMPANION_MARK}"])
        self.assertEqual(cells[3:], ["83", "2,500", "–", "0%", "2,500", "–", "–"])
        companion = next(p for p in entry.players if p.get("companion"))
        self.assertNotIn(f"healingdone/{companion['unit_id']}", page)
        # Not in the players' figure: the healer's share is as without it
        self.assertEqual(_cells(page, "@templar")[5], "94%")
        # Accrued to its owner: the owner's row, and none of its own
        page = render_group_healing_html(_page_fight(*lines, before=before, accrue=True))
        self.assertNotIn(COMPANION_MARK, _cells(page, "@brainsnorkel")[2])
        self.assertEqual(_cells(page, "@brainsnorkel")[3:5], ["83", "2,500"])
        self.assertIn("Companion Balm (companion)", self._text(page))

    def test_hide_names_masks_the_rows_the_casters_and_the_hover(self):
        from gui.fight_render import healing_done_href
        from gui.group_healing_render import (
            group_healing_tooltips,
            render_group_healing_html,
        )
        from gui.name_mask import NameMask
        entry = _page_fight(heal(16000, _player(1), _player(2), 700))
        names = NameMask.for_entry(entry, True)
        text = self._text(render_group_healing_html(entry, names=names))
        self.assertIn("@brainsnorkel", text)  # the player whose client wrote the log
        self.assertNotIn("templar", text)
        self.assertNotIn("third", text)
        tip = group_healing_tooltips(entry, names)[healing_done_href("2")]
        self.assertNotIn("templar", tip)

    def test_a_fight_recorded_without_it_and_a_fight_with_no_healing(self):
        from gui.group_healing_render import (
            NOT_RECORDED,
            NOTHING,
            group_healing_tooltips,
            render_group_healing_html,
        )
        entry = FightHistoryEntry()
        entry.players = [{"role": "D", "name": "@dps", "unit_id": "1"}]
        self.assertIn(NOT_RECORDED, render_group_healing_html(entry))
        self.assertEqual(group_healing_tooltips(entry), {})
        self.assertIn(NOTHING, render_group_healing_html(_fight()))

    def test_no_shields_says_so_and_has_no_shield_table(self):
        from gui.group_healing_render import SHIELDS_TITLE, render_group_healing_html
        text = self._text(render_group_healing_html(_fight(heal(12000, _player(2), _player(1), 500))))
        self.assertIn("No damage shield absorbed a hit.", text)
        self.assertNotIn(SHIELDS_TITLE, text)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestMergedAndFolded(unittest.TestCase):

    def test_one_row_a_name_and_via_with_the_givers_added_up(self):
        from gui.group_healing_render import merged_rows
        rows = [
            {"id": "1", "name": "Regeneration", "via": "", "icon": "a", "landed": 300, "hits": 3,
             "by": [["2", 200], ["3", 100]]},
            {"id": "2", "name": "Regeneration", "via": "", "icon": "b", "landed": 500, "hits": 5,
             "by": [["3", 400], ["", 100]]},
            {"id": "3", "name": "Regeneration", "via": "pet", "icon": "c", "landed": 50, "hits": 1,
             "by": [["2", 50]]},
        ]
        merged = merged_rows(rows, ("landed", "hits"))
        self.assertEqual([(r["name"], r["via"], r["landed"], r["hits"], r["id"], r["icon"])
                          for r in merged],
                         [("Regeneration", "", 800, 8, "2", "b"), ("Regeneration", "pet", 50, 1, "3", "c")])
        self.assertEqual(merged[0]["by"], {"2": 200, "3": 500, "": 100})

    def test_fewer_small_rows_than_the_least_stay(self):
        from gui.group_healing_render import FOLD_LEAST, folded
        rows = [{"n": 1000}, *({"n": 5} for _ in range(FOLD_LEAST - 1))]
        self.assertEqual(folded(rows, "n", 2000), (rows, []))
        rows.append({"n": 4})
        shown, small = folded(rows, "n", 2000)
        self.assertEqual((len(shown), len(small)), (1, FOLD_LEAST))
        # A row of exactly one percent is a row
        self.assertEqual(folded([{"n": 20}, {"n": 1}, {"n": 1}, {"n": 1}], "n", 2000)[0], [{"n": 20}])


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestOneFigureWithTheFightPane(unittest.TestCase):
    """One figure built two ways (issue #275). The tab's Healed is the
    summary's heals on others and on themselves (healing_sources); the row's
    heal token, its hover and the Healing done tab a name here opens read
    fight_render.healing_total, from the row's 'healing' and its
    healing_done view. They must be one number on every row the tab has."""

    LINES = (
        heal(12000, _player(2), _player(1), 5000, 1000),
        heal(12500, _player(2), _player(2), 4000, 500),
        heal(13000, _player(2), _player(3), 2000, 0, "HOT_TICK", HOT_B),
        heal(13500, _player(3), _player(3), 300),
        heal(14000, PET, _player(2), 1500, ability=PET_HEAL),     # the logging player's pet
        heal(14500, PET, _player(1), 500, ability=PET_HEAL),      # on its owner: the owner's own
        heal(15000, _companion(95), _player(2), 2500, ability=COMPANION_HEAL),
        heal(15500, _companion(95), _player(1), 800, ability=COMPANION_HEAL),
        heal(16000, _player(1), _player(1), 0, 700),              # all overheal
    )

    def _entry(self, accrue):
        return _fight(*self.LINES, before=[_companion_added(3000, 95, 1)], accrue=accrue)

    def test_a_rows_healed_is_the_healing_done_its_row_and_its_tab_give(self):
        from gui.fight_render import healing_total
        from gui.group_healing_render import source_rows
        for accrue, listed in ((False, 4), (True, 3)):
            entry = self._entry(accrue)
            rows = {row["id"]: row for row in source_rows(entry)}
            # The healer, the self-healer, the pet's owner and the companion,
            # whose row goes when its figures are added to its owner's
            self.assertEqual(len(rows), listed)
            for p in entry.players:
                row = rows.get(str(p["unit_id"]))
                with self.subTest(accrue=accrue, row=p["name"]):
                    if row is None:
                        self.assertTrue(accrue and p.get("companion"))
                        continue
                    self.assertEqual(row["healed"], healing_total(p))
                    self.assertEqual(row["others"], p["healing"])

    def test_a_share_is_of_the_figure_the_rows_token_shares(self):
        from gui.fight_render import group_healing, healing_share
        from gui.group_healing_render import players_healed, source_rows
        for accrue, players in ((False, 13300), (True, 16600)):
            entry = self._entry(accrue)
            rows = source_rows(entry)
            with self.subTest(accrue=accrue):
                self.assertEqual(players_healed(rows), players)
                self.assertEqual(players_healed(rows), group_healing(entry))
                healer = next(row for row in rows if row["id"] == "2")
                self.assertAlmostEqual(100.0 * healer["healed"] / players_healed(rows),
                                       healing_share(entry, healer["p"]))


class TestTheTab(FightTabsTestCase):

    def test_healing_sits_between_the_graph_and_instance_on_alt_h(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        win = self._window(_page_fight())
        tabs = win.fight_tabs
        self.assertEqual([tabs.tabText(i) for i in range(tabs.count())],
                         ["&Fight", "D&eaths", "E&vents", "DPS &graph", "&Healing", "&Instance"])
        self.assertEqual(win.healing_view.accessibleName(), "Healing")
        for press in (1, 2):
            QTest.keyClick(win, Qt.Key_H, Qt.AltModifier)
            self.assertIs(tabs.currentWidget(), win.healing_view, press)
        self.assertIn("10,600 healing on the group", win.healing_view.toPlainText())

    def test_the_page_is_drawn_when_shown_and_follows_the_lists_fight(self):
        first = _page_fight()
        win = self._window(first)
        self.assertEqual(win.healing_view.toPlainText(), "")  # not drawn while hidden
        win.fight_tabs.setCurrentWidget(win.healing_view)
        self.assertIs(win._healing_entry, first)
        second = _fight(heal(12000, _player(3), _player(1), 4321))
        win._on_fight_completed(second)
        self.assertIs(win.fight_tabs.currentWidget(), win.healing_view)
        self.assertIs(win._healing_entry, second)
        self.assertIn("4,321 healing on the group", win.healing_view.toPlainText())
        # Back to the first fight from another tab: drawn for it when shown
        win.fight_tabs.setCurrentIndex(0)
        win.history_list.select_fight(0)
        self.assertIn("4,321", win.healing_view.toPlainText())
        win.fight_tabs.setCurrentWidget(win.healing_view)
        self.assertIn("10,600 healing on the group", win.healing_view.toPlainText())

    def test_a_name_opens_healing_done_in_the_fight_the_page_shows(self):
        from PySide6.QtCore import QUrl

        from gui.fight_render import healing_done_href
        from gui.player_window import HEALING_DONE_TAB
        first = _page_fight()
        win = self._window(first)
        win.fight_tabs.setCurrentWidget(win.healing_view)
        win.healing_view.anchorClicked.emit(QUrl(healing_done_href("2")))
        window = win._player_window
        self.assertEqual((window.entry, window.unit_id, window.current_tab()),
                         (first, "2", HEALING_DONE_TAB))

    def test_the_search_works_on_the_page_and_hide_names_draws_it_again(self):
        win = self._window(_page_fight())
        win.fight_tabs.setCurrentWidget(win.healing_view)
        self.assertIs(win._search_view(), win.healing_view)
        win.search_field.setText("Mending")
        _app_events()
        self.assertEqual(len(win._search_matches()), 1)
        self.assertIn("@templar", win.healing_view.toPlainText())
        win.hide_names_action.setChecked(True)
        _app_events()
        self.assertNotIn("templar", win.healing_view.toPlainText())
        # Names hidden, the search is emptied (issue #636); the page is
        # searched as before, and drawn again it keeps the search
        win.search_field.setText("Mending")
        self.assertEqual(len(win._search_matches()), 1)
        win.hide_names_action.setChecked(False)
        _app_events()
        self.assertIn("@templar", win.healing_view.toPlainText())
        self.assertEqual(len(win._search_matches()), 1)

    def test_a_page_with_no_fight_empties_it(self):
        win = self._window(_page_fight())
        win.fight_tabs.setCurrentWidget(win.healing_view)
        win._show_replaying()
        self.assertEqual(win.healing_view.toPlainText(), "")
        self.assertIsNone(win._healing_entry)
        win._show_fight()
        self.assertIs(win.fight_tabs.currentWidget(), win.healing_view)
        self.assertIn("10,600 healing on the group", win.healing_view.toPlainText())

    def test_the_text_size_reaches_the_page(self):
        win = self._window(_page_fight())
        win.fight_tabs.setCurrentWidget(win.healing_view)
        before = win.healing_view.font().pointSizeF()
        win.set_text_size(150)
        self._settle()
        self.assertGreater(win.healing_view.font().pointSizeF(), before)
        self.assertIn("10,600 healing on the group", win.healing_view.toPlainText())


def _app_events():
    _ensure_app().processEvents()


if __name__ == "__main__":
    unittest.main()
