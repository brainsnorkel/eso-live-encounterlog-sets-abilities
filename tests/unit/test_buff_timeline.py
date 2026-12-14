#!/usr/bin/env python3
"""Unit tests for the experimental buff/debuff timeline (buff-timeline spec)."""

import unittest

from buff_timeline import (
    MERGE_GAP_MS, TRACKED_TIMELINE_EFFECTS, BuffTimelineRecorder,
    extract_effect_fields,
)


def _names(unit_id):
    return {'1': '@caster', '2': '@receiver', '70': 'Test Boss'}.get(
        unit_id, f'unit {unit_id}')


class TestRecorder(unittest.TestCase):

    def setUp(self):
        self.rec = BuffTimelineRecorder()

    def test_gained_faded_interval_with_attribution(self):
        """Spec scenario: buff gained and faded."""
        self.rec.record('GAINED', '61747', '1', '2', 10_000)  # Major Force
        self.rec.record('FADED', '61747', '1', '2', 20_000)
        snap = self.rec.snapshot_fight(0, 60_000, _names)
        force = snap['effects']['Major Force']
        self.assertEqual(force, [{'start_ms': 10_000, 'end_ms': 20_000,
                                  'source': '@caster', 'target': '@receiver'}])
        self.assertEqual(snap['duration_ms'], 60_000)

    def test_the_rows_on_the_boss_leave_the_adds_out(self):
        """Issue #422: in a fight with a boss, a taunt or Major Vulnerability
        on an add is not on the row that says 'boss'; a buff is untouched."""
        for ability in ('38254', '106754'):  # Taunt, Major Vulnerability
            self.rec.record('GAINED', ability, '1', '70', 10_000, 'boss')
            self.rec.record('FADED', ability, '1', '70', 20_000, 'boss')
            self.rec.record('GAINED', ability, '1', '80', 15_000, 'enemy')
        self.rec.record('GAINED', '61747', '1', '2', 10_000, 'group')  # Major Force
        every = self.rec.snapshot_fight(0, 60_000, _names)['effects']
        bosses = self.rec.snapshot_fight(0, 60_000, _names, bosses={'70', '71'})['effects']
        for effect in ('Taunt', 'Major Vulnerability'):
            self.assertEqual([r['target'] for r in every[effect]], ['Test Boss', 'unit 80'])
            self.assertEqual([r['target'] for r in bosses[effect]], ['Test Boss'])
        self.assertEqual(bosses['Major Force'], every['Major Force'])
        # On the adds alone: no row, and nothing at all to draw without the buff
        self.assertNotIn('Taunt', self.rec.snapshot_fight(0, 60_000, _names, bosses={'71'})['effects'])

    def test_active_at_fight_end_is_closed(self):
        """Spec scenario: buff active at fight end."""
        self.rec.record('GAINED', '109966', '1', '2', 30_000)  # Major Courage
        snap = self.rec.snapshot_fight(0, 60_000, _names)
        courage = snap['effects']['Major Courage']
        self.assertEqual(courage[0]['end_ms'], 60_000)

    def test_intervals_clipped_to_fight_window(self):
        # Gained pre-combat, faded mid-fight
        self.rec.record('GAINED', '93109', '1', '2', 5_000)   # Major Slayer
        self.rec.record('FADED', '93109', '1', '2', 25_000)
        snap = self.rec.snapshot_fight(10_000, 70_000, _names)
        slayer = snap['effects']['Major Slayer']
        self.assertEqual((slayer[0]['start_ms'], slayer[0]['end_ms']),
                         (0, 15_000))

    def test_untracked_ability_ignored(self):
        self.rec.record('GAINED', '99999', '1', '2', 1_000)
        self.rec.record('FADED', '99999', '1', '2', 2_000)
        self.assertIsNone(self.rec.snapshot_fight(0, 10_000, _names))

    def test_updated_opens_when_attached_mid_effect(self):
        self.rec.record('UPDATED', '61747', '1', '2', 15_000)
        self.rec.record('FADED', '61747', '1', '2', 25_000)
        snap = self.rec.snapshot_fight(0, 60_000, _names)
        self.assertEqual(snap['effects']['Major Force'][0]['start_ms'], 15_000)

    def test_gap_merge(self):
        """Sub-500ms FADED/GAINED flickers merge into one interval."""
        self.rec.record('GAINED', '61747', '1', '2', 10_000)
        self.rec.record('FADED', '61747', '1', '2', 20_000)
        self.rec.record('GAINED', '61747', '1', '2', 20_000 + MERGE_GAP_MS - 1)
        self.rec.record('FADED', '61747', '1', '2', 30_000)
        snap = self.rec.snapshot_fight(0, 60_000, _names)
        force = snap['effects']['Major Force']
        self.assertEqual(len(force), 1)
        self.assertEqual((force[0]['start_ms'], force[0]['end_ms']),
                         (10_000, 30_000))

    def test_gap_beyond_merge_stays_separate(self):
        self.rec.record('GAINED', '61747', '1', '2', 10_000)
        self.rec.record('FADED', '61747', '1', '2', 20_000)
        self.rec.record('GAINED', '61747', '1', '2', 21_000)
        self.rec.record('FADED', '61747', '1', '2', 30_000)
        snap = self.rec.snapshot_fight(0, 60_000, _names)
        self.assertEqual(len(snap['effects']['Major Force']), 2)

    def test_powerful_assault_tracked(self):
        self.rec.record('GAINED', '61771', '1', '2', 10_000)
        self.rec.record('FADED', '61771', '1', '2', 20_000)
        snap = self.rec.snapshot_fight(0, 60_000, _names)
        self.assertIn('Powerful Assault', snap['effects'])

    def test_taunt_on_an_enemy_is_tracked(self):
        from buff_timeline import BuffTimelineRecorder
        recorder = BuffTimelineRecorder()
        recorder.record("GAINED", "38254", "1", "70", 11_000)
        recorder.record("UPDATED", "38254", "1", "70", 20_000)
        recorder.record("FADED", "38254", "1", "70", 26_000)
        snapshot = recorder.snapshot_fight(10_000, 60_000, lambda u: {"1": "@tank"}.get(u, "Boss"))
        self.assertEqual(snapshot["effects"]["Taunt"], [
            {"start_ms": 1_000, "end_ms": 16_000, "source": "@tank", "target": "Boss"}])

    def test_multiple_ability_ids_map_to_one_effect(self):
        for ability_id in ('106754', '122389', '167061'):
            self.rec.record('GAINED', ability_id, '1', '70', 10_000)
            self.rec.record('FADED', ability_id, '1', '70', 11_000)
        snap = self.rec.snapshot_fight(0, 60_000, _names)
        vuln = snap['effects']['Major Vulnerability']
        # Same (source, target) back-to-back at identical times merges
        self.assertTrue(all(i['target'] == 'Test Boss' for i in vuln))

    def test_overlapping_receivers_kept_separate(self):
        self.rec.record('GAINED', '93109', '1', '2', 10_000)
        self.rec.record('GAINED', '93109', '1', '3', 10_000)
        self.rec.record('FADED', '93109', '1', '2', 20_000)
        self.rec.record('FADED', '93109', '1', '3', 22_000)
        snap = self.rec.snapshot_fight(0, 60_000, _names)
        self.assertEqual(len(snap['effects']['Major Slayer']), 2)

    def test_each_casters_copy_is_an_interval_of_its_own(self):
        """Issue #336: a second caster's copy is kept, and the first one's
        FADED does not end it."""
        self.rec.record('GAINED', '61747', '1', '2', 0)
        self.rec.record('GAINED', '61747', '3', '2', 2_000)
        self.rec.record('FADED', '61747', '1', '2', 4_000)
        self.rec.record('FADED', '61747', '3', '2', 10_000)
        snap = self.rec.snapshot_fight(0, 10_000, _names)
        self.assertEqual([(iv['start_ms'], iv['end_ms'], iv['source'])
                          for iv in snap['effects']['Major Force']],
                         [(0, 4_000, '@caster'), (2_000, 10_000, 'unit 3')])

    def test_a_copy_unrefreshed_past_twice_the_longest_its_id_lasted_ends(self):
        """A copy whose FADED the log missed ends at another caster's FADED
        once unrefreshed for more than twice the longest its id lasted."""
        # Unit 3's copy lasts 10 s and the caster's, applied first, 15 s
        self.rec.record('GAINED', '61747', '1', '2', 0)
        self.rec.record('GAINED', '61747', '3', '2', 2_000)
        self.rec.record('FADED', '61747', '3', '2', 12_000)
        self.rec.record('FADED', '61747', '1', '2', 15_000)
        # The caster's next, 50 s unrefreshed at unit 3's FADED, is past 30 s
        self.rec.record('GAINED', '61747', '1', '2', 20_000)
        self.rec.record('GAINED', '61747', '3', '2', 60_000)
        self.rec.record('FADED', '61747', '3', '2', 70_000)
        # Refreshed 10 s before unit 3's FADED, it stands
        self.rec.record('GAINED', '61747', '1', '2', 80_000)
        self.rec.record('UPDATED', '61747', '1', '2', 110_000)
        self.rec.record('GAINED', '61747', '3', '2', 115_000)
        self.rec.record('FADED', '61747', '3', '2', 120_000)
        self.rec.record('FADED', '61747', '1', '2', 125_000)
        snap = self.rec.snapshot_fight(0, 130_000, _names)
        self.assertEqual([(iv['start_ms'], iv['end_ms'], iv['source'])
                          for iv in snap['effects']['Major Force']],
                         [(0, 15_000, '@caster'), (2_000, 12_000, 'unit 3'),
                          (20_000, 70_000, '@caster'), (60_000, 70_000, 'unit 3'),
                          (80_000, 125_000, '@caster'), (115_000, 120_000, 'unit 3')])

    def test_a_unit_gone_a_zone_change_and_a_players_death(self):
        self.rec.record('GAINED', '38254', '1', '70', 0, 'boss')
        self.rec.record('GAINED', '38254', '1', '71', 0, 'enemy')
        self.rec.record('GAINED', '61747', '1', '2', 0, 'group')
        self.rec.record('GAINED', '61747', '3', '2', 1_000, 'group')
        self.rec.forget_unit('70', 5_000)  # no FADED was written
        # Dead, player 2's copies end at any caster's FADED
        self.rec.player_died('2')
        self.rec.record('FADED', '61747', '3', '2', 6_000, 'group')
        self.rec.zone_changed(8_000)
        snap = self.rec.snapshot_fight(0, 10_000, _names)
        self.assertEqual([(iv['target'], iv['end_ms']) for iv in snap['effects']['Taunt']],
                         [('Test Boss', 5_000), ('unit 71', 8_000)])
        self.assertEqual([(iv['source'], iv['end_ms']) for iv in snap['effects']['Major Force']],
                         [('@caster', 6_000), ('unit 3', 6_000)])

    def test_reset_clears_everything(self):
        self.rec.record('GAINED', '61747', '1', '2', 10_000)
        self.rec.reset()
        self.assertIsNone(self.rec.snapshot_fight(0, 60_000, _names))

    def test_prune_before_frees_old_intervals(self):
        self.rec.record('GAINED', '61747', '1', '2', 10_000)
        self.rec.record('FADED', '61747', '1', '2', 20_000)
        self.rec.prune_before(25_000)
        self.assertIsNone(self.rec.snapshot_fight(0, 60_000, _names))

    def test_interval_cap(self):
        from buff_timeline import MAX_INTERVALS_PER_PAIR
        for i in range(MAX_INTERVALS_PER_PAIR + 50):
            self.rec.record('GAINED', '61747', '1', '2', i * 10_000)
            self.rec.record('FADED', '61747', '1', '2', i * 10_000 + 5_000)
        self.assertEqual(len(self.rec._closed['Major Force']['1', '2']),
                         MAX_INTERVALS_PER_PAIR)

    def _bars(self, effect, start=0, end=60_000):
        snap = self.rec.snapshot_fight(start, end, _names)
        return [(iv['start_ms'], iv['end_ms'], iv['source'], iv['target'])
                for iv in (snap or {'effects': {}})['effects'].get(effect, [])]

    def test_flickers_on_a_whole_group_merge_for_each_receiver(self):
        """Issue #358: Major Force written afresh every second on twelve
        players is one bar each, from its first second, however long the
        fight: the bars of the other players in between are no gap."""
        for second in range(700):
            for player in range(12):
                self.rec.record('GAINED', '61747', '1', str(100 + player), second * 1000)
            for player in range(12):
                self.rec.record('FADED', '61747', '1', str(100 + player), second * 1000 + 990)
        bars = self._bars('Major Force', end=700_000)
        self.assertEqual(len(bars), 12)
        self.assertEqual({(start, end) for start, end, _, _ in bars}, {(0, 699_990)})

    def test_a_source_fading_ends_the_shared_copy_opened_with_it(self):
        """Issue #358: one cast is written under its own id and the effect's
        shared one, and the shared one's FADED can be missing."""
        for source in ('263306', '62195', '36973', '150757', '172866', '188408', '219674'):
            with self.subTest(source):
                self.rec.reset()
                self.rec.record('GAINED', source, '1', '2', 10_000)
                self.rec.record('GAINED', '61745', '1', '2', 10_001)
                self.rec.record('FADED', source, '1', '2', 40_000)
                self.assertEqual(self._bars('Major Berserk'),
                                 [(10_000, 40_000, '@caster', '@receiver')])

    def test_a_source_fading_leaves_a_shared_copy_from_another_moment(self):
        # Something the app knows no id for gave the copy at 5 s; the cast
        # at 10 s only refreshed it
        self.rec.record('GAINED', '61745', '1', '2', 5_000)
        self.rec.record('GAINED', '263306', '1', '2', 10_000)
        self.rec.record('UPDATED', '61745', '1', '2', 10_000)
        self.rec.record('UPDATED', '61745', '1', '2', 40_000)
        self.rec.record('FADED', '263306', '1', '2', 40_000)
        self.rec.record('FADED', '61745', '1', '2', 50_000)
        self.assertEqual(self._bars('Major Berserk'), [(5_000, 50_000, '@caster', '@receiver')])
        # Without the UPDATED at 40 s the buff ended there, not its start
        self.rec.reset()
        self.rec.record('GAINED', '61745', '1', '2', 5_000)
        self.rec.record('GAINED', '263306', '1', '2', 10_000)
        self.rec.record('FADED', '263306', '1', '2', 40_000)
        self.assertEqual(self._bars('Major Berserk'), [(5_000, 40_000, '@caster', '@receiver')])

    def test_a_source_fading_leaves_another_casters_shared_copy(self):
        self.rec.record('GAINED', '61745', '3', '2', 5_000)
        self.rec.record('GAINED', '263306', '1', '2', 10_000)
        self.rec.record('GAINED', '61745', '1', '2', 10_000)
        self.rec.record('FADED', '263306', '1', '2', 40_000)
        self.rec.record('FADED', '61745', '3', '2', 50_000)
        self.assertEqual(self._bars('Major Berserk'),
                         [(5_000, 50_000, 'unit 3', '@receiver'),
                          (10_000, 40_000, '@caster', '@receiver')])

    def test_one_cast_is_one_bar(self):
        """Issue #358: the two ids of a cast, and a caster's two overlapping
        casts, draw one bar, so the hover names the caster once."""
        for shared, source, effect in (('61745', '263306', 'Major Berserk'),
                                       ('106754', '122389', 'Major Vulnerability')):
            with self.subTest(effect):
                self.rec.reset()
                self.rec.record('GAINED', source, '1', '2', 10_000)
                self.rec.record('GAINED', shared, '1', '2', 10_000)
                self.assertEqual(self._bars(effect, end=30_000),  # still up at the end
                                 [(10_000, 30_000, '@caster', '@receiver')])
                self.rec.record('FADED', shared, '1', '2', 40_000)
                self.rec.record('FADED', source, '1', '2', 40_000)
                self.assertEqual(self._bars(effect), [(10_000, 40_000, '@caster', '@receiver')])
        self.rec.reset()
        self.rec.record('GAINED', '62195', '1', '2', 1_000)
        self.rec.record('FADED', '62195', '1', '2', 4_000)
        self.rec.record('GAINED', '263306', '1', '2', 10_000)
        for start in (12_000, 25_000):  # two short casts inside a long one
            self.rec.record('GAINED', '62195', '1', '2', start)
            self.rec.record('FADED', '62195', '1', '2', start + 10_000)
        self.rec.record('FADED', '263306', '1', '2', 43_000)
        self.assertEqual(self._bars('Major Berserk'),
                         [(1_000, 4_000, '@caster', '@receiver'),
                          (10_000, 43_000, '@caster', '@receiver')])

    def test_a_werewolfs_major_berserk_lasts_as_long_as_the_form(self):
        """Issue #358: werewolf form gives Major Berserk for as long as it
        lasts (267420), whatever another caster's copy does meanwhile."""
        self.rec.record('GAINED', '267420', '2', '2', 1_000)
        self.rec.record('GAINED', '61745', '2', '2', 1_000)
        self.rec.record('GAINED', '263306', '1', '2', 10_000)
        self.rec.record('UPDATED', '61745', '1', '2', 10_000)
        self.rec.record('UPDATED', '61745', '1', '2', 40_000)
        self.rec.record('FADED', '263306', '1', '2', 40_000)
        self.rec.record('FADED', '267420', '2', '2', 55_000)  # no FADED of 61745
        self.assertEqual(self._bars('Major Berserk'),
                         [(1_000, 55_000, '@receiver', '@receiver'),
                          (10_000, 40_000, '@caster', '@receiver')])

    def test_another_casters_fade_does_not_end_a_werewolfs(self):
        # The form's shared copy has stood far longer than twice the cast's,
        # which copy_change takes for a copy whose FADED was missed
        self.rec.record('GAINED', '267420', '2', '2', 0)
        self.rec.record('GAINED', '61745', '2', '2', 0)
        self.rec.record('GAINED', '263306', '1', '2', 300_000)
        self.rec.record('GAINED', '61745', '1', '2', 300_000)
        self.rec.record('FADED', '61745', '1', '2', 330_000)
        self.rec.record('FADED', '263306', '1', '2', 330_000)
        self.assertEqual(self._bars('Major Berserk', end=400_000),
                         [(0, 400_000, '@receiver', '@receiver'),
                          (300_000, 330_000, '@caster', '@receiver')])

    def test_a_form_taken_under_another_casters_copy_is_seen(self):
        self.rec.record('GAINED', '263306', '1', '2', 1_000)
        self.rec.record('GAINED', '61745', '1', '2', 1_000)
        self.rec.record('GAINED', '267420', '2', '2', 10_000)
        self.rec.record('UPDATED', '61745', '2', '2', 10_000)  # up already: no GAINED
        self.rec.record('UPDATED', '61745', '1', '2', 31_000)
        self.rec.record('FADED', '263306', '1', '2', 31_000)
        self.assertEqual(self._bars('Major Berserk'),
                         [(1_000, 31_000, '@caster', '@receiver'),
                          (10_000, 60_000, '@receiver', '@receiver')])

    def test_a_shared_refresh_as_a_form_stands_opens_nothing(self):
        """Issue #358: as a cast on a werewolf ends, the shared id writes an
        UPDATED, before the cast's own FADED or after it. The form is what it
        speaks of, and that has a copy of its own: one opened for the caster
        would have nothing to end it."""
        for order in (('FADED 61745', 'UPDATED 61745', 'FADED 62195'),
                      ('FADED 61745', 'FADED 62195', 'UPDATED 61745')):
            with self.subTest(order):
                self.rec.reset()
                self.rec.record('GAINED', '267420', '2', '2', 1_000)
                self.rec.record('GAINED', '62195', '1', '2', 10_000)
                self.rec.record('GAINED', '61745', '1', '2', 10_000)
                for line in order:
                    self.rec.record(*line.split(), '1', '2', 20_000)
                self.rec.record('FADED', '267420', '2', '2', 30_000)
                self.assertEqual(self._bars('Major Berserk'),
                                 [(1_000, 30_000, '@receiver', '@receiver'),
                                  (10_000, 20_000, '@caster', '@receiver')])

    def test_a_shared_refresh_with_no_source_up_keeps_the_copy(self):
        """Issue #358: an UPDATED in place of the FADED says that the buff is
        still up. With no source the app knows of, the shared copy is all
        there is of it."""
        self.rec.record('GAINED', '62195', '1', '2', 10_000)
        self.rec.record('UPDATED', '61745', '1', '2', 10_000)  # up already: no GAINED
        self.rec.record('UPDATED', '61745', '1', '2', 20_000)
        self.rec.record('FADED', '62195', '1', '2', 20_000)
        self.rec.record('FADED', '61745', '1', '2', 45_000)
        self.assertEqual(self._bars('Major Berserk'), [(10_000, 45_000, '@caster', '@receiver')])

    def test_a_cast_that_fades_as_it_starts_ends_its_shared_copy(self):
        """Issue #359: the shared copy's own start is no refresh of it."""
        self.rec.record('GAINED', '62195', '1', '2', 10_000)
        self.rec.record('GAINED', '61745', '1', '2', 10_001)
        self.rec.record('FADED', '62195', '1', '2', 10_040)
        self.assertEqual(self._bars('Major Berserk'), [(10_000, 10_040, '@caster', '@receiver')])

    def test_a_cast_that_fades_as_it_starts_leaves_an_older_shared_copy(self):
        """There the shared id's line at the cast's start is a refresh: the
        copy was up before it, and something else holds it."""
        for shared, source, effect in (('106754', '122389', 'Major Vulnerability'),
                                       ('61745', '263306', 'Major Berserk')):
            with self.subTest(effect):
                self.rec.reset()
                self.rec.record('GAINED', shared, '1', '2', 5_000)
                self.rec.record('GAINED', source, '1', '2', 10_000)
                self.rec.record('UPDATED', shared, '1', '2', 10_000)
                self.rec.record('FADED', source, '1', '2', 10_040)
                self.rec.record('FADED', shared, '1', '2', 20_000)
                self.assertEqual(self._bars(effect), [(5_000, 20_000, '@caster', '@receiver')])

    def test_a_fade_ends_no_other_casters_shared_copy(self):
        """Issue #359: a FADED takes another caster's copy under the source's
        id for stale. Their shared copy is the shared id's to end."""
        self.rec.record('GAINED', '263306', '3', '2', 1_000)
        self.rec.record('FADED', '263306', '3', '2', 2_000)  # so far it lasts 1 s
        self.rec.record('GAINED', '263306', '3', '2', 8_000)
        self.rec.record('GAINED', '61745', '3', '2', 8_000)
        self.rec.record('GAINED', '263306', '1', '2', 16_000)
        self.rec.record('GAINED', '61745', '1', '2', 16_000)
        self.rec.record('FADED', '263306', '1', '2', 17_000)
        self.rec.record('FADED', '61745', '3', '2', 38_000)
        self.assertEqual(self._bars('Major Berserk')[1:],
                         [(8_000, 38_000, 'unit 3', '@receiver'),
                          (16_000, 17_000, '@caster', '@receiver')])

    def test_a_loose_copy_of_another_casters_ends_under_both_ids(self):
        """Caster 3's two copies stood through the player's death and never
        fade: the FADED that ends the one ends the other, with nothing else
        to end it."""
        self.rec.record('GAINED', '263306', '3', '2', 5_000)
        self.rec.record('GAINED', '61745', '3', '2', 5_000)
        self.rec.player_died('2')
        self.rec.record('GAINED', '263306', '1', '2', 10_000)
        self.rec.record('GAINED', '61745', '1', '2', 10_000)
        self.rec.record('FADED', '263306', '1', '2', 16_000)
        self.assertEqual(self._bars('Major Berserk'),
                         [(5_000, 16_000, 'unit 3', '@receiver'),
                          (10_000, 16_000, '@caster', '@receiver')])

    def test_a_stale_copy_of_another_casters_ends_under_both_ids(self):
        for ability_id in ('263306', '61745'):  # it lasts 6 s
            self.rec.record('GAINED', ability_id, '1', '2', 1_000)
        for ability_id in ('61745', '263306'):
            self.rec.record('FADED', ability_id, '1', '2', 7_000)
        for caster, at in (('3', 10_000), ('1', 24_000)):
            self.rec.record('GAINED', '263306', caster, '2', at)
            self.rec.record('GAINED', '61745', caster, '2', at)
        self.rec.record('FADED', '263306', '1', '2', 30_000)
        self.assertEqual(self._bars('Major Berserk')[1:],
                         [(10_000, 30_000, 'unit 3', '@receiver'),
                          (24_000, 30_000, '@caster', '@receiver')])

    def test_the_fade_of_an_earlier_cast_leaves_the_one_that_stands(self):
        """Issue #358: a form taken again as the last one ends is written
        first, and the old form's FADED after it, under the old cast's
        number."""
        self.rec.record('GAINED', '267420', '2', '2', 1_000, cast_id='11')
        self.rec.record('GAINED', '267420', '2', '2', 20_000, cast_id='12')
        self.rec.record('FADED', '267420', '2', '2', 20_052, cast_id='11')
        self.rec.record('FADED', '267420', '2', '2', 50_000, cast_id='12')
        self.assertEqual(self._bars('Major Berserk'), [(1_000, 50_000, '@receiver', '@receiver')])
        # A refresh can carry a new number, and the FADED then names that one
        self.rec.record('GAINED', '150757', '1', '2', 51_000, cast_id='21')
        self.rec.record('UPDATED', '150757', '1', '2', 53_000, cast_id='22')
        self.rec.record('FADED', '150757', '1', '2', 55_000, cast_id='22')
        self.assertEqual(self._bars('Major Berserk')[1:], [(51_000, 55_000, '@caster', '@receiver')])

    def test_no_data_returns_none(self):
        self.assertIsNone(self.rec.snapshot_fight(0, 60_000, _names))
        self.assertIsNone(self.rec.snapshot_fight(60_000, 60_000, _names))


class TestExtractEffectFields(unittest.TestCase):

    def test_self_target_star(self):
        fields = ['GAINED', '1', '4021667', '84734', '1',
                  '22762/22762', '26657/26657', '13021/13021', '500/500',
                  '1000/1000', '0', '0.2696', '0.5942', '5.5492', '*']
        self.assertEqual(extract_effect_fields(fields),
                         ('GAINED', '84734', '1', '1'))

    def test_explicit_target(self):
        fields = ['GAINED', '1', '1857418', '28012', '6',
                  '32417/32417', '0/0', '0/0', '0/0', '0/0', '0',
                  '0.3851', '0.7801', '2.6373',
                  '16', '52831/52831', '0/0', '0/0', '0/0', '0/0', '0',
                  '0.3705', '0.8056', '6.0084']
        self.assertEqual(extract_effect_fields(fields),
                         ('GAINED', '28012', '6', '16'))

    def test_short_fields_rejected(self):
        self.assertIsNone(extract_effect_fields(['GAINED', '1', '2']))


class TestAnalyzerIntegration(unittest.TestCase):
    """Timeline capture through the real analyzer pipeline."""

    EPOCH = 1755729685851

    def _run_fight(self, track: bool, more: tuple = ()):
        from esolog_tail import ESOLogAnalyzer, FightHistory
        analyzer = ESOLogAnalyzer()
        analyzer.track_buff_timeline = track
        analyzer.fight_history = FightHistory()
        # Major Force (61747) from unit 1 onto unit 2; Major Vulnerability
        # (106754) from unit 1 onto boss 70, still active at END_COMBAT.
        lines = [
            f'5,BEGIN_LOG,{self.EPOCH},15,"NA Megaserver","en","eso.live.11.1"',
            '1000,ZONE_CHANGED,1301,"Coral Aerie",VETERAN',
            '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,117,7,"Beam Hal","@brainsnorkel",17085246191555785013,50,3084,0,PLAYER_ALLY,T',
            '2000,UNIT_ADDED,2,PLAYER,F,2,0,F,6,1,"Templar Friend","@templar",1708524619155578000,50,787,0,PLAYER_ALLY,T',
            '2500,UNIT_ADDED,70,MONSTER,F,0,105634,F,0,0,"Test Boss","",0,50,160,0,HOSTILE,F',
            '10000,BEGIN_COMBAT',
            '11000,COMBAT_EVENT,DAMAGE,PHYSICAL,1,90000,0,4021667,12345,1,22762/22762,26657/26657,13021/13021,500/500,1000/1000,0,0.2696,0.5942,5.5492,70,105634/105634,0/0,0/0,0/0,0/0,0,0.4081,0.5662,0.0256',
            '15000,EFFECT_CHANGED,GAINED,1,111,61747,1,22762/22762,26657/26657,13021/13021,500/500,1000/1000,0,0.2696,0.5942,5.5492,2,20000/20000,30000/30000,12000/12000,500/500,1000/1000,0,0.3,0.5,1.0',
            '20000,EFFECT_CHANGED,GAINED,1,112,106754,1,22762/22762,26657/26657,13021/13021,500/500,1000/1000,0,0.2696,0.5942,5.5492,70,105634/105634,0/0,0/0,0/0,0/0,0,0.4,0.5,0.0',
            '25000,EFFECT_CHANGED,FADED,1,111,61747,1,22762/22762,26657/26657,13021/13021,500/500,1000/1000,0,0.2696,0.5942,5.5492,2,20000/20000,30000/30000,12000/12000,500/500,1000/1000,0,0.3,0.5,1.0',
            *more,
            '70000,END_COMBAT',
        ]
        for line in lines:
            entry = analyzer.log_parser.parse_line(line)
            if entry is not None:
                analyzer.process_log_entry(entry)
        return analyzer.fight_history.fights

    def test_enabled_captures_timeline_with_names(self):
        fights = self._run_fight(track=True)
        self.assertEqual(len(fights), 1)
        timeline = fights[0].buff_timeline
        self.assertIsNotNone(timeline)
        self.assertEqual(timeline['duration_ms'], 60_000)

        force = timeline['effects']['Major Force']
        self.assertEqual(force, [{'start_ms': 5_000, 'end_ms': 15_000,
                                  'source': '@brainsnorkel',
                                  'target': '@templar'}])

        vuln = timeline['effects']['Major Vulnerability']
        self.assertEqual(vuln[0]['target'], 'Test Boss')
        self.assertEqual(vuln[0]['end_ms'], 60_000)  # closed at fight end

    def test_the_cast_number_reaches_the_recorder(self):
        state = '2,20000/20000,30000/30000,12000/12000,500/500,1000/1000,0,0.3,0.5,1.0,*'
        fights = self._run_fight(True, (
            f'30000,EFFECT_CHANGED,GAINED,1,201,267420,{state}',
            f'40000,EFFECT_CHANGED,GAINED,1,202,267420,{state}',
            f'40052,EFFECT_CHANGED,FADED,1,201,267420,{state}',
            f'60000,EFFECT_CHANGED,FADED,1,202,267420,{state}'))
        self.assertEqual(fights[0].buff_timeline['effects']['Major Berserk'],
                         [{'start_ms': 20_000, 'end_ms': 50_000,
                           'source': '@templar', 'target': '@templar'}])

    def test_disabled_retains_nothing(self):
        """Spec scenario: toggle off."""
        fights = self._run_fight(track=False)
        self.assertEqual(len(fights), 1)
        self.assertIsNone(fights[0].buff_timeline)


if __name__ == '__main__':
    unittest.main()
