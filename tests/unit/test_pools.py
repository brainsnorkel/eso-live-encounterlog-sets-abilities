#!/usr/bin/env python3
"""A player's pools: without the ultimates that swell them, and in a fight
whose casts show none (pools.py).

The lines have the shape of the real ones: a Pummeling Goliath is the
skill's own effect (118664, GAINED then UPDATED) and a 1.2 s transform
(118802) on the caster, a second effect (118672) from the transform's end,
and all of them FADED 22 s after the cast; a cast made in between carries
the higher max health in the caster's state. A Swarming Scion is one effect
(38932) for 20 s, with all three pools higher.
"""

import json
import unittest

from build_session import fights as _fights

import pools
from ability_icons import bundle_root
from esolog_tail import PlayerInfo, infer_player_role

EPOCH = 1759600000000
BOSS = '70,105634/105634,0/0,0/0,0/0,0/0,0,0.4081,0.5662,0.0256'

# A stamina damage dealer, and what a Goliath (30,000 x 1.32) makes of them
HEALTH, MAGICKA, STAMINA = 22000, 14000, 32000
SWOLLEN = HEALTH + 39600
PUMMELING, PUMMELING_AFTER, TRANSFORM = '118664', '118672', '118802'
SWARMING_SCION = '38932'


def _unit(unit_id, health=HEALTH, magicka=MAGICKA, stamina=STAMINA):
    return (f'{unit_id},{health}/{health},{magicka}/{magicka},{stamina}/{stamina},'
            f'500/500,1000/1000,0,0.2696,0.5942,5.5492')


def _cast(ts, unit_id, **values):
    """A BEGIN_CAST, which is where the engine reads a player's pools."""
    return f'{ts},BEGIN_CAST,0,F,4021667,12345,{_unit(unit_id, **values)},{BOSS}'


def _hit(ts, unit_id, damage=60000, **values):
    return (f'{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,{damage},0,4021667,12345,'
            f'{_unit(unit_id, **values)},{BOSS}')


def _effect(ts, unit_id, change, ability_id):
    """An effect on the player themselves: the log writes '*' for the target."""
    return f'{ts},EFFECT_CHANGED,{change},1,4021668,{ability_id},{_unit(unit_id)},*'


def _goliath(start, unit_id, faded=True):
    """A Pummeling Goliath cast at *start*, as the log writes it."""
    lines = [_effect(start, unit_id, 'GAINED', PUMMELING),
             _effect(start, unit_id, 'GAINED', TRANSFORM),
             _effect(start + 10, unit_id, 'UPDATED', PUMMELING),
             _effect(start + 1233, unit_id, 'FADED', TRANSFORM),
             _effect(start + 1233, unit_id, 'GAINED', PUMMELING_AFTER)]
    if faded:
        lines += [_effect(start + 22000, unit_id, 'FADED', PUMMELING),
                  _effect(start + 22000, unit_id, 'FADED', PUMMELING_AFTER)]
    return lines


def _gear(items):
    return '[' + ','.join('[' + ','.join(item) + ']' for item in items) + ']'


def _item(slot, item_id, trait, enchant, set_id='0'):
    return [slot, item_id, 'T', '16', trait, 'LEGENDARY', set_id, enchant, 'T', '16', 'LEGENDARY']


def _heavy_ids(count=5):
    """Item ids the bundled weight table lists as heavy; () without it."""
    try:
        table = json.loads(bundle_root().joinpath('data', 'items', 'armor_weights.json')
                           .read_text(encoding='utf-8'))
    except OSError:
        return ()
    return tuple(str(i) for i in (table.get('heavy') or [])[:count])


# Five heavy pieces, two daggers and a lightning staff: nothing that holds
# a boss, and a tank's armor (build_issues.tank_sign). So the role follows
# the pools here: a player of the group whose largest pool is health reads
# as a tank and is asked "Is this a tank?", one whose largest is stamina is
# a damage dealer
HEAVY = _heavy_ids()
GEAR = _gear([
    _item(slot, item_id, 'ARMOR_DIVINES', 'MAGICKA', '270')
    for slot, item_id in zip(('HEAD', 'SHOULDERS', 'CHEST', 'LEGS', 'FEET'), HEAVY)
] + [
    _item('MAIN_HAND', '200834', 'WEAPON_PRECISE', 'POISONED_WEAPON', '726'),
    _item('OFF_HAND', '200834', 'WEAPON_PRECISE', 'FIERY_WEAPON', '726'),
    _item('BACKUP_MAIN', '133257', 'WEAPON_INFUSED', 'BERSERKER', '361'),
])
FED = '[61257],[1]'
START = [
    f'1000,BEGIN_LOG,{EPOCH},15,"NA Megaserver","en","eso.live.12.1"',
    '1000,ZONE_CHANGED,1055,"Scalecaller Peak",VETERAN',
    '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Stabby","@blade",1001,50,3224,0,PLAYER_ALLY,T',
    '2000,UNIT_ADDED,2,PLAYER,F,2,0,F,5,7,"Bones","@necro",1002,50,1962,0,PLAYER_ALLY,T',
    '2500,UNIT_ADDED,70,MONSTER,F,0,105634,T,0,0,"Test Boss","",0,50,160,0,HOSTILE,F',
    '2600,ABILITY_INFO,12345,"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
    ('2600,ABILITY_INFO,61257,"Increase Max Health & Magicka",'
     '"/esoui/art/icons/crafting_cooking_grilled_vegetables.dds",T,T'),
]


def _fight(begin, end, body, bars='[12345],[12345]'):
    """A fight of the two players: the first casts and hits, the second
    hits, and *body* holds the second's casts and effects; *bars* are the
    second's."""
    return ([f'{begin},BEGIN_COMBAT',
             f'{begin + 1},PLAYER_INFO,1,{FED},{GEAR},[12345],[12345]',
             f'{begin + 1},PLAYER_INFO,2,{FED},{GEAR},{bars}',
             _cast(begin + 500, 1), _hit(begin + 600, 1), _hit(begin + 700, 2)]
            + body + [f'{end},END_COMBAT'])


def _run(lines):
    """The fights of *lines*, put in the order of their times first (lines
    of one millisecond stay as listed), so a test can list an ultimate's
    effects together and its casts after."""
    return _fights(START + sorted(lines, key=lambda line: int(line.split(',', 1)[0])))


def _necro(lines, fight=0):
    """The second player's row in a fight: (role, health, magicka, stamina,
    whether they are asked "Is this a tank?")."""
    entry = _run(lines)[fight]
    row = next(p for p in entry.players if p['name'] == '@necro')
    asked = 'tank-in-doubt' in [f['rule'] for f in row['build_issues']]
    return row['role'], row['h'], row['m'], row['s'], asked


def _no_effects(lines):
    """The same lines with the ultimates' effects taken out: what the app
    read before it knew the forms."""
    return [line for line in lines if ',EFFECT_CHANGED,' not in line]


class TestTheForms(unittest.TestCase):

    def test_the_ids_a_reading_is_left_out_under(self):
        """The Goliaths' and the Scions' own skill ids, the transform, and
        the effects that follow it."""
        for ability_id in ('115001', '115257', '118664', '118672', '122691', '118279',
                           '118288', '118290', '118802', '32624', '38931', '38932'):
            self.assertIn(ability_id, pools.FORM_EFFECTS, ability_id)
        self.assertEqual(len(pools.FORM_EFFECTS), 12)

    def test_up_from_gained_to_faded(self):
        forms = {}
        self.assertFalse(pools.in_form(forms, 5000))
        pools.note_effect(forms, 'GAINED', PUMMELING, 10000)
        self.assertTrue(pools.in_form(forms, 10000))
        self.assertTrue(pools.in_form(forms, 31000))
        pools.note_effect(forms, 'FADED', PUMMELING, 32000)
        self.assertFalse(pools.in_form(forms, 32001))
        self.assertEqual(forms, {})

    def test_the_fades_own_millisecond_is_in_the_form(self):
        """The FADED line still carries the form's health, so a cast of its
        millisecond does too; a millisecond on, the form is over."""
        forms = {}
        pools.note_effect(forms, 'GAINED', PUMMELING, 10000)
        pools.note_effect(forms, 'FADED', PUMMELING, 32000)
        self.assertEqual(forms, {pools.FADED_AT: 32000})
        self.assertTrue(pools.in_form(forms, 32000))
        self.assertTrue(pools.in_form(forms, 32000))
        self.assertFalse(pools.in_form(forms, 32001))
        self.assertFalse(pools.in_form(forms, 32000))

    def test_a_fade_long_past_is_no_form(self):
        """The fade's time is not an effect: the cap is not its length."""
        forms = {}
        pools.note_effect(forms, 'FADED', PUMMELING, 32000)
        self.assertFalse(pools.in_form(forms, 32000 + pools.FORM_CAP_MS))
        pools.note_effect(forms, 'FADED', PUMMELING, 32000)
        self.assertFalse(pools.in_form(forms, 31999))

    def test_up_until_the_last_of_them_fades(self):
        """The transform ends 1.2 s in; the form goes on."""
        forms = {}
        pools.note_effect(forms, 'GAINED', PUMMELING, 10000)
        pools.note_effect(forms, 'GAINED', TRANSFORM, 10000)
        pools.note_effect(forms, 'FADED', TRANSFORM, 11233)
        self.assertTrue(pools.in_form(forms, 11233))
        pools.note_effect(forms, 'FADED', PUMMELING, 32000)
        self.assertFalse(pools.in_form(forms, 32001))

    def test_a_fade_of_one_not_up(self):
        """A form already up when the log began: its FADED alone. Nothing
        was up to end, and its millisecond is in the form as any fade's."""
        forms = {}
        pools.note_effect(forms, 'FADED', PUMMELING, 9000)
        self.assertEqual(forms, {pools.FADED_AT: 9000})
        self.assertTrue(pools.in_form(forms, 9000))
        self.assertFalse(pools.in_form(forms, 9001))
        self.assertEqual(forms, {})

    def test_an_update_keeps_it_up_and_counts_the_cap_from_there(self):
        forms = {}
        pools.note_effect(forms, 'UPDATED', PUMMELING, 10000)
        self.assertTrue(pools.in_form(forms, 10000))
        pools.note_effect(forms, 'GAINED', PUMMELING, 5000)
        pools.note_effect(forms, 'UPDATED', PUMMELING, 30000)
        self.assertTrue(pools.in_form(forms, 30000 + pools.FORM_CAP_MS))

    def test_one_that_never_fades_ends_at_the_cap(self):
        """40 s after its last line, to the millisecond, and it stays gone."""
        self.assertEqual(pools.FORM_CAP_MS, 40000)
        forms = {}
        pools.note_effect(forms, 'GAINED', PUMMELING, 10000)
        self.assertTrue(pools.in_form(forms, 50000))
        self.assertFalse(pools.in_form(forms, 50001))
        self.assertEqual(forms, {})
        self.assertFalse(pools.in_form(forms, 20000))

    def test_only_the_stale_one_is_forgotten(self):
        forms = {}
        pools.note_effect(forms, 'GAINED', PUMMELING, 10000)
        pools.note_effect(forms, 'GAINED', SWARMING_SCION, 45000)
        self.assertTrue(pools.in_form(forms, 60000))
        self.assertEqual(forms, {SWARMING_SCION: 45000})

    def test_a_clock_that_began_again_ends_it(self):
        """A new BEGIN_LOG counts from 0: a form of the session before."""
        forms = {}
        pools.note_effect(forms, 'GAINED', PUMMELING, 500000)
        self.assertTrue(pools.in_form(forms, 500000))
        self.assertFalse(pools.in_form(forms, 499999))
        self.assertEqual(forms, {})


class TestSettle(unittest.TestCase):

    LAST = (22000, 14000, 32000)

    def test_the_fights_own_readings_are_the_pools(self):
        read = (23000, 14500, 33000)
        self.assertEqual(pools.settle(read, self.LAST), read)

    def test_one_pool_read_is_a_reading(self):
        """A state with 0/0 magicka and stamina is still the fight's own."""
        self.assertEqual(pools.settle((23000, 0, 0), self.LAST), (23000, 0, 0))
        self.assertEqual(pools.settle((0, 0, 33000), self.LAST), (0, 0, 33000))

    def test_with_none_the_last_fights_stand_in(self):
        self.assertEqual(pools.settle(pools.NO_POOLS, self.LAST), self.LAST)
        self.assertEqual(pools.settle(pools.NO_POOLS, pools.NO_POOLS), (0, 0, 0))


class TestThePlayer(unittest.TestCase):

    def _player(self):
        player = PlayerInfo('2', 'Bones', '@necro')
        player.update_resources(health=HEALTH, magicka=MAGICKA, stamina=STAMINA)
        return player

    def test_the_pools_are_the_readings(self):
        self.assertEqual(self._player().pools(), (HEALTH, MAGICKA, STAMINA))

    def test_a_new_fight_has_the_last_ones_until_it_reads_its_own(self):
        """Issue #287. The fight's own count alone, however much lower."""
        player = self._player()
        player.reset_resources()
        self.assertEqual((player.max_health, player.max_magicka, player.max_stamina), (0, 0, 0))
        player.was_there = True
        self.assertEqual(player.pools(), (HEALTH, MAGICKA, STAMINA))
        player.update_resources(health=20000, magicka=13000, stamina=30000)
        self.assertEqual(player.pools(), (20000, 13000, 30000))

    def test_the_last_pools_outlive_a_fight_that_stood_on_them(self):
        """Two fights running with no reading: the second takes what the
        first took."""
        player = self._player()
        player.reset_resources()
        player.reset_resources()
        player.reset_resources()
        player.was_there = True
        self.assertEqual(player.pools(), (HEALTH, MAGICKA, STAMINA))

    def test_a_fight_that_does_not_describe_them_has_only_its_own(self):
        """The game describes every member as combat starts, so one it does
        not describe was not there as it did: each fight asks anew, and
        what they cast, having come later, is read as any other's."""
        player = self._player()
        player.was_there = True
        player.reset_resources()
        self.assertFalse(player.was_there)
        self.assertEqual(player.pools(), (0, 0, 0))
        player.update_resources(health=20000, magicka=13000, stamina=30000)
        self.assertEqual(player.pools(), (20000, 13000, 30000))

    def test_the_form_outlives_the_fight(self):
        player = self._player()
        pools.note_effect(player.forms, 'GAINED', PUMMELING, 10000)
        player.reset_resources()
        self.assertTrue(pools.in_form(player.forms, 12000))

    def test_the_role_is_read_from_the_settled_pools(self):
        player = PlayerInfo('2', 'Bones', '@necro')
        self.assertEqual(infer_player_role(player, skill_line_role='tank'), 'T')
        player = self._player()
        player.reset_resources()
        player.was_there = True
        self.assertEqual(infer_player_role(player, skill_line_role='tank'), 'D')


class TestEngine(unittest.TestCase):

    def setUp(self):
        if len(HEAVY) < 5:
            self.skipTest('the bundled weight table is missing')

    def test_a_damage_dealers_goliath_is_no_tank(self):
        """One cast in the form carried 61,600 health over 32,000 stamina:
        the row reads as the casts outside it do."""
        lines = _fight(10000, 60000, [_cast(11000, 2)] + _goliath(15000, 2)
                       + [_cast(20000, 2, health=SWOLLEN), _cast(40000, 2)])
        self.assertEqual(_necro(lines), ('D', HEALTH, MAGICKA, STAMINA, False))
        self.assertEqual(_necro(_no_effects(lines)), ('T', SWOLLEN, MAGICKA, STAMINA, True))

    def test_a_cast_as_the_form_begins_and_ends(self):
        """On the GAINED's own millisecond it is left out, and on the last
        FADED's, whose line still carries the form's health; a millisecond
        after that it is read again."""
        lines = _fight(10000, 60000, _goliath(15000, 2)[:1] + [_cast(15000, 2, health=SWOLLEN)]
                       + _goliath(15000, 2)[1:] + [_cast(37000, 2, health=SWOLLEN),
                                                   _cast(37001, 2, health=HEALTH + 500)])
        self.assertEqual(_necro(lines), ('D', HEALTH + 500, MAGICKA, STAMINA, False))

    def test_the_last_of_the_effects_alone_is_the_form(self):
        """A cast after the skill's own effect has faded, while the one
        that followed the transform has a moment to go."""
        effects = _goliath(15000, 2)
        lines = _fight(10000, 60000, [_cast(11000, 2)] + effects[:6]
                       + [_cast(37000, 2, health=SWOLLEN)] + effects[6:])
        self.assertEqual(_necro(lines), ('D', HEALTH, MAGICKA, STAMINA, False))

    def test_a_tank_in_a_goliath_is_still_a_tank(self):
        """45,000 health without it: the row shows that, not 82,800."""
        tank = {'health': 45000, 'magicka': 20000, 'stamina': 26000}
        lines = _fight(10000, 60000, [_cast(11000, 2, **tank)] + _goliath(15000, 2)
                       + [_cast(20000, 2, **dict(tank, health=82800))])
        self.assertEqual(_necro(lines), ('T', 45000, 20000, 26000, True))

    def test_the_other_pools_of_a_cast_in_the_form_are_left_out_with_it(self):
        lines = _fight(10000, 60000, [_cast(11000, 2)] + _goliath(15000, 2)
                       + [_cast(20000, 2, health=SWOLLEN, magicka=MAGICKA + 900,
                                stamina=STAMINA + 900)])
        self.assertEqual(_necro(lines), ('D', HEALTH, MAGICKA, STAMINA, False))

    def test_a_scion_is_left_out_too(self):
        """Blood Scion's morph raises all three pools; health narrowly
        leads under it for a player whose pools are close."""
        close = {'health': 30000, 'magicka': 15000, 'stamina': 31000}
        under = {'health': 43200, 'magicka': 26000, 'stamina': 42000}
        lines = _fight(10000, 60000, [
            _cast(11000, 2, **close), _effect(15000, 2, 'GAINED', SWARMING_SCION),
            _cast(20000, 2, **under), _effect(35100, 2, 'FADED', SWARMING_SCION)])
        self.assertEqual(_necro(lines), ('D', 30000, 15000, 31000, False))
        self.assertEqual(_necro(_no_effects(lines)), ('T', 43200, 26000, 42000, True))

    def test_a_form_from_before_the_pull(self):
        """Cast as the last fight ended: the next fight's first casts are in
        it, and a new fight does not forget that."""
        lines = (_fight(10000, 30000, [_cast(11000, 2)]) + _goliath(31000, 2)
                 + _fight(40000, 70000, [_cast(41000, 2, health=SWOLLEN), _cast(54000, 2)]))
        self.assertEqual(_necro(lines, fight=1), ('D', HEALTH, MAGICKA, STAMINA, False))
        self.assertEqual(_necro(_no_effects(lines), fight=1),
                         ('T', SWOLLEN, MAGICKA, STAMINA, True))

    def test_a_fight_spent_in_the_form_takes_the_last_fights_pools(self):
        """A short pull, the ultimate up from its start: no cast outside
        the form, so the pools are those of the fight before."""
        lines = (_fight(10000, 30000, [_cast(11000, 2)]) + _goliath(39000, 2)
                 + _fight(40000, 55000, [_cast(41000, 2, health=SWOLLEN, stamina=STAMINA + 700)]))
        self.assertEqual(_necro(lines, fight=1), ('D', HEALTH, MAGICKA, STAMINA, False))
        self.assertEqual(_necro(_no_effects(lines), fight=1),
                         ('T', SWOLLEN, MAGICKA, STAMINA + 700, True))

    def test_a_fight_spent_in_the_form_asks_what_the_last_one_did(self):
        """Health the largest pool in the fight before: the row that stands
        on those pools is a tank's, and is asked the same question."""
        led = {'health': 40000, 'magicka': 20000, 'stamina': 26000}
        lines = (_fight(10000, 30000, [_cast(11000, 2, **led)]) + _goliath(39000, 2)
                 + _fight(40000, 55000, [_cast(41000, 2, **dict(led, health=77800))]))
        self.assertEqual(_necro(lines, fight=0), ('T', 40000, 20000, 26000, True))
        self.assertEqual(_necro(lines, fight=1), ('T', 40000, 20000, 26000, True))

    def test_with_no_fight_before_there_are_no_pools(self):
        """The zone's first fight, spent in the form: no pools, and the
        row of a player who cast nothing, whose role the slotted abilities
        give. Nobody is asked whether they are a tank."""
        lines = _goliath(9000, 2) + _fight(10000, 25000, [_cast(11000, 2, health=SWOLLEN)])
        role, *rest = _necro(lines)
        self.assertEqual(rest, [0, 0, 0, False])
        self.assertEqual(_necro(lines), _necro(_fight(10000, 25000, [])))
        self.assertNotEqual(role, 'T')
        self.assertEqual(_necro(_no_effects(lines)), ('T', SWOLLEN, MAGICKA, STAMINA, True))

    def test_no_pools_is_no_health_pool(self):
        """Bars that read as a tank's (a class skill and Heroic Slash, which
        is no taunt): the row with no pools is a tank by them, and still
        not asked, since the question is about the health pool. With health
        read and leading, the same bars are asked."""
        icons = '"/esoui/art/icons/ability'
        names = [f'2600,ABILITY_INFO,118664,"Pummeling Goliath",{icons}_necromancer_006_a.dds",F,F',
                 f'2600,ABILITY_INFO,38264,"Heroic Slash",{icons}_1handed_001_b.dds",F,F']
        bars = '[118664,38264],[12345]'
        unread = names + _goliath(9000, 2) + _fight(
            10000, 25000, [_cast(11000, 2, health=SWOLLEN)], bars)
        self.assertEqual(_necro(unread), ('T', 0, 0, 0, False))
        read = names + _fight(10000, 25000, [_cast(11000, 2, health=40000)], bars)
        self.assertEqual(_necro(read), ('T', 40000, MAGICKA, STAMINA, True))

    def test_a_tank_who_casts_nothing_is_still_a_tank(self):
        """Issue #287: a short fight blocked through. The role came from the
        slotted skills, which say nothing here, and the row had no pools."""
        tank = {'health': 45000, 'magicka': 20000, 'stamina': 26000}
        lines = (_fight(10000, 30000, [_cast(11000, 2, **tank)]) + _fight(40000, 55000, [])
                 + _fight(70000, 90000, []))
        for fight in range(3):
            self.assertEqual(_necro(lines, fight), ('T', 45000, 20000, 26000, True), fight)
        role, *rest = _necro(_fight(40000, 55000, []))
        self.assertNotEqual(role, 'T')
        self.assertEqual(rest, [0, 0, 0, False])

    def test_a_tank_who_left_is_not_given_their_pools(self):
        """A player can leave with no line that says so, and stays on the
        list. The game describes every member as combat starts, so one it
        does not describe is gone: with their last pools they would read as
        a tank beside the one who took their place."""
        tank = {'health': 45000, 'magicka': 20000, 'stamina': 26000}
        there = _fight(10000, 30000, [_cast(11000, 2, **tank)])
        gone = [line for line in _fight(40000, 55000, [])
                if not line.startswith(('40001,PLAYER_INFO,2,', '40700,'))]
        self.assertEqual(len(gone), len(_fight(40000, 55000, [])) - 2)
        role, *rest = _necro(there + gone, fight=1)
        self.assertNotEqual(role, 'T')
        self.assertEqual(rest, [0, 0, 0, False])
        # described again, they are back with the pools they had
        self.assertEqual(_necro(there + gone + _fight(70000, 90000, []), fight=2),
                         ('T', 45000, 20000, 26000, True))

    def test_a_player_back_after_combat_started_has_their_pools(self):
        """No line describes them before the next pull, but the fight shows
        them in it: by a hit alone, by a cast made in the form, which is no
        reading (the review of pull request 419), and on a new unit id. The
        cast has an id of its own, as in the log: one seen twice is one."""
        tank = {'health': 45000, 'magicka': 20000, 'stamina': 26000}
        there = _fight(10000, 30000, [_cast(11000, 2, **tank)])
        late = [line for line in _fight(40000, 55000, [])
                if not line.startswith(('40001,PLAYER_INFO,2,', '40700,'))]
        for body in ([_hit(48000, 2)],
                     _goliath(47000, 2)
                     + [_cast(48000, 2, health=SWOLLEN).replace('4021667', '4021700')],
                     ['47000,UNIT_ADDED,9,PLAYER,F,2,0,F,5,7,"Bones","@necro",1002,50,1962,0,PLAYER_ALLY,T',
                      _hit(48000, 9)]):
            self.assertEqual(_necro(there + late + body, fight=1)[:4], ('T', 45000, 20000, 26000), body)

    def test_a_cast_shows_a_change_of_build_at_once(self):
        """The last fight's pools stand in only while the fight has none of
        its own: they are not a floor under them."""
        tank = {'health': 45000, 'magicka': 20000, 'stamina': 26000}
        lines = _fight(10000, 30000, [_cast(11000, 2, **tank)]) + _fight(40000, 55000, [_cast(41000, 2)])
        self.assertEqual(_necro(lines, fight=1), ('D', HEALTH, MAGICKA, STAMINA, False))

    def test_a_fight_with_no_cast_never_takes_a_forms_pools(self):
        """After a fight spent in the form: the pools it stood on, not the
        ones its casts carried."""
        lines = (_fight(10000, 30000, [_cast(11000, 2)]) + _goliath(39000, 2)
                 + _fight(40000, 55000, [_cast(41000, 2, health=SWOLLEN)])
                 + _fight(70000, 90000, []))
        self.assertEqual(_necro(lines, fight=1), ('D', HEALTH, MAGICKA, STAMINA, False))
        self.assertEqual(_necro(lines, fight=2), ('D', HEALTH, MAGICKA, STAMINA, False))

    def test_another_zone_starts_with_none(self):
        """The zone's first fight with no cast: nothing in this visit says."""
        tank = {'health': 45000, 'magicka': 20000, 'stamina': 26000}
        lines = (_fight(10000, 30000, [_cast(11000, 2, **tank)])
                 + ['35000,ZONE_CHANGED,1301,"Coral Aerie",VETERAN']
                 + [line.replace('2000,', '36000,', 1).replace('2500,', '36500,', 1)
                    for line in START if ',UNIT_ADDED,' in line]
                 + _fight(40000, 55000, []))
        self.assertEqual(_necro(lines, fight=1), _necro(_fight(40000, 55000, [])))
        self.assertEqual(_necro(lines, fight=1)[1:], (0, 0, 0, False))

    def test_the_form_is_the_casters_alone(self):
        """The other player's casts are read while the necromancer is in
        the form."""
        lines = _fight(10000, 60000, [_cast(11000, 2)] + _goliath(15000, 2)
                       + [_cast(20000, 1, health=50000), _cast(21000, 2, health=SWOLLEN)])
        entry = _run(lines)[0]
        blade = next(p for p in entry.players if p['name'] == '@blade')
        self.assertEqual((blade['role'], blade['h']), ('T', 50000))
        self.assertEqual(_necro(lines), ('D', HEALTH, MAGICKA, STAMINA, False))

    def test_the_form_is_on_whoever_the_effect_is_on(self):
        """An effect of the same id the player puts on the boss is no form
        of theirs."""
        on_boss = (f'15000,EFFECT_CHANGED,GAINED,1,4021668,{PUMMELING},{_unit(2)},{BOSS}')
        lines = _fight(10000, 60000, [_cast(11000, 2), on_boss,
                                      _cast(20000, 2, health=HEALTH + 800)])
        self.assertEqual(_necro(lines), ('D', HEALTH + 800, MAGICKA, STAMINA, False))

    def test_a_form_with_no_end_written_stops_at_the_cap(self):
        """The game lets go of a member mid-form and writes no FADED: 40 s
        on, their casts are read again."""
        lines = _fight(10000, 90000, [_cast(11000, 2)] + _goliath(15000, 2, faded=False)
                       + [_cast(40000, 2, health=SWOLLEN), _cast(57000, 2, health=HEALTH + 300)])
        self.assertEqual(_necro(lines), ('D', HEALTH + 300, MAGICKA, STAMINA, False))


if __name__ == '__main__':
    unittest.main()
