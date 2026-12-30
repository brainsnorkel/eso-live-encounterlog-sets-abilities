#!/usr/bin/env python3
"""How fast the engine reads a log, and what it holds (issue #390, part 3).

    python -X utf8 scripts/replay_speed.py D:/esologs/splits/260923202823-Sunspire-vet.log
    python -X utf8 scripts/replay_speed.py --mode attach --runs 3 <log>
    python -X utf8 scripts/replay_speed.py --by-type <log>       # #328's table
    python -X utf8 scripts/replay_speed.py --profile 30 <log>
    python -X utf8 scripts/replay_speed.py --tree build/v0.53.0/src <log>

Each run is a process of its own, so that its peak memory is the replay's.
A review (--mode review) is review_load.replay_log, as Open log for review
does it; an attach (--mode attach) is the engine thread's start on a live
log: a LogFileMonitor with the splitter on, which replays the log's newest
session and writes its split. The attach reads a copy of the log in a
scratch folder, made before the clock starts; the review reads the log
itself. Both only read it.

The line per log: seconds (the best of --runs), MB a second, the process's
own processor seconds, the fights listed, the peak working set and peak
private bytes, what the process still holds once the fights are listed
(private bytes after, less before the engine was made), the median and
largest fight entry pickled, and the bytes read and written. With --runs
above one, each run's wall, processor and thread-cycle figures and their
spread follow: the cycles the replaying thread used (Windows counts them)
move least with what else the machine runs, which is what a guard against
a slowdown needs (part 3, step 5).

--tree names the src folder of another version, as `git archive <rev> src
data | tar -x -C <dir>` gives it, so the same logs are read by the code of
then on the machine of today. --against names a second src folder: each log
is read by both in turn, --runs pairs, and the line gives the ratio of the
second to the first, pair by pair; two copies of one tree show the noise a
guard against a slowdown must stand above. Memory and I/O figures are Windows' own; on
another system the peak is getrusage's and the rest is left out.

The replay check's --speed (issue #522) uses the runs of this script; its
logs, its rule and the version it holds speed against are under "the
guard" below.
"""
import argparse
import json
import os
import pathlib
import pickle
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
MB = 1e6
# The guard's logs, in the form of the quick set's manifest
GUARD_LOGS = ROOT / "tests" / "replay" / "speed.tsv"
# The version speed is held against besides the change's own "before": the
# first release with both #520 and #521 in it. Move it only on purpose, when
# a loss since then has been looked at and accepted, or when the engine has
# become faster and that is to be kept.
GUARD_SINCE = "v0.75.0"
GUARD_PAIRS = 4
# How many times as long the later code may take, and how far apart the
# pairs' ratios may be, before it is a loss and before it is no measurement
GUARD_LIMIT = 1.10


def _windows_figures() -> dict:
    """This process's memory, I/O and the calling thread's cycles."""
    import ctypes
    from ctypes import wintypes

    class Memory(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD),
                    *((name, ctypes.c_size_t) for name in (
                        "peak_working", "working", "a", "b", "c", "d", "pagefile", "peak_private", "private"))]

    class Io(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in (
            "reads", "writes", "others", "read", "written", "other")]

    kernel32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.GetCurrentThread.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Memory), wintypes.DWORD]
    kernel32.GetProcessIoCounters.argtypes = [wintypes.HANDLE, ctypes.POINTER(Io)]
    kernel32.QueryThreadCycleTime.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_ulonglong)]
    process = kernel32.GetCurrentProcess()
    memory, io, cycles = Memory(), Io(), ctypes.c_ulonglong()
    memory.cb = ctypes.sizeof(memory)
    psapi.GetProcessMemoryInfo(process, ctypes.byref(memory), memory.cb)
    kernel32.GetProcessIoCounters(process, ctypes.byref(io))
    kernel32.QueryThreadCycleTime(kernel32.GetCurrentThread(), ctypes.byref(cycles))
    return {"peak_working": memory.peak_working, "peak_private": memory.peak_private,
            "private": memory.private, "read": io.read, "written": io.written, "cycles": cycles.value}


def figures() -> dict:
    if sys.platform == "win32":
        return _windows_figures()
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    return {"peak_working": peak, "peak_private": None, "private": None, "read": None, "written": None, "cycles": None}


def _replay(analyzer, log: pathlib.Path) -> None:
    """The review's own replay; a version older than review_load gets its loop."""
    try:
        import review_load
    except ImportError:
        review_load = None
    if review_load is not None:
        review_load.replay_log(analyzer, log)
        return
    analyzer.current_log_file = str(log)
    with open(log, "rb") as stream:
        done = 0
        for raw in stream:
            at, done = done, done + len(raw)
            line = raw.decode("utf-8", errors="ignore").strip()
            entry = analyzer.log_parser.parse_line(line) if line else None
            if entry is not None:
                analyzer.line_offset = at
                analyzer.process_log_entry(entry)
    finish = getattr(analyzer, "finish", None)  # came on 2026-11-11, after review_load
    if finish is not None:
        finish()
    analyzer.line_offset = None


def _timed(analyzer) -> tuple[dict, dict]:
    """Wrap the parser and the handler so each line's time is added to its type."""
    spent, count = {"(parse)": 0.0}, {}
    parse, process, clock = analyzer.log_parser.parse_line, analyzer.process_log_entry, time.perf_counter

    def timed_parse(line):
        began = clock()
        try:
            return parse(line)
        finally:
            spent["(parse)"] += clock() - began

    def timed_process(entry):
        began = clock()
        try:
            return process(entry)
        finally:
            kind = str(getattr(entry, "event_type", "?"))
            kind = kind.rsplit(".", 1)[-1]
            spent[kind] = spent.get(kind, 0.0) + clock() - began
            count[kind] = count.get(kind, 0) + 1

    analyzer.log_parser.parse_line = timed_parse
    analyzer.process_log_entry = timed_process
    return spent, count


def one_run(log: pathlib.Path, mode: str, tree: pathlib.Path, by_type: bool, profile: int) -> dict:
    """One run in this process: the figures of one replay of *log*."""
    sys.path.insert(0, str(tree))
    from app_config import AppConfig
    from app_startup import build_analyzer

    with tempfile.TemporaryDirectory(prefix="speed-", ignore_cleanup_errors=True) as folder:
        scratch = pathlib.Path(folder)
        if mode == "attach":
            source, log = log, scratch / "Encounter.log"
            shutil.copyfile(source, log)
        before = figures()
        analyzer = build_analyzer(AppConfig(path=scratch / "config.json"), [])
        spent = count = None
        if by_type:
            spent, count = _timed(analyzer)
        profiler = None
        if profile:
            import cProfile
            profiler = cProfile.Profile()
        start = figures()
        wall, cpu = time.perf_counter(), time.process_time()
        if profiler:
            profiler.enable()
        if mode == "attach":
            from esolog_tail import LogFileMonitor
            monitor = LogFileMonitor(analyzer, log, tail_and_split=True, split_dir=scratch / "splits")
            if monitor.log_splitter is None:  # a time without it says nothing
                raise RuntimeError(f"the splitter did not start: {monitor.split_start_error}")
            monitor.log_splitter.cleanup()
        else:
            _replay(analyzer, log)
        if profiler:
            profiler.disable()
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        after = figures()
        fights = list(analyzer.fight_history.fights)
        sizes, unpickled = [], 0
        for entry in fights:
            try:
                sizes.append(len(pickle.dumps(entry, protocol=pickle.HIGHEST_PROTOCOL)))
            except (pickle.PicklingError, TypeError, AttributeError):  # something pickle refuses
                unpickled += 1
        result = {
            "wall": wall, "cpu": cpu, "fights": len(fights),
            "cycles": None if after["cycles"] is None else after["cycles"] - start["cycles"],
            "peak_working": after["peak_working"], "peak_private": after["peak_private"],
            "kept": None if after["private"] is None else after["private"] - before["private"],
            "read": None if after["read"] is None else after["read"] - start["read"],
            "written": None if after["written"] is None else after["written"] - start["written"],
            "entry_median": statistics.median(sizes) if sizes else None, "entry_max": max(sizes, default=None),
            "unpickled": unpickled,
            "by_type": spent, "count": count,
        }
        if profiler:
            import io
            import pstats
            text = io.StringIO()
            pstats.Stats(profiler, stream=text).sort_stats("tottime").print_stats(profile)
            result["profile"] = text.getvalue().replace(str(tree) + os.sep, "").replace(str(tree) + "/", "")
        return result


def run(log: pathlib.Path, mode: str, tree: pathlib.Path, by_type: bool = False, profile: int = 0) -> dict:
    """One run in a process of its own."""
    spec = json.dumps({"log": str(log), "mode": mode, "tree": str(tree), "by_type": by_type, "profile": profile})
    done = subprocess.run([sys.executable, "-X", "utf8", __file__, "--child", spec],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    for line in done.stdout.splitlines():
        if line.startswith("RESULT "):
            return json.loads(line[len("RESULT "):])
    raise RuntimeError(f"the run of {log.name} ended with {done.returncode}: {done.stderr.strip()[-600:]}")


def _mb(value) -> str:
    return "" if value is None else f"{value / MB:,.0f}"


def _kb(value) -> str:
    return "" if value is None else f"{value / 1e3:,.0f}"


def spread(values: list[float]) -> str:
    """Least, median and most, and how far apart as a share of the median."""
    if not values:
        return ""
    middle = statistics.median(values)
    return (f"{min(values):,.2f} / {middle:,.2f} / {max(values):,.2f}  "
            f"(spread {100 * (max(values) - min(values)) / middle:.1f}%)" if middle else "")


def against(args) -> int:
    """Each log read by --tree and by --against in turn, --runs pairs, the
    order swapped each pair; the ratio of the second to the first, pair by
    pair. Two copies of one tree give the noise a guard must stand above."""
    print(f"{'log':44} {'pairs':>5}  {'wall, against / tree':>30}  {'cpu, against / tree':>30}")
    for log in args.logs:
        walls, cpus = [], []
        for turn in range(max(1, args.runs)):
            # By side, not by folder: --against may name the --tree folder itself
            sides = [(0, args.tree), (1, args.against)]
            done = {side: run(log, args.mode, tree) for side, tree in (sides if turn % 2 == 0 else sides[::-1])}
            first, second = done[0], done[1]
            walls.append(second["wall"] / first["wall"])
            if first["cpu"] > 0:  # Windows' process clock moves in 15.6 ms steps
                cpus.append(second["cpu"] / first["cpu"])
        cpu_text = _ratios(cpus) if cpus else "too short to time"
        print(f"{log.name[:44]:44} {len(walls):5}  {_ratios(walls):>30}  {cpu_text:>30}", flush=True)
    return 0


def _ratios(values: list[float]) -> str:
    return f"x{statistics.median(values):.3f} ({min(values):.3f} to {max(values):.3f})"


# ------------------------------------------------------------- the guard --
#
# Measured on 29 December 2026 over the seven logs, each figure the later
# side's time as so many times the other's, median (least to most) of the
# four pairs:
#   one tree on both sides, a quiet machine      1.012 (0.994 to 1.023)
#     and against the same code in a third tree  1.009 (0.957 to 1.011)
#   the same, every core busy with replays       1.039 (0.967 to 1.053)
#     and against the third tree                 1.011 (0.962 to 1.031)
#   28 October (ac07f8e6) to 28 December         1.245 (1.221 to 1.260)
#     (72e7ee22, before #520 was fixed)
# 191 s for the three trees on the quiet machine, 344 s on the busy one.

def in_turn(trees: list, logs: list, pairs: int, say=lambda text: None) -> list[list[list[float]]]:
    """The seconds of every run, by tree, pair and log: each log is read by
    each of the src folders *trees* before the next log, so a slow spell of
    the machine meets all of them."""
    seconds = [[[] for _ in range(pairs)] for _ in trees]
    for pair in range(pairs):
        for log in logs:
            for side in order_of(list(range(len(trees))), pair):
                seconds[side][pair].append(run(log, "review", trees[side])["wall"])
        say(f"timed: pair {pair + 1} of {pairs}")
    return seconds


def order_of(trees: list, pair: int) -> list:
    """The order in which *trees* read each log of the pair numbered *pair*
    from 0. The last two are the change's before and after: they are always
    next to each other, each goes first in every other pair, and over four
    pairs each has had the same places among the three."""
    held, two = trees[:-2], trees[-2:]
    if pair % 2:
        two = two[::-1]
    return held + two if pair % 4 in (0, 3) else two + held


def ratios(later: list[list[float]], earlier: list[list[float]]) -> list[float]:
    """How many times as long *later* took as *earlier*, pair by pair, all
    the logs of a pair together."""
    return [sum(ones) / sum(others) for ones, others in zip(later, earlier, strict=True)]


def finding(pairs: list[float]) -> str:
    """What the pairs' ratios show: "loss" when every one is over
    GUARD_LIMIT, else "unsteady" when they are further apart than that,
    else "none". The loss comes first: 72e7ee22 against 8b1b4c35 took 1.3
    to 1.5 times as long on every log, and a rule that asked for steady
    pairs first had nothing to say of it, since the machine was busy for
    the last pair."""
    if min(pairs) > GUARD_LIMIT:
        return "loss"
    return "unsteady" if apart(pairs) else "none"


def apart(pairs: list[float]) -> bool:
    """Whether the pairs are too far apart to give a figure."""
    return max(pairs) > min(pairs) * GUARD_LIMIT


def finding_line(against: str, pairs: list[float]) -> str:
    """The finding as a line of the replay check's report."""
    found = finding(pairs)
    if found == "unsteady":
        return f"speed against {against} not measured: the timings were not steady"
    limit, over = f"over {100 * (GUARD_LIMIT - 1):.0f}%", sum(ratio > GUARD_LIMIT for ratio in pairs)
    if found == "loss":
        said = f"LOSS, {limit} in every pair"
    elif statistics.median(pairs) > GUARD_LIMIT:
        said = f"no sure loss, {limit} in {over} of {len(pairs)} pairs"
    else:
        said = "no loss flagged"
    if apart(pairs):
        return f"speed against {against}: {said}; how much was not measured, since the timings were not steady"
    return (f"speed against {against}: {said}, x{statistics.median(pairs):.3f} the time "
            f"({min(pairs):.3f} to {max(pairs):.3f}, {len(pairs)} pairs)")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--child"]:
        spec = json.loads(argv[1])
        result = one_run(pathlib.Path(spec["log"]), spec["mode"], pathlib.Path(spec["tree"]),
                         spec["by_type"], spec["profile"])
        print("RESULT " + json.dumps(result), flush=True)
        return 0
    parser = argparse.ArgumentParser(description="Time the engine on logs and say what it holds.")
    parser.add_argument("logs", nargs="+", type=pathlib.Path, metavar="LOG")
    parser.add_argument("--mode", choices=("review", "attach"), default="review")
    parser.add_argument("--runs", type=int, default=1, help="runs a log, each in its own process (default 1)")
    parser.add_argument("--tree", type=pathlib.Path, default=ROOT / "src", help="the src folder to time (default this one)")
    parser.add_argument("--by-type", action="store_true", help="where the time goes, by line type (one more run)")
    parser.add_argument("--profile", type=int, default=0, metavar="N", help="the N functions that take most time (one more run)")
    parser.add_argument("--against", type=pathlib.Path, metavar="TREE",
                        help="time this src folder too, a run of each in turn, and give the ratio (--runs pairs)")
    args = parser.parse_args(argv)
    missing = [str(log) for log in args.logs if not log.is_file()]
    if missing:
        print("replay_speed: no such log: " + ", ".join(missing), file=sys.stderr)
        return 2
    empty = [str(log) for log in args.logs if log.stat().st_size == 0]
    if empty:
        print("replay_speed: an empty log: " + ", ".join(empty), file=sys.stderr)
        return 2
    for tree in (args.tree, args.against):
        if tree is not None and not (tree / "esolog_tail.py").is_file():
            print(f"replay_speed: no engine in {tree}", file=sys.stderr)
            return 2
    if args.against is not None:
        return against(args)
    print(f"{'log':44} {'mode':7} {'MB':>6} {'s':>7} {'MB/s':>6} {'cpu s':>7} {'fights':>6} {'peak WS':>8} "
          f"{'peak priv':>9} {'kept':>6} {'kept/GB':>7} {'entry KB':>9} {'max KB':>7} {'read MB':>8} {'written':>8}")
    for log in args.logs:
        size = log.stat().st_size
        runs = [run(log, args.mode, args.tree) for _ in range(max(1, args.runs))]
        best = min(runs, key=lambda result: result["wall"])
        kept = best["kept"]
        print(f"{log.name[:44]:44} {args.mode:7} {size / MB:6,.0f} {best['wall']:7.1f} {size / MB / best['wall']:6.1f} "
              f"{best['cpu']:7.1f} {best['fights']:6} {_mb(best['peak_working']):>8} {_mb(best['peak_private']):>9} "
              f"{_mb(kept):>6} {'' if kept is None else f'{kept / size * 1e3:,.0f}':>7} {_kb(best['entry_median']):>9} "
              f"{_kb(best['entry_max']):>7} {_mb(best['read']):>8} {_mb(best['written']):>8}", flush=True)
        if len(runs) > 1:
            print(f"    wall s     {spread([result['wall'] for result in runs])}")
            print(f"    cpu s      {spread([result['cpu'] for result in runs])}")
            if runs[0]["cycles"] is not None:
                print(f"    G cycles   {spread([result['cycles'] / 1e9 for result in runs])}")
        if args.by_type:
            timed = run(log, args.mode, args.tree, by_type=True)
            total = timed["wall"]
            print(f"    timed run {total:.1f} s; by line type, the share of that:")
            for kind, seconds in sorted(timed["by_type"].items(), key=lambda item: -item[1])[:14]:
                lines = timed["count"].get(kind)
                each = f"{1e6 * seconds / lines:9.1f} us a line {lines:9,} lines" if lines else ""
                print(f"      {kind:24} {seconds:7.2f} s {100 * seconds / total:5.1f}%  {each}")
        if args.profile:
            print(run(log, args.mode, args.tree, profile=args.profile)["profile"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
