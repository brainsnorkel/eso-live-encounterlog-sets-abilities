#!/usr/bin/env python3
"""What the score banner's text recognition costs the machine (issue #390,
part 3, step 2).

    python -X utf8 scripts/banner_cost.py [--reads 45] [PICTURE]

A burst (gui.banner_burst) starts one Windows PowerShell process and, once a
second for about 45 s, grabs the game's monitor, cuts a part of it, writes
it as a PNG and has that process read it. This times the part that does not
need the game: the process's start, and --reads reads of a picture (the
test banner, tests/fixtures/banner_sunspire.png, by default), with the
processor seconds and peak memory of PowerShell and of this process. The
grab itself, and what the whole burst costs the game's frame time, need the
game running: they are on the play-test sheet of #390, part 3.

Windows only. Nothing on the screen is read.
"""
import argparse
import ctypes
import pathlib
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent


def child_figures(handle: int) -> tuple[float, float]:
    """Processor seconds and peak private MB of the process behind *handle*."""
    from ctypes import wintypes

    class Memory(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD),
                    *((name, ctypes.c_size_t) for name in (
                        "peak_working", "working", "a", "b", "c", "d", "pagefile", "peak_private", "private"))]

    kernel32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    times = [wintypes.FILETIME() for _ in range(4)]
    kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE, *([ctypes.POINTER(wintypes.FILETIME)] * 4)]
    kernel32.GetProcessTimes(handle, *(ctypes.byref(each) for each in times))
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Memory), wintypes.DWORD]
    memory = Memory()
    memory.cb = ctypes.sizeof(memory)
    psapi.GetProcessMemoryInfo(handle, ctypes.byref(memory), memory.cb)

    def seconds(filetime) -> float:
        return ((filetime.dwHighDateTime << 32) | filetime.dwLowDateTime) / 1e7

    return seconds(times[2]) + seconds(times[3]), memory.peak_private / 1e6


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Time the banner's text recognition.")
    parser.add_argument("picture", nargs="?", type=pathlib.Path, default=ROOT / "tests" / "fixtures" / "banner_sunspire.png")
    parser.add_argument("--reads", type=int, default=45, help="reads of the picture (default 45, a burst's)")
    args = parser.parse_args(argv)
    if args.reads < 1:
        print("banner_cost: --reads must be at least 1", file=sys.stderr)
        return 2
    if not args.picture.is_file():
        print(f"banner_cost: no such picture: {args.picture}", file=sys.stderr)
        return 2
    if sys.platform != "win32":
        print("banner_cost: the recognition is Windows' own", file=sys.stderr)
        return 2
    sys.path.insert(0, str(ROOT / "src"))
    from banner_capture import OcrError, OcrSession

    began, cpu = time.perf_counter(), time.process_time()
    try:
        session = OcrSession()
    except OcrError as exc:
        print(f"banner_cost: {exc}", file=sys.stderr)
        return 1
    try:
        started = time.perf_counter() - began
        handle = int(session._proc._handle)
        start_cpu, _ = child_figures(handle)
        took = []
        lines = 0
        for _ in range(args.reads):
            at = time.perf_counter()
            lines = len(session.read(str(args.picture)))
            took.append(time.perf_counter() - at)
        shell_cpu, shell_peak = child_figures(handle)
    except OcrError as exc:  # a picture with no text, or the session lost
        print(f"banner_cost: {exc}", file=sys.stderr)
        return 1
    finally:
        session.close()
    own = time.process_time() - cpu
    print(f"PowerShell started and ready in {started * 1000:,.0f} ms, {start_cpu:.2f} processor s")
    print(f"{args.reads} reads of {args.picture.name} ({lines} lines each): median {statistics.median(took) * 1000:,.0f} ms, "
          f"most {max(took) * 1000:,.0f} ms")
    print(f"PowerShell: {shell_cpu:.2f} processor s in all, {(shell_cpu - start_cpu) / args.reads * 1000:,.0f} ms a read; "
          f"peak private {shell_peak:,.0f} MB")
    print(f"this process: {own:.2f} processor s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
