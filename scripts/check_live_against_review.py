#!/usr/bin/env python3
"""Read logs as the app does while the game writes them, and compare every
fight with the same log reviewed afterwards (issue #390, part 2).

    python -X utf8 scripts/check_live_against_review.py D:/esologs/splits/some.log
    python -X utf8 scripts/check_live_against_review.py --set quick --logs D:/esologs/splits

Each log is copied in pieces into a scratch folder, with a poll of the app's
own monitor (esolog_tail.LogFileMonitor, the splitter on) after each piece.
The pieces are of any size, so most end in the middle of a line. Two ways:

    tail     the monitor starts on an empty file and sees the whole log come
    attach   the monitor starts when half the log is there, as when the app
             is opened during a session, and sees the rest come

The fights are then held against those of a review of the log, field by
field (every field replay_compare.py compares but the log's own path in the
locator), and the splits' bytes, put together (session_bytes), against the
log's. An instance left without a fight at a session's end is in no split,
as a session without one is in none, and counts as missing lines.

The logs are only read; the copies are deleted with the scratch folder. The
report holds counts and field names. Exit status: 0 when nothing differs.
"""
import argparse
import collections
import importlib.util
import json
import os
import pathlib
import random
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _replay_compare():
    if "replay_compare" in sys.modules:
        return sys.modules["replay_compare"]
    spec = importlib.util.spec_from_file_location("replay_compare", ROOT / "scripts" / "replay_compare.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["replay_compare"] = module
    spec.loader.exec_module(module)
    return module


def _fights(analyzer, *paths: str) -> list[dict]:
    """The history's fights in the stable form, without the log's path."""
    compare = _replay_compare()
    written = [json.dumps(compare.entry_fields(entry), sort_keys=True) for entry in analyzer.fight_history.fights]
    for path in paths:
        for form in {json.dumps(path), json.dumps(pathlib.Path(path).as_posix())}:
            written = [text.replace(form, '"the log"') for text in written]
    return [json.loads(text) for text in written]


def _analyzer(scratch: pathlib.Path, name: str):
    from app_config import AppConfig
    from app_startup import build_analyzer
    return build_analyzer(AppConfig(path=scratch / f"{name}.json"), [])


def session_bytes(folder: pathlib.Path) -> bytes:
    """The splits in *folder* put together as the log they were cut from:
    session by session, the files of a session's instances in the order they
    begin, each later one without what it opens with, the BEGIN_LOG line and
    the definitions written before it (esolog_tail.LogSplitter)."""
    from session_splits import part_start
    from split_retention import scan_splits

    parts = sorted((split.stamp, part_start(split) or 0, split.path) for split in scan_splits(folder))
    out, before = [], None
    for stamp, _start, path in parts:
        data = path.read_bytes()
        if stamp == before:
            zone = data.find(b",ZONE_CHANGED,")
            data = data[data.rfind(b"\n", 0, zone) + 1:]
        out.append(data)
        before = stamp
    return b"".join(out)


def one_log(log: str, limit: int, way: str, seed: int, piece: int) -> dict:
    """One log read live in one *way*, against its review."""
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    import review_load
    from esolog_tail import LogFileMonitor

    with _replay_compare().open_log(pathlib.Path(log)) as stream:  # a zipped split too
        data = stream.read(limit)
    data = data[:data.rfind(b"\n") + 1]
    rng = random.Random(f"{seed} {pathlib.Path(log).name}")
    with tempfile.TemporaryDirectory(prefix="live-") as folder:
        scratch = pathlib.Path(folder)
        whole, growing = scratch / "whole.log", scratch / "Encounter.log"
        whole.write_bytes(data)
        review = _analyzer(scratch, "review")
        review_load.replay_log(review, whole)
        wanted = _fights(review, str(whole))

        live = _analyzer(scratch, "live")
        at = len(data) // 2 if way == "attach" else 0
        growing.write_bytes(data[:at])
        live.current_log_file = str(growing)
        monitor = LogFileMonitor(live, growing, tail_and_split=True, split_dir=scratch / "splits")
        if monitor.log_splitter is None:
            raise RuntimeError(f"the splitter did not start: {monitor.split_start_error}")
        polls = 0
        with open(growing, "ab", buffering=0) as out:
            while at < len(data):
                size = rng.randrange(1, piece * 2)
                out.write(data[at:at + size])
                at += size
                monitor._process_new_lines()
                polls += 1
        live.finish()
        monitor.log_splitter.cleanup()
        got = _fights(live, str(growing))
        splits = list((scratch / "splits").rglob("*.log"))
        split_bytes = session_bytes(scratch / "splits")

    differ = collections.Counter()
    if len(got) != len(wanted):
        differ["the number of fights"] = abs(len(got) - len(wanted))
    fights = 0
    for one, other in zip(wanted, got):
        fields = [name for name in one if one[name] != other.get(name)]
        fights += bool(fields)
        differ.update(fields)
    lines = data.replace(b"\r\n", b"\n").splitlines()
    split_lines = split_bytes.replace(b"\r\n", b"\n").splitlines()
    return {"log": pathlib.Path(log).name, "way": way, "fights": len(wanted), "got": len(got), "differ": fights,
            "fields": differ, "polls": polls, "splits": len(splits), "lines": len(lines),
            "same_bytes": split_bytes == data, "split_lines": len(split_lines),
            "missing": sum((collections.Counter(lines) - collections.Counter(split_lines)).values()),
            "added": sum((collections.Counter(split_lines) - collections.Counter(lines)).values())}


def main(argv: list[str] | None = None) -> int:
    compare = _replay_compare()
    parser = argparse.ArgumentParser(description="Compare fights read live with the same log reviewed.")
    parser.add_argument("logs_named", nargs="*", metavar="LOG")
    parser.add_argument("--set", choices=("quick", "full"))
    parser.add_argument("--logs", type=pathlib.Path, help="the folder of logs")
    parser.add_argument("--piece", type=int, default=30_000, help="the mean bytes of a piece (default 30,000, half a second of the game's)")
    parser.add_argument("--seed", type=int, default=390)
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument("--where", action="store_true", help="name the logs that differ (not for posting)")
    args = parser.parse_args(argv)
    began = time.monotonic()
    try:
        if args.logs_named:
            parts = [compare.LogPart(pathlib.Path(name)) for name in args.logs_named]
            missing = [str(part.path) for part in parts if not part.path.is_file()]
            if missing:
                raise compare.CannotCompare("no such log: " + ", ".join(missing))
        elif args.set:
            folder = compare.logs_folder(args.logs)
            parts = compare.folder_logs(folder) if args.set == "full" else compare.read_manifest(compare.MANIFEST, folder)
        else:
            raise compare.CannotCompare("name the logs, or a set of them (--set quick or --set full)")
    except compare.CannotCompare as problem:
        print(f"check_live_against_review: {problem}", file=sys.stderr)
        return 2
    with ProcessPoolExecutor(max_workers=args.jobs, max_tasks_per_child=1) as pool:
        waiting = [pool.submit(one_log, str(part.path), part.read, way, args.seed, args.piece)
                   for part in sorted(parts, key=lambda part: -part.read) for way in ("tail", "attach")]
        results = [done.result() for done in waiting]
    wrong = 0
    for way in ("tail", "attach"):
        of = [result for result in results if result["way"] == way]
        fields = collections.Counter()
        for result in of:
            fields.update(result["fields"])
        bad = [result for result in of
               if result["fields"] or result["missing"] or result["added"] or not result["same_bytes"]]
        wrong += len(bad)
        print(f"{way}: {len(of)} logs, {sum(result['fights'] for result in of):,} fights reviewed, "
              f"{sum(result['got'] for result in of):,} live, {sum(result['differ'] for result in of)} differ; "
              f"{sum(result['polls'] for result in of):,} polls")
        print("  fields that differ: " + (", ".join(f"{name} {count}" for name, count in fields.most_common()) or "none"))
        print(f"  splits: the log's bytes in {sum(result['same_bytes'] for result in of)} of {len(of)} logs; "
              f"{sum(result['missing'] for result in of):,} lines missing and {sum(result['added'] for result in of):,} added "
              f"of {sum(result['lines'] for result in of):,}")
        if args.where:
            for result in bad:
                print(f"    {result['log']}: {result['fights']} fights, {result['got']} live, {dict(result['fields'])}, "
                      f"{result['missing']} missing, {result['added']} added, {result['splits']} splits")
    print(f"{time.monotonic() - began:.0f} s")
    return 1 if wrong else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")
    sys.exit(main())
