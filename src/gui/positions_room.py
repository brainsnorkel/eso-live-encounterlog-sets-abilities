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

The floor a group stands on keeps to the range of the grey map
(positions_shade.ENDS), so marks, rings and muted words read on it as they do
there. What stands or falls away round it has more light and shade (STONE),
because hardly anyone stands there: on the lightest of it a name has 3.3:1 and
a mark as little as 1.4:1. The floor is cool and the stone warm, a little,
so the two part at a glance and not by lightness alone.

A picture is three grey ones under each other, all of one size: how lit each
point is, what it is (0 stone, half ground that is not the room's floor, full
the floor) and how solid it is, 0 where there is nothing. The colours are put
on here, once for a theme, with tables and Qt's own compositing: the app has no
numpy. So one picture serves both themes and the palette's own surface.

A fight in several rooms at once has them all, each where it lies on the map,
and nothing between them. A room of several floors on one map (map_rooms says
how the floor is told) is a picture a floor. Rooms.at gives the moment's, so
stepping back shows the floor the group was on then.

The way to Xoryn is fourteen pictures that overlap, all in view when the whole
of it is. At their full size they are 130 to 170 MB in colour, for a fitted
view that draws each 80 to 370 pixels wide. So a picture is kept at the size it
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
from typing import NamedTuple

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QImageReader, QPainter

import map_rooms
from fight_reread import PLAYER_KINDS
from gui import positions_tilt as tilt
from gui.positions_shade import tone

# (in shade, in full light), keyed {False: light theme, True: dark}: the floor
# as shares of the ink in the surface, below 0 that of black, within
# positions_shade.ENDS; the stone and the void as colours
FLOOR = {False: (0.10, 0.0), True: (-0.20, 0.045)}
STONE = {False: ("#96928b", "#f0ede7"), True: ("#1a1918", "#847e74")}
VOID = {False: 0.07, True: -0.30}
FLOOR_TINT = {False: (0.985, 0.995, 1.0), True: (0.90, 0.99, 1.13)}
GROUND_TINT = (0.92, 0.97, 1.08)      # ground that is not the floor: the stone, cooler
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


def _mix(low: QColor, high: QColor, share: float, tint=(1.0, 1.0, 1.0)) -> int:
    pairs = zip((low.red(), low.green(), low.blue()), (high.red(), high.green(), high.blue()), tint)
    return QColor(*(max(0, min(255, round((a + (b - a) * share) * t))) for a, b, t in pairs)).rgb()


def tables(colours: dict, dark: bool) -> tuple:
    """The colour of each of the 256 lights on the floor, on other ground and
    on stone."""
    dark = bool(dark)
    floor = [tone(colours, share) for share in FLOOR[dark]]
    stone = [QColor(name) for name in STONE[dark]]
    return ([_mix(*floor, g / 255, FLOOR_TINT[dark]) for g in range(256)],
            [_mix(*stone, g / 255, GROUND_TINT) for g in range(256)],
            [_mix(*stone, g / 255) for g in range(256)])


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
    theme = (path, dark, colours["base"].rgb(), colours["ink"].rgb())
    key = (_size(full, wanted), *theme)
    if key not in _kept:
        # A larger one that is kept saves the reading
        image = next((image for (wide, *of), image in _kept.items() if tuple(of) == theme and wide > key[0]), None)
        if image is None:
            layers = QImage(path).convertToFormat(QImage.Format_RGB32)
            if layers.isNull() or layers.height() % 3:
                return None
            # One byte in four of a grey picture is its grey, in half the time of Qt's conversion
            image = _painted(bytes(layers.constBits())[::4], layers.width(), tables(colours, dark))
        if key[0] < image.width():
            image = image.scaledToWidth(key[0], Qt.SmoothTransformation)
        _kept[key] = image
    _kept.move_to_end(key)
    return _kept[key]


def _painted(greys: bytes, wide: int, colours: tuple) -> QImage:
    """The three layers in one picture. With the reading of the file, the
    largest room (2600 by 1584) takes 0.06 to 0.12 s, once a theme. Three
    passes of Qt's own conversions, the way it was first done, took 0.20 s."""
    size = len(greys) // 3
    high = size // wide
    light, kind, solid = (greys[start:start + size] for start in range(0, 3 * size, size))

    def lit(table: list) -> QImage:
        image = QImage(light, wide, high, wide, QImage.Format_Indexed8)
        image.setColorTable([value | 0xFF000000 for value in table])
        return image.convertToFormat(QImage.Format_ARGB32_Premultiplied)

    def keep(image: QImage, shares: bytes) -> None:
        """Only as much of the image as these shares of 255 say."""
        painter.begin(image)
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        painter.drawImage(0, 0, QImage(shares, wide, high, wide, QImage.Format_Alpha8))
        painter.end()

    painter = QPainter()
    floor, other, stone = (lit(table) for table in colours)
    for over, share in ((other, _OTHER), (floor, _FLOOR)):
        shares = kind.translate(share)
        keep(over, shares)
        painter.begin(stone)
        painter.drawImage(0, 0, over)
        painter.end()
    keep(stone, solid)
    return stone


# How solid each colour lies over the one before, for a kind of ground from 0,
# stone, to 255, the floor: the other ground is whole from half way on, under
# the floor, or the stone would show at the edge between those two
_OTHER = bytes(min(255, 2 * kind) for kind in range(256))
_FLOOR = bytes(max(0, 2 * kind - 255) for kind in range(256))
