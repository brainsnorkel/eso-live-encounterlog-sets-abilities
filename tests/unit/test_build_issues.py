#!/usr/bin/env python3
"""Possible build issues (issue #16): the per-fight rules on a logged build,
the per-session rules on proc sets, and what the engine puts on a fight
entry (no Qt needed).

The gear lines follow the log's PLAYER_INFO item fields (see
docs/reference/gear-slots.md); the item ids used are ones the bundled
tables know (200834 a dagger, 133257 a lightning staff, 187194 an ice
staff, 71130 the Maelstrom's Greatsword, 139 Webspinner's Brace, a shield)
or, for the rule tests, ids in small tables passed in.
"""

import unittest

from build_session import fights as _fights

import build_issues
from build_issues import (
    ARENA_WEAPONS,
    ELEMENTAL_DRAIN_IDS,
    GROUP_SETS,
    LONG_FIGHT_S,
    OAKENSOUL_SET_ID,
    PROC_EFFECT_IDS,
    PROC_SETS,
    BuildIssueTracker,
    arena_weapons_on_bars,
    bar_weapon_line,
    fired_proc_sets,
    food_findings,
    heavy_pieces,
    skill_base_of_slot,
    skill_line_of_slot,
    structural_findings,
    worn_proc_sets,
)

# Item ids for the rule tests, with the tables that name them
WEIGHTS = {'h': 'heavy', 'm': 'medium', 'l': 'light'}
TYPES = {'dagger': 'dagger', 'sword': 'sword', 'axe': 'axe', 'shield': 'shield',
         'inferno': 'inferno_staff', 'ice': 'ice_staff', 'resto': 'restoration_staff',
         'gs': 'greatsword', 'bow': 'bow'}
SKILLS = {
    '38788': {'line': 'Two Handed', 'name': 'Stampede', 'base': 'Critical Charge'},
    '38689': {'line': 'Bow', 'name': 'Endless Hail', 'base': 'Volley'},
    '39011': {'line': 'Destruction Staff', 'name': 'Elemental Blockade', 'base': 'Wall of Elements'},
    '39012': {'line': 'Destruction Staff', 'name': 'Blockade of Fire', 'base': 'Wall of Elements'},
    '38250': {'line': 'One Hand and Shield', 'name': 'Pierce Armor', 'base': 'Puncture'},
    '28365': {'line': 'One Hand and Shield', 'name': 'Power Bash', 'base': 'Power Bash'},
    '37232': {'line': 'Restoration Staff', 'name': 'Steadfast Ward', 'base': 'Steadfast Ward'},
    '39089': {'line': 'Destruction Staff', 'name': 'Elemental Susceptibility',
              'base': 'Weakness to Elements'},
    '39095': {'line': 'Destruction Staff', 'name': 'Elemental Drain', 'base': 'Weakness to Elements'},
    '38857': {'line': 'Dual Wield', 'name': 'Rapid Strikes', 'base': 'Flurry'},
}
ARMOR = ('HEAD', 'SHOULDERS', 'CHEST', 'HAND', 'WAIST', 'LEGS', 'FEET')


def _item(slot, item_id='m', trait='ARMOR_DIVINES', set_id='0', enchant='MAGICKA'):
    return [slot, item_id, 'T', '16', trait, 'LEGENDARY', set_id, enchant, 'T', '16', 'LEGENDARY']


def _weapon(slot, item_id='dagger', trait='WEAPON_PRECISE', enchant='FIERY_WEAPON', set_id='0'):
    return _item(slot, item_id, trait, set_id, enchant)


def _body(weights='mmmmmmm', set_id='0'):
    """Seven armor pieces of the given weights (h, m, l per slot) and three jewels."""
    gear = {slot: _item(slot, weight, set_id=set_id) for slot, weight in zip(ARMOR, weights)}
    for slot in ('NECK', 'RING1', 'RING2'):
        gear[slot] = _item(slot, 'j', 'JEWELRY_BLOODTHIRSTY', set_id, 'INCREASE_SPELL_DAMAGE')
    return gear


def _slot(ability_id, name='Skill', icon='ability_test'):
    return {'id': str(ability_id), 'name': name, 'icon': icon}


def _findings(gear, front=(), back=(), role='D', taunted=False, **kw):
    return structural_findings(gear, list(front), list(back), role, taunted,
                               weights=WEIGHTS, types=TYPES, skills=SKILLS, **kw)


def _rules(findings):
    return [f['rule'] for f in findings]


class TestFindingShape(unittest.TestCase):

    def test_a_clean_build_has_no_findings(self):
        gear = _body('lmmmmmm')
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'inferno')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'ice', enchant='BERSERKER')
        self.assertEqual(_findings(gear, [_slot('39011')], [_slot('39089')]), [])
        self.assertEqual(_findings({}, [], []), [])

    def test_every_finding_names_its_item_and_states_its_rule(self):
        gear = _body('hhhhhmm')
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'dagger', enchant='ABSORB_STAMINA')
        gear['OFF_HAND'] = _weapon('OFF_HAND', 'dagger', 'WEAPON_NIRNHONED', 'ABSORB_STAMINA')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'inferno')
        findings = _findings(gear, [], [_slot('38788', 'Stampede'), _slot('39095', 'Elemental Drain')])
        self.assertEqual(_rules(findings), ['nirnhoned-off-hand', 'duplicate-glyph', 'heavy-armor',
                                            'wrong-weapon', 'elemental-drain'])
        for finding in findings:
            self.assertEqual(set(finding), {'rule', 'title', 'detail', 'set', 'skill'})
            self.assertTrue(finding['title'] and finding['detail'])
            # The rule is stated, not just the observation
            self.assertGreater(len(finding['detail']), len(finding['title']))


class TestNirnhoned(unittest.TestCase):

    def test_off_hand_dagger_on_either_bar(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND')
        gear['OFF_HAND'] = _weapon('OFF_HAND', trait='WEAPON_NIRNHONED', enchant='POISONED_WEAPON')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'sword')
        gear['BACKUP_OFF'] = _weapon('BACKUP_OFF', 'axe', 'WEAPON_NIRNHONED', 'POISONED_WEAPON')
        findings = _findings(gear)
        self.assertEqual([f['title'] for f in findings],
                         ['Nirnhoned on the off-hand Dagger (front bar)',
                          'Nirnhoned on the off-hand Axe (back bar)'])
        self.assertIn('6% of an off-hand weapon', findings[0]['detail'])
        self.assertIn('sixteenth', findings[0]['detail'])

    def test_main_hand_nirnhoned_and_a_nirnhoned_shield_are_fine(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'sword', 'WEAPON_NIRNHONED')
        gear['OFF_HAND'] = _item('OFF_HAND', 'shield', 'ARMOR_NIRNHONED', '0', 'HEALTH')
        self.assertEqual(_findings(gear), [])

    def test_an_unknown_off_hand_weapon_still_counts(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'unknown-id')
        gear['OFF_HAND'] = _weapon('OFF_HAND', 'unknown-id', 'WEAPON_NIRNHONED', 'POISONED_WEAPON')
        self.assertEqual([f['title'] for f in _findings(gear)],
                         ['Nirnhoned on the off-hand weapon (front bar)'])


class TestDuplicateGlyph(unittest.TestCase):

    def test_the_same_glyph_on_both_weapons_of_a_bar(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', enchant='ABSORB_STAMINA')
        gear['OFF_HAND'] = _weapon('OFF_HAND', enchant='ABSORB_STAMINA')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', enchant='BERSERKER')
        gear['BACKUP_OFF'] = _weapon('BACKUP_OFF', enchant='BERSERKER')
        findings = _findings(gear)
        self.assertEqual([f['title'] for f in findings],
                         ['Two Absorb Stamina glyphs on the front bar',
                          'Two Weapon Damage glyphs on the back bar'])
        self.assertIn('share one cooldown', findings[0]['detail'])

    def test_the_same_glyph_on_different_bars_is_fine(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', enchant='BERSERKER')
        gear['OFF_HAND'] = _weapon('OFF_HAND', enchant='FIERY_WEAPON')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'inferno', enchant='BERSERKER')
        self.assertEqual(_findings(gear), [])

    def test_a_shields_glyph_and_an_empty_glyph_are_not_compared(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'sword', enchant='MAGICKA')
        gear['OFF_HAND'] = _item('OFF_HAND', 'shield', 'ARMOR_STURDY', '0', 'MAGICKA')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', enchant='INVALID')
        gear['BACKUP_OFF'] = _weapon('BACKUP_OFF', enchant='INVALID')
        self.assertEqual(_findings(gear), [])


class TestHeavyArmor(unittest.TestCase):

    def test_two_or_more_heavy_pieces_on_a_damage_dealer(self):
        for weights, count in (('hhhhhhh', 7), ('hhhhhlm', 5), ('hhmmmmm', 2)):
            findings = _findings(_body(weights))
            self.assertEqual([f['title'] for f in findings],
                             [f'{count} heavy armor pieces on a damage dealer'], weights)
        self.assertIn('Undaunted Mettle', _findings(_body('hhmmmmm'))[0]['detail'])

    def test_one_heavy_piece_is_the_undaunted_mettle_norm(self):
        self.assertEqual(_findings(_body('hlmmmmm')), [])
        self.assertEqual(_findings(_body('mmmmmmm')), [])

    def test_tanks_healers_and_taunters_are_not_judged(self):
        gear = _body('hhhhhlm')
        self.assertEqual(_findings(gear, role='T'), [])
        self.assertEqual(_findings(gear, role='H'), [])
        self.assertEqual(_findings(gear, role='D', taunted=True), [])

    def test_pieces_the_weight_table_lacks_are_not_counted(self):
        gear = _body('h??????')
        self.assertEqual(heavy_pieces(gear, WEIGHTS), 1)
        self.assertEqual(_findings(gear), [])


class TestWrongWeapon(unittest.TestCase):

    def test_stampede_on_a_staff_back_bar(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND')
        gear['OFF_HAND'] = _weapon('OFF_HAND', enchant='POISONED_WEAPON')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'inferno')
        findings = _findings(gear, [_slot('38250', 'Pierce Armor')],
                             [_slot('38788', 'Stampede'), _slot('39011', 'Elemental Blockade')])
        self.assertEqual([f['title'] for f in findings],
                         ['Pierce Armor cannot be cast from the front bar',
                          'Stampede cannot be cast from the back bar'])
        self.assertIn('One Hand and Shield skill and the front bar holds two Daggers',
                      findings[0]['detail'])
        self.assertIn('Two Handed skill and the back bar holds an Inferno Staff',
                      findings[1]['detail'])
        self.assertEqual(findings[1]['skill'], 'Stampede')

    def test_the_bars_own_line_and_non_weapon_skills_pass(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'sword')
        gear['OFF_HAND'] = _item('OFF_HAND', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'gs')
        self.assertEqual(_findings(gear, [_slot('38250', 'Pierce Armor'), _slot('1', 'Class Skill')],
                                   [_slot('38788', 'Stampede')]), [])

    def test_the_back_bar_under_oakensoul_is_skipped(self):
        gear = _body()
        gear['RING1'] = _item('RING1', 'j', 'JEWELRY_ARCANE', OAKENSOUL_SET_ID, 'MAGICKA')
        gear['MAIN_HAND'] = _weapon('MAIN_HAND')
        gear['OFF_HAND'] = _weapon('OFF_HAND', enchant='POISONED_WEAPON')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'bow')
        self.assertEqual(_findings(gear, [], [_slot('38788', 'Stampede')]), [])
        # The front bar is still judged
        self.assertEqual(_rules(_findings(gear, [_slot('38788', 'Stampede')], [])), ['wrong-weapon'])

    def test_an_unknown_weapon_or_a_lone_one_hander_is_not_judged(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'unknown-id')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'sword')  # no off hand logged
        self.assertEqual(_findings(gear, [_slot('38788', 'Stampede')], [_slot('38788', 'Stampede')]), [])

    def test_a_scribed_skill_is_judged_by_its_grimoire(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'inferno')
        smash = _slot('999999', 'Smash', 'ability_grimoire_2handed')
        explosion = _slot('999998', 'Elemental Explosion', 'ability_grimoire_staffdestro')
        banner = _slot('999997', 'Shocking Banner', 'ability_grimoire_support')
        self.assertEqual([f['title'] for f in _findings(gear, [smash, explosion, banner])],
                         ['Smash cannot be cast from the front bar'])

    def test_bar_lines(self):
        def line(main, off=None):
            gear = {'MAIN_HAND': _weapon('MAIN_HAND', main)}
            if off == 'shield':
                gear['OFF_HAND'] = _item('OFF_HAND', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')
            elif off:
                gear['OFF_HAND'] = _weapon('OFF_HAND', off)
            return bar_weapon_line(gear, 'MAIN_HAND', 'OFF_HAND', TYPES)
        self.assertEqual(line('gs'), ('Two Handed', 'a Greatsword'))
        self.assertEqual(line('bow'), ('Bow', 'a Bow'))
        self.assertEqual(line('ice'), ('Destruction Staff', 'an Ice Staff'))
        self.assertEqual(line('resto'), ('Restoration Staff', 'a Restoration Staff'))
        self.assertEqual(line('sword', 'shield'), ('One Hand and Shield', 'a Sword and a Shield'))
        self.assertEqual(line('dagger', 'dagger'), ('Dual Wield', 'two Daggers'))
        self.assertEqual(line('axe', 'dagger'), ('Dual Wield', 'an Axe and a Dagger'))
        self.assertEqual(line('sword'), ('', ''))
        self.assertEqual(line('unknown-id', 'dagger'), ('', ''))
        self.assertEqual(bar_weapon_line({}, 'MAIN_HAND', 'OFF_HAND', TYPES), ('', ''))

    def test_skill_lines_come_from_the_table_then_the_grimoire_icon(self):
        self.assertEqual(skill_line_of_slot(_slot('38689'), SKILLS), 'Bow')
        self.assertEqual(skill_line_of_slot(_slot('1', 'Class Skill'), SKILLS), '')
        self.assertEqual(skill_line_of_slot(_slot('1', 'Vault', 'ability_grimoire_bow'), SKILLS), 'Bow')
        self.assertEqual(skill_line_of_slot(_slot('1', 'Banner', 'ability_grimoire_support'), SKILLS), '')
        # The bundled table knows the weapon skills seen in real logs
        self.assertEqual(skill_line_of_slot(_slot('38788')), 'Two Handed')
        self.assertEqual(skill_line_of_slot(_slot('217228')), 'Destruction Staff')  # Elemental Explosion


class TestArenaWeaponSkill(unittest.TestCase):
    """An arena weapon on a bar without the skill its bonus works through.
    Set ids: 373/526 Crushing Wall (Maelstrom destruction staff, Wall of
    Elements), 371/524 Cruel Flurry (Maelstrom dual wield, Flurry), 558
    Void Bash (Infinite Archive one hand and shield, Power Bash)."""

    def _staff(self, front, back, set_id='526', bar='MAIN_HAND', **kw):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'inferno',
                                    set_id=set_id if bar == 'MAIN_HAND' else '0')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'ice', enchant='BERSERKER',
                                      set_id=set_id if bar == 'BACKUP_MAIN' else '0')
        return _findings(gear, front, back, **kw)

    def test_a_maelstrom_staff_without_its_wall(self):
        findings = self._staff([_slot('39089', 'Elemental Susceptibility')], [])
        self.assertEqual(_rules(findings), ['arena-weapon-skill'])
        finding = findings[0]
        self.assertEqual(finding['title'],
                         'Perfected Crushing Wall on the front bar without Wall of Elements')
        self.assertIn('Perfected Crushing Wall is the Maelstrom Arena destruction staff',
                      finding['detail'])
        self.assertIn('only through Wall of Elements or one of its morphs', finding['detail'])
        self.assertIn('has to be on the front bar with the weapon.', finding['detail'])
        self.assertEqual((finding['set'], finding['skill']),
                         ('Perfected Crushing Wall', 'Wall of Elements'))
        # The set data's name wins over the table's
        named = self._staff([_slot('39089')], [], set_name_of=lambda set_id: 'Named ' + set_id)
        self.assertEqual(named[0]['set'], 'Named 526')

    def test_any_morph_or_element_of_the_skill_on_the_weapons_bar_is_enough(self):
        for slot in (_slot('39011', 'Elemental Blockade'), _slot('39012', 'Blockade of Fire'),
                     _slot('41739', 'Blockade of Fire')):  # a rank id the test table lacks
            self.assertEqual(self._staff([slot, _slot('39089')], []), [], slot)

    def test_the_skill_on_the_other_bar_is_named(self):
        findings = self._staff([_slot('39089')], [_slot('39012', 'Blockade of Fire')])
        self.assertEqual(_rules(findings), ['arena-weapon-skill'])
        self.assertIn('; Blockade of Fire is on the back bar, where the set is not active.',
                      findings[0]['detail'])
        # On the back bar, with the skill on the front bar
        findings = self._staff([_slot('39012', 'Blockade of Fire')], [_slot('39089')],
                               bar='BACKUP_MAIN')
        self.assertEqual(findings[0]['title'],
                         'Perfected Crushing Wall on the back bar without Wall of Elements')
        self.assertIn('Blockade of Fire is on the front bar', findings[0]['detail'])

    def test_a_bar_with_no_skills_logged_is_not_judged(self):
        self.assertEqual(self._staff([], [_slot('39089')]), [])

    def test_the_back_bar_under_oakensoul_is_skipped(self):
        gear = _body()
        gear['RING1'] = _item('RING1', 'j', 'JEWELRY_ARCANE', OAKENSOUL_SET_ID, 'MAGICKA')
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'ice')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'inferno', set_id='373')
        self.assertEqual(_findings(gear, [_slot('39089')], [_slot('39089')]), [])
        # On the front bar it is judged
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'inferno', set_id='373')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'ice')
        self.assertEqual(_rules(_findings(gear, [_slot('39089')], [_slot('39089')])),
                         ['arena-weapon-skill'])

    def test_a_bar_holding_another_lines_skill_is_left_to_the_wrong_weapon_rule(self):
        # The logged weapons and skills disagree; one finding names the bar
        self.assertEqual(_rules(self._staff([_slot('38788', 'Stampede')], [])), ['wrong-weapon'])

    def test_one_handers_count_two_pieces_perfected_and_normal_together(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'dagger', set_id='371')
        gear['OFF_HAND'] = _weapon('OFF_HAND', 'dagger', enchant='POISONED_WEAPON', set_id='524')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'inferno')
        self.assertEqual(arena_weapons_on_bars(gear), [('front', '371')])
        findings = _findings(gear, [_slot('1', 'Class Skill')], [_slot('39011')])
        self.assertEqual([f['title'] for f in findings],
                         ['Cruel Flurry on the front bar without Flurry'])
        self.assertIn('is the Maelstrom Arena dual wield weapon, and', findings[0]['detail'])
        self.assertEqual(_findings(gear, [_slot('38857', 'Rapid Strikes')], [_slot('39011')]), [])
        # One arena dagger beside another set's is one piece: no bonus to judge
        gear['OFF_HAND'] = _weapon('OFF_HAND', 'dagger', enchant='POISONED_WEAPON', set_id='726')
        self.assertEqual(arena_weapons_on_bars(gear), [])
        self.assertEqual(_findings(gear, [_slot('1', 'Class Skill')], [_slot('39011')]), [])

    def test_a_weapon_and_shield_set(self):
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'sword', set_id='558')
        gear['OFF_HAND'] = _item('OFF_HAND', 'shield', 'ARMOR_STURDY', '558', 'HEALTH')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'ice')
        findings = _findings(gear, [_slot('38250', 'Pierce Armor')], [_slot('39011')], role='T',
                             taunted=True)
        self.assertEqual([f['title'] for f in findings],
                         ['Void Bash on the front bar without Power Bash'])
        self.assertIn('Infinite Archive one-hand weapon and shield', findings[0]['detail'])
        self.assertEqual(_findings(gear, [_slot('38250'), _slot('28365', 'Power Bash')],
                                   [_slot('39011')], role='T', taunted=True), [])

    def test_a_second_copy_on_the_other_bar_gives_the_skill_its_bonus_there(self):
        # Perfected Crushing Wall in front, the normal one behind with the wall
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'inferno', set_id='526')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'ice', enchant='BERSERKER', set_id='373')
        findings = _findings(gear, [_slot('39089')], [_slot('39012', 'Blockade of Fire')])
        self.assertEqual([f['title'] for f in findings],
                         ['Crushing Wall on the front bar without Wall of Elements'])
        self.assertTrue(findings[0]['detail'].endswith(
            '; Blockade of Fire is on the back bar, whose own copy of the set gives it the '
            "bonus there. The front bar's copy adds nothing."))
        self.assertNotIn('not active', findings[0]['detail'])
        self.assertNotIn('does nothing', findings[0]['detail'])

    def test_a_weapon_and_shield_sets_one_handers_dual_wielded_are_not_judged(self):
        # Power Bash cannot be cast with dual wield, so the finding's advice
        # would be wrong; the set's bonus is out of reach on that bar
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'sword', set_id='558')
        gear['OFF_HAND'] = _weapon('OFF_HAND', 'sword', enchant='POISONED_WEAPON', set_id='558')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'ice')
        self.assertEqual(arena_weapons_on_bars(gear), [('front', '558')])
        self.assertEqual(_findings(gear, [_slot('1', 'Class Skill')], [_slot('39011')]), [])
        # A bar whose weapon the table cannot read is still judged
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'unknown-id', set_id='558')
        self.assertEqual(_rules(_findings(gear, [_slot('1', 'Class Skill')], [_slot('39011')])),
                         ['arena-weapon-skill'])

    def test_no_base_skills_in_the_table_means_no_judgement(self):
        no_bases = {k: {'line': v['line'], 'name': v['name']} for k, v in SKILLS.items()}
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'inferno', set_id='526')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'ice')
        for table in (no_bases, {}):
            self.assertEqual(structural_findings(gear, [_slot('39011')], [_slot('39089')], 'D',
                                                 weights=WEIGHTS, types=TYPES, skills=table), [])

    def test_skill_bases_come_from_the_table_then_the_name(self):
        self.assertEqual(skill_base_of_slot(_slot('39012'), SKILLS), 'Wall of Elements')
        self.assertEqual(skill_base_of_slot(_slot('7', 'Blockade of Fire'), SKILLS),
                         'Wall of Elements')
        self.assertEqual(skill_base_of_slot(_slot('7', 'Class Skill'), SKILLS), '')
        # The bundled table: every morph, element and rank
        self.assertEqual(skill_base_of_slot(_slot('41772')), 'Wall of Elements')  # Blockade of Storms IV
        self.assertEqual(skill_base_of_slot(_slot('38788')), 'Critical Charge')  # Stampede
        self.assertEqual(skill_base_of_slot(_slot('0', 'Force Pulse')), 'Force Shock')

    def test_every_arena_weapon_names_a_skill_of_its_own_line(self):
        """The table's skills are bases in the bundled weapon skill table, of
        the weapon's own line, and its set names are the set data's."""
        from gear_set_database import gear_set_db
        bundled = build_issues._bundled_weapon_skills()
        lines = {entry['base']: entry['line'] for entry in bundled.values()}
        self.assertEqual(len(ARENA_WEAPONS), 60)
        for set_id, weapon in ARENA_WEAPONS.items():
            self.assertEqual(lines.get(weapon.skill), weapon.line, (set_id, weapon))
            self.assertEqual(gear_set_db.get_set_name_by_set_id(set_id), weapon.name, set_id)


class TestElementalDrain(unittest.TestCase):

    def test_drain_on_a_bar_at_any_rank(self):
        for ability_id in sorted(ELEMENTAL_DRAIN_IDS):
            findings = _findings(_body(), [], [_slot(ability_id, 'Elemental Drain')])
            self.assertEqual([f['title'] for f in findings], ['Elemental Drain slotted (back bar)'])
            self.assertIn('Elemental Susceptibility', findings[0]['detail'])
            self.assertIn('every 7.5 seconds', findings[0]['detail'])
            self.assertEqual(findings[0]['skill'], 'Elemental Drain')

    def test_susceptibility_is_fine(self):
        self.assertEqual(_findings(_body(), [_slot('39089', 'Elemental Susceptibility')]), [])


class TestGroupSetOnOneBar(unittest.TestCase):

    def test_pearlescent_ward_on_the_back_bar_only(self):
        gear = _body('mmmmmmm', set_id='648')
        gear['NECK'] = _item('NECK', 'j', 'JEWELRY_ARCANE', '0')  # four body pieces, with the rings
        gear['RING1'] = _item('RING1', 'j', 'JEWELRY_ARCANE', '0')
        gear['RING2'] = _item('RING2', 'j', 'JEWELRY_ARCANE', '0')
        for slot in ARMOR[4:]:
            gear[slot] = _item(slot, 'm', set_id='0')  # HEAD..HAND stay: four pieces of 648
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'ice')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'sword', set_id='648')
        gear['BACKUP_OFF'] = _item('BACKUP_OFF', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')
        findings = _findings(gear, role='T')
        self.assertEqual([f['title'] for f in findings],
                         ['Pearlescent Ward is complete only on the back bar (4/5 pieces)'])
        self.assertIn('loses it every time this player swaps', findings[0]['detail'])
        self.assertEqual(findings[0]['set'], 'Pearlescent Ward')

    def test_both_bars_a_front_bar_damage_set_oakensoul_and_one_bar_builds_pass(self):
        complete = _body('mmmmmmm', set_id='769')  # five body pieces of Xoryn's Masterpiece
        for slot in ('NECK', 'RING1', 'RING2', 'HAND', 'WAIST'):
            complete[slot] = _item(slot, 'm', set_id='0')
        complete['MAIN_HAND'] = _weapon('MAIN_HAND', 'inferno')
        complete['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'ice')
        self.assertEqual(_findings(complete, role='H'), [])
        # Deadly Strike (set 429) at 5/3 is the normal front-bar set
        deadly = _body('mmmmmmm', set_id='429')
        for slot in ('NECK', 'RING1', 'RING2', 'HAND', 'WAIST', 'LEGS', 'FEET'):
            deadly[slot] = _item(slot, 'm', set_id='0')
        deadly['MAIN_HAND'] = _weapon('MAIN_HAND', set_id='429')
        deadly['OFF_HAND'] = _weapon('OFF_HAND', set_id='429', enchant='POISONED_WEAPON')
        deadly['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'bow')
        self.assertEqual(_findings(deadly), [])
        # Lucent Echoes 5/3 under Oakensoul, and with no back bar at all
        lucent = dict(deadly)
        for slot in ('HEAD', 'SHOULDERS', 'CHEST', 'MAIN_HAND', 'OFF_HAND'):
            lucent[slot][6] = '768'
        lucent['RING1'] = _item('RING1', 'j', 'JEWELRY_ARCANE', OAKENSOUL_SET_ID)
        self.assertEqual(_findings(lucent), [])
        del lucent['RING1'], lucent['BACKUP_MAIN']
        self.assertEqual(_findings(lucent), [])
        self.assertEqual(set(GROUP_SETS), {'648', '651', '768', '771', '769', '770'})


class TestMinorSlayer(unittest.TestCase):
    """A damage dealer in a veteran group of five or more with no Minor
    Slayer source: no listed set at three pieces on either bar, no Oakensoul."""

    def _deadly(self):
        # Five pieces of set 429 on the body and front bar, a back-bar bow
        # of set 809 (two pieces): nothing listed
        gear = _body('mmmmmmm', set_id='429')
        for slot in ('NECK', 'RING1', 'RING2', 'HAND', 'WAIST', 'LEGS', 'FEET'):
            gear[slot] = _item(slot, 'm', set_id='0')
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', set_id='429')
        gear['OFF_HAND'] = _weapon('OFF_HAND', set_id='429', enchant='POISONED_WEAPON')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'bow', set_id='809')
        return gear

    def test_no_source_in_a_veteran_trial_group(self):
        names = {'429': 'Deadly Strike', '809': 'Tide-Born Wildstalker'}.get
        findings = _findings(self._deadly(), players=12, veteran=True, set_name_of=names)
        self.assertEqual(_rules(findings), ['no-minor-slayer'])
        self.assertEqual(findings[0]['title'], 'No Minor Slayer in a veteran trial group')
        self.assertIn('5% more damage to dungeon, trial and arena monsters', findings[0]['detail'])
        self.assertNotIn('Ossein', findings[0]['detail'])
        self.assertEqual(findings[0]['set'], '')

    def test_a_listed_set_at_three_pieces_on_either_bar_or_oakensoul_is_a_source(self):
        judged = {'players': 12, 'veteran': True}
        gear = self._deadly()
        for slot in ('HAND', 'WAIST', 'LEGS'):
            gear[slot][6] = '586'  # three body pieces of Sul-Xan's Torment: on both bars
        self.assertEqual(_findings(gear, **judged), [])
        gear['LEGS'][6] = '0'  # two pieces are not a source
        self.assertEqual(_rules(_findings(gear, **judged)), ['no-minor-slayer'])
        gear['BACKUP_MAIN'][6] = '586'  # the bow counts as two: three on the back bar only
        self.assertEqual(_findings(gear, **judged), [])
        self.assertEqual(build_issues.slayer_sets(gear), {'586'})
        oakensoul = self._deadly()
        oakensoul['RING1'] = _item('RING1', 'j', 'JEWELRY_ARCANE', OAKENSOUL_SET_ID)
        self.assertEqual(_findings(oakensoul, **judged), [])
        # The list: 38 three-piece sets, the ring apart
        self.assertEqual(len(build_issues.SLAYER_SETS), 38)
        self.assertNotIn(OAKENSOUL_SET_ID, build_issues.SLAYER_SETS)
        self.assertTrue({'232', '496', '586', '767', '814'} <= set(build_issues.SLAYER_SETS))

    def test_the_gates(self):
        gear = self._deadly()
        self.assertEqual(_rules(_findings(gear, players=5, veteran=True)), ['no-minor-slayer'])
        # Healers, tanks and a player who has taunted this session are not judged
        self.assertEqual(_findings(gear, role='H', players=12, veteran=True), [])
        self.assertEqual(_findings(gear, role='T', players=12, veteran=True), [])
        self.assertEqual(_findings(gear, taunted=True, players=12, veteran=True), [])
        # Nor a normal-difficulty run, a group of four, an unknown group size
        self.assertEqual(_findings(gear, players=12, veteran=False), [])
        self.assertEqual(_findings(gear, players=4, veteran=True), [])
        self.assertEqual(_findings(gear, veteran=True), [])
        # Nor a build the log wrote with no gear
        self.assertEqual(_findings({}, players=12, veteran=True), [])


class TestPerfectedAndNormalTogether(unittest.TestCase):
    """Issue #215: the checks count a set's perfected and normal pieces
    together, as the game does (player_build.family_counts)."""

    def test_minor_slayer_from_two_perfected_pieces_and_a_normal_one(self):
        judged = {'players': 12, 'veteran': True}
        gear = TestMinorSlayer._deadly(None)
        gear['HAND'][6] = gear['WAIST'][6] = '590'  # Perfected Sul-Xan's Torment
        self.assertEqual(_rules(_findings(gear, **judged)), ['no-minor-slayer'])
        gear['LEGS'][6] = '586'  # and one normal piece: three of the set
        self.assertEqual(_findings(gear, **judged), [])
        self.assertEqual(build_issues.slayer_sets(gear), {'586'})

    def _lucent(self):
        # Three normal body pieces of Lucent Echoes (768), nothing else of it
        gear = _body('mmmmmmm', set_id='0')
        for slot in ARMOR[:3]:
            gear[slot] = _item(slot, 'm', set_id='768')
        gear['MAIN_HAND'] = _weapon('MAIN_HAND')
        gear['OFF_HAND'] = _weapon('OFF_HAND', enchant='POISONED_WEAPON')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'bow')
        return gear

    def _one_bar(self, gear):
        return [f['title'] for f in _findings(gear, role='H') if f['rule'] == 'set-on-one-bar']

    def test_a_group_set_the_perfected_weapons_complete_on_one_bar(self):
        gear = self._lucent()
        self.assertEqual(self._one_bar(gear), [])  # three pieces: not the set
        gear['MAIN_HAND'][6] = gear['OFF_HAND'][6] = '771'  # Perfected Lucent Echoes daggers
        self.assertEqual(self._one_bar(gear),
                         ['Lucent Echoes is complete only on the front bar (5/3 pieces)'])

    def test_a_group_set_the_perfected_rings_complete_on_both_bars(self):
        gear = self._lucent()
        gear['RING1'][6] = gear['RING2'][6] = '771'
        self.assertEqual(self._one_bar(gear), [])

    def test_a_group_set_in_one_version_reads_as_before(self):
        gear = self._lucent()
        for slot in ARMOR[:3]:
            gear[slot][6] = '771'
        gear['MAIN_HAND'][6] = gear['OFF_HAND'][6] = '771'
        self.assertEqual(self._one_bar(gear),
                         ['Perfected Lucent Echoes is complete only on the front bar (5/3 pieces)'])

    def test_a_swapped_piece_keeps_the_proc_sets_session_record(self):
        """Five perfected pieces are the perfected id and four with a normal
        one the normal id: the session's record is one, so a set that fired
        before the swap has fired."""
        tracker = build_issues.BuildIssueTracker()
        tracker.note_fight('@x', 1000, 90.0, {'497'}, {'497'})   # fired, all perfected
        tracker.note_fight('@x', 200000, 90.0, {'496'}, set())   # one ring swapped: silent
        self.assertEqual(tracker.long_fights('@x', '496'), (2, True))
        self.assertEqual(tracker.long_fights('@x', '497'), (2, True))
        self.assertEqual(tracker.findings('@x', {'496'}), [])
        # Never fired in either version: both fights count, under the worn name
        tracker.note_fight('@y', 1000, 90.0, {'497'}, set())
        tracker.note_fight('@y', 200000, 90.0, {'496'}, set())
        self.assertEqual([f['title'] for f in tracker.findings('@y', {'496'})],
                         ['Roaring Opportunist never fired in 2 fights of a minute or more'])
        self.assertEqual([f['title'] for f in tracker.findings('@y', {'497'})],
                         ['Perfected Roaring Opportunist never fired in 2 fights of a minute '
                          'or more'])
        # A set with one version keeps its own record
        tracker.note_fight('@y', 1000, 90.0, {'232'}, {'232'})
        self.assertEqual(tracker.long_fights('@y', '232'), (1, True))

    def test_a_proc_set_in_both_versions_is_worn(self):
        gear = _body('mmmmmmm', set_id='0')
        for slot in ARMOR[:3]:
            gear[slot] = _item(slot, 'm', set_id='496')  # Roaring Opportunist
        self.assertEqual(worn_proc_sets(gear), set())
        gear['RING1'][6] = gear['RING2'][6] = '497'  # and two perfected rings
        self.assertEqual(worn_proc_sets(gear), {'496'})


class TestTankWithoutTaunt(unittest.TestCase):
    """A tank with no taunt or pull: the role, tank gear, a small share of
    the damage and no healer sign, and nothing on the bars that holds a
    boss, with no taunt logged this session."""

    def _tank(self, main='sword', off='shield', back='ice', weights='hmmmmmm'):
        gear = _body(weights)
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', main, 'WEAPON_DEFENDING', 'REDUCE_ARMOR')
        if off == 'shield':
            gear['OFF_HAND'] = _item('OFF_HAND', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')
        elif off:
            gear['OFF_HAND'] = _weapon('OFF_HAND', off, enchant='POISONED_WEAPON')
        if back:
            gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', back, 'WEAPON_INFUSED', 'REDUCE_ARMOR')
        return gear

    def _tank_findings(self, gear, front=(), back=(), **kw):
        kw.setdefault('role', 'T')
        kw.setdefault('damage_ratio', 0.2)
        return _findings(gear, front or [_slot('1', 'Heroic Slash')],
                         back or [_slot('2', 'Class Skill')], **kw)

    def test_a_shield_tank_with_nothing_to_hold_the_boss(self):
        findings = self._tank_findings(self._tank())
        self.assertEqual(_rules(findings), ['tank-no-taunt'])
        self.assertEqual(findings[0]['title'], 'Tank with no taunt or pull on either bar')
        self.assertIn('they hold a shield', findings[0]['detail'])
        self.assertIn('20% of an equal share', findings[0]['detail'])
        self.assertIn('no taunt of theirs was logged this session', findings[0]['detail'])

    def test_any_taunt_or_pull_on_either_bar_clears_it(self):
        gear = self._tank()
        grimoire = 'ability_grimoire_1handed'
        for slot in (_slot('38250', 'Pierce Armor'),            # a taunt by id
                     _slot('x', 'Inner Rage'),                  # by name, an id the tables lack
                     _slot('43393', 'Skill'),                   # a rank id, name unknown
                     _slot('20492', 'Chains of Flame'),         # a pull
                     _slot('x', 'Silver Leash'),
                     _slot('86175', 'Frozen Gate'),
                     _slot('x', 'Leashing Soul'),               # a scribed pull by name
                     {'id': '222966', 'name': 'Goading Throw', 'icon': grimoire,
                      'scripts': ['Taunt', 'Anchorite', 'Heroism']},
                     {'id': 'y', 'name': 'Shield Throw', 'icon': grimoire,
                      'scripts': ['Pull', 'Anchorite', 'Heroism']},
                     {'id': 'z', 'name': 'Shield Throw', 'icon': grimoire,
                      'script_options': [['Shield Throw', 'Physical Damage', 'a', 'b'],
                                         ['Goading Throw', 'Taunt', 'a', 'b']]}):
            # Either bar clears it (a weapon skill on the wrong bar may draw
            # that rule's own finding, which is right)
            self.assertNotIn('tank-no-taunt', _rules(self._tank_findings(gear, front=[slot])), slot)
            self.assertNotIn('tank-no-taunt', _rules(self._tank_findings(gear, back=[slot])), slot)
        # Destructive Clench taunts with the ice staff in hand, not otherwise
        clench = _slot('38984', 'Destructive Clench')
        self.assertEqual(self._tank_findings(gear, back=[clench]), [])
        self.assertEqual(_rules(self._tank_findings(gear, front=[clench])), ['tank-no-taunt'])
        self.assertEqual(_rules(self._tank_findings(self._tank(back='inferno'), back=[clench])),
                         ['tank-no-taunt'])
        self.assertEqual(build_issues.taunts_and_pulls(gear, [_slot('38250')], [_slot('20492')], TYPES),
                         {'taunt', 'pull'})

    def test_the_gates(self):
        gear = self._tank()
        self.assertEqual(self._tank_findings(gear, role='D'), [])
        self.assertEqual(self._tank_findings(gear, role='H'), [])
        self.assertEqual(self._tank_findings(gear, taunted=True), [])
        self.assertEqual(self._tank_findings(gear, damage_ratio=0.9), [])
        self.assertEqual(self._tank_findings(gear, damage_ratio=None), [])
        self.assertEqual(self._tank_findings(gear, out_heals=True), [])
        self.assertEqual(_findings(gear, [], [], role='T', damage_ratio=0.2), [])  # bars not logged
        self.assertEqual(self._tank_findings(self._tank(back='resto')), [])  # a healer's staff
        # No tank gear: two daggers, an inferno staff, one heavy piece
        plain = self._tank(main='dagger', off='dagger', back='inferno')
        self.assertEqual(self._tank_findings(plain), [])
        self.assertEqual(build_issues.tank_gear(plain, WEIGHTS, TYPES), '')
        # Each tank sign alone is enough
        ice = self._tank(main='dagger', off='dagger', back='ice')
        self.assertIn('they hold an ice staff', self._tank_findings(ice)[0]['detail'])
        heavy = self._tank(main='dagger', off='dagger', back='inferno', weights='hhhhhmm')
        self.assertIn('they hold 5 heavy pieces', self._tank_findings(heavy)[0]['detail'])
        self.assertEqual(self._tank_findings(self._tank(weights='hhhhmmm', main='dagger', off='dagger',
                                                        back='inferno')), [])


class TestTankInDoubt(unittest.TestCase):
    """Is this a tank at all: health the largest pool in a group, with no
    taunt or pull on the bars, no shield or ice staff on either bar and no
    taunt logged this session. The finding is a question, closed by what
    else the fight says about the player."""

    def _gear(self, main='dagger', off='dagger', back='inferno', weights='hmmmmmm'):
        gear = _body(weights)
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', main)
        if off == 'shield':
            gear['OFF_HAND'] = _item('OFF_HAND', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')
        elif off:
            gear['OFF_HAND'] = _weapon('OFF_HAND', off, enchant='POISONED_WEAPON')
        if back:
            gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', back, 'WEAPON_INFUSED', 'BERSERKER')
        return gear

    def _doubt(self, gear, front=(), back=(), **kw):
        kw.setdefault('role', 'T')
        kw.setdefault('damage_ratio', 1.2)
        kw.setdefault('group', 4)
        kw.setdefault('health_largest', True)
        return _findings(gear, front or [_slot('1', 'Class Skill')],
                         back or [_slot('2', 'Other Skill')], **kw)

    def test_the_question_and_what_the_fight_says(self):
        findings = self._doubt(self._gear())
        self.assertEqual(_rules(findings), ['tank-in-doubt'])
        self.assertEqual(findings[0]['title'], 'Is this a tank? No taunt, pull, shield or ice staff')
        detail = findings[0]['detail']
        self.assertIn("This player reads as a tank: health is their largest pool", detail)
        self.assertIn('neither bar holds a taunt (Puncture', detail)
        self.assertIn('neither holds a one-hand weapon and shield or an ice staff', detail)
        self.assertIn('no taunt of theirs was logged this session.', detail)
        # A damage dealer's share of the damage
        self.assertTrue(detail.endswith(
            "They dealt 120% of an equal share of the group's damage, where tanks sit near "
            "10%, so this is more likely a damage dealer whose health happens to be their "
            "largest pool."), detail)
        # Half an equal share or less settles nothing, read as the figure
        # is shown: a share that prints as 50% has one reading
        for ratio, share in ((0.5, '50%'), (0.503, '50%'), (0.1, '10%'), (0.0, '0%')):
            quiet = self._doubt(self._gear(), damage_ratio=ratio)[0]['detail']
            self.assertTrue(quiet.endswith(
                f"They dealt {share} of an equal share of the group's damage, little for a "
                "damage dealer and within a tank's range, so the fight does not settle it."),
                quiet)
        dealer = self._doubt(self._gear(), damage_ratio=0.506)[0]['detail']
        self.assertIn('They dealt 51% of an equal share', dealer)
        self.assertIn('more likely a damage dealer', dealer)
        # No damage in the fight: the question alone
        self.assertTrue(self._doubt(self._gear(), damage_ratio=None)[0]['detail'].endswith(
            'no taunt of theirs was logged this session.'))

    def test_a_restoration_staff_comes_first(self):
        ends = ', so this is more likely a healer whose health happens to be their largest pool.'
        staff = self._doubt(self._gear(main='resto', off=None))[0]['detail']
        self.assertTrue(staff.endswith(' A restoration staff is on a bar' + ends), staff)
        both = self._doubt(self._gear(back='resto'), out_heals=True)[0]['detail']
        self.assertTrue(both.endswith(
            ' A restoration staff is on a bar and they healed others for more than the damage '
            'they dealt' + ends), both)
        self.assertNotIn('equal share', both)
        # More healing than damage alone is no healer: a player who dealt
        # nothing and healed a group member once reads by their damage
        heals = self._doubt(self._gear(), damage_ratio=0.0, out_heals=True)[0]['detail']
        self.assertNotIn('healer', heals)
        self.assertTrue(heals.endswith('so the fight does not settle it.'), heals)

    def test_the_gates(self):
        gear = self._gear()
        self.assertEqual(self._doubt(gear, role='D'), [])
        self.assertEqual(self._doubt(gear, role='H'), [])
        self.assertEqual(self._doubt(gear, taunted=True), [])
        # Two or more of the logging player's group: not alone, not a
        # player outside the group (0), not when the group is unknown,
        # however many players the fight had
        for group in (1, 0, None):
            self.assertEqual(self._doubt(gear, group=group, players=12), [], group)
        self.assertEqual(_rules(self._doubt(gear, group=2)), ['tank-in-doubt'])
        self.assertEqual(_rules(self._doubt(gear, group=12)), ['tank-in-doubt'])
        # The role from slotted abilities, health not the largest pool
        self.assertEqual(self._doubt(gear, health_largest=False), [])
        self.assertEqual(_findings(gear, [_slot('1')], [_slot('2')], role='T', damage_ratio=1.2,
                                   group=4), [])
        # Bars or gear the log did not write
        self.assertEqual(_findings(gear, [], [], role='T', damage_ratio=1.2, group=4,
                                   health_largest=True), [])
        self.assertEqual(self._doubt({}), [])
        # A main-hand weapon the table does not know could be an ice staff
        for slot in ('MAIN_HAND', 'BACKUP_MAIN'):
            unread = self._gear()
            unread[slot] = _weapon(slot, 'from-a-new-set')
            self.assertEqual(self._doubt(unread), [], slot)
        # A taunt or a pull on either bar
        for slot in (_slot('38250', 'Pierce Armor'), _slot('x', 'Inner Rage'),
                     _slot('20492', 'Chains of Flame'), _slot('x', 'Leashing Soul')):
            self.assertNotIn('tank-in-doubt', _rules(self._doubt(gear, front=[slot])), slot)
            self.assertNotIn('tank-in-doubt', _rules(self._doubt(gear, back=[slot])), slot)

    def test_a_shield_or_an_ice_staff_on_either_bar_is_a_tanks_weapon(self):
        # The tank rule's gear, with a damage dealer's share: neither rule
        for gear in (self._gear(off='shield'), self._gear(back='ice'),
                     self._gear(main='ice', off=None, back='dagger')):
            self.assertEqual(self._doubt(gear), [], gear)
        # A shield newer than the weapon table, known by its armor trait
        gear = self._gear()
        gear['BACKUP_OFF'] = _item('BACKUP_OFF', 'new', 'ARMOR_STURDY', '0', 'HEALTH')
        self.assertEqual(self._doubt(gear), [])
        self.assertEqual(build_issues.tank_weapon(gear, TYPES), 'a shield')
        self.assertEqual(build_issues.tank_weapon(self._gear(back='ice'), TYPES), 'an ice staff')
        self.assertEqual(build_issues.tank_weapon(self._gear(), TYPES), '')

    def test_five_heavy_pieces_and_a_tanks_share_stay_the_tank_rule(self):
        heavy = self._gear(weights='hhhhhmm')
        self.assertEqual(_rules(self._doubt(heavy, damage_ratio=0.2)), ['tank-no-taunt'])
        # The same armor with a damage dealer's share, or a healer's signs,
        # is not that rule's tank: the question is asked instead
        self.assertEqual(_rules(self._doubt(heavy, damage_ratio=0.9)), ['tank-in-doubt'])
        self.assertEqual(_rules(self._doubt(heavy, damage_ratio=0.2, out_heals=True)),
                         ['tank-in-doubt'])

    def test_the_question_names_the_armor_that_made_a_tank_of_them(self):
        """Five heavy pieces or more are what the role read a tank from
        (tank_sign, issue #315), so the question names them. With fewer the
        tank was read another way (the slotted skills), and the sentence
        says what the player reads as without giving the health pool as
        the reason, which it no longer is."""
        for weights, pieces in (('hhhhhmm', 5), ('hhhhhhh', 7)):
            detail = self._doubt(self._gear(weights=weights), damage_ratio=0.9)[0]['detail']
            self.assertTrue(detail.startswith(
                "This player reads as a tank: health is their largest pool and they wear "
                f"{pieces} heavy armor pieces. Yet neither bar holds"), detail)
        for weights in ('hhhhmmm', 'mmmmmmm', 'hhhh?mm'):
            detail = self._doubt(self._gear(weights=weights))[0]['detail']
            self.assertTrue(detail.startswith(
                "This player reads as a tank: health is their largest pool. "
                "Yet neither bar holds"), detail)
            self.assertNotIn('reads a tank from', detail)


class TestTankSign(unittest.TestCase):
    """What a build shows of a tank, for the role (issue #315): something
    that holds a boss, only the armor, neither, or a build the log does not
    hold enough of to say."""

    BARS = ([_slot('1', 'Class Skill')], [_slot('2', 'Other Skill')])

    def _gear(self, main='dagger', off='dagger', back='inferno', weights='hmmmmmm'):
        gear = _body(weights)
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', main)
        if off == 'shield':
            gear['OFF_HAND'] = _item('OFF_HAND', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')
        elif off:
            gear['OFF_HAND'] = _weapon('OFF_HAND', off, enchant='POISONED_WEAPON')
        if back:
            gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', back, 'WEAPON_INFUSED', 'BERSERKER')
        return gear

    def _sign(self, gear, front=None, back=None, taunted=False):
        front, back = (self.BARS[0] if front is None else front,
                       self.BARS[1] if back is None else back)
        return build_issues.tank_sign(gear, front, back, taunted, weights=WEIGHTS, types=TYPES)

    def test_the_three_values_differ(self):
        self.assertEqual(len({build_issues.TANK_TOOLS, build_issues.TANK_ARMOR,
                              build_issues.NO_TANK_SIGN, None}), 4)
        self.assertFalse(build_issues.NO_TANK_SIGN)

    def test_nothing_of_a_tanks(self):
        """Two daggers, a fire staff, one heavy piece, no taunt or pull."""
        self.assertEqual(self._sign(self._gear()), build_issues.NO_TANK_SIGN)
        self.assertEqual(self._sign(self._gear(main='resto', off=None)), build_issues.NO_TANK_SIGN)
        self.assertEqual(self._sign(self._gear(weights='hhhhmmm')), build_issues.NO_TANK_SIGN)

    def test_each_tool_alone(self):
        plain = self._gear()
        self.assertEqual(self._sign(plain, taunted=True), build_issues.TANK_TOOLS)
        for slot in (_slot('38250', 'Pierce Armor'), _slot('20492', 'Chains of Flame'),
                     _slot('x', 'Leashing Soul')):
            self.assertEqual(self._sign(plain, front=[slot]), build_issues.TANK_TOOLS, slot)
            self.assertEqual(self._sign(plain, back=[slot]), build_issues.TANK_TOOLS, slot)
        for gear in (self._gear(off='shield'), self._gear(back='ice'),
                     self._gear(main='ice', off=None, back='dagger')):
            self.assertEqual(self._sign(gear), build_issues.TANK_TOOLS, gear)
        # Destructive Clench taunts only from the bar with the ice staff,
        # which is a tool by itself
        clench = _slot('38984', 'Destructive Clench')
        self.assertEqual(self._sign(plain, back=[clench]), build_issues.NO_TANK_SIGN)

    def test_the_armor_alone(self):
        for weights in ('hhhhhmm', 'hhhhhhh'):
            self.assertEqual(self._sign(self._gear(weights=weights)), build_issues.TANK_ARMOR)
        # A tool with the armor is the tool
        self.assertEqual(self._sign(self._gear(off='shield', weights='hhhhhhh')),
                         build_issues.TANK_TOOLS)
        self.assertEqual(self._sign(self._gear(weights='hhhhhhh'), taunted=True),
                         build_issues.TANK_TOOLS)

    def test_a_build_the_log_does_not_hold_cannot_say_there_is_none(self):
        plain, heavy = self._gear(), self._gear(weights='hhhhhhh')
        # No gear, no bars: nothing is known
        self.assertIsNone(self._sign({}))
        self.assertIsNone(self._sign(None))
        self.assertIsNone(self._sign(plain, front=[], back=[]))
        self.assertIsNone(self._sign(heavy, front=[], back=[]))
        self.assertIsNone(build_issues.tank_sign(plain, None, None, weights=WEIGHTS, types=TYPES))
        # One bar is enough to read
        self.assertEqual(self._sign(plain, back=[]), build_issues.NO_TANK_SIGN)
        self.assertEqual(self._sign(plain, front=[]), build_issues.NO_TANK_SIGN)
        # A main-hand weapon the table does not know could be an ice staff
        for slot in ('MAIN_HAND', 'BACKUP_MAIN'):
            unread = self._gear(weights='hhhhhhh')
            unread[slot] = _weapon(slot, 'from-a-new-set')
            self.assertIsNone(self._sign(unread), slot)

    def test_armor_the_weight_table_lacks_is_not_counted_heavy(self):
        """A piece of no known weight ('?' here: the clothes a new character
        starts in, a set newer than the table) is not heavy, and does not
        make the build one that cannot say. The one build in the logs where
        such a piece could have been the fifth was four heavy pieces and a
        pair of sandals (tank_sign's note has the measure)."""
        for weights in ('hhhh?mm', 'hhh??mm', '?????mm', '???????'):
            self.assertEqual(self._sign(self._gear(weights=weights)),
                             build_issues.NO_TANK_SIGN, weights)
        # Five known heavy pieces are the armor whatever else is unknown
        self.assertEqual(self._sign(self._gear(weights='hhhhh??')), build_issues.TANK_ARMOR)
        # With none of the weights known, no piece is heavy
        self.assertEqual(build_issues.tank_sign(self._gear(weights='hhhhhhh'), *self.BARS,
                                                weights={}, types=TYPES),
                         build_issues.NO_TANK_SIGN)

    def test_a_tool_counts_whatever_else_is_missing(self):
        """A taunt logged with no build in the log, a shield with no bars,
        a taunt slotted with no gear, a shield beside an unread weapon."""
        self.assertEqual(self._sign({}, front=[], back=[], taunted=True), build_issues.TANK_TOOLS)
        self.assertEqual(self._sign(None, front=[], back=[], taunted=True),
                         build_issues.TANK_TOOLS)
        self.assertEqual(self._sign(self._gear(off='shield'), front=[], back=[]),
                         build_issues.TANK_TOOLS)
        self.assertEqual(self._sign({}, front=[_slot('38250', 'Pierce Armor')]),
                         build_issues.TANK_TOOLS)
        unread = self._gear(off='shield')
        unread['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'from-a-new-set')
        self.assertEqual(self._sign(unread), build_issues.TANK_TOOLS)

    def test_the_bundled_tables_by_default(self):
        """Without tables passed in, the item ids are the game's: 139 a
        shield, 187194 an ice staff, 200834 a dagger."""
        gear = {'MAIN_HAND': _weapon('MAIN_HAND', '200834'),
                'OFF_HAND': _item('OFF_HAND', '139', 'ARMOR_STURDY', '0', 'HEALTH')}
        self.assertEqual(build_issues.tank_sign(gear, *self.BARS), build_issues.TANK_TOOLS)
        gear = {'MAIN_HAND': _weapon('MAIN_HAND', '200834'),
                'BACKUP_MAIN': _weapon('BACKUP_MAIN', '187194')}
        self.assertEqual(build_issues.tank_sign(gear, *self.BARS), build_issues.TANK_TOOLS)
        gear = {'MAIN_HAND': _weapon('MAIN_HAND', '200834')}
        self.assertEqual(build_issues.tank_sign(gear, *self.BARS), build_issues.NO_TANK_SIGN)


    def test_with_oakensoul_ring_only_the_bar_in_use_has_tools(self):
        """Issue #584: the bar the ring keeps its wearer from holds nothing
        for them; the taunt logged and the armor are of no bar."""
        ring = _item('RING1', 'j', 'JEWELRY_ARCANE', OAKENSOUL_SET_ID)
        shield = {'OFF_HAND': _item('OFF_HAND', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')}
        back_shield = {'BACKUP_MAIN': _weapon('BACKUP_MAIN'),
                       'BACKUP_OFF': _item('BACKUP_OFF', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')}
        plain, taunt = [_slot('38857', 'Rapid Strikes')], [_slot('38250', 'Pierce Armor')]

        def sign(more=None, front=plain, back=plain, bar=None, weights='mmmmmmm', taunted=False, worn=True):
            gear = {**self._gear(weights=weights), **({'RING1': ring} if worn else {}), **(more or {})}
            return build_issues.tank_sign(gear, front, back, taunted, weights=WEIGHTS, types=TYPES,
                                          oakensoul_bar=bar)
        tools, none = build_issues.TANK_TOOLS, build_issues.NO_TANK_SIGN
        for what, front, back in (('weapon', {'more': shield}, {'more': back_shield}),
                                  ('taunt', {'front': taunt}, {'back': taunt})):
            with self.subTest(what=what):
                self.assertEqual([sign(**front, bar=bar) for bar in ('front', 'back', None)], [tools, none, tools])
                self.assertEqual([sign(**back, bar=bar) for bar in ('front', 'back', None)], [none, tools, none])
                self.assertEqual([sign(**back, bar=bar, worn=False) for bar in ('front', None)], [tools, tools])
        self.assertEqual(sign(bar='front', taunted=True), tools)
        self.assertEqual(sign(bar='front', weights='hhhhhhh'), build_issues.TANK_ARMOR)
        # A weapon the table does not know could be an ice staff, if in use
        unread = {'BACKUP_MAIN': _weapon('BACKUP_MAIN', 'newer')}
        self.assertEqual([sign(unread, bar=bar) for bar in ('front', 'back')], [none, None])
        # An empty bar in use is no build the log does not hold
        self.assertEqual(sign(front=[], bar='front'), none)
        self.assertIsNone(sign(front=[], back=[], bar='front'))


class TestTankBreach(unittest.TestCase):
    """Issue #243: the tanks of a group fight of 30 s or more none of whom
    applied Major Breach, each flagged; who covered it said by role."""

    @staticmethod
    def _row(key, role='T', tank=None, applied=False, judged=True):
        return build_issues.BreachRow(key, role, role == 'T' if tank is None else tank, applied, judged)

    def test_a_tank_who_applied_none_in_a_small_group(self):
        found = build_issues.tank_breach_findings(
            [self._row('t'), self._row('d', 'D')], 45.0, 2)
        self.assertEqual(list(found), ['t'])
        self.assertEqual((found['t']['rule'], found['t']['title']),
                         ('no-tank-breach', 'No tank applied Major Breach'))
        self.assertIn("5,948 off the target's Physical and Spell Resistance", found['t']['detail'])
        self.assertTrue(found['t']['detail'].endswith(
            'No tank applied it to the enemies in this fight; nobody else did either.'))

    def test_one_tank_applying_it_is_enough(self):
        rows = [self._row('t1'), self._row('t2', applied=True), self._row('d', 'D')]
        self.assertEqual(build_issues.tank_breach_findings(rows, 90.0, 12), {})
        self.assertEqual(build_issues.tank_breach_findings([self._row('t', applied=True)], 90.0, 4), {})

    def test_both_tanks_flagged_and_who_covered_it_by_role(self):
        rows = [self._row('t1'), self._row('t2'), self._row('h', 'H', applied=True),
                self._row('d1', 'D', applied=True), self._row('d2', 'D')]
        found = build_issues.tank_breach_findings(rows, 60.0, 12)
        self.assertEqual(sorted(found), ['t1', 't2'])
        self.assertIn('; a healer and a damage dealer applied it instead.', found['t1']['detail'])
        rows = [self._row('t'), self._row('d1', 'D', applied=True), self._row('d2', 'D', applied=True),
                self._row('x', 'T', tank=False, applied=True)]
        found = build_issues.tank_breach_findings(rows, 60.0, 4)
        # A player read as a tank who never taunted is not one of the tanks
        self.assertIn('; two damage dealers and another player applied it instead.', found['t']['detail'])

    def test_the_gates(self):
        rows = [self._row('t'), self._row('d', 'D')]
        rule = build_issues.tank_breach_findings
        self.assertEqual(rule(rows, build_issues.TANK_BREACH_MIN_S - 0.1, 4), {})  # too short to tell
        self.assertEqual(list(rule(rows, build_issues.TANK_BREACH_MIN_S, 4)), ['t'])
        self.assertEqual(rule(rows, 90.0, 1), {})  # solo
        self.assertEqual(rule(rows, 90.0, None), {})  # group unknown
        self.assertEqual(rule([self._row('d', 'D')], 90.0, 4), {})  # no tank
        # A tank whose build is not in the log is not flagged, but counts as
        # a tank who could have applied it, and does when they did
        self.assertEqual(rule([self._row('t', judged=False), self._row('d', 'D')], 90.0, 4), {})
        self.assertEqual(rule([self._row('t'), self._row('u', judged=False, applied=True)], 90.0, 4), {})
        self.assertEqual(list(rule([self._row('t'), self._row('u', judged=False)], 90.0, 4)), ['t'])
        # The Trial dummy keeps Major Breach on itself: nothing to judge
        self.assertEqual(rule(rows, 90.0, 4, kept_by_target=True), {})


class TestTankCrusher(unittest.TestCase):
    """Issue #317: an ice-staff tank of a large group whose staff carries
    no Infused Crusher, when no other tank or healer of the group brings
    Crusher (Infused Crusher, for a tank with Crusher of their own); the
    Suboptimal note when their Crusher is on another weapon."""

    @staticmethod
    def _gear(staff_trait='WEAPON_INFUSED', staff_glyph='REDUCE_ARMOR',
              sword_trait='WEAPON_DEFENDING', sword_glyph='DAMAGE_SHIELD', back_staff=None):
        gear = {'MAIN_HAND': _weapon('MAIN_HAND', 'sword', sword_trait, sword_glyph),
                'OFF_HAND': _item('OFF_HAND', 'shield', 'ARMOR_STURDY', enchant='HEALTH'),
                'BACKUP_MAIN': _weapon('BACKUP_MAIN', 'ice', staff_trait, staff_glyph)}
        if back_staff is not None:  # an ice staff on the front bar too
            gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'ice', *back_staff)
            del gear['OFF_HAND']
        return gear

    @staticmethod
    def _row(key, gear=None, role='T', tank=None, member=True, applied=False, judged=True):
        return build_issues.CrusherRow(key, role, role == 'T' if tank is None else tank, member,
                                       {} if gear is None else gear, applied, judged)

    def _rule(self, rows, duration=60.0, members=12, **kw):
        """The rule on *rows*, with damage dealers of the group added to
        make *members* rows of the group."""
        rows = list(rows)
        rows += [self._row(f'filler{i}', role='D')
                 for i in range(members - sum(1 for row in rows if row.member))]
        return build_issues.tank_crusher_findings(rows, duration, types=TYPES, **kw)

    def test_infused_crusher_on_the_staff_is_clean(self):
        self.assertEqual(self._rule([self._row('t', self._gear()), self._row('d', role='D')]), {})

    def test_no_crusher_on_the_staff(self):
        found = self._rule([self._row('t', self._gear('WEAPON_DECISIVE', 'ABSORB_MAGICKA')),
                            self._row('h', role='H'), self._row('d', role='D')])
        self.assertEqual(list(found), ['t'])
        self.assertEqual((found['t']['rule'], found['t']['title']),
                         ('tank-crusher', 'No Crusher on the ice staff'))
        detail = found['t']['detail']
        self.assertIn("1,622 off the target's Physical and Spell Resistance, 2,108 from an Infused weapon",
                      detail)
        self.assertTrue(detail.endswith("This tank's ice staff carries a Glyph of Absorb Magicka, and "
                                        "no other tank or healer of the group brings Crusher."), detail)
        # Two ice staves: both glyphs named, or one name for two alike; a
        # staff with no glyph says so
        two = self._gear('WEAPON_DECISIVE', 'ABSORB_MAGICKA',
                         back_staff=('WEAPON_CHARGED', 'REDUCE_POWER'))
        self.assertIn('carries a Glyph of Weakening and a Glyph of Absorb Magicka,',
                      self._rule([self._row('t', two)])['t']['detail'])
        alike = self._gear('WEAPON_DECISIVE', 'ABSORB_MAGICKA',
                           back_staff=('WEAPON_CHARGED', 'ABSORB_MAGICKA'))
        self.assertIn('carries a Glyph of Absorb Magicka,', self._rule([self._row('t', alike)])['t']['detail'])
        bare = self._gear('WEAPON_DECISIVE', 'INVALID')
        self.assertIn('carries no glyph,', self._rule([self._row('t', bare)])['t']['detail'])

    def test_crusher_on_a_staff_that_is_not_infused(self):
        found = self._rule([self._row('t', self._gear('WEAPON_DECISIVE'))])
        self.assertEqual((found['t']['rule'], found['t']['title']),
                         ('tank-crusher', 'Crusher on an ice staff that is not Infused'))
        self.assertIn("This tank's Crusher is on their Decisive Ice Staff (back bar), and no other",
                      found['t']['detail'])
        self.assertIn('an Infused one kept it on the boss a median 46% of the fight, another trait 26%.',
                      found['t']['detail'])

    def test_crusher_on_the_one_hand_weapon_is_the_suboptimal_note(self):
        """The maintainer's decision: the group has Crusher, so the rule is
        met, but the tank is told it would do better on the staff."""
        gear = self._gear('WEAPON_DECISIVE', 'ABSORB_MAGICKA', 'WEAPON_INFUSED', 'REDUCE_ARMOR')
        found = self._rule([self._row('t', gear)])
        self.assertEqual((found['t']['rule'], found['t']['title']),
                         ('tank-crusher-weapon', 'Suboptimal: Crusher on the sword, not the ice staff'))
        self.assertIn("from their Infused Sword (front bar), so the group has it", found['t']['detail'])
        # Infused Crusher on the staff as well: nothing to say
        both = self._gear('WEAPON_INFUSED', 'REDUCE_ARMOR', 'WEAPON_DEFENDING', 'REDUCE_ARMOR')
        self.assertEqual(self._rule([self._row('t', both)]), {})
        # Beside a staff's plain Crusher, a plain one on the sword adds
        # nothing: the staff's is not Infused; an Infused one is the note,
        # titled for what it is
        plain = self._gear('WEAPON_DECISIVE', 'REDUCE_ARMOR', 'WEAPON_DEFENDING', 'REDUCE_ARMOR')
        self.assertEqual(self._title(self._rule([self._row('t', plain)])['t']),
                         ('tank-crusher', 'Crusher on an ice staff that is not Infused'))
        infused = self._gear('WEAPON_DECISIVE', 'REDUCE_ARMOR', 'WEAPON_INFUSED', 'REDUCE_ARMOR')
        found = self._rule([self._row('t', infused)])
        self.assertEqual(self._title(found['t']), ('tank-crusher-weapon',
                                                   'Suboptimal: Infused Crusher on the sword, not the ice staff'))
        self.assertIn("from their Infused Sword (front bar), so the group has it", found['t']['detail'])

    @staticmethod
    def _title(finding):
        return finding['rule'], finding['title']

    def test_another_tank_or_a_healer_bringing_crusher_covers_it(self):
        bare = self._gear('WEAPON_DECISIVE', 'ABSORB_MAGICKA')
        crusher = {'MAIN_HAND': _weapon('MAIN_HAND', 'inferno', 'WEAPON_INFUSED', 'REDUCE_ARMOR')}
        plain = {'MAIN_HAND': _weapon('MAIN_HAND', 'inferno', 'WEAPON_DECISIVE', 'REDUCE_ARMOR')}
        # The other tank's Crusher, on their gear (a target carries one
        # Crusher at a time, so theirs may never show) or applied
        self.assertEqual(self._rule([self._row('t1', bare), self._row('t2', self._gear())]), {})
        self.assertEqual(self._rule([self._row('t1', bare), self._row('t2', bare, applied=True)]), {})
        # A healer's, even a plain glyph on another weapon
        self.assertEqual(self._rule([self._row('t', bare), self._row('h', plain, role='H')]), {})
        self.assertEqual(self._rule([self._row('t', bare), self._row('h', role='H', applied=True)]), {})
        # A tank with Crusher of their own, not Infused on the staff, is
        # covered only by Infused Crusher: worn, or applied from a weapon
        # the gear line does not show
        decisive = self._gear('WEAPON_DECISIVE')
        self.assertEqual(self._rule([self._row('t', decisive), self._row('h', crusher, role='H')]), {})
        self.assertEqual(self._rule([self._row('t', decisive), self._row('h', role='H', applied=True)]), {})
        self.assertEqual(list(self._rule([self._row('t', decisive), self._row('h', plain, role='H')])), ['t'])
        self.assertEqual(list(self._rule([self._row('t', decisive),
                                          self._row('h', plain, role='H', applied=True)])), ['t'])
        # Five pieces of Torug's Pact behind another trait are as strong
        # (2,351): the maintainer's decision, as the group rules judge it
        torugs = {**plain, **{slot: _item(slot, set_id='75') for slot in ('HEAD', 'CHEST', 'LEGS', 'HAND', 'FEET')}}
        self.assertEqual(self._rule([self._row('t', decisive), self._row('h', torugs, role='H')]), {})
        # So two tanks each with Crusher on a Decisive staff are both flagged
        found = self._rule([self._row('t1', decisive), self._row('t2', decisive, applied=True)])
        self.assertEqual({key: self._title(finding) for key, finding in found.items()},
                         dict.fromkeys(['t1', 't2'], ('tank-crusher', 'Crusher on an ice staff that is not Infused')))
        # A tank whose Crusher is on their sword covers a bare one, and gets
        # the note unless another brings Infused Crusher
        sword = self._gear('WEAPON_DECISIVE', 'ABSORB_MAGICKA', 'WEAPON_INFUSED', 'REDUCE_ARMOR')
        self.assertEqual(self._rule([self._row('t1', bare), self._row('t2', sword)]).keys(), {'t2'})
        self.assertEqual(self._rule([self._row('t', sword), self._row('h', plain, role='H')]).keys(), {'t'})
        # It covers the Suboptimal note too: the tank's own Crusher is then not the group's
        note = self._gear('WEAPON_DECISIVE', 'ABSORB_MAGICKA', 'WEAPON_INFUSED', 'REDUCE_ARMOR')
        self.assertEqual(self._rule([self._row('t1', note), self._row('t2', self._gear())]), {})
        # Not a damage dealer's, as the maintainer worded it, nor a stranger's,
        # nor a player read as a tank who never taunted
        self.assertEqual(list(self._rule([self._row('t', bare),
                                          self._row('d', crusher, role='D', applied=True)])), ['t'])
        self.assertEqual(list(self._rule([self._row('t', bare),
                                          self._row('h', crusher, role='H', member=False)])), ['t'])
        self.assertEqual(list(self._rule([self._row('t', bare),
                                          self._row('x', crusher, tank=False)])), ['t'])
        # Both tanks bare: both flagged
        self.assertEqual(sorted(self._rule([self._row('t1', bare), self._row('t2', bare)])),
                         ['t1', 't2'])

    def test_the_gates(self):
        bare = self._gear('WEAPON_DECISIVE', 'ABSORB_MAGICKA')
        rows = [self._row('t', bare), self._row('d', role='D')]
        self.assertEqual(list(self._rule(rows, build_issues.TANK_CRUSHER_MIN_S)), ['t'])
        self.assertEqual(self._rule(rows, build_issues.TANK_CRUSHER_MIN_S - 0.1), {})  # too short
        self.assertEqual(self._rule(rows, members=5).keys(), {'t'})
        self.assertEqual(self._rule(rows, members=4), {})  # a small group
        # Players outside the group do not make it large
        strangers = [self._row(f's{i}', role='D', member=False) for i in range(3)]
        self.assertEqual(self._rule(rows + strangers, members=4), {})
        self.assertEqual(self._rule(rows, kept_by_target=True), {})  # the Trial dummy
        # Not a tank, not of the group, no build in the log, or no ice staff
        self.assertEqual(self._rule([self._row('t', bare, tank=False)]), {})
        self.assertEqual(self._rule([self._row('t', bare, member=False)]), {})
        self.assertEqual(self._rule([self._row('t', bare, judged=False)]), {})
        sword_and_board = {k: v for k, v in bare.items() if k != 'BACKUP_MAIN'}
        self.assertEqual(self._rule([self._row('t', sword_and_board)]), {})

    def test_every_finding_is_one_the_group_finding_defers_to(self):
        """The group's 'Crusher, but not from an Infused weapon' stays quiet
        when it would name only tanks with one of these on their row
        (group_issues.TANK_CRUSHER_RULES): no rule id this rule gives may be
        missing there."""
        from group_issues import TANK_CRUSHER_RULES
        gears = [self._gear('WEAPON_DECISIVE', 'ABSORB_MAGICKA'),  # no Crusher on the staff
                 self._gear('WEAPON_DECISIVE'),  # Crusher on a staff not Infused
                 self._gear('WEAPON_DECISIVE', 'ABSORB_MAGICKA', 'WEAPON_INFUSED', 'REDUCE_ARMOR')]
        rules = {self._rule([self._row('t', gear)])['t']['rule'] for gear in gears}
        self.assertEqual(rules, {'tank-crusher', 'tank-crusher-weapon'})
        self.assertLessEqual(rules, TANK_CRUSHER_RULES)


class TestFood(unittest.TestCase):
    TABLE = {'61257': {'kind': 'food', 'type': 'MAX_HEALTH_MAGICKA'},
             '84731': {'kind': 'drink', 'type': 'MAX_HEALTH_MAGICKA_REGEN_MAGICKA'},
             '84732': {'kind': 'drink', 'type': 'REGEN_HEALTH'}}
    NAMES = {'61257': 'Grilled Vegetables', '84731': "Witchmother's Potent Brew",
             '84732': 'Increase Health Regen'}
    FOOD = {'id': '61257', 'name': 'Grilled Vegetables', 'kind': 'food'}

    def test_none_at_combat_start(self):
        found = food_findings(None, None, 10000)
        self.assertEqual([(f['rule'], f['title']) for f in found],
                         [('no-food', 'No food or drink at combat start')])
        self.assertEqual(set(found[0]), {'rule', 'title', 'detail', 'set', 'skill'})
        self.assertIn('LibFoodDrinkBuff', found[0]['detail'])
        self.assertNotIn('They ate', found[0]['detail'])

    def test_a_meal_eaten_during_the_fight_is_noted(self):
        # The drink's three effects are up now; the consumable itself names the note
        state = {'up': {'84731', '84732'}, 'empty_since': None, 'ate': 75000}
        found = food_findings(None, state, 10000, self.NAMES.get, self.TABLE)
        self.assertEqual([f['rule'] for f in found], ['no-food'])
        self.assertTrue(found[0]['detail'].endswith("They ate Witchmother's Potent Brew at 1m05."),
                        found[0]['detail'])
        unknown = {'up': {'1'}, 'empty_since': None, 'ate': 10000}
        found = food_findings(None, unknown, 10000, self.NAMES.get, self.TABLE)
        self.assertTrue(found[0]['detail'].endswith('They ate a meal at 0s.'))
        # A meal eaten and gone again before the end is still named, from the ids seen
        gone = {'up': set(), 'seen': {'61257'}, 'empty_since': 50000, 'ate': 20000}
        found = food_findings(None, gone, 10000, self.NAMES.get, self.TABLE)
        self.assertTrue(found[0]['detail'].endswith('They ate Grilled Vegetables at 10s.'))

    def test_food_present_and_kept_is_clean(self):
        self.assertEqual(food_findings(self.FOOD, None, 10000), [])
        self.assertEqual(food_findings(self.FOOD, {'up': {'61257'}, 'empty_since': None,
                                                   'ate': None}, 10000), [])

    def test_food_that_ran_out(self):
        found = food_findings(self.FOOD, {'up': set(), 'empty_since': 130000, 'ate': None}, 10000)
        self.assertEqual([(f['rule'], f['title']) for f in found],
                         [('food-ran-out', 'Grilled Vegetables ran out 2m into the fight')])
        self.assertIn('faded at 2m and nothing was eaten', found[0]['detail'])
        drink = {'id': '84731', 'name': '', 'kind': 'drink'}
        found = food_findings(drink, {'up': set(), 'empty_since': 15500, 'ate': None}, 10000)
        self.assertEqual(found[0]['title'], 'drink ran out 5s into the fight')
        # A fight cut in two lists no food on its second line, though the
        # record saw the first half's food fade: still ran out, named from
        # the ids the record saw (the drink's three effects name the brew)
        state = {'up': set(), 'seen': {'84731', '84732'}, 'empty_since': 40000, 'ate': None}
        found = food_findings(None, state, 10000, self.NAMES.get, self.TABLE)
        self.assertEqual([(f['rule'], f['title']) for f in found],
                         [('food-ran-out', "Witchmother's Potent Brew ran out 30s into the fight")])
        # ... unless the meal was one eaten during the fight: no food at the start is the fact
        state = {'up': set(), 'seen': {'61257'}, 'empty_since': 40000, 'ate': 20000}
        found = food_findings(None, state, 10000, self.NAMES.get, self.TABLE)
        self.assertEqual([f['rule'] for f in found], ['no-food'])


class TestOakensoulRing(unittest.TestCase):
    """Issue #573: Oakensoul Ring forbids swapping weapons, so the five
    rules on a bar judge only the one in use, whichever it is."""

    RULES = ('nirnhoned-off-hand', 'duplicate-glyph', 'wrong-weapon', 'arena-weapon-skill',
             'elemental-drain')
    HANDS = {'front': ('MAIN_HAND', 'OFF_HAND'), 'back': ('BACKUP_MAIN', 'BACKUP_OFF')}
    OTHER = {'front': 'back', 'back': 'front'}

    def _judged(self, rule, bar, ring=True, **kw):
        """The findings on two daggers a bar whose only mistake is *rule*'s,
        on *bar*."""
        gear = _body()
        if ring:
            gear['RING1'] = _item('RING1', 'j', 'JEWELRY_ARCANE', OAKENSOUL_SET_ID, 'MAGICKA')
        for main, off in self.HANDS.values():
            gear[main] = _weapon(main)
            gear[off] = _weapon(off, enchant='POISONED_WEAPON')
        main, off = self.HANDS[bar]
        skills = [_slot('1', 'Class Skill')]
        if rule == 'nirnhoned-off-hand':
            gear[off] = _weapon(off, trait='WEAPON_NIRNHONED', enchant='POISONED_WEAPON')
        elif rule == 'duplicate-glyph':
            gear[off] = _weapon(off)
        elif rule == 'wrong-weapon':
            skills = [_slot('38788', 'Stampede')]
        elif rule == 'arena-weapon-skill':  # Cruel Flurry without Flurry
            gear[main] = _weapon(main, set_id='371')
            gear[off] = _weapon(off, enchant='POISONED_WEAPON', set_id='371')
        elif rule == 'elemental-drain':
            gear[main] = _weapon(main, 'inferno')
            del gear[off]
            skills = [_slot('39095', 'Elemental Drain')]
        front, back = (skills, []) if bar == 'front' else ([], skills)
        return _findings(gear, front, back, **kw)

    def test_a_mistake_on_the_bar_not_in_use_is_no_issue(self):
        for rule in self.RULES:
            for used, unused in self.OTHER.items():
                with self.subTest(rule=rule, player_on=used):
                    self.assertEqual(self._judged(rule, unused, oakensoul_bar=used), [])

    def test_a_mistake_on_the_bar_in_use_is_one(self):
        for rule in self.RULES:
            for used in self.HANDS:
                with self.subTest(rule=rule, player_on=used):
                    found = self._judged(rule, used, oakensoul_bar=used)
                    self.assertEqual(_rules(found), [rule])
                    self.assertIn(f'{used} bar', found[0]['title'])

    def test_the_front_bar_is_judged_until_a_cast_has_told(self):
        for rule in self.RULES:
            with self.subTest(rule=rule):
                self.assertEqual(_rules(self._judged(rule, 'front')), [rule])
                self.assertEqual(self._judged(rule, 'back'), [])

    def test_without_the_ring_both_bars_are_judged(self):
        for rule in self.RULES:
            for bar, other in self.OTHER.items():
                with self.subTest(rule=rule, bar=bar):
                    self.assertEqual(_rules(self._judged(rule, bar, ring=False)), [rule])
                    # A bar left over from the ring says nothing
                    self.assertEqual(_rules(self._judged(rule, bar, ring=False,
                                                         oakensoul_bar=other)), [rule])

    def test_an_arena_set_on_both_bars_gets_no_bonus_on_the_one_not_in_use(self):
        """The skill sits on the other bar beside its own copy of the set,
        which without the ring gives it the bonus there."""
        gear = _body()
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'inferno', set_id='373')
        gear['BACKUP_MAIN'] = _weapon('BACKUP_MAIN', 'ice', set_id='373')
        bars = [_slot('39089')], [_slot('39012', 'Blockade of Fire')]
        found = _findings(gear, *bars)
        self.assertEqual(_rules(found), ['arena-weapon-skill'])
        self.assertIn('gives it the bonus there', found[0]['detail'])
        gear['RING1'] = _item('RING1', 'j', 'JEWELRY_ARCANE', OAKENSOUL_SET_ID, 'MAGICKA')
        found = _findings(gear, *bars, oakensoul_bar='front')
        self.assertEqual(_rules(found), ['arena-weapon-skill'])
        self.assertIn('; Blockade of Fire is on the back bar, where the set is not active. '
                      "As slotted, the set's two-piece bonus does nothing.", found[0]['detail'])


    def _tank(self, front=(), back=(), more=None, bar=None, ring=True, **kw):
        """A player who reads as a tank, two daggers and a fire staff."""
        gear = _body('mmmmmmm')
        gear.update({'MAIN_HAND': _weapon('MAIN_HAND'),
                     'OFF_HAND': _weapon('OFF_HAND', enchant='POISONED_WEAPON'),
                     'BACKUP_MAIN': _weapon('BACKUP_MAIN', 'inferno', enchant='BERSERKER'), **(more or {})})
        if ring:
            gear['RING1'] = _item('RING1', 'j', 'JEWELRY_ARCANE', OAKENSOUL_SET_ID)
        return _findings(gear, front or [_slot('1')], back or [_slot('1')], role='T', oakensoul_bar=bar, **kw)

    def test_a_tank_with_no_taunt_is_told_of_the_bar_in_use(self):
        """Issue #584: a taunt, a pull or a shield on the bar the ring keeps
        them from is none, and the text names the one they use."""
        shields = {'front': {'OFF_HAND': _item('OFF_HAND', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')},
                   'back': {'BACKUP_MAIN': _weapon('BACKUP_MAIN', enchant='BERSERKER'),
                            'BACKUP_OFF': _item('BACKUP_OFF', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')}}
        for bar, other in (('front', 'back'), ('back', 'front')):
            for skill in (_slot('38250', 'Pierce Armor'), _slot('20492', 'Chains of Flame')):
                with self.subTest(bar=bar, skill=skill['name']):
                    there = {other: [skill]}
                    [finding] = self._tank(more=shields[bar], bar=bar, damage_ratio=0.1, **there)
                    self.assertEqual((finding['rule'], finding['title']),
                                     ('tank-no-taunt', f'Tank with no taunt or pull on the {bar} bar'))
                    self.assertIn('they hold a shield', finding['detail'])
                    self.assertIn(f'the {bar} bar, the one Oakensoul Ring keeps them on, holds no taunt',
                                  finding['detail'])
                    self.assertNotIn('neither', finding['detail'])
                    self.assertEqual(self._tank(more=shields[bar], bar=bar, damage_ratio=0.1, **{bar: [skill]}), [])
            # The shield on the other bar is no tank's gear
            self.assertEqual(self._tank(more=shields[other], bar=bar, damage_ratio=0.1), [])
        # Without the ring, as it was
        [finding] = self._tank(more=shields['front'], ring=False, damage_ratio=0.1)
        self.assertEqual(finding['title'], 'Tank with no taunt or pull on either bar')
        self.assertIn('neither bar holds a taunt', finding['detail'])

    def test_the_sentences_of_the_two_rules_on_a_tank(self):
        """Whole, for both bars and for the one in use: told by a cast, or
        taken for it until one tells."""
        taunt = ('taunt (Puncture, Inner Fire or Runic Jolt and their morphs, Destructive Clench on an ice staff, '
                 'a scribed skill with the Taunt focus)')
        pull = ('pull (Chains of Flame and its morphs, Silver Leash, Frozen Gate and its morphs, a scribed skill '
                'with the Pull focus)')
        kept = 'the front bar, the one Oakensoul Ring keeps them on, holds'
        taken = ('the front bar, taken for the one Oakensoul Ring keeps them on until a cast shows which it is, '
                 'holds')
        weapons = 'no one-hand weapon and shield and no ice staff'
        shield = {'OFF_HAND': _item('OFF_HAND', 'shield', 'ARMOR_STURDY', '0', 'HEALTH')}
        rules = ({'more': shield, 'damage_ratio': 0.1},
                 {'group': 2, 'health_largest': True, 'damage_ratio': 1.2})
        for ring, bar, fault, question in (
                (False, None, f'neither bar holds a {taunt} or a {pull}',
                 f'neither bar holds a {taunt} or a {pull}, neither holds a one-hand weapon and shield or an ice staff'),
                (True, 'front', f'{kept} no {taunt} and no {pull}', f'{kept} no {taunt}, no {pull}, {weapons}'),
                (True, None, f'{taken} no {taunt} and no {pull}', f'{taken} no {taunt}, no {pull}, {weapons}')):
            for kw, missing in zip(rules, (fault, question)):
                with self.subTest(ring=ring, bar=bar, rule=len(kw)):
                    [finding] = self._tank(ring=ring, bar=bar, **kw)
                    self.assertIn(f'. Yet {missing}, and no taunt of theirs was logged this session', finding['detail'])

    def test_is_this_a_tank_asks_about_the_bar_in_use(self):
        staff = {'BACKUP_MAIN': _weapon('BACKUP_MAIN', 'resto', enchant='BERSERKER')}
        ice = {'BACKUP_MAIN': _weapon('BACKUP_MAIN', 'ice', enchant='BERSERKER')}
        asked = {'group': 2, 'health_largest': True, 'damage_ratio': 1.2}
        [finding] = self._tank(back=[_slot('38250')], more=ice, bar='front', **asked)
        self.assertEqual((finding['rule'], finding['title']), (
            'tank-in-doubt', 'Is this a tank? No taunt, pull, shield or ice staff on the front bar'))
        self.assertIn('the front bar, the one Oakensoul Ring keeps them on, holds no taunt', finding['detail'])
        self.assertIn('no one-hand weapon and shield and no ice staff', finding['detail'])
        self.assertNotIn('either', finding['detail'])
        self.assertEqual(self._tank(more=ice, bar='back', **asked), [])
        # A weapon the table does not know could be an ice staff, if in use
        newer = {'BACKUP_MAIN': _weapon('BACKUP_MAIN', 'newer', enchant='BERSERKER')}
        self.assertEqual([len(self._tank(more=newer, bar=bar, **asked)) for bar in ('front', 'back')], [1, 0])
        # A restoration staff speaks for a healer when it is in use
        for bar, healer in (('front', False), ('back', True)):
            [finding] = self._tank(more=staff, bar=bar, **asked)
            self.assertEqual('A restoration staff is on a bar' in finding['detail'], healer)
        # A bar the log did not hold cannot be said to have no taunt on it
        self.assertEqual([f['rule'] for f in _findings(
            {**_body(), 'RING1': _item('RING1', 'j', 'JEWELRY_ARCANE', OAKENSOUL_SET_ID)}, [], [_slot('1')],
            role='T', oakensoul_bar='front', **asked)], [])


class TestTracker(unittest.TestCase):

    def test_a_long_fight_without_the_proc_is_a_finding(self):
        tracker = BuildIssueTracker()
        tracker.note_fight('p1', 1000, 90.0, {'232'}, set())
        findings = tracker.findings('p1', {'232'})
        self.assertEqual([f['title'] for f in findings],
                         ['Roar of Alkosh never fired in 1 fight of a minute or more'])
        self.assertIn('activates a synergy', findings[0]['detail'])
        self.assertEqual(findings[0]['set'], 'Roar of Alkosh')
        tracker.note_fight('p1', 200000, LONG_FIGHT_S, {'232'}, set())
        self.assertEqual(tracker.findings('p1', {'232'})[0]['title'],
                         'Roar of Alkosh never fired in 2 fights of a minute or more')
        # Another player, and a set not worn this fight, are not reported
        self.assertEqual(tracker.findings('p2', {'232'}), [])
        self.assertEqual(tracker.findings('p1', set()), [])

    def test_short_fights_do_not_count_and_one_fire_clears_the_session(self):
        tracker = BuildIssueTracker()
        tracker.note_fight('p1', 1000, 20.0, {'496'}, set())
        self.assertEqual(tracker.findings('p1', {'496'}), [])
        tracker.note_fight('p1', 50000, 15.0, {'496'}, {'496'})
        tracker.note_fight('p1', 90000, 120.0, {'496'}, set())
        self.assertEqual(tracker.findings('p1', {'496'}), [])
        self.assertEqual(tracker.long_fights('p1', '496'), (1, True))

    def test_a_fight_cut_in_two_counts_once_and_reset_forgets(self):
        tracker = BuildIssueTracker()
        tracker.note_fight('p1', 1000, 30.0, {'497'}, set())
        tracker.note_fight('p1', 1000, 70.0, {'497'}, set())  # the same fight, republished
        self.assertEqual(tracker.long_fights('p1', '497'), (1, False))
        self.assertEqual(tracker.findings('p1', {'497'})[0]['title'],
                         'Perfected Roaring Opportunist never fired in 1 fight of a minute or more')
        self.assertIn('fully charged heavy attack', tracker.findings('p1', {'497'})[0]['detail'])
        tracker.note_taunt('p1')
        self.assertTrue(tracker.has_taunted('p1'))
        tracker.reset()
        self.assertEqual(tracker.findings('p1', {'497'}), [])
        self.assertFalse(tracker.has_taunted('p1'))

    def test_the_bar_a_ring_wearer_uses_is_kept_until_the_ring_is_off(self):
        """Issue #573."""
        tracker = BuildIssueTracker()
        self.assertIsNone(tracker.oakensoul_bar('p1'))
        tracker.note_oakensoul_bar('p1', 'back')
        self.assertEqual(tracker.oakensoul_bar('p1'), 'back')
        self.assertIsNone(tracker.oakensoul_bar('p2'))
        tracker.note_oakensoul_bar('p1', None)  # a fight whose casts tell nothing
        self.assertEqual(tracker.oakensoul_bar('p1'), 'back')
        tracker.note_oakensoul_bar('p1', 'front')
        self.assertEqual(tracker.oakensoul_bar('p1'), 'front')
        # The bar can change only with the ring off, so gear without it forgets
        tracker.note_oakensoul_bar('p2', 'back')
        tracker.forget_oakensoul_bar('p1')
        tracker.forget_oakensoul_bar('p3')  # none to forget
        self.assertEqual(tracker.oakensoul_bar('p2'), 'back')
        self.assertIsNone(tracker.oakensoul_bar('p1'))

    def test_the_bar_goes_with_the_session_and_with_a_unit_id_handed_on(self):
        tracker = BuildIssueTracker()
        for key in ('p1', 'unit:7'):
            tracker.note_oakensoul_bar(key, 'back')
        tracker.retire_players('unit:')
        self.assertIsNone(tracker.oakensoul_bar('unit:7'))
        self.assertEqual(tracker.oakensoul_bar('p1'), 'back')
        tracker.reset()
        self.assertIsNone(tracker.oakensoul_bar('p1'))

    def test_worn_and_fired_sets(self):
        gear = _body('mmmmmmm', set_id='232')
        for slot in ('NECK', 'RING1', 'RING2', 'HAND', 'WAIST'):
            gear[slot] = _item(slot, 'm', set_id='0')
        self.assertEqual(worn_proc_sets(gear), {'232'})
        gear['FEET'] = _item('FEET', 'm', set_id='0')  # four pieces
        self.assertEqual(worn_proc_sets(gear), set())
        gear['MAIN_HAND'] = _weapon('MAIN_HAND', 'inferno', set_id='232')  # a two-hander is two
        self.assertEqual(worn_proc_sets(gear), {'232'})
        self.assertEqual(fired_proc_sets({'232', '496'}, {'76667', '1'}), {'232'})
        self.assertEqual(fired_proc_sets({'232', '496'}, {'135923'}), {'496'})
        self.assertEqual(fired_proc_sets({'232'}, []), set())
        self.assertTrue({'76667', '75751', '135923', '252048'} <= PROC_EFFECT_IDS)
        # War Machine and Master Architect write Major Slayer 93109 too, so it
        # does not show a Roaring Opportunist firing
        self.assertNotIn('93109', PROC_EFFECT_IDS)
        self.assertEqual(fired_proc_sets({'496', '497'}, {'93109', '93442'}), set())
        self.assertEqual(set(PROC_SETS), {'232', '496', '497', '845'})
        # A mythic is the set at one piece (Huntsman's Warmask on the head)
        helmet = _body()
        helmet['HEAD'] = _item('HEAD', 'm', set_id='845')
        self.assertEqual(worn_proc_sets(helmet), {'845'})
        self.assertEqual(fired_proc_sets({'845'}, {'252048'}), {'845'})
        self.assertEqual(fired_proc_sets({'845'}, {'76667'}), set())

    def test_the_warmask_finding_names_the_mark(self):
        tracker = BuildIssueTracker()
        tracker.note_fight('p', 10000, 90.0, {'845'}, set())
        found = tracker.findings('p', {'845'})
        self.assertEqual([f['title'] for f in found],
                         ["Huntsman's Warmask never fired in 1 fight of a minute or more"])
        self.assertIn("The mark of Huntsman's Warmask fires when the wearer deals damage with a bash "
                      "or a fully charged heavy attack; this player's Mark of Hircine never appeared",
                      found[0]['detail'])
        self.assertEqual(found[0]['set'], "Huntsman's Warmask")
        tracker.note_fight('p', 200000, 90.0, {'845'}, {'845'})
        self.assertEqual(tracker.findings('p', {'845'}), [])


# ---- the engine ----

EPOCH = 1759600000000
BOSS = '70,105634/105634,0/0,0/0,0/0,0/0,0,0.4081,0.5662,0.0256'


def _unit(unit_id, health=22762, magicka=26657, stamina=13021):
    return (f'{unit_id},{health}/{health},{magicka}/{magicka},{stamina}/{stamina},'
            f'500/500,1000/1000,0,0.2696,0.5942,5.5492')


def _hit(ts, unit_id, damage=1000, **pools):
    return (f'{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,{damage},0,4021667,12345,'
            f'{_unit(unit_id, **pools)},{BOSS}')


def _cast(ts, unit_id, **pools):
    """A BEGIN_CAST, which is where the engine reads a player's pools."""
    return f'{ts},BEGIN_CAST,0,F,4021667,12345,{_unit(unit_id, **pools)},{BOSS}'


def _gained(ts, unit_id, ability_id):
    return f'{ts},EFFECT_CHANGED,GAINED,1,4021668,{ability_id},{_unit(unit_id)},{BOSS}'


def _self_effect(ts, unit_id, change, ability_id):
    """An effect on the player themselves: the log writes '*' for the target."""
    return f'{ts},EFFECT_CHANGED,{change},1,4021668,{ability_id},{_unit(unit_id)},*'


def _taunt(ts, unit_id):
    return f'{ts},COMBAT_EVENT,TAUNTED,GENERIC,0,0,0,4021669,38254,{_unit(unit_id)},{BOSS}'


def _gear(items):
    return '[' + ','.join('[' + ','.join(item) + ']' for item in items) + ']'


# Two daggers, the off hand Nirnhoned; a stamina DPS
NIRN_GEAR = _gear([
    _item('HEAD', '95044', set_id='270'), _item('CHEST', '210250', set_id='781'),
    _weapon('MAIN_HAND', '200834', 'WEAPON_PRECISE', 'POISONED_WEAPON', '726'),
    _weapon('OFF_HAND', '200834', 'WEAPON_NIRNHONED', 'FIERY_WEAPON', '726'),
    _weapon('BACKUP_MAIN', '133257', 'WEAPON_INFUSED', 'BERSERKER', '0'),
])
# Five pieces of Roar of Alkosh on the body, two staves
ALKOSH_GEAR = _gear([
    _item(slot, '95044', set_id='232') for slot in ('HEAD', 'SHOULDERS', 'CHEST', 'LEGS', 'FEET')
] + [_weapon('MAIN_HAND', '133257', 'WEAPON_INFUSED', 'FIERY_WEAPON', '0'),
     _weapon('BACKUP_MAIN', '187194', 'WEAPON_INFUSED', 'BERSERKER', '0')])


def _heavy_ids(count=5):
    """Item ids the bundled weight table lists as heavy (95044 and 210250,
    used above, are medium)."""
    import json

    from ability_icons import bundle_root
    table = json.loads(bundle_root().joinpath('data', 'items', 'armor_weights.json')
                       .read_text(encoding='utf-8'))
    return tuple(str(i) for i in (table.get('heavy') or [])[:count])


def _heavy_nirn_gear():
    """NIRN_GEAR's weapons under five heavy pieces: nothing that holds a
    boss, and a tank's armor. '' when the bundled weight table is missing."""
    heavy_ids = _heavy_ids()
    if len(heavy_ids) < 5:
        return ''
    return _gear([_item(slot, item_id, 'ARMOR_STURDY', '0', 'HEALTH')
                  for slot, item_id in zip(('HEAD', 'SHOULDERS', 'CHEST', 'LEGS', 'FEET'), heavy_ids)]
                 + [_weapon('MAIN_HAND', '200834', 'WEAPON_PRECISE', 'POISONED_WEAPON', '726'),
                    _weapon('OFF_HAND', '200834', 'WEAPON_NIRNHONED', 'FIERY_WEAPON', '726'),
                    _weapon('BACKUP_MAIN', '133257', 'WEAPON_INFUSED', 'BERSERKER', '0')])


def _session(*fights, zone='"Scalecaller Peak",VETERAN'):
    lines = [
        f'1000,BEGIN_LOG,{EPOCH},15,"NA Megaserver","en","eso.live.12.1"',
        f'1000,ZONE_CHANGED,1055,{zone}',
        '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Stabby","@nirn",1001,50,3224,0,PLAYER_ALLY,T',
        '2000,UNIT_ADDED,2,PLAYER,F,2,0,F,1,7,"Roaring","@alkosh",1002,50,1962,0,PLAYER_ALLY,T',
        '2500,UNIT_ADDED,70,MONSTER,F,0,105634,T,0,0,"Test Boss","",0,50,160,0,HOSTILE,F',
        '2600,ABILITY_INFO,12345,"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
        '2600,ABILITY_INFO,38788,"Stampede","/esoui/art/icons/ability_2handed_005.dds",F,F',
        '2600,ABILITY_INFO,76667,"Roar of Alkosh","/esoui/art/icons/ability_alkosh.dds",T,T',
        '2600,ABILITY_INFO,61257,"Increase Max Health & Magicka","/esoui/art/icons/crafting_cooking_grilled_vegetables.dds",T,T',
        '2600,ABILITY_INFO,84731,"Witchmother\'s Potent Brew","/esoui/art/icons/event_halloween_2016_iron_cup_bones.dds",T,T',
        '2600,ABILITY_INFO,84732,"Increase Health Regen","/esoui/art/icons/store_magickafood_001.dds",T,T',
        '2600,ABILITY_INFO,84733,"Increase Health Regen","/esoui/art/icons/store_magickafood_001.dds",T,T',
    ]
    for fight in fights:
        lines.extend(fight)
    return lines


# Both players' lines list a food (61257), so the food rules stay quiet
# unless a test says otherwise
FED = '[61257],[1]'


def _fight(begin, end, alkosh_fires=False, player1_bars='[12345],[38788]'):
    lines = [f'{begin},BEGIN_COMBAT',
             f'{begin + 1},PLAYER_INFO,1,{FED},{NIRN_GEAR},{player1_bars}',
             f'{begin + 1},PLAYER_INFO,2,{FED},{ALKOSH_GEAR},[12345],[12345]',
             _cast(begin + 900, 1, stamina=30000),
             _hit(begin + 1000, 1, 90000, stamina=30000),
             _cast(begin + 1900, 2),
             _hit(begin + 2000, 2, 60000)]
    if alkosh_fires:
        lines.append(_gained(begin + 3000, 2, '76667'))
    lines.append(f'{end},END_COMBAT')
    return lines


class TestEngine(unittest.TestCase):

    def _players(self, entry):
        return {p['name']: p for p in entry.players}

    def _set_buffs(self, *fights):
        return [{name: p['set_buffs'] for name, p in self._players(entry).items()}
                for entry in _fights(_session(*fights))]

    def test_a_player_has_the_set_buff_ids_they_had_up(self):
        """Issue #79: the sets' own ids of the buffs a player had up on
        anyone in the fight (set_text.SetBuffRecorder), for the 'from <set>'
        in a strip row's summary. Spell Power Cure's Major Courage is 66902,
        Roaring Opportunist's Major Slayer 135923; 76667 is a proc id the
        set-buff table does not hold."""
        fight = _fight(10000, 30000, alkosh_fires=True)
        fight[-1:-1] = [_self_effect(14000, 2, 'GAINED', '66902'),
                        _self_effect(15000, 2, 'FADED', '66902'),
                        _self_effect(16000, 2, 'GAINED', '135923'),
                        _self_effect(17000, 2, 'FADED', '135923')]
        first, second = self._set_buffs(fight, _fight(40000, 60000))
        self.assertEqual(first['@alkosh'], ['66902', '135923'])
        self.assertEqual(first['@nirn'], [])
        # Faded in the first fight: none in the next
        self.assertEqual(second['@alkosh'], [])

    def test_a_buff_gained_before_the_pull_and_still_up_counts(self):
        """Review of #220: Roaring Opportunist's Major Slayer procs at the
        end of one pack and is still up through the next pull; the row
        shows the wearer, so the set is theirs too."""
        gap = [_self_effect(35000, 2, 'GAINED', '135923'),
               _self_effect(45000, 2, 'FADED', '135923')]
        _first, second = self._set_buffs(_fight(10000, 30000), gap + _fight(40000, 60000))
        self.assertEqual(second['@alkosh'], ['135923'])

    def test_a_buff_only_refreshed_in_the_fight_counts(self):
        fight = _fight(10000, 30000)
        fight[-1:-1] = [_self_effect(15000, 2, 'UPDATED', '66902'),
                        _self_effect(16000, 2, 'FADED', '66902')]
        (first,) = self._set_buffs(fight)
        self.assertEqual(first['@alkosh'], ['66902'])

    def test_a_buff_that_faded_before_the_zones_first_pull_does_not(self):
        """Review of #220: a set buff from the zone's entrance, gone before
        the pull, is not the fight's."""
        early = [_self_effect(5000, 2, 'GAINED', '66902'),
                 _self_effect(6000, 2, 'FADED', '66902')]
        (first,) = self._set_buffs(early + _fight(10000, 30000))
        self.assertEqual(first['@alkosh'], [])

    def test_every_player_gets_the_key_and_the_structural_findings(self):
        entries = _fights(_session(_fight(10000, 30000)))
        self.assertEqual(len(entries), 1)
        players = self._players(entries[0])
        nirn = players['@nirn']['build_issues']
        self.assertEqual([f['rule'] for f in nirn], ['nirnhoned-off-hand', 'wrong-weapon'])
        self.assertEqual(nirn[0]['title'], 'Nirnhoned on the off-hand Dagger (front bar)')
        # Stampede on the back bar's lightning staff
        self.assertEqual(nirn[1]['title'], 'Stampede cannot be cast from the back bar')
        self.assertIn('a Lightning Staff', nirn[1]['detail'])
        # A 20 s fight is too short for the proc rule
        self.assertEqual(players['@alkosh']['build_issues'], [])

    def test_a_proc_set_that_never_fires_is_judged_over_the_session(self):
        # One long fight without the proc: a finding, with the fight counted
        entries = _fights(_session(_fight(10000, 100000)))
        alkosh = self._players(entries[0])['@alkosh']['build_issues']
        self.assertEqual([f['title'] for f in alkosh],
                         ['Roar of Alkosh never fired in 1 fight of a minute or more'])
        self.assertEqual(alkosh[0]['set'], 'Roar of Alkosh')
        # Two long fights, then one in which it fires: the third fight is clean
        entries = _fights(_session(_fight(10000, 100000), _fight(200000, 300000),
                                   _fight(400000, 500000, alkosh_fires=True)))
        titles = [[f['title'] for f in self._players(e)['@alkosh']['build_issues']] for e in entries]
        self.assertEqual(titles, [['Roar of Alkosh never fired in 1 fight of a minute or more'],
                                  ['Roar of Alkosh never fired in 2 fights of a minute or more'],
                                  []])
        # It fired in a short first fight: never a finding
        entries = _fights(_session(_fight(10000, 20000, alkosh_fires=True), _fight(200000, 300000)))
        self.assertEqual([self._players(e)['@alkosh']['build_issues'] for e in entries], [[], []])

    def test_a_fight_the_game_cut_in_two_counts_once(self):
        first = ['10000,BEGIN_COMBAT',
                 f'10001,PLAYER_INFO,1,{FED},{NIRN_GEAR},[12345],[12345]',
                 f'10001,PLAYER_INFO,2,{FED},{ALKOSH_GEAR},[12345],[12345]',
                 _hit(11000, 2, 60000), _hit(39000, 2, 1000), '40000,END_COMBAT']
        second = [_hit(40020, 2, 1000), '40050,BEGIN_COMBAT',
                  f'40051,PLAYER_INFO,1,{FED},{NIRN_GEAR},[12345],[12345]',
                  f'40051,PLAYER_INFO,2,{FED},{ALKOSH_GEAR},[12345],[12345]',
                  _hit(50000, 2, 1000), '90000,END_COMBAT']
        entries = _fights(_session(first + second))
        self.assertEqual(len(entries), 1)
        self.assertAlmostEqual(entries[0].duration_s, 80.0)
        alkosh = self._players(entries[0])['@alkosh']['build_issues']
        self.assertEqual([f['title'] for f in alkosh],
                         ['Roar of Alkosh never fired in 1 fight of a minute or more'])

    # Issue #573: a ring wearer with a mistake on each bar, the front bar's
    # off hand Nirnhoned and Stampede on the back bar's staff. 12345 is on
    # the front bar only, 38788 on the back bar only, 555 on both
    FRONT_ISSUE, BACK_ISSUE = ['nirnhoned-off-hand'], ['wrong-weapon']
    ON_FRONT, ON_BACK, ON_BOTH = '12345', '38788', '555'

    def _ring_fight(self, begin, end, *ability_ids, ring=True, gear=True, begun=False,
                    unit=1, bars='[12345,555],[38788,555]', enemy=True):
        """A fight of player *unit*'s in which they cast *ability_ids*;
        without *gear* their line has none, *begun* leaves BEGIN_COMBAT out,
        and without an *enemy* the combat is not listed."""
        worn = NIRN_GEAR
        if ring:
            worn = worn[:-1] + ',[' + ','.join(
                _item('RING1', '187658', 'JEWELRY_ARCANE', OAKENSOUL_SET_ID)) + ']]'
        lines = [] if begun else [f'{begin},BEGIN_COMBAT']
        lines.append(f'{begin + 1},PLAYER_INFO,{unit},{FED},{worn if gear else "[]"},{bars}')
        for n, ability_id in enumerate(ability_ids):
            at = begin + 100 + n
            lines.append(f'{at},BEGIN_CAST,0,F,{at},{ability_id},{_unit(unit, stamina=30000)},{BOSS}')
        if enemy:
            lines.append(_hit(begin + 1000, unit, 90000, stamina=30000))
        return lines + [f'{end},END_COMBAT']

    def _ring_issues(self, *fights):
        """The rules found per fight, on the one player with a build in it."""
        found = []
        on_both = [f'2600,ABILITY_INFO,{self.ON_BOTH},"On Both","/esoui/art/icons/ability_mage_065.dds",F,F']
        for entry in _fights(_session(on_both, *fights)):
            [row] = [player for player in entry.players if not player.get('no_build')]
            found.append([finding['rule'] for finding in row['build_issues']])
        return found

    def test_only_the_bar_a_ring_wearer_casts_from_is_judged(self):
        self.assertEqual(self._ring_issues(self._ring_fight(10000, 30000, self.ON_FRONT)),
                         [self.FRONT_ISSUE])
        self.assertEqual(self._ring_issues(self._ring_fight(10000, 30000, self.ON_BACK)),
                         [self.BACK_ISSUE])
        self.assertEqual(self._ring_issues(self._ring_fight(10000, 30000, self.ON_BACK, ring=False)),
                         [self.FRONT_ISSUE + self.BACK_ISSUE])

    def test_the_ring_wearers_bar_is_remembered_while_the_ring_stays_on(self):
        told = self._ring_fight(10000, 30000, self.ON_BACK)
        silent = self._ring_fight(50000, 70000, self.ON_BOTH)
        # Before any cast has told, the front bar; after one, the bar it told
        self.assertEqual(self._ring_issues(silent), [self.FRONT_ISSUE])
        self.assertEqual(self._ring_issues(told, silent), [self.BACK_ISSUE, self.BACK_ISSUE])
        # The ring off for a fight, and on again: anything may have changed,
        # and what is cast without it tells nothing
        off = self._ring_fight(50000, 70000, self.ON_BACK, ring=False)
        again = self._ring_fight(90000, 110000, self.ON_BOTH)
        self.assertEqual(self._ring_issues(told, off, again),
                         [self.BACK_ISSUE, self.FRONT_ISSUE + self.BACK_ISSUE, self.FRONT_ISSUE])
        # A line with no gear is the game holding it back, not the ring off
        withheld = self._ring_fight(50000, 70000, self.ON_BOTH, gear=False)
        self.assertEqual(self._ring_issues(told, withheld, again)[-1], self.BACK_ISSUE)

    def test_the_ring_off_in_a_combat_that_is_not_listed_forgets_the_bar(self):
        """No enemy met, so no entry, but the line showed the build."""
        told = self._ring_fight(10000, 30000, self.ON_BACK)
        silent = self._ring_fight(90000, 110000, self.ON_BOTH)
        for ring, then in ((False, self.FRONT_ISSUE), (True, self.BACK_ISSUE)):
            with self.subTest(ring=ring):
                unlisted = self._ring_fight(50000, 55000, ring=ring, enemy=False)
                self.assertEqual(self._ring_issues(told, unlisted, silent), [self.BACK_ISSUE, then])

    def test_an_anonymous_ring_wearers_line_with_no_gear_keeps_the_bar(self):
        """The log gives them no name to keep their gear by over a zone
        change, so the first line there can leave it unknown."""
        def anon(ts, unit):
            return f'{ts},UNIT_ADDED,{unit},PLAYER,F,9,0,F,1,3,"","",0,50,122,0,PLAYER_ALLY,T'
        self.assertEqual(self._ring_issues(
            [anon(3000, 8)], self._ring_fight(10000, 30000, self.ON_BACK, unit=8),
            ['40000,ZONE_CHANGED,1055,"Scalecaller Peak",VETERAN', anon(41000, 9),
             '41000,UNIT_ADDED,70,MONSTER,F,0,105634,T,0,0,"Test Boss","",0,50,160,0,HOSTILE,F'],
            self._ring_fight(50000, 70000, self.ON_BOTH, unit=9, gear=False),
            self._ring_fight(90000, 110000, self.ON_BOTH, unit=9))[-1], self.BACK_ISSUE)

    def test_each_character_of_a_ring_wearer_has_a_bar(self):
        """A player's id for the session stays the same on another
        character, who can use the other bar, also when they change in the
        middle of a fight; and the first character's bar is still known."""
        def character(ts, unit, name, character_id):
            return (f'{ts},UNIT_ADDED,{unit},PLAYER,T,1,0,F,3,4,"{name}","@nirn",{character_id},'
                    '50,3224,0,PLAYER_ALLY,T')
        told = self._ring_fight(10000, 30000, self.ON_BACK)
        second = [character(35000, 8, 'Second', 1003)]
        others = self._ring_fight(50000, 70000, self.ON_BOTH, unit=8)
        self.assertEqual(self._ring_issues(told, second, others,
                                           [character(80000, 9, 'Stabby', 1001)],
                                           self._ring_fight(90000, 110000, self.ON_BOTH, unit=9)),
                         [self.BACK_ISSUE, self.FRONT_ISSUE, self.BACK_ISSUE])
        during = told[:-1] + [character(25000, 8, 'Second', 1003)] + told[-1:]
        self.assertEqual(self._ring_issues(during, others), [self.BACK_ISSUE, self.FRONT_ISSUE])

    def test_what_a_ring_wearer_casts_as_a_werewolf_tells_nothing(self):
        """A human bar can hold a werewolf skill (58325, Hircine's
        Fortitude), which is cast from the werewolf bar all the same."""
        bars = '[12345,555,58325],[38788,555]'
        named = [f"2600,ABILITY_INFO,{ability_id},\"{name}\",\"/esoui/art/icons/ability_werewolf_004_a.dds\",F,F"
                 for ability_id, name in (('58325', "Hircine's Fortitude"), ('58855', 'Rending Claws'))]
        told = self._ring_fight(10000, 30000, self.ON_BACK, bars=bars)
        in_form = self._ring_fight(50000, 70000, '58325', '58855', bars=bars)
        silent = self._ring_fight(90000, 110000, self.ON_BOTH, bars=bars)
        self.assertEqual(self._ring_issues(named, told, in_form, silent), [self.BACK_ISSUE] * 3)
        self.assertEqual(self._ring_issues(
            named, self._ring_fight(10000, 30000, self.ON_BACK, '58325', bars=bars)), [self.BACK_ISSUE])

    def test_a_werewolf_bar_in_place_of_a_ring_wearers_bar_tells_nothing(self):
        """The bar is dropped unread, so a cast on the other one may have
        come from either, and the bar an earlier fight told is kept. A bar
        with nothing on it is known, and a cast tells the other."""
        wolf = '[32632,137156,39105,137184,39104]'
        silent = self._ring_fight(90000, 110000, self.ON_BOTH)
        for told, issue, bars in ((self.ON_FRONT, self.FRONT_ISSUE, f'{wolf},[38788,555]'),
                                  (self.ON_BACK, self.BACK_ISSUE, f'[12345,555],{wolf}')):
            with self.subTest(bars=bars):
                replaced = self._ring_fight(50000, 70000, self.ON_BOTH, bars=bars)
                # Also while the game holds the bars back, and those stay
                withheld = self._ring_fight(75000, 85000, self.ON_BOTH, bars='[],[]')
                found = self._ring_issues(self._ring_fight(10000, 30000, told),
                                          replaced, withheld, silent)
                self.assertEqual([found[0], found[-1]], [issue, issue])
        self.assertEqual(self._ring_issues(
            self._ring_fight(50000, 70000, self.ON_BOTH, bars='[],[38788,555]'), silent),
            [self.BACK_ISSUE, self.BACK_ISSUE])

    def test_a_ring_wearers_fight_the_game_cut_in_two_is_one(self):
        """The casts of both halves tell, whichever half they are in, and
        the bar they told is kept for the next fight."""
        after = self._ring_fight(90000, 110000, self.ON_BOTH)
        for halves in ((self.ON_BACK, self.ON_BOTH), (self.ON_BOTH, self.ON_BACK)):
            with self.subTest(halves=halves):
                first = self._ring_fight(10000, 40000, halves[0])
                first.insert(-1, _hit(39000, 1, 1000, stamina=30000))
                second = ([_hit(40020, 1, 1000, stamina=30000), '40050,BEGIN_COMBAT']
                          + self._ring_fight(40050, 60000, halves[1], begun=True))
                self.assertEqual(self._ring_issues(first + second, after),
                                 [self.BACK_ISSUE, self.BACK_ISSUE])

    def test_a_player_who_taunted_is_not_a_damage_dealer_in_heavy(self):
        heavy_ids = _heavy_ids()
        if len(heavy_ids) < 5:
            self.skipTest('the bundled weight table is missing')
        heavy = _gear([_item(slot, item_id, 'ARMOR_STURDY', '0', 'HEALTH')
                       for slot, item_id in zip(('HEAD', 'SHOULDERS', 'CHEST', 'LEGS', 'FEET'), heavy_ids)]
                      + [_weapon('MAIN_HAND', '200834', 'WEAPON_PRECISE', 'POISONED_WEAPON', '0')])
        def fight(begin, end, taunts):
            lines = [f'{begin},BEGIN_COMBAT',
                     f'{begin + 1},PLAYER_INFO,1,{FED},{heavy},[12345],[12345]',
                     _cast(begin + 900, 1, stamina=40000),
                     _hit(begin + 1000, 1, 90000, stamina=40000)]
            if taunts:
                lines.append(_taunt(begin + 1500, 1))
            lines.append(f'{end},END_COMBAT')
            return lines
        self.assertEqual(build_issues.heavy_pieces({'HEAD': _item('HEAD', heavy_ids[0])}), 1)
        # Stamina-dominant, never taunted: a damage dealer in five heavy
        entries = _fights(_session(fight(10000, 30000, taunts=False)))
        self.assertEqual([f['rule'] for f in self._players(entries[0])['@nirn']['build_issues']],
                         ['heavy-armor'])
        # The same build after a taunt in an earlier fight: a tank, whatever the pools say
        entries = _fights(_session(fight(10000, 30000, taunts=True), fight(50000, 70000, taunts=False)))
        self.assertEqual([self._players(e)['@nirn']['build_issues'] for e in entries], [[], []])

    def test_a_tank_with_no_taunt_or_pull_until_they_taunt(self):
        # A dagger and a shield (139, Webspinner's Brace), health the largest pool
        tank = _gear([_item('HEAD', '95044'),
                      _weapon('MAIN_HAND', '200834', 'WEAPON_DEFENDING', 'REDUCE_ARMOR', '0'),
                      _item('OFF_HAND', '139', 'ARMOR_STURDY', '0', 'HEALTH')])

        def fight(begin, end, taunts):
            lines = [f'{begin},BEGIN_COMBAT',
                     f'{begin + 1},PLAYER_INFO,1,{FED},{NIRN_GEAR},[12345],[12345]',
                     f'{begin + 1},PLAYER_INFO,2,{FED},{tank},[12345],[12345]',
                     _cast(begin + 900, 1, stamina=30000),
                     _hit(begin + 1000, 1, 90000, stamina=30000),
                     _cast(begin + 1900, 2, health=45000),
                     _hit(begin + 2000, 2, 1000, health=45000)]
            if taunts:
                lines.append(_taunt(begin + 2500, 2))
            lines.append(f'{end},END_COMBAT')
            return lines

        # Fights of 29.9 s: under TANK_BREACH_MIN_S, so the no-Major-Breach
        # rule on a taunting tank (issue #243) stays out of this one
        entries = _fights(_session(fight(10000, 39900, taunts=False)))
        player = self._players(entries[0])['@alkosh']
        self.assertEqual(player['role'], 'T')
        self.assertEqual([f['rule'] for f in player['build_issues']], ['tank-no-taunt'])
        # 1,000 of 91,000 damage between two players: 2% of an equal share
        self.assertIn('they hold a shield, and they dealt 2% of an equal share',
                      player['build_issues'][0]['detail'])
        # A taunt in the first fight clears it for the session
        entries = _fights(_session(fight(10000, 39900, taunts=True), fight(50000, 79900, taunts=False)))
        self.assertEqual([self._players(e)['@alkosh']['build_issues'] for e in entries], [[], []])

    def test_is_this_a_tank_until_they_taunt(self):
        """Health the largest pool in a group of two, five heavy pieces
        under two daggers and a lightning staff, nothing that taunts or
        pulls: a tank by the armor (issue #315), and the question, with the
        share of the damage that answers it; a taunt clears it for the
        session."""
        heavy = _heavy_nirn_gear()
        if not heavy:
            self.skipTest('the bundled weight table is missing')

        def fight(begin, end, taunts):
            lines = [f'{begin},BEGIN_COMBAT',
                     f'{begin + 1},PLAYER_INFO,1,{FED},{heavy},[12345],[12345]',
                     f'{begin + 1},PLAYER_INFO,2,{FED},{heavy},[12345],[12345]',
                     _cast(begin + 900, 1, stamina=30000),
                     _hit(begin + 1000, 1, 60000, stamina=30000),
                     _cast(begin + 1900, 2, health=32000),
                     _hit(begin + 2000, 2, 60000, health=32000)]
            if taunts:
                lines.append(_taunt(begin + 2500, 2))
            lines.append(f'{end},END_COMBAT')
            return lines

        players = self._players(_fights(_session(fight(10000, 39900, taunts=False)))[0])
        asked = players['@alkosh']
        self.assertEqual(asked['role'], 'T')
        self.assertEqual([f['rule'] for f in asked['build_issues']],
                         ['nirnhoned-off-hand', 'tank-in-doubt'])
        self.assertEqual(asked['build_issues'][1]['title'],
                         'Is this a tank? No taunt, pull, shield or ice staff')
        self.assertIn("This player reads as a tank: health is their largest pool and they "
                      "wear 5 heavy armor pieces. Yet neither bar holds",
                      asked['build_issues'][1]['detail'])
        self.assertIn("They dealt 100% of an equal share of the group's damage",
                      asked['build_issues'][1]['detail'])
        # The same build with stamina the largest pool reads as a damage
        # dealer, in heavy armor
        self.assertEqual(players['@nirn']['role'], 'D')
        self.assertEqual([f['rule'] for f in players['@nirn']['build_issues']],
                         ['nirnhoned-off-hand', 'heavy-armor'])
        entries = _fights(_session(fight(10000, 39900, taunts=True), fight(50000, 79900, taunts=False)))
        self.assertEqual([self._players(e)['@alkosh']['role'] for e in entries], ['T', 'T'])
        self.assertEqual([[f['rule'] for f in self._players(e)['@alkosh']['build_issues']]
                          for e in entries], [['nirnhoned-off-hand'], ['nirnhoned-off-hand']])

    def test_is_this_a_tank_is_asked_of_the_group_only(self):
        """The same two players, both with health the largest pool and five
        heavy pieces. Grouped, both are asked about. With the second one
        not of the logging player's group (a stranger at a world boss),
        neither is: the stranger is no member, and the logging player is
        then alone."""
        heavy = _heavy_nirn_gear()
        if not heavy:
            self.skipTest('the bundled weight table is missing')

        def session(grouped):
            lines = _session([
                '10000,BEGIN_COMBAT',
                f'10001,PLAYER_INFO,1,{FED},{heavy},[12345],[12345]',
                f'10001,PLAYER_INFO,2,{FED},{heavy},[12345],[12345]',
                _cast(10900, 1, health=32000), _hit(11000, 1, 60000, health=32000),
                _cast(11900, 2, health=32000), _hit(12000, 2, 60000, health=32000),
                '39900,END_COMBAT'])
            if not grouped:
                lines = [line.replace('PLAYER_ALLY,T', 'PLAYER_ALLY,F')
                         if ',UNIT_ADDED,2,' in line else line for line in lines]
            return lines

        def asked(lines):
            players = self._players(_fights(lines)[0])
            self.assertEqual([p['role'] for p in players.values()], ['T', 'T'])
            return {name: 'tank-in-doubt' in [f['rule'] for f in p['build_issues']]
                    for name, p in players.items()}

        self.assertEqual(asked(session(grouped=True)), {'@nirn': True, '@alkosh': True})
        self.assertEqual(asked(session(grouped=False)), {'@nirn': False, '@alkosh': False})

    def test_no_tank_applied_major_breach(self):
        """Issue #243: a taunting tank in a group fight of 30 s or more
        whose group's tanks put no Major Breach on an enemy; cleared by the
        tank's own Major Breach on the boss, and a damage dealer's named by
        role when only they applied it."""
        tank = _gear([_item('HEAD', '95044'),
                      _weapon('MAIN_HAND', '200834', 'WEAPON_DEFENDING', 'REDUCE_ARMOR', '0'),
                      _item('OFF_HAND', '139', 'ARMOR_STURDY', '0', 'HEALTH')])

        def fight(begin, end, breach_by=None):
            lines = [f'{begin},BEGIN_COMBAT',
                     f'{begin + 1},PLAYER_INFO,1,{FED},{NIRN_GEAR},[12345],[12345]',
                     f'{begin + 1},PLAYER_INFO,2,{FED},{tank},[38250],[12345]',
                     _cast(begin + 900, 1, stamina=30000),
                     _hit(begin + 1000, 1, 90000, stamina=30000),
                     _cast(begin + 1900, 2, health=45000),
                     _hit(begin + 2000, 2, 1000, health=45000),
                     _taunt(begin + 2500, 2)]
            if breach_by is not None:
                lines.append(_gained(begin + 3000, breach_by, '61743'))
            lines.append(f'{end},END_COMBAT')
            return lines

        def rules(*fights):
            return [{name: [f['rule'] for f in p['build_issues']] for name, p in self._players(e).items()}
                    for e in _fights(_session(*fights))]

        self.assertEqual(rules(fight(10000, 40000)), [{'@nirn': ['nirnhoned-off-hand'],
                                                       '@alkosh': ['no-tank-breach']}])
        self.assertEqual(rules(fight(10000, 40000, breach_by=2)), [{'@nirn': ['nirnhoned-off-hand'],
                                                                    '@alkosh': []}])
        entries = _fights(_session(fight(10000, 40000, breach_by=1)))
        finding = self._players(entries[0])['@alkosh']['build_issues'][0]
        self.assertEqual(finding['rule'], 'no-tank-breach')
        self.assertTrue(finding['detail'].endswith('; a damage dealer applied it instead.'))
        # Under 30 s: not judged
        self.assertEqual(rules(fight(10000, 39900)), [{'@nirn': ['nirnhoned-off-hand'], '@alkosh': []}])
        # Nor a fight against the Trial dummy, which keeps Major Breach on itself
        dummy = [line.replace('"Test Boss"', '"Target Iron Atronach, Trial"')
                 for line in _session(fight(10000, 40000))]
        self.assertEqual([self._players(e)['@alkosh']['build_issues'] for e in _fights(dummy)], [[]])

    def test_an_ice_staff_tank_without_infused_crusher(self):
        """Issue #317: a tank who taunts, health their largest pool, with an
        ice staff on the back bar, in a group of five; the staff's glyph
        decides the finding. The fight must be 30 s or more, five or more
        of the logging player's group (not of the fight's players), not the
        Trial dummy; the tank must be of the group (the logging player is,
        though the log writes them as not grouped with themselves), and
        Crusher the tank applied, though their gear shows none, clears it."""
        def tank(staff_trait, staff_glyph, dagger_glyph='DAMAGE_SHIELD', dagger_trait='WEAPON_DEFENDING', ring='0'):
            return _gear([_item('HEAD', '95044'), _item('RING1', '187658', 'JEWELRY_ARCANE', ring),
                          _weapon('MAIN_HAND', '200834', dagger_trait, dagger_glyph, '0'),
                          _item('OFF_HAND', '139', 'ARMOR_STURDY', '0', 'HEALTH'),
                          _weapon('BACKUP_MAIN', '187194', staff_trait, staff_glyph, '0')])

        bare = tank('WEAPON_DECISIVE', 'ABSORB_MAGICKA')

        def crusher(gear, end=40000, tank_unit=2, strangers=(), applied=False, dummy=False,
                    stranger_tank=False, bars='[38250],[12345]'):
            units = [1, 2, 3, 4, 5] + ([6] if stranger_tank else [])
            tanks = {tank_unit} | ({6} if stranger_tank else set())
            lines = ['10000,BEGIN_COMBAT']
            for unit in units:
                build = f'{gear},{bars}' if unit in tanks else f'{NIRN_GEAR},[12345],[12345]'
                lines.append(f'10001,PLAYER_INFO,{unit},{FED},{build}')
            for unit in units:
                if unit in tanks:
                    lines += [_cast(10900 + unit, unit, health=45000),
                              _hit(11000 + unit, unit, 1000, health=45000),
                              _taunt(11500 + unit, unit), _gained(12000 + unit, unit, '61743')]
                else:
                    lines += [_cast(10900 + unit, unit, stamina=30000),
                              _hit(11000 + unit, unit, 90000, stamina=30000)]
            if applied:
                lines.append(_gained(13000, tank_unit, '17906'))
            lines.append(f'{end},END_COMBAT')
            session = _session(lines)
            at = session.index(next(line for line in session if ',UNIT_ADDED,70,' in line))
            session[at:at] = [
                f'2000,UNIT_ADDED,{unit},PLAYER,F,{unit},0,F,3,4,"Member{unit}","@member{unit}",'
                f'100{unit},50,3224,0,PLAYER_ALLY,{"F" if unit in strangers or unit == 6 else "T"}'
                for unit in units if unit > 2]
            # As the game writes it: the logging player is not grouped with themselves
            session = [line.replace('PLAYER_ALLY,T', 'PLAYER_ALLY,F') if ',UNIT_ADDED,1,' in line
                       else line for line in session]
            if dummy:
                session = [line.replace('"Test Boss"', '"Target Iron Atronach, Trial"') for line in session]
            players = self._players(_fights(session)[0])
            return {name: [(f['rule'], f['title']) for f in p['build_issues']
                           if f['rule'].startswith('tank-crusher')]
                    for name, p in players.items() if p['build_issues'] or name == '@alkosh'}

        found = crusher(bare)
        self.assertEqual(found['@alkosh'], [('tank-crusher', 'No Crusher on the ice staff')])
        self.assertEqual(sum(1 for rules in found.values() if rules), 1)
        self.assertEqual(crusher(tank('WEAPON_INFUSED', 'REDUCE_ARMOR'))['@alkosh'], [])
        self.assertEqual(crusher(tank('WEAPON_DECISIVE', 'REDUCE_ARMOR'))['@alkosh'],
                         [('tank-crusher', 'Crusher on an ice staff that is not Infused')])
        self.assertEqual(crusher(tank('WEAPON_DECISIVE', 'ABSORB_MAGICKA', 'REDUCE_ARMOR'))['@alkosh'],
                         [('tank-crusher-weapon', 'Suboptimal: Crusher on the dagger, not the ice staff')])
        self.assertEqual(crusher(tank('WEAPON_DECISIVE', 'REDUCE_ARMOR', 'REDUCE_ARMOR', 'WEAPON_INFUSED'))['@alkosh'],
                         [('tank-crusher-weapon', 'Suboptimal: Infused Crusher on the dagger, not the ice staff')])
        # Under Oakensoul Ring only the glyphs of the bar in use are the
        # tank's (issue #585). They cast 12345: from the ice staff's bar,
        # from the dagger's, and as a skill on both, which tells neither
        either = [('tank-crusher-weapon', 'Suboptimal: Crusher on the dagger, not the ice staff')]
        for bars, rules in (('[38250],[12345]', [('tank-crusher', 'No Crusher on the ice staff')]),
                            ('[12345],[38250]', []), ('[12345],[12345,38250]', either)):
            for ring, expected in ((OAKENSOUL_SET_ID, rules), ('0', either)):
                with self.subTest(bars=bars, ring=ring):
                    gear = tank('WEAPON_DECISIVE', 'ABSORB_MAGICKA', 'REDUCE_ARMOR', 'WEAPON_INFUSED', ring=ring)
                    self.assertEqual(crusher(gear, bars=bars)['@alkosh'], expected)
        # Under 30 s; against the Trial dummy; or with two of the five
        # strangers, which leaves three of the group: not judged
        self.assertEqual(crusher(bare, end=39900)['@alkosh'], [])
        self.assertEqual(crusher(bare, dummy=True)['@alkosh'], [])
        self.assertEqual(crusher(bare, strangers=(4, 5))['@alkosh'], [])
        # Crusher the tank applied clears it though their gear shows none
        self.assertEqual(crusher(bare, applied=True)['@alkosh'], [])
        # The logging player as the tank is of the group; a stranger tank is not
        self.assertEqual(crusher(bare, tank_unit=1)['@nirn'],
                         [('tank-crusher', 'No Crusher on the ice staff')])
        found = crusher(bare, stranger_tank=True)
        self.assertEqual(found['@alkosh'], [('tank-crusher', 'No Crusher on the ice staff')])
        self.assertEqual(found.get('@member6', []), [])

    def test_a_warmask_wearer_who_never_marks_is_judged_like_a_proc_set(self):
        # @nirn wears the mythic on the head; the mark's GAINED has the
        # wearer as source and the boss as target
        warmask = _gear([_item('HEAD', '95044', set_id='845'),
                         _weapon('MAIN_HAND', '200834', 'WEAPON_PRECISE', 'POISONED_WEAPON', '0')])

        def fight(begin, end, marks=False):
            lines = [f'{begin},BEGIN_COMBAT',
                     f'{begin + 1},PLAYER_INFO,1,{FED},{warmask},[12345],[12345]',
                     f'{begin + 1},PLAYER_INFO,2,{FED},{ALKOSH_GEAR},[12345],[12345]',
                     _cast(begin + 900, 1, stamina=30000),
                     _hit(begin + 1000, 1, 90000, stamina=30000),
                     _cast(begin + 1900, 2), _hit(begin + 2000, 2, 60000)]
            if marks:
                lines.append(_gained(begin + 3000, 1, '252048'))
            lines.append(f'{end},END_COMBAT')
            return lines

        entries = _fights(_session(fight(10000, 100000), fight(200000, 300000, marks=True)))
        titles = [[f['title'] for f in self._players(e)['@nirn']['build_issues']] for e in entries]
        self.assertEqual(titles, [["Huntsman's Warmask never fired in 1 fight of a minute or more"],
                                  []])
        # A short fight never counts
        entries = _fights(_session(fight(10000, 30000)))
        self.assertEqual(self._players(entries[0])['@nirn']['build_issues'], [])

    def test_no_food_at_combat_start_notes_a_meal_eaten_later(self):
        def fight(effects_2, *extra):
            return ['10000,BEGIN_COMBAT',
                    f'10001,PLAYER_INFO,1,{FED},{NIRN_GEAR},[12345],[38788]',
                    f'10001,PLAYER_INFO,2,{effects_2},{ALKOSH_GEAR},[12345],[12345]',
                    _cast(10900, 1, stamina=30000), _hit(11000, 1, 90000, stamina=30000),
                    _cast(11900, 2), _hit(12000, 2, 60000), *extra, '50000,END_COMBAT']
        entries = _fights(_session(fight('[],[]')))
        players = self._players(entries[0])
        alkosh = players['@alkosh']['build_issues']
        self.assertEqual([f['rule'] for f in alkosh], ['no-food'])
        self.assertEqual(alkosh[0]['title'], 'No food or drink at combat start')
        self.assertIn('LibFoodDrinkBuff', alkosh[0]['detail'])
        self.assertNotIn('They ate', alkosh[0]['detail'])
        self.assertNotIn('no-food', [f['rule'] for f in players['@nirn']['build_issues']])
        # The same player eats 55 s in: the finding stands, and says so
        entries = _fights(_session(fight('[],[]', _self_effect(65000, 2, 'GAINED', '61257'))))
        alkosh = self._players(entries[0])['@alkosh']['build_issues']
        self.assertEqual([f['rule'] for f in alkosh], ['no-food'])
        self.assertTrue(alkosh[0]['detail'].endswith(
            'They ate Increase Max Health & Magicka at 55s.'), alkosh[0]['detail'])
        # A food effect on the boss (not a player) is nobody's meal
        entries = _fights(_session(fight('[],[]', _gained(65000, 2, '61257'))))
        alkosh = self._players(entries[0])['@alkosh']['build_issues']
        self.assertNotIn('They ate', alkosh[0]['detail'])

    def test_a_meal_that_runs_out_during_the_fight(self):
        def fight(*extra):
            return ['10000,BEGIN_COMBAT',
                    f'10001,PLAYER_INFO,1,{FED},{NIRN_GEAR},[12345],[12345]',
                    f'10001,PLAYER_INFO,2,[84731,84732,84733],[1,1,1],{ALKOSH_GEAR},[12345],[12345]',
                    _cast(10900, 1, stamina=30000), _hit(11000, 1, 90000, stamina=30000),
                    _cast(11900, 2), _hit(12000, 2, 60000), *extra, '50000,END_COMBAT']

        def food_rules(entry, name):
            return [f for f in self._players(entry)[name]['build_issues']
                    if f['rule'] in ('no-food', 'food-ran-out')]

        # @nirn's food fades 30 s in and nothing replaces it
        entries = _fights(_session(fight(_self_effect(40000, 1, 'FADED', '61257'))))
        self.assertEqual([f['title'] for f in food_rules(entries[0], '@nirn')],
                         ['Increase Max Health & Magicka ran out 30s into the fight'])
        self.assertEqual(food_rules(entries[0], '@alkosh'), [])
        # Another meal after it clears the finding
        entries = _fights(_session(fight(_self_effect(40000, 1, 'FADED', '61257'),
                                         _self_effect(45000, 1, 'GAINED', '84731'))))
        self.assertEqual(food_rules(entries[0], '@nirn'), [])
        # A drink logged as three effects is out only when all have faded
        entries = _fights(_session(fight(_self_effect(30000, 2, 'FADED', '84732'))))
        self.assertEqual(food_rules(entries[0], '@alkosh'), [])
        entries = _fights(_session(fight(_self_effect(30000, 2, 'FADED', '84732'),
                                         _self_effect(30000, 2, 'FADED', '84733'),
                                         _self_effect(45000, 2, 'FADED', '84731'))))
        self.assertEqual([f['title'] for f in food_rules(entries[0], '@alkosh')],
                         ["Witchmother's Potent Brew ran out 35s into the fight"])
        # A fight the game cut in two keeps the first half's record
        first = (fight(_self_effect(40000, 1, 'FADED', '61257'))[:-1]
                 + [_hit(40900, 1, 1000), '41000,END_COMBAT'])
        second = [_hit(41020, 1, 1000), '41050,BEGIN_COMBAT',
                  f'41051,PLAYER_INFO,1,[],[],{NIRN_GEAR},[12345],[12345]',
                  f'41051,PLAYER_INFO,2,[84731,84732,84733],[1,1,1],{ALKOSH_GEAR},[12345],[12345]',
                  _hit(45000, 1, 1000), '80000,END_COMBAT']
        entries = _fights(_session(first + second))
        self.assertEqual(len(entries), 1)
        self.assertEqual([f['title'] for f in food_rules(entries[0], '@nirn')],
                         ['Increase Max Health & Magicka ran out 30s into the fight'])

    def test_a_damage_dealer_in_a_veteran_trial_group_without_minor_slayer(self):
        # Three more players make the group large, each with the line the
        # game writes for every member as combat starts (no bars, so they
        # have no row); @nirn's sets (270, 781, 726) give no Minor Slayer,
        # @alkosh wears five of Roar of Alkosh
        more = [f'2000,UNIT_ADDED,{uid},PLAYER,F,{uid},0,F,3,4,"P{uid}","@p{uid}",100{uid},50,3224,0,PLAYER_ALLY,T'
                for uid in (3, 4, 5)]

        def session(zone):
            lines = _session(_fight(10000, 30000), zone=zone)
            lines[4:4] = more
            start = lines.index('10000,BEGIN_COMBAT') + 1
            lines[start:start] = [f'10001,PLAYER_INFO,{uid},{FED},[],[],[]' for uid in (3, 4, 5)]
            return lines

        players = self._players(_fights(session('"Sunspire",VETERAN'))[0])
        self.assertEqual([f['rule'] for f in players['@nirn']['build_issues']],
                         ['nirnhoned-off-hand', 'no-minor-slayer', 'wrong-weapon'])
        self.assertEqual(players['@nirn']['build_issues'][1]['title'],
                         'No Minor Slayer in a veteran trial group')
        self.assertEqual(players['@alkosh']['build_issues'], [])
        # The same group on normal difficulty, and the two-player group, are not judged
        players = self._players(_fights(session('"Sunspire",NORMAL'))[0])
        self.assertEqual([f['rule'] for f in players['@nirn']['build_issues']],
                         ['nirnhoned-off-hand', 'wrong-weapon'])
        players = self._players(_fights(_session(_fight(10000, 30000), zone='"Sunspire",VETERAN'))[0])
        self.assertEqual([f['rule'] for f in players['@nirn']['build_issues']],
                         ['nirnhoned-off-hand', 'wrong-weapon'])

    def test_the_shared_fixture_session_is_clean(self):
        """Clean but for the arena weapons: both real builds carry one on
        a bar whose placeholder skills hold none of its skill (the
        maintainer's Pique wore that staff without Force Shock in 89 fights
        of the split logs)."""
        for player in _fights()[0].players:
            self.assertIn('build_issues', player)
        self.assertEqual([[f['title'] for f in p['build_issues']] for p in _fights()[0].players
                          if p['name'] in ('@brainsnorkel', '@dualwield')],
                         [['Perfected Concentrated Force on the front bar without Force Shock'],
                          ['Perfected Crushing Wall on the back bar without Wall of Elements']])
        # The fixture's anonymous third player pulls without food
        self.assertEqual([[f['rule'] for f in p['build_issues']] for p in _fights()[0].players
                          if p['name'] not in ('@brainsnorkel', '@dualwield')],
                         [['no-food']])


if __name__ == '__main__':
    unittest.main()
