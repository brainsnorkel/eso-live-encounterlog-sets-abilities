#!/usr/bin/env python3
"""The group's healing and shields by who gave them (healing_sources): whose
shield absorbed a hit, read from the effect line that put the shield on the
player, and a fight's heals and absorbs added up by source for the Healing
tab."""

import unittest

from damage_kinds import TakenTally
from healing_sources import UNKNOWN_CASTER, EffectCasters, summary
from tests.unit.test_companions import _companion, _companion_added
from tests.unit.test_healing_done import (
    COMPANION_HEAL,
    HOT_B,
    INFOS,
    PET,
    PET_HEAL,
    STRANGER,
    _row,
    heal,
)
from tests.unit.test_hits_before_line import BASE, Engine, _player, boss, fight, hit

BARRIER = 80001      # a group shield
WARD = 80002         # a shield a player keeps on themselves
PET_WARD = 80003
SHIELD_INFOS = [
    f'2600,ABILITY_INFO,{BARRIER},"Reviving Barrier","/esoui/art/icons/ability_ava_006_b.dds",F,T',
    f'2600,ABILITY_INFO,{WARD},"Hardened Ward","/esoui/art/icons/ability_ward_001.dds",F,T',
    f'2600,ABILITY_INFO,{PET_WARD},"Pet Ward","/esoui/art/icons/ability_ward_002.dds",F,T',
]
BITE = 81000         # the boss's attack
NOBODY = ("", "", "")  # caster_of with no caster kept


def effect(ts, change, ability, source, target="*"):
    """*source* puts *ability*'s effect on *target* (unit states; '*' for
    themselves), or it fades."""
    return f"{ts},EFFECT_CHANGED,{change},1,{ts},{ability},{source},{target}"


def absorb(ts, target, amount, ability=BARRIER, attacker=None):
    """A shield of *ability* absorbs *amount* of the boss's hit on *target*:
    the attacker is the line's source, the shield its ability."""
    return (f"{ts},COMBAT_EVENT,DAMAGE_SHIELDED,GENERIC,0,{amount},0,{ts},{ability},"
            f"{attacker or boss()},{target}")


def _fight(*lines, accrue=False, before=()):
    engine = Engine(BASE + INFOS + SHIELD_INFOS + list(before))
    engine.analyzer.companion_accrual = accrue
    return engine.feed(fight(10000, 40000, hit(11000, 1, 10000, boss(990000)), *lines)).fights[-1]


def _source(entry, unit_id):
    return next((s for s in entry.healing["sources"] if s["id"] == unit_id), None)


class TestEffectCasters(unittest.TestCase):

    def test_the_last_caster_of_an_ability_on_a_target_is_kept(self):
        casters = EffectCasters()
        casters.note("1", "80001", "2")
        casters.note("3", "80001", "2")
        casters.note("1", "80002", "1")
        self.assertEqual(casters.caster_of("1", "80001"), ("2", "", ""))
        self.assertEqual(casters.caster_of("1", "80002"), ("1", "", ""))
        casters.note("1", "80001", "3")  # a later cast by another player
        self.assertEqual(casters.caster_of("1", "80001"), ("3", "", ""))
        self.assertEqual(casters.caster_of("3", "80001"), ("2", "", ""))

    def test_a_pet_is_kept_with_the_owner_it_had_as_it_cast(self):
        casters = EffectCasters()
        casters.note("1", "80003", "90", "2")
        casters.note("1", "80004", "23", "2", "2:9353")
        self.assertEqual(casters.caster_of("1", "80003"), ("90", "2", ""))
        self.assertEqual(casters.caster_of("1", "80004"), ("23", "2", "2:9353"))
        casters.note("1", "80003", "3")  # a player's cast of it since
        self.assertEqual(casters.caster_of("1", "80003"), ("3", "", ""))

    def test_nothing_known_is_no_caster(self):
        casters = EffectCasters()
        self.assertEqual(casters.caster_of("1", "80001"), NOBODY)
        casters.note("1", "80001", "2")
        self.assertEqual(casters.caster_of("1", "80002"), NOBODY)
        casters.reset()
        self.assertEqual(casters.caster_of("1", "80001"), NOBODY)

    def test_past_the_most_targets_the_longest_kept_half_goes(self):
        casters = EffectCasters()
        casters.MOST_TARGETS = 4
        for target in "abcd":
            casters.note(target, "80001", "2")
        casters.note("e", "80001", "2")
        self.assertEqual([casters.caster_of(t, "80001")[0] for t in "abcde"],
                         ["", "", "2", "2", "2"])

    def test_a_trim_leaves_the_targets_it_is_told_to_keep(self):
        # The group is seen first in a zone, so it is the longest kept: a
        # city's passers-by must not push its casters out (review of #280)
        casters = EffectCasters(keep=lambda target: target == "a")
        casters.MOST_TARGETS = 4
        for target in "abcd":
            casters.note(target, "80001", "2")
        casters.note("a", "80002", "3")   # noted again: still the first kept
        casters.note("e", "80001", "2")
        self.assertEqual([casters.caster_of(t, "80001")[0] for t in "abcde"],
                         ["2", "", "", "2", "2"])
        self.assertEqual(casters.caster_of("a", "80002"), ("3", "", ""))


class TestShieldsThroughTheEngine(unittest.TestCase):

    def test_an_absorb_is_its_casters_by_ability_on_others_and_on_themselves(self):
        entry = _fight(
            effect(11500, "GAINED", BARRIER, _player(2), _player(1)),
            effect(11500, "GAINED", BARRIER, _player(2), _player(3)),
            effect(11500, "GAINED", BARRIER, _player(2)),          # on the caster
            effect(11600, "GAINED", WARD, _player(3)),
            absorb(12000, _player(1), 3000),
            absorb(12500, _player(3), 1500),
            absorb(13000, _player(2), 700),
            absorb(13500, _player(3), 400, WARD))
        healing = entry.healing
        self.assertEqual((healing["absorbed"], healing["shield_hits"]), (5600, 4))
        caster = _source(entry, "2")
        self.assertEqual(caster["shield"], {"absorbed": 4500, "hits": 2})
        self.assertEqual(caster["own_shield"], {"absorbed": 700, "hits": 1})
        self.assertEqual(_source(entry, "3")["own_shield"], {"absorbed": 400, "hits": 1})
        self.assertEqual(_source(entry, "3")["shield"]["absorbed"], 0)
        self.assertEqual([(s["name"], s["absorbed"], s["hits"], s["by"])
                          for s in healing["shields"]],
                         [("Reviving Barrier", 5200, 3, [["2", 5200]]),
                          ("Hardened Ward", 400, 1, [["3", 400]])])
        self.assertEqual(healing["outside"]["unknown"], 0)
        # The receiver's total, as the Damage taken tab has it, is unchanged
        self.assertEqual(_row(entry, "1")["taken"]["absorbed"], 3000)

    def test_a_refresh_by_another_player_makes_the_later_caster_the_shields(self):
        entry = _fight(
            effect(11500, "GAINED", BARRIER, _player(2), _player(1)),
            absorb(12000, _player(1), 1000),
            effect(12500, "UPDATED", BARRIER, _player(3), _player(1)),
            absorb(13000, _player(1), 2000))
        self.assertEqual(_source(entry, "2")["shield"]["absorbed"], 1000)
        self.assertEqual(_source(entry, "3")["shield"]["absorbed"], 2000)

    def test_an_absorb_just_after_the_shield_faded_is_still_its_casters(self):
        entry = _fight(
            effect(11500, "GAINED", BARRIER, _player(2), _player(1)),
            effect(12000, "FADED", BARRIER, _player(2), _player(1)),
            absorb(12000, _player(1), 900))
        self.assertEqual(_source(entry, "2")["shield"]["absorbed"], 900)

    def test_a_shield_cast_before_the_pull_is_its_casters(self):
        entry = _fight(absorb(12000, _player(1), 900),
                       before=[effect(8000, "GAINED", BARRIER, _player(2), _player(1))])
        self.assertEqual(_source(entry, "2")["shield"]["absorbed"], 900)

    def test_a_shield_no_effect_line_named_is_kept_as_unknown(self):
        entry = _fight(absorb(12000, _player(1), 800))
        healing = entry.healing
        self.assertEqual(healing["absorbed"], 800)
        self.assertEqual(healing["outside"]["unknown"], 800)
        self.assertEqual(healing["outside"]["shield"], {"absorbed": 800, "hits": 1})
        self.assertEqual(healing["sources"], [])
        self.assertEqual(healing["shields"][0]["by"], [["", 800]])

    def test_a_pets_shield_is_its_owners(self):
        entry = _fight(effect(11500, "GAINED", PET_WARD, PET, _player(2)),
                       effect(11500, "GAINED", PET_WARD, PET, _player(1)),
                       absorb(12000, _player(2), 600, PET_WARD),
                       absorb(12500, _player(1), 250, PET_WARD))
        owner = _source(entry, "1")
        self.assertEqual((owner["shield"]["absorbed"], owner["own_shield"]["absorbed"]), (600, 250))
        self.assertEqual([(s["name"], s["via"], s["absorbed"], s["by"])
                          for s in entry.healing["shields"]],
                         [("Pet Ward", "pet", 850, [["1", 850]])])

    def test_a_pets_shield_that_outlasts_the_pet_is_still_its_owners(self):
        # The pet leaves the log with its ward still up: the owner it had
        # as it cast is the one credited (review of #280)
        entry = _fight(effect(11500, "GAINED", PET_WARD, PET, _player(2)),
                       "11800,UNIT_REMOVED,90",
                       absorb(12000, _player(2), 600, PET_WARD))
        self.assertEqual(_source(entry, "1")["shield"]["absorbed"], 600)
        self.assertEqual(entry.healing["outside"]["shield"]["absorbed"], 0)
        self.assertEqual([(s["via"], s["by"]) for s in entry.healing["shields"]],
                         [("pet", [["1", 600]])])

    def test_a_new_zone_forgets_the_casters(self):
        engine = Engine(BASE + INFOS + SHIELD_INFOS)
        engine.feed([effect(8000, "GAINED", BARRIER, _player(2), _player(1))])
        self.assertEqual(engine.analyzer.effect_casters.caster_of("1", str(BARRIER))[0], "2")
        engine.feed(['9000,ZONE_CHANGED,1196,"Sunspire",VETERAN'])
        self.assertEqual(engine.analyzer.effect_casters.caster_of("1", str(BARRIER)), NOBODY)

    def test_an_effect_on_a_monster_is_not_kept(self):
        engine = Engine(BASE + INFOS + SHIELD_INFOS)
        engine.feed([effect(8000, "GAINED", BARRIER, _player(2), boss())])
        self.assertEqual(engine.analyzer.effect_casters.caster_of("70", str(BARRIER)), NOBODY)

    def test_the_groups_casters_are_the_ones_a_trim_keeps(self):
        # The engine's own rule for the trim: the logging player and the
        # players grouped with them, not a passer-by
        passer = ('2000,UNIT_ADDED,5,PLAYER,F,5,0,F,6,3,"Passer By","@passer",1005,50,122,0,'
                  'PLAYER_ALLY,F')
        engine = Engine(BASE + INFOS + SHIELD_INFOS + [passer])
        engine.feed([effect(8000, "GAINED", BARRIER, _player(2), _player(1))])
        kept = engine.analyzer.effect_casters._keep
        self.assertEqual([kept(unit) for unit in ("1", "2", "5", "70", "90")],
                         [True, True, False, False, False])


class TestHealsBySource(unittest.TestCase):

    def test_a_rows_heals_on_others_are_the_rows_figure_and_its_own_apart(self):
        entry = _fight(
            heal(12000, _player(2), _player(1), 5000, 1000),
            heal(13000, _player(2), _player(3), 2000, 0, "HOT_TICK", HOT_B),
            heal(14000, _player(2), _player(1), 0, 3000, "HOT_TICK", HOT_B),
            heal(15000, _player(2), _player(2), 4000, 500),
            heal(16000, _player(3), _player(3), 300))
        healing = entry.healing
        self.assertEqual((healing["landed"], healing["overheal"], healing["hits"]),
                         (11300, 4500, 5))
        self.assertEqual((healing["hot"], healing["direct"]), (2000, 9300))
        healer = _source(entry, "2")
        self.assertEqual(healer["heal"], {"landed": 7000, "overheal": 4000, "hits": 3,
                                          "hot": 2000, "direct": 5000})
        self.assertEqual((healer["own_heal"]["landed"], healer["own_heal"]["overheal"]), (4000, 500))
        # The engine's healing to others on the row, the same heals
        self.assertEqual(healer["heal"]["landed"], _row(entry, "2")["healing"])
        self.assertEqual([s["id"] for s in healing["sources"]], ["2", "3"])
        # An ability's row is all its heals, on its caster or not
        self.assertEqual([(a["name"], a["landed"], a["overheal"], a["hits"], a["by"])
                          for a in healing["abilities"]],
                         [("Mending Light", 9300, 1500, 3, [["2", 9000], ["3", 300]]),
                          ("Soothing Rain", 2000, 3000, 2, [["2", 2000]])])
        self.assertNotIn("own", healing["abilities"][0])

    def test_the_sources_are_ranked_by_healing_done_their_own_heals_in_it(self):
        # Issue #275: the figure is the heals on others and on themselves
        entry = _fight(heal(12000, _player(2), _player(1), 5000),
                       heal(13000, _player(3), _player(3), 9000),
                       heal(14000, _player(1), _player(2), 5000),
                       heal(15000, _player(1), _player(1), 100))
        self.assertEqual([s["id"] for s in entry.healing["sources"]], ["3", "1", "2"])

    def test_with_equal_healing_the_larger_shields_rank_first(self):
        entry = _fight(heal(12000, _player(2), _player(1), 5000),
                       heal(13000, _player(3), _player(1), 5000),
                       absorb(14000, _player(1), 800),
                       before=[effect(8000, "GAINED", BARRIER, _player(3), _player(1))])
        self.assertEqual([s["id"] for s in entry.healing["sources"]], ["3", "2"])

    def test_a_pets_heals_are_its_owners(self):
        entry = _fight(heal(12000, PET, _player(2), 1500, ability=PET_HEAL),
                       heal(13000, PET, _player(1), 500, ability=PET_HEAL))
        owner = _source(entry, "1")
        self.assertEqual((owner["heal"]["landed"], owner["own_heal"]["landed"]), (1500, 500))
        self.assertEqual([(a["name"], a["via"], a["landed"], a["by"])
                          for a in entry.healing["abilities"]],
                         [("Pet Salve", "pet", 2000, [["1", 2000]])])

    def test_a_companions_heals_are_its_own_rows_unless_accrued_to_its_owner(self):
        lines = (heal(12000, _companion(95), _player(2), 2500, ability=COMPANION_HEAL),
                 heal(13000, _companion(95), _player(1), 800, ability=COMPANION_HEAL))
        before = [_companion_added(3000, 95, 1)]
        entry = _fight(*lines, before=before)
        companion = next(p for p in entry.players if p.get("companion"))
        source = _source(entry, companion["unit_id"])
        # Its owner counts as another player, as on its row
        self.assertEqual(source["heal"]["landed"], companion["healing"])
        self.assertEqual((source["heal"]["landed"], source["own_heal"]["landed"]), (3300, 0))
        self.assertIsNone(_source(entry, "1"))
        # Accrued: the owner's, its heal on the owner the owner's own, and
        # each heal counted once
        entry = _fight(*lines, before=before, accrue=True)
        owner = _source(entry, "1")
        self.assertEqual((owner["heal"]["landed"], owner["own_heal"]["landed"]), (2500, 800))
        self.assertEqual(owner["heal"]["landed"], _row(entry, "1")["healing"])
        self.assertEqual([s["id"] for s in entry.healing["sources"]], ["1"])
        self.assertEqual(entry.healing["landed"], 3300)
        self.assertEqual([a["via"] for a in entry.healing["abilities"]], ["companion"])

    def test_a_source_with_no_row_is_outside_and_the_whole_adds_up(self):
        entry = _fight(heal(12000, _player(4), _player(1), 1000, 200),   # no row of the fight's
                       heal(13000, _player(2), _player(4), 600),         # on a player with no row
                       heal(14000, boss(), _player(1), 50),
                       before=[STRANGER])
        healing = entry.healing
        self.assertEqual(healing["outside"]["heal"]["landed"], 1050)
        self.assertEqual(healing["outside"]["heal"]["overheal"], 200)
        self.assertEqual(_source(entry, "2")["heal"]["landed"], 600)
        self.assertEqual(healing["landed"], 1650)
        given = sum(s["heal"]["landed"] + s["own_heal"]["landed"] for s in healing["sources"])
        self.assertEqual(given + healing["outside"]["heal"]["landed"]
                         + healing["outside"]["own_heal"]["landed"], healing["landed"])
        self.assertEqual(healing["abilities"][0]["by"], [["", 1050], ["2", 600]])

    def test_a_stranger_counts_only_for_what_they_gave_the_group(self):
        # A player the log shows who is not grouped with the logging player
        # (the line's last field), as in any zone that is not an instance
        passer = ('2000,UNIT_ADDED,5,PLAYER,F,5,0,F,6,3,"Passer By","@passer",1005,50,122,0,'
                  'PLAYER_ALLY,F')
        entry = _fight(heal(12000, _player(5), _player(5), 900, 300),   # on themselves: nobody's
                       heal(13000, _player(5), _player(1), 70),         # on the group: outside
                       heal(14000, _player(2), _player(5), 30),         # a row's heal counts anywhere
                       effect(11500, "GAINED", WARD, _player(5)),
                       effect(11500, "GAINED", BARRIER, _player(5), _player(1)),
                       absorb(15000, _player(5), 800, WARD),            # their own ward: nobody's
                       absorb(15500, _player(1), 60),                   # their barrier on the group
                       absorb(16000, _player(5), 40, PET_WARD),         # no caster known, on a stranger
                       before=[passer])
        healing = entry.healing
        self.assertEqual((healing["landed"], healing["overheal"], healing["absorbed"]), (100, 0, 60))
        self.assertEqual(healing["outside"]["heal"]["landed"], 70)
        self.assertEqual(healing["outside"]["own_heal"]["landed"], 0)
        self.assertEqual(healing["outside"]["shield"]["absorbed"], 60)
        self.assertEqual(healing["outside"]["unknown"], 0)
        self.assertEqual(_source(entry, "2")["heal"]["landed"], 30)
        self.assertEqual(_source(entry, "2")["heal"]["landed"], _row(entry, "2")["healing"])
        self.assertEqual([(a["landed"], a["by"]) for a in healing["abilities"]],
                         [(100, [["", 70], ["2", 30]])])
        self.assertEqual([s["name"] for s in healing["shields"]], ["Reviving Barrier"])

    def test_a_grouped_player_with_no_row_is_healed_as_one_of_the_group(self):
        # STRANGER is grouped (the line ends T) and their build never comes
        entry = _fight(heal(12000, _player(4), _player(4), 500), before=[STRANGER])
        self.assertEqual(entry.healing["landed"], 500)
        self.assertEqual(entry.healing["outside"]["own_heal"]["landed"], 500)

    def test_a_fight_with_no_heal_or_shield_has_an_empty_summary(self):
        healing = _fight().healing
        self.assertEqual((healing["landed"], healing["absorbed"]), (0, 0))
        self.assertEqual((healing["sources"], healing["abilities"], healing["shields"]),
                         ([], [], []))


class TestSummaryOfTallies(unittest.TestCase):
    """summary() on tallies made by hand."""

    @staticmethod
    def _tallies():
        first, second = TakenTally(), TakenTally()
        first.note_other("HEAL", 100, 10, source_id="2", ability_id="7")
        first.note_other("HEAL", 40, 0, source_id="1", ability_id="8", self_source=True)
        first.note_shield(30, "2", "9")
        first.note_shield(5, UNKNOWN_CASTER, "9")
        second.note_shield(20, "2", "9", self_source=True)
        return {"1": first, "2": second}

    def _summary(self, rows=("1", "2")):
        return summary(self._tallies(), rows, lambda unit: unit, lambda a: f"A{a}", lambda a: "")

    def test_totals_sources_and_the_unknown_caster(self):
        healing = self._summary()
        self.assertEqual((healing["landed"], healing["overheal"], healing["absorbed"],
                          healing["shield_hits"]), (140, 10, 55, 3))
        self.assertEqual([s["id"] for s in healing["sources"]], ["2", "1"])
        second = healing["sources"][0]
        self.assertEqual((second["heal"]["landed"], second["shield"]["absorbed"],
                          second["own_shield"]["absorbed"]), (100, 30, 20))
        self.assertEqual(healing["outside"]["unknown"], 5)
        self.assertNotIn("id", healing["outside"])
        self.assertEqual([(s["name"], s["absorbed"], s["by"]) for s in healing["shields"]],
                         [("A9", 55, [["2", 50], ["", 5]])])

    def test_a_row_not_listed_is_outside(self):
        healing = self._summary(rows=("1",))
        self.assertEqual([s["id"] for s in healing["sources"]], ["1"])
        self.assertEqual(healing["outside"]["heal"]["landed"], 100)
        # On themselves or not, a source outside is one sum
        self.assertEqual(healing["outside"]["shield"]["absorbed"]
                         + healing["outside"]["own_shield"]["absorbed"], 55)


if __name__ == "__main__":
    unittest.main()
