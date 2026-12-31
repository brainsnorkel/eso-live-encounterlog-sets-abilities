#!/usr/bin/env python3
"""Possible group issues (group_issues): the rules, the engine's facts
from a log, and the (i) after the fight's title with its popup."""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from build_session import fights as session_fights

import group_issues
from group_issues import GroupFight, GroupMember, group_findings

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

SUNSPIRE = "1121"


def _member(key, tank=False, stars=None, applied=False, infused=None, source="", value=None,
            said=False):
    """*infused* stands for the strongest glyph's value: a gold glyph on an
    Infused weapon (2,108) or on another (1,622); *value* gives it outright.
    *said*: the row carries a tank's own Crusher finding."""
    if value is None and infused is not None:
        value = 2108 if infused else 1622
    return GroupMember(key, tank, dict(stars or {}), crusher_value=value,
                       crusher_applied=applied, crusher_from=source, crusher_said=said)


def _fight(rows=(), members=12, duration=60.0, zone=SUNSPIRE, veteran=True, boss=True,
           dummy=False, courage=True, breach=True, crusher=True, unread=False):
    if not rows:
        rows = (_member("1", applied=True, infused=True, source="Infused Ice Staff, back bar"),)
    return GroupFight(members, duration, zone, veteran, boss, dummy, courage, breach, crusher,
                      tuple(rows), unread)


def _rules(fight):
    return [f["rule"] for f in group_findings(fight)]


class TestRules(unittest.TestCase):

    def test_a_group_with_everything_has_nothing_to_say(self):
        self.assertEqual(group_findings(_fight()), [])

    def test_only_a_large_group_in_a_veteran_trial_is_judged(self):
        bare = {"courage": False, "breach": False, "crusher": False}
        self.assertEqual(len(group_findings(_fight(**bare))), 3)
        self.assertEqual(group_findings(_fight(members=4, **bare)), [])
        self.assertEqual(group_findings(_fight(veteran=False, **bare)), [])
        # A dungeon, and twelve-player content whose usual group is not known
        self.assertEqual(group_findings(_fight(zone="1055", **bare)), [])
        self.assertEqual(group_findings(_fight(zone="1565", **bare)), [])

    def test_what_the_group_put_up_is_judged_in_boss_fights_of_30_s(self):
        bare = {"courage": False, "breach": False, "crusher": False}
        self.assertEqual(_rules(_fight(**bare)),
                         ["group-no-courage", "group-no-breach", "group-no-crusher"])
        self.assertEqual(_rules(_fight(duration=30.0, **bare)),
                         ["group-no-courage", "group-no-breach", "group-no-crusher"])
        self.assertEqual(_rules(_fight(duration=29.9, **bare)), [])
        self.assertEqual(_rules(_fight(boss=False, **bare)), [])
        # The Trial dummy keeps a group's debuffs on itself
        self.assertEqual(_rules(_fight(dummy=True, **bare)), [])

    def test_each_absence_alone(self):
        found = group_findings(_fight(courage=False))
        self.assertEqual([f["title"] for f in found], ["No Major Courage on the group"])
        self.assertIn("430 Weapon and Spell Damage", found[0]["detail"])
        self.assertEqual(found[0]["who"], [])
        self.assertEqual(_rules(_fight(breach=False)), ["group-no-breach"])
        self.assertEqual(_rules(_fight(crusher=False)), ["group-no-crusher"])

    def test_crusher_from_weapons_that_are_not_infused_names_who_and_what(self):
        rows = (_member("5", applied=True, infused=False, source="Defending Ice Staff, front bar"),
                _member("6", applied=True, infused=False, source="Charged Dagger, back bar"),
                _member("7"))
        found = group_findings(_fight(rows))
        self.assertEqual([f["rule"] for f in found], ["group-crusher-not-infused"])
        self.assertEqual(found[0]["who"], [["5", "Defending Ice Staff, front bar"],
                                           ["6", "Charged Dagger, back bar"]])
        self.assertEqual(found[0]["who_label"], "Applied by")
        self.assertIn("2,108", found[0]["detail"])
        # One Infused caster is enough; a caster whose glyph is unknown
        # leaves the question open
        rows_ok = rows + (_member("8", applied=True, infused=True, source="Infused Ice Staff"),)
        self.assertEqual(group_findings(_fight(rows_ok)), [])
        rows_unknown = rows[:1] + (_member("9", applied=True, infused=None),)
        self.assertEqual(group_findings(_fight(rows_unknown)), [])
        # Nor in a trash fight
        self.assertEqual(group_findings(_fight(rows, boss=False)), [])

    def test_torugs_pact_on_a_glyph_of_another_trait_is_no_finding(self):
        # Five pieces of Torug's Pact: 1,622 x 1.45 = 2,351, past an
        # Infused glyph's 2,108 (pen_crit.crusher_weapons)
        rows = (_member("5", applied=True, value=2351,
                        source="Defending Ice Staff, front bar, Torug's Pact"),
                _member("6", applied=True, infused=False, source="Charged Dagger, back bar"))
        self.assertEqual(group_findings(_fight(rows)), [])
        self.assertEqual(group_issues.CRUSHER_INFUSED_VALUE, 2108)

    def test_crusher_from_a_source_no_row_stands_for_leaves_it_open(self):
        # Some Crusher came from no named source or a unit outside the
        # group's rows: that glyph is not read, so nothing is said
        rows = (_member("5", applied=True, infused=False, source="Defending Dagger, front bar"),)
        self.assertEqual(_rules(_fight(rows)), ["group-crusher-not-infused"])
        self.assertEqual(group_findings(_fight(rows, unread=True)), [])
        # No Crusher at all is still said
        self.assertEqual(_rules(_fight(rows, crusher=False, unread=False)), ["group-no-crusher"])

    def test_a_tanks_own_crusher_finding_says_it_for_the_group(self):
        # The maintainer's decisions: the group's not-Infused finding stays
        # quiet when every player it would name has a tank's own Crusher
        # finding (issue #317) on their row
        tank = _member("5", tank=True, applied=True, infused=False,
                       source="Defending Ice Staff, front bar", said=True)
        self.assertEqual(_rules(_fight([tank._replace(crusher_said=False)])),
                         ["group-crusher-not-infused"])
        self.assertEqual(group_findings(_fight([tank])), [])
        other_tank = _member("6", tank=True, applied=True, infused=False,
                             source="Charged Ice Staff, back bar", said=True)
        self.assertEqual(group_findings(_fight([tank, other_tank])), [])
        # Crusher from another player is still named, theirs and the tank's
        dps = _member("7", applied=True, infused=False, source="Precise Maul, front bar")
        found = group_findings(_fight([tank, dps]))
        self.assertEqual([f["rule"] for f in found], ["group-crusher-not-infused"])
        self.assertEqual(found[0]["who"], [["5", "Defending Ice Staff, front bar"],
                                           ["7", "Precise Maul, front bar"]])
        self.assertEqual(_rules(_fight([dps, _member("8", tank=True, said=True)])),
                         ["group-crusher-not-infused"])
        # No Crusher at all is still said beside a tank's finding
        self.assertEqual(_rules(_fight([tank], crusher=False)), ["group-no-crusher"])

    def test_which_findings_are_a_tanks_own_crusher_finding(self):
        def row(*rules):
            return {"unit_id": 1, "build_issues": [{"rule": rule} for rule in rules]}
        says = group_issues.tank_says_crusher
        self.assertTrue(says(row("tank-crusher")))
        self.assertTrue(says(row("no-food", "tank-crusher-weapon")))
        self.assertFalse(says(row("no-tank-breach", "no-food")))
        self.assertFalse(says(row()))
        self.assertFalse(says({"unit_id": 2}))

    def test_a_star_slotted_twice_names_its_holders_with_their_procs(self):
        rows = (_member("1", stars={"Enlivening Overflow": 4, "From the Brink": 0}),
                _member("2", stars={"Enlivening Overflow": 1}),
                _member("3", stars={"From the Brink": 2}),
                _member("4", stars={"From the Brink": 1}),
                _member("5", applied=True, infused=True))
        found = group_findings(_fight(rows))
        self.assertEqual([f["title"] for f in found],
                         ["Two players slot Enlivening Overflow", "Three players slot From the Brink"])
        overflow, brink = found
        self.assertEqual(overflow["who"], [["1", "4 procs this fight"], ["2", "1 proc this fight"]])
        self.assertEqual(overflow["who_label"], "Slotted by")
        self.assertEqual(overflow["star"], "Enlivening Overflow")
        self.assertTrue(overflow["star_url"].endswith("enlivening-overflow"))
        self.assertIn("once every 12 seconds per player", overflow["detail"])
        self.assertEqual([key for key, _note in brink["who"]], ["1", "3", "4"])
        self.assertIn("once every 30 seconds", brink["detail"])
        # Judged in every fight, trash and short ones included
        self.assertEqual(_rules(_fight(rows, boss=False, duration=5.0)),
                         ["group-second-star", "group-second-star"])
        # One holder of each is the point
        self.assertEqual(group_findings(_fight(rows[1:3] + rows[4:])), [])

    def test_more_tanks_than_the_trial_takes(self):
        tanks = tuple(_member(str(i), tank=True) for i in range(1, 5))
        crusher = (_member("9", applied=True, infused=True),)
        self.assertEqual(group_findings(_fight(tanks[:2] + crusher)), [])
        found = group_findings(_fight(tanks[:3] + crusher, boss=False, duration=5.0))
        self.assertEqual([f["title"] for f in found], ["Three tanks in the group"])
        self.assertEqual(found[0]["who"], [["1", ""], ["2", ""], ["3", ""]])
        self.assertEqual(found[0]["who_label"], "Tanking:")
        self.assertIn("usually runs two tanks.", found[0]["detail"])
        # Veteran Cloudrest takes three, one for each mini-boss
        cloudrest = group_issues.CLOUDREST_ZONE_ID
        self.assertEqual(group_findings(_fight(tanks[:3] + crusher, zone=cloudrest)), [])
        found = group_findings(_fight(tanks + crusher, zone=cloudrest))
        self.assertEqual([f["title"] for f in found], ["Four tanks in the group"])
        self.assertIn("three in veteran Cloudrest", found[0]["detail"])
        self.assertIn("past 3 ", found[0]["detail"])

    def test_the_courage_ids_are_the_strip_rows(self):
        """The finding and the strip's red 0% row agree: the same ids as the
        strip's default Major Courage row (the old six-id set is gone)."""
        from effect_rules import UPTIME_LINE_RULES, parse_rules
        strip = next(rule for rule in parse_rules(UPTIME_LINE_RULES)[0]
                     if rule.name == group_issues.MAJOR_COURAGE)
        self.assertEqual(group_issues.MAJOR_COURAGE_IDS, strip.ids)
        self.assertNotIn("120015", group_issues.MAJOR_COURAGE_IDS)


# ---- the engine: a veteran Sunspire group of five ----

EPOCH = 1759600000000
BOSS = '70,105634/105634,0/0,0/0,0/0,0/0,0,0.4081,0.5662,0.0256'


def _unit(unit_id):
    return f'{unit_id},22762/22762,26657/26657,13021/13021,500/500,1000/1000,0,0.2696,0.5942,5.5492'


def _effect(ts, source, ability_id, target=None):
    return (f'{ts},EFFECT_CHANGED,GAINED,1,4021668,{ability_id},{_unit(source)},'
            f'{BOSS if target is None else _unit(target)}')


def _gear(*items):
    return '[' + ','.join('[' + ','.join(item) + ']' for item in items) + ']'


def _weapon(slot, item_id, trait, enchant):
    return [slot, item_id, 'T', '16', trait, 'LEGENDARY', '0', enchant, 'T', '16', 'LEGENDARY']


def _torugs(slot):
    # an armour piece of Torug's Pact (set 75)
    return [slot, '150000', 'T', '16', 'ARMOR_DIVINES', 'LEGENDARY', '75', 'INCREASE_HEALTH',
            'T', '16', 'LEGENDARY']


DAGGERS = _gear(_weapon('MAIN_HAND', '200834', 'WEAPON_PRECISE', 'POISONED_WEAPON'))
DEFENDING_CRUSHER = _gear(_weapon('MAIN_HAND', '200834', 'WEAPON_DEFENDING', 'REDUCE_ARMOR'))
INFUSED_CRUSHER = _gear(_weapon('MAIN_HAND', '200834', 'WEAPON_INFUSED', 'REDUCE_ARMOR'))
# Five pieces of Torug's Pact behind a Defending glyph: 2,351, past Infused
TORUGS_CRUSHER = _gear(_weapon('MAIN_HAND', '200834', 'WEAPON_DEFENDING', 'REDUCE_ARMOR'),
                       *(_torugs(slot) for slot in ('HEAD', 'CHEST', 'LEGS', 'HAND', 'FEET')))
OVERFLOW = '[156008],[1]'
# Spell Power Cure's Major Courage as the log writes it: the buff's own id
# and the set's second copy, from the same caster to the same receiver
SPELL_POWER_CURE = ('109966', '66902')
# The caster-less Major Courage of a fixed 258 some players carry all fight
PERSONAL_COURAGE = ('120015',)


def _session(zone='1121,"Sunspire",VETERAN', courage=(), breach=False, crusher_gear=None,
             overflow_proc=False, outsider_crusher=False):
    """Five grouped players and a boss; players 1 and 2 slot Enlivening
    Overflow; player 3 gains Major Courage under the ids *courage* (True:
    Spell Power Cure's); player 5 applies Crusher when *crusher_gear* is
    given; a player outside the group (unit 9) applies Crusher too when
    *outsider_crusher*."""
    if courage is True:
        courage = SPELL_POWER_CURE
    begin, end = 10000, 50000
    lines = [f'1000,BEGIN_LOG,{EPOCH},15,"NA Megaserver","en","eso.live.12.1"',
             f'1000,ZONE_CHANGED,{zone}']
    for unit in range(1, 6):
        local = 'T' if unit == 1 else 'F'
        lines.append(f'2000,UNIT_ADDED,{unit},PLAYER,{local},{unit},0,F,3,4,"Char{unit}",'
                     f'"@player{unit}",{1000 + unit},50,3224,0,PLAYER_ALLY,T')
    if outsider_crusher:
        lines.append('2000,UNIT_ADDED,9,PLAYER,F,9,0,F,3,4,"Char9","@outsider",1009,50,3224,0,'
                     'PLAYER_ALLY,F')
    lines += ['2500,UNIT_ADDED,70,MONSTER,F,0,105634,T,0,0,"Test Boss","",0,50,160,0,HOSTILE,F',
              '2600,ABILITY_INFO,12345,"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
              f'{begin},BEGIN_COMBAT']
    for unit in range(1, 6):
        effects = OVERFLOW if unit in (1, 2) else '[],[]'
        gear = crusher_gear if (unit == 5 and crusher_gear) else DAGGERS
        lines.append(f'{begin + 1},PLAYER_INFO,{unit},{effects},{gear},[12345],[12345]')
    for unit in range(1, 6):
        lines.append(f'{begin + 900 + unit},BEGIN_CAST,0,F,4021667,12345,{_unit(unit)},{BOSS}')
        lines.append(f'{begin + 1000 + unit},COMBAT_EVENT,DAMAGE,PHYSICAL,1,50000,0,4021667,'
                     f'12345,{_unit(unit)},{BOSS}')
    for courage_id in courage or ():
        lines.append(_effect(begin + 3000, 4, courage_id, target=3))
    if breach:
        lines.append(_effect(begin + 3000, 4, '61743'))
    if crusher_gear:
        lines.append(_effect(begin + 3000, 5, '17906'))
    if outsider_crusher:
        lines.append(_effect(begin + 3500, 9, '17906'))
    if overflow_proc:
        lines.append(_effect(begin + 4000, 1, '156012', target=3))
    lines.append(f'{end},END_COMBAT')
    return lines


class TestEngine(unittest.TestCase):

    def _found(self, **kw):
        entries = session_fights(_session(**kw))
        self.assertEqual(len(entries), 1)
        return entries[0], entries[0].group_issues

    def test_only_the_buffs_own_id_clears_no_courage(self):
        """As the strip's row reads it: Spell Power Cure's twin ids clear
        it, a caster-less 120015 on one player does not, and the strip's
        default row reads 0% for that fight too."""
        from effect_rules import UPTIME_LINE_RULES, EffectTracker, parse_rules
        from esolog_tail import ESOLogAnalyzer
        from fight_history import FightHistory

        def rules_of(courage):
            return [f["rule"] for f in self._found(courage=courage, breach=True,
                                                   crusher_gear=INFUSED_CRUSHER)[1]]
        self.assertNotIn("group-no-courage", rules_of(SPELL_POWER_CURE))
        self.assertNotIn("group-no-courage", rules_of(('109966',)))
        self.assertIn("group-no-courage", rules_of(PERSONAL_COURAGE))
        # The strip's default rules, as a fresh install has them
        analyzer = ESOLogAnalyzer()
        analyzer.fight_history = FightHistory()
        analyzer.effect_tracker = EffectTracker(parse_rules(UPTIME_LINE_RULES)[0])
        analyzer.current_log_file = 'Encounter.log'
        for line in _session(courage=PERSONAL_COURAGE):
            parsed = analyzer.log_parser.parse_line(line)
            if parsed is not None:
                analyzer.process_log_entry(parsed)
        entry = analyzer.fight_history.fights[0]
        row = next(item for item in entry.tracked if item["name"] == "Major Courage")
        self.assertEqual(row["uptime_pct"], 0.0)
        self.assertTrue(row["expected"])  # the red 0% row

    def test_who_left_the_group_in_the_fight_is_in_none_of_its_figures(self):
        """The rules read the group as it stood at the fight's end, its
        number and its buffs alike. The timeline's share counts the one who
        left (issue #652); counted in the number alone they made a large
        group of this, in which "nobody" had the Major Courage they had."""
        lines = _session(courage=SPELL_POWER_CURE, breach=True, crusher_gear=INFUSED_CRUSHER)
        ended = int(lines[-1].split(",")[0])
        lines.insert(-1, f'{ended - 1},UNIT_CHANGED,3,3,4,"Char3","@player3",1003,50,3224,0,PLAYER_ALLY,F')
        [entry] = session_fights(lines)
        self.assertEqual([player["group"] for player in entry.player_names], [True] * 5)
        self.assertEqual(entry.group_issues, [])

    def test_a_group_without_its_kit(self):
        entry, found = self._found()
        self.assertEqual([f["rule"] for f in found],
                         ["group-no-courage", "group-no-breach", "group-no-crusher",
                          "group-second-star"])
        star = found[-1]
        self.assertEqual(star["who"], [["1", "0 procs this fight"], ["2", "0 procs this fight"]])
        names = {p["unit_id"]: p["name"] for p in entry.players}
        self.assertEqual([names[key] for key, _note in star["who"]], ["@player1", "@player2"])

    def test_the_kit_clears_each_finding_and_a_proc_is_counted(self):
        _entry, found = self._found(courage=True, breach=True, crusher_gear=INFUSED_CRUSHER,
                                    overflow_proc=True)
        self.assertEqual([f["rule"] for f in found], ["group-second-star"])
        self.assertEqual(found[0]["who"], [["1", "1 proc this fight"], ["2", "0 procs this fight"]])

    def test_crusher_from_a_weapon_that_is_not_infused(self):
        _entry, found = self._found(courage=True, breach=True, crusher_gear=DEFENDING_CRUSHER)
        crusher = [f for f in found if f["rule"] == "group-crusher-not-infused"]
        self.assertEqual(len(crusher), 1)
        self.assertEqual(crusher[0]["who"], [["5", "Defending Dagger, front bar"]])

    def test_crusher_under_oakensoul_ring_is_from_the_bar_in_use(self):
        """Issue #585: a Defending dagger on the front bar and an Infused one
        on the back. Without the ring the Infused one stands for the player,
        and with it until a cast has told the bar."""
        weapons = (_weapon('MAIN_HAND', '200834', 'WEAPON_DEFENDING', 'REDUCE_ARMOR'),
                   _weapon('BACKUP_MAIN', '200834', 'WEAPON_INFUSED', 'REDUCE_ARMOR'))
        ring = ['RING1', '187658', 'T', '16', 'JEWELRY_ARCANE', 'LEGENDARY', '658', 'INCREASE_HEALTH',
                'T', '16', 'LEGENDARY']

        def crusher(cast, *items):
            lines = [line.replace('[12345],[12345]', '[777,12345],[888,12345]') if ',PLAYER_INFO,5,' in line else line
                     for line in _session(courage=True, breach=True, crusher_gear=_gear(*items))]
            at = lines.index(next(line for line in lines if ',BEGIN_CAST,' in line and ',12345,5,' in line))
            lines[at] = lines[at].replace(',4021667,12345,', f',4021700,{cast},')
            lines[2:2] = [f'1500,ABILITY_INFO,{n},"{name}","/esoui/art/icons/ability_mage_001.dds",F,F'
                          for n, name in ((777, 'Front Skill'), (888, 'Back Skill'))]
            entries = session_fights(lines)
            return [f["who"] for f in entries[0].group_issues if f["rule"] == "group-crusher-not-infused"]
        self.assertEqual(crusher(777, *weapons, ring), [[["5", "Defending Dagger, front bar"]]])
        self.assertEqual(crusher(888, *weapons, ring), [])
        self.assertEqual(crusher(12345, *weapons, ring), [])
        self.assertEqual(crusher(777, *weapons), [])

    def test_torugs_pact_behind_a_defending_glyph_is_no_finding(self):
        _entry, found = self._found(courage=True, breach=True, crusher_gear=TORUGS_CRUSHER)
        self.assertEqual([f["rule"] for f in found], ["group-second-star"])

    def test_a_tank_finding_on_a_row_quiets_the_group_finding(self):
        """The tank rules put their findings on the rows before the group's
        are judged: issue #317's finding on the row of the player who
        applied Crusher quiets the group's; on another row it does not."""
        from unittest import mock
        tank = {"rule": "tank-crusher", "title": "Crusher on an ice staff that is not Infused",
                "detail": "", "set": "", "skill": ""}
        with mock.patch("esolog_tail.tank_crusher_findings", return_value={"5": tank}):
            entry, found = self._found(courage=True, breach=True, crusher_gear=DEFENDING_CRUSHER)
        self.assertEqual([f["rule"] for f in found], ["group-second-star"])
        row = next(p for p in entry.players if str(p["unit_id"]) == "5")
        self.assertIn(tank, row["build_issues"])
        with mock.patch("esolog_tail.tank_crusher_findings", return_value={"4": tank}):
            _entry, found = self._found(courage=True, breach=True, crusher_gear=DEFENDING_CRUSHER)
        self.assertEqual([f["rule"] for f in found], ["group-crusher-not-infused", "group-second-star"])

    def test_crusher_from_a_player_outside_the_group_leaves_it_open(self):
        _entry, found = self._found(courage=True, breach=True, crusher_gear=DEFENDING_CRUSHER,
                                    outsider_crusher=True)
        self.assertEqual([f["rule"] for f in found], ["group-second-star"])

    def test_not_judged_outside_a_veteran_trial(self):
        self.assertEqual(self._found(zone='1121,"Sunspire",NORMAL')[1], [])
        self.assertEqual(self._found(zone='1055,"Scalecaller Peak",VETERAN')[1], [])

    def test_the_courage_rule_leaves_the_pen_crit_figures_alone(self):
        """Major Courage rides on the pen/crit tracker as one more rule; its
        figures read only their own rules, by name."""
        import pen_crit
        tracker = pen_crit.new_tracker()
        with_courage = pen_crit.new_tracker(
            [group_issues_rule()])
        self.assertEqual([r.name for r in with_courage.rules][:-1], [r.name for r in tracker.rules])
        self.assertEqual(with_courage.rules[-1].name, "Major Courage")


def group_issues_rule():
    from effect_rules import Rule
    return Rule(group_issues.MAJOR_COURAGE, group_issues.MAJOR_COURAGE_IDS, "group")


# ---- the GUI ----

GROUP_FINDINGS = [
    {"rule": "group-second-star", "title": "Two players slot Enlivening Overflow",
     "detail": "Enlivening Overflow gives <recovery>.", "who_label": "Slotted by",
     "who": [["1", "4 procs this fight"], ["2", "0 procs this fight"]],
     "star": "Enlivening Overflow",
     "star_url": "https://eso-hub.com/en/champion-points/enlivening-overflow"},
    {"rule": "group-no-courage", "title": "No Major Courage on the group",
     "detail": "Major Courage adds 430.", "who_label": "", "who": []},
]


def _entry(group=True, players=False):
    entry = session_fights()[0]
    for p in entry.players:
        p["build_issues"] = ([{"rule": "x", "title": "A player finding", "detail": "d"}]
                             if players and p["unit_id"] == "2" else [])
    entry.group_issues = [dict(f) for f in GROUP_FINDINGS] if group else []
    return entry


class TestRender(unittest.TestCase):

    def test_the_mark_after_the_title_only_with_group_findings(self):
        from gui.fight_render import GROUP_ISSUES_ALT, render_html
        html = render_html(_entry(), detailed=False)
        self.assertIn('href="esolog:issues/group"', html)
        self.assertIn(f'alt="{GROUP_ISSUES_ALT}"', html)
        # Right after the title
        self.assertLess(html.index("Test Boss"), html.index("esolog:issues/group"))
        self.assertLess(html.index("esolog:issues/group"), html.index("gdps"))
        self.assertNotIn("esolog:issues/group", render_html(_entry(group=False), detailed=False))
        # An entry built before the field existed
        old = _entry(group=False)
        del old.group_issues
        self.assertNotIn("esolog:issues/group", render_html(old, detailed=False))

    def test_the_mark_is_as_tall_as_the_titles_line(self):
        from gui.fight_render import render_html
        html = render_html(_entry(), detailed=False, line_px=16)
        start = html.index('href="esolog:issues/group"')
        self.assertIn("px=21", html[start:start + 300])

    def test_hover_lists_the_titles(self):
        from gui.fight_render import issues_tooltips
        tip = issues_tooltips(_entry())["esolog:issues/group"]
        self.assertIn("<b>Possible group issues</b>", tip)
        self.assertIn("• Two players slot Enlivening Overflow", tip)
        self.assertIn("• No Major Courage on the group", tip)
        self.assertNotIn("esolog:issues/group", issues_tooltips(_entry(group=False)))

    def test_the_popup_text_names_the_players_under_the_mask(self):
        from gui.fight_render import group_issues_html, group_who_text
        from gui.name_mask import NameMask
        entry = _entry()
        html = group_issues_html(entry)
        self.assertIn("<b>Possible group issues</b>", html)
        self.assertIn("Slotted by @brainsnorkel (4 procs this fight), @dualwield (0 procs this fight)",
                      html)
        self.assertIn("Enlivening Overflow gives &lt;recovery&gt;.", html)
        self.assertIn("enlivening-overflow", html)
        self.assertEqual(group_who_text(entry, GROUP_FINDINGS[1]), "")
        hidden = group_issues_html(entry, names=NameMask.for_entry(entry, True))
        self.assertNotIn("dualwield", hidden)
        self.assertEqual(group_issues_html(_entry(group=False)), "")

    def test_the_fight_list_marks_and_hovers_group_findings(self):
        from gui.fight_render import (
            ISSUES_LIST_CUE,
            fight_issues_tooltip,
            issues_description,
            summary_line,
        )
        entry = _entry()
        self.assertIn(ISSUES_LIST_CUE, summary_line(entry, issue_cue=True))
        self.assertNotIn(ISSUES_LIST_CUE, summary_line(_entry(group=False), issue_cue=True))
        tip = fight_issues_tooltip(entry)
        self.assertTrue(tip.startswith("<b>Possible group issues</b>"), tip)
        self.assertIn("the ⓘ after its title for the rules", tip)
        self.assertNotIn("Possible build issues", tip)
        both = fight_issues_tooltip(_entry(players=True))
        self.assertLess(both.index("Possible group issues"), both.index("Possible build issues"))
        self.assertIn("the ⓘ after its title or a player's for the rules", both)
        self.assertEqual(issues_description(entry), "Possible group issues: 2")
        self.assertEqual(issues_description(_entry(players=True)),
                         "Possible group issues: 2; possible build issues: 1 player")
        self.assertEqual(issues_description(_entry(group=False, players=True)),
                         "Possible build issues: 1 player")


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestPopup(unittest.TestCase):

    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _window(self, entry):
        from app_config import AppConfig
        from gui.main_window import MainWindow
        root = Path(self.tmp.name)
        config = AppConfig(path=root / "config.json")
        config.set("log_path", str(root / "Encounter.log"))
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        win._on_fight_completed(entry)
        win.history_list.select_fight(0)
        self.addCleanup(win.close)
        return win

    def _popups(self):
        from gui.build_issues_popup import BuildIssuesPopup
        return [w for w in self.app.topLevelWidgets()
                if isinstance(w, BuildIssuesPopup) and w.isVisible()]

    def test_the_titles_mark_opens_the_groups_findings(self):
        win = self._window(_entry())
        win.fight_view.issues_requested.emit("group")
        self.app.processEvents()
        popups = self._popups()
        self.assertEqual(len(popups), 1)
        text = popups[0].label.text()
        self.assertIn("Possible group issues", text)
        self.assertIn("@brainsnorkel (4 procs this fight)", text)
        popups[0].close()
        self.app.processEvents()

    def test_hide_names_reaches_the_popup(self):
        win = self._window(_entry())
        win._toggle_hide_names(True)
        win.fight_view.issues_requested.emit("group")
        self.app.processEvents()
        popups = self._popups()
        self.assertEqual(len(popups), 1)
        self.assertNotIn("@dualwield", popups[0].label.text())
        popups[0].close()
        self.app.processEvents()

    def test_no_popup_for_a_fight_without_group_findings(self):
        win = self._window(_entry(group=False))
        win.fight_view.issues_requested.emit("group")
        self.app.processEvents()
        self.assertEqual(self._popups(), [])


if __name__ == "__main__":
    unittest.main()
