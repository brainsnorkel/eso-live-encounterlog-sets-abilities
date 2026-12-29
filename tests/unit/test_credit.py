"""Credited DPS (src/credit.py, issue #576): what a player's buffs and
debuffs added to the others' hits on the bosses."""

import os
import random
import sys
import unittest
from math import log

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

import credit
from credit import BY_SHARED_ID, NAMED, REPLACED, Attacker, Stand
from credit_table import EFFECTS, INDEX, SET, SKILL, Source
from damage_stats import FightDamage

TANK, HEALER, DD, DD2 = "1", "2", "3", "4"
BOSS = "70"


class TestCriticalShare(unittest.TestCase):

    def test_the_critical_damage_on_the_bosses_is_kept(self):
        fight = FightDamage()
        for result, hit, boss in (("DAMAGE", 100, True), ("CRITICAL_DAMAGE", 250, True),
                                  ("DOT_TICK_CRITICAL", 50, True), ("DOT_TICK", 30, True),
                                  ("DAMAGE_SHIELDED", 7, True), ("CRITICAL_DAMAGE", 1000, False)):
            fight.note("1", 5000, hit, result, "9", False, "70" if boss else "71", boss)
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


if __name__ == "__main__":
    unittest.main()
