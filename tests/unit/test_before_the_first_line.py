#!/usr/bin/env python3
"""A zone's first fight is counted like every other (issues #282, #281).

The zone change makes an encounter, which counts what comes from then on:
the group buffing up, topping up at full health and taking a trap's hit on
the way to the first pull. Until this rule the zone's first BEGIN_COMBAT
kept that encounter, so the fight read every heal, overheal, absorb, hit
taken, hit dealt, taunt and proc since the zone began over its own length,
and a player back on a new unit id before the line left their figures
under the old one, in the group's totals and on no row.

Now the line opens a new encounter, as for a later fight: of what came
before it the fight takes the group's hits on enemies of the last 10 s
(waiting_hits), and nothing else. A session that opens mid-fight has no
BEGIN_COMBAT line: its combat is still listed from the zone's encounter at
its END_COMBAT, with everything since the session began.
"""

import unittest

from tests.unit.test_companions import _companion_added
from tests.unit.test_healing_done import HOT_B, INFOS, _row, heal
from tests.unit.test_healing_sources import (
    BARRIER,
    SHIELD_INFOS,
    _source,
    absorb,
    effect,
)
from tests.unit.test_hits_before_line import (
    BASE,
    Engine,
    _player,
    add,
    boss,
    builds,
    died_xp,
    fight,
    group_damage,
    hit,
    row,
    trash,
)

BITE = 81000   # the boss's attack
TAUNT = 38254  # the taunting skill


def bite(ts, target, damage):
    """The boss hits the player *target* (a unit state) for *damage*."""
    return f"{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,{damage},0,{ts},{BITE},{boss()},{target}"


def taunt(ts, player):
    """A taunting skill's hit and the TAUNTED line that shares its cast id,
    which names the skill."""
    return (hit(ts, player, 1000, boss(), cast=ts),
            f"{ts},COMBAT_EVENT,TAUNTED,GENERIC,0,0,0,{ts},{TAUNT},{_player(player)},{boss()}")


def cast(ts, player):
    """A BEGIN_CAST by *player* on themselves: the line a player's pools
    are read from."""
    return f"{ts},BEGIN_CAST,0,F,{ts},12345,{_player(player)},*"


def buffing_up(at):
    """What a group does on its way to the first pull, over 3 s from *at*:
    a heal with overheal, a HoT tick at full health, a barrier taking a
    hit, a hit that reaches health, and a taunt."""
    return (
        heal(at, _player(2), _player(1), 7777, 2222),
        heal(at + 500, _player(2), _player(3), 0, 5000, "HOT_TICK", HOT_B),
        effect(at + 1000, "GAINED", BARRIER, _player(2), _player(1)),
        absorb(at + 1500, _player(1), 555),
        bite(at + 2000, _player(1, 15000), 4444),
        *taunt(at + 3000, 1),
    )


# From 4 s to 7 s after the zone change
BUFFING_UP = buffing_up(4000)
# The fight, 96 s later: 30 s, one hit and one heal
PULL = fight(104000, 134000,
             hit(105000, 1, 10000, boss(890000)),
             heal(106000, _player(2), _player(1), 1000))


def _first(*before, pull=PULL, base=()):
    """The zone's first fight after *before* (lines since the zone change)."""
    return Engine(BASE + INFOS + SHIELD_INFOS + list(base)).feed([*before, *pull]).fights[0]


class TestTheTalliesStartAtTheLine(unittest.TestCase):
    """Issue #282: what was tallied before the zone's first line is no
    fight's."""

    def setUp(self):
        self.entry = _first(*BUFFING_UP)

    def test_a_heal_minutes_before_the_line_is_not_the_fights(self):
        healer = _row(self.entry, "2")
        self.assertEqual(healer["healing"], 1000)
        done = healer["healing_done"]
        self.assertEqual((done["landed"], done["overheal"]), (1000, 0))
        self.assertEqual([(a["landed"], a["overheal"]) for a in done["abilities"]], [(1000, 0)])

    def test_nor_what_the_healed_player_received(self):
        taken = _row(self.entry, "1")["taken"]
        self.assertEqual((taken["healed"], taken["overheal"]), (1000, 0))
        # The HoT tick at full health before the line was all overheal
        self.assertEqual(_row(self.entry, "3")["taken"]["overheal"], 0)

    def test_nor_an_absorb_or_a_hit_on_a_player(self):
        taken = _row(self.entry, "1")["taken"]
        self.assertEqual((taken["absorbed"], taken["total"]), (0, 0))
        self.assertEqual(taken["sources"], [])

    def test_the_healing_tab_reads_the_same_fight(self):
        healing = self.entry.healing
        self.assertEqual((healing["landed"], healing["overheal"]), (1000, 0))
        source = _source(self.entry, "2")
        self.assertEqual(source["heal"]["landed"], 1000)
        self.assertEqual(source["shield"]["absorbed"], 0)
        self.assertEqual(healing["shields"], [])

    def test_nor_a_taunt(self):
        self.assertEqual(_row(self.entry, "1")["taunts"], [])

    def test_the_same_in_the_fight_are_its_own(self):
        """The same lines after the line: every figure the tests above read
        as nothing."""
        entry = _first(pull=fight(104000, 134000, hit(105000, 1, 10000, boss(890000)),
                                  *buffing_up(106000)))
        healer, tank = _row(entry, "2"), _row(entry, "1")
        self.assertEqual(healer["healing"], 7777)
        self.assertEqual(healer["healing_done"]["overheal"], 2222 + 5000)
        self.assertEqual((tank["taken"]["healed"], tank["taken"]["absorbed"],
                          tank["taken"]["total"]), (7777, 555, 4444))
        self.assertEqual([t["count"] for t in tank["taunts"]], [1])

    def test_a_heal_in_the_moments_before_the_line_is_not_taken_either(self):
        """As between two fights: a fight's line takes the group's hits on
        enemies from its last 10 s, and no heal or hit on a player."""
        entry = _first(heal(103000, _player(2), _player(1), 7777, 2222),
                       bite(103500, _player(1, 15000), 4444))
        self.assertEqual(_row(entry, "2")["healing"], 1000)
        self.assertEqual(_row(entry, "1")["taken"]["total"], 0)

    def test_as_in_a_later_fight(self):
        """The zone's second fight with the same lines before it reads the
        same figures as its first."""
        second = fight(204000, 234000, hit(205000, 1, 10000, boss(880000)),
                       heal(206000, _player(2), _player(1), 1000))
        between = [heal(150000, _player(2), _player(1), 7777, 2222),
                   absorb(151000, _player(1), 555),
                   bite(152000, _player(1, 15000), 4444)]
        first, later = Engine(BASE + INFOS + SHIELD_INFOS).feed(
            [*BUFFING_UP, *PULL, *between, *second]).fights
        for unit in ("1", "2"):
            ours, theirs = _row(first, unit), _row(later, unit)
            self.assertEqual(ours["healing"], theirs["healing"])
            self.assertEqual(ours["healing_done"]["overheal"], theirs["healing_done"]["overheal"])
            for key in ("healed", "overheal", "absorbed", "total"):
                self.assertEqual(ours["taken"][key], theirs["taken"][key], key)

    def test_the_encounter_at_the_line_holds_nothing_from_before_it(self):
        """Every table the zone's encounter fills as lines come is empty in
        the fight's at its line, or the fight's own object: a table added
        to CombatEncounter later starts with the fight too."""
        engine = Engine(BASE + INFOS + SHIELD_INFOS)
        engine.feed([*BUFFING_UP, hit(8000, 2, 30000, boss(870000))])
        before = engine.analyzer.current_encounter
        self.assertTrue(before.taken and before.player_healing and before.player_damage
                        and before.player_taunts and before.enemy_damage)
        engine.feed(["104000,BEGIN_COMBAT"])
        enc = engine.analyzer.current_encounter
        self.assertIsNot(enc, before)
        # What the zone keeps from fight to fight, what the zone's encounter
        # saw that is no tally, and what the line sets
        kept = {"players", "enemies", "pet_ownership", "companions", "companion_units",
                "time_dead", "boss_health"}
        set_at_the_line = {"located", "opening", "start_time", "in_combat"}
        for name, empty in vars(type(enc)()).items():
            if name in kept | set_at_the_line:
                continue
            with self.subTest(name):
                held = getattr(enc, name)
                if isinstance(empty, (dict, set, list, int, bool, type(None))):
                    self.assertEqual(held, empty)
                else:
                    self.assertIsNot(held, getattr(before, name))
        self.assertEqual(set(enc.players), {"1", "2", "3"})
        self.assertIs(enc.time_dead, before.time_dead)
        self.assertIs(enc.boss_health, before.boss_health)


class TestWhatTheZoneSawIsKept(unittest.TestCase):
    """Not tallies, and no fight ended to carry them into the zone's first:
    the pools a role is read from, how the bosses stood, and who is dead
    (the last in test_death_recap)."""

    def test_a_player_with_no_cast_in_the_fight_keeps_their_pools(self):
        """@third casts on the way in and not in a short first fight: their
        pools are the ones the zone showed, not none, which would read a
        tank as a damage dealer."""
        entry = _first(cast(4000, 3),
                       pull=fight(104000, 110000, hit(105000, 1, 10000, boss(890000))))
        third = _row(entry, "3")
        self.assertEqual((third["h"], third["m"], third["s"]), (20000, 26657, 13021))

    def test_a_later_fight_reads_the_pools_from_its_own_casts(self):
        """The pools are read anew from each later fight's casts, lower ones
        too, and a fight with none has the last ones read (issue #287)."""
        lower = cast(305000, 3).replace("/20000,", "/18000,")
        fights = Engine(BASE + INFOS).feed([
            cast(4000, 3), *PULL,
            *fight(204000, 210000, hit(205000, 1, 10000, boss(880000))),
            *fight(304000, 310000, lower, hit(305500, 1, 10000, boss(870000))),
            *fight(404000, 410000, hit(405000, 1, 10000, boss(860000)))]).fights
        self.assertEqual([_row(f, "3")["h"] for f in fights], [20000, 20000, 18000, 18000])

    def test_a_boss_killed_in_the_moments_before_the_line_is_a_kill(self):
        """The group kills the boss as the logging player's client enters
        combat: its last hits and its health at 0 come before the line, its
        death line after. The fight takes the hits, and reads the ending
        from how the boss stood on them."""
        entry = _first(
            hit(26000, 2, 500000, boss(500000)),
            hit(27900, 3, 500000, boss(0)),
            pull=["28000,BEGIN_COMBAT", *builds(28001, 1, 2, 3),
                  died_xp(28100, 3, boss(0)), "34000,END_COMBAT"])
        self.assertEqual(group_damage(entry), 1000000)
        self.assertEqual((entry.pull["outcome"], entry.pull["boss_died"]), ("kill", True))
        self.assertEqual(entry.pull["health_start"], 50.0)


class TestTheGroupsHitsBeforeTheLine(unittest.TestCase):
    """The zone's first fight takes the hits before its line as a later
    fight does (waiting_hits): the last 10 s of them, once."""

    PULL = fight(28000, 41000, hit(29000, 2, 100000, boss(770000)),
                 hit(38000, 3, 100000, boss(670000)))

    def test_a_hit_in_the_last_ten_seconds_counts_at_its_own_time(self):
        entry = _first(hit(26000, 1, 30000, boss(870000)), pull=self.PULL)
        self.assertEqual(group_damage(entry), 230000)
        self.assertAlmostEqual(entry.duration_s, 13.0)
        self.assertAlmostEqual(entry.dps_time_s, 12.0)
        self.assertEqual(row(entry, "@brainsnorkel")["damage"]["total"], 30000)

    def test_an_earlier_hit_does_not(self):
        """A pack the group pulled and left 20 s before the line."""
        entry = _first(hit(8000, 1, 30000, trash(970000)), pull=self.PULL)
        self.assertEqual(group_damage(entry), 200000)
        self.assertAlmostEqual(entry.dps_time_s, 9.0)
        self.assertEqual(row(entry, "@brainsnorkel")["dps"], 0)

    def test_nor_a_hit_on_an_enemy_dead_before_the_line(self):
        """Killed on the way in, 2 s before the line: gone before it, as
        the opener drops it."""
        entry = _first(hit(26000, 1, 40000, add(0)), died_xp(26001, 1, add(0)), pull=self.PULL)
        self.assertEqual(group_damage(entry), 200000)

    def test_an_enemy_hit_only_before_the_line_is_the_fights(self):
        entry = _first(hit(26000, 1, 30000, add(20000)), pull=self.PULL)
        self.assertEqual(group_damage(entry), 230000)

    def test_a_blip_takes_none_and_the_next_fight_does(self):
        """The zone's first combat is a blip: the hit before it waits for
        the fight after, as a blip later in the zone leaves it."""
        fights = Engine(BASE + INFOS).feed([
            hit(21000, 1, 30000, boss(870000)),
            "22000,BEGIN_COMBAT", hit(22100, 2, 5000, boss(865000)), "22300,END_COMBAT",
            *self.PULL]).fights
        self.assertEqual([group_damage(f) for f in fights], [5000, 230000])

    def test_a_fight_met_only_before_its_line_is_listed(self):
        """No line of its own between the group and an enemy: the hit it
        takes is the meeting."""
        fights = Engine(BASE + INFOS).feed([
            hit(26000, 1, 30000, boss(870000)),
            "28000,BEGIN_COMBAT", *builds(28001, 1, 2, 3), "38000,END_COMBAT"]).fights
        self.assertEqual([group_damage(f) for f in fights], [30000])


class TestWhatIsAskedOfTheMomentsBeforeALine(unittest.TestCase):
    """Two things the engine asks of the time before a zone's first line:
    whether a player taunted, which the session's rules on a tank read as
    they did when that fight was the zone's encounter, and when the group
    and an enemy last met, as between two fights."""

    QUIET = ("104000,BEGIN_COMBAT", *builds(104001, 1, 2, 3), "114000,END_COMBAT")

    def _taunter(self, lines):
        engine = Engine(BASE + INFOS).feed(lines)
        analyzer = engine.analyzer
        return engine.fights, analyzer.build_issues.has_taunted(
            analyzer._scribing_player_key("1"))

    def test_a_taunt_before_the_zones_first_line_marks_the_taunter(self):
        """On no fight's row (issue #285), and a taunter for the session,
        which the rules on a tank read."""
        fights, taunter = self._taunter([*taunt(103700, 1), *PULL])
        self.assertEqual(_row(fights[0], "1")["taunts"], [])
        self.assertTrue(taunter)

    def test_a_taunt_before_a_later_fights_line_marks_no_one_as_before(self):
        """Not changed here: what a fight takes from the moments before
        its line, taunts first, is issue #285."""
        fights, taunter = self._taunter([
            *PULL, *taunt(203700, 1),
            *fight(204000, 234000, hit(205000, 1, 10000, boss(880000)))])
        self.assertEqual([_row(f, "1")["taunts"] for f in fights], [[], []])
        self.assertFalse(taunter)

    def test_no_taunt_no_taunter(self):
        self.assertFalse(self._taunter(PULL)[1])

    def test_an_enemy_met_just_before_the_line_lists_the_combat(self):
        """The boss hits a player 2 s before the line, and nothing passes
        between the group and an enemy in the combat: that meeting counts,
        though the group had hit the boss 100 s before the line, the
        zone's first meeting."""
        fights = Engine(BASE + INFOS).feed([
            hit(4000, 1, 30000, boss(870000)), bite(102000, _player(1, 15000), 4444),
            *self.QUIET]).fights
        self.assertEqual(len(fights), 1)

    def test_as_does_an_enemys_cast_at_a_player(self):
        fights = Engine(BASE + INFOS).feed([
            hit(4000, 1, 30000, boss(870000)),
            f"102000,BEGIN_CAST,0,F,102000,{BITE},{boss()},{_player(1)}",
            *self.QUIET]).fights
        self.assertEqual(len(fights), 1)

    def test_an_enemy_met_long_before_the_line_does_not(self):
        fights = Engine(BASE + INFOS).feed([
            hit(4000, 1, 30000, boss(870000)), bite(80000, _player(1, 15000), 4444),
            *self.QUIET]).fights
        self.assertEqual(len(fights), 0)


BACK_ON_40 = ('26500,UNIT_ADDED,40,PLAYER,F,3,0,F,2,7,"Third Wheel","@third",1003,50,1800,0,'
              'PLAYER_ALLY,T')


class TestBackOnANewUnitBeforeTheLine(unittest.TestCase):
    """Issue #281: @third drops and comes back on unit 40 before the zone's
    first line, which keys their record by 40. What the zone's encounter
    held under 3 stayed there: in the group's totals, on no row."""

    PULL = fight(28000, 41000, hit(29000, 2, 100000, boss(770000)),
                 hit(38000, 40, 100000, boss(670000)), players=(1, 2, 40))

    def test_their_hit_before_the_line_is_on_their_row(self):
        entry = _first(hit(26000, 3, 30000, boss(870000)), BACK_ON_40, pull=self.PULL)
        third = row(entry, "@third")
        self.assertEqual((third["unit_id"], third["damage"]["total"]), ("40", 130000))
        self.assertEqual(group_damage(entry), 230000)
        self.assertEqual(sum(p["damage"]["total"] for p in entry.players if p.get("damage")),
                         group_damage(entry))

    def test_their_companions_hit_is_on_the_companions_row(self):
        entry = _first(hit(26000, 95, 30000, boss(870000)), BACK_ON_40, pull=self.PULL,
                       base=[_companion_added(3000, 95, 3)])
        companion = next(p for p in entry.players if p.get("companion"))
        self.assertEqual(companion["unit_id"].split("-")[0], "c40")
        self.assertEqual(companion["damage"]["total"], 30000)
        self.assertEqual(sum(p["damage"]["total"] for p in entry.players if p.get("damage")),
                         group_damage(entry))

    def test_their_healing_before_the_line_is_in_no_total(self):
        """The 37,306 of the count (one player's healing before a Sunspire
        pull) was in the group's healing and on no row: every heal the
        fight has is on a row."""
        entry = _first(heal(20000, _player(3), _player(1), 37306), BACK_ON_40,
                       pull=[*self.PULL[:-1], heal(30000, _player(40), _player(1), 2000),
                             self.PULL[-1]])
        self.assertEqual(row(entry, "@third")["healing"], 2000)
        self.assertEqual(entry.healing["landed"], 2000)
        self.assertEqual(sum(s["heal"]["landed"] for s in entry.healing["sources"]), 2000)
        self.assertEqual(_row(entry, "1")["taken"]["healed"], 2000)


class TestNoBeginCombatLine(unittest.TestCase):
    """A session that opens mid-fight: the combat has no BEGIN_COMBAT line
    and is listed from the zone's encounter at its END_COMBAT, with every
    hit and heal since the session began. The copies of its hits that
    waited for a line are no later fight's."""

    def test_it_is_listed_with_all_it_counted(self):
        engine = Engine(BASE + INFOS).feed([
            hit(4000, 1, 30000, boss(870000)),
            heal(5000, _player(2), _player(1), 3000),
            hit(30000, 2, 50000, boss(820000))])
        zones = engine.analyzer.current_encounter
        fights = engine.feed(["40000,END_COMBAT"]).fights
        self.assertEqual([group_damage(f) for f in fights], [80000])
        self.assertIs(engine.analyzer.current_encounter, zones)
        self.assertEqual(zones.player_healing, {"2": 3000})
        self.assertAlmostEqual(fights[0].duration_s, 36.0)

    def test_the_next_fight_counts_none_of_its_hits_again(self):
        fights = Engine(BASE + INFOS).feed([
            hit(4000, 1, 30000, boss(870000)),
            hit(39000, 2, 50000, add(40000)),
            "40000,END_COMBAT",
            *fight(42000, 52000, hit(43000, 3, 10000, trash(960000)))]).fights
        self.assertEqual([group_damage(f) for f in fights], [80000, 10000])

    def test_nor_when_it_was_a_blip(self):
        """Under a second from its first line to END_COMBAT, it settles
        nothing (waiting_hits): its hit is its own all the same."""
        fights = Engine(BASE + INFOS).feed([
            hit(39500, 2, 50000, add(40000)),
            "40000,END_COMBAT",
            *fight(42000, 52000, hit(43000, 3, 10000, trash(960000)))]).fights
        self.assertEqual([group_damage(f) for f in fights], [50000, 10000])

    def test_carried_on_by_the_game_it_keeps_its_hits_once(self):
        """END_COMBAT and BEGIN_COMBAT 36 ms apart: the same fight, its
        encounter the zone's still, and the fight after it takes none."""
        fights = Engine(BASE + INFOS).feed([
            hit(4000, 1, 30000, boss(870000)),
            hit(29000, 2, 50000, boss(820000)),
            "30031,END_COMBAT",
            "30067,BEGIN_COMBAT", *builds(30067, 1, 2, 3),
            hit(35000, 1, 20000, boss(800000)),
            "40000,END_COMBAT",
            *fight(42000, 52000, hit(43000, 3, 10000, trash(960000)))]).fights
        self.assertEqual([group_damage(f) for f in fights], [100000, 10000])


class TestACombatThatNeverEnded(unittest.TestCase):

    def test_a_second_line_with_no_end_between_keeps_the_encounter(self):
        """Two BEGIN_COMBAT lines and no END_COMBAT between them: the
        combat's line came, so its encounter is the fight's and counts on."""
        engine = Engine(BASE + INFOS)
        engine.feed(["10000,BEGIN_COMBAT", *builds(10001, 1, 2, 3),
                     hit(11000, 1, 30000, boss(870000))])
        first = engine.analyzer.current_encounter
        engine.feed(["20000,BEGIN_COMBAT", *builds(20001, 1, 2, 3),
                     hit(21000, 2, 50000, boss(820000)), "30000,END_COMBAT"])
        self.assertIs(engine.analyzer.current_encounter, first)
        self.assertEqual([group_damage(f) for f in engine.fights], [80000])


if __name__ == "__main__":
    unittest.main()
