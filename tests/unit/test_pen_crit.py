#!/usr/bin/env python3
"""Penetration and critical damage (issue #37): a player's own sources from
their PLAYER_INFO line, the fight's debuffs and buffs weighed by damage the
way Combat Metrics weighs them, the caps, the assumed Champion Point rows,
the build window's sections, and the set table's generator."""

import importlib.util
import json
import os
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from build_session import HIT, SESSION, fights

import pen_crit
from eso_sets import ESOSubclassAnalyzer

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

# Item ids the stub tables know
KINDS = {"201": "axe", "202": "mace", "203": "maul", "204": "battle_axe",
         "205": "inferno_staff", "206": "dagger", "207": "sword"}
WEIGHTS = {"101": "light", "102": "medium", "103": "heavy"}
SETS = {
    "286": {"name": "Spriggan's Thorns", "bonuses": [{"pieces": 5, "pen": 3460}]},
    "694": {"name": "Velothi Ur-Mage's Amulet",
            "bonuses": [{"pieces": 1, "pen": 1650}, {"pieces": 1, "gives": ["Minor Force"]}]},
    "640": {"name": "Order's Wrath", "bonuses": [{"pieces": 5, "crit": 8}]},
    "586": {"name": "Sul-Xan's Torment",
            "bonuses": [{"pieces": 5, "crit_up_to": 12, "when": "Touching the soul"}]},
    "232": {"name": "Roar of Alkosh", "bonuses": [{"pieces": 5, "provides": ["Roar of Alkosh"]}]},
}
ARMOR = ("HEAD", "SHOULDERS", "CHEST", "HAND", "WAIST", "LEGS", "FEET")


def _item(slot, item_id, trait="ARMOR_DIVINES", set_id="0", enchant="MAGICKA"):
    return [slot, str(item_id), "T", "16", trait, "LEGENDARY", str(set_id), enchant, "T", "16", "LEGENDARY"]


def _armor(weight_id="102", set_id="0", pieces=7, trait="ARMOR_DIVINES"):
    return {slot: _item(slot, weight_id, trait, set_id) for slot in ARMOR[:pieces]}


def _rows(gear, effects, front=(), back=(), sets=None, **kw):
    return pen_crit.player_rows(gear, effects, front, back, set_table=SETS if sets is None else sets,
                                weight_of=lambda i: WEIGHTS.get(i, ""), kind_of=lambda i: KINDS.get(i, ""), **kw)


def _by_name(result, name):
    return next(r for r in result["rows"] if r["name"] == name)


class TestPlayerRows(unittest.TestCase):

    def test_light_armor_concentration_counts_the_pieces(self):
        gear = _armor("101", pieces=5)
        gear.update({slot: _item(slot, "102") for slot in ARMOR[5:]})
        result = _rows(gear, {"45562"})
        row = _by_name(result, "Concentration")
        self.assertEqual(row["pen"], [4695, 4695])
        self.assertIn("5 light pieces", row["note"])
        self.assertEqual(result["static_pen"], [4695, 4695])
        self.assertEqual(result["weights"], {"light": 5, "medium": 2, "heavy": 0})

    def test_medium_armor_and_khajiit_passives_add_crit(self):
        result = _rows(_armor("102", pieces=6), {"45564", "45301"})
        self.assertEqual(_by_name(result, "Dexterity")["crit"], [12.0, 12.0])
        self.assertEqual(_by_name(result, "Feline Ambush")["crit"], [12, 12])
        self.assertEqual(result["static_crit"], [24.0, 24.0])

    def test_a_lower_rank_id_carries_its_own_value_and_the_higher_wins(self):
        gear = _armor("101", pieces=5)
        self.assertEqual(_by_name(_rows(gear, {"29667"}), "Concentration")["pen"], [2345, 2345])
        self.assertEqual(_by_name(_rows(gear, {"29667", "45562"}), "Concentration")["pen"], [4695, 4695])

    def test_weapon_passives_count_axes_and_maces_per_bar(self):
        gear = {"MAIN_HAND": _item("MAIN_HAND", "201", "WEAPON_INFUSED"),
                "OFF_HAND": _item("OFF_HAND", "202", "WEAPON_INFUSED"),
                "BACKUP_MAIN": _item("BACKUP_MAIN", "203", "WEAPON_INFUSED")}
        result = _rows(gear, {"45482", "45430"})
        twin = _by_name(result, "Twin Blade and Blunt")
        self.assertEqual(twin["crit"], [6, 0])
        self.assertEqual(twin["pen"], [1487, 0])
        heavy = _by_name(result, "Heavy Weapons")
        self.assertEqual(heavy["pen"], [0, 2974])
        self.assertIsNone(heavy["crit"])  # a maul, not a battle axe
        self.assertEqual(result["static_pen"], [1487, 2974])

    def test_mundus_scales_with_divines_as_the_spreadsheet_rounds(self):
        gear = _armor("102", pieces=7)
        # 2744 + floor(0.09085 * 2744 * 7) = 2744 + 1745
        self.assertEqual(_by_name(_rows(gear, {"13981"}), "The Lover")["pen"], [4489, 4489])
        self.assertEqual(_by_name(_rows(gear, {"13984"}), "The Shadow")["crit"], [17, 17])
        bare = _armor("102", pieces=7, trait="ARMOR_INFUSED")
        self.assertEqual(_by_name(_rows(bare, {"13981"}), "The Lover")["pen"], [2744, 2744])

    def test_slotted_abilities_count_per_bar(self):
        animal = ESOSubclassAnalyzer.SKILL_LINE_ABILITIES["Animal Companions"]
        herald = ESOSubclassAnalyzer.SKILL_LINE_ABILITIES["Herald of the Tome"]
        result = _rows({}, {"86069", "184887"}, front=animal[:3] + herald[:2], back=animal[:1])
        self.assertEqual(_by_name(result, "Advanced Species")["crit"], [15, 5])
        self.assertEqual(_by_name(result, "Splintered Secrets")["pen"], [2480, 0])

    def test_conditional_and_measured_rows_are_listed_but_not_totaled(self):
        result = _rows({}, {"116194", "184847", "45060"})
        self.assertEqual(_by_name(result, "Dismember")["when"], "while a Grave Lord ability is active")
        self.assertEqual(_by_name(result, "Fated Fortune")["measured"], "194875")
        self.assertEqual(result["static_pen"], [0, 0])
        self.assertEqual(result["static_crit"], [10.0, 10.0])

    def test_above_and_beyond_raises_the_cap(self):
        result = _rows({}, {"263605"})
        self.assertEqual(_by_name(result, "Above and Beyond")["crit"], [25, 25])
        self.assertEqual(result["crit_cap"], 155)
        self.assertEqual(_rows({}, set())["crit_cap"], 125)

    def test_sets_apply_at_their_piece_counts_per_bar(self):
        gear = _armor("102", "286", pieces=5)
        gear.update({slot: _item(slot, "102", "ARMOR_DIVINES", "640") for slot in ARMOR[5:]})
        gear["RING1"] = _item("RING1", "300", "JEWELRY_BLOODTHIRSTY", "640")
        gear["RING2"] = _item("RING2", "301", "JEWELRY_BLOODTHIRSTY", "586")
        gear["NECK"] = _item("NECK", "302", "JEWELRY_BLOODTHIRSTY", "694")
        gear["MAIN_HAND"] = _item("MAIN_HAND", "206", "WEAPON_PRECISE", "586")
        gear["OFF_HAND"] = _item("OFF_HAND", "206", "WEAPON_PRECISE", "586")
        gear["BACKUP_MAIN"] = _item("BACKUP_MAIN", "205", "WEAPON_INFUSED", "640")  # two-handed: 2 pieces
        result = _rows(gear, set())
        self.assertEqual(_by_name(result, "Spriggan's Thorns 5 pieces")["pen"], [3460, 3460])
        self.assertEqual(_by_name(result, "Order's Wrath 5 pieces")["crit"], [0, 8])
        self.assertEqual(_by_name(result, "Velothi Ur-Mage's Amulet 1 piece")["pen"], [1650, 1650])
        self.assertEqual(result["gives"], {"Minor Force": "Velothi Ur-Mage's Amulet"})
        gives = [r for r in result["rows"] if r["note"].startswith("gives")]
        self.assertEqual(len(gives), 1)
        self.assertEqual(gives[0]["crit"], [0, 0])  # a reason row, nothing to add
        self.assertEqual(result["static_pen"], [5110, 5110])
        self.assertEqual(result["static_crit"], [0.0, 8.0])
        # Sul-Xan's three pieces: no row at all; make it five and it is conditional
        self.assertFalse([r for r in result["rows"] if r["name"].startswith("Sul-Xan")])
        gear["RING1"] = _item("RING1", "300", "JEWELRY_BLOODTHIRSTY", "586")
        gear["LEGS"] = _item("LEGS", "102", "ARMOR_DIVINES", "586")
        gear["BACKUP_MAIN"] = _item("BACKUP_MAIN", "205", "WEAPON_INFUSED", "586")
        result = _rows(gear, set())
        sul = _by_name(result, "Sul-Xan's Torment 5 pieces")
        self.assertEqual(sul["crit"], [12, 12])
        self.assertEqual(sul["when"], "Touching the soul")
        self.assertEqual(result["static_crit"], [0.0, 0.0])

    def test_sharpened_weapons_per_bar(self):
        gear = {"MAIN_HAND": _item("MAIN_HAND", "205", "WEAPON_SHARPENED"),
                "BACKUP_MAIN": _item("BACKUP_MAIN", "206", "WEAPON_SHARPENED"),
                "BACKUP_OFF": _item("BACKUP_OFF", "206", "WEAPON_PRECISE")}
        result = _rows(gear, set())
        pens = sorted(r["pen"] for r in result["rows"] if r["name"] == "Sharpened")
        self.assertEqual(pens, [[0, 819], [1638, 0]])

    def test_a_player_without_a_build_gets_empty_figures(self):
        result = _rows({}, set())
        self.assertEqual(result["rows"], [])
        self.assertEqual(result["static_pen"], [0, 0])


class TestPerfectedAndNormalTogether(unittest.TestCase):
    """Issue #215: the lines a set's two versions share are read once, at
    the two counts added; a perfected set's own line keeps its count."""

    # Ansuul's Torment: 702 normal, 707 perfected. Piercing Spray: 366
    # normal, 360 perfected, whose two-piece penetration is the perfected
    # set's own line
    TABLE = {
        "702": {"name": "Ansuul's Torment", "bonuses": [{"pieces": 4, "pen": 1487}]},
        "707": {"name": "Perfected Ansuul's Torment", "bonuses": [{"pieces": 4, "pen": 1487}]},
        "360": {"name": "Perfected Piercing Spray", "bonuses": [{"pieces": 2, "pen": 1190}]},
    }

    def _set_rows(self, gear):
        return [(r["name"], r["pen"]) for r in _rows(gear, [], sets=self.TABLE)["rows"]
                if r["kind"] == "set"]

    def test_two_perfected_and_two_normal_pieces_give_the_four_piece_line_once(self):
        gear = _armor(pieces=2, set_id="707")
        gear.update({slot: _item(slot, "102", set_id="702") for slot in ARMOR[2:4]})
        self.assertEqual(self._set_rows(gear), [("Ansuul's Torment 4 pieces", [1487, 1487])])

    def test_one_version_reads_as_before(self):
        self.assertEqual(self._set_rows(_armor(pieces=4, set_id="707")),
                         [("Perfected Ansuul's Torment 4 pieces", [1487, 1487])])
        self.assertEqual(self._set_rows(_armor(pieces=3, set_id="707")), [])

    def test_the_pair_is_added_bar_by_bar(self):
        gear = _armor(pieces=2, set_id="702")
        gear["MAIN_HAND"] = _item("MAIN_HAND", "206", "WEAPON_PRECISE", "707", "FIERY_WEAPON")
        gear["OFF_HAND"] = _item("OFF_HAND", "206", "WEAPON_PRECISE", "707", "POISONED_WEAPON")
        gear["BACKUP_MAIN"] = _item("BACKUP_MAIN", "205", "WEAPON_PRECISE", "0", "FIERY_WEAPON")
        self.assertEqual(self._set_rows(gear), [("Ansuul's Torment 4 pieces", [1487, 0])])

    def test_a_perfected_line_needs_its_count_in_perfected_pieces(self):
        mixed = {"MAIN_HAND": _item("MAIN_HAND", "206", "WEAPON_PRECISE", "360", "FIERY_WEAPON"),
                 "OFF_HAND": _item("OFF_HAND", "206", "WEAPON_PRECISE", "366", "POISONED_WEAPON")}
        self.assertEqual(self._set_rows(mixed), [])
        mixed["OFF_HAND"][6] = "360"
        self.assertEqual(self._set_rows(mixed), [("Perfected Piercing Spray 2 pieces", [1190, 1190])])

    def test_a_debuff_set_in_both_versions_is_the_source(self):
        table = {"232": SETS["232"],
                 "9232": {"name": "Perfected Roar of Alkosh", "bonuses": SETS["232"]["bonuses"]}}
        gear = _armor(pieces=3, set_id="232")
        gear.update({slot: _item(slot, "102", set_id="9232") for slot in ARMOR[3:5]})
        worn = pen_crit.table_sets_worn(gear, table, pairs={"9232": "232"})
        self.assertEqual([(set_id, pieces) for set_id, _entry, pieces in worn], [("232", [5, None])])

    def test_the_bundled_table_lists_a_pair_alike_or_the_perfected_line_alone(self):
        """What table_sets_worn relies on: a perfected set listed with its
        normal version has the same lines, and one listed alone has only
        lines the bundled set text marks as the perfected set's own."""
        from player_build import perfected_pairs
        sets = REPO_ROOT / "data" / "sets"
        table = json.loads((sets / "offense.json").read_text(encoding="utf-8"))["sets"]
        text = json.loads((sets / "bonuses_en.json").read_text(encoding="utf-8"))["sets"]
        alike = alone = 0
        for perfected, normal in perfected_pairs().items():
            if perfected not in table:
                self.assertNotIn(normal, table, normal)
                continue
            if normal in table:
                alike += 1
                self.assertEqual(table[perfected]["bonuses"], table[normal]["bonuses"], perfected)
                continue
            alone += 1
            own = {b["pieces"] for b in text[perfected]["bonuses"] if b.get("perfected")}
            self.assertTrue(own, perfected)
            for bonus in table[perfected]["bonuses"]:
                self.assertIn(bonus["pieces"], own, perfected)
        self.assertGreaterEqual(alike, 8)
        self.assertGreaterEqual(alone, 7)


class TestOneBar(unittest.TestCase):
    """player_rows for a player Oakensoul Ring keeps on one bar (issue
    #585): what the other bar holds is no part of theirs."""

    ANIMAL = ESOSubclassAnalyzer.SKILL_LINE_ABILITIES["Animal Companions"]
    HERALD = ESOSubclassAnalyzer.SKILL_LINE_ABILITIES["Herald of the Tome"]
    EFFECTS = {"45482", "45430", "86069", "184887", "13981"}

    def _build(self):
        """Every kind of value that depends on the bar, none the same on
        both: five of Spriggan's and one Velothi with the front bar's axe and
        mace, five of Order's Wrath with the back bar's battle axe."""
        gear = {slot: _item(slot, "102", set_id="286") for slot in ARMOR[:4]}
        gear.update({slot: _item(slot, "102", set_id="640") for slot in ARMOR[4:]})
        gear["MAIN_HAND"] = _item("MAIN_HAND", "201", "WEAPON_SHARPENED", "286")
        gear["OFF_HAND"] = _item("OFF_HAND", "202", "WEAPON_PRECISE", "694")
        gear["BACKUP_MAIN"] = _item("BACKUP_MAIN", "204", "WEAPON_SHARPENED", "640")
        return gear, self.EFFECTS, self.ANIMAL[:3] + self.HERALD[:1], self.ANIMAL[:1] + self.HERALD[:2]

    def test_the_figures_are_the_bars_own_in_both_places(self):
        both = _rows(*self._build())
        self.assertNotEqual(*both["static_pen"])
        self.assertNotEqual(*both["static_crit"])
        for n, bar in enumerate(("front", "back")):
            with self.subTest(bar=bar):
                one = _rows(*self._build(), only_bar=bar)
                self.assertEqual(one["static_pen"], [both["static_pen"][n]] * 2)
                self.assertEqual(one["static_crit"], [both["static_crit"][n]] * 2)

    def test_the_rows_are_the_bars_own_and_say_so(self):
        def rows(bar):
            return [(r["name"], r["source"], r["note"], r["pen"], r["crit"])
                    for r in _rows(*self._build(), only_bar=bar)["rows"] if r["name"] != "The Lover"]
        self.assertCountEqual(rows("front"), [
            ("Twin Blade and Blunt", "Dual Wield passive", "1 axe, 1 mace on the front bar", [1487, 1487], [6, 6]),
            ("Advanced Species", "Animal Companions passive", "3 Animal Companions abilities on the front bar",
             None, [15, 15]),
            ("Splintered Secrets", "Herald of the Tome passive", "1 Herald of the Tome ability on the front bar",
             [1240, 1240], None),
            ("Spriggan's Thorns 5 pieces", "Set bonus", "", [3460, 3460], None),
            ("Velothi Ur-Mage's Amulet 1 piece", "Set bonus", "", [1650, 1650], None),
            ("Velothi Ur-Mage's Amulet 1 piece", "Set bonus", "gives Minor Force at all times (counted below)",
             None, [0, 0]),
            ("Sharpened", "Weapon trait, Axe (front bar)", "gold trait value", [819, 819], None)])
        self.assertCountEqual(rows("back"), [
            ("Heavy Weapons", "Two Handed passive", "1 battle axe on the back bar", None, [12, 12]),
            ("Advanced Species", "Animal Companions passive", "1 Animal Companions ability on the back bar",
             None, [5, 5]),
            ("Splintered Secrets", "Herald of the Tome passive", "2 Herald of the Tome abilities on the back bar",
             [2480, 2480], None),
            ("Order's Wrath 5 pieces", "Set bonus", "", None, [8, 8]),
            ("Sharpened", "Weapon trait, Battle Axe (back bar)", "gold trait value", [1638, 1638], None)])

    def test_two_of_a_weapon_are_counted_in_the_plural(self):
        gear = {"MAIN_HAND": _item("MAIN_HAND", "201"), "OFF_HAND": _item("OFF_HAND", "201"),
                "BACKUP_MAIN": _item("BACKUP_MAIN", "202"), "BACKUP_OFF": _item("BACKUP_OFF", "202")}
        notes = [_by_name(_rows(gear, {"45482"}, only_bar=bar), "Twin Blade and Blunt")["note"]
                 for bar in ("front", "back")]
        self.assertEqual(notes, ["2 axes on the front bar", "2 maces on the back bar"])
        maul = {"BACKUP_MAIN": _item("BACKUP_MAIN", "203")}
        self.assertEqual([_by_name(_rows(maul, {"45430"}, **kw), "Heavy Weapons")["note"]
                          for kw in ({"only_bar": "back"}, {})], ["1 maul on the back bar", "0/1 maul on the bars"])

    def test_the_bar_is_kept_with_the_rows(self):
        self.assertEqual([_rows(*self._build(), only_bar=bar).get("only_bar") for bar in ("front", "back")],
                         ["front", "back"])
        self.assertNotIn("only_bar", _rows(*self._build()))

    def test_a_buff_a_set_gives_on_the_other_bar_alone_is_not_theirs(self):
        gives = [_rows(*self._build(), only_bar=bar)["gives"] for bar in ("front", "back")]
        self.assertEqual(gives, [{"Minor Force": "Velothi Ur-Mage's Amulet"}, {}])

    def test_a_bar_with_no_weapon_logged_has_none_of_the_others(self):
        """Without a back bar weapon the front bar's pieces stand for both
        bars; a player kept on the back one does not wear them."""
        gear, *rest = self._build()
        del gear["BACKUP_MAIN"]
        rows = _rows(gear, *rest, only_bar="back")["rows"]
        self.assertEqual([r["name"] for r in rows if r["source"] == "Set bonus"], [])


class TestCasters(unittest.TestCase):

    def test_crusher_glyph_values(self):
        gear = {"BACKUP_MAIN": _item("BACKUP_MAIN", "205", "WEAPON_INFUSED", "0", "REDUCE_ARMOR")}
        glyph = pen_crit.crusher_weapons(gear, kind_of=lambda i: KINDS.get(i, ""))[0]
        self.assertEqual(glyph["value"], 2108)
        self.assertEqual(glyph["label"], "Infused Inferno Staff (back bar)")
        gear["BACKUP_MAIN"][4] = "WEAPON_CHARGED"
        self.assertEqual(pen_crit.crusher_weapons(gear, kind_of=lambda i: KINDS.get(i, ""))[0]["value"], 1622)
        gear["BACKUP_MAIN"][4] = "WEAPON_INFUSED"
        gear.update(_armor("103", pen_crit.TORUGS_PACT_SET_ID, pieces=5))
        glyph = pen_crit.crusher_weapons(gear, kind_of=lambda i: KINDS.get(i, ""))[0]
        self.assertEqual(glyph["value"], 3056)
        self.assertIn("Torug's Pact", glyph["label"])

    def test_caster_source_names_the_glyph_or_the_set(self):
        crusher = {"MAIN_HAND": _item("MAIN_HAND", "205", "WEAPON_INFUSED", "0", "REDUCE_ARMOR")}
        self.assertEqual(pen_crit.caster_source(crusher, "Crusher", SETS, lambda i: KINDS.get(i, "")),
                         ("Infused Inferno Staff (front bar)", 2108))
        alkosh = _armor("103", "232", pieces=5)
        self.assertEqual(pen_crit.caster_source(alkosh, "Roar of Alkosh", SETS), ("Roar of Alkosh", None))
        self.assertEqual(pen_crit.caster_source(alkosh, "Major Breach", SETS), ("", None))
        self.assertEqual(pen_crit.caster_source({}, "Crusher", SETS), ("", None))


class TestCapsAndAssumptions(unittest.TestCase):

    def test_pen_cap_by_zone_and_setting(self):
        self.assertEqual(pen_crit.pen_cap(True), 18200)
        self.assertEqual(pen_crit.pen_cap(False), 9100)
        self.assertEqual(pen_crit.pen_cap(False, 18200), 18200)
        self.assertEqual(pen_crit.pen_cap(True, "9100"), 9100)
        self.assertEqual(pen_crit.pen_cap(True, "auto"), 18200)

    def test_assumed_rows_follow_the_options_and_the_group_size(self):
        options = {"piercing": True, "fighting_finesse": True, "backstabber": True}
        for size in ("solo", "small", None):
            names = [r["name"] for r in pen_crit.assumed_rows(options, True, size)]
            self.assertEqual(names, ["Piercing", "Fighting Finesse", "Backstabber"], size)
        self.assertTrue(all(r["kind"] == "assumed" for r in pen_crit.assumed_rows(options, True)))
        # Not in a trial's group, whether the zone is instanced or not
        for instanced in (True, False):
            names = [r["name"] for r in pen_crit.assumed_rows(options, instanced, "large")]
            self.assertEqual(names, ["Piercing", "Backstabber"])
        self.assertEqual(pen_crit.assumed_rows({}, True, "solo"), [])
        self.assertEqual(pen_crit.assumed_rows(None, True), [])

    def test_player_totals_take_the_fights_own_cap_when_auto(self):
        hist = {"pen_hist": [[0, 0.0, 100]]}
        self.assertEqual(pen_crit.player_totals(hist, {"instanced": True, "cap": 27300}, {})["cap"], 27300)
        # An entry from before the fights carried a cap of their own: the zone's
        self.assertEqual(pen_crit.player_totals(hist, {"instanced": True}, {})["cap"], 18200)
        self.assertEqual(pen_crit.player_totals(hist, {"instanced": True, "cap": 27300}, {"cap": 9100})["cap"],
                         9100)

    def test_player_totals_take_the_fights_group_size(self):
        options = {"fighting_finesse": True}
        small = pen_crit.player_totals(CAP_PLAYER, dict(CAP_FIGHT, group_size="small"), options)
        large = pen_crit.player_totals(CAP_PLAYER, dict(CAP_FIGHT, group_size="large"), options)
        self.assertEqual([r["name"] for r in small["assumed"]], ["Fighting Finesse"])
        self.assertEqual(large["assumed"], [])
        self.assertEqual((small["static_crit"][0], large["static_crit"][0]), (18.0, 10.0))


class TestEffective(unittest.TestCase):

    def test_effective_penetration_caps_each_second(self):
        hist = [[5948, 0.0, 50], [0, 0.0, 50]]
        out = pen_crit.effective_pen(hist, 14000, 18200)
        self.assertAlmostEqual(out["effective"], 16100)
        self.assertAlmostEqual(out["average"], 16974)
        self.assertAlmostEqual(out["over_pct"], 50)
        self.assertEqual(out["damage"], 100)

    def test_force_of_nature_adds_per_status_effect(self):
        out = pen_crit.effective_pen([[0, 2.0, 100]], 0, 18200, per_status=660)
        self.assertAlmostEqual(out["effective"], 1320)
        self.assertAlmostEqual(out["status"], 2.0)
        self.assertEqual(pen_crit.effective_pen([], 1000, 18200)["effective"], None)

    def test_effective_crit(self):
        self.assertAlmostEqual(pen_crit.effective_crit([[30, 100]], 80, 125)["effective"], 110)
        over = pen_crit.effective_crit([[80, 100]], 50, 125)
        self.assertAlmostEqual(over["effective"], 125)
        self.assertAlmostEqual(over["over_pct"], 100)


def _player_state(unit_id):
    return f"{unit_id},20000/20000,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"


def _unit_state(unit_id):
    return f"{unit_id},105634/105634,0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"


def _effect(ts, change, ability, source, target=None):
    return f"{ts},EFFECT_CHANGED,{change},1,900,{ability},{source},{target if target is not None else '*'}"


LUCENT_ALL_FIGHT = [{"name": "Lucent Echoes", "crit": 11, "uptime_pct": 100}]


class TestFightFields(unittest.TestCase):
    """The group part through a tracker fed by hand."""

    def test_histograms_and_rows(self):
        tracker = pen_crit.new_tracker()
        start, end = 9990, 70000
        tracker.record("GAINED", "61743", "70", 1, 10000, "boss", source_id="2")
        tracker.record("FADED", "61743", "70", 1, 40000, "boss", source_id="2")
        tracker.record("GAINED", "18084", "70", 1, 10000, "boss", source_id="1")  # Burning
        tracker.record("GAINED", "61747", "1", 1, 9990, "group", source_id="3")  # Major Force on 1
        units = {"1": ("group", None, None), "2": ("group", None, None), "3": ("self", None, None),
                 "70": ("boss", 2500, None)}
        group_buckets = {"70": {10: 1000, 20: 1000, 50: 1000}}
        player_buckets = {"1": {"70": {10: 1000, 50: 500}}, "2": {"70": {20: 1000}}, "3": {}}
        names = {"1": "@one", "2": "@two", "3": "@three"}
        entry, players = pen_crit.fight_fields(
            tracker, start, end, units, group_buckets, player_buckets,
            lambda uid: names.get(uid, uid), lambda uid: {}, zone="instanced", set_table=SETS)
        self.assertEqual(entry["on"], "boss")
        self.assertEqual(entry["cap"], 18200)
        self.assertEqual(entry["pen_hist"], [[0, 1.0, 1000], [5948, 1.0, 2000]])
        self.assertEqual(entry["crit_hist"], [[0, 3000]])
        self.assertEqual(entry["damage"], 3000)
        breach = entry["debuffs"][0]
        self.assertEqual(breach["name"], "Major Breach")
        self.assertEqual(breach["pen"], 5948)
        # Up in two of the three seconds the boss was hit, half the fight (issue #422)
        self.assertEqual(breach["uptime_pct"], 67)
        self.assertEqual(breach["casters"], [{"name": "@two", "pct": 67, "via": "", "value": None}])
        one = players["1"]
        self.assertEqual(one["pen_hist"], [[0, 1.0, 500], [5948, 1.0, 1000]])
        self.assertEqual(one["crit_hist"], [[20, 1500]])
        self.assertEqual(one["buffs"], [{"name": "Major Force", "crit": 20, "uptime_pct": 100}])
        self.assertEqual(players["2"]["crit_hist"], [[0, 1000]])
        self.assertEqual(players["3"]["damage"], 0)

    def test_major_force_ends_with_the_buffs_own_id(self):
        """Issue #359: the FADED of Aggressive Horn's own id (40225) can be
        missing, and the buff is written under its shared id as well."""
        tracker = pen_crit.new_tracker()
        for ability_id in ("40225", "61747"):
            tracker.record("GAINED", ability_id, "1", 1, 10000, "group", source_id="3")
        tracker.record("FADED", "61747", "1", 1, 20000, "group", source_id="3")
        self.assertEqual([span[:2] for span in pen_crit.rule_spans(tracker, "Major Force", 0, 70000)],
                         [(10000, 20000)])

    def test_crusher_is_valued_by_the_casters_glyph(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "17906", "70", 1, 10000, "boss", source_id="2")
        units = {"2": ("group", None, None), "70": ("boss", None, None)}
        gear = {"2": {"BACKUP_MAIN": _item("BACKUP_MAIN", "205", "WEAPON_INFUSED", "0", "REDUCE_ARMOR")}}
        entry, _players = pen_crit.fight_fields(
            tracker, 9990, 20000, units, {"70": {15: 100}}, {}, lambda u: u,
            lambda u: gear.get(u, {}), zone="instanced", set_table=SETS,
            kind_of=lambda i: KINDS.get(i, ""))
        row = entry["debuffs"][0]
        self.assertEqual(row["pen"], 2108)
        self.assertEqual(row["casters"][0]["via"], "Infused Inferno Staff (back bar)")
        self.assertEqual(entry["pen_hist"], [[2108, 0.0, 100]])

    def test_a_weaker_crusher_glyph_is_the_rows_and_the_packs_value(self):
        """Each caster's own glyph, for one who only ever hit the pack too."""
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "17906", "40", 1, 10000, "enemy", source_id="1")
        tracker.record("GAINED", "17906", "70", 1, 15000, "boss", source_id="2")
        units = {"1": ("group", None, None), "2": ("group", None, None),
                 "40": ("enemy", None, None), "70": ("boss", None, None)}
        weapon = {"MAIN_HAND": _item("MAIN_HAND", "205", "WEAPON_PRECISE", "0", "REDUCE_ARMOR")}
        entry, _players = pen_crit.fight_fields(
            tracker, 9990, 20000, units, {"40": {11: 100}, "70": {16: 100}}, {}, lambda u: u,
            lambda u: weapon, zone="instanced", set_table=SETS, kind_of=lambda i: KINDS.get(i, ""))
        [row] = entry["debuffs"]
        self.assertEqual((row["pen"], [caster["name"] for caster in row["casters"]]), (1622, ["2"]))
        self.assertEqual(entry["pen_hist"], [[1622, 0.0, 100]])
        self.assertEqual({span[2] for span in entry["armour"]["pack"]["spans"]}, {1622})

    def test_a_buff_a_set_gives_at_all_times_counts_for_the_whole_fight(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61746", "1", 1, 15000, "group", source_id="1")  # a Barbed Trap's
        tracker.record("FADED", "61746", "1", 1, 16000, "group", source_id="1")
        units = {"1": ("group", None, None), "2": ("group", None, None), "70": ("boss", None, None)}
        buckets = {"1": {"70": {12: 100, 18: 100}}, "2": {"70": {12: 100}}}
        _entry, players = pen_crit.fight_fields(
            tracker, 9990, 20000, units, {"70": {12: 200, 18: 100}}, buckets, lambda u: u,
            lambda u: {}, zone="instanced", set_table=SETS,
            always_on={"1": {"Minor Force": "Velothi Ur-Mage's Amulet"}})
        one = players["1"]
        self.assertEqual(one["buffs"], [{"name": "Minor Force", "crit": 10, "uptime_pct": 100,
                                         "via": "Velothi Ur-Mage's Amulet at all times"}])
        self.assertEqual(one["crit_hist"], [[10, 200]])
        two = players["2"]
        self.assertEqual(two["buffs"], [])
        self.assertEqual(two["crit_hist"], [[0, 100]])

    def _lucent(self, casters, gear=None, **more):
        """Lucent Echoes on players 1 and 2, cast by *casters* ('' is a copy a
        PLAYER_INFO line seeded, which names none), each hitting the boss
        once for 100; *gear* is the players'."""
        tracker = pen_crit.new_tracker()
        for player_id, copies in casters.items():
            for caster in copies if isinstance(copies, tuple) else (copies,):
                if caster:
                    tracker.record("GAINED", "220015", player_id, 1, 10000, "group", source_id=caster)
                else:
                    tracker.seed(("220015",), player_id, 10000, "group")
        units = {"1": ("group", None, None), "2": ("group", None, None), "70": ("boss", None, None)}
        buckets = {"1": {"70": {12: 100}}, "2": {"70": {12: 100}}}
        return pen_crit.fight_fields(
            tracker, 10000, 20000, units, {"70": {12: 200}}, buckets, lambda u: u,
            lambda u: (gear or {}).get(u, {}), zone="instanced", set_table=SETS, **more)

    def _assert_has_no_lucent(self, player):
        self.assertEqual(player["buffs"], [])
        self.assertEqual(player["crit_hist"], [[0, 100]])
        self.assertNotIn("Lucent Echoes", [source["name"] for source in player["sources"]])

    def test_a_lucent_echoes_wearers_own_copy_gives_them_nothing(self):
        """Issue #695: the five pieces give the others critical damage. The
        log writes the buff on the wearer too, as their own copy, which says
        who wears the set where no gear does. Here the caster line names the
        wearer by an earlier unit id."""
        entry, players = self._lucent({"1": "9", "2": "9"}, record_of=lambda u: {"9": "1"}.get(u, u))
        self._assert_has_no_lucent(players["1"])
        self.assertEqual(players["2"]["buffs"], LUCENT_ALL_FIGHT)
        self.assertEqual(players["2"]["crit_hist"], [[11, 100]])
        # The Crit damage row: half the damage of the second had it
        self.assertEqual([span[2:] for span in entry["crit"]["spans"]], [[6, "Lucent Echoes 6 of 11"]])

    def test_a_players_own_lucent_echoes_shows_they_wear_it(self):
        """No gear here: their own copy says they wear the set, so a second
        wearer's gives them nothing either."""
        _entry, players = self._lucent({"1": ("2", "1"), "2": "1"})
        self._assert_has_no_lucent(players["1"])
        self.assertEqual(players["2"]["buffs"], LUCENT_ALL_FIGHT)

    def test_a_player_whose_gear_has_none_of_lucent_echoes_keeps_it(self):
        """The log now and then names such a player as the caster of their
        own copy, so where it gives their gear, the gear decides."""
        for copies in ("1", ("2", "1")):
            with self.subTest(copies=copies):
                _entry, players = self._lucent({"1": copies, "2": "2"}, {"1": _armor(pieces=5)})
                self.assertEqual(players["1"]["buffs"], LUCENT_ALL_FIGHT)

    def test_a_lucent_echoes_wearer_gets_none_from_anybody(self):
        """By their gear: a second wearer's copy, and one from before the log,
        which names no caster. The two versions of the set count together."""
        gear = {"1": {**_armor(set_id="768", pieces=3),
                      **{slot: _item(slot, "102", set_id="771") for slot in ARMOR[3:5]}}}
        for caster in ("2", ""):
            with self.subTest(caster=caster):
                _entry, players = self._lucent({"1": caster, "2": ""}, gear)
                self._assert_has_no_lucent(players["1"])
                # Nobody is known to wear it of player 2's, so it stays
                self.assertEqual(players["2"]["buffs"], LUCENT_ALL_FIGHT)

    def test_four_pieces_of_lucent_echoes_are_not_the_set(self):
        _entry, players = self._lucent({"1": "2"}, {"1": _armor(set_id="768", pieces=4)})
        self.assertEqual(players["1"]["buffs"], LUCENT_ALL_FIGHT)

    def _exploitation(self, ability_id="62320", game_version="eso.live.12.1"):
        """Player 1 with the buff from 10 s to 20 s of a 20 s fight, hitting
        a boss under Major Breach inside it and after it; player 2 without."""
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61743", "70", 1, 10000, "boss", source_id="2")
        tracker.record("GAINED", ability_id, "1", 1, 10000, "group", source_id="3")
        tracker.record("FADED", ability_id, "1", 1, 20000, "group", source_id="3")
        units = {"1": ("group", None, None), "2": ("group", None, None), "70": ("boss", None, None)}
        return pen_crit.fight_fields(
            tracker, 10000, 30000, units, {"70": {15: 200, 25: 100}},
            {"1": {"70": {15: 100, 25: 100}}, "2": {"70": {15: 100}}}, lambda u: u,
            lambda u: {}, zone="instanced", set_table=SETS, game_version=game_version)

    def test_a_penetration_buff_counts_for_its_holder_while_it_is_up(self):
        for ability_id in ("62319", "62320"):  # the passive's two ranks, one value
            with self.subTest(ability_id):
                _entry, players = self._exploitation(ability_id)
                self.assertEqual(players["1"]["pen_hist"], [[5948, 0.0, 100], [5948 + 2974, 0.0, 100]])
                self.assertEqual(players["1"]["buffs"],
                                 [{"name": "Exploitation", "pen": 2974, "uptime_pct": 50}])
                self.assertEqual(players["1"]["crit_hist"], [[0, 200]])
                self.assertEqual(players["2"]["pen_hist"], [[5948, 0.0, 100]])
                self.assertEqual(players["2"]["buffs"], [])

    def test_two_casters_exploitation_counts_once(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "62320", "1", 1, 10000, "group", source_id="3")
        tracker.record("GAINED", "62320", "1", 1, 12000, "group", source_id="4")
        tracker.record("GAINED", "62319", "1", 1, 12000, "group", source_id="5")
        units = {"1": ("group", None, None), "70": ("boss", None, None)}
        _entry, players = pen_crit.fight_fields(
            tracker, 10000, 30000, units, {}, {"1": {"70": {15: 100}}}, lambda u: u, lambda u: {},
            zone="instanced", set_table=SETS, game_version="eso.live.12.1")
        self.assertEqual(players["1"]["pen_hist"], [[2974, 0.0, 100]])
        self.assertEqual(players["1"]["buffs"], [{"name": "Exploitation", "pen": 2974, "uptime_pct": 100}])

    def test_a_penetration_buff_is_not_the_targets_armour(self):
        # It stands on an attacker, and the Armour row and the group's own
        # figures are the target's armour, the same for everyone who hits it
        entry, _players = self._exploitation()
        self.assertEqual(entry["pen_hist"], [[5948, 0.0, 300]])
        self.assertEqual(entry["debuffs"][0]["name"], "Major Breach")
        self.assertEqual(len(entry["debuffs"]), 1)
        self.assertEqual([span[2:] for span in entry["armour"]["spans"]], [[5948, "Major Breach"]])
        self.assertEqual(entry["armour"]["weighted_pen"], 5948)

    def test_exploitations_buff_ids_were_minor_prophecy_before_12_1(self):
        for version, counted in (("eso.live.11.2", False), ("eso.live.12.0", False),
                                 ("eso.live.12.1", True), ("eso.pts.12.2.3", True),
                                 ("", True)):  # no version: read as today's game
            with self.subTest(version):
                _entry, players = self._exploitation(game_version=version)
                self.assertEqual([b["name"] for b in players["1"]["buffs"]],
                                 ["Exploitation"] if counted else [])
                self.assertEqual(players["1"]["pen_hist"][-1][0], 5948 + (2974 if counted else 0))

    def test_exploitations_passive_is_not_its_buff(self):
        # The passive has the buff's name and stands on the Sorcerer alone,
        # whether or not a Dark Magic skill was cast
        for ability_id in ("31389", "45181"):
            with self.subTest(ability_id):
                _entry, players = self._exploitation(ability_id)
                self.assertEqual(players["1"]["buffs"], [])
                self.assertEqual(players["1"]["pen_hist"], [[5948, 0.0, 200]])

    def test_a_targets_permanent_debuffs_count_in_full(self):
        tracker = pen_crit.new_tracker()
        # The log shows one player's Major Breach on the dummy for a while:
        # it adds nothing to a debuff the dummy keeps for good
        tracker.record("GAINED", "61743", "70", 1, 10000, "boss", source_id="1")
        tracker.record("FADED", "61743", "70", 1, 12000, "boss", source_id="1")
        units = {"1": ("self", None, None), "70": ("boss", None, None)}
        entry, _players = pen_crit.fight_fields(
            tracker, 9990, 20000, units, {"70": {11: 100, 15: 100}}, {}, lambda u: "the dummy",
            lambda u: {}, zone="overland", dummy=True, set_table=SETS,
            permanent_debuffs={"70": list(pen_crit.TRIAL_DUMMY_DEBUFFS)})
        rows = {d["name"]: d for d in entry["debuffs"]}
        self.assertEqual(sorted(rows), sorted(pen_crit.TRIAL_DUMMY_DEBUFFS))
        self.assertEqual(rows["Major Breach"]["uptime_pct"], 100)
        self.assertEqual(rows["Major Breach"]["casters"],
                         [{"name": "the dummy", "pct": 100, "via": "the dummy's own", "value": 5948}])
        self.assertEqual(rows["Crusher"]["pen"], 2108)
        self.assertEqual(rows["Elemental Catalyst"]["crit"], 15)
        self.assertEqual(entry["pen_hist"], [[17030, 0.0, 200]])  # 5948 + 2974 + 2108 + 6000
        self.assertEqual(entry["crit_hist"], [[25, 200]])  # Minor Brittle 10 + Elemental Catalyst 15
        self.assertEqual(entry["cap"], 18200)

    def test_a_boss_debuffs_uptime_is_over_the_time_the_group_hit_the_boss(self):
        """Issue #422: as the timeline strip measures the same debuff; a
        buff on a player stays a share of the fight."""
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61743", "70", 1, 10000, "boss", source_id="1")
        tracker.record("FADED", "61743", "70", 1, 18000, "boss", source_id="1")
        tracker.record("GAINED", "61743", "70", 1, 40000, "boss", source_id="2")
        tracker.record("FADED", "61743", "70", 1, 44000, "boss", source_id="2")
        tracker.record("GAINED", "61747", "1", 1, 10000, "self", source_id="1")  # Major Force
        tracker.record("FADED", "61747", "1", 1, 30000, "self", source_id="1")
        units = {"1": ("self", None, None), "2": ("group", None, None),
                 "70": ("boss", None, None), "80": ("enemy", None, None)}
        # The boss is hit from 10 to 20 s, the add after that
        buckets = {"70": dict.fromkeys(range(10, 20), 100), "80": dict.fromkeys(range(20, 50), 100)}
        entry, players = pen_crit.fight_fields(
            tracker, 10000, 50000, units, buckets, {"1": buckets}, lambda u: u, lambda u: {},
            zone="instanced", set_table=SETS)
        [breach] = entry["debuffs"]
        self.assertEqual(breach["uptime_pct"], 80)  # 8 of 10 s; 12 of the fight's 40
        self.assertEqual([(c["name"], c["pct"]) for c in breach["casters"]], [("1", 80), ("2", 0)])
        self.assertEqual(players["1"]["buffs"][0]["uptime_pct"], 50)

    def test_the_casters_stand_in_the_order_of_their_figures(self):
        """The most of the time that counts first, not of the whole fight;
        two who gave none of it by the whole fight."""
        tracker = pen_crit.new_tracker()
        for caster, start, end in (("1", 20000, 58000), ("2", 10000, 19000), ("3", 30000, 35000), ("4", 30000, 45000)):
            tracker.record("GAINED", "61743", "70", 1, start, "boss", source_id=caster)
            tracker.record("FADED", "61743", "70", 1, end, "boss", source_id=caster)
        units = {"1": ("self", None, None), "70": ("boss", None, None)}
        buckets = {"70": dict.fromkeys(range(10, 21), 100)}
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 60000, units, buckets, {"1": buckets}, lambda u: u, lambda u: {},
            zone="instanced", set_table=SETS)
        self.assertEqual([(c["name"], c["pct"]) for c in entry["debuffs"][0]["casters"]],
                         [("2", 82), ("1", 9), ("4", 0), ("3", 0)])

    def test_a_trash_fight_measures_every_hostile_hit(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61742", "80", 1, 10000, "enemy", source_id="1")
        units = {"1": ("self", None, None), "80": ("enemy", None, None), "81": ("enemy", None, None)}
        entry, _players = pen_crit.fight_fields(
            tracker, 9990, 20000, units, {"80": {12: 100}, "81": {12: 300}}, {}, lambda u: u,
            lambda u: {}, zone="overland")
        self.assertEqual(entry["on"], "enemies")
        self.assertEqual(entry["cap"], 9100)
        self.assertEqual(entry["pen_hist"], [[0, 0.0, 300], [2974, 0.0, 100]])
        # Hit in one second, and up for all but 10 ms of the fight
        self.assertEqual(entry["debuffs"][0]["uptime_pct"], 100)


class TestTheFightsEdges(unittest.TestCase):
    """The effects are read for as long as the hits they are weighed by, not
    from the fight's start to its end, and over the part of a log second the
    fight or the target was there for (issue #528)."""

    UNITS = {"1": ("group", None, None), "2": ("group", None, None), "70": ("boss", None, None)}

    @staticmethod
    def _tracker(*spans):
        """A tracker with (ability id, unit, start, end or None) *spans*."""
        tracker = pen_crit.new_tracker()
        for ability_id, unit, start, end in spans:
            kind = "group" if unit in ("1", "2") else "boss" if unit == "70" else "enemy"
            tracker.record("GAINED", ability_id, unit, 1, start, kind, source_id="2")
            if end is not None:
                tracker.record("FADED", ability_id, unit, 1, end, kind, source_id="2")
        return tracker

    def _fields(self, tracker, start, end, buckets, units=None, **more):
        """Player 1 alone did the damage *buckets*, per target per log second."""
        entry, players = pen_crit.fight_fields(
            tracker, start, end, units or self.UNITS, buckets, {"1": buckets}, lambda u: u, lambda u: {},
            zone="instanced", set_table=SETS, **more)
        return entry, players["1"]

    def test_a_hit_after_the_end_has_what_was_up_when_it_landed(self):
        """The logging player fell at 20 s and the group fought on to 24 s."""
        tracker = self._tracker(("61743", "70", 10000, 23000),  # Major Breach
                                ("61747", "1", 10000, None),  # Major Force, still up
                                ("18084", "70", 10000, None))  # Burning
        entry, one = self._fields(tracker, 10000, 20000, {"70": {15: 100, 21: 200, 24: 300}})
        self.assertEqual(entry["pen_hist"], [[0, 1.0, 300], [5948, 1.0, 300]])
        self.assertEqual(one["pen_hist"], [[0, 1.0, 300], [5948, 1.0, 300]])
        self.assertEqual(one["crit_hist"], [[20, 600]])
        self.assertEqual([(s["name"], s["damage_pct"]) for s in one["sources"]],
                         [("Major Force", 100), ("Major Breach", 50)])
        self.assertEqual(entry["armour"]["weighted_pen"], 2974)

    def test_a_hit_before_the_start_has_what_was_up_when_it_landed(self):
        tracker = self._tracker(("61743", "70", 7000, 9000), ("61747", "1", 7000, None))
        _entry, one = self._fields(tracker, 10000, 20000, {"70": {8: 100, 15: 300}})
        self.assertEqual(one["pen_hist"], [[0, 0.0, 300], [5948, 0.0, 100]])
        self.assertEqual(one["crit_hist"], [[20, 400]])

    def test_crusher_after_the_end_is_the_casters_glyph(self):
        """Crusher is weighed by the strongest glyph covering the second,
        on a way of its own through the figures."""
        tracker = self._tracker(("17906", "70", 10000, 12300))
        gear = {"MAIN_HAND": ["MAIN_HAND", "205", "T", "16", "WEAPON_INFUSED", "LEGENDARY", "0", "REDUCE_ARMOR",
                              "T", "16", "LEGENDARY"]}
        buckets = {"70": {11: 100, 12: 100}}
        # The fight ends in the second Crusher does, then a second before it
        for end in (12300, 11000):
            with self.subTest(end=end):
                _entry, players = pen_crit.fight_fields(
                    tracker, 10000, end, {**self.UNITS, "70": ("boss", None, 12300)}, buckets, {"1": buckets},
                    lambda u: u, lambda u: gear if u == "2" else {}, zone="instanced", set_table=SETS,
                    kind_of=lambda i: KINDS.get(i, ""))
                self.assertEqual(players["1"]["pen_hist"], [[2108, 0.0, 200]])
                self.assertEqual(players["1"]["sources"], [
                    {"name": "Crusher", "on": "target", "pen": 2108.0, "crit": 0.0, "damage_pct": 100}])

    def test_a_debuff_on_a_boss_no_one_hit_after_the_end_has_no_row(self):
        """The time read past the end is each target's own: the hits on one
        boss of two say nothing of the other's debuffs."""
        units = {**self.UNITS, "71": ("boss", None, None)}
        tracker = self._tracker(("61742", "70", 10000, None))
        tracker.record("GAINED", "61743", "71", 1, 21000, "boss", source_id="2")
        entry, one = self._fields(tracker, 10000, 20000, {"70": {15: 100, 22: 100}, "71": {12: 100}}, units)
        self.assertEqual([d["name"] for d in entry["debuffs"]], ["Minor Breach"])
        self.assertEqual([s["name"] for s in one["sources"]], ["Minor Breach"])

    def test_the_uptimes_stay_the_fights(self):
        tracker = self._tracker(("61743", "70", 7000, 15000), ("61747", "1", 15000, 25000),
                                ("61742", "70", 21000, 24000))  # Minor Breach, after the end alone
        entry, one = self._fields(tracker, 10000, 20000, {"70": {8: 100, 12: 100, 17: 100, 22: 100}},
                                  hit_ms=[[0, 10000]])
        self.assertEqual([(d["name"], d["uptime_pct"], [c["pct"] for c in d["casters"]]) for d in entry["debuffs"]],
                         [("Major Breach", 50, [50]), ("Minor Breach", 0, [0])])
        self.assertEqual([(b["name"], b["uptime_pct"]) for b in one["buffs"]], [("Major Force", 50)])
        # The row at 0% is there for the damage that landed under it
        self.assertEqual([(s["name"], s["damage_pct"]) for s in one["sources"]],
                         [("Major Force", 50), ("Major Breach", 50), ("Minor Breach", 25)])

    def test_an_effect_up_between_the_hits_outside_the_fight_has_no_row(self):
        """The hits before the start and after the end are read, not the
        time between them: a row there would say 0% twice, and a debuff's
        would add its value to the sum at full uptime."""
        hits = {8: 100, 15: 100, 20: 100, 23: 100}
        tracker = self._tracker(("61743", "70", 21000, 21900), ("61747", "1", 9100, 9900))
        entry, one = self._fields(tracker, 10000, 20000, {"70": hits})
        self.assertEqual((entry["debuffs"], one["buffs"], one["sources"]), ([], [], []))
        # Nor a caster beside the one whose debuff counts
        tracker = self._tracker(("61743", "70", 12000, 18000))
        tracker.record("GAINED", "61743", "70", 1, 21000, "boss", source_id="1")
        tracker.record("FADED", "61743", "70", 1, 21900, "boss", source_id="1")
        entry, _one = self._fields(tracker, 10000, 20000, {"70": hits})
        self.assertEqual([c["name"] for c in entry["debuffs"][0]["casters"]], ["2"])
        # A buff counts by its own player's hits: 2 alone hit in second 23
        tracker = self._tracker(("61747", "1", 22000, 24000), ("61747", "2", 22000, 24000))
        _entry, players = pen_crit.fight_fields(
            tracker, 10000, 20000, self.UNITS, {"70": {15: 200, 23: 100}},
            {"1": {"70": {15: 100}}, "2": {"70": {15: 100, 23: 100}}}, lambda u: u, lambda u: {},
            zone="instanced", set_table=SETS)
        self.assertEqual([[b["name"] for b in players[p]["buffs"]] for p in "12"], [[], ["Major Force"]])

    def test_an_effect_up_all_fight_is_fully_up_in_its_part_seconds(self):
        tracker = self._tracker(("61743", "70", 10700, 12300), ("61747", "1", 10700, 12300))
        entry, one = self._fields(tracker, 10700, 12300, {"70": {10: 100, 11: 100, 12: 100}})
        self.assertEqual(one["pen_hist"], [[5948, 0.0, 300]])
        self.assertEqual(one["crit_hist"], [[20, 300]])
        # The timeline's two rows are read from the same
        self.assertEqual(entry["armour"]["spans"], [[0, 1600, 5948, "Major Breach"]])
        self.assertEqual(entry["crit"]["spans"], [[0, 1600, 20, "Major Force 20"]])

    def test_an_effect_up_for_half_of_a_part_second_counts_for_half(self):
        tracker = self._tracker(("61747", "1", 12250, None))
        _entry, one = self._fields(tracker, 10000, 12500, {"70": {12: 100}})
        self.assertEqual(one["crit_hist"], [[10, 100]])

    def test_a_target_is_read_while_it_was_there(self):
        """A mob added at 11.6 s and dead at 14.25 s: its debuffs end with
        it, and every hit in those two seconds landed while it stood."""
        units = {"1": ("group", None, None), "80": ("enemy", 11600, 14250)}
        tracker = self._tracker(("61743", "80", 11600, 14250), ("145975", "80", 14125, 14250))
        _entry, one = self._fields(tracker, 10000, 20000, {"80": {11: 100, 14: 300}}, units)
        self.assertEqual(one["pen_hist"], [[5948, 0.0, 400]])
        self.assertEqual(one["crit_hist"], [[0, 100], [5, 300]])  # Minor Brittle for half of its last second

    def test_a_target_that_got_up_again_is_read_past_its_death(self):
        """Lucent Citadel's skeletons are raised again under the same unit
        id: the death on the record is no end to the debuffs it had
        afterwards, nor is a later time it was added a start."""
        units = {"1": ("group", None, None), "80": ("enemy", 13500, 12250)}
        tracker = self._tracker(("61743", "80", 10000, 12250), ("61743", "80", 14000, 16000))
        _entry, one = self._fields(tracker, 10000, 20000, {"80": {11: 100, 14: 200, 15: 300}}, units)
        self.assertEqual(one["pen_hist"], [[5948, 0.0, 600]])


class TestSources(unittest.TestCase):
    """What each buff and debuff gave on average over a player's damage, for
    the bars against the cap (issue #367)."""

    @staticmethod
    def _units(*bosses):
        return {"1": ("group", None, None), "2": ("group", None, None),
                **{boss: ("boss", None, None) for boss in bosses}}

    def _fields(self, tracker, buckets, units=None, gear=None, **kwargs):
        """Fight fields of a 20 s fight from 10 s, player 1's damage *buckets*."""
        _entry, players = pen_crit.fight_fields(
            tracker, 10000, 30000, units or self._units("70"), {},
            {"1": buckets}, lambda u: u, lambda u: (gear or {}).get(u, {}), zone="instanced",
            set_table=SETS, kind_of=lambda i: KINDS.get(i, ""), **kwargs)
        return players["1"]

    def _adds_up(self, player):
        """The sources' averages make up the uncapped averages the tab has."""
        pen = pen_crit.effective_pen(player["pen_hist"], 0, 18200)["average"]
        crit = pen_crit.effective_crit(player["crit_hist"], 0, 125)["average"]
        self.assertAlmostEqual(sum(s["pen"] for s in player["sources"]), pen, delta=1)
        self.assertAlmostEqual(sum(s["crit"] for s in player["sources"]), crit, delta=1)

    def test_a_source_is_weighed_by_the_damage_dealt_under_it(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61743", "70", 1, 10000, "boss", source_id="2")
        tracker.record("FADED", "61743", "70", 1, 15000, "boss", source_id="2")
        tracker.record("GAINED", "61747", "1", 1, 10000, "group", source_id="2")
        tracker.record("FADED", "61747", "1", 1, 25000, "group", source_id="2")
        one = self._fields(tracker, {"70": {12: 900, 20: 50, 27: 50}})
        # Up a quarter of the fight, and for nine tenths of the damage
        self.assertEqual(one["sources"], [
            {"name": "Major Force", "on": "player", "pen": 0.0, "crit": 19.0, "damage_pct": 95},
            {"name": "Major Breach", "on": "target", "pen": 5353.2, "crit": 0.0, "damage_pct": 90}])
        self.assertEqual(one["buffs"][0]["uptime_pct"], 75)
        self._adds_up(one)

    def test_a_second_partly_covered_counts_for_that_part(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61743", "70", 1, 12500, "boss", source_id="2")
        one = self._fields(tracker, {"70": {12: 100, 15: 100}})
        self.assertEqual(one["sources"], [{"name": "Major Breach", "on": "target", "pen": 4461.0,
                                           "crit": 0.0, "damage_pct": 75}])
        self._adds_up(one)

    def test_the_share_is_of_the_damage_on_every_target(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61743", "70", 1, 10000, "boss", source_id="2")
        one = self._fields(tracker, {"70": {12: 100}, "71": {12: 300}}, self._units("70", "71"))
        self.assertEqual(one["sources"], [{"name": "Major Breach", "on": "target", "pen": 1487.0,
                                           "crit": 0.0, "damage_pct": 25}])
        self._adds_up(one)

    def test_crusher_weighs_each_casters_glyph(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "17906", "70", 1, 10000, "boss", source_id="1")
        tracker.record("GAINED", "17906", "70", 1, 20000, "boss", source_id="2")
        gear = {"1": {"MAIN_HAND": _item("MAIN_HAND", "205", "WEAPON_PRECISE", "0", "REDUCE_ARMOR")},
                "2": {"MAIN_HAND": _item("MAIN_HAND", "205", "WEAPON_INFUSED", "0", "REDUCE_ARMOR")}}
        one = self._fields(tracker, {"70": {12: 100, 25: 100}}, gear=gear)
        source, = one["sources"]
        self.assertEqual((source["name"], source["damage_pct"]), ("Crusher", 100))
        self.assertEqual(source["pen"], (1622 + 2108) / 2)
        self._adds_up(one)

    def test_what_a_target_or_a_set_keeps_up_counts_in_full(self):
        one = self._fields(pen_crit.new_tracker(), {"70": {12: 100}},
                           permanent_debuffs={"70": list(pen_crit.TRIAL_DUMMY_DEBUFFS)},
                           always_on={"1": {"Minor Force": "Velothi Ur-Mage's Amulet"}})
        self.assertEqual([s["name"] for s in one["sources"]],
                         ["Minor Force", "Major Breach", "Minor Breach", "Crusher", "Roar of Alkosh",
                          "Minor Brittle", "Elemental Catalyst"])
        self.assertEqual({s["damage_pct"] for s in one["sources"]}, {100})
        self._adds_up(one)

    def test_a_source_up_away_from_the_damage_is_kept_at_nothing(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "62320", "1", 1, 10000, "group", source_id="2")
        tracker.record("FADED", "62320", "1", 1, 20000, "group", source_id="2")
        one = self._fields(tracker, {"70": {25: 100}})
        self.assertEqual(one["sources"], [{"name": "Exploitation", "on": "player", "pen": 0.0,
                                           "crit": 0.0, "damage_pct": 0}])

    def test_without_damage_there_is_nothing_to_weigh(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61743", "70", 1, 10000, "boss", source_id="2")
        for buckets in ({}, {"70": {12: 0}}):
            with self.subTest(buckets):
                self.assertEqual(self._fields(tracker, buckets)["sources"], [])


class TestCapBar(unittest.TestCase):
    """The figures of a section's bar against its cap (issue #367)."""

    def setUp(self):
        self.player = {
            "rows": [pen_crit._row("The Lover", "Mundus boon", "mundus", [4000, 4000]),
                     pen_crit._row("Sharpened", "Weapon trait", "trait", [0, 1638]),
                     pen_crit._row("Dismember", "Grave Lord passive", "passive", [3271, 3271], when="while"),
                     pen_crit._row("Hemorrhage", "Assassination passive", "passive", None, [10, 10])],
            "static_pen": [4000, 5638], "static_crit": [10.0, 10.0], "crit_cap": 125,
            "buffs": [{"name": "Major Force", "crit": 20, "uptime_pct": 60},
                      {"name": "Exploitation", "pen": 2974, "uptime_pct": 35}],
            "pen_hist": [[0, 2.0, 25], [8922, 2.0, 75]], "crit_hist": [[20, 100]], "damage": 100,
            "sources": [
                {"name": "Major Force", "on": "player", "pen": 0.0, "crit": 20.0, "damage_pct": 100},
                {"name": "Exploitation", "on": "player", "pen": 2230.5, "crit": 0.0, "damage_pct": 75},
                {"name": "Major Breach", "on": "target", "pen": 4461.0, "crit": 0.0, "damage_pct": 75},
                {"name": "Minor Breach", "on": "target", "pen": 0.2, "crit": 0.0, "damage_pct": 0}]}
        self.group = {"on": "boss", "cap": 18200, "instanced": True, "debuffs": [
            {"name": "Major Breach", "pen": 5948, "crit": 0, "uptime_pct": 50,
             "casters": [{"name": "@two", "pct": 50, "via": "", "value": None}]},
            {"name": "Minor Breach", "pen": 2974, "crit": 0, "uptime_pct": 4, "casters": []}]}

    def _bar(self, stat, options=None):
        totals = pen_crit.player_totals(self.player, self.group, options)
        return pen_crit.cap_bar(self.player, self.group, totals, stat)

    def test_the_segments_are_the_buffs_then_the_targets_debuffs_then_own(self):
        bar = self._bar("pen")
        self.assertEqual([(s["name"], s["group"], s["value"]) for s in bar["segments"]],
                         [("Exploitation", "buff", 2230.5), ("Major Breach", "debuff", 4461.0),
                          ("Own", "own", 4000)])  # 0.2 of Minor Breach is nothing to draw
        self.assertEqual(bar["segments"][0]["full"], 2974)
        self.assertEqual(bar["segments"][0]["uptime_pct"], 35)
        self.assertEqual(bar["segments"][0]["damage_pct"], 75)
        self.assertEqual(bar["segments"][1]["casters"], self.group["debuffs"][0]["casters"])
        self.assertEqual((bar["cap"], round(bar["average"], 1)), (18200, 10691.5))
        self.assertAlmostEqual(sum(s["value"] for s in bar["segments"]), bar["average"], delta=1)

    def test_own_lists_the_front_bars_rows_and_the_assumed_ones(self):
        own = self._bar("pen", {"piercing": True, "force_of_nature": True,
                                "force_of_nature_per_effect": 660})["segments"][-1]
        # Not the back bar's Sharpened, nor what a condition gives
        self.assertEqual(own["parts"], [("The Lover", 4000, False), ("Piercing", 700, True)])
        self.assertEqual(own["value"], 4000 + 700)

    def test_force_of_nature_is_a_segment_of_its_own(self):
        # The totals line's Own leaves it out, so the bar's does too
        options = {"piercing": True, "force_of_nature": True, "force_of_nature_per_effect": 660}
        bar = self._bar("pen", options)
        self.assertEqual(bar["segments"][-2], {"name": "Force of Nature", "group": "own", "value": 1320.0,
                                               "each": 660.0, "effects": 2.0})
        totals = pen_crit.player_totals(self.player, self.group, options)
        self.assertEqual(bar["segments"][-1]["value"], totals["static_pen"][0])
        self.assertAlmostEqual(sum(s["value"] for s in bar["segments"]), bar["average"], delta=1)
        self.assertNotIn("Force of Nature", [s["name"] for s in self._bar("crit", options)["segments"]])

    def test_critical_damage_starts_at_every_characters_base(self):
        bar = self._bar("crit")
        self.assertEqual([(s["name"], s["group"], s["value"]) for s in bar["segments"]],
                         [("Base", "base", 50), ("Major Force", "buff", 20.0), ("Own", "own", 10.0)])
        self.assertEqual((bar["cap"], bar["effective"], bar["average"]), (125, 80, 80))

    def test_a_player_with_nothing_of_their_own_has_no_own_segment(self):
        self.player["static_crit"] = [0.0, 0.0]
        self.assertEqual([s["group"] for s in self._bar("crit")["segments"]], ["base", "buff"])

    def test_a_penalty_is_one_piece_with_the_base(self):
        # Malacath's Band of Brutality: a piece below zero was drawn back over the ones before it
        self.player["rows"].append(pen_crit._row("Malacath's Band of Brutality", "Set bonus", "set", None, [-18, -18]))
        self.player["static_crit"] = [-8.0, -8.0]
        bar = self._bar("crit")
        self.assertEqual([(s["name"], s["group"], s["value"]) for s in bar["segments"]],
                         [("Base and own", "base", 42.0), ("Major Force", "buff", 20.0)])
        self.assertEqual(bar["segments"][0]["parts"],
                         [("Base", 50, False), ("Hemorrhage", 10, False),
                          ("Malacath's Band of Brutality", -18, False)])
        self.assertAlmostEqual(sum(s["value"] for s in bar["segments"]), bar["average"], delta=0.5)
        # Nothing left of the two: no piece, and the bar still ends at the average
        self.player["static_crit"] = [-50.0, -50.0]
        bar = self._bar("crit")
        self.assertEqual([(s["name"], s["value"]) for s in bar["segments"]], [("Major Force", 20.0)])
        self.assertEqual(bar["average"], 20)

    def test_no_bar_without_damage_or_on_an_entry_from_before_it(self):
        sources = self.player.pop("sources")
        self.assertIsNone(self._bar("pen"))
        self.player.update(sources=sources, pen_hist=[], crit_hist=[])
        self.assertIsNone(self._bar("pen"))
        self.assertIsNone(self._bar("crit"))
        self.assertIsNone(pen_crit.cap_bar(None, None, None, "pen"))


class TestZones(unittest.TestCase):
    """The zone's kind and the armour it gives a target (issue #55)."""

    def test_zone_kind_and_target_armour(self):
        self.assertEqual(pen_crit.zone_kind("1592", "NONE"), "solo_dungeon")
        self.assertEqual(pen_crit.zone_kind(1592, ""), "solo_dungeon")
        # Moon Hunter Keep solo, from the 2026-10-26 log; the group dungeon is 1052
        self.assertEqual(pen_crit.zone_kind("1593", "NONE"), "solo_dungeon")
        self.assertEqual(pen_crit.zone_kind("1052", "VETERAN"), "instanced")
        self.assertEqual(pen_crit.zone_kind("1055", "VETERAN"), "instanced")
        self.assertEqual(pen_crit.zone_kind("1126", "NONE", dummy=True), "instanced")
        self.assertEqual(pen_crit.zone_kind("382", "NONE"), "overland")
        self.assertEqual(pen_crit.zone_kind(None, None), "overland")
        self.assertEqual(pen_crit.target_armour("solo_dungeon", True), 27300)
        self.assertEqual(pen_crit.target_armour("solo_dungeon", False), 18200)
        self.assertEqual(pen_crit.target_armour("instanced", True), 18200)
        self.assertEqual(pen_crit.target_armour("instanced", False), 18200)
        self.assertEqual(pen_crit.target_armour("overland", True), 9100)

    def test_the_armour_series_follows_the_debuffs_on_the_most_damaged_target(self):
        tracker = pen_crit.new_tracker()
        start, end = 10000, 15000
        tracker.record("GAINED", "61743", "70", 1, 11000, "boss", source_id="2")  # Major Breach 11-13 s
        tracker.record("FADED", "61743", "70", 1, 13000, "boss", source_id="2")
        tracker.record("GAINED", "61742", "70", 1, 12000, "boss", source_id="2")  # Minor Breach from 12 s
        tracker.record("GAINED", "61743", "71", 1, 10000, "boss", source_id="2")  # the other boss
        units = {"2": ("group", None, None), "70": ("boss", None, None), "71": ("boss", None, None)}
        names = {"70": "Big", "71": "Small"}
        entry, _players = pen_crit.fight_fields(
            tracker, start, end, units, {"70": {11: 500}, "71": {11: 100}}, {},
            lambda u: names.get(u, u), lambda u: {}, zone="solo_dungeon", set_table=SETS)
        self.assertEqual((entry["kind"], entry["cap"], entry["instanced"]), ("solo_dungeon", 27300, True))
        armour = entry["armour"]
        self.assertEqual((armour["estimate"], armour["target"], armour["boss"],
                          armour["final_boss_armour"], armour["game_cap"]),
                         (27300, "Big", True, 36400, 25000))
        self.assertEqual(armour["spans"], [
            [0, 1000, 0, ""],
            [1000, 2000, 5948, "Major Breach"],
            [2000, 3000, 8922, "Major Breach, Minor Breach"],
            [3000, 5000, 2974, "Minor Breach"]])
        # Drawn over the second the group hit Big, and weighed by that hit
        self.assertEqual((armour["window"], armour["weighted_pen"]), ([[1000, 2000]], 5948))
        # A trash fight: the most-damaged mob at an instance's 18,200
        entry, _players = pen_crit.fight_fields(
            tracker, start, end, {"2": ("group", None, None), "80": ("enemy", None, None)},
            {"80": {11: 100}}, {}, lambda u: u, lambda u: {}, zone="solo_dungeon", set_table=SETS)
        self.assertEqual((entry["cap"], entry["armour"]["boss"], entry["armour"]["final_boss_armour"],
                          entry["armour"]["spans"]),
                         (18200, False, None, [[0, 5000, 0, ""]]))
        self.assertEqual((entry["armour"]["window"], entry["armour"]["weighted_pen"]), ([[1000, 2000]], 0))
        # No target at all: no series
        entry, _players = pen_crit.fight_fields(
            tracker, start, end, {"2": ("group", None, None)}, {}, {}, lambda u: u, lambda u: {},
            zone="overland", set_table=SETS)
        self.assertIsNone(entry["armour"])
        self.assertEqual((entry["kind"], entry["cap"], entry["instanced"]), ("overland", 9100, False))

    def test_a_dummys_permanent_debuffs_are_in_the_series(self):
        tracker = pen_crit.new_tracker()
        units = {"1": ("self", None, None), "70": ("enemy", None, None)}
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 12000, units, {"70": {10: 100}}, {}, lambda u: u, lambda u: {},
            zone="overland", dummy=True, set_table=SETS,
            permanent_debuffs={"70": ["Major Breach", "Crusher"]})
        self.assertEqual((entry["kind"], entry["cap"]), ("instanced", 18200))
        self.assertEqual(entry["armour"]["spans"], [[0, 2000, 8056, "Major Breach, Crusher"]])

    def test_the_series_window_is_the_time_the_group_hit_the_target(self):
        """Issue #64: a boss reached late (Xoryn after the gauntlet) is drawn
        from the first hit on it; a gap of more than HIT_GAP_S seconds
        between hits (a dragon in the air) is left blank, a shorter one
        bridged."""
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61743", "70", 1, 13000, "boss", source_id="2")  # Major Breach from 13 s
        units = {"2": ("group", None, None), "70": ("boss", None, None)}
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 30000, units, {"70": {13: 100, 14: 100, 25: 300}}, {},
            lambda u: u, lambda u: {}, zone="instanced", set_table=SETS)
        armour = entry["armour"]
        self.assertEqual(armour["spans"], [[0, 3000, 0, ""], [3000, 20000, 5948, "Major Breach"]])
        # Seconds 15 to 24 have no hit: ten seconds, more than the gap bridged
        self.assertEqual(armour["window"], [[3000, 5000], [15000, 16000]])
        self.assertEqual(armour["weighted_pen"], 5948)
        row = pen_crit.armour_row(entry)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["stacks"]) for iv in row["intervals"]],
                         [(3000, 5000, 12252), (15000, 16000, 12252)])
        self.assertEqual((row["average_left"], row["lowest_left"], row["no_debuff_pct"]), (12252, 12252, 0))
        self.assertEqual((row["window_ms"], row["drawn_ms"], row["fight_ms"], row["weighted_left"]),
                         ([3000, 16000], 3000, 20000, 12252))
        self.assertEqual(row["label"], "Armour 18,200 · 12,252")
        # Hits four seconds apart are bridged into one range
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 30000, units, {"70": {13: 100, 18: 100}}, {},
            lambda u: u, lambda u: {}, zone="instanced", set_table=SETS)
        self.assertEqual(entry["armour"]["window"], [[3000, 9000]])

    def test_a_boss_in_several_unit_ids_shares_the_row(self):
        """Issue #64: Nahviintaas lands as a new unit each time; every
        boss-flagged unit of the row target's name is read, each second on
        the one hit hardest."""
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61743", "71", 1, 20000, "boss", source_id="2")  # Major Breach on the second unit
        tracker.record("FADED", "61743", "71", 1, 21000, "boss", source_id="2")
        units = {"2": ("group", None, None), "70": ("boss", None, None), "71": ("boss", None, None),
                 "72": ("boss", None, None)}
        names = {"70": "Nahviintaas", "71": "Nahviintaas", "72": "Eternal Servant"}
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 25000, units, {"70": {11: 500}, "71": {20: 500}, "72": {12: 200}}, {},
            lambda u: names.get(u, u), lambda u: {}, zone="instanced", set_table=SETS)
        armour = entry["armour"]
        self.assertEqual(armour["target"], "Nahviintaas")
        self.assertEqual(armour["window"], [[1000, 2000], [10000, 11000]])
        self.assertEqual(armour["spans"], [[0, 10000, 0, ""], [10000, 11000, 5948, "Major Breach"],
                                           [11000, 15000, 0, ""]])
        self.assertEqual(armour["weighted_pen"], 2974)

    def test_a_packs_equal_mobs_break_the_tie_on_the_longest_hit_window_then_the_first_hit(self):
        """Issue #64: a pack's mobs each take their health; the row follows
        the one fought longest, where the last spawned (the largest unit
        id) was taken before."""
        buckets = {"80": {11: 300}, "81": {12: 100, 14: 200}, "82": {11: 150, 12: 150}}
        self.assertEqual(pen_crit._row_target(["80", "81", "82"], buckets), "81")
        buckets = {"80": {12: 300}, "83": {11: 300}}
        self.assertEqual(pen_crit._row_target(["80", "83"], buckets), "83")
        # The most damaged first, whatever its window
        buckets = {"80": {12: 400}, "83": {11: 100, 19: 100}}
        self.assertEqual(pen_crit._row_target(["80", "83"], buckets), "80")
        tracker = pen_crit.new_tracker()
        units = {"2": ("group", None, None), "80": ("enemy", None, None), "81": ("enemy", None, None)}
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 20000, units, {"80": {11: 300}, "81": {12: 100, 14: 200}}, {},
            lambda u: u, lambda u: {}, zone="instanced", set_table=SETS)
        self.assertEqual((entry["armour"]["target"], entry["armour"]["window"]), ("81", [[2000, 5000]]))


class TestPackReading(unittest.TestCase):
    """Issue #66: what armour the group's damage was going into, second by
    second, whatever it was hitting."""

    def test_the_pack_reading_fills_the_time_before_a_late_boss(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61743", "80", 1, 11000, "enemy", source_id="2")  # Major Breach on a mob
        tracker.record("FADED", "61743", "80", 1, 13000, "enemy", source_id="2")
        tracker.record("GAINED", "61743", "70", 1, 20000, "boss", source_id="2")  # and on the boss
        units = {"2": ("group", None, None), "70": ("boss", None, None),
                 "80": ("enemy", None, None), "81": ("enemy", None, None)}
        names = {"70": "Xoryn", "80": "Prism", "81": "Slasher"}
        buckets = {"80": {11: 500, 12: 500}, "81": {12: 200, 13: 300}, "70": {20: 1000, 21: 1000}}
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 30000, units, buckets, {}, lambda u: names.get(u, u), lambda u: {},
            zone="instanced", set_table=SETS)
        armour = entry["armour"]
        # The boss row as before: Xoryn alone, his window alone
        self.assertEqual((armour["target"], armour["boss"], armour["window"]), ("Xoryn", True, [[10000, 12000]]))
        # The debuff rows and the histograms are still the boss's
        self.assertEqual([row["name"] for row in entry["debuffs"]], ["Major Breach"])
        self.assertEqual(entry["debuffs"][0]["uptime_pct"], 100)  # over Xoryn's own two seconds
        self.assertEqual(entry["damage"], 2000)
        pack = armour["pack"]
        # Seconds 11 to 13 read on the unit hit hardest: the Prism at 11 and
        # 12 (500 against 200), the Slasher at 13; the Breach on the Prism
        # covers 11 and 12
        self.assertEqual(pack["spans"], [[1000, 3000, 5948, "Major Breach", "Prism", 18200],
                                         [3000, 4000, 0, "", "Slasher", 18200]])
        self.assertEqual((pack["window"], pack["units"]), ([[1000, 4000]], 2))
        # Weighed by every hit in those seconds: 1,000 of the 1,500 under the Breach
        self.assertEqual(pack["weighted_pen"], round(5948 * 1000 / 1500))
        row = pen_crit.armour_row(entry)
        self.assertFalse(row["pack_only"])
        self.assertEqual(row["label"], "Armour 18,200 · 12,252")  # the boss's figure
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["stacks"], iv["target"], bool(iv.get("pack")))
                          for iv in row["intervals"]],
                         [(1000, 3000, 12252, "Prism", True), (3000, 4000, 18200, "Slasher", True),
                          (10000, 12000, 12252, "Xoryn", False)])
        self.assertNotIn("unit_armour", row["intervals"][0])
        self.assertEqual((row["pack_units"], row["pack_window"], row["pack_window_ms"], row["pack_drawn_ms"]),
                         (2, [[1000, 4000]], [1000, 4000], 3000))
        self.assertEqual((row["pack_average_left"], row["pack_lowest_left"], row["pack_no_debuff_pct"]),
                         (round((12252 * 2 + 18200) / 3), 12252, 33))
        self.assertEqual(row["pack_weighted_left"], 18200 - round(5948 * 1000 / 1500))
        self.assertIn("paler stretches", row["explain"])

    def test_a_trash_fight_reads_the_unit_hit_hardest_each_second(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61743", "81", 1, 12000, "enemy", source_id="2")  # Major Breach on 81
        units = {"2": ("group", None, None), "80": ("enemy", None, None), "81": ("enemy", None, None)}
        # 80 takes the most damage in all (the row's target); 81 is hit
        # hardest at 12 s and equals 80 at 13 s, where the previous
        # second's unit keeps the reading; at 14 s only 81 is hit
        buckets = {"80": {11: 400, 13: 100}, "81": {12: 300, 13: 100, 14: 50}}
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 20000, units, buckets, {}, lambda u: f"mob {u}", lambda u: {},
            zone="instanced", set_table=SETS)
        armour = entry["armour"]
        self.assertEqual((armour["target"], armour["boss"]), ("mob 80", False))
        self.assertEqual(armour["pack"]["spans"], [[1000, 2000, 0, "", "mob 80", 18200],
                                                   [2000, 5000, 5948, "Major Breach", "mob 81", 18200]])
        self.assertEqual(armour["pack"]["units"], 2)
        row = pen_crit.armour_row(entry)
        # The pack reading is the row: its average is the label's
        self.assertTrue(row["pack_only"])
        self.assertEqual(row["label"], "Armour 18,200 · 13,739")
        self.assertEqual((row["average_left"], row["window"], row["window_ms"], row["drawn_ms"]),
                         (13739, [[1000, 5000]], [1000, 5000], 4000))
        self.assertTrue(all(iv.get("pack") for iv in row["intervals"]))
        self.assertEqual([iv["target"] for iv in row["intervals"]], ["mob 80", "mob 81"])
        self.assertEqual(row["pack_units"], 2)
        # A tie with no previous second: the row's target, then the lowest unit id
        buckets = {"80": {11: 100}, "81": {11: 100, 15: 100}, "82": {15: 100}}
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 20000, units | {"82": ("enemy", None, None)}, buckets, {},
            lambda u: u, lambda u: {}, zone="instanced", set_table=SETS)
        self.assertEqual([span[4] for span in entry["armour"]["pack"]["spans"]], ["80", "81"])

    def test_a_solo_dungeons_boss_row_holds_its_scale_over_trash_seconds(self):
        tracker = pen_crit.new_tracker()
        units = {"2": ("group", None, None), "70": ("boss", None, None), "80": ("enemy", None, None)}
        buckets = {"80": {11: 500}, "70": {20: 1000}}
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 30000, units, buckets, {}, lambda u: u, lambda u: {}, zone="solo_dungeon")
        self.assertEqual(entry["armour"]["pack"]["spans"], [[1000, 2000, 0, "", "80", 18200]])
        row = pen_crit.armour_row(entry)
        self.assertEqual(row["estimate"], 27300)
        trash = row["intervals"][0]
        # Drawn on the boss's scale, with the unit's own armour for the hover
        self.assertEqual((trash["pack"], trash["stacks"], trash["unit_armour"]), (True, 27300, 18200))
        self.assertNotIn("unit_armour", row["intervals"][1])
        # The Settings' cap restates the scale and drops the note
        self.assertNotIn("unit_armour", pen_crit.armour_row(entry, {"cap": 18200})["intervals"][0])

    def test_a_pack_gap_bridged_across_the_boss_stays_the_bosss(self):
        """Adds hit a second before and after the boss: the pack's bridged
        gap must not cover the boss row's own seconds."""
        tracker = pen_crit.new_tracker()
        units = {"2": ("group", None, None), "70": ("boss", None, None), "80": ("enemy", None, None)}
        buckets = {"80": {10: 100, 14: 100}, "70": {11: 500, 13: 500}}
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 20000, units, buckets, {}, lambda u: u, lambda u: {}, zone="instanced")
        armour = entry["armour"]
        self.assertEqual(armour["window"], [[1000, 4000]])
        self.assertEqual(armour["pack"]["window"], [[0, 1000], [4000, 5000]])
        self.assertEqual([span[:2] for span in armour["pack"]["spans"]], [[0, 1000], [4000, 5000]])
        row = pen_crit.armour_row(entry)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], bool(iv.get("pack"))) for iv in row["intervals"]],
                         [(0, 1000, True), (1000, 4000, False), (4000, 5000, True)])
        self.assertEqual(pen_crit._subtract_ranges([[0, 10], [20, 30]], [[5, 25], [28, 40]]),
                         [[0, 5], [25, 28]])

    def test_a_row_without_the_pack_draws_as_before(self):
        group = dict(TestArmourRow.GROUP)
        self.assertFalse(pen_crit.armour_row(group)["pack_only"])
        self.assertNotIn("pack_units", pen_crit.armour_row(group))


class TestArmourRow(unittest.TestCase):
    """The timeline's Armour row from a fight's group part (issue #55)."""

    GROUP = {"instanced": True, "cap": 27300, "kind": "solo_dungeon", "dummy": False,
             "armour": {"estimate": 27300, "kind": "solo_dungeon", "target": "Balorgh", "boss": True,
                        "final_boss_armour": 36400, "game_cap": 25000,
                        "spans": [[0, 10000, 0, ""],
                                  [10000, 20000, 8922, "Major Breach, Minor Breach"],
                                  [20000, 30000, 30000, "Major Breach, Minor Breach, Crusher, Roar of Alkosh"]]}}

    def test_row_shape_and_figures(self):
        row = pen_crit.armour_row(self.GROUP)
        self.assertEqual((row["name"], row["scope"], row["estimate"], row["stacks_max"], row["game_cap"]),
                         ("Armour", "boss", 27300, 27300, 25000))
        self.assertEqual([iv["stacks"] for iv in row["intervals"]], [27300, 18378, 0])
        self.assertEqual((row["intervals"][1]["debuffs"], row["intervals"][1]["debuff_pen"],
                          row["intervals"][1]["target"]),
                         ("Major Breach, Minor Breach", 8922, "Balorgh"))
        # Averaged over time: (27,300 + 18,378 + 0) / 3
        self.assertEqual((row["average_left"], row["lowest_left"], row["no_debuff_pct"]), (15226, 0, 33))
        self.assertEqual(row["label"], "Armour 27,300 · 15,226")
        self.assertIn("final boss 36,400", row["explain"])
        self.assertIn("averaged over time", row["explain"])
        # The label's bare second figure is named in its hover (#137)
        self.assertIn("the label's second figure is that armour left", row["explain"])
        # A series from before the window (issue #64) covers the whole fight
        self.assertEqual((row["window"], row["window_ms"], row["drawn_ms"], row["fight_ms"],
                          row["weighted_left"]),
                         ([[0, 30000]], [0, 30000], 30000, 30000, None))

    def test_the_row_covers_the_window_alone(self):
        """Issue #64: the intervals, the average, the lowest point and the
        no-debuff share are over the time the group was hitting the target."""
        late = dict(self.GROUP, armour=dict(self.GROUP["armour"], window=[[10000, 30000]], weighted_pen=20000))
        row = pen_crit.armour_row(late)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["stacks"]) for iv in row["intervals"]],
                         [(10000, 20000, 18378), (20000, 30000, 0)])
        self.assertEqual((row["average_left"], row["lowest_left"], row["no_debuff_pct"]), (9189, 0, 0))
        self.assertEqual((row["window_ms"], row["drawn_ms"], row["fight_ms"], row["weighted_left"]),
                         ([10000, 30000], 20000, 30000, 7300))
        self.assertEqual(row["label"], "Armour 27,300 · 9,189")
        # Two ranges with a blank between: a span is cut at the range's edge
        split = dict(self.GROUP, armour=dict(self.GROUP["armour"], window=[[0, 5000], [25000, 30000]]))
        row = pen_crit.armour_row(split)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["stacks"]) for iv in row["intervals"]],
                         [(0, 5000, 27300), (25000, 30000, 0)])
        self.assertEqual((row["average_left"], row["no_debuff_pct"], row["window_ms"], row["drawn_ms"]),
                         (13650, 50, [0, 30000], 10000))
        # The Settings' cap restates the weighted figure too
        self.assertEqual(pen_crit.armour_row(late, {"cap": 18200})["weighted_left"], 0)
        # An empty window (a target never hit) is drawn over the whole fight
        never = dict(self.GROUP, armour=dict(self.GROUP["armour"], window=[]))
        self.assertEqual(pen_crit.armour_row(never)["drawn_ms"], 30000)

    def test_the_settings_override_the_zone_and_a_trash_row(self):
        row = pen_crit.armour_row(self.GROUP, {"cap": 18200})
        self.assertEqual((row["estimate"], row["game_cap"]), (18200, None))
        self.assertEqual([iv["stacks"] for iv in row["intervals"]], [18200, 9278, 0])
        self.assertIn("Settings", row["explain"])
        self.assertEqual(pen_crit.armour_row(self.GROUP, {"cap": "auto"})["estimate"], 27300)
        trash = dict(self.GROUP, cap=18200,
                     armour=dict(self.GROUP["armour"], boss=False, final_boss_armour=None, estimate=18200))
        self.assertEqual((pen_crit.armour_row(trash)["scope"], pen_crit.armour_row(trash)["game_cap"]),
                         ("mobs", None))
        self.assertIn("trash", pen_crit.armour_row(trash)["explain"])

    def test_nothing_without_the_series(self):
        self.assertIsNone(pen_crit.armour_row({"cap": 18200, "instanced": True}))
        self.assertIsNone(pen_crit.armour_row({"armour": None}))
        self.assertIsNone(pen_crit.armour_row(None))


class TestCritSeries(unittest.TestCase):
    """The critical damage the group added, second by second (issue #427):
    fight_fields' 'crit', the timeline's Crit damage row."""

    GROUP = {"1": ("group", None, None), "2": ("group", None, None)}
    BOSS = {**GROUP, "70": ("boss", None, None)}

    def _series(self, tracker, buckets, end=20000, units=None, **more):
        """The series of a fight from 10 s to *end*: *buckets* each player's
        damage per log second per target, the group's their sum."""
        group: dict = {}
        for by_target in buckets.values():
            for target, by_second in by_target.items():
                for second, damage in by_second.items():
                    of = group.setdefault(target, {})
                    of[second] = of.get(second, 0) + damage
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, end, units or self.BOSS, group, buckets, lambda u: u, lambda u: {},
            zone="instanced", set_table=SETS, **more)
        return entry["crit"]

    def test_a_buff_on_part_of_the_group_counts_by_the_damage_of_the_second(self):
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61747", "1", 1, 10000, "group", source_id="2")  # Major Force on 1
        tracker.record("GAINED", "145975", "70", 1, 12000, "boss", source_id="2")  # Minor Brittle
        crit = self._series(tracker, {"1": {"70": {10: 300, 12: 100}}, "2": {"70": {10: 100, 11: 50, 12: 300}}},
                            end=13000)
        self.assertEqual(crit["spans"], [[0, 1000, 15, "Major Force 15 of 20"],
                                         [1000, 2000, 0, ""],
                                         [2000, 3000, 15, "Major Force 5 of 20, Minor Brittle 10"]])
        self.assertEqual((crit["boss"], crit["window"], crit["average"], crit["highest"]),
                         (True, [[0, 3000]], 10.0, 15))

    def test_a_players_own_critical_damage_is_not_the_groups(self):
        """Fated Fortune's proc is its Arcanist's alone, as Above and Beyond
        is its Nightblade's; penetration is no critical damage."""
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "194875", "1", 1, 10000, "group", source_id="1")  # Fated Fortune
        tracker.record("GAINED", "62320", "1", 1, 10000, "group", source_id="2")  # Exploitation
        tracker.record("GAINED", "61743", "70", 1, 10000, "boss", source_id="2")  # Major Breach
        tracker.record("GAINED", "220015", "1", 1, 10000, "group", source_id="2")  # Lucent Echoes
        crit = self._series(tracker, {"1": {"70": {10: 100}}}, end=11000, game_version="eso.live.12.1")
        self.assertEqual(crit["spans"], [[0, 1000, 11, "Lucent Echoes 11"]])

    def test_the_row_covers_the_time_the_group_hit_the_boss(self):
        """As the boss rows (issue #422): blank before the first hit, after
        the last, through a long gap and over the adds; a short gap is read
        with the effects of its own seconds, weighed as the last hits were."""
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61747", "1", 1, 10000, "group", source_id="2")
        tracker.record("FADED", "61747", "1", 1, 14000, "group", source_id="2")
        tracker.record("GAINED", "145977", "71", 1, 10000, "enemy", source_id="2")  # an add's Major Brittle
        units = {**self.BOSS, "71": ("enemy", None, None)}
        crit = self._series(tracker, {"1": {"70": {12: 100, 15: 100, 30: 100}, "71": {11: 900, 13: 900}}},
                            end=40000, units=units)
        self.assertEqual(crit["window"], [[2000, 6000], [20000, 21000]])
        self.assertEqual(crit["spans"], [[2000, 4000, 20, "Major Force 20"], [4000, 6000, 0, ""],
                                         [20000, 21000, 0, ""]])
        self.assertEqual((crit["average"], crit["highest"]), (8.0, 20))

    def test_seconds_only_a_companion_hit_are_weighed_as_the_next_players_hits(self):
        # The group's buckets have a companion's damage, the players' do not
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61747", "1", 1, 10000, "group", source_id="2")
        entry, _players = pen_crit.fight_fields(
            tracker, 10000, 13000, self.BOSS, {"70": {10: 50, 12: 100}}, {"1": {"70": {12: 100}}},
            lambda u: u, lambda u: {}, zone="instanced", set_table=SETS)
        self.assertEqual(entry["crit"]["spans"], [[0, 3000, 20, "Major Force 20"]])

    def test_what_a_set_or_a_target_keeps_up_counts_in_full(self):
        crit = self._series(pen_crit.new_tracker(), {"1": {"70": {10: 100}}, "2": {"70": {10: 100}}}, end=11000,
                            always_on={"1": {"Minor Force": "Velothi Ur-Mage's Amulet"}},
                            permanent_debuffs={"70": list(pen_crit.TRIAL_DUMMY_DEBUFFS)})
        self.assertEqual([span[2:] for span in crit["spans"]],
                         [[30, "Minor Force 5 of 10, Minor Brittle 10, Elemental Catalyst 15"]])
        self.assertEqual(crit["average"], 30.0)

    def test_two_bosses_and_a_pack_are_weighed_by_the_damage_on_each(self):
        for kind, boss in (("boss", True), ("enemy", False)):
            with self.subTest(kind):
                tracker = pen_crit.new_tracker()
                tracker.record("GAINED", "145977", "71", 1, 10000, kind, source_id="2")
                crit = self._series(tracker, {"1": {"70": {10: 300}, "71": {10: 100}}}, end=11000,
                                    units={**self.GROUP, "70": (kind, None, None), "71": (kind, None, None)})
                self.assertEqual((crit["boss"], crit["spans"]),
                                 (boss, [[0, 1000, 5, "Major Brittle 5 of 20"]]))

    def test_no_series_without_a_group_a_target_or_a_players_hit(self):
        tracker = pen_crit.new_tracker()
        solo = {"1": ("self", None, None), "70": ("boss", None, None)}
        self.assertIsNone(self._series(tracker, {"1": {"70": {10: 100}}}, units=solo))
        self.assertIsNone(self._series(tracker, {"1": {}}, units=self.GROUP))
        self.assertIsNone(self._series(tracker, {"1": {}}))


class TestCritRow(unittest.TestCase):
    """The row the strip draws from the series and the players' figures."""

    GROUP = {"instanced": True, "cap": 18200, "group_size": "large",
             "crit": {"boss": True, "window": [[5000, 20000], [30000, 35000]], "average": 41.4, "highest": 61,
                      "spans": [[5000, 20000, 41, "Major Force 20, Lucent Echoes 11, Minor Brittle 10"],
                                [30000, 35000, 61, "Major Force 20, Lucent Echoes 11, Major Brittle 20, Minor Brittle 10"]]}}

    @staticmethod
    def _source(name, crit, on="player"):
        return {"name": name, "on": on, "pen": 0.0, "crit": crit, "damage_pct": 0}

    def _players(self):
        nightblade = {"static_crit": [35.0, 35.0], "crit_cap": 155, "damage": 1000,
                      "crit_hist": [[41, 600], [70, 400]],
                      "sources": [self._source("Major Force", 20.0), self._source("Minor Brittle", 10.0, "target")]}
        arcanist = {"static_crit": [20.0, 20.0], "crit_cap": 125, "damage": 3000,
                    "crit_hist": [[41, 1000], [55, 1500], [61, 500]],
                    "sources": [self._source("Major Force", 10.0), self._source("Fated Fortune", 9.0),
                                self._source("Minor Brittle", 10.0, "target")]}
        healer = {"static_crit": [0, 0], "crit_cap": 125, "damage": 0, "crit_hist": [], "sources": []}
        return [{"pen_crit": nightblade}, {"pen_crit": arcanist}, {"pen_crit": healer}, {"companion": True}]

    def test_row_shape_and_figures(self):
        row = pen_crit.crit_row(self.GROUP, self._players())
        self.assertEqual((row["name"], row["label"], row["scope"], row["stacks_max"]),
                         ("Crit damage", "Crit damage +41%", "boss", 75))
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["stacks"]) for iv in row["intervals"]],
                         [(5000, 20000, 41), (30000, 35000, 61)])
        self.assertEqual(row["intervals"][0]["parts"], "Major Force 20, Lucent Echoes 11, Minor Brittle 10")
        self.assertEqual((row["average"], row["highest"], row["window"], row["window_ms"], row["drawn_ms"]),
                         (41.4, 61, [[5000, 20000], [30000, 35000]], [5000, 35000], 20000))
        self.assertIn("A full bar is 75 points", row["explain"])
        self.assertIn("Above and Beyond", row["explain"])

    def test_what_each_source_gave_adds_up_to_the_damage_weighted_figure(self):
        row = pen_crit.crit_row(self.GROUP, self._players())
        # Major Force (20 x 1000 + 10 x 3000) / 4000; the Arcanist's own proc is left out
        self.assertEqual(row["sources"], [{"name": "Major Force", "average": 12.5, "full": 20, "damage_pct": 62},
                                          {"name": "Minor Brittle", "average": 10.0, "full": 10, "damage_pct": 100}])
        self.assertEqual(row["weighted"], 22.5)

    def test_the_share_at_the_cap_is_by_each_players_own(self):
        """The Nightblade's 50 + 35 + 70 reaches the 155 of Above and
        Beyond with 400, and 50 + 35 + 41, over 125, does not count; the
        Arcanist's 50 + 20 + 55 is at 125 exactly, where more adds nothing."""
        row = pen_crit.crit_row(self.GROUP, self._players())
        self.assertEqual(row["at_cap_pct"], 60)  # (400 + 1500 + 500) of 4000
        self.assertEqual(row["raised_cap"], {"cap": 155, "players": 1, "damage_pct": 25})
        self.assertIsNone(pen_crit.crit_row(self.GROUP, self._players()[1:])["raised_cap"])

    def test_the_settings_stars_count_towards_the_cap(self):
        row = pen_crit.crit_row(self.GROUP, self._players(), {"backstabber": True})
        self.assertEqual(row["at_cap_pct"], 60)  # +10: 121 is short still
        small = dict(self.GROUP, group_size="small")
        both = pen_crit.crit_row(small, self._players(), {"backstabber": True, "fighting_finesse": True})
        self.assertEqual(both["at_cap_pct"], 85)  # +18: the Arcanist's 41 reaches 129

    def test_a_pack_and_a_group_without_damage_figures(self):
        mobs = dict(self.GROUP, crit=dict(self.GROUP["crit"], boss=False))
        row = pen_crit.crit_row(mobs, [])
        self.assertEqual((row["scope"], row["weighted"], row["at_cap_pct"], row["sources"]), ("mobs", None, None, []))

    def test_nothing_without_the_series(self):
        for group in (None, {}, {"crit": None}, {"instanced": True, "cap": 18200}):
            self.assertIsNone(pen_crit.crit_row(group, self._players()))

    def test_the_rows_figure_is_the_pen_and_crit_tabs(self):
        """Weighed by damage, the row's figure is the players' own averages
        from fight_fields, each by their damage."""
        tracker = pen_crit.new_tracker()
        tracker.record("GAINED", "61747", "1", 1, 10000, "group", source_id="2")
        tracker.record("GAINED", "145977", "70", 1, 11000, "boss", source_id="2")
        units = {"1": ("group", None, None), "2": ("group", None, None), "70": ("boss", None, None)}
        group, players = pen_crit.fight_fields(
            tracker, 10000, 12000, units, {"70": {10: 400, 11: 400}},
            {"1": {"70": {10: 100, 11: 300}}, "2": {"70": {10: 300, 11: 100}}},
            lambda u: u, lambda u: {}, zone="instanced", set_table=SETS)
        row = pen_crit.crit_row(group, [{"pen_crit": own} for own in players.values()])
        self.assertEqual(row["weighted"], 20.0)  # Major Force on half the damage, Major Brittle on half
        self.assertEqual((row["average"], row["label"]), (20.0, "Crit damage +20%"))


class TestEngine(unittest.TestCase):
    """The fields on a fight entry, through the whole engine."""

    def test_a_solo_dungeon_is_known_by_its_zone_id(self):
        lines = [line.replace('1055,"Scalecaller Peak",VETERAN', '1592,"March of Sacrifices",NONE')
                 for line in SESSION]
        self.assertNotEqual(lines, list(SESSION))
        entry = fights(lines)[0]
        # The fixture's boss carries no boss flag: a pack at an instance's 18,200
        self.assertEqual((entry.pen_crit["kind"], entry.pen_crit["cap"], entry.pen_crit["instanced"]),
                         ("solo_dungeon", 18200, True))
        self.assertEqual(entry.pen_crit["armour"]["boss"], False)
        boss = [line.replace(',105634,F,0,0,"Test Boss"', ',105634,T,0,0,"Test Boss"') for line in lines]
        self.assertNotEqual(boss, lines)
        entry = fights(boss)[0]
        armour = entry.pen_crit["armour"]
        self.assertEqual((entry.pen_crit["cap"], armour["estimate"], armour["target"], armour["boss"],
                          armour["final_boss_armour"]),
                         (27300, 27300, "Test Boss", True, 36400))
        self.assertTrue(armour["spans"])
        # The row token reads against the fight's own cap
        totals = pen_crit.player_totals(entry.players[0]["pen_crit"], entry.pen_crit, {})
        self.assertEqual(totals["cap"], 27300)

    def test_the_rewind_and_the_startup_lookback_keep_the_zone_id(self):
        import tempfile

        from esolog_tail import ESOLogAnalyzer, LogFileMonitor
        analyzer = ESOLogAnalyzer()
        analyzer.process_log_entry(analyzer.log_parser.parse_line(
            '1000,ZONE_CHANGED,1592,"March of Sacrifices",NONE'))
        self.assertEqual((analyzer.current_zone, analyzer.current_zone_id, analyzer.current_difficulty),
                         ("March of Sacrifices", "1592", "NONE"))
        # A rewind restores the three together (it restored the name alone before)
        analyzer.current_zone, analyzer.current_zone_id, analyzer.current_difficulty = None, "", None
        self.assertTrue(analyzer._rewind_to_last_zone())
        self.assertEqual((analyzer.current_zone, analyzer.current_zone_id, analyzer.current_difficulty),
                         ("March of Sacrifices", "1592", "NONE"))
        # The startup lookback over a log's tail seeds the id too
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "Encounter.log"
            log.write_text('1,BEGIN_LOG,1759600000000,15,"NA Megaserver","en","eso.live.12.1"\n'
                           '5,ZONE_CHANGED,1055,"March of Sacrifices",VETERAN\n'
                           '9,ZONE_CHANGED,1592,"March of Sacrifices",NONE\n', encoding="utf-8")
            fresh = ESOLogAnalyzer()
            LogFileMonitor(fresh, log)._initialize_zone_history()
            self.assertEqual((fresh.current_zone, fresh.current_zone_id, fresh.current_difficulty),
                             ("March of Sacrifices", "1592", "NONE"))
            self.assertEqual(fresh.zone_history[-1][1:], ("March of Sacrifices", "1592", "NONE"))

    def test_entry_and_player_fields(self):
        lines = list(SESSION)
        extra = [_effect(10000, "GAINED", 61743, _player_state(2), _unit_state(70)),
                 _effect(40000, "FADED", 61743, _player_state(2), _unit_state(70)),
                 _effect(9995, "GAINED", 61747, _player_state(3), _player_state(1))]
        # Keep the log in time order: the effects go in after BEGIN_COMBAT
        begin = next(i for i, line in enumerate(lines) if line.endswith("BEGIN_COMBAT"))
        lines[begin + 1:begin + 1] = extra
        entry = fights(lines)[0]
        self.assertEqual(entry.pen_crit["on"], "enemies")  # the fixture's boss carries no boss flag
        self.assertTrue(entry.pen_crit["instanced"])  # VETERAN zone
        self.assertEqual(entry.pen_crit["group_size"], "small")  # three players
        self.assertFalse(entry.pen_crit["dummy"])
        breach = entry.pen_crit["debuffs"][0]
        self.assertEqual((breach["name"], breach["uptime_pct"]), ("Major Breach", 50))
        self.assertEqual(breach["casters"][0]["name"], "@dualwield")
        players = {p["name"]: p["pen_crit"] for p in entry.players}
        self.assertEqual(players["@brainsnorkel"]["pen_hist"], [[5948, 0.0, 90000]])  # hit at 11 s
        self.assertEqual(players["@brainsnorkel"]["crit_hist"], [[20, 90000]])  # Major Force on 1
        self.assertEqual(players["@brainsnorkel"]["buffs"][0]["name"], "Major Force")
        self.assertEqual(players["@dualwield"]["pen_hist"], [[5948, 0.0, 60000]])  # hit at 21 s
        self.assertEqual(players["@dualwield"]["crit_hist"], [[0, 60000]])
        self.assertEqual(players["anon"]["pen_hist"], [[5948, 0.0, 30000]])  # hit at 31 s, still up
        self.assertEqual(players["anon"]["crit_hist"], [[0, 30000]])  # no Major Force on 3
        self.assertEqual(_by_name(players["@brainsnorkel"], "Aerie's Cry 2 pieces")["pen"], [1487, 1487])
        # Major Force on the one who hit at 11 s, nobody at 21 and 31 s (issue #427)
        self.assertEqual([span[2:] for span in entry.pen_crit["crit"]["spans"]], [[20, "Major Force 20"], [0, ""], [0, ""]])
        row = pen_crit.crit_row(entry.pen_crit, entry.players)
        self.assertEqual((row["scope"], row["weighted"]), ("mobs", 10.0))  # 90,000 of the 180,000

    def test_a_buff_listed_on_the_player_info_line_counts_from_combat_start(self):
        # Lucent Echoes is on @dualwield as combat starts (its id is in their
        # PLAYER_INFO list) and no GAINED line is ever written for it
        lines = [line.replace("PLAYER_INFO,2,[84732,84733,84731,13975],[1,1,1,1]",
                              "PLAYER_INFO,2,[84732,84733,84731,13975,220015],[1,1,1,1,1]")
                 for line in SESSION]
        self.assertNotEqual(lines, list(SESSION))
        entry = fights(lines)[0]
        players = {p["name"]: p["pen_crit"] for p in entry.players}
        self.assertEqual(players["@dualwield"]["buffs"],
                         [{"name": "Lucent Echoes", "crit": 11, "uptime_pct": 100}])
        self.assertEqual(players["@dualwield"]["crit_hist"], [[11, 60000]])
        self.assertEqual(players["@brainsnorkel"]["buffs"], [])

    def test_exploitation_is_read_by_the_logs_own_version(self):
        # On @dualwield as combat starts (PLAYER_INFO) and on @brainsnorkel
        # from a GAINED line: both ways in wait on the session's version
        lines = [line.replace("PLAYER_INFO,2,[84732,84733,84731,13975],[1,1,1,1]",
                              "PLAYER_INFO,2,[84732,84733,84731,13975,62320],[1,1,1,1,1]")
                 for line in SESSION]
        self.assertNotEqual(lines, list(SESSION))
        begin = next(i for i, line in enumerate(lines) if line.endswith("BEGIN_COMBAT"))
        lines.insert(begin + 1, _effect(9995, "GAINED", 62320, _player_state(3), _player_state(1)))
        for version, pen, names in (("12.1", 2974, ["Exploitation"]), ("12.0", 0, [])):
            with self.subTest(version):
                session = [line.replace("eso.live.12.1", f"eso.live.{version}") for line in lines]
                self.assertIn(f"eso.live.{version}", "".join(session))
                entry = fights(session)[0]
                players = {p["name"]: p["pen_crit"] for p in entry.players}
                for name, damage in (("@brainsnorkel", 90000), ("@dualwield", 60000)):
                    self.assertEqual(players[name]["pen_hist"], [[pen, 0.0, damage]])
                    self.assertEqual([b["name"] for b in players[name]["buffs"]], names)
                self.assertEqual(players["anon"]["pen_hist"], [[0, 0.0, 30000]])

    def test_the_trial_dummy_is_known_by_name(self):
        lines = [line.replace('"Scalecaller Peak",VETERAN', '"Elinhir Private Arena",NONE')
                 .replace('"Test Boss"', f'"{pen_crit.TRIAL_DUMMY_NAME}"') for line in SESSION]
        entry = fights(lines)[0]
        self.assertTrue(entry.pen_crit["dummy"])
        self.assertTrue(entry.pen_crit["instanced"])
        self.assertEqual(entry.pen_crit["cap"], 18200)
        rows = {d["name"]: d for d in entry.pen_crit["debuffs"]}
        self.assertEqual(sorted(rows), sorted(pen_crit.TRIAL_DUMMY_DEBUFFS))
        self.assertTrue(all(d["uptime_pct"] == 100 for d in rows.values()))
        self.assertEqual(rows["Roar of Alkosh"]["casters"][0]["via"], "the dummy's own")
        players = {p["name"]: p["pen_crit"] for p in entry.players}
        self.assertEqual(players["@brainsnorkel"]["pen_hist"], [[17030, 0.0, 90000]])
        self.assertEqual(players["@brainsnorkel"]["crit_hist"], [[25, 90000]])

    def test_a_trial_dummys_debuffs_make_a_house_zone_instanced(self):
        lines = [line.replace('"Scalecaller Peak",VETERAN', '"Elinhir Private Arena",NONE') for line in SESSION]
        begin = next(i for i, line in enumerate(lines) if line.endswith("BEGIN_COMBAT"))
        lines.insert(begin + 1, _effect(9995, "GAINED", 120007, _unit_state(70)))
        entry = fights(lines)[0]
        self.assertTrue(entry.pen_crit["dummy"])
        self.assertTrue(entry.pen_crit["instanced"])
        self.assertEqual(entry.pen_crit["cap"], 18200)
        plain = fights([line.replace('"Scalecaller Peak",VETERAN', '"Reaper\'s March",NONE')
                        for line in SESSION])[0]
        self.assertFalse(plain.pen_crit["instanced"])
        self.assertEqual(plain.pen_crit["cap"], 9100)


class TestOakensoulRing(unittest.TestCase):
    """The ring keeps its wearer on one bar, and every figure drawn from
    their own part is of that bar (issue #585), through the whole engine.

    The bar *strong* has a Sharpened staff (1,638 penetration) and five
    Animal Companions skills (25% critical damage), the other bar neither.
    The boss is under Major Breach and Major Brittle and the wearer under
    Major Force, and the ring gives Minor Force: the wearer's critical
    damage is at the 125% cap on the strong bar, and at 100% on the other."""

    ANIMAL = ESOSubclassAnalyzer.SKILL_LINE_ABILITIES["Animal Companions"][:5]
    SKILLS = {"front": "100", "back": "200", "both": "300"}
    STRONG = [str(400 + n) for n in range(5)]
    START = [line.replace("70,MONSTER,F,0,105634,F", "70,MONSTER,F,0,105634,T")
             for line in SESSION[:SESSION.index("9990,BEGIN_COMBAT")] if ",UNIT_ADDED,3," not in line]
    NAMES = {"12345": "Damage Ability", **{n: f"{bar} skill" for bar, n in SKILLS.items()},
             **dict(zip(STRONG, ANIMAL))}

    def _fight(self, at, cast, strong, ring, crushing=False, fights_on=False):
        """The second player casts from the bar *cast* ('both' for a skill
        on either) and hits for as much as the first. *crushing*: both
        staves have a Crushing glyph, the strong bar's Infused in place of
        Sharpened, and the player puts Crusher on the boss. *fights_on*:
        they hit again after the fight's last line."""
        trait, enchant = ("WEAPON_INFUSED", "REDUCE_ARMOR") if crushing else ("WEAPON_SHARPENED", "MAGICKA")
        gear = [_item(slot, "133257", trait if bar == strong else "WEAPON_PRECISE", enchant=enchant)
                for slot, bar in (("MAIN_HAND", "front"), ("BACKUP_MAIN", "back"))]
        if ring:
            gear.append(_item("RING1", "187658", "JEWELRY_ARCANE", "658"))
        gear = "[" + ",".join(f"[{','.join(item)}]" for item in gear) + "]"
        front, back = (",".join([self.SKILLS[bar], self.SKILLS["both"], *(self.STRONG if bar == strong else ())])
                       for bar in ("front", "back"))
        first, second, boss = _player_state(1), _player_state(2), _unit_state(70)
        up = ((61743, boss), (145977, boss), (61747, second))  # Major Breach, Major Brittle, Major Force
        return [f"{at},BEGIN_COMBAT", f"{at + 1},PLAYER_INFO,1,[61257],[1],[],[12345],[12345]",
                f"{at + 1},PLAYER_INFO,2,[61257,86069],[1,1],{gear},[{front}],[{back}]",
                *(_effect(at + 10, "GAINED", ability, first, target) for ability, target in up),
                # A cast has a number of its own in the log
                f"{at + 900},BEGIN_CAST,0,F,{at},{self.SKILLS[cast]},{second},{boss}",
                f"{at + 1000},{HIT.format(dmg=60000, unit=1)}", f"{at + 2000},{HIT.format(dmg=60000, unit=2)}",
                *([_effect(at + 910, "GAINED", 17906, second, boss)] if crushing else []),
                *(_effect(at + 29000, "FADED", ability, first, target) for ability, target in up),
                f"{at + 30000},END_COMBAT",
                *([f"{at + 31000},{HIT.format(dmg=60000, unit=2)}"] if fights_on else [])]

    def _entry(self, *casts, strong, ring=True, start=START, which=-1, **fight):
        """The last entry of a fight for each of *casts*, or *which*."""
        lines = start + [f'2600,ABILITY_INFO,{n},"{name}","/esoui/art/icons/ability_mage_001.dds",F,F'
                         for n, name in self.NAMES.items()]
        for n, cast in enumerate(casts):
            lines = lines + self._fight(10000 + 100000 * n, cast, strong, ring, **fight)
        entries = fights(lines)
        self.assertEqual(len(entries), len(casts))
        return entries[which]

    @staticmethod
    def _second(entry):
        return next(p for p in entry.players if p["unit_id"] == "2")

    def _figures(self, entry):
        """What each reader shows of the second player's own part."""
        import re

        from gui.build_render import render_build_html
        from gui.fight_render import pen_crit_shares, pen_crit_text
        player = self._second(entry)
        totals = pen_crit.player_totals(player["pen_crit"], entry.pen_crit, None)

        def own(stat):
            segments = pen_crit.cap_bar(player["pen_crit"], entry.pen_crit, totals, stat)["segments"]
            return [(s["value"], [part[0] for part in s["parts"]]) for s in segments if s["name"] == "Own"]
        words = re.sub(r"<[^>]+>", " ", render_build_html(entry, "2", part="pen_crit"))
        return {"the row": pen_crit_text(pen_crit_shares(entry, player, None)),
                "the bar against the cap": own("pen") + own("crit"),
                "the group's row": pen_crit.crit_row(entry.pen_crit, entry.players)["at_cap_pct"],
                "the tab": re.findall(r"(?:Own|own|full uptime|Effective) ([\d,]*\d%?)", words),
                "the tab's rows": [name for name in ("Sharpened", "Advanced Species") if name in words]}

    STRONG_BAR = {"the row": "p:7586 cd:125%",
                  "the bar against the cap": [(1638, ["Sharpened"]), (25, ["Advanced Species"])],
                  "the group's row": 50,  # their half of the damage
                  "the tab": ["1,638", "7,586", "7,586", "75%", "125%", "125%"],
                  "the tab's rows": ["Sharpened", "Advanced Species"]}
    OTHER_BAR = {"the row": "p:5948 cd:100%", "the bar against the cap": [], "the group's row": 0,
                 "the tab": ["0", "5,948", "5,948", "50%", "100%", "100%"], "the tab's rows": []}

    def test_every_reader_shows_the_bar_in_use(self):
        for used in ("front", "back"):
            for strong in ("front", "back"):
                with self.subTest(used=used, strong=strong):
                    self.assertEqual(self._figures(self._entry(used, strong=strong)),
                                     self.STRONG_BAR if used == strong else self.OTHER_BAR)

    def test_until_a_cast_has_told_the_bar_it_is_the_front_one(self):
        for strong, casts, expected in (
                ("front", ["both"], self.STRONG_BAR), ("back", ["both"], self.OTHER_BAR),
                # Told in one fight and remembered in the next
                ("front", ["back", "both"], self.OTHER_BAR), ("back", ["back", "both"], self.STRONG_BAR)):
            with self.subTest(strong=strong, casts=casts):
                self.assertEqual(self._figures(self._entry(*casts, strong=strong)), expected)

    def test_a_fight_the_group_fights_on_in_keeps_the_bar(self):
        """Its entry is built a second time, with the later hits, as the
        next fight begins."""
        for strong, figures in (("back", ([1638, 1638], [25.0, 25.0])), ("front", ([0, 0], [0.0, 0.0]))):
            with self.subTest(strong=strong):
                own = self._second(self._entry("back", "front", strong=strong, which=0, fights_on=True))["pen_crit"]
                self.assertEqual(own["damage"], 120000)
                self.assertEqual((own["static_pen"], own["static_crit"], own["only_bar"]), (*figures, "back"))

    def test_the_page_names_the_bar_in_use(self):
        from gui.build_render import render_build_html
        two_bars = "the effective figure uses the front bar"
        for used in ("front", "back"):
            with self.subTest(used=used):
                entry = self._entry(used, strong="front")
                own = self._second(entry)["pen_crit"]
                totals = pen_crit.player_totals(own, entry.pen_crit, None)
                self.assertEqual([pen_crit.cap_bar(own, entry.pen_crit, totals, stat)["bar"]
                                  for stat in ("pen", "crit")], [used] * 2)
                page = render_build_html(entry, "2", part="pen_crit")
                self.assertIn(f"Oakensoul Ring allows no weapon swap, so this player's own figures are of the {used} "
                              "bar alone", page)
                self.assertNotIn(two_bars, page)
        entry = self._entry("back", strong="front", ring=False)
        own = self._second(entry)["pen_crit"]
        self.assertNotIn("only_bar", own)
        totals = pen_crit.player_totals(own, entry.pen_crit, None)
        self.assertEqual(pen_crit.cap_bar(own, entry.pen_crit, totals, "pen")["bar"], "front")
        page = render_build_html(entry, "2", part="pen_crit")
        self.assertIn(two_bars, page)
        self.assertNotIn("Oakensoul", page)

    def test_crusher_is_valued_by_the_glyph_on_the_bar_in_use(self):
        """An Infused staff's glyph takes 2,108 armour and another's 1,622.
        Until a cast has told the bar, the glyph can be on either."""
        infused, precise = 2108, 1622
        for used, strong, ring, value in (
                ("front", "front", True, infused), ("front", "back", True, precise),
                ("back", "back", True, infused), ("back", "front", True, precise),
                ("both", "front", True, infused), ("both", "back", True, infused),
                ("front", "back", False, infused), ("back", "front", False, infused)):
            with self.subTest(used=used, strong=strong, ring=ring):
                entry = self._entry(used, strong=strong, ring=ring, crushing=True)
                crusher = next(row for row in entry.pen_crit["debuffs"] if row["name"] == "Crusher")
                bar = strong if value == infused else used
                self.assertEqual((crusher["pen"], [c["via"] for c in crusher["casters"]]),
                                 (value, [f"{'Infused' if value == infused else 'Precise'} Lightning Staff ({bar} bar)"]))
                self.assertEqual({p["pen_crit"]["pen_hist"][0][0] for p in entry.players}, {5948 + value})

    def test_a_player_the_log_gives_no_name_has_their_own_bar(self):
        start = [line.replace('"Stabby","@dualwield",1002', '"","",0') for line in self.START]
        self.assertNotEqual(start, self.START)
        for strong, expected in (("front", self.OTHER_BAR), ("back", self.STRONG_BAR)):
            with self.subTest(strong=strong):
                self.assertEqual(self._figures(self._entry("back", strong=strong, start=start)), expected)

    def test_without_the_ring_both_bars_are_kept(self):
        for used in ("front", "back"):
            for strong, pen, crit, note in (("front", [1638, 0], [25.0, 0.0], "5/0"),
                                            ("back", [0, 1638], [0.0, 25.0], "0/5")):
                with self.subTest(used=used, strong=strong):
                    own = self._second(self._entry(used, strong=strong, ring=False))["pen_crit"]
                    self.assertEqual((own["static_pen"], own["static_crit"]), (pen, crit))
                    self.assertEqual(_by_name(own, "Advanced Species")["note"],
                                     f"{note} Animal Companions abilities on the bars")


class TestRender(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.entry = fights()[0]

    def _html(self, options, dark=False, unit="1"):
        from gui.build_render import render_build_html
        return render_build_html(self.entry, unit, dark=dark, pen_crit_options=options)

    def test_sections_with_assumed_rows(self):
        options = {"piercing": True, "fighting_finesse": True, "backstabber": False,
                   "force_of_nature": True, "force_of_nature_per_effect": 660, "cap": "auto"}
        for dark in (False, True):
            html = self._html(options, dark)
            self.assertIn("Penetration", html)
            self.assertIn("Critical damage", html)
            self.assertIn("Piercing", html)
            self.assertIn("Fighting Finesse", html)
            self.assertNotIn("Backstabber", html)
            self.assertIn("Force of Nature", html)
            self.assertIn("(assumed)", html)
            self.assertIn("cap 18,200", html)
            self.assertIn("Own 2,187", html)  # Aerie's Cry 1,487 + Piercing 700
            self.assertIn("Base and own 58%", html)  # 50 base + Fighting Finesse
            self.assertIn("Effective", html)
            self.assertIn("skinnycheeks.gg", html)

    def test_nothing_assumed_without_options(self):
        html = self._html(None)
        self.assertNotIn("(assumed)", html)
        self.assertIn("Own 1,487", html)
        self.assertIn("Base and own 50%", html)

    def test_cap_setting_overrides_the_zone(self):
        self.assertIn("cap 9,100", self._html({"cap": 9100}))

    def test_the_effective_line_sits_in_a_framed_row(self):
        # Issue #143: each section's conclusion in a cell of its own with a
        # frame and a bar at the left; the working stays in the plain cell
        import re
        for dark in (False, True):
            html = self._html(None, dark)
            boxes = re.findall(r"<td colspan='3' style='border-style:solid;[^']*"
                               r"border-left-width:3px;[^']*'>(.*?)</td>", html)
            self.assertEqual(len(boxes), 2)
            self.assertTrue(all(box.startswith("<b>Effective ") for box in boxes), boxes)
            self.assertNotIn("Own ", "".join(boxes))
            self.assertNotIn("background-color", "".join(
                re.findall(r"<td colspan='3' style='(border-style:solid;[^']*)'>", html)))

    def _with_buffs(self, buffs, debuffs=(), **figures):
        """The Penetration and the Critical damage tables of a player with
        *buffs*, under *debuffs*; *figures* replace others of theirs."""
        import copy

        from gui.build_render import render_build_html
        entry = copy.deepcopy(self.entry)
        entry.pen_crit = dict(entry.pen_crit, debuffs=list(debuffs))
        entry.players[0]["pen_crit"] = dict(entry.players[0]["pen_crit"], buffs=list(buffs), **figures)
        html = render_build_html(entry, entry.players[0]["unit_id"], part="pen_crit")
        pen, crit = html.split("Critical damage", 1)
        return pen, crit

    def test_a_penetration_buff_is_listed_and_summed_under_penetration(self):
        exploitation = {"name": "Exploitation", "pen": 2974, "uptime_pct": 52}
        force = {"name": "Major Force", "crit": 20, "uptime_pct": 40}
        breach = {"name": "Major Breach", "pen": 5948, "crit": 0, "uptime_pct": 90, "casters": []}
        pen, crit = self._with_buffs([force, exploitation], [breach])
        self.assertIn("Buffs on this player", pen)
        self.assertIn("Exploitation", pen)
        self.assertIn("2,974", pen)
        self.assertIn("52%", pen)
        self.assertNotIn("Major Force", pen)
        # Aerie's Cry 1,487 + Major Breach 5,948 + Exploitation 2,974
        self.assertIn("With every buff and debuff at full uptime 10,409, missing 7,791", pen)
        self.assertIn("Major Force", crit)
        self.assertNotIn("Exploitation", crit)
        self.assertIn("With every buff and debuff at full uptime 70%", crit)

    def test_a_debuff_up_only_while_the_boss_was_away_is_in_the_sum_too(self):
        """Issue #422: its row reads 0% of the time that counts, and the sum
        adds every debuff seen."""
        breach = {"name": "Major Breach", "pen": 5948, "crit": 0, "uptime_pct": 0, "casters": []}
        brittle = {"name": "Minor Brittle", "pen": 0, "crit": 10, "uptime_pct": 0, "casters": []}
        pen, crit = self._with_buffs([{"name": "Major Force", "crit": 20, "uptime_pct": 0}], [breach, brittle])
        self.assertIn("With the group's debuffs at full uptime 7,435", pen)
        self.assertIn("With every buff and debuff at full uptime 60%", crit)

    def test_a_buff_up_only_after_the_fights_end_is_in_the_sum_too(self):
        """Issue #528: its row reads 0% of the fight and has a share of the
        damage, so the effective figure has it, and the sum at full uptime
        is never under that."""
        sources = [{"name": "Major Force", "on": "player", "pen": 0.0, "crit": 16.7, "damage_pct": 83}]
        _pen, crit = self._with_buffs([{"name": "Major Force", "crit": 20, "uptime_pct": 0}], sources=sources,
                                      crit_hist=[[0, 100], [20, 500]], damage=600)
        self.assertIn("0% · 83% of damage", crit)
        self.assertIn("With every buff and debuff at full uptime 70%", crit)
        self.assertIn("Effective 66.7%", crit)

    def test_without_a_buff_of_its_own_neither_table_has_the_group(self):
        breach = {"name": "Major Breach", "pen": 5948, "crit": 0, "uptime_pct": 90, "casters": []}
        pen, crit = self._with_buffs([{"name": "Major Force", "crit": 20, "uptime_pct": 40}], [breach])
        self.assertNotIn("Buffs on this player", pen)
        self.assertIn("With the group's debuffs at full uptime 7,435", pen)
        pen, crit = self._with_buffs([{"name": "Exploitation", "pen": 2974, "uptime_pct": 52}])
        self.assertIn("With every buff and debuff at full uptime 4,461", pen)
        self.assertNotIn("Buffs on this player", crit)
        self.assertNotIn("at full uptime", crit)

    def test_no_damage_measured_is_not_framed(self):
        import copy

        from gui.build_render import NO_DAMAGE_MEASURED, render_build_html
        entry = copy.deepcopy(self.entry)
        entry.pen_crit = dict(entry.pen_crit, debuffs=[])
        for p in entry.players:
            if p.get("pen_crit"):
                p["pen_crit"] = dict(p["pen_crit"], pen_hist=[], crit_hist=[], buffs=[])
        html = render_build_html(entry, "1")
        self.assertIn(NO_DAMAGE_MEASURED, html)
        self.assertNotIn("border-left-width:3px", html)

    def test_no_damage_measured_is_said_whatever_the_group_gave(self):
        # The fight's effects are listed and there is nothing to weigh them
        # by, so there is no effective figure: both tables say why
        from gui.build_render import NO_DAMAGE_MEASURED
        breach = {"name": "Major Breach", "pen": 5948, "crit": 0, "uptime_pct": 90, "casters": []}
        brittle = {"name": "Minor Brittle", "pen": 0, "crit": 10, "uptime_pct": 90, "casters": []}
        exploitation = {"name": "Exploitation", "pen": 2974, "uptime_pct": 52}
        force = {"name": "Major Force", "crit": 20, "uptime_pct": 40}
        for buffs, debuffs in (([exploitation, force], []), ([], [breach, brittle])):
            with self.subTest(buffs=buffs, debuffs=debuffs):
                for table in self._with_buffs(buffs, debuffs, pen_hist=[], crit_hist=[]):
                    self.assertIn("at full uptime", table)
                    self.assertIn(NO_DAMAGE_MEASURED, table)
        for table in self._with_buffs([exploitation, force], [breach, brittle]):
            self.assertNotIn(NO_DAMAGE_MEASURED, table)

    def test_an_old_entry_without_the_fields_renders(self):
        import copy
        entry = copy.deepcopy(self.entry)
        entry.pen_crit = None
        for p in entry.players:
            p.pop("pen_crit", None)
        from gui.build_render import render_build_html
        html = render_build_html(entry, "1", pen_crit_options={"piercing": True})
        self.assertNotIn("Penetration", html)


def _load(script: str):
    path = REPO_ROOT / "scripts" / script
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestSetOffenseGenerator(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.gen = _load("generate_set_offense.py")

    def classify(self, pieces, text, name="A Set"):
        return self.gen.classify_bonus(pieces, text, name)

    def test_flat_lines(self):
        self.assertEqual(self.classify(2, "Adds 34-1487 Offensive Penetration"), {"pieces": 2, "pen": 1487})
        self.assertEqual(self.classify(5, "Gain 100000 Offensive Penetration. Reduce your damage done by 46%."),
                         {"pieces": 5, "pen": 100000})
        self.assertEqual(self.classify(5, "Increases your Critical Damage and Critical Healing by 8%."),
                         {"pieces": 5, "crit": 8})
        self.assertEqual(self.classify(1, "Increases your damage done by 16% but decreases your Critical Damage done by 50%."),
                         {"pieces": 1, "crit": -50})
        titan = self.classify(5, "Adds 2-110 Weapon and Spell Damage and 28-1240 Offensive Penetration. "
                                 "While in combat, this bonus doubles when you are under 75% Health.")
        self.assertEqual((titan["pen"], "doubles" in titan["note"]), (1240, True))

    def test_conditional_lines_are_up_to(self):
        stuhn = self.classify(5, "When you deal damage to an enemy who is Off Balance, your Offensive "
                                 "Penetration is increased by 123-5312 for 10 seconds.")
        self.assertEqual(stuhn["pen_up_to"], 5312)
        self.assertNotIn("pen", stuhn)
        oak = self.classify(5, "Gain 553 Offensive Penetration against enemies for each Major Buff they have active.")
        self.assertEqual(oak["pen_up_to"], 553)
        mora = self.classify(5, "Increase your Critical Damage done by 1% for every Minor Buff active on you, "
                                "up to 12 Critical Damage done.")
        self.assertEqual(mora["crit_up_to"], 12)

    def test_buffs_given_and_provided(self):
        self.assertEqual(self.classify(5, "Gain Minor Force at all times, increasing your Critical Damage by 10%."),
                         {"pieces": 5, "gives": ["Minor Force"]})
        gryphon = self.classify(5, "After dealing direct damage, you gain Minor Force and Minor Expedition "
                                   "for 10 seconds, increasing your Critical Damage done by 10%.")
        self.assertEqual(gryphon["gives_when"], ["Minor Force"])
        self.assertNotIn("gives", gryphon)
        self.assertNotIn("crit_up_to", gryphon)
        self.assertTrue(gryphon["when"].startswith("After dealing"))
        self.assertEqual(self.classify(5, "When you deal Critical Damage you apply Major Breach to the enemy, "
                                          "reducing their Physical and Spell Resistance by 5948 for 4 seconds.",
                                       "Night Mother's Gaze"),
                         {"pieces": 5, "provides": ["Major Breach"]})
        alkosh = self.classify(5, "When you activate a synergy, you send a shockwave that deals 318 Physical "
                                  "Damage. Reduces the Physical and Spell Resistance of any enemy hit by the "
                                  "amount of your Weapon Damage for the duration, up to a maximum of 6000.",
                               "Roar of Alkosh")
        self.assertEqual(alkosh, {"pieces": 5, "provides": ["Roar of Alkosh"]})
        self.assertEqual(self.classify(5, "Increases your damage done against enemies afflicted with Minor Brittle by 2%."), {})
        self.assertEqual(self.classify(2, "Adds 28-1206 Maximum Health"), {})

    def test_committed_table(self):
        path = REPO_ROOT / "data" / "sets" / "offense.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertIn("CC-BY-SA", data["attribution"])
        sets = data["sets"]
        self.assertEqual(sets["286"]["bonuses"], [{"pieces": 5, "pen": 3460}])
        self.assertEqual(sets["694"]["bonuses"][0], {"pieces": 1, "pen": 1650})
        self.assertEqual(sets["694"]["bonuses"][1], {"pieces": 1, "gives": ["Minor Force"]})
        self.assertEqual(sets["430"]["bonuses"][1]["gives_when"], ["Minor Force"])  # Tzogvin's at ten stacks
        self.assertEqual(sets["658"]["bonuses"], [{"pieces": 1, "gives": ["Minor Force"]}])  # Oakensoul
        self.assertEqual(sets["640"]["bonuses"], [{"pieces": 5, "crit": 8}])
        self.assertEqual(sets["232"]["bonuses"], [{"pieces": 5, "provides": ["Roar of Alkosh"]}])
        self.assertEqual(sets["51"]["bonuses"], [{"pieces": 5, "provides": ["Major Breach"]}])
        self.assertEqual(sets["266"]["bonuses"], [{"pieces": 1, "pen": 1487}])  # Kra'gh
        self.assertEqual(sets["520"]["bonuses"], [{"pieces": 1, "crit": -50}])  # Malacath
        flat = [b["pen"] for s in sets.values() for b in s["bonuses"] if "pen" in b]
        self.assertGreater(flat.count(1487), 50)
        self.assertEqual(pen_crit.set_offense_table()["286"]["name"], "Spriggan's Thorns")


CAP_PLAYER = {"static_pen": [1000, 1000], "static_crit": [10.0, 10.0], "crit_cap": 125,
              "pen_hist": [[5948, 0.0, 100], [0, 0.0, 100]], "crit_hist": [[30, 100], [0, 100]]}
CAP_FIGHT = {"instanced": True, "cap": 18200}
CAP_OPTIONS = {"piercing": True, "fighting_finesse": True, "backstabber": False}


class TestCapShares(unittest.TestCase):

    def test_shares_of_each_cap(self):
        shares = pen_crit.cap_shares(CAP_PLAYER, CAP_FIGHT, CAP_OPTIONS)
        # pen: (1000 + 700 + 5948) * 100 + 1700 * 100 over 200 = 4674 of 18200
        self.assertEqual(shares["pen_pct"], 26)
        self.assertAlmostEqual(shares["pen"], 4674)
        self.assertEqual(shares["pen_cap"], 18200)
        # crit: 50 + 10 + 8 = 68 own; (98 + 68) / 2 = 83 of 125
        self.assertEqual(shares["crit_pct"], 66)
        self.assertAlmostEqual(shares["crit"], 83)
        self.assertEqual(shares["crit_cap"], 125)
        self.assertEqual(shares["pen_over_pct"], 0)

    def test_without_options_nothing_is_assumed(self):
        shares = pen_crit.cap_shares(CAP_PLAYER, CAP_FIGHT, None)
        self.assertAlmostEqual(shares["pen"], 3974)
        self.assertAlmostEqual(shares["crit"], 75)

    def test_capped_seconds_never_pass_the_cap(self):
        player = dict(CAP_PLAYER, static_pen=[20000, 20000], static_crit=[90.0, 90.0])
        shares = pen_crit.cap_shares(player, CAP_FIGHT, None)
        self.assertEqual((shares["pen_pct"], shares["crit_pct"]), (100, 100))
        self.assertEqual(shares["pen_over_pct"], 100)

    def test_nothing_to_weigh(self):
        self.assertIsNone(pen_crit.cap_shares(dict(CAP_PLAYER, pen_hist=[], crit_hist=[]), CAP_FIGHT, None))
        self.assertIsNone(pen_crit.cap_shares(None, None, None))
        self.assertIsNone(pen_crit.cap_shares({}, {}, {"piercing": True}))


ROW_OPTIONS = {"piercing": True, "fighting_finesse": True}


class TestRowToken(unittest.TestCase):
    """The 'pen 99% · crit 94%' token on a player's row (fight_render)."""

    @classmethod
    def setUpClass(cls):
        cls.entry = fights()[0]

    def test_token_in_both_views_and_the_copy(self):
        from gui.fight_render import pen_crit_href, render_html, render_plain_text
        for detailed in (False, True):
            html = render_html(self.entry, detailed=detailed, pen_crit_options=ROW_OPTIONS)
            # @brainsnorkel: Aerie's Cry 1,487 + Piercing 700; 50 + Fighting Finesse 8
            self.assertIn(f'<a href="{pen_crit_href("1")}" style="text-decoration:none;color:#5f6368">'
                          'p:2187 cd:58%</a>', html)
            self.assertIn(pen_crit_href("2"), html)
        text = render_plain_text(self.entry, pen_crit_options=ROW_OPTIONS)
        self.assertIn("@brainsnorkel Warden — 90.0k (50.0%) · p:2187 cd:58%", text)
        plain = render_plain_text(self.entry)
        self.assertIn("· p:1487 cd:50%", plain)  # nothing assumed: 1,487 and the base 50

    def test_no_token_without_figures(self):
        import copy

        from gui.fight_render import PEN_CRIT_HREF, render_html, render_plain_text
        entry = copy.deepcopy(self.entry)
        for p in entry.players:
            p.pop("pen_crit", None)
        entry.pen_crit = None
        self.assertNotIn(PEN_CRIT_HREF, render_html(entry, detailed=False, pen_crit_options=ROW_OPTIONS))
        self.assertNotIn("p:", render_plain_text(entry, pen_crit_options=ROW_OPTIONS))
        # A player with figures but no damage has no token either
        entry = copy.deepcopy(self.entry)
        entry.players[0]["pen_crit"]["pen_hist"] = []
        entry.players[0]["pen_crit"]["crit_hist"] = []
        html = render_html(entry, detailed=False, pen_crit_options=ROW_OPTIONS)
        self.assertNotIn(f"{PEN_CRIT_HREF}1\"", html)
        self.assertIn(f"{PEN_CRIT_HREF}2\"", html)

    def test_tooltips_carry_the_figures(self):
        from gui.fight_render import pen_crit_href, pen_crit_tooltips
        tips = pen_crit_tooltips(self.entry, ROW_OPTIONS)
        self.assertEqual(set(tips), {pen_crit_href("1"), pen_crit_href("2"), pen_crit_href("3")})
        tip = tips[pen_crit_href("1")]
        self.assertIn("Effective penetration 2,187 of 18,200 (12% of the cap)", tip)
        self.assertIn("Effective critical damage 58.0% of 125% (46% of the cap)", tip)
        self.assertIn("Click for every source", tip)

    def test_a_click_asks_for_the_sections(self):
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest("PySide6 not installed")
        QApplication.instance() or QApplication([])
        from gui.fight_render import pen_crit_href
        from gui.fight_view import FightView
        view = FightView()
        try:
            asked = []
            view.pen_crit_requested.connect(asked.append)
            view.anchorClicked.emit(QUrl(pen_crit_href("7")))
            self.assertEqual(asked, ["7"])
        finally:
            view.deleteLater()


if __name__ == "__main__":
    unittest.main()
