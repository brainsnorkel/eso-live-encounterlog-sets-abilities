#!/usr/bin/env python3
"""The tables of credited DPS (credit_table, issue #576): each id means one
effect in any game version, the names are the game's, the values are those
the game's texts give, and the times are there for what can be replaced."""

import html
import importlib.util
import json
import re
import sys
import unittest
from itertools import combinations
from pathlib import Path

import credit_table
import pen_crit
import self_check
from credit_table import (
    BY_HAND,
    CRIT,
    DAMAGE,
    EFFECTS,
    NAMED,
    NAMING,
    PARTS,
    SET,
    SHARED,
    SOURCES,
    meanings,
)
from effect_rules import SOURCE_IDS
from player_build import normal_set_name

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VERSIONS = ("eso.live.11.2", "eso.live.11.3", "eso.live.12.0", "eso.live.12.1", "")


def _script(name):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class TestEffects(unittest.TestCase):

    def test_an_id_means_one_effect_in_every_version(self):
        for version in VERSIONS:
            of = meanings(version)
            claimed = [i for at, effect in enumerate(EFFECTS) for i in effect.ids if of.get(i) == at]
            self.assertEqual(len(claimed), len(set(claimed)), version)
        # and none is listed under two effects without saying when
        listed = [i for effect in EFFECTS for i in effect.ids]
        twice = {i for i in listed if listed.count(i) > 1}
        spans = {i for _name, i in credit_table.SPANS}
        self.assertLessEqual(twice, spans)

    def test_an_id_that_changed_its_meaning(self):
        def name(ability_id, version):
            at = meanings(version).get(ability_id)
            return None if at is None else EFFECTS[at].name
        self.assertEqual([name("62320", v) for v in VERSIONS],
                         ["Minor Savagery or Prophecy"] * 3 + ["Exploitation"] * 2)
        self.assertEqual([name("62800", v) for v in VERSIONS],
                         ["Minor Brutality or Sorcery"] * 3 + [None] * 2)
        self.assertEqual([name("134340", v) for v in VERSIONS], [None] + ["Heat Shock"] * 4)

    def test_the_armour_and_critical_damage_values_are_pen_crits(self):
        points = {name: pen or crit for name, _ids, pen, crit in pen_crit.DEBUFFS + pen_crit.BUFFS}
        del points["Fated Fortune"]  # its Arcanist's alone, in the player's own figures
        self.assertEqual({e.name: e.value for e in EFFECTS if e.part <= CRIT}, points)

    def test_a_factor_is_a_gain_and_a_point_value_is_one_figure(self):
        for effect in EFFECTS:
            with self.subTest(effect.name):
                self.assertTrue(effect.ids)
                if effect.part == DAMAGE:
                    self.assertTrue(1.0 < effect.small < 1.12 and 1.0 < effect.value < 1.12)
                elif effect.name == "Touch of Z'en":  # as many points as its wearer keeps effects on the boss
                    self.assertTrue(0 < effect.small < effect.value < effect.says)
                else:
                    self.assertEqual(effect.value, effect.small)

    def test_the_buffs_whose_sources_lose_their_end_stand_by_the_shared_id_alone(self):
        for shared, sources in SOURCE_IDS.items():
            [effect] = [e for e in EFFECTS if shared in e.ids]
            self.assertEqual(set(effect.ids) - {"267420"}, {shared})  # a werewolf's own, whose lines are whole
            self.assertEqual({i for i in sources if NAMING.get(i) != effect.name},
                             sources & {"120013", "120015", "177886", "267420"})  # and the caster-less

    def test_no_caster_less_id_is_followed(self):
        self.assertTrue({"120008", "120013", "120015", "177885", "177886"}.isdisjoint(credit_table.followed()))

    def test_what_only_shares_a_buffs_name_is_not_followed(self):
        """The passive of who wears the set or has the mastery, the shield of
        Calculated Defense, an effect of the standard, and what Standard of
        Might and Bright Harbinger give their caster alone (issue #680). The
        generator does not offer them again."""
        left_out = _script("generate_effect_times").LEFT_OUT
        self.assertTrue(left_out.isdisjoint(credit_table.followed()))
        for name, buff, others in (("Powerful Assault", "61771", {"61763"}), ("Pearlescent Ward", "172621", {"171900"}),
                                   ("Calculated Defense", "268274", {"263873", "264991"}),
                                   ("Standard of Might", "32948", {"32950", "32956"}),
                                   ("Bright Harbinger", "263672", {"266179"})):
            with self.subTest(name):
                self.assertEqual(EFFECTS[credit_table.INDEX[name]].ids, (buff,))
                self.assertLessEqual(others, left_out)

    def test_an_id_of_its_holders_alone_is_one_that_is_followed(self):
        self.assertLessEqual(credit_table.OWN_ONLY, set(credit_table.followed()))


def _figure(effect, value):
    return f"×{value:.4f}" if effect.part == DAMAGE else f"{value:,g}"


class TestTheReference(unittest.TestCase):

    def test_the_guide_lists_the_values_the_app_uses(self):
        """docs/reference/damage-and-mitigation.md has a row for each effect,
        and no other."""
        text = (REPO_ROOT / "docs" / "reference" / "damage-and-mitigation.md").read_text(encoding="utf-8")
        section = text.split("## What each buff and debuff counts for in credited DPS", 1)[1].split("\n## ", 1)[0]
        rows = [line for line in section.splitlines() if line.startswith("| ") and not line.startswith("| Effect")]
        self.assertEqual(rows, [
            f"| {effect.name} | {'the group' if effect.scope == 'group' else 'the enemy'} | {PARTS[effect.part]} "
            f"| {_figure(effect, effect.value)} | {_figure(effect, effect.small)} "
            f"| {'' if effect.says is None else f'{effect.says:,g}'} |" for effect in EFFECTS])


# The table's name -> the paper's
PAPER_NAMES = {"Aggressive Horn's larger pools": "Aggressive Horn (the larger pools)"}


class TestThePaper(unittest.TestCase):
    """The measured values are the group buffs study's own (issue #640),
    read from its page in this repository."""

    @classmethod
    def setUpClass(cls):
        cls.page = (REPO_ROOT / "site" / "research" / "group-buff-values" / "index.html").read_text(encoding="utf-8")

    @staticmethod
    def rows(table):
        return [[" ".join(html.unescape(re.sub(r"<[^>]+>", "", cell)).split())
                 for cell in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.DOTALL)]
                for row in re.findall(r"<tr.*?</tr>", table, re.DOTALL)]

    def appendix(self):
        """Appendix A's tables of the trials (A.1) and of groups of four
        (A.2), its first two: effect -> its mean factor while up."""
        found = []
        for table in re.findall(r"<table.*?</table>", self.page, re.DOTALL):
            head, *rows = self.rows(table)
            if "Mean factor while up" in head:
                at = head.index("Mean factor while up")
                found.append({row[0]: float(row[at].strip("\u00d7")) for row in rows})
        return found[:2]

    def test_a_measured_factor_is_the_papers_mean(self):
        """A value that is to differ needs its reason here. What is too rare
        in small groups for a row has the large groups' figure."""
        large, small = self.appendix()
        self.assertGreater(len(large), len(small))
        alike = set()
        for effect in EFFECTS:
            if effect.part != DAMAGE:
                continue
            with self.subTest(effect.name):
                name = PAPER_NAMES.get(effect.name, effect.name)
                self.assertEqual(effect.value, large[name])
                self.assertEqual(effect.small, small.get(name, effect.value))
                if name not in small:
                    alike.add(name)
        self.assertEqual(alike, {"Aura of Pride", "Resonating Glyphic", "Shattering Banner"})

    def test_touch_of_zen_is_what_the_paper_counted(self):
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", self.page)).split())
        [(large, small)] = re.findall(
            r"the number was ([\d.]+) in trials.{0,80}In four-player groups it was ([\d.]+),", text)
        zen = EFFECTS[credit_table.INDEX["Touch of Z'en"]]
        self.assertEqual((zen.value, zen.small), (float(large), float(small)))


class TestSources(unittest.TestCase):

    def test_every_source_is_of_an_id_that_is_followed_and_not_shared(self):
        self.assertLessEqual(set(SOURCES) | set(credit_table.STATUSES), set(credit_table.followed()))
        self.assertTrue(SHARED.isdisjoint(SOURCES))
        self.assertLessEqual({s.kind for s in SOURCES.values()}, set(credit_table.KINDS))

    def test_a_sets_name_is_the_games(self):
        sets = json.loads((REPO_ROOT / "data" / "sets" / "bonuses_en.json").read_text(encoding="utf-8"))["sets"]
        names = {entry["name"] for entry in sets.values()}
        self.assertLessEqual(
            credit_table.set_names() | set(credit_table.LENGTHENING) | set(credit_table.NOT_TOLD_APART), names)

    # Sets whose text has a buff or debuff of the table's that they do not
    # give to others: it is their wearer's alone, or they ask for it
    WEARERS = frozenset((
        "Heem-Jas' Retribution", "Gryphon's Ferocity", "Tzogvin's Warband", "Unchained Aggressor",
        "Sea-Serpent's Coil", "Nix-Hound's Howl", "Tharriker's Strike", "Monomyth Reforged", "Vykand's Soulfury",
        "Huntsman's Warmask", "The Ruckus", "Armor of Truth", "Stuhn's Favor", "Frostbite", "Xanmeer Spellweaver"))

    def test_every_set_with_a_buff_of_the_tables_is_accounted_for(self):
        """By the texts, so that a set the game adds is found by the refresh
        after its patch: its buff has a row of its own (SOURCES), is not told
        apart, or is not for others."""
        sets = json.loads((REPO_ROOT / "data" / "sets" / "bonuses_en.json").read_text(encoding="utf-8"))["sets"]
        words = {word for effect in EFFECTS for word in (
            [f"{effect.name[:5]} {buff}" for buff in effect.name[6:].split(" or ")] if " or " in effect.name
            else [effect.name])} | {"Sundered", "Concussion", "Concussed", "Chilled"}
        found = {normal_set_name(entry["name"]) for entry in sets.values()
                 if any(word in bonus["text"] for bonus in entry["bonuses"] for word in words)}
        groups = (credit_table.set_names(), frozenset(credit_table.NOT_TOLD_APART),
                  frozenset(credit_table.AT_ALL_TIMES), self.WEARERS)
        self.assertEqual(found - frozenset().union(*groups), set())
        self.assertLessEqual(frozenset().union(*groups[1:]), found)
        for one, other in combinations(groups, 2):
            self.assertEqual(one & other, set())

    def test_what_a_set_gives_its_wearer_at_all_times_is_in_its_text(self):
        """Every buff of the table's its text has and no other, and nothing
        says 'at all times' that is not listed."""
        sets = json.loads((REPO_ROOT / "data" / "sets" / "bonuses_en.json").read_text(encoding="utf-8"))["sets"]
        buffs = {word: effect.name for effect in EFFECTS if effect.name.startswith(("Major ", "Minor "))
                 for word in (f"{effect.name[:5]} {buff}" for buff in effect.name[6:].split(" or "))}
        given = {}
        for entry in sets.values():
            for bonus in entry["bonuses"]:
                if "at all times" in bonus["text"] or entry["name"] == "Oakensoul Ring":
                    given.setdefault(entry["name"], set()).update(
                        name for word, name in buffs.items() if word in bonus["text"])
        self.assertEqual({name: set(its) for name, its in credit_table.AT_ALL_TIMES.items()},
                         {name: its for name, its in given.items() if its})

    def test_the_sets_buffs_table_agrees(self):
        """data/sets/set_buffs.json finds a set behind a buff's id from the
        logs, by who wore it; this table names the ones it needs by hand."""
        table = json.loads((REPO_ROOT / "data" / "sets" / "set_buffs.json").read_text(encoding="utf-8"))["buffs"]
        for ability_id, entry in table.items():
            source = SOURCES.get(ability_id)
            if source is not None and source.kind == SET:
                with self.subTest(ability_id):
                    self.assertEqual(source.name, entry["set"])


class TestValues(unittest.TestCase):

    def test_the_games_texts_give_the_values_in_use(self):
        """The refresh after a patch renews data/sets/bonuses_en.json: a
        value that changed there fails here until EFFECTS follows."""
        self.assertEqual(_script("check_credit_values").wrong(), [])

    def test_the_check_finds_a_changed_value_and_a_text_that_went(self):
        check = _script("check_credit_values")
        texts = {"9": {"name": "A Set", "bonuses": [
            {"text": "You gain Major Courage for 5 seconds, increasing your Weapon and Spell Damage by 500."}]},
                 "232": {"name": "Roar of Alkosh", "bonuses": [{"text": "up to a maximum of 6000."}]}}
        courage, alkosh, assault = (EFFECTS[credit_table.INDEX[n]] for n in
                                    ("Major Courage", "Roar of Alkosh", "Powerful Assault"))
        self.assertEqual((courage.where, assault.where), (NAMED, "180"))
        found = check.wrong(texts, (courage, alkosh, assault))
        self.assertEqual([line.split(":")[0] for line in found], ["Major Courage", "Powerful Assault"])
        self.assertIn("500", found[0])
        by_hand = [e for e in EFFECTS if e.where == BY_HAND]
        self.assertEqual(check.wrong({}, by_hand), [])
        self.assertEqual(len(check.by_hand(by_hand)), len(by_hand))


def _line(ms, change, ability_id, caster, target):
    state = "1/1,1/1,1/1,1/500,0/1000,0,0.1,0.1,0"
    unit = "*" if target == caster else f"{target},{state}"
    return f"{ms},EFFECT_CHANGED,{change},1,77,{ability_id},{caster},{state},{unit}\n"


class TestMeasuringTheTimes(unittest.TestCase):
    """scripts/generate_effect_times.py on made-up lines."""

    HEAD = ['0,BEGIN_LOG,1700000000000,15,"NA Megaserver","en","eso.live.12.1"\n',
            "1,UNIT_ADDED,1,PLAYER,T,1,0,F,1,1,\"\",\"\",1,50,160,0,PLAYER_ALLY,T\n",
            "1,UNIT_ADDED,2,PLAYER,T,1,0,F,1,1,\"\",\"\",2,50,160,0,PLAYER_ALLY,T\n",
            "1,UNIT_ADDED,70,MONSTER,F,0,1000,T,0,0,\"A Boss\",\"\",0,50,160,0,HOSTILE,F\n"]

    @classmethod
    def setUpClass(cls):
        cls.times = _script("generate_effect_times")

    def _runs(self, *lines):
        return self.times.read_log(self.HEAD + [_line(*line) for line in lines])[0]

    def test_from_the_last_application_to_the_copys_own_end(self):
        self.assertEqual(self._runs((1000, "GAINED", "62485", "1", "70"), (5000, "UPDATED", "62485", "1", "70"),
                                    (20100, "FADED", "62485", "1", "70")), {"62485": [15100]})

    def test_a_copy_that_was_replaced_is_left_out(self):
        replaced = [(1000, "GAINED", "62485", "1", "70"), (4000, "GAINED", "62775", "2", "70"),
                    (4000, "FADED", "62485", "1", "70"), (34000, "FADED", "62775", "2", "70")]
        self.assertEqual(self._runs(*replaced), {"62775": [30000]})
        replaced[1], replaced[2] = replaced[2], replaced[1]
        self.assertEqual(self._runs(*replaced), {"62775": [30000]})

    def test_a_tick_is_not_an_end(self):
        ticks = [line for tick in range(3) for line in (
            (1000 + 1000 * tick, "GAINED", "40254", "1", "70"), (2000 + 1000 * tick, "FADED", "40254", "1", "70"))]
        ticks[-1] = (7200, "FADED", "40254", "1", "70")
        self.assertEqual(self._runs(*ticks), {"40254": [4200]})

    def test_an_end_at_the_units_death_is_left_out(self):
        state = "1/1,1/1,1/1,1/500,0/1000,0,0.1,0.1,0"
        death = f"4000,COMBAT_EVENT,KILLING_BLOW,FIRE,1,0,0,9,1,1,{state},70,{state}\n"
        lines = self.HEAD + [_line(1000, "GAINED", "62485", "1", "70"), death, _line(4100, "FADED", "62485", "1", "70")]
        self.assertEqual(self.times.read_log(lines)[0], {})

    def test_an_id_with_an_effects_name_that_the_table_lacks_is_listed(self):
        info = '2,ABILITY_INFO,999999,"Major Courage","/esoui/art/icons/x.dds",F,T\n'
        lines = [*self.HEAD, info, _line(1000, "GAINED", "999999", "1", "2"), _line(1000, "GAINED", "999999", "1", "70")]
        self.assertEqual(dict(self.times.read_log(lines)[1]), {("999999", "Major Courage"): 1})

    def test_the_time_is_a_late_one_or_the_commonest(self):
        self.assertIsNone(self.times.running_time([1000] * 4))
        self.assertEqual(self.times.running_time([3000] * 2 + [8000, 9000] + [15100] * 6), 15.1)
        # Four in ten longer by a set (Jorvuld's Guidance) are a time of its own
        self.assertEqual(self.times.running_time([10000] * 12 + [14000] * 8), 14.0)
        # Copies whose end the log lost stretch it to no time at all (Glacial Colossus)
        self.assertEqual(self.times.running_time([17000] * 12 + [30000 + 5000 * n for n in range(8)]), 17.0)

    def test_a_buff_that_stands_while_something_is_worn_has_no_time(self):
        """Inspired Scholarship's Major Brutality stands as long as the skill
        is on a bar: a replaced copy of it must not run on for minutes."""
        self.assertIsNone(self.times.running_time([60000 * n for n in range(1, 21)]))
        self.assertLessEqual(max(credit_table._bundled_times().values()), 65)


class TestRunningTimes(unittest.TestCase):

    def test_the_bundle_is_checked_for_them_and_about_dates_them(self):
        """Without the table every replaced copy would end at once, and
        nothing else would say so."""
        self.assertIn("data/buffs/running_times.json", [path for path, _probe in self_check.TABLES])
        self.assertIn(credit_table, self_check.MODULES)
        self.assertIn("data/buffs/running_times.json",
                      [file for _name, file in _script("stamp_data_version").TABLES])

    def test_every_debuff_with_a_source_of_its_own_has_a_time(self):
        """Without one a copy that somebody else's replaced ends there."""
        debuffs = {i for effect in EFFECTS if effect.scope == "enemies" for i in effect.ids} & set(SOURCES)
        self.assertEqual({i for i in debuffs if not credit_table.running_ms(i)}, set())
        self.assertEqual((credit_table.running_ms("163062"), credit_table.running_ms("108825")), (18000, 10000))

    def test_what_can_be_replaced_has_a_time(self):
        """Rule 4: a replaced copy keeps its credit for as long as it would
        have run. The debuffs of which the log keeps the newest copy alone."""
        for ability_id, seconds in (("62485", 15), ("62775", 30), ("40254", 4), ("61743", 16), ("66902", 5),
                                    ("122389", 17), ("263825", 2)):
            with self.subTest(ability_id):
                self.assertAlmostEqual(credit_table.running_ms(ability_id) / 1000, seconds, delta=0.5)
        self.assertEqual(credit_table.running_ms("nothing"), 0)

    def test_every_time_is_of_an_id_that_is_followed(self):
        self.assertLessEqual(set(credit_table._bundled_times()), set(credit_table.followed()))


if __name__ == "__main__":
    unittest.main()
