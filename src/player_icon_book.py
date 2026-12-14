"""
The players' custom icons of the LibCustomIcons addon, read from the copy
the user has installed: whose icon is which file, and a file's frames.

Design: Players' own icons. LibCustomIcons, by m00nyONE and seadotarley
(Artistic License 2.0), is the library the raid addons take a player's
custom icon from: a table from @handle to a small picture. The pictures are
the players' own, so the app bundles none, copies none and fetches none. It
shows what is on the user's disk, and with no addon there are no icons.

The tables are Lua files the addon's manifest lists, and no Lua is run. In
the version of 2026-11-30 every one of their 5,810 entries is one line in
one of three shapes, matched as text:

    s["@handle"] = "LibCustomIcons/icons/<folder>/<file>.dds"
    a["@handle"] = {"LibCustomIcons/icons/<folder>/<file>.dds", 7, 7, 20}
    s["@handle"] = s["@other"]

s is the still icons, a the moving ones: the sheet's columns and rows of
frames, read left to right and top to bottom, and the frames a second. A
later line replaces an earlier one, as it does in the game. The addon's own
reader (api.lua) also takes an entry cut out of a shared picture, its left,
right, top and bottom and the picture's width and height after the rest;
this version has none and a note in it says they are coming, so those are
read too. A line of any other shape is skipped.

A handle is looked up exactly, as the addon does: 9 of the handles differ
from another's by case alone. 409 players have both kinds of icon
(IconBook.icon has the rule). An icon that is the game's own art (9
entries, /esoui/...) is none here: the app has no such files.

Every file is another person's, so a path must stay inside the addon's
folder, a file is at most MAX_FILE long, and what cannot be read is no icon
and never an error.

A name is read as text before the disk is asked about it (issue #390). To
ask the disk where a path really is, with its links followed, is a visit
of its own: for a name that starts with two slashes it goes to the machine
the name gives. So a name that by its text alone is no file of the folder
is refused unasked (``inside``):

- one that starts with a slash: a disk's root, or another machine's share;
- one with a part that holds a colon: a drive, or a stream of a file;
- one with a part that ends in a dot or a space. That is ``..``, also
  where the path would end up inside again, and it is a part Windows
  shortens before it looks, so that the file asked for would have another
  name than the one read here;
- one with a part that names a device of Windows (_DEVICES: CON, NUL,
  COM1 and the like), whatever follows its first dot. By Microsoft's rules
  for names such a name is the device in every folder, ``NUL.txt`` as much
  as ``NUL``. Measured on Windows 11 (build 26300): ``icons/nul`` in the
  addon's folder is the null device, and ``icons/NUL.dds`` is not there.

The rules are the same on every system, and so stricter than some of
them. Linux and macOS take a colon, a dot at the end or a device's name
for part of a file's name, and Windows 11 takes a device's name with an
ending for one, as measured above, where Windows 10 does not. One addon
is read on all of them, so a name that any of them would not read as a
file is no file here. No name of the addon as measured below breaks a
rule.

Then the disk is asked for what the text cannot show: a link in the
folder. It is asked for the entry of each part in turn, which it answers
without following a link, and a part that is a symbolic link or a junction
is where the name ends: it is no file, wherever the link leads, also to
another place in the folder. No link is followed, because to follow one is
to visit the place it leads to. The addon's folder itself is the user's
own, and may be a link or be reached through one.

Measured on the addon of 2026-11-30 as installed: the rules refuse none of
the 32 Lua files its manifest lists and none of the 5,668 different
picture paths its tables name, every answer is the file it was before, and
none of the 5,803 files and folders in it is a link. A name of three parts
takes about 0.3 ms, as it did (three runs: 0.29 to 0.35 ms, against 0.24
to 0.32 ms with the path resolved, in a folder OneDrive keeps). The app
asks for the 32 files at a start and for one picture per icon it draws.
"""

from __future__ import annotations

import math
import os
import re
import stat
from pathlib import Path
from typing import NamedTuple

import dds_texture
from addon_folder import manifest_of

ADDON = "LibCustomIcons"
AUTHORS = "m00nyONE and seadotarley"
URL = "https://github.com/m00nyONE/LibCustomIcons"

MAX_FILE = 16 * 1024 * 1024  # the longest file read; the largest picture has 852 KB
MAX_FRAME = 256  # px a side of one frame; the largest has 180, and decoding is on the UI thread
MAX_FPS = 60.0

_KEY = r'^\s*([sa])\["([^"]+)"\]\s*=\s*'
_PATH = re.compile(_KEY + r'"([^"]+)"')
_TABLE = re.compile(_KEY + r'\{\s*"([^"]+)"((?:\s*,\s*[\d.]+)+)\s*,?\s*\}')
_ALIAS = re.compile(_KEY + r'([sa])\["([^"]+)"\]')


class Icon(NamedTuple):
    """One icon: the picture's *path* from the AddOns folder, as the addon
    writes it; the *columns* and *rows* of frames and the frames a second
    (*fps*), 1, 1 and 0 for a still one; and the part of the picture it is,
    *cut*, as (left, right, top, bottom, width, height), () for all of it."""
    path: str
    columns: int = 1
    rows: int = 1
    fps: float = 0.0
    cut: tuple = ()

    @property
    def frames(self) -> int:
        return self.columns * self.rows

    @property
    def moves(self) -> bool:
        return self.frames > 1 and self.fps > 0


class IconBook:
    """The icons of one installed copy: its *folder* (the addon's own), its
    *version* as the manifest writes it, and the two tables by handle."""

    def __init__(self, folder: Path | None = None, version: str = "",
                 still: dict | None = None, moving: dict | None = None):
        self.folder = folder
        self.version = version
        self.still = still or {}
        self.moving = moving or {}

    def __bool__(self) -> bool:
        return bool(self.still or self.moving)

    def players(self) -> int:
        """How many handles have an icon. The moving table also holds a few
        names that are no handle, shared pictures other entries point at."""
        return sum(1 for name in self.still.keys() | self.moving.keys() if name.startswith("@"))

    def icon(self, handle: str, animate: bool = True) -> Icon | None:
        """The icon of *handle*, None when there is none. A player with both
        kinds has the moving one while icons are animated and the still one
        while they are not: they made it for that. A player with a moving
        one alone has one frame of it then (the caller picks it).

        *animate* is the settings' answer, not a surface's: while icons are
        animated, what never moves (the positions window's table, its canvas
        when paused) shows a frame of the moving one too. The table is the
        key to the canvas, and 409 players have two different pictures."""
        if not str(handle).startswith("@"):
            return None
        still, moving = self.still.get(handle), self.moving.get(handle)
        return (moving or still) if animate else (still or moving)


def read_book(folder: Path | None) -> IconBook:
    """The IconBook of the addon in *folder*; an empty one when there is no
    addon there or it cannot be read."""
    manifest = manifest_of(folder) if folder is not None else None
    if manifest is None:
        return IconBook()
    version, files = _read_manifest(_text(manifest))
    tables: dict = {"s": {}, "a": {}}
    for name in files:
        path = inside(folder, name)
        if path is not None:
            for line in _text(path).splitlines():
                _read_line(line, tables)
    return IconBook(folder, version, tables["s"], tables["a"])


def stamp(folder: Path | None) -> tuple:
    """What tells one state of the installed addon from another: its folder,
    and the time and size of its manifest and of each Lua file that lists.
    Not the manifest's alone: an update writes it before the tables, and
    icons read in between stayed missing until the app was started again
    (the review of PR #392)."""
    manifest = manifest_of(folder) if folder is not None else None
    if manifest is None:
        return ()
    files = [inside(folder, name) for name in _read_manifest(_text(manifest))[1]]
    return str(folder), *(_time_and_size(path) for path in (manifest, *files))


def _time_and_size(path: Path | None) -> tuple:
    try:
        at = path.stat() if path is not None else None
    except OSError:
        at = None  # listed and not there (yet)
    return (at.st_mtime_ns, at.st_size) if at is not None else ()


def _read_manifest(text: str) -> tuple[str, list[str]]:
    """(the version, the Lua files in the order the game loads them)."""
    version, files = "", []
    for line in text.lstrip("﻿").splitlines():
        line = line.strip()
        if line.startswith("##"):
            key, _colon, value = line[2:].partition(":")
            if key.strip().lower() == "version":
                version = value.strip()
        elif line.lower().endswith(".lua") and line[0] not in ";#" and "$" not in line:
            files.append(line)
    return version, files


def _read_line(line: str, tables: dict) -> None:
    """Take one line of a Lua file into *tables* ('s' and 'a')."""
    if match := _PATH.match(line):
        table, name, path = match.groups()
        _put(tables[table], name, Icon(path) if table == "s" else None)
    elif match := _TABLE.match(line):
        table, name, path, rest = match.groups()
        _put(tables[table], name, _icon(table, path, rest))
    elif match := _ALIAS.match(line):
        table, name, other_table, other = match.groups()
        _put(tables[table], name, tables[table].get(other) if table == other_table else None)


def _put(table: dict, name: str, icon: Icon | None) -> None:
    """Set *name*'s icon. One the app cannot show takes an earlier one away,
    as it does in the game, rather than leave a picture its player has
    replaced."""
    if icon is not None and icon.path.startswith(ADDON + "/"):
        table[name] = icon
    else:
        table.pop(name, None)


def _icon(table: str, path: str, rest: str) -> Icon | None:
    """The Icon of a { } entry: the numbers after its path are the frames
    (columns, rows, frames a second) of a moving one, then the cut."""
    try:
        numbers = [float(n) for n in rest.split(",") if n.strip()]
    except ValueError:
        return None
    if not all(map(math.isfinite, numbers)):  # a number of over 308 digits
        return None
    columns, rows, fps = 1, 1, 0.0
    if table == "a":
        if len(numbers) < 3:
            return None
        columns, rows, fps = int(numbers[0]), int(numbers[1]), min(numbers[2], MAX_FPS)
        numbers = numbers[3:]
    if columns < 1 or rows < 1 or len(numbers) not in (0, 6):
        return None
    return Icon(path, columns, rows, fps, tuple(numbers))


# The names Windows keeps for its devices, in every folder (Microsoft's
# "Naming Files, Paths, and Namespaces"); ¹, ² and ³ count as digits there
_DEVICES = frozenset(("CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$",
                      *(port + n for port in ("COM", "LPT") for n in "0123456789¹²³")))

# Set in the tag of a Windows reparse point that stands for another place:
# a symbolic link, a junction (measured: a junction's tag is 0xA0000003).
# A file a sync client has yet to fetch is a reparse point of another kind,
# without this bit by Windows' headers (IO_REPARSE_TAG_CLOUD, 0x9000001A),
# and stays a file here. Not measured: the installed addon holds none
_NAME_SURROGATE = 0x20000000


def inside(folder: Path, name: str) -> Path | None:
    """The file *name* names in *folder*; None when its text, or a link in
    the folder, says it is no file of the folder (see the module)."""
    name = name.replace("\\", "/")
    parts = [part for part in name.split("/") if part not in ("", ".")]
    if name.startswith("/") or any(map(_no_name_of_a_file, parts)):
        return None  # by its text: the disk is not asked
    try:
        path = folder
        for part in parts:
            path = path / part
            if _is_link(path):
                return None  # not followed: where it leads is not asked
        return path
    except (OSError, ValueError):
        return None


def _no_name_of_a_file(part: str) -> bool:
    """Whether a part of a name is, by its text, other than the name of a
    file or a folder in the addon's folder (see the module)."""
    return (part.endswith((".", " ")) or ":" in part
            or part.partition(".")[0].rstrip(" ").upper() in _DEVICES)


def _is_link(path: Path) -> bool:
    """Whether the entry at *path* is a link to another place. The entry
    itself is asked for, which the disk answers without following it."""
    try:
        entry = os.lstat(path)
    except FileNotFoundError:
        return False  # nothing there, so nothing to follow
    return stat.S_ISLNK(entry.st_mode) or bool(getattr(entry, "st_reparse_tag", 0) & _NAME_SURROGATE)


def _text(path: Path) -> str:
    return (_bytes(path) or b"").decode("utf-8", errors="replace")


def _bytes(path: Path) -> bytes | None:
    """The whole of a file, None when it is too long or cannot be read."""
    try:
        # Asked for first: read(MAX_FILE) sets that much memory aside for
        # each file, which was two thirds of the time the tables took
        if path.stat().st_size > MAX_FILE:
            return None
        return path.read_bytes()
    except (OSError, ValueError):
        return None


class Picture:
    """An icon's picture, read from its file, whose frames are decoded one
    at a time (dds_texture): frame(n) is (width, height, its pixels as
    red, green, blue, alpha)."""

    def __init__(self, data: bytes, icon: Icon):
        self._data = data
        self._texture = dds_texture.parse(data)
        x, y, width, height = 0, 0, self._texture.width, self._texture.height
        if icon.cut:
            left, right, top, bottom, whole_width, whole_height = icon.cut
            if min(whole_width, whole_height) <= 0:
                raise dds_texture.DdsError("a cut of nothing")
            across, down = width / whole_width, height / whole_height
            x, y = round(left * across), round(top * down)
            width, height = round(right * across) - x, round(bottom * down) - y
        self._x, self._y = x, y
        self._columns = icon.columns
        self.frames = icon.frames
        self.width, self.height = width // icon.columns, height // icon.rows
        if max(self.width, self.height) > MAX_FRAME:
            raise dds_texture.DdsError("a frame too large to decode while the page waits")
        if (self.width < 1 or self.height < 1 or x < 0 or y < 0
                or x + width > self._texture.width or y + height > self._texture.height):
            raise dds_texture.DdsError("frames of no size, or past the picture's edge")

    def frame(self, number: int) -> tuple[int, int, bytes]:
        row, column = divmod(number % self.frames, self._columns)
        pixels = dds_texture.decode(self._data, self._texture,
                                    self._x + column * self.width, self._y + row * self.height,
                                    self.width, self.height)
        return self.width, self.height, pixels


def read_picture(book: IconBook, icon: Icon) -> Picture | None:
    """*icon*'s Picture from the book's folder; None when the file is not
    there, is outside the folder or is no picture the app can read."""
    if book.folder is None:
        return None
    path = inside(book.folder, icon.path.removeprefix(ADDON + "/"))
    data = _bytes(path) if path is not None else None
    if data is None:
        return None
    try:
        return Picture(data, icon)
    except dds_texture.DdsError:
        return None
