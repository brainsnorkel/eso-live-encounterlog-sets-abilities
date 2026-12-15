#!/usr/bin/env python3
"""A buff written under two ids, its own and its source's (issue #359): which
of the lines end the buff, and the bars the strip draws of it (issue #423)."""

import unittest

import pen_crit
from effect_rules import (
    EXAMPLE_RULES,
    MAJOR_BERSERK_RULE,
    MAJOR_VULNERABILITY_RULE,
    SHARED_ID,
    SOURCE_IDS,
    EffectTracker,
    parse_rules,
)
from esolog_tail import ESOLogAnalyzer

COURAGE, FORCE, SLAYER, BERSERK = "109966", "61747", "93109", "61745"
FORM = "267420"  # werewolf form, Major Berserk for as long as it lasts


class TestSharedIds(unittest.TestCase):

    def _read(self, shared, lines, end=100_000):
        """*lines*, (ms, change, id, caster[, cast]) on player 2, or (ms,
        "died", "", "") for their death, as a rule on the shared id reads
        them: [(start, end, caster), ...]."""
        tracked = EffectTracker(parse_rules(f"X = {shared} on group")[0])
        for at, change, ability_id, caster, *cast in lines:
            if change == "died":
                tracked.player_died("2")
                continue
            tracked.record(change, ability_id, "2", 1, at, "group", source_id=caster,
                           cast_id=cast[0] if cast else None)
        return [(start, stop, source)
                for start, stop, _stacks, _unit, _kind, source in tracked.spans_in(0, 0, end)]

    def test_a_sources_faded_ends_the_copy_whose_own_is_missing(self):
        for shared in (COURAGE, FORCE, SLAYER):
            for source in sorted(SOURCE_IDS[shared]):
                with self.subTest(source):
                    self.assertEqual(self._read(shared, [
                        (10_000, "GAINED", source, "1", "71"),
                        (10_000, "GAINED", shared, "1"),
                        (20_000, "UPDATED", source, "1", "71"),  # no end, and the shared id silent
                        (30_000, "FADED", source, "1", "71"),
                    ]), [(10_000, 30_000, "1")])

    def test_a_source_alone_draws_nothing(self):
        """A source's own FADED goes missing too, far more often (Aggressive
        Horn's), so its id is no measure of the time the buff was up."""
        self.assertEqual(self._read(FORCE, [
            (10_000, "GAINED", "40225", "1", "71"),
            (10_000, "GAINED", FORCE, "1"),
            (20_000, "FADED", FORCE, "1"),  # and 40225 never fades
        ]), [(10_000, 20_000, "1")])
        self.assertEqual(self._read(FORCE, [(10_000, "GAINED", "40225", "1", "71")]), [])

    def test_the_shared_id_refreshed_at_that_moment_keeps_the_copy(self):
        """An UPDATED or a GAINED beside the source's FADED, on either side
        of it: something else holds the buff."""
        for change in ("UPDATED", "GAINED"):
            for at in (29_960, 30_000, 30_040):
                with self.subTest(f"{change} at {at}"):
                    lines = [(10_000, "GAINED", "135923", "1", "71"),
                             (10_000, "GAINED", SLAYER, "1"),
                             (30_000, "FADED", "135923", "1", "71"),
                             (45_000, "FADED", SLAYER, "1")]
                    lines.insert(2 if at < 30_000 else 3, (at, change, SLAYER, "1"))
                    self.assertEqual(self._read(SLAYER, lines), [(10_000, 45_000, "1")])

    def test_a_copy_refreshed_at_the_sources_fade_is_up_at_the_fights_end(self):
        """The fight is read before the shared id speaks again, so the
        refresh alone has to say that the copy stands."""
        self.assertEqual(self._read(SLAYER, [
            (10_000, "GAINED", "135923", "1", "71"),
            (10_000, "GAINED", SLAYER, "1"),
            (29_960, "UPDATED", SLAYER, "1"),
            (30_000, "FADED", "135923", "1", "71"),
        ], end=40_000), [(10_000, 40_000, "1")])

    def test_a_refresh_after_the_faded_keeps_the_copy_under_another_casters(self):
        # Caster 3's copy stands, so an UPDATED could open none for caster 1.
        # Caster 4's ends in between, and caster 1's is one span all the same
        self.assertEqual(self._read(SLAYER, [
            (10_000, "GAINED", "93120", "1", "71"),
            (10_000, "GAINED", SLAYER, "1"),
            (20_000, "GAINED", SLAYER, "4"),
            (25_000, "GAINED", SLAYER, "3"),
            (30_000, "FADED", "93120", "1", "71"),
            (30_000, "UPDATED", SLAYER, "1"),
            (40_000, "FADED", SLAYER, "4"),
            (45_000, "FADED", SLAYER, "1"),
            (50_000, "FADED", SLAYER, "3"),
        ]), [(10_000, 45_000, "1"), (20_000, 40_000, "4"), (25_000, 50_000, "3")])

    def test_the_shared_faded_after_the_sources_is_the_copys_end(self):
        """However late it comes, it names the copy the source ended: the
        buff stood until then, and another caster's stands on. It is not the
        FADED of a caster unknown, which ends every copy."""
        for late in (0, 5, 60, 8_400):
            with self.subTest(late):
                self.assertEqual(self._read(COURAGE, [
                    (5_000, "GAINED", COURAGE, "3"),
                    (10_000, "GAINED", "66902", "1", "71"),
                    (10_000, "GAINED", COURAGE, "1"),
                    (30_000, "FADED", "66902", "1", "71"),
                    (30_000 + late, "FADED", COURAGE, "1"),
                    (50_000, "FADED", COURAGE, "3"),
                ]), [(5_000, 50_000, "3"), (10_000, 30_000 + late, "1")])

    def test_a_late_refresh_says_the_buff_never_ended(self):
        """Ink-Scribe's Verve fades while the buff goes on, 79 times in 438
        logs, none with another caster's copy up: the shared id's next line
        is an UPDATED, up to 6 s later."""
        self.assertEqual(self._read(FORCE, [
            (10_000, "GAINED", "263418", "1", "71"),
            (10_000, "GAINED", FORCE, "1"),
            (12_000, "FADED", "263418", "1", "71"),
            (14_000, "UPDATED", FORCE, "1"),
            (20_000, "FADED", FORCE, "1"),
        ]), [(10_000, 20_000, "1")])

    # Caster 3's cast ends under its source's id alone, and the next one is
    # written UPDATED under the shared id, since caster 1's copy is up then
    RECAST = ((1_000, "GAINED", "source", "3", "71"), (1_000, "GAINED", "shared", "3"),
              (10_000, "GAINED", "source", "1", "72"), (10_000, "GAINED", "shared", "1"),
              (14_000, "FADED", "source", "3", "71"), (14_000, "UPDATED", "shared", "1"),
              (16_000, "FADED", "shared", "1"), (16_000, "FADED", "source", "1", "72"),
              (60_000, "GAINED", "source", "1", "73"), (60_000, "GAINED", "shared", "1"),
              (70_000, "GAINED", "source", "3", "74"), (70_000, "UPDATED", "shared", "3"),
              (80_000, "FADED", "source", "3", "74"), (80_000, "FADED", "shared", "3"),
              (90_000, "FADED", "source", "1", "73"), (90_000, "FADED", "shared", "1"))

    def test_a_new_cast_beside_another_casters_copy_fills_no_gap(self):
        """A refresh long after the end, with another caster's copy up, can
        be a new cast: the copy is up from that line on, and its own FADED
        ends it alone."""
        ids = {"source": "66902", "shared": COURAGE}
        self.assertEqual(self._read(COURAGE, [(at, change, ids[which], *rest)
                                              for at, change, which, *rest in self.RECAST]),
                         [(1_000, 14_000, "3"), (10_000, 16_000, "1"),
                          (60_000, 90_000, "1"), (70_000, 80_000, "3")])

    def test_a_rule_that_names_the_sources_reads_the_same_time(self):
        """The time Major Berserk was up is the same for a rule on the shared
        id alone and for one that names the sources beside it."""
        rules = parse_rules(f"A = {BERSERK} on self\nB = {BERSERK} 263306 267420 on self")[0]
        tracked = EffectTracker(rules)
        for at, change, which, caster, *cast in self.RECAST:
            ability_id = BERSERK if which == "shared" else "267420" if caster == "1" else "263306"
            tracked.record(change, ability_id, "2", 1, at, "self", source_id=caster,
                           cast_id=cast[0] if cast else "0")
        for item in tracked.snapshot(0, 100_000):
            with self.subTest(item["name"]):
                self.assertEqual(item["uptime_pct"], 45.0)  # 1 to 16 s, and 60 to 90 s

    def test_a_unit_the_engine_does_not_know_yet_changes_nothing(self):
        """The tracker passes over every line on a target of no kind, so a
        source's FADED there ends nothing: the shared id's answer to it
        would not be read."""
        tracked = EffectTracker(parse_rules(f"X = {COURAGE} on group")[0])
        for at, change, ability_id, kind in ((10_000, "GAINED", COURAGE, "group"),
                                             (30_000, "FADED", "66902", None),
                                             (30_000, "UPDATED", COURAGE, None)):
            tracked.record(change, ability_id, "2", 1, at, kind, source_id="1")
        self.assertEqual([span[:2] for span in tracked.spans_in(0, 0, 50_000)], [(10_000, 50_000)])

    def test_a_second_source_of_the_casters_holds_the_copy(self):
        self.assertEqual(self._read(COURAGE, [
            (5_000, "GAINED", "66902", "1", "71"),
            (5_000, "GAINED", COURAGE, "1"),
            (12_000, "GAINED", "109994", "1", "72"),
            (15_000, "FADED", "66902", "1", "71"),
            (32_000, "FADED", "109994", "1", "72"),
            (32_000, "FADED", COURAGE, "1"),
        ]), [(5_000, 32_000, "1")])

    def test_the_shared_faded_ends_a_loose_copy_after_its_sources_too(self):
        """Caster 3's copy stood through the player's death, so any caster's
        FADED of the buff ends it (copy_change): the one written after its
        source's as well."""
        self.assertEqual(self._read(COURAGE, [
            (5_000, "GAINED", COURAGE, "3"),
            (8_000, "died", "", ""),
            (10_000, "GAINED", "66902", "1", "71"),
            (10_000, "GAINED", COURAGE, "1"),
            (30_000, "FADED", "66902", "1", "71"),
            (30_001, "FADED", COURAGE, "1"),
        ]), [(5_000, 30_001, "3"), (10_000, 30_001, "1")])

    def test_a_copy_its_source_ended_is_loose_after_a_death(self):
        # Put back by the UPDATED, it ends with caster 3's FADED
        self.assertEqual(self._read(COURAGE, [
            (10_000, "GAINED", COURAGE, "1"),
            (12_000, "FADED", "66902", "1", "71"),
            (13_000, "died", "", ""),
            (14_000, "UPDATED", COURAGE, "1"),
            (15_000, "GAINED", COURAGE, "3"),
            (20_000, "FADED", COURAGE, "3"),
        ]), [(10_000, 20_000, "1"), (15_000, 20_000, "3")])

    def test_a_copy_its_source_ended_first_says_how_long_the_buff_lasts(self):
        """Caster 1's lasts 20 s, so caster 3's is not stale at 6 s, when
        caster 4's fades after 1 s."""
        self.assertEqual(self._read(FORCE, [
            (5_000, "GAINED", "40225", "1", "71"),
            (5_000, "GAINED", FORCE, "1"),
            (25_000, "FADED", "40225", "1", "71"),
            (25_001, "FADED", FORCE, "1"),
            (40_000, "GAINED", FORCE, "3"),
            (45_000, "GAINED", FORCE, "4"),
            (46_000, "FADED", FORCE, "4"),
            (60_000, "FADED", FORCE, "3"),
        ]), [(5_000, 25_001, "1"), (40_000, 60_000, "3"), (45_000, 46_000, "4")])

    def test_the_sources_fade_of_an_earlier_cast_ends_nothing(self):
        """The new cast is written first and the old one's FADED after it, 58
        times in 438 logs: 4 with the shared copy up, and it stood on."""
        self.assertEqual(self._read(COURAGE, [
            (10_000, "GAINED", "137295", "1", "71"),
            (10_000, "GAINED", COURAGE, "1"),
            (20_000, "GAINED", "137295", "1", "72"),
            (20_000, "UPDATED", COURAGE, "1"),
            (20_068, "FADED", "137295", "1", "71"),
            (30_000, "FADED", "137295", "1", "72"),
        ]), [(10_000, 30_000, "1")])

    def test_a_sources_fade_with_no_cast_number_ends_the_copy(self):
        for first, second in (("71", None), (None, "71"), ("71", "0"), ("71", "72")):
            with self.subTest((first, second)):
                self.assertEqual(self._read(COURAGE, [
                    (10_000, "GAINED", "66902", "1", first),
                    (10_000, "GAINED", COURAGE, "1"),
                    (30_000, "FADED", "66902", "1", second),
                ]), [(10_000, 30_000, "1")])

    def test_a_werewolf_form_taken_again_stays_in_the_example_rule(self):
        [line] = [rule for title, _what, rule in EXAMPLE_RULES if title == "Major Berserk on yourself"]
        tracked = EffectTracker(parse_rules(line)[0])
        for at, change, ability_id, cast in (
                (5_000, "GAINED", "267420", "7"), (5_000, "GAINED", BERSERK, "0"),
                (40_000, "GAINED", "267420", "8"), (40_000, "UPDATED", BERSERK, "0"),
                (40_068, "FADED", "267420", "7"),
                (80_000, "FADED", "267420", "8"), (80_000, "FADED", BERSERK, "0")):
            tracked.record(change, ability_id, "2", 1, at, "self", source_id="1", cast_id=cast)
        self.assertEqual({span[:2] for span in tracked.spans_in(0, 0, 100_000)}, {(5_000, 80_000)})

    def test_a_source_ends_its_own_casters_copy_alone(self):
        self.assertEqual(self._read(COURAGE, [
            (5_000, "GAINED", COURAGE, "3"),
            (10_000, "GAINED", COURAGE, "1"),
            (30_000, "FADED", "66902", "1", "71"),
            (40_000, "FADED", "66902", "4", "72"),  # a caster with no copy
            (50_000, "FADED", COURAGE, "3"),
        ]), [(5_000, 50_000, "3"), (10_000, 30_000, "1")])

    def test_the_next_cast_opens_a_copy_of_its_own(self):
        self.assertEqual(self._read(FORCE, [
            (10_000, "GAINED", "154830", "1", "71"),
            (10_000, "GAINED", FORCE, "1"),
            (30_000, "FADED", "154830", "1", "71"),
            (70_000, "GAINED", "154830", "1", "72"),
            (70_000, "GAINED", FORCE, "1"),
            (80_000, "FADED", FORCE, "1"),
            (80_000, "FADED", "154830", "1", "72"),
        ]), [(10_000, 30_000, "1"), (70_000, 80_000, "1")])

    def test_a_faded_under_another_cast_number_ends_a_shared_copy(self):
        """The Trial dummy's Major Slayer (caster 0) is the one shared copy
        whose FADED names the cast before. Passed over for that, the copy
        stood on through the trial after the dummy: nothing else ended it."""
        self.assertEqual(self._read(SLAYER, [
            (10_000, "GAINED", SLAYER, "0", "71"),
            (10_300, "GAINED", SLAYER, "0", "72"),
            (10_300, "FADED", SLAYER, "0", "71"),
        ]), [(10_000, 10_300, "0")])

    def test_a_rule_that_names_both_ids_keeps_each(self):
        """A source's id in a rule of the user's own is followed by its own
        lines, and ends the shared copy all the same."""
        tracked = EffectTracker(parse_rules("X = 61745 263306 on self")[0])
        for at, change, ability_id in ((10_000, "GAINED", "263306"), (10_000, "GAINED", BERSERK),
                                       (30_000, "FADED", "263306")):
            tracked.record(change, ability_id, "2", 1, at, "self", source_id="1")
        self.assertEqual({span[:2] for span in tracked.spans_in(0, 0, 60_000)}, {(10_000, 30_000)})

    def test_reset_forgets_the_ends(self):
        tracked = EffectTracker(parse_rules(f"X = {COURAGE} on group")[0])
        for at, change, ability_id in ((10_000, "GAINED", COURAGE), (30_000, "FADED", "66902"),
                                       (0, "reset", ""),
                                       (30_010, "UPDATED", COURAGE), (40_000, "FADED", COURAGE)):
            if change == "reset":
                tracked.reset()
                continue
            tracked.record(change, ability_id, "2", 1, at, "group", source_id="1")
        self.assertEqual([span[:2] for span in tracked.spans_in(0, 0, 60_000)], [(30_010, 40_000)])


class TestUnitsGone(unittest.TestCase):
    """The ends a source gave are kept for the shared id's next line, and a
    unit id can be another unit's by then."""

    def _spans(self, kind, gone):
        tracked = EffectTracker(parse_rules(f"X = {COURAGE} on {'group' if kind == 'group' else 'enemies'}")[0])
        for at, change, ability_id in ((10_000, "GAINED", COURAGE), (30_000, "FADED", "66902"),
                                       (31_000, None, ""), (40_000, "FADED", COURAGE)):
            if change is None:
                gone(tracked)
                continue
            tracked.record(change, ability_id, "2", 1, at, kind, source_id="1")
        return [span[:2] for span in tracked.spans_in(0, 0, 60_000)]

    def test_a_unit_removed_takes_its_ends_with_it(self):
        for kind in ("group", "enemy"):
            self.assertEqual(self._spans(kind, lambda reader: reader.forget_unit("2", 31_000)),
                             [(10_000, 30_000)])

    def test_a_new_zone_keeps_a_players_alone(self):
        self.assertEqual(self._spans("enemy", lambda reader: reader.zone_changed(31_000)),
                         [(10_000, 30_000)])
        self.assertEqual(self._spans("group", lambda reader: reader.zone_changed(31_000)),
                         [(10_000, 40_000)])


class TestTheRowsOfMajorBerserkAndVulnerability(unittest.TestCase):
    """The bars of the two default rules that were built-in rows until issue
    #423, in the orders of lines the recorder of those rows had to get right
    (issue #358). *lines* are (ms, change, id, caster[, cast]) on unit 2."""

    def _bars(self, *lines, rule=MAJOR_BERSERK_RULE, kind="group", end=60_000):
        tracked = EffectTracker(parse_rules(rule)[0])
        for at, change, ability_id, caster, *cast in lines:
            if change == "died":
                tracked.player_died("2")
                continue
            tracked.record(change, ability_id, "2", 1, at, kind, source_id=caster,
                           cast_id=cast[0] if cast else None)
        [item] = tracked.snapshot(0, end)
        return [(bar["start_ms"], bar["end_ms"], bar["source"]) for bar in item["intervals"]]

    def test_a_source_fading_ends_the_shared_copy_opened_with_it(self):
        for source in sorted(SOURCE_IDS[BERSERK]):
            with self.subTest(source):
                self.assertEqual(self._bars(
                    (10_000, "GAINED", source, "1"), (10_000, "GAINED", BERSERK, "1"),
                    (40_000, "FADED", source, "1")), [(10_000, 40_000, "1")])

    def test_a_source_fading_leaves_a_shared_copy_from_another_moment(self):
        # Something the app knows no id for gave the copy at 5 s; the cast
        # at 10 s only refreshed it
        lines = [(5_000, "GAINED", BERSERK, "1"), (10_000, "GAINED", "263306", "1"),
                 (10_000, "UPDATED", BERSERK, "1"), (40_000, "UPDATED", BERSERK, "1"),
                 (40_000, "FADED", "263306", "1"), (50_000, "FADED", BERSERK, "1")]
        self.assertEqual(self._bars(*lines), [(5_000, 50_000, "1")])
        # Without the UPDATED at 40 s the buff ended there
        self.assertEqual(self._bars(*lines[:2], lines[4]), [(5_000, 40_000, "1")])

    def test_a_source_fading_leaves_another_casters_shared_copy(self):
        self.assertEqual(self._bars(
            (5_000, "GAINED", BERSERK, "3"), (10_000, "GAINED", "263306", "1"),
            (10_000, "GAINED", BERSERK, "1"), (40_000, "FADED", "263306", "1"),
            (50_000, "FADED", BERSERK, "3")), [(5_000, 50_000, "3"), (10_000, 40_000, "1")])

    def test_one_cast_is_one_bar(self):
        """So the hover names the caster once. Werewolf form is the one
        source a default rule names beside the shared id."""
        for rule, shared, source, kind in (
                (MAJOR_BERSERK_RULE, BERSERK, FORM, "group"),
                (MAJOR_VULNERABILITY_RULE, "106754", "122389", "boss")):
            with self.subTest(rule):
                lines = [(10_000, "GAINED", source, "1"), (10_000, "GAINED", shared, "1"),
                         (40_000, "FADED", shared, "1"), (40_000, "FADED", source, "1")]
                self.assertEqual(self._bars(*lines[:2], rule=rule, kind=kind, end=30_000),
                                 [(10_000, 30_000, "1")])  # still up at the end
                self.assertEqual(self._bars(*lines, rule=rule, kind=kind), [(10_000, 40_000, "1")])

    def test_a_werewolfs_major_berserk_lasts_as_long_as_the_form(self):
        """Whatever another caster's copy does meanwhile, and with no FADED
        of the shared id."""
        self.assertEqual(self._bars(
            (1_000, "GAINED", FORM, "2"), (1_000, "GAINED", BERSERK, "2"),
            (10_000, "GAINED", "263306", "1"), (10_000, "UPDATED", BERSERK, "1"),
            (40_000, "UPDATED", BERSERK, "1"), (40_000, "FADED", "263306", "1"),
            (55_000, "FADED", FORM, "2")), [(1_000, 55_000, "2")])

    def test_another_casters_fade_does_not_end_a_werewolfs(self):
        # The form's shared copy has stood far longer than twice the cast's,
        # which copy_change takes for a copy whose FADED was missed
        self.assertEqual(self._bars(
            (0, "GAINED", FORM, "2"), (0, "GAINED", BERSERK, "2"),
            (300_000, "GAINED", "263306", "1"), (300_000, "GAINED", BERSERK, "1"),
            (330_000, "FADED", BERSERK, "1"), (330_000, "FADED", "263306", "1"), end=400_000),
            [(0, 400_000, "2"), (300_000, 330_000, "1")])

    def test_a_form_taken_under_another_casters_copy_is_seen(self):
        self.assertEqual(self._bars(
            (1_000, "GAINED", "263306", "1"), (1_000, "GAINED", BERSERK, "1"),
            (10_000, "GAINED", FORM, "2"), (10_000, "UPDATED", BERSERK, "2"),  # up already: no GAINED
            (31_000, "FADED", "263306", "1")), [(1_000, 31_000, "1"), (10_000, 60_000, "2")])

    def test_the_fade_of_an_earlier_form_leaves_the_one_that_stands(self):
        """A form taken again as the last one ends is written first, and the
        old form's FADED after it, under the old cast's number."""
        self.assertEqual(self._bars(
            (1_000, "GAINED", FORM, "2", "11"), (20_000, "GAINED", FORM, "2", "12"),
            (20_052, "FADED", FORM, "2", "11"), (50_000, "FADED", FORM, "2", "12")),
            [(1_000, 50_000, "2")])

    def test_a_cast_that_fades_as_it_starts_leaves_an_older_shared_copy(self):
        """There the shared id's line at the cast's start is a refresh: the
        copy was up before it, and something else holds it."""
        self.assertEqual(self._bars(
            (5_000, "GAINED", BERSERK, "1"), (10_000, "GAINED", "263306", "1"),
            (10_000, "UPDATED", BERSERK, "1"), (10_040, "FADED", "263306", "1"),
            (20_000, "FADED", BERSERK, "1")), [(5_000, 20_000, "1")])

    def test_a_loose_copy_of_another_casters_ends_too(self):
        # Caster 3's stood through the player's death and never fades
        self.assertEqual(self._bars(
            (5_000, "GAINED", BERSERK, "3"), (6_000, "died", "", ""),
            (10_000, "GAINED", BERSERK, "1"), (16_000, "FADED", BERSERK, "1")),
            [(5_000, 16_000, "3"), (10_000, 16_000, "1")])


class TestEngine(unittest.TestCase):

    def test_both_trackers_are_given_the_cast_numbers(self):
        """The FADED of the cast before, 60 ms after the new one's start, ends
        nothing in the tracked effects nor in pen_crit's."""
        analyzer = ESOLogAnalyzer()
        analyzer.effect_tracker = EffectTracker(parse_rules(f"X = {COURAGE} on self")[0])
        state = "1,26689/26689,12000/12000,12000/12000,0/500,1000/1000,0,0.5,0.5,1.0"
        lines = ['10,UNIT_ADDED,1,PLAYER,T,1,0,F,3,7,"Tester","@tester",99,50,2300,0,PLAYER_ALLY,T']
        for at, change, cast, ability_id in (
                (10_000, "GAINED", 71, "137295"), (10_000, "GAINED", 0, COURAGE),
                (20_000, "GAINED", 72, "137295"), (20_000, "UPDATED", 0, COURAGE),
                (20_060, "FADED", 71, "137295")):
            lines.append(f"{at},EFFECT_CHANGED,{change},1,{cast},{ability_id},{state},*")
        for line in lines:
            analyzer.process_log_entry(analyzer.log_parser.parse_line(line))
        spans = analyzer.effect_tracker.spans_in(0, 0, 60_000)
        self.assertEqual([span[:2] for span in spans], [(10_000, 60_000)])
        spans = pen_crit.rule_spans(analyzer.pen_crit_tracker, "Major Courage", 0, 60_000)
        self.assertEqual([span[:2] for span in spans], [(10_000, 60_000)])


class TestTheTable(unittest.TestCase):

    def test_each_source_has_one_shared_id_and_is_none_itself(self):
        self.assertEqual(len(SHARED_ID), sum(len(ids) for ids in SOURCE_IDS.values()))
        self.assertFalse(set(SHARED_ID) & set(SOURCE_IDS))

    def test_ink_scribes_verve_gives_major_force(self):
        """The one source whose id the game does not name after the buff: it
        was written beside 82,221 of the 82,242 gains of Major Force that no
        other source explained."""
        self.assertEqual(SHARED_ID["263418"], FORCE)

    def test_both_major_berserk_rules_name_werewolf_form(self):
        [example] = [rule for title, _what, rule in EXAMPLE_RULES if title == "Major Berserk on yourself"]
        for line in (example, MAJOR_BERSERK_RULE):
            self.assertEqual(parse_rules(line)[0][0].ids, frozenset({BERSERK, FORM}))


if __name__ == "__main__":
    unittest.main()
