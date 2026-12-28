"""A line the engine cannot take costs that line alone (issue #490), in a
review, at the attach to a log in mid-session and in a live log, and what was
left out is shown."""

import os

import pytest

import fight_casts
import fight_events
import review_load
from app_config import AppConfig
from app_startup import build_analyzer
from casts import CAST_ABILITY, CAST_END, CAST_FLAGS, CAST_TARGET, CAST_TIME
from damage_stats import compact_series
from death_recap import DeathRecapRecorder
from engine_events import RecordingListener
from eso_log_parser import ESOLogParser
from esolog_tail import ESOLogAnalyzer, LogFileMonitor
from tests.unit.test_gui import HAVE_QT
from tests.unit.test_review_load import FIXTURE
from unread_lines import UnreadLines

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

LINES = FIXTURE.read_text(encoding="utf-8").splitlines()
FIRST_FIGHT = next(i for i, line in enumerate(LINES) if ",BEGIN_COMBAT" in line)
# A field past the CSV reader's limit: csv.Error, in the parser itself
TOO_LONG = '13000,MAP_CHANGED,1,"' + "a" * 140_000 + '","x"'


@pytest.fixture
def config(tmp_path):
    return AppConfig(path=tmp_path / "config.json")


def _damaged(tmp_path, bad=TOO_LONG, at=FIRST_FIGHT + 1):
    path = tmp_path / "Encounter.log"
    path.write_bytes("".join(f"{line}\r\n" for line in [*LINES[:at], bad, *LINES[at:]]).encode())
    return path


def _review(config, path):
    analyzer = build_analyzer(config, [])
    _shown, fights = review_load.replay_log(analyzer, path)
    return analyzer, fights


def _figures(fights):
    return [(fight.zone_name, fight.group_dps, len(fight.players)) for fight in fights]


def _warnings(recorder):
    return [event[2] for event in recorder.events if event[0] == "warning" and event[1] == "lines"]


class _Warned(RecordingListener):
    def on_warning(self, source, message):
        self.events.append(("warning", source, message))


class TestReview:
    def test_the_rest_of_the_log_is_read(self, config, tmp_path):
        whole, fights = _review(config, FIXTURE)
        assert whole.unread.message() is None
        analyzer, left = _review(config, _damaged(tmp_path))
        assert _figures(left) == _figures(fights) and len(left) == 2
        assert analyzer.unread.count == 1
        assert analyzer.unread.message().startswith("1 line of the log could not be read")

    def test_a_line_the_engine_raises_on(self, config, monkeypatch):
        real = ESOLogAnalyzer._handle_combat_event
        raised = []

        def once(self, entry):
            if not raised:
                raised.append(entry)
                raise RuntimeError("@somebody")
            return real(self, entry)

        monkeypatch.setattr(ESOLogAnalyzer, "_handle_combat_event", once)
        analyzer, fights = _review(config, FIXTURE)
        assert len(fights) == 2
        said = analyzer.unread.message()
        assert "line COMBAT_EVENT, RuntimeError at test_unread_lines.py:" in said
        assert "@" not in said

    def test_the_logs_end_can_raise(self, config, monkeypatch):
        def fail(_self):
            raise ValueError

        monkeypatch.setattr(ESOLogAnalyzer, "finish", fail)
        analyzer, fights = _review(config, FIXTURE)
        assert len(fights) == 2
        assert "the end of the log, ValueError" in analyzer.unread.message()

    def test_no_memory_is_not_a_lines_fault(self, config, monkeypatch):
        def fail(_self, _line):
            raise MemoryError

        monkeypatch.setattr(ESOLogParser, "parse_line", fail)
        with pytest.raises(MemoryError):
            _review(config, FIXTURE)


class TestLive:
    def _monitor(self, config, path, **options):
        recorder = _Warned()
        analyzer = build_analyzer(config, [recorder])
        return LogFileMonitor(analyzer, path, **options), analyzer, recorder

    def test_an_attach_in_mid_session_lists_the_fights(self, config, tmp_path):
        """The line is in the last 50 KB too, which the monitor reads first
        for the zone: it raised there with no guard at all."""
        _monitor, analyzer, recorder = self._monitor(config, _damaged(tmp_path))
        assert len(analyzer.fight_history.fights) == 2
        assert analyzer.unread.count == 1
        assert len(_warnings(recorder)) == 1

    def test_a_tailed_line_does_not_cost_the_fight(self, config, tmp_path):
        log = tmp_path / "live" / "Encounter.log"
        log.parent.mkdir()
        log.write_bytes(b"")
        source = _damaged(tmp_path).read_bytes()
        monitor, analyzer, recorder = self._monitor(
            config, log, tail_and_split=True, split_dir=tmp_path / "splits")
        with open(log, "ab") as out:
            out.write(source)
        monitor._process_new_lines()
        monitor.log_splitter.cleanup()
        assert len(analyzer.fight_history.fights) == 2
        assert len(_warnings(recorder)) == 1
        # The split is the log's bytes, the damaged line with them
        assert [split.read_bytes() for split in (tmp_path / "splits").glob("*.log")] == [source]

    def test_a_line_the_splitter_raises_on_still_reaches_the_engine(self, config, tmp_path, monkeypatch):
        def fail(_self, _entry, _line):
            raise OverflowError

        monkeypatch.setattr(LogFileMonitor, "_handle_log_splitting", fail)
        monitor, analyzer, _recorder = self._monitor(
            config, _damaged(tmp_path, LINES[FIRST_FIGHT + 1]), tail_and_split=True, split_dir=tmp_path / "splits")
        monitor.log_splitter.cleanup()
        assert len(analyzer.fight_history.fights) == 2
        assert analyzer.unread.count == len(LINES) + 1  # once for each line

    def test_another_log_starts_the_count_again(self, config, tmp_path):
        path = _damaged(tmp_path)
        monitor, analyzer, recorder = self._monitor(config, path)
        monitor.start_over()
        assert analyzer.unread.count == 0
        assert _warnings(recorder)[-1] is None


class TestDamagedFigures:
    """Kept as its line comes, met only as the fight is packed."""

    def test_an_event_past_its_fields(self):
        recorder = fight_events.EventRecorder()
        recorder._add(1000, fight_events.HIT, "a", "1", "9" * 20, "b", "2", 10 ** 20, -(10 ** 20), 5)
        recorder._add(1000, fight_events.HIT, "a", "1", "²", "b", "2", 1, 2, 3)
        first, second = recorder.fight_events(0, 2000).records()
        assert (first.value, first.value2, first.value3) == ((1 << 31) - 1, -(1 << 31), 5)
        assert first.ability_id == second.ability_id == ""

    def test_a_cast_past_its_fields(self):
        cast = [None] * (max(CAST_TIME, CAST_ABILITY, CAST_TARGET, CAST_END, CAST_FLAGS) + 1)
        cast[CAST_TIME], cast[CAST_ABILITY], cast[CAST_END], cast[CAST_FLAGS] = 1000, "9" * 20, 10 ** 15, 0
        assert len(fight_casts.pack([("1", [cast])], 0)) == 1

    def test_a_damage_past_64_bits_keeps_the_list(self):
        series = [[0.0, 10 ** 20]]
        assert compact_series(series) is series

    def test_a_hit_cut_short_is_no_recap_row(self):
        recorder = DeathRecapRecorder(lambda unit: unit, lambda ability: (ability, ""))
        fields = ["DAMAGE", "PHYSICAL", "1", "500", "0", "7", "100", "9", "1/1"] + ["0"] * 8 + ["3"]
        recorder.record(1000, fields, "3")
        assert recorder.last_hit_fields("3", 1000) is None
        events = fight_events.EventRecorder()
        events.note_on_player(1000, "DAMAGE", fields, "3", lambda: ("a", "b", "9"))
        assert not events._events


def test_a_name_in_a_lines_type_is_not_shown():
    unread = UnreadLines()
    unread.note(ValueError("@Bob"), '1000,BOB,1')
    unread.note(ValueError("@Bob"), 'no comma')
    assert unread.message() == ("2 lines of the log could not be read, so the fights may lack something "
                                "(first: line of no known type, ValueError)")


@pytest.mark.skipif(not HAVE_QT, reason="PySide6 not installed")
def test_a_reviews_banner_says_so_until_it_ends(config):
    from gui.main_window import MainWindow
    from tests.unit.test_gui import _ensure_app
    _ensure_app()
    _analyzer, fights = _review(config, FIXTURE)
    window = MainWindow(config)
    window.worker_thread.quit()
    window.worker_thread.wait(3000)
    try:
        window._on_review_loaded("old.log", fights, unread="1 line <b> could not be read")
        assert "1 line &lt;b&gt; could not be read" in window.banner.text()
        window._refresh_names()
        assert "1 line &lt;b&gt;" in window.banner.text()
        window._on_review_loaded("old.log", fights)
        assert "⚠" not in window.banner.text()
        window._on_warning("lines", "1 line")
        window._on_monitoring_restarting()
        assert "lines" not in window._warnings
    finally:
        window.close()
