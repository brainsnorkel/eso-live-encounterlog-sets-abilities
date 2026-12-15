#!/usr/bin/env python3
"""Run the app's own window for hours on a log that grows as the game's does,
and say what it holds and how long it stalls (issue #390, parts 2 and 3).

    python -X utf8 scripts/long_run.py --minutes 120 --rate 400 D:/esologs/splits/*.log

The real MainWindow, offscreen, with its engine on a thread of its own and
the splitter on, in a scratch folder with settings of its own (no update
check, no banner, no retention). The logs named are copied one after another
into the log it tails, at --rate KB a second; the game writes about 60 KB a
second in a trial's fight, so 400 plays about seven hours in one. When the
logs run out they begin again as new sessions, their start times moved on.

Every minute a line: what Windows counts for this process (working set,
private bytes, handles, threads), the fights listed, the longest time a 20 ms
timer of the window's thread was late, and the most processor time that thread
used between two of its ticks. A fight keeps its data for as
long as it is listed, so memory grows with the fights by design: the last
column is the private bytes gained for each, which a leak makes climb.

What other programs do on the machine is in the first of the two: with 116
threads waiting for a processor it read 7.5 s. The second is the window's own
work, whatever else runs.

Then what the app costs beside the game (part 3): the processor seconds the
whole process used a minute (the feeding thread's share is small: it copies
bytes), the MB the app wrote that are not the fed log's (its split, its
history), and the window's thread's own milliseconds for each fight listed
in the minute, which should stay flat as the list grows. At --rate 60 the
first is what a trial night costs the machine the game runs on.

The feeding stops at --minutes even when the window's thread is behind, and
the run ends then too: what the engine had not yet read is left out of the
last line, and "ended N min late" says how far behind the window was. --profile writes a cProfile of
the run from the minute --profile-from fights are listed on, for pstats.
--rate 0 feeds nothing: the window idles on a log that does not grow, which
is the app's cost between play. The logs are only read. Windows only.
"""
import argparse
import ctypes
import glob
import itertools
import json
import os
import pathlib
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent


class _Memory(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong),
                *((name, ctypes.c_size_t) for name in ("peak", "working", "a", "b", "c", "d", "pagefile", "e", "private"))]


class _Io(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in ("reads", "writes", "others", "read", "written", "other")]


def measure() -> dict:
    """The process's figures as Windows counts them."""
    from ctypes import wintypes
    kernel32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Memory), wintypes.DWORD]
    kernel32.GetProcessHandleCount.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.GetProcessIoCounters.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Io)]
    process = kernel32.GetCurrentProcess()
    memory, handles, io = _Memory(), wintypes.DWORD(), _Io()
    memory.cb = ctypes.sizeof(memory)
    psapi.GetProcessMemoryInfo(process, ctypes.byref(memory), memory.cb)
    kernel32.GetProcessHandleCount(process, ctypes.byref(handles))
    kernel32.GetProcessIoCounters(process, ctypes.byref(io))
    return {"working": memory.working / 1e6, "private": memory.private / 1e6, "handles": handles.value,
            "threads": threading.active_count(), "cpu": time.process_time(), "written": io.written / 1e6}


def moved_on(line: bytes, turn: int) -> bytes:
    """A BEGIN_LOG line with its start *turn* hundred days later, so that a
    log played again is another session."""
    parts = line.split(b",")
    if turn and len(parts) > 2 and parts[1] == b"BEGIN_LOG":
        parts[2] = str(int(parts[2]) + turn * 8_640_000_000).encode()
        return b",".join(parts)
    return line


def feed(logs: list[pathlib.Path], target: pathlib.Path, rate: int, done: threading.Event, written: list[int]) -> None:
    """Write the logs' lines to *target* at *rate* bytes a second."""
    with open(target, "ab", buffering=0) as out:
        began, sent = time.monotonic(), 0
        for turn in itertools.count():
            for log in logs:
                with open(log, "rb") as source:
                    while piece := source.readlines(rate // 10):
                        data = b"".join(moved_on(line, turn) for line in piece)
                        out.write(data)
                        sent += len(data)
                        written[0] = sent
                        if done.wait(max(0.0, sent / rate - (time.monotonic() - began))):
                            return


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the window for hours on a growing log and measure it.")
    parser.add_argument("logs", nargs="+", type=pathlib.Path, metavar="LOG")
    parser.add_argument("--minutes", type=float, default=60)
    parser.add_argument("--rate", type=int, default=400, metavar="KB", help="KB a second (default 400; 0: none, the window idle)")
    parser.add_argument("--every", type=float, default=60, metavar="S", help="seconds between two lines (default 60)")
    parser.add_argument("--profile", type=pathlib.Path, metavar="FILE",
                        help="profile the run (cProfile) into FILE, from --profile-from fights listed on")
    parser.add_argument("--profile-from", type=int, default=0, metavar="FIGHTS")
    args = parser.parse_args(argv)
    # A shell that does not expand a pattern (PowerShell, cmd) hands it over as it is
    args.logs = [pathlib.Path(name) for given in args.logs
                 for name in (sorted(glob.glob(str(given))) if glob.has_magic(str(given)) else [str(given)])]
    missing = [str(log) for log in args.logs if not log.is_file()]
    if missing or not args.logs:
        print("long_run: no such log: " + (", ".join(missing) or "none named"), file=sys.stderr)
        return 2
    if sys.platform != "win32":
        print("long_run: the figures are Windows' own", file=sys.stderr)
        return 2
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    sys.path.insert(0, str(ROOT / "src"))
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from app_config import AppConfig
    from gui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    samples: list[dict] = []
    late = [0.0, time.perf_counter(), 0.0, time.thread_time()]
    with tempfile.TemporaryDirectory(prefix="long-", ignore_cleanup_errors=True) as scratch:
        folder = pathlib.Path(scratch)
        log = folder / "Encounter.log"
        log.write_bytes(b"")
        (folder / "config.json").write_text(json.dumps({
            "log_path": str(log), "split": {"enabled": True, "dir": str(folder / "splits")},
            "update": {"check_enabled": False}, "history": {"backfill_offered": True}}), encoding="utf-8")
        window = MainWindow(AppConfig(path=folder / "config.json"))
        window.show()
        done, written = threading.Event(), [0]
        feeder = threading.Thread(target=feed, args=(args.logs, log, args.rate * 1000, done, written), daemon=True)

        def beat() -> None:
            now = time.perf_counter()
            late[0] = max(late[0], now - late[1] - 0.020)
            late[1] = now
            used = time.thread_time()
            late[2] = max(late[2], used - late[3])
            late[3] = used

        print("  min     MB fed  fights  working MB  private MB  handles  threads  longest stall ms  longest work ms  KB a fight"
              "  cpu s a min  MB written  UI ms a fight", flush=True)
        began = time.monotonic()
        first = measure() | {"fights": 0, "fed": 0.0, "at": 0.0, "ui": time.thread_time()}

        profiler = None
        if args.profile is not None:
            import cProfile
            profiler = cProfile.Profile()

        def sample() -> None:
            if profiler is not None and not getattr(profiler, "on", False) and len(window._fights) >= args.profile_from:
                profiler.on = True
                profiler.enable()
                print(f"profiling from {len(window._fights)} fights listed", flush=True)
            found = measure() | {"fights": len(window._fights), "fed": written[0] / 1e6, "stall": late[0] * 1000, "work": late[2] * 1000,
                                 "at": (time.monotonic() - began) / 60, "ui": time.thread_time()}
            late[0] = late[2] = 0.0
            samples.append(found)
            last = samples[-2] if len(samples) > 1 else first
            gained = found["fights"] - samples[0]["fights"]
            each = (found["private"] - samples[0]["private"]) * 1000 / gained if gained else 0
            minutes = found["at"] - last["at"]
            cpu = (found["cpu"] - last["cpu"]) / minutes if minutes else 0
            wrote = found["written"] - first["written"] - found["fed"]  # not the log being fed
            listed = found["fights"] - last["fights"]
            ui = (found["ui"] - last["ui"]) * 1000 / listed if listed else 0
            print(f"{found['at']:5.0f} {found['fed']:10,.0f} {found['fights']:7,} {found['working']:11,.0f} {found['private']:11,.0f} "
                  f"{found['handles']:8,} {found['threads']:8} {found['stall']:17,.0f} {found['work']:16,.0f} {each:11,.0f}"
                  f" {cpu:12,.1f} {wrote:11,.0f} {ui:14,.0f}", flush=True)

        beats, sampling, end = QTimer(), QTimer(), QTimer()
        beats.timeout.connect(beat)
        beats.start(20)
        sampling.timeout.connect(sample)
        sampling.start(int(args.every * 1000))
        end.setSingleShot(True)
        end.timeout.connect(app.quit)
        end.start(int(args.minutes * 60_000))
        if args.rate > 0:  # 0: the window idle on a log that does not grow
            feeder.start()
        # The feeding ends on time even when the window's thread is behind
        stop = threading.Timer(args.minutes * 60, done.set)
        stop.daemon = True
        stop.start()
        late[:] = [0.0, time.perf_counter(), 0.0, time.thread_time()]  # not the window's making
        app.exec()
        stop.cancel()
        if profiler is not None and getattr(profiler, "on", False):
            profiler.disable()
            profiler.dump_stats(str(args.profile))
        elif profiler is not None:
            print(f"no profile written: {len(window._fights)} fights listed, fewer than --profile-from "
                  f"{args.profile_from}", flush=True)
        behind = (time.monotonic() - began) / 60 - args.minutes
        if behind > 1:
            print(f"ended {behind:.0f} min late: the window's thread was behind the log", flush=True)
        done.set()
        if feeder.is_alive():
            feeder.join(10)
        closed = time.perf_counter()
        window.close()
        app.processEvents()
        print(f"closed in {(time.perf_counter() - closed) * 1000:.0f} ms; threads left: "
              f"{', '.join(thread.name for thread in threading.enumerate() if thread is not threading.main_thread()) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
