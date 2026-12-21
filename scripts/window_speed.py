#!/usr/bin/env python3
"""How long the window takes to start on a live log and to show a fight
(issue #390, part 3; #328's questions 2.3 and 2.4).

    python -X utf8 scripts/window_speed.py D:/esologs/splits/260923202823-Sunspire-vet.log

The real MainWindow, offscreen, with a scratch folder and settings of its
own (no update check, no banner, no archive at start), and the log copied
into that folder as its live log before the clock starts. The engine
attaches as it does at a real start: it replays the log's newest session,
lists its fights and writes its split.

It says, in milliseconds from the window's making: the window shown, the
first fight listed, and the last (the newest session read and every fight
listed), with the longest time a 20 ms timer of the window's thread was
late meanwhile and the most processor time that thread used between two of
its ticks. Then, for the fight with the most players (the longest of
those): the time to show it, to open the player window on each of its tabs,
and to open the positions window on it, each with the events Qt has queued
by then handled. #105 measured 46 ms to show a fight and a 222 ms stall
during a replay, in October.

A stall is what the machine does too: on a busy machine read the work
column. The log is only read. The window's figures for a fight list that
grows over hours are long_run.py's.
"""
import argparse
import json
import os
import pathlib
import shutil
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent


def largest(fights: list):
    """The fight with the most players, the longest of those."""
    return max(fights, key=lambda entry: (len(entry.players or []), getattr(entry, "duration_s", 0) or 0),
               default=None)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Time the window's start on a log and its showing of a fight.")
    parser.add_argument("log", type=pathlib.Path)
    parser.add_argument("--quiet", type=float, default=3.0, metavar="S",
                        help="seconds with no new fight, once the log is read, that end the start (default 3)")
    parser.add_argument("--limit", type=float, default=1800, metavar="S", help="give up after this long (default 1800)")
    args = parser.parse_args(argv)
    if not args.log.is_file():
        print(f"window_speed: no such log: {args.log}", file=sys.stderr)
        return 2
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(ROOT / "src"))
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from app_config import AppConfig
    from gui.main_window import MainWindow
    from gui.player_window import TAB_KEYS

    app = QApplication.instance() or QApplication([])
    found: dict[str, float] = {}
    with tempfile.TemporaryDirectory(prefix="window-", ignore_cleanup_errors=True) as scratch:
        folder = pathlib.Path(scratch)
        log = folder / "Encounter.log"
        shutil.copyfile(args.log, log)
        size = log.stat().st_size
        # The engine reads only whole lines: a copy taken while the game wrote
        # can end in a torn one, which it leaves for the line's end to come
        with open(log, "rb") as stream:
            stream.seek(max(0, size - 65536))
            tail = stream.read()
        whole = size - len(tail) + tail.rfind(b"\n") + 1
        (folder / "config.json").write_text(json.dumps({
            "log_path": str(log), "split": {"enabled": True, "dir": str(folder / "splits")},
            "archive": {"size_threshold_mb": 10**9}, "update": {"check_enabled": False},
            "history": {"backfill_offered": True}}), encoding="utf-8")

        late = {"stall": 0.0, "work": 0.0, "beat": 0.0, "used": 0.0}

        def beat() -> None:
            now, used = time.perf_counter(), time.thread_time()
            late["stall"] = max(late["stall"], now - late["beat"] - 0.020)
            late["work"] = max(late["work"], used - late["used"])
            late["beat"], late["used"] = now, used

        beats = QTimer()
        beats.timeout.connect(beat)
        began = time.perf_counter()
        window = MainWindow(AppConfig(path=folder / "config.json"))
        window.show()
        app.processEvents()
        found["window shown"] = (time.perf_counter() - began) * 1000
        late.update(beat=time.perf_counter(), used=time.thread_time())
        beats.start(20)
        counted, changed = 0, time.perf_counter()
        while time.perf_counter() - began < args.limit:
            app.processEvents()
            time.sleep(0.005)
            now = time.perf_counter()
            if len(window._fights) != counted:
                counted, changed = len(window._fights), now
                found.setdefault("first fight listed", (now - began) * 1000)
            monitor = getattr(window.worker, "monitor", None)
            read = monitor is not None and monitor.last_position >= whole
            if read and now - changed > args.quiet:
                break
        else:
            print(f"window_speed: the start did not end in {args.limit:.0f} s", file=sys.stderr)
        beats.stop()
        found["last fight listed"] = (changed - began) * 1000
        found["longest stall"] = late["stall"] * 1000
        found["longest work"] = late["work"] * 1000

        def timed(name: str, act) -> None:
            began = time.perf_counter()
            act()
            app.processEvents()
            found[name] = (time.perf_counter() - began) * 1000

        entry = largest(window._fights)
        players = len(entry.players or []) if entry is not None else 0
        if entry is not None:
            timed("show the largest fight", lambda: window.history_list.setCurrentRow(window.history_list.row_of(entry)))
            unit = (entry.players or [{}])[0].get("unit_id")
            if unit is not None:
                for tab in TAB_KEYS:
                    timed(f"player window, {tab}", lambda tab=tab: window._open_player(unit, tab, entry))
            timed("positions window", window._show_fight_positions)
        print(f"{args.log.name}: {size / 1e6:,.0f} MB, {len(window._fights)} fights listed; "
              f"the largest has {players} players")
        for name, ms in found.items():
            print(f"  {name:36} {ms:10,.0f} ms")
        window.close()
        app.processEvents()
    return 0


if __name__ == "__main__":
    sys.exit(main())
