#!/usr/bin/env python3
"""The Credited DPS tab's page (gui.credit_render, issue #576) for a made-up
fight, and the players' guide to it, docs/credited-dps.md: its example is
the sum's own (credit.share_out), and its links lead somewhere."""

import re
import unittest
from html import unescape
from pathlib import Path
from unittest import mock

from credit import (
    LENGTHENS,
    NAMED,
    NO_VALUE,
    NOT_SEEN,
    NOT_TOLD,
    Attacker,
    Stand,
    share_out,
)
from credit_table import (
    EFFECTS,
    ENCHANTMENT,
    INDEX,
    MASTERY,
    SET,
    SKILL,
    STATUS,
    Source,
)
from fight_history import FightHistoryEntry
from tests.unit.test_gui import HAVE_QT, _ensure_app

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "docs" / "credited-dps.md"
PAPER = ROOT / "site" / "research" / "group-buff-values" / "index.html"
PAPER_URL = "https://xop.co/eso-live-encounterlog-sets-abilities/research/group-buff-values/"


def _source(name, kind, effects, covered, credit, loss, icon=""):
    return {"name": name, "kind": kind, "ability_id": "1", "icon": icon, "effects": effects,
            "covered": covered, "credit": credit, "loss": loss}


def _tank(**more):
    """10,000 DPS on the bosses, 1% of the group's, over the fight's minute."""
    return {"unit_id": "1", "role": "T", "name": "@tank", "gear": [], "sets": [],
            "damage": {"boss": 600000, "total": 700000},
            "credit": {"own": 366000, "credit": 9600000, "sets": [], "sources": [
                _source("Elemental Susceptibility", SKILL, ["Major Breach", "Minor Vulnerability"],
                        0.62, 4140000, 2580000, "ability_a"),
                _source("Lucent Echoes", SET, ["Lucent Echoes"], 0.94, 1500000, 1920000)]},
            **more}


def _entry(*players, **fight):
    entry = FightHistoryEntry()
    entry.boss_name, entry.duration_s, entry.boss_dps_time_s = "Somebody", 70.0, 60.0
    entry.credit = {"on": "boss", "damage": 60000000}
    entry.group_boss_dps = 1000000.0
    entry.players = list(players or (_tank(), {"unit_id": "2", "role": "D", "name": "@dd", "credit": None}))
    for key, value in fight.items():
        setattr(entry, key, value)
    return entry


def _text(page):
    """The page as a reader sees it: a line a paragraph or row, the cells
    apart."""
    page = re.sub(r"</(p|tr)>", "\n", re.sub(r"</td>", " | ", page))
    return re.sub(r"[^\S\n]+", " ", unescape(re.sub(r"<[^>]+>", "", page)))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestThePage(unittest.TestCase):

    def setUp(self):
        _ensure_app()

    def page(self, entry, unit="1", **options):
        from gui.credit_render import render_credit_html
        return render_credit_html(entry, unit, **options)

    def lines(self, entry, unit="1"):
        return [line.strip(" |") for line in _text(self.page(entry, unit)).splitlines() if line.strip(" |")]

    def test_the_figure_its_parts_and_the_dps_it_is_not(self):
        """Each a DPS over the group's time on the bosses and a share of the
        group's damage to them."""
        lines = self.lines(_entry())
        self.assertEqual(lines[0], "Credited DPS 166.1k · 16.6% of the group's boss damage")
        self.assertIn("6.1k · 0.6% own hits without the others' buffs", lines[1])
        self.assertIn("160.0k · 16.0% credit", lines[1])
        self.assertEqual(lines[2], "Over the group's 1:00 on the bosses. The player's own DPS over that time is "
                                   "10.0k · 1.0%, and 3.9k of it came from the others' buffs.")

    def test_the_headline_alone_stands_in_the_frame_of_a_conclusion(self):
        """Issue #651: the frame the Pen and crit tab has round its
        conclusion, in the theme's colours, and the two parts under it."""
        from gui.build_render import conclusion_frame
        from gui.fight_render import _theme
        for dark in (False, True):
            page = self.page(_entry(), dark=dark)
            [(style, framed)] = re.findall(r"<td style='([^']*border[^']*)'>(.*?)</td>", page.split("<p")[0])
            self.assertEqual(style, conclusion_frame(_theme(dark)))
            self.assertEqual(_text(framed), "Credited DPS 166.1k · 16.6% of the group's boss damage")
            self.assertEqual(page.count("border-left-width:3px"), 1)
        self.assertNotEqual(conclusion_frame(_theme(False)), conclusion_frame(_theme(True)))

    def test_the_headlines_figure_is_a_step_above_the_pages_text(self):
        """A size relative to the page's own, and nothing else is larger
        than the page's text. Never a size in points: the wheel's zoom
        leaves one as it is."""
        for size in (9.0, 14.0):
            page = self.page(_entry(), base_pt=size)
            self.assertIn("<b style='font-size:large'>166.1k · 16.6%</b>", page)
            self.assertEqual(re.findall(r"font-size:([^;']+)", page).count("large"), 1)
            self.assertEqual({float(found) for found in re.findall(r"font-size:([\d.]+)pt", page)},
                             {round(size * 0.85, 2)})

    def test_the_headlines_figure_stays_the_larger_when_the_page_is_zoomed(self):
        """Ctrl and the mouse wheel zoom a page by its view's font, and the
        page is not drawn again. A figure of 11.7 pt stood beside words of
        12 pt at three notches: the line was then no higher than the one
        under it."""
        from PySide6.QtGui import QTextTable

        from gui.player_window import CREDIT_TAB, PlayerWindow
        window = PlayerWindow()
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        window.open(_entry(), "1", CREDIT_TAB, dark=False)
        view = window.view(CREDIT_TAB)

        def line_heights():
            """(the headline's, its parts') as the page is laid out now."""
            document = view.document()
            document.documentLayout().documentSize()
            frame = next(child for child in document.rootFrame().childFrames() if isinstance(child, QTextTable))
            headline = frame.cellAt(0, 0).firstCursorPosition().block()
            parts = headline.next()
            while parts.isValid() and "own hits" not in parts.text():
                parts = parts.next()
            self.assertTrue(parts.isValid(), "the line of the two parts")
            self.assertIn("Credited DPS", headline.text())
            return headline.layout().lineAt(0).height(), parts.layout().lineAt(0).height()

        seen = []
        for notches in (0, 3, 3):
            view.zoomIn(notches)
            headline, parts = line_heights()
            self.assertGreater(headline, parts, view.font().pointSizeF())
            seen.append(parts)
        self.assertLess(seen[0], seen[1])
        self.assertLess(seen[1], seen[2])

    def test_qt_draws_the_frame(self):
        """Qt's rich text draws a line round a table's cell and round nothing
        else: the page's first table is the frame, one cell with a hairline
        on each side and the bar at its left."""
        from PySide6.QtGui import QTextDocument, QTextFormat, QTextTable

        from gui.fight_render import _theme
        for dark in (False, True):
            document = QTextDocument()
            document.setHtml(self.page(_entry(), dark=dark))
            frame = next(child for child in document.rootFrame().childFrames() if isinstance(child, QTextTable))
            self.assertEqual((frame.rows(), frame.columns()), (1, 1))
            cell = frame.cellAt(0, 0).format().toTableCellFormat()
            self.assertEqual([cell.leftBorder(), cell.topBorder(), cell.rightBorder(), cell.bottomBorder()],
                             [3, 1, 1, 1])
            self.assertEqual(cell.leftBorderBrush().color().name(), _theme(dark)["muted"])
            self.assertEqual({brush.color().name() for brush in (cell.topBorderBrush(), cell.rightBorderBrush(),
                                                                 cell.bottomBorderBrush())},
                             {_theme(dark)["frame_border"]})
            # And Qt reads the figure in it, and nothing else, as a step larger
            block = frame.cellAt(0, 0).firstCursorPosition().block()
            self.assertEqual(block.text(), "Credited DPS 166.1k · 16.6% of the group's boss damage")
            steps, pieces = {}, block.begin()
            while not pieces.atEnd():
                piece = pieces.fragment()
                steps[piece.text().strip()] = piece.charFormat().intProperty(QTextFormat.Property.FontSizeAdjustment)
                self.assertFalse(piece.charFormat().hasProperty(QTextFormat.Property.FontPointSize), piece.text())
                pieces += 1
            self.assertEqual(steps, {"Credited DPS": 0, "166.1k · 16.6%": 1, "of the group's boss damage": 0})

    def test_a_players_own_dps_without_the_others_in_it_or_none(self):
        """The line says only what there is: nobody else's buff on their
        hits, and a healer who never hit a boss."""
        for dealt, own, line in ((366000, 366000, " The player's own DPS over that time is 6.1k · 0.6%."),
                                 (0, 0, "")):
            player = _tank(damage={"boss": dealt, "total": 700000})
            player["credit"]["own"] = own
            self.assertEqual(self.lines(_entry(player))[2], "Over the group's 1:00 on the bosses." + line)

    def test_the_shares_are_of_the_same_damage_as_the_panes(self):
        """The group's boss damage has a companion's hits in it, and those of
        a player without a row, which are nobody's here: the shares are of
        the whole, as the fight pane's are, and the page says how much of it
        is nobody's."""
        page = self.lines(_entry(group_boss_dps=1250000.0))
        self.assertEqual(page[0], "Credited DPS 166.1k · 13.3% of the group's boss damage")
        self.assertIn("69.0k · 5.5% | 43.0k · 3.4%", "\n".join(page))
        self.assertIn("20% of the group's boss damage is by companions, or by players whose build the log "
                      "does not have. It is in the percentages, but nobody is credited for it, and Covered "
                      "leaves it out.", page)
        # From half a percent on: below that it changes no figure to speak of
        for whole, said in ((1000000.0, False), (1004000.0, False), (1006000.0, True)):
            self.assertEqual("companions" in "\n".join(self.lines(_entry(group_boss_dps=whole))), said, whole)

    def test_a_boss_hit_once_is_a_share_of_the_same_too(self):
        """The group's DPS then divides by a second, not by the span of 0."""
        lines = self.lines(_entry(boss_dps_time_s=0.0, group_boss_dps=60000000.0))
        self.assertIn("16.6% of the group's boss damage", lines[0])
        self.assertNotIn("companions", "\n".join(lines))

    def test_a_row_for_each_source_with_the_credit_before_the_loss(self):
        lines = self.lines(_entry())
        head = next(i for i, line in enumerate(lines) if line.startswith("Set or skill"))
        self.assertEqual(lines[head], "Set or skill | Gives | Covered | Credit | Loss")
        self.assertEqual(lines[head + 1], "Elemental Susceptibility | Major Breach, Minor Vulnerability | 62% | "
                                          "69.0k · 6.9% | 43.0k · 4.3%")
        self.assertEqual(lines[head + 2], "Lucent Echoes set | critical damage | 94% | 25.0k · 2.5% | 32.0k · 3.2%")

    def test_what_a_thing_gives_is_never_its_own_name_again(self):
        """A buff every player knows by name keeps it. The rest are effects
        only this table names: for those it says what they change."""
        from gui.credit_render import gives
        known = {effect.name for effect in EFFECTS if effect.name.startswith(("Major ", "Minor "))}
        known |= {"Exploitation", "Touch of Z'en", "Off Balance", "Heat Shock"}
        said = {effect.name: gives([effect.name]) for effect in EFFECTS}
        self.assertEqual({name for name, words in said.items() if name == words}, known)
        self.assertEqual({said[name] for name in said.keys() - known},
                         {"armour", "critical damage", "weapon and spell damage", "more Magicka and Stamina",
                          "more damage"})
        for name, words in (("Crusher", "armour"), ("Flame Weakness", "critical damage"),
                            ("Pearlescent Ward", "weapon and spell damage"), ("Standard of Might", "more damage")):
            self.assertEqual(said[name], words)
        # Said once where two effects of one source read the same
        self.assertEqual(gives(["Major Brittle", "Flame Weakness", "Frost Weakness"]), "Major Brittle, critical damage")
        # A row that has the buff's name because the log tells no source: what the buff changes
        for name, words in (("Major Breach", "armour"), ("Minor Force", "critical damage"),
                            ("Major Vulnerability", "more damage"), ("Off Balance", "more damage")):
            self.assertEqual(gives([name], name), words)
        self.assertEqual({name for name in said if gives([name], name) == name}, set())
        tank = _tank()
        tank["credit"]["sources"] = [_source("Major Breach", "", ["Major Breach"], 0.5, 90, 50)]
        self.assertIn("Major Breach source not in the log | armour |", "\n".join(self.lines(_entry(tank))))

    def test_a_small_cover_is_not_none(self):
        tank = _tank()
        tank["credit"]["sources"] = [_source("Sundered", STATUS, ["Minor Breach"], 0.004, 90, 0)]
        self.assertIn("| <1% |", _text(self.page(_entry(tank))))

    def test_a_kind_is_named_where_the_name_does_not_say_it(self):
        tank = _tank()
        tank["credit"]["sources"] = [
            _source("Crusher enchantment", ENCHANTMENT, ["Crusher"], 0.5, 100, 50),
            _source("Sundered", STATUS, ["Minor Breach"], 0.5, 90, 50),
            _source("Tundra's Maw", MASTERY, ["Major Brittle"], 0.5, 80, 50),
            _source("Minor Force", "", ["Minor Force"], 0.5, 70, 50)]
        text = "\n".join(self.lines(_entry(tank)))
        for start in ("Crusher enchantment | armour", "Sundered status effect |", "Tundra's Maw class mastery |",
                      "Minor Force source not in the log |"):
            self.assertIn(start, text)

    def test_a_set_without_a_row_says_why(self):
        tank = _tank()
        tank["credit"]["sets"] = [{"name": "Pillager's Profit", "why": NO_VALUE},
                                  {"name": "Jorvuld's Guidance", "why": LENGTHENS},
                                  {"name": "Turning Tide", "why": NOT_SEEN},
                                  {"name": "Martial Knowledge", "why": NOT_TOLD}]
        lines = self.lines(_entry(tank))
        for name, words in (("Pillager's Profit", "not counted"),
                            ("Jorvuld's Guidance", "counted in what it lengthens"),
                            ("Turning Tide", "not up on a boss, or on anybody else who hit one"),
                            ("Martial Knowledge", "counted in the skill or effect it came with")):
            self.assertIn(f"{name} set | {words}", lines)
        # Said in small print only where a set reads so
        self.assertTrue(any(line.startswith("Not counted:") for line in lines))
        self.assertFalse(any(line.startswith("Not counted:") for line in self.lines(_entry())))

    def test_the_notes_say_what_the_columns_mean_and_whose_figure_it_is_not(self):
        text = "\n".join(self.lines(_entry()))
        for word in ("Covered:", "Credit:", "Loss:", "Losses do not add up", "not the DPS that Combat Metrics shows",
                     "Healing"):
            self.assertIn(word, text)

    def test_covered_is_what_had_it_and_not_how_long_it_was_up(self):
        """A buff on six of twelve players covers their hits alone, however
        long it is up (credit.Part.covered)."""
        [note] = [line for line in self.lines(_entry()) if line.startswith("Covered:")]
        self.assertEqual(note, "Covered: the share of the group's boss damage that had it: dealt to a boss with the "
                               "debuff on it, or by a player with the buff.")

    def test_the_small_print_is_smaller_than_the_page_at_any_size(self):
        for size in (9.0, 14.0):
            self.assertIn(f"font-size:{size * 0.85:.2f}pt", self.page(_entry(), base_pt=size))

    def test_the_colours_of_the_dark_theme(self):
        from gui.fight_render import _theme
        for dark in (False, True):
            page = self.page(_entry(), dark=dark)
            self.assertIn(f"color:{_theme(dark)['link']}", page)
            self.assertNotIn(f"color:{_theme(not dark)['link']}", page)

    def test_the_reasons_for_a_low_loss_are_all_there(self):
        """The same from anything else, no armour left, and critical damage
        at its cap: the three ways in which credit.share_out gives one."""
        text = "\n".join(self.lines(_entry()))
        self.assertIn("where something else gave the same, the boss had no armour left, or critical damage was "
                      "at its cap", text)

    def test_one_line_where_there_is_nothing(self):
        """A damage dealer, a fight without a boss, an entry without the
        figures and a player the fight does not have."""
        from gui.credit_render import NO_BOSS, NO_PLAYER, NOT_CREDITED, NOT_RECORDED
        for entry, unit, line in ((_entry(), "2", NOT_CREDITED),
                                  (_entry(credit={"on": "", "damage": 0}), "1", NO_BOSS),
                                  (_entry(credit={"on": "", "damage": 0}), "2", NO_BOSS),
                                  (_entry(credit=None), "1", NOT_RECORDED),
                                  (_entry(), "9", NO_PLAYER)):
            self.assertEqual(self.lines(entry, unit), [line])
            # No figure, no frame: one round an absence would draw the eye to nothing
            self.assertNotIn("border", self.page(entry, unit))

    def test_a_healer_who_brought_nothing(self):
        """Their own hits and the sets they wore still stand there."""
        from gui.credit_render import NOTHING_BROUGHT
        healer = {"unit_id": "3", "role": "H", "name": "@healer",
                  "credit": {"own": 60000, "credit": 0, "sources": [], "sets": [
                      {"name": "Pillager's Profit", "why": NO_VALUE}]}}
        lines = self.lines(_entry(healer), "3")
        self.assertEqual(lines[0], "Credited DPS 1.0k · 0.1% of the group's boss damage")
        self.assertIn(NOTHING_BROUGHT, lines)
        self.assertIn("Pillager's Profit set | not counted", lines)

    def test_a_loss_never_reads_below_nothing(self):
        """Rounding can leave it a hair under 0."""
        tank = _tank()
        tank["credit"]["sources"] = [_source("Sundered", STATUS, ["Minor Breach"], 0.5, 90, -1)]
        self.assertNotIn("-", _text(self.page(_entry(tank))).split("Sundered")[1].split("\n")[0])

    def test_a_boss_hit_once_has_a_second(self):
        """As every DPS of the app (damage_stats.dps)."""
        self.assertEqual(self.lines(_entry(boss_dps_time_s=0.0))[0][:20], "Credited DPS 9.97M ·")

    def test_sets_and_skills_lead_to_their_pages(self):
        """What has no page has no link, and every link has a hover."""
        from ability_icons import esohub_ability_url, esohub_set_url
        from gui.credit_render import GUIDE_URL, credit_tooltips
        entry = _entry()
        entry.players[0]["credit"]["sources"].append(
            _source("Blockade of Frost", SKILL, ["Minor Breach"], 0.5, 10, 0))
        page, tips = self.page(entry), credit_tooltips(entry, "1")
        links = set(re.findall(r"href='([^']+)'", page))
        self.assertEqual(links, {esohub_ability_url("Elemental Susceptibility"), esohub_set_url("Lucent Echoes"),
                                 GUIDE_URL})
        self.assertEqual(set(tips), links)
        self.assertIn("Lucent Echoes", tips[esohub_set_url("Lucent Echoes")])

    def test_a_worn_sets_hover_has_its_bonus_lines(self):
        """The one its link on the Build tab has, by the version worn."""
        from ability_icons import esohub_set_url
        from gui.credit_render import credit_tooltips
        entry = _entry(_tank(sets=[(5, "Perfected Lucent Echoes", False)]))
        [tip] = [text for href, text in credit_tooltips(entry, "1").items()
                 if href.startswith(esohub_set_url("Perfected Lucent Echoes"))]
        self.assertIn("(5)", tip)

    def test_an_icon_the_app_holds(self):
        class Icons:
            @staticmethod
            def has(stem):
                return stem == "ability_a"
        self.assertEqual(self.page(_entry(), icons=Icons()).count("<img"), 1)
        self.assertNotIn("<img", self.page(_entry()))

    def test_a_skills_icon_is_the_one_on_the_players_bar(self):
        """Many of the ids that stand for a source carry the picture the
        game gives whatever has none: that one is left out."""
        class Icons:
            @staticmethod
            def has(_stem):
                return True
        tank = _tank(back_bar_slots=[{"name": "Elemental Susceptibility", "icon": "ability_bar"}])
        tank["credit"]["sources"][0]["icon"] = tank["credit"]["sources"][1]["icon"] = "ability_mage_065"
        page = self.page(_entry(tank), icons=Icons())
        self.assertEqual(re.findall(r'src="icon:(\w+)"', page), ["ability_bar"])

    def test_the_tab_of_the_players_window(self):
        """A companion has none of it."""
        from gui.player_window import CREDIT_TAB, NO_COMPANION_DATA, PlayerWindow
        window = PlayerWindow()
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        entry = _entry(_tank(), {"unit_id": "8", "role": "C", "name": "Isobel", "companion": True})
        window.open(entry, "8", CREDIT_TAB, dark=False)
        self.assertEqual(window.view(CREDIT_TAB).toPlainText().strip(), NO_COMPANION_DATA)
        window.open(entry, "1", CREDIT_TAB, dark=False)
        self.assertIn("Credited DPS", window.view(CREDIT_TAB).toPlainText())
        self.assertEqual(window.windowTitle(), "Credited DPS – @tank")

    def test_the_window_hands_the_page_its_theme_font_icons_and_hovers(self):
        from ability_icons import esohub_set_url
        from gui.credit_render import credit_tooltips, render_credit_html
        from gui.player_window import CREDIT_TAB, PlayerWindow
        window = PlayerWindow()
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        entry, seen = _entry(), []

        def render(*args, **options):
            seen.append(options)
            return render_credit_html(*args, **options)
        with mock.patch("gui.player_window.render_credit_html", render):
            window.open(entry, "1", CREDIT_TAB, dark=True)
        view = window.view(CREDIT_TAB)
        self.assertIs(seen[-1]["dark"], True)
        self.assertIs(seen[-1]["icons"], view.icons)
        self.assertEqual(seen[-1]["base_pt"], view.font().pointSizeF())
        tips = credit_tooltips(entry, "1")
        self.assertIn(esohub_set_url("Lucent Echoes"), tips)
        self.assertEqual(view._tooltips, tips)


class TestTheGuide(unittest.TestCase):
    """docs/credited-dps.md."""

    @classmethod
    def setUpClass(cls):
        cls.text = GUIDE.read_text(encoding="utf-8")

    @staticmethod
    def hit(penetration, on_boss, on_player=()):
        """What a hit of 10,000 comes to, by the app's own sum: (the own
        part, {source: (credit, loss)})."""
        def stands(rows):
            return [Stand(INDEX[effect], 0, 1000, who, Source(name, SKILL), NAMED) for who, name, effect in rows]
        shares = share_out({"dd": {"boss": {0: 10000}}}, {"dd": stands(on_player)}, {"boss": stands(on_boss)},
                           {"dd": Attacker(penetration, 50.0, 125.0, 0.0)}, frozenset(("t1", "t2", "h")))
        return round(shares.own["dd"]), {source.name: (round(part.credit), round(part.loss))
                                         for (_who, source), part in shares.parts.items()}

    def rows(self, start):
        """The figures of the guide's rows of two that begin with *start*."""
        return [tuple(int(cell.replace(",", "")) for cell in line.strip("| ").split("|")[1:])
                for line in self.text.splitlines() if line.startswith(f"| {start}") and line.count("|") == 4]

    def test_the_example_is_the_apps_own_sum(self):
        own, parts = self.hit(6000, [("t1", "Pierce Armor", "Major Breach"),
                                     ("t2", "Turning Tide", "Major Vulnerability")],
                              [("h", "Spell Power Cure", "Major Courage")])
        self.assertIn(f"**{own:,}**", self.text)
        self.assertIn(f"**{10000 - own:,}**", self.text)
        for name in ("Turning Tide", "Spell Power Cure"):
            self.assertEqual(self.rows(name), [parts[name]])
        breach = parts["Pierce Armor"]
        self.assertIn(f"would have been {10000 - breach[1]:,}", self.text)
        # How much larger each made the hit, and the three together
        larger = [self.hit(6000, *on)[0] for on in (
            ([("t1", "a", "Major Breach")],), ([("t2", "b", "Major Vulnerability")],),
            ([], [("h", "c", "Major Courage")]))]
        for start, without in zip(("| Major Breach, with", "| Major Vulnerability |", "| Major Courage |"), larger):
            [row] = [line for line in self.text.splitlines() if line.startswith(start)]
            self.assertAlmostEqual(float(row.strip("| %").split("|")[1]), 100 * (10000 / without - 1), delta=0.06)
        [together] = re.findall(r"10,000 ÷ ([\d.]+)", self.text)
        self.assertEqual(round(10000 / float(together)), own)
        # And where armour runs out
        _own, parts = self.hit(12000, [("t1", "Pierce Armor", "Major Breach"), ("t1", "Crusher", "Crusher")])
        self.assertEqual(self.rows("Pierce Armor"), [breach, parts["Pierce Armor"]])
        self.assertEqual(self.rows("Crusher enchantment |"), [parts["Crusher"]])

    def test_the_ways_to_a_low_loss_are_the_apps(self):
        """The guide names three, and each is one: a credit with next to no
        loss. The attackers have 115% critical damage, so all three buffs to
        it are over the cap by one alone."""
        [row] = [line for line in self.text.splitlines() if line.startswith("| Loss far below credit")]
        for way in ("the same buff or debuff", "armour", "125%"):
            self.assertIn(way, row)

        def losses(on_boss, on_player=(), penetration=0, critical=50.0):
            def stands(rows):
                return [Stand(INDEX[effect], 0, 1000, who, Source(name, SKILL), NAMED) for who, name, effect in rows]
            shares = share_out({"dd": {"boss": {0: 10000}}}, {"dd": stands(on_player)}, {"boss": stands(on_boss)},
                               {"dd": Attacker(penetration, critical, 125.0, 0.7)}, frozenset(("t1", "t2", "h")))
            for part in shares.parts.values():
                self.assertGreater(part.credit, 50)
            return [round(part.loss) for part in shares.parts.values()]
        # The same debuff from two tanks, and from one tank twice
        self.assertEqual(losses([("t1", "a", "Major Vulnerability"), ("t2", "b", "Major Vulnerability")]), [0, 0])
        self.assertEqual(losses([("t1", "a", "Major Vulnerability"), ("t1", "b", "Major Vulnerability")]), [0, 0])
        self.assertEqual(losses([("t1", "a", "Crusher"), ("t2", "b", "Major Breach")], penetration=16092), [0, 0])
        self.assertEqual(losses([("t2", "b", "Minor Brittle")], [("t1", "a", "Lucent Echoes"),
                                                                ("h", "c", "Major Force")], 18200, 115.0), [0, 0, 0])

    @unittest.skipUnless(HAVE_QT, "PySide6 not installed")
    def test_it_shows_the_top_of_the_page_as_it_is(self):
        """The page's own three lines, the first of them the framed one. The
        figures are those of the guide's picture, so only the words can be
        compared."""
        from gui.credit_render import render_credit_html

        def words(lines):
            return [re.sub(r"\d[\d.:]*k?", "#", line.strip(" |")) for line in lines]
        shown = re.search(r"```text\n(.+?)\n```", self.text, re.DOTALL).group(1).splitlines()
        self.assertEqual(words(shown), words(_text(render_credit_html(_entry(), "1")).splitlines()[:3]))
        self.assertIn("The first line stands in a frame", self.text)

    @unittest.skipUnless(HAVE_QT, "PySide6 not installed")
    def test_the_words_of_the_app_are_the_guides(self):
        """Of both guides, and neither calls Covered the time something was
        up."""
        from gui.credit_render import WHY
        user_guide = (ROOT / "docs" / "user-guide.md").read_text(encoding="utf-8")
        for words in WHY.values():
            self.assertIn(words, self.text.lower())
            self.assertIn(f"`{words}`", user_guide)
        for text in (self.text, user_guide):
            self.assertRegex(text, r"\*\*Covered\*\* (is )?the share of the group's boss damage that had it")
            self.assertNotIn("dealt while it was up", text)

    def test_every_link_leads_somewhere(self):
        def slug(heading):
            return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")
        paper = PAPER.read_text(encoding="utf-8")
        targets = re.findall(r"\]\(([^)]+)\)", self.text)
        self.assertGreater(len(targets), 12)
        for target in targets:
            path, _, anchor = target.partition("#")
            if path == PAPER_URL:
                self.assertTrue(not anchor or f'id="{anchor}"' in paper, target)
                continue
            self.assertFalse(path.startswith("http"), target)
            file = GUIDE.parent / path if path else GUIDE
            self.assertTrue(file.is_file(), target)
            if anchor:
                headings = re.findall(r"^#+ (.+)$", file.read_text(encoding="utf-8"), re.MULTILINE)
                self.assertIn(anchor, map(slug, headings), target)

    def test_the_value_of_a_buff_is_looked_up_where_the_paper_has_it(self):
        """Appendix A has the values the app counts with (test_credit_table),
        section 4.1 how the pairs of hits agree with the game's numbers; 4.2
        is what each added over all the fights."""
        for start, words, count in (
                ("| How much larger each buff makes a hit", ("Major Courage", "Mean factor while up"), 2),
                ("| That the game's own numbers hold", ("Major Courage", "Major Breach", "Measured on a hit"), 1)):
            [row] = [line for line in self.text.splitlines() if line.startswith(start)]
            anchors = re.findall(r"#([^)]+)\)", row)
            self.assertEqual(len(anchors), count)
            for anchor in anchors:
                section = re.search(rf'id="{re.escape(anchor)}".*?(?=<h[23])', PAPER.read_text(encoding="utf-8"), re.DOTALL)
                for word in words:
                    self.assertIn(word, section.group(0).replace("\u00a0", " "))

    def test_it_names_the_papers_version(self):
        [version] = set(re.findall(r"\(version ([\d.]+)\)", self.text))
        self.assertRegex(PAPER.read_text(encoding="utf-8"), rf"[Vv]ersion {re.escape(version)}\b")


if __name__ == "__main__":
    unittest.main()
