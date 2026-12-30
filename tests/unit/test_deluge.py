#!/usr/bin/env python3
"""Taleria's Deluge (deluge, issue #605): who exploded, by the rule on rounds
made by hand, whose places are in metres from the platform's middle; the finding
on the player's row from a log through the engine; and the replay reader's
explosions from the same log."""

import json
from unittest import mock

import pytest

import deluge
import map_world
from deluge import Deluge, findings
from tests.unit.test_fight_reread import (
    END,
    START,
    foe,
    hit,
    monster,
    opening,
    read,
    split_of,
    st,
)

T = 100_000


def share(x, z):
    """A place in metres from the platform's middle, as the log has it."""
    return deluge.MIDDLE[0] + x / deluge.MAP_M, deluge.MIDDLE[1] + z / deluge.MAP_M


def round_of(ends, hits, deaths=()):
    """*ends*: {unit: (ms after T, x, z)}, *hits*: [(ms after T, unit, x, z)]"""
    it = Deluge()
    for t, unit, *place in hits:
        it.line(T + t, 1, unit, *share(*place), "DAMAGE")
    for unit, (t, *place) in ends.items():
        it.line(T + t, 1, unit, *share(*place))
    for t, unit in deaths:
        it.line(T + t, 1, unit, 0.0, 0.0, "DIED")
    return it


def test_the_one_whose_circle_has_everybody_hit():
    """Two were marked. One swims 40 m away; those hit stand round the other."""
    it = round_of({"a": (0, 5, 0), "b": (0, -36, 0)},
                  [(0, "a", 5, 0), (0, "c", 20, 0), (0, "d", 5, 18.9)], deaths=[(0, "d")])
    (one,) = it.explosions()
    assert (one.unit, one.t, set(one.hit), one.killed, one.shared) == ("a", T, {"c", "d"}, ("d",), ())
    assert (one.x, one.y) == share(5, 0)


def test_the_reach_is_19_metres():
    """c is hit twice by two who are 19.2 and 18.8 m away: only the second's
    explosion is worth naming for them, and the first's is not said to have hit."""
    it = round_of({"a": (0, 0, 0), "b": (30, 19.2, 18.8)},
                  [(0, "a", 0, 0), (30, "b", 19.2, 18.8), (30, "c", 19.2, 0)])
    hit = {each.unit: each.hit for each in it.explosions()}
    assert hit == {"a": (), "b": ("c",)}


def test_two_near_each_other_are_told_apart_by_when_their_marks_ended():
    """Both were in reach of all, and only a's mark ended with the hits."""
    it = round_of({"a": (0, 5, 0), "b": (22, 8, 0)},
                  [(0, "a", 5, 0), (0, "b", 8, 0), (0, "c", 10, 0)])
    assert [each.unit for each in it.explosions()] == ["a"]


def test_the_swimmer_is_not_the_one():
    """Everything of two is the same but that one was off the platform."""
    it = round_of({"a": (0, 33, 0), "b": (0, 27, 0)}, [(0, "a", 33, 0), (0, "b", 27, 0), (0, "c", 25, 0)])
    assert [each.unit for each in it.explosions()] == ["b"]


@pytest.mark.parametrize("two", [(30.9, 31.1), (27.0, 31.5), (28.5, 33.0)])
def test_the_platforms_edge_decides_nothing_when_it_is_near(two):
    """Where the water begins is known to 4 m."""
    a, b = two
    it = round_of({"a": (0, a, 0), "b": (0, b, 0)}, [(0, "a", a, 0), (0, "b", b, 0), (0, "c", 25, 0)])
    assert it.explosions() == ()


def test_one_who_has_no_hit_of_their_own_may_still_be_the_one():
    """a explains the hits as well as b: 2 of 142 had none (the module)."""
    it = round_of({"a": (0, 0, 0), "b": (0, 0, 15)}, [(0, "b", 0, 15), (0, "c", 5, 0), (0, "d", 6, 0)])
    assert it.explosions() == ()
    # And is named when nobody else could be
    it = round_of({"a": (0, 0, 0), "b": (0, -36, 0)}, [(0, "c", 5, 0), (0, "d", 6, 0)])
    assert [(each.unit, set(each.hit)) for each in it.explosions()] == [("a", {"c", "d"})]


def test_nobody_is_named_when_it_could_be_either():
    it = round_of({"a": (0, 5, 0), "b": (0, 8, 0)}, [(0, "a", 5, 0), (0, "b", 8, 0), (0, "c", 10, 0)])
    assert it.explosions() == ()
    assert findings(it, 0) == {}


def test_the_certain_one_is_named_beside_a_pair_that_is_not():
    """a and b stand together 45 m from c, who exploded alone among d."""
    it = round_of({"a": (0, -25, 0), "b": (0, -22, 0), "c": (0, 25, 0)},
                  [(0, "a", -25, 0), (0, "b", -22, 0), (0, "c", 25, 0), (0, "d", 20, 0)])
    assert [(each.unit, each.hit) for each in it.explosions()] == [("c", ("d",))]


def test_a_death_two_explosions_reached_is_shared():
    it = round_of({"a": (0, 0, 0), "b": (0, 25, 0)},
                  [(0, "a", 0, 0), (0, "b", 25, 0), (0, "c", 12, 0), (0, "c", 12, 0), (0, "d", -9, 0)],
                  deaths=[(0, "c"), (0, "d")])
    a, b = sorted(it.explosions(), key=lambda each: each.unit)
    assert (set(a.killed), a.shared) == ({"c", "d"}, ("c",))
    assert (b.killed, b.shared) == (("c",), ("c",))


def test_a_death_after_two_hits_is_of_both():
    """The first took half of c's health 20 ms before the second killed them."""
    it = round_of({"a": (0, 0, 0), "b": (20, 25, 0)},
                  [(0, "a", 0, 0), (0, "c", 12, 0), (20, "b", 25, 0), (20, "c", 12, 0)], deaths=[(20, "c")])
    assert [(each.unit, each.killed, each.shared) for each in it.explosions()] == [
        ("a", ("c",), ("c",)), ("b", ("c",), ("c",))]


def test_a_mark_with_no_hit_is_no_explosion():
    assert round_of({"a": (0, 0, 0)}, []).explosions() == ()
    # A mark that ended early, as at its player's death, with no hit of its own
    it = round_of({"a": (-3000, 2, 0), "b": (0, 0, 0)}, [(0, "b", 0, 0), (0, "a", 2, 0)])
    assert [each.unit for each in it.explosions()] == ["b"]


@pytest.mark.parametrize("ends, hits, deaths", [
    # x and c were hit 15 ms before x's mark ended, and m, in c's reach, was not
    ({"x": (15, 0, 0), "m": (0, 0, 25)}, [(0, "x", 0, 0), (0, "c", 0, 12)], [(0, "c")]),
    # One hit, on c: whoever of the marked it was, they were not hit themselves
    ({"m": (0, 26, 0), "p": (0, 33, 0), "q": (0, 33, 3)}, [(0, "c", 20, 0)], []),
    # One hit, 45 m from the only mark
    ({"m": (0, 0, 0)}, [(0, "c", 45, 0)], []),
], ids=["not at the time", "not hit", "not in reach"])
def test_nobody_is_named_when_that_explains_the_hits_as_well(ends, hits, deaths):
    assert round_of(ends, hits, deaths).explosions() == ()


def test_nobody_is_named_while_a_mark_has_not_ended():
    """It may be theirs: a is the best of those whose marks are known to end."""
    it = Deluge()
    for unit in "ab":
        it.line(T - 6000, 1, unit, *share(0, 0), "GAINED")
    for unit, x in (("a", 5), ("b", 3), ("c", 10)):
        it.line(T, 1, unit, *share(x, 0), "DAMAGE")
    it.line(T, 1, "a", *share(5, 0))
    assert it.explosions() == ()
    it.line(T + 25, 1, "b", *share(3, 0))
    assert [each.unit for each in it.explosions()] == ["a"]


def test_a_certain_one_near_the_edge_decides_nothing_on_the_others():
    """a exploded for certain, 30 m out on the other side. Of b on the platform
    and w in the water it was b, as it is without a."""
    b, w = {"b": (0, 27, 0), "w": (0, 33, 0)}, [(0, "b", 27, 0), (0, "w", 33, 0), (0, "c", 25, 0)]
    assert [each.unit for each in round_of(b, w).explosions()] == ["b"]
    it = round_of({"a": (0, -30, 0), **b}, [(0, "a", -30, 0), *w])
    assert {each.unit: each.hit for each in it.explosions()} == {"a": (), "b": ("w", "c")}


def test_hits_that_nothing_explains_name_nobody():
    """Nobody marked is within 40 m of the four who were hit."""
    it = round_of({"a": (0, 0, 0)}, [(0, "a", 0, 0)] + [(0, unit, 45, 5 * k) for k, unit in enumerate("cdef")])
    assert it.explosions() == ()


def test_the_rounds_of_a_fight_are_told_apart_by_their_cast():
    it = round_of({"a": (0, 0, 0)}, [(0, "a", 0, 0), (0, "c", 5, 0)])
    it.line(T + 60_000, 2, "a", *share(3, 0), "DAMAGE")
    it.line(T + 60_000, 2, "a", *share(3, 0))
    assert [(each.t, each.hit) for each in it.explosions()] == [(T, ("c",)), (T + 60_000, ())]


def test_the_words():
    """Once, more often, with a death, with a shared one and with nobody hit."""
    one = round_of({"a": (0, 0, 0)}, [(0, "a", 0, 0), (0, "c", 5, 0)])
    assert findings(one, T - 192_000)["a"]["title"] == "Exploded with Deluge near others: 1 hit, no deaths"
    assert "In this fight: 3:12 (1 hit, no deaths)." in findings(one, T - 192_000)["a"]["detail"]
    alone = round_of({"a": (0, 0, 0)}, [(0, "a", 0, 0)])
    assert len(alone.explosions()) == 1 and findings(alone, 0) == {}
    two = round_of({"a": (0, 0, 0), "b": (0, 25, 0)},
                   [(0, "a", 0, 0), (0, "b", 25, 0), (0, "c", 12, 0), (0, "c", 12, 0), (0, "d", -9, 0)],
                   deaths=[(0, "c"), (0, "d")])
    said = findings(two, T)
    assert said["a"]["title"].endswith("near others: 2 hits, 2 deaths")
    assert "0:00 (2 hits, 2 deaths, 1 of them hit by another explosion too)" in said["a"]["detail"]
    assert "0:00 (1 hit, 1 death hit by another explosion too)" in said["b"]["detail"]
    for t in (60_000, 120_000):
        two.line(T + t, t, "a", *share(0, 0), "DAMAGE")
        two.line(T + t, t, "d", *share(9, 0), "DAMAGE")
        two.line(T + t, t, "a", *share(0, 0))
    again = findings(two, T)["a"]
    assert again["title"] == "Exploded with Deluge near others 3 times: 4 hits, 2 deaths"
    assert again["short"] == "Exploded with Deluge near others"
    assert again["detail"].count("hit") > 3 and "1:00 (1 hit, no deaths), 2:00 (1 hit, no deaths)" in again["detail"]


def test_the_map_is_as_the_rooms_have_it():
    """The metres and the middle are the client's, not only a fit."""
    zone, chart, middle = 1344, int(deluge.MAP), (169200, 36125, 30100)
    assert map_world.metres_across(zone, chart) == pytest.approx((deluge.MAP_M, deluge.MAP_M), abs=0.01)
    assert map_world.place(zone, chart, *middle) == pytest.approx(deluge.MIDDLE, abs=1e-5)


# ---------------------------------------------- the lines, engine and reader --

def mark(t, unit, x, z, how="FADED", cast=900, ability=174960, hp="30000/30000"):
    a, b = share(x, z)
    return f"{t},EFFECT_CHANGED,{how},1,{cast},{ability},{foe(70, 900000)},{st(unit, hp, f'{a:.4f}', f'{b:.4f}')}"


def erupt(t, unit, x, z, result="DAMAGE", cast=900, ability=174966, hp="20000/30000"):
    a, b = share(x, z)
    return (f"{t},COMBAT_EVENT,{result},COLD,1,11800,0,{cast},{ability},{foe(70, 900000)},"
            f"{st(unit, hp, f'{a:.4f}', f'{b:.4f}')}")


def pull(*lines, end=END):
    """A pull on Taleria's map in which each player hits the boss."""
    first = [line.replace("1805", deluge.MAP) for line in opening()]
    return first + [f"{START},BEGIN_COMBAT", f'{START},ABILITY_INFO,39012,"A Skill","/esoui/art/icons/a.dds",F,F',
                    *(f"{START},PLAYER_INFO,{unit},[],[],[],[39012],[39012]" for unit in (1, 2, 3)), *(hit(START + 100 * unit, st(unit), foe(70, 950000)) for unit in (1, 2, 3)),
                    *lines, hit(end - 100, st(1), foe(70, 100000)), f"{end},END_COMBAT"]


AT = START + 6000
ROUND = [mark(AT - 6000 + 500, unit, 0, 0, "GAINED") for unit in (1, 2)] + [
    erupt(AT, 2, 10, 0), erupt(AT, 3, 15, 0), erupt(AT + 1, 3, 15, 0, "DIED", hp="0/30000"),
    mark(AT + 1, 2, 10, 0), mark(AT + 20, 1, -33, 0)]


def rows(entry):
    return {str(row["unit_id"]): row.get("play_issues") for row in entry.players}


def test_the_engine_puts_it_on_the_row_of_who_exploded(tmp_path):
    _log, _path, (entry,) = split_of(tmp_path, pull(*ROUND))
    found = rows(entry)
    assert [unit for unit, issues in found.items() if issues] == ["2"]
    (finding,) = found["2"]
    assert finding["title"] == "Exploded with Deluge near others: 1 hit, 1 death"
    assert "In this fight: 0:06 (1 hit, 1 death)." in finding["detail"]
    json.dumps(finding)     # the row may be copied and kept
    for row in entry.players:       # and it is no fault of the build
        assert not any(each["rule"] == deluge.RULE for each in row["build_issues"])


@pytest.mark.parametrize("ids", list(zip(deluge.MARKS, deluge.EXPLOSIONS, strict=True)))
def test_each_difficulty_has_its_ids(tmp_path, ids):
    lines = [line.replace("174960", str(ids[0])).replace("174966", str(ids[1])) for line in ROUND]
    _log, path, (entry,) = split_of(tmp_path, pull(*lines))
    assert rows(entry)["2"]
    assert [each.unit for each in read(entry.locator, path).deluge] == ["2"]


def test_a_pet_that_was_hit_is_not_counted(tmp_path):
    lines = [monster(START + 200, 90, "Test Pet").replace("HOSTILE", "NPC_ALLY"), *ROUND, erupt(AT, 90, 5, 0)]
    _log, path, (entry,) = split_of(tmp_path, pull(*lines))
    assert "1 hit, 1 death" in rows(entry)["2"][0]["title"]
    assert read(entry.locator, path).deluge[0].hit == ("3",)


def test_the_reader_has_the_same(tmp_path):
    _log, path, (entry,) = split_of(tmp_path, pull(*ROUND))
    (one,) = read(entry.locator, path).deluge
    assert (one.t, one.unit, one.hit, one.killed, one.shared) == (AT + 1, "2", ("3",), ("3",), ())
    assert (one.x, one.y) == pytest.approx(share(10, 0), abs=1e-4)


@pytest.mark.parametrize("after, named", [(1, True), (980, True), (990, False), (1001, False)])
def test_one_just_after_the_fights_end_is_still_its_own(after, named):
    """As a death is (LATE_DEATH_GRACE_MS): a wipe to Deluge ends the fight
    with the lines that say whose it was still to come. The other mark of the
    round ends 19 ms later, at 990 past the grace: then nobody is named."""
    from build_session import fights

    from esolog_tail import ESOLogAnalyzer
    told, notify = [], ESOLogAnalyzer._notify

    def heard(self, what, *args):
        if what == "on_fight_updated":
            told.append(rows(args[0])["2"])
        return notify(self, what, *args)
    lines = pull(*ROUND[:2], end=AT + 1 - after) + ROUND[2:]
    with mock.patch.object(ESOLogAnalyzer, "_notify", heard):
        (entry,) = fights(lines)
    late = rows(entry)["2"]
    assert bool(late) == named
    if late:
        assert "1 hit, 1 death" in late[0]["title"]
        assert "In this fight: 0:06 (" in late[0]["detail"]     # from the fight's start
        assert told[-1] == late     # and the list and the page were told


def test_the_frontends_are_told_only_of_a_row_that_changed():
    from esolog_tail import ESOLogAnalyzer
    one = round_of({"a": (0, 0, 0)}, [(0, "a", 0, 0), (0, "c", 5, 0)])
    row, other = {"unit_id": "a"}, {"unit_id": "c"}
    put = [ESOLogAnalyzer._put_play_issues([row, other], one, T) for _ in range(2)]
    assert put == [True, False]
    assert [each["rule"] for each in row["play_issues"]] == [deluge.RULE]
    assert other == {"unit_id": "c"}        # no key for who has none


def test_a_fight_without_one_has_none(tmp_path):
    _log, path, (entry,) = split_of(tmp_path, pull())
    assert not any(rows(entry).values()) and all("play_issues" not in row for row in entry.players)
    assert read(entry.locator, path).deluge == ()
    # Alone in the water's place: exploded, and hit nobody else
    _log, path, (entry,) = split_of(tmp_path, pull(erupt(AT, 2, 10, 0), mark(AT, 2, 10, 0)), name="alone.log")
    assert not any(rows(entry).values())
    assert [(each.unit, each.hit) for each in read(entry.locator, path).deluge] == [("2", ())]


def test_a_mark_that_never_ended_names_nobody_in_either(tmp_path):
    _log, path, (entry,) = split_of(tmp_path, pull(*ROUND[:-1]))
    assert not any(rows(entry).values())
    assert read(entry.locator, path).deluge == ()


def test_a_broken_place_is_skipped(tmp_path):
    broken = [mark(AT + 1, 2, 10, 0).replace(f"{share(10, 0)[0]:.4f}", "x"), *ROUND[2:5]]
    _log, path, (entry,) = split_of(tmp_path, pull(*broken))
    assert not any(rows(entry).values())
    assert read(entry.locator, path).deluge == ()
