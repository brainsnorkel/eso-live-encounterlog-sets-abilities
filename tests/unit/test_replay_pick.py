"""scripts/replay_pick.py and scripts/replay_faults.py (issue #329): the
pick of the replay check's quick set, and its check by seeded faults.

The rules of the pick and of the faults are tested on values made here.
The tests that measure a replay need coverage.py, which the project's own
tests do not: where it is not installed (CI) they are skipped. They read
the two-fight golden log, never a real one."""

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
GOLDEN = REPO_ROOT / 'tests' / 'fixtures' / 'golden_fight.log'
MB = 1 << 20


def _load(name):
    path = REPO_ROOT / 'scripts' / f'{name}.py'
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


rc = sys.modules.get('replay_compare') or _load('replay_compare')
pick = _load('replay_pick')
faults = _load('replay_faults')


def _copied(source: Path, target: Path) -> Path:
    """A copy of a tree's src/ and data/ without the 2,400 pictures, which
    no replay opens: to copy them, and to hash them for each key of the
    tree, was most of the time of the test that needs a copy (issue #519)."""
    for part in ("src", "data"):
        shutil.copytree(source / part, target / part,
                        ignore=shutil.ignore_patterns("__pycache__", "*.png", "*.jpg", "*.webp"))
    return target


def _mask(*bits):
    return sum(1 << bit for bit in bits)


def _log(name, *parts, fights=(), size=None):
    """A measured log: parts as (megabytes, fights, the bits reached), the
    last one the whole log."""
    made = [pick.Part(int(megabytes * MB), count, _mask(*bits)) for megabytes, count, bits in parts]
    made[-1].whole = True
    return pick.Measured(rc.LogPart(Path(name)), size or made[-1].bytes, list(fights), made)


def _picked(measured, picked):
    return {measured[number].name: (pick_.part, pick_.reasons) for number, pick_ in picked.items()}


# -------------------------------------------------------------- the greedy --

def _steps(measured, steps):
    return [(measured[step.log].name, step.part, step.adds, step.bytes // MB) for step in steps]


def test_the_part_that_adds_the_most_for_each_megabyte_is_picked_first():
    measured = [_log("big.log", (100, 9, range(10))),          # 10 new in 100 MB
                _log("small.log", (10, 2, range(4))),           # 4 new in 10 MB: the better rate
                _log("same.log", (50, 5, range(4)))]            # nothing the others lack
    steps = pick.greedy(measured)
    assert _steps(measured, steps) == [("small.log", 0, 4, 10), ("big.log", 0, 6, 110)]
    # What is reached so far, step by step
    assert [step.reach for step in steps] == [_mask(*range(4)), _mask(*range(10))]
    picked = pick.taken(steps)
    assert _picked(measured, picked) == {
        "small.log": (0, ["4 statements and branches that the picks before it do not reach"]),
        "big.log": (0, ["6 statements and branches that the picks before it do not reach"])}


def test_a_front_part_stands_for_its_log_until_more_of_the_log_adds_something():
    measured = [_log("night.log", (10, 2, range(8)), (40, 6, range(8)), (400, 30, range(9))),
                _log("other.log", (20, 3, [20, 21, 22]))]
    steps = pick.greedy(measured)
    # First 10 MB of the night; then the other log; then the rest of the
    # night for its one more line, at the 390 MB it adds
    assert _steps(measured, steps) == [("night.log", 0, 8, 10), ("other.log", 0, 3, 30), ("night.log", 2, 1, 420)]
    # The night is in the set once, as its largest part taken, with all it added
    assert _picked(measured, pick.taken(steps)) == {
        "night.log": (2, ["9 statements and branches that the picks before it do not reach"]),
        "other.log": (0, ["3 statements and branches that the picks before it do not reach"])}
    assert _picked(measured, pick.taken(steps[:2]))["night.log"][0] == 0


def test_a_tiny_log_is_not_picked_before_a_larger_one_that_brings_the_same_and_more():
    # 3 lines in 4 KB is a far better rate than 50 in 5 MB, were it not
    # for the megabyte every part is taken to cost at least
    measured = [_log("tiny.log", (4 / 1024, 1, range(3))), _log("fair.log", (5, 3, range(50)))]
    assert _steps(measured, pick.greedy(measured)) == [("fair.log", 0, 50, 5)]


def test_parts_that_add_the_same_are_picked_the_same_way_every_time():
    measured = [_log("b.log", (10, 1, [1])), _log("a.log", (10, 1, [1])), _log("c.log", (5, 1, [1]))]
    assert [step.log for step in pick.greedy(measured)] == [2]   # the smaller of equals
    measured = [_log("b.log", (10, 1, [1])), _log("a.log", (10, 1, [1]))]
    assert [step.log for step in pick.greedy(measured)] == [0]   # then by name
    assert pick.greedy([]) == [] and pick.taken([]) == {}


def test_the_set_is_the_pick_at_a_share_of_the_branches():
    # Bits 0-9 are branches, 10-19 lines; the steps reach branches 0-4,
    # then 5-8 and a line, then 9
    branches = _mask(*range(10))
    steps = [pick.Step(0, 0, 5, 1, _mask(*range(5))), pick.Step(1, 0, 5, 2, _mask(*range(9), 10)),
             pick.Step(2, 0, 1, 3, _mask(*range(10), 10))]
    assert [pick.steps_to(steps, branches, share) for share in (10, 50, 50.1, 90, 90.1, 100)] == [1, 1, 2, 2, 3, 3]
    # The share is of what all the steps reach, not of every bit there is
    assert pick.steps_to(steps, _mask(*range(20)), 100) == 3 and pick.steps_to([], branches, 99) == 0
    # At 100, every step: the last one adds a statement and no branch
    more = [*steps, pick.Step(3, 0, 1, 4, _mask(*range(10), 10, 11))]
    assert pick.steps_to(more, branches, 99.9) == 3 and pick.steps_to(more, branches, 100) == 4


def test_the_report_gives_the_picks_size_at_each_share():
    measured = [_log("a.log", (1, 1, range(90))), _log("b.log", (2, 1, [90, 91]), (5, 2, range(90, 99))),
                _log("c.log", (30, 1, [99]))]
    steps = pick.greedy(measured)
    assert _steps(measured, steps) == [("a.log", 0, 90, 1), ("b.log", 1, 9, 6), ("c.log", 0, 1, 36)]
    lines = pick.curve(measured, steps, _mask(*range(100)))
    assert lines[0].split() == ["of", "the", "branches", "logs", "(as", "a", "front", "part)", "MB"]
    # 90% with a; 95% to 99% with b's front part as well (b whole here: its
    # last part is the one that adds); 100% with c
    assert [line.split() for line in lines[1:]] == [
        ["90%", "1", "(0)", "1"], ["95%", "2", "(0)", "6"], ["97%", "2", "(0)", "6"], ["98%", "2", "(0)", "6"],
        ["99%", "2", "(0)", "6"], ["99.5%", "3", "(0)", "36"], ["100%", "3", "(0)", "36"]]
    measured = [_log("night.log", (10, 2, range(95)), (400, 9, range(100)))]
    lines = pick.curve(measured, pick.greedy(measured), _mask(*range(100)))
    assert lines[1].split() == ["90%", "1", "(1)", "10"] and lines[-1].split() == ["100%", "1", "(0)", "400"]


# ------------------------------------------------------------------ by hand --

def _fight(version="eso.live.11.3", session="260101200000", players=4, stamp="2026-01-01 20:00:00"):
    return [version, session, players, stamp]


def test_every_game_version_has_a_log_in_the_set():
    old, new = _fight("eso.live.11.2"), _fight("eso.live.11.3")
    measured = [_log("a.log", (10, 2, [1]), fights=[new, new]),
                _log("b.log", (30, 1, [1]), (60, 2, [1]), fights=[new, old]),
                _log("c.log", (50, 1, [1]), fights=[old])]
    picked = {0: pick.Pick(0, 0, ["greedy"])}
    said = pick.by_hand(measured, picked)
    # 11.3 is in the picked log already; 11.2 comes with the smallest part that has a fight of it
    assert _picked(measured, picked) == {
        "a.log": (0, ["greedy", "game version eso.live.11.3", "the largest group, 4 players"]),
        "c.log": (0, ["game version eso.live.11.2"])}
    assert "already in the set: game version eso.live.11.3 (a.log)" in said
    assert "added: game version eso.live.11.2 (c.log)" in said


def test_a_picked_front_part_grows_to_hold_what_is_asked_of_its_log():
    # The 12-player fight is the log's third: past the picked first part
    fights = [_fight(players=4), _fight(players=4), _fight(players=12)]
    measured = [_log("trial.log", (10, 2, [1]), (25, 3, [1]), (90, 3, [1]), fights=fights)]
    picked = {0: pick.Pick(0, 0, ["greedy"])}
    said = pick.by_hand(measured, picked)
    assert picked[0].part == 1 and "the largest group, 12 players" in picked[0].reasons
    assert "added: the largest group, 12 players (trial.log)" in said


def test_the_longest_session_is_in_the_set_whole():
    short = [_fight(stamp="2026-01-01 20:00:00"), _fight(stamp="2026-01-01 20:30:00")]
    long = [_fight(stamp="2026-01-02 20:00:00"), _fight(stamp="2026-01-02 21:00:00"),
            _fight(stamp="2026-01-03 00:45:00")]
    measured = [_log("short.log", (10, 2, [1]), fights=short),
                _log("long.log", (10, 2, [1]), (300, 3, [1]), fights=long)]
    picked = {1: pick.Pick(1, 0, ["greedy"])}
    pick.by_hand(measured, picked)
    assert picked[1].part == 1
    assert "the longest session, 4 h 45 min from its first fight to its last" in picked[1].reasons
    # Two sessions in one file are not one long one; a time that cannot be read is passed over
    assert pick._span([_fight(session="a", stamp="2026-01-01 10:00:00"),
                       _fight(session="b", stamp="2026-01-01 22:00:00"),
                       _fight(session="b", stamp=""), _fight(session="b", stamp=None),
                       _fight(session="b", stamp="2026-01-01 22:10:00")]) == 600.0


def test_a_file_of_several_sessions_is_in_the_set_or_said_to_be_in_no_log():
    measured = [_log("one.log", (10, 2, [1]), fights=[_fight(), _fight()])]
    picked = {}
    said = pick.by_hand(measured, picked)
    assert "not in the collection: several sessions in one file" in said
    measured.append(_log("two.log", (10, 1, [1]), (20, 2, [1]),
                         fights=[_fight(session="260101200000"), _fight(session="260102200000")]))
    picked = {}
    pick.by_hand(measured, picked)
    assert _picked(measured, picked)["two.log"] == (1, ["several sessions in one file"])
    assert pick.by_hand([], {}) == ["not in the collection: several sessions in one file"]


# ------------------------------------------------------------- the manifest --

def test_the_manifest_written_is_the_manifest_the_check_reads(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    shutil.copy2(GOLDEN, logs / "a.log")
    shutil.make_archive(str(logs / "b.log"), "zip", root_dir=GOLDEN.parent, base_dir=GOLDEN.name)
    size = GOLDEN.stat().st_size
    measured = [pick.Measured(rc.LogPart(logs / "a.log"), size, [], [pick.Part(2000, 1), pick.Part(size, 2, whole=True)]),
                pick.Measured(rc.LogPart(logs / "b.log.zip"), size, [], [pick.Part(size, 2, whole=True)])]
    picked = {1: pick.Pick(1, 0, ["one reason", "another"]), 0: pick.Pick(0, 0, ["its front"])}
    text = pick.manifest_text(pick.rows(measured, picked), ["What this is.", ""])
    manifest = tmp_path / "quick.tsv"
    manifest.write_text(text, encoding="utf-8")
    assert text.startswith("# What this is.\n#\n# name\t")
    parts = rc.read_manifest(manifest, logs)
    # In the order picked; a zipped log by its log's name; a whole log as 'all'
    assert [(part.path.name, part.limit, part.reason) for part in parts] == [
        ("b.log.zip", None, "one reason; another"), ("a.log", 2000, "its front")]
    assert "\nb.log\tall\t" in text and "\na.log\t2000\t" in text


def _row(logs, name, size, reason):
    return "\t".join([name, size, rc.head_hash(logs / name), reason])


def test_rows_added_by_hand_for_a_bug_are_kept_by_a_new_pick(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    for name in ("a.log", "b.log", "c.log", "d.log", "e.log"):
        shutil.copy2(GOLDEN, logs / name)
    manifest = tmp_path / "quick.tsv"
    assert pick.kept_by_hand(manifest, logs) == []
    manifest.write_text("\n".join([
        "# name\tbytes to read\thash of the first megabyte\twhy it is in the set",
        # A bug's own words may hold the '; ' the pick joins its reasons with
        _row(logs, "a.log", "2000", "12 statements and branches that the picks before it do not reach; "
                                    "bug: the first; seen in one log"),
        _row(logs, "b.log", "all", "bug: the second"),
        _row(logs, "c.log", "1000", "bug: the third"),
        _row(logs, "d.log", "all", "the largest group, 15 players"),
        _row(logs, "e.log", "all", "bug: the fourth"),
        # A picked row whose log is gone: the new pick replaces it, unread
        "gone.log\tall\t0123456789abcdef\tthe longest session",
    ]) + "\n", encoding="utf-8")
    kept = pick.kept_by_hand(manifest, logs)
    assert [(part.path.name, part.limit, part.reason) for part in kept] == [
        ("a.log", 2000, "bug: the first; seen in one log"), ("b.log", None, "bug: the second"), ("c.log", 1000, "bug: the third"),
        ("e.log", None, "bug: the fourth")]

    # The pick took a.log further, c.log and e.log not as far, b.log not at all
    chosen = [rc.LogPart(logs / "a.log", 5000, "picked"), rc.LogPart(logs / "c.log", 500, "also picked"),
              rc.LogPart(logs / "d.log", None, "the largest group, 15 players"),
              rc.LogPart(logs / "e.log", 3000, "picked too")]
    rows, said = pick.with_kept(chosen, kept)
    assert [(part.path.name, part.limit, part.reason) for part in rows] == [
        ("a.log", 5000, "picked; bug: the first; seen in one log"), ("c.log", 1000, "also picked; bug: the third"),
        ("d.log", None, "the largest group, 15 players"), ("e.log", None, "picked too; bug: the fourth"),
        ("b.log", None, "bug: the second")]
    assert said == ["kept by hand: the first; seen in one log (a.log)", "kept by hand: the second (b.log)",
                    "kept by hand: the third (c.log)", "kept by hand: the fourth (e.log)"]
    assert pick.with_kept(chosen, []) == (chosen, [])

    # Written and picked again, the rows are kept again
    manifest.write_text(pick.manifest_text(rows, ["What this is."]), encoding="utf-8")
    assert [(part.path.name, part.limit, part.reason) for part in pick.kept_by_hand(manifest, logs)] == [
        ("a.log", 5000, "bug: the first; seen in one log"), ("c.log", 1000, "bug: the third"), ("e.log", None, "bug: the fourth"),
        ("b.log", None, "bug: the second")]

    # A kept row's log gone or changed stops the pick, as it stops the check
    (logs / "b.log").write_bytes(b"another log")
    with pytest.raises(rc.CannotCompare, match="b.log: not the log the set was picked from"):
        pick.kept_by_hand(manifest, logs)


# ------------------------------------------------------- what a replay ran --

def _kept(tmp_path, name, *parts, fights=(), size=100):
    """A measurement as cover() writes one: parts as (bytes, fights, {file: [(from, to), ...]})."""
    path = tmp_path / f"{name}.jsonl.gz"
    rc.write_replay([json.dumps({
        "log": name, "bytes": size, "core": "sysmon", "fights": list(fights),
        "parts": [{"bytes": at, "fights": count, "new": {file: [end for arc in arcs for end in arc]
                                                         for file, arcs in new.items()}}
                  for at, count, new in parts]})], path)
    return rc.LogPart(Path(name)), path


class _AsMeasured:
    """Shapes that take the measured arcs as they are."""

    def items(self, name, arcs):
        return {(name, start, end) for start, end in arcs}


def test_a_parts_reach_is_all_that_ran_up_to_it(tmp_path):
    files = [_kept(tmp_path, "a.log", (40, 1, {"x.py": [(1, 1), (1, 2)]}), (100, 2, {"x.py": [(2, 2)], "y.py": [(5, -3)]})),
             _kept(tmp_path, "b.log", (100, 1, {"x.py": [(1, 1), (9, 9)]}))]
    measured, index = pick.load(files, _AsMeasured())
    assert index == {("x.py", 1, 1): 0, ("x.py", 1, 2): 1, ("x.py", 2, 2): 2, ("y.py", 5, -3): 3, ("x.py", 9, 9): 4}
    assert [[(part.bytes, part.fights, part.mask, part.whole) for part in log.parts] for log in measured] == [
        [(40, 1, 0b00011, False), (100, 2, 0b01111, True)], [(100, 1, 0b10001, True)]]
    assert (measured[0].name, measured[0].bytes, measured[0].core) == ("a.log", 100, "sysmon")
    # Measured again against the same index: what the collection never
    # reached is no part of the count, and a part read to a limit is not whole
    again, same = pick.load([(rc.LogPart(Path("a.log"), 40), _kept(tmp_path, "c", (40, 1, {"x.py": [(1, 1), (7, 7)]}))[1])],
                            _AsMeasured(), index, grow=False)
    assert same is index and len(index) == 5
    assert [(part.mask, part.whole) for part in again[0].parts] == [(0b00001, False)]


SHAPED = '''def rule(hits,
         kind):
    total = (hits +
             1)
    if total > 2:
        return kind
    if kind:  # pragma: no cover
        return 0
    if hits:
        return 1
    return None
'''


def test_raw_arcs_are_read_as_coverage_reads_them(tmp_path):
    pytest.importorskip("coverage")
    (tmp_path / "m.py").write_text(SHAPED, encoding="utf-8")
    shapes = pick.Shapes(tmp_path)
    # A line inside a statement is that statement. Only an arc out of a
    # line with two ways out is a branch: not one out of a line with one,
    # nor one the parser does not list (5 to 3). What coverage excludes by
    # default is no statement, and a way into it no branch (5 has one way
    # out left)
    raw = [(4, 4), (2, 2), (-1, 3), (3, 5), (5, 7), (5, 3), (7, 7), (7, 9), (9, 11), (11, -1)]
    assert shapes.items("m.py", raw) == {("m.py", 1, 1), ("m.py", 3, 3), ("m.py", 5, 5), ("m.py", 9, 9),
                                         ("m.py", 11, 11), ("m.py", 9, 11)}


def test_the_lines_a_replay_ran_are_the_ends_of_the_raw_arcs(tmp_path):
    # Line by line, as the core saw them: a statement over lines 3 and 4
    # whose second line never ran (an `and` cut short) offers no fault there
    files = [_kept(tmp_path, "a.log", (40, 1, {"x.py": [(3, 3), (3, 7)]}), (100, 2, {"x.py": [(7, -2)], "y.py": [(-1, 1)]})),
             _kept(tmp_path, "b.log", (100, 1, {"x.py": [(9, 9)]}))]
    assert faults.lines_run(files) == {"x.py": {3, 7, 9}, "y.py": {1}}


def test_the_branches_not_reached_are_listed_by_file():
    index = {("b.py", 4, 9): 0, ("a.py", 12, -10): 1, ("a.py", 3, 5): 2, ("a.py", 3, 3): 3, ("a.py", 3, 4): 4}
    # Bit 4 is reached. A line (3, 3) is not a branch
    assert pick.missed(index, 0b10000) == {"a.py": ["3->5", "12->out(10)"], "b.py": ["4->9"]}
    assert pick.missed(index, 0b10111) == {}


# ------------------------------------------------------- the seeded faults --

SOURCE = '''LIMIT = 5
RATE = -0.5
NAME = "x"
ON = True

def rule(hits, kind):
    if hits >= LIMIT:
        return 1
    elif kind == "dot" and hits != 3:
        return 2
    if (hits) < (LIMIT):
        return 3
    if (found := hits) > 1:
        return found
    if hits in (1, 2) or 1 < hits < 4:
        return 4
    while hits > 0 and kind != "x":
        if hits == 2:
            break
        hits -= 1
    return 0
'''


def _said(found):
    return [(fault.line, fault.old, fault.new, fault.kind) for fault in found]


def test_the_faults_that_can_be_put_in_a_source():
    found = faults.sites("m.py", SOURCE, set(range(1, 30)))
    turned, number, branch = faults.KINDS
    assert _said(found) == [
        (1, "5", "6", number), (2, "0.5", "1.0", number),
        (7, "hits >= LIMIT", "False", branch), (7, " >= ", " > ", turned),
        (9, 'kind == "dot" and hits != 3', "False", branch), (9, " == ", " != ", turned),
        (9, " != ", " == ", turned), (9, "3", "4", number),
        # Brackets round a side stay where they are
        (11, "(hits) < (LIMIT)", "False", branch), (11, ") < (", ") <= (", turned),
        # A test that binds a name is not made False (the name would be
        # missing afterwards); its comparison and its number are fair
        (13, ") > ", ") >= ", turned), (13, "1", "2", number),
        # `in` and a chain of two are not turned; their numbers are changed
        (15, "hits in (1, 2) or 1 < hits < 4", "False", branch),
        (15, "1", "2", number), (15, "2", "3", number), (15, "1", "2", number), (15, "4", "5", number)]
    # ... and nothing in a loop (lines 17 to 20), its test or its body: a
    # fault there could make a replay run for ever
    assert all(fault.file == "m.py" for fault in found)
    # Only on the lines a replay runs
    assert {fault.line for fault in faults.sites("m.py", SOURCE, {1, 9})} == {1, 9}
    assert faults.sites("m.py", SOURCE, set()) == []


def test_a_fault_changes_its_own_bytes_and_no_others():
    found = {(fault.line, fault.old): fault for fault in faults.sites("m.py", SOURCE, set(range(1, 30)))}
    assert faults.seeded(SOURCE, found[7, " >= "]) == SOURCE.replace("hits >= LIMIT", "hits > LIMIT")
    assert faults.seeded(SOURCE, found[9, "3"]) == SOURCE.replace("hits != 3", "hits != 4")
    assert faults.seeded(SOURCE, found[2, "0.5"]) == SOURCE.replace("RATE = -0.5", "RATE = -1.0")
    assert faults.seeded(SOURCE, found[11, "(hits) < (LIMIT)"]) == SOURCE.replace("if (hits) < (LIMIT):", "if False:")
    # Windows line ends stay, and a column is counted in bytes as ast counts it
    windows = 'A = "é\x0c" if 1 < 2 else 3\r\nB = 2 if A == "ü" else 0\r\n'
    found = faults.sites("m.py", windows.replace("\r\n", "\n"), {1, 2})
    assert [(fault.line, fault.old) for fault in found] == [(1, "1"), (1, " < "), (1, "2"), (2, " == ")]
    assert faults.seeded(windows, found[1]) == windows.replace("1 < 2", "1 <= 2")
    assert faults.seeded(windows, found[3]) == windows.replace('A == "ü"', 'A != "ü"')
    for fault in faults.sites("m.py", SOURCE, set(range(1, 30))):
        compile(faults.seeded(SOURCE, fault), "m.py", "exec")


def test_the_same_seed_chooses_the_same_faults_of_each_kind_alike():
    found = [faults.Fault("m.py", line, 0, 1, "a", "b", kind) for kind in faults.KINDS for line in range(1, 21)]
    chosen = faults.choose(found, 7, seed=1)
    assert chosen == faults.choose(list(reversed(found)), 7, seed=1) != faults.choose(found, 7, seed=2)
    assert [sum(1 for fault in chosen if fault.kind == kind) for kind in faults.KINDS] == [3, 2, 2]
    assert chosen == sorted(chosen, key=lambda fault: (fault.file, fault.line, fault.start))
    # Fewer of a kind than its share: all of that kind
    few = [fault for fault in found if fault.kind != faults.KINDS[2]] + [found[-1]]
    assert sum(1 for fault in faults.choose(few, 9, seed=1) if fault.kind == faults.KINDS[2]) == 1


def test_the_table_says_what_caught_each_fault():
    fault = faults.Fault("fight.py", 12, 0, 4, " >= ", " > ", faults.KINDS[0])
    outcomes = [faults.Outcome(fault, quick=faults.Seen("3 fights in 2 logs; the smallest: a.log")),
                faults.Outcome(fault, full=faults.Seen("1 fights in 1 logs; the smallest: 260101200000-Zone.log")),
                faults.Outcome(fault),
                faults.Outcome(fault, quick=faults.Seen("2 logs (2 replays failed); the smallest: a.log", True)),
                faults.Outcome(fault, full=faults.Seen("1 logs (1 replays failed); the smallest: b.log", True)),
                faults.Outcome(fault, full_asked=False)]
    # A crash that only the whole collection shows is a fault the quick
    # set missed; under --quick-only a miss is not one of nothing's
    assert [outcome.caught_by for outcome in outcomes] == ["quick", "full", "nothing", "crash", "full", "not asked"]
    assert faults.table(outcomes).splitlines()[2:] == [
        "| 1 | `fight.py:12` | a comparison turned: `>=` to `>` | 3 fights in 2 logs | not run |",
        ("| 2 | `fight.py:12` | a comparison turned: `>=` to `>` | nothing | 1 fights in 1 logs; the smallest: "
         "260101200000-Zone.log |"),
        "| 3 | `fight.py:12` | a comparison turned: `>=` to `>` | nothing | nothing |",
        "| 4 | `fight.py:12` | a comparison turned: `>=` to `>` | 2 logs (2 replays failed) | not run |",
        ("| 5 | `fight.py:12` | a comparison turned: `>=` to `>` | nothing | 1 logs (1 replays failed); the smallest: "
         "b.log |"),
        "| 6 | `fight.py:12` | a comparison turned: `>=` to `>` | nothing | not run |",
        "",
        ("Of 6 faults: 1 caught by the quick set, 2 by the whole collection only, 1 by nothing, 1 missed by the "
         "quick set, the whole collection not asked, and 1 made the quick set's replays fail (which any set that "
         "runs the line shows, so it says little of the set).")]


# ------------------------------------------------ replays of the golden log --

def test_a_covered_replay_says_what_ran_by_each_mark(tmp_path):
    pytest.importorskip("coverage")
    out = tmp_path / "covered.jsonl.gz"
    # In a process of its own, as the pick runs it, with a mark the
    # two-fight log passes
    driver = ("import sys; sys.path.insert(0, sys.argv[1]); import replay_pick as pick; pick.MARKS = (2000, 10 ** 9); "
              "sys.exit(pick.harness.replay_process(sys.argv[2], sys.argv[3], 'all', sys.argv[4], run=pick.cover))")
    run = subprocess.run([sys.executable, "-X", "utf8", "-c", driver, str(REPO_ROOT / "scripts"), str(REPO_ROOT),
                          str(GOLDEN), str(out)], capture_output=True, text=True, timeout=300, check=False)
    assert run.returncode == 0, run.stderr[-2000:]
    row = rc.read_replay(out)[0]
    assert (row["log"], row["bytes"]) == (GOLDEN.name, GOLDEN.stat().st_size) and row["core"]
    assert [fight[:3] for fight in row["fights"]] == [["eso.live.11.1", "250821084125", 2]] * 2
    first, last = row["parts"]
    assert (first["fights"], last["fights"], last["bytes"]) == (1, 2, row["bytes"])
    assert 2000 <= first["bytes"] < last["bytes"]
    assert "esolog_tail.py" in first["new"] and not any(name.startswith("gui/") for part in row["parts"]
                                                         for name in part["new"])
    # Each part holds only what the ones before it lack
    shapes = pick.Shapes(REPO_ROOT / "src")
    measured, index = pick.load([(rc.LogPart(GOLDEN), out)], shapes)
    whole = measured[0].parts
    assert whole[0].mask & ~whole[1].mask == 0 and whole[1].mask != whole[0].mask and whole[1].whole
    # Read as coverage's reports read it: statements and branches, nothing else
    for name, start, end in index:
        parser, possible, branchy = shapes._of(name)
        assert start in parser.statements if start == end else start in branchy and (start, end) in possible


def test_a_folder_of_empty_logs_is_picked_from(tmp_path, capsys):
    pytest.importorskip("coverage")
    logs = tmp_path / "logs"
    logs.mkdir()
    for name in ("a.log", "b.log"):
        (logs / name).write_bytes(b"")
    # Each reaches the engine's import, so one is picked, of 0 bytes in all
    status = pick.main(["--logs", str(logs), "--cache", str(tmp_path / "cache"), "--quiet",
                        "--manifest", str(tmp_path / "quick.tsv"), "--write"])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "1 logs or front parts, 0 MB, 0.0% of the collection's bytes" in out
    assert len(rc.read_manifest(tmp_path / "quick.tsv", logs)) == 1


def test_a_pick_written_keeps_the_rows_added_by_hand(tmp_path, capsys):
    pytest.importorskip("coverage")
    logs = tmp_path / "logs"
    logs.mkdir()
    for name in ("a.log", "b.log", "c.log"):
        (logs / name).write_bytes(b"")
    manifest = tmp_path / "quick.tsv"
    manifest.write_text(_row(logs, "c.log", "all", "bug: a bug the set did not show") + "\n", encoding="utf-8")
    status = pick.main(["--logs", str(logs), "--cache", str(tmp_path / "cache"), "--quiet",
                        "--manifest", str(manifest), "--write"])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "kept by hand: a bug the set did not show (c.log)" in out
    parts = rc.read_manifest(manifest, logs)
    assert [part.reason for part in parts if part.path.name == "c.log"][-1].endswith(
        "bug: a bug the set did not show")
    assert "beginning 'bug:' and naming the bug; a new pick keeps the row." in manifest.read_text(encoding="utf-8")


def test_a_tree_edited_before_its_copy_is_made_stops_the_faults(tmp_path, monkeypatch, capsys):
    pytest.importorskip("coverage")
    tree = tmp_path / "tree"
    shutil.copytree(REPO_ROOT / "src", tree / "src", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(REPO_ROOT / "data", tree / "data")
    logs = tmp_path / "logs"
    logs.mkdir()
    shutil.copy2(GOLDEN, logs / "a.log")
    manifest = tmp_path / "quick.tsv"
    manifest.write_text(pick.manifest_text([rc.LogPart(logs / "a.log")], []), encoding="utf-8")
    args = ["--logs", str(logs), "--tree", str(tree), "--manifest", str(manifest), "--cache", str(tmp_path / "cache"),
            "--quiet"]
    engine = tree / "src" / "esolog_tail.py"
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")   # main sets it for its replays; put back afterwards

    def measured(*_args):
        return []
    monkeypatch.setattr(faults.pick, "measure", measured)
    assert faults.main(args) == 0 and "Of 0 faults" in capsys.readouterr().out

    # Edited once measured (its replays could all come from the cache,
    # which no later check of the checkout would see): no fault is tried
    def measured_then_edited(*_args):
        engine.write_text(engine.read_text(encoding="utf-8") + "\n# edited\n", encoding="utf-8")
        return []
    monkeypatch.setattr(faults.pick, "measure", measured_then_edited)
    assert faults.main(args) == 2 and "changed while it was measured" in capsys.readouterr().err


def test_a_fault_is_tried_and_its_replays_are_not_kept(tmp_path):
    whole = _copied(REPO_ROOT, tmp_path / "whole")
    tree = _copied(whole, tmp_path / "fault")
    engine = tree / "src" / "esolog_tail.py"
    rule = "entry.deaths = self.fight_deaths  # this fight's player deaths"
    engine.write_text(engine.read_text(encoding="utf-8").replace(rule, "entry.deaths = 7"), encoding="utf-8")
    logs = tmp_path / "logs"
    logs.mkdir()
    shutil.copy2(GOLDEN, logs / "a.log")
    shutil.copy2(GOLDEN, logs / "bb.log")
    with (logs / "bb.log").open("ab") as more:
        more.write(b"\n")
    parts = [rc.LogPart(logs / "bb.log"), rc.LogPart(logs / "a.log")]
    base = rc.Side("the tree", whole, rc.tree_key(whole))
    cache = tmp_path / "cache"
    said = faults.tried([base, rc.Side("fault 1", tree, rc.tree_key(tree))], parts, cache, jobs=4)
    assert said == faults.Seen("4 fights in 2 logs; the smallest: a.log", crashed=False)
    # The tree's own replays are kept for the next fault; the fault's are not
    assert sorted(path.name for path in cache.rglob("*.jsonl.gz")) == sorted(
        rc.replay_file(base, part, cache).name for part in parts)
    assert not faults.tried([base, base], parts, cache, jobs=4)

    # A fault that breaks the engine is a crash, not a catch
    engine.write_text("raise RuntimeError('broken')\n", encoding="utf-8")
    said = faults.tried([base, rc.Side("fault 2", tree, rc.tree_key(tree))], parts, cache, jobs=4)
    assert said.crashed and said.said.startswith("2 logs (2 replays failed)")
    # A replay of the tree itself that fails stops the run, and so does the
    # tree edited while its replays ran
    with pytest.raises(rc.CannotCompare, match="2 replays of the tree itself failed"):
        faults.tried([rc.Side("broken tree", tree, rc.tree_key(tree)), base], parts, tmp_path / "other", jobs=4)
    edited = rc.Side("the tree", whole, "a key the tree no longer has")
    with pytest.raises(rc.CannotCompare, match="changed while its replays ran"):
        faults.tried([edited, base], parts[:1], tmp_path / "third", jobs=4)
