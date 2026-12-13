#!/usr/bin/env python3
"""A buff written under two ids, its own and its source's (issue #359): the
strip's built-in rows and the tracked effects read the same lines here, and
have to give the same spans."""

import unittest

from buff_timeline import TRACKED_TIMELINE_EFFECTS, BuffTimelineRecorder
from effect_rules import (
    EXAMPLE_RULES,
    SHARED_ID,
    SOURCE_IDS,
    EffectTracker,
    parse_rules,
)

COURAGE, FORCE, SLAYER, BERSERK = "109966", "61747", "93109", "61745"
NAMES = {COURAGE: "Major Courage", FORCE: "Major Force", SLAYER: "Major Slayer"}


class TestSharedIds(unittest.TestCase):

    def _read(self, shared, lines, end=100_000):
        """*lines*, (ms, change, id, caster[, cast]) on player 2, as each
        reader has them: [(start, end, caster), ...], the same from both."""
        strip = BuffTimelineRecorder()
        tracked = EffectTracker(parse_rules(f"X = {shared} on group")[0])
        for at, change, ability_id, caster, *cast in lines:
            strip.record(change, ability_id, caster, "2", at, "group", *cast)
            tracked.record(change, ability_id, "2", 1, at, "group", source_id=caster)
        snap = strip.snapshot_fight(0, end, str) or {"effects": {}}
        bars = [(bar["start_ms"], bar["end_ms"], bar["source"])
                for bar in snap["effects"].get(NAMES[shared], [])]
        spans = [(start, stop, source)
                 for start, stop, _stacks, _unit, _kind, source in tracked.spans_in(0, 0, end)]
        self.assertEqual(bars, spans, "the strip and the tracked effects differ")
        return bars

    def test_a_sources_faded_ends_the_copy_whose_own_is_missing(self):
        for shared in NAMES:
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

    def test_the_shared_faded_just_after_leaves_another_casters_copy(self):
        """The shared FADED written after the source's names a caster whose
        copy has ended: not a caster unknown, whose FADED ends them all."""
        for late in (0, 5, 50):
            with self.subTest(late):
                self.assertEqual(self._read(COURAGE, [
                    (5_000, "GAINED", COURAGE, "3"),
                    (10_000, "GAINED", "66902", "1", "71"),
                    (10_000, "GAINED", COURAGE, "1"),
                    (30_000, "FADED", "66902", "1", "71"),
                    (30_000 + late, "FADED", COURAGE, "1"),
                    (50_000, "FADED", COURAGE, "3"),
                ]), [(5_000, 50_000, "3"), (10_000, 30_000, "1")])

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
        strip = BuffTimelineRecorder()
        tracked = EffectTracker(parse_rules(f"X = {COURAGE} on group")[0])
        for at, change, ability_id in ((10_000, "GAINED", COURAGE), (30_000, "FADED", "66902"),
                                       (0, "reset", ""),
                                       (30_010, "UPDATED", COURAGE), (40_000, "FADED", COURAGE)):
            if change == "reset":
                strip.reset()
                tracked.reset()
                continue
            strip.record(change, ability_id, "1", "2", at, "group")
            tracked.record(change, ability_id, "2", 1, at, "group", source_id="1")
        [bar] = strip.snapshot_fight(0, 60_000, str)["effects"]["Major Courage"]
        self.assertEqual((bar["start_ms"], bar["end_ms"]), (30_010, 40_000))
        self.assertEqual([span[:2] for span in tracked.spans_in(0, 0, 60_000)], [(30_010, 40_000)])


class TestTheTable(unittest.TestCase):

    def test_each_source_has_one_shared_id_and_is_none_itself(self):
        self.assertEqual(len(SHARED_ID), sum(len(ids) for ids in SOURCE_IDS.values()))
        self.assertFalse(set(SHARED_ID) & set(SOURCE_IDS))

    def test_ink_scribes_verve_gives_major_force(self):
        """The one source whose id the game does not name after the buff: it
        was written beside 82,221 of the 82,242 gains of Major Force that no
        other source explained."""
        self.assertEqual(SHARED_ID["263418"], FORCE)

    def test_the_strips_major_berserk_is_the_tables(self):
        self.assertEqual(TRACKED_TIMELINE_EFFECTS["Major Berserk"],
                         {BERSERK} | SOURCE_IDS[BERSERK])

    def test_the_major_berserk_example_names_werewolf_form(self):
        [line] = [rule for title, _what, rule in EXAMPLE_RULES if title == "Major Berserk on yourself"]
        self.assertIn("267420", parse_rules(line)[0][0].ids)


if __name__ == "__main__":
    unittest.main()
