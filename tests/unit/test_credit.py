"""Credited DPS (src/credit.py, issue #576): what a player's buffs and
debuffs added to the others' hits on the bosses."""

import functools
import os
import random
import sys
import unittest
from math import exp, log
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

import credit
import credit_table
from app_config import DEFAULTS
from credit import BY_SHARED_ID, NAMED, REPLACED, REPLACED_SHARED, Attacker, Stand
from credit_table import EFFECTS, INDEX, SET, SKILL, Source
from damage_stats import FightDamage
from effect_rules import EffectTracker
from tests.unit.test_hits_before_line import (
    TRASH_FIGHT,
    Engine,
    _player,
    _unit,
    boss,
    fight,
    hit,
)

TANK, HEALER, DD, DD2 = "1", "2", "3", "4"
BOSS = "70"
STAFF = "166198"  # an item id of the game's


class TestCriticalShare(unittest.TestCase):

    def test_the_critical_damage_on_the_bosses_is_kept(self):
        fight = FightDamage()
        for result, damage, on_boss in (("DAMAGE", 100, True), ("CRITICAL_DAMAGE", 250, True),
                                        ("DOT_TICK_CRITICAL", 50, True), ("DOT_TICK", 30, True),
                                        ("DAMAGE_SHIELDED", 7, True), ("CRITICAL_DAMAGE", 1000, False)):
            fight.note("1", 5000, damage, result, "9", False, "70" if on_boss else "71", on_boss)
        self.assertEqual((fight.player("1").boss_damage, fight.player("1").boss_crit_damage), (437, 300))
        self.assertEqual(fight.player("2").boss_crit_damage, 0)


def up(effect, caster, start=0, end=10, source=None, rank=NAMED):
    """A copy of *effect* that stood from *start* to *end*, in seconds."""
    return Stand(INDEX[effect], 1000 * start, 1000 * end, caster, source or Source(effect, SET), rank)


def share(on_boss=(), on_player=(), damage=None, figures=None, first=(TANK, HEALER), **more):
    """share_out of ten seconds of 100 damage each by one damage dealer with
    no penetration and nothing over the base critical damage, unless told."""
    damage = damage or {DD: {BOSS: dict.fromkeys(range(10), 100)}}
    figures = figures or {}
    return credit.share_out(
        damage, {DD: list(on_player)}, {BOSS: list(on_boss)},
        {who: figures.get(who, Attacker(0, 50, 125, 0.5)) for who in damage}, frozenset(first), **more)


def armour_factor(left):
    """What reaches a target with *left* resistance."""
    return 1 - left / 50000


BREACH = armour_factor(18200 - 5948) / armour_factor(18200)


class TestTheRules(unittest.TestCase):
    """The four rules of issue #572, on made-up copies."""

    def assertGiven(self, shares, **want):
        got = {source.name: part.credit for (_who, source), part in shares.parts.items()}
        for name, value in want.items():
            self.assertAlmostEqual(got.pop(name.replace("_", " ")), value, places=6, msg=name)
        self.assertEqual({name: value for name, value in got.items() if abs(value) > 1e-9}, {})

    def test_what_a_player_brings_to_their_own_hits_is_theirs(self):
        shares = share([up("Major Breach", DD)], [up("Major Slayer", DD)])
        self.assertAlmostEqual(shares.own[DD], 1000)
        self.assertGiven(shares)
        # and a tank's copy of the same debuff adds nothing to those hits
        shares = share([up("Major Breach", DD), up("Major Breach", TANK, source=Source("Pierce Armor", SKILL))])
        self.assertAlmostEqual(shares.own[DD], 1000)
        self.assertGiven(shares)

    def test_the_rest_is_split_by_the_size_of_each_effect(self):
        shares = share([up("Major Breach", TANK)], [up("Major Slayer", HEALER)])
        slayer = EFFECTS[INDEX["Major Slayer"]].value
        gain = 1000 * (1 - 1 / (BREACH * slayer))
        self.assertAlmostEqual(shares.own[DD], 1000 - gain)
        self.assertGiven(shares, Major_Breach=gain * log(BREACH) / log(BREACH * slayer),
                         Major_Slayer=gain * log(slayer) / log(BREACH * slayer))

    def test_a_small_group_has_factors_of_its_own(self):
        slayer = EFFECTS[INDEX["Major Slayer"]]
        self.assertNotEqual(slayer.value, slayer.small)
        self.assertGiven(share((), [up("Major Slayer", HEALER)], large=False),
                         Major_Slayer=1000 * (1 - 1 / slayer.small))

    def test_inside_one_part_of_the_formula_it_is_split_by_points(self):
        shares = share([up("Major Breach", TANK), up("Minor Breach", HEALER)])
        gain = 1000 * (1 - armour_factor(18200) / armour_factor(18200 - 5948 - 2974))
        self.assertGiven(shares, Major_Breach=gain * 2 / 3, Minor_Breach=gain / 3)
        shares = share([up("Major Vulnerability", TANK), up("Minor Vulnerability", HEALER)])
        gain = 1000 * (1 - 1 / 1.15)
        self.assertGiven(shares, Major_Vulnerability=gain * 2 / 3, Minor_Vulnerability=gain / 3)

    def test_armour_runs_out_for_the_damage_dealers_first(self):
        # 4,000 of armour are left after the attacker's own 14,200
        figures = {DD: Attacker(14200, 50, 125, 0.5)}
        shares = share([up("Major Breach", DD2), up("Minor Breach", TANK)], figures=figures)
        before, tanks, after = (armour_factor(left) for left in (4000, 4000 - 2974, 0))
        scale = 1000 * (1 - before / after) / log(after / before)
        self.assertGiven(shares, Minor_Breach=scale * log(tanks / before), Major_Breach=scale * log(after / tanks))
        # nothing is left for anybody where the attacker brought it all
        self.assertGiven(share([up("Major Breach", TANK)], figures={DD: Attacker(18200, 50, 125, 0.5)}))
        # an overland boss has half of it
        self.assertGiven(share([up("Major Breach", TANK)], figures={DD: Attacker(9100, 50, 125, 0.5)}, armour=9100))

    def test_critical_damage_runs_out_at_the_players_own_cap(self):
        """Major Force's 20 points, Minor Force's 10 and Lucent Echoes' 11 on a
        player with 100: 25 fit under 125, and all under Above and Beyond's 155."""
        buffs = [up("Lucent Echoes", TANK), up("Major Force", HEALER), up("Minor Force", DD2)]
        for cap, had, first in ((125, 125, 25), (155, 141, 31)):
            with self.subTest(cap):
                shares = share(on_player=buffs, figures={DD: Attacker(0, 100, cap, 0.5)})
                # half of the damage was critical, at the critical damage they had
                before, tanks = (0.5 + 0.5 * (200 + points) / (100 + had) for points in (0, first))
                scale = 1000 * (1 - before) / log(1 / before)
                step = scale * log(tanks / before)
                self.assertGiven(shares, Lucent_Echoes=step * 11 / 31, Major_Force=step * 20 / 31,
                                 Minor_Force=scale * log(1 / tanks))

    def test_critical_damage_is_worth_nothing_to_hits_that_are_not_critical(self):
        self.assertGiven(share(on_player=[up("Major Force", HEALER)], figures={DD: Attacker(0, 50, 125, 0.0)}))

    def test_two_tanks_or_healers_with_the_same_debuff_share_it(self):
        ransack, pierce = Source("Ransack", SKILL), Source("Pierce Armor", SKILL)
        shares = share([up("Major Breach", TANK, source=pierce), up("Major Breach", HEALER, source=ransack)])
        gain = 1000 * (1 - 1 / BREACH)
        self.assertGiven(shares, Pierce_Armor=gain / 2, Ransack=gain / 2)
        # one who has it from two things splits their own share between them
        shares = share([up("Major Breach", TANK, source=pierce), up("Major Breach", TANK),
                        up("Major Breach", HEALER, source=ransack)])
        self.assertGiven(shares, Pierce_Armor=gain / 4, Major_Breach=gain / 4, Ransack=gain / 2)

    def test_a_crusher_counts_by_its_casters_glyph(self):
        infused, plain = (1000 * (1 - armour_factor(18200) / armour_factor(18200 - points)) for points in (2108, 1622))
        for crushers, gain in (({TANK: 1622}, plain), ({TANK: 2108}, infused), ({HEALER: 1622}, infused), ({}, infused)):
            with self.subTest(crushers):
                shares = share([up("Crusher", TANK)], crushers=crushers)
                self.assertGiven(shares, Crusher=gain)
                [part] = shares.parts.values()
                self.assertAlmostEqual(part.loss, gain)
        # Nobody else's debuff has a value of its caster's
        self.assertGiven(share([up("Major Breach", TANK)], crushers={TANK: 1622}), Major_Breach=1000 * (1 - 1 / BREACH))

    def test_of_two_crushers_the_stronger_takes_all(self):
        """The maintainer's choice (issue #640), though no log has two up.
        Neither has a loss, as with any debuff that two players have up."""
        gain = 1000 * (1 - armour_factor(18200) / armour_factor(18200 - 2108))
        both = [up("Crusher", TANK), up("Crusher", HEALER, source=Source("Other", SET))]
        shares = share(both, crushers={TANK: 1622, HEALER: 2108})
        self.assertGiven(shares, Other=gain)
        self.assertEqual([part.loss for part in shares.parts.values()], [0, 0])
        self.assertGiven(share(both, crushers={TANK: 2108, HEALER: 1622}), Crusher=gain)
        self.assertGiven(share(both, crushers={TANK: 2108, HEALER: 2108}), Crusher=gain / 2, Other=gain / 2)

    def test_a_weaker_crusher_beside_a_stronger_one_of_nobodys_role_has_its_own_worth(self):
        """Such as a Trial dummy's own, or a damage dealer's Infused one."""
        both = 1000 * (1 - armour_factor(18200) / armour_factor(18200 - 2108))
        for other in (None, DD2):
            with self.subTest(other):
                shares = share([up("Crusher", TANK), up("Crusher", other, source=Source("Other", SET))],
                               crushers={TANK: 1622})
                self.assertGiven(shares, Crusher=both * 1622 / 2108, Other=both * 486 / 2108)

    def test_a_players_own_crusher_has_the_value_of_their_glyph(self):
        """On their own hits, where it takes the place of what a tank's adds."""
        left = 18200 - 5948
        for points in (1622, 2108):
            shares = share([up("Crusher", DD), up("Major Breach", TANK)], crushers={DD: points})
            gain = log(armour_factor(left - points) / armour_factor(18200 - points))
            self.assertAlmostEqual(shares.own[DD], 1000 * exp(-gain))

    def test_a_tanks_copy_goes_before_a_damage_dealers(self):
        gain = 1000 * (1 - 1 / BREACH)
        both = [up("Major Breach", TANK), up("Major Breach", DD2, source=Source("Deep Fissure", SKILL))]
        self.assertGiven(share(both), Major_Breach=gain)
        self.assertGiven(share(both, first=()), Major_Breach=gain / 2, Deep_Fissure=gain / 2)

    def test_a_replaced_copy_counts_while_another_stands(self):
        """The tank's copy was replaced after 4 s and would have run to 8 s;
        the damage dealer's that took its place ended at 6 s."""
        gain = 100 * (1 - 1 / BREACH)
        fissure = Source("Deep Fissure", SKILL)
        shares = share([up("Major Breach", TANK, 0, 4), up("Major Breach", TANK, 4, 8, rank=REPLACED),
                        up("Major Breach", DD2, 4, 6, source=fissure)])
        self.assertGiven(shares, Major_Breach=6 * gain)
        self.assertAlmostEqual(shares.own[DD], 1000 - 6 * gain)
        [covered] = [part.covered for (_who, source), part in shares.parts.items() if source != fissure]
        self.assertEqual(covered, 600)
        # a damage dealer's replaced copy takes nothing from who has it up
        shares = share([up("Major Breach", TANK, rank=REPLACED), up("Major Breach", DD2, source=fissure)], first=())
        self.assertGiven(shares, Deep_Fissure=10 * gain)

    def test_a_tanks_replaced_copy_is_still_their_own_on_their_own_hits(self):
        """Credit is what a player adds to the others' hits: another tank's
        copy took the place of theirs, and takes nothing from them."""
        for gone, by in ((REPLACED, HEALER), (REPLACED, DD2), (REPLACED_SHARED, HEALER)):
            shares = share([up("Major Breach", TANK, rank=gone), up("Major Breach", by, source=Source("X", SKILL))],
                           damage={TANK: {BOSS: dict.fromkeys(range(10), 100)}})
            self.assertAlmostEqual(shares.own[TANK], 1000)
            self.assertGiven(shares)

    def test_the_shared_id_names_nobody_beside_the_sources_own(self):
        gain = 1000 * (1 - 1 / BREACH)
        shared = up("Major Breach", TANK, source=Source("Ransack", SKILL), rank=BY_SHARED_ID)
        self.assertGiven(share([shared]), Ransack=gain)
        beside = share([up("Major Breach", TANK), shared])
        self.assertGiven(beside, Major_Breach=gain)
        self.assertEqual(len(beside.parts), 1)

    def test_a_caster_nobody_knows_fills_up_and_is_no_players_credit(self):
        shares = share([up("Major Breach", None)])
        self.assertEqual(list(shares.parts), [(None, Source("Major Breach", SET))])
        self.assertAlmostEqual(shares.own[DD], 1000 / BREACH)

    def test_a_copy_counts_in_the_seconds_whose_middle_it_covers(self):
        for start, end, seconds in ((0, 10, 10), (0.4, 10, 10), (0.6, 10, 9), (0, 9.4, 9), (2.6, 3.4, 0)):
            with self.subTest((start, end)):
                parts = share([up("Major Breach", TANK, start, end)]).parts
                self.assertEqual(sum(part.covered for part in parts.values()), 100 * seconds)


class TestLoss(unittest.TestCase):

    def loss(self, *args, **more):
        return {source.name: part.loss for (_who, source), part in share(*args, **more).parts.items() if part.loss}

    def test_the_others_would_have_dealt_that_much_less(self):
        loss = self.loss([up("Major Breach", TANK), up("Major Vulnerability", TANK)],
                         [up("Major Slayer", HEALER), up("Major Force", HEALER)])
        self.assertAlmostEqual(loss["Major Breach"], 1000 * (1 - 1 / BREACH))
        self.assertAlmostEqual(loss["Major Vulnerability"], 1000 * (1 - 1 / 1.1))
        self.assertAlmostEqual(loss["Major Slayer"], 1000 * (1 - 1 / EFFECTS[INDEX["Major Slayer"]].value))
        self.assertAlmostEqual(loss["Major Force"], 1000 * (1 - (0.5 + 0.5 * 150 / 170)))

    def test_nothing_where_somebody_else_had_it_up_too(self):
        ransack = Source("Ransack", SKILL)
        for other in (up("Major Breach", DD2, source=ransack), up("Major Breach", DD, source=ransack),
                      up("Major Breach", DD2, source=ransack, rank=REPLACED)):
            self.assertEqual(self.loss([up("Major Breach", TANK), other]), {})

    def test_only_what_did_not_run_over(self):
        """4,000 of armour left and two debuffs of 5,948 and 2,974: without
        the larger one the smaller still takes 2,974 off."""
        loss = self.loss([up("Major Breach", TANK), up("Minor Breach", HEALER)],
                         figures={DD: Attacker(14200, 50, 125, 0.5)})
        self.assertAlmostEqual(loss["Major Breach"], 1000 * (1 - armour_factor(4000 - 2974)))
        self.assertNotIn("Minor Breach", loss)

    def test_a_source_with_effects_on_both_sides_goes_as_one(self):
        one = Source("One Set", SET)
        slayer, courage = (EFFECTS[INDEX[name]].value for name in ("Major Slayer", "Major Courage"))
        [part] = share([up("Major Vulnerability", TANK, source=one), up("Major Breach", TANK, source=one)],
                       [up("Major Slayer", TANK, source=one),
                        up("Major Courage", TANK, 0, 5, source=one)]).parts.values()
        self.assertAlmostEqual(part.loss, 500 * (1 - 1 / (BREACH * 1.1 * slayer * courage))
                               + 500 * (1 - 1 / (BREACH * 1.1 * slayer)))
        self.assertAlmostEqual(part.covered, 1000)
        self.assertAlmostEqual(part.credit, part.loss)
        self.assertEqual([EFFECTS[i].name for i in sorted(part.effects, key=part.effects.get, reverse=True)],
                         ["Major Breach", "Major Vulnerability", "Major Slayer", "Major Courage"])

    def test_the_casters_own_hits_are_covered_and_no_loss(self):
        damage = {TANK: {BOSS: {0: 40}}, DD: {BOSS: {0: 60}}}
        shares = share([up("Major Breach", TANK)], damage=damage)
        [part] = shares.parts.values()
        self.assertEqual(part.covered, 100)
        self.assertAlmostEqual(part.loss, 60 * (1 - 1 / BREACH))
        self.assertAlmostEqual(part.credit, part.loss)
        self.assertAlmostEqual(shares.own[TANK], 40)


class TestItAddsUp(unittest.TestCase):

    def test_own_hits_and_credit_are_the_groups_boss_damage(self):
        """Any fight, with the damage dealers credited too."""
        rng = random.Random(576)
        casters = [TANK, HEALER, DD, DD2, None]
        scopes = {scope: [e.name for e in EFFECTS if e.scope == scope] for scope in ("group", "enemies")}

        def copies(scope):
            return [up(rng.choice(scopes[scope]), rng.choice(casters), start, start + rng.randint(1, 30),
                       Source(rng.choice("ABC"), SET), rng.choice((NAMED, NAMED, BY_SHARED_ID, REPLACED)))
                    for start in range(0, 60, 2) for _copy in range(3)]

        for _fight in range(20):
            damage = {who: {boss: {second: rng.randint(1, 900) for second in range(60) if rng.random() < 0.8}
                            for boss in (BOSS, "71")} for who in casters if who}
            dealt = {who: sum(sum(seconds.values()) for seconds in bosses.values()) for who, bosses in damage.items()}
            figures = {who: Attacker(rng.randint(0, 20000), rng.randint(0, 140), rng.choice((125, 155)), rng.random())
                       for who in damage}
            shares = credit.share_out(damage, {who: copies("group") for who in damage},
                                      {boss: copies("enemies") for boss in (BOSS, "71")},
                                      figures, frozenset((TANK, HEALER)), large=rng.random() < 0.5)
            total = sum(dealt.values())
            self.assertEqual(shares.damage, total)
            parts = shares.parts.values()
            self.assertAlmostEqual(sum(shares.own.values()) + sum(part.credit for part in parts), total, places=4)
            for part in parts:
                self.assertAlmostEqual(sum(part.effects.values()), part.credit, places=6)
                self.assertGreaterEqual(min(part.credit, part.loss, part.covered), 0)
                self.assertLessEqual(max(part.credit, part.loss, part.covered), total)
            for who, own in shares.own.items():
                self.assertTrue(0 < own <= dealt[who])


class TestWhoseCopyAndFromWhat(unittest.TestCase):
    """standing(): the tracker's copies as the sum reads them."""

    CASTS = {(TANK, "81"): ("40060", "Inner Rage"), (HEALER, "82"): ("40094", "Combat Prayer"),
             (TANK, "39"): ("39095", "Elemental Drain")}

    def setUp(self):
        self.tracker = EffectTracker(credit_table.tracker_rules())

    def line(self, ms, change, ability_id, caster, target=BOSS, cast="0"):
        kind = "boss" if target == BOSS else "group"
        self.tracker.record(change, ability_id, target, "1", ms, kind, source_id=caster, cast_id=cast)

    def stands(self, end=60000, version="", **more):
        """The copies on the boss and on the players, as (effect, start,
        end, caster, source's name, rank)."""
        on_players, on_bosses = credit.standing(
            self.tracker, 0, end, version,
            unit_of=lambda copy: copy.target if copy.target != "71" else None,
            caster_of=lambda unit: {"9": TANK, "71": None}.get(unit, unit or None),  # 9 is the tank's pet
            cast_of=lambda caster, cast: self.CASTS.get((caster, cast)), **more)
        self.units = {"players": sorted(on_players), "bosses": sorted(on_bosses)}
        return sorted(((EFFECTS[c.effect].name, c.start, c.end, c.caster, c.source.name, c.rank)
                       for side in (on_players, on_bosses) for copies in side.values() for c in copies),
                      key=lambda stand: (*stand[:3], stand[3] or "", *stand[4:]))

    def test_a_sources_own_id_names_it(self):
        self.line(1000, "GAINED", "62485", TANK)
        self.line(1000, "GAINED", "62485", TANK, "71")  # not a boss
        self.line(16000, "FADED", "62485", TANK)
        self.line(20000, "GAINED", "93109", HEALER, DD)
        self.assertEqual(self.stands(), [("Major Breach", 1000, 16000, TANK, "Pierce Armor", NAMED),
                                         ("Major Slayer", 20000, 60000, HEALER, "Major Slayer", BY_SHARED_ID)])
        self.assertEqual(self.units, {"players": [DD], "bosses": [BOSS]})

    def test_a_pets_copy_is_its_owners_and_an_unknown_casters_is_nobodys(self):
        self.line(1000, "GAINED", "62485", "9")
        self.line(1000, "GAINED", "17906", "71")
        self.line(1000, "GAINED", "159288", "")
        self.assertEqual([c[3:5] for c in self.stands()],
                         [(None, "Crimson Oath's Rive"), (None, "Crusher enchantment"), (TANK, "Pierce Armor")])

    def test_a_crusher_is_never_replaced(self):
        """It runs to its end, and its id a tenth of a second longer by the
        game's data; Major Breach is cut short by the next one."""
        for ability_id in ("17906", "62485"):
            self.line(1000, "GAINED", ability_id, TANK)
            self.line(6000, "FADED", ability_id, TANK)
            self.line(6010, "GAINED", ability_id, HEALER)
        self.assertEqual({(c[0], c[3]) for c in self.stands() if c[-1] >= REPLACED}, {("Major Breach", TANK)})
        self.assertGreater(credit_table.running_ms("17906"), 5000 + credit.SAME_MOMENT_MS)

    def test_a_buff_only_the_start_line_tells_of(self):
        """A PLAYER_INFO line names no caster. An id that only its holder
        puts on is theirs, a set that others give is of who wears it, and
        any other is nobody's."""
        self.tracker.seed(("183049", "220015", "61665"), DD, 1000, "group")
        self.assertEqual([(c[0], c[3]) for c in self.stands()], [
            ("Lucent Echoes", None), ("Major Brutality or Sorcery", None), ("Major Brutality or Sorcery", DD)])
        self.assertEqual([c[3:5] for c in self.stands(wearers={"Lucent Echoes": [TANK, HEALER]})
                          if c[0] == "Lucent Echoes"], [(TANK, "Lucent Echoes"), (HEALER, "Lucent Echoes")])

    def test_two_things_that_give_a_buff_in_the_same_moment_have_their_own_times(self):
        """A tank in Saxhleel Champion casts Aggressive Horn: both give Major
        Force, and the shared id stands for as long as the longer one."""
        for ability_id in ("154830", "40225", "61747"):
            self.line(1000, "GAINED", ability_id, TANK, DD)
        self.line(31000, "FADED", "61747", TANK, DD)
        with patch.dict(credit_table._bundled_times(), {"154830": 28.0, "40225": 14.0}):
            self.assertEqual(self.stands(), [
                ("Major Force", 1000, 15000, TANK, "Aggressive Horn", BY_SHARED_ID),
                ("Major Force", 1000, 31000, TANK, "Saxhleel Champion", BY_SHARED_ID)])

    def test_a_time_neither_of_two_names_covers_goes_to_the_one_before(self):
        for at, ability_id in ((1000, "40225"), (1000, "61747"), (20000, "154830")):
            self.line(at, "GAINED", ability_id, TANK, DD)
        with patch.dict(credit_table._bundled_times(), {"154830": 10.0, "40225": 14.0}):
            self.assertEqual(self.stands(), [
                ("Major Force", 1000, 20000, TANK, "Aggressive Horn", BY_SHARED_ID),
                ("Major Force", 20000, 60000, TANK, "Saxhleel Champion", BY_SHARED_ID)])

    def test_a_copy_that_ended_as_its_unit_died_counts_for_that_whole_second(self):
        """Every hit of that second came before the death."""
        self.line(1000, "GAINED", "62485", TANK)
        self.line(1000, "GAINED", "17906", TANK)
        self.line(9200, "FADED", "17906", TANK)
        self.line(9410, "FADED", "62485", TANK)
        for gone, end in ((9420, 10000), (None, 9410), (30000, 9410)):
            with self.subTest(gone):
                self.assertEqual({c[0]: c[2] for c in self.stands(gone={BOSS: gone})},
                                 {"Crusher": 9200, "Major Breach": end})

    def test_the_cast_names_an_id_that_is_nobodys_alone(self):
        self.line(1000, "GAINED", "61665", DD, DD)  # a shared one, and no cast is known
        self.line(1000, "GAINED", "124806", TANK, cast="81")
        self.line(5000, "FADED", "124806", TANK, cast="81")
        # a cast from before the fight is forgotten: its caster's other copies say it
        self.line(9000, "GAINED", "124806", TANK, cast="7")
        self.assertEqual([c[4:] for c in self.stands()],
                         [("Major Brutality or Sorcery", BY_SHARED_ID), ("Inner Rage", NAMED), ("Inner Rage", NAMED)])

    def test_a_status_effect_is_its_own_but_for_the_skill_that_puts_three_on(self):
        self.line(1000, "GAINED", "148803", TANK, cast="81")
        self.line(1000, "GAINED", "68359", TANK, cast="39")
        self.assertEqual([c[4] for c in self.stands()], ["Sundered", "Elemental Drain"])

    def test_the_shared_id_takes_the_name_of_the_copy_beside_it(self):
        self.line(1000, "GAINED", "62485", TANK, cast="81")
        self.line(1000, "GAINED", "61743", TANK, cast="81")
        self.line(9000, "FADED", "62485", TANK, cast="81")
        self.line(9500, "FADED", "61743", TANK, cast="81")
        self.line(20000, "GAINED", "61743", TANK, cast="7")  # nothing beside it: what the tank had it from
        self.line(20000, "GAINED", "61743", HEALER, cast="82")  # the healer had no other: the cast
        self.assertEqual(self.stands(), [
            ("Major Breach", 1000, 9000, TANK, "Pierce Armor", NAMED),
            ("Major Breach", 1000, 9500, TANK, "Pierce Armor", BY_SHARED_ID),
            ("Major Breach", 20000, 60000, TANK, "Pierce Armor", BY_SHARED_ID),
            ("Major Breach", 20000, 60000, HEALER, "Combat Prayer", BY_SHARED_ID)])

    def test_a_shared_ids_copy_is_left_out_where_its_sources_own_was_up_all_along(self):
        """It has nothing to say there, and there are thousands in a fight."""
        for at, end, shared_end in ((1000, 9000, 9000), (20000, 29000, 30000)):
            self.line(at, "GAINED", "62485", TANK)
            self.line(at, "GAINED", "61743", TANK)
            self.line(end, "FADED", "62485", TANK)
            self.line(shared_end, "FADED", "61743", TANK)
        self.assertEqual(self.stands(), [("Major Breach", 1000, 9000, TANK, "Pierce Armor", NAMED),
                                         ("Major Breach", 20000, 29000, TANK, "Pierce Armor", NAMED),
                                         ("Major Breach", 20000, 30000, TANK, "Pierce Armor", BY_SHARED_ID)])

    def test_an_id_that_only_names_does_so_while_its_time_runs(self):
        """Major Courage is up under the shared id alone (issue #359): the
        sets' ids say which it came from, and lose their FADED line."""
        self.line(1000, "GAINED", "66902", HEALER, DD)
        self.line(1000, "GAINED", "109966", HEALER, DD)
        self.line(4000, "FADED", "109966", HEALER, DD)
        self.line(30000, "GAINED", "109994", HEALER, DD)
        self.line(30000, "GAINED", "109966", HEALER, DD)
        with patch.dict(credit_table._bundled_times(), {"66902": 5.0, "109994": 10.0}):
            self.assertEqual(self.stands(), [
                ("Major Courage", 1000, 4000, HEALER, "Spell Power Cure", BY_SHARED_ID),
                ("Major Courage", 30000, 60000, HEALER, "Vestment of Olorime", BY_SHARED_ID)])

    def test_an_id_without_a_time_of_its_own_names_until_its_line(self):
        self.line(1000, "GAINED", "62195", HEALER, DD)  # what the healer had it from longest
        self.line(35000, "FADED", "62195", HEALER, DD)
        self.line(40000, "GAINED", "263306", HEALER, DD)
        self.line(45000, "GAINED", "61745", HEALER, DD)
        with patch.dict(credit_table._bundled_times()):
            credit_table._bundled_times().pop("263306")
            self.assertEqual(self.stands(), [
                ("Major Berserk", 45000, 60000, HEALER, "Lead from the Front", BY_SHARED_ID)])

    def test_a_werewolfs_own_major_berserk_stands(self):
        """The form's own id is whole where the shared one, still up from
        somebody else, gets no line for it (effect_rules, issue #423)."""
        self.line(1000, "GAINED", "61745", HEALER, DD)
        self.line(2000, "GAINED", "267420", DD, DD)
        self.assertEqual([(c[0], c[1], c[3]) for c in self.stands()],
                         [("Major Berserk", 1000, HEALER), ("Major Berserk", 2000, DD)])

    def test_an_id_means_what_it_did_in_the_logs_version(self):
        self.line(1000, "GAINED", "62320", DD, DD)
        self.assertEqual([c[0] for c in self.stands(version="eso.live.12.0")], ["Minor Savagery or Prophecy"])
        self.assertEqual([c[0] for c in self.stands(version="eso.live.12.1")], ["Exploitation"])

    def test_a_copy_that_was_replaced_runs_on(self):
        """From its last application, for as long as its id runs, and only if
        somebody else's copy of the effect began as it ended."""
        self.line(1000, "GAINED", "62485", TANK)
        self.line(3000, "UPDATED", "62485", TANK)
        self.line(5000, "FADED", "62485", TANK)
        self.line(5010, "GAINED", "40254", HEALER)
        self.line(9000, "FADED", "40254", HEALER)  # by itself
        with patch.dict(credit_table._bundled_times(), {"62485": 15.0, "40254": 20.0}):
            stands = self.stands()
            self.assertEqual([c for c in stands if c[-1] != NAMED],
                             [("Major Breach", 5000, 18000, TANK, "Pierce Armor", REPLACED)])
            # the tank's own next copy is no replacement
            self.setUp()
            self.line(1000, "GAINED", "62485", TANK)
            self.line(5000, "FADED", "62485", TANK)
            self.line(5010, "GAINED", "62775", "9")
            self.assertEqual({c[-1] for c in self.stands()}, {NAMED})
        with patch.dict(credit_table._bundled_times(), {"62485": 2.0}):
            self.setUp()
            self.line(1000, "GAINED", "62485", TANK)
            self.line(3030, "FADED", "62485", TANK)
            self.line(3030, "GAINED", "40254", HEALER)
            self.assertEqual({c[-1] for c in self.stands()}, {NAMED})  # its time was up

    def test_a_replaced_copy_under_the_shared_id_runs_as_long_as_its_source(self):
        self.line(1000, "GAINED", "66902", HEALER, DD)
        self.line(1000, "GAINED", "109966", HEALER, DD)
        self.line(2000, "FADED", "109966", HEALER, DD)
        self.line(2000, "GAINED", "109966", TANK, DD)
        with patch.dict(credit_table._bundled_times(), {"66902": 5.0, "109966": 30.0}):
            self.assertEqual([c for c in self.stands() if c[-1] >= REPLACED],
                             [("Major Courage", 2000, 6000, HEALER, "Spell Power Cure", REPLACED_SHARED)])


class TestTheRecord(unittest.TestCase):
    """fight_fields(): what a fight entry keeps."""

    FIGHT = {"on": "boss", "cap": 18200, "instanced": True, "group_size": "large"}

    def setUp(self):
        self.tracker = EffectTracker(credit_table.tracker_rules())
        self.damage = FightDamage()

    def hits(self, who, hit, seconds, target=BOSS, result="DAMAGE"):
        for second in seconds:
            self.damage.note(who, 1000 * second + 100, hit, result, "9", False, target, target == BOSS)

    def up(self, ability_id, caster, target=BOSS, start=0, end=20000):
        kind = "boss" if target == BOSS else "group"
        self.tracker.record("GAINED", ability_id, target, "1", start, kind, source_id=caster)
        if end is not None:
            self.tracker.record("FADED", ability_id, target, "1", end, kind, source_id=caster)

    def row(self, unit_id, role, sets=(), all_sets=(), **own):
        return {"unit_id": unit_id, "role": role, "sets": [(5, name, False) for name in sets],
                "all_sets": [(5, name) for name in sets] + list(all_sets),
                "pen_crit": {"static_pen": [0, 0], "static_crit": [0, 0], "crit_cap": 125, "sources": [], **own}}

    def fields(self, rows, bosses=(BOSS,), fight=None, **more):
        return credit.fight_fields(
            self.tracker, rows, dict.fromkeys(bosses), self.damage, {**self.FIGHT, **(fight or {})},
            record_of=lambda unit: {"11": TANK}.get(unit, unit),
            caster_of=lambda unit: {"11": TANK}.get(unit, unit or None), cast_of=lambda _caster, _cast: None, **more)

    def test_a_tanks_figures(self):
        self.hits(DD, 1000, range(10))
        self.hits(TANK, 100, range(10))
        self.hits(DD, 5000, range(10), "71")  # not a boss
        self.up("62485", TANK, end=5000)
        self.up("17906", TANK)
        group, players = self.fields([self.row(TANK, "T"), self.row(DD, "D")])
        self.assertEqual(group, {"on": "boss", "damage": 11000})
        self.assertEqual(set(players), {TANK})
        tank = players[TANK]
        self.assertEqual(tank["own"], 1000)
        # Piercing's 700 is taken as given, as the Pen and crit tab does
        left = 18200 - 700
        both, crusher = (1000 - 1000 * armour_factor(left) / armour_factor(left - points)
                         for points in (5948 + 2108, 2108))
        self.assertAlmostEqual(tank["credit"], 5 * both + 5 * crusher, delta=1)
        self.assertEqual([(s["name"], s["kind"], s["ability_id"], s["effects"], s["covered"]) for s in tank["sources"]],
                         [("Pierce Armor", SKILL, "62485", ["Major Breach"], 0.5),
                          ("Crusher enchantment", "enchantment", "17906", ["Crusher"], 1.0)])
        self.assertAlmostEqual(tank["sources"][1]["credit"], 5 * crusher + 5 * both * 2108 / 8056, delta=1)
        self.assertAlmostEqual(tank["sources"][1]["loss"], 5 * crusher + 5000 * (
            1 - armour_factor(left - 5948) / armour_factor(left - 8056)), delta=1)
        self.assertEqual(sum(s["credit"] for s in tank["sources"]), tank["credit"])

    def test_a_small_groups_fight_has_the_small_groups_values(self):
        self.hits(DD, 1000, range(10))
        self.up("126597", HEALER)
        for size, points in (("large", 4.3), ("small", 2.0)):
            tab = self.fields([self.row(HEALER, "H"), self.row(DD, "D")], fight={"group_size": size})[1][HEALER]
            self.assertAlmostEqual(tab["credit"], 10000 * (1 - 100 / (100 + points)), delta=1)

    def test_a_players_own_figures_are_the_pen_and_crit_tabs(self):
        self.hits(DD, 1000, range(10), result="CRITICAL_DAMAGE")
        self.up("61747", HEALER, DD)
        own = {"static_pen": [18200, 0], "static_crit": [30, 0], "crit_cap": 125,
               "sources": [{"name": "Fated Fortune", "crit": 6.0}, {"name": "Major Force", "crit": 20.0}]}

        def credited(size):
            return self.fields([self.row(HEALER, "H"), self.row(DD, "D", **own)], fight={"group_size": size})[1][HEALER]
        # 86 and 20 more in a large group; Fighting Finesse's 8 in a small one
        self.assertAlmostEqual(credited("large")["credit"], 10000 * (1 - 186 / 206), delta=1)
        self.assertAlmostEqual(credited("small")["credit"], 10000 * (1 - 194 / 214), delta=1)
        self.assertEqual(credit.STARS, tuple(k for k, on in DEFAULTS["pen_crit"].items() if on is True))

    def test_a_fight_without_a_boss_says_so(self):
        self.hits(DD, 1000, range(10), "71")
        rows = [self.row(TANK, "T"), self.row(DD, "D")]
        self.assertEqual(self.fields(rows, bosses=()), ({"on": "", "damage": 0}, {}))
        self.assertEqual(self.fields(rows), ({"on": "", "damage": 0}, {}))  # nobody hit it

    def test_without_a_tank_or_healer_there_is_nothing_to_work_out(self):
        self.hits(DD, 1000, range(10))
        with patch.object(credit, "standing", side_effect=AssertionError):
            self.assertEqual(self.fields([self.row(DD, "D")]), ({"on": "boss", "damage": 10000}, {}))

    def test_a_worn_set_without_a_row_says_why(self):
        self.hits(DD, 1000, range(10))
        self.up("76667", TANK)
        row = self.row(TANK, "T", ["Perfected Roar of Alkosh", "Jorvuld's Guidance", "Plague Doctor", "Lucent Echoes",
                                   "Elf Bane"],
                       [(2, "Nunatak"), (1, "Symphony of Blades"), (2, "Puncturing Remedy"), (3, "Torug's Pact"),
                        (2, "Nazaray")])
        self.assertEqual(self.fields([row, self.row(DD, "D")])[1][TANK]["sets"], [
            {"name": "Jorvuld's Guidance", "why": credit.LENGTHENS}, {"name": "Plague Doctor", "why": credit.NO_VALUE},
            {"name": "Lucent Echoes", "why": credit.NOT_SEEN}, {"name": "Elf Bane", "why": credit.LENGTHENS},
            {"name": "Nunatak", "why": credit.NOT_SEEN},
            {"name": "Nazaray", "why": credit.LENGTHENS}])

    def test_torugs_pact_is_counted_in_the_crusher_it_makes_stronger(self):
        """By the glyph's value: 3,056 for an Infused one with five pieces,
        2,351 for a plain one."""
        self.hits(DD, 1000, range(10))
        rows = [self.row(TANK, "T", ["Torug's Pact"]), self.row(DD, "D")]
        self.up("62485", TANK)
        for name, crushers, why in (("no Crusher up", {TANK: 3056}, credit.NO_VALUE), ("up", {TANK: 3056}, credit.NOT_TOLD),
                                    ("a plain glyph", {TANK: 2351}, credit.NOT_TOLD),
                                    ("on the other bar", {TANK: 2108}, credit.NO_VALUE)):
            with self.subTest(name):
                self.assertEqual(self.fields(rows, crushers=crushers)[1][TANK]["sets"],
                                 [{"name": "Torug's Pact", "why": why}])
            if name == "no Crusher up":
                self.up("17906", TANK)

    def test_a_worn_set_whose_buff_the_log_does_not_name_says_so(self):
        """Phoenix Moth Theurge gives an ally Minor Courage and Minor Force,
        under ids any source of the two may write."""
        self.hits(DD, 1000, range(10))
        self.up("147417", HEALER, DD)
        row = self.row(HEALER, "H", ["Phoenix Moth Theurge", "Plague Doctor"])
        figures = self.fields([row, self.row(DD, "D")])[1][HEALER]
        self.assertEqual([(s["name"], s["kind"]) for s in figures["sources"]], [("Minor Courage", "")])
        self.assertEqual(figures["sets"], [{"name": "Phoenix Moth Theurge", "why": credit.NOT_TOLD},
                                           {"name": "Plague Doctor", "why": credit.NO_VALUE}])

    def test_a_set_with_ids_of_its_own_has_a_row(self):
        """The game writes the shared id of the debuff beside the set's."""
        self.hits(DD, 1000, range(10))
        for set_name, effect, shared, *ids in (
                ("Kynmarcher's Cruelty", "Major Vulnerability", "106754", "163060"),
                ("Kynmarcher's Cruelty", "Major Breach", "61743", "163062"),
                ("Umbral Edge", "Major Vulnerability", "106754", "226400"),
                ("Sunderflame", "Minor Breach", "61742", "108825")):
            with self.subTest(set_name, effect=effect):
                self.tracker = EffectTracker(credit_table.tracker_rules())
                for ability_id in (shared, *ids):
                    self.up(ability_id, TANK)
                figures = self.fields([self.row(TANK, "T", [set_name]), self.row(DD, "D")])[1][TANK]
                self.assertEqual([(s["name"], s["kind"], s["effects"]) for s in figures["sources"]],
                                 [(set_name, SET, [effect])])
                self.assertEqual(figures["sets"], [])

    def test_a_player_back_on_a_new_unit_id_is_one_player(self):
        self.hits(DD, 1000, range(10))
        self.up("61747", HEALER, DD)
        self.up("62485", TANK, end=5000)
        self.up("62485", "11", start=5000)
        self.up("93109", HEALER, "11")  # a buff on the tank's new id
        self.hits(TANK, 100, range(10))
        players = self.fields([self.row(TANK, "T"), self.row(HEALER, "H"), self.row(DD, "D")])[1]
        [breach] = players[TANK]["sources"]
        self.assertEqual(breach["covered"], 1.0)
        self.assertLess(players[TANK]["own"], 1000)
        self.assertEqual([s["name"] for s in players[HEALER]["sources"]], ["Major Slayer", "Major Force"])

    def test_a_buff_a_set_gives_its_wearer_at_all_times_is_theirs(self):
        self.hits(DD, 1000, range(10), result="CRITICAL_DAMAGE")
        for ability_id in ("61746", "62636", "76518", "175664"):  # Minor Force, Berserk, Major Brutality, Minor Courage
            self.up(ability_id, HEALER, DD)

        def credited(*sets, **more):
            row = self.row(DD, "D", sets, **more)
            return {effect for source in self.fields([self.row(HEALER, "H"), row])[1][HEALER]["sources"]
                    for effect in source["effects"] if source["credit"]}
        every = {"Minor Force", "Minor Berserk", "Major Brutality or Sorcery", "Minor Courage"}
        self.assertEqual(credited(), every)
        self.assertEqual(credited("Velothi Ur-Mage's Amulet"), every - {"Minor Force"})
        self.assertEqual(credited("Rattlecage"), every - {"Major Brutality or Sorcery"})
        self.assertEqual(credited(all_sets=[(2, "Slimecraw")]), every - {"Minor Berserk"})
        self.assertEqual(credited(all_sets=[(1, "Slimecraw")]), every)
        self.assertEqual(credited("Oakensoul Ring"), set())

    def test_a_buff_known_from_the_start_line_is_its_holders_too(self):
        """Inspired Scholarship's Major Brutality, up before the log began."""
        self.hits(DD, 1000, range(10))
        self.up("76518", TANK, DD)
        self.tracker.seed(("183049",), DD, 0, "group")
        [source] = self.fields([self.row(TANK, "T"), self.row(DD, "D")])[1][TANK]["sources"]
        self.assertEqual((source["credit"], source["loss"], source["covered"]), (0, 0, 1.0))
        self.assertEqual(source["effects"], ["Major Brutality or Sorcery"])  # what it gave, worth nothing here

    def test_lucent_echoes_from_before_the_log_is_its_wearers(self):
        self.hits(DD, 1000, range(10), result="CRITICAL_DAMAGE")
        self.tracker.seed(("220015",), DD, 0, "group")
        tank = self.fields([self.row(TANK, "T", ["Perfected Lucent Echoes"]), self.row(DD, "D")],
                           set_wearers={"Lucent Echoes": [TANK]})[1][TANK]
        self.assertEqual([s["name"] for s in tank["sources"]], ["Lucent Echoes"])
        self.assertGreater(tank["credit"], 0)

    def test_a_lucent_echoes_wearers_own_copy_is_not_in_their_hits(self):
        """Issue #695: a wearer has no critical damage from the set, so their
        copy takes nothing off what another's Major Force did for them."""
        self.hits(DD, 1000, range(10), result="CRITICAL_DAMAGE")
        self.up("61747", TANK, DD)  # Major Force
        rows = [self.row(TANK, "T"), self.row(DD, "D")]
        without = self.fields(rows)[1][TANK]["credit"]
        self.up("220015", DD, DD)
        self.assertEqual(self.fields(rows)[1][TANK]["credit"], without)

    def test_a_lucent_echoes_wearer_gets_none_from_another(self):
        """A second wearer's copy, and one from before the log."""
        self.hits(DD, 1000, range(10), result="CRITICAL_DAMAGE")
        rows = [self.row(TANK, "T", ["Lucent Echoes"]), self.row(DD, "D", ["Perfected Lucent Echoes"])]
        worn = {"Lucent Echoes": [TANK, DD]}
        self.tracker.seed(("220015",), DD, 0, "group")
        self.assertEqual(self.fields(rows, set_wearers=worn)[1][TANK]["sources"], [])
        self.up("220015", TANK, DD)
        tank = self.fields(rows, set_wearers=worn)[1][TANK]
        self.assertEqual((tank["credit"], tank["sources"]), (0, []))
        self.assertEqual(tank["sets"], [{"name": "Lucent Echoes", "why": credit.NOT_SEEN}])

    def test_a_players_own_lucent_echoes_shows_they_wear_it(self):
        """No gear on record: a second wearer's copy gives them nothing either."""
        self.hits(DD, 1000, range(10), result="CRITICAL_DAMAGE")
        self.up("220015", DD, DD)
        self.up("220015", TANK, DD)
        tank = self.fields([self.row(TANK, "T"), self.row(DD, "D")])[1][TANK]
        self.assertEqual((tank["credit"], tank["sources"]), (0, []))

    def test_lucent_echoes_counts_on_a_player_whose_gear_has_none_of_it(self):
        """Their gear decides, not a copy under their own name."""
        self.hits(DD, 1000, range(10), result="CRITICAL_DAMAGE")
        self.up("220015", DD, DD)
        self.up("220015", TANK, DD)
        tank = self.fields([self.row(TANK, "T"), self.row(DD, "D")], geared={DD})[1][TANK]
        self.assertEqual([s["name"] for s in tank["sources"]], ["Lucent Echoes"])

    def test_a_lucent_echoes_wearer_who_left_is_no_giver_of_it(self):
        """The engine tells the wearers among all its records, and only the
        fight's players can have given a copy."""
        self.hits(DD, 1000, range(10), result="CRITICAL_DAMAGE")
        self.tracker.seed(("220015",), DD, 0, "group")
        rows = [self.row(TANK, "T"), self.row(DD, "D")]
        alone = self.fields(rows, set_wearers={"Lucent Echoes": [TANK]})[1][TANK]
        self.assertEqual(self.fields(rows, set_wearers={"Lucent Echoes": [TANK, HEALER]})[1][TANK], alone)

    def test_what_a_player_gave_nobody_else_has_no_row(self):
        """It is in their own hits; a set of that kind is among the worn."""
        self.hits(DD, 1000, range(10))
        self.hits(TANK, 100, range(10))
        self.up("61747", TANK, TANK)
        self.up("62485", TANK)
        tank = self.fields([self.row(TANK, "T", ["Oakensoul Ring"]), self.row(DD, "D")])[1][TANK]
        self.assertEqual([s["name"] for s in tank["sources"]], ["Pierce Armor"])
        self.assertEqual(tank["sets"], [{"name": "Oakensoul Ring", "why": credit.NO_VALUE}])

    def test_the_trial_dummys_own_debuffs_are_nobodys(self):
        self.hits(DD, 1000, range(10))
        self.up("159288", TANK)
        rows = [self.row(TANK, "T"), self.row(DD, "D")]
        alone = self.fields(rows)[1][TANK]
        beside = self.fields(rows, permanent_debuffs={BOSS: ["Major Breach", "Roar of Alkosh"]})[1][TANK]
        self.assertEqual([s["name"] for s in beside["sources"]], ["Crimson Oath's Rive"])
        left = 18200 - 700
        self.assertAlmostEqual(alone["credit"], 10000 * (1 - armour_factor(left) / armour_factor(left - 3541)), delta=1)
        self.assertAlmostEqual(beside["sources"][0]["loss"], 10000 * (
            1 - armour_factor(left - 11948) / armour_factor(left - 11948 - 3541)), delta=1)

    def test_a_companions_row_has_no_figures_of_its_own(self):
        self.hits(DD, 1000, range(10))
        self.hits("companion", 500, range(10))
        rows = [self.row(TANK, "T"), self.row(DD, "D"), {"unit_id": "companion", "role": "C", "companion": True}]
        self.assertEqual(self.fields(rows)[0]["damage"], 10000)


class TestInTheEngine(unittest.TestCase):
    """The record on the entry of a fight read from a log's lines."""

    CAST = 40060

    @staticmethod
    def effect(ts, change, ability_id, caster, target, cast=0):
        return f"{ts},EFFECT_CHANGED,{change},1,{cast},{ability_id},{caster},{target}"

    def boss_fight(self, *lines):
        """Player 2 hits the boss for 100,000 a second from 29 s to 38 s,
        with player 1's debuffs on it; the players' roles: 1 a tank."""
        return [
            f'2600,ABILITY_INFO,{self.CAST},"Inner Rage","/esoui/art/icons/x.dds",F,F',
            *sorted((*fight(28000, 41000, *lines),
                     *(hit(ts, 2, 100000, boss(900000), "CRITICAL_DAMAGE" if ts % 2000 else "DAMAGE")
                       for ts in range(29000, 39000, 1000)),
                     f"28500,BEGIN_CAST,0,F,81,{self.CAST},{_player(1)},{boss()}",
                     self.effect(28500, "GAINED", 124806, _player(1), boss(), 81),
                     self.effect(28500, "GAINED", 62485, _unit(90, 100, 100), boss())),
                    key=lambda line: int(line.split(",", 1)[0]))]

    def entries(self, lines, roles=None):
        roles = {"1": "T"} if roles is None else roles
        with patch("esolog_tail.infer_player_role", side_effect=lambda player, **_more: roles.get(player.unit_id, "D")):
            return Engine().feed(lines).fights

    @staticmethod
    def tank(entry):
        [figures] = [p["credit"] for p in entry.players if p["unit_id"] == "1"]
        return figures

    def crusher_loss(self, gear, caster=1, roles=None, more=()):
        """What the boss's damage loses without the Crusher of *caster*, who
        wears *gear*; the tank's own Major Breach is up as well."""
        lines = self.boss_fight(self.effect(28500, "GAINED", 17906, _player(caster), boss()), *more)
        info = f",PLAYER_INFO,{caster},[45549],[1],"
        worn = [line.replace(f"{info}[],", f"{info}[{gear}],") for line in lines]
        self.assertNotEqual(worn, lines)
        [row] = [p["credit"] for p in self.entries(worn, roles)[0].players if p["unit_id"] == str(caster)]
        return next(s["loss"] for s in row["sources"] if s["name"] == "Crusher enchantment")

    @staticmethod
    def staff(slot, trait):
        return f"[{slot},{STAFF},T,16,{trait},LEGENDARY,0,REDUCE_ARMOR,T,16,LEGENDARY]"

    def assertTakesOff(self, points, loss):
        left = 18200 - 700 - 5948  # after Piercing and the tank's Major Breach
        self.assertAlmostEqual(loss, 1000000 * (1 - armour_factor(left) / armour_factor(left - points)), delta=1)

    def lucent_on_the_dd(self, *pieces):
        """The sources named Lucent Echoes that the tank is credited with, for
        their copy on player 2, who wears *pieces*: (slot, item id, set id)."""
        lines = self.boss_fight(self.effect(28500, "GAINED", 220015, _player(1), _player(2)))
        gear = ",".join(f"[{slot},{item},T,16,ARMOR_DIVINES,LEGENDARY,{set_id},MAGICKA,T,16,LEGENDARY]"
                        for slot, item, set_id in pieces)
        info = ",PLAYER_INFO,2,[45549],[1],"
        worn = [line.replace(f"{info}[],", f"{info}[{gear}],") for line in lines]
        self.assertNotEqual(worn, lines)
        return [s["name"] for s in self.tank(self.entries(worn)[0])["sources"] if s["name"] == "Lucent Echoes"]

    BODY = (("HEAD", 1, 768), ("CHEST", 2, 768), ("SHOULDERS", 3, 768))

    def test_a_lucent_echoes_wearer_of_both_versions_gets_none(self):
        """Three pieces and two perfected are the five."""
        self.assertEqual(self.lucent_on_the_dd(*self.BODY, ("HAND", 4, 771), ("LEGS", 5, 771)), [])

    def test_five_lucent_echoes_pieces_over_two_bars_are_not_the_set(self):
        """Three on the body and a sword on each bar make four on either."""
        swords = (("MAIN_HAND", 11, 768), ("OFF_HAND", 12, 0), ("BACKUP_MAIN", 13, 768), ("BACKUP_OFF", 14, 0))
        self.assertEqual(self.lucent_on_the_dd(*self.BODY, *swords), ["Lucent Echoes"])

    def test_a_tanks_debuffs_on_a_boss(self):
        """One by a cast, and one by the logging player's pet."""
        [entry] = self.entries(self.boss_fight())
        self.assertEqual(entry.credit, {"on": "boss", "damage": 1000000})
        rows = {p["unit_id"]: p["credit"] for p in entry.players}
        self.assertEqual((rows["2"], rows["3"]), (None, None))
        self.assertEqual([(s["name"], s["ability_id"], s["effects"], s["covered"]) for s in rows["1"]["sources"]],
                         [("Pierce Armor", "62485", ["Major Breach"], 1.0),
                          ("Inner Rage", str(self.CAST), ["Minor Vulnerability"], 1.0)])
        left = 18200 - 700
        gain = armour_factor(left - 5948) / armour_factor(left) * 1.05
        self.assertAlmostEqual(rows["1"]["credit"], 1000000 * (1 - 1 / gain), delta=2)
        self.assertEqual(rows["1"]["own"], 0)

    def test_a_source_has_the_icon_the_log_gives_its_ability(self):
        """As the rows of damage and healing have, '' where the log named no
        picture: the page that lists them reads no log."""
        [entry] = self.entries(self.boss_fight())
        self.assertEqual([(s["name"], s["icon"]) for s in self.tank(entry)["sources"]],
                         [("Pierce Armor", ""), ("Inner Rage", "x")])

    def test_the_share_of_critical_damage_is_the_players(self):
        lines = self.boss_fight(self.effect(28500, "GAINED", 61747, _player(1), _player(2)))
        [force] = [source for source in self.tank(self.entries(lines)[0])["sources"] if source["name"] == "Major Force"]
        # 5 of the 10 hits were critical, at the base 50%, Major Force's 20 and,
        # in a group of three, Fighting Finesse's 8
        self.assertAlmostEqual(force["loss"], 500000 * 20 / 178, delta=2)

    def test_a_fight_without_a_boss_has_nobodys(self):
        [entry] = self.entries(TRASH_FIGHT)
        self.assertEqual(entry.credit, {"on": "", "damage": 0})
        self.assertEqual([p["credit"] for p in entry.players], [None] * 3)

    def test_the_hits_after_the_end_count_too(self):
        """The entry is built again with them (waiting_hits)."""
        lines = [*self.boss_fight(), hit(42000, 3, 500000, boss(800000)), "60000,HEALTH_REGEN,50," + _player(1)]
        [entry] = self.entries(lines)
        [before] = self.entries(self.boss_fight())
        self.assertEqual(entry.credit["damage"], 1500000)
        self.assertGreater(self.tank(entry)["credit"], self.tank(before)["credit"])
        # The time a reader divides by goes on with them: the header's boss DPS
        for one, seconds in ((before, 9.0), (entry, 13.0)):
            self.assertEqual(one.boss_dps_time_s, seconds)
            self.assertAlmostEqual(one.credit["damage"] / seconds, one.group_boss_dps)

    def test_a_cast_before_the_fights_line_names_its_debuff(self):
        """Elemental Drain and Inner Rage before BEGIN_COMBAT, one just
        before and one long before, and in the entry built again too."""
        lines = ['2600,ABILITY_INFO,39095,"Elemental Drain","/esoui/art/icons/y.dds",F,F',
                 *self.boss_fight(f"27500,BEGIN_CAST,0,F,82,39095,{_player(1)},{boss()}",
                                  self.effect(27500, "GAINED", 148803, _player(1), boss(), 82))]
        lines = [line.replace("28500,", "9000,", 1) if ",81," in line else line for line in lines]
        lines.sort(key=lambda line: int(line.split(",", 1)[0]))
        fought_on = [hit(42000, 3, 500000, boss(800000)), "60000,HEALTH_REGEN,50," + _player(1)]
        blip = ["27600,BEGIN_COMBAT", hit(27700, 3, 10, boss()), "27800,END_COMBAT"]
        for name, more in (("the fight", []), ("fought on", fought_on), ("a blip between", blip)):
            with self.subTest(name):
                entry = self.entries(sorted([*lines, *more], key=lambda line: int(line.split(",", 1)[0])))[-1]
                self.assertEqual({(s["name"], s["kind"]) for s in self.tank(entry)["sources"]},
                                 {("Pierce Armor", SKILL), ("Inner Rage", SKILL), ("Elemental Drain", SKILL)})

    def test_the_boss_dies_in_the_first_half_of_a_second(self):
        lines = self.boss_fight("38450,UNIT_REMOVED,70")
        [entry] = self.entries([line for line in lines if not line.startswith("39")])
        self.assertEqual({s["name"]: s["covered"] for s in self.tank(entry)["sources"]},
                         {"Pierce Armor": 1.0, "Inner Rage": 1.0})

    def test_the_start_lines_buffs_are_read(self):
        """Player 2's own Major Brutality against the tank's Igneous Weapons."""
        lines = self.boss_fight(self.effect(28500, "GAINED", 76518, _player(1), _player(2)))
        listed = [line.replace(",PLAYER_INFO,2,[45549],[1]", ",PLAYER_INFO,2,[45549,183049],[1,1]") for line in lines]
        self.assertNotEqual(lines, listed)
        credits = [{s["name"]: s["credit"] for s in self.tank(self.entries(its)[0])["sources"]}["Igneous Weapons"]
                   for its in (lines, listed)]
        self.assertGreater(credits[0], 0)
        self.assertEqual(credits[1], 0)

    def test_wearing_a_set_is_not_having_its_buff(self):
        """The start line of who wears Powerful Assault lists the set's passive
        (61763). The buff that a tank gives them (61771) is the tank's still."""
        lines = self.boss_fight(self.effect(28500, "GAINED", 61771, _player(1), _player(2)))
        listed = [line.replace(",PLAYER_INFO,2,[45549],[1]", ",PLAYER_INFO,2,[45549,61763],[1,1]") for line in lines]
        self.assertNotEqual(lines, listed)
        credits = [{s["name"]: s["credit"] for s in self.tank(self.entries(its)[0])["sources"]}["Powerful Assault"]
                   for its in (lines, listed)]
        self.assertGreater(credits[0], 0)
        self.assertEqual(credits[0], credits[1])

    def test_a_crusher_has_the_value_of_the_glyph_on_its_casters_weapon(self):
        """A tank's or a healer's glyph on an Infused staff and on one that
        is not, and the stronger of two."""
        front, back = (functools.partial(self.staff, slot) for slot in ("MAIN_HAND", "BACKUP_MAIN"))
        infused, plain = "WEAPON_INFUSED", "WEAPON_DECISIVE"
        for gear, points in ((front(infused), 2108), (front(plain), 1622), (f"{front(plain)},{back(infused)}", 2108),
                             (f"{front(infused)},{back(plain)}", 2108)):
            for caster, roles in ((1, None), (3, {"1": "T", "3": "H"})):
                with self.subTest(gear, caster=caster):
                    self.assertTakesOff(points, self.crusher_loss(gear, caster, roles))

    def test_the_glyph_of_a_bar_that_oakensoul_ring_shuts_does_not_count(self):
        ring = "[RING1,187658,T,16,JEWELRY_ARCANE,LEGENDARY,658,INCREASE_HEALTH,T,16,LEGENDARY]"
        gear = f"{self.staff('MAIN_HAND', 'WEAPON_DECISIVE')},{self.staff('BACKUP_MAIN', 'WEAPON_INFUSED')},{ring}"
        self.assertTakesOff(2108, self.crusher_loss(gear))
        with patch("esolog_tail.ESOLogAnalyzer._told_bar", return_value="front"):
            self.assertTakesOff(1622, self.crusher_loss(gear))

    def test_the_role_is_the_one_the_row_shows(self):
        """A player's hits after the end can make the entry built again read
        another role from them than the row has."""
        lines = [*self.boss_fight(), hit(42000, 1, 5000000, boss(800000)), "60000,HEALTH_REGEN,50," + _player(1)]
        for first, then in ("HD", "DH"):
            def role(player, player_damage=0, first=first, then=then, **_more):
                return "D" if player.unit_id != "1" else then if player_damage else first
            with self.subTest(first), patch("esolog_tail.infer_player_role", side_effect=role):
                [entry] = Engine().feed(lines).fights
                [row] = [p for p in entry.players if p["unit_id"] == "1"]
                self.assertEqual((entry.credit["damage"], row["role"]), (6000000, first))
                self.assertEqual(row["credit"] is not None, first == "H")

    def test_a_companions_debuff_is_nobodys(self):
        lines = self.boss_fight()
        with patch("esolog_tail.CombatEncounter.companion_key", side_effect=lambda unit: "c" if unit == "90" else None):
            [entry] = self.entries(lines)
        self.assertEqual([source["name"] for source in self.tank(entry)["sources"]], ["Inner Rage"])

    def test_a_figure_never_costs_the_entry(self):
        with patch.object(credit, "share_out", side_effect=ValueError):
            [entry] = self.entries(self.boss_fight())
        self.assertIsNone(entry.credit)
        self.assertIsNotNone(entry.pen_crit)
        self.assertEqual([p["credit"] for p in entry.players], [None] * 3)


if __name__ == "__main__":
    unittest.main()
