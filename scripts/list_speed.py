#!/usr/bin/env python3
"""What one new fight costs the fight list as the list grows (issue #390,
part 3; issue #496).

    python -X utf8 scripts/list_speed.py D:/esologs/splits/260922212153-March-of-Sacrifices-vet.log --block 40

The log is replayed once for its fights. A FightList alone, offscreen, then
takes copies of them one at a time, as the window does when a fight ends:
add_fight, select_newest, and the events those post handled. Each copy
is given the zone of its block (--block fights a block, 0 for one block), so
the run rows of a block, which add_fight rebuilds, stay at a block's size.
At each of --marks fights listed it prints the median and the most time of
the last 20 new fights, in milliseconds of the wall clock.

Why the list alone. long_run.py's run of 2026-12-15, a log looped through
the whole window at 25 times the game's speed, froze for minutes past 1,100
fights; but that is the engine's thread and the window's competing, and its
profile could not part them (cProfile on Python 3.12 and later records every
thread). With no engine thread here the wall clock is the window's own time
(Windows' thread clock moves in 15.6 ms steps, too coarse for one fight).
On 2026-12-15: 15 ms a fight at 100 listed, 35 ms at 1,000, 77 ms at 3,000
(blocks of 40; one block 15, 37, 86): about 21 microseconds more a fight
for each fight already listed. The log is only read.
"""
import argparse
import copy
import os
import pathlib
import statistics
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]


def fights_of(log: pathlib.Path) -> list:
    """The completed fights of a review of *log*, with scratch settings."""
    import review_load
    from app_config import AppConfig
    from app_startup import build_analyzer
    with tempfile.TemporaryDirectory(prefix="list-speed-", ignore_cleanup_errors=True) as scratch:
        analyzer = build_analyzer(AppConfig(path=pathlib.Path(scratch) / "config.json"), [])
        review_load.replay_log(analyzer, log)
        return list(analyzer.fight_history.fights)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Time a new fight on a growing fight list.")
    parser.add_argument("log", type=pathlib.Path)
    parser.add_argument("--block", type=int, default=40, help="fights a block (default 40; 0: one block)")
    parser.add_argument("--upto", type=int, default=3000, help="fights to list (default 3000)")
    parser.add_argument("--marks", default="100,300,1000,2000,3000", help="fights listed at which to print")
    args = parser.parse_args(argv)
    if not args.log.is_file():
        print(f"list_speed: no such log: {args.log}", file=sys.stderr)
        return 2
    marks = {int(mark) for mark in args.marks.split(",")}
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from gui.fight_list import FightList

    base = fights_of(args.log)
    if not base:
        print(f"list_speed: no fight in {args.log}", file=sys.stderr)
        return 2
    print(f"{len(base)} fights from the log; blocks of {args.block or 'all'}", flush=True)
    print(" listed  ms a fight (median of the last 20)  most", flush=True)
    listing = FightList()
    listing.resize(600, 900)
    listing.show()
    app.processEvents()
    last: list[float] = []
    try:
        for i in range(args.upto):
            entry = copy.copy(base[i % len(base)])
            entry.zone_id = f"z{i // args.block if args.block else 0}"  # the block's key
            entry.trial_result = None  # a run's result would open a block of its own (starts_block)
            began = time.perf_counter()
            listing.add_fight(entry)
            listing.select_newest()
            app.processEvents()
            last = (last + [(time.perf_counter() - began) * 1000])[-20:]
            if i + 1 in marks:
                print(f"{i + 1:7} {statistics.median(last):10.1f} {max(last):35.1f}", flush=True)
    finally:
        listing.close()
        listing.deleteLater()
        app.processEvents()
    return 0


if __name__ == "__main__":
    sys.exit(main())
