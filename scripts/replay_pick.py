#!/usr/bin/env python3
"""Pick the quick set of the replay check (issue #329).

    python scripts/replay_pick.py --logs D:\\esologs\\splits
    python scripts/replay_pick.py --logs D:\\esologs\\splits --write

`replay_compare.py --set quick` replays the logs of tests/replay/quick.tsv.
This script chooses them, by what each log makes the engine do:

1. Every log of the folder is replayed once under coverage.py, one process
   a log. What it reaches in src/ outside gui/ is kept, for the whole log
   and for its front parts: as things stood at the first fight to end at
   or after 10, 20, 40 and 80 MB. It is read as coverage's reports read
   it: statements, and branches (the ways out of a line that has more
   than one).
2. Greedy: at each step the log or front part that adds the most
   statements and branches not yet reached for each megabyte it adds. The
   steps go on until no part adds anything, and the report says what size
   the pick has at each share of the collection's branches. The set is the
   pick at one share (--reach, 99% unless told otherwise).
3. By hand, what coverage cannot see: every game version in the
   collection, the largest group, the longest session, and a file that
   holds several sessions. The rows of the manifest that were added by
   hand for a bug the set did not show (their reason begins "bug: ") are
   kept.
4. The picked parts are replayed under coverage once more, each to its
   own limit, and what they reach together is set against what the whole
   collection reaches. The branches they miss are listed.

Needs coverage.py (pip install coverage), which neither the app nor its
tests do. Run it with the Python that has the cheap core for branches
(3.14, coverage's sysmon). An older Python's core is slower and can count
a few branches otherwise (an exception that leaves a function); the core
is part of a measurement's key, so the two are never mixed.
The logs are only read; the measurements go in replay_compare's cache and
--write writes the manifest.

Exit status: 0 the set was picked, 2 it could not be.
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import datetime
import hashlib
import inspect
import json
import os
import pathlib
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import replay_compare as harness  # the sibling script

MB = 1 << 20
# Where a front part may end: at the first fight to end at or after each
MARKS = (10 * MB, 20 * MB, 40 * MB, 80 * MB)
# A part is taken to cost at least this much, so that a log of a few
# kilobytes is not picked for one line that any larger pick brings too
FLOOR = MB
STAMP = "%Y-%m-%d %H:%M:%S"
# The shares of the collection's branches the report gives the pick's size at,
# and the one the set is picked to
CURVE = (90, 95, 97, 98, 99, 99.5, 100)
REACH = 99.0
# A row added to the manifest by hand, for a bug the set did not show: its
# reason begins so, and a new pick keeps the row
BUG = "bug: "


# ------------------------------------------------------ one covered replay --

def reached(cov, source: pathlib.Path) -> dict[str, set]:
    """{a file of src/ outside gui/: the arcs coverage has recorded in it
    so far}, raw: pairs of line numbers as the core saw them, which differ
    from core to core. load() reads them as coverage's reports do."""
    data = cov.get_data()
    found = {}
    for name in data.measured_files():
        try:
            inside = pathlib.Path(name).resolve().relative_to(source).as_posix()
        except ValueError:
            continue
        if not inside.startswith("gui/"):
            found[inside] = set(data.arcs(name) or ())
    return found


def cover(tree: pathlib.Path, log: pathlib.Path, limit: int | None, scratch: pathlib.Path) -> list[str]:
    """Replay *log* under coverage; one line of JSON: what the replay
    reached at each mark and at its end, and of each fight what the hand
    rules ask."""
    os.environ.setdefault("COVERAGE_CORE", "sysmon")
    import coverage

    source = (tree / "src").resolve()
    cov = coverage.Coverage(data_file=None, config_file=False, branch=True, source=[str(source)])
    # A whole log is handed its size as the limit (replay_compare reads a
    # log to where it was when the run began), so a limit says nothing of
    # whether marks are wanted: every mark short of it is taken
    marks = [mark for mark in MARKS if limit is None or mark < limit]
    parts, had, history = [], {}, []

    def part(done: int, fights: int) -> dict:
        now = reached(cov, source)
        new = {name: sorted(arcs - had.get(name, set())) for name, arcs in now.items()}
        had.update(now)
        return {"bytes": done, "fights": fights,
                "new": {name: [end for arc in arcs for end in arc] for name, arcs in new.items() if arcs}}

    def at_fight(done: int, fights: list) -> None:
        history[:] = [fights]
        if marks and done >= marks[0]:
            while marks and done >= marks[0]:
                marks.pop(0)
            parts.append(part(done, len(fights)))

    cov.start()
    try:
        lines = harness.replay(tree, log, limit, scratch, at_fight=at_fight)
    finally:
        cov.stop()
    head = json.loads(lines[0])
    parts.append(part(head["bytes"], head["fights"]))
    fights = [[entry.game_version, entry.session_stamp, len(entry.players), entry.timestamp]
              for entry in (history[0] if history else [])]
    core = dict(cov.sys_info()).get("core", "")
    return [json.dumps({"log": log.name, "bytes": head["bytes"], "core": core, "parts": parts, "fights": fights},
                       sort_keys=True, separators=(",", ":"))]


def need_coverage() -> None:
    try:
        import coverage  # noqa: F401 - asked for here, used by each replay's process
    except ImportError:
        raise harness.CannotCompare("coverage.py is not installed in this Python: pip install coverage") from None


def own_key() -> str:
    """What a kept measurement depends on beyond a replay's own key: the
    code that measures, the marks, coverage.py's version and the core
    asked of it (cover() asks for sysmon unless COVERAGE_CORE names
    another). Not the rest of this script, so the rules of the pick can
    change without every log being measured again."""
    try:
        from coverage import __version__ as version
    except ImportError:
        version = "none"
    made = "".join(inspect.getsource(part) for part in (cover, reached))
    core = os.environ.get("COVERAGE_CORE", "sysmon")
    return f"covered {hashlib.sha256(made.encode('utf-8')).hexdigest()[:16]} {MARKS} {version} {core}"


# ------------------------------------------------------------ what was read --

@dataclasses.dataclass
class Part:
    """The front of a log up to *bytes*, the end of its fight *fights*."""
    bytes: int
    fights: int
    mask: int = 0
    whole: bool = False


@dataclasses.dataclass
class Measured:
    log: harness.LogPart
    bytes: int
    fights: list
    parts: list[Part]
    core: str = ""

    @property
    def name(self) -> str:
        return self.log.path.name


class Shapes:
    """coverage's reading of the files of one tree's src/, as its reports
    read them with its default settings: which lines are statements (not
    those it excludes, such as `# pragma: no cover`), which arcs are
    branches, and the statement a raw line number belongs to (one written
    over several lines is one statement). Through it, coverage's cores
    come to nearly the same statements and branches, though their raw arcs
    differ a great deal."""

    def __init__(self, source: pathlib.Path):
        self.source = source
        self._files: dict = {}

    def _of(self, name: str):
        if name not in self._files:
            from coverage.config import DEFAULT_EXCLUDE
            from coverage.misc import join_regex
            from coverage.parser import PythonParser
            parser = PythonParser(filename=str(self.source / name), exclude=join_regex(DEFAULT_EXCLUDE))
            parser.parse_source()
            branchy = {line for line, count in parser.exit_counts().items() if count > 1}
            self._files[name] = (parser, parser.arcs(), branchy)
        return self._files[name]

    def items(self, name: str, arcs) -> set[tuple[str, int, int]]:
        """What the raw *arcs* of the file *name* reach: (name, n, n) for
        each statement n, and (name, a, b) for each branch taken from line
        a to line b (b negative: out of the function that begins on -b)."""
        parser, possible, branchy = self._of(name)
        found = set()
        for start, end in parser.translate_arcs(arcs):
            found.update((name, line, line) for line in (start, end) if line in parser.statements)
            if start in branchy and (start, end) in possible:
                found.add((name, start, end))
        return found


def load(files: list[tuple[harness.LogPart, pathlib.Path]], shapes: Shapes, index: dict | None = None,
         grow: bool = True) -> tuple[list[Measured], dict]:
    """The measurements of *files*, read through *shapes*: each part's
    reach as a bit mask over *index* ({(file, from, to): bit}, a statement
    as (file, n, n)). With grow off, what the index does not hold is left
    out: it is no part of what is being counted."""
    index = {} if index is None else index
    rows = []
    for log, path in files:
        row = harness.read_replay(path)[0]
        for part in row["parts"]:
            part["arcs"] = sorted({item for name, ends in part["new"].items()
                                   for item in shapes.items(name, zip(ends[0::2], ends[1::2]))})
            if grow:
                for arc in part["arcs"]:
                    index.setdefault(arc, len(index))
        rows.append((log, row))
    size = (len(index) + 7) // 8
    measured = []
    for log, row in rows:
        bits = bytearray(size)
        parts = []
        for part in row["parts"]:
            for arc in part["arcs"]:
                bit = index.get(arc)
                if bit is not None:
                    bits[bit >> 3] |= 1 << (bit & 7)
            parts.append(Part(part["bytes"], part["fights"], int.from_bytes(bits, "little")))
        parts[-1].whole = log.limit is None
        measured.append(Measured(log, row["bytes"], row["fights"], parts, row.get("core", "")))
    return measured, index


# ---------------------------------------------------------------- the pick --

@dataclasses.dataclass
class Pick:
    log: int            # which of the measured logs
    part: int           # which of its parts
    reasons: list[str]


@dataclasses.dataclass
class Step:
    """One step of the greedy pick, and where the pick stands after it."""
    log: int            # which of the measured logs
    part: int           # which of its parts
    adds: int           # the statements and branches the steps before it lack
    bytes: int          # of every part picked so far
    reach: int          # the mask of every part picked so far


def greedy(measured: list[Measured]) -> list[Step]:
    """Parts picked one at a time, until none adds anything: at each step
    the one that adds the most not yet reached for each megabyte it adds.
    A larger front of a picked log takes its place and costs the bytes it
    adds."""
    at: dict[int, int] = {}
    steps = []
    covered = total = 0
    while True:
        best = None
        for number, log in enumerate(measured):
            mine = at.get(number, -1)
            had = log.parts[mine].bytes if mine >= 0 else 0
            for which in range(mine + 1, len(log.parts)):
                part = log.parts[which]
                adds = (part.mask & ~covered).bit_count()
                if not adds:
                    continue
                rank = (adds / max(part.bytes - had, FLOOR), -part.bytes, log.name)
                if best is None or rank > best[0]:
                    best = (rank, number, which, adds, part.bytes - had)
        if best is None:
            return steps
        _rank, number, which, adds, more = best
        at[number] = which
        covered |= measured[number].parts[which].mask
        total += more
        steps.append(Step(number, which, adds, total, covered))


def steps_to(steps: list[Step], wanted: int, share: float) -> int:
    """How many of the steps it takes to reach *share* percent of the
    bits of *wanted* that all the steps reach together. At 100, all of
    them: a step can add statements and no branch."""
    if not steps or share >= 100:
        return len(steps)
    all_of_it = (steps[-1].reach & wanted).bit_count()
    for count, step in enumerate(steps, 1):
        if (step.reach & wanted).bit_count() * 100 >= share * all_of_it:
            return count
    return len(steps)


def taken(steps: list[Step]) -> dict[int, Pick]:
    """The picks that *steps* come to: of each log the largest part
    taken, in the order the logs were first picked."""
    picked: dict[int, Pick] = {}
    adds: dict[int, int] = {}
    for step in steps:
        adds[step.log] = adds.get(step.log, 0) + step.adds
        picked.setdefault(step.log, Pick(step.log, step.part, [])).part = step.part
    for number, pick in picked.items():
        pick.reasons.append(f"{adds[number]} statements and branches that the picks before it do not reach")
    return picked


def _span(fights: list) -> float:
    """Seconds from the first fight to the last of the log's longest
    session."""
    sessions: dict = {}
    for _version, session, _players, stamp in fights:
        try:
            at = datetime.datetime.strptime(stamp, STAMP)  # noqa: DTZ007 - both ends are the same local clock
        except (TypeError, ValueError):
            continue
        first, _last = sessions.get(session, (at, at))
        sessions[session] = (first, at)
    return max(((last - first).total_seconds() for first, last in sessions.values()), default=0.0)


def by_hand(measured: list[Measured], picked: dict[int, Pick]) -> list[str]:
    """What coverage cannot see, added to *picked*: a log for each of
    these that no picked part holds already, and the reason on the row
    that holds it. The lines say what was found."""
    said = []

    def need(reason: str, has, whole_only: bool = False) -> None:
        """The smallest part for which *has*(log, its fights) is true is
        in the set after this, with *reason* on its row."""
        holders = []
        for number, log in enumerate(measured):
            for which, part in enumerate(log.parts):
                if whole_only and which != len(log.parts) - 1:
                    continue
                if has(log, log.fights[:part.fights]):
                    holders.append((part.bytes, log.name, number, which))
                    break
        if not holders:
            said.append(f"not in the collection: {reason}")
            return
        mine = [(size, name, number, which) for size, name, number, which in holders
                if number in picked and picked[number].part >= which]
        _size, _name, number, which = min(mine or holders)
        if number in picked:
            picked[number].part = max(picked[number].part, which)
            picked[number].reasons.append(reason)
        else:
            picked[number] = Pick(number, which, [reason])
        said.append(f"{'already in the set' if mine else 'added'}: {reason} ({measured[number].name})")

    versions = sorted({fight[0] for log in measured for fight in log.fights if fight[0]})
    for version in versions:
        need(f"game version {version}", lambda _log, fights, v=version: any(f[0] == v for f in fights))
    group = max((fight[2] for log in measured for fight in log.fights), default=0)
    if group:
        need(f"the largest group, {group} players", lambda _log, fights: any(f[2] == group for f in fights))
    longest = max((_span(log.fights) for log in measured), default=0.0)
    if longest:
        minutes = int(longest // 60)
        need(f"the longest session, {minutes // 60} h {minutes % 60:02d} min from its first fight to its last",
             lambda log, _fights: _span(log.fights) == longest, whole_only=True)
    need("several sessions in one file", lambda _log, fights: len({f[1] for f in fights}) > 1)
    return said


# ------------------------------------------------------------ the manifest --

def rows(measured: list[Measured], picked: dict[int, Pick]) -> list[harness.LogPart]:
    """The picked parts as the manifest's rows, in the order picked."""
    found = []
    for pick in picked.values():
        log = measured[pick.log]
        part = log.parts[pick.part]
        found.append(harness.LogPart(log.log.path, None if part.whole else part.bytes, "; ".join(pick.reasons)))
    return found


def by_hand_reason(reason: str) -> str:
    """What of a row's reason was written by hand: from its first part that
    begins with BUG to its end ('' for none). The pick's own reasons come
    first on a row (with_kept puts a kept one after them), and a bug's own
    words may hold a '; '."""
    said = reason.split("; ")
    first = next((number for number, part in enumerate(said) if part.startswith(BUG)), None)
    return "" if first is None else "; ".join(said[first:])


def kept_by_hand(manifest: pathlib.Path, logs: pathlib.Path) -> list[harness.LogPart]:
    """The rows of *manifest* added by hand for a bug, read as the
    comparison reads them, each with the part of its reason written by hand
    (by_hand_reason). [] when there is no manifest. A kept row whose log is
    missing or changed stops the pick, as it would stop the comparison; the
    other rows are not looked at, since the pick replaces them."""
    if not manifest.is_file():
        return []
    lines = [line for line in manifest.read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.startswith("#") and by_hand_reason(line.split("\t", 3)[-1])]
    if not lines:
        return []
    with tempfile.TemporaryDirectory() as folder:
        hand = pathlib.Path(folder) / manifest.name
        hand.write_text("\n".join(lines) + "\n", encoding="utf-8")
        parts = harness.read_manifest(hand, logs)
    return [dataclasses.replace(part, reason=by_hand_reason(part.reason)) for part in parts]


def with_kept(chosen: list[harness.LogPart], kept: list[harness.LogPart]) -> tuple[list[harness.LogPart], list[str]]:
    """*chosen* with the rows *kept* by hand. A kept row of a log the pick
    took as well goes on that log's row, which then reads the larger of
    the two parts and gives both reasons; any other is added at the end.
    The lines say what was kept."""
    found, said = list(chosen), []
    for row in kept:
        same = next((number for number, part in enumerate(found) if part.path == row.path), None)
        if same is None:
            found.append(row)
        else:
            other = found[same]
            limit = None if None in (other.limit, row.limit) else max(other.limit, row.limit)
            found[same] = harness.LogPart(other.path, limit, f"{other.reason}; {row.reason}")
        said.append(f"kept by hand: {row.reason.removeprefix(BUG)} ({row.path.name})")
    return found, said


def manifest_text(parts: list[harness.LogPart], about: list[str]) -> str:
    lines = [f"# {line}".rstrip() for line in about]
    lines.append("# name\tbytes to read\thash of the first megabyte\twhy it is in the set")
    for part in parts:
        name = part.path.name.removesuffix(".zip")
        lines.append("\t".join([name, "all" if part.limit is None else str(part.limit),
                                harness.head_hash(part.path), part.reason]))
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------- the run --

def measure(tree: harness.Side, parts: list[harness.LogPart], cache: pathlib.Path, jobs: int,
            say) -> list[tuple[harness.LogPart, pathlib.Path]]:
    """Every part replayed under coverage, or taken from the cache."""
    kind = own_key()
    files, errors, counts = harness.run_replays([tree], parts, cache, jobs, say=say,
                                                script=pathlib.Path(__file__).resolve(), kind=kind)
    if counts.wrote and own_key() != kind:
        # As for a tree or the harness edited meanwhile: nothing is kept
        for _key, out in counts.wrote:
            with contextlib.suppress(OSError):
                out.unlink()
        raise harness.CannotCompare(f"{pathlib.Path(__file__).name} changed while its replays ran, so none of "
                                    "them is kept: run it again")
    harness.unchanged_or_raise([tree], counts)
    if errors:
        (_label, part), error = next(iter(errors.items()))
        raise harness.CannotCompare(f"{len(errors)} logs could not be replayed under coverage; "
                                    f"{part.path.name}: {error}")
    return [(part, files[tree.label, part]) for part in parts]


def missed(index: dict, mask: int) -> dict[str, list[str]]:
    """{file: the branches *mask* lacks, as 'from->to'}; a negative end
    is the way out of the function that begins on that line."""
    found: dict[str, list] = {}
    for (name, start, end), bit in index.items():
        if start != end and not mask >> bit & 1:
            found.setdefault(name, []).append((start, end))
    return {name: [f"{start}->{end if end > 0 else f'out({-end})'}" for start, end in sorted(arcs)]
            for name, arcs in sorted(found.items())}


def curve(measured: list[Measured], steps: list[Step], branches: int) -> list[str]:
    """What the greedy pick reaches of the collection's branches, and at
    what size: the table a --reach is chosen from."""
    lines = ["  of the branches    logs (as a front part)        MB"]
    for share in CURVE:
        count = steps_to(steps, branches, share)
        if not count:
            continue
        picked = taken(steps[:count])
        fronts = sum(1 for pick in picked.values() if not measured[pick.log].parts[pick.part].whole)
        lines.append(f"  {share:14g}%  {len(picked):6} {f'({fronts})':>17}  {steps[count - 1].bytes / MB:8.0f}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--logs", type=pathlib.Path, default=None,
                        help=f"the folder of logs to pick from (or the environment variable {harness.LOGS_VARIABLE})")
    parser.add_argument("--reach", type=float, default=REACH,
                        help="pick until the set reaches this share, in percent, of the branches the whole "
                             f"collection reaches (default {REACH:g}; 100: until no log adds anything)")
    parser.add_argument("--write", action="store_true",
                        help=f"write the set to {harness.MANIFEST.relative_to(harness.ROOT).as_posix()}")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="replays at once (default: one a core)")
    parser.add_argument("--cache", type=pathlib.Path, default=None,
                        help="where the measurements are kept (default: replay_compare's cache)")
    parser.add_argument("--quiet", action="store_true", help="no progress lines")
    parser.add_argument("--tree", type=pathlib.Path, default=harness.ROOT, help=argparse.SUPPRESS)
    parser.add_argument("--manifest", type=pathlib.Path, default=harness.MANIFEST, help=argparse.SUPPRESS)
    parser.add_argument("--replay", nargs=4, metavar=("TREE", "LOG", "LIMIT", "OUT"), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.replay:
        return harness.replay_process(*args.replay, run=cover)

    started = time.monotonic()
    say = (lambda text: None) if args.quiet else (lambda text: print(text, file=sys.stderr, flush=True))
    try:
        need_coverage()
        logs = harness.logs_folder(args.logs)
        cache = args.cache or harness.default_cache()
        parts = harness.folder_logs(logs)
        if not parts:
            raise harness.CannotCompare(f"no logs in {logs}")
        harness.refuse_cache_by(parts, cache)
        hand = kept_by_hand(args.manifest, logs)
        tree = harness.Side("the tree measured", args.tree.resolve())
        tree.key = harness.tree_key(tree.tree)
        say(f"{len(parts)} logs, {sum(part.read for part in parts) / MB:.0f} MB, each replayed under coverage")
        shapes = Shapes(tree.tree / "src")
        measured, index = load(measure(tree, parts, cache, args.jobs, say), shapes)
        branches = sum(1 << bit for (_name, start, end), bit in index.items() if start != end)

        steps = greedy(measured)
        picked = taken(steps[:steps_to(steps, branches, args.reach)])
        notes = by_hand(measured, picked)
        chosen, kept = with_kept(rows(measured, picked), hand)
        notes += kept

        # What the set really reaches: each part replayed once more, to its
        # own limit and with the end-of-log step that a cut log gets
        say(f"{len(chosen)} logs or front parts picked; measuring what they reach together")
        again, _ = load(measure(tree, chosen, cache, args.jobs, say), shapes, index, grow=False)
    except harness.CannotCompare as problem:
        print(f"replay_pick: {problem}", file=sys.stderr)
        return 2

    got = 0
    for log in again:
        got |= log.parts[-1].mask
    total, size = max(sum(log.bytes for log in measured), 1), sum(part.read for part in chosen)
    lines_all, branches_all = len(index) - branches.bit_count(), branches.bit_count()
    lines_got, branches_got = (got & ~branches).bit_count(), (got & branches).bit_count()
    reached = (f"{branches_got} of the {branches_all} branches ({100 * branches_got / max(branches_all, 1):.2f}%) "
               f"and {lines_got} of the {lines_all} statements ({100 * lines_got / max(lines_all, 1):.2f}%)")
    collection = (f"The collection: {len(measured)} logs, {total / MB:.0f} MB, "
                  f"{sum(len(log.fights) for log in measured)} fights. A replay of it reaches {lines_all} statements "
                  f"and {branches_all} branches of src/ outside gui/, as coverage.py counts them (its core: "
                  f"{', '.join(sorted({log.core for log in measured}))}).")
    the_set = (f"The set, picked to {args.reach:g}% (--reach) and then by hand: {len(chosen)} logs or front parts, "
               f"{size / MB:.0f} MB, {100 * size / total:.1f}% of the collection's bytes.")
    out = [collection, "", "What a greedy pick reaches, by its size:", *curve(measured, steps, branches), "",
           the_set, *(f"  {note}" for note in notes),
           f"Replayed by themselves they reach {reached} that the collection reaches.", ""]
    for part in chosen:
        whole = "whole" if part.limit is None else f"first {part.limit / MB:.0f} MB"
        out.append(f"  {part.path.name} ({whole}): {part.reason}")
    gone = missed(index, got)
    if gone:
        out.append("")
        out.append(f"The {branches_all - branches_got} branches the set does not reach (from->to by line; "
                   "out(n) leaves the function that begins on line n):")
        out.extend(f"  {name}: {', '.join(arcs)}" for name, arcs in gone.items())
    out.extend(["", f"{time.monotonic() - started:.0f} s"])
    print("\n".join(out))

    if args.write:
        today = datetime.date.today().isoformat()  # noqa: DTZ011 - the maintainer's own day
        about = [
            "The quick set of the replay check: python scripts/replay_compare.py --set quick",
            f"Picked by scripts/replay_pick.py --reach {args.reach:g} on {today} from {len(measured)} logs "
            + f"({total / MB:.0f} MB).",
            f"{len(chosen)} logs or front parts, {size / MB:.0f} MB. Replayed by themselves they reach",
            reached,
            "that a replay of the whole collection reaches in src/ outside gui/.",
            (f"Pick again after a game update. A bug this set did not show: add its log by hand, the reason "
             f"beginning '{BUG.strip()}' and naming the bug; a new pick keeps the row."),
        ]
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(manifest_text(chosen, about), encoding="utf-8", newline="\n")
        print(f"wrote {args.manifest}")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("replay_pick: stopped")
