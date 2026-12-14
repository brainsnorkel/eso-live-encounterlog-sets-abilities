"""
The ground under the marks of the positions canvas, and under the small map's
walls: the game's map of the place in flat grey (issue #438).

Design: The room, barely there. The walls (positions_walls) say where the room
ends, and nothing of what is in it. Under them goes the game's own picture of
the map with its colours, its paper and its fine grain taken away
(scripts/map_tracer/shade.py): platforms, steps, paths, water, and the rock
round a floor, which says on which side of a wall the room is.

It is drawn in every fight on a map that has one, whatever the walls' rule
says, and stretched over the map's own square, so a place in the log is the
same place on it. A view closer than the picture's detail shows soft patches,
or one tone: a boss's room can be 30 pixels wide in the game's own map.

It must not be read for a mark, so it is grey and has little room. Every tone
lies between two ends (ENDS), shares of the theme's ink in its surface, with
bare paper near the surface itself. The ends are where the canvas's muted text
still has 4.5:1 on them and every mark and ring 3:1. In the light theme the
darkest tone is #e0e0e0, in the dark theme the lightest is #363636. The colours
of ticked trails, the DPS graph's, have less to spare: the colour-blind set is
just over 3:1 on the bare surface, and on the paper of the light theme it would
be at 2.7. So on a grey map those trails lie on a thin edge of the bare surface
(positions_canvas.EDGE_PX) and stand against what they were chosen for. The
canvas outside the map has the paper's tone, so the map has no frame.

Where the system asks for high contrast there is no grey map, as there is no
other picture of the app's (instance_art.high_contrast). The walls are then
drawn by the bare grid's rule.

The last few pictures read are kept, each coloured once for a theme, and only
the part in view is stretched. Reading one takes 1.3 ms and colouring it 0.5 ms.
A repaint of the canvas takes 0.3 ms longer with it, and 3 ms at 1407 x 1123 and
device pixel ratio 2.
"""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from gui import instance_art
from map_outlines import SHADE_PAPER

# (the darkest tone, bare paper, the lightest), each the share of the ink in
# the surface, below 0 that of black; light, dark
ENDS = {False: (0.14, 0.07, 0.0), True: (-0.42, 0.0, 0.048)}


def tone(colours: dict, share: float) -> QColor:
    """The surface with *share* of the ink in it, or of black below 0."""
    base, other = colours["base"], colours["ink"] if share >= 0 else QColor(Qt.black)
    share = abs(share)
    return QColor(*(round(a + (b - a) * share) for a, b in
                    zip((base.red(), base.green(), base.blue()),
                        (other.red(), other.green(), other.blue()))))


def tones(colours: dict, dark: bool) -> list:
    """The colour of each grey, 0 to 255."""
    low, paper, high = ENDS[bool(dark)]
    return [tone(colours, low + (paper - low) * g / SHADE_PAPER if g < SHADE_PAPER
                 else paper + (high - paper) * (g - SHADE_PAPER) / (255 - SHADE_PAPER))
            for g in range(256)]


class Shade:
    """The grey picture of one map."""

    def __init__(self, image: QImage):
        self._grey = image.convertToFormat(QImage.Format_Grayscale8)
        self._drawn = (None, None, None)    # (what for, the coloured picture, the paper's colour)

    def _coloured(self, colours: dict, dark: bool):
        key = (bool(dark), colours["base"].rgb(), colours["ink"].rgb())
        if self._drawn[0] != key:
            table = tones(colours, dark)
            grey = self._grey
            image = QImage(grey.constBits(), grey.width(), grey.height(), grey.bytesPerLine(),
                           QImage.Format_Indexed8)
            image.setColorTable([colour.rgb() for colour in table])
            self._drawn = (key, image.convertToFormat(QImage.Format_RGB32), table[SHADE_PAPER])
        return self._drawn[1], self._drawn[2]

    def paint(self, painter: QPainter, colours: dict, dark: bool, at, size) -> None:
        """Over the whole of a widget of this *size* whose transform is *at*:
        scale, x origin, y origin."""
        image, paper = self._coloured(colours, dark)
        area = QRectF(0, 0, size.width(), size.height())
        painter.fillRect(area, paper)
        scale, ox, oy = at
        seen = area & QRectF(ox, oy, scale, scale)
        wide, high = image.width() / scale, image.height() / scale
        painter.save()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(seen, image, QRectF((seen.x() - ox) * wide, (seen.y() - oy) * high,
                                              seen.width() * wide, seen.height() * high))
        painter.restore()


def enabled() -> bool:
    """Whether a grey map is drawn at all: not in high contrast."""
    return not instance_art.high_contrast()


def read(path) -> Shade | None:
    """The picture in this file; None for none, or for one that cannot be
    read, which is tried again for the next fight."""
    try:
        return _read(str(path)) if path is not None else None
    except OSError:
        return None


@lru_cache(maxsize=8)
def _read(path: str) -> Shade:
    image = QImage(path)
    if image.isNull():
        raise OSError(path)
    return Shade(image)
