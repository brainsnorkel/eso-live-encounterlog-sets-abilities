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
say whether a path is inside the folder, the disk must first say what the
path really is, with its links followed, and that question is a visit of
its own: for a name that starts with two slashes it goes to the machine
the name gives. So a name that leaves the folder by its text alone is
refused unasked (``inside``): one that starts with a slash (a disk's root,
or another machine's share), one that holds a colon (a drive, or a stream
of a file), and one with a ``..`` part, also where the path would end up
inside again. Only then is the disk asked, for what the text cannot show:
a link in the folder that leads out of it. Measured on the addon of
2026-11-30 as installed: the rule refuses none of the 32 Lua files its
manifest lists and none of its 5,735 picture paths, of which none holds a
colon or a backslash or starts with a slash.
"""

from __future__ import annotations

import math
import re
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


def inside(folder: Path, name: str) -> Path | None:
    """The file *name* names in *folder*; None when it would be outside."""
    name = name.replace("\\", "/")
    if name.startswith("/") or ":" in name or ".." in name.split("/"):
        return None  # outside by its text: the disk is not asked (see the module)
    try:
        root = folder.resolve()
        path = (root / name).resolve()
        return path if path.is_relative_to(root) else None
    except (OSError, ValueError):
        return None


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
