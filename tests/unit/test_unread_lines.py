"""A line the engine cannot take costs that line alone (issue #490), in a
review, at the attach to a log in mid-session and in a live log, and what was
left out is shown."""

import csv
import os

import pytest

import fight_casts
import fight_events
import fight_index
import log_freshness
import review_load
import split_retention
from app_config import AppConfig
from app_startup import build_analyzer
from casts import CAST_ABILITY, CAST_END, CAST_FLAGS, CAST_TARGET, CAST_TIME
from damage_stats import compact_series
from death_recap import DeathRecapRecorder
from engine_events import RecordingListener
from eso_log_parser import ESOLogParser
from esolog_tail import ESOLogAnalyzer, LogFileMonitor, LogSplitter
from pull_outcome import TimeDead
from tests.unit.test_gui import HAVE_QT
from tests.unit.test_review_load import FIXTURE
from unread_lines import UnreadLines

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

LINES = FIXTURE.read_text(encoding="utf-8").splitlines()
FIRST_FIGHT = next(i for i, line in enumerate(LINES) if ",BEGIN_COMBAT" in line)
# A field past the CSV reader's limit: csv.Error, in the parser itself
TOO_LONG = '13000,MAP_CHANGED,1,"' + "a" * 140_000 + '","x"'


@pytest.fixture(autouse=True)
def _csv_limit():
    """The CSV reader's own limit, whatever another test's script set it to
    (it is one for the whole process)."""
    before = csv.field_size_limit(131_072)
    yield
    csv.field_size_limit(before)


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
        assert "1 fight's end of the log could not be read" in analyzer.unread.message()

    def test_no_memory_is_not_a_lines_fault(self, config, monkeypatch):
        def fail(_self, _line):
            raise MemoryError

        monkeypatch.setattr(ESOLogParser, "parse_line", fail)
        with pytest.raises(MemoryError):
            _review(config, FIXTURE)


class TestALateEnd:
    """A fight's end worked out at the next fight's or session's first
    line: what it raises must not cost that line."""

    def test_a_crashed_sessions_fight(self, config, tmp_path, monkeypatch):
        whole = FIXTURE.read_text(encoding="utf-8").splitlines(keepends=True)
        last = max(i for i, line in enumerate(whole) if ",END_COMBAT" in line)
        path = tmp_path / "two.log"
        path.write_text("".join(whole[:last]) + "".join(whole).replace("1755729685851", "1755816085851"),
                        encoding="utf-8")
        real, calls = ESOLogAnalyzer._close_open_fight, []

        def once(self, at):
            calls.append(at)
            if len(calls) == 1:
                raise RuntimeError
            return real(self, at)

        monkeypatch.setattr(ESOLogAnalyzer, "_close_open_fight", once)
        analyzer, fights = _review(config, path)
        assert (analyzer.unread.lines, analyzer.unread.ends) == (0, 1)
        assert [fight.session_stamp for fight in fights[-2:]] == [
            split_retention.session_stamp(1755816085851)] * 2

    def test_a_half_ended_fight_is_not_the_next_sessions(self, config, tmp_path, monkeypatch):
        whole = FIXTURE.read_text(encoding="utf-8").splitlines(keepends=True)
        last = max(i for i, line in enumerate(whole) if ",END_COMBAT" in line)
        path = tmp_path / "two.log"
        path.write_text("".join(whole[:last]) + "".join(whole).replace("1755729685851", "1755816085851"),
                        encoding="utf-8")
        real, calls = TimeDead.end, []

        def third(self, at):
            calls.append(at)
            if len(calls) == 2:  # the crashed session's second fight
                raise RuntimeError
            return real(self, at)

        monkeypatch.setattr(TimeDead, "end", third)
        analyzer, fights = _review(config, path)
        assert analyzer.unread.ends == 1
        assert [fight.session_stamp for fight in fights] == [
            split_retention.session_stamp(ms) for ms in (1755729685851, 1755816085851, 1755816085851)]

    def test_a_fight_fought_on(self, monkeypatch):
        analyzer = ESOLogAnalyzer()
        monkeypatch.setattr(analyzer.waiting_hits, "stop", lambda: True)

        def fail():
            raise RuntimeError

        monkeypatch.setattr(analyzer, "_take_fought_on", fail)
        analyzer._settle_fought_on()
        assert (analyzer.unread.lines, analyzer.unread.ends) == (0, 1)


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
        # The split's loss, not the fights'
        assert analyzer.unread.count == 0
        assert "OverflowError" in monitor.log_splitter.write_error
        assert [event for event in _recorder.events if event[:2] == ("warning", "split")]

    def test_a_line_missing_from_the_split_is_said_until_the_next_session(self, config, tmp_path, monkeypatch):
        log = tmp_path / "Encounter.log"
        log.write_bytes(b"")
        monitor, analyzer, recorder = self._monitor(
            config, log, tail_and_split=True, split_dir=tmp_path / "splits")
        real, raised = LogSplitter.increment_combat_events, []

        def once(self):
            if not raised:
                raised.append(1)
                raise RuntimeError("@somebody")
            real(self)

        monkeypatch.setattr(LogSplitter, "increment_combat_events", once)

        def poll(lines):
            with open(log, "ab") as out:
                out.write("".join(f"{line}\r\n" for line in lines).encode())
            monitor._process_new_lines()

        def said():
            return [event[2] for event in recorder.events if event[:2] == ("warning", "split")]

        poll(LINES[:-1])
        poll(LINES[-1:])
        assert len(said()) == 1 and "@" not in said()[0]
        assert said()[0].startswith("Split file may lack 1 line (first: RuntimeError at ")
        assert analyzer.unread.count == 0
        poll(line.replace("1755729685851", "1755816085851") for line in LINES)
        assert said()[-1] is None
        monitor.log_splitter.cleanup()

    @pytest.mark.parametrize("head", ["\u00b211000", "9" * 5000])
    def test_a_time_that_is_no_number(self, config, tmp_path, head):
        path = _damaged(tmp_path, f"{head},END_CAST,COMPLETED,1,2")
        source = path.read_bytes()
        monitor, analyzer, _recorder = self._monitor(
            config, path, tail_and_split=True, split_dir=tmp_path / "splits")
        monitor.log_splitter.cleanup()
        assert len(analyzer.fight_history.fights) == 2
        assert [split.read_bytes() for split in (tmp_path / "splits").glob("*.log")] == [source]

    @pytest.mark.parametrize("digits", [15, 25, 400])
    def test_an_impossible_date_does_not_fail_the_poll(self, config, tmp_path, digits):
        log = tmp_path / "Encounter.log"
        log.write_bytes(b"")
        monitor, analyzer, recorder = self._monitor(
            config, log, tail_and_split=True, split_dir=tmp_path / "splits")
        text = FIXTURE.read_text(encoding="utf-8").replace("1755729685851", "9" * digits)
        log.write_text(text, encoding="utf-8", newline="\n")
        monitor._process_new_lines()
        assert len(analyzer.fight_history.fights) == 2
        assert [event for event in recorder.events if event[:2] == ("warning", "split")]
        assert not _warnings(recorder)
        assert {fight.timestamp for fight in analyzer.fight_history.fights} == {"Unknown Time"}

    def test_another_log_starts_the_count_again(self, config, tmp_path):
        path = _damaged(tmp_path)
        monitor, analyzer, recorder = self._monitor(config, path)
        monitor.start_over()
        assert analyzer.unread.count == 0
        assert _warnings(recorder)[-1] is None


def test_a_log_read_in_part_is_read_again_by_the_next_build(tmp_path):
    splits = tmp_path / "splits"
    splits.mkdir()
    _damaged(tmp_path).rename(splits / "250820224125-Coral-Aerie-vet.log")
    index = fight_index.FightIndex(tmp_path / "fights.jsonl")
    config = AppConfig(path=tmp_path / "config.json")
    for _build in range(2):
        result = fight_index.backfill(splits, index, lambda: build_analyzer(config, []))
        assert (result["logs"], result["partly"], result["failed"]) == (1, 1, 0)
        assert index.done_names() == set()


def _pulls_log(path, bad=False):
    """The fixture with its hostile flagged a boss, so that its fights are
    pulls, which the index keeps."""
    lines = [line.replace("70,MONSTER,F,0,105634,F", "70,MONSTER,F,0,105634,T") for line in LINES]
    if bad:
        lines.insert(FIRST_FIGHT + 1, TOO_LONG)
    path.write_bytes("".join(f"{line}\r\n" for line in lines).encode())


def test_a_damaged_log_beside_a_whole_one_of_its_session(tmp_path):
    """Its fights replace none of the whole log's, the whole log is noted
    done, and a build with nothing new adds nothing."""
    splits = tmp_path / "splits"
    splits.mkdir()
    _pulls_log(splits / "250820224125-Coral-Aerie-vet.log", bad=True)
    _pulls_log(splits / "250820224125-Coral-Aerie-vet-1.log")
    index = fight_index.FightIndex(tmp_path / "fights.jsonl")
    config = AppConfig(path=tmp_path / "config.json")
    builds = [fight_index.backfill(splits, index, lambda: build_analyzer(config, [])) for _build in range(3)]
    assert len(index.lines) == 2, "the fixture's fights are not pulls"
    assert not any(line.get("partly") for line in index.lines.values())
    assert index.done_names() == {"250820224125-Coral-Aerie-vet-1.log"}
    assert [build["fights"] for build in builds[1:]] == [0, 0]
    assert [build["partly"] for build in builds] == [1, 1, 1]


def test_the_history_build_survives_a_live_log_with_no_date(tmp_path):
    log = tmp_path / "Encounter.log"
    log.write_text(f'5,BEGIN_LOG,{"9" * 25},15,"NA Megaserver","en","eso.live.11.1"\n', encoding="utf-8")
    assert split_retention.latest_session_stamp(log) is None


def test_a_time_or_date_that_is_no_number():
    assert log_freshness.parse_relative_ms("\u00b21,X") is None
    assert log_freshness.parse_relative_ms("9" * 5000 + ",X") is None
    assert log_freshness.parse_relative_ms(" 12 ,X") == 12
    assert log_freshness.parse_begin_log_epoch_ms("5,BEGIN_LOG,\u00b2") is None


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
    assert unread.message() == ("2 lines of the log could not be read: fights may lack something "
                                "(first: line of no known type, ValueError)")


@pytest.mark.skipif(not HAVE_QT, reason="PySide6 not installed")
@pytest.mark.parametrize("digits", [15, 25, 400])
def test_a_trials_result_with_no_date_is_listed(config, tmp_path, digits):
    """The window names the score banner's file by the result's date."""
    from gui.main_window import MainWindow
    from tests.unit.test_gui import _ensure_app
    _ensure_app()
    config.set("banner.dir", str(tmp_path / "banners"))
    last = max(i for i, line in enumerate(LINES) if ",END_COMBAT" in line)
    path = tmp_path / "trial.log"
    path.write_text("\n".join([*LINES[:last], "129000,END_TRIAL,12,1351407,T,253117,35000", *LINES[last:], ""])
                    .replace("1755729685851", "9" * digits), encoding="utf-8")
    _analyzer, fights = _review(config, path)
    assert [bool(fight.trial_result) for fight in fights] == [False, True]
    window = MainWindow(config)
    window.worker_thread.quit()
    window.worker_thread.wait(3000)
    try:
        window._on_trial_result(fights[-1].trial_result)
        for fight in fights:
            window._on_fight_completed(fight)
        window._on_review_loaded("trial.log", fights)
        assert window.history_list.count() >= 2
    finally:
        window.close()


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
        window._on_warning("lines", "1 line" * 30)
        window._on_warning("split", "disk full")
        assert "disk full" in window.warning_label.text()  # not cut off by the one that lasts
        window._on_monitoring_restarting()
        assert "lines" not in window._warnings
    finally:
        window.close()
