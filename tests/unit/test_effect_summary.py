#!/usr/bin/env python3
"""Who applied an effect and who had it over a fight (issue #19)."""

import random
import unittest
from unittest import mock

from effect_summary import UNKNOWN_SOURCE, _union_ms, matrix, summarise


def _iv(start, end, source, target, stacks=1):
    return {"start_ms": start * 1000, "end_ms": end * 1000,
            "source": source, "target": target, "stacks": stacks}


class TestSummarise(unittest.TestCase):

    def test_two_casters_overlapping_on_one_receiver(self):
        # @a 0-30 s, @b 20-50 s on @tank, in a 100 s fight
        s = summarise([_iv(0, 30, "@a", "@tank"), _iv(20, 50, "@b", "@tank")], 100_000)
        self.assertEqual(s["uptime_pct"], 50)
        self.assertEqual(s["sources"], [
            {"name": "@a", "uptime_pct": 30, "sole_pct": 20, "spans": 1},
            {"name": "@b", "uptime_pct": 30, "sole_pct": 20, "spans": 1}])
        self.assertEqual(s["targets"], [{"name": "@tank", "uptime_pct": 50, "spans": 2}])

    def test_one_caster_on_several_receivers(self):
        s = summarise([_iv(0, 40, "@heal", f"@p{i}") for i in range(3)]
                      + [_iv(50, 60, "@heal", "@p0")], 100_000)
        self.assertEqual(s["sources"], [{"name": "@heal", "uptime_pct": 50, "sole_pct": 50, "spans": 4}])
        self.assertEqual([(t["name"], t["uptime_pct"]) for t in s["targets"]],
                         [("@p0", 50), ("@p1", 40), ("@p2", 40)])
        # The receivers' union is the headline
        self.assertEqual(s["uptime_pct"], 50)

    def test_the_time_only_one_caster_covered(self):
        """Their spans less every other caster's, however the spans lie."""
        for case, own, others, sole in (
                ("nobody else", [(0, 30)], [], 30),
                ("apart", [(0, 30)], [(40, 50)], 30),
                ("touching", [(10, 30)], [(0, 10), (30, 50)], 20),
                ("inside theirs", [(10, 20)], [(0, 30)], 0),
                ("round theirs", [(0, 30)], [(10, 20)], 20),
                ("the same", [(0, 30)], [(0, 30)], 0),
                ("their own twice", [(0, 30), (10, 40)], [(35, 60)], 35),
                ("two others who overlap", [(0, 60)], [(10, 30), (20, 40)], 30)):
            with self.subTest(case):
                spans = ([_iv(*span, "@a", f"@p{i}") for i, span in enumerate(own)]
                         + [_iv(*span, f"@other{i}", "@p0") for i, span in enumerate(others)])
                line = next(line for line in summarise(spans, 100_000)["sources"] if line["name"] == "@a")
                self.assertEqual(line["sole_pct"], sole)

    def test_every_casters_shares_are_those_of_the_seconds_counted_one_by_one(self):
        """Any row over any window, in a fight of 100 s."""
        rnd = random.Random(582)
        for turn in range(300):
            window = None
            if turn % 2:
                cuts = sorted(rnd.sample(range(101), 4))
                window = [[cuts[0] * 1000, cuts[1] * 1000], [cuts[2] * 1000, cuts[3] * 1000]]
            measured = {s for start, end in window or [[0, 100_000]] for s in range(start // 1000, end // 1000)}
            spans, had = [], {}
            for _ in range(rnd.randint(1, 12)):
                start = rnd.randrange(100)
                end = min(100, start + rnd.randint(1, 40))
                caster = f"@c{rnd.randrange(4)}"
                spans.append(_iv(start, end, caster, f"@p{rnd.randrange(3)}"))
                had.setdefault(caster, set()).update(measured & set(range(start, end)))
            for line in summarise(spans, 100_000, window=window)["sources"]:
                own = had[line["name"]]
                others = set().union(*(theirs for caster, theirs in had.items() if caster != line["name"]))
                self.assertEqual((line["uptime_pct"], line["sole_pct"]),
                                 tuple(round(100 * len(part) / len(measured)) for part in (own, own - others)),
                                 (turn, line["name"], spans, window))

    def test_the_work_grows_with_the_spans_and_not_with_their_square(self):
        """Every span of a caster was held against every span of the others:
        twice the spans, four times the work, at each redraw of the fight
        with the row's pop-up open (issue #582)."""
        def handed(count):
            """The spans _union_ms is handed for a row of *count* that all overlap."""
            sizes = []

            def union(spans):
                spans = list(spans)
                sizes.append(len(spans))
                return _union_ms(spans)
            with mock.patch("effect_summary._union_ms", union):
                summarise([_iv(i, i + count, f"@c{i % 2}", "@tank") for i in range(count)], 1_000_000)
            return sum(sizes)
        self.assertLessEqual(handed(400), 2 * handed(200))

    def test_a_missing_caster_is_counted_not_dropped(self):
        s = summarise([_iv(0, 10, "", "Boss"), {"start_ms": 10_000, "end_ms": 20_000, "target": "Boss"},
                       _iv(20, 30, "unknown", "Boss"), _iv(30, 40, "@dd", "Boss")], 100_000)
        self.assertEqual([(l["name"], l["uptime_pct"], l["spans"]) for l in s["sources"]],
                         [(UNKNOWN_SOURCE, 30, 3), ("@dd", 10, 1)])

    def test_stacks_give_each_receivers_peak_and_time_at_it(self):
        s = summarise([_iv(0, 10, "@me", "@me", 1), _iv(10, 30, "@me", "@me", 3)],
                      100_000, stacks=True)
        self.assertEqual(s["targets"], [{"name": "@me", "uptime_pct": 30, "spans": 2,
                                         "max_stacks": 3, "at_max_pct": 20}])

    def test_over_the_time_that_counts(self):
        """Issue #422: a boss row's shares are of the time the group was
        hitting the boss, *window*; the spans are all of them."""
        window = [[0, 10_000], [40_000, 50_000]]
        s = summarise([_iv(5, 45, "@a", "Boss"), _iv(0, 8, "@b", "Boss"), _iv(20, 30, "@c", "Add")],
                      100_000, window=window)
        self.assertEqual(s["uptime_pct"], 75)  # 0-10 and 40-45 s of the 20 s
        self.assertEqual(s["sources"], [
            {"name": "@a", "uptime_pct": 50, "sole_pct": 35, "spans": 1},
            {"name": "@b", "uptime_pct": 40, "sole_pct": 25, "spans": 1},
            # Someone who had it up in none of that time is still named
            {"name": "@c", "uptime_pct": 0, "sole_pct": 0, "spans": 1}])
        self.assertEqual(s["targets"], [{"name": "Boss", "uptime_pct": 75, "spans": 2},
                                        {"name": "Add", "uptime_pct": 0, "spans": 1}])
        # A receiver's peak is the one in that time
        s = summarise([_iv(0, 5, "@a", "Boss", 2), _iv(5, 10, "@a", "Boss", 3), _iv(10, 30, "@a", "Boss", 5)],
                      100_000, stacks=True, window=window)
        self.assertEqual(s["targets"], [{"name": "Boss", "uptime_pct": 50, "spans": 3,
                                         "max_stacks": 3, "at_max_pct": 25}])

    def test_empty_and_zero_length(self):
        s = summarise([_iv(5, 5, "@a", "@b")], 100_000)
        self.assertEqual((s["uptime_pct"], s["sources"], s["targets"]), (0, [], []))
        self.assertEqual(summarise([], 0)["uptime_pct"], 0)


class TestMatrix(unittest.TestCase):

    def test_only_with_several_casters_and_receivers(self):
        self.assertIsNone(matrix([_iv(0, 10, "@a", "@x"), _iv(0, 10, "@b", "@x")], 100_000))
        self.assertIsNone(matrix([_iv(0, 10, "@a", "@x"), _iv(0, 10, "@a", "@y")], 100_000))
        grid = matrix([_iv(0, 10, "@a", "@x"), _iv(0, 20, "@b", "@y")], 100_000)
        self.assertEqual(grid, {"@a": {"@x": 10}, "@b": {"@y": 20}})
        grid = matrix([_iv(0, 10, "@a", "@x"), _iv(0, 20, "@b", "@y")], 100_000, window=[[5_000, 25_000]])
        self.assertEqual(grid, {"@a": {"@x": 25}, "@b": {"@y": 75}})


if __name__ == '__main__':
    unittest.main()
