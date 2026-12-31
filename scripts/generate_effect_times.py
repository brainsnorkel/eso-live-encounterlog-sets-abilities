#!/usr/bin/env python3
"""
Write data/buffs/running_times.json: how long a copy of each buff and
debuff that credited DPS follows (src/credit_table.py) stands after its
last application when it runs out by itself, by ability id, measured on
your split logs (issue #576).

    python scripts/generate_effect_times.py                 (the app's split folder)
    python scripts/generate_effect_times.py --dir <folder> --workers 8

Why: of most debuffs the log keeps the newest copy alone, and writes the
end of the one it took the place of at once. Credited DPS lets a tank's or
healer's copy keep its credit for as long as it would still have run, and
that time is in no line of the log.

An end counts only if it can be the copy's own. Not one within 50 ms
before a line of anybody that puts the same effect on the same unit: that
is a copy replaced, a new cast, or the next tick of a skill on the ground
(Razor Caltrops writes a FADED and a GAINED line every second, and read as
an end each would make it run 1 s instead of 4). Not one within 50 ms
after somebody else's application, for the same reason, and not one around
the unit's death. The time is the 90th percentile of the runs left, since
more things cut a copy short than stretch it (a target out of reach, a
buff that ends with its area), and what does stretch it is worn often
enough to count: 74% of Combat Prayer's copies ran 10 s and 24% ran 14,
from healers in Jorvuld's Guidance. It is the commonest whole second
instead where at least four copies in ten end there and fewer than one in
ten near the 90th percentile, which is then no time the game gives: Glacial
Colossus (42% at 17 s), Pestilent Colossus (66% at 12) and Tundra's Maw (71%
at 2) lose the FADED line of some copies.

No time is written where it comes out over LONGEST_S. The longest the game
gives any of these is a minute; what reads as two to twenty stands while a
skill is on a bar, a set is worn or its wearer is near (Inspired
Scholarship's Major Brutality, Pearlescent Ward, the Trial dummy's own),
so a copy that ended has nothing left to run.

It also lists the ids that carry the name of an effect of the table and
that the table does not know, with how many of their lines were on a
player or a hostile. After a patch those are the first to look at: a new
set or skill that gives Major Courage, say. Add the ones that are the
effect to EFFECTS, and to SOURCES if they are of one source, or to LEFT_OUT
below. An id seen under two names is left out by itself: a scribed skill's
ids go by its script. Then run this again, and stamp the date with
stamp_data_version.py.
"""

import argparse
import csv
import json
import math
import os
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from credit_table import EFFECTS, INDEX, NAMING, meanings

OUT_PATH = REPO_ROOT / "data" / "buffs" / "running_times.json"
SAME_MOMENT_MS = 50
DEATH_MS = (100, 1500)  # an end this long before a death, or after it, is the death's
MIN_COPIES = 5
COMMONEST_SHARE, LATE_SHARE = 0.4, 0.1
LONGEST_S = 65
FEW_LINES = 100  # ids the table lacks with fewer lines than this are only counted
METHOD = ("90th percentile of the time from a copy's last application to its own end, or the commonest second "
          "where four in ten end there and few near that (scripts/generate_effect_times.py)")
DEATHS = ("DIED", "DIED_XP", "KILLING_BLOW")
# The game's names of the effects that go by another in the table
GAME_NAMES = {"Major Brutality or Sorcery": ("Major Brutality", "Major Sorcery"),
              "Minor Brutality or Sorcery": ("Minor Brutality", "Minor Sorcery"),
              "Minor Savagery or Prophecy": ("Minor Savagery", "Minor Prophecy"),
              "Aggressive Horn's larger pools": ("Aggressive Horn",)}
# Ids with an effect's name that are not the effect (credit_table's docstring)
LEFT_OUT = frozenset((
    "120008", "120013", "120015", "177885", "177886",  # caster-less, another value
    "220061", "163359", "217699", "227082",  # on their caster alone: the set or script in use
    "61763", "171900", "263873",  # the same: Powerful Assault, Pearlescent Ward, Calculated Defense
    "32956", "266179",  # the caster's own, larger buff: Standard of Might, Bright Harbinger
    "32950", "264991",  # an effect of the standard that changes no hit, and Calculated Defense's shield
    "227069", "227070", "231753", "218988", "216945", "217790",  # a scribed skill's, named after its script
    "227066", "227073", "227085", "227087", "227088", "227089", "227092", "227110", "227111", "227112",
    "227113", "227120", "227121", "227122", "227123", "227124", "227030",
    "80865",  # Tremorscale's hit, beside its debuff
    "265933",  # the Trial dummy's Major Sorcery, beside its Major Brutality
    "31389", "45181"))  # the passive called Exploitation


def own_ends(lines: list[tuple], deaths: Iterable[int], out: dict[str, list[int]]) -> None:
    """Add to *out*, by ability id, how long after its last application each
    copy in *lines* ran out by itself. *lines*: one effect's on one unit, in
    order, (ms, faded, ability id, caster); *deaths*: when that unit died."""
    applied: dict[tuple[str, str], int] = {}
    for at, (ms, faded, ability_id, caster) in enumerate(lines):
        if not faded:
            applied[ability_id, caster] = ms
            continue
        since = applied.pop((ability_id, caster), None)
        if since is None or any(-DEATH_MS[0] < ms - death < DEATH_MS[1] for death in deaths):
            continue
        taken = False
        for later_ms, later_faded, _id, _caster in lines[at + 1:]:
            if later_ms - ms > SAME_MOMENT_MS:
                break
            taken = taken or not later_faded
        for back in range(at - 1, -1, -1):
            if taken or ms - lines[back][0] > SAME_MOMENT_MS:
                break
            taken = not lines[back][1] and lines[back][3] != caster
        if not taken:
            out[ability_id].append(ms - since)


def running_time(runs: list[int]) -> float | None:
    """The seconds a copy runs, from the *runs* own_ends found; None for too
    few of them, and for a buff with no time of its own (LONGEST_S)."""
    if len(runs) < MIN_COPIES:
        return None
    runs = sorted(runs)
    late = runs[math.ceil(0.9 * len(runs)) - 1]
    ends = Counter(round(run / 1000) for run in runs)
    second, copies = ends.most_common(1)[0]
    near = sum(ends[round(late / 1000) + step] for step in (-1, 0, 1))
    if copies >= COMMONEST_SHARE * len(runs) and near < LATE_SHARE * len(runs):
        there = [run for run in runs if round(run / 1000) == second]
        late = there[len(there) // 2]
    return round(late / 1000, 1) if late <= 1000 * LONGEST_S else None


def read_log(lines: Iterable[str]) -> tuple[dict[str, list[int]], Counter]:
    """(ability id -> the runs of its copies, (ability id, name) -> how many
    lines on a unit in the effect's scope an id has that the table lacks)."""
    names = {name: effect.scope for effect in EFFECTS for name in GAME_NAMES.get(effect.name, (effect.name,))}
    runs: dict[str, list[int]] = defaultdict(list)
    unknown: Counter = Counter()
    units: dict[str, str] = {}
    effect_of: dict[str, tuple[int, str]] = {}
    lacking: dict[str, tuple[str, str]] = {}
    seen: dict[str, dict[int, list[tuple]]] = defaultdict(dict)
    deaths: dict[str, list[int]] = defaultdict(list)

    def close(unit_ids: list[str]) -> None:
        for unit_id in unit_ids:
            for unit_lines in seen.pop(unit_id, {}).values():
                own_ends(unit_lines, deaths.get(unit_id, ()), runs)
            deaths.pop(unit_id, None)

    def begin(version: str) -> None:
        close(list(seen))
        units.clear()
        deaths.clear()
        lacking.clear()
        effect_of.clear()
        effect_of.update((i, (INDEX[name], EFFECTS[INDEX[name]].scope)) for i, name in NAMING.items())
        effect_of.update((i, (at, EFFECTS[at].scope)) for i, at in meanings(version).items())

    begin("")
    for line in lines:
        kind = line[line.find(",") + 1:][:15]
        if kind.startswith("EFFECT_CHANGED,"):
            fields = line.split(",", 17)
            if len(fields) < 17:
                continue
            ability_id, caster = fields[5], fields[6]
            target = fields[16].strip()
            target = caster if target == "*" else target
            followed = effect_of.get(ability_id)
            if followed is None:
                scope, name = lacking.get(ability_id, ("", ""))
                if scope and units.get(target) == scope and fields[2] != "FADED":
                    unknown[ability_id, name] += 1
            elif units.get(target) == followed[1]:
                seen[target].setdefault(followed[0], []).append(
                    (int(fields[0]), fields[2] == "FADED", ability_id, caster))
        elif kind.startswith("COMBAT_EVENT,"):
            if line.split(",", 3)[2] in DEATHS:
                fields = line.strip().split(",")
                deaths[fields[19] if len(fields) > 19 and fields[19] != "*" else fields[9]].append(int(fields[0]))
        elif kind.startswith("UNIT_ADDED,"):
            fields = line.split(",", 4)
            close([fields[2]])
            units[fields[2]] = "group" if fields[3] == "PLAYER" else "enemies"
        elif kind.startswith("ABILITY_INFO,"):
            fields = next(csv.reader([line]))
            if len(fields) > 3 and fields[3] in names and fields[2] not in effect_of and fields[2] not in LEFT_OUT:
                lacking[fields[2]] = (names[fields[3]], fields[3])
        elif kind.startswith("BEGIN_LOG,"):
            fields = next(csv.reader([line]))
            begin(next((field for field in fields if field.startswith("eso.")), ""))
    close(list(seen))
    return dict(runs), unknown


def _read(path: Path) -> tuple[dict[str, list[int]], Counter]:
    with open(path, encoding="utf-8", errors="replace") as handle:
        return read_log(handle)


def render(times: dict[str, float], generated: str, source: str) -> str:
    rows = ",\n".join(f"  {json.dumps(i)}: {times[i]:g}" for i in sorted(times, key=int))
    return ("{\n" + "".join(f" {json.dumps(key)}: {json.dumps(value)},\n" for key, value in (
        ("generated", generated), ("source", source), ("method", METHOD), ("count", len(times))))
        + f' "seconds": {{\n{rows}\n }}\n}}\n')


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dir", type=Path, help="the split folder (default: the app's setting)")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument("--out", type=Path, default=OUT_PATH)
    args = parser.parse_args(argv)
    from dedupe_splits import config_split_dir
    from generate_set_buffs import split_logs
    folder = args.dir or config_split_dir()
    if folder is None or not folder.is_dir():
        print(f"No split folder: {folder}", file=sys.stderr)
        return 1
    logs = sorted(split_logs(folder), key=lambda path: -path.stat().st_size)
    runs: dict[str, list[int]] = defaultdict(list)
    unknown: Counter = Counter()
    with Pool(args.workers) as pool:
        for found, lacking in pool.imap_unordered(_read, logs):
            for ability_id, some in found.items():
                runs[ability_id].extend(some)
            unknown.update(lacking)
    times = {i: seconds for i, some in runs.items() if (seconds := running_time(some)) is not None}
    if not times:
        print("No copies in those logs; not writing", file=sys.stderr)
        return 1
    effect_of = {i: effect.name for effect in EFFECTS for i in effect.ids} | NAMING
    for ability_id in sorted(times, key=lambda i: (effect_of[i], int(i))):
        print(f"{ability_id:>7} {effect_of[ability_id]:30} {times[ability_id]:7.1f} s  of {len(runs[ability_id])} copies")
    names = Counter(ability_id for ability_id, _name in unknown)
    lacking = [(i, name, lines) for (i, name), lines in unknown.most_common() if names[i] == 1]
    print("With an effect's name and not in the table:")
    for ability_id, name, lines in lacking:
        if lines >= FEW_LINES:
            print(f"{ability_id:>7} {name:30} {lines} lines")
    print(f"and {sum(lines < FEW_LINES for _id, _name, lines in lacking)} with fewer than {FEW_LINES} lines")
    args.out.write_text(render(times, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                               f"{len(logs)} split logs, {sum(map(len, runs.values()))} copies"), encoding="utf-8")
    print(f"Wrote {args.out}: {len(times)} ids")
    return 0


if __name__ == "__main__":
    sys.exit(main())
