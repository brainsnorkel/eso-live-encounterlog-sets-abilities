#!/usr/bin/env python3
"""
Trace the walls of the game's maps from the installed client, for the lines
the app draws a fight on, and make the flat grey pictures it lays under them:
data/maps/outlines.json and data/maps/shades/ (src/map_outlines.py reads both)
and, for this script only, data/client/map_art.json.

    python scripts/extract_map_outlines.py          new and changed maps
    python scripts/extract_map_outlines.py --all    every map, after a change to the tracer
    python scripts/extract_map_outlines.py --shade  every grey picture again, after a change to shade.py
    python scripts/extract_map_outlines.py --shade dungeons/some_map    a grey picture for a map without one

Design: map outlines (issue #416, from the study in #386). Every map in the
client is traced, so there is no list of maps to keep. A map is a square of
tiles, \\art\\maps\\<zone>\\<map>_<n>.dds in depot\\eso.mnf, and its name is the
texture path the log's MAP_CHANGED line gives. The client's file table has a
hash for every tile. map_art.json keeps them, one for a map, beside the kind
each map was traced as and a hash of the walls that came out, so a run after a
patch extracts and traces only what is new or changed, and a map whose walls
in outlines.json are not those map_art.json knows, after one of the two files
was put back alone, is traced again too. Measured on 2026-12-14: 6 s when
nothing is new, 90 s for a new trial of eight maps, 11 minutes for --all.

What was measured on the client of December 2026. It lists 2,484 maps. Five
lie past a gap of over 100,000 rows at the far end of the file table, where
the extractor cannot reach and crashes when asked to (FAR); two lack some of
their tiles. The other 2,477 have an outline, 31 of them without a wall.

An outline is never lost. It stays, and the map is named in the report, when
the map cannot be extracted, makes the tracer fail, comes back without a
wall, or has left the client. The next run asks for it again, and the script
exits 1, unless the map has left the client. If a map truly has no walls any
more, which its picture shows, or is not wanted any more, take its line out
of outlines.json and run again.

Which maps have a grey picture (map_tracer/shade.py, issue #438). Walls cost
next to nothing, so every map has them. The pictures are 6 KB each, so only
the maps where groups fight have one, 346 of them and 2 MB in all: the 318
such maps that the maintainer's logs had been on, and 28 those logs had not,
of Frostvault, The Cauldron and the side rooms of others. Those 28 were found
by reading all the names, so a room with an odd name may still lack one. Left
out on purpose are three whose picture in the client is its makers' working
copy: u40_tomehold_bundle6b of the Infinite Archive, in green and pink, and
coralcovemainmap001 and coralcovesecretmap001, with notes written on them;
Coral Aerie has maps of its own. The folder itself is the list. A map that is
there is made again when its tiles change, and every map that is new in the
client gets one: a patch adds a few dozen maps, most of them of its new
dungeons or its new trial. To drop one, delete its file.

Two lists are kept by hand:

- SORTED, below: the maps the tracer sorts wrongly. Floor plans and painted
  landscapes need different tracers, and about nine of the 2,477 get the
  wrong one (map_tracer.kind_of). Look through the sheets of pictures this
  script writes for a plan traced as a painted map or the other way round,
  give it a line, and run again: only the maps whose line was added, changed
  or taken out are traced.
- map_tracer/sheet_plans.txt: the 117 plans the bare parchment is made from
  (parchment.py), in a run that has a map to trace. The sorting needs the
  parchment, so it cannot choose them. They are the plans the study made its
  parchment from. The outlines are sensitive to it: with 48 of the 117
  instead, 28 of the 2,477 moved by a tenth of their length or more. So
  leave the list as it is. Should a patch change or take away some of its
  maps, --all may redraw a few maps that did not change.

Needs what extract_ability_icons.py needs, whose helpers this script uses,
and numpy, OpenCV and Pillow at the versions in requirements-maps.txt:

    pip install -r requirements-maps.txt

The same client and the same versions give the same file, byte for byte, so
the script stops at other versions when there is a map to trace. The tracer is
loaded only then. The tests run what is in
this module without it, without a client and without numpy. The game folder
is only read.
"""

import argparse
import hashlib
import importlib.metadata
import itertools
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "src")]

import extract_ability_icons as icons
from extract_ability_icons import log

from map_outlines import GRID

OUTLINES = ROOT / "data" / "maps" / "outlines.json"
ART = ROOT / "data" / "client" / "map_art.json"
SHADES = ROOT / "data" / "maps" / "shades"
PICTURES = ROOT / "build" / "map-outlines"
PINS = ROOT / "requirements-maps.txt"

# Maps the tracer sorts wrongly: the map's key, and the kind it is ("plan"
# for a floor plan on parchment, "painted" for a landscape)
SORTED = {
    "blackwood/u30_ashenforest_int_base": "plan",
    "clockwork/clockworkoutlawsrefuge_base": "plan",
    "dungeons/osscage_secret2map007": "plan",           # Ossein Cage
    "dungeons/u47hajxulsection3map": "plan",            # Naj-Caldeesh
}
SHEET_PLANS = (Path(__file__).resolve().parent / "map_tracer" / "sheet_plans.txt").read_text(encoding="utf-8").split()

TILE = re.compile(r"^\\art\\maps\\(.+)_(\d+)\.dds$")
FAR = 100_000               # rows between the maps the extractor can reach and those it cannot
GAP_BYTES = 10_000_000      # of unrelated files extracted along, rather than starting the extractor again
AT_ONCE = 6                 # extractors running side by side


# ---------------------------------------------------------------- the files --

def read(path: Path) -> tuple[dict, str]:
    """(the maps of one of the two files, its date), empty when there is no
    file yet."""
    if not path.is_file():
        return {}, ""
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["maps"], data.get("generated", "")


def write(path: Path, maps: dict, date: str = "") -> None:
    """Write one of the two files, a line for each map, sorted."""
    lines = [f"{json.dumps(key)}:{json.dumps(maps[key], separators=(',', ':'))}" for key in sorted(maps)]
    head = f'"generated":{json.dumps(date)},\n' if date else ""
    path.parent.mkdir(parents=True, exist_ok=True)
    half = path.with_suffix(".tmp")     # a run cut short here leaves the old file whole
    half.write_bytes(("{\n" + head + '"maps":{\n' + ",\n".join(lines) + "\n}}\n").encode())
    os.replace(half, path)


class Shades:
    """The grey pictures, a file for each map that has one."""

    def __init__(self, folder: Path):
        self.folder = folder

    def keys(self) -> list:
        return sorted(p.relative_to(self.folder).with_suffix("").as_posix() for p in self.folder.glob("*/*.webp"))

    def write(self, key: str, data: bytes) -> bool:
        """Whether the picture is new or different."""
        path = self.folder / f"{key}.webp"
        if path.is_file() and path.read_bytes() == data:
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        half = path.with_suffix(".tmp")
        half.write_bytes(data)
        os.replace(half, path)
        return True


# -------------------------------------------------------------- what changed --

class Report(NamedTuple):
    """What a run did, as lists of map keys; *failed* as (key, why)."""
    due: list
    changed: list
    same: list
    lost: list
    failed: list
    emptied: list
    gone: list
    shaded: list

    def stale(self, lines) -> list:
        """The maps whose outline may be out of date: they could not be
        extracted, or traced, and have one."""
        return [key for key in (*self.lost, *(key for key, _why in self.failed), *self.emptied) if key in lines]


def mark(tiles: str, kind: str, walls: list, by_table: bool) -> list:
    """What map_art.json keeps of a map: the hash of its tiles, the kind it
    was traced as, a hash of its walls, and "table" when SORTED settled the kind."""
    digest = hashlib.sha1(json.dumps(walls).encode()).hexdigest()[:8]
    return [tiles, kind, digest] + ["table"] * by_table


def due(client: dict, lines: dict, art: dict, table: dict) -> list:
    """The maps of the client to trace: those without a mark that says their
    walls were made from these tiles, and by the line SORTED has for them."""
    def settled(key):
        return (key in lines and key in art
                and art[key] == mark(client[key], table.get(key, art[key][1]), lines[key], key in table))
    return sorted(key for key in client if not settled(key))


def refresh(client, lines, art, trace, shades, everything=False, table=None, show=None, also=()) -> Report:
    """Bring *lines* (key: walls), *art* (key: mark) and *shades* (Shades) up
    to date with *client* (key: hash of the tiles). *also*: maps to do whatever
    their marks say, and to give a grey picture.

    trace(keys, shaded) yields (key, kind, walls or None, why not, picture, grey
    picture or None) for the maps it could extract, *shaded* the keys that want
    a grey one. show(key, kind, picture, walls before, walls now, grey picture)
    is called for each map whose outline or grey picture is new or different,
    and for a map that came back without a wall: somebody has to judge whether
    it has none."""
    table = SORTED if table is None else table
    todo = sorted(client) if everything else sorted({*due(client, lines, art, table), *also})
    report = Report(todo, [], [], [], [], [], sorted(set(lines) - set(client)), [])
    # a line taken out by hand leaves its mark in art, so that map is not new;
    # nor is any map when there is no table yet
    new = {key for key in todo if lines and key not in lines and key not in art}
    shaded = {*shades.keys(), *also, *new} & set(todo)
    asked = set()
    for key, kind, walls, why, picture, grey in trace(todo, shaded) if todo else ():
        asked.add(key)
        before = lines.get(key)
        if walls is None:
            report.failed.append((key, why))
        elif before and not walls:      # more likely the tracer's fault than the game's
            report.emptied.append(key)
            if show:
                show(key, kind, picture, before, walls, grey)
        else:
            (report.same if walls == before else report.changed).append(key)
            if grey is not None and shades.write(key, grey):
                report.shaded.append(key)
            if show and (walls != before or key in report.shaded[-1:]):
                show(key, kind, picture, before, walls, grey)
            lines[key] = walls
            art[key] = mark(client[key], kind, walls, key in table)
    report.lost.extend(key for key in todo if key not in asked)
    again = {*report.lost, *(key for key, _why in report.failed), *report.emptied}
    for key in again & set(art):    # ask again at the next run, also when the tiles are the same (--all)
        art[key] = ["", *art[key][1:]]
    for key in set(art) - set(lines) - again:       # its line was taken out by hand
        del art[key]
    return report


def tell(report: Report, client: dict, lines: dict, incomplete=(), table=None) -> None:
    """Print the report."""
    table = SORTED if table is None else table

    def kept(key):
        return "kept its old outline" if key in lines else "has none"
    log(f"{len(client):,} maps in the client, {len(report.due):,} to trace: "
        f"{len(report.changed):,} outlines new or different, {len(report.same):,} the same, "
        f"{len(report.shaded):,} grey pictures new or different")
    for what, keys in (
            ("could not be extracted and kept their old outline", [k for k in report.lost if k in lines]),
            ("could not be extracted and have none", [k for k in report.lost if k not in lines]),
            ("lack some of their tiles", [f"{k} ({kept(k)})" for k in incomplete]),
            ("made the tracer fail", [f"{k} ({kept(k)}): {why}" for k, why in report.failed]),
            ("came back without a wall and kept their old outline", report.emptied),
            ("are no longer in the client and kept their outline",
             [k for k in report.gone if k not in incomplete]),
            ("have a line in SORTED and are not in the client", [k for k in sorted(table) if k not in client])):
        if keys:
            log(f"{len(keys)} {what}:")
            for key in keys:
                log(f"  {key}")


# --------------------------------------------------------------- the client --

def check_versions() -> None:
    """Stop unless the tracer's packages are the pinned ones: another version
    may draw a line a little differently, and nobody would notice until a
    later --all changed the map back."""
    odd = []
    for name, pinned in re.findall(r"^([\w-]+)==(\S+)", PINS.read_text(encoding="utf-8"), re.MULTILINE):
        try:
            found = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            found = "not installed"
        if found != pinned:
            odd.append(f"{name} {pinned} ({found})")
    if odd:
        sys.exit(f"the tracer wants {', '.join(odd)}: pip install -r {PINS.name}")


class Client:
    """The maps of the installed game: prints is {key: hash of its tiles},
    incomplete the maps that lack some of their tiles."""

    def __init__(self, exe: Path, mnf: Path, temp: Path):
        self.exe, self.mnf, self.temp = exe, mnf, temp
        self.rows = icons.dump_file_table(exe, mnf, temp)
        hashes = {}
        with open(temp / "mnf.txt", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                cells = line.split(",", 11)
                if len(cells) == 12 and "maps" in cells[11].lower():
                    hashes[cells[0].strip()] = cells[6].strip() + cells[4].strip()     # content hash and size
        maps = {}
        for place, (index, _size, name) in enumerate(self.rows):
            tile = TILE.match(name.lower())
            if tile:
                maps.setdefault(tile.group(1).replace("\\", "/"), []).append(
                    (int(tile.group(2)), place, hashes[str(index)]))
        whole = {key: sorted(tiles) for key, tiles in maps.items() if self.is_whole(tiles)}
        self.incomplete = sorted(set(maps) - set(whole))
        self.tiles = {key: [place for _n, place, _hash in tiles] for key, tiles in whole.items()}
        self.prints = {key: hashlib.sha1("".join(t[2] for t in tiles).encode()).hexdigest()[:12]
                       for key, tiles in whole.items()}
        places = sorted(place for tiles in self.tiles.values() for place in tiles)
        self.last = next((a for a, b in itertools.pairwise(places) if b - a > FAR), places[-1] if places else 0)

    @staticmethod
    def is_whole(tiles) -> bool:
        return (math.isqrt(len(tiles)) ** 2 == len(tiles)
                and sorted(n for n, _place, _hash in tiles) == list(range(len(tiles))))

    def in_reach(self, keys) -> list:
        """Those of the keys whose tiles the extractor can fetch."""
        return [key for key in keys if key in self.tiles and max(self.tiles[key]) <= self.last]

    def extract(self, keys) -> dict:
        """{key: its tiles as files, in order} of the maps that came out."""
        keys = self.in_reach(keys)
        places = sorted({place for key in keys for place in self.tiles[key]})
        if not places:
            return {}
        offset = icons.calibrate_offset(self.exe, self.mnf, self.temp,
                                        self.rows[places[0]][0], self.rows[places[-1]][0])

        def fetch(numbered):
            """One range, in a folder of its own: each extractor writes a log beside its files."""
            number, (first, last) = numbered
            folder = self.temp / f"x{number}"
            folder.mkdir()
            icons.run_extractor(self.exe, [str(self.mnf), str(folder) + os.sep, "-s", str(first + offset),
                                           "-e", str(last + offset)], folder, timeout=3600)
            return icons.numbered_outputs(folder)
        made = {}
        # most of a short range's time is the extractor reading the file table again
        with ThreadPoolExecutor(AT_ONCE) as pool:
            for files in pool.map(fetch, enumerate(icons.merge_ranges(self.rows, places, GAP_BYTES))):
                made.update(files)
        files = {key: [made.get(self.rows[place][0]) for place in self.tiles[key]] for key in keys}
        return {key: tiles for key, tiles in files.items() if None not in tiles}

    def trace(self, keys, shaded=(), tracer="map_tracer", table=None, workers=None):
        """The results refresh() wants, map by map."""
        table = SORTED if table is None else table
        keys = self.in_reach(keys)
        if not keys:        # then the parchment is not needed either
            return
        check_versions()
        start = time.time()
        files = self.extract(set(keys) | set(SHEET_PLANS))
        jobs = [(key, table.get(key), files[key], GRID, key in shaded) for key in keys if key in files]
        log(f"extracted {len(files):,} maps in {time.time() - start:.0f} s")
        if not jobs:
            return
        missing = [key for key in SHEET_PLANS if key not in files]
        if len(missing) > len(SHEET_PLANS) / 2:
            sys.exit(f"{len(missing)} of the {len(SHEET_PLANS)} maps in sheet_plans.txt are not in the client: "
                     f"give sheet_plans.txt floor plans that are")
        if missing:
            log(f"WARNING: the parchment is made without {', '.join(missing)}")
        from map_tracer import job
        start = time.time()
        sheet = job.sheet_from([files[key] for key in SHEET_PLANS if key in files])
        log(f"made the parchment in {time.time() - start:.0f} s")
        start = time.time()
        with ProcessPoolExecutor(workers or min(12, os.cpu_count() or 1),
                                 initializer=job.start, initargs=(sheet, tracer)) as pool:
            yield from pool.map(job.outline, jobs, chunksize=4)
        log(f"traced {len(jobs):,} maps in {time.time() - start:.0f} s")


class Pictures:
    """The sheets of pictures, in a folder of their own for each run. Their
    module is loaded with the first one."""

    def __init__(self, folder: Path):
        self.folder, self.sheets = folder, None

    def show(self, key, kind, picture, before, now, grey=None):
        from map_tracer import job
        if self.sheets is None:
            self.sheets = job.Sheets(self.folder, GRID)
        what = ("new" if before is None else "NO WALLS FOUND, the old outline is kept" if before and not now
                else "same walls" if now == before else "changed")
        self.sheets.add(f"{key}  ({kind}, {what})", picture, before, now, grey)

    def close(self):
        if self.sheets:
            self.sheets.close()
            log(f"pictures of what changed (the art, before, now): {len(self.sheets.pages)} in {self.folder}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--all", action="store_true", help="trace every map, after a change to the tracer")
    parser.add_argument("--shade", nargs="*", metavar="MAP",
                        help="make the grey pictures of these maps, or with no name every one again")
    parser.add_argument("--eso-dir", default="", help="ESO install folder (contains depot\\eso.mnf)")
    parser.add_argument("--extractor", default="", help="path to EsoExtractData.exe")
    args = parser.parse_args(argv)
    start = time.time()
    exe, mnf = icons.find_extractor(args.extractor), icons.find_eso_dir(args.eso_dir) / "depot" / "eso.mnf"
    (lines, date), (art, _) = read(OUTLINES), read(ART)
    shades = Shades(SHADES)
    temp = Path(tempfile.mkdtemp(prefix="eso-maps-"))
    try:
        client = Client(exe, mnf, temp)
        if not client.prints:
            sys.exit("no maps in the file table; is this the live eso.mnf?")
        also = shades.keys() if args.shade == [] else [key.lower() for key in args.shade or ()]
        odd = [key for key in args.shade or () if key.lower() not in client.prints]
        if odd:
            sys.exit(f"not a whole map in the client: {', '.join(odd)}")
        pictures = Pictures(PICTURES / datetime.now().astimezone().strftime("%Y-%m-%d-%H%M%S"))
        report = refresh(client.prints, lines, art, client.trace, shades, args.all, show=pictures.show,
                         also=[key for key in also if key in client.prints])
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    # the date is the outlines', not the run's: stamp_data_version.py copies it
    write(OUTLINES, lines, datetime.now().astimezone().strftime("%Y-%m-%d")
          if report.changed or report.shaded else date)
    write(ART, art)
    pictures.close()
    tell(report, client.prints, lines, client.incomplete)
    log(f"{time.time() - start:.0f} s in all")
    return 1 if report.failed or report.stale(lines) else 0


if __name__ == "__main__":
    sys.exit(main())
