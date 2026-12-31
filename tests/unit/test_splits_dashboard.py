"""The page about a year of split logs (scripts/splits_dashboard.py).

Needs duckdb (requirements-survey.txt), which CI does not install, so CI
skips this file: run it where duckdb is after a change to the script, its page
or scripts/survey_lake.py. What the page draws is not tested here."""
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

pytest.importorskip("duckdb")

from tests.unit.test_survey_lake import (
    STATE,
    begin,
    effect,
    hit,
    info,
    lake,
    monster,
    player,
    write,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import splits_dashboard as dashboard

ME, FRIEND = "@the-player", "@a-friend"
START = 1700000000                  # begin()'s session, in seconds
CLEAVE, BLAZE, SWING, FLAIL, TAP = 11, 12, 13, 14, 16688       # the last is the game's own id
ABILITIES = [f'4,ABILITY_INFO,{number},"{name}","/a.dds",F,T' for number, name in (
    (CLEAVE, "Cleave"), (BLAZE, "Blaze"), (SWING, "Swing"), (FLAIL, "Flail"), (TAP, "Light Attack (Ice)"))]
ZONE = '4,ZONE_CHANGED,1196,"Kyne\'s Aegis",VETERAN'


def me(ms, unit=1):
    return player(ms, unit, "Alt of Mine", ME).replace("PLAYER,F,", "PLAYER,T,", 1)


def friend(ms, unit=2):
    return player(ms, unit, "Alt of Theirs", FRIEND)


def cast(ms, unit, ability, track=None):
    return f"{ms},BEGIN_CAST,0,F,{track or ms},{ability},{unit},{STATE},*"


def wears(ms, unit, *sets):
    slots = ("HEAD", "NECK", "CHEST", "SHOULDERS", "HAND", "WAIST", "LEGS", "FEET")
    items = ",".join(f"[{slot},1,T,16,ARMOR_DIVINES,LEGENDARY,{number},STAMINA,T,16,LEGENDARY]" for slot, number in zip(slots, sets))
    return f"{ms},PLAYER_INFO,{unit},[],[],[{items}],[],[]"


def pull(at_s=10, secs=20, boss="Yandir the Butcher", outcome="kill", role="D", local=ME, **more):
    """A line of the app's record, *at_s* seconds into the session."""
    start = START + at_s
    return {"key": f"{start:.3f}", "start_s": start, "end_s": start + secs, "game": "eso.live.12.1", "zone_id": "1196",
            "zone": "Kyne's Aegis", "difficulty": "VETERAN", "boss": boss, "outcome": outcome, "health_left": 0.0,
            "duration_s": secs, "group_boss_dps": 900, "players": 12, "continues": False, "cut": False, "local": local,
            "rows": [{"handle": local, "role": role, "boss_dps": 300}, {"handle": FRIEND, "role": "H", "boss_dps": 5}], **more}


@pytest.fixture
def ask(tmp_path):
    """ask(lines, *pulls) -> the page's data for one log of those lines."""
    def make(lines, *pulls):
        write(tmp_path / "logs", "a.log", [begin(), *ABILITIES, ZONE, *lines])
        report = lake.add(tmp_path / "logs", tmp_path / "lake", say=lambda text: None)
        assert not report.failed
        with lake.connect(tmp_path / "lake") as con:
            return dashboard.gather(con, pulls, dashboard.main_handle(con))
    return make


def named(data, rows, at=1):
    return [[data["names"][value] if i == at else value for i, value in enumerate(row)] for row in rows]


FIGHT = ["10000,BEGIN_COMBAT", "30000,END_COMBAT"]


class TestGather:
    def test_a_player_who_came_again_is_counted_once(self, ask):
        """The local player is added anew at each reload, under one unit id."""
        data = ask([me(5), "6,UNIT_REMOVED,1", me(7), "8,UNIT_REMOVED,1", me(9), monster(10, 30), FIGHT[0],
                    cast(11000, 1, FLAIL), cast(12000, 1, FLAIL), cast(13000, 1, CLEAVE), hit(14000, 1, 30, value=70, ability=CLEAVE),
                    hit(15000, 30, 1, "DIED", 0, SWING), FIGHT[1]])
        assert named(data, data["casts"]) == [[0, "Flail", 2], [0, "Cleave", 1]]
        assert named(data, data["hits"]) == [[0, "Cleave", 70, START + 14]]
        assert named(data, data["deaths"], 2) == [[0, START + 15, "Swing", -1]]

    def test_an_id_that_someone_else_got_later(self, ask):
        data = ask([me(5), FIGHT[0], cast(11000, 1, FLAIL), "12000,UNIT_REMOVED,1", monster(13000, 1), monster(13000, 30), cast(14000, 1, SWING),
                    effect(14000, "GAINED", 1, 1, 186369), hit(15000, 1, 30, ability=SWING), hit(16000, 30, 1, "DIED", 0, SWING), FIGHT[1]])
        assert named(data, data["casts"]) == [[0, "Flail", 1]]
        assert (data["hits"], data["deaths"]) == ([], [])

    def test_only_the_player_and_only_in_fights(self, ask):
        data = ask([me(5), friend(6), monster(7, 30), cast(8, 1, FLAIL), FIGHT[0], cast(11000, 2, FLAIL), cast(11000, 30, SWING),
                    hit(12000, 2, 30, value=999, ability=CLEAVE), hit(13000, 30, 2, "DIED", 0, SWING),
                    FIGHT[1], cast(40000, 1, FLAIL), hit(41000, 30, 1, "DIED", 0, SWING)])
        assert (data["casts"], data["hits"], data["deaths"]) == ([], [], [])
        assert data["fights"] == [[0, START + 10, 20.0]]

    def test_attacks_potions_and_the_like_are_no_skills(self, ask):
        """By id: a potion is cast under the name of its first effect."""
        potion = '6,ABILITY_INFO,45227,"Major Brutality","/a.dds",F,T'
        data = ask([me(5), potion, FIGHT[0], cast(11000, 1, TAP), cast(12000, 1, FLAIL), cast(13000, 1, 45227), FIGHT[1]])
        assert named(data, data["casts"]) == [[0, "Flail", 1]]

    def test_two_lines_of_one_cast_are_one(self, ask):
        data = ask([me(5), FIGHT[0], cast(11000, 1, FLAIL, 7), cast(11100, 1, FLAIL, 7), cast(12000, 1, FLAIL, 8), FIGHT[1]])
        assert named(data, data["casts"]) == [[0, "Flail", 2]]

    def test_a_proc_that_ticks_is_no_cast(self, ask):
        """It is written again on its first tick's track after END_CAST, and
        counts only when the skill is on a bar."""
        ticks = [line for ms in (11000, 12000, 13000) for line in (cast(ms, 1, BLAZE, 7), f"{ms + 1},END_CAST,COMPLETED,7,{BLAZE}")]
        bars = f"9000,PLAYER_INFO,1,[],[],[],[{BLAZE}],[]"
        assert ask([me(5), FIGHT[0], *ticks, FIGHT[1]])["casts"] == []
        data = ask([me(5), bars, FIGHT[0], *ticks, FIGHT[1]])
        assert named(data, data["casts"]) == [[0, "Blaze", 1]]

    def test_fatecarver_is_cast_by_its_effect(self, ask):
        """The log writes no BEGIN_CAST for it, and may name the effect alone."""
        carver = '6,ABILITY_INFO,186369,"Pragmatic Fatecarver","/a.dds",F,T'
        data = ask([me(5), friend(6), carver, FIGHT[0], effect(11000, "GAINED", 1, 1, 186369), effect(13000, "GAINED", 2, 2, 186369), FIGHT[1],
                    effect(31000, "FADED", 1, 1, 186369)])
        assert named(data, data["casts"]) == [[0, "Pragmatic Fatecarver", 1]]

    def test_a_death_has_the_ability_of_its_own_line(self, ask):
        """Not the largest hit of the moment, and a fall has no ability."""
        data = ask([me(5), monster(7, 30), FIGHT[0], hit(12000, 30, 1, value=9000, ability=BLAZE), hit(12000, 30, 1, "DIED", 0, SWING),
                    hit(20000, 1, 1, "KILLED_BY_SUBZONE", 0, 0), FIGHT[1]])
        assert named(data, data["deaths"], 2) == [[0, START + 12, "Swing", -1], [0, START + 20, "A fall or the like", -1]]

    def test_the_largest_hit_of_each_ability(self, ask):
        data = ask([me(5), monster(7, 30), FIGHT[0], hit(11000, 1, 30, value=50, ability=CLEAVE), hit(12000, 1, 30, value=80, ability=CLEAVE),
                    hit(13000, 1, 30, "CRITICAL_DAMAGE", 90, BLAZE), hit(14000, 1, 30, "CRITICAL_HEAL", 700, FLAIL),
                    f"15000,COMBAT_EVENT,DAMAGE,FIRE,1,600,0,77,{SWING},1,{STATE},*", FIGHT[1]])
        assert named(data, data["hits"]) == [[0, "Blaze", 90, START + 13], [0, "Cleave", 80, START + 12]]

    def test_no_more_hits_than_a_page_shows(self, ask):
        more = [f'4,ABILITY_INFO,{n},"Skill {n}","/a.dds",F,T' for n in range(20, 28)]
        data = ask([*more, me(5), monster(7, 30), FIGHT[0], *(hit(11000 + n, 1, 30, value=n, ability=n) for n in range(20, 28)), FIGHT[1]])
        assert [row[2] for row in data["hits"]] == [27, 26, 25, 24, 23]

    def test_sets_of_three_pieces_with_the_perfected_ones(self, ask):
        """313 and 528 are Titanic Cleave and its perfected kind, 270 is worn in two pieces."""
        data = ask([me(5), wears(6, 1, 528, 528, 528, 270, 270), *FIGHT, "40000,BEGIN_COMBAT", wears(41000, 1, 313, 313, 313), "45000,END_COMBAT"])
        assert named(data, data["worn"]) == [[0, "Titanic Cleave", 25]]

    def test_a_set_taken_off_is_worn_no_more(self, ask):
        """An outfit with no such set ends the one before it."""
        data = ask([me(5), wears(6, 1, 313, 313, 313), *FIGHT, wears(35000, 1, 313, 313, 270), "40000,BEGIN_COMBAT", "45000,END_COMBAT"])
        assert named(data, data["worn"]) == [[0, "Titanic Cleave", 20]]

    def test_perfected_and_plain_pieces_make_one_set(self, ask):
        data = ask([me(5), wears(6, 1, 313, 313, 528, 528), *FIGHT])
        assert named(data, data["worn"]) == [[0, "Titanic Cleave", 20]]

    def test_an_evening_ends_at_six(self, ask):
        """A log that goes on past it has two visits, so that a period of the
        page takes each with the boss fights of its evening."""
        begun = datetime.fromtimestamp(START).astimezone()
        six = (begun + timedelta(days=begun.hour >= 6)).replace(hour=6, minute=0, second=0, microsecond=0)
        at = round(six.timestamp()) - START
        fights = [line for s in (at - 120, at - 60, at + 60) for line in (f"{s}000,BEGIN_COMBAT", f"{s + 10}000,END_COMBAT")]
        assert [fight[0] for fight in ask([me(5), *fights])["fights"]] == [0, 0, 1]

    def test_players_met_are_numbers(self, ask):
        data = ask([me(5), friend(6), player(7, 3, "Nobody", ""), *FIGHT])
        assert data["visits"] == [[START + 10, 0, "Veteran", "", 0, [0]]]

    def test_players_met_were_there_in_the_fights(self, ask):
        """Not all of the session's: who left before a place was not met there."""
        there = '40000,ZONE_CHANGED,1389,"Bal Sunnar",VETERAN'
        data = ask([me(5), friend(6), *FIGHT, "35000,UNIT_REMOVED,2", there, player(41000, 3, "New One", "@new-one"),
                    "50000,BEGIN_COMBAT", "60000,END_COMBAT", player(70000, 4, "Late One", "@late-one")])
        assert [(data["places"][visit[1]][0], visit[5]) for visit in data["visits"]] == [("Kyne's Aegis", [0]), ("Bal Sunnar", [1])]

    def test_who_has_left_is_met_no_more(self, ask):
        """Their UNIT_REMOVED can come fights later: with a PLAYER_INFO for
        others and none for them, they were there only if they cast or came."""
        def there(*lines):
            data = ask([me(5), friend(6), FIGHT[0], info(10001, 1), *lines, FIGHT[1], "40000,UNIT_REMOVED,2"])
            return data["visits"][0][5]
        assert there() == []
        assert there(info(10002, 2)) == [0]
        assert there(cast(11000, 2, FLAIL)) == [0]
        assert there(player(11000, 3, "New One", "@new-one")) == [0]

    def test_an_id_with_several_names_has_its_last(self, ask):
        """A scribed skill's id is named anew for each script in the group."""
        named_as = '{},ABILITY_INFO,99,"{} Contingency","/a.dds",F,T'
        data = ask([me(5), monster(7, 30), named_as.format(8, "Chilling"), FIGHT[0], cast(11000, 1, 99), named_as.format(12000, "Fiery"),
                    cast(13000, 1, 99), cast(14000, 1, 99), hit(15000, 1, 30, value=70, ability=99), hit(16000, 30, 1, "DIED", 0, 99), FIGHT[1]])
        assert named(data, data["casts"]) == [[0, "Chilling Contingency", 1], [0, "Fiery Contingency", 2]]
        assert named(data, data["hits"]) == [[0, "Fiery Contingency", 70, START + 15]]
        assert named(data, data["deaths"], 2) == [[0, START + 16, "Fiery Contingency", -1]]

    def test_a_fight_in_two_logs_counts_once(self, tmp_path):
        """From the log that has all of it: here the other ends in the fight."""
        lines = [*ABILITIES, ZONE, me(5), FIGHT[0], cast(11000, 1, FLAIL)]
        write(tmp_path / "logs", "a.log", [begin(), *lines, "12000,END_LOG"])
        write(tmp_path / "logs", "b.log", [begin(), *lines, cast(13000, 1, FLAIL), FIGHT[1]])
        report = lake.add(tmp_path / "logs", tmp_path / "lake", say=lambda text: None)
        assert len(report.twice) == 1
        with lake.connect(tmp_path / "lake") as con:
            data = dashboard.gather(con, [], ME)
        assert (data["fights"], named(data, data["casts"])) == ([[0, START + 10, 20.0]], [[0, "Flail", 2]])


class TestTheAppsRecord:
    def test_a_fight_has_the_role_of_the_nearest_boss_fight(self, ask):
        fights = [line for s in (10, 50, 90, 110) for line in (f"{s}000,BEGIN_COMBAT", f"{s + 10}000,END_COMBAT")]
        data = ask([me(5), *fights], pull(10, role="T"), pull(110, role="H"))
        assert [visit[3] for visit in data["visits"]] == ["T", "H"]
        assert [fight[0] for fight in data["fights"]] == [0, 0, 1, 1]

    def test_a_death_in_a_boss_fight_names_the_boss(self, ask):
        data = ask([me(5), monster(7, 30), FIGHT[0], hit(12000, 30, 1, "DIED", 0, SWING), FIGHT[1],
                    "60000,BEGIN_COMBAT", hit(61000, 30, 1, "DIED", 0, SWING), "70000,END_COMBAT"], pull())
        assert [data["bosses"][row[3]] if row[3] >= 0 else None for row in data["deaths"]] == ["Yandir the Butcher", None]

    def test_pulls(self, ask):
        data = ask([me(5), *FIGHT, "90000,END_LOG"], pull(outcome="wipe", health_left=41.5), pull(40, cut=True), pull(70, outcome="a new one"))
        same = [0, "Veteran", "D", 0, 0]                    # place, difficulty, role, version, boss
        assert data["pulls"] == [[START + 10, *same, dashboard.OUTCOMES.index("wipe"), 41.5, 20, 300, 900, 0],
                                 [START + 40, *same, dashboard.OUTCOMES.index("kill"), 0.0, 20, 300, 900, 1],
                                 [START + 70, *same, dashboard.OUTCOMES.index("unseen"), 0.0, 20, 300, 900, 0]]
        assert (data["versions"], data["bosses"]) == (["12.1"], ["Yandir the Butcher"])

    def test_a_pull_that_the_game_cut_in_two_is_one(self, ask):
        """Began as its first part, ended as its last."""
        data = ask([me(5), *FIGHT, "200000,END_LOG"], pull(10, outcome="wipe", health_left=60.0, cut=True),
                   pull(35, outcome="left", health_left=50.0, cut=True, continues=True), pull(60, secs=15, continues=True), pull(100))
        assert [(row[0], data["outcomes"][row[6]], row[7], row[8], row[11]) for row in data["pulls"]] == [
            (START + 10, "kill", 0.0, 65, 1), (START + 100, "kill", 0.0, 20, 0)]

    def test_a_part_without_its_pull_is_a_pull(self, ask):
        """The part before is not in the record, or is of another boss."""
        data = ask([me(5), *FIGHT, "200000,END_LOG"], pull(10, continues=True), pull(40, boss="Lord Falgravn", continues=True))
        assert [row[0] for row in data["pulls"]] == [START + 10, START + 40]

    def test_only_this_players_and_only_of_these_logs(self, ask):
        """Another's record, or another folder's, adds nothing."""
        data = ask([me(5), *FIGHT], pull(), pull(12, local=FRIEND), pull(-5000), pull(9000))
        assert [row[0] for row in data["pulls"]] == [START + 10]

    def test_a_trial_needs_no_record(self, ask):
        there = '35000,ZONE_CHANGED,1389,"Bal Sunnar",VETERAN'
        assert ask([me(5), *FIGHT, there, "40000,BEGIN_COMBAT", "45000,END_COMBAT"])["places"] == [
            ["Kyne's Aegis", True], ["Bal Sunnar", False]]


class TestThePage:
    def write(self, tmp_path, *more, lines=None, pulls=None, code=0):
        lines = [me(5), friend(6), *FIGHT] if lines is None else lines
        pulls = [pull()] if pulls is None else pulls
        write(tmp_path / "logs", "a.log", [begin(), *ABILITIES, ZONE, *lines])
        (tmp_path / "fights.jsonl").write_text("".join(json.dumps(line) + "\n" for line in pulls), encoding="utf-8")
        assert dashboard.main(["--logs", str(tmp_path / "logs"), "--lake", str(tmp_path / "lake"),
                               "--fights", str(tmp_path / "fights.jsonl"), "--no-open", *more]) == code
        return (tmp_path / "lake" / "dashboard.html").read_text(encoding="utf-8")

    def data(self, html):
        return json.loads(re.search(r'id="data">(.*?)</script>', html, re.DOTALL).group(1))

    def test_nobody_is_named(self, tmp_path):
        html = self.write(tmp_path)
        data = self.data(html)
        assert len(data["pulls"]) == len(data["fights"]) == 1 and "me" not in data
        assert not [name for name in (ME, FRIEND, "the-player", "a-friend", "Alt of") if name in html]

    def test_the_own_handle_on_request(self, tmp_path):
        html = self.write(tmp_path, "--me-shown")
        assert self.data(html)["me"] == ME and FRIEND not in html

    def test_a_name_cannot_end_the_script(self, tmp_path):
        zone = '5,ZONE_CHANGED,9,"</script><b>",NORMAL'
        html = self.write(tmp_path, lines=[me(5), zone, *FIGHT])
        assert self.data(html)["places"][0][0] == "</script><b>"
        assert html.count("</script>") == dashboard.TEMPLATE.read_text(encoding="utf-8").count("</script>")

    def test_without_the_apps_record(self, tmp_path, capsys):
        html = self.write(tmp_path, pulls=())
        assert self.data(html)["pulls"] == [] and len(self.data(html)["fights"]) == 1
        assert "build the fight history in the app" in capsys.readouterr().out

    def test_a_log_that_cannot_be_read_is_told(self, tmp_path):
        write(tmp_path / "logs", "broken.log", ["no log at all"])
        assert self.data(self.write(tmp_path, code=1))["unread"] == 1

    def test_the_page_asks_no_other_server(self):
        html = dashboard.TEMPLATE.read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
        assert not re.search(r"https?:|src=|@import|url\(|fetch\(", html)
        assert html.count("/*DATA*/") == 1

    def test_not_into_a_checkout(self, tmp_path):
        with pytest.raises(SystemExit, match="lies in a checkout"):
            dashboard.main(["--lake", str(tmp_path / "lake"), "--out", str(dashboard.ROOT / "dashboard.html"), "--no-open"])

    def test_logs_without_their_player(self, tmp_path):
        with pytest.raises(SystemExit, match="player who made it"):
            self.write(tmp_path, lines=FIGHT)
