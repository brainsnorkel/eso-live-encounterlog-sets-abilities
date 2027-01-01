#!/usr/bin/env python3
"""Members who leave, come back, or come back on another character (issue #78).

The lines have the shape of the real ones (presence.py): leaving is a
UNIT_REMOVED, coming back a fresh UNIT_ADDED with the same character id on a
new unit id, another character the same handle with a new character id, and
Offline a placeholder with the handle and character id intact.
"""

import unittest
from unittest import mock

import esolog_tail
from build_issues import GROUP_BUFF_SETS
from effect_rules import EffectTracker, parse_rules
from engine_events import RecordingListener
from esolog_tail import ESOLogAnalyzer, FightHistory
from gui.fight_render import render_html, render_plain_text
from presence import present_share

EPOCH = 1759600000000
BOSS_HEALTH = 10000000
ABILITY = 12345
ISOBEL = "106616"


def _state(unit_id):
    return f"{unit_id},20000/20000,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"


def _boss(health, unit_id=70):
    return f"{unit_id},{health}/{BOSS_HEALTH},0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"


def _hit(ts, unit_id, damage, boss_health_after=9000000, target=70):
    return (f"{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,{damage},0,900,{ABILITY},"
            f"{_state(unit_id)},{_boss(boss_health_after, target)}")


def _added(ts, unit_id, name="Templar Friend", handle="@templar", character="1002",
           class_id=6, grouped="T", session=2):
    return (f'{ts},UNIT_ADDED,{unit_id},PLAYER,F,{session},0,F,{class_id},1,"{name}",'
            f'"{handle}",{character},50,2547,0,PLAYER_ALLY,{grouped}')


def _removed(ts, unit_id):
    return f"{ts},UNIT_REMOVED,{unit_id}"


def _monster(ts, unit_id, name="Betty Netch"):
    return f'{ts},UNIT_ADDED,{unit_id},MONSTER,F,0,8000,F,0,0,"{name}","",0,50,0,0,HOSTILE,F'


def _info(ts, unit_id, gear="[]"):
    return f"{ts},PLAYER_INFO,{unit_id},[45549],[1],{gear},[{ABILITY}],[{ABILITY}]"


def _effect(ts, change, ability_id, unit_id, target=None):
    """*ability_id* from a player on themself, or on *target*'s state."""
    return f"{ts},EFFECT_CHANGED,{change},1,900,{ability_id},{_state(unit_id)},{target or '*'}"


def _fight(start, end, units, body, gear="[]"):
    return ([f"{start},BEGIN_COMBAT"] + [_info(start + 1, u, gear) for u in units]
            + body + [f"{end},END_COMBAT"])


BASE = [
    f'5,BEGIN_LOG,{EPOCH},15,"NA Megaserver","en","eso.live.12.1"',
    '1000,ZONE_CHANGED,1344,"Dreadsail Reef",VETERAN',
    '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Coworker","@brainsnorkel",1001,50,3225,0,PLAYER_ALLY,T',
    _added(2000, 2),
    f'2500,UNIT_ADDED,70,MONSTER,F,0,{BOSS_HEALTH},T,0,0,"Tideborn Taleria","",0,50,160,0,HOSTILE,F',
    f'2600,ABILITY_INFO,{ABILITY},"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
]


def _run(lines, rules=""):
    """The fights of *lines*; *rules*: the uptime line's, none otherwise."""
    analyzer = ESOLogAnalyzer()
    if rules:
        analyzer.effect_tracker = EffectTracker(parse_rules(rules)[0])
    analyzer.fight_history = FightHistory()
    analyzer.add_listener(RecordingListener())
    for line in BASE + lines:
        entry = analyzer.log_parser.parse_line(line)
        if entry is not None:
            analyzer.process_log_entry(entry)
    return analyzer.fight_history.fights


def _rows(fight):
    return [(p['name'], p['unit_id'], p['dps']) for p in fight.players]


class TestPresentShare(unittest.TestCase):

    def test_share_of_the_fight(self):
        self.assertEqual(present_share(10000, 30000, None, 20000), 50.0)
        self.assertEqual(present_share(10000, 30000, 15000, 20000), 25.0)
        self.assertEqual(present_share(10000, 30000, 2000, None), 100.0)
        self.assertEqual(present_share(10000, 10000, None, 20000), 0.0)


class TestLeaving(unittest.TestCase):

    def test_a_member_who_left_is_off_the_next_fights_list(self):
        fights = _run(
            _fight(10000, 30000, (1, 2), [_hit(11000, 1, 100000), _hit(11000, 2, 50000)])
            + [_removed(31000, 2)]
            + _fight(40000, 60000, (1,), [_hit(41000, 1, 100000)]))
        self.assertEqual([p['name'] for p in fights[0].players], ['@brainsnorkel', '@templar'])
        self.assertNotIn('left', fights[0].players[1])  # left after the fight
        self.assertEqual(_rows(fights[1]), [('@brainsnorkel', '1', 100000.0)])

    def test_a_member_who_left_mid_fight_is_greyed_with_their_share(self):
        fights = _run(_fight(10000, 30000, (1, 2), [
            _hit(11000, 1, 100000), _hit(12000, 2, 50000), _removed(20000, 2),
            _hit(25000, 1, 100000)]))
        row = fights[0].players[1]
        self.assertEqual(row['name'], '@templar')
        self.assertTrue(row['left'])
        self.assertEqual(row['present_pct'], 50.0)
        self.assertNotIn('left', fights[0].players[0])
        self.assertIn('@templar', render_plain_text(fights[0]))
        self.assertIn('left · here for 50% of the fight', render_plain_text(fights[0]))
        self.assertIn('here for 50% of the fight', render_html(fights[0], detailed=True))

    def test_a_monster_on_a_departed_players_unit_id_is_not_them(self):
        fights = _run(_fight(10000, 30000, (1, 2), [
            _hit(11000, 2, 50000), _removed(15000, 2),
            _monster(16000, 2),
            _hit(17000, 2, 70000)]))
        templar = next(p for p in fights[0].players if p['name'] == '@templar')
        self.assertEqual(templar['dps'], 50000.0)
        self.assertTrue(templar['left'])
        self.assertEqual(fights[0].group_dps, 50000.0)

    def test_offline_is_not_the_player(self):
        fights = _run(
            _fight(10000, 30000, (1, 2), [_hit(11000, 2, 50000)])
            + [_removed(31000, 2), _added(32000, 9, name="Offline"), _removed(33000, 9),
               _added(34000, 5)]
            + _fight(40000, 60000, (1, 5), [_hit(41000, 5, 60000)]))
        self.assertEqual([p['unit_id'] for p in fights[1].players], ['5', '1'])


class TestNotLetGoOf(unittest.TestCase):
    """A member who left with no UNIT_REMOVED yet (issue #430): the game
    writes no PLAYER_INFO for them as the next combat starts."""

    FIRST = _fight(10000, 30000, (1, 2, 3), [_hit(11000, 1, 100000), _hit(11000, 2, 50000),
                                             _hit(11000, 3, 40000)])
    THIRD = _added(2100, 3, name="Third", handle="@third", character="1003", session=3)

    def _next(self, body, units=(1, 3), rules=""):
        fights = _run([self.THIRD] + self.FIRST + _fight(40000, 60000, units, body), rules)
        return fights[1], sorted(p['name'] for p in fights[1].players)

    def test_they_are_off_the_next_fights_list(self):
        fights = _run([self.THIRD] + self.FIRST
                      + _fight(40000, 60000, (1, 3), [_hit(41000, 1, 100000)])
                      + [_removed(61000, 2)]
                      + _fight(70000, 90000, (1, 3), [_hit(71000, 1, 100000)]))
        self.assertEqual([sorted(p['name'] for p in fight.players) for fight in fights],
                         [['@brainsnorkel', '@templar', '@third'], ['@brainsnorkel', '@third'],
                          ['@brainsnorkel', '@third']])

    def test_a_member_the_game_describes_is_listed_with_nothing_done(self):
        _, names = self._next([_hit(41000, 1, 100000)], units=(1, 2, 3))
        self.assertEqual(names, ['@brainsnorkel', '@templar', '@third'])

    def test_one_who_took_part_is_listed(self):
        """Back after combat started, with no line for them before the next:
        they hit, were hit, or only came back, on a new unit id."""
        taken = (f"45000,COMBAT_EVENT,DAMAGE,PHYSICAL,1,5000,0,900,{ABILITY},"
                 f"{_boss(9000000)},{_state(2)}")
        for body in ([_hit(45000, 2, 70000)], [taken], [_added(45000, 5)]):
            with self.subTest(body=body):
                _, names = self._next([_hit(41000, 1, 100000)] + body)
                self.assertEqual(names, ['@brainsnorkel', '@templar', '@third'])

    def test_they_are_listed_again_once_described(self):
        fights = _run([self.THIRD] + self.FIRST
                      + _fight(40000, 60000, (1, 3), [_hit(41000, 1, 100000)])
                      + _fight(70000, 90000, (1, 2, 3), [_hit(71000, 1, 100000)]))
        self.assertIn('@templar', [p['name'] for p in fights[2].players])
        self.assertEqual(next(p for p in fights[2].players if p['name'] == '@templar')['front_bar'],
                         ['Damage Ability'])

    def test_a_fight_the_game_cut_in_two_keeps_who_was_at_its_start(self):
        """They were at the fight: its second BEGIN_COMBAT, half a second
        after the first END_COMBAT, does not describe them."""
        fights = _run([self.THIRD] + self.FIRST
                      + _fight(40000, 50000, (1, 2, 3), [_hit(41000, 1, 100000)])
                      + _fight(50500, 60000, (1, 3), [_hit(51000, 1, 100000)]))
        self.assertEqual(len(fights), 2)
        self.assertIn('@templar', [p['name'] for p in fights[1].players])

    def test_the_groups_size_does_not_count_them(self):
        """Half the group down is a wipe (pull_outcome): one of two here,
        where one of three is a fight left."""
        died = f"55000,COMBAT_EVENT,DIED,PHYSICAL,1,0,0,900,{ABILITY},{_boss(9000000)},{_state(3)}"
        fight, _names = self._next([_hit(41000, 1, 100000), died])
        self.assertEqual((fight.pull['players'], fight.pull['outcome']), (2, 'wipe'))
        fight, _names = self._next([_hit(41000, 1, 100000), died], units=(1, 2, 3))
        self.assertEqual((fight.pull['players'], fight.pull['outcome']), (3, 'left'))

    def test_nor_a_member_the_game_never_described(self):
        """Added to the zone, and gone before the first pull: no row, and
        they were counted in the group of every fight."""
        fights = _run([self.THIRD] + _fight(10000, 30000, (1, 2), [_hit(11000, 1, 100000)]))
        self.assertEqual(fights[0].pull['players'], 2)

    def test_a_fight_that_describes_nobody_says_nothing_of_who_left(self):
        fights = _run([self.THIRD] + self.FIRST
                      + _fight(40000, 60000, (), [_hit(41000, 1, 100000)]))
        self.assertEqual((len(fights[1].players), fights[1].pull['players']), (3, 3))

    def test_one_who_joined_during_the_fight_counts(self):
        """No line describes them before the next pull, and they have no row
        until then."""
        fourth = _added(45000, 4, name="Fourth", handle="@fourth", character="1004", session=4)
        fight, names = self._next([_hit(41000, 1, 100000), fourth])
        self.assertEqual((fight.pull['players'], names), (3, ['@brainsnorkel', '@third']))

    def test_one_who_died_and_left_is_not_carried_dead_into_the_next_part(self):
        died = f"29000,COMBAT_EVENT,DIED,PHYSICAL,1,0,0,900,{ABILITY},{_boss(9000000)},{_state(2)}"
        first = self.FIRST[:-1] + [died, self.FIRST[-1]]
        for units, dead in (((1, 2, 3), ['2']), ((1, 3), [])):
            with self.subTest(units=units):
                fight = _run([self.THIRD] + first
                             + _fight(40000, 60000, units, [_hit(41000, 1, 100000)]))[1]
                self.assertEqual((fight.pull['continues'], fight.pull['dead_at_end']), (True, dead))

    def test_what_comes_after_the_end_puts_nobody_in_the_fight(self):
        """The group fights on after END_COMBAT, so the fight is built once
        more: who was at it is as its end left it, whatever a member who
        comes back does in those seconds, and one of two down stays a
        wipe."""
        companion = ('3000,UNIT_ADDED,23,MONSTER,F,0,91440,F,0,0,"Isobel","",0,50,160,2,'
                     'COMPANION,F')
        died = f"55000,COMBAT_EVENT,DIED,PHYSICAL,1,0,0,900,{ABILITY},{_boss(9000000)},{_state(3)}"
        back = _added(60500, 5)
        struck = (f"60800,COMBAT_EVENT,DAMAGE,PHYSICAL,1,5000,0,900,{ABILITY},"
                  f"{_boss(9000000)},{_state(5)}")
        healed = f"60800,COMBAT_EVENT,HEAL,MAGIC,1,5000,0,901,{ABILITY},{_state(5)},{_state(1)}"
        isobel_died = (f"60800,COMBAT_EVENT,DIED,PHYSICAL,1,0,0,900,{ABILITY},"
                       f"{_boss(9000000)},{_state(23)}")
        for after in ([back], [back, struck], [back, healed], [back, _hit(60800, 5, 70000)],
                      [isobel_died]):
            with self.subTest(after=after):
                fight = _run([self.THIRD, companion] + self.FIRST
                             + _fight(40000, 60000, (1, 3), [_hit(41000, 1, 100000), died])
                             + after + [_hit(61000, 1, 50000)]
                             + _fight(90000, 99000, (1, 3), [_hit(91000, 1, 100000)]))[1]
                self.assertEqual(fight.players[0]["damage"]["total"], 150000)
                self.assertEqual((fight.pull["players"], fight.pull["outcome"]), (2, "wipe"))
                self.assertNotIn("@templar", [p["name"] for p in fight.players])

    def test_one_back_before_the_end_was_at_the_fight(self):
        fight, names = self._next([_hit(41000, 1, 100000), _added(59500, 5)])
        self.assertEqual((fight.pull["players"], names),
                         (3, ['@brainsnorkel', '@templar', '@third']))

    def test_one_who_died_with_no_hit_on_them_is_listed(self):
        """A fall, or a blow that kills outright, has no damage line: the
        fight counts the death and shows its recap, and so has their row."""
        died = f"55000,COMBAT_EVENT,DIED,PHYSICAL,1,0,0,900,{ABILITY},{_boss(9000000)},{_state(2)}"
        fight, names = self._next([_hit(41000, 1, 100000), died])
        self.assertEqual((fight.deaths, names), (1, ['@brainsnorkel', '@templar', '@third']))
        self.assertEqual((fight.pull['players'], fight.pull['dead_at_end']), (3, ['2']))

    def test_a_death_after_the_end_is_not_the_groups(self):
        """One of two up, and a third who is not counted dies as the fight
        ends (LATE_DEATH_GRACE_MS): the fight has the death, the pull's
        dead are of those it counts. Later, the fight has neither."""
        for at, deaths in ((60500, 1), (62500, 0)):
            died = f"{at},COMBAT_EVENT,DIED,PHYSICAL,1,0,0,900,{ABILITY},{_boss(9000000)},{_state(2)}"
            for fought_on in ([], [_hit(61000, 1, 50000), _hit(63000, 1, 50000)]):
                with self.subTest(at=at, fought_on=bool(fought_on)):
                    after = sorted([died] + fought_on, key=lambda line: int(line.split(",")[0]))
                    fight = _run([self.THIRD] + self.FIRST
                                 + _fight(40000, 60000, (1, 3), [_hit(41000, 1, 100000)]) + after
                                 + _fight(90000, 99000, (1, 3), [_hit(91000, 1, 100000)]))[1]
                    self.assertEqual((fight.deaths, len(fight.death_recaps)), (deaths, deaths))
                    self.assertEqual((fight.pull["players"], fight.pull["dead_at_end"],
                                      fight.pull["outcome"]), (2, [], "left"))

    def test_the_dead_a_fight_carries_on_with_are_counted_with_no_bars(self):
        """Two of three lie dead since the last part of the pull, and the
        game, not holding them, writes a line with no bars: a wipe."""
        first = self.FIRST[:-1] + [
            f"{at},COMBAT_EVENT,DIED,PHYSICAL,1,0,0,900,{ABILITY},{_boss(9000000)},{_state(unit)}"
            for at, unit in ((29000, 2), (29100, 3))] + [self.FIRST[-1]]
        no_bars = [f"40001,PLAYER_INFO,{unit},[45549],[1],[],[],[]" for unit in (2, 3)]
        fight = _run([self.THIRD] + first
                     + _fight(40000, 60000, (1,), no_bars + [_hit(41000, 1, 100000)]))[1]
        self.assertEqual((fight.pull["players"], fight.pull["dead_at_end"], fight.pull["outcome"]),
                         (3, ["2", "3"], "wipe"))

    def test_one_back_in_the_second_part_of_a_cut_fight_was_at_it(self):
        fight = _run([self.THIRD] + self.FIRST
                     + _fight(40000, 50000, (1, 3), [_hit(41000, 1, 100000)])
                     + _fight(50500, 60000, (1, 3), [_added(55000, 5), _hit(56000, 1, 100000)]))[1]
        self.assertEqual((sorted(p["name"] for p in fight.players), fight.pull["players"]),
                         (["@brainsnorkel", "@templar", "@third"], 3))

    def test_a_combat_listed_after_its_end_has_who_was_at_it(self):
        """It met no enemy, and a death just after its end makes it a fight
        (_publish_held_fight): one who came back in between was not at it."""
        died = f"60500,COMBAT_EVENT,DIED,PHYSICAL,1,0,0,900,{ABILITY},{_boss(9000000)},{_state(1)}"
        for back, names in ((60300, ['@brainsnorkel', '@third']),
                            (59000, ['@brainsnorkel', '@templar', '@third'])):
            with self.subTest(back=back):
                lines = sorted(_fight(40000, 60000, (1, 3), []) + [_added(back, 5), died],
                               key=lambda line: int(line.split(",")[0]))
                fight = _run([self.THIRD] + self.FIRST + lines)[1]
                self.assertEqual((fight.deaths, sorted(p["name"] for p in fight.players)), (1, names))

    def test_a_cut_fight_whose_first_part_described_nobody_asks_its_second(self):
        fight = _run([self.THIRD] + self.FIRST
                     + _fight(40000, 50000, (), [_hit(41000, 1, 100000)])
                     + _fight(50500, 60000, (1, 3), [_hit(51000, 1, 100000)]))[1]
        self.assertEqual((sorted(p["name"] for p in fight.players), fight.pull["players"]),
                         (["@brainsnorkel", "@third"], 2))

    def test_one_whose_companion_fought_is_listed_with_it(self):
        """It hit, it healed, or it died; and nobody for the companion of
        another."""
        line = ('3000,UNIT_ADDED,23,MONSTER,F,0,91440,F,0,0,"Isobel","",0,50,160,{owner},'
                'COMPANION,F')
        healed = (f"42000,COMBAT_EVENT,HEAL,MAGIC,1,5000,0,901,{ABILITY},{_state(23)},{_state(1)}")
        died = f"42000,COMBAT_EVENT,DIED,PHYSICAL,1,0,0,900,{ABILITY},{_boss(9000000)},{_state(23)}"
        for body in (_hit(42000, 23, 70000), healed, died):
            for owner, listed in ((2, True), (3, False)):
                with self.subTest(body=body, owner=owner):
                    fight = _run([self.THIRD, line.format(owner=owner)] + self.FIRST
                                 + _fight(40000, 60000, (1, 3), [_hit(41000, 1, 100000), body]))[1]
                    self.assertEqual('@templar' in [p['name'] for p in fight.players], listed)
                    self.assertEqual([p['owner_unit_id'] for p in fight.players if p.get('companion')],
                                     [str(owner)])

    def test_a_combat_that_never_ended_does_not_vouch_for_them(self):
        """With no END_COMBAT the encounter in hand goes on, and the line
        that described them was its first combat's."""
        unended = _fight(35000, 39000, (1, 2, 3), [])[:-1]
        fight = _run([self.THIRD] + self.FIRST + unended
                     + _fight(40000, 60000, (1, 3), [_hit(41000, 1, 100000)]))[1]
        self.assertEqual((sorted(p['name'] for p in fight.players), fight.pull['players']),
                         (['@brainsnorkel', '@third'], 2))
        nobody = _run([self.THIRD] + self.FIRST + unended
                      + _fight(40000, 60000, (), [_hit(41000, 1, 100000)]))[1]
        self.assertEqual((len(nobody.players), nobody.pull['players']), (3, 3))

    def test_the_build_rules_do_not_count_them(self):
        """The group's size goes to the rules of a small or a large one, and
        its members to the share of them a second set of a kind reached."""
        sizes, breach, reached = [], [], []
        structural, tanks = esolog_tail.structural_findings, esolog_tail.tank_breach_findings

        def build(*args, **facts):
            sizes.append((facts['players'], facts['group']))
            return structural(*args, **facts)

        def no_breach(rows, duration, players, **facts):
            breach.append(players)
            return tanks(rows, duration, players, **facts)

        def shares(_wearers, _credited, present):
            reached.append(sorted(present))
            return {}
        with mock.patch.multiple(esolog_tail, structural_findings=build, tank_breach_findings=no_breach,
                                 group_buff_shares=shares,
                                 group_buff_sets_worn=lambda _gear: GROUP_BUFF_SETS[:1]):
            self._next([_hit(41000, 1, 100000)])
        self.assertEqual(sizes, [(3, 3)] * 3 + [(2, 2)] * 2)
        self.assertEqual(breach, [3, 2])
        self.assertEqual(reached, [['1', '2', '3'], ['1', '3']])

    def test_the_uptime_line_does_not_count_them(self):
        """A five with one gone is a group of four: what only a large group
        is expected to have is no row at 0%, and the stars assumed go by the
        small one (pen_crit)."""
        added = [_added(2100 + unit, unit, name=f"Member {unit}", handle=f"@member{unit}",
                        character=f"100{unit}", session=unit) for unit in (3, 4, 5)]
        first = _fight(10000, 30000, (1, 2, 3, 4, 5), [_hit(11000, 1, 100000)])
        for units, size, shown in (((1, 2, 3, 4, 5), "large", True), ((1, 3, 4, 5), "small", False)):
            with self.subTest(size=size):
                fight = _run(added + first + _fight(40000, 60000, units, [_hit(41000, 1, 100000)]),
                             "Courage = 109966 on group expected large")[1]
                self.assertEqual((fight.pen_crit["group_size"], fight.tracked[0]["shown"]), (size, shown))

    def test_an_average_over_the_members_leaves_them_out(self):
        body = [_effect(40002, "GAINED", 109966, 1), _effect(40002, "GAINED", 109966, 1, _state(3)),
                _hit(41000, 1, 100000)]
        for units, uptime in (((1, 2, 3), 66.7), ((1, 3), 100.0)):
            with self.subTest(units=units):
                fight, _ = self._next(body, units, "Courage = 109966 on group each")
                self.assertAlmostEqual(fight.tracked[0]["uptime_pct"], uptime, delta=0.1)

    def test_their_companion_goes_with_them(self):
        companion = ('3000,UNIT_ADDED,23,MONSTER,F,0,91440,F,0,0,"Isobel","",0,50,160,2,'
                     'COMPANION,F')
        fights = _run([self.THIRD, companion] + self.FIRST
                      + _fight(40000, 60000, (1, 3), [_hit(41000, 1, 100000)]))
        self.assertNotIn('@templar', [p['name'] for p in fights[1].players])
        self.assertFalse([p for p in fights[1].players if p.get('companion')])


class TestComingBack(unittest.TestCase):

    def test_back_mid_fight_on_a_new_unit_id_is_one_row(self):
        fights = _run(_fight(10000, 30000, (1, 2), [
            _hit(11000, 1, 100000), _hit(11000, 2, 30000), _removed(12000, 2),
            _added(14000, 5), _hit(13000, 1, 100000), _hit(21000, 5, 70000)]))
        rows = _rows(fights[0])
        self.assertEqual(len(rows), 2)
        templar = fights[0].players[1]
        self.assertEqual((templar['name'], templar['unit_id']), ('@templar', '2'))
        # Both halves, over the span from the first hit to the last, gap included
        self.assertEqual(templar['dps'], 100000 / 10)
        self.assertNotIn('left', templar)

    def test_back_between_fights_is_keyed_by_the_new_id_next_fight(self):
        fights = _run(
            _fight(10000, 30000, (1, 2), [_hit(11000, 2, 50000)])
            + [_removed(31000, 2), _added(32000, 5)]
            + _fight(40000, 60000, (1, 5), [_hit(41000, 5, 60000), _hit(41000, 1, 10000)]))
        self.assertEqual(_rows(fights[1]), [('@templar', '5', 60000.0),
                                            ('@brainsnorkel', '1', 10000.0)])

    def test_back_mid_fight_then_keyed_by_the_new_id_next_fight(self):
        fights = _run(
            _fight(10000, 30000, (1, 2), [_hit(11000, 2, 50000), _removed(12000, 2),
                                          _added(13000, 5), _hit(14000, 5, 10000)])
            + _fight(40000, 60000, (1, 5), [_hit(41000, 5, 60000)]))
        self.assertEqual([p['unit_id'] for p in fights[1].players], ['5', '1'])
        self.assertEqual(fights[1].players[0]['front_bar'], ['Damage Ability'])

    EXPLOITATION, FORCE, BREACH, CRUSHER = 62320, 61747, 61743, 17906
    INFUSED_CRUSHER = "[[MAIN_HAND,1,T,16,WEAPON_INFUSED,LEGENDARY,0,REDUCE_ARMOR,T,16,LEGENDARY]]"
    # Player 2 hits, drops, and is back as unit 5 before they hit again
    BEFORE, GONE, AFTER = _hit(11000, 2, 50000), [_removed(12000, 2), _added(14000, 5)], _hit(21000, 5, 70000)

    def _pen_crit(self, body, unit_id='2', gear="[]"):
        fight = _run(_fight(10000, 30000, (1, 2), body, gear))[0]
        return next(p for p in fight.players if p['unit_id'] == unit_id)['pen_crit'], fight.pen_crit

    def test_a_buff_gained_on_the_new_unit_id_counts_for_the_player(self):
        """Issue #374: their damage is credited from both unit ids, and was
        weighed with no buff after the return."""
        own, _fight_wide = self._pen_crit([
            self.BEFORE, *self.GONE, _effect(15000, "GAINED", self.EXPLOITATION, 5),
            _effect(15000, "GAINED", self.FORCE, 5), self.AFTER])
        self.assertEqual(own['pen_hist'], [[0, 0.0, 50000], [2974, 0.0, 70000]])
        self.assertEqual(own['crit_hist'], [[0, 50000], [20, 70000]])
        self.assertEqual([(buff['name'], buff['uptime_pct']) for buff in own['buffs']],
                         [('Major Force', 75), ('Exploitation', 75)])
        self.assertEqual([(source['name'], source['damage_pct']) for source in own['sources']],
                         [('Major Force', 58), ('Exploitation', 58)])

    def test_a_buff_on_both_unit_ids_is_one_row(self):
        own, _fight_wide = self._pen_crit([
            _effect(10500, "GAINED", self.EXPLOITATION, 2), self.BEFORE, *self.GONE,
            _effect(15000, "GAINED", self.EXPLOITATION, 5), self.AFTER])
        # 10.5 to 12 s, when unit 2 was removed, and 15 to 30 s
        self.assertEqual([(buff['name'], buff['uptime_pct']) for buff in own['buffs']],
                         [('Exploitation', 82)])
        self.assertEqual([hist[0] for hist in own['pen_hist']], [2974])

    def test_a_debuffs_caster_on_both_unit_ids_is_listed_once(self):
        _own, fight_wide = self._pen_crit([
            _effect(10500, "GAINED", self.BREACH, 2, _boss(9000000)), self.BEFORE,
            _effect(11500, "FADED", self.BREACH, 2, _boss(9000000)), *self.GONE,
            _effect(15000, "GAINED", self.BREACH, 5, _boss(9000000)), self.AFTER,
            _effect(25000, "FADED", self.BREACH, 5, _boss(9000000))])
        [breach] = [row for row in fight_wide['debuffs'] if row['name'] == "Major Breach"]
        # The boss was hit in two seconds, 11 to 12 and 21 to 22 s: half of
        # the first under the old unit id's debuff, all of the second under
        # the new one's
        self.assertEqual([(caster['name'], caster['pct']) for caster in breach['casters']],
                         [('@templar', 75)])

    def test_a_caster_whose_old_unit_id_went_to_a_monster_keeps_name_and_glyph(self):
        """The record's own id finds the monster by then: the id they cast
        from is the one to look up (review of #407)."""
        _own, fight_wide = self._pen_crit([
            _effect(10500, "GAINED", self.CRUSHER, 2, _boss(9000000)), self.BEFORE,
            _effect(11500, "FADED", self.CRUSHER, 2, _boss(9000000)), *self.GONE, _monster(14500, 2),
            _effect(15000, "GAINED", self.CRUSHER, 5, _boss(9000000)), self.AFTER],
            gear=self.INFUSED_CRUSHER)
        [crusher] = fight_wide['debuffs']
        self.assertEqual([(caster['name'], caster['via'], caster['value']) for caster in crusher['casters']],
                         [('@templar', 'Infused weapon (front bar)', 2108)])

    def test_a_lucent_echoes_wearer_whose_unit_id_went_to_a_monster_still_gets_none(self):
        """The set is read from their record (issue #695)."""
        gear = "[" + ",".join(f"[{slot},1,T,16,ARMOR_DIVINES,LEGENDARY,768,MAGICKA,T,16,LEGENDARY]"
                              for slot in ("HEAD", "SHOULDERS", "CHEST", "HAND", "WAIST")) + "]"
        own, _fight_wide = self._pen_crit([
            _effect(10500, "GAINED", 220015, 1, _state(2)), self.BEFORE, *self.GONE, _monster(14500, 2)],
            gear=gear)
        self.assertEqual(own['buffs'], [])

    def test_an_enemys_debuff_stays_when_a_player_comes_back_on_its_unit_id(self):
        """Only a player's spans go to the record (review of #407)."""
        own, fight_wide = self._pen_crit([
            _monster(10100, 40), _effect(10200, "GAINED", self.BREACH, 1, _boss(9000000, 40)),
            _hit(11000, 2, 50000, target=40),
            _removed(12500, 40), _removed(12600, 2), _added(14000, 40),
            _effect(15000, "GAINED", self.EXPLOITATION, 40)])
        self.assertEqual([row['name'] for row in fight_wide['debuffs']], ['Major Breach'])
        self.assertEqual(own['pen_hist'], [[5948, 0.0, 50000]])
        self.assertEqual([buff['name'] for buff in own['buffs']], ['Exploitation'])

    def test_another_character_is_a_new_row_listed_before_its_build(self):
        fights = _run(
            _fight(10000, 30000, (1, 2), [_hit(11000, 2, 50000)])
            + _fight(40000, 60000, (1, 2), [
                _hit(41000, 1, 100000), _hit(41000, 2, 20000),
                _added(45000, 6, name="Sorc Alt", character="2002", class_id=2, session=7),
                _hit(46000, 6, 80000)])
            + _fight(70000, 90000, (1, 6), [_hit(71000, 6, 90000)]))
        second = fights[1]
        by_name = {(p['name'], p['class_abbr']): p for p in second.players}
        alt = by_name[('@templar', 'Sorc')]
        self.assertTrue(alt['no_build'])
        self.assertEqual(alt['build_issues'], [])
        self.assertTrue(by_name[('@templar', 'Templar')]['left'])
        # The rows add up to the group total
        self.assertAlmostEqual(sum(p['dmg_pct'] for p in second.players), 100.0)
        self.assertIn('build not in the log yet', render_plain_text(second))
        # From the next pull: the new character alone, with its build
        self.assertEqual([(p['name'], p['class_abbr']) for p in fights[2].players],
                         [('@templar', 'Sorc'), ('@brainsnorkel', 'NB')])
        self.assertNotIn('no_build', fights[2].players[0])

    def test_another_character_not_grouped_is_not_listed_before_its_build(self):
        fights = _run(_fight(10000, 30000, (1, 2), [
            _added(15000, 6, name="Sorc Alt", character="2002", class_id=2, grouped="F"),
            _hit(16000, 6, 80000)]))
        self.assertNotIn('Sorc', [p['class_abbr'] for p in fights[0].players])


class TestAnonymous(unittest.TestCase):

    def test_an_anonymous_member_named_on_joining_takes_the_name(self):
        fights = _run(
            [_added(3000, 8, name="", handle="", character="3003", grouped="F"),
             '4000,UNIT_CHANGED,8,6,1,"Viburnum Healer","@Viburnum",3003,50,2547,0,PLAYER_ALLY,T']
            + _fight(10000, 30000, (1, 2, 8), [_hit(11000, 8, 50000)]))
        self.assertIn('@Viburnum', [p['name'] for p in fights[0].players])


class TestCompanions(unittest.TestCase):

    def _companion(self, ts, unit_id, owner):
        return (f'{ts},UNIT_ADDED,{unit_id},MONSTER,F,0,{ISOBEL},F,0,0,"Isobel Veloise","",'
                f'0,20,0,{owner},FRIENDLY,F')

    def test_a_companion_follows_its_owner_back_and_out(self):
        companion_hit = (f"{{ts}},COMBAT_EVENT,DAMAGE,PHYSICAL,1,{{dmg}},0,900,{ABILITY},"
                         f"{{unit}},20000/33000,0/0,0/0,0/0,0/0,0,0.3,0.4,1.0,{_boss(9000000)}")
        fights = _run(
            [self._companion(3000, 23, 2)]
            + _fight(10000, 30000, (1, 2), [
                companion_hit.format(ts=11000, dmg=10000, unit=23),
                _removed(12000, 2), _removed(12000, 23), _added(13000, 5),
                self._companion(14000, 24, 5),
                companion_hit.format(ts=21000, dmg=20000, unit=24)])
            + [_removed(31000, 5)]
            + _fight(40000, 60000, (1,), [_hit(41000, 1, 10000)]))
        companions = [p for p in fights[0].players if p.get('companion')]
        self.assertEqual(len(companions), 1)
        self.assertEqual(companions[0]['owner_unit_id'], '2')
        self.assertEqual(companions[0]['dps'], 30000 / 10)
        self.assertEqual([p['name'] for p in fights[1].players], ['@brainsnorkel'])


if __name__ == "__main__":
    unittest.main()
