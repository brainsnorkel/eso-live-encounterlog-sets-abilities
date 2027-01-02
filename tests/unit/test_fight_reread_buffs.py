"""The group's buffs read back from a fight's lines (fight_reread, issue
#678): who had each buff of replay_buffs.BUFFS, from whom and for how long.

The logs are made and run through the engine as in test_fight_reread, so
each locator is the engine's own. Where a stretch is the engine's too, the
engine is given the same buffs as rules and its bars are what is expected
(engine_agrees), as scripts/check_replay_buffs.py does on real logs."""

import shutil
from pathlib import Path

import pytest

import replay_buffs
import review_load
import split_retention
from effect_rules import EffectTracker, parse_rules
from esolog_tail import ESOLogAnalyzer
from fight_history import FightHistory
from fight_locator import LEAD_MS
from replay_buffs import Held
from tests.unit.test_fight_reread import (
    END,
    START,
    foe,
    hit,
    opening,
    player,
    read,
    split_of,
    st,
)

RESOLVE, COURAGE, SLAYER = 61694, 109966, 93109
ASSAULT, ASSAULT_OWN = 61771, 61763      # Powerful Assault: another's copy, the wearer's
ONE, TWO, THREE = "@tëster", "@björk", "@lǐ"
LONG = END - START


def effect(t, state):
    """An effect of no buff's id, for its unit's state (test_fight_reread's
    is Minor Berserk)."""
    return f"{t},EFFECT_CHANGED,GAINED,1,{t},12345,{state},*"


def buff(t, source, target=None, how="GAINED", ability=RESOLVE, cast=None):
    """A line of *ability* from unit *source* on *target* (itself when none)."""
    on = "*" if target is None else target if isinstance(target, str) else st(target)
    return (f"{t},EFFECT_CHANGED,{how},1,{t if cast is None else cast},{ability},"
            f"{source if isinstance(source, str) else st(source)},{on}")


def pet(t, unit, owner, name="Twilight", kind="NPC_ALLY"):
    return (f'{t},UNIT_ADDED,{unit},MONSTER,F,0,9999,F,0,0,"{name}","",0,50,160,{owner},{kind},F')


def log_of(tmp_path, *lines, first=()):
    """(the split's path, its fight's locator) of three players on a boss,
    with these lines in time's order among the fight's own."""
    def at(line):
        return int(line.split(",", 1)[0])
    fight = [f"{START},BEGIN_COMBAT", hit(START + 1, st(2), foe(70, 995000)),
             effect(START + 2, foe(80, 5000)), effect(START + 4, st(3))]
    timed = sorted(lines, key=at)
    lead = [line for line in timed if at(line) < START]
    inside = [line for line in timed if START <= at(line) <= END]
    after = [line for line in timed if at(line) > END]
    rest = sorted(fight[1:] + inside, key=at)
    _log, path, fights = split_of(tmp_path, opening() + list(first) + [effect(START - 9900, st(1))]
                                  + lead + fight[:1] + rest + [f"{END},END_COMBAT"] + after
                                  + [effect(END + 9000, st(1))])
    return path, fights[0].locator


def buffs_in(tmp_path, *lines, first=()):
    """{name: its copies} of the fight with these lines in it, as read."""
    path, locator = log_of(tmp_path, *lines, first=first)
    states = read(locator, path)
    for found in states.buffs:
        name, icon = replay_buffs.known(found.name)
        assert (found.name, found.icon, found.row) == (name, icon, False)
    return {found.name: found.held for found in states.buffs}


def engine_agrees(path, held, name="Major Resolve"):
    """That the engine's bars for a rule on the group with the buff's ids
    are *held*."""
    analyzer = ESOLogAnalyzer()
    analyzer.fight_history = FightHistory()
    ids = " ".join(map(str, replay_buffs.BUFFS[name][0]))
    analyzer.effect_tracker = EffectTracker(parse_rules(f"{name} = {ids} on group")[0])
    _shown, fights = review_load.replay_log(analyzer, Path(path))
    (item,) = fights[0].tracked
    assert sorted(Held(iv.target, iv.source, iv.start_ms, iv.end_ms)
                  for iv in item["intervals"]) == sorted(held)


# ------------------------------------------------------- who has it, whose --

def test_a_copy_from_another_player(tmp_path):
    path, locator = log_of(tmp_path, buff(START + 1000, 2, 1), buff(START + 5000, 2, 1, "FADED"))
    (found,) = read(locator, path).buffs
    assert found.held == (Held(ONE, TWO, 1000, 5000),)
    engine_agrees(path, found.held)


def test_a_players_own_copy(tmp_path):
    held = buffs_in(tmp_path, buff(START + 1000, 2), buff(START + 5000, 2, None, "FADED"))
    assert held == {"Major Resolve": (Held(TWO, TWO, 1000, 5000),)}


def test_a_buff_a_read_mostly_misses_is_not_read_back(tmp_path):
    protection = replay_buffs.BUFFS["Minor Protection"][0][0]
    held = buffs_in(tmp_path, buff(START + 1000, 2, 1, ability=protection), buff(START + 1000, 2, 1),
                    buff(START + 5000, 2, 1, "FADED", ability=protection), buff(START + 5000, 2, 1, "FADED"))
    assert held == {"Major Resolve": (Held(ONE, TWO, 1000, 5000),)}


def test_two_givers_on_one_player_each_end_their_own(tmp_path):
    path, locator = log_of(
        tmp_path, buff(START + 1000, 2, 1), buff(START + 2000, 3, 1),
        buff(START + 4000, 2, 1, "FADED"), buff(START + 7000, 3, 1, "FADED"))
    (found,) = read(locator, path).buffs
    assert found.held == (Held(ONE, TWO, 1000, 4000), Held(ONE, THREE, 2000, 7000))
    engine_agrees(path, found.held)


def test_a_refresh_goes_on_with_the_copy(tmp_path):
    held = buffs_in(tmp_path, buff(START + 1000, 2, 1), buff(START + 3000, 2, 1, "UPDATED"),
                    buff(START + 4000, 2, 1, "FADED"), buff(START + 4000, 2, 1),
                    buff(START + 6000, 2, 1, "FADED"))
    assert held == {"Major Resolve": (Held(ONE, TWO, 1000, 6000),)}


def test_a_pets_copy_is_its_owners(tmp_path):
    held = buffs_in(tmp_path, buff(START + 1000, st(90), 1), buff(START + 5000, st(90), 1, "FADED"),
                    first=[pet(1500, 90, owner=3)])
    assert held == {"Major Resolve": (Held(ONE, THREE, 1000, 5000),)}


def test_a_pets_copy_and_its_owners_are_one_givers(tmp_path):
    held = buffs_in(tmp_path, buff(START + 1000, 3, 1), buff(START + 3000, st(90), 1),
                    buff(START + 5000, 3, 1, "FADED"), buff(START + 8000, st(90), 1, "FADED"),
                    first=[pet(1500, 90, owner=3)])
    assert held == {"Major Resolve": (Held(ONE, THREE, 1000, 8000),)}


def test_a_pet_gone_before_its_copy_ends_is_still_its_owners(tmp_path):
    held = buffs_in(tmp_path, buff(START + 1000, st(90), 1), f"{START + 2000},UNIT_REMOVED,90",
                    buff(START + 2500, 2, 1), buff(START + 5000, st(90), 1, "FADED"),
                    first=[pet(1500, 90, owner=3)])
    assert held == {"Major Resolve": (Held(ONE, THREE, 1000, 5000), Held(ONE, TWO, 2500, LONG))}


@pytest.mark.parametrize("source", ["0", "99", foe(80, 5000)])
def test_a_source_that_is_no_players_has_no_name(tmp_path, source):
    source = source if "," in source else st(int(source))
    held = buffs_in(tmp_path, buff(START + 1000, source, 1), buff(START + 5000, source, 1, "FADED"))
    assert held == {"Major Resolve": (Held(ONE, "", 1000, 5000),)}


def test_a_copy_on_an_enemy_or_a_pet_is_left_out(tmp_path):
    held = buffs_in(tmp_path, buff(START + 1000, 2, foe(80, 5000)), buff(START + 1000, 2, st(90)),
                    buff(START + 2000, 2, 3), first=[pet(1500, 90, owner=3)])
    assert held == {"Major Resolve": (Held(THREE, TWO, 2000, LONG),)}


# ------------------------------------------------------------ which buffs --

def test_two_ids_of_one_buff_are_joined(tmp_path):
    path, locator = log_of(
        tmp_path, buff(START + 1000, 2, ability=ASSAULT), buff(START + 1010, 2, ability=ASSAULT_OWN),
        buff(START + 4000, 2, None, "FADED", ASSAULT), buff(START + 6000, 2, None, "FADED", ASSAULT_OWN))
    (found,) = read(locator, path).buffs
    assert found.name == "Powerful Assault" and found.held == (Held(TWO, TWO, 1000, 6000),)
    engine_agrees(path, found.held, "Powerful Assault")


def test_the_buffs_come_in_the_tables_order(tmp_path):
    held = buffs_in(tmp_path, buff(START + 1000, 2, 1), buff(START + 2000, 2, 1, ability=SLAYER),
                    buff(START + 3000, 2, 1, ability=COURAGE))
    assert list(held) == ["Major Courage", "Major Slayer", "Major Resolve"]


def test_a_fight_with_none_has_none(tmp_path):
    path, locator = log_of(tmp_path, buff(START + 1000, 2, 1, ability=12345))
    assert read(locator, path).buffs == ()


def test_a_source_ids_fade_ends_the_shared_copy(tmp_path):
    """Spell Power Cure's own 66902 fades and Major Courage's FADED never
    comes (effect_rules, issue #359)."""
    path, locator = log_of(
        tmp_path, buff(START + 1000, 2, 1, ability=COURAGE), buff(START + 1000, 2, 1, ability=66902),
        buff(START + 4000, 2, 1, "FADED", 66902, cast=START + 1000))
    (found,) = read(locator, path).buffs
    assert found.held == (Held(ONE, TWO, 1000, 4000),)
    engine_agrees(path, found.held, "Major Courage")


# ------------------------------------------------- the fight's own time --

def test_a_copy_gained_in_the_lead_in_is_up_at_the_pull(tmp_path):
    path, locator = log_of(tmp_path, buff(START - 5000, 2, 1), buff(START + 3000, 2, 1, "FADED"))
    (found,) = read(locator, path).buffs
    assert found.held == (Held(ONE, TWO, 0, 3000),)
    engine_agrees(path, found.held)


def test_a_copy_outside_the_fight_is_not_shown(tmp_path):
    held = buffs_in(tmp_path, buff(START - 5000, 2, 1), buff(START - 1000, 2, 1, "FADED"),
                    buff(END + 100, 2, 3))
    assert held == {}


def test_a_copy_is_clipped_to_the_fights_end(tmp_path):
    held = buffs_in(tmp_path, buff(START + 9000, 2, 1), buff(END + 500, 2, 1, "FADED"))
    assert held == {"Major Resolve": (Held(ONE, TWO, 9000, LONG),)}


@pytest.mark.parametrize("how", ["FADED", "UPDATED"])
def test_a_copy_first_seen_later_was_up_from_the_start(tmp_path, how):
    """Gained before the range: no GAINED is read, and the engine knows it."""
    path, locator = log_of(tmp_path, buff(START + 3000, 2, 1, how),
                           first=[buff(START - LEAD_MS - 3000, 2, 1)])
    (found,) = read(locator, path).buffs
    assert found.held == (Held(ONE, TWO, 0, 3000 if how == "FADED" else LONG),)
    engine_agrees(path, found.held)


def test_a_copy_first_seen_in_the_tail_was_up_throughout(tmp_path):
    held = buffs_in(tmp_path, buff(END + 500, 2, 1, "FADED"), first=[buff(START - LEAD_MS - 3000, 2, 1)])
    assert held == {"Major Resolve": (Held(ONE, TWO, 0, LONG),)}


def test_a_refresh_in_the_tail_does_not_put_an_ended_copy_back(tmp_path):
    """The engine measures the fight as END_COMBAT passes: a line after it
    that says the copy a source's fade ended was up all along comes too
    late for it, and for the read."""
    path, locator = log_of(
        tmp_path, buff(START + 1000, 2, 1, ability=COURAGE), buff(START + 1000, 2, 1, ability=66902),
        buff(START + 4000, 2, 1, "FADED", 66902, cast=START + 1000),
        buff(END + 500, 2, 1, "UPDATED", COURAGE))
    (found,) = read(locator, path).buffs
    assert found.held == (Held(ONE, TWO, 1000, 4000),)
    engine_agrees(path, found.held, "Major Courage")


def test_a_copy_never_written_again_is_not_known(tmp_path):
    """The limit the module states: the range holds no line of it."""
    assert buffs_in(tmp_path, first=[buff(START - LEAD_MS - 3000, 2, 1)]) == {}


# ------------------------------------------- deaths, leaving, zones, FADED --

def test_any_fade_ends_what_stood_through_a_death(tmp_path):
    path, locator = log_of(
        tmp_path, buff(START + 1000, 2, 1), buff(START + 2000, 3, 1),
        hit(START + 3000, foe(70, 990000), st(1, hp="0/30000"), result="DIED"),
        buff(START + 4000, 2, 1, "FADED"))
    (found,) = read(locator, path).buffs
    assert found.held == (Held(ONE, TWO, 1000, 4000), Held(ONE, THREE, 2000, 4000))
    engine_agrees(path, found.held)


def test_a_player_who_leaves_takes_the_copies_with_them(tmp_path):
    path, locator = log_of(tmp_path, buff(START + 1000, 2, 3), f"{START + 3000},UNIT_REMOVED,3",
                           player(START + 5000, 33, "李小龍", "@lǐ", 1003, seat=4),
                           buff(START + 6000, 2, 33), buff(START + 8000, 2, 33, "FADED"))
    (found,) = read(locator, path).buffs
    assert found.held == (Held(THREE, TWO, 1000, 3000), Held(THREE, TWO, 6000, 8000))
    engine_agrees(path, found.held)


def test_a_player_who_came_in_the_range_had_nothing_before(tmp_path):
    """What the first line says was up is not put on a player who was not
    there: on one who arrives, and on one who was removed before it."""
    held = buffs_in(tmp_path, f"{START + 3000},UNIT_REMOVED,3",
                    player(START + 5000, 33, "李小龍", "@lǐ", 1003, seat=4), buff(START + 6000, 2, 33, "UPDATED"),
                    buff(START + 8000, 2, 33, "FADED"))
    assert held == {"Major Resolve": (Held(THREE, TWO, 6000, 8000),)}


NOBODY = "0,0/0,0/0,0/0,0/0,0/0,0,0.0000,0.0000,0.0000"     # unit 0, as the log writes it


def test_a_fade_from_no_unit_ends_the_copy_a_player_gave(tmp_path):
    """The game writes some fades of a named giver's copy with no source;
    that is no copy of nobody's from before the range."""
    path, locator = log_of(tmp_path, buff(START + 3000, 2, 1), buff(START + 6000, NOBODY, 1, "FADED"))
    (found,) = read(locator, path).buffs
    assert found.held == (Held(ONE, TWO, 3000, 6000),)
    engine_agrees(path, found.held)


def test_a_fade_from_no_unit_with_no_line_before_it_tells_of_a_copy_from_before(tmp_path):
    held = buffs_in(tmp_path, buff(START + 6000, NOBODY, 1, "FADED"))
    assert held == {"Major Resolve": (Held(ONE, "", 0, 6000),)}


def test_a_refresh_by_another_while_a_copy_stands_is_no_copy_from_before(tmp_path):
    """The game writes a new giver's cast as a refresh while another's copy
    is up: the engine passes it over, and a fade by that giver ends the
    copy there is (effect_rules, issue #336)."""
    path, locator = log_of(tmp_path, buff(START + 1000, 2, 1), buff(START + 2000, 3, 1, "UPDATED"),
                           buff(START + 6000, 3, 1, "FADED"))
    (found,) = read(locator, path).buffs
    assert found.held == (Held(ONE, TWO, 1000, 6000),)
    engine_agrees(path, found.held)


def test_a_refresh_by_another_before_the_first_copys_fade_is_none_either(tmp_path):
    """The fade says that its giver's copy was up from before, so the
    refresh before it was the other's cast on top of it."""
    path, locator = log_of(tmp_path, buff(START + 2000, 3, 1, "UPDATED"), buff(START + 6000, 2, 1, "FADED"),
                           first=[buff(START - LEAD_MS - 3000, 2, 1)])
    (found,) = read(locator, path).buffs
    assert found.held == (Held(ONE, TWO, 0, 6000),)
    engine_agrees(path, found.held)


def zone_log(tmp_path):
    lines = opening() + [buff(START - 9500, 2, 1),
                         f"{START - 9000},ZONE_CHANGED,1051,\"Cloudrest\",VETERAN"]
    lines += [line.replace("1100,", f"{START - 8900},", 1).replace("1200,", f"{START - 8800},", 1)
              for line in opening()[3:7]]
    lines += [buff(START - 5000, 3, 2), f"{START},BEGIN_COMBAT", hit(START + 10, st(2), foe(70, 995000)),
              f"{END},END_COMBAT", effect(END + 9000, st(1))]
    _log, path, fights = split_of(tmp_path, lines)
    return path, fights[0].locator


def test_a_zone_change_in_the_lead_in_forgets_what_came_before(tmp_path):
    path, locator = zone_log(tmp_path)
    by_offset = read(locator, path)
    by_scan = read(locator._replace(begin_offset=locator.begin_offset + 5, zone_offset=None), path)
    assert (by_offset.found_by, by_scan.found_by) == ("offset", "scan")
    (found,) = by_offset.buffs
    assert found.held == (Held(TWO, THREE, 0, LONG),)
    assert by_scan.buffs == by_offset.buffs


def test_a_zip_gives_the_same(tmp_path):
    path, locator = log_of(tmp_path, buff(START - 5000, 2, 1), buff(START + 3000, 2, 1, "FADED"),
                           buff(START + 4000, 3, 1, ability=SLAYER))
    copy = Path(shutil.copy(path, tmp_path / "261015191452-Somewhere.log"))
    split_retention.zip_split(copy)
    plain, zipped = read(locator, path), read(locator, Path(f"{copy}.zip"), hint=0)
    assert plain.buffs and zipped.buffs == plain.buffs


def test_lines_cut_short_are_passed_over(tmp_path):
    held = buffs_in(tmp_path, f"{START + 500},EFFECT_CHANGED,GAINED,1,7,{RESOLVE}",
                    f"{START + 600},EFFECT_CHANGED,GAINED,1,7,{RESOLVE},2", buff(START + 1000, 2, 1))
    assert held == {"Major Resolve": (Held(ONE, TWO, 1000, LONG),)}


def test_a_hit_or_a_death_cut_short_is_passed_over(tmp_path):
    """Two fields and no more: the death check must not look for a third."""
    held = buffs_in(tmp_path, f"{START + 500},COMBAT_EVENT", f"{START + 600},COMBAT_EVENT,DIED",
                    buff(START + 1000, 2, 1))
    assert held == {"Major Resolve": (Held(ONE, TWO, 1000, LONG),)}
