"""The survey lake (scripts/survey_lake.py): split logs as Parquet tables.

Needs duckdb (requirements-survey.txt), which CI does not install, so CI
skips this file: run it where duckdb is after a change to the script."""
import importlib.util
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("duckdb")

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "survey_lake.py"
_spec = importlib.util.spec_from_file_location("survey_lake", SCRIPT)
lake = importlib.util.module_from_spec(_spec)
sys.modules["survey_lake"] = lake
_spec.loader.exec_module(lake)

STATE = "1000/2000,5/10,6/12,7/500,0/1000,0,0.5000,0.2500,1.5000"
MAJOR, OTHER = 61743, 777


def begin(session=1700000000000, version=15):
    return f'4,BEGIN_LOG,{session},{version},"NA Megaserver","en","eso.live.12.1"'


def player(ms, unit, name="Somebody", handle="@somebody", level=50):
    return (f'{ms},UNIT_ADDED,{unit},PLAYER,F,{unit},0,F,1,2,"{name}","{handle}",'
            f"9223372036854775999,{level},1800,0,PLAYER_ALLY,T")


def monster(ms, unit, name="Ogre", boss="T"):
    return f'{ms},UNIT_ADDED,{unit},MONSTER,F,0,4321,{boss},0,0,"{name}","",0,50,160,0,HOSTILE,F'


def effect(ms, change, unit, caster, ability=MAJOR):
    target = "*" if unit == caster else f"{unit},{STATE}"
    return f"{ms},EFFECT_CHANGED,{change},1,55,{ability},{caster},{STATE},{target}"


def hit(ms, source, target, result="DAMAGE", value=100, ability=9):
    return f"{ms},COMBAT_EVENT,{result},FIRE,1,{value},0,77,{ability},{source},{STATE},{target},{STATE}"


def info(ms, unit, *effects):
    listed = ",".join(map(str, effects))
    return f"{ms},PLAYER_INFO,{unit},[{listed}],[{','.join('1' for _ in effects)}],[],[],[]"


def write(folder, name, lines):
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_bytes("".join(line + "\r\n" for line in lines).encode("utf-8"))
    return path


@pytest.fixture
def made(tmp_path):
    """made(lines) -> a connection to a lake that holds that one log."""
    opened = []

    def make(lines):
        write(tmp_path / "logs", "a.log", [begin(), *lines])
        report = lake.add(tmp_path / "logs", tmp_path / "lake", say=lambda text: None)
        assert not report.failed
        opened.append(lake.connect(tmp_path / "lake"))
        return opened[-1]

    yield make
    for con in opened:
        con.close()


def rows(con, sql):
    return con.execute(sql).fetchall()


def standings(con, ability=MAJOR):
    """(unit, caster, from ms, to ms, ended by) of an ability's standings."""
    return rows(con, "SELECT unit_id, caster_unit_id, from_ms, to_ms, ended_by FROM standings "
                     f"WHERE ability_id = {ability} ORDER BY from_line, unit_id, caster_unit_id")


class TestLines:
    def test_each_line_is_in_one_table(self, made):
        con = made([player(5, 1), monster(6, 30), hit(10, 1, 30), effect(11, "GAINED", 30, 1),
                    f"12,BEGIN_CAST,0,F,77,9,1,{STATE},*", "13,END_CAST,COMPLETED,77,9",
                    "14,END_CAST,INTERRUPTED,78,9,12,30", f"15,HEALTH_REGEN,20,1,{STATE}", "16,END_LOG"])
        counts = {t: rows(con, f"SELECT count(*) FROM {t}")[0][0] for t in lake.LINE_TABLES}
        assert counts == {"combat_event": 1, "effect_changed": 1, "begin_cast": 1, "end_cast": 2,
                          "health_regen": 1, "other_lines": 4, "bad_lines": 0}
        assert rows(con, "SELECT lines, bad_lines, file FROM logs") == [(10, 0, "a.log")]

    def test_the_fields_of_a_hit(self, made):
        con = made([player(5, 1), monster(6, 30), hit(10, 1, 30, value=123)])
        assert rows(con, "SELECT line_no, ms, action_result, hit_value, ability_id, source_unit_id, target_unit_id, "
                         "target_health, target_health_max, target_ultimate_max, target_x, target_heading, "
                         "target_is_source FROM combat_event") == [
            (4, 10, "DAMAGE", 123, 9, 1, 30, 1000, 2000, 500, 0.5, 1.5, False)]

    def test_an_effect_on_its_own_caster_has_no_target_fields(self, made):
        con = made([player(5, 1), effect(10, "GAINED", 1, 1)])
        assert rows(con, "SELECT source_unit_id, target_is_source, target_unit_id, target_x, on_unit_id "
                         "FROM effect_changed") == [(1, True, None, None, 1)]

    def test_a_line_in_two_pieces_is_kept_apart_and_counted(self, made):
        """As in a split of 13 December 2026, which the live reader of the
        time cut in two: no row of empty fields may come of it."""
        whole = effect(10, "FADED", 30, 1)
        con = made([player(5, 1), monster(6, 30), whole[:26], whole[26:], effect(11, "GAINED", 30, 1)])
        assert rows(con, "SELECT line_no, line FROM bad_lines ORDER BY 1") == [(4, whole[:26]), (5, whole[26:])]
        assert rows(con, "SELECT count(*), count(ability_id) FROM effect_changed") == [(1, 1)]
        assert rows(con, "SELECT bad_lines FROM logs") == [(2,)]

    def test_a_shared_type_with_missing_fields_is_a_bad_line(self, made):
        con = made(["5,UNIT_ADDED,1,PLAYER,F", "6,PLAYER_INFO,1,[1],[1],[]"])
        assert rows(con, "SELECT line_type FROM bad_lines ORDER BY line_no") == [("UNIT_ADDED",), ("PLAYER_INFO",)]

    def test_a_type_the_script_does_not_know_is_kept_and_named(self, made):
        con = made(["5,NEW_THING,1,2"])
        assert rows(con, "SELECT line FROM other_lines WHERE line_type = 'NEW_THING'") == [("5,NEW_THING,1,2",)]
        assert rows(con, "SELECT unknown_types FROM logs") == [(["NEW_THING"],)]


class TestUnits:
    def test_quotes_and_commas_in_a_name(self, made):
        con = made([monster(6, 30, name='Ice "Door", the Third')])
        assert rows(con, "SELECT name, handle, monster_id, is_boss, reaction FROM units") == [
            ('Ice "Door", the Third', "", 4321, True, "HOSTILE")]

    def test_an_id_used_again_is_a_second_unit(self, made):
        con = made([monster(6, 30, "First"), "9,UNIT_REMOVED,30", monster(12, 30, "Second")])
        assert rows(con, "SELECT name, from_ms, to_ms, from_line, to_line, ended_by FROM units ORDER BY from_line") == [
            ("First", 6, 9, 2, 3, "removed"), ("Second", 12, 12, 4, 5, "log end")]

    def test_a_zone_change_ends_all_but_players(self, made):
        con = made([player(5, 1), monster(6, 30), '20,ZONE_CHANGED,1,"Somewhere",VETERAN', "30,END_LOG"])
        assert rows(con, "SELECT unit_id, to_ms, ended_by FROM units ORDER BY 1") == [(1, 30, "log end"), (30, 20, "zone")]

    def test_a_character_id_above_the_signed_range(self, made):
        con = made([player(5, 1)])
        assert rows(con, "SELECT character_id FROM units") == [(9223372036854775999,)]

    def test_abilities_have_one_row_an_id(self, made):
        con = made(['5,ABILITY_INFO,217699,"Magical Banner","/a.dds",F,T,"Magic","Sig","Affix"',
                    '6,ABILITY_INFO,217699,"Fiery Banner","/a.dds",F,T,"Fire","Sig","Affix"',
                    '7,ABILITY_INFO,8,"Ice "Door" Teleport","/b.dds",T,F'])
        assert rows(con, "SELECT ability_id, name, names FROM abilities ORDER BY 1") == [
            (8, 'Ice "Door" Teleport', ['Ice "Door" Teleport']),
            (217699, "Magical Banner", ["Magical Banner", "Fiery Banner"])]

    def test_gear_and_bars(self, made):
        head = "[HEAD,94773,T,16,ARMOR_DIVINES,LEGENDARY,270,STAMINA,T,16,LEGENDARY]"
        neck = "[NECK,171437,T,16,JEWELRY_ARCANE,LEGENDARY,576,INCREASE_BASH_DAMAGE,T,16,EPIC]"
        con = made([player(5, 1), f"7,PLAYER_INFO,1,[142210,45557],[1,1],[{head},{neck}],[1,2],[]"])
        assert rows(con, "SELECT unit_id, slot, item_id, set_id, trait, enchant_quality FROM gear ORDER BY slot") == [
            (1, "HEAD", 94773, 270, "ARMOR_DIVINES", "LEGENDARY"), (1, "NECK", 171437, 576, "JEWELRY_ARCANE", "EPIC")]
        assert rows(con, "SELECT long_term_effects, front_bar, back_bar FROM player_info") == [([142210, 45557], [1, 2], [])]


class TestFights:
    def test_a_short_break_is_the_same_fight(self, made):
        con = made(['5,ZONE_CHANGED,1196,"Kyne\'s Aegis",VETERAN', "10,BEGIN_COMBAT", "500,END_COMBAT", "900,BEGIN_COMBAT",
                    "2000,END_COMBAT", "3001,BEGIN_COMBAT", "4000,END_LOG"])
        assert rows(con, "SELECT fight, from_ms, to_ms, spans, ended, zone, difficulty FROM fights ORDER BY 1") == [
            (1, 10, 2000, 2, True, "Kyne's Aegis", "VETERAN"), (2, 3001, 4000, 1, False, "Kyne's Aegis", "VETERAN")]


class TestStandings:
    def test_gained_until_faded(self, made):
        con = made([player(5, 1), monster(6, 30), effect(10, "GAINED", 30, 1), effect(15, "UPDATED", 30, 1),
                    effect(20, "FADED", 30, 1)])
        assert standings(con) == [(30, 1, 10, 20, "faded")]
        assert rows(con, "SELECT from_line, to_line FROM standings") == [(4, 6)]

    def test_two_casters_stand_side_by_side(self, made):
        con = made([player(5, 1), player(5, 2), monster(6, 30), effect(10, "GAINED", 30, 1), effect(12, "GAINED", 30, 2),
                    effect(20, "FADED", 30, 1), effect(30, "FADED", 30, 2), effect(40, "GAINED", 30, 1)])
        assert standings(con) == [(30, 1, 10, 20, "faded"), (30, 2, 12, 30, "faded"), (30, 1, 40, 40, "log end")]
        assert rows(con, "SELECT from_ms, to_ms, casters FROM uptimes ORDER BY from_line") == [(10, 30, 2), (40, 40, 1)]

    def test_an_update_alone_opens(self, made):
        con = made([player(5, 1), effect(10, "UPDATED", 1, 1), effect(20, "FADED", 1, 1), effect(25, "FADED", 1, 1)])
        assert standings(con) == [(1, 1, 10, 20, "faded")]

    def test_a_death_ends_it_after_its_millisecond(self, made):
        """The killing hit is written after the DIED line, in the same
        millisecond, and the effects still count for it."""
        con = made([player(5, 1), monster(6, 30), effect(10, "GAINED", 30, 1), hit(20, 1, 30, "DIED", 0),
                    hit(20, 1, 30), hit(21, 1, 30)])
        assert standings(con) == [(30, 1, 10, 20, "death")]
        assert rows(con, "SELECT from_line, to_line FROM standings") == [(4, 7)]

    def test_it_can_come_back_after_a_death(self, made):
        con = made([player(5, 1), effect(10, "GAINED", 1, 1), hit(20, 1, 1, "DIED", 0), effect(30, "GAINED", 1, 1),
                    effect(35, "FADED", 1, 1)])
        assert standings(con) == [(1, 1, 10, 20, "death"), (1, 1, 30, 35, "faded")]
        assert rows(con, "SELECT from_ms, to_ms FROM uptimes ORDER BY 1") == [(10, 20), (30, 35)]

    def test_a_unit_that_leaves_takes_its_effects(self, made):
        con = made([player(5, 1), monster(6, 30), effect(10, "GAINED", 30, 1), "20,UNIT_REMOVED,30",
                    effect(25, "GAINED", 30, 1), monster(30, 30), effect(40, "FADED", 30, 1)])
        assert standings(con) == [(30, 1, 10, 20, "removed")]

    def test_a_player_keeps_through_death_what_ends_later(self, made):
        """Food and a mythic's buff outlast a death: their own FADED comes
        minutes after it, and an UPDATED says as much."""
        con = made([player(5, 1), effect(10, "GAINED", 1, 1), effect(11, "GAINED", 1, 1, OTHER), hit(20, 1, 1, "DIED", 0),
                    hit(40, 1, 1, "DIED", 0), effect(90, "FADED", 1, 1), effect(91, "UPDATED", 1, 1, OTHER), "99,END_LOG"])
        assert standings(con) == [(1, 1, 10, 90, "faded")]
        assert standings(con, OTHER) == [(1, 1, 11, 99, "log end")]

    def test_a_player_keeps_through_death_what_is_listed_after_it(self, made):
        con = made([player(5, 1), effect(10, "GAINED", 1, 1), effect(11, "GAINED", 1, 1, OTHER), hit(20, 1, 1, "DIED", 0),
                    info(30, 1, MAJOR), hit(40, 1, 1, "DIED", 0), "99,END_LOG"])
        assert standings(con) == [(1, 1, 10, 40, "death")]
        assert standings(con, OTHER) == [(1, 1, 11, 20, "death")]

    def test_a_monster_keeps_nothing_through_death(self, made):
        con = made([player(5, 1), monster(6, 30), effect(10, "GAINED", 30, 1), hit(20, 1, 30, "DIED", 0),
                    effect(90, "FADED", 30, 1)])
        assert standings(con) == [(30, 1, 10, 20, "death")]

    def test_a_fall_is_a_death(self, made):
        """The game writes this one line for it (src/death_recap.py, #184)."""
        con = made([player(5, 1), effect(10, "GAINED", 1, 1), hit(20, 1, 1, "KILLED_BY_SUBZONE", 0), "99,END_LOG"])
        assert standings(con) == [(1, 1, 10, 20, "death")]

    def test_an_effect_that_only_player_info_names(self, made):
        """Up since before the log began, so no GAINED tells of it."""
        con = made([player(5, 1), info(10, 1, MAJOR, OTHER), info(30, 1, MAJOR), effect(50, "FADED", 1, 1), "99,END_LOG"])
        assert standings(con) == [(1, None, 10, 50, "faded")]
        assert standings(con, OTHER) == [(1, None, 10, 30, "not listed")]
        assert rows(con, f"SELECT from_ms, to_ms FROM uptimes WHERE ability_id = {MAJOR}") == [(10, 50)]

    def test_a_listed_effect_that_a_caster_holds_is_not_doubled(self, made):
        con = made([player(5, 1), effect(8, "GAINED", 1, 1), info(10, 1, MAJOR), effect(20, "FADED", 1, 1),
                    info(30, 1, MAJOR), effect(40, "GAINED", 1, 1), info(45, 1, MAJOR), effect(50, "FADED", 1, 1)])
        assert standings(con) == [(1, 1, 8, 20, "faded"), (1, None, 30, 40, "named"), (1, 1, 40, 50, "faded")]
        assert rows(con, "SELECT from_ms, to_ms FROM uptimes ORDER BY 1") == [(8, 20), (30, 50)]

    def test_a_death_and_an_effect_only_listed(self, made):
        con = made([player(5, 1), info(10, 1, MAJOR, OTHER), hit(20, 1, 1, "DIED", 0), info(30, 1, MAJOR),
                    hit(40, 1, 1, "DIED", 0), effect(60, "GAINED", 1, 1), "99,END_LOG"])
        assert standings(con) == [(1, None, 10, 40, "death"), (1, 1, 60, 99, "log end")]
        assert standings(con, OTHER) == [(1, None, 10, 20, "death")]

    @pytest.mark.parametrize("unit", [player(5, 1), monster(5, 1)])
    def test_a_death_right_before_the_end_comes_first(self, made, unit):
        """Whether the unit's going or the log's end is all that follows."""
        lines = [unit, effect(10, "GAINED", 1, 1), hit(20, 1, 1, "DIED", 0)]
        con = made([*lines, "21,UNIT_REMOVED,1", "99,END_LOG"])
        assert rows(con, "SELECT to_line, to_ms, ended_by FROM standings") == [(5, 20, "death")]

    @pytest.mark.parametrize("unit", [player(5, 1), monster(5, 1)])
    def test_a_death_that_ends_the_log(self, made, unit):
        con = made([unit, effect(10, "GAINED", 1, 1), hit(20, 1, 1, "DIED", 0)])
        assert rows(con, "SELECT to_line, to_ms, ended_by FROM standings") == [(5, 20, "death")]

    def test_effects_on_a_unit_never_added_are_counted(self, made):
        con = made([player(5, 1), effect(10, "GAINED", 77, 1), effect(20, "FADED", 77, 1), effect(21, "GAINED", 1, 1)])
        assert rows(con, "SELECT count(*) FROM standings WHERE unit_id = 77") == [(0,)]
        assert rows(con, "SELECT unplaced_effects FROM logs") == [(2,)]

    def test_an_end_without_a_caster_ends_the_copies_of_casters_gone(self, made):
        con = made([player(5, 1), monster(6, 30), monster(6, 40, "Glyphic"), effect(10, "GAINED", 30, 40),
                    effect(11, "GAINED", 30, 1), "20,UNIT_REMOVED,40", effect(25, "FADED", 30, 0), "50,END_LOG"])
        assert standings(con) == [(30, 40, 10, 25, "faded"), (30, 1, 11, 50, "log end")]

    def test_an_end_without_a_caster_ends_its_own_copy_first(self, made):
        con = made([player(5, 1), monster(6, 30), monster(6, 40), effect(10, "GAINED", 30, 0), effect(11, "GAINED", 30, 40),
                    "20,UNIT_REMOVED,40", effect(25, "FADED", 30, 0), effect(30, "FADED", 30, 0)])
        assert standings(con) == [(30, 0, 10, 25, "faded"), (30, 40, 11, 30, "faded")]

    def test_an_end_without_a_caster_is_not_misled_by_a_number_used_again(self, made):
        con = made([player(5, 1), monster(6, 40), effect(10, "GAINED", 1, 40), "20,UNIT_REMOVED,40", monster(22, 40, "Other"),
                    effect(25, "FADED", 1, 0), "50,END_LOG"])
        assert standings(con) == [(1, 40, 10, 25, "faded")]

    def test_a_caster_that_is_added_after_its_effect_is_there(self, made):
        con = made([player(5, 1), effect(10, "GAINED", 1, 40), monster(11, 40), effect(25, "FADED", 1, 0), "50,END_LOG"])
        assert standings(con) == [(1, 40, 10, 50, "log end")]

    def test_the_effect_at_a_hit(self, made):
        """The join the script's docstring gives."""
        con = made([player(5, 1), monster(6, 30), hit(9, 1, 30), effect(10, "GAINED", 30, 1), hit(12, 1, 30),
                    effect(20, "FADED", 30, 1), hit(22, 1, 30), effect(23, "GAINED", 30, 1, OTHER), hit(24, 1, 30)])
        assert rows(con, lake.AT_A_HIT.format(ability=MAJOR)) == [(9, False), (12, True), (22, False), (24, False)]

    def test_the_effect_at_a_heal_on_oneself(self, made):
        """Such a line has a '*' for its target."""
        heal = f"12,COMBAT_EVENT,HEAL,MAGIC,1,100,0,77,9,1,{STATE},*"
        con = made([player(5, 1), effect(10, "GAINED", 1, 1), heal])
        assert rows(con, lake.AT_A_HIT.format(ability=MAJOR)) == [(12, True)]


class TestAdd:
    def add(self, tmp_path, **more):
        said = []
        report = lake.add(tmp_path / "logs", tmp_path / "lake", say=said.append, **more)
        return report, "\n".join(said)

    def files(self, tmp_path):
        with lake.connect(tmp_path / "lake") as con:
            return rows(con, "SELECT log_id, file, lines FROM logs ORDER BY 1")

    def test_only_what_is_new(self, tmp_path):
        write(tmp_path / "logs", "Kyne's-Aegis.log", [begin(1), player(5, 1)])
        assert self.add(tmp_path)[0].converted == ["Kyne's-Aegis.log"]
        write(tmp_path / "logs", "b.log", [begin(2), player(5, 1)])
        assert self.add(tmp_path)[0].converted == ["b.log"]
        assert self.add(tmp_path)[0].converted == []
        assert self.files(tmp_path) == [(1, "Kyne's-Aegis.log", 2), (2, "b.log", 2)]

    def test_a_log_that_grew_keeps_its_number(self, tmp_path):
        write(tmp_path / "logs", "a.log", [begin(1)])
        write(tmp_path / "logs", "b.log", [begin(2)])
        self.add(tmp_path)
        write(tmp_path / "logs", "a.log", [begin(1), player(5, 1), player(6, 2)])
        assert self.add(tmp_path)[0].converted == ["a.log"]
        assert self.files(tmp_path) == [(1, "a.log", 3), (2, "b.log", 1)]

    def test_a_log_that_cannot_be_replaced_stays_as_it_was(self, tmp_path, monkeypatch):
        """On Windows a query that has the files open keeps them in place."""
        write(tmp_path / "logs", "a.log", [begin(1)])
        self.add(tmp_path)
        write(tmp_path / "logs", "a.log", [begin(1), player(5, 1)])
        rename = Path.rename

        def held(path, target):
            if path.name == "log_id=1":
                raise PermissionError("in use")
            return rename(path, target)

        monkeypatch.setattr(Path, "rename", held)
        assert self.add(tmp_path)[0].failed == {"a.log": "in use"}
        assert self.files(tmp_path) == [(1, "a.log", 1)]
        monkeypatch.undo()
        assert self.add(tmp_path)[0].converted == ["a.log"]
        assert self.files(tmp_path) == [(1, "a.log", 2)]

    def test_a_log_whose_new_tables_cannot_be_put_in_place_stays_as_it_was(self, tmp_path, monkeypatch):
        write(tmp_path / "logs", "a.log", [begin(1)])
        self.add(tmp_path)
        write(tmp_path / "logs", "a.log", [begin(1), player(5, 1)])
        rename = Path.rename

        def held(path, target):
            if path.name == "log-1":
                raise PermissionError("in use")
            return rename(path, target)

        monkeypatch.setattr(Path, "rename", held)
        assert self.add(tmp_path)[0].failed == {"a.log": "in use"}
        assert self.files(tmp_path) == [(1, "a.log", 1)]

    def test_the_games_own_log_is_left_out(self, tmp_path):
        """The app writes the splits beside it, unless it is told otherwise."""
        write(tmp_path / "logs", "Encounter.log", [begin(1), player(5, 1), player(6, 2)])
        write(tmp_path / "logs", "s-Pit.log", [begin(1), player(6, 2)])
        report, said = self.add(tmp_path)
        assert report.converted == ["s-Pit.log"] and "Encounter.log" in said

    @pytest.mark.parametrize("name", ["work", "photos"])
    def test_a_folder_of_other_things_is_left_alone(self, tmp_path, name):
        write(tmp_path / "logs", "a.log", [begin()])
        (tmp_path / "lake" / name).mkdir(parents=True)
        (tmp_path / "lake" / name / "mine.txt").write_text("mine")
        with pytest.raises(SystemExit, match=name):
            self.add(tmp_path)
        assert [str(p.relative_to(tmp_path / "lake")) for p in (tmp_path / "lake").rglob("*.*")] == [os.path.join(name, "mine.txt")]

    def test_what_is_put_into_a_lake_stays(self, tmp_path):
        write(tmp_path / "logs", "a.log", [begin()])
        self.add(tmp_path)
        (tmp_path / "lake" / "work").mkdir()
        self.add(tmp_path)
        assert sorted(p.name for p in (tmp_path / "lake").iterdir()) == ["log_id=1", "work"]

    def test_the_start_of_another_log_is_left_out(self, tmp_path):
        write(tmp_path / "logs", "a-1.log", [begin(1), player(5, 1)])
        self.add(tmp_path)
        write(tmp_path / "logs", "a.log", [begin(1), player(5, 1), player(6, 2)])
        write(tmp_path / "logs", "a-same-session.log", [begin(1), player(7, 3)])
        report, said = self.add(tmp_path)
        assert report.parts == {"a-1.log": "a.log"} and "a-1.log" in said
        assert sorted(f for _, f, _ in self.files(tmp_path)) == ["a-same-session.log", "a.log"]

    def test_the_start_stays_until_the_whole_is_in(self, tmp_path):
        write(tmp_path / "logs", "a-1.log", [begin(1), player(5, 1)])
        self.add(tmp_path)
        write(tmp_path / "logs", "a.log", [begin(1), player(5, 1), "50,BEGIN_COMBAT", "20,END_COMBAT"])
        assert list(self.add(tmp_path)[0].failed) == ["a.log"]
        assert self.files(tmp_path) == [(1, "a-1.log", 2)]
        write(tmp_path / "logs", "a.log", [begin(1), player(5, 1), "50,BEGIN_COMBAT", "60,END_COMBAT"])
        self.add(tmp_path)
        assert [f for _, f, _ in self.files(tmp_path)] == ["a.log"]

    def test_a_start_that_is_in_use_does_not_stop_the_rest(self, tmp_path, monkeypatch):
        write(tmp_path / "logs", "a-1.log", [begin(1), player(5, 1)])
        self.add(tmp_path)
        write(tmp_path / "logs", "a.log", [begin(1), player(5, 1), player(6, 2)])
        write(tmp_path / "logs", "new.log", [begin(2)])
        monkeypatch.setattr(lake, "_put_aside", self.in_use(lake._put_aside, "log_id=1"))
        report, _ = self.add(tmp_path)
        assert report.converted == ["a.log", "new.log"] and report.failed == {"a-1.log": "in use"}
        monkeypatch.undo()
        assert not self.add(tmp_path)[0].failed
        assert [f for _, f, _ in self.files(tmp_path)] == ["a.log", "new.log"]

    @staticmethod
    def in_use(really, name):
        def put_aside(home, *more):
            if home.name == name:
                raise PermissionError("in use")
            return really(home, *more)
        return put_aside

    def test_a_renamed_log_takes_its_old_place(self, tmp_path):
        """The app names a split after its zone, and may do so again later."""
        old = write(tmp_path / "logs", "s-Pit.log", [begin(1), player(5, 1), "10,BEGIN_COMBAT", "20,END_COMBAT"])
        write(tmp_path / "logs", "t-other.log", [begin(1), player(7, 3)])
        self.add(tmp_path)
        old.unlink()
        write(tmp_path / "logs", "s-Trial.log", [begin(1), player(5, 1), "10,BEGIN_COMBAT", "20,END_COMBAT", "30,END_LOG"])
        report, said = self.add(tmp_path)
        assert report.converted == ["s-Trial.log"] and "s-Pit.log" in said
        assert self.files(tmp_path) == [(1, "s-Trial.log", 5), (2, "t-other.log", 2)]

    def test_tables_of_an_older_format_are_never_among_the_rest(self, tmp_path, monkeypatch):
        """The log that has gone cannot be read again, so its tables are kept."""
        logs = [write(tmp_path / "logs", f"{name}.log", [begin(n), player(5, 1)]) for n, name in enumerate(("a", "b", "c"))]
        monkeypatch.setattr(lake, "FORMAT", lake.FORMAT - 1)
        self.add(tmp_path)
        monkeypatch.undo()
        with pytest.raises(SystemExit, match="format"):
            lake.connect(tmp_path / "lake")
        logs[1].unlink()
        write(tmp_path / "logs", "c.log", [begin(2, version=16), player(5, 1)])
        report, said = self.add(tmp_path)
        assert report.converted == ["a.log"] and list(report.failed) == ["c.log"] and "b.log has gone" in said
        assert self.files(tmp_path) == [(1, "a.log", 2)]
        assert [p.name for p in (tmp_path / "lake").glob("format-*/*")] == ["log_id=2"]

    def test_a_fight_in_two_logs_is_told(self, tmp_path):
        fight = ["10,BEGIN_COMBAT", "20,END_COMBAT"]
        write(tmp_path / "logs", "a.log", [begin(1), player(5, 1), *fight])
        write(tmp_path / "logs", "b.log", [begin(1), player(5, 2), *fight])
        report, said = self.add(tmp_path)
        assert report.twice == [("a.log", "b.log", 1)] and "twice" in said
        assert lake.main(["add", "--logs", str(tmp_path / "logs"), "--lake", str(tmp_path / "lake")]) == 1

    def test_brackets_in_a_name_are_only_brackets(self, tmp_path):
        folder = tmp_path / "br [1]"
        folder.mkdir()
        write(folder / "logs", "a1.log", [begin(1)])
        write(folder / "logs", "a[1].log", [begin(2), player(5, 1)])
        self.add(folder)
        with lake.connect(folder / "lake") as con:
            assert rows(con, "SELECT file, session_ms, lines FROM logs ORDER BY 1") == [("a1.log", 1, 1), ("a[1].log", 2, 2)]
            assert rows(con, "SELECT count(*) FROM standings") == [(0,)]

    def test_a_worker_that_is_killed_is_told(self, tmp_path, monkeypatch):
        """A pool of multiprocessing waits for ever for the lost log."""
        class Killed:
            def __init__(self, workers):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def submit(self, work, job):
                future = lake.futures.Future()
                future.set_exception(lake.futures.process.BrokenProcessPool("a worker was killed"))
                return future

        write(tmp_path / "logs", "a.log", [begin(1)])
        write(tmp_path / "logs", "b.log", [begin(2)])
        monkeypatch.setattr(lake.futures, "ProcessPoolExecutor", Killed)
        assert self.add(tmp_path, workers=2)[0].failed == {f: "a worker was killed" for f in ("a.log", "b.log")}
        assert not (tmp_path / "lake" / "add.lock").exists()

    def test_two_whole_copies_give_one(self, tmp_path):
        write(tmp_path / "logs", "a.log", [begin(1), player(5, 1)])
        write(tmp_path / "logs", "a-1.log", [begin(1), player(5, 1)])
        self.add(tmp_path)
        assert [f for _, f, _ in self.files(tmp_path)] == ["a.log"]

    def test_logs_that_are_not_ready_are_passed_over(self, tmp_path):
        write(tmp_path / "logs", "a-temp.log", [begin(1)])
        write(tmp_path / "logs", "empty.log", [])
        assert self.add(tmp_path)[0].converted == []

    @pytest.mark.parametrize("lines, reason", [
        ([begin(version=16)], "version 16"), (["5,END_COMBAT"], "BEGIN_LOG"), (["4,BEGIN_LOG,1,15"], "BEGIN_LOG"), ([begin(1), begin(2)], "2 sessions"),
        ([begin(), "50,BEGIN_COMBAT", "20,END_COMBAT"], "backwards"), ([begin(), hit(5, 1, 30, value="x")], "")])
    def test_a_log_it_cannot_take_fails_alone_and_loudly(self, tmp_path, lines, reason):
        write(tmp_path / "logs", "bad.log", lines)
        write(tmp_path / "logs", "good.log", [begin(3), player(5, 1)])
        report, said = self.add(tmp_path)
        assert list(report.failed) == ["bad.log"] and reason in report.failed["bad.log"] and "bad.log" in said
        assert [f for _, f, _ in self.files(tmp_path)] == ["good.log"]
        assert lake.main(["add", "--logs", str(tmp_path / "logs"), "--lake", str(tmp_path / "lake")]) == 1

    def test_one_run_at_a_time(self, tmp_path):
        write(tmp_path / "logs", "a.log", [begin()])
        self.add(tmp_path)
        (tmp_path / "lake" / "add.lock").write_text("1")
        with pytest.raises(SystemExit, match="add.lock"):
            self.add(tmp_path)

    def test_never_in_the_repository(self, tmp_path):
        write(tmp_path / "logs", "a.log", [begin()])
        with pytest.raises(SystemExit, match="names"):
            lake.add(tmp_path / "logs", SCRIPT.parent.parent / "build" / "lake")

    @pytest.mark.skipif(os.name == "nt", reason="modes are POSIX's")
    def test_only_its_owner_can_read_it(self, tmp_path):
        write(tmp_path / "logs", "a.log", [begin()])
        (tmp_path / "lake").mkdir(mode=0o755)
        self.add(tmp_path)
        assert (tmp_path / "lake").stat().st_mode & 0o077 == 0

    def test_a_query_larger_than_its_memory(self, tmp_path):
        write(tmp_path / "logs", "a.log", [begin()])
        self.add(tmp_path)
        with lake.connect(tmp_path / "lake", memory="60MB") as con:
            con.execute("CREATE TEMP TABLE big AS SELECT hash(i)::VARCHAR || hash(-i) AS text FROM range(3000000) t(i)")
            assert rows(con, "SELECT count(*) FROM big") == [(3000000,)]
        assert [p.name for p in (tmp_path / "lake").iterdir()] == ["log_id=1"]

    def test_query_prints_rows(self, tmp_path, capsys):
        write(tmp_path / "logs", "a.log", [begin(), player(5, 1)])
        self.add(tmp_path)
        assert lake.main(["query", "--lake", str(tmp_path / "lake"), "SELECT file, lines FROM logs"]) == 0
        assert capsys.readouterr().out.splitlines() == ["file\tlines", "a.log\t2"]
