#!/usr/bin/env python3
"""What the app's hand-written tables do not know of the marker addons
installed here: a local tool, run when one of the four addons has been
updated, and with the patch-day list.

    python -X utf8 scripts/check_addon_markers.py [--addons DIR]

The Fight replay draws the markers of Elms Markers, M0R Markers,
Breadcrumbs and Crutch Alerts (src/addon_markers.py, src/crutch_markers.py).
What a marker is comes from the installed addon and the files it saves, and
what the app makes of it from tables written by hand, each for one version
of its addon. This says where the installed addons have moved on:

- every addon: the version it gives, against the version the reader's
  docstring names (decode_elms, decode_m0r, decode_breadcrumbs and the
  module crutch_markers). The version is the manifest's "## Version" line.
  Breadcrumbs' manifest has none, so where there is none it is the first
  ``version = "..."`` in the Lua files the manifest lists;
- Elms Markers: the icon numbers its own table names past
  addon_markers.ELMS_ICONS, which the app draws as the addon's picture, or
  as a plain circle when that cannot be read, and the numbers up to it that
  the table names no more;
- M0R Markers: the same for its texture numbers and M0R_TEXTURES;
- Crutch Alerts: the sets with no rule (crutch_markers.unknown_sets), which
  the app does not show, the sets of SETS and LEFT_OUT that are not read
  from the addon any more (crutch_markers.missing_sets), the zones whose
  hard mode is told by a boss health that none of its files has any more
  (missing_healths), and the settings whose default is another
  (changed_defaults). Also whether its tables
  read at all, and whether its defaults were found: changed_defaults
  gives none for a file it cannot find them in.

With no --addons the game's AddOns folder is found as the app finds it
(addon_markers.places): the folder of the app's settings, the one beside
its log, then Documents. --addons names it instead, as Settings would.
Nothing is written, nothing of an addon is run, and the saved variables
are not read: a character's markers have no part in this.

The numbers of a table are asked of the app's own readers. Strings that
between them have a marker for every number from 1 to 9,999, the most a key
of the table is read with, go through decode_elms or decode_m0r, and a
number is the table's when its marker comes back with a picture or, past
the numbers the app knows, with a shape at all. So what is listed is what
the replay would draw, and no second reader of the addon's Lua can drift
from the first.

An addon that is not installed is said to be, and is not a failure: the
maintainer has three of the four. The exit status is 1 when a version is
another or cannot be read, when a set, a default or a number is not what
the tables have, when a table of an installed addon was not read, and when
none of the four is installed; else 0. What to do then is in the line: look
at the reader named, bring its table up to date, and name the new version
in its docstring.

What it cannot see: an icon of a group of Crutch Alerts that reads no
more while the group has others that do (the count of places falls only if
the group is shown at the defaults and at veteran without hard mode, and
nothing else says so), a new set kept anywhere but in that addon's two
tables of icons, a change in what an icon number shows, and a change in how
an addon saves. For those the version is the only sign.

Run 2026-12-28 on the maintainer's AddOns folder: Elms Markers 3.1.0, its
table naming the 71 numbers and no other; Breadcrumbs 1.11, from its Lua;
Crutch Alerts 2.30.0, no set without a rule, each of the 79 names of SETS
(71) and LEFT_OUT (8) read from it, the 30 defaults as written, 57 places
in 6 of the 7 zones at those defaults; M0R Markers not installed. Exit
status 0, in 0.3 to 0.5 s; the same the day after, 0.5 s with the two boss
healths looked for in the 84 files, both there. On a scratch copy of that Crutch Alerts with
the first table of its icons under another name, 60 of the 79 are listed
as not read and 39 places are left; with the second, 16 and 21; with
EnableTripletsCircle under another name, the one set and 56. The status
is 1 each time, and was 0 before missing_sets. M0R Markers 2.2.3 as
downloaded, in a scratch AddOns folder: its table names the 21 numbers
and no other, status 0; with a 22nd texture added to that copy's list and
2.3.0 written in its manifest, both are listed and the status is 1.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import addon_folder
import addon_markers
import crutch_markers
import player_icon_book
from addon_markers import BREADCRUMBS, CRUTCH, ELMS, M0R

HIGHEST = 9_999     # the highest number asked for: a key of an addon's table is read with four digits at most
CHUNK = 4_000       # the markers of one string: under addon_markers.MAX_MARKERS and MAX_STRING
MAX_FILE = 2 * 1024 * 1024  # the longest manifest or Lua file a version is looked for in
MAX_LISTED = 64     # the Lua files of one addon it is looked for in
LISTED = 12         # the numbers or names one line lists before it says how many more

# Where each addon's reader says which version it was written for, and what
# to look at when the installed one is another
READERS = {
    ELMS: ("addon_markers.decode_elms", "ELMS_ICONS and _ELMS_LOOKS, what each picture shows"),
    M0R: ("addon_markers.decode_m0r", "the string's form, M0R_TEXTURES and _M0R_SHAPES"),
    BREADCRUMBS: ("addon_markers.decode_breadcrumbs", "the saved lines and the share string"),
    CRUTCH: ("crutch_markers", ("SETS and HARD_MODE_HEALTH, from the addon's zone files (a set's size from its "
                                "icons/WorldIcons.lua), and DEFAULTS, from its main/CrutchAlerts.lua")),
}
# The numbers the app knows of each table, and the table's name in the addon
TABLES = {
    ELMS: (addon_markers.ELMS_ICONS, "ELMS_ICONS", "icon", "ElmsMarkers.iconData"),
    M0R: (addon_markers.M0R_TEXTURES, "M0R_TEXTURES", "texture", "MM.builtInTextureList"),
}

_WRITTEN_FOR = re.compile(r"[Vv]ersion\s+([0-9]+(?:\.[0-9]+)+)")
_MANIFEST_VERSION = re.compile(r"^\s*##\s*Version\s*:\s*(\S.*?)\s*$", re.IGNORECASE | re.MULTILINE)
_LUA_VERSION = re.compile(r'^\s*(?:[A-Za-z_][A-Za-z0-9_.]*\.)?version\s*=\s*"([0-9][0-9A-Za-z.\-]{0,30})"',
                          re.MULTILINE)


class Looked(NamedTuple):
    """What was found of one addon: whether it is installed, and the
    report's lines about it, each with whether it says something the
    app's tables do not have. Any such line makes the exit status 1."""
    source: str
    installed: bool
    lines: tuple = ()

    @property
    def unknown(self) -> int:
        return sum(1 for _text, unknown in self.lines if unknown)


# ----------------------------------------------------------- the versions --

def written_for(source: str) -> str:
    """The version of its addon a reader's docstring names: the first
    'version 1.2.3' in it. '' when it names none, which a test rules out."""
    doc = (crutch_markers.__doc__ if source == CRUTCH else
           {ELMS: addon_markers.decode_elms, M0R: addon_markers.decode_m0r,
            BREADCRUMBS: addon_markers.decode_breadcrumbs}[source].__doc__)
    found = _WRITTEN_FOR.search(doc or "")
    return found.group(1) if found else ""


def installed_version(folder: Path) -> tuple | None:
    """(the version, where it was read: 'manifest' or 'Lua') of the addon
    in *folder*; ('', '') when it names none, None when no addon is
    installed there."""
    manifest = addon_folder.manifest_of(folder)
    if manifest is None:
        return None
    text = _text(manifest)
    found = _MANIFEST_VERSION.search(text)
    if found:
        return found.group(1), "manifest"
    for path in _listed(folder, text):
        found = _LUA_VERSION.search(_text(path))
        if found:
            return found.group(1), "Lua"
    return "", ""


def _listed(folder: Path, manifest: str) -> list:
    """The Lua files a manifest lists, as the game loads them: a line that
    ends in .lua and is no comment, without those that leave the folder."""
    files = []
    for line in manifest.lstrip("\ufeff").splitlines():
        line = line.strip()
        if line.lower().endswith(".lua") and line[0] not in ";#" and "$" not in line:
            path = player_icon_book.inside(folder, line)
            if path is not None:
                files.append(path)
    return files[:MAX_LISTED]


def _text(path: Path) -> str:
    """A file's text, '' for one that is not there, cannot be read or is
    longer than MAX_FILE."""
    try:
        if not path.is_file() or path.stat().st_size > MAX_FILE:
            return ""
        return path.read_bytes().decode("utf-8", errors="replace")
    except (OSError, ValueError):
        return ""


def _version_line(source: str, version: tuple) -> tuple:
    """(the line about an installed addon's version, whether it is another
    than the reader was written for)."""
    name, (reader, look_at) = addon_markers.SOURCE_NAMES[source], READERS[source]
    written, (installed, where) = written_for(source), version
    if not installed:
        return (f"{name}: installed, and neither its manifest nor its Lua names a version; "
                f"{reader} was written for {written}"), True
    said = f"{name} {installed}" + ("" if where == "manifest" else ", from its Lua (the manifest names none)")
    if installed == written:
        return f"{said}: the version {reader} was written for", False
    return (f"{said}: {reader} was written for {written}. Look at {look_at}, "
            "then name the new version in the docstring"), True


# -------------------------------------------- the numbers a table names --

def named_numbers(source: str, addons: Path) -> set:
    """The icon numbers (ELMS) or texture numbers (M0R) from 1 to HIGHEST
    that the installed addon's table names, as the app's reader has them
    (the module says how); an empty set when the table was not read."""
    limit = TABLES[source][0]
    named = set()
    for first in range(1, HIGHEST + 1, CHUNK):
        numbers = list(range(first, min(first + CHUNK, HIGHEST + 1)))
        if source == ELMS:
            # A marker for each number, at x = the number
            text = "".join(f"/1//{number},0,0,{number}/" for number in numbers)
            found = [(int(marker.x), marker) for marker in addon_markers.decode_elms(text, addons)]
        else:
            # A marker for each number, the n-th at x = n, with the texture ^number
            textures = ";".join(f"^{number}:{at}" for at, number in enumerate(numbers, 1))
            places = ",".join(f"{at:x}:0:0:" for at in range(1, len(numbers) + 1))
            markers = addon_markers.decode_m0r(f"<1]0]0:0:0]]]]]{textures}]{places}>", addons)
            found = [(numbers[int(marker.x) - 1], marker) for marker in markers
                     if marker.picture or marker.shape != addon_markers.NONE]
        named.update(number for number, marker in found if marker.picture or number > limit)
    return named


def _spans(numbers) -> str:
    """Numbers as text, runs joined: '1 to 71, 80', and no more than
    LISTED of them."""
    runs = []
    for number in sorted(numbers):
        if runs and number == runs[-1][1] + 1:
            runs[-1][1] = number
        else:
            runs.append([number, number])
    texts = [str(first) if first == last else f"{first} to {last}" for first, last in runs]
    return _some(texts)


def _some(texts) -> str:
    texts = list(texts)
    more = len(texts) - LISTED
    return ", ".join(texts[:LISTED]) + (f" and {more:,} more" if more > 0 else "")


def _table_lines(source: str, addons: Path) -> list:
    """The lines about the numbers of an installed addon's table, each
    with whether it says something the app does not know."""
    limit, constant, what, table = TABLES[source]
    named = named_numbers(source, addons)
    known = set(range(1, limit + 1))
    if not named & known:
        return [_unknown(f"  its table of {what}s was not read: {table} is not in its Lua as addon_markers ",
                         "looks for it, or names no picture")]
    lines = []
    past, gone = named - known, known - named
    if past:
        lines.append(_unknown(f"  {what} numbers past addon_markers.{constant} ({limit}) in its table, ",
                              f"{len(past):,}: {_spans(past)}. The replay draws the addon's picture for such a ",
                              "marker, or a plain circle when that cannot be read"))
    if gone:
        lines.append(_unknown(f"  {what} numbers of the {limit} the app knows that are not in its table, or have ",
                              f"no picture there, {len(gone):,}: {_spans(gone)}"))
    if not lines:
        lines.append(_known(f"  its table names the {limit} {what} numbers the app knows, 1 to {limit}, and no other"))
    return lines


def _known(*parts: str) -> tuple:
    """A line of the report that says what is as the app's tables have it."""
    return "".join(parts), False


def _unknown(*parts: str) -> tuple:
    """A line that says what is not: each makes the exit status 1."""
    return "".join(parts), True


# ----------------------------------------------------------- Crutch Alerts --

def _crutch_lines(addons: Path) -> list:
    """The lines about the installed Crutch Alerts, its tables, its sets
    and its defaults, each with whether it says something the app does
    not know. Read without the saved variables, so as the addon is for a
    setting nobody changed."""
    places = addon_markers.Places(addons, None)
    nobody = addon_markers.Logger()
    read = {zone: crutch_markers.read(places, zone, nobody) for zone in sorted(crutch_markers.ZONES)}
    if any(found.why in (addon_markers.UNREADABLE, addon_markers.NO_FILE) for found in read.values()):
        return [_unknown("  its tables of places were not read: icons/WorldIcons.lua is not listed in its ",
                         "manifest, or its two tables are not what crutch_markers reads")]
    count = sum(len(found.markers) for found in read.values())
    zones = sum(1 for found in read.values() if found.markers)
    lines = [_known(f"  {count:,} places in {zones} of the {len(read)} zones the rules name, at the addon's ",
                    "defaults and at veteran difficulty")]
    sets = crutch_markers.unknown_sets(places)
    if sets:
        lines.append(_unknown("  sets with no rule in crutch_markers.SETS, which the replay does not show, ",
                              f"{len(sets):,}: {_some(sets)}"))
    else:
        lines.append(_known(f"  no set without a rule: SETS has {len(crutch_markers.SETS)} and LEFT_OUT ",
                            f"{len(crutch_markers.LEFT_OUT)}"))
    missing = crutch_markers.missing_sets(places)
    if missing:
        lines.append(_unknown("  sets of SETS and LEFT_OUT that were not read from the addon, which the replay shows ",
                              f"no more, {len(missing):,}: {_some(missing)}. The addon has dropped them, or the ",
                              "table or the function they are read from has another name"))
    else:
        lines.append(_known("  every one of those sets was read from the addon"))
    moved = crutch_markers.missing_healths(places)
    if moved:
        lines.append(_unknown("  boss healths of crutch_markers.HARD_MODE_HEALTH that none of its files has, by which ",
                              f"the replay knows hard mode, {len(moved):,}: ",
                              _some(f"zone {zone}'s {crutch_markers.HARD_MODE_HEALTH[zone]:,}" for zone in moved),
                              ". Look at what the zone's file compares the first boss's health with"))
    else:
        lines.append(_known(f"  the {len(crutch_markers.HARD_MODE_HEALTH)} boss healths of ",
                            "crutch_markers.HARD_MODE_HEALTH are in its files"))
    if not _has_defaults(addons):
        return [*lines, _unknown("  its defaults were not found: no table defaultOptions in the ",
                                 "CrutchAlerts.lua its manifest lists")]
    changed = crutch_markers.changed_defaults(places)
    lines += [_unknown(f"  the default of {path} is {_lua(theirs)}, and crutch_markers.DEFAULTS has {_lua(mine)}")
              for path, (mine, theirs) in changed.items()]
    if not changed:
        lines.append(_known(f"  the {len(crutch_markers.DEFAULTS)} defaults of crutch_markers.DEFAULTS are the ",
                            "addon's"))
    return lines


def _has_defaults(addons: Path) -> bool:
    """Whether the installed addon's CrutchAlerts.lua has the table its
    defaults are read from."""
    folder = addons / crutch_markers.ADDON
    manifest = addon_folder.manifest_of(folder)
    for path in _listed(folder, _text(manifest)) if manifest is not None else ():
        if path.name.lower() == f"{crutch_markers.ADDON}.lua".lower():
            return bool(crutch_markers.read_table(_text(path), "defaultOptions"))
    return False


def _lua(value) -> str:
    """A setting's value as the addon writes it."""
    if value is None:
        return "gone"
    return str(value).lower() if isinstance(value, bool) else str(value)


# --------------------------------------------------------------- the report --

def look(source: str, addons: Path) -> Looked:
    """What the installed addon *source* has that the app's tables do not."""
    version = installed_version(addons / addon_markers.ADDON_FOLDERS[source])
    if version is None:
        return Looked(source, False)
    lines = [_version_line(source, version)]
    if source in TABLES:
        lines += _table_lines(source, addons)
    elif source == CRUTCH:
        lines += _crutch_lines(addons)
    return Looked(source, True, tuple(lines))


def report(addons: Path) -> tuple:
    """(the report's lines, the exit status) for the AddOns folder
    *addons*: 1 when something is unknown, and when none of the four
    addons is installed there."""
    out, unknown, installed = [], 0, 0
    for source in addon_markers.SOURCES:
        looked = look(source, addons)
        name = addon_markers.SOURCE_NAMES[source]
        if not looked.installed:
            out.append(f"{name}: not installed, not checked ({READERS[source][0]} was written for "
                       f"{written_for(source)})")
            continue
        installed += 1
        out += [f"{text}   <-- unknown" if marked else text for text, marked in looked.lines]
        unknown += looked.unknown
    if not installed:
        out.append("none of the four addons is installed in this folder: nothing was checked")
    elif unknown:
        out.append(f"{unknown:,} unknown: the lines marked")
    else:
        out.append(f"nothing unknown in the {installed} installed")
    return out, 1 if unknown or not installed else 0


def find_addons(chosen: str | None) -> Path | None:
    """The game's AddOns folder: the one named, as Settings would read it,
    or the one the app would find, by its settings, its log and the
    system's Documents folder. Only read: the app's settings too."""
    if chosen:
        return addon_markers.places(chosen).addons
    import platformdirs

    from app_config import AppConfig
    from app_startup import resolve_log_path
    config = AppConfig()
    return addon_markers.places(str(config.get("addons.dir") or "") or None, resolve_log_path(config),
                                platformdirs.user_documents_dir()).addons


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--addons", help="the game's AddOns folder (default: as the app finds it)")
    args = parser.parse_args(argv)
    start = time.time()
    addons = find_addons(args.addons)
    if addons is None:
        sys.exit("No AddOns folder" + (f" at {args.addons}" if args.addons else
                                       ": name it with --addons"))
    print(f"AddOns folder: {addons}")
    lines, status = report(addons)
    print("\n".join(lines))
    print(f"looked in {time.time() - start:.1f} s")
    return status


if __name__ == "__main__":
    sys.exit(main())
