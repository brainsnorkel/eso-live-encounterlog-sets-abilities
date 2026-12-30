#!/usr/bin/env python3
"""The Credited DPS tab's page (gui.credit_render, issue #576) for a made-up
fight, and the players' guide to it, docs/credited-dps.md: its example is
the sum's own (credit.share_out), and its links lead somewhere."""

import re
import unittest
from html import unescape
from pathlib import Path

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
        self.assertIn("10.0k · 1.0%", lines[2])
        self.assertIn("3.9k · 0.4%", lines[2])
        self.assertIn("1:00 on the bosses", lines[2])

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
        for same in (1000000.0, 1000900.0):
            self.assertNotIn("companions", "\n".join(self.lines(_entry(group_boss_dps=same))), same)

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
                            ("Turning Tide", "not up on a boss or on anybody else"),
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
                                  (_entry(credit=None), "1", NOT_RECORDED),
                                  (_entry(), "9", NO_PLAYER)):
            self.assertEqual(self.lines(entry, unit), [line])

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
        """The page's own three lines. The figures are those of the guide's
        picture, so only the words can be compared."""
        from gui.credit_render import render_credit_html

        def words(lines):
            return [re.sub(r"\d[\d.:]*k?", "#", line) for line in lines]
        shown = re.search(r"```text\n(.+?)\n```", self.text, re.DOTALL).group(1).splitlines()
        self.assertEqual(words(shown), words(_text(render_credit_html(_entry(), "1")).splitlines()[:3]))

    @unittest.skipUnless(HAVE_QT, "PySide6 not installed")
    def test_the_words_of_the_app_are_the_guides(self):
        from gui.credit_render import WHY
        for words in WHY.values():
            self.assertIn(words, self.text.lower())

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

    def test_it_names_the_papers_version(self):
        [version] = set(re.findall(r"\(version ([\d.]+)\)", self.text))
        self.assertRegex(PAPER.read_text(encoding="utf-8"), rf"[Vv]ersion {re.escape(version)}\b")


if __name__ == "__main__":
    unittest.main()
