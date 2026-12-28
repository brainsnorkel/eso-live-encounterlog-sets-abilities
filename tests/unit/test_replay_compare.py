"""scripts/replay_compare.py (issue #329): the replay of a log through two
trees of the engine, and what the comparison says.

Everything here reads the two-fight golden log, never a real one. Most
tests run a replay in this process, through the engine the tests already
have. The few that need a second engine (a tree with one rule changed)
start the script's own replay processes."""

import array
import dataclasses
import datetime
import enum
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path, PurePosixPath

import pytest

from fight_history import FightHistoryEntry

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
GOLDEN = REPO_ROOT / 'tests' / 'fixtures' / 'golden_fight.log'
# The rule the changed tree has wrong: every fight gets one death more
RULE = "entry.deaths = self.fight_deaths  # this fight's player deaths"
CHANGED = "entry.deaths = self.fight_deaths + 1"


def _load():
    path = REPO_ROOT / 'scripts' / 'replay_compare.py'
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return module


rc = _load()


def _copied(source: Path, target: Path) -> Path:
    """A copy of a tree's src/ and data/ without the 2,400 pictures, which
    no replay opens: to copy them, and to hash them for each key of the
    tree, was most of the time of the test that needs a copy (issue #519)."""
    for part in ('src', 'data'):
        shutil.copytree(source / part, target / part,
                        ignore=shutil.ignore_patterns('__pycache__', '*.png', '*.jpg', '*.webp'))
    return target


@pytest.fixture(scope='module')
def plain_tree(tmp_path_factory) -> Path:
    """The repository's own src/ and data/."""
    return _copied(REPO_ROOT, tmp_path_factory.mktemp('plain-tree'))


@pytest.fixture(scope='module')
def changed_tree(plain_tree, tmp_path_factory) -> Path:
    """The same tree with one rule changed."""
    tree = _copied(plain_tree, tmp_path_factory.mktemp('changed-tree'))
    engine = tree / 'src' / 'esolog_tail.py'
    text = engine.read_text(encoding='utf-8')
    assert text.count(RULE) == 1
    engine.write_text(text.replace(RULE, CHANGED), encoding='utf-8')
    return tree


@pytest.fixture(scope='module')
def logs(tmp_path_factory) -> Path:
    """A logs folder of the tests' own, holding the golden log."""
    folder = tmp_path_factory.mktemp('logs')
    shutil.copy2(GOLDEN, folder / '250821084125-Golden.log')
    return folder


@pytest.fixture(scope='module')
def cache(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp('replay-cache')


@pytest.fixture
def replayed(tmp_path, monkeypatch):
    """replay() in this process: the repository's engine, which the tests
    have imported already, over a log."""
    monkeypatch.setattr(sys, 'path', list(sys.path))

    def run(log=GOLDEN, limit=None, at_fight=None):
        return rc.replay(REPO_ROOT, Path(log), limit, tmp_path, at_fight=at_fight)
    return run


def _rows(lines):
    return [json.loads(line) for line in lines]


# ------------------------------------------------------- the stable form --

class _Colour(enum.Enum):
    RED = 1


class _Slotted:
    __slots__ = ('a', 'b')

    def __init__(self):
        self.a, self.b = 1, {2, 1}


@dataclasses.dataclass
class _Record:
    name: str
    at: tuple


@pytest.mark.parametrize("value, form", [
    (None, None), (True, True), (3, 3), ("x", "x"), (1.5, 1.5),
    (float("nan"), {"__float__": "nan"}),
    ((1, [2, (3,)]), [1, [2, [3]]]),
    ({3, 1, 2}, {"__set__": [1, 2, 3]}),
    # A set Python hands over as 8, 1 whatever the process's hash seed
    ({8, 1}, {"__set__": [1, 8]}),
    (frozenset({"b", "a"}), {"__set__": ["a", "b"]}),
    ({1: "a", "1": "b"}, {"#1": "a", "1": "b"}),
    ({(1, 2): "pair"}, {"#[1,2]": "pair"}),
    ({_Colour.RED: 1}, {"#_Colour.RED": 1}),
    (_Colour.RED, {"__enum__": "_Colour.RED"}),
    (PurePosixPath("a/b"), {"__path__": "a/b"}),
    (_Record("n", (1, 2)), {"__type__": "_Record", "name": "n", "at": [1, 2]}),
    (len, {"__type__": "builtin_function_or_method"}),
])
def test_the_stable_form_of(value, form):
    assert rc.stable(value) == form


def test_an_object_is_told_by_its_fields():
    assert rc.stable(_Slotted()) == {"__type__": "_Slotted", "a": 1, "b": {"__set__": [1, 2]}}


def test_bytes_and_arrays_are_a_length_and_a_hash():
    packed = rc.stable(b"abc")
    assert packed["__bytes__"] == 3 and len(packed["sha256"]) == 64
    numbers = rc.stable(array.array("i", [1, 2]))
    assert numbers["__array__"] == "i"
    assert rc.stable(array.array("i", [1, 3]))["sha256"] != numbers["sha256"]


def test_a_value_that_holds_itself_ends():
    loop = [1]
    loop.append(loop)
    assert rc.stable(loop) == [1, {"__again__": "list"}]


def test_the_wall_clock_is_left_out_of_an_entry():
    one, other = FightHistoryEntry(), FightHistoryEntry()
    one.ended_at, other.ended_at = 1.0, 2.0
    assert rc.entry_fields(one) == rc.entry_fields(other)
    assert 'ended_at' not in rc.entry_fields(one)
    assert set(rc.entry_fields(one)) == set(FightHistoryEntry.__slots__) - {'ended_at'}
    # ... and of an entry inside whatever a callback is handed
    assert 'ended_at' not in rc.stable([one])[0] and rc.stable({"fight": one}) == rc.stable({"fight": other})
    other.deaths = 1
    assert rc.entry_fields(one) != rc.entry_fields(other)


# ------------------------------------------------------------ one replay --

def test_a_replay_holds_the_fights_and_the_listeners_events_in_order(replayed):
    head, *rows = _rows(replayed())
    assert (head["log"], head["fights"], head["bytes"]) == ("golden_fight.log", 2, GOLDEN.stat().st_size)
    events = [row for row in rows if "event" in row]
    fights = [row for row in rows if "fight" in row]
    assert head["events"] == len(events)
    assert [row["fight"] for row in fights] == [0, 1]
    assert [row["args"][0]["fight"] for row in events if row["event"] == "fight_completed"] == [0, 1]
    kinds = [row["event"] for row in events]
    assert kinds.index("zone_changed") < kinds.index("fight_completed") and kinds[-1] == "zone_changed"
    assert next(row["args"] for row in events if row["event"] == "zone_changed") == [
        {"value": "Coral Aerie"}, {"value": "VETERAN"}]
    # A fight is delivered as one hash for each field but the wall clock
    delivered = next(row for row in events if row["event"] == "fight_completed")["args"][0]["fields"]
    assert set(delivered) == set(fights[0]["fields"]) == set(FightHistoryEntry.__slots__) - {'ended_at'}
    # The engine was told where each line is in the log: the first fight's
    # lines (its locator) run from its BEGIN_COMBAT to its END_COMBAT
    data = GOLDEN.read_bytes()
    assert fights[0]["fields"]["locator"][4:6] == [data.index(b"10000,BEGIN_COMBAT"), data.index(b"70000,END_COMBAT")]


def test_the_groups_hits_after_the_last_fight_are_settled_as_the_log_ends(replayed, tmp_path):
    lines = GOLDEN.read_bytes().splitlines(keepends=True)
    end = next(index for index, line in enumerate(lines) if line.strip() == b"70000,END_COMBAT")
    assert lines[end - 1].startswith(b"51000,COMBAT_EVENT,DAMAGE,")
    log = tmp_path / "fought-on.log"
    log.write_bytes(b"".join(lines[:end + 1]) + lines[end - 1].replace(b"51000,", b"71000,", 1))
    kinds = [row["event"] for row in _rows(replayed(log)) if "event" in row]
    # No line of the log follows the hit: only the end of the replay sends the fight again
    assert kinds[-2:] == ["fight_completed", "fight_updated"]


def test_two_replays_of_one_tree_are_the_same_bytes(replayed, tmp_path):
    for name in ("one", "two"):
        rc.write_replay(replayed(), tmp_path / f"{name}.jsonl.gz")
    written = (tmp_path / "one.jsonl.gz").read_bytes()
    assert written == (tmp_path / "two.jsonl.gz").read_bytes()
    # ... whenever they are written: the gzip header holds no name and no time
    assert (written[3], written[4:8]) == (0, bytes(4))
    head, events, fights = rc.read_replay(tmp_path / "one.jsonl.gz")
    assert (head["fights"], len(fights), len(events)) == (2, 2, head["events"])


def test_the_part_read_ends_at_a_whole_line(replayed):
    data = GOLDEN.read_bytes()
    second_fight = data.index(b"BEGIN_COMBAT", data.index(b"END_COMBAT"))
    line_start = data.rindex(b"\n", 0, second_fight) + 1
    # A limit in the middle of the line reads up to the line's start
    head, *_rest = _rows(replayed(limit=second_fight + 3))
    assert (head["bytes"], head["fights"]) == (line_start, 1)
    whole, *_rest = _rows(replayed(limit=len(data)))
    assert (whole["bytes"], whole["fights"]) == (len(data), 2)


def test_a_replay_tells_where_each_fight_ended(replayed):
    seen = []
    whole = replayed(at_fight=lambda done, fights: seen.append((done, len(fights))))
    assert [count for _done, count in seen] == [1, 2]
    assert whole == replayed()  # being told changes nothing of the replay
    # A replay limited to those bytes ends with that fight, told before the
    # replay's end; one byte short of them lacks its END_COMBAT line, and
    # lists it only as the log ends (issue #460)
    def told(limit):
        counts = [0]
        head = _rows(replayed(limit=limit, at_fight=lambda _done, fights: counts.append(len(fights))))[0]
        return head, counts[-1]

    for done, count in seen:
        head, last_told = told(done)
        assert (head["bytes"], head["fights"], last_told) == (done, count, count)
        head, last_told = told(done - 1)
        assert (head["fights"], last_told) == (count, count - 1)


def test_a_replay_process_writes_the_lines_of_what_it_is_handed_to_run(tmp_path):
    out = tmp_path / "kept" / "out.jsonl.gz"
    seen = []

    def run(tree, log, limit, scratch):
        seen.append((tree, log, limit, os.path.samefile(scratch, os.getcwd())))
        return ['{"made": "here"}']

    here = os.getcwd()
    assert rc.replay_process(str(tmp_path), str(GOLDEN), "12", str(out), run=run) == 0
    assert seen == [(tmp_path.resolve(), GOLDEN.resolve(), 12, True)]
    assert rc.read_replay(out)[0] == {"made": "here"} and os.getcwd() == here


def test_a_zipped_log_replays_as_the_log_does(replayed, tmp_path):
    packed = tmp_path / "golden_fight.log.zip"
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(GOLDEN, "golden_fight.log")
    plain, zipped = _rows(replayed()), _rows(replayed(packed))
    assert zipped[0].pop("log") == "golden_fight.log.zip"
    plain[0].pop("log")
    # Everything else is the same, where each fight's lines are in the log included
    assert zipped == plain
    assert rc.log_size(packed) == GOLDEN.stat().st_size
    assert rc.head_hash(packed) == rc.head_hash(GOLDEN)
    # A zip of two logs is no split of the app's: which log is meant?
    with zipfile.ZipFile(packed, "a") as archive:
        archive.write(GOLDEN, "another.log")
    with pytest.raises(rc.CannotCompare, match="holds 2 logs, not one"):
        replayed(packed)


def test_a_callback_the_recorder_cannot_write_down_is_recorded_as_that(monkeypatch):
    recorder = rc.Recorder()
    recorder.on_zone_changed("Sunspire", "VETERAN")
    monkeypatch.setattr(rc, "stable", lambda value: 1 / 0)
    recorder.on_new_thing("x")
    assert recorder.events == [("zone_changed", [("value", "Sunspire"), ("value", "VETERAN")]),
                               ("new_thing", [("value", {"__not_recorded__": "ZeroDivisionError"})])]
    assert not hasattr(recorder, "something_else")


# --------------------------------------------------------- the comparison --

def test_the_differences_of_two_forms():
    before = {"a": 1, "b": [1, 2, 3], "c": {"x": 1}, "gone": 0}
    after = {"a": 1, "b": [1, 5], "c": {"x": "1"}, "new": 0}
    assert list(rc.differences(before, after, "f")) == [
        ("f.b (length)", 3, 2), ("f.b[1]", 2, 5), ("f.c.x", 1, "1"),
        ("f.gone", 0, "(absent)"), ("f.new", "(absent)", 0)]
    assert list(rc.differences([1, {"k": 2.0}], [1, {"k": 2.0}])) == []
    # 1 and True are equal to Python and not the same result; nor are 1 and 1.0, or 0.0 and -0.0
    assert list(rc.differences({"k": 1}, {"k": True}, "f")) == [("f.k", 1, True)]
    assert [repr(found) for found in rc.differences([1, 0.0, 2.5], [1.0, -0.0, 2.5], "f")] == [
        "('f[0]', 1, 1.0)", "('f[1]', 0.0, -0.0)"]


def _replay_files(replayed, tmp_path, change):
    """Two replay files of the golden log, the second with *change* made
    to its rows."""
    lines = replayed()
    rc.write_replay(lines, tmp_path / "before.jsonl.gz")
    rows = _rows(lines)
    change(rows)
    rc.write_replay([rc._text(row) for row in rows], tmp_path / "after.jsonl.gz")
    return tmp_path / "before.jsonl.gz", tmp_path / "after.jsonl.gz"


def test_equal_replays_compare_equal(replayed, tmp_path):
    before, after = _replay_files(replayed, tmp_path, lambda rows: None)
    result = rc.compare("a.log", before, after)
    assert (result.differs, result.fights, result.differing, result.notes) == (False, 2, {}, [])


def test_a_fight_that_differs_is_named_with_the_field_and_both_values(replayed, tmp_path):
    def change(rows):
        fight = next(row for row in rows if row.get("fight") == 1)
        fight["fields"]["deaths"] += 2
        fight["fields"]["players"][0]["dps"] = -1.0

    result = rc.compare("a.log", *_replay_files(replayed, tmp_path, change))
    assert result.differs and list(result.differing) == [1]
    assert list(result.differing[1]) == ["deaths", "players"]
    assert result.differing[1]["deaths"] == [("deaths", 0, 2)]
    where, _before, after = result.differing[1]["players"][0]
    assert (where, after) == ("players[0].dps", -1.0)
    # The fight's label has the zone and the time, and no player
    assert "Golden" not in result.labels[1] and result.labels[1]
    assert result.notes == []
    assert (result.places, result.left_out) == ({"deaths": 1, "players[].dps": 1}, {})


def test_a_field_with_many_differences_keeps_the_first_and_counts_them_all_by_place(replayed, tmp_path):
    lines = replayed()
    for name, value in (("before", 0), ("after", 1)):
        rows = _rows(lines)
        fight = next(row for row in rows if row.get("fight") == 0)
        fight["fields"]["tracked"] = [{"uptime": value, "unit": {"70": value}} for _n in range(4)]
        rc.write_replay([rc._text(row) for row in rows], tmp_path / f"{name}.jsonl.gz")
    result = rc.compare("a.log", tmp_path / "before.jsonl.gz", tmp_path / "after.jsonl.gz")
    assert [where for where, _before, _after in result.differing[0]["tracked"]] == [
        "tracked[0].unit.70", "tracked[0].uptime", "tracked[1].unit.70", "tracked[1].uptime"]
    assert result.left_out == {(0, "tracked"): 4}
    assert result.places == {"tracked[].unit.#": 4, "tracked[].uptime": 4}


def test_a_place_is_where_a_value_is_without_list_positions_and_numbers_as_keys():
    assert rc.place("players[3].gear[11].trait") == "players[].gear[].trait"
    assert rc.place("damage.by_target.70.hits[2]") == "damage.by_target.#.hits[]"
    assert rc.place("seen.#-12") == "seen.#"
    assert rc.place("players[1].gear (length)") == "players[].gear (length)"
    assert rc.place("healing.effects.Major Breach[0].source") == "healing.effects.Major Breach[].source"
    assert rc.place("bars.2h.slot5") == "bars.2h.slot5"


def test_the_report_gives_values_for_a_logs_first_fights_and_counts_the_places():
    sides = [rc.Side("abc1234", Path("b"), key="1" * 64), rc.Side("the working tree", Path("a"), key="2" * 64)]
    result = rc.LogResult("a.log", fights=5)
    for index in range(5):
        result.differing[index] = {"deaths": [("deaths", 0, index + 1)]}
        result.labels[index] = f"Zone, time {index}"
    result.differing[0]["players"] = [("players[0].dps", 1.0, 2.0)]
    result.left_out[0, "players"] = 7
    result.places.update({"players[].dps": 8, "deaths": 5})
    lines = rc.report([result, rc.LogResult("same.log", fights=4)], sides, rc.Counts(2, 2), 12.4,
                      what="named (3 MB)").splitlines()
    assert lines[0] == "a.log: 5 fights, 5 differ" and not any("same.log" in line for line in lines)
    assert lines[1:4] == ["  fight 0 (Zone, time 0): deaths, players", "    deaths: 0 -> 1",
                          "    players[0].dps: 1.0 -> 2.0"]
    assert "    ... and 7 more in players" in lines
    # Values for the log's first three fights that differ; the others are named with their fields
    assert "    deaths: 0 -> 3" in lines and "    deaths: 0 -> 4" not in lines
    assert "  fight 4 (Zone, time 4): deaths" in lines
    assert sum("first 3 fights that differ; --all-values shows the other 2" in line for line in lines) == 1
    at = lines.index("Where the values differ, over all the logs (a place in a list as [], a number as a key as #):")
    assert lines[at + 1:at + 4] == ["        8  players[].dps", "        5  deaths", ""]
    assert lines[at + 4:] == [
        "For the pull request (no name of a player is in these lines):",
        "  replay_compare: before abc1234 (111111111111), after the working tree (222222222222)",
        "  named (3 MB): 2 logs, 9 fights compared; 5 fights differ in 1 logs",
        "  fights that differ, by field: deaths 5, players 1",
        "  2 replays run, 2 from the cache, 12 s"]

    everything = rc.report([result], sides, rc.Counts(), 0, shown=None)
    assert "    deaths: 0 -> 5" in everything and "--all-values" not in everything
    fields_only = rc.report([result], sides, rc.Counts(), 0, shown=0)
    assert "->" not in fields_only and "--all-values" not in fields_only
    assert "  fight 4 (Zone, time 4): deaths" in fields_only
    # Only the commonest places are listed
    result.places.update({f"field{number}": 1 for number in range(30)})
    lines = rc.report([result], sides, rc.Counts(), 0).splitlines()
    assert "  ... and 7 more places" in lines
    assert sum(line.endswith(("  players[].dps", "  deaths")) or "  field" in line for line in lines) == rc.SHOWN_PLACES


def test_an_entry_that_differed_only_when_it_was_delivered_shows(replayed, tmp_path):
    def change(rows):
        event = next(row for row in rows if row.get("event") == "fight_completed")
        event["args"][0]["fields"]["group_dps"] = "0" * 20

    result = rc.compare("a.log", *_replay_files(replayed, tmp_path, change))
    assert result.differs and not result.differing
    assert dict(result.event_kinds) == {"fight_completed": 1}
    assert len(result.notes) == 1 and "(fight_completed) in group_dps" in result.notes[0]


def _two_replays(replayed, tmp_path, change):
    """Two replay files of the golden log, *change* made to the rows of
    each with 0 for the first and 1 for the second."""
    lines = replayed()
    for number, name in enumerate(("before", "after")):
        rows = _rows(lines)
        change(rows, number)
        rc.write_replay([rc._text(row) for row in rows], tmp_path / f"{name}.jsonl.gz")
    return tmp_path / "before.jsonl.gz", tmp_path / "after.jsonl.gz"


def test_a_value_that_differs_in_type_only_shows_in_a_fight_and_in_an_event(replayed, tmp_path):
    def change(rows, number):
        event = next(row for row in rows if row.get("event") == "zone_changed")
        event["args"][0]["value"] = (1, True)[number]
        fight = next(row for row in rows if row.get("fight") == 0)
        fight["fields"]["deaths"] = (0, False)[number]

    result = rc.compare("a.log", *_two_replays(replayed, tmp_path, change))
    assert result.differs and dict(result.event_kinds) == {"zone_changed": 1}
    assert result.differing == {0: {"deaths": [("deaths", 0, False)]}}
    assert type(result.differing[0]["deaths"][0][2]) is bool


def test_two_replays_that_are_not_the_same_bytes_never_compare_equal(replayed, tmp_path):
    """Whatever the comparison looks at: here the head's name of the log,
    which it does not."""
    def change(rows, number):
        rows[0]["log"] = ("a.log", "b.log")[number]

    result = rc.compare("a.log", *_two_replays(replayed, tmp_path, change))
    assert result.differs and not result.differing and not result.event_kinds
    assert len(result.notes) == 1 and "not the same bytes" in result.notes[0]


def test_a_fight_or_an_event_more_or_less_is_said(replayed, tmp_path):
    def change(rows):
        rows[:] = [row for row in rows if row.get("fight") != 1 and row.get("event") != "zone_changed"]

    result = rc.compare("a.log", *_replay_files(replayed, tmp_path, change))
    assert "fights: 2 -> 1" in result.notes
    assert any(note.startswith("listener events: ") for note in result.notes)


# -------------------------------------------------------------- the logs --

def _manifest(tmp_path, *rows) -> Path:
    path = tmp_path / "quick.tsv"
    path.write_text("# name\tbytes\thash\treason\n\n" + "".join("\t".join(row) + "\n" for row in rows),
                    encoding="utf-8")
    return path


def test_a_manifest_names_logs_and_the_part_of_each_to_read(logs, tmp_path):
    name = "250821084125-Golden.log"
    head = rc.head_hash(logs / name)
    parts = rc.read_manifest(_manifest(tmp_path, (name, "all", head, "the two-fight log"),
                                       (name, "2000", head, "its front part")), logs)
    assert [(part.path, part.limit, part.reason, part.read) for part in parts] == [
        (logs / name, None, "the two-fight log", GOLDEN.stat().st_size),
        (logs / name, 2000, "its front part", 2000)]


def test_a_log_that_is_not_the_one_picked_stops_the_run(logs, tmp_path):
    name = "250821084125-Golden.log"
    head = rc.head_hash(logs / name)
    manifest = _manifest(tmp_path, ("250101000000-Missing.log", "all", head, "r"),
                         (name, str(10 ** 9), head, "r"), (name, "all", "0" * 16, "r"))
    with pytest.raises(rc.CannotCompare) as problem:
        rc.read_manifest(manifest, logs)
    said = str(problem.value)
    assert "250101000000-Missing.log: not in" in said
    assert "shorter than the 1000000000 bytes" in said
    assert "not the log the set was picked from" in said
    for cells in ((name, "all"), (name, "all", head)):
        with pytest.raises(rc.CannotCompare, match="line 3: name, bytes, hash and reason"):
            rc.read_manifest(_manifest(tmp_path, cells), logs)
    for size in ("1.5MB", "", "-5"):
        with pytest.raises(rc.CannotCompare, match="line 3: the bytes to read are a number or 'all'"):
            rc.read_manifest(_manifest(tmp_path, (name, size, head, "r")), logs)


def test_a_zipped_split_stands_for_its_log_in_the_manifest(tmp_path):
    with zipfile.ZipFile(tmp_path / "a.log.zip", "w") as archive:
        archive.write(GOLDEN, "a.log")
    (parts,) = [rc.read_manifest(_manifest(tmp_path, ("a.log", "all", rc.head_hash(GOLDEN), "r")), tmp_path)]
    assert [part.path.name for part in parts] == ["a.log.zip"]


def test_the_full_set_is_every_log_of_the_folder(tmp_path):
    # ... but the session the app's splitter is still writing
    for name in ("b.log", "a.log", "c.log.zip", "notes.txt", "d.zip", "261207120000-temp.log"):
        (tmp_path / name).write_bytes(b"")
    (tmp_path / "folder.log").mkdir()
    assert [part.path.name for part in rc.folder_logs(tmp_path)] == ["a.log", "b.log", "c.log.zip"]
    assert all(part.limit is None for part in rc.folder_logs(tmp_path))


# ------------------------------------------------- the sides and the cache --

def _tree(root: Path) -> Path:
    (root / "src" / "__pycache__").mkdir(parents=True)
    (root / "data").mkdir()
    (root / "src" / "engine.py").write_text("RULE = 1\n", encoding="utf-8")
    (root / "data" / "table.json").write_text("{}", encoding="utf-8")
    return root


def test_a_trees_key_is_of_every_file_a_replay_can_read(tmp_path):
    tree = _tree(tmp_path)
    key = rc.tree_key(tree)
    (tree / "src" / "__pycache__" / "engine.cpython-314.pyc").write_bytes(b"compiled")
    # ... and the name Python gives a compiled file while another replay is writing it
    (tree / "src" / "__pycache__" / "engine.cpython-314.pyc.2134").write_bytes(b"half")
    (tree / "src" / "stale.pyc").write_bytes(b"compiled")
    assert rc.tree_key(tree) == key
    (tree / "data" / "table.json").write_text("{ }", encoding="utf-8")
    changed = rc.tree_key(tree)
    assert changed != key
    (tree / "src" / "engine.py").rename(tree / "src" / "engine2.py")
    renamed = rc.tree_key(tree)
    assert renamed not in (key, changed)
    # A file in a folder of the tree counts as one at its top does
    (tree / "src" / "gui").mkdir()
    (tree / "src" / "gui" / "window.py").write_text("", encoding="utf-8")
    assert rc.tree_key(tree) not in (key, changed, renamed)
    (tmp_path / "half" / "src").mkdir(parents=True)
    with pytest.raises(rc.CannotCompare, match="no data/ folder"):
        rc.tree_key(tmp_path / "half")


def test_a_kept_replay_is_for_one_tree_one_log_and_one_part_of_it(tmp_path):
    log = tmp_path / "a.log"
    log.write_bytes(b"1,BEGIN_LOG\n")
    side, part = rc.Side("x", tmp_path, key="k1"), rc.LogPart(log)
    kept = rc.replay_file(side, part, tmp_path)
    assert kept == rc.replay_file(side, part, tmp_path)
    assert kept.is_relative_to(tmp_path / "replays") and kept.name.endswith(".jsonl.gz")
    # Another tree, and a part of the log
    others = [rc.replay_file(rc.Side("x", tmp_path, key="k2"), part, tmp_path),
              rc.replay_file(side, rc.LogPart(log, 5), tmp_path)]
    # Another log of the same size, written at the same time
    found = log.stat()
    twin = tmp_path / "b.log"
    twin.write_bytes(log.read_bytes())
    os.utime(twin, ns=(found.st_atime_ns, found.st_mtime_ns))
    assert twin.stat().st_mtime_ns == found.st_mtime_ns
    others.append(rc.replay_file(side, rc.LogPart(twin), tmp_path))
    # The log written again: the same bytes later, and more bytes at the same time
    os.utime(log, ns=(found.st_atime_ns, found.st_mtime_ns + 2_000_000_000))
    others.append(rc.replay_file(side, rc.LogPart(log), tmp_path))
    log.write_bytes(b"1,BEGIN_LOG\n2,END_LOG\n")
    os.utime(log, ns=(found.st_atime_ns, found.st_mtime_ns))
    assert log.stat().st_mtime_ns == found.st_mtime_ns
    others.append(rc.replay_file(side, rc.LogPart(log), tmp_path))
    assert len({kept, *others}) == 6
    # Within one run a log is what it was when the run first looked at it
    assert rc.replay_file(side, part, tmp_path) == kept and part.read == len(b"1,BEGIN_LOG\n")


def test_a_log_still_being_written_is_read_to_where_it_was_on_both_sides(tmp_path, monkeypatch):
    log = tmp_path / "Encounter.log"
    log.write_bytes(b"x" * 10)
    part = rc.LogPart(log)
    sides = [rc.Side("before", tmp_path / "b", key="b"), rc.Side("after", tmp_path / "a", key="a")]
    ran = []

    def run(command, **_kw):
        ran.append(command[-3:-1])
        log.write_bytes(b"x" * (10 + 15 * len(ran)))  # the game writes on
        rc.write_replay(["{}"], Path(command[-1]))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(rc.subprocess, "run", run)
    rc.run_replays(sides, [part], tmp_path / "cache", jobs=1)
    assert ran == [[str(log), "10"], [str(log), "10"]]


def test_a_tree_edited_while_its_replays_ran_keeps_none_of_them(tmp_path, capsys, monkeypatch):
    before, after = _tree(tmp_path / "before"), _tree(tmp_path / "after")
    (after / "src" / "engine.py").write_text("RULE = 2\n", encoding="utf-8")
    sides = [rc.Side("before", before, key=rc.tree_key(before)), rc.Side("after", after, key=rc.tree_key(after))]
    wrote = []
    for side in sides:
        wrote.append((side.key, tmp_path / f"{side.label}.jsonl.gz"))
        wrote[-1][1].write_bytes(b"")
    rc.unchanged_or_raise(sides, rc.Counts(wrote=wrote))  # nothing changed: nothing is said
    (after / "src" / "engine.py").write_text("RULE = 3  # saved while the replays ran\n", encoding="utf-8")
    # A side with no replay of this run has put nothing in the cache
    rc.unchanged_or_raise(sides, rc.Counts(wrote=wrote[:1]))
    with pytest.raises(rc.CannotCompare, match="after changed while its replays ran"):
        rc.unchanged_or_raise(sides, rc.Counts(wrote=wrote))
    assert [path.is_file() for _key, path in wrote] == [True, False]

    # The command: the run ends with status 2, and nothing is reported
    log = tmp_path / "logs" / "a.log"
    log.parent.mkdir()
    log.write_bytes(b"")

    def run_replays(sides, parts, cache, jobs, **_kw):
        (sides[1].tree / "data" / "table.json").write_text("[]", encoding="utf-8")
        return {}, {}, rc.Counts(replayed=1, wrote=[(sides[1].key, tmp_path / "missing.jsonl.gz")])

    monkeypatch.setattr(rc, "run_replays", run_replays)
    status, out, err = _run(capsys, "--before", before, "--after", after, "--cache", tmp_path / "cache", "--quiet", log)
    assert (status, out) == (2, "") and "changed while its replays ran" in err


def test_the_script_edited_while_its_replays_ran_keeps_none_of_them(tmp_path, monkeypatch):
    tree = _tree(tmp_path / "tree")
    side = rc.Side("after", tree, key=rc.tree_key(tree))
    wrote = [(side.key, tmp_path / "one.jsonl.gz"), ("another side", tmp_path / "two.jsonl.gz")]
    for _key, out in wrote:
        out.write_bytes(b"")
    monkeypatch.setattr(rc.harness_key, "__wrapped__", lambda: "the script as it is on disk now")
    rc.unchanged_or_raise([side], rc.Counts())  # a run that wrote nothing has nothing to take back
    with pytest.raises(rc.CannotCompare, match="replay_compare.py changed while its replays ran"):
        rc.unchanged_or_raise([side], rc.Counts(wrote=wrote))
    assert [out.exists() for _key, out in wrote] == [False, False]


def test_another_script_keeps_its_own_kind_of_replay(tmp_path, monkeypatch):
    log = tmp_path / "a.log"
    log.write_bytes(b"x")
    side, part = rc.Side("covered", tmp_path / "tree", key="k"), rc.LogPart(log)
    ran = []

    def run(command, **_kw):
        ran.append(command[3:5])
        rc.write_replay(["{}"], Path(command[-1]))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(rc.subprocess, "run", run)
    cache, other = tmp_path / "cache", tmp_path / "replay_pick.py"
    own, _errors, _counts = rc.run_replays([side], [part], cache, jobs=1)
    kept, _errors, counts = rc.run_replays([side], [part], cache, jobs=1, script=other, kind="what it ran")
    # Its own --replay made the file, which is not the replay's file
    assert ran == [[str(REPO_ROOT / "scripts" / "replay_compare.py"), "--replay"], [str(other), "--replay"]]
    assert kept["covered", part] != own["covered", part] and counts.replayed == 1
    assert rc.replay_file(side, part, cache) == own["covered", part]
    _files, _errors, counts = rc.run_replays([side], [part], cache, jobs=1, script=other, kind="what it ran")
    assert (counts.replayed, counts.from_cache) == (0, 1)
    assert rc.replay_file(side, part, cache, "another kind") not in (own["covered", part], kept["covered", part])


def test_a_kept_replay_is_also_for_this_script_and_this_python(tmp_path, monkeypatch):
    log = tmp_path / "a.log"
    log.write_bytes(b"")
    side, part = rc.Side("x", tmp_path, key="k"), rc.LogPart(log)
    key, kept = rc.harness_key(), rc.replay_file(side, part, tmp_path)
    changed = tmp_path / "replay_compare.py"
    changed.write_bytes(Path(rc.__file__).read_bytes() + b"# one more line\n")
    try:
        rc.harness_key.cache_clear()
        monkeypatch.setattr(rc, "__file__", str(changed))
        other_script = rc.harness_key()
        assert rc.replay_file(side, part, tmp_path) != kept
        monkeypatch.undo()
        rc.harness_key.cache_clear()
        monkeypatch.setattr(rc.sys, "version", "3.99.0 (another build)")
        other_python = rc.harness_key()
    finally:
        monkeypatch.undo()
        rc.harness_key.cache_clear()
    assert len({key, other_script, other_python}) == 3 and rc.harness_key() == key


def test_a_kept_replay_is_also_for_the_machines_time_zone():
    """A fight's timestamp is written in local time, so a replay made in
    one zone is not handed to a run in another. Two processes, each with
    a zone of its own in TZ, which the C library reads on every platform."""
    keys = []
    for zone in ("UTC0", "EST5"):
        done = subprocess.run([sys.executable, "-c", "import replay_compare; print(replay_compare.harness_key())"],
                              cwd=REPO_ROOT / "scripts", env={**os.environ, "TZ": zone}, capture_output=True,
                              text=True, check=True)
        keys.append(done.stdout.strip())
    assert len(keys[0]) == 64 and keys[0] != keys[1]


def test_what_is_kept_is_not_replayed_and_one_tree_on_both_sides_is_replayed_once(tmp_path, monkeypatch):
    log = tmp_path / "a.log"
    log.write_bytes(b"")
    part = rc.LogPart(log)
    sides = [rc.Side("before", tmp_path, key="same"), rc.Side("after", tmp_path, key="same")]
    ran = []

    def run(command, **_kw):
        ran.append(command)
        rc.write_replay(["{}"], Path(command[-1]))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(rc.subprocess, "run", run)
    files, errors, counts = rc.run_replays(sides, [part], tmp_path / "cache", jobs=4)
    assert (len(ran), counts.replayed, counts.from_cache, errors) == (1, 1, 0, {})
    assert files["before", part] == files["after", part]
    assert ran[0][-4:] == [str(tmp_path), str(log), "0", str(files["before", part])]
    assert counts.wrote == [("same", files["before", part])]
    _old(files["before", part])
    _files, _errors, counts = rc.run_replays(sides, [part], tmp_path / "cache", jobs=4)
    assert (len(ran), counts.replayed, counts.from_cache) == (1, 0, 1)
    # Using a kept replay notes the use, so the clean-up leaves it
    assert rc.prune(tmp_path / "cache") == 0 and files["before", part].is_file()
    _files, _errors, counts = rc.run_replays(sides, [part], tmp_path / "cache", jobs=4, use_cache=False)
    assert (len(ran), counts.replayed) == (2, 1)


def _old(path: Path, days: float = 30) -> Path:
    """*path* as if no run had used it for *days*."""
    then = time.time() - days * 86400
    os.utime(path, (then, then))
    return path


def test_what_no_run_has_used_for_two_weeks_is_removed_from_the_cache(tmp_path):
    replays, trees = tmp_path / "replays" / "ab", tmp_path / "trees"
    replays.mkdir(parents=True)
    old = replays / ("ab" + "0" * 62 + ".jsonl.gz")
    old.write_bytes(b"")
    _old(old)
    recent = replays / ("ab" + "1" * 62 + ".jsonl.gz")
    recent.write_bytes(b"")
    _old(recent, rc.KEPT_DAYS - 1)
    half_written = replays / ("ab" + "2" * 62 + ".jsonl.gz.1234.part")
    half_written.write_bytes(b"")
    _old(half_written)
    not_a_replay = replays / "notes.txt"
    not_a_replay.write_bytes(b"")
    _old(not_a_replay)
    old_tree = _tree(trees / ("0" * 16 + "-" + "1" * 16))
    other_folder = _tree(trees / "mine")
    _old(old_tree)
    _old(other_folder)
    recent_tree = _tree(trees / ("2" * 16 + "-" + "3" * 16))

    assert rc.prune(tmp_path) == 3
    assert not old.exists() and not half_written.exists() and not old_tree.exists()
    assert recent.is_file() and not_a_replay.is_file() and other_folder.is_dir() and recent_tree.is_dir()
    # As time passes, what is left goes too; a cache that is not there is nothing to clean
    assert rc.prune(tmp_path, now=time.time() + rc.KEPT_DAYS * 86400) == 2
    assert not recent.exists() and not recent_tree.exists() and not_a_replay.is_file()
    assert rc.prune(tmp_path / "no-cache-yet") == 0


def test_a_replay_that_fails_is_an_error_for_its_log_and_side(tmp_path, monkeypatch):
    log = tmp_path / "a.log"
    log.write_bytes(b"")
    part = rc.LogPart(log)
    sides = [rc.Side("before", tmp_path / "b", key="b"), rc.Side("after", tmp_path / "a", key="a")]

    def run(command, **_kw):
        if command[-4] == str(tmp_path / "a"):
            return subprocess.CompletedProcess(command, 1, "", "Traceback\n  ...\nKeyError: 'unit'\n")
        rc.write_replay(["{}"], Path(command[-1]))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(rc.subprocess, "run", run)
    _files, errors, _counts = rc.run_replays(sides, [part], tmp_path / "cache", jobs=2)
    assert errors == {("after", part): "exit status 1: KeyError: 'unit'"}
    # One tree on both sides is replayed once, and its failure is each side's
    same = [rc.Side("before", tmp_path / "a", key="a"), rc.Side("after", tmp_path / "a", key="a")]
    _files, errors, counts = rc.run_replays(same, [part], tmp_path / "cache", jobs=2)
    assert set(errors) == {("before", part), ("after", part)} and counts.replayed == 1


def test_the_longest_replays_start_first(tmp_path, monkeypatch):
    parts = []
    for name, size in (("small", 10), ("large", 30), ("middle", 20)):
        (tmp_path / f"{name}.log").write_bytes(b"x" * size)
        parts.append(rc.LogPart(tmp_path / f"{name}.log"))
    ran = []

    def run(command, **_kw):
        ran.append(Path(command[-3]).stem)
        rc.write_replay(["{}"], Path(command[-1]))
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(rc.subprocess, "run", run)
    rc.run_replays([rc.Side("after", tmp_path, key="k")], parts, tmp_path / "cache", jobs=1)
    assert ran == ["large", "middle", "small"]


def test_a_run_that_is_stopped_starts_no_more_replays(tmp_path, monkeypatch):
    parts = []
    for name in "abcdef":
        (tmp_path / f"{name}.log").write_bytes(b"")
        parts.append(rc.LogPart(tmp_path / f"{name}.log"))
    ran, pools, gate = [], [], threading.Event()

    def run(command, **_kw):
        ran.append(command)
        if len(ran) == 1:
            raise KeyboardInterrupt
        gate.wait(10)  # the one replay that may have started before the stop
        return subprocess.CompletedProcess(command, 0, "", "")

    class Pool(rc.ThreadPoolExecutor):
        def shutdown(self, *args, **kw):
            # The run is over or stopped: what was not started is dropped by now
            pools.append(self)
            gate.set()
            super().shutdown(*args, **kw)

    monkeypatch.setattr(rc.subprocess, "run", run)
    monkeypatch.setattr(rc, "ThreadPoolExecutor", Pool)
    try:
        with pytest.raises(KeyboardInterrupt):
            rc.run_replays([rc.Side("after", tmp_path, key="k")], parts, tmp_path / "cache", jobs=1)
    finally:
        gate.set()
    pools[0].shutdown()  # whatever was still to run has run by now
    assert len(ran) <= 2


def test_the_budget_lets_one_start_whatever_it_needs_and_holds_the_next():
    budget = rc.Budget(100)
    order = []
    inside = threading.Event()
    release = threading.Event()

    def big():
        with budget.of(500):
            order.append("big in")
            inside.set()
            release.wait(5)
            order.append("big out")

    def small():
        inside.wait(5)
        with budget.of(60):
            order.append("small in")

    threads = [threading.Thread(target=big), threading.Thread(target=small)]
    for thread in threads:
        thread.start()
    inside.wait(5)
    threads[1].join(0.2)
    assert order == ["big in"]
    release.set()
    for thread in threads:
        thread.join(5)
    assert order == ["big in", "big out", "small in"] and budget.used == 0
    with rc.Budget(None).of(10 ** 12):
        pass  # no limit known: nothing waits


def _git(repo, *args):
    done = subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', *args],
                          cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.mark.skipif(not shutil.which('git'), reason='git not installed')
def test_the_before_side_is_the_branchs_merge_base_as_git_has_it(tmp_path):
    repo = _tree(tmp_path / "repo")
    _git(repo, 'init', '-q')
    # No tidying in the background while the folder is read and removed
    _git(repo, 'config', 'maintenance.auto', 'false')
    _git(repo, 'config', 'gc.auto', '0')
    _git(repo, 'checkout', '-q', '-b', 'main')
    (repo / "docs.md").write_text("not part of a replay\n", encoding="utf-8")
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-q', '-m', 'the base')
    base = _git(repo, 'rev-parse', 'HEAD')
    _git(repo, 'checkout', '-q', '-b', 'change')
    (repo / "src" / "engine.py").write_text("RULE = 2\n", encoding="utf-8")
    _git(repo, 'commit', '-q', '-am', 'the change')
    _git(repo, 'checkout', '-q', 'main')
    (repo / "docs.md").write_text("main has moved\n", encoding="utf-8")
    _git(repo, 'commit', '-q', '-am', 'main moves on')
    _git(repo, 'checkout', '-q', 'change')
    (repo / "src" / "engine.py").write_text("RULE = 3  # not committed\n", encoding="utf-8")

    assert rc.merge_base(repo) == base
    tree = rc.export_tree(base, tmp_path / "cache", repo)
    assert (tree / "src" / "engine.py").read_text(encoding="utf-8") == "RULE = 1\n"
    assert sorted(path.name for path in tree.iterdir()) == ["data", "src"]
    assert not (tree / "src" / "__pycache__").exists()
    # Exported once: the folder is found again, not written again
    (tree / "mark").write_text("", encoding="utf-8")
    _old(tree)
    assert rc.export_tree(base, tmp_path / "cache", repo) == tree and (tree / "mark").is_file()
    # ... and noted as used, so the clean-up leaves it
    assert rc.prune(tmp_path / "cache") == 0 and tree.is_dir()
    assert rc.export_tree("HEAD", tmp_path / "cache", repo) != tree
    with pytest.raises(rc.CannotCompare, match="git"):
        rc.export_tree("no-such-revision", tmp_path / "cache", repo)
    assert rc.default_cache(repo) == repo / "build" / "replay-cache"


@pytest.mark.skipif(not shutil.which('git'), reason='git not installed')
def test_an_exported_tree_that_cannot_be_put_in_place_is_tried_again_then_said(tmp_path, monkeypatch):
    repo = _tree(tmp_path / "repo")
    _git(repo, 'init', '-q')
    _git(repo, 'config', 'maintenance.auto', 'false')
    _git(repo, 'config', 'gc.auto', '0')
    _git(repo, 'add', '-A')
    _git(repo, 'commit', '-q', '-m', 'the base')
    real, held = os.replace, []

    def replace(source, target):
        if "trees" in Path(target).parts and len(held) < refused:
            held.append(target)
            raise PermissionError("a scanner holds a file of the folder")
        real(source, target)

    monkeypatch.setattr(rc.os, "replace", replace)
    monkeypatch.setattr(rc.time, "sleep", lambda seconds: None)
    refused = 1
    tree = rc.export_tree("HEAD", tmp_path / "once", repo)
    assert len(held) == 1 and (tree / "src" / "engine.py").is_file()
    held.clear()
    refused = 99
    with pytest.raises(rc.CannotCompare, match="could not be put in the cache: a scanner holds"):
        rc.export_tree("HEAD", tmp_path / "never", repo)
    # Tried three times, and nothing half made is left for the next run to trip on
    assert len(held) == rc.EXPORT_TRIES and list((tmp_path / "never" / "trees").iterdir()) == []

    # Refused because another run put the same tree there first: that one is used
    def beaten(source, target):
        shutil.copytree(source, target)
        raise PermissionError("the folder is there already")

    monkeypatch.setattr(rc.os, "replace", beaten)
    tree = rc.export_tree("HEAD", tmp_path / "raced", repo)
    assert (tree / "src" / "engine.py").is_file() and (tree / "data").is_dir()
    assert [path.name for path in (tmp_path / "raced" / "trees").iterdir()] == [tree.name]


# ------------------------------------------------------- the whole command --

def _run(capsys, *args):
    status = rc.main([str(arg) for arg in args])
    out = capsys.readouterr()
    return status, out.out, out.err


def _local_time(seconds: int) -> str:
    """The time the engine gives a fight that begins *seconds* into the
    golden log: the log's start (its BEGIN_LOG line, in milliseconds) and
    the fight's own time, in the time zone of the machine the test is on."""
    start_ms = int(GOLDEN.read_bytes().split(b",", 3)[2])
    local = datetime.datetime.fromtimestamp(start_ms / 1000 + seconds)  # noqa: DTZ006 - the machine's zone is meant
    return local.strftime("%Y-%m-%d %H:%M:%S")


def test_a_changed_rule_is_reported_by_fight_and_field_and_nothing_is_written_by_the_logs(
        plain_tree, changed_tree, logs, cache, capsys, monkeypatch):
    log = logs / '250821084125-Golden.log'
    unused = cache / "replays" / "ab" / ("ab" + "0" * 62 + ".jsonl.gz")
    unused.parent.mkdir(parents=True)
    unused.write_bytes(b"")
    _old(unused)
    # The log's two fights differ; values are given for the first of them only
    monkeypatch.setattr(rc, "SHOWN_FIGHTS", 1)
    status, out, _err = _run(capsys, "--before", plain_tree, "--after", changed_tree, "--cache", cache,
                             "--quiet", log)
    assert status == 1
    assert "250821084125-Golden.log: 2 fights, 2 differ" in out
    # A fight is named by its zone, time and boss: no player is in its label
    assert f"  fight 0 (Coral Aerie, {_local_time(10)}, Test Boss): deaths\n    deaths: 0 -> 1\n" in out
    assert f"  fight 1 (Coral Aerie, {_local_time(100)}, Test Boss): deaths\n  (values are shown" in out
    assert "       2  deaths\n" in out
    assert "2 logs" not in out and "  named (0 MB): 1 logs, 2 fights compared; 2 fights differ in 1 logs" in out
    # The run tidied the cache of what no run had used for weeks
    assert not unused.exists()
    assert "fights that differ, by field: deaths 2" in out
    assert "listener events that differ, by kind: fight_completed 2" in out
    assert "2 replays run, 0 from the cache" in out
    # Read only: the folder holds the log and nothing else
    assert [path.name for path in logs.iterdir()] == [log.name]

    # Again: both sides come from the cache, and the values can be left out, or all be given
    status, out, _err = _run(capsys, "--before", plain_tree, "--after", changed_tree, "--cache", cache,
                             "--quiet", "--no-values", log)
    assert status == 1 and "0 replays run, 2 from the cache" in out
    assert "): deaths\n" in out and "0 -> 1" not in out
    status, out, _err = _run(capsys, "--before", plain_tree, "--after", changed_tree, "--cache", cache,
                             "--quiet", "--all-values", log)
    assert status == 1 and out.count("    deaths: 0 -> 1\n") == 2 and "values are shown" not in out


def test_the_picked_set_and_the_full_set_read_the_logs_folder(logs, cache, capsys, monkeypatch, tmp_path):
    """One tree on both sides: nothing differs, whichever set is read."""
    name = '250821084125-Golden.log'
    monkeypatch.setattr(rc, "MANIFEST", _manifest(tmp_path, (name, "all", rc.head_hash(logs / name), "r")))
    monkeypatch.setenv(rc.LOGS_VARIABLE, str(logs))
    for chosen in ("quick", "full"):
        status, out, _err = _run(capsys, "--set", chosen, "--before", REPO_ROOT, "--after", REPO_ROOT,
                                 "--cache", cache, "--quiet")
        assert status == 0 and "differ, by" not in out
        assert f"  --set {chosen} (0 MB): 1 logs, 2 fights compared; 0 fights differ in 0 logs\n" in out


@pytest.mark.parametrize("args, said", [
    ([], "name the logs, or a set of them"),
    (["--set", "quick"], "where are the logs?"),
    (["--set", "full", "--logs", "no-such-folder"], "is not a folder"),
    (["no-such.log"], "no such log: no-such.log"),
])
def test_a_comparison_that_cannot_be_made_says_why(args, said, capsys, monkeypatch):
    monkeypatch.delenv(rc.LOGS_VARIABLE, raising=False)
    status, out, err = _run(capsys, *args)
    assert (status, out) == (2, "") and said in err


def test_a_replay_that_failed_is_reported_and_a_name_the_console_lacks_is_written_escaped(tmp_path):
    """Run as the command is, on a console that has ASCII only, with an
    engine that cannot be imported: the report is still written, and it
    says the replay failed and why."""
    tree = tmp_path / "tree"
    (tree / "src").mkdir(parents=True)
    (tree / "data").mkdir()
    (tree / "src" / "app_config.py").write_text('raise RuntimeError("broken")\n', encoding="utf-8")
    log = tmp_path / "logs" / "Göld.log"
    log.parent.mkdir()
    log.write_bytes(b"")
    done = subprocess.run([sys.executable, str(REPO_ROOT / 'scripts' / 'replay_compare.py'), "--before", str(tree),
                           "--after", str(tree), "--cache", str(tmp_path / "cache"), "--quiet", str(log)],
                          capture_output=True, text=True, encoding="ascii", check=False,
                          env={**os.environ, "PYTHONIOENCODING": "ascii"})
    out = done.stdout
    assert done.returncode == 1 and "Traceback" not in done.stderr
    assert "G\\xf6ld.log: 0 fights, 0 differ\n" in out
    # Said for each side, since the one tree is both
    assert out.count("the replay failed, exit status 1: RuntimeError: broken\n") == 2
    assert "0 fights differ in 0 logs; 1 logs with a replay that failed\n" in out


def test_with_no_cache_nothing_is_kept(logs, capsys, monkeypatch, tmp_path):
    made = []
    real = rc.tempfile.mkdtemp

    def mkdtemp(**kw):
        made.append(Path(real(dir=tmp_path, **kw)))
        return str(made[-1])

    monkeypatch.setattr(rc.tempfile, "mkdtemp", mkdtemp)
    status, out, _err = _run(capsys, "--before", REPO_ROOT, "--after", REPO_ROOT, "--cache", tmp_path / "kept",
                             "--no-cache", "--quiet", logs / '250821084125-Golden.log')
    assert status == 0 and "1 replays run, 0 from the cache" in out
    # The replay went to a folder of the run's own, which is gone
    assert len(made) == 1 and not made[0].exists() and not (tmp_path / "kept").exists()


def test_no_picked_set_and_a_cache_among_the_logs_are_refused(logs, capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(rc, "MANIFEST", tmp_path / "tests" / "replay" / "quick.tsv")
    monkeypatch.setattr(rc, "ROOT", tmp_path)
    status, _out, err = _run(capsys, "--set", "quick", "--logs", logs)
    assert status == 2 and "tests/replay/quick.tsv is not there: no set has been picked" in err
    status, _out, err = _run(capsys, "--before", REPO_ROOT, "--after", REPO_ROOT, "--cache", logs / "cache",
                             logs / '250821084125-Golden.log')
    assert status == 2 and not (logs / "cache").exists()
    assert "is under the folder of 250821084125-Golden.log, and nothing is written in a log's folder" in err
    assert "--cache" in err
