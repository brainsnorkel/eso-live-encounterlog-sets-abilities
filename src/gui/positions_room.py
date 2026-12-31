"""
The ground of a boss's room as the game's 3D models have it (issue #562): under
the marks of the positions canvas in place of the grey map (positions_shade),
in a fight whose room has a picture (map_rooms).

Design: The room itself, quiet where the fight is. On the map of a whole trial
a boss's room is some 30 pixels wide, and the walls traced from it say little
more than that there is a room. The game's models have its true shape: the
edge of the floor, the rocks and pillars on it, and the cliffs, walls and
columns round it. scripts/extract_boss_rooms.py draws them once from above and
once in the isometric view's tilt, and says how.

The rooms have the game's textures. The first pictures had none, one grey for
all. Of four levels tried in Sunspire's rooms, from the textures' grain alone
to the game's own colours, Chris took the third (2026-12-30): most of the
colours, on a floor kept dark or pale. The game's own floors go from Lokkestiiz'
snow to the black stone of Lucent Citadel, and no mark could be read on all of
them. So a picture says how bright each point is in medians of its own room's
floor, or of the stone about it, and the median, the contrast and the ends are
the theme's (TONES). In the approved pictures the lightest of the dark theme's
floors went to 105: there an enemy's red had 2.2:1 on the snow. The ends are
set where every mark still has 3:1 (73 dark, 198 light), and what is brighter
bends towards them. Beside the approved pictures one sees it on the snow alone,
which has less white in it. No word lies on the ground itself: names have a
plate, and numbers their mark's body.

Those ends are greys, and the game's own colours go past them: a strong red
or orange of the same brightness has less light on the pale floor, where the
red is at its limit, and more on the dark one. The hardest mark had less than
2.85:1 on 18% of Bahsei's floor in the dark theme, on 8% of the Shaper's in the
light one, and on more than 1% of seven more rooms' (#630). So the floor's
green has a least value in the light theme, and its red and green a greatest
in the dark one (BOUNDS), and what is past it is mixed with white or black
until it is there. That keeps a point's hue: with its green alone raised, the
blood on the Shaper's floor was sand. No room has more than 1% of its floor
under 2.85:1 since. Over all the rooms it changes some 0.4% of the points, and
at most a fifth of a floor, Bahsei's in the dark theme.

The stone round the floor has more light and shade, because hardly anyone
stands there: on the lightest of it a mark has as little as 1.2:1.

A picture is four parts under each other, all of one size: how bright each
point is, its colour without the brightness, how much of it is toned as the
floor, and how solid it is, 0 where there is nothing (picture.coded). The
themes are put on here with tables and Qt's own compositing: the app has no
numpy. So one file serves both. The 72 rooms that had grey pictures are 1.3
times the size of those; baked for each theme they would be more than twice.

A fight in several rooms at once has them all, each where it lies on the map,
and nothing between them. A room of several floors on one map (map_rooms says
how the floor is told) is a picture a floor. Rooms.at gives the moment's, so
stepping back shows the floor the group was on then.

The way to Xoryn is sixteen pictures that overlap, all in view when the whole
of it is. At their full size they are 150 to 190 MB in colour, for a fitted
view that draws each 60 to 310 pixels wide. So a picture is kept at the size it
is drawn at, or up to twice that (_size), and what is kept has a limit (KEPT).
Only a zoom past the next size, or a part of the way not seen before, reads a
file again.

The lines of the walls (positions_walls) are left out where a room is drawn:
they come from the coarse map and would run beside the edges they stand for.
The small map keeps the grey map, since it shows the whole place.
"""

from __future__ import annotations

from bisect import bisect_right
from collections import OrderedDict
from math import tanh
from typing import NamedTuple

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QImageReader, QPainter

import map_rooms
from fight_reread import PLAYER_KINDS
from gui import positions_tilt as tilt
from gui.positions_shade import tone


class Tone(NamedTuple):
    """How bright one part of a room is drawn: its median, how much of the
    light and dark of the textures is kept (1 all, 0 none), and the darkest
    and the lightest it comes to, towards which it bends from half way on."""
    median: float
    contrast: float
    least: float
    most: float


# Keyed {False: light theme, True: dark}: the floor, and the stone about it
TONES = {False: (Tone(218, 0.30, 198, 248), Tone(172, 0.55, 0, 240)),
         True: (Tone(62, 0.75, 0, 73), Tone(78, 0.9, 0, 200))}
COLOUR = {False: 0.65, True: 0.85}    # how much of the game's own colours, the rest grey
RED, GREEN = 2, 1                     # of a point's four bytes
BOUNDS = {False: {GREEN: 184}, True: {RED: 118, GREEN: 79}}     # of the floor: in the light theme
#                                       at least so much, in the dark one at most
MOST = 6                              # as scripts/boss_rooms/picture.py writes them: the brightest
#                                       point in medians. Its colours are half of what they are
VOID = {False: 0.07, True: -0.30}     # the ink's share in the surface, below 0 that of black
PARTS = 4                             # of a picture, one under the other
KEPT = 64_000_000                     # bytes of coloured pictures, the last drawn: four of the largest


class Floors(NamedTuple):
    """The floors of one room, and when the group came to each but the first."""
    rooms: tuple
    times: tuple = ()


class Rooms(NamedTuple):
    """The rooms a fight was fought in, the furthest from the isometric view's
    eye first: a nearer one's walls stand before it."""
    parts: tuple

    def at(self, t: int) -> Room:
        return Room(tuple(part.rooms[bisect_right(part.times, t)] for part in self.parts))


def ground(states, frame: int) -> Rooms | None:
    """The rooms to draw a fight on in the map *frame* of its *states*, None
    for none."""
    map_id = states.frames[frame].map_id
    if not map_rooms.has_rooms(map_id):
        return None
    seconds, places = _players(states, map_id)
    parts = []
    for room in map_rooms.rooms_of(map_id, [place for players in places for place in players]):
        floors = map_rooms.floors_of(room, map_id)
        if not all(floor.picture(tilted).is_file() for floor in floors for tilted in (False, True)):
            return None
        parts.append(Floors(tuple(floors), tuple(map_rooms.floor_times(floors, seconds, places))))
    parts.sort(key=lambda part: sum(part.rooms[0].box))
    return Rooms(tuple(parts)) if parts else None


def _players(states, map_id) -> tuple:
    """The seconds of the fight, and at each where the living players are on
    this map.

    By the map and not by the frame, because each MAP_CHANGED line begins a
    frame, the same map's too: a frame's own seconds would send Xalvakka's
    group back to her first floor when her map is named again. A map with no
    second of the fight at all has one moment (_last_seen)."""
    here = {number for number, frame in enumerate(states.frames) if frame.map_id == map_id}
    seconds = list(range(states.start_ms, states.end_ms + 1, 1000))
    places: list = [[] for _second in seconds]
    for track in _player_tracks(states):
        # The columns once: each of a track's attributes is a new view
        ts, xs, ys, frames, seen = track.t, track.x, track.y, track.frame, track.seen
        health, most = track.health, track.health_max
        for place, second in zip(places, seconds):
            index = bisect_right(ts, second) - 1
            if index >= 0 and frames[index] in here and second - seen[index] <= map_rooms.SEEN_MS \
                    and not (0 < most[index] and health[index] <= 0):
                place.append((xs[index], ys[index]))
    return (seconds, places) if any(places) else _last_seen(states, here)


def _last_seen(states, here: set) -> tuple:
    """The same for a map no whole second of the fight was on, *here* its
    frames: the last time, and where the log last had each player there who
    lived. The log changes to such a map right before the fight's end, or in
    the seconds before or after it. In the maintainer's logs combat ends 0.3 to
    0.5 s after the change to Lord Falgravn's third floor three times, but the
    app joins each of those to the combat that follows."""
    times, places = [], []
    for track in _player_tracks(states):
        frames = track.frame
        index = next((index for index in reversed(range(len(frames))) if frames[index] in here), None)
        if index is not None and not (0 < track.health_max[index] and track.health[index] <= 0):
            times.append(track.t[index])
            places.append((track.x[index], track.y[index]))
    return ([max(times)], [places]) if times else ([], [])


def _player_tracks(states) -> list:
    return [track for track in states.tracks if track.unit is not None and track.unit.kind in PLAYER_KINDS]


def tables(dark: bool) -> tuple:
    """The colour of each of the 256 brightnesses of a picture, on the floor
    and on the stone, before the game's own colours."""
    def bent(value: float, tone: Tone) -> float:
        end = tone.most if value > tone.median else tone.least
        knee = (tone.median + end) / 2
        if (value - knee) * (end - knee) <= 0:
            return value
        return knee + (end - knee) * tanh((value - knee) / (end - knee))

    def grey(tone: Tone, part: int) -> int:
        value = round(bent(tone.median * (MOST * (part / 255) ** 2) ** tone.contrast, tone))
        return QColor(value, value, value).rgb()
    return tuple([grey(tone, part) for part in range(256)] for tone in TONES[bool(dark)])


class Room:
    """What a fight's rooms are at one moment, drawn in this order, with the
    interface of positions_shade.Shade."""

    def __init__(self, rooms: tuple):
        self.rooms = rooms

    def __eq__(self, other) -> bool:
        return isinstance(other, Room) and other.rooms == self.rooms

    def __hash__(self) -> int:
        return hash(self.rooms)

    def paint(self, painter: QPainter, colours: dict, dark: bool, at, size,
              tilted: bool = False) -> None:
        """Over the whole of a widget of this *size*, as Shade.paint."""
        area = QRectF(0, 0, size.width(), size.height())
        painter.fillRect(area, tone(colours, VOID[bool(dark)]))
        painter.save()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        dots, drawn = painter.device().devicePixelRatioF(), 0
        for room in self.rooms:
            whole = place(room, at, tilted)
            seen = area & whole
            image = None if seen.isEmpty() else _coloured(room, tilted, colours, bool(dark), whole.width() * dots)
            if image is None:
                continue
            drawn += 1
            wide, high = image.width() / whole.width(), image.height() / whole.height()
            painter.drawImage(seen, image, QRectF((seen.x() - whole.x()) * wide, (seen.y() - whole.y()) * high,
                                                  seen.width() * wide, seen.height() * high))
        painter.restore()
        _drop(drawn)


def place(room: map_rooms.Room, at, tilted: bool) -> QRectF:
    """Where the whole of a room's picture lies on the widget."""
    scale, ox, oy = at
    x0, x1, y0, y1 = room.box
    if not tilted:
        return QRectF(ox + x0 * scale, oy + y0 * scale, (x1 - x0) * scale, (y1 - y0) * scale)
    left, right, top, _bottom = tilt.Projection(scale, ox, oy, True).bounds(room.box)
    wide = right - left
    return QRectF(left, top - room.pad * wide, wide, room.high * wide)


_kept: OrderedDict = OrderedDict()


def forget() -> None:
    _kept.clear()
    _widths.clear()


def _drop(drawn: int) -> None:
    """The pictures over the limit, the longest unused first, but none of the
    *drawn* last: they would be read again for every frame."""
    size = sum(image.sizeInBytes() for image in _kept.values())
    while size > KEPT and len(_kept) > drawn:
        size -= _kept.popitem(last=False)[1].sizeInBytes()


_widths: dict = {}


def _wide(path: str) -> int:
    """How wide a picture is, from the head of its file. 0 when it cannot be
    read, and then it is asked again at the next paint: a virus scanner or a
    backup holds a file for a moment only."""
    if path not in _widths:
        wide = QImageReader(path).size().width()
        if wide <= 0:
            return 0
        _widths[path] = wide
    return _widths[path]


def _size(full: int, wanted: float) -> int:
    """The width to keep a picture of this *full* width at, to draw it as wide
    as *wanted*: the full one, or halved as often as it stays wide enough."""
    while full >= 2 * wanted and full > 64:
        full //= 2
    return full


def _coloured(room: map_rooms.Room, tilted: bool, colours: dict, dark: bool, wanted: float) -> QImage | None:
    """The room's picture in the theme's colours, to be drawn as wide as
    *wanted*, in pixels of the screen; None when it cannot be read."""
    path = str(room.picture(tilted))
    full = _wide(path)
    if not full:
        return None
    theme = (path, dark)
    key = (_size(full, wanted), *theme)
    if key not in _kept:
        # A larger one that is kept saves the reading
        image = next((image for (wide, *of), image in _kept.items() if tuple(of) == theme and wide > key[0]), None)
        if image is None:
            layers = QImage(path).convertToFormat(QImage.Format_RGB32)
            if layers.isNull() or layers.height() % PARTS:
                return None
            image = _painted(layers, dark)
        if key[0] < image.width():
            image = image.scaledToWidth(key[0], Qt.SmoothTransformation)
        _kept[key] = image
    _kept.move_to_end(key)
    return _kept[key]


def _painted(layers: QImage, dark: bool) -> QImage:
    """The four parts of a picture in one, in the theme's colours."""
    wide, high = layers.width(), layers.height() // PARTS
    size = wide * high
    # One byte in four of a grey picture is its grey, in half the time of Qt's conversion
    greys = bytes(layers.constBits())[::4]
    bright, floor, solid = (greys[size * part:size * (part + 1)] for part in (0, 2, 3))
    whole = QImage.Format_ARGB32_Premultiplied
    painter = QPainter()

    def lit(table: list) -> QImage:
        image = QImage(bright, wide, high, wide, QImage.Format_Indexed8)
        image.setColorTable(table)
        return image.convertToFormat(whole)

    def lay(over: QImage, on: QImage, mode, much: float = 1.0) -> None:
        painter.begin(on)
        painter.setCompositionMode(mode)
        painter.setOpacity(much)
        painter.drawImage(0, 0, over)
        painter.end()

    def keep(image: QImage, shares: bytes) -> None:
        """Only as much of the image as these shares of 255 say."""
        lay(QImage(shares, wide, high, wide, QImage.Format_Alpha8), image, QPainter.CompositionMode_DestinationIn)

    on_floor, plain = (lit(table) for table in tables(dark))
    keep(on_floor, floor)
    lay(on_floor, plain, QPainter.CompositionMode_SourceOver)
    image = layers.copy(0, high, wide, high).convertToFormat(whole)
    lay(plain, image, QPainter.CompositionMode_Multiply)
    lay(image.copy(), image, QPainter.CompositionMode_Plus)     # the file has half of each colour
    lay(plain, image, QPainter.CompositionMode_SourceOver, 1 - COLOUR[dark])
    end = 0 if dark else 255
    for part, bound in BOUNDS[dark].items():
        # How much of white or black brings each value of this part to the bound
        shares = bytes(round(255 * (value - bound) / (value - end)) if (value > bound if dark else value < bound) else 0
                       for value in range(256))
        on_floor.fill(QColor(end, end, end))
        keep(on_floor, floor)
        keep(on_floor, bytes(image.constBits())[part::4].translate(shares))
        lay(on_floor, image, QPainter.CompositionMode_SourceOver)
    keep(image, solid)
    return image
