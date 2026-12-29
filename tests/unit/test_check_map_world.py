"""The check of the map table's sizes against logs
(scripts/check_map_world.py): the grid's arithmetic, the verdicts, how a
log is read and the report, on made-up places, logs and tables. No test
here needs a real log or the game."""

import importlib.util
import json
import math
import random
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))

import check_map_world as check

import map_world

SHIPPED = REPO / "data" / "client" / "map_world.json"
NEW, OLD = "eso.made.2.1", "eso.made.2.0"


def grid(steps: int, lines) -> set:
    """Places of one side on a grid of *steps* steps as a log has them:
    each of *lines* as a share of the map with four decimals, in
    ten-thousandths."""
    return {int(f"{line / steps:.4f}".replace(".", "")) for line in lines}


def places(steps_across: int, steps_down: int, logs: int = 1) -> list:
    """One game version's places of a map, as collect() gives them: every
    line of the middle three fifths of both sides."""
    across = grid(steps_across, range(steps_across // 5, 4 * steps_across // 5))
    down = grid(steps_down, range(steps_down // 5, 4 * steps_down // 5))
    return [across, down, logs, len(across) * len(down)]


def table(maps: dict, rooms: dict | None = None) -> check.Table:
    return check.Table(maps, rooms or {}, "2026-01-01", "eso.made.2.1.3")


# ------------------------------------------------------------------ the grid --

@pytest.mark.parametrize("steps", [73, 460, 1234, 2061, 4771, 5901])
def test_a_grid_of_the_tables_size_passes(steps):
    values = grid(steps, range(steps // 5, 4 * steps // 5, 3))
    assert check.strength(values, steps) == pytest.approx(1.0, abs=0.06)


@pytest.mark.parametrize("steps", [460, 1234, 2061, 4771, 5901])
def test_a_size_a_tenth_off_fails(steps):
    values = grid(steps, range(steps // 5, 4 * steps // 5, 3))
    for wrong in (round(steps * 1.1), round(steps * 0.9)):
        assert abs(check.strength(values, wrong)) < 0.3 < check.PASS


@pytest.mark.parametrize("steps", [500, 1000, 3000, 5900])
def test_a_hundred_values_next_to_one_another_tell_a_size_one_percent_off(steps):
    """The claim the module makes for FEWEST."""
    values = grid(steps, range(steps // 3, steps // 3 + check.FEWEST))
    assert len(values) == check.FEWEST
    assert check.strength(values, steps) > 0.9
    for wrong in (round(steps * 1.01), round(steps * 0.99)):
        assert check.strength(values, wrong) < check.PASS


def test_a_place_off_the_grid_by_rounding_is_fine():
    """On a grid of 4,771 steps a line is 2.096 ten-thousandths from the
    next, so most places are written off their line, by up to half a
    ten-thousandth. The mean falls to what true_strength says and the
    strength stays 1."""
    steps = 4771
    lines = range(1000, 3800, 2)
    values = grid(steps, lines)
    off = [abs(value - line / steps * 10000) for value, line in zip(sorted(values), lines)]
    assert max(off) > 0.49 and sum(1 for miss in off if miss > 0.1) > len(off) / 2
    assert check.true_strength(steps) == pytest.approx(0.665, abs=0.001)
    assert check.strength(values, steps) == pytest.approx(1.0, abs=0.03)


def test_what_a_true_grid_gives_after_four_decimals():
    """The figures the module gives."""
    assert check.true_strength(0) == 1.0
    assert check.true_strength(2500) == pytest.approx(0.90, abs=0.005)
    assert check.true_strength(5000) == pytest.approx(0.64, abs=0.005)
    assert check.true_strength(check.WIDEST) == pytest.approx(0.17, abs=0.005)
    assert check.true_strength(check.STEPS) == pytest.approx(0.0, abs=1e-9)


def test_the_share_of_the_values_a_grid_writes():
    """All of a right size's, whatever the size and wherever on the side,
    and what chance gives of a wrong one's: the steps over 10,000."""
    for steps in (73, 510, 3333, 4000, 4999, 5000, 5001, 7499, 8500):
        assert check.written_share(grid(steps, range(steps // 5, 4 * steps // 5)), steps) == 1.0
        assert check.written_share(grid(steps, range(steps // 7, steps // 7 + 100)), steps) == 1.0
    for steps in (2061, 4771, 5901, 8251):
        values = grid(steps, range(steps // 5, 4 * steps // 5))
        for by in (0.9, 0.99, 1.01, 1.1):
            wrong = round(steps * by)
            assert check.written_share(values, wrong) == pytest.approx(wrong / 10_000, abs=0.08) and wrong < 9_900
    # What the mean cannot see, this cannot either: twice the size, and 10,000 less a size under 5,000
    assert check.written_share(grid(510, range(100, 400)), 2 * 510) == 1.0
    assert check.written_share(grid(4746, range(900, 3800)), 10_000 - 4746) == 1.0
    assert check.written_share(grid(5254, range(1000, 4200)), 10_000 - 5254) < 0.95
    assert check.written_share({2, 3, 7, 8}, 4000) == 1.0       # a line at 2.5 and one at 7.5: either way


def test_a_right_size_in_one_corner_of_a_map_that_nearly_divides_evenly():
    """Five hundred lines in a row of a side of 4,999 steps, where the
    rounding is at its worst: the mean is weak and the size is right."""
    corner = grid(4999, range(1000, 1500))
    assert check.strength(corner, 4999) == pytest.approx(0.25, abs=0.01) and check.written_share(corner, 4999) == 1.0
    made = table({7: (4999, 800), 8: (5011, 800), 9: (3333, 800)})
    verdict = check.judge(made, 3, 7, {NEW: [corner, grid(800, range(100, 700)), 1, 500]})
    assert verdict.what == check.OK and verdict.across.strength < check.PASS and verdict.across.written == 1.0
    lines, status = check.report([verdict], made, known={}, every=True)
    assert status == 0 and "strength 0.25 and 0.99, written lines 100% and 100%" in "\n".join(lines)
    # A size twelve steps off: its lines are not the ones written
    verdict = check.judge(made, 3, 8, {NEW: [corner, grid(800, range(100, 700)), 1, 500]})
    assert verdict.what == check.FAILS and verdict.across.written < 0.7
    # The other sizes with such a corner: 3,332 to 3,335
    third = grid(3333, range(1500, 1833))
    assert check.strength(third, 3333) < check.PASS
    assert check.judge(made, 3, 9, {NEW: [third, grid(800, range(100, 700)), 1, 333]}).what == check.OK


def test_the_values_a_side_needs():
    """The figures the module gives, and that a wrong size needs fewer."""
    assert [check.needed(steps) for steps in (0, 73, 2500, 5000, 5800)] == [check.FEWEST] * 5
    assert [check.needed(steps) for steps in (6000, 7500, check.WIDEST)] == [117, 600, 2432]
    assert check.needed(check.WIDEST) <= check.SAMPLE
    assert check.needed(5000, 0) == 42 and check.needed(0, 0) == 0
    for steps in (5000, 6000, 7500, check.WIDEST):
        wrong = (check.SPREADS / (check.PASS * check.true_strength(steps))) ** 2 / 2
        assert wrong < check.needed(steps)


def test_just_the_values_needed_keep_a_right_size_over_the_line():
    """Fifty draws of just the values a side of 7,499 steps needs, on lines
    taken at random: a right size stays over PASS, and a size 1% or a
    tenth off stays well under it."""
    steps, some = 7499, random.Random(11)
    got = [check.strength(grid(steps, some.sample(range(steps), check.needed(steps))), steps) for _ in range(50)]
    assert min(got) > check.PASS + 0.1 and 0.95 < sum(got) / len(got) < 1.05
    assert max(abs(check.strength(grid(steps, some.sample(range(steps), check.needed(steps))), round(steps * by)))
               for by in (0.9, 0.99, 1.01, 1.1) for _ in range(10)) < check.PASS - 0.2


def test_a_grid_that_starts_between_two_units_is_no_pass():
    """The right step, half a step from the map's edge."""
    steps = 600
    values = {int(f"{(line + 0.5) / steps:.4f}".replace(".", "")) for line in range(100, 500)}
    assert check.strength(values, steps) < -0.9


def test_what_the_mean_cannot_see():
    """A size that is a whole multiple of the true one is as strong, and
    so is 10,000 less the true size: its strength is the table's size
    over the true one. whole_part() and off_the_lesser() tell those."""
    values = grid(510, range(100, 400))
    assert check.strength(values, 2 * 510) > 0.95
    assert check.strength(values, 3 * 510) > 0.95
    for true in (4001, 4118, 4746, 5254, 5882, 5999):
        values = grid(true, range(true // 5, 4 * true // 5))
        assert check.strength(values, 10_000 - true) == pytest.approx((10_000 - true) / true, abs=0.01)
    assert check.strength(grid(5870, range(1000, 4800)), 10_000 - 5870) > check.PASS
    assert check.strength(grid(5900, range(1000, 4800)), 10_000 - 5900) < check.PASS


def test_what_the_check_cannot_see():
    """The figures the module gives. The lines of 5,000 and of 5,001 steps
    are written alike for the first quarter of a side, so places in that
    corner pass either size. And a grid of 5,015 steps has 30 lines that
    the one of 4,985 has not: too few to tell the two by."""
    assert check.written_share({2 * line for line in range(1250)}, 5001) == 1.0
    assert check.written_share({2 * line for line in range(1251, 1500)}, 5001) == 0.0
    down = grid(800, range(100, 700))
    corner = [grid(5000, range(200, 1200)), down, 1, 1000]
    assert check.judge(table({7: (5001, 800)}), 3, 7, {NEW: corner}).what == check.OK
    assert check.off_the_lesser(grid(5015, range(5016)), 5015) == (30, 30.0)
    lesser = [grid(4985, range(1000, 4000)), down, 1, 3000]
    assert check.off_the_lesser(lesser[0], 5015) == (0, pytest.approx(17.9, abs=0.05))
    assert check.judge(table({7: (5015, 800)}), 3, 7, {NEW: lesser}).what == check.OK


def test_a_right_size_is_not_always_one():
    """Where the steps divide 10,000 evenly every place is written exactly:
    the mean is 1, and the strength is 1 over what a true grid gives. At a
    simple part of 10,000 the four decimals round unevenly all along, and
    next to a size that divides evenly a part of the side gives more or
    less than the whole. All of it passes."""
    assert check.strength(grid(5000, range(1000, 4000)), 5000) == pytest.approx(math.pi / 2)
    assert check.strength(grid(2500, range(500, 2000)), 2500) == pytest.approx(1.11, abs=0.005)
    for steps, gives in ((4999, 0.87), (5001, 0.87), (4000, 0.86), (3333, 0.88), (2499, 1.02)):
        got = check.strength(grid(steps, range(steps // 5, 4 * steps // 5)), steps)
        assert got == pytest.approx(gives, abs=0.01) and got > check.PASS
    assert check.strength(grid(4999, range(4999 // 5)), 4999) == pytest.approx(1.19, abs=0.01)
    assert check.strength(grid(4999, range(5000)), 4999) == pytest.approx(1.00, abs=0.01)
    assert check.strength(grid(4000, range(4001)), 4000) == pytest.approx(0.86, abs=0.01)
    assert check.judge(table({7: (5000, 4999)}), 3, 7, {NEW: places(5000, 4999)}).what == check.OK


# -------------------------------------------------- the size the logs suggest --

@pytest.mark.parametrize("steps", [73, 510, 511, 1886, 3195, 4746, 5254, 5901])
def test_the_size_the_logs_suggest_is_the_grids(steps):
    assert check.suggested(grid(steps, range(steps // 5, 4 * steps // 5))) == steps


def test_the_size_of_places_in_a_small_part_of_the_map():
    """A hundred and fifty lines of 3,000, a twentieth of the map: the
    sizes two steps to either side are nearly as strong."""
    values = grid(3000, range(1500, 1650))
    assert check.strength(values, 2998) > check.LIKE
    assert check.suggested(values) == 3000


def test_twice_the_size_is_not_suggested():
    values = grid(700, range(100, 600))
    assert check.strength(values, 1400) > check.LIKE
    assert check.suggested(values) == 700


def test_places_on_every_third_line_suggest_a_third_of_the_size():
    """What the suggestion cannot know: units that stood on every third
    line only are on a grid of a third of the steps."""
    assert check.suggested(grid(510, range(102, 408, 3))) == 170


def test_places_on_no_grid_suggest_no_size():
    values = set(random.Random(7).sample(range(2000, 8000), 600))
    assert check.suggested(values) is None
    assert check.suggested(set()) is None
    assert check.suggested({5000}) is None


# ------------------------------------------------------------------ verdicts --

def test_a_map_of_the_tables_size_is_ok():
    verdict = check.judge(table({7: (1000, 800)}), 3, 7, {NEW: places(1000, 800, logs=4)})
    assert (verdict.what, verdict.room, verdict.logs, verdict.version) == (check.OK, None, 4, NEW)
    assert (verdict.across.steps, verdict.down.steps) == (1000, 800)
    assert verdict.across.values == 600 and verdict.down.values == 480
    assert verdict.across.strength == pytest.approx(1.0, abs=0.02)
    assert verdict.down.strength == pytest.approx(1.0, abs=0.02)
    assert verdict.across.suggested is None and verdict.down.suggested is None


def test_a_map_a_tenth_off_fails_with_the_size_the_logs_suggest():
    verdict = check.judge(table({7: (1100, 800)}), 3, 7, {NEW: places(1000, 800)})
    assert verdict.what == check.FAILS
    assert abs(verdict.across.strength) < 0.3 and verdict.across.suggested == 1000
    assert verdict.down.strength > 0.95 and verdict.down.suggested is None


def test_too_few_places_is_no_verdict():
    """A side with fewer than FEWEST values says nothing, whatever the
    table gives it. The other side is asked all the same."""
    few = [grid(1000, range(300, 399)), grid(800, range(100, 700)), 1, 99]
    verdict = check.judge(table({7: (1100, 800)}), 3, 7, {NEW: few})
    assert verdict.what == check.FEW
    assert (verdict.across.values, verdict.down.values) == (99, 600)
    assert verdict.across.strength is None and verdict.across.written is None and verdict.across.why == ""
    assert verdict.down.written == 1.0 and verdict.down.why == ""
    enough = [grid(1000, range(300, 400)), grid(800, range(100, 700)), 1, 100]
    assert check.judge(table({7: (1000, 800)}), 3, 7, {NEW: enough}).what == check.OK
    # FEWEST values that are not on the table's grid fail the map, though its other side has too few
    other = [grid(1000, range(300, 400)), grid(800, range(100, 199)), 1, 99]
    verdict = check.judge(table({7: (1100, 800)}), 3, 7, {NEW: other})
    assert (verdict.what, verdict.across.why, verdict.across.suggested) == (check.FAILS, check.OFF, 1000)
    assert verdict.down.why == "" and verdict.down.written is None
    assert check.judge(table({7: (1000, 800)}), 3, 7, {NEW: other}).what == check.FEW


def test_a_wrong_size_that_needs_more_values_than_there_are_fails():
    """A table that gives a side a tenth too many steps makes it need 586
    values where its true size needs 271. With 300 the map would be one
    with too few places: its values are asked, and are not on that grid."""
    assert check.needed(6800) <= 300 < check.needed(7480)
    across = grid(6800, random.Random(5).sample(range(6800), 300))
    versions = {NEW: [across, grid(800, range(100, 700)), 1, 300]}
    assert check.judge(table({7: (6800, 800)}), 3, 7, versions).what == check.OK
    verdict = check.judge(table({7: (7480, 800)}), 3, 7, versions)
    assert (verdict.what, verdict.across.why, verdict.across.suggested) == (check.FAILS, check.OFF, 6800)
    assert verdict.across.written < 0.9 and verdict.down.why == ""


def test_a_side_too_wide_is_no_verdict_unless_its_places_lie_on_a_grid():
    """A side over WIDEST is not tested: on a map that wide, places next
    to one another have every value. Places on a grid say that the table
    is wrong."""
    wide = table({7: (check.WIDEST + 1, 800), 8: (check.WIDEST, 800), 9: (12_000, 800), 10: (11_802, 800)})
    down = grid(800, range(100, 700))
    every = {NEW: [set(range(4000, 4300)), down, 1, 300]}
    for chart in (7, 9):
        verdict = check.judge(wide, 3, chart, every)
        assert verdict.what == check.WIDE and verdict.across.strength is None and verdict.across.why == ""
        assert verdict.down.written == 1.0      # the side that can be is measured
    verdict = check.judge(wide, 3, 8, {NEW: places(check.WIDEST, 800)})
    assert verdict.what == check.OK and verdict.across.written == 1.0       # WIDEST itself is tested
    # A map of 1,000 steps that the table gives 8,501, and one of 5,901 that it gives twice that
    verdict = check.judge(wide, 3, 7, {NEW: places(1000, 800)})
    assert (verdict.what, verdict.across.why, verdict.across.suggested) == (check.FAILS, check.GRID, 1000)
    assert verdict.across.strength is None and verdict.down.why == ""
    verdict = check.judge(wide, 3, 10, {NEW: places(5901, 800)})
    assert (verdict.what, verdict.across.why, verdict.across.suggested) == (check.FAILS, check.GRID, 5901)
    # Fewer than FEWEST values on the wide side say nothing
    verdict = check.judge(wide, 3, 7, {NEW: [grid(1000, range(300, 399)), down, 1, 99]})
    assert verdict.what == check.WIDE and verdict.across.suggested is None


def test_a_size_named_for_a_wide_side_must_write_its_values():
    """A hundred values in a row about the middle of a wide map: the mean
    is strong for a grid of 20 steps, whose lines are 500 apart, and that
    is no grid they lie on."""
    cluster = set(range(4950, 5050))
    assert check.suggested(cluster) == 20 and check.written_share(cluster, 20) == 0.01
    verdict = check.judge(table({7: (12_000, 800)}), 3, 7, {NEW: [cluster, grid(800, range(100, 700)), 1, 100]})
    assert verdict.what == check.WIDE and verdict.across.why == "" and verdict.across.suggested is None


def test_a_side_fails_on_its_written_lines_whatever_its_strength():
    """The mean passes a size two steps off for places in one corner, and
    10,000 less a size over 5,000: the lines written do not."""
    down = grid(800, range(100, 700))
    corner = grid(2341, range(200))
    for wrong in (2339, 2343):
        assert check.strength(corner, wrong) > 0.8 > check.PASS and check.written_share(corner, wrong) < 0.7
        verdict = check.judge(table({7: (wrong, 800)}), 3, 7, {NEW: [corner, down, 1, 200]})
        assert (verdict.what, verdict.across.why, verdict.across.suggested) == (check.FAILS, check.OFF, 2341)
    assert check.judge(table({7: (2341, 800)}), 3, 7, {NEW: [corner, down, 1, 200]}).what == check.OK
    across = grid(5371, range(1000, 4300))
    assert check.strength(across, 4629) == pytest.approx(0.86, abs=0.005)
    assert check.written_share(across, 4629) == pytest.approx(0.86, abs=0.005)
    verdict = check.judge(table({7: (4629, 800)}), 3, 7, {NEW: [across, down, 1, 3300]})
    assert (verdict.what, verdict.across.why, verdict.across.suggested) == (check.FAILS, check.OFF, 5371)


def test_a_few_stray_values_are_let_by():
    """EXACT of a side's values are to be written lines: 6 strays among
    606 values pass, 7 among 607 do not."""
    lines, down = grid(1000, range(200, 800)), grid(800, range(100, 700))
    made = table({7: (1000, 800)})
    for strays, what in ((6, check.OK), (7, check.FAILS), (32, check.FAILS)):
        across = lines | {2005 + 10 * stray for stray in range(strays)}
        verdict = check.judge(made, 3, 7, {NEW: [across, down, 1, len(across)]})
        assert verdict.what == what and (verdict.across.written >= check.EXACT) == (what == check.OK)
    assert verdict.across.written == pytest.approx(0.949, abs=0.001) and verdict.across.strength > 0.9
    # Just EXACT of them is enough: one stray among a hundred
    across = grid(1000, range(300, 399)) | {2005}
    verdict = check.judge(made, 3, 7, {NEW: [across, down, 1, 100]})
    assert (verdict.what, verdict.across.values, verdict.across.written) == (check.OK, 100, check.EXACT)


def test_a_size_10000_less_the_true_one_fails():
    """A table that gives 5,371 steps to a side of 4,629: every value is a
    written line of its grid, and the mean is the table's size over the
    true one. But none is one of the lines that only the larger grid
    has."""
    down = grid(800, range(100, 700))
    for lines in (range(900, 3700), range(900, 1050)):
        across = grid(4629, lines)
        assert check.written_share(across, 5371) == 1.0 and check.strength(across, 5371) == pytest.approx(1.16, abs=0.005)
        verdict = check.judge(table({7: (5371, 800)}), 3, 7, {NEW: [across, down, 1, len(across)]})
        assert (verdict.what, verdict.across.why, verdict.across.suggested) == (check.FAILS, check.LESS, 4629)
        assert check.judge(table({7: (4629, 800)}), 3, 7, {NEW: [across, down, 1, len(across)]}).what == check.OK
    # A right side of 5,371 steps has such lines, as many as are due
    for lines in (range(1000, 4300), range(1000, 1150)):
        across = grid(5371, lines)
        off, due = check.off_the_lesser(across, 5371)
        assert due >= check.DUE and off == pytest.approx(due, abs=1)
        assert check.judge(table({7: (5371, 800)}), 3, 7, {NEW: [across, down, 1, len(across)]}).what == check.OK


def test_the_values_due_off_the_lesser_grid():
    """About 2 - 10,000 / w of a grid's lines, and none for a grid of
    5,000 steps or fewer. A stray value or two do not hide a lesser grid,
    and too few values due are no verdict."""
    assert check.off_the_lesser(grid(5001, range(5002)), 5001) == (2, 2.0)
    assert check.off_the_lesser(grid(5371, range(5372)), 5371) == (742, 742.0)
    assert check.off_the_lesser(grid(8500, range(8501)), 8500) == (7000, 7000.0)
    assert check.off_the_lesser(grid(1000, range(100, 400)), 1000) == (0, 0.0)
    assert check.off_the_lesser(grid(5000, range(1000, 4000)), 5000) == (0, 0.0)
    assert check.off_the_lesser(set(range(100)), check.STEPS) == (0, 0.0)
    down = grid(800, range(100, 700))
    # At 6,000 steps the lesser grid's lines are 2.5 apart and count for the value either side: nothing is due
    across = grid(6000, range(1200, 4800))
    assert check.off_the_lesser(across, 6000) == (0, 0.0) and check.written_share(across, 4000) == 1.0
    assert check.judge(table({7: (6000, 800)}), 3, 7, {NEW: [across, down, 1, 3600]}).what == check.OK
    # Nor at three sizes more of all from 5,001 to 8,500, whichever of the two the table has
    for steps in (5008, 5040, 5200):
        whole = grid(steps, range(steps + 1))
        assert check.off_the_lesser(whole, steps) == (0, 0.0), steps
        assert check.written_share(whole, 10_000 - steps) == 1.0, steps
    assert check.written_share(grid(5025, range(5026)), 4975) >= check.EXACT       # nor next to 5,000
    assert check.written_share(grid(5026, range(5027)), 4974) < check.EXACT
    # At 7,600 a sixth of them are, and that is in what is due
    off, due = check.off_the_lesser(grid(7600, range(7601)), 7600)
    assert (off, due) == (4800, 4800.0) and 7601 * (2 - 10_000 / 7600) == pytest.approx(5201, abs=1)
    strays = grid(4629, range(900, 3700)) | {2001, 4002}
    assert check.off_the_lesser(strays, 5371)[0] == 2
    verdict = check.judge(table({7: (5371, 800)}), 3, 7, {NEW: [strays, down, 1, len(strays)]})
    assert (verdict.what, verdict.across.why) == (check.FAILS, check.LESS)
    # 144 values are due 19.9 and 145 are due 20.03: DUE is 20
    for count, what in ((144, check.OK), (145, check.FAILS)):
        across = grid(4629, range(900, 900 + count))
        assert (check.off_the_lesser(across, 5371)[1] >= check.DUE) == (what == check.FAILS)
        assert check.judge(table({7: (5371, 800)}), 3, 7, {NEW: [across, down, 1, count]}).what == what
    # A tenth of what is due, and one more than that: 1,000 values of 6,400 steps are due 437.4
    lesser = sorted(grid(3600, range(1000, 2000)))
    more = sorted(value for value in grid(6400, range(4000, 4400)) if check.off_the_lesser({value}, 6400)[0])
    across = set(lesser[:957] + more[:43])
    assert len(across) == 1000 and check.off_the_lesser(across, 6400) == (43, pytest.approx(437.4, abs=0.05))
    assert check.judge(table({7: (6400, 800)}), 3, 7, {NEW: [across, down, 1, 1000]}).across.why == check.LESS
    across = set(lesser[:956] + more[:44])
    assert len(across) == 1000 and check.off_the_lesser(across, 6400)[0] == 44
    verdict = check.judge(table({7: (6400, 800)}), 3, 7, {NEW: [across, down, 1, 1000]})
    assert (verdict.what, verdict.across.why, verdict.across.written) == (check.OK, "", 1.0)


def test_a_whole_multiple_of_the_true_size_fails():
    """Twice and three times the true size have a line wherever the true
    grid has one. The values are then all on every second or third line."""
    down = grid(800, range(100, 700))
    for times in (2, 3, 6):
        verdict = check.judge(table({7: (1000 * times, 800)}), 3, 7, {NEW: places(1000, 800)})
        assert verdict.across.written == 1.0 and verdict.across.strength > 0.95
        assert (verdict.what, verdict.across.why, verdict.across.suggested) == (check.FAILS, check.PART, 1000)
        assert verdict.down.why == ""
    assert check.whole_part(grid(1000, range(200, 800)), 1000) is None      # a right side: half its lines at most
    assert check.written_share(grid(1000, range(200, 800)), 500) == pytest.approx(0.5, abs=0.01)
    assert check.whole_part(grid(510, range(100, 400)), 1020) == 510
    assert check.whole_part(grid(510, range(100, 400)), 1021) is None       # no whole part of it
    # No part under LEAST steps is looked at, and a part of just LEAST is
    assert check.whole_part(grid(20, range(21)), 40) == 20 and check.whole_part(grid(19, range(20)), 38) is None
    # A room's own map: the size times the scale is what is doubled
    rooms = {(3, 7): (103, 2.0, 1.0)}
    verdict = check.judge(table({7: (1000, 800)}, rooms), 3, 7, {NEW: [grid(1000, range(200, 800)), down, 1, 600]})
    assert (verdict.what, verdict.across.steps, verdict.across.suggested) == (check.FAILS, 2000, 1000)


def test_a_wide_side_needs_more_values():
    """A side of 7,499 steps needs 600: with 599 the map is not judged,
    with 600 it is, and a size a tenth off then fails with the size the
    logs have."""
    steps, some = 7499, random.Random(2)
    assert check.needed(steps) == 600
    lines = some.sample(range(steps), 600)
    down = grid(800, range(100, 700))
    wide = table({7: (steps, 800), 8: (round(steps * 0.9), 800)})
    verdict = check.judge(wide, 3, 7, {NEW: [grid(steps, lines[:599]), down, 1, 599]})
    assert verdict.what == check.FEW and verdict.across.written == 1.0 and verdict.across.why == ""
    verdict = check.judge(wide, 3, 7, {NEW: [grid(steps, lines), down, 1, 600]})
    assert verdict.what == check.OK and verdict.across.strength == pytest.approx(1.0, abs=0.3)
    verdict = check.judge(wide, 3, 8, {NEW: [grid(steps, range(1500, 6000)), down, 1, 4500]})
    assert verdict.what == check.FAILS and verdict.across.suggested == steps
    # A newer client with places enough for a narrow side, and not for this one
    versions = {NEW: [grid(steps, lines[:300]), down, 1, 300], OLD: [grid(steps, lines), down, 2, 600]}
    assert check.judge(wide, 3, 7, versions).version == OLD


def test_a_size_is_suggested_only_as_far_as_the_values_reach():
    """Three hundred values are enough for a size up to 6,890 steps: a
    wider grid is not looked for with them."""
    some = random.Random(4)
    assert check.needed(6890, 0) <= 300 < check.needed(6900, 0)
    assert check.suggested(grid(6800, some.sample(range(6800), 300))) == 6800
    assert check.suggested(grid(7499, some.sample(range(7499), 300))) is None
    assert check.suggested(grid(7499, some.sample(range(7499), 700))) == 7499


def test_a_map_the_table_does_not_have():
    verdict = check.judge(table({7: (1000, 800)}), 3, 9, {NEW: places(1000, 800)})
    assert verdict.what == check.UNKNOWN and verdict.across.values == 600


def test_a_rooms_own_map_is_tested_at_the_rooms_scale():
    """The whole part of the size times the scale: 460 at 1.108728 and
    1.112014 is 510.01 and 511.5."""
    rooms = {(3, 7): (103, 1.108728, 1.112014)}
    moved = table({7: (460, 460)}, rooms)
    assert check.grid_of(moved, 3, 7) == (510, 511, 103)
    verdict = check.judge(moved, 3, 7, {NEW: places(510, 511)})
    assert (verdict.what, verdict.room) == (check.OK, 103)
    # The same places against the table without its rooms
    verdict = check.judge(table({7: (460, 460)}), 3, 7, {NEW: places(510, 511)})
    assert verdict.what == check.FAILS
    assert (verdict.across.suggested, verdict.down.suggested) == (510, 511)


def test_a_room_of_another_zone_leaves_the_map_as_it_is():
    moved = table({7: (460, 460)}, {(3, 7): (103, 1.108728, 1.112014)})
    assert check.grid_of(moved, 4, 7) == (460, 460, None)
    assert check.grid_of(moved, 3, 8) is None


def test_a_map_is_judged_by_the_newest_client_that_has_places_enough():
    """The game made the map a tenth larger between two versions."""
    versions = {OLD: places(1000, 800, logs=9), NEW: places(1100, 880, logs=2)}
    verdict = check.judge(table({7: (1100, 880)}), 3, 7, versions)
    assert (verdict.what, verdict.version, verdict.logs) == (check.OK, NEW, 2)
    verdict = check.judge(table({7: (1000, 800)}), 3, 7, versions)
    assert (verdict.what, verdict.version) == (check.FAILS, NEW)
    assert (verdict.across.suggested, verdict.down.suggested) == (1100, 880)
    # The newest has too few: the one before it is asked
    versions[NEW] = [grid(1100, range(300, 350)), grid(880, range(300, 350)), 1, 50]
    verdict = check.judge(table({7: (1000, 800)}), 3, 7, versions)
    assert (verdict.what, verdict.version, verdict.logs) == (check.OK, OLD, 9)
    # None has enough: the fullest is named
    versions[OLD] = [grid(1000, range(300, 380)), grid(800, range(300, 380)), 3, 80]
    verdict = check.judge(table({7: (1000, 800)}), 3, 7, versions)
    assert (verdict.what, verdict.version, verdict.across.values) == (check.FEW, OLD, 80)


def test_which_version_is_the_newer():
    assert check.newness("eso.live.12.10") > check.newness("eso.live.12.9") > check.newness("eso.live.11.30")
    assert check.newness("") == ()


# ------------------------------------------------------------------ the logs --

def state(unit: int, across: float, down: float) -> str:
    """A unit's ten fields as a log line has them."""
    return f"{unit},100/100,50/50,60/60,0/500,1000/1000,0,{across:.4f},{down:.4f},1.5000"


def hit(at: int, across: float, down: float, target: str = "*") -> str:
    return f"{at},COMBAT_EVENT,DAMAGE,GENERIC,1,10,0,77,88,{state(1, across, down)},{target}"


def a_log(path: Path, lines) -> Path:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\r\n")
    return path


def test_a_log_is_read_by_version_zone_and_map(tmp_path):
    log = a_log(tmp_path / "a.log", [
        '1,BEGIN_LOG,1700000000000,15,"Somewhere","en","eso.made.2.1"',
        '2,ZONE_CHANGED,3,"A Zone",VETERAN',
        hit(3, 0.9000, 0.9000),                                         # before the zone's first map
        '4,MAP_CHANGED,7,"A Map","made/map_base"',
        hit(5, 0.1000, 0.2000),
        hit(6, 0.1000, 0.2000),                                         # the same place again
        hit(7, 0.3000, 0.4000, state(2, 0.5000, 0.6000)),               # the target's place too
        hit(8, 0.0000, 0.0000, state(2, 0.0000, 0.0000)),               # no place
        f"9,EFFECT_CHANGED,GAINED,1,77,88,{state(1, 0.1100, 0.2100)},{state(2, 0.1200, 0.2200)}",
        f"10,BEGIN_CAST,0,F,77,88,{state(1, 0.1300, 0.2300)},*",
        f"11,HEALTH_REGEN,456,{state(1, 0.1400, 0.2400)}",
        hit(12, 1.4999, -0.4999),                                       # off the map, less than half a map
        hit(13, 1.5000, -0.5000),                                       # half a map off: not read
        "14,COMBAT_EVENT,DAMAGE,GENERIC,1,10,0,77",                     # a line cut short
        hit(15, float("nan"), 0.5000).replace("nan", "x.y"),            # no number
        '16,MAP_CHANGED,8,"A Map, Too","made/other_base"',              # a comma in a name
        hit(17, 0.7000, 0.8000),
        '18,ZONE_CHANGED,4,"Another Zone",NONE',
        hit(19, 0.9100, 0.9100),                                        # no map yet in this zone
        '20,MAP_CHANGED,7,"A Map","made/map_base"',
        hit(21, 0.2500, 0.3500),
        "22,END_LOG",
        '23,BEGIN_LOG,1700000900000,15,"Somewhere","en","eso.made.2.0"',
        hit(24, 0.9200, 0.9200),                                        # a session with no zone yet
        '25,ZONE_CHANGED,3,"A Zone",VETERAN',
        '26,MAP_CHANGED,7,"A Map","made/map_base"',
        hit(27, 0.6500, 0.7500),
        "garbage",
    ])
    # Eleven places read on the first map: the count has the two whose
    # values are then left out, half a map off and no number
    assert check.scan(log) == {
        (NEW, 3, 7): ({1000, 3000, 5000, 1100, 1200, 1300, 1400, 14999},
                      {2000, 4000, 6000, 2100, 2200, 2300, 2400, -4999, 5000}, 11),
        (NEW, 3, 8): ({7000}, {8000}, 1),
        (NEW, 4, 7): ({2500}, {3500}, 1),
        (OLD, 3, 7): ({6500}, {7500}, 1),
    }


def a_grid_log(path: Path, zone: int, chart: int, steps_across: int, steps_down: int, version: str = NEW) -> Path:
    """A log with 150 places on a map's grid, each on the next line of
    both sides."""
    lines = [f'1,BEGIN_LOG,1700000000000,15,"Somewhere","en","{version}"', f'2,ZONE_CHANGED,{zone},"A Zone",NONE',
             f'3,MAP_CHANGED,{chart},"A Map","made/map_base"']
    lines += [hit(10 + n, (steps_across // 4 + n) / steps_across, (steps_down // 4 + n) / steps_down)
              for n in range(150)]
    return a_log(path, lines)


def test_logs_are_named_by_folder_by_list_and_by_file(tmp_path):
    folder = tmp_path / "logs"
    folder.mkdir()
    one, two = a_log(folder / "b.log", ["x"]), a_log(folder / "a.log", ["x"])
    (folder / "notes.txt").write_text("no log", encoding="utf-8")
    listed = tmp_path / "set.tsv"
    listed.write_text(f"# a list\n\nwhy\t{one}\n{two}\n", encoding="utf-8")
    assert check.logs_from([folder]) == [two, one]
    assert check.logs_from([listed, str(one)]) == [one, two, one]


def test_a_place_on_the_maps_very_edge_is_a_place(tmp_path):
    """Only 0, 0 is how the log writes a unit with no place: one side at
    0.0000 is the map's edge, for the line's first unit and its second."""
    log = a_log(tmp_path / "a.log", [
        '1,BEGIN_LOG,1700000000000,15,"Somewhere","en","eso.made.2.1"',
        '2,ZONE_CHANGED,3,"A Zone",VETERAN',
        '3,MAP_CHANGED,7,"A Map","made/map_base"',
        hit(4, 0.0000, 0.5000),
        hit(5, 0.2500, 0.0000),
        hit(6, 0.0000, 0.0000, state(2, 0.0000, 0.7500)),
        hit(7, 0.0000, 0.0000, state(2, 0.1250, 0.0000)),
    ])
    assert check.scan(log) == {(NEW, 3, 7): ({0, 2500, 1250}, {5000, 0, 7500}, 4)}


@pytest.mark.parametrize("workers", [1, 2])
def test_the_logs_places_are_gathered_by_map_and_version(tmp_path, workers):
    """By one worker and by a pool of two, as a real run reads them."""
    logs = [a_grid_log(tmp_path / "a.log", 3, 7, 1000, 800), a_grid_log(tmp_path / "b.log", 3, 7, 1000, 800),
            a_grid_log(tmp_path / "c.log", 3, 7, 900, 700, OLD), a_grid_log(tmp_path / "d.log", 5, 7, 400, 300)]
    gone = tmp_path / "260101120000-Some-Name-1.log"
    gone.mkdir()
    found, unread = check.collect([*logs, gone], workers=workers)
    assert len(unread) == 1 and unread[0].startswith("260101120000: ") and sorted(found) == [(3, 7), (5, 7)]
    across, down, count, read = found[3, 7][NEW]
    assert (len(across), len(down), count, read) == (150, 150, 2, 300)
    assert found[3, 7][OLD][2:] == [1, 150] and found[5, 7][NEW][2:] == [1, 150]


def test_a_log_that_cannot_be_read_is_named_by_its_stamp_alone(tmp_path):
    gone = tmp_path / "260101120000-Some-Name-1.log"
    gone.mkdir()        # a folder where a log should be: it cannot be opened
    found, unread = check.collect([gone], workers=1)
    assert found == {} and len(unread) == 1
    assert unread[0].startswith("260101120000: ") and "Name" not in unread[0]


# ---------------------------------------------------------------- the table --

def a_table(path: Path, maps: dict, rooms: dict | None = None) -> Path:
    path.write_text(json.dumps({"generated": "2026-01-01", "client": "eso.made.2.1.3", "zones": {"3": [1, 1, 0, 0]},
                                "maps": maps, "floors": {}, "rooms": rooms or {}}), encoding="utf-8")
    return path


def test_the_table_is_read(tmp_path):
    room = [3, 7, 0, 100, 0, 100, 0, 0, 5000, 6000, 1.5, 1.25]
    path = a_table(tmp_path / "t.json", {"7": [460, 470, 10, 20], "8": [0, 0, 0, 0], "9": [1, 2, 3], "10": "x"},
                   {"105": room, "103": room, "50": [3, 0, 0, 1, 0, 1, 0, 0, 0, 0, 2.0, 2.0],
                    "60": [3, 8, 0, 1, 0, 1, 0, 0, 0, 0, 0, 1.0], "61": [3, 8]})
    got = check.read_table(path)
    assert got.maps == {7: (460, 470)}                  # a map without a size is none
    assert got.own == {(3, 7): (103, 1.5, 1.25)}        # the lowest id of those that name a map
    assert (got.date, got.client) == ("2026-01-01", "eso.made.2.1.3")
    assert check.grid_of(got, 3, 7) == (690, 587, 103)
    # A room whose box does not lie on the map it names has no map of its own, as in the app
    away = [3, 7, 5000, 5100, 5000, 5100, 0, 0, -4000, -4000, 2.0, 2.0]
    half = [3, 7, -40, 60, 20, 120, 0, 0, 0, 0, 3.0, 3.0]        # half of its box is on the map: enough
    path = a_table(tmp_path / "t.json", {"7": [460, 470, 10, 20]}, {"90": away, "103": room})
    assert check.read_table(path).own == {(3, 7): (103, 1.5, 1.25)}
    path = a_table(tmp_path / "t.json", {"7": [460, 470, 10, 20]}, {"90": away})
    assert check.read_table(path).own == {} and check.grid_of(check.read_table(path), 3, 7) == (460, 470, None)
    path = a_table(tmp_path / "t.json", {"7": [460, 470, 10, 20]}, {"90": half, "103": room})
    assert check.read_table(path).own == {(3, 7): (90, 3.0, 3.0)}
    half[2:4] = -41, 59                                         # and a little under half is not
    path = a_table(tmp_path / "t.json", {"7": [460, 470, 10, 20]}, {"90": half, "103": room})
    assert check.read_table(path).own == {(3, 7): (103, 1.5, 1.25)}
    # A zone the file has no row for cannot be asked: the room keeps its map
    other = [4, 7, 5000, 5100, 5000, 5100, 0, 0, 0, 0, 2.0, 2.0]
    path = a_table(tmp_path / "t.json", {"7": [460, 470, 10, 20]}, {"90": other})
    assert check.read_table(path).own == {(4, 7): (90, 2.0, 2.0)}
    assert check.OWN == map_world.OWN
    (tmp_path / "old.json").write_text(json.dumps({"maps": {"7": [460, 470, 10, 20]}}), encoding="utf-8")
    assert check.read_table(tmp_path / "old.json") == check.Table({7: (460, 470)}, {})    # a file without rooms
    for text in ("[]", "{}", '{"maps": []}', "no json"):
        (tmp_path / "bad.json").write_text(text, encoding="utf-8")
        with pytest.raises(ValueError):
            check.read_table(tmp_path / "bad.json")


def test_the_shipped_table_is_read_as_the_app_reads_it():
    """The script reads the file itself, so that --table can name another:
    what it takes from the shipped one is what map_world has."""
    mine, theirs = check.read_table(SHIPPED), map_world._table()
    assert mine.maps == {key: row[:2] for key, row in theirs.maps.items()} and len(mine.maps) > 2000
    assert mine.own == {key: (room.key, *room.scale) for key, room in theirs.own.items()} and len(mine.own) > 100
    assert mine.date and mine.client.startswith("eso.")


def test_every_known_exception_is_a_map_of_the_table():
    shipped = check.read_table(SHIPPED)
    for (zone, chart), why in check.KNOWN.items():
        assert check.grid_of(shipped, zone, chart) is not None and why.strip()


def test_the_table_is_dated_in_the_bundles_stamp():
    """About's data dates and stamp_data_version.py --check know the table
    as they know the other files read from the client."""
    spec = importlib.util.spec_from_file_location("stamp_data_version", REPO / "scripts" / "stamp_data_version.py")
    stamp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stamp)
    assert "data/client/map_world.json" in [file for _name, file in stamp.TABLES]
    stamped = json.loads((REPO / "data" / "version.json").read_text(encoding="utf-8"))
    row = next(row for row in stamped["tables"] if row["file"] == "data/client/map_world.json")
    assert row["generated"] == json.loads(SHIPPED.read_text(encoding="utf-8"))["generated"]


# --------------------------------------------------------------- the report --

def verdicts_of(maps: dict, found: dict, rooms: dict | None = None) -> tuple:
    made = table(maps, rooms)
    return check.judged(made, found), made


def test_the_report_counts_and_passes():
    found = {(3, 7): {NEW: places(1000, 800, 2)}, (3, 8): {OLD: places(510, 511)},
             (3, 9): {NEW: [set(range(2000, 2600)), set(range(3000, 3480)), 1, 600]},
             (3, 10): {NEW: [{1, 2}, {3}, 1, 2]}, (3, 12): {NEW: [grid(7499, range(3000, 3150)), {3}, 1, 150]},
             (4, 11): {NEW: places(1000, 800)}}
    verdicts, made = verdicts_of({7: (1000, 800), 8: (460, 460), 9: (9000, 9000), 10: (300, 300), 12: (7499, 300)},
                                 found, {(3, 8): (103, 1.108728, 1.112014)})
    lines, status = check.report(verdicts, made, known={}, every=True)
    text = "\n".join(lines)
    assert status == 0
    assert "ok: 2 maps, 1 of them a room's own at the room's scale; a side's strength is 0.99 to 1.02" in text
    assert f"judged by the logs of {NEW}: 1, {OLD}: 1" in text
    assert "fails: 0 maps" in text
    assert "not testable: 1 maps too wide (a side over 8,500 steps), 2 with too few places" in text
    assert "  3 of their sides have 100 values or more and were asked: nothing contradicts them" in lines
    assert "not in the table: 1 maps: 4/11" in text
    assert ("zone 3 map 12: too few places, 7,499 by 300 steps; 150 and 1 values of the 600 and 100 needed, "
            "strength 0.94 and -, written lines 100% and -, 1 log of") in text
    assert ("zone 3 map 7: ok, 1,000 by 800 steps; 600 and 480 values, strength 1.02 and 0.99, "
            "written lines 100% and 100%, 2 logs of " + NEW) in text
    assert ("zone 3 map 8: ok, 460 by 460 at room 103's scales 1.108728 and 1.112014, 510 by 511 steps; "
            "306 and 306 values, strength 1.00 and 1.00, written lines 100% and 100%, 1 log of " + OLD) in text
    assert "zone 3 map 9: too wide, 9,000 by 9,000 steps; 600 and 480 values, 1 log of" in text
    assert "zone 3 map 10: too few places, 300 by 300 steps; 2 and 1 values of the 100 and 100 needed, 1 log" in text
    assert "zone 4 map 11: not in the table; 600 and 480 values" in text
    assert "every map" not in "\n".join(check.report(verdicts, made, known={})[0])


def test_a_failing_map_is_reported_with_what_the_logs_give():
    found = {(3, 7): {NEW: places(1000, 800, 2)}, (3, 8): {NEW: places(510, 511)}}
    verdicts, made = verdicts_of({7: (1100, 800), 8: (460, 460)}, found, {(3, 8): (103, 1.2, 1.112014)})
    lines, status = check.report(verdicts, made, known={})
    text = "\n".join(lines)
    assert status == 1 and "fails: 2 maps" in text and "ok: 0 maps" in text
    assert "zone 3 map 7: the table gives 1,100 by 800 steps;" in text
    assert "the logs give 1,000 by 800 (strength" in text and "600 and 480 values, 2 logs of " + NEW in text
    assert "zone 3 map 8: the table gives 460 by 460 at room 103's scales 1.2 and 1.112014, 552 by 511 steps;" in text
    assert "the logs give 510 by 511 (strength" in text
    assert text.count("\n    across: " + check.OFF) == 2 and "    down: " not in text


def test_a_failing_map_says_why_each_side_fails():
    """One line for each side that fails, and '-' for the measures of a
    side that has none: one too wide, or one with too few values."""
    down, few = grid(800, range(100, 700)), grid(800, range(100, 150))
    found = {(3, 7): {NEW: [grid(1000, range(200, 800)), grid(4629, range(900, 3700)), 2, 600]},
             (3, 8): {NEW: [grid(5901, range(1180, 4720)), few, 1, 50]},
             (3, 9): {NEW: [set(random.Random(3).sample(range(1000, 9000), 500)), down, 1, 500]}}
    verdicts, made = verdicts_of({7: (2000, 5371), 8: (11_802, 800), 9: (9000, 800)}, found)
    lines, status = check.report(verdicts, made, known={}, every=True)
    text = "\n".join(lines)
    assert status == 1 and "fails: 2 maps" in text and "1 maps too wide" in text
    assert ("  zone 3 map 7: the table gives 2,000 by 5,371 steps;\n"
            "    the logs give 1,000 by 4,629 (strength 1.07 and 1.16, written lines 100% and 100% at the table's size, "
            f"600 and 2,800 values, 2 logs of {NEW})\n"
            f"    across: {check.PART}\n    down: {check.LESS}") in text
    assert ("  zone 3 map 8: the table gives 11,802 by 800 steps;\n"
            "    the logs give 5,901 by 800 (too few values to say) "
            "(strength - and -, written lines - and - at the table's size, "
            f"3,540 and 50 values, 1 log of {NEW})\n    across: {check.GRID}") in text
    assert f"zone 3 map 8: fails, 11,802 by 800 steps; 3,540 and 50 values, 1 log of {NEW}" in text
    # Places on no grid at all do not fail a side too wide to be tested
    assert "zone 3 map 9: too wide, 9,000 by 800 steps; 500 and 600 values, strength - and 0.99, written lines - and 100%" in text


def test_places_on_no_grid_fail_with_no_size():
    scattered = set(random.Random(3).sample(range(1000, 9000), 500))
    verdicts, made = verdicts_of({7: (1000, 800)}, {(3, 7): {NEW: [scattered, grid(800, range(100, 700)), 1, 500]}})
    lines, status = check.report(verdicts, made, known={})
    assert status == 1 and "the logs give no grid of 20 to 8,500 steps by 800 (strength" in "\n".join(lines)


def test_a_known_exception_is_no_failure_and_one_that_passes_is():
    found = {(3, 7): {NEW: places(1000, 800)}, (3, 8): {NEW: places(500, 500)}}
    verdicts, made = verdicts_of({7: (1100, 800), 8: (500, 500)}, found)
    lines, status = check.report(verdicts, made, known={(3, 7): "the game drew it anew in 2.1"})
    text = "\n".join(lines)
    assert status == 0 and "fails: 0 maps" in text and "known to fail (KNOWN): 1 maps" in text
    assert "known: the game drew it anew in 2.1" in text and "the logs give 1,000 by 800" in text
    lines, status = check.report(verdicts, made, known={(3, 8): "was wrong once", (3, 7): "still is"})
    assert status == 1 and "zone 3 map 8 is in KNOWN and does not fail in these logs" in "\n".join(lines)


def test_nothing_tested_is_no_pass():
    every = [set(range(2000, 2600)), set(range(3000, 3480)), 1, 600]
    verdicts, made = verdicts_of({7: (9000, 9000)}, {(3, 7): {NEW: every}})
    lines, status = check.report(verdicts, made, known={})
    assert status == 1 and lines[-1] == "no map could be tested"
    assert check.report([], made, known={})[1] == 1


def pools(monkeypatch) -> list:
    """The worker pools the script makes from here on, by their size."""
    made, pool = [], check.Pool
    monkeypatch.setattr(check, "Pool", lambda workers: made.append(workers) or pool(workers))
    return made


def test_maps_are_judged_by_a_pool_of_workers_as_by_one(monkeypatch):
    """What a real run does: each map in a process of a pool, with the
    table's rows for that map alone."""
    found = {(3, 7): {NEW: places(1000, 800, 2)}, (3, 8): {OLD: places(510, 511)},
             (3, 9): {NEW: places(1000, 800)}, (3, 10): {NEW: [{1, 2}, {3}, 1, 2]},
             (4, 11): {NEW: places(1000, 800)}}
    made = table({7: (1100, 800), 8: (460, 460), 9: (9000, 9000), 10: (300, 300)}, {(3, 8): (103, 1.108728, 1.112014)})
    started = pools(monkeypatch)
    alone = check.judged(made, found)
    assert [verdict.what for verdict in alone] == [check.FAILS, check.OK, check.FAILS, check.FEW, check.UNKNOWN]
    assert started == []
    assert check.judged(made, found, workers=2) == alone and started == [2]
    assert check.judged(made, found, workers=9) == alone and started == [2, 5]     # no more workers than maps
    assert check._only(made, 3, 8) == check.Table({8: (460, 460)}, {(3, 8): (103, 1.108728, 1.112014)},
                                                  made.date, made.client)
    assert check._only(made, 4, 11) == check.Table({}, {}, made.date, made.client)
    # No pool for no map, nor for one
    assert check.judged(made, {}, workers=2) == []
    assert check.judged(made, {(3, 8): found[3, 8]}, workers=2) == alone[1:2] and started == [2, 5]


# ----------------------------------------------------------- the command --

def test_the_command_passes_a_right_table_and_fails_a_wrong_one(tmp_path, capsys):
    folder = tmp_path / "logs"
    folder.mkdir()
    a_grid_log(folder / "a.log", 3, 7, 1000, 800)
    a_grid_log(folder / "b.log", 3, 8, 510, 511)
    rooms = {"103": [3, 8, 0, 100, 0, 100, 0, 0, 5000, 6000, 1.108728, 1.112014]}
    right = a_table(tmp_path / "right.json", {"7": [1000, 800, 0, 0], "8": [460, 460, 0, 0]}, rooms)
    assert check.main([str(folder), "--table", str(right), "--workers", "1", "--list"]) == 0
    out = capsys.readouterr().out
    assert "2 logs, 0.0 GB: 300 places on 2 maps of 1 zones" in out
    assert "right.json of 2026-01-01, client eso.made.2.1.3: 2 maps with a size, 1 of them a room's own" in out
    assert "ok: 2 maps, 1 of them a room's own" in out and "fails: 0 maps" in out
    assert "zone 3 map 8: ok, 460 by 460 at room 103's scales" in out
    wrong = a_table(tmp_path / "wrong.json", {"7": [1100, 800, 0, 0], "8": [460, 460, 0, 0]})
    assert check.main([str(folder / "a.log"), str(folder / "b.log"), "--table", str(wrong), "--workers", "1"]) == 1
    out = capsys.readouterr().out
    assert "fails: 2 maps" in out
    assert "zone 3 map 7: the table gives 1,100 by 800 steps;" in out and "the logs give 1,000 by 800" in out
    assert "zone 3 map 8: the table gives 460 by 460 steps;" in out and "the logs give 510 by 511" in out


def test_a_log_that_could_not_be_read_fails_the_run(tmp_path, monkeypatch, capsys):
    """The table is right and every map passes, by the logs that were
    read: a log that was not may hold the map that does not."""
    folder = tmp_path / "logs"
    folder.mkdir()
    a_grid_log(folder / "a.log", 3, 7, 1000, 800)
    a_grid_log(folder / "260101120000-Some-Name-1.log", 3, 7, 1000, 800)
    made = a_table(tmp_path / "t.json", {"7": [1000, 800, 0, 0]})
    assert check.main([str(folder), "--table", str(made), "--workers", "1"]) == 0
    assert "not read" not in capsys.readouterr().out
    scan = check.scan

    def torn(path):
        if Path(path).name.startswith("2601"):
            raise OSError("the disk went away")
        return scan(path)

    monkeypatch.setattr(check, "scan", torn)
    assert check.main([str(folder), "--table", str(made), "--workers", "1"]) == 1
    out = capsys.readouterr().out
    assert "  not read: 260101120000: OSError" in out and "Name" not in out
    assert "ok: 1 maps" in out and "fails: 0 maps" in out


def test_the_command_judges_with_its_workers(tmp_path, monkeypatch, capsys):
    """A run as it is made, with two workers to read the logs and to
    judge the maps: a map the table gives twice its size is too wide to
    test and fails all the same."""
    folder = tmp_path / "logs"
    folder.mkdir()
    a_grid_log(folder / "a.log", 3, 7, 1000, 800)
    a_grid_log(folder / "b.log", 3, 8, 4300, 800)
    right = a_table(tmp_path / "right.json", {"7": [1000, 800, 0, 0], "8": [4300, 800, 0, 0]})
    started = pools(monkeypatch)
    assert check.main([str(folder), "--table", str(right), "--workers", "2"]) == 0
    assert "ok: 2 maps" in capsys.readouterr().out
    assert started == [2, 2]        # one pool to read the logs, one to judge the maps
    twice = a_table(tmp_path / "twice.json", {"7": [1000, 800, 0, 0], "8": [8600, 800, 0, 0]})
    assert check.main([str(folder), "--table", str(twice), "--workers", "2"]) == 1
    out = capsys.readouterr().out
    assert "ok: 1 maps" in out and "fails: 1 maps" in out and "0 maps too wide" in out
    assert "zone 3 map 8: the table gives 8,600 by 800 steps;" in out and "the logs give 4,300 by 800" in out
    assert f"    across: {check.GRID}" in out


def test_the_command_stops_without_logs_or_a_table(tmp_path):
    folder = tmp_path / "logs"
    folder.mkdir()
    made = a_table(tmp_path / "t.json", {"7": [1000, 800, 0, 0]})
    with pytest.raises(SystemExit, match="No log to read"):
        check.main([str(folder), "--table", str(made), "--workers", "1"])
    with pytest.raises(SystemExit, match="1 of the 1 logs named are not there"):
        check.main([str(folder / "none.log"), "--table", str(made), "--workers", "1"])
    a_grid_log(folder / "a.log", 3, 7, 1000, 800)
    with pytest.raises(SystemExit, match="could not be read"):
        check.main([str(folder), "--table", str(tmp_path / "none.json"), "--workers", "1"])


def test_the_command_reads_the_apps_split_folder_when_none_is_named(tmp_path, monkeypatch, capsys):
    import dedupe_splits

    a_grid_log(tmp_path / "a.log", 3, 7, 1000, 800)
    made = a_table(tmp_path / "t.json", {"7": [1000, 800, 0, 0]})
    monkeypatch.setattr(dedupe_splits, "config_split_dir", lambda: tmp_path)
    assert check.main(["--table", str(made), "--workers", "1"]) == 0
    assert "1 logs, 0.0 GB: 150 places on 1 maps of 1 zones" in capsys.readouterr().out
    monkeypatch.setattr(dedupe_splits, "config_split_dir", lambda: None)
    with pytest.raises(SystemExit, match="No split folder"):
        check.main(["--table", str(made), "--workers", "1"])
