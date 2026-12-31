#!/usr/bin/env python3
"""
Draw the rooms of the trial bosses from the installed game's 3D models, for
the ground of a replayed fight: data/maps/rooms.json and the two pictures of
each room in data/maps/rooms/ (src/map_rooms.py reads them, and says what a
row is).

    python scripts/extract_boss_rooms.py --places D:/esologs/splits
                                                    where players stood, from these logs
    python scripts/extract_boss_rooms.py            every room
    python scripts/extract_boss_rooms.py sunspire-lokkestiiz kynes-aegis-vrol
                                                    these rooms
    python scripts/extract_boss_rooms.py --look build/look sunspire-lokkestiiz
                                                    try-outs beside the app's

Design: pictures made here, not models in the app (issue #562). A room is one
to four hundred thousand triangles, and reading them takes two libraries that
come with UESP's extractor and are not ours to pass on. So the maintainer's
machine draws each room once from above and once in the tilt of the isometric
view, as flat pictures of 40 to 270 KB, and the app only lays them under the
marks. Reading the player's own game files instead is a study of its own
(#563).

ZeniMax Media Inc. and its licensors own the models and what is drawn from
them. The README says so and links the game's terms, and none of the models
is in the app or in this repository.

How a room is made. The parts are in scripts/boss_rooms/, each with its
reasons:

- places.py reads where players stood in the boss fights of the logs, which
  is all that is known of what is floor. It keeps no name and no handle. The
  file it writes stays in build/.
- client.py reads the surfaces about the room from the game's files, granny.py
  the models among them, and skins.py what all of them look like.
- ground.py finds the floor from those places, and leaves out the models that
  players walk through.
- picture.py draws what is left, flattened to the plane of the marks and with
  nothing that would hide the fight.

A new room gets a line in boss_rooms/rooms.py: the square it is in, which holds
the whole room and not only where the fight was, and the height of its floor.
One on the way to a boss or out, where none is hit, also asks for the whole
combat's places (Room.whole). The places say which of the log's maps show a
room, so one in whose square no fight has enough fails, and is not drawn: the app would
never show it, and nothing would say why. A places file written before #653 has
no place from before the boss or after, so such a room fails with it too
(rooms.py says which were drawn from which).

After a patch, run the rooms it changed again and look at the pictures. The
report says for each room how many of the places lie on its floor, and how
many of those in the square lie on the floor of the picture. Under 95%
something is wrong: the height, or a second floor the group climbs to.

Needs what extract_ability_icons.py needs, whose helpers this script uses, and
numpy, OpenCV and Pillow at the versions in requirements-maps.txt. Most rooms
take one to four minutes and 3 to 5 GB of memory, the widest over ten minutes
and 10 GB, nearly all of it to find the floor. With more at a time than the
memory holds, all take many times as long. The game folder is only read.
"""

import argparse
import collections
import json
import os
import pickle
import shutil
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "src")]

import extract_ability_icons as icons
from boss_rooms.rooms import ROOMS
from extract_ability_icons import log
from extract_map_outlines import check_versions

import map_world

TABLE = ROOT / "data" / "maps" / "rooms.json"
PLACES = ROOT / "build" / "boss-rooms" / "places.pkl"
GOOD = 0.95         # of the places on the floor, or the report says so
STAIRS = 1300       # cm to each side of the middle of a way to the next floor


def on_maps(room, maps) -> dict:
    """{map id: the room's square on it, in shares of the map}. The *maps* are
    those the places in the square lie on, of the fights that have enough of
    them there (places.of_room). Without one there is no map, and the app
    would never show the room."""
    if not maps:
        raise ValueError(f"no fight of {PLACES.name} has the places in its square that places.of_room asks for, so no map is "
                         "known to show it. Read its logs with --places, which writes that file anew for every room. If no "
                         "boss is fought there, give the room the whole combat's places (whole): a file from before #653 "
                         "has none of those")
    return {str(map_id): square(room, map_id, (room.middle[0], room.middle[2]), room.half) for map_id in sorted(maps)}


def square(room, map_id: int, middle: tuple, half: float) -> list:
    ends = [map_world.place(room.zone, map_id, middle[0] + way * half, room.middle[1], middle[1] + way * half)
            for way in (-1, 1)]
    if None in ends:
        raise ValueError(f"the client's tables do not place map {map_id} of zone {room.zone}")
    (x0, y0), (x1, y1) = ends
    return [round(value, 6) for value in (x0, x1, y0, y1)]


def ways_to(room, rooms) -> tuple[int, tuple]:
    """(which floor of its room this is, 0 the first; the stairs of all of
    them in the order the group takes them)."""
    floors = [room]
    while below := next((other for other in rooms if other.next == floors[0].key), None):
        floors.insert(0, below)
    here = len(floors) - 1
    while floors[-1].next:
        floors.append(next(other for other in rooms if other.key == floors[-1].next))
    return here, tuple(floor.way for floor in floors if floor.way)


def row(room, maps, tilted: list) -> dict:
    """What rooms.json has of a room."""
    made = {"maps": on_maps(room, maps), "tilted": tilted}
    if room.next:
        made["next"] = [room.next, {str(map_id): square(room, map_id, room.way, STAIRS) for map_id in sorted(maps)}]
    if room.path:
        made["path"] = room.path
    return made


def make(key: str, where: tuple) -> tuple:
    """(key, its row, {file name: bytes}, what the report says) of one room,
    in a process of its own. *where*: the depot, the extractor's folder and
    the file table."""
    import numpy as np
    from boss_rooms import client, ground, picture, places, skins
    start = time.time()
    room = next(room for room in ROOMS if room.key == key)
    with open(PLACES, "rb") as handle:
        pulls = pickle.load(handle)     # written by this script on this machine
    floor, ways = ways_to(room, ROOMS)
    margin = picture.MARGIN if room.path else 0
    wide = room._replace(half=room.half + margin)
    here, maps = places.of_room(pulls, room, floor, ways)
    on_maps(room, maps)     # fails now if it will, and not after the minutes of drawing
    stood, _maps = places.of_room(pulls, wide, floor, ways)
    game = client.Client(*where, {room.world})
    found, without = ground.settle(game, wide, stood)
    dressed = game.dressed(room.world, room.middle, wide.half, 6000, 3000, without, room.land)
    game.forget()
    sight = picture.PASSED if room.path or room.open else picture.IN_SIGHT
    drawn = picture.pictures(dressed, skins.Skins(game, room.world, room.middle), found, room.half, margin, sight, room.tone,
                             room.water)
    files = {f"{key}-{'tilted' if tilted else 'flat'}.webp": made.data for tilted, made in drawn.items()}
    share = found.share(slice(len(stood)))
    seen = picture.floor_seen(drawn[False].floor, here[:, :2] - np.array(room.middle)[[0, 2]], room.half)
    says = (f"{key}: {share:.1%} of {len(stood):,} places on the floor, {seen:.1%} in the picture"
            + ("" if min(share, seen) >= GOOD else "  <-- LOOK AT IT")
            + (f", {len(without)} models left out" if without else "")
            + (f", further floors at {', '.join(f'{level / 100:+.1f} m' for level in found.levels)}" if found.levels else "")
            + f", tone {' and '.join('({:.0f}, {:.0f})'.format(*made.tone) for made in drawn.values())}"
            + f", {' and '.join(f'{len(data) // 1024} KB' for data in files.values())}, {time.time() - start:.0f} s")
    return key, row(room, maps, drawn[True].shape), files, says


def write(table: Path, rows: dict, files: dict) -> None:
    """Put rooms into the table and their pictures beside it."""
    folder = table.with_suffix("")
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (folder / name).write_bytes(data)
    have = json.loads(table.read_text(encoding="utf-8")) if table.is_file() else {}
    have.update(rows)
    lines = [f"{json.dumps(key)}: {json.dumps(have[key])}" for key in sorted(have)]
    half = table.with_suffix(".tmp")        # a run cut short here leaves the old file whole
    half.write_bytes(("{\n" + ",\n".join(lines) + "\n}\n").encode())
    os.replace(half, table)


def drop_the_rest(table: Path) -> list:
    """Take out the rooms that have no line in rooms.py any more, and their
    pictures."""
    known = {room.key for room in ROOMS}
    have = json.loads(table.read_text(encoding="utf-8"))
    gone = sorted(set(have) - known)
    if gone:
        table.write_bytes(b"{}")
        write(table, {key: have[key] for key in have if key in known}, {})
    for path in table.with_suffix("").glob("*.webp"):
        if path.stem.rsplit("-", 1)[0] not in known:
            path.unlink()
    return gone


def read_places(folder: Path, jobs: int) -> None:
    """The places of every log in a folder, into PLACES."""
    from boss_rooms import places
    logs = sorted(folder.glob("*.log"))
    if not logs:
        sys.exit(f"no logs in {folder}")
    pulls = collections.defaultdict(list)
    with ProcessPoolExecutor(jobs) as pool:
        for found in pool.map(places.read, logs):
            for zone, boss, pull in found:
                pulls[zone, boss].append(pull)
    PLACES.parent.mkdir(parents=True, exist_ok=True)
    with open(PLACES, "wb") as handle:
        pickle.dump(dict(pulls), handle)
    fights = {(pull.log, pull.number) for found in pulls.values() for pull in found}    # a fight is kept once for each map
    log(f"{len(fights):,} fights with {len(pulls)} bosses from {len(logs)} logs: {PLACES}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rooms", nargs="*", metavar="ROOM", help="only these rooms, by their key in boss_rooms/rooms.py")
    parser.add_argument("--places", type=Path, metavar="FOLDER", help="read where players stood from the logs in FOLDER")
    parser.add_argument("--look", type=Path, metavar="FOLDER", help="write to FOLDER instead of the app's data")
    parser.add_argument("--jobs", type=int, default=2, help="rooms at a time (2); each takes 2 to 10 GB")
    parser.add_argument("--eso-dir", default="", help="ESO install folder (contains depot\\eso.mnf)")
    parser.add_argument("--extractor", default="", help="path to EsoExtractData.exe")
    args = parser.parse_args(argv)
    known = [room.key for room in ROOMS]
    odd = [key for key in args.rooms if key not in known]
    if odd:
        sys.exit(f"no such room: {', '.join(odd)}. There are:\n  " + "\n  ".join(known))
    if args.places:
        read_places(args.places, args.jobs)
        return 0
    if not PLACES.is_file():
        sys.exit("where players stood is not known yet: run with --places and the folder of the logs first")
    check_versions()
    exe, mnf = icons.find_extractor(args.extractor), icons.find_eso_dir(args.eso_dir) / "depot" / "eso.mnf"
    table = args.look / "rooms.json" if args.look else TABLE
    temp = Path(tempfile.mkdtemp(prefix="eso-rooms-"))
    failed = 0
    try:
        icons.dump_file_table(exe, mnf, temp)
        where = mnf.parent, exe.parent, temp / "mnf.txt"
        with ProcessPoolExecutor(args.jobs) as pool:
            for key, work in [(key, pool.submit(make, key, where)) for key in args.rooms or known]:
                try:
                    _key, its_row, files, says = work.result()
                except Exception as error:  # noqa: BLE001 - the other rooms go on
                    failed += 1
                    log(f"{key}: FAILED, {error!r}")
                    continue
                write(table, {key: its_row}, files)
                log(says)
        if not args.look and not args.rooms and not failed:
            for key in drop_the_rest(table):
                log(f"{key}: taken out, it has no line in rooms.py")
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
