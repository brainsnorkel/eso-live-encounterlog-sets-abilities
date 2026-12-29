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
because no one stands there. The floor is cool and the stone warm, a little,
so the two part at a glance and not by lightness alone.

A picture is three grey ones under each other, all of one size: how lit each
point is, what it is (0 stone, half ground that is not the room's floor, full
the floor) and how solid it is, 0 where there is nothing. The colours are put
on here, once for a theme, with tables and Qt's own compositing: the app has no
numpy. So one picture serves both themes and the palette's own surface.

The lines of the walls (positions_walls) are left out where a room is drawn:
they come from the coarse map and would run beside the edges they stand for.
The small map keeps the grey map, since it shows the whole place.
"""

from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter

import map_rooms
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
KEPT = 2                              # coloured pictures, the last drawn: a room in both views, 19 MB


def ground(map_id, fitted) -> Room | None:
    """The room to draw a fight with this fitted box on, None for none."""
    room = map_rooms.room_of(map_id, fitted)
    return Room(room) if room is not None and room.picture(False).is_file() \
        and room.picture(True).is_file() else None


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
    """One room, with the interface of positions_shade.Shade."""

    def __init__(self, room: map_rooms.Room):
        self.room = room

    def __eq__(self, other) -> bool:
        return isinstance(other, Room) and other.room == self.room

    def __hash__(self) -> int:
        return hash(self.room)

    def paint(self, painter: QPainter, colours: dict, dark: bool, at, size,
              tilted: bool = False) -> None:
        """Over the whole of a widget of this *size*, as Shade.paint."""
        area = QRectF(0, 0, size.width(), size.height())
        painter.fillRect(area, tone(colours, VOID[bool(dark)]))
        image = _coloured(self.room, tilted, colours, bool(dark))
        if image is None:
            return
        whole = self.place(at, tilted)
        seen = area & whole
        if seen.isEmpty():
            return
        wide, high = image.width() / whole.width(), image.height() / whole.height()
        painter.save()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(seen, image, QRectF((seen.x() - whole.x()) * wide, (seen.y() - whole.y()) * high,
                                              seen.width() * wide, seen.height() * high))
        painter.restore()

    def place(self, at, tilted: bool) -> QRectF:
        """Where the whole picture lies on the widget."""
        scale, ox, oy = at
        x0, x1, y0, y1 = self.room.box
        if not tilted:
            return QRectF(ox + x0 * scale, oy + y0 * scale, (x1 - x0) * scale, (y1 - y0) * scale)
        left, right, top, _bottom = tilt.Projection(scale, ox, oy, True).bounds(self.room.box)
        wide = right - left
        return QRectF(left, top - self.room.pad * wide, wide, self.room.high * wide)


_kept: OrderedDict = OrderedDict()


def forget() -> None:
    _kept.clear()


def _coloured(room: map_rooms.Room, tilted: bool, colours: dict, dark: bool) -> QImage | None:
    """The room's picture in the theme's colours; None when it cannot be read."""
    key = (room.key, bool(tilted), dark, colours["base"].rgb(), colours["ink"].rgb())
    if key not in _kept:
        layers = QImage(str(room.picture(tilted)))
        if layers.isNull() or layers.height() % 3:
            return None
        _kept[key] = _painted(layers.convertToFormat(QImage.Format_Grayscale8), tables(colours, dark))
    _kept.move_to_end(key)
    while len(_kept) > KEPT:
        _kept.popitem(last=False)
    return _kept[key]


def _painted(layers: QImage, colours: tuple) -> QImage:
    wide, high = layers.width(), layers.height() // 3

    def layer(number: int, table: list) -> QImage:
        """One of the three, its greys given these colours. The slice is a
        copy with a name of its own while its bytes are read."""
        part = layers.copy(0, number * high, wide, high)
        image = QImage(part.constBits(), wide, high, part.bytesPerLine(), QImage.Format_Indexed8)
        image.setColorTable(table)
        return image.convertToFormat(QImage.Format_ARGB32_Premultiplied)

    def mask(number: int, share) -> QImage:
        return layer(number, [QColor(0, 0, 0, max(0, min(255, round(255 * share(g / 255)))))
                              .rgba() for g in range(256)])

    floor, other, stone = (layer(0, [value | 0xFF000000 for value in table]) for table in colours)
    out = stone
    painter = QPainter()
    for over, share in ((other, lambda k: 1 - abs(2 * k - 1)), (floor, lambda k: 2 * k - 1)):
        painter.begin(over)
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        painter.drawImage(0, 0, mask(1, share))
        painter.end()
        painter.begin(out)
        painter.drawImage(0, 0, over)
        painter.end()
    painter.begin(out)
    painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    painter.drawImage(0, 0, mask(2, lambda k: k))
    painter.end()
    return out
