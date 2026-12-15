#!/usr/bin/env python3
"""The worst case, not the usual one (issue #390, part 3, step 3).

    python -X utf8 scripts/worst_case.py survey "<ESO folder>/live/Logs" D:/esologs/splits
    python -X utf8 scripts/worst_case.py scale <log> [<log> ...]

survey reads the head of every line of every log named (or of every .log
in a folder named) and gives, by counts only: the sessions with the most
units, with the most units present at once, the longest, the largest fights,
and how many fights a day the logs hold, which is how long the fight list of
an app left running grows (long_run.py's per-fight figure is read against
it). No name is read: a unit is counted by its id and type. A file Windows
would have to fetch first (a cloud file not on the disk) is left out and
counted, so a survey never downloads one.

scale replays logs through the engine, as a review does, and times each
fight: the time spent on its lines (parsing and handling) and on its END_COMBAT
(the build of its entry), with the units present when it began and the most
present during it. The summary groups fights by units present: if the time
a line takes grows with the units, a fight's cost grows with the square of
its roster.

Both only read the logs.
"""
import argparse
import collections
import concurrent.futures
import datetime
import os
import pathlib
import statistics
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
RECALL = 0x00400000 | 0x00040000 | 0x00001000  # recall on data access, recall on open, offline


def logs_in(paths: list[pathlib.Path]) -> list[pathlib.Path]:
    found = []
    for path in paths:
        found.extend(sorted(path.glob("*.log")) if path.is_dir() else [path])
    return found


def not_on_disk(path: pathlib.Path) -> bool:
    """Whether reading the file would make Windows fetch it first."""
    return bool(getattr(os.stat(path), "st_file_attributes", 0) & RECALL)


def _fields(line: bytes, count: int) -> list[bytes]:
    return line.split(b",", count)


def survey_one(path: str) -> dict:
    """Counts of one log, session by session."""
    sessions, session, fight = [], None, None
    present: set[bytes] = set()
    with open(path, "rb") as stream:
        for line in stream:
            head = line[:48]
            if b",BEGIN_LOG," in head:
                parts = _fields(line, 4)
                session = {"file": pathlib.Path(path).name, "start": int(parts[2]) if parts[2].isdigit() else 0,
                           "lines": 0, "bytes": 0, "ms": 0, "players": 0, "monsters": 0, "objects": 0,
                           "most present": 0, "fights": 0, "fight_days": collections.Counter(),
                           "largest fight": None, "most crowded fight": None, "zones": set()}
                sessions.append(session)
                present.clear()
                fight = None
            if session is None:
                continue
            session["lines"] += 1
            session["bytes"] += len(line)
            ms = head.split(b",", 1)[0]
            if ms.isdigit():
                session["ms"] = int(ms)
            if b",UNIT_ADDED," in head:
                parts = _fields(line, 4)
                present.add(parts[2])
                kind = parts[3]
                session["players" if kind == b"PLAYER" else "monsters" if kind == b"MONSTER" else "objects"] += 1
                session["most present"] = max(session["most present"], len(present))
                if fight is not None:
                    fight["most present"] = max(fight["most present"], len(present))
            elif b",UNIT_REMOVED," in head:
                present.discard(_fields(line, 3)[2].strip())
            elif b",ZONE_CHANGED," in head:
                parts = _fields(line, 4)
                session["zones"].add(parts[3].split(b'"')[1].decode("utf-8", "replace") if b'"' in parts[3] else "")
            elif b",BEGIN_COMBAT" in head:
                session["fights"] += 1
                # The player's own day, as the machine's clock has it
                stamp = (session["start"] + session["ms"]) / 1000
                day = datetime.date.fromtimestamp(stamp) if session["start"] else None  # noqa: DTZ012
                session["fight_days"][str(day)] += 1
                fight = {"file": session["file"], "lines": 0, "ms": session["ms"], "at start": len(present),
                         "most present": len(present)}
            elif b",END_COMBAT" in head and fight is not None:
                fight["ms"] = session["ms"] - fight["ms"]
                largest = session["largest fight"]
                if largest is None or fight["lines"] > largest["lines"]:
                    session["largest fight"] = fight
                crowded = session["most crowded fight"]
                if crowded is None or fight["most present"] > crowded["most present"]:
                    session["most crowded fight"] = fight
                fight = None
            if fight is not None:
                fight["lines"] += 1
    for session in sessions:
        session["zones"] = sorted(session["zones"])
    return {"path": path, "sessions": sessions}


def survey(paths: list[pathlib.Path], jobs: int) -> int:
    logs = logs_in(paths)
    fetched = [log for log in logs if not_on_disk(log)]
    logs = [log for log in logs if log not in fetched]
    print(f"{len(logs)} logs, {sum(log.stat().st_size for log in logs) / 1e9:,.1f} GB"
          + (f"; {len(fetched)} left out: Windows would fetch them first" if fetched else ""), flush=True)
    sessions = []
    names = [str(log) for log in logs]
    if jobs > 1:
        with concurrent.futures.ProcessPoolExecutor(max_workers=jobs) as pool:
            for done in pool.map(survey_one, names):
                sessions.extend(done["sessions"])
    else:
        for name in names:
            sessions.extend(survey_one(name)["sessions"])
    if not sessions:
        print("no session found")
        return 1

    def line(session: dict) -> str:
        zones = ", ".join(session["zones"][:3]) + (" …" if len(session["zones"]) > 3 else "")
        return (f"  {session['file'][:40]:40} {session['ms'] / 3.6e6:6.1f} h {session['bytes'] / 1e6:8,.0f} MB "
                f"{session['players']:6,} players {session['monsters']:7,} monsters {session['most present']:6,} at once "
                f"{session['fights']:5,} fights  {zones}")

    for title, key in (("most units added", lambda s: s["players"] + s["monsters"] + s["objects"]),
                       ("most players added", lambda s: s["players"]),
                       ("most units present at once", lambda s: s["most present"]),
                       ("longest", lambda s: s["ms"]), ("largest", lambda s: s["bytes"])):
        print(f"\nsessions with the {title}:")
        for session in sorted(sessions, key=key, reverse=True)[:5]:
            print(line(session))
    fights = [session["largest fight"] for session in sessions if session["largest fight"]]
    print("\nthe largest fights, by lines:")
    for fight in sorted(fights, key=lambda fight: fight["lines"], reverse=True)[:5]:
        print(f"  {fight['file'][:40]:40} {fight['lines']:9,} lines {fight['ms'] / 1000:7,.0f} s "
              f"{fight['at start']:5,} units at its start, {fight['most present']:5,} at most")
    print("\nthe fights with the most units present:")
    crowded = [session["most crowded fight"] for session in sessions if session["most crowded fight"]]
    for fight in sorted(crowded, key=lambda fight: fight["most present"], reverse=True)[:5]:
        print(f"  {fight['file'][:40]:40} {fight['lines']:9,} lines {fight['ms'] / 1000:7,.0f} s "
              f"{fight['at start']:5,} units at its start, {fight['most present']:5,} at most")
    days = collections.Counter()
    for session in sessions:
        days.update(session["fight_days"])
    days.pop("None", None)
    if days:
        counts = sorted(days.values())
        week = collections.Counter()
        for day, count in days.items():
            week[datetime.date.fromisoformat(day).isocalendar()[:2]] += count
        print(f"\nfights a day, over {len(counts)} days with a fight: median {statistics.median(counts):,.0f}, "
              f"90th percentile {counts[int(len(counts) * 0.9)]:,}, most {counts[-1]:,}; "
              f"most in one week {max(week.values()):,}")
    return 0


def scale(logs: list[pathlib.Path], least: int = 100) -> int:
    sys.path.insert(0, str(ROOT / "src"))
    import review_load
    from app_config import AppConfig
    from app_startup import build_analyzer

    rows = []
    for log in logs:
        with tempfile.TemporaryDirectory(prefix="scale-") as folder:
            analyzer = build_analyzer(AppConfig(path=pathlib.Path(folder) / "config.json"), [])
            parse, process, clock = analyzer.log_parser.parse_line, analyzer.process_log_entry, time.perf_counter
            present: set[str] = set()
            state = {"fight": None, "began": 0.0}

            def timed_parse(line, parse=parse, present=present, state=state, clock=clock, name=log.name):
                state["began"] = clock()
                parts = line.split(",", 3)
                kind = parts[1] if len(parts) > 1 else ""
                fight = state["fight"]
                if kind == "UNIT_ADDED":
                    present.add(parts[2])
                    if fight is not None:
                        fight["most present"] = max(fight["most present"], len(present))
                elif kind == "UNIT_REMOVED":
                    present.discard(parts[2])
                elif kind == "BEGIN_LOG":
                    present.clear()
                elif kind == "BEGIN_COMBAT":
                    state["fight"] = {"log": name, "lines": 0, "seconds": 0.0, "end": 0.0,
                                      "at start": len(present), "most present": len(present)}
                state["kind"] = kind
                return parse(line)

            def timed_process(entry, process=process, state=state, clock=clock):
                try:
                    return process(entry)
                finally:
                    fight = state["fight"]
                    if fight is not None:
                        spent = clock() - state["began"]
                        fight["lines"] += 1
                        if state.get("kind") == "END_COMBAT":
                            fight["end"] = spent
                            rows.append(fight)
                            state["fight"] = None
                        else:
                            fight["seconds"] += spent

            analyzer.log_parser.parse_line = timed_parse
            analyzer.process_log_entry = timed_process
            review_load.replay_log(analyzer, log)
        print(f"{log.name}: {sum(1 for row in rows if row['log'] == log.name)} fights", flush=True)
    rows = [row for row in rows if row["lines"] >= least]
    if not rows:
        print(f"no fight of {least} lines or more")
        return 1
    print(f"\n{'units present':>14} {'fights':>7} {'us a line':>10} {'END_COMBAT ms':>14} {'lines a fight':>14}")
    for low, high in ((0, 20), (20, 50), (50, 100), (100, 200), (200, 400), (400, 10**9)):
        group = [row for row in rows if low <= row["most present"] < high]
        if group:
            print(f"{f'{low}-{high - 1}' if high < 10**9 else f'{low}+':>14} {len(group):7,} "
                  f"{statistics.median(1e6 * row['seconds'] / row['lines'] for row in group):10.1f} "
                  f"{statistics.median(1e3 * row['end'] for row in group):14.1f} "
                  f"{statistics.median(row['lines'] for row in group):14,.0f}")
    worst = max(rows, key=lambda row: row["seconds"] + row["end"])
    print(f"\nthe costliest fight: {worst['log']}, {worst['lines']:,} lines, {worst['seconds']:.1f} s on its lines, "
          f"{worst['end'] * 1000:,.0f} ms for its END_COMBAT, {worst['most present']} units present at most")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find the worst cases in the logs, and time the engine on them.")
    sub = parser.add_subparsers(dest="what", required=True)
    one = sub.add_parser("survey", help="counts of sessions and fights")
    one.add_argument("paths", nargs="+", type=pathlib.Path, metavar="LOG_OR_FOLDER")
    one.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 4))
    two = sub.add_parser("scale", help="each fight's time against the units present")
    two.add_argument("logs", nargs="+", type=pathlib.Path, metavar="LOG")
    two.add_argument("--least", type=int, default=100, metavar="LINES", help="leave out fights shorter than this (default 100)")
    args = parser.parse_args(argv)
    paths = args.paths if args.what == "survey" else args.logs
    missing = [str(path) for path in paths if not path.exists()]
    if missing:
        print("worst_case: no such log or folder: " + ", ".join(missing), file=sys.stderr)
        return 2
    return survey(paths, args.jobs) if args.what == "survey" else scale(logs_in(paths), args.least)


if __name__ == "__main__":
    sys.exit(main())
