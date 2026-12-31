#!/usr/bin/env python3
"""Tracked effects through the whole engine (issue #10): rules measured on
the units the log describes, and shown on the uptime line."""

import unittest

from effect_rules import DEFAULT_RULES, EffectTracker, parse_rules
from engine_events import RecordingListener
from esolog_tail import ESOLogAnalyzer, FightHistory

EPOCH = 1759600000000
BOSS_HEALTH = 1000000
MOB_HEALTH = 50000
ABILITY = 12345
OB_A, OB_B, CRUX, COURAGE, TAUNT = "45902", "62988", "184220", "109966", "38254"


def _player(unit_id, health=20000):
    return (f"{unit_id},{health}/20000,26657/26657,13021/13021,"
            f"500/500,1000/1000,0,0.2,0.5,5.5")


def _unit(unit_id, health=BOSS_HEALTH):
    return f"{unit_id},{health}/{health},0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"


def _effect(ts, change, ability, source, target=None, stacks=1):
    return (f"{ts},EFFECT_CHANGED,{change},{stacks},900,{ability},{source},"
            f"{target if target is not None else '*'}")


def _hit(ts, player, damage, boss_health_after):
    return (f"{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,{damage},0,900,{ABILITY},"
            f"{_player(player)},{_unit(70, BOSS_HEALTH)}")


def _hit_unit(ts, player, unit, health=MOB_HEALTH):
    return (f"{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,1000,0,900,{ABILITY},"
            f"{_player(player)},{_unit(unit, health)}")


def _died(ts, unit, health=MOB_HEALTH):
    """The unit's death: DIED_XP with the dying unit as the target state."""
    return (f"{ts},COMBAT_EVENT,DIED_XP,PHYSICAL,0,0,0,900,{ABILITY},"
            f"{_player(1)},{unit},0/{health},0/0,0/0,0/0,0/0,0,0.6,0.4,2.3")


def _mob(ts, unit, name, boss="F", health=MOB_HEALTH):
    return f'{ts},UNIT_ADDED,{unit},MONSTER,F,0,{health},{boss},0,0,"{name}","",0,50,160,0,HOSTILE,F'


def _builds(ts, *players):
    return [f'{ts},PLAYER_INFO,{unit},[45549],[1],[],[12345],[12345]' for unit in players]


# Player 1 writes the log (isLocalPlayer T); 70 is a boss, 71 a mob, 90 a pet
BASE = [
    f'5,BEGIN_LOG,{EPOCH},15,"NA Megaserver","en","eso.live.12.1"',
    '1000,ZONE_CHANGED,1344,"Dreadsail Reef",VETERAN',
    '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,117,4,"Coworker","@brainsnorkel",1001,50,3225,0,PLAYER_ALLY,T',
    '2000,UNIT_ADDED,2,PLAYER,F,2,0,F,6,1,"Templar Friend","@templar",1002,50,2547,0,PLAYER_ALLY,T',
    f'2500,UNIT_ADDED,70,MONSTER,F,0,{BOSS_HEALTH},T,0,0,"Tideborn Taleria","",0,50,160,0,HOSTILE,F',
    '2500,UNIT_ADDED,71,MONSTER,F,0,50000,F,0,0,"Dreadsail Deckhand","",0,50,160,0,HOSTILE,F',
    '2500,UNIT_ADDED,90,MONSTER,F,0,45478,F,0,0,"Blighted Blastbones","",0,50,160,1,NPC_ALLY,F',
    f'2600,ABILITY_INFO,{ABILITY},"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
]
FIGHT_START = [
    '10000,BEGIN_COMBAT',
    *[f'10001,PLAYER_INFO,{unit},[45549],[1],[],[12345],[12345]' for unit in (1, 2)],
]
FIGHT_END = [_hit(29000, 1, 100000, 900000), '30000,END_COMBAT']  # a 20 s fight


def _boss_fight(*lines, away=()):
    """The 20 s fight with *lines* in it, the boss hit every 3 s from its
    first second to its last, but in the seconds *away* names: a boss rule
    is measured over the time the group was hitting the boss (issue #422)."""
    hits = [_hit(ts, 1, 1000, 900000) for ts in range(10002, 29000, 3000) if ts // 1000 not in away]
    return FIGHT_START + sorted([*lines, *hits], key=lambda line: int(line.split(',')[0])) + FIGHT_END


RULES = """\
OB = 45902 62988 on boss
Crux = 184220 on self stacks
Courage on pets = 109966 on pets
Everyone = 109966 on group
"""
WITH_TAUNT = RULES + "Taunt = 38254 on boss each\n"


def _run(lines, rules=RULES):
    analyzer = ESOLogAnalyzer()
    analyzer.fight_history = FightHistory()
    parsed, errors = parse_rules(rules)
    assert not errors, errors
    analyzer.effect_tracker = EffectTracker(parsed)
    analyzer.add_listener(RecordingListener())
    for line in BASE + lines:
        entry = analyzer.log_parser.parse_line(line)
        if entry is not None:
            analyzer.process_log_entry(entry)
    return analyzer


def _items(fight):
    return {item["name"]: item for item in fight.tracked}


class TestTrackedEffectsInTheEngine(unittest.TestCase):

    def test_off_balance_on_the_boss_is_the_union_of_its_ids(self):
        analyzer = _run(_boss_fight(
            _effect(12000, 'GAINED', OB_A, _player(1), _unit(70)),
            _effect(14000, 'GAINED', OB_B, _player(2), _unit(70)),
            _effect(16000, 'FADED', OB_A, _player(1), _unit(70)),
            _effect(18000, 'FADED', OB_B, _player(2), _unit(70)),
            # The same on a mob does not count for a boss rule
            _effect(20000, 'GAINED', OB_A, _player(1), _unit(71, 50000)),
        ))
        fight = analyzer.fight_history.fights[0]
        self.assertEqual(_items(fight)["OB"]["uptime_pct"], 30.0)
        self.assertIn("OB:30%", fight.buff_summary)

    def test_crux_stacks_on_the_player_who_writes_the_log(self):
        analyzer = _run(FIGHT_START + [
            _effect(10000, 'GAINED', CRUX, _player(1), stacks=1),
            _effect(15000, 'UPDATED', CRUX, _player(1), stacks=2),
            _effect(20000, 'UPDATED', CRUX, _player(1), stacks=3),
            _effect(25000, 'FADED', CRUX, _player(1), stacks=0),
            # Player 2's Crux is not "self"
            _effect(10000, 'GAINED', CRUX, _player(2), stacks=3),
        ] + FIGHT_END)
        fight = analyzer.fight_history.fights[0]
        crux = _items(fight)["Crux"]
        self.assertEqual((crux["avg_stacks"], crux["max_stacks"], crux["uptime_pct"]), (2.0, 3, 75.0))
        # The only item seen, and none expected
        self.assertEqual(fight.buff_summary, "Crux:2.0/3")

    def test_a_buff_on_a_pet_counts_for_pets_and_a_player_for_group(self):
        analyzer = _run(FIGHT_START + [
            _effect(10000, 'GAINED', COURAGE, _player(1), _unit(90, 45478)),
            _effect(20000, 'FADED', COURAGE, _player(1), _unit(90, 45478)),
            _effect(10000, 'GAINED', COURAGE, _player(1), _player(2)),
            _effect(15000, 'FADED', COURAGE, _player(1), _player(2)),
        ] + FIGHT_END)
        items = _items(analyzer.fight_history.fights[0])
        self.assertEqual(items["Courage on pets"]["uptime_pct"], 50.0)
        self.assertEqual(items["Everyone"]["uptime_pct"], 25.0)

    def test_an_effect_from_before_the_pull_counts_from_the_start(self):
        analyzer = _run([
            _effect(5000, 'GAINED', OB_A, _player(1), _unit(70)),
        ] + _boss_fight(
            _effect(15000, 'FADED', OB_A, _player(1), _unit(70)),
        ))
        self.assertEqual(_items(analyzer.fight_history.fights[0])["OB"]["uptime_pct"], 25.0)

    def test_a_boss_rule_is_over_the_time_the_group_was_hitting_the_boss(self):
        """Issue #422: the boss goes away at 17 s and is back at 28 s, its
        Off-Balance up from 12 to 22 s."""
        analyzer = _run(_boss_fight(
            _effect(12000, 'GAINED', OB_A, _player(1), _unit(70)),
            _effect(10000, 'GAINED', COURAGE, _player(1), _player(2)),
            _effect(22000, 'FADED', OB_A, _player(1), _unit(70)),
            _effect(22000, 'FADED', COURAGE, _player(1), _player(2)),
            # An add is hit while it is away, which is no hit on the boss
            _hit_unit(20000, 1, 71),
            away=range(17, 28)))
        fight = analyzer.fight_history.fights[0]
        # Hits at 10, 13 and 16 s and again at 28 and 29 s: 7 s and 2 s
        self.assertEqual(fight.boss_hit_window, [[0, 7000], [18000, 20000]])
        items = _items(fight)
        self.assertEqual((items["OB"]["uptime_pct"], items["OB"]["fight_pct"]), (55.6, 50.0))  # 5 of 9 s
        self.assertEqual([(iv["start_ms"], iv["end_ms"]) for iv in items["OB"]["intervals"]], [(2000, 12000)])
        self.assertEqual(items["Everyone"]["uptime_pct"], 60.0)
        # The copied text has the same figure
        self.assertEqual(fight.buff_summary, "OB:56% Everyone:60%")

    def test_the_taunt_row_is_the_bosses_alone(self):
        """Issue #422: the row says 'boss', so a taunt on an add counts only
        in a fight without one."""
        taunts = [_effect(12000, 'GAINED', TAUNT, _player(1), _unit(70)),
                  _effect(14000, 'FADED', TAUNT, _player(1), _unit(70)),
                  _hit_unit(15000, 1, 71),
                  _effect(16000, 'GAINED', TAUNT, _player(1), _unit(71, 50000))]
        fight = _run(_boss_fight(*taunts), WITH_TAUNT).fight_history.fights[0]
        self.assertEqual([(iv["start_ms"], iv["end_ms"]) for iv in _items(fight)["Taunt"]["intervals"]],
                         [(2000, 4000)])
        fight = _run(FIGHT_START + taunts[2:] + ['30000,END_COMBAT'], WITH_TAUNT).fight_history.fights[0]
        self.assertEqual([(iv["start_ms"], iv["end_ms"]) for iv in _items(fight)["Taunt"]["intervals"]],
                         [(6000, 20000)])

    def test_a_fight_without_a_boss_has_no_such_time(self):
        analyzer = _run(FIGHT_START + [_hit_unit(11000, 1, 71), '30000,END_COMBAT'])
        self.assertEqual(analyzer.fight_history.fights[0].boss_hit_window, [])

    def test_an_item_is_shown_when_seen_or_expected(self):
        """Issue #13: nothing seen and nothing expected gives no line; an
        expected rule reads 0% in its group sizes only; a seen one always
        shows. Two players here: a small group."""
        analyzer = _run(FIGHT_START + FIGHT_END)
        fight = analyzer.fight_history.fights[0]
        self.assertEqual(fight.buff_summary, "")
        self.assertEqual([i["shown"] for i in fight.tracked], [False] * 4)
        self.assertEqual(len(fight.tracked), 4)  # every rule is still in the entry
        rules = ("OB = 45902 62988 on boss expected small\n"
                 "Everyone = 109966 on group expected large\n"
                 "Crux = 184220 on self stacks\n")
        analyzer = _run(FIGHT_START + [
            _effect(12000, 'GAINED', CRUX, _player(1), _player(1), stacks=2),
        ] + FIGHT_END, rules=rules)
        fight = analyzer.fight_history.fights[0]
        self.assertEqual(fight.buff_summary, "OB:0% Crux:2.0/2")
        self.assertEqual([(i["seen"], i["expected"]) for i in fight.tracked],
                         [(False, True), (False, False), (True, False)])

    def test_a_buffs_share_of_the_group_leaves_strangers_and_companions_out(self):
        """Issue #652: two grouped players and one of the zone who fights
        beside them. The buff is on player 2 and the stranger for half the
        fight: one of two had it, which is a quarter of the group's time."""
        stranger = ('2000,UNIT_ADDED,3,PLAYER,F,3,0,F,6,1,"Passer By","@passer",1003,50,2547,0,PLAYER_ALLY,F')
        analyzer = _run([stranger] + FIGHT_START + _builds(10001, 3) + [
            _effect(10000, 'GAINED', COURAGE, _player(1), _player(2)),
            _effect(10000, 'GAINED', COURAGE, _player(1), _player(3)),
            _effect(10000, 'GAINED', COURAGE, _player(1), _unit(90, 45478)),
            _hit(12000, 3, 1000, 900000),
            _effect(20000, 'FADED', COURAGE, _player(1), _player(2)),
            _effect(20000, 'FADED', COURAGE, _player(1), _player(3)),
        ] + FIGHT_END, "Share = 109966 on group each\nAny = 109966 on group\n")
        items = _items(analyzer.fight_history.fights[0])
        self.assertEqual((items["Share"]["players"], items["Share"]["counts"]), (2, [[0, 10000, 1]]))
        self.assertEqual(items["Share"]["text"], "Share:25% of group")
        self.assertEqual(items["Any"]["text"], "Any:50%")

    def _share_with_a_return(self, *names):
        """Two of a group with the buff all fight, the second of whom leaves
        at 15 s and is back at 16 s: *names* are their name, handle and
        character id before and after."""
        added = ('{},UNIT_ADDED,{},PLAYER,F,7,0,F,6,1,"{}","{}",{},50,2547,0,PLAYER_ALLY,T')
        before, after = names
        analyzer = _run([
            '9000,UNIT_REMOVED,2', added.format(9001, 3, *before)] + FIGHT_START[:1] + _builds(10001, 1, 3) + [
            _effect(10002, 'GAINED', COURAGE, _player(1), _player(1)),
            _effect(10002, 'GAINED', COURAGE, _player(1), _player(3)),
            _hit(12000, 3, 1000, 900000),
            _effect(15000, 'FADED', COURAGE, _player(1), _player(3)),
            '15000,UNIT_REMOVED,3', added.format(16000, 4, *after)] + _builds(16001, 4) + [
            _effect(16002, 'GAINED', COURAGE, _player(1), _player(4)),
            _hit(17000, 4, 1000, 900000),
        ] + FIGHT_END, "Share = 109966 on group each expected small\n")
        return _items(analyzer.fight_history.fights[0])["Share"]

    def test_a_member_back_on_another_character_is_one_of_the_group(self):
        """Issue #652: the new character is a second record of the engine's
        and the same person, so a group of two stays two. So is an unnamed
        member who comes back, whom the log gives no character id."""
        for names in ((("One", "@same", 1003), ("Two", "@same", 1004)),
                      (("", "", 0), ("", "", 0))):
            with self.subTest(names=names):
                share = self._share_with_a_return(*names)
                self.assertEqual((share["players"], share["reached"]), (2, 2))
                self.assertEqual([count for _start, _end, count in share["counts"]], [2, 1, 2])
                self.assertEqual(share["text"], "Share:97% of group")

    def test_a_member_who_leaves_the_group_in_the_fight_was_of_it(self):
        """Issue #652: the log says so with a UNIT_CHANGED, and the fight
        ends without them. It was their fight, buff and all: they are in the
        fight's group as they are in its rows, and not in the next one's. So
        is one the log shows joining in it."""
        def changed(ts, flag):
            return (f'{ts},UNIT_CHANGED,2,6,1,"Templar Friend","@templar",1002,50,2547,0,PLAYER_ALLY,{flag}')
        half = [_effect(10000, 'GAINED', COURAGE, _player(1), _player(2)),
                _effect(20000, 'FADED', COURAGE, _player(1), _player(2))]
        next_fight = ['40000,BEGIN_COMBAT'] + _builds(40001, 1, 2) + [
            _effect(40002, 'GAINED', COURAGE, _player(1), _player(2)),
            _hit(41000, 2, 1000, 900000), _hit(59000, 1, 1000, 900000), '60000,END_COMBAT']
        rules = "Share = 109966 on group each\n"
        fights = _run(FIGHT_START + half + [changed(21000, "F")] + FIGHT_END + next_fight,
                      rules).fight_history.fights
        texts = {_items(fight)["Share"]["text"] for fight in fights}
        self.assertEqual(texts, {"Share:25% of group", "Share:0%"})
        first = next(fight for fight in fights if _items(fight)["Share"]["seen"])
        self.assertEqual([p["group"] for p in first.player_names], [True, True])
        [fight] = _run([changed(9000, "F")] + FIGHT_START + half + [changed(21000, "T")] + FIGHT_END,
                       rules).fight_history.fights
        self.assertEqual(_items(fight)["Share"]["text"], "Share:25% of group")

    def test_strangers_do_not_make_a_share_of_the_group_expected(self):
        """Issue #652: a player with no group beside five strangers who have
        the buff. The share is of that player alone, so it is not a large
        group's row that nobody had."""
        ids = range(3, 8)
        strangers = [f'2800,UNIT_ADDED,{n},PLAYER,F,{n},0,F,6,1,"Passer {n}","@passer{n}",{1000 + n},50,2547,0,'
                     'PLAYER_ALLY,F' for n in ids]
        rules = "Share = 109966 on group each expected large\nAny = 109966 on group expected large\n"
        lines = (['2700,UNIT_REMOVED,2'] + strangers + FIGHT_START[:1] + _builds(10001, 1, *ids)
                 + [_effect(10002, 'GAINED', COURAGE, _player(n), _player(n)) for n in ids]
                 + [_hit(12000, n, 1000, 900000) for n in ids] + FIGHT_END)
        items = _items(_run(lines, rules).fight_history.fights[0])
        self.assertEqual((items["Any"]["expected"], items["Any"]["text"]), (True, "Any:100%"))
        self.assertEqual((items["Share"]["seen"], items["Share"]["expected"], items["Share"]["shown"]),
                         (False, False, False))
        # One of the five in the group makes no large group either
        lines[1] = lines[1].replace("PLAYER_ALLY,F", "PLAYER_ALLY,T")
        share = _items(_run(lines, rules).fight_history.fights[0])["Share"]
        self.assertEqual((share["expected"], share["players"], share["text"]), (False, 2, "Share:50% of group"))

    def test_no_rules_means_nothing_tracked(self):
        analyzer = _run(FIGHT_START + [
            _effect(12000, 'GAINED', OB_A, _player(1), _unit(70)),
        ] + FIGHT_END, rules="")
        fight = analyzer.fight_history.fights[0]
        self.assertEqual((fight.tracked, fight.buff_summary), ([], ""))

    def test_two_casters_copies_on_the_boss_both_count(self):
        """Issue #336: player 2's Off-Balance outlasts player 1's, so the boss
        has it from 12 to 26 s, where the first FADED once ended it (20%)."""
        analyzer = _run(_boss_fight(
            _effect(12000, 'GAINED', OB_A, _player(1), _unit(70)),
            _effect(14000, 'GAINED', OB_A, _player(2), _unit(70)),
            _effect(16000, 'FADED', OB_A, _player(1), _unit(70)),
            _effect(26000, 'FADED', OB_A, _player(2), _unit(70)),
        ))
        self.assertEqual(_items(analyzer.fight_history.fights[0])["OB"]["uptime_pct"], 70.0)

    def test_the_effects_on_a_dead_player_and_a_dead_mob(self):
        """Player 2 dies with two copies of Major Courage on them, and the
        game writes a FADED for one alone: the other ends with it. A taunt
        on a mob that dies without a FADED ends on the strip at the death (in a
        fight without a boss, where the strip draws a mob's)."""
        analyzer = _run(FIGHT_START + [
            _hit_unit(11000, 1, 71),
            _effect(12000, 'GAINED', COURAGE, _player(1), _player(2)),
            _effect(13000, 'GAINED', COURAGE, _unit(90, 45478), _player(2)),
            f"15000,COMBAT_EVENT,DIED,GENERIC,0,0,0,900,{ABILITY},{_unit(70)},{_player(2, 0)}",
            _effect(15000, 'FADED', COURAGE, _unit(90, 45478), _player(2)),
            _effect(16000, 'GAINED', TAUNT, _player(1), _unit(71, MOB_HEALTH)),
            _died(20000, 71),
            '30000,END_COMBAT',
        ], WITH_TAUNT)
        fight = analyzer.fight_history.fights[0]
        self.assertEqual(_items(fight)["Everyone"]["uptime_pct"], 15.0)
        self.assertEqual([(iv["start_ms"], iv["end_ms"])
                          for iv in _items(fight)["Taunt"]["intervals"]], [(6000, 10000)])

    def test_the_default_rules_are_the_whole_uptime_line(self):
        # The group buffs and the taunt are rules like the rest. A group of
        # two is small: the group buffs are expected only in a large group
        # and the debuffs but Major Breach nowhere, so the line has what was
        # seen, the taunt and Major Breach (issue #243) being expected here
        # anyway, Major Breach at 0% as nobody applied it
        analyzer = _run(_boss_fight(
            _effect(10000, 'GAINED', COURAGE, _player(1), _player(2)),
            _effect(20000, 'FADED', COURAGE, _player(1), _player(2)),
            _effect(10000, 'GAINED', TAUNT, _player(1), _unit(70)),
            _effect(22000, 'FADED', TAUNT, _player(1), _unit(70)),
        ), rules=DEFAULT_RULES)
        self.assertEqual(analyzer.fight_history.fights[0].buff_summary,
                         "Major Courage:50% Taunt:60% Major Breach:0%")


class TestTrialDummyMajorBreach(unittest.TestCase):
    """Issue #243: the Trial dummy keeps its own Major Breach (120010) from
    its spawn, so a session begun later never sees it applied; the
    expected Major Breach rule reads it up for the whole fight there, as
    the Armour row does, instead of a red 0%."""

    RULE = "Major Breach = 61743 120010 on boss expected small large\n"

    def _parse(self, name):
        analyzer = _run([
            _mob(2600, 75, name, boss="T", health=BOSS_HEALTH),
            *FIGHT_START,
            _hit_unit(11000, 1, 75, BOSS_HEALTH), _hit_unit(12000, 2, 75, BOSS_HEALTH),
            _hit_unit(29000, 1, 75, BOSS_HEALTH),
            '30000,END_COMBAT',
        ], rules=self.RULE)
        return _items(analyzer.fight_history.fights[0])["Major Breach"]

    def test_the_dummys_own_major_breach_is_up_for_the_whole_fight(self):
        item = self._parse("Target Iron Atronach, Trial")
        self.assertEqual((item["seen"], item["uptime_pct"]), (True, 100.0))

    def test_any_other_target_without_it_reads_an_expected_zero(self):
        item = self._parse("Target Iron Atronach")
        self.assertEqual((item["seen"], item["expected"], item["uptime_pct"]), (False, True, 0.0))


class TestFightsWithoutABoss(unittest.TestCase):
    """A trash pack: a boss rule measures the mobs the group fought and says
    how many it reached; a mob's death ends the effects on it."""

    def test_a_boss_rule_measures_the_pack_and_counts_the_mobs(self):
        # Two deckhands hit and no boss: Off-Balance on one for 6 s, on the
        # other for 2 s inside that
        analyzer = _run(FIGHT_START + [
            _mob(10500, 72, "Dreadsail Sailor"),
            _hit_unit(11000, 1, 71), _hit_unit(11000, 2, 72),
            _effect(12000, 'GAINED', OB_A, _player(1), _unit(71, MOB_HEALTH)),
            _effect(14000, 'GAINED', OB_A, _player(2), _unit(72, MOB_HEALTH)),
            _effect(16000, 'FADED', OB_A, _player(2), _unit(72, MOB_HEALTH)),
            _effect(18000, 'FADED', OB_A, _player(1), _unit(71, MOB_HEALTH)),
            '30000,END_COMBAT',
        ])
        items = _items(analyzer.fight_history.fights[0])
        self.assertEqual((items["OB"]["text"], items["OB"]["units"]), ("OB:30% on 2 of 2 mobs", "mobs"))
        self.assertEqual((items["OB"]["mobs_reached"], items["OB"]["mobs"]), (2, 2))
        self.assertEqual(sorted(iv["target"] for iv in items["OB"]["intervals"]),
                         ["Dreadsail Deckhand", "Dreadsail Sailor"])
        # A group rule is unchanged by the fight having no boss
        self.assertEqual(items["Everyone"]["text"], "Everyone:0%")

    def test_a_dead_mobs_effect_ends_at_its_death_and_stays_out_of_the_next_pull(self):
        analyzer = _run(FIGHT_START + [
            _mob(10500, 72, "Dreadsail Sailor"),
            _hit_unit(11000, 1, 71),
            _effect(12000, 'GAINED', OB_A, _player(1), _unit(71, MOB_HEALTH)),
            _died(16000, 71),  # and no FADED line for its Off-Balance
            '30000,END_COMBAT',
            # The next pull in the zone, against the sailor
            '40000,BEGIN_COMBAT', *_builds(40001, 1, 2),
            _hit_unit(41000, 1, 72),
            '50000,END_COMBAT',
        ])
        first, second = analyzer.fight_history.fights
        self.assertEqual(_items(first)["OB"]["text"], "OB:20% on 1 of 1 mobs")
        # Reached nothing: no count after the 0, though the pack is known
        self.assertEqual((_items(second)["OB"]["text"], _items(second)["OB"]["mobs"]), ("OB:0%", 1))

    def test_each_averages_the_bosses(self):
        analyzer = _run(_boss_fight(
            _mob(10500, 72, "Second Boss", boss="T", health=BOSS_HEALTH),
            _hit_unit(11000, 2, 72, BOSS_HEALTH),
            _effect(10000, 'GAINED', TAUNT, _player(1), _unit(70)),  # 70 taunted throughout
        ), rules="Taunt = 38254 on boss each\nAny boss = 38254 on boss\n")
        items = _items(analyzer.fight_history.fights[0])
        # The second boss is hit in one second of the fight, the first in 20
        self.assertEqual((items["Taunt"]["text"], items["Taunt"]["fight_pct"]), ("Taunt:95%", 50.0))
        self.assertEqual(items["Any boss"]["text"], "Any boss:100%")


if __name__ == '__main__':
    unittest.main()
