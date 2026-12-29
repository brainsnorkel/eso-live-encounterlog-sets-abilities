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

In the isometric view (positions_tilt) the map's square is a diamond. The
coloured picture is turned into it once for a theme and kept, at TILT_SHARP of
its pixels to one of the map's, on the paper's tone; a paint stretches the part
in view of that upright picture, as the flat view does with its own. Turned at
every paint instead, the repaint took twice as long (positions_tilt has the
figures). Only the TILTED_KEPT maps drawn last keep a tilted picture.
"""

from __future__ import annotations

import math
from functools import lru_cache

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QTransform

from gui import instance_art
from gui import positions_tilt as tilt
from map_outlines import SHADE_PAPER

# (the darkest tone, bare paper, the lightest), each the share of the ink in
# the surface, below 0 that of black; light, dark
ENDS = {False: (0.14, 0.07, 0.0), True: (-0.42, 0.0, 0.048)}
# The picture kept for the isometric view (Shade._tilted): its pixels to one of
# the map's picture straight across the screen (half as many up and down), and
# how many maps keep one, the last drawn. A 448 px map's is 1268 x 634 px, 3.2 MB
TILT_SHARP = 2
TILTED_KEPT = 2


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
        self._slanted = (None, None, 0.0, 0.0)   # (what for, the tilted picture, the map's size on it)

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

    def _tilted(self, colours: dict, dark: bool):
        """(the coloured picture through the isometric view's tilt, how wide
        and how high the map is on it): made once for a theme and kept, on
        the paper's tone, which the canvas has round the map. TILT_SHARP of
        its pixels to one of the picture's straight across the screen and
        half as many up and down it, so the turn loses next to none of it."""
        image, paper = self._coloured(colours, dark)
        key = self._drawn[0]
        if self._slanted[0] != key:
            turn = tilt.Projection(TILT_SHARP, 0.0, 0.0, True)
            left, right, top, bottom = turn.bounds((0, image.width(), 0, image.height()))
            out = QImage(math.ceil(right - left), math.ceil(bottom - top), QImage.Format_RGB32)
            out.fill(paper)
            painter = QPainter(out)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.translate(-left, -top)
            painter.setTransform(QTransform(*turn.matrix()), True)
            painter.drawImage(0, 0, image)
            painter.end()
            self._slanted = (key, out, right - left, bottom - top)
        _keep_tilted(self)
        return self._slanted[1:]

    def paint(self, painter: QPainter, colours: dict, dark: bool, at, size,
              tilted: bool = False) -> None:
        """Over the whole of a widget of this *size* whose transform is *at*:
        scale, x origin, y origin; *tilted*: in the isometric view
        (positions_tilt), where the map's square is a diamond and the
        picture kept for it is stretched upright into the diamond's bounds."""
        image, paper = self._coloured(colours, dark)
        area = QRectF(0, 0, size.width(), size.height())
        painter.fillRect(area, paper)
        scale, ox, oy = at
        if tilted:
            image, wide, high = self._tilted(colours, dark)
            left, right, top, bottom = tilt.Projection(scale, ox, oy, True).bounds((0, 1, 0, 1))
            whole = QRectF(left, top, right - left, bottom - top)
        else:
            wide, high = image.width(), image.height()
            whole = QRectF(ox, oy, scale, scale)
        seen = area & whole
        wide, high = wide / whole.width(), high / whole.height()
        painter.save()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(seen, image, QRectF((seen.x() - whole.x()) * wide, (seen.y() - whole.y()) * high,
                                              seen.width() * wide, seen.height() * high))
        painter.restore()


_tilted: list = []      # the Shades that keep a tilted picture, the last drawn last


def _keep_tilted(shade: Shade) -> None:
    """*shade*'s tilted picture was asked for: the TILTED_KEPT asked for last
    keep theirs, the others make theirs again when they are next drawn."""
    if shade in _tilted:
        _tilted.remove(shade)
    _tilted.append(shade)
    while len(_tilted) > TILTED_KEPT:
        _tilted.pop(0)._slanted = (None, None, 0.0, 0.0)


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
