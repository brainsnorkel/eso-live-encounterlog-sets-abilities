"""The measuring scripts of the reliability review (issue #390, part 2):
scripts/fuzz_engine.py, scripts/check_live_against_review.py,
scripts/fault_table.py and scripts/long_run.py. Each must see the fault it
looks for: a measure that cannot fail says nothing."""

import contextlib
import importlib.util
import io
import os
import random
import sys
import threading
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "fixtures" / "golden_fight.log"


_app = QApplication.instance() or QApplication([])  # the cells' engine workers are Qt objects


def _script(name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


fuzz_engine = _script("fuzz_engine")
live_against_review = _script("check_live_against_review")
fault_table = _script("fault_table")
long_run = _script("long_run")


class TestFuzzEngine:
    LINE = "11000,COMBAT_EVENT,DAMAGE,PHYSICAL,1,90000"

    def test_every_kind_of_damage_is_made(self):
        rng = random.Random(1)
        kinds = {fuzz_engine.damage(rng, self.LINE, "12000,END_COMBAT")[0] for _time in range(500)}
        assert kinds == set(fuzz_engine.KINDS)

    def test_a_kept_time_gets_no_wrong_value(self):
        rng = random.Random(1)
        for _time in range(2000):
            kind, lines = fuzz_engine.damage(rng, self.LINE, "12000,END_COMBAT", first=1)
            if kind in ("field", "fields", "value"):
                assert lines[0].startswith("11000,")

    def test_the_same_seed_and_pass_damage_the_same_lines(self):
        passes = [fuzz_engine.one_pass(str(GOLDEN), 7, 3, 2, 1e9, str(ROOT / "src"), 1) for _time in range(2)]
        assert passes[0] == passes[1]
        assert passes[0]["damaged"]

    def test_what_a_line_raises_is_named_without_the_line(self, monkeypatch):
        from esolog_tail import ESOLogAnalyzer

        def fail(_self, _entry):
            raise ValueError("a line with @somebody")

        monkeypatch.setattr(ESOLogAnalyzer, "process_log_entry", fail)
        found = fuzz_engine.one_pass(str(GOLDEN), 7, 0, 1000, 1e9, str(ROOT / "src"))
        assert sum(found["raised"].values()) >= 30
        assert all(place.startswith("ValueError at ") and "@" not in place for place, _kind in found["raised"])

    def test_a_line_that_does_not_end_is_stopped_and_named(self, monkeypatch):
        from esolog_tail import ESOLogAnalyzer
        real = ESOLogAnalyzer.process_log_entry

        def turn(self, entry):
            while entry.event_type == "END_LOG":
                time.sleep(0.001)
            return real(self, entry)

        monkeypatch.setattr(ESOLogAnalyzer, "process_log_entry", turn)
        found = fuzz_engine.one_pass(str(GOLDEN), 7, 0, 100_000, 1e9, str(ROOT / "src"), 0, 0.3)
        assert [place for place, _kind in found["raised"]] == ["Stopped at ? on END_LOG"]
        assert found["fights"] == 2  # and the lines before it were read


class TestLiveAgainstReview:
    @pytest.mark.parametrize("way", ["tail", "attach"])
    def test_the_golden_log_is_the_same_both_ways(self, way):
        found = live_against_review.one_log(str(GOLDEN), 1 << 30, way, 390, 300)
        assert found["fights"] == found["got"] == 2
        assert not found["fields"]
        assert (found["missing"], found["added"], found["same_bytes"]) == (0, 0, True)
        assert found["polls"] > 3

    def test_a_line_the_live_reading_loses_is_seen(self, monkeypatch):
        from esolog_tail import LogFileMonitor
        real = LogFileMonitor._process_one_line
        monkeypatch.setattr(LogFileMonitor, "_process_one_line",
                            lambda self, line, offset=None: None if line.startswith("21000,") else real(self, line, offset))
        found = live_against_review.one_log(str(GOLDEN), 1 << 30, "tail", 390, 300)
        assert found["differ"] == 1
        assert found["missing"] == 1


class TestFaultTable:
    def _run(self, *parts):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            assert fault_table.main(list(parts)) == 0
        return said.getvalue()

    def test_a_cells_fault_is_named_with_what_came_of_it(self):
        said = self._run("history")
        assert "its last line cut short" in said
        assert "6 written, 4 read back" in said
        assert "0 cells raised" in said

    def test_a_cell_that_raises_is_reported_and_the_next_one_runs(self, monkeypatch):
        def fail(_folder):
            raise OSError("no")
        monkeypatch.setattr(fault_table, "CELLS", [("history", "one", fail), ("history", "two", lambda _folder: "fine")])
        said = self._run("history")
        assert "RAISED OSError" in said and "fine" in said and "1 cells raised" in said

    def test_the_second_session_is_another_one(self):
        one, two = fault_table.session(), fault_table.session(1)
        assert one != two
        assert one.splitlines()[1:] == two.splitlines()[1:]


class TestLongRun:
    def test_a_log_played_again_is_another_session(self):
        line = b'1000,BEGIN_LOG,1755729685851,15,"NA Megaserver"\r\n'
        assert long_run.moved_on(line, 0) == line
        assert long_run.moved_on(line, 2) == b'1000,BEGIN_LOG,1773009685851,15,"NA Megaserver"\r\n'
        assert long_run.moved_on(b"1000,END_LOG\r\n", 2) == b"1000,END_LOG\r\n"

    def test_the_logs_are_fed_whole_and_then_again(self, tmp_path):
        target, done, written = tmp_path / "Encounter.log", threading.Event(), [0]
        feeder = threading.Thread(target=long_run.feed, args=([GOLDEN], target, 1_000_000, done, written), daemon=True)
        feeder.start()
        size = GOLDEN.stat().st_size
        end = time.monotonic() + 20
        while written[0] < 2 * size and time.monotonic() < end:
            time.sleep(0.01)
        done.set()
        feeder.join(10)
        data = target.read_bytes()
        assert data[:size] == GOLDEN.read_bytes()
        assert data.count(b",BEGIN_LOG,") >= 2
        assert data.splitlines()[1:3] == GOLDEN.read_bytes().splitlines()[1:3]
