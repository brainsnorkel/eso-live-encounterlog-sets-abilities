"""scan.py on small written logs: what stands on a player after their death, and what only a build line names.
Run: python -m pytest -q test_scan.py"""
import numpy as np
import pytest

import instances_all
import local_inputs
import rule_cover
import scan
from watch import SRC_BITS, TGT_BITS


@pytest.fixture(autouse=True)
def salt_of_the_test(monkeypatch):
    """A salt of the test's own, so that no test reads data/_salt or writes one."""
    monkeypatch.setenv(local_inputs.SALT_VARIABLE, "a test")
    monkeypatch.setattr(local_inputs, "_salt", None)


BRUTALITY, COURAGE, BREACH = 61665, 147417, 61743
P1, P2, PET, BOSS = 1, 2, 7, 9
HEAD = ['0,BEGIN_LOG,1780000000000,15,"NA Megaserver","en","eso.live.12.0"',
        f'0,ABILITY_INFO,{BRUTALITY},"Major Brutality","/a.dds",F,T', f'0,ABILITY_INFO,{COURAGE},"Minor Courage","/a.dds",F,T',
        f'0,ABILITY_INFO,{BREACH},"Major Breach","/a.dds",F,T', '0,ABILITY_INFO,500,"Strike","/a.dds",T,T',
        '1,ZONE_CHANGED,1478,"Lucent Citadel",VETERAN']
UNIT = "{0},10000/10000,20000/20000,15000/15000,0/500,0/1000,0,0.5,0.5,0.0"


def player(ms, uid):
    return f'{ms},UNIT_ADDED,{uid},PLAYER,{"T" if uid == P1 else "F"},{uid},0,F,1,1,"Name {uid}","@handle{uid}",{100 + uid},50,2000,0,PLAYER_ALLY,T'


def monster(ms, uid, owner=0, boss=True):
    return f'{ms},UNIT_ADDED,{uid},MONSTER,F,0,{5000 + uid},{"T" if boss else "F"},0,0,"Unit {uid}","",0,50,160,{owner},HOSTILE,F'


def effect(ms, change, aid, by, on=None):
    return f'{ms},EFFECT_CHANGED,{change},1,0,{aid},{UNIT.format(by)},{"*" if on in (None, by) else UNIT.format(on)}'


def hit(ms, by=P1, on=BOSS, result="DAMAGE"):
    return f"{ms},COMBAT_EVENT,{result},PHYSICAL,0,1000,0,0,500,{UNIT.format(by)},{UNIT.format(on)}"


def dies(ms, who=P1, by=BOSS, result="DIED"):
    return hit(ms, by, who, result)


def build(ms, uid, *effects):
    return f'{ms},PLAYER_INFO,{uid},[{",".join(map(str, effects))}],[{",".join("1" for _ in effects)}],[[HEAD,1,T,16,ARMOR_DIVINES,LEGENDARY,0,INVALID,F,0,NORMAL]],[500],[500]'


def scanned(tmp_path, *lines, start=True):
    """The hits of a log with two players and a boss, by their time."""
    path = tmp_path / "made.log"
    units = [player(2, P1), player(2, P2), monster(2, BOSS)] if start else []
    path.write_text("\n".join([*HEAD, *units, "3,BEGIN_COMBAT", *lines, "99000,END_COMBAT", ""]), encoding="utf-8", newline="\n")
    hits, _meta = scan.scan_log(str(path))
    return hits


def stood(hits, name="Major Brutality", field="smask", bits=SRC_BITS):
    """The times of the hits it stood at."""
    return [int(h["ms"]) for h in hits if (int(h[field]) >> bits[name]) & 1]


# ---- a player's death ----

def test_a_later_end_of_the_copy_says_it_outlasted_the_death(tmp_path):
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), hit(2000), dies(3000), hit(5000), effect(6000, "FADED", BRUTALITY, P1), hit(7000))
    assert stood(hits) == [2000, 5000]


@pytest.mark.parametrize("later", [[], [effect(6000, "GAINED", BRUTALITY, P1)], [effect(6000, "UPDATED", BRUTALITY, P1)], [effect(6000, "FADED", COURAGE, P1)],
                                   [effect(6000, "FADED", BRUTALITY, P2, P1)], [effect(6000, "FADED", BRUTALITY, P1, P2)]])
def test_without_a_line_that_says_so_it_ended_at_the_death(tmp_path, later):
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), hit(2000), dies(3000), hit(5000), *later)
    assert stood(hits) == [2000]


def test_a_build_line_after_the_death_says_it_too(tmp_path):
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), dies(3000), hit(4000), build(5000, P1, BRUTALITY), hit(6000),
                   dies(7000), hit(8000), effect(9000, "GAINED", BRUTALITY, P1), hit(9500))
    assert stood(hits) == [4000, 6000, 9500]          # the second death has no such line


def test_a_build_line_without_it_says_nothing_of_a_casters_copy(tmp_path):
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), dies(3000), hit(4000), build(5000, P1), hit(6000), effect(7000, "FADED", BRUTALITY, P1))
    assert stood(hits) == [4000, 6000]


def test_two_deaths_and_one_line_after_both(tmp_path):
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), dies(2000), hit(3000), dies(4000), hit(5000), effect(6000, "FADED", BRUTALITY, P1), hit(7000))
    assert stood(hits) == [3000, 5000]


def test_the_killing_hits_millisecond_still_has_everything(tmp_path):
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), dies(3000), hit(3000), hit(3001))
    assert stood(hits) == [3000]


def test_an_end_in_the_deaths_own_millisecond_is_an_end(tmp_path):
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), dies(3000), effect(3000, "FADED", BRUTALITY, P1), hit(5000),
                   effect(6000, "GAINED", BRUTALITY, P1), effect(7000, "FADED", BRUTALITY, P1))
    assert stood(hits) == []


def test_each_casters_copy_is_settled_by_its_own_lines(tmp_path):
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), effect(1100, "GAINED", BRUTALITY, P2, P1), hit(2000), dies(3000), hit(4000),
                   effect(5000, "GAINED", BRUTALITY, P1), hit(5500), effect(6000, "FADED", BRUTALITY, P2, P1), hit(7000))
    assert stood(hits, field="pmask") == [2000, 5500, 7000]
    assert stood(hits, field="omask") == [2000, 4000, 5500]
    assert stood(hits) == [2000, 4000, 5500, 7000]


def test_an_end_that_names_no_caster_counts_when_the_caster_is_gone(tmp_path):
    lines = [monster(500, PET, owner=P2), effect(1000, "GAINED", BRUTALITY, PET, P1), dies(3000), hit(4000), "5000,UNIT_REMOVED,7", hit(5500),
             effect(6000, "FADED", BRUTALITY, 0, P1), hit(7000)]
    assert stood(scanned(tmp_path, *lines)) == [4000, 5500]
    del lines[4]                                       # the caster is still there: the line is not this copy's
    assert stood(scanned(tmp_path, *lines)) == []


def test_what_outlasts_a_death_did_not_change_there(tmp_path):
    outlasts = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), dies(3000), hit(5000), effect(9000, "FADED", BRUTALITY, P1))[0]
    ends = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), dies(3000), hit(5000))[0]
    assert (outlasts["sdt"], outlasts["sdn"]) == (4000, 4000)
    assert ends["sdt"] == 2000


def test_a_units_number_used_again_carries_nothing_over(tmp_path):
    gone = ["5000,UNIT_REMOVED,1", player(5100, P1)]
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), dies(3000), hit(4000), *gone, hit(5500), effect(6000, "FADED", BRUTALITY, P1))
    assert stood(hits) == []
    again = [*HEAD, player(2, P1), monster(2, BOSS), "3,BEGIN_COMBAT"]
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P1), dies(3000), hit(4000), "4500,END_COMBAT", *again, hit(4600), effect(6000, "FADED", BRUTALITY, P1))
    assert stood(hits) == []


def test_a_monsters_death_ends_all_as_before(tmp_path):
    hits = scanned(tmp_path, effect(1000, "GAINED", BREACH, P1, BOSS), hit(2000), dies(3000, BOSS, P1), hit(4000), effect(5000, "FADED", BREACH, P1, BOSS))
    assert stood(hits, "Major Breach", "tmask", TGT_BITS) == [2000]


# ---- what only a build line names ----

def test_an_effect_only_a_build_line_names_stands_from_it(tmp_path):
    hits = scanned(tmp_path, hit(1000), build(2000, P1, BRUTALITY), hit(3000), effect(4000, "FADED", BRUTALITY, P1), hit(5000))
    assert stood(hits) == [3000]
    assert stood(hits, field="pmask") == stood(hits, field="omask") == []       # nobody says whose it is


def test_it_ends_at_a_build_line_without_it(tmp_path):
    hits = scanned(tmp_path, build(2000, P1, BRUTALITY), hit(3000), build(4000, P1, BRUTALITY), hit(4500), build(5000, P1), hit(6000))
    assert stood(hits) == [3000, 4500]


def test_a_casters_line_takes_over_from_the_build_line(tmp_path):
    hits = scanned(tmp_path, build(2000, P1, BRUTALITY), hit(3000), effect(4000, "GAINED", BRUTALITY, P2, P1), hit(5000), effect(6000, "FADED", BRUTALITY, P2, P1), hit(7000))
    assert stood(hits) == [3000, 5000]
    assert hits[1]["sdt"] == 3000                      # it had stood since 2000: nothing changed at 4000


def test_a_copy_that_stands_needs_no_build_line(tmp_path):
    hits = scanned(tmp_path, effect(1000, "GAINED", BRUTALITY, P2, P1), build(2000, P1, BRUTALITY), effect(3000, "FADED", BRUTALITY, P2, P1), hit(4000))
    assert stood(hits) == []


@pytest.mark.parametrize("later, there", [([build(6000, P1, BRUTALITY)], True), ([effect(6000, "FADED", BRUTALITY, P2, P1)], True),
                                          ([effect(6000, "GAINED", BRUTALITY, P2, P1)], False), ([effect(6000, "UPDATED", BRUTALITY, P2, P1)], False),
                                          ([build(6000, P1)], False), ([], False)])
def test_a_death_settles_it_by_the_same_rule(tmp_path, later, there):
    hits = scanned(tmp_path, build(2000, P1, BRUTALITY), dies(3000), hit(4000), *later)
    assert stood(hits) == ([4000] if there else [])


@pytest.mark.parametrize("name, passive, buff", [("Aura of Pride", 163359, 163401), ("Powerful Assault", 61763, 61771), ("Pearlescent Ward", 171900, 172621),
                                                 ("Lucent Echoes", 220061, 220015), ("Merciless Charge", 99787, 99789), ("Sul-Xan's Torment", 154716, 157738),
                                                 ("Calculated Defense", 263873, 268274), ("Standard of Might", 32950, 32948)])
def test_an_id_that_is_not_the_effects_is_not_followed(tmp_path, name, passive, buff):
    ids = [f'500,ABILITY_INFO,{i},"{name}","/a.dds",F,T' for i in (passive, buff)]
    assert stood(scanned(tmp_path, *ids, build(2000, P1, passive), hit(3000), effect(4000, "GAINED", passive, P1), hit(5000)), name) == []
    assert stood(scanned(tmp_path, *ids, build(2000, P1, passive, buff), hit(3000), effect(4000, "GAINED", buff, P1), hit(5000)), name) == [3000, 5000]


# ---- the two counts that read the logs themselves ----

def written(tmp_path, *lines):
    path = tmp_path / "made.log"
    path.write_text("\n".join([*HEAD, player(2, P1), player(2, P2), monster(2, BOSS), "3,BEGIN_COMBAT", *lines, "10000,END_COMBAT", ""]), encoding="utf-8", newline="\n")
    return str(path)


@pytest.mark.parametrize("later, ms", [("FADED", 5000), ("GAINED", 6000), ("UPDATED", 6000)])
def test_the_other_scans_go_by_the_same_rule(tmp_path, later, ms):
    # it stands from 1000 to the death at 3000 and from 6000 to the end at 10000, or from 1000 to 6000
    lines = [effect(1000, "GAINED", BRUTALITY, P1), dies(3000), effect(6000, later, BRUTALITY, P1), effect(10000, "FADED", COURAGE, P1)]
    path = written(tmp_path, *lines)
    assert instances_all.scan(path)["stand"] == {"Major Brutality": ms}
    by_name, by_rule, _ids = rule_cover.scan(path)
    assert by_name["Major Brutality"] == by_rule["Major Brutality"] == ms


def test_no_name_goes_into_the_output(tmp_path):
    path = tmp_path / "made.log"
    path.write_text("\n".join([*HEAD, player(2, P1), monster(2, BOSS), "3,BEGIN_COMBAT", build(5, P1, BRUTALITY), hit(10), ""]), encoding="utf-8")
    _hits, meta = scan.scan_log(str(path))
    assert "Name" not in str(meta["players"]) and "@" not in str(meta)
    assert np.unique([len(p["key"]) for p in meta["players"]]).tolist() == [12]
