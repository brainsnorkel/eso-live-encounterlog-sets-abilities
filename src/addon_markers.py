"""Markers that addons place in the world, as the Fight replay draws them.

Raid groups mark where to stand with addons: Elms Markers and M0R Markers
put icons on the ground, Breadcrumbs draws lines, Crutch Alerts shows the
places a mechanic is taken to. Each keeps them in its own form. This module
holds the one form the replay draws, :class:`Marker`, whatever addon a
marker came from.

Every one of those addons stores a place as the game's raw world position
in centimetres: x grows east, z grows south and y is the height. All but
Crutch Alerts keep the zone's id with it; crutch_markers (SETS) says which
zone each of that addon's sets belongs to. The encounter log has only shares
of a map and no height, so a marker is turned into a place on the picture by
:mod:`map_world`, not here.
"""

from __future__ import annotations

import functools
import itertools
import math
import os
import re
import stat
from pathlib import Path
from typing import NamedTuple

import addon_folder
import lua_tables
import player_icon_book

# The addons a marker can come from, as the settings name them.
ELMS = "elms"
M0R = "m0r"
BREADCRUMBS = "breadcrumbs"
CRUTCH = "crutch"
SOURCES = (ELMS, M0R, BREADCRUMBS, CRUTCH)

# What each is called on screen: the addon's own name.
SOURCE_NAMES = {
    ELMS: "Elms Markers",
    M0R: "M0R Markers",
    BREADCRUMBS: "Breadcrumbs",
    CRUTCH: "Crutch Alerts",
}

# The two kinds of marker.
ICON = "icon"
LINE = "line"

# The shapes an icon can have. PICTURE is a texture of the addon or the
# game, named by Marker.picture; NONE is text alone.
CIRCLE = "circle"
RING = "ring"
HEXAGON = "hexagon"
SQUARE = "square"
DIAMOND = "diamond"
OCTAGON = "octagon"
CHEVRON = "chevron"
ARROW = "arrow"
NONE = "none"
PICTURE = "picture"
SHAPES = (CIRCLE, RING, HEXAGON, SQUARE, DIAMOND, OCTAGON, CHEVRON, ARROW,
          NONE, PICTURE)

WHITE = (255, 255, 255, 255)


class Marker(NamedTuple):
    """One thing an addon places in the world.

    ``x``, ``y`` and ``z`` are the game's raw world position in
    centimetres, with ``y`` the height of the ground under the marker (an
    addon that stores an upright icon's middle has it lowered to the ground
    by its reader). ``end`` is a line's other end and None for an icon.

    ``size_cm`` is how wide an icon is in the world (a line's is its
    width, 0 for a hairline). ``flat`` says the icon lies on the ground;
    otherwise it stands and faces the viewer. ``turn`` is how far one that
    lies is turned there, in degrees against the clock as seen from above:
    at 0 its top is to the north. ``rgba`` is 0 to 255 each,
    with the addon's own see-through. ``picture`` is a texture path as the
    addon writes it, but for capitals and a first slash, to be looked for
    in the user's own AddOns folder and never shipped with the app;
    ``shape`` then says what to draw when no picture is read there, as for
    the game's own art, which is not on the disk. ``group`` is the set the
    marker belongs to where the addon has sets (a Crutch Alerts icon group,
    an M0R Markers profile).
    """

    source: str
    zone_id: int
    kind: str
    x: float
    y: float
    z: float
    end: tuple[float, float, float] | None = None
    size_cm: float = 100.0
    flat: bool = False
    shape: str = CIRCLE
    rgba: tuple[int, int, int, int] = WHITE
    text: str = ""
    picture: str = ""
    group: str = ""
    turn: float = 0.0


class Places(NamedTuple):
    """The game's two folders the markers are read from, or None for one
    that was not found: ``AddOns`` (Crutch Alerts' own files, and the
    pictures of the others) and ``SavedVariables`` beside it (what Elms
    Markers, M0R Markers and Breadcrumbs save, and Crutch Alerts'
    settings)."""

    addons: Path | None
    saved: Path | None


class Logger(NamedTuple):
    """Who logged the fight. Elms Markers and Breadcrumbs save per
    character and Crutch Alerts keeps its switches per account, so the
    replay shows what this character had in the game. ``character`` is
    the character's name and ``handle`` the account's, with its @, both
    from the logging player's UNIT_ADDED line in the log. Whoever makes a
    Logger gives both: a character's saved markers are found by them
    (read), and without the name none are.

    ``character_id`` is the id on that line. No reader uses it: it is not
    the key the game saves a character's data under. Measured 2026-12-28:
    the 16 characters that logged the maintainer's 444 split logs have ids
    of 19 or 20 digits, the 26 and 22 keys of the saved ElmsMarkers.lua and
    Breadcrumbs.lua have 16, and no id is a key, holds one in its digits,
    or shares its low 32 bits or its bytes turned round with one."""

    character_id: str = ""
    character: str = ""
    handle: str = ""


# Why a source has no markers to show, for the menu to say.
NO_FOLDER = "no_folder"        # the game's folders were not found
NO_FILE = "no_file"            # the addon has saved nothing, or is not installed
UNREADABLE = "unreadable"      # its file could not be read as expected
NOTHING_HERE = "nothing_here"  # nothing for this zone and character
SWITCHED_OFF = "switched_off"  # it has some here: its settings or the difficulty leave none on
SAME_NAME = "same_name"        # two characters of the logger's name have other markers here


class Found(NamedTuple):
    """A source's markers for one zone, or why there are none."""

    markers: tuple[Marker, ...] = ()
    why: str = ""


# ------------------------------------------------- the game's two folders --

SAVED = "SavedVariables"

# The folder each addon is installed in. The game names the file an addon
# saves to after it: SavedVariables/<folder>.lua
ADDON_FOLDERS = {ELMS: "ElmsMarkers", M0R: "M0RMarkers", BREADCRUMBS: "Breadcrumbs",
                 CRUTCH: "CrutchAlerts"}
# The table in that file where each of the three keeps what it saves
_SAVED_TABLES = {ELMS: "ElmsMarkersSavedVariables", M0R: "M0RMarkersSavedMarkers",
                 BREADCRUMBS: "BreadcrumbsSavedVariables"}

MAX_SAVED = 4 * 1024 * 1024  # the longest saved file read; the largest measured has 246 KB
MAX_VALUES = 100_000         # values in one; that one has 4,872
MAX_MARKERS = 5_000          # markers of one zone or one string; the fullest zone measured has 109
MAX_STRING = 200_000         # letters of a share string; M0R Markers saves at most 19,000
MAX_TEXT = 200               # letters of one marker's text
MAX_COORD = 10_000_000       # cm from the world's corner: 100 km, past any zone


def addons_folder(chosen=None, log=None, documents=None) -> Path | None:
    """The game's AddOns folder the markers are read from, None when there
    is none.

    Design: Which of the game's folders the markers come from. The same
    folders are tried, in the same order, as for the players' icons
    (addon_folder): the one chosen in Settings and then no other, the one
    beside the live log, and live\\AddOns under the system's Documents.
    Of the last two the first that holds markers is taken, else the first
    there is. A folder holds markers when one of the four addons is
    installed in it or has saved a file beside it: what Elms Markers saved
    outlives the addon, and the maintainer's machine has a second AddOns
    folder with one old addon in it, left under Documents when Windows
    moved that folder to OneDrive. A choice in Settings may be the AddOns
    folder, the folder above it or an addon's own folder, as
    addon_folder.find reads it.

    The tests' guard is on this function (tests/conftest.py,
    _no_real_addons): in a test, a folder outside the test's own is not
    found.
    """
    if chosen:
        found = addon_folder.Found()
        for name in (*ADDON_FOLDERS.values(), player_icon_book.ADDON):
            found = addon_folder.find(name, chosen)
            if found.addon is not None:
                break
        return found.addons if found.addons is not None and _is_dir(found.addons) else None
    first = None
    for folder, _how in addon_folder.candidates(log, documents):
        if _is_dir(folder):
            if held_in(folder):
                return folder
            first = first or folder
    return first


def places(chosen=None, log=None, documents=None) -> Places:
    """The game's two folders for the log in use: AddOns (addons_folder)
    and SavedVariables, which the game keeps beside it in <user
    folder>\\live. *chosen* is the folder picked in Settings, *log* the
    live Encounter.log and *documents* the system's Documents folder, as
    addon_folder.find takes them."""
    addons = addons_folder(chosen, log, documents)
    if addons is None:
        return Places(None, None)
    saved = addons.parent / SAVED
    return Places(addons, saved if _is_dir(saved) else None)


def held_in(addons: Path) -> tuple:
    """Those of the four addons (SOURCES) that the AddOns folder *addons*
    holds markers of: installed in it, or with a saved file beside it."""
    found = []
    for source in SOURCES:
        name = ADDON_FOLDERS[source]
        try:
            if (addon_folder.manifest_of(addons / name) is not None
                    or (addons.parent / SAVED / (name + ".lua")).is_file()):
                found.append(source)
        except (OSError, ValueError):
            pass
    return tuple(found)


def _is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except (OSError, ValueError):
        return False


# --------------------------------------------------- a source's markers --

def read(source: str, places: Places, zone_id: int, logger: Logger, *,
         veteran: bool | None = None, hard_mode: bool | None = None) -> Found:
    """The markers *source* has for the zone *zone_id*, as the character
    who logged the fight had them, or why there are none. It asks the disk
    whether the files have changed each time, so it is for a fight being
    shown and not for each frame of one. *veteran* and *hard_mode* are the
    fight's difficulty, None for what the caller does not know. Only
    Crutch Alerts' sets hang on them: crutch_markers.read says how, and
    crutch_markers.hard_mode works the second out of the log.

    Design: Whose markers the replay shows. Elms Markers and Breadcrumbs
    save per character (ZO_SavedVars:NewCharacterIdSettings), and one
    player's characters hold different sets for one zone. In the
    maintainer's ElmsMarkers.lua of 2026-12-22, 7 of 26 characters have
    markers in Kyne's Aegis, in 5 different sets. Merged they are 152
    markers with 92 pairs less than 3 m apart, which no character ever saw.
    The maintainer decided (2026-12-28) that the replay shows the logging
    character's markers: what was on the screen during the fight.

    The character's table is found by the character's name and account.
    The game keeps a character's data under an id of its own, which is
    not the id the log gives a character (Logger), and writes the name
    beside it as '$LastCharacterName', in some languages with '^' and the
    name's gender after it, which is not compared. So the tables with the
    logger's name are looked for, and of them those under the logger's own
    account are taken. One under another account is another character: a
    name is one character's within a megaserver only, and a friend's log
    may be by one with the name of the reader's own. The name decides by
    itself only where the log gives no account, or no account is written
    above the table. Measured 2026-12-28: 15 of the 16 characters that
    logged the maintainer's 444 split logs are in the saved files by their
    name, each under the account its log names.

    A name is not always one character. Under one account that
    ElmsMarkers.lua has one name twice, under two ids, both without
    markers, which is what a character deleted and made again would
    leave. Nothing in the log says which of two such tables logged. Where
    they hold the same for the zone, that is shown. Where they differ, in
    a marker, in a setting the markers are drawn by, or because one has
    markers and the other none, nothing is shown and the reason is
    SAME_NAME: which of the two logged is never guessed. Someone who plays
    both megaservers under one name has two tables too, in the one file.
    Of those the log does say which (BEGIN_LOG names the megaserver), but
    the file does not: the ids may tell them apart, and every one in the
    maintainer's files is of the one megaserver, so that could not be
    checked, and a wrong guess draws the other character's markers. That
    is SAME_NAME as well. A character with no table has NOTHING_HERE, as
    has one with no markers in this zone, a Logger without a name, and a
    character renamed since the log was made, whose table carries the new
    name.

    Elms Markers and Breadcrumbs each have a switch of their own, saved
    for each character ('enabled'). It is not followed. The file has it as
    it was at the last logout and not as it was in the fight, so someone
    who turns the markers off after a raid would lose what was on the
    screen in it, and whoever ticks the addon in the replay asks to see
    its markers. All 26 and 22 characters of the maintainer's two files
    have it on.

    M0R Markers saves for the whole installation, so its markers are the
    same for every character: the profile it has loaded for the zone.
    Crutch Alerts' positions are in the addon's own files, which
    crutch_markers reads, and that has the reason SWITCHED_OFF besides.

    What is read is the file as the game last wrote it, at a logout or a
    /reloadui: markers placed since then are not in it. Whatever is wrong
    with a file, the answer is a Found and never an error: these are other
    programs' files.
    """
    if source == CRUTCH:
        import crutch_markers  # here and not above: it takes the types from this module

        def reader(places, zone, logger):
            return crutch_markers.read(places, zone, logger, veteran=veteran, hard_mode=hard_mode)

        zone = zone_id
    else:
        # The log's zone id may come as its text: the tables are keyed by the number
        reader, zone = _READERS.get(source), _whole(zone_id)
    if reader is None:
        return Found(why=NO_FILE)
    try:
        return reader(places, zone, logger)
    except (OSError, ValueError, TypeError, ArithmeticError, LookupError, AttributeError):
        return Found(why=UNREADABLE)  # a shape no one foresaw is a file that cannot be read


def forget() -> None:
    """Drop what is kept of the files, so that each is read again."""
    _kept.clear()
    _in_addons.cache_clear()


class _Kept(NamedTuple):
    stamp: tuple  # what tells one state of a file from another
    book: object  # what was made of it, None when it could not be read


_kept: dict = {}
_MAX_KEPT = 16


def _keep(key: tuple, kept: _Kept) -> _Kept:
    _kept.pop(key, None)
    _kept[key] = kept
    while len(_kept) > _MAX_KEPT:
        del _kept[next(iter(_kept))]
    return kept


def _book(places: Places, source: str) -> tuple:
    """(what *source* has saved, ''), or (None, why there is nothing).

    Design: A saved file is read once. The game writes a saved-variables
    file whole, at logout and at /reloadui, and not while the game is
    played. So what was made of a file is kept, and the file is read again
    only when its size or its time of change is another. The disk is asked
    for those two before the file is opened, so a file caught half written
    is refused once and read again when the game has finished it. A zone's
    markers are made from what is kept: for the 246 KB of the maintainer's
    ElmsMarkers.lua the first reading takes 9 ms and each later asking
    0.1 ms (2026-12-28, best of 7 and of 30).

    The file must be in the SavedVariables folder itself and no link
    (player_icon_book.inside), of at most MAX_SAVED bytes by the disk's
    word before it is opened, and tables of the game's writing with at
    most MAX_VALUES values (lua_tables). Anything else is UNREADABLE.

    A file that is there and could not be opened is UNREADABLE for that
    asking only and is not kept: another program had it, as a sync client
    may (the maintainer's game folders are under OneDrive), and it is
    asked for again the next time. Kept, it stayed unreadable until the
    game wrote the file again, as the review of this module found with a
    file locked for a moment.
    """
    if places.saved is None:
        return None, NO_FOLDER if places.addons is None else NO_FILE
    path = player_icon_book.inside(places.saved, ADDON_FOLDERS[source] + ".lua")
    if path is None:
        return None, UNREADABLE  # a link: where it leads is not asked
    try:
        at = os.stat(path)
    except FileNotFoundError:
        return None, NO_FILE
    except (OSError, ValueError):
        return None, UNREADABLE
    key, stamp = ("saved", source, str(path)), (at.st_mtime_ns, at.st_size)
    kept = _kept.get(key)
    if kept is None or kept.stamp != stamp:
        try:
            book = _read_saved(path, source) if stat.S_ISREG(at.st_mode) else None
        except lua_tables.LuaFileError:
            return None, UNREADABLE  # not kept: the disk may give the file the next time
        kept = _keep(key, _Kept(stamp, book))
    return kept.book, "" if kept.book is not None else UNREADABLE


def _read_saved(path: Path, source: str):
    """What the saved file at *path* holds for *source*, None when it is
    not what the addon saves. Elms Markers' and Breadcrumbs' files have
    one table each; M0R Markers' has three, and an older one may hold the
    profiles. Its strings are cut into pieces between any two bytes, so
    the bytes of a letter cut in two are kept (_m0r_book). A file the disk
    would not give is a lua_tables.LuaFileError, left to the caller."""
    only, errors = (None, "surrogateescape") if source == M0R else (_SAVED_TABLES[source], "replace")
    try:
        tables = lua_tables.read(path, only, max_file=MAX_SAVED, max_items=MAX_VALUES, errors=errors)
    except lua_tables.LuaFileError:
        raise
    except lua_tables.LuaTableError:
        return None
    return _BOOKS[source](tables)


_LOOK_DEPTH = 4  # tables in: the game's own nesting has the table looked for 3 in


def _holders(table, key: str, depth: int = _LOOK_DEPTH, path: tuple = ()) -> list:
    """Every table in *table* that holds a table under *key*, as (the keys
    that lead to it, the table), no more than *depth* tables in. What an
    addon saved is found so, by looking for it and not by a fixed path:
    the levels above it are the game's (a profile, an account or
    '$InstallationWide', a character's id or '$AccountWide'), and which of
    them a file has depends on the call the addon made."""
    if not isinstance(table, dict):
        return []
    if isinstance(table.get(key), dict):
        return [(path, table)]
    found = []
    if depth > 0:
        for name, inner in table.items():
            found += _holders(inner, key, depth - 1, (*path, name))
    return found


class _Character(NamedTuple):
    """One character's part of a saved file: the *key* it is under (the
    game's own id of the character, which is not the log's), the *account*
    above it (the nearest key with an @, '' where there is none), the
    *name* the game wrote beside it, the addon's *settings* that the
    markers are drawn by, and the rows of each zone."""
    key: str
    account: str
    name: str
    settings: tuple
    zones: dict


def _characters(tables: dict, source: str, holds: str, row, settings) -> list | None:
    """The characters of a file that saves per character, each with its
    rows under *holds*; None when the addon's table is not in the file.
    *row* makes one of an item and the character's table, and *settings*
    what the markers are drawn by of that table."""
    root = tables.get(_SAVED_TABLES[source])
    if not isinstance(root, dict):
        return None
    people = []
    for path, table in _holders(root, holds):
        zones = {}
        for zone, items in table[holds].items():
            zone = _whole(zone)
            rows = (tuple(filter(None, (row(item, table) for item in lua_tables.array(items))))
                    if zone is not None else ())
            if rows:
                zones[zone] = rows[:MAX_MARKERS]
        name = table.get("$LastCharacterName")
        account = next((key for key in map(str, reversed(path[:-1])) if key.startswith("@")), "")
        people.append(_Character(str(path[-1]) if path else "", account,
                                 _bare(name) if isinstance(name, str) else "",
                                 settings(table), zones))
    return people


def _rows(places: Places, source: str, zone_id: int, logger: Logger) -> tuple:
    """(the logging character's rows for the zone, the character's
    settings, ''), or ((), (), why there are none): see read."""
    people, why = _book(places, source)
    if people is None:
        return (), (), why
    # What each table of the logger's name holds for the zone: one answer, or it cannot be told
    held = {(one.zones.get(zone_id, ()), one.settings if zone_id in one.zones else ())
            for one in _mine(people, logger)}
    if len(held) > 1:
        return (), (), SAME_NAME
    rows, settings = next(iter(held), ((), ()))
    return (rows, settings, "") if rows else ((), (), NOTHING_HERE)


def _mine(people: list, logger: Logger) -> list:
    """The parts that may be the logging character's: those of its name
    under its own account, else those that do not say whose they are, or
    all of them where the log does not say it (read)."""
    name = _bare(logger.character)
    same = [one for one in people if name and one.name == name]
    return ([one for one in same if one.account == logger.handle]
            or [one for one in same if not (one.account and logger.handle)])


def _bare(name: str) -> str:
    """A character's name without the '^Fx' the game may write after it."""
    return str(name or "").partition("^")[0].strip()


def _whole(value) -> int | None:
    """A zone's id or a list's number from a key, None for any other."""
    if type(value) is str and value.isascii() and value.isdigit() and len(value) <= 9:
        return int(value)
    return value if type(value) is int else None


def _place(*values) -> tuple | None:
    """World centimetres as floats; None when one of them is no number or
    is past MAX_COORD, which no place in the game is."""
    if all(type(value) in (int, float) and -MAX_COORD <= value <= MAX_COORD for value in values):
        return tuple(map(float, values))
    return None


def _between(value, least: float, most: float, default: float) -> float:
    """A setting within the range its slider has, *default* for no number."""
    if type(value) not in (int, float) or not math.isfinite(value):
        return default
    return min(max(value, least), most)


# ----------------------------------------------------------- Elms Markers --

ELMS_ICONS = 71       # the icon numbers of Elms Markers 3.1.0: 1 to 71
ELMS_SIZE = 64        # its "Icon size" setting when untouched; the slider goes from 12 to 192
ELMS_SIZE_CM = 110.0  # how wide an icon of that size is in the world: an estimate (decode_elms)

_ELMS_ENTRY = re.compile(r"/([0-9]+)//([0-9]+),([0-9]+),([0-9]+),([0-9]+)/")


def decode_elms(text: str, addons: Path | None = None, size: float = ELMS_SIZE) -> tuple:
    """The markers of an Elms Markers share string, of every zone it names.
    *addons* is the game's AddOns folder, for the pictures; *size* the
    character's "Icon size" setting.

    Design: Elms Markers. Version 3.1.0 by bitrock keeps a marker as four
    numbers, the raw world x, y and z in centimetres and an icon number:

        positions[<zone id>][<n>] = { [1] = x, [2] = y, [3] = z, [4] = icon }

    in SavedVariables\\ElmsMarkers.lua, per character. Its share string is
    the same four after the zone, entry after entry with nothing between:

        /1196//50000,20000,60000,1//1196//51250,20010,61500,13/

    The string is read with the addon's own pattern, so an entry with a
    sign, a point or a space in it is no entry, and what stands between
    entries is passed over. The addon keeps only the string of the zone
    the player stands in, and it was empty in all 26 character tables
    measured, so the saved markers are read from the positions.

    What the maintainer's file of 2026-12-22 (878 markers, 10 characters
    with some) showed, and the reader does about it:

    - A marker's four items are written [4], [1], [2], [3] and a zone's
      markers out of order: the game writes tables in hash order. They are
      read by key.
    - Two zone tables have holes (46 numbers for 45 markers, 11 for 4):
      removing a marker empties its slot. The numbers present are taken in
      their order.
    - 166 markers repeat another of the same character exactly: the
      addon's import appends without looking. A repeat is dropped.
    - Two markers have the icons 487 and 4267 in the zones 483 and 7373,
      which do not exist, with x and z near 1,104,700 and y a hundred
      times that. They look like the addon's group share decoding three
      nearly equal numbers; in the game an unknown icon has no picture, so
      such a marker is never seen and never tidied away. A marker whose
      icon the addon has no picture for is dropped.

    The icons. The addon names a picture for each number in a table of its
    Lua, ElmsMarkers.iconData, and 32 of the 71 are files of another addon,
    OdySupportIcons. Neither addon states a licence, so the app ships no
    picture and no copy of the table: the table is read from the installed
    addon, line by line as text, the way the players' icons are
    (player_icon_book), and a marker's picture is the path it names there.
    The path keeps the addon's spelling, 'elmsmarkers/icons/1.dds' for a
    folder named ElmsMarkers, so whoever opens it has to look without
    regard to case, and through player_icon_book.inside. With the addon
    not installed, or a path that leaves the AddOns folder, a marker has
    no picture. Every marker also carries a shape, a colour and a text of
    the app's own to draw then, from what each of the 71 pictures shows
    (_ELMS_LOOKS): a white digit or small letter, an arrow, a green tag, a
    coloured square or diamond, some with MT, OT or a digit on them. A
    number past 71 that a later version's table names gets its picture and
    a plain circle.

    The size. A marker has none of its own. The addon draws every marker
    of a character at that character's "Icon size" setting over 64, times
    OdySupportIcons' own size (128 when untouched), as an upright picture
    that always faces the camera with its bottom edge on the point, and
    OdySupportIcons scales a picture by 1000 over its distance in
    centimetres, which keeps its size in the world. At 10 m that is 128
    of the screen's 1,920 units, and with the game's field of view near
    80 degrees across the screen shows 16.6 m there: about 1.1 m
    (ELMS_SIZE_CM). This is arithmetic, not a measurement in the game, and
    OdySupportIcons' own size setting is not read: for whoever moved that
    slider, 32 to 256, a marker is a quarter to twice as large in the game
    as here. Its place is right either way.
    """
    rows = []
    for entry in _ELMS_ENTRY.finditer(text[:MAX_STRING] if isinstance(text, str) else ""):
        zone, *numbers = entry.groups()
        # A number of ten digits is past any zone and any place
        row = _elms_row(map(int, numbers)) if max(map(len, entry.groups())) <= 9 else None
        if row is not None:
            rows.append((int(zone), row))
    return _elms_markers(rows, addons, size)


def _elms(places: Places, zone_id: int, logger: Logger) -> Found:
    rows, settings, why = _rows(places, ELMS, zone_id, logger)
    if not rows:
        return Found(why=why)
    markers = _elms_markers(((zone_id, row) for row in rows), places.addons, *settings)
    return Found(markers) if markers else Found(why=NOTHING_HERE)


def _elms_book(tables: dict) -> list | None:
    def row(marker, _character) -> tuple | None:
        return _elms_row(marker.get(n) for n in (1, 2, 3, 4)) if isinstance(marker, dict) else None

    def settings(table: dict) -> tuple:
        return (_between(table.get("selectedIconSize"), 12, 192, ELMS_SIZE),)

    return _characters(tables, ELMS, "positions", row, settings)


def _elms_row(values) -> tuple | None:
    """(x, y, z, icon) of a marker's four numbers, None for what is no
    marker."""
    x, y, z, icon = values
    place = _place(x, y, z)
    if place is None or type(icon) not in (int, float) or icon != int(icon):
        return None
    return (*place, int(icon))


def _elms_markers(rows, addons: Path | None, size: float = ELMS_SIZE) -> tuple:
    """Markers of (zone, row) pairs, without the repeats and without the
    rows whose icon is none of the addon's."""
    pictures = _installed_pictures(addons, ELMS)
    size_cm = ELMS_SIZE_CM * _between(size, 12, 192, ELMS_SIZE) / ELMS_SIZE
    seen, markers = set(), []
    for zone, (x, y, z, icon) in rows:
        if (zone, x, y, z, icon) in seen or (icon not in _ELMS_LOOKS and icon not in pictures):
            continue
        seen.add((zone, x, y, z, icon))
        shape, rgba, text = _ELMS_LOOKS.get(icon, (CIRCLE, WHITE, ""))
        markers.append(Marker(ELMS, zone, ICON, x, y, z, size_cm=size_cm, shape=shape, rgba=rgba,
                              text=text, picture=picture_path(addons,pictures.get(icon, ""))))
        if len(markers) >= MAX_MARKERS:
            break
    return tuple(markers)


def _elms_looks() -> dict:
    """What to draw for each icon number when its picture is not at hand:
    {number: (shape, colour, text)}. Written from the 71 pictures as looked
    at on 2026-12-28, the colours measured from them."""
    blue, green, orange = (0, 3, 220, 255), (0, 149, 7, 255), (220, 97, 0, 255)
    pink, red, yellow = (220, 0, 191, 255), (155, 0, 0, 255), (217, 177, 0, 255)
    looks = {number: (NONE, WHITE, str(number)) for number in range(1, 13)}  # white digits
    looks[13] = (ARROW, WHITE, "")                 # a white arrow that points down
    looks[14] = (CHEVRON, (0, 182, 118, 255), "")  # a small green pointed tag
    for number, colour, text in ((15, blue, ""), (16, green, ""), (17, orange, ""),
                                 (18, orange, "OT"), (19, pink, ""), (20, red, ""),
                                 (21, red, "MT"), (22, yellow, "")):
        looks[number] = (SQUARE, colour, text)
    # A diamond of each colour, and for four of them the same with 1 to 4 on it
    for first, colour, count in ((23, blue, 5), (28, green, 5), (33, orange, 5), (38, pink, 1),
                                 (39, red, 5), (44, yellow, 1)):
        for step in range(count):
            looks[first + step] = (DIAMOND, colour, str(step) if step else "")
    for number in range(45, 71):                   # white small letters, a to z
        looks[number] = (NONE, WHITE, chr(ord("a") + number - 45))
    looks[ELMS_ICONS] = (CIRCLE, (128, 136, 144, 255), "")  # a photograph: a grey dot stands for it
    return looks


_ELMS_LOOKS = _elms_looks()


# ------------------------------------------------------------ M0R Markers --

M0R_TEXTURES = 21  # the textures M0R Markers 2.2.3 has numbers for: ^1 to ^21
# What the first of them show; the rest are pictures (a photograph, the
# game's alliance, role and class icons), with a circle to stand for them
_M0R_SHAPES = {1: CIRCLE, 2: HEXAGON, 3: SQUARE, 4: DIAMOND, 5: OCTAGON, 6: CHEVRON, 7: NONE}
_M0R_ESCAPES = {"\\n": "\n", "\ue000": ":", "\ue001": ",", "\ue002": "]", "\ue003": ";",
                "\ue004": ">"}
_M0R_WIDEST = 1000.0  # m; the widest of the addon's own presets is 47.9
_LYING = math.cos(math.radians(45))  # a marker pitched past this lies more than it stands
# The game's marks in a text: a colour's start and end, and a picture
_MARKS = re.compile(r"\|c[0-9A-Fa-f]{6}|\|r|\|t[^|]{0,200}\|t")

_DIGITS = re.compile(r"[0-9]{1,9}")
_HEX = re.compile(r"[0-9A-Fa-f]{1,8}")
_HEX_COLOUR = re.compile(r"[0-9A-Fa-f]{6,8}")
_DECIMAL = re.compile(r"-?(?:[0-9]{1,9}(?:\.[0-9]{0,9})?|\.[0-9]{1,9})")


class _Placed:
    """One marker of an M0R Markers string while its parts are gathered."""
    __slots__ = ("pitch", "rgba", "size", "text", "texture", "x", "y", "yaw", "z")

    def __init__(self, x: int, y: int, z: int, text: str):
        self.x, self.y, self.z, self.text = x, y, z, text
        self.size, self.rgba, self.texture, self.pitch, self.yaw = 1.0, WHITE, None, None, 0.0


def decode_m0r(text: str, addons: Path | None = None, scale: float = 1.0,
               group: str = "") -> tuple:
    """The markers of an M0R Markers string, which is both what the addon
    shares and what it saves a profile as. *addons* is the game's AddOns
    folder, for the pictures; *scale* the addon's size multiplier for all
    markers; *group* the profile's name.

    Design: M0R Markers. Version 2.2.3 by M0R_Gaming writes all the
    markers of a zone as one string (its main.lua, MM.compressLoaded and
    MM.decompressString):

        <zone]time]minX:minY:minZ]sizes]pitches]yaws]colours]textures]positions>

    The zone and the time are decimal. The three least values are the
    smallest x, y and z of the set in hex, raw world centimetres, and
    positions is 'dx:dy:dz:text' for each marker, in hex from those, with
    commas between. A marker's number is its place in that list, from 1,
    and each of the five lists before it is 'value:1,2,3;value:4', the
    markers a value is for:

    - sizes: metres across, 1 when a marker is in no list;
    - pitches and yaws: whole degrees, for a marker fixed in the world. A
      marker in neither list stands and faces the camera;
    - colours: rrggbb, or aarrggbb when the marker is see-through, as the
      game's ZO_ColorDef writes one. White when in no list;
    - textures: a texture's path, or ^ and the number of one the addon has
      a list of. A marker in no list is its text alone.

    In a text a new line is written as a backslash and an n, and the five
    signs the string is cut at (: , ] ; >) as U+E000 to U+E004. A marker
    whose three numbers are no hex keeps its place in the count and is not
    shown, and a number past the end of the list is passed over, where the
    addon would stop with an error.

    Height. The addon draws a marker about its middle, so the y of one
    that stands is half its size above the ground: its presets for Sanity's
    Edge are 50 cm above Crutch Alerts' places for the same spots, at a
    size of 1 m. A standing marker's y is lowered by half its size here,
    and one that is pitched by that times the cosine of its pitch, which
    is nothing for one lying flat (-90 or 90) and all of it for one fixed
    upright (0). A marker pitched more than 45 degrees is flat. Of the
    1,140 markers of the addon's 35 presets, 922 face the camera, 199 lie
    flat (190 at -90, 9 at 90), 13 are fixed upright at 0 and 6 lean, at
    29 or 45 degrees, and count as standing.

    The turn. A marker that lies is turned by its yaw, against the clock as
    seen from above and with its top to the north at 0. That is the
    addon's own sum: it gives the pitch and the yaw to the game's
    SetTransformRotation, and for a marker that faces the camera it works
    them out as 0 for one who looks north, 90 for one who looks west and
    a pitch of -90 for one who looks straight down (its util3d.lua). One
    pitched up, at 90, shows its back, so its top is to the south: half a
    turn more. (It is the other way round from left to right as well,
    which is not drawn: none of the addon's shapes shows it.) The turn is
    the whole meaning of a chevron on the ground. The presets have 39 in 5
    layouts, 37 of them turned, and in 'vAS 8 Lanes' 24 point along their
    eight lanes. Before the turn was read all 24 pointed down the map,
    101 to 165 degrees off (the second review of #550). A text on a marker
    that lies is not turned with it: it is drawn the way the viewer reads.
    A marker that is turned and not pitched (11 of the presets') faces the
    viewer like the rest.

    Texts. The game's own marks in a text are taken out, a colour's start
    and end (|cRRGGBB and |r) and a picture's (|t...|t): a Marker has one
    colour, and the replay draws plain text. 15 of the presets' texts have
    such marks. A text keeps its new lines and its blanks (73 have a new
    line), which the presets use to shift a text off its marker.

    Textures. The numbers 1 to 6 are a circle, a hexagon, a square, a
    diamond, an octagon and a chevron, for which the app has shapes of its
    own when the addon's pictures are not at hand, and 7 is blank, for a
    text alone. 8 to 21 are pictures: a photograph and
    the game's own icons for the alliances, the roles and the classes. The
    path of each is read from the list in the installed addon's Lua
    (MM.builtInTextureList), like Elms Markers' icons and for the same
    reason: no licence is stated. Without the addon, such a marker is a
    circle in its colour with its text.

    Checked on 2026-12-28 against two other ports of the addon's decoder,
    written for the study before this one: the 35 presets decode to the
    same 1,140 markers, place for place, with the same sizes and colours,
    43 of them see-through, and the same texts but for the marks taken out
    of 15.
    """
    parts = _m0r_parts(text)
    if parts is None:
        return ()
    zone, _time, least, sizes, pitches, yaws, colours, textures, positions = parts
    origin = [_hex(part) for part in least.split(":")]
    if not _DIGITS.fullmatch(zone) or len(origin) != 3 or None in origin:
        return ()
    placed: list = []
    for item in filter(None, positions.split(",")):
        fields = item.split(":")
        offsets = [_hex(field) for field in fields[:3]]
        if len(offsets) == 3 and None not in offsets:
            x, y, z = (first + more for first, more in zip(origin, offsets))
            placed.append(_Placed(x, y, z, _m0r_text(fields[3] if len(fields) > 3 else "")))
        else:
            placed.append(None)  # it keeps its number: the lists count it
        if len(placed) >= MAX_MARKERS:
            break
    for value, markers in _numbered(sizes, placed):
        size = _decimal(value)
        if size is not None and size > 0:
            for marker in markers:
                marker.size = min(size, _M0R_WIDEST)
    for value, markers in _numbered(textures, placed):
        for marker in markers:
            marker.texture = value
    for value, markers in _numbered(colours, placed):
        rgba = _m0r_colour(value)
        if rgba is not None:
            for marker in markers:
                marker.rgba = rgba
    for value, markers in _numbered(pitches, placed):
        pitch = _decimal(value)
        if pitch is not None:
            for marker in markers:
                marker.pitch = pitch
    for value, markers in _numbered(yaws, placed):
        yaw = _decimal(value)
        if yaw is not None:
            for marker in markers:
                marker.yaw = yaw
    pictures = _installed_pictures(addons, M0R)
    scale = _between(scale, 0.1, 2.0, 1.0)  # the range of the addon's slider
    found = (_m0r_marker(int(zone), marker, addons, pictures, scale, str(group))
             for marker in placed if marker is not None)
    return tuple(marker for marker in found if marker is not None)


def _m0r_parts(text) -> list | None:
    """The nine parts of the string, cut as the addon's pattern cuts them
    ('<(.-)](.-)]...](.-)>'): from the first '<', at each of the next
    eight ']', and at the first '>' after those. Cut by hand, because the
    same pattern as a regular expression tries every way of choosing eight
    brackets when the '>' is missing."""
    if not isinstance(text, str) or len(text) > MAX_STRING:
        return None
    parts = text.partition("<")[2].split("]", 8)
    if len(parts) != 9 or ">" not in parts[8]:
        return None
    parts[8] = parts[8].partition(">")[0]
    return parts


def _numbered(section: str, placed: list):
    """(a value, the markers it is for) for each part of one of the
    string's lists, 'value:1,2;value:3'."""
    for part in filter(None, section.split(";")):
        value, _colon, numbers = part.partition(":")
        markers = [placed[int(number) - 1] for number in numbers.partition(":")[0].split(",")
                   if _DIGITS.fullmatch(number) and 0 < int(number) <= len(placed)]
        yield value, [marker for marker in markers if marker is not None]


def _m0r_marker(zone: int, placed: _Placed, addons, pictures: dict, scale: float,
                group: str) -> Marker | None:
    standing = 1.0 if placed.pitch is None else abs(math.cos(math.radians(placed.pitch)))
    place = _place(placed.x, placed.y - placed.size * 50.0 * standing, placed.z)
    if place is None:
        return None
    shape, picture = _m0r_look(placed.texture, addons, pictures)
    # One that stands faces the viewer however it is turned; one pitched up shows its back.
    # Up is told by the sine: the addon's editor takes 270 for -90
    flat = placed.pitch is not None and standing < _LYING
    back = flat and math.sin(math.radians(placed.pitch)) > 0
    turn = (placed.yaw + (180.0 if back else 0.0)) % 360.0 if flat else 0.0
    return Marker(M0R, zone, ICON, *place, size_cm=placed.size * 100.0 * scale, flat=flat,
                  shape=shape, rgba=placed.rgba, text=placed.text, picture=picture, group=group,
                  turn=turn)


def _m0r_look(texture: str | None, addons, pictures: dict) -> tuple:
    """(the shape, the picture's path) of a marker's texture. A number the
    addon has no texture for leaves the text alone, as it does there."""
    if not texture:
        return NONE, ""
    if "^" not in texture:
        return CIRCLE, picture_path(addons,texture.removeprefix("/"))
    number = next(filter(None, texture.split("^")), "")
    number = int(number) if _DIGITS.fullmatch(number) else 0
    if number in pictures or 1 <= number <= M0R_TEXTURES:
        return _M0R_SHAPES.get(number, CIRCLE), picture_path(addons,pictures.get(number, ""))
    return NONE, ""


def _m0r_text(text: str) -> str:
    for written, meant in _M0R_ESCAPES.items():
        text = text.replace(written, meant)
    return _MARKS.sub("", text)[:MAX_TEXT]


def _m0r_colour(text: str) -> tuple | None:
    """rrggbb or aarrggbb as the game's ZO_ColorDef.HexToRGBA reads it:
    the last three bytes are the colour, and with eight digits the one
    before them is how solid it is."""
    if not _HEX_COLOUR.fullmatch(text):
        return None
    value = int(text, 16)
    alpha = value >> 24 & 255 if len(text) >= 8 else 255
    return value >> 16 & 255, value >> 8 & 255, value & 255, alpha


def _hex(text: str) -> int | None:
    text = text.strip()
    return int(text, 16) if _HEX.fullmatch(text) else None


def _decimal(text: str) -> float | None:
    text = text.strip()
    return float(text) if _DECIMAL.fullmatch(text) else None


class _Profiles(NamedTuple):
    """What M0R Markers has saved: each zone's profiles as {name: string},
    the name of the profile loaded in each zone, and the size multiplier
    for all markers."""
    zones: dict
    loaded: dict
    scale: float


def _m0r(places: Places, zone_id: int, logger: Logger) -> Found:
    book, why = _book(places, M0R)
    if book is None:
        return Found(why=why)
    name = book.loaded.get(zone_id) or "Default"
    text = book.zones.get(zone_id, {}).get(name)
    markers = decode_m0r(text, places.addons, book.scale, name) if text else ()
    # As in the game: a profile whose string is for another zone loads nothing
    markers = tuple(marker for marker in markers if marker.zone_id == zone_id)
    return Found(markers) if markers else Found(why=NOTHING_HERE)


def _m0r_book(tables: dict) -> _Profiles | None:
    """M0R Markers' profiles from the tables of its saved file.

    Design: M0R Markers' saved profiles. The addon keeps, for the whole
    installation and not per character,

        Profiles[<zone id>][<profile name>] = { [1] = "<1000]17...", [2] = "..." }
        loadedProfile[<zone id>] = <profile name>

    where a profile is its string cut into pieces of 1,900 bytes, at
    most ten, and the zone's markers in the game are those of the profile
    loadedProfile names, 'Default' when it names none (its main.lua,
    MM.saveIcons). The pieces are joined in the order of their numbers.
    The cut can fall inside a letter of two bytes or more, an accented or
    a Cyrillic one, or the stand-in for a ':' (decode_m0r). So the bytes
    are kept as they are read and made letters once the pieces are one
    (_mended). Made letters piece by piece, a label over a cut had two or
    three marks for a letter: tried with made-up profiles cut at every
    1,900 bytes, at 58 of 241 cuts for a Cyrillic label and at 13 of 210
    for 'Étage'.
    The addon can show several profiles at once, which it does not save:
    the one it names is shown here. Its size multiplier for all markers,
    globalMult, is saved beside the profiles and applied.

    The addon was not installed on the maintainer's machine, so no real
    file was read: by the addon's source the table is
    M0RMarkersSavedMarkers in SavedVariables\\M0RMarkers.lua, with the
    profiles under 'Default', '$InstallationWide' and '$AccountWide' on a
    computer and under the account's name on a console, and an older
    table, Markers, that the addon moves them out of. So the table that
    holds 'Profiles' is looked for (_holders) in M0RMarkersSavedMarkers
    and then in the file's other tables, and of several the one under
    '$InstallationWide' is taken, else the first.
    """
    name = _SAVED_TABLES[M0R]
    found = []
    for table in (tables.get(name), *(table for other, table in tables.items() if other != name)):
        found += _holders(table, "Profiles")
    if not found:
        return _Profiles({}, {}, 1.0) if isinstance(tables.get(name), dict) else None
    _path, table = next((one for one in found if "$InstallationWide" in one[0]), found[0])
    zones: dict = {}
    for zone, profiles in table["Profiles"].items():
        if _whole(zone) is None or not isinstance(profiles, dict):
            continue
        for profile, pieces in profiles.items():
            pieces = lua_tables.array(pieces)
            if (isinstance(profile, str) and pieces and all(type(piece) is str for piece in pieces)
                    and sum(map(len, pieces)) <= MAX_STRING):
                zones.setdefault(_whole(zone), {})[_mended(profile)] = _mended("".join(pieces))
    loaded = {}
    names = table.get("loadedProfile")
    for zone, profile in names.items() if isinstance(names, dict) else ():
        if _whole(zone) is not None and isinstance(profile, str):
            loaded[_whole(zone)] = _mended(profile)
    return _Profiles(zones, loaded, _between(table.get("globalMult"), 0.1, 2.0, 1.0))


def _mended(text: str) -> str:
    """*text* with the bytes that were kept as they are (lua_tables.read,
    'surrogateescape') read as letters, and a mark for what is none."""
    return text.encode("utf-8", errors="surrogateescape").decode("utf-8", errors="replace")


# ------------------------------------------------------------ Breadcrumbs --

BREADCRUMBS_WIDTH = 6  # its "Line width" setting when untouched; the slider goes from 3 to 24
_WIDTH_CM = 5.0        # cm of line for 1 of the setting: a line is drawn width / 20 m wide


def decode_breadcrumbs(text: str, width: float = BREADCRUMBS_WIDTH, alpha: float = 1.0) -> tuple:
    """The lines of a Breadcrumbs share string. *width* and *alpha* are
    the character's "Line width" and "Line opacity" settings.

    Design: Breadcrumbs. Version 1.11 by TheMrPancake keeps a line as its
    two ends in raw world centimetres and a colour,

        savedLines[<zone id>][<n>] = { x1, y1, z1, x2, y2, z2,
                                       colour = { r, g, b }, texture = 1..4 }

    under the names x1 to z2, in SavedVariables\\Breadcrumbs.lua, per
    character. The colour is three numbers from 0 to 1. A line without one
    is drawn in the character's own, the colour beside savedLines, and
    white where that is none either (its AddLineToPool). A circle, a
    polygon and a recorded path are saved as their lines. The addon makes an empty table for every zone the character
    walks into: the maintainer's file of 2026-12-22 has 22 characters,
    801 zone tables and lines in 6 of them, 129 lines in all.

    A line has no width and no see-through of its own. The addon draws
    every line of a character "Line width" over 20 metres wide, 6 when
    untouched and so 30 cm (its Draw.lua gives the same call the line's
    length in metres), at the character's "Line opacity". The line's
    style, texture, is plain, fading or dotted and has no place in a
    Marker.

    The share string is numbers in hex with a semicolon after each, the
    last too (its Encoding.lua):

        zone;minX;minY;minZ; colours;RRGGBB;.. points;dx;dy;dz;.. lines;colour;point;point;..

    a count before each list, a point as its distance from the three
    least values, and a line as the number of its colour and of its two
    points, from 1. The addon writes a line's colour number in decimal
    and reads it in hex, so a string with ten colours or more does not
    come back as it went: it is read here as the addon reads it. A string
    that ends early, holds something that is no hex or names a point it
    does not have is no lines at all, as in the game, where the import
    stops with an error. What follows the last line is not read, there
    or here.

    A colour's share becomes a byte by rounding down, as the addon does it
    for the string, so that a saved line and the same line shared are one
    colour: orange, 0.5 of green, is 7F both ways.
    """
    if not isinstance(text, str) or len(text) > MAX_STRING:
        return ()
    left = (part for part in text.split(";") if part.strip())

    def take(count: int) -> list:
        taken = [_hex(part) for part in itertools.islice(left, count)]
        if len(taken) < count or None in taken:
            raise ValueError("the string ends early, or this is no number")
        return taken

    rows = []
    try:
        zone, *origin = take(4)
        colours = take(*take(1))
        points = take(3 * take(1)[0])
        lines = take(3 * take(1)[0])
    except ValueError:
        return ()
    for colour, first, second in zip(lines[0::3], lines[1::3], lines[2::3]):
        if not (0 < first <= len(points) // 3 and 0 < second <= len(points) // 3):
            return ()
        ends = _place(*(least + more for point in (first, second)
                        for least, more in zip(origin, points[3 * point - 3:3 * point])))
        # A colour number the string has no colour for. The addon saves such a
        # line without one, and white is a character's own until it is changed
        rgb = colours[colour - 1] if 0 < colour <= len(colours) else 0xFFFFFF
        if ends is not None:
            rows.append((zone, (*ends, (min(rgb >> 16, 255), rgb >> 8 & 255, rgb & 255))))
    return _line_markers(rows, width, alpha)


def _breadcrumbs(places: Places, zone_id: int, logger: Logger) -> Found:
    rows, settings, why = _rows(places, BREADCRUMBS, zone_id, logger)
    if not rows:
        return Found(why=why)
    return Found(_line_markers(((zone_id, row) for row in rows), *settings))


def _breadcrumbs_book(tables: dict) -> list | None:
    def settings(table: dict) -> tuple:
        return (_between(table.get("width"), 3, 24, BREADCRUMBS_WIDTH),
                _between(table.get("alpha"), 0.1, 1.0, 1.0))

    return _characters(tables, BREADCRUMBS, "savedLines", _breadcrumbs_row, settings)


def _breadcrumbs_row(line, character: dict) -> tuple | None:
    """(x1, y1, z1, x2, y2, z2, (red, green, blue)) of one saved line of a
    *character*, whose own colour a line without one is drawn in."""
    if not isinstance(line, dict):
        return None
    ends = _place(*(line.get(name) for name in ("x1", "y1", "z1", "x2", "y2", "z2")))
    if ends is None:
        return None
    return (*ends, _rgb(line.get("colour")) or _rgb(character.get("colour")) or (255, 255, 255))


def _rgb(colour) -> tuple | None:
    """The bytes of a colour's three shares, None for what is no colour."""
    shares = [colour.get(n) for n in (1, 2, 3)] if isinstance(colour, dict) else []
    if not shares or any(type(share) not in (int, float) for share in shares):
        return None
    return tuple(int(_between(share, 0.0, 1.0, 1.0) * 255) for share in shares)


def _line_markers(rows, width: float = BREADCRUMBS_WIDTH, alpha: float = 1.0) -> tuple:
    """Markers of (zone, row) pairs: lines on the ground."""
    size_cm = _between(width, 3, 24, BREADCRUMBS_WIDTH) * _WIDTH_CM
    solid = int(_between(alpha, 0.1, 1.0, 1.0) * 255)
    markers = []
    for zone, (x1, y1, z1, x2, y2, z2, rgb) in rows:
        markers.append(Marker(BREADCRUMBS, zone, LINE, x1, y1, z1, end=(x2, y2, z2),
                              size_cm=size_cm, flat=True, rgba=(*rgb, solid)))
        if len(markers) >= MAX_MARKERS:
            break
    return tuple(markers)


# ------------------------------------- pictures an installed addon names --

_INSTALLED = {
    ELMS: re.compile(r"\s*ElmsMarkers\.iconData\s*=\s*\{\s*(?:--.*)?"),
    M0R: re.compile(r"\s*MM\.builtInTextureList\s*=\s*\{\s*(?:--.*)?"),
}
# The blanks after the path are one run, and a second only after a comma:
# as '\s*,?\s*' the two shared a run of blanks out between them in every
# way when the line then failed to end. Measured 2026-12-28 on a line of a
# path, blanks and a letter: 20,000 blanks took 4.2 s and 60,000 gave no
# answer in 20 s, in a file that may have 2 MB; now 200,000 take 3 ms
_ENTRY = re.compile(r'\s*(?:\[\s*([0-9]{1,4})\s*\]\s*=\s*)?"([^"\\]{1,200})"\s*(?:,\s*)?(?:--.*)?')
_MAX_LISTED = 64               # Lua files of one addon looked through; M0R Markers lists 11
_MAX_LUA = 2 * 1024 * 1024     # bytes of them in all; M0R Markers' have 225 KB
_MAX_PICTURES = 1_000


def _installed_pictures(addons: Path | None, source: str) -> dict:
    """{number: picture path} from the table an installed addon names its
    pictures in, {} when the addon is not installed: Elms Markers' icons
    (decode_elms) and M0R Markers' textures (decode_m0r). The addon's Lua
    is read as lines of text, never run, and again only when the manifest
    or a file it lists has changed (player_icon_book.stamp). The paths are
    as written, but M0R Markers' are in small letters, as the addon looks
    them up: picture_path says which of them a marker may carry. When one
    of the files is there and cannot be opened, there are no pictures for
    this asking and nothing is kept (_book has why)."""
    if addons is None:
        return {}
    folder = addons / ADDON_FOLDERS[source]
    stamp = player_icon_book.stamp(folder)
    if not stamp:
        return {}
    key = ("installed", source, str(folder))
    kept = _kept.get(key)
    if kept is None or kept.stamp != stamp:
        ask_paths_again()
        try:
            pictures = _read_installed(folder, source)
        except _Held:
            return {}
        kept = _keep(key, _Kept(stamp, pictures))
    return kept.book


class _Held(Exception):
    """A file that is there and that the disk would not give: another
    program has it, and the next asking may be answered."""


def _read_installed(folder: Path, source: str) -> dict:
    """The table's entries, each a line: '[12] = "path",' or, in a list,
    '"path",' for the next number. A later table of the same name
    replaces an earlier one, as it does in the game."""
    pictures: dict = {}
    count = None  # how long the list is so far; None outside the table
    for line in _listed_lines(folder):
        if count is None:
            if _INSTALLED[source].fullmatch(line):
                pictures, count = {}, 0
        elif line.lstrip().startswith("}"):
            count = None
        elif (entry := _ENTRY.fullmatch(line)) is not None and len(pictures) < _MAX_PICTURES:
            if entry.group(1) is None:
                count += 1
            # M0R Markers looks its textures up in small letters
            path = entry.group(2).lower() if source == M0R else entry.group(2)
            pictures[count if entry.group(1) is None else int(entry.group(1))] = path
    return pictures


def _listed_lines(folder: Path):
    """The lines of the Lua files an installed addon's manifest lists, in
    the order the game loads them: of the first _MAX_LISTED of them, and
    of _MAX_LUA bytes of them in all. A file longer than what is left of
    those bytes is passed over.

    What a file took is counted in bytes, as the disk counts it. It was
    counted in the letters of its text, and a letter can take three
    bytes: tried 2026-12-29 with four made-up files of such letters,
    4.7 MB of Lua was opened where 2 MB is the most."""
    manifest = addon_folder.manifest_of(folder)
    if manifest is None:
        return
    # A manifest is read as the players' icons read one (player_icon_book)
    _version, files = player_icon_book._read_manifest(_text(manifest, _MAX_LUA))
    left = _MAX_LUA
    for name in files[:_MAX_LISTED]:
        path = player_icon_book.inside(folder, name)
        data = _bytes(path, left) if path is not None else b""
        left -= len(data)
        yield from data.decode("utf-8", errors="replace").splitlines()


def _text(path: Path, most: int) -> str:
    """The text of a file of at most *most* bytes (_bytes)."""
    return _bytes(path, most).decode("utf-8", errors="replace")


def _bytes(path: Path, most: int) -> bytes:
    """What a file of at most *most* bytes holds, nothing for a longer
    one, for one that is not there and for what is no file. _Held for a
    file that is there and cannot be opened."""
    try:
        at = os.stat(path)
    except (OSError, ValueError):
        return b""  # listed and not there (yet): the addon's stamp changes when it is
    if at.st_size > most or not stat.S_ISREG(at.st_mode):
        return b""
    try:
        return path.read_bytes()
    except (OSError, ValueError):
        raise _Held from None


def picture_path(addons: Path | None, path: str) -> str:
    """The picture path a marker carries: *path* when it can name a file
    of the AddOns folder or of the game's art, '' when it names a file
    somewhere else or goes through a link (player_icon_book.inside), and
    with no AddOns folder to look in. Every reader passes a texture's
    path through here, crutch_markers too. Whoever opens the picture asks
    again: this keeps such a path out of a Marker, it does not replace
    the asking."""
    if addons is None or not isinstance(path, str) or not 0 < len(path) <= 200:
        return ""
    return path if _in_addons(addons, path) else ""


@functools.lru_cache(maxsize=2048)
def _in_addons(addons: Path, path: str) -> bool:
    """Asked once for each path, and again when an addon's files have
    changed (ask_paths_again): every asking is a visit to the disk for
    each folder in the path, 0.5 ms a path in the maintainer's AddOns
    folder, which OneDrive keeps."""
    return player_icon_book.inside(addons, path) is not None


def ask_paths_again() -> None:
    """Drop the kept answers of _in_addons. Whoever reads an addon's files
    calls it when they have changed: a path refused for a link stayed
    refused after the link was gone, where the reader did not."""
    _in_addons.cache_clear()


_READERS = {ELMS: _elms, M0R: _m0r, BREADCRUMBS: _breadcrumbs}
_BOOKS = {ELMS: _elms_book, M0R: _m0r_book, BREADCRUMBS: _breadcrumbs_book}
