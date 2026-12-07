#!/usr/bin/env python3
"""Check the quick set of the replay check with seeded faults (issue #329).

    python scripts/replay_faults.py --logs D:\\esologs\\splits

Coverage says that a line ran, not that a wrong result from it would be
noticed. So this script puts small faults into the engine, one at a time,
and asks the replay check whether any result changes: first over the quick
set (tests/replay/quick.tsv), and when that shows nothing, over every log
of the folder.

A fault is one edit on one line of src/ outside gui/ that a replay of the
collection runs:

  - a comparison turned (< to <=, == to !=, and so on),
  - a number changed (a whole number by one, another doubled),
  - a branch never taken (an `if` whose test is made False).

The same --seed picks the same faults from the same tree. The table at
the end says of each fault whether the quick set caught it, only the whole
collection did (it names the smallest log that did: one to add to the
set), or nothing did (a rule no log exercises in a way that shows, or an
edit that changes no result: one to read).

The engine is edited in a copy, in a temporary folder; the checkout and
the logs are only read. Needs coverage.py, as replay_pick.py does, whose
measurements say which lines a replay runs.

Exit status: 0 the table was made, 2 it could not be.
"""
from __future__ import annotations

import argparse
import ast
import compileall
import contextlib
import dataclasses
import os
import pathlib
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import replay_compare as harness  # the sibling scripts
import replay_pick as pick

TURNED = {ast.Lt: ("<", "<="), ast.LtE: ("<=", "<"), ast.Gt: (">", ">="), ast.GtE: (">=", ">"),
          ast.Eq: ("==", "!="), ast.NotEq: ("!=", "==")}
KINDS = ("a comparison turned", "a number changed", "a branch never taken")


@dataclasses.dataclass(frozen=True)
class Fault:
    """One edit: on *line* of *file* (under src/), the bytes from *start*
    to *end* become *new*."""
    file: str
    line: int
    start: int
    end: int
    old: str
    new: str
    kind: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line} `{self.old}` to `{self.new}`"


def _number(value) -> str | None:
    """The changed form of a number of the source; None for what is not
    one (True is an int to Python)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, int):
        return repr(value + 1)
    return repr(value * 2 if value else 1.0)


def sites(file: str, source: str, ran: set[int]) -> list[Fault]:
    """Every fault this script can put in *source*, on the lines in *ran*."""
    # Lines as ast counts them: split at the line feed only
    raw = [line.encode("utf-8") for line in source.split("\n")]
    found = []

    def cut(line: int, start: int, end: int) -> str:
        return raw[line - 1][start:end].decode("utf-8")

    def on_one_line(node) -> bool:
        return node.lineno == node.end_lineno and node.lineno in ran

    def numbers(node, kind: str) -> None:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Constant) and on_one_line(inner):
                new = _number(inner.value)
                if new is not None:
                    found.append(Fault(file, inner.lineno, inner.col_offset, inner.end_col_offset,
                                       cut(inner.lineno, inner.col_offset, inner.end_col_offset), new, kind))

    tree = ast.parse(source)
    for node in tree.body:
        # A rule's threshold kept as a constant of the module
        if isinstance(node, ast.Assign) and isinstance(node.value, (ast.Constant, ast.UnaryOp)):
            numbers(node.value, KINDS[1])
    # A loop is left alone, its test and its body: a fault there can make
    # a replay run for ever (an `if ...: break` never taken, a step that no
    # longer moves on), and a replay has no time limit
    looping = {id(inner) for node in ast.walk(tree) if isinstance(node, ast.While) for inner in ast.walk(node)}
    for node in ast.walk(tree):
        if id(node) in looping:
            continue
        if isinstance(node, ast.Compare):
            numbers(node, KINDS[1])
            right = node.comparators[0]
            turned = TURNED.get(type(node.ops[0]))
            if (turned and len(node.ops) == 1 and node.left.end_lineno == right.lineno == node.lineno
                    and node.lineno in ran):
                start, end = node.left.end_col_offset, right.col_offset
                # The sign, with its spaces and any bracket that closes the
                # left side or opens the right
                between = cut(node.lineno, start, end)
                around = "".join(between.replace(turned[0], "", 1).split())
                if turned[0] in between and not around.strip("()"):
                    found.append(Fault(file, node.lineno, start, end, between,
                                       between.replace(turned[0], turned[1]), KINDS[0]))
        elif isinstance(node, ast.If) and on_one_line(node.test):
            # A name the test binds (:=) would be missing afterwards: that
            # is a crash, which says nothing of the rule
            if not any(isinstance(inner, ast.NamedExpr) for inner in ast.walk(node.test)):
                test = node.test
                found.append(Fault(file, test.lineno, test.col_offset, test.end_col_offset,
                                   cut(test.lineno, test.col_offset, test.end_col_offset), "False", KINDS[2]))
    return sorted(set(found), key=lambda fault: (fault.line, fault.start, fault.kind))


def seeded(source: str, fault: Fault) -> str:
    """*source* with the fault in it; every other byte as it was."""
    lines = source.split("\n")
    raw = lines[fault.line - 1].encode("utf-8")
    lines[fault.line - 1] = (raw[:fault.start] + fault.new.encode("utf-8") + raw[fault.end:]).decode("utf-8")
    return "\n".join(lines)


def choose(found: list[Fault], count: int, seed: int) -> list[Fault]:
    """*count* of the faults, as near as can be the same number of each
    kind, the same ones for the same seed."""
    chooser = random.Random(seed)
    order = sorted(found, key=lambda fault: (fault.file, fault.line, fault.start, fault.new))
    by_kind = {kind: [fault for fault in order if fault.kind == kind] for kind in KINDS}
    chosen = []
    for number, kind in enumerate(KINDS):
        share = count // len(KINDS) + (1 if number < count % len(KINDS) else 0)
        chosen.extend(chooser.sample(by_kind[kind], min(share, len(by_kind[kind]))))
    return sorted(chosen, key=lambda fault: (fault.file, fault.line, fault.start))


def lines_run(files: list[tuple[harness.LogPart, pathlib.Path]]) -> dict[str, set[int]]:
    """{file: the lines some replay ran}: the ends of the raw arcs that
    replay_pick measured, line by line. Not as coverage's reports read
    them, which credit a statement written over several lines with all of
    them, though an `and` may have left the later ones unrun."""
    ran: dict[str, set] = {}
    for _part, path in files:
        for part in harness.read_replay(path)[0]["parts"]:
            for name, ends in part["new"].items():
                ran.setdefault(name, set()).update(end for end in ends if end > 0)
    return ran


@dataclasses.dataclass
class Seen:
    """What one comparison of the tree and a fault showed."""
    said: str = ""          # '' when nothing differs
    crashed: bool = False   # it differs only where a replay of the fault failed

    def __bool__(self) -> bool:
        return bool(self.said)


@dataclasses.dataclass
class Outcome:
    fault: Fault
    quick: Seen = dataclasses.field(default_factory=Seen)
    full: Seen = dataclasses.field(default_factory=Seen)
    full_asked: bool = True     # off under --quick-only

    @property
    def caught_by(self) -> str:
        """quick, full, nothing, or not asked (the quick set missed it and
        the whole collection was not asked); or crash: the quick set saw
        nothing but replays of the fault that failed, which any set that
        runs the line shows, so it says little of the set. A fault that
        only the whole collection shows is full, crash or not: the quick
        set missed it."""
        if self.quick:
            return "crash" if self.quick.crashed else "quick"
        if self.full:
            return "full"
        return "nothing" if self.full_asked else "not asked"


def tried(sides: list[harness.Side], parts: list[harness.LogPart], cache: pathlib.Path, jobs: int) -> Seen:
    """What the comparison of *sides* (the tree, then the fault) over
    *parts* shows. The fault's replays are not kept: a fault is never
    compared twice. A replay of the tree that fails, or a tree edited
    while its replays ran, stops the run: a fault would be judged against
    the wrong results."""
    files, errors, counts = harness.run_replays(sides, parts, cache, jobs)
    try:
        harness.unchanged_or_raise(sides[:1], counts)
        broken = [(part, error) for (label, part), error in errors.items() if label == sides[0].label]
        if broken:
            part, error = broken[0]
            raise harness.CannotCompare(f"{len(broken)} replays of the tree itself failed; {part.path.name}: {error}")
        results = harness.results_of(sides, parts, files, errors)
    finally:
        for key, out in counts.wrote:
            if key == sides[1].key:
                with contextlib.suppress(OSError):
                    out.unlink()
    differing = [result for result in results if result.differs]
    if not differing:
        return Seen()
    failed = sum(1 for result in differing if result.failed)
    fights = sum(len(result.differing) for result in differing)
    smallest = min(differing, key=lambda result: next(part.read for part in parts
                                                      if part.path.name == result.name))
    said = f"{fights} fights in {len(differing)} logs" if fights else f"{len(differing)} logs"
    if failed:
        said += f" ({failed} replays failed)"
    return Seen(f"{said}; the smallest: {smallest.name}", crashed=failed == len(differing))


def table(outcomes: list[Outcome]) -> str:
    lines = ["| # | Where | Fault | The quick set | The whole collection |", "|---|---|---|---|---|"]
    for number, outcome in enumerate(outcomes, 1):
        fault = outcome.fault
        quick = outcome.quick.said.split(";")[0] or "nothing"
        asked = outcome.full_asked and not outcome.quick
        full = (outcome.full.said or "nothing") if asked else "not run"
        lines.append(f"| {number} | `{fault.file}:{fault.line}` | {fault.kind}: `{fault.old.strip()}` to "
                     f"`{fault.new.strip()}` | {quick} | {full} |")
    counts = {name: sum(1 for outcome in outcomes if outcome.caught_by == name)
              for name in ("quick", "full", "nothing", "not asked", "crash")}
    said = [f"{counts['quick']} caught by the quick set", f"{counts['full']} by the whole collection only",
            f"{counts['nothing']} by nothing"]
    if counts["not asked"]:
        said.append(f"{counts['not asked']} missed by the quick set, the whole collection not asked")
    lines.append("")
    lines.append(f"Of {len(outcomes)} faults: {', '.join(said)}, and {counts['crash']} made the quick set's "
                 "replays fail (which any set that runs the line shows, so it says little of the set).")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--logs", type=pathlib.Path, default=None,
                        help=f"the folder of logs (or the environment variable {harness.LOGS_VARIABLE})")
    parser.add_argument("--count", type=int, default=30, help="how many faults (default 30)")
    parser.add_argument("--seed", type=int, default=329, help="which faults (default 329)")
    parser.add_argument("--quick-only", action="store_true", help="do not ask the whole collection")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--cache", type=pathlib.Path, default=None)
    parser.add_argument("--tree", type=pathlib.Path, default=harness.ROOT, help=argparse.SUPPRESS)
    parser.add_argument("--manifest", type=pathlib.Path, default=harness.MANIFEST, help=argparse.SUPPRESS)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    say = (lambda text: None) if args.quiet else (lambda text: print(text, file=sys.stderr, flush=True))
    work = None
    try:
        pick.need_coverage()
        logs = harness.logs_folder(args.logs)
        if not args.manifest.is_file():
            raise harness.CannotCompare(f"{args.manifest} is not there: no set has been picked")
        quick = harness.read_manifest(args.manifest, logs)
        full = harness.folder_logs(logs)
        cache = args.cache or harness.default_cache()
        harness.refuse_cache_by(full, cache)
        base = harness.Side("the tree", args.tree.resolve())
        base.key = harness.tree_key(base.tree)
        ran = lines_run(pick.measure(base, full, cache, args.jobs, say))

        # The copy that is edited, and the faults read from it: it must be
        # the tree that was measured, whose replays the faults are set
        # against (they can come from the cache, which no later check of
        # the checkout would see)
        work = pathlib.Path(tempfile.mkdtemp(prefix="replay-faults-"))
        for folder in ("src", "data"):
            shutil.copytree(base.tree / folder, work / folder, ignore=shutil.ignore_patterns("__pycache__"))
        if harness.tree_key(work) != base.key:
            raise harness.CannotCompare(f"{base.tree} changed while it was measured: run it again")
        found = []
        for name in sorted(ran):
            source = (work / "src" / name).read_text(encoding="utf-8")
            found.extend(sites(name, source, ran[name]))
        chosen = choose(found, args.count, args.seed)
        say(f"{len(found)} faults could be put on the lines a replay runs; {len(chosen)} chosen (seed {args.seed})")

        # Compiled once as it is. The replays write no bytecode: a file
        # edited twice in one second to the same length would be run from
        # the bytecode of the first edit. An edited file (and the file put
        # back, which has a new time) no longer matches its bytecode, and is
        # compiled afresh in each replay
        compileall.compile_dir(work / "src", quiet=1)
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        outcomes = []
        for number, fault in enumerate(chosen, 1):
            path = work / "src" / fault.file
            source = path.read_bytes()
            started = time.monotonic()
            try:
                path.write_text(seeded(source.decode("utf-8"), fault), encoding="utf-8", newline="")
                mutant = harness.Side(f"fault {number}", work, harness.tree_key(work))
                outcome = Outcome(fault, quick=tried([base, mutant], quick, cache, args.jobs),
                                  full_asked=not args.quick_only)
                if not outcome.quick and not args.quick_only:
                    outcome.full = tried([base, mutant], full, cache, args.jobs)
            finally:
                path.write_bytes(source)
            outcomes.append(outcome)
            say(f"  {number}/{len(chosen)} {fault}: caught by {outcome.caught_by} "
                f"({time.monotonic() - started:.0f} s)")
    except harness.CannotCompare as problem:
        print(f"replay_faults: {problem}", file=sys.stderr)
        return 2
    finally:
        if work is not None:
            shutil.rmtree(work, ignore_errors=True)
    print(table(outcomes))
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("replay_faults: stopped")
