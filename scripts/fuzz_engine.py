#!/usr/bin/env python3
"""Feed the parser and the engine a log with damaged lines in it, and say
what they raised and how long the slowest line took (issue #390, part 2).

    python -X utf8 scripts/fuzz_engine.py D:/esologs/splits/some.log --damaged 1000000

The game writes whole, regular lines. A log can still hold others: one cut
by a full disk or a crash, one a player edited, one from a patch that added a
field. Neither may stop the app. Each pass reads the log from its start with
an engine of its own and damages one line in --every (dropped, sent twice,
swapped with the next, cut, joined to the next, or one to three of its fields
changed), so the engine meets a wrong line in the middle of a real fight and
goes on with what it made of it. A line still running after --stop seconds is
stopped where it is and named: one wrong figure can send a loop round for
hours and fill the machine's memory on the way. Passes are numbered: the same log, seed and
pass damage the same lines.

What a line raised is caught here and the next line is read, which is kinder
than the app is: there the exception leaves the batch of lines.

The log is only read. What is printed is line types, exception types, places
in the code and counts: no line, and so no player's name.

Exit status: 0 when nothing was raised and no line was slow, 1 otherwise.
"""
import argparse
import collections
import contextlib
import ctypes
import io
import os
import pathlib
import random
import re
import sys
import tempfile
import threading
import time
import traceback
from concurrent.futures import ProcessPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
VALUES = ("", "-1", "0", "1", "99999999999999999999", "1e309", "nan", "inf", "x", "\x00", "[", "]", "[[[[", '"', "0x10",
          " 1 ", "１２", "²", "T", "F", "1/0", "0/0", "1/-1", "-5/10", "/", "-", "4294967296", "-9223372036854775809", "*",
          "1.5", "None", "UNKNOWN", "a" * 3000)
LINE_TYPE = re.compile(r"[A-Z][A-Z_]*")  # what a line type looks like; a name in its place is not printed
KINDS = ("field", "field", "field", "fields", "value", "dropped", "twice", "swapped", "cut", "joined", "short", "long")


class Stopped(BaseException):
    """Raised in a line that would not end. No Exception, so that no broad
    handler of the app's takes it for a failure of its own."""


class Watch:
    """Raises Stopped in the thread that made it when one line has run for
    *seconds*. It reaches Python code only, which is where the loops are."""

    def __init__(self, seconds: float):
        self.seconds = seconds
        self.began: float | None = None
        self._thread = threading.get_ident()
        self._done = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        while not self._done.wait(min(1.0, self.seconds / 4)):
            began = self.began
            if began is not None and time.perf_counter() - began > self.seconds:
                self.began = None
                ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(self._thread), ctypes.py_object(Stopped))

    def close(self) -> None:
        self.began = None
        self._done.set()


def damage(rng: random.Random, line: str, after: str, first: int = 0) -> tuple[str, list[str]]:
    """(the kind of damage, the lines in the place of *line* and *after*).
    Fields before the *first* keep what they hold."""
    kind = rng.choice(KINDS)
    parts = line.split(",")
    if kind in ("field", "fields"):
        for _time in range(1 if kind == "field" else 3):
            parts[rng.randrange(min(first, len(parts) - 1), len(parts))] = rng.choice(VALUES)
        return kind, [",".join(parts), after]
    if kind == "value":  # a figure of the line in another's place: right in kind, wrong in sense
        parts[rng.randrange(min(first, len(parts) - 1), len(parts))] = rng.choice(parts)
        return kind, [",".join(parts), after]
    if kind == "dropped":
        return kind, [after]
    if kind == "twice":
        return kind, [line, line, after]
    if kind == "swapped":
        return kind, [after, line]
    if kind == "cut":
        return kind, [line[:rng.randrange(len(line) + 1)], after]
    if kind == "joined":
        return kind, [line[:rng.randrange(len(line) + 1)] + after]
    if kind == "short":
        del parts[rng.randrange(len(parts)):]
        return kind, [",".join(parts), after]
    return kind, [",".join(parts + [rng.choice(VALUES)] * rng.randrange(1, 30)), after]


def _place(problem: BaseException) -> str:
    """The exception's type and the deepest frame of the app's own code."""
    frames = [frame for frame in traceback.extract_tb(problem.__traceback__) if "src" in pathlib.Path(frame.filename).parts]
    where = f"{pathlib.Path(frames[-1].filename).name}:{frames[-1].lineno} {frames[-1].name}" if frames else "?"
    return f"{type(problem).__name__} at {where}"


def one_pass(log: str, seed: int, number: int, every: int, slow_ms: float, tree: str, first: int = 0,
             stop: float = 10) -> dict:
    """One reading of *log* with one line in *every* damaged."""
    if tree not in sys.path:
        sys.path.insert(0, tree)
    from app_config import AppConfig
    from app_startup import build_analyzer

    rng = random.Random(f"{seed} {number}")
    raised, slow, kinds = collections.Counter(), [], collections.Counter()
    read = 0
    # What the parser prints on a line it cannot read would be the line
    with tempfile.TemporaryDirectory() as scratch, contextlib.redirect_stdout(io.StringIO()):
        analyzer = build_analyzer(AppConfig(path=pathlib.Path(scratch) / "config.json"), [])
        analyzer.current_log_file = log
        parse, process = analyzer.log_parser.parse_line, analyzer.process_log_entry

        watch = Watch(stop)

        def kind_of(line: str) -> str:
            """The line's type, never a field that could be a name."""
            event = line.split(",")[1] if line.count(",") else ""
            return event if LINE_TYPE.fullmatch(event) else "no type"

        def feed(line: str, kind: str) -> None:
            nonlocal read
            read += 1
            line = line.strip()
            if not line:
                return
            watch.began = began = time.perf_counter()
            try:
                entry = parse(line)
                if entry is not None:
                    analyzer.line_offset = read
                    process(entry)
                watch.began = None
            except (Exception, Stopped) as problem:  # noqa: BLE001 - what it is, is the result
                watch.began = None
                raised[f"{_place(problem)} on {kind_of(line)}", kind] += 1
            took = (time.perf_counter() - began) * 1000
            if took > slow_ms:
                slow.append((round(took), kind_of(line), kind))

        try:
            with open(log, encoding="utf-8", errors="ignore") as stream:
                for line in stream:
                    if rng.randrange(every):
                        feed(line, "undamaged")
                        continue
                    kind, lines = damage(rng, line.rstrip("\r\n"), next(stream, "").rstrip("\r\n"), first)
                    kinds[kind] += 1
                    for wrong in lines:
                        feed(wrong, kind)
            watch.began = time.perf_counter()
            try:
                analyzer.finish()
            except Exception as problem:  # noqa: BLE001
                raised[f"{_place(problem)} at the log's end", "end"] += 1
            watch.began = None
        except Stopped as problem:
            # Raised a moment late, as a line or the log's end had just
            # finished: it is that line's, and it ends the pass
            raised[f"{_place(problem)} between two lines", "late"] += 1
        finally:
            watch.close()
        fights = len(analyzer.fight_history.fights)
    return {"read": read, "damaged": sum(kinds.values()), "kinds": kinds, "raised": raised, "slow": slow, "fights": fights}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Feed the engine damaged lines and say what it raised.")
    parser.add_argument("logs", nargs="+", type=pathlib.Path, metavar="LOG")
    parser.add_argument("--damaged", type=int, default=100_000, help="stop after this many damaged lines (default 100,000)")
    parser.add_argument("--every", type=int, default=20, help="damage one line in this many (default 20)")
    parser.add_argument("--seed", type=int, default=390)
    parser.add_argument("--slow", type=float, default=250, metavar="MS", help="a line this slow is a finding (default 250 ms)")
    parser.add_argument("--stop", type=float, default=10, metavar="S", help="stop a line that has run this long (default 10 s)")
    parser.add_argument("--keep-times", action="store_true", help="put no wrong value in a line's time")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument("--tree", type=pathlib.Path, default=ROOT / "src", help="the src folder to read with")
    args = parser.parse_args(argv)
    missing = [str(log) for log in args.logs if not log.is_file()]
    if missing:
        print("no such log: " + ", ".join(missing), file=sys.stderr)
        return 2
    began = time.monotonic()
    total = collections.Counter()
    raised, slow, kinds = collections.Counter(), [], collections.Counter()
    number = 0
    with ProcessPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        while total["damaged"] < args.damaged:
            round_of = [pool.submit(one_pass, str(args.logs[(number + i) % len(args.logs)]), args.seed, number + i,
                                    args.every, args.slow, str(args.tree.resolve()),
                                    1 if args.keep_times else 0, args.stop) for i in range(max(1, args.jobs))]
            number += len(round_of)
            before = total["read"]
            for done in round_of:
                try:
                    found = done.result()
                except Exception as problem:  # noqa: BLE001 - one pass must not end the run
                    raised[f"the pass ended: {type(problem).__name__}", "pass"] += 1
                    continue
                for name in ("read", "damaged", "fights"):
                    total[name] += found[name]
                raised.update(found["raised"])
                kinds.update(found["kinds"])
                slow += found["slow"]
            if total["read"] == before:
                break  # logs of no lines
    if total["damaged"] < args.damaged:
        print(f"fewer damaged lines than the {args.damaged:,} asked for: the logs ran out")
    print(f"{total['damaged']:,} damaged lines among {total['read']:,} read, in {number} passes over {len(args.logs)} logs; "
          f"{total['fights']:,} fights listed; seed {args.seed}; {time.monotonic() - began:.0f} s")
    print("damage: " + ", ".join(f"{kind} {count:,}" for kind, count in kinds.most_common()))
    places = collections.defaultdict(collections.Counter)
    for (place, kind), count in raised.items():
        places[place][kind] += count
    print(f"raised: {sum(raised.values()):,} times, {len(places)} places" if raised else "raised: nothing")
    for place, by in sorted(places.items(), key=lambda item: -sum(item[1].values())):
        print(f"  {sum(by.values()):7,}  {place} ({', '.join(f'{kind} {count}' for kind, count in by.most_common(4))})")
    print(f"slower than {args.slow:.0f} ms: {len(slow)} lines" + (f", the slowest {max(slow)[0]} ms" if slow else ""))
    for (event, kind), count in collections.Counter((event, kind) for _ms, event, kind in slow).most_common(8):
        print(f"  {count:7,}  {event} ({kind})")
    return 1 if raised or slow else 0


if __name__ == "__main__":
    sys.exit(main())
