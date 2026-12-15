"""The measuring scripts of the performance review (issue #390, part 3):
scripts/replay_speed.py, scripts/window_speed.py, scripts/list_speed.py,
scripts/worst_case.py, scripts/banner_cost.py and long_run.py's figures
beside the game. Each test
checks a figure the script would get wrong if it measured the wrong thing."""

import contextlib
import importlib.util
import io
import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
GOLDEN = ROOT / "tests" / "fixtures" / "golden_fight.log"

_app = QApplication.instance() or QApplication([])


def _script(name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


replay_speed = _script("replay_speed")
window_speed = _script("window_speed")
list_speed = _script("list_speed")
worst_case = _script("worst_case")
banner_cost = _script("banner_cost")
long_run = _script("long_run")


def _run_alone(name: str, args: list[str]) -> tuple[int, str]:
    """The script run in a process of its own: long_run runs Qt's event loop,
    and after app.exec() returns Qt takes the application for closing, which
    changes how every later window of this process behaves."""
    import subprocess
    done = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / f"{name}.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", timeout=300, check=False,
                          env=os.environ | {"QT_QPA_PLATFORM": "offscreen"})
    return done.returncode, done.stdout + done.stderr


def _said(call, *args) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = call(*args)
    return code, out.getvalue()


class TestReplaySpeed:
    def test_a_review_lists_the_logs_fights_and_sizes_them(self):
        found = replay_speed.one_run(GOLDEN, "review", SRC, False, 0)
        assert found["fights"] == 2
        # Windows' process clock moves in 15.6 ms steps, longer than this replay
        assert found["wall"] > 0 and found["cpu"] >= 0
        if sys.platform == "win32":
            assert found["cycles"] > 0
        assert found["entry_median"] > 1000 and found["entry_max"] >= found["entry_median"]

    def test_an_attach_lists_the_session_and_writes_its_split(self):
        found = replay_speed.one_run(GOLDEN, "attach", SRC, False, 0)
        assert found["fights"] == 2
        if sys.platform == "win32":
            assert found["written"] >= GOLDEN.stat().st_size

    def test_each_lines_time_goes_to_its_type(self):
        found = replay_speed.one_run(GOLDEN, "review", SRC, True, 0)
        assert found["count"]["COMBAT_EVENT"] == 7
        assert found["count"]["END_COMBAT"] == 2
        assert found["by_type"]["(parse)"] > 0
        assert found["by_type"]["COMBAT_EVENT"] > 0 and found["by_type"]["END_COMBAT"] > 0

    def test_a_version_older_than_review_load_is_read_by_its_loop(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "review_load", None)  # its import raises ImportError
        assert replay_speed.one_run(GOLDEN, "review", SRC, False, 0)["fights"] == 2

    def test_a_run_is_a_process_of_its_own(self):
        found = replay_speed.run(GOLDEN, "review", SRC)
        assert found["fights"] == 2

    def test_against_gives_the_ratio_of_the_second_tree(self, monkeypatch, tmp_path):
        other = tmp_path / "src"
        other.mkdir()
        (other / "esolog_tail.py").write_text("")
        monkeypatch.setattr(replay_speed, "run", lambda log, mode, tree, **_: {
            "wall": 1.1 if tree == other else 1.0, "cpu": 2.4 if tree == other else 2.0})
        code, said = _said(replay_speed.main, [str(GOLDEN), "--against", str(other), "--runs", "2"])
        assert code == 0
        assert "x1.100" in said and "x1.200" in said

    def test_a_log_or_tree_that_is_not_there_is_refused(self, tmp_path):
        assert _said(replay_speed.main, [str(tmp_path / "none.log")])[0] == 2
        assert _said(replay_speed.main, [str(GOLDEN), "--tree", str(tmp_path)])[0] == 2

    def test_the_spread_is_the_range_against_the_median(self):
        assert "(spread 66.7%)" in replay_speed.spread([1.0, 2.0, 1.5])


class TestWorstCase:
    def test_a_session_is_counted_by_its_units_and_fights(self):
        found = worst_case.survey_one(str(GOLDEN))["sessions"]
        assert len(found) == 1
        session = found[0]
        assert (session["players"], session["monsters"], session["fights"]) == (2, 1, 2)
        assert session["most present"] == 3
        assert session["largest fight"]["lines"] > 0

    def test_a_unit_removed_is_no_longer_present(self, tmp_path):
        log = tmp_path / "a.log"
        log.write_bytes(b'0,BEGIN_LOG,1755729685851,15,"NA Megaserver","en","eso.live.11"\n'
                        b'1,UNIT_ADDED,1,PLAYER,T,1,0,F,1,1,"x","@x",0,50,0,0,PLAYER_ALLY,T\n'
                        b'2,UNIT_REMOVED,1\n'
                        b'3,UNIT_ADDED,2,MONSTER,F,0,0,F,0,0,"y","",0,50,0,0,HOSTILE,F\n'
                        b'4,BEGIN_COMBAT\n5,END_COMBAT\n')
        session = worst_case.survey_one(str(log))["sessions"][0]
        assert session["most present"] == 1
        assert session["largest fight"]["at start"] == 1

    def test_a_file_windows_would_fetch_is_left_out(self, monkeypatch):
        monkeypatch.setattr(worst_case, "not_on_disk", lambda path: True)
        code, said = _said(worst_case.survey, [GOLDEN], 1)
        assert "1 left out" in said and code == 1

    def test_the_survey_gives_the_fights_a_day(self):
        code, said = _said(worst_case.survey, [GOLDEN], 1)
        assert code == 0
        assert "fights a day, over 1 days with a fight: median 2" in said

    def test_each_fight_is_timed_against_its_units(self):
        code, said = _said(worst_case.scale, [GOLDEN], 1)
        assert code == 0
        assert "units present" in said and "the costliest fight" in said
        row = next(line.split() for line in said.splitlines() if line.strip().startswith("0-19"))
        assert int(row[1]) == 2  # fights
        assert float(row[2]) > 0 and float(row[3]) > 0  # us a line, END_COMBAT ms

    def test_short_fights_are_left_out(self):
        code, said = _said(worst_case.scale, [GOLDEN])
        assert code == 1 and "no fight of 100 lines" in said


class TestListSpeed:
    def test_each_mark_gives_the_time_of_a_new_fight(self):
        code, said = _said(list_speed.main, [str(GOLDEN), "--upto", "12", "--marks", "5,12", "--block", "4"])
        assert code == 0
        rows = {int(line.split()[0]): line.split() for line in said.splitlines() if line.strip()[:1].isdigit()
                and "fights from" not in line}
        assert set(rows) == {5, 12}
        assert all(float(row[1]) > 0 and float(row[2]) >= float(row[1]) for row in rows.values())

    def test_each_block_of_fights_gets_a_zone_of_its_own(self, monkeypatch):
        from gui.fight_list import FightList
        zones, add = [], FightList.add_fight
        monkeypatch.setattr(FightList, "add_fight", lambda self, entry: (zones.append(entry.zone_id), add(self, entry))[1])
        code, _ = _said(list_speed.main, [str(GOLDEN), "--upto", "10", "--marks", "10", "--block", "4"])
        assert code == 0
        assert zones == ["z0"] * 4 + ["z1"] * 4 + ["z2"] * 2

    def test_a_log_that_is_not_there_is_refused(self, tmp_path):
        code, said = _said(list_speed.main, [str(tmp_path / "none.log")])
        assert code == 2 and "no such log" in said


class TestWindowSpeed:
    def test_the_start_and_each_view_are_timed(self):
        code, said = _said(window_speed.main, [str(GOLDEN), "--quiet", "0.5", "--limit", "60"])
        assert code == 0
        assert "2 fights listed" in said
        for name in ("first fight listed", "show the largest fight", "player window, build",
                     "player window, deaths", "positions window"):
            assert name in said

    def test_the_largest_fight_has_the_most_players(self):
        class Fight:
            def __init__(self, players, seconds):
                self.players, self.duration_s = [{}] * players, seconds
        fights = [Fight(2, 90), Fight(4, 10), Fight(4, 30)]
        assert window_speed.largest(fights) is fights[2]


class TestBannerCost:
    def test_a_picture_that_is_not_there_is_refused(self, tmp_path):
        assert _said(banner_cost.main, [str(tmp_path / "none.png")])[0] == 2

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows' own counters")
    def test_a_processs_time_and_memory_are_read(self):
        import ctypes
        kernel32 = ctypes.WinDLL("kernel32")
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        seconds, peak = banner_cost.child_figures(kernel32.GetCurrentProcess())
        assert seconds > 0 and peak > 10


@pytest.fixture(scope="class")
def fed_run(tmp_path_factory):
    """One profiled long_run on a growing log, shared by the tests that read
    it: each run takes six seconds."""
    out = tmp_path_factory.mktemp("long_run") / "run.prof"
    code, said = _run_alone("long_run", [str(GOLDEN), "--minutes", "0.1", "--rate", "20", "--every", "2",
                                        "--profile", str(out), "--profile-from", "1"])
    return code, said, out


@pytest.mark.skipif(sys.platform != "win32", reason="long_run measures with Windows' own counters")
class TestLongRunBesideTheGame:
    def test_the_minutes_cost_and_each_fights_are_given(self, fed_run):
        code, said, _ = fed_run
        assert code == 0
        lines = said.splitlines()
        assert "cpu s a min  MB written  UI ms a fight" in lines[0]
        rows = [line.split() for line in lines[1:] if line.strip()[:1].isdigit()]
        assert rows and int(rows[-1][2].replace(",", "")) >= 2  # fights listed
        assert float(rows[-1][10]) > 0  # processor seconds a minute
        assert any(float(row[12].replace(",", "")) > 0 for row in rows)  # the window's ms a fight

    def test_profile_is_written_from_the_fight_count_given(self, fed_run):
        import pstats
        code, said, out = fed_run
        assert code == 0
        assert "profiling from" in said
        assert int(said.split("profiling from", 1)[1].split()[0]) >= 1
        names = {name for _file, _line, name in pstats.Stats(str(out)).stats}
        assert "sample" in names  # the window's thread, not only the feeder's

    def test_rate_0_feeds_nothing_and_the_window_idles(self):
        code, said = _run_alone("long_run", [str(GOLDEN), "--minutes", "0.03", "--rate", "0", "--every", "1"])
        assert code == 0
        rows = [line.split() for line in said.splitlines()[1:] if line.strip()[:1].isdigit()]
        assert rows
        assert all(float(row[1].replace(",", "")) == 0 for row in rows)  # MB fed
        assert all(int(row[2].replace(",", "")) == 0 for row in rows)  # fights listed
