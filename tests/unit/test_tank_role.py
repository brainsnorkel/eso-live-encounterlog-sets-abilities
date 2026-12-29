#!/usr/bin/env python3
"""Health as the largest pool is a tank's only with something of a tank's
in the build (issue #315): the role the engine puts on a fight's rows.

The second player's max health narrowly leads their stamina, as a damage
dealer's does under a group member's Minor Toughness; what they hold
decides the role. Item ids are ones the bundled tables know: 200834 a
dagger, 133257 a lightning staff, 187194 an ice staff, 224527 a
restoration staff, 139 a shield, 95044 a medium piece; 38250 is Pierce
Armor, a taunt.
"""

import json
import unittest

from build_session import fights as _fights

from ability_icons import bundle_root

EPOCH = 1759600000000
BOSS = '70,105634/105634,0/0,0/0,0/0,0/0,0,0.4081,0.5662,0.0256'
# Health a twentieth over stamina
NARROW = {'health': 34000, 'magicka': 15000, 'stamina': 32400}
DAGGER, LIGHTNING, ICE, RESTO, SHIELD, MEDIUM = '200834', '133257', '187194', '224527', '139', '95044'
TAUNT = '38250'
OAKENSOUL = '658'
PLAIN_BARS = '[12345],[12345]'
FED = '[61257],[1]'
BODY = ('HEAD', 'SHOULDERS', 'CHEST', 'LEGS', 'FEET')


def _heavy_ids(count=5):
    """Item ids the bundled weight table lists as heavy; () without it."""
    try:
        table = json.loads(bundle_root().joinpath('data', 'items', 'armor_weights.json')
                           .read_text(encoding='utf-8'))
    except OSError:
        return ()
    return tuple(str(i) for i in (table.get('heavy') or [])[:count])


HEAVY = _heavy_ids()


def _unit(unit_id, health=22000, magicka=14000, stamina=32000):
    return (f'{unit_id},{health}/{health},{magicka}/{magicka},{stamina}/{stamina},'
            f'500/500,1000/1000,0,0.2696,0.5942,5.5492')


def _cast(ts, unit_id, **pools):
    """A BEGIN_CAST, which is where the engine reads a player's pools."""
    return f'{ts},BEGIN_CAST,0,F,4021667,12345,{_unit(unit_id, **pools)},{BOSS}'


def _hit(ts, unit_id, damage, **pools):
    return (f'{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,{damage},0,4021667,12345,'
            f'{_unit(unit_id, **pools)},{BOSS}')


def _taunt(ts, unit_id):
    return f'{ts},COMBAT_EVENT,TAUNTED,GENERIC,0,0,0,4021669,38254,{_unit(unit_id)},{BOSS}'


def _item(slot, item_id, trait='ARMOR_DIVINES', enchant='MAGICKA'):
    return [slot, item_id, 'T', '16', trait, 'LEGENDARY', '0', enchant, 'T', '16', 'LEGENDARY']


# A glyph per weapon slot, so no bar holds two of one
GLYPHS = {'MAIN_HAND': 'POISONED_WEAPON', 'OFF_HAND': 'FIERY_WEAPON',
          'BACKUP_MAIN': 'BERSERKER', 'BACKUP_OFF': 'ABSORB_STAMINA'}


def _gear(weapons, heavy=0, unread=0):
    """One medium piece, *heavy* heavy ones and *unread* pieces the weight
    table lacks under the weapons, each a (slot, item id) pair; a shield
    carries an armor trait and glyph, as in the log."""
    items = [_item('WAIST', MEDIUM)]
    items += [_item(slot, item_id) for slot, item_id in zip(BODY, HEAVY[:heavy])]
    items += [_item(slot, f'99999999{n}') for n, slot in enumerate(BODY[heavy:heavy + unread])]
    items += [_item(slot, item_id, 'ARMOR_STURDY', 'HEALTH') if item_id == SHIELD
              else _item(slot, item_id, 'WEAPON_PRECISE', GLYPHS[slot])
              for slot, item_id in weapons]
    return '[' + ','.join('[' + ','.join(item) + ']' for item in items) + ']'


DUAL_WIELD = (('MAIN_HAND', DAGGER), ('OFF_HAND', DAGGER), ('BACKUP_MAIN', LIGHTNING))
START = [
    f'1000,BEGIN_LOG,{EPOCH},15,"NA Megaserver","en","eso.live.12.1"',
    '1000,ZONE_CHANGED,1055,"Scalecaller Peak",VETERAN',
    '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Stabby","@blade",1001,50,3224,0,PLAYER_ALLY,T',
    '2000,UNIT_ADDED,2,PLAYER,F,2,0,F,5,7,"Narrow","@narrow",1002,50,1962,0,PLAYER_ALLY,T',
    '2500,UNIT_ADDED,70,MONSTER,F,0,105634,T,0,0,"Test Boss","",0,50,160,0,HOSTILE,F',
    '2600,ABILITY_INFO,12345,"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
    f'2600,ABILITY_INFO,{TAUNT},"Pierce Armor","/esoui/art/icons/ability_1handed_002_a.dds",F,F',
    ('2600,ABILITY_INFO,61257,"Increase Max Health & Magicka",'
     '"/esoui/art/icons/crafting_cooking_grilled_vegetables.dds",T,T'),
]


def _fight(begin, gear, bars=PLAIN_BARS, pools=None, taunts=False, damage=60000):
    """A 29.9 s fight of the two players (under the Major Breach rule's
    30 s): the first a stamina damage dealer, the second with *gear*,
    *bars* and *pools*, dealing *damage* to the first's 60,000."""
    pools = NARROW if pools is None else pools
    lines = [f'{begin},BEGIN_COMBAT',
             f'{begin + 1},PLAYER_INFO,1,{FED},{_gear(DUAL_WIELD)},{PLAIN_BARS}',
             f'{begin + 1},PLAYER_INFO,2,{FED},{gear},{bars}',
             _cast(begin + 900, 1), _hit(begin + 1000, 1, 60000),
             _cast(begin + 1900, 2, **pools), _hit(begin + 2000, 2, damage, **pools)]
    if taunts:
        lines.append(_taunt(begin + 2500, 2))
    lines.append(f'{begin + 29900},END_COMBAT')
    return lines


def _rows(*fights):
    """The second player's (role, the rules of their findings) per fight."""
    out = []
    for entry in _fights(START + [line for fight in fights for line in fight]):
        row = next(p for p in entry.players if p['name'] == '@narrow')
        out.append((row['role'], [f['rule'] for f in row['build_issues']]))
    return out


def _row(*fights):
    return _rows(*fights)[-1]


class TestTheRole(unittest.TestCase):

    def test_a_narrow_lead_and_nothing_of_a_tanks_is_a_damage_dealer(self):
        """Two daggers and a lightning staff. The pools the row shows stay
        the ones read: health is still the largest."""
        self.assertEqual(_row(_fight(10000, _gear(DUAL_WIELD))), ('D', []))
        entry = _fights(START + _fight(10000, _gear(DUAL_WIELD)))[0]
        row = next(p for p in entry.players if p['name'] == '@narrow')
        self.assertEqual((row['h'], row['m'], row['s']), (34000, 15000, 32400))

    def test_however_far_health_leads(self):
        far = {'health': 48000, 'magicka': 15000, 'stamina': 24000}
        self.assertEqual(_row(_fight(10000, _gear(DUAL_WIELD), pools=far)), ('D', []))

    def test_a_restoration_staff_makes_a_healer_of_them(self):
        """On either bar, and whichever of magicka and stamina is larger."""
        for weapons in ((('MAIN_HAND', RESTO), ('BACKUP_MAIN', LIGHTNING)),
                        (('MAIN_HAND', LIGHTNING), ('BACKUP_MAIN', RESTO))):
            self.assertEqual(_row(_fight(10000, _gear(weapons)))[0], 'H', weapons)
        magicka = {'health': 34000, 'magicka': 32400, 'stamina': 15000}
        self.assertEqual(_row(_fight(10000, _gear((('MAIN_HAND', RESTO),)), pools=magicka))[0], 'H')

    def test_a_shield_or_an_ice_staff_keeps_the_tank(self):
        for weapons in ((('MAIN_HAND', DAGGER), ('OFF_HAND', SHIELD)),
                        (('MAIN_HAND', DAGGER), ('OFF_HAND', DAGGER), ('BACKUP_MAIN', ICE)),
                        (('MAIN_HAND', DAGGER), ('BACKUP_MAIN', DAGGER), ('BACKUP_OFF', SHIELD))):
            role, rules = _row(_fight(10000, _gear(weapons)))
            self.assertEqual(role, 'T', weapons)
            self.assertNotIn('tank-in-doubt', rules)

    def test_a_tank_who_cannot_hold_the_boss_is_still_told_so(self):
        """A shield, 2% of an equal share of the damage, no taunt."""
        shield = _gear((('MAIN_HAND', DAGGER), ('OFF_HAND', SHIELD)))
        self.assertEqual(_row(_fight(10000, shield, damage=600)), ('T', ['tank-no-taunt']))

    def test_a_taunt_on_a_bar_keeps_the_tank(self):
        """Pierce Armor on either bar (a shield skill with no shield, which
        is that rule's own finding)."""
        for bars in (f'[{TAUNT}],[12345]', f'[12345],[{TAUNT}]'):
            self.assertEqual(_row(_fight(10000, _gear(DUAL_WIELD), bars=bars)),
                             ('T', ['wrong-weapon']), bars)

    def test_a_taunt_logged_makes_a_tank_from_that_fight_on(self):
        """The fight before their first taunt reads by the build; the fight
        of the taunt and every one after it in the session, a tank."""
        gear = _gear(DUAL_WIELD)
        rows = _rows(_fight(10000, gear), _fight(50000, gear, taunts=True), _fight(90000, gear))
        self.assertEqual([role for role, _rules in rows], ['D', 'T', 'T'])
        self.assertEqual([rules for _role, rules in rows], [[], [], []])

    def test_the_other_players_tools_are_not_theirs(self):
        """The first player's shield and taunt make no tank of the second."""
        lines = _fight(10000, _gear(DUAL_WIELD))
        shield = _gear((('MAIN_HAND', DAGGER), ('OFF_HAND', SHIELD)))
        lines[1] = f'10001,PLAYER_INFO,1,{FED},{shield},[{TAUNT}],[12345]'
        lines.insert(-1, _taunt(12500, 1))
        self.assertEqual(_row(lines), ('D', []))


class TestTheArmor(unittest.TestCase):

    def setUp(self):
        if len(HEAVY) < 5:
            self.skipTest('the bundled weight table is missing')

    def test_five_heavy_pieces_keep_the_tank_and_the_question(self):
        self.assertEqual(_row(_fight(10000, _gear(DUAL_WIELD, heavy=5))), ('T', ['tank-in-doubt']))

    def test_with_a_tanks_share_of_the_damage_the_older_rule_speaks(self):
        self.assertEqual(_row(_fight(10000, _gear(DUAL_WIELD, heavy=5), damage=600)),
                         ('T', ['tank-no-taunt']))

    def test_four_are_a_damage_dealer_in_heavy_armor(self):
        self.assertEqual(_row(_fight(10000, _gear(DUAL_WIELD, heavy=4))), ('D', ['heavy-armor']))
        self.assertEqual(_row(_fight(10000, _gear(DUAL_WIELD, heavy=1))), ('D', []))

    def test_a_piece_the_weight_table_lacks_is_not_the_fifth(self):
        """Four heavy pieces and one of no known weight, as the one such
        build in the logs had (the sandals a new character starts in):
        four heavy pieces, a damage dealer's. Five unknown pieces are no
        armor either."""
        self.assertEqual(_row(_fight(10000, _gear(DUAL_WIELD, heavy=4, unread=1))),
                         ('D', ['heavy-armor']))
        self.assertEqual(_row(_fight(10000, _gear(DUAL_WIELD, unread=5))), ('D', []))

    def test_a_restoration_staff_comes_before_the_armor(self):
        """A healer in heavy armor: no tank, and no question."""
        staff = _gear((('MAIN_HAND', RESTO), ('BACKUP_MAIN', LIGHTNING)), heavy=5)
        self.assertEqual(_row(_fight(10000, staff)), ('H', []))

    def test_a_tool_comes_before_the_staff(self):
        staff = _gear((('MAIN_HAND', RESTO), ('BACKUP_MAIN', ICE)), heavy=5)
        self.assertEqual(_row(_fight(10000, staff))[0], 'T')


class TestOakensoulRing(unittest.TestCase):
    """The ring keeps its wearer on one bar, so only what that bar holds
    makes a tank or a healer (issue #584). They cast 100 or 200, each on
    one bar only, which tells the bar."""

    FRONT, BACK, BOTH = '100', '200', '300'
    INFO = [f'2600,ABILITY_INFO,{n},"{name}","/esoui/art/icons/ability_{icon}.dds",F,F' for n, name, icon in (
        ('100', 'Front Skill', 'mage_001'), ('200', 'Back Skill', 'mage_002'), ('300', 'Both Skill', 'mage_003'),
        ('400', 'Biting Jabs', 'templar_001'), ('500', 'Breath of Life', 'templar_002'),
        ('600', 'Extended Ritual', 'templar_003'))]
    MAGICKA = {'health': 20000, 'magicka': 34000, 'stamina': 15000}
    LEVEL = {'health': 30000, 'magicka': 29500, 'stamina': 29800}
    PLAIN = {'front': (('MAIN_HAND', DAGGER), ('OFF_HAND', DAGGER)), 'back': (('BACKUP_MAIN', LIGHTNING),)}
    HANDS = {'front': ('MAIN_HAND', 'OFF_HAND'), 'back': ('BACKUP_MAIN', 'BACKUP_OFF')}

    def _ring_rows(self, *fights):
        return _rows(self.INFO, *fights)

    def _ring_fight(self, begin, cast, holds=None, on='front', skills=(), ring=True, pools=None,
                    taunts=False, damage=60000, heavy=0):
        """The second player casts *cast* ('' for nothing) in a fight, the
        weapons *holds* and the *skills* on the bar *on*."""
        weapons = dict(self.PLAIN)
        if holds:
            weapons[on] = tuple(zip(self.HANDS[on], holds))
        gear = _gear(weapons['front'] + weapons['back'], heavy=heavy)
        if ring:
            item = _item('RING1', '187658', 'JEWELRY_ARCANE')
            item[6] = OAKENSOUL
            gear = f'{gear[:-1]},[{",".join(item)}]]'
        bars = {'front': [self.FRONT, self.BOTH], 'back': [self.BACK, self.BOTH]}
        bars[on] += skills
        lines = _fight(begin, gear, '[{}],[{}]'.format(*(','.join(bars[b]) for b in ('front', 'back'))),
                       pools=pools, taunts=taunts, damage=damage)
        own = _cast(begin + 1900, 2, **(NARROW if pools is None else pools))
        at = lines.index(own)
        # A cast has a number of its own in the log, and one skill
        lines[at:at + 1] = [own.replace(',4021667,12345,', f',{begin},{cast},')] if cast else []
        return lines

    # What makes a role -> its weapons, its skills, the pools it needs, the role
    SIGNS = {
        'a shield': ((DAGGER, SHIELD), (), None, 'T'),
        'an ice staff': ((ICE,), (), None, 'T'),
        'a taunt': (None, (TAUNT,), None, 'T'),
        'a restoration staff': ((RESTO,), (), MAGICKA, 'H'),
        "a restoration staff, health the largest pool": ((RESTO,), (), None, 'H'),
        'a taunt, the pools level': (None, (TAUNT, '400'), LEVEL, 'T'),
        'a healing skill, the pools level': (None, ('500',), LEVEL, 'H'),
    }

    def test_only_the_bar_in_use_makes_a_role(self):
        for sign, (holds, skills, pools, role) in self.SIGNS.items():
            for used, cast in (('front', self.FRONT), ('back', self.BACK)):
                for on in ('front', 'back'):
                    with self.subTest(sign=sign, used=used, on=on):
                        fight = self._ring_fight(10000, cast, holds, on, skills, pools=pools)
                        self.assertEqual(self._ring_rows(fight)[0][0], role if on == used else 'D')
                        fight = self._ring_fight(10000, cast, holds, on, skills, pools=pools, ring=False)
                        self.assertEqual(self._ring_rows(fight)[0][0], role)

    def test_until_a_cast_has_told_the_bar_it_is_the_front_one(self):
        def roles(on, *casts):
            return [role for role, _rules in self._ring_rows(*(
                self._ring_fight(10000 + 50000 * n, cast, (ICE,), on) for n, cast in enumerate(casts)))]
        self.assertEqual(roles('front', self.BOTH), ['T'])
        self.assertEqual(roles('back', self.BOTH), ['D'])
        # Told by the fight's own casts, and remembered for the next
        self.assertEqual(roles('back', self.BOTH, self.BACK, self.BOTH), ['D', 'T', 'T'])
        self.assertEqual(roles('front', self.BOTH, self.BACK, self.BOTH), ['T', 'D', 'D'])

    def test_bars_the_log_has_not_given_again_take_no_role_away(self):
        """In a new zone a player is known by the session's record, with
        their skills but not which bar each is on (presence.py): there is
        no bar in use to read, and the skills decide as without the ring."""
        zone = ['50000,ZONE_CHANGED,1121,"Sunspire",VETERAN']
        zone += ['51000' + line[line.index(','):] for line in START if ',UNIT_ADDED,' in line]
        for sign in ('a taunt, the pools level', 'a healing skill, the pools level'):
            with self.subTest(sign=sign):
                holds, skills, pools, role = self.SIGNS[sign]
                bars = f'[{",".join((self.FRONT, self.BOTH, *skills))}],[{self.BACK},{self.BOTH}]'
                second = self._ring_fight(60000, self.FRONT, holds, 'front', skills, pools=pools)
                self.assertEqual(sum(bars in line for line in second), 1)
                fights = (self._ring_fight(10000, self.FRONT, holds, 'front', skills, pools=pools), zone,
                          [line.replace(bars, '[],[]') for line in second])
                self.assertEqual([row[0] for row in self._ring_rows(*fights)], [role, role])

    def test_the_other_bar_makes_no_healer_of_a_damage_dealer_by_being_left_out(self):
        """The skills say damage dealer by one named damage skill. On the
        bar not in use it still says so: the ring takes signs of a tank or
        a healer away, and gives none."""
        damage_dealer = ((self.FRONT, '600'), (self.BACK, '400'))
        self.assertEqual([self._by_the_skills(*damage_dealer, ring=ring) for ring in (True, False)], ['D', 'D'])

    def test_two_anonymous_wearers_each_have_their_own_bar(self):
        """The log gives them no character id, only units."""
        start = [line.replace('"Narrow","@narrow",1002', '"","",0') for line in START]
        start += [line.replace('UNIT_ADDED,2,PLAYER,F,2,', 'UNIT_ADDED,3,PLAYER,F,3,') for line in start
                  if ',UNIT_ADDED,2,' in line]

        def fight(begin, second, third):
            lines = self._ring_fight(begin, second, (ICE,), 'back')
            info = next(line for line in lines if ',PLAYER_INFO,2,' in line)
            return lines[:-1] + [info.replace(',PLAYER_INFO,2,', ',PLAYER_INFO,3,'),
                                 _cast(begin + 2900, 3, **NARROW).replace(
                                     ',4021667,12345,', f',{begin + 1},{third},'),
                                 _hit(begin + 3000, 3, 60000, **NARROW), lines[-1]]
        told, silent = fight(10000, self.FRONT, self.BACK), fight(60000, self.BOTH, self.BOTH)
        self.assertEqual([{p['unit_id']: p['role'] for p in entry.players if p['unit_id'] != '1'}
                          for entry in _fights(start + self.INFO + told + silent)], [{'2': 'D', '3': 'T'}] * 2)

    def test_a_taunt_logged_this_session_makes_a_tank_whatever_the_bar_holds(self):
        fights = [self._ring_fight(10000, self.FRONT), self._ring_fight(60000, self.FRONT, taunts=True),
                  self._ring_fight(110000, self.FRONT)]
        self.assertEqual([role for role, _rules in self._ring_rows(*fights)], ['D', 'T', 'T'])

    def test_what_is_on_no_bar_still_counts(self):
        """Five heavy pieces, and healing for more than the damage dealt."""
        if len(HEAVY) < 5:
            self.skipTest('the bundled weight table is missing')
        self.assertEqual(self._ring_rows(self._ring_fight(10000, self.FRONT, heavy=5)),
                         [('T', ['tank-in-doubt'])])
        healer = self._ring_fight(10000, self.FRONT, pools=self.MAGICKA, damage=10)
        healer.insert(-1, f'30000,COMBAT_EVENT,HEAL,GENERIC,1,50000,0,4021668,12345,'
                          f'{_unit(2, **self.MAGICKA)},{_unit(1)}')
        self.assertEqual(self._ring_rows(healer)[0][0], 'H')

    def test_the_tank_rules_follow_the_role(self):
        """A small share of the damage, health the largest pool, a shield:
        a tank who cannot hold the boss when the shield is in use, a
        damage dealer when it is not; a taunt on the other bar is none."""
        for used, other, cast in (('front', 'back', self.FRONT), ('back', 'front', self.BACK)):
            with self.subTest(used=used):
                shield = (DAGGER, SHIELD)
                self.assertEqual(self._ring_rows(self._ring_fight(10000, cast, shield, used, damage=600)),
                                 [('T', ['tank-no-taunt'])])
                self.assertEqual(self._ring_rows(self._ring_fight(10000, cast, shield, other, damage=600)),
                                 [('D', [])])
                lines = self._ring_fight(10000, cast, shield, used, damage=600)
                there = {'front': f'[{self.FRONT},{self.BOTH}]', 'back': f'[{self.BACK},{self.BOTH}]'}[other]
                lines = [line.replace(there, f'{there[:-1]},{TAUNT}]') for line in lines]
                self.assertEqual(self._ring_rows(lines), [('T', ['tank-no-taunt'])])

    def _by_the_skills(self, front, back, ring=True):
        """Their role with no pools read, where the skills decide."""
        fight = self._ring_fight(10000, '', ring=ring)
        bars = f'[{self.FRONT},{self.BOTH}],[{self.BACK},{self.BOTH}]'
        fight = [line.replace(bars, f'[{",".join(front)}],[{",".join(back)}]') if ',PLAYER_INFO,2,' in line else line
                 for line in fight if f',{_unit(2, **NARROW)},' not in line]
        [(role, _rules)] = self._ring_rows(fight)
        return role

    def test_a_bar_with_no_class_skill_leaves_no_unknown_role(self):
        """The skills name no role without a class skill: the one on the
        other bar says the player's skills are known, and that nothing in
        use heals or taunts. An empty bar in use holds nothing either."""
        there = ('400', TAUNT)
        for in_use in ((self.FRONT,), ()):
            with self.subTest(in_use=in_use):
                self.assertEqual(self._by_the_skills(in_use, there), 'D')
                self.assertEqual(self._by_the_skills(in_use, there, ring=False), 'T')
        self.assertEqual(self._by_the_skills(there, (self.BACK,)), 'T')
        # No class skill on either bar: whatever it is without the ring
        neither = ((self.FRONT,), (self.BACK,))
        self.assertEqual(self._by_the_skills(*neither), self._by_the_skills(*neither, ring=False))


class TestABuildTheLogDoesNotHold(unittest.TestCase):
    """Nothing can be said to be missing from a build that is not there:
    the health pool decides alone, as it did. (A player the log never gave
    bars for has no row to read. One rebuilt from the session's record,
    which keeps no bar slots, can have a row with none: issue #311, case
    2. build_issues.tank_sign is tested for a build with no bars with the
    rule.)"""

    def test_no_gear(self):
        self.assertEqual(_row(_fight(10000, '[]')), ('T', []))

    def test_a_main_hand_weapon_the_table_does_not_know(self):
        """It could be an ice staff."""
        unread = _gear((('MAIN_HAND', DAGGER), ('OFF_HAND', DAGGER), ('BACKUP_MAIN', '999999991')))
        self.assertEqual(_row(_fight(10000, unread))[0], 'T')


class TestTheOtherPools(unittest.TestCase):
    """The sign is asked of the health pool only."""

    def test_stamina_and_magicka_read_as_they_did(self):
        stamina = {'health': 22000, 'magicka': 14000, 'stamina': 32000}
        magicka = {'health': 22000, 'magicka': 32000, 'stamina': 14000}
        shield = _gear((('MAIN_HAND', DAGGER), ('OFF_HAND', SHIELD)))
        self.assertEqual(_row(_fight(10000, shield, bars=f'[{TAUNT}],[12345]', pools=stamina))[0], 'D')
        self.assertEqual(_row(_fight(10000, shield, pools=magicka))[0], 'D')
        staff = _gear((('MAIN_HAND', RESTO), ('BACKUP_MAIN', LIGHTNING)))
        self.assertEqual(_row(_fight(10000, staff, pools=magicka))[0], 'H')
        self.assertEqual(_row(_fight(10000, staff, pools=stamina))[0], 'D')


if __name__ == '__main__':
    unittest.main()
