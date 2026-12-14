"""
The small map under the positions window's table (issue #417; the study is
#386): the walls of the whole place the fight was in, with a rectangle where
the picture beside it looks.

Design: Where in the dungeon it was. The canvas shows where everyone stood in
the room, and not where in the place that is. The lines are the walls
of the game's own map of it (map_outlines), by the texture path its
MAP_CHANGED line names and never by the map's name: every map of Sanity's
Edge and of Dreadsail Reef has the zone's. They are in shares of the map, as
the log's places are, so nothing is converted. The walls are drawn in
one thin neutral line, on the map's grey picture where it has one
(positions_shade, #438). Pieces smaller than CRUMB of the map are left out,
which at this size read as dirt.

What it shows is decided once for each fight and map (place_of), so that
nothing of it but the rectangle moves while the fight plays: the place's
walls and the fitted view together, with a little room round them. Where the
fitted view is over WORTH of that, there is no small map, which would only
repeat the picture. In a fight whose view follows the group
(positions_trails.FollowView) the group's usual view is compared, not the
whole fight's area: those are the fights it helps most. Of the 3,143 views of the
2,988 boss fights of 20 s or more in the maintainer's logs (a fight has one
for each map), 90% have a small map by this rule, with no view taken to
follow.

The rectangle is the part of the map the canvas shows, its margins with it:
zooming, panning and the view that follows the group move it. It is never
smaller than MARK_LEAST_PX, or it could not be found on a large map (the
study's had 10 px and one judge asked for 12), and is cut at the picture's
edge, where it stays when the reader drags past it. Its violet is no mark's
colour on the canvas: 5.7:1 on the light surface and 6.5:1 on the dark one.
With seven units ticked, the seventh's trail and name there have a violet near
it (CIEDE2000 6.4 in the light theme, 11.2 in the dark). Those are lines on the
canvas, and this is a filled rectangle on another picture.

Where it goes (TableSide). Under the table, not in a corner of the canvas:
on 8 of the study's 38 fights no corner stayed free of marks. It takes the
room the players' and bosses' rows leave, up to MOST_PX, and there is none
when that is under LEAST_PX: it goes before it makes those rows scroll. An
add has a row only while it is selected or ticked, and a ticked add's comes
and goes as the fight plays, so the room is worked out from the other rows,
with SPARE_ROWS kept for the first such add and the height of the sideways
scroll bar always: what does not fit scrolls, and the small map stays where
it is. The boss bars above take a line for each boss unit there at the moment,
so the room of the lines this fight may still bring is kept too (keep): when a
second Reef Guardian comes, the table gives way and not the small map. The
two are placed by hand and not by a layout, because a layout
would add the small map's height to the window's least height.

Playback repaints the canvas 30 times a second, and usually only the
rectangle moves, if anything. So the lines are drawn once, into an image
kept for the size, the screen and the colours, and the widget is repainted
only when the rectangle has moved by MOVED_PX. A frame then takes 0.04 ms
more, and 0.2 ms when it paints (1.6 ms at 791 x 320 px and device pixel
ratio 2), measured on Xoryn, whose view moves. The first moment on a map
reads its walls: 1 ms at the median, 2.4 at most over 190 maps.

To a screen reader it has a name and a description: the map's name from the
log, and that the rectangle marks the fight. It takes no focus and no click.
"""

from __future__ import annotations

from typing import NamedTuple

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

import map_outlines
from gui.plain_text import plain_tip
from gui.positions_canvas import colors, is_dark

# The settings' key of Show's Map, named Map outline in 0.62.0
CONFIG_KEY = "positions.map_outline"

CRUMB = 0.05         # of the map: a piece smaller than this is left out
WORTH = 0.5          # the view's share of the place from which there is no small map
ROOM = 0.04          # the room round the place, a share of its longer side
LEAST_PX = 110       # no small map lower or narrower than this
MOST_PX = 320        # nor one higher
GAP_PX = 6           # between the table and it
SPARE_ROWS = 1       # of the table, kept for an add's
LINE_PX, LINE_ALPHA = 1.2, 0.65
MARK_LEAST_PX = 12
MARK_PX, MARK_FILL_ALPHA = 2.0, 0.18
MOVED_PX = 0.25
# The rectangle, keyed {False: light, True: dark} (the module has the contrast)
MARK_COLORS = {False: "#7c3aed", True: "#c4a1ff"}

NAME = "Small map"


class Place(NamedTuple):
    """What the small map shows: the *walls* drawn, the *box* (x0, x1, y0,
    y1) of the map they and the fitted view lie in, and the grey map under
    them (positions_shade.Shade or None)."""
    walls: tuple
    box: tuple
    shade: object = None


def longer_side(box) -> float:
    return max(box[1] - box[0], box[3] - box[2])


def _size_of(wall) -> float:
    xs, ys = [x for x, _y in wall], [y for _x, y in wall]
    return max(max(xs) - min(xs), max(ys) - min(ys))


def place_of(texture: str, fitted, usual: float | None = None, shade=None) -> Place | None:
    """The small map of the map with this *texture* for a fight whose
    *fitted* view is that box, or None when there is nothing to show: no
    walls, or a view of over WORTH of the place. *usual*: the side of the
    group's usual view, where the view follows it. *shade*: the map's grey
    picture."""
    if fitted is None:
        return None
    walls = tuple(wall for wall in map_outlines.walls(texture) if _size_of(wall) > CRUMB)
    if not walls:
        return None
    xs = [x for wall in walls for x, _y in wall]
    ys = [y for wall in walls for _x, y in wall]
    x0, x1 = min(min(xs), fitted[0]), max(max(xs), fitted[1])
    y0, y1 = min(min(ys), fitted[2]), max(max(ys), fitted[3])
    room = ROOM * max(x1 - x0, y1 - y0)
    box = (x0 - room, x1 + room, y0 - room, y1 + room)
    view = longer_side(fitted) if usual is None else usual
    return None if view > WORTH * longer_side(box) else Place(walls, box, shade)


def describe(name: str) -> str:
    """The small map in words, for a screen reader and its hover."""
    return f"Map of {name or 'the place'}: the rectangle marks the fight"


def _kept(low: float, high: float, start: float, end: float) -> tuple[float, float]:
    """*low* to *high* cut to *start* to *end*, and never shorter than
    MARK_LEAST_PX there."""
    low, high = min(max(low, start), end), min(max(high, start), end)
    if high - low < MARK_LEAST_PX:
        low = min(max((low + high - MARK_LEAST_PX) / 2, start), max(start, end - MARK_LEAST_PX))
        high = min(low + MARK_LEAST_PX, end)
    return low, high


class SmallMap(QWidget):
    """The small map (see the module): a Place and the part of it the
    canvas shows."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._place: Place | None = None
        self._view = None                # (x0, x1, y0, y1) of the map the canvas shows
        self._lines = (None, None)       # (what it was drawn for, the image)
        self._drawn = None               # the rectangle last asked to be painted
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setAccessibleName(NAME)
        self.setVisible(False)

    def place(self) -> Place | None:
        return self._place

    def set_place(self, place: Place | None, name: str = "") -> None:
        """Show *place*, of the map the log calls *name*."""
        words = describe(name) if place is not None else ""
        if words != self.accessibleDescription():
            self.setAccessibleDescription(words)
            self.setToolTip(plain_tip(words))
        if place is not self._place:
            self._place = place
            self.update()

    def set_view(self, view) -> None:
        """The part of the map the canvas shows, None for none; painted
        again only when the rectangle moves with it."""
        self._view = view
        mark, drawn = self.mark(), self._drawn
        if mark is None or drawn is None:
            moved = mark is not drawn
        else:
            moved = any(abs(a - b) >= MOVED_PX
                        for a, b in zip(mark.getCoords(), drawn.getCoords()))
        if moved:
            self._drawn = mark
            self.update()

    def transform(self):
        """(scale, x origin, y origin) taking the map to the widget, the
        place in its middle; None without a place."""
        if self._place is None:
            return None
        x0, x1, y0, y1 = self._place.box
        scale = min(self.width() / (x1 - x0), self.height() / (y1 - y0))
        return (scale, (self.width() - (x0 + x1) * scale) / 2,
                (self.height() - (y0 + y1) * scale) / 2)

    def mark(self) -> QRectF | None:
        """The rectangle as drawn (see the module)."""
        at = self.transform()
        if at is None or self._view is None:
            return None
        scale, ox, oy = at
        x0, x1, y0, y1 = self._view
        edge = MARK_PX / 2
        left, right = _kept(ox + x0 * scale, ox + x1 * scale, edge, self.width() - edge)
        top, bottom = _kept(oy + y0 * scale, oy + y1 * scale, edge, self.height() - edge)
        return QRectF(QPointF(left, top), QPointF(right, bottom))

    def _outline(self, colours) -> QImage:
        """The walls on the surface, drawn once (see the module)."""
        ratio = self.devicePixelRatioF()
        key = (self._place, self.width(), self.height(), ratio, colours["ink"].name(),
               colours["base"].name())
        if self._lines[0] != key:
            image = QImage(max(1, round(self.width() * ratio)), max(1, round(self.height() * ratio)),
                           QImage.Format_RGB32)
            image.setDevicePixelRatio(ratio)
            image.fill(colours["base"])
            at = scale, ox, oy = self.transform()
            ink = QColor(colours["ink"])
            ink.setAlphaF(LINE_ALPHA)
            pen = QPen(ink, LINE_PX)
            pen.setJoinStyle(Qt.RoundJoin)
            painter = QPainter(image)
            painter.setRenderHint(QPainter.Antialiasing)
            if self._place.shade is not None:
                self._place.shade.paint(painter, colours, is_dark(self), at, self.size())
            painter.setPen(pen)
            for wall in self._place.walls:
                painter.drawPolyline(QPolygonF([QPointF(ox + x * scale, oy + y * scale)
                                                for x, y in wall]))
            painter.end()
            self._lines = (key, image)
        return self._lines[1]

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        dark = is_dark(self)
        colours = colors(dark, self.palette().color(QPalette.Base))
        if self._place is None:
            painter.fillRect(self.rect(), colours["base"])
            return
        painter.drawImage(0, 0, self._outline(colours))
        mark = self._drawn = self.mark()
        if mark is None:
            return
        colour = QColor(MARK_COLORS[dark])
        fill = QColor(colour)
        fill.setAlphaF(MARK_FILL_ALPHA)
        pen = QPen(colour, MARK_PX)
        pen.setJoinStyle(Qt.MiterJoin)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(pen)
        painter.setBrush(fill)
        painter.drawRect(mark)


class TableSide(QWidget):
    """The table with the small map under it, in the room its players' and
    bosses' rows leave (see the module)."""

    def __init__(self, table, small_map: SmallMap, parent=None):
        super().__init__(parent)
        self.table, self.small_map = table, small_map
        self._rows = 0
        self._kept = 0
        table.setParent(self)
        small_map.setParent(self)
        self.setSizePolicy(table.sizePolicy())

    def set_rows(self, rows: int) -> None:
        """How many rows the players and the bosses have."""
        self._rows = rows
        self.arrange()

    def keep(self, room: int) -> None:
        """How much lower the two may get while the fight plays, which the
        small map's height leaves free (see the module)."""
        if room != self._kept:
            self._kept = room
            self.arrange()

    def map_height(self) -> int:
        """The small map's height here, 0 for none."""
        table = self.table
        rows = (self._rows + SPARE_ROWS) * table.verticalHeader().defaultSectionSize()
        left = (self.height() - table.horizontalHeader().sizeHint().height() - rows
                - 2 * table.frameWidth() - table.horizontalScrollBar().sizeHint().height() - GAP_PX
                - self._kept)
        height = min(left, MOST_PX, self.width())
        return height if height >= LEAST_PX else 0

    def arrange(self) -> None:
        """Both put in their places."""
        small_map = self.small_map
        height = self.map_height() if small_map.place() is not None and self._rows else 0
        self.table.setGeometry(0, 0, self.width(),
                               self.height() - (height + GAP_PX if height else 0))
        if height:
            frame = self.table.frameWidth()
            small_map.setGeometry(frame, self.height() - height, self.width() - 2 * frame, height)
        small_map.setVisible(bool(height))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.arrange()

    def sizeHint(self) -> QSize:
        return self.table.sizeHint()

    def minimumSizeHint(self) -> QSize:
        return self.table.minimumSizeHint()
