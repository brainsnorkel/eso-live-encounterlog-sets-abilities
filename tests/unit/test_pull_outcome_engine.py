#!/usr/bin/env python3
"""Kill or wipe and time dead from the engine (issues #168 and #169): a
synthetic log of three players and a boss, through the analyzer."""

import unittest

from esolog_tail import ESOLogAnalyzer, FightHistory

EPOCH = 1755729685851
BOSS_MAX = 287485

_PLAYER = "22762/22762,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"
_DEAD = "0/22762,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"


def _boss(health):
    return f"{health}/{BOSS_MAX},0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"


def _hit(ts, player, boss_health, hit=1000, boss=70):
    return (f"{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,0,{hit},0,{ts},12437,"
            f"{player},{_PLAYER},{boss},{_boss(boss_health)}")


_MORE_PLAYERS = [
    '2000,UNIT_ADDED,4,PLAYER,F,4,0,F,5,1,"Necro Friend","@necro",1708524619155578002,50,900,0,PLAYER_ALLY,T',
    '2000,UNIT_ADDED,5,PLAYER,F,5,0,F,3,1,"Blade Friend","@blade",1708524619155578003,50,900,0,PLAYER_ALLY,T',
]
_VROL = '2600,UNIT_ADDED,71,MONSTER,F,0,105700,T,0,0,"Captain Vrol","",0,50,160,0,HOSTILE,F'


def _died(ts, player, boss_health=BOSS_MAX // 2, boss=70):
    """The boss killed *player*; the line carries the boss's state too."""
    return (f"{ts},COMBAT_EVENT,DIED,PHYSICAL,0,0,0,985157,12437,"
            f"{boss},{_boss(boss_health)},{player},{_DEAD}")


def _struck(ts, player, boss, boss_health=BOSS_MAX):
    """Boss unit *boss* hit *player*, who lived: a line that carries a unit
    the players have not damaged."""
    return (f"{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,0,500,0,{ts},12437,"
            f"{boss},{_boss(boss_health)},{player},{_PLAYER}")


def _healed(ts, player):
    return (f"{ts},COMBAT_EVENT,HEAL,MAGIC,0,500,0,{ts},22250,"
            f"1,{_PLAYER},{player},{_PLAYER}")


def _boss_died(ts, boss=70, by=1):
    return (f"{ts},COMBAT_EVENT,DIED_XP,PHYSICAL,0,32,0,985855,217348,"
            f"{by},{_PLAYER},{boss},{_boss(0)}")


def _enemy(unit_id, monster_id, name, at=2500):
    return (f'{at},UNIT_ADDED,{unit_id},MONSTER,F,0,{monster_id},T,0,0,'
            f'"{name}","",0,50,160,0,HOSTILE,F')


def _later(ts):
    """A line with nothing in it for the fight: the log goes on, and a
    fight the group fought on after its END_COMBAT is built again
    (waiting_hits)."""
    return f"{ts},HEALTH_REGEN,50,2,{_PLAYER}"


# A pair whose title is its own, not its members' names joined
TITLES = {"975": "Hunter-Killers Negatrix and Positrox"}

class TestPullFromTheEngine(unittest.TestCase):

    def _run(self, lines, zone_id="1196", zone_name="Kyne's Aegis", bosses=None):
        analyzer = ESOLogAnalyzer()
        analyzer.fight_history = FightHistory()
        base = [
            f'5,BEGIN_LOG,{EPOCH},15,"NA Megaserver","en","eso.live.12.1"',
            f'1000,ZONE_CHANGED,{zone_id},"{zone_name}",VETERAN',
            '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,117,7,"Beam Hal","@me",17085246191555785013,50,3084,0,PLAYER_ALLY,T',
            '2000,UNIT_ADDED,2,PLAYER,F,2,0,F,6,1,"Templar Friend","@templar",1708524619155578000,50,787,0,PLAYER_ALLY,T',
            '2000,UNIT_ADDED,3,PLAYER,F,3,0,F,4,1,"Warden Friend","@warden",1708524619155578001,50,900,0,PLAYER_ALLY,T',
        ]
        base += bosses if bosses is not None else [_enemy(70, 105634, "Lord Falgravn")]
        for line in base + lines:
            entry = analyzer.log_parser.parse_line(line)
            if entry is not None:
                analyzer.process_log_entry(entry)
        return analyzer.fight_history.fights

    def test_twin_titles_ignore_damage_and_unit_order(self):
        pairs = [
            ("1478", "Lucent Citadel", ("121166", "Count Ryelaz"), ("121469", "Zilyesset")),
            ("725", "Maw of Lorkhaj", ("60374", "Vashai"), ("60375", "S'kinrai")),
            ("1548", "Ossein Cage", ("125497", "Jynorah"), ("125521", "Skorkhif")),
            ("1344", "Dreadsail Reef", ("107011", "Lylanar"), ("107180", "Turlassil")),
            ("975", "Halls of Fabrication", ("76597", "Hunter-Killer Negatrix"), ("76664", "Hunter-Killer Positrox")),
        ]
        for zone_id, zone, first, second in pairs:
            for damage in ((1000, 500), (500, 1000), (1000, 1000)):
                for reverse in (False, True):
                    with self.subTest(zone=zone, damage=damage, reverse=reverse):
                        bosses = [_enemy(70, *first), _enemy(71, *second)]
                        if reverse:
                            bosses.reverse()
                        fight = self._run([
                            '10000,BEGIN_COMBAT',
                            _hit(11000, 1, BOSS_MAX // 2, damage[0]),
                            _hit(12000, 1, BOSS_MAX // 2, damage[1], boss=71),
                            '20000,END_COMBAT'], zone_id, zone, bosses)[0]
                        self.assertEqual(fight.boss_name, TITLES.get(zone_id, f"{first[1]} and {second[1]}"))
                        main = second if damage[1] > damage[0] or (
                            damage[1] == damage[0] and reverse) else first
                        self.assertEqual(fight.pull["boss"], main[1])
                        self.assertEqual(fight.pull["outcome"], "left")
                        self.assertAlmostEqual(fight.pull["health_left"], 50.0, places=1)

    def test_a_twin_up_again_as_the_group_dies_is_a_wipe(self):
        """A twin that goes down while the other lives gets up again at 30%,
        and no line takes its death back (issue #382)."""
        twins = [_enemy(70, "121469", "Zilyesset"), _enemy(71, "121166", "Count Ryelaz")]
        down = ['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 2000),
                _hit(11500, 1, BOSS_MAX // 5, 1000, boss=71), _boss_died(12000)]
        up_again = _hit(15000, 1, BOSS_MAX * 3 // 10)
        deaths = [_died(16000, 2, BOSS_MAX * 3 // 10), _died(17000, 3, BOSS_MAX * 3 // 10)]
        end = ['20000,END_COMBAT']
        partner_dies = _boss_died(18000, boss=71)
        for lines, outcome, boss, left in (
                ([up_again, *deaths], "wipe", "Zilyesset", 30.0),
                # The group dead before it was up again: its twin is named
                ([_died(13000, 2, 0), _died(14000, 3, 0)], "wipe", "Count Ryelaz", 20.0),
                ([up_again], "left", "Zilyesset", 30.0),
                # One twin down and the other never: the group standing,
                # and the writer dead
                ([], "left", "Count Ryelaz", 20.0),
                ([_died(13000, 1, 0)], "unseen", "Count Ryelaz", 20.0),
                ([up_again, *deaths, partner_dies, _boss_died(18500)], "kill", "Zilyesset", 0.0),
                # Its second death not seen, the group standing
                ([up_again, partner_dies], "kill", "Zilyesset", 30.0)):
            with self.subTest(outcome=outcome, boss=boss, left=left):
                fight = self._run(down + lines + end, "1478", "Lucent Citadel", twins)[0]
                self.assertEqual((fight.pull["outcome"], fight.pull["boss"]), (outcome, boss))
                self.assertAlmostEqual(fight.pull["health_left"], left, places=1)
                self.assertEqual(fight.boss_name, "Count Ryelaz and Zilyesset")

    def test_one_dead_of_twins_that_die_once_is_no_kill(self):
        """The first takes the more damage and dies, and the group with it; or
        the second, last seen at 20% with no death line, may have died out of
        sight or been left: the log did not show a kill."""
        for zone_id, zone, first, second in (
                ("1548", "Ossein Cage", ("125497", "Jynorah"), ("125521", "Skorkhif")),
                ("1344", "Dreadsail Reef", ("107011", "Lylanar"), ("107180", "Turlassil")),
                ("975", "Halls of Fabrication", ("76597", "Hunter-Killer Negatrix"), ("76664", "Hunter-Killer Positrox"))):
            with self.subTest(zone=zone):
                self._one_dead_is_no_kill(zone_id, zone, first, second)

    def _one_dead_is_no_kill(self, zone_id, zone, first, second):
        twins = [_enemy(70, *first), _enemy(71, *second)]
        lines = ['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 2000),
                 _hit(11500, 1, BOSS_MAX // 5, 1000, boss=71), _boss_died(12000)]
        for end, outcome, boss in (([_died(13000, 2, 0), _died(14000, 3, 0)], "wipe", second[1]),
                                   ([], "left", second[1]),
                                   ([_boss_died(14000, boss=71)], "kill", first[1])):
            with self.subTest(outcome=outcome):
                fight = self._run(lines + end + ['20000,END_COMBAT'], zone_id, zone, twins)[0]
                self.assertEqual((fight.pull["outcome"], fight.pull["boss"]), (outcome, boss))
                self.assertEqual(fight.boss_name, TITLES.get(zone_id, f"{first[1]} and {second[1]}"))

    def test_a_twin_never_hit_is_up(self):
        """One twin is hit and dies; the other, never hit, kills the group.
        A line carried it at full health, so the pull is no kill (issue
        #462). Out of the list, the same fight reads as a kill as before."""
        for zone_id, zone, first, second in (
                ("1478", "Lucent Citadel", ("121166", "Count Ryelaz"), ("121469", "Zilyesset")),
                ("1344", "Dreadsail Reef", ("107011", "Lylanar"), ("107180", "Turlassil"))):
            twins = [_enemy(70, *first), _enemy(71, *second)]
            lines = ['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 2000), _boss_died(12000),
                     _died(13000, 2, BOSS_MAX, boss=71), _died(14000, 3, BOSS_MAX, boss=71),
                     '20000,END_COMBAT']
            with self.subTest(zone=zone):
                pull = self._run(lines, zone_id, zone, twins)[0].pull
                self.assertEqual((pull["outcome"], pull["boss"], pull["health_left"]),
                                 ("wipe", second[1], 100.0))
                self.assertEqual(pull["bosses"], [first[1], second[1]])
                self.assertEqual(pull["twins_died"], [first[1]])
        pull = self._run(lines, "1196", "Kyne's Aegis", twins)[0].pull
        self.assertEqual((pull["outcome"], pull["bosses"]), ("kill", [first[1]]))

    def test_a_twin_at_0_with_no_death_line_and_the_group_dead_is_a_wipe(self):
        """Positrox last seen at 0 with no death line, Negatrix up, the group
        dead (a pull of 2026-01-26 that read as a kill): a wipe, named after
        Negatrix (issue #462)."""
        twins = [_enemy(70, "76664", "Hunter-Killer Positrox"),
                 _enemy(71, "76597", "Hunter-Killer Negatrix")]
        lines = ['10000,BEGIN_COMBAT', _hit(11000, 1, 0, 3000),
                 _hit(11500, 1, BOSS_MAX * 3 // 4, 1000, boss=71),
                 _died(13000, 2, BOSS_MAX * 3 // 4, boss=71),
                 _died(14000, 3, BOSS_MAX * 3 // 4, boss=71), '20000,END_COMBAT']
        pull = self._run(lines, "975", "Halls of Fabrication", twins)[0].pull
        self.assertEqual((pull["outcome"], pull["boss"], pull["twins_died"]),
                         ("wipe", "Hunter-Killer Negatrix", []))
        self.assertAlmostEqual(pull["health_left"], 75.0, places=0)
        pull = self._run(lines, "1196", "Kyne's Aegis", twins)[0].pull
        self.assertEqual(pull["outcome"], "kill")

    def test_a_twin_that_died_before_the_cut_had_died_in_the_pull(self):
        """The log cuts the pull in two as the writer dies, and only the
        first part holds the twin's death line."""
        twins = [_enemy(70, "121469", "Zilyesset"), _enemy(71, "121166", "Count Ryelaz")]
        for other_hit in (500, 5000):  # whichever took more in the second part
            for other_dies, outcome in ((True, "kill"), (False, "left")):
                with self.subTest(other_hit=other_hit, other_dies=other_dies):
                    fights = self._run([
                        '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 2000), _boss_died(12000),
                        _hit(13000, 1, BOSS_MAX * 3 // 10), _hit(13500, 1, BOSS_MAX // 5, 1000, boss=71),
                        _died(14000, 1, BOSS_MAX * 3 // 10), '20000,END_COMBAT', _healed(25000, 1),
                        '30000,BEGIN_COMBAT', _hit(31000, 1, BOSS_MAX * 3 // 10),
                        _hit(32000, 1, BOSS_MAX // 5, other_hit, boss=71),
                        *([_boss_died(33000, boss=71)] if other_dies else []),
                        '40000,END_COMBAT'], "1478", "Lucent Citadel", twins)
                    self.assertEqual([f.pull["outcome"] for f in fights], ["unseen", outcome])
                    self.assertEqual([f.pull["continues"] for f in fights], [False, True])
                    self.assertIn("Zilyesset", fights[1].pull["twins_died"])

    def test_one_twin_identifies_the_pair_without_inventing_partner_health(self):
        for member, partner in ((("121166", "Count Ryelaz"), ("121469", "Zilyesset")),
                                (("121469", "Zilyesset"), ("121166", "Count Ryelaz"))):
            for partner_hit in (0, 25):
                with self.subTest(member=member[1], partner_hit=partner_hit):
                    bosses = [_enemy(70, *member)]
                    lines = ['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 975)]
                    if partner_hit:
                        bosses.append(_enemy(71, *partner))
                        lines.append(_hit(12000, 1, BOSS_MAX * 9 // 10, partner_hit, boss=71))
                    lines += [_died(13000, 2), _died(14000, 3), '20000,END_COMBAT']
                    fight = self._run(lines, "1478", "Lucent Citadel", bosses)[0]
                    self.assertEqual(fight.boss_name, "Count Ryelaz and Zilyesset")
                    # The partner only when it was hit, however little (#382)
                    seen = [member[1], partner[1]] if partner_hit else [member[1]]
                    self.assertEqual(fight.pull["bosses"], seen)
                    self.assertEqual(list(fight.pull["health"]), seen)
                    self.assertEqual(fight.pull["outcome"], "wipe")
                    # The same log without a recognized ID has identical combat facts.
                    plain = self._run(lines, "1478", "Lucent Citadel",
                                      [line.replace(member[0], "999999") for line in bosses])[0]
                    own = ("encounter_id", "bosses", "health", "twins_died")
                    self.assertEqual({k: v for k, v in fight.pull.items() if k not in own},
                                     {k: v for k, v in plain.pull.items() if k not in own})
                    self.assertEqual(plain.pull["bosses"], [member[1]])
                    self.assertEqual(set(plain.pull["health"]), {member[1]})
                    self.assertEqual(plain.pull["encounter_id"], "")
                    for field in ("group_dps", "group_boss_dps", "duration_s", "time_dead"):
                        self.assertEqual(getattr(fight, field), getattr(plain, field))

    def test_unknown_ids_other_zones_and_chain_pulls_keep_the_old_title(self):
        cases = [
            ("725", [_enemy(70, "121469", "Zilyesset")], []),
            ("1478", [_enemy(70, "999999", "Zilyesset")], []),
            ("1478", [_enemy(70, "121469", "Zilyesset"), _enemy(71, "999999", "Another Boss")],
             [_hit(12000, 1, BOSS_MAX // 2, 25, boss=71)]),
        ]
        for zone, bosses, extra in cases:
            with self.subTest(zone=zone, bosses=bosses):
                fight = self._run(['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 975),
                                   *extra, '20000,END_COMBAT'], zone, "Test Zone", bosses)[0]
                self.assertEqual(fight.boss_name, "Zilyesset")
                self.assertEqual(fight.pull["encounter_id"], "")

    def test_an_undamaged_twin_in_the_session_does_not_name_the_fight(self):
        fight = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, boss=71),
            '20000,END_COMBAT'], "1478", "Lucent Citadel",
            [_enemy(70, "121469", "Zilyesset"), _enemy(71, "999999", "Another Boss")])[0]
        self.assertEqual(fight.boss_name, "Another Boss")
        self.assertEqual(fight.pull["encounter_id"], "")

    def test_a_boss_in_several_units_is_killed_when_each_of_them_is(self):
        """Ossein Cage's six Shapers of Flesh are killed one after another:
        with three and five of them dead and the group dead, the pulls of
        2026-12-13 read as kills, the unit that took the most damage having
        its death line."""
        shapers = [_enemy(unit_id, monster_id, "Shaper of Flesh")
                   for unit_id, monster_id in ((70, 125662), (71, 125661), (72, 125663))]
        one_down = ['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 5000), _boss_died(12000),
                    _hit(13000, 1, BOSS_MAX // 2, 1000, boss=71)]
        untouched = [_struck(13500, 1, 72)]
        group_dies = [_died(14000, 2, BOSS_MAX // 2, boss=71), _died(15000, 3, BOSS_MAX // 2, boss=71)]
        rest_die = [_boss_died(16000, boss=71), _hit(17000, 1, BOSS_MAX // 4, 900, boss=72),
                    _boss_died(18000, boss=72)]
        for lines, outcome, left, units in (
                (one_down + untouched + group_dies, "wipe", 50.0, (3, 2)),
                (one_down + untouched, "left", 50.0, (3, 2)),
                (one_down + untouched + rest_die, "kill", 0.0, (3, 0)),
                # The third no line carried: nothing is known of it
                (one_down + group_dies, "wipe", 25.0, (2, 1)),
                (one_down + [_boss_died(16000, boss=71)], "kill", 0.0, (2, 0))):
            with self.subTest(outcome=outcome, left=left, units=units):
                fight = self._run(lines + ['20000,END_COMBAT'], "1548", "Ossein Cage", shapers)[0]
                pull = fight.pull
                self.assertEqual((pull["outcome"], pull["boss"]), (outcome, "Shaper of Flesh"))
                self.assertAlmostEqual(pull["health_left"], left, places=1)
                self.assertEqual((pull["units"], pull["units_up"]), units)
                self.assertEqual(pull["boss_died"], outcome == "kill")
                self.assertEqual(fight.boss_name, "Shaper of Flesh")

    def test_a_boss_that_goes_on_in_another_unit_is_killed_in_that_one(self):
        """Depths of Malatar's Symphony of Blades: the first unit, which
        took the more damage, is removed with no death line once the second
        is there."""
        lines = ['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 10, 9000),
                 '12000,UNIT_ADDED,71,MONSTER,F,0,87202,T,0,0,"Symphony of Blades","",0,50,160,0,HOSTILE,F',
                 '14000,UNIT_REMOVED,70', _hit(15000, 1, BOSS_MAX // 4, 4000, boss=71)]
        group_dies = [_died(16000, 2, BOSS_MAX // 4, boss=71), _died(17000, 3, BOSS_MAX // 4, boss=71)]
        for more, outcome, left in (([_boss_died(18000, boss=71)], "kill", 0.0),
                                    (group_dies, "wipe", 25.0),
                                    ([], "left", 25.0)):
            with self.subTest(outcome=outcome):
                pull = self._run(lines + more + ['20000,END_COMBAT'], "1081", "Depths of Malatar",
                                 [_enemy(70, 85251, "Symphony of Blades")])[0].pull
                self.assertEqual(pull["outcome"], outcome)
                self.assertAlmostEqual(pull["health_left"], left, places=1)
                self.assertAlmostEqual(pull["health_start"], 10.0, places=1)

    def test_units_a_reset_takes_away_before_the_end_were_standing(self):
        """UNIT_REMOVED can come moments before END_COMBAT: no next form
        took the place of those units, so they did not leave."""
        shapers = [_enemy(70, 125662, "Shaper of Flesh"), _enemy(71, 125661, "Shaper of Flesh")]
        pull = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 5000), _boss_died(12000),
            _hit(13000, 1, BOSS_MAX // 2, 1000, boss=71), _died(14000, 2, BOSS_MAX // 2, boss=71),
            _died(15000, 3, BOSS_MAX // 2, boss=71), '19500,UNIT_REMOVED,71',
            '20000,END_COMBAT'], "1548", "Ossein Cage", shapers)[0].pull
        self.assertEqual((pull["outcome"], pull["units_up"]), ("wipe", 1))
        self.assertAlmostEqual(pull["health_left"], 25.0, places=1)
        # Two standing: taken away together, one on each side of END_COMBAT,
        # or one of them seconds before the other
        shapers.append(_enemy(72, 125663, "Shaper of Flesh"))
        lines = ['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 5000), _boss_died(12000),
                 _hit(13000, 1, BOSS_MAX // 2, 1000, boss=71), _hit(13200, 1, BOSS_MAX // 2, 900, boss=72),
                 _died(14000, 2, BOSS_MAX // 2, boss=71), _died(15000, 3, BOSS_MAX // 2, boss=72)]
        for reset in (['19998,UNIT_REMOVED,71', '19999,UNIT_REMOVED,72', '20000,END_COMBAT'],
                      ['19999,UNIT_REMOVED,71', '20000,END_COMBAT', '20001,UNIT_REMOVED,72'],
                      ['15500,UNIT_REMOVED,71', '20000,END_COMBAT']):
            with self.subTest(reset=reset):
                pull = self._run(lines + reset, "1548", "Ossein Cage", shapers)[0].pull
                self.assertEqual((pull["outcome"], pull["units"], pull["units_up"]), ("wipe", 3, 2))
                self.assertAlmostEqual(pull["health_left"], 100 / 3, places=1)
        # A unit added in the fight's last seconds and still there as it
        # ends is no next form of one taken away under LEFT_GAP_MS before
        pull = self._run(lines + [
            _enemy(73, 125663, "Shaper of Flesh", at=16000), _struck(16500, 1, 73),
            '19500,UNIT_REMOVED,71', '20000,END_COMBAT'], "1548", "Ossein Cage", shapers)[0].pull
        self.assertEqual((pull["outcome"], pull["units"], pull["units_up"]), ("wipe", 4, 3))
        self.assertAlmostEqual(pull["health_left"], 50.0, places=1)

    def test_a_corpse_with_no_death_line_is_no_next_form(self):
        """A unit brought to 0 whose death the log wrote no line for stays
        as a corpse. The unit standing over the dead group, removed by the
        reset before END_COMBAT, did not leave for it: no kill."""
        shapers = [_enemy(unit_id, monster_id, "Shaper of Flesh")
                   for unit_id, monster_id in ((70, 125662), (71, 125661), (72, 125663))]
        lines = ['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 5000), _boss_died(12000),
                 _hit(13000, 1, 0, 3000, boss=71), _hit(13200, 1, BOSS_MAX // 2, 900, boss=72),
                 _died(14000, 2, BOSS_MAX // 2, boss=72), _died(15000, 3, BOSS_MAX // 2, boss=72),
                 _died(15500, 1, BOSS_MAX // 2, boss=72)]
        for reset in ([], ['19995,UNIT_REMOVED,72'], ['17000,UNIT_REMOVED,72']):
            with self.subTest(reset=reset):
                pull = self._run(lines + reset + ['20000,END_COMBAT'], "1548", "Ossein Cage", shapers)[0].pull
                self.assertEqual((pull["outcome"], pull["boss_died"]), ("wipe", False))
                self.assertEqual((pull["units"], pull["units_up"]), (3, 1))
                self.assertAlmostEqual(pull["health_left"], 50 / 3, places=1)
        # Two units: the most damaged standing at half and removed 2 s
        # before the end, the other at 0 with no death line
        pull = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 5000), _hit(13000, 1, 0, 3000, boss=71),
            _died(14000, 2), _died(15000, 3), _died(15500, 1), '18000,UNIT_REMOVED,70',
            '20000,END_COMBAT'], "1548", "Ossein Cage", shapers[:2])[0].pull
        self.assertEqual((pull["outcome"], pull["boss_died"]), ("wipe", False))
        self.assertEqual((pull["units"], pull["units_up"]), (2, 1))
        self.assertAlmostEqual(pull["health_left"], 25.0, places=1)

    def test_a_pull_cut_in_two_carries_on_from_the_unit_standing(self):
        """One unit dead and the other at 60% of its own is 30% of the two
        together, and the fight after the cut begins on that unit at 58%."""
        shapers = [_enemy(70, 125662, "Shaper of Flesh"), _enemy(71, 125661, "Shaper of Flesh")]
        fights = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, int(BOSS_MAX * 0.60), 5000),
            _hit(11500, 1, BOSS_MAX // 2, 1000, boss=71), _boss_died(12000, boss=71),
            _died(13000, 1, int(BOSS_MAX * 0.60)), '20000,END_COMBAT', _healed(25000, 1),
            '30000,BEGIN_COMBAT', _hit(31000, 1, int(BOSS_MAX * 0.58)),
            _hit(40000, 1, int(BOSS_MAX * 0.40)), '50000,END_COMBAT'], "1548", "Ossein Cage", shapers)
        first, second = (fight.pull for fight in fights)
        self.assertEqual((first["outcome"], first["units"], first["units_up"]), ("unseen", 2, 1))
        self.assertAlmostEqual(first["health_left"], 30.0, places=1)
        self.assertTrue(first["cut"])
        self.assertTrue(second["continues"])
        self.assertAlmostEqual(second["health_start"], 58.0, places=1)

    def test_units_added_after_the_end_are_the_next_pulls(self):
        """The logging player dead, the group fights on and wipes, and the
        units come back as new ones, which a line carries before the fight
        is built again (waiting_hits): they are not this pull's."""
        shapers = [_enemy(70, 125662, "Shaper of Flesh"), _enemy(71, 125661, "Shaper of Flesh")]
        lines = ['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 5000), _boss_died(12000),
                 _hit(13000, 1, BOSS_MAX // 2, 1000, boss=71), _died(14000, 1, BOSS_MAX // 2, boss=71),
                 '20000,END_COMBAT']
        first = self._run(lines, "1548", "Ossein Cage", shapers)[0].pull
        self.assertEqual((first["outcome"], first["units"], first["units_up"]), ("unseen", 2, 1))
        self.assertAlmostEqual(first["health_left"], 25.0, places=1)
        again = self._run(lines + [
            _hit(20500, 2, BOSS_MAX // 4, 1000, boss=71),
            '22000,UNIT_REMOVED,70', '22001,UNIT_REMOVED,71',
            _enemy(72, 125662, "Shaper of Flesh", at=22500), _enemy(73, 125661, "Shaper of Flesh", at=22500),
            _struck(23000, 2, 72), _later(30000)], "1548", "Ossein Cage", shapers)[0].pull
        self.assertEqual((again["outcome"], again["units"], again["units_up"]), ("unseen", 2, 1))
        # As the group left it: the second unit at a quarter
        self.assertAlmostEqual(again["health_left"], 12.5, places=1)

    def test_a_form_that_leaves_as_the_group_fights_on(self):
        """The logging player dies as Symphony of Blades changes form, the
        second unit there and the first not yet removed: END_COMBAT comes
        between the two, and the group kills the second."""
        lines = ['10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2, 9000),
                 _enemy(71, 87202, "Symphony of Blades", at=17000),
                 _hit(18000, 2, BOSS_MAX // 4, 4000, boss=71), _died(19000, 1, BOSS_MAX // 4, boss=71),
                 '20000,END_COMBAT']
        symphony = [_enemy(70, 85251, "Symphony of Blades")]
        first = self._run(lines, "1081", "Depths of Malatar", symphony)[0].pull
        # Both there as the log's fight ended
        self.assertEqual((first["outcome"], first["units"], first["units_up"]), ("unseen", 2, 2))
        fought_on = [_hit(20500, 2, BOSS_MAX // 8, 1000, boss=71), '21000,UNIT_REMOVED,70',
                     _hit(22500, 3, 0, 1000, boss=71), _boss_died(22600, boss=71, by=3), _later(30000)]
        killed = self._run(lines + fought_on, "1081", "Depths of Malatar", symphony)[0].pull
        self.assertEqual((killed["outcome"], killed["boss_died"], killed["health_left"]), ("kill", True, 0.0))
        self.assertEqual(killed["units"], 1)
        # The first not removed: nothing says it left
        fought_on.remove('21000,UNIT_REMOVED,70')
        standing = self._run(lines + fought_on, "1081", "Depths of Malatar", symphony)[0].pull
        self.assertEqual((standing["outcome"], standing["units"], standing["units_up"]), ("unseen", 2, 1))

    def test_the_boss_dying_is_a_kill(self):
        fights = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2), _died(12000, 2),
            _boss_died(15000), '16000,END_COMBAT'])
        pull = fights[0].pull
        self.assertEqual(pull["outcome"], "kill")
        self.assertEqual(pull["boss"], "Lord Falgravn")
        self.assertEqual(pull["players"], 3)

    def test_two_of_three_dead_at_the_end_is_a_wipe(self):
        fights = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2), _died(12000, 2),
            _died(13000, 3), '20000,END_COMBAT'])
        pull = fights[0].pull
        self.assertEqual(pull["outcome"], "wipe")
        self.assertAlmostEqual(pull["health_left"], 50.0, places=1)
        self.assertEqual(sorted(fights[0].time_dead), ["2", "3"])
        self.assertEqual(fights[0].time_dead["2"], 8000)

    def test_a_player_revived_is_not_dead_at_the_end(self):
        fights = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2), _died(12000, 2),
            _died(12100, 3), _healed(15000, 2), _healed(15000, 3), '20000,END_COMBAT'])
        pull = fights[0].pull
        self.assertEqual(pull["outcome"], "left")
        self.assertEqual(pull["dead_at_end"], [])
        self.assertEqual(fights[0].time_dead, {"2": 3000, "3": 2900})

    def test_the_writer_down_at_the_end_is_lost_sight(self):
        fights = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2), _died(12000, 1),
            '20000,END_COMBAT'])
        self.assertEqual(fights[0].pull["outcome"], "unseen")

    def test_a_boss_under_two_percent_with_the_group_standing_is_a_kill(self):
        fights = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 100), '20000,END_COMBAT'])
        self.assertEqual(fights[0].pull["outcome"], "kill")

    def test_a_fight_without_a_boss_has_no_pull(self):
        fights = self._run(['10000,BEGIN_COMBAT', _died(12000, 2), '20000,END_COMBAT'])
        self.assertIsNone(fights[0].pull)
        self.assertEqual(fights[0].time_dead, {"2": 8000})

    def test_a_fight_starting_where_the_last_stopped_carries_it_on(self):
        fights = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, int(BOSS_MAX * 0.60)),
            _died(12000, 1, int(BOSS_MAX * 0.60)), '20000,END_COMBAT', _healed(25000, 1),
            '30000,BEGIN_COMBAT', _hit(31000, 1, int(BOSS_MAX * 0.59)),
            _hit(40000, 1, int(BOSS_MAX * 0.40)), '50000,END_COMBAT'])
        self.assertEqual(len(fights), 2)
        self.assertFalse(fights[0].pull["continues"])
        self.assertTrue(fights[1].pull["continues"])

    def test_a_death_just_after_the_end_turns_the_verdict(self):
        fights = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2), _died(12000, 2),
            '20000,END_COMBAT', _died(20050, 3)])
        pull = fights[0].pull
        self.assertEqual(pull["outcome"], "wipe")
        self.assertEqual(pull["dead_at_end"], ["2", "3"])

    def test_a_late_death_survives_a_fight_the_game_cut_in_two(self):
        fights = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2), _died(12000, 2),
            '20000,END_COMBAT', _died(20300, 3), '20800,BEGIN_COMBAT',
            _hit(21000, 1, BOSS_MAX // 3), '25000,END_COMBAT'])
        self.assertEqual(len(fights), 1)
        self.assertEqual(fights[0].pull["outcome"], "wipe")
        self.assertEqual(fights[0].pull["dead_at_end"], ["2", "3"])

    def test_the_dead_stay_dead_across_a_cut_pull(self):
        """Five players: the writer and one more die, the fight ends for
        the log; the writer is revived and fights on while the other stays
        down, and two more die: three of five dead at the real end."""
        fights = self._run(_MORE_PLAYERS + [
            '10000,BEGIN_COMBAT', _hit(11000, 1, int(BOSS_MAX * 0.60)),
            _died(12000, 1, int(BOSS_MAX * 0.60)), _died(13000, 2, int(BOSS_MAX * 0.60)),
            '20000,END_COMBAT', _healed(25000, 1),
            '30000,BEGIN_COMBAT', _hit(31000, 1, int(BOSS_MAX * 0.59)),
            _died(40000, 3, int(BOSS_MAX * 0.45)), _died(41000, 4, int(BOSS_MAX * 0.45)),
            '50000,END_COMBAT'])
        self.assertEqual(fights[0].pull["outcome"], "unseen")
        self.assertTrue(fights[0].pull["cut"])
        second = fights[1].pull
        self.assertTrue(second["continues"])
        self.assertEqual(second["dead_at_end"], ["2", "3", "4"])
        self.assertEqual(second["outcome"], "wipe")
        self.assertEqual(fights[1].time_dead["2"], 20000)

    def test_a_late_end_trial_makes_the_last_fight_a_kill(self):
        fights = self._run([
            '10000,BEGIN_COMBAT', _hit(11000, 1, int(BOSS_MAX * 0.03)),
            _died(12000, 1, int(BOSS_MAX * 0.03)), '20000,END_COMBAT',
            '24000,END_TRIAL,13,1351407,T,253117,35000'])
        self.assertEqual(fights[0].pull["outcome"], "kill")
        self.assertIsNotNone(fights[0].trial_result)

    def test_a_death_before_the_pull_counts_from_the_pull(self):
        fights = self._run([
            _died(5000, 2), '10000,BEGIN_COMBAT', _hit(11000, 1, BOSS_MAX // 2),
            '70000,END_COMBAT'])
        self.assertEqual(fights[0].time_dead["2"], 60000)

    def test_group_went_on_after_lost_sight(self):
        fights = self._run([
            _VROL,
            '10000,BEGIN_COMBAT', _hit(11000, 1, int(BOSS_MAX * 0.30)),
            _died(12000, 1, int(BOSS_MAX * 0.30)), '20000,END_COMBAT', _healed(60000, 1),
            '200000,BEGIN_COMBAT', _hit(201000, 1, BOSS_MAX // 2, boss=71),
            '260000,END_COMBAT'])
        self.assertEqual(fights[0].pull["outcome"], "unseen")
        self.assertTrue(fights[0].pull["went_on"])
        self.assertEqual(fights[1].pull["boss"], "Captain Vrol")


if __name__ == "__main__":
    unittest.main()
