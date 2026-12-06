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
