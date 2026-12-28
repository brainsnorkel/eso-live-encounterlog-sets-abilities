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

The small map itself is always seen from above, north up. In the canvas's
isometric view (positions_tilt) the part of the map the canvas shows is a
rectangle turned half a right angle, and that slanted shape is the mark
(set_view's quad, shape): the upright rectangle round it holds places the
canvas does not show, half its area at the least. It keeps
the rectangle's rules: spread from its middle to MARK_LEAST_PX, and cut at the
picture's edge. Where the reader drags past the edge and the cut leaves less
than MARK_LEAST_PX either way, the mark is a square of MARK_LEAST_PX that
stays at the edge, at the point nearest to the slanted area. The upright
rectangle of the area's bounds was drawn there first, and marked much more
than the canvas showed: 959 px2 on a small map of 200 px where 84 px2 were in
view, one drag after the slanted shape had marked 157, and 584 px2 with
nothing in view.

Where it goes (TableSide). Under the table, not in a corner of the canvas:
on 8 of the study's 38 fights no corner stayed free of marks. Since the
panel of the selected player's hits came under the table (#446), the
table is as high as its players' and bosses' rows and the panel has the
rest, and the small map stands in the panel's bottom right corner, square,
up to MOST_PX, where the panel keeps the width of its columns: the panel
goes first, and there is no small map when the room left is under
LEAST_PX. At the default size and 100% text both fit (positions_window
has the measures); at 150% the panel takes the width. The table keeps
TABLE_LEAST_ROWS and the panel PANEL_LEAST_LINES before either scrolls,
the mock-up's six. An add has a row only while it is selected or ticked,
and a ticked add's comes and goes as the fight plays, so the table's
height is worked out from the other rows, with SPARE_ROWS kept for the
first such add and the height of the sideways scroll bar always: what does
not fit scrolls, and the small map stays where it is. The boss bars above
take a line for each boss unit there at the moment, so the room of the
lines this fight may still bring is kept too (keep): when a second Reef
Guardian comes, the panel gives way, and the small map, at the bottom,
does not move. The three are placed by hand and not by a layout, because
a layout would add the small map's height to the window's least height.
Before the panel, the small map was under the table, in the room its rows
left.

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

import math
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
# With the panel of hits under the table (#446): the table's rows shown at
# least, and the panel's lines kept (its heading, sums, header and rows)
TABLE_LEAST_ROWS = 3
PANEL_LEAST_LINES = 6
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


def _cut(points: list, left: float, top: float, right: float, bottom: float) -> list:
    """A convex shape's corners (x, y), in order, cut to a rectangle: one
    side of it after the other (Sutherland and Hodgman's way)."""
    for axis, limit, keeps_less in ((0, left, False), (0, right, True),
                                    (1, top, False), (1, bottom, True)):
        def inside(point, axis=axis, limit=limit, keeps_less=keeps_less):
            return point[axis] <= limit if keeps_less else point[axis] >= limit
        out = []
        for a, b in zip(points, points[1:] + points[:1]):
            if inside(a) != inside(b):
                share = (limit - a[axis]) / (b[axis] - a[axis])
                crossing = (a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share)
                out += [a, crossing] if inside(a) else [crossing]
            elif inside(a):
                out.append(a)
        points = out
        if not points:
            break
    return points


def _nearest(points: list, left: float, top: float, right: float, bottom: float) -> tuple[float, float]:
    """The point of a rectangle nearest to a convex shape (its corners, in
    order) that lies outside it: the nearest of the shape's corners brought
    into the rectangle, or the rectangle's corner nearest to a side of the
    shape."""
    best = (math.inf, (left, top))
    for x, y in points:
        at = (min(max(x, left), right), min(max(y, top), bottom))
        best = min(best, (math.hypot(at[0] - x, at[1] - y), at))
    for corner in ((left, top), (right, top), (right, bottom), (left, bottom)):
        for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
            dx, dy = bx - ax, by - ay
            long = dx * dx + dy * dy
            share = ((corner[0] - ax) * dx + (corner[1] - ay) * dy) / long if long > 0 else 0.0
            share = min(max(share, 0.0), 1.0)
            best = min(best, (math.hypot(corner[0] - ax - dx * share, corner[1] - ay - dy * share),
                              corner))
    return best[1]


class SmallMap(QWidget):
    """The small map (see the module): a Place and the part of it the
    canvas shows."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._place: Place | None = None
        self._view = None                # (x0, x1, y0, y1) of the map the canvas shows
        self._quad = None                # its four corners, where the canvas's view is tilted
        self._lines = (None, None)       # (what it was drawn for, the image)
        self._drawn = None               # the rectangle last asked to be painted
        self._drawn_shape = None         # and the slanted shape, as its corners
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

    def set_view(self, view, quad=None) -> None:
        """The part of the map the canvas shows, None for none; painted
        again only when the rectangle moves with it. *quad*: where the
        canvas's view is tilted (the isometric view), the four corners of
        what it shows (PositionsCanvas.visible_quad), of which *view* is the
        bounds: the mark is then that slanted shape (shape). None seen from
        above."""
        self._view = view
        self._quad = quad if view is not None else None
        mark, drawn = self.mark(), self._drawn
        shape, slanted = self._corners(), self._drawn_shape
        if mark is None or drawn is None:
            moved = mark is not drawn
        else:
            moved = any(abs(a - b) >= MOVED_PX
                        for a, b in zip(mark.getCoords(), drawn.getCoords()))
        if shape is None or slanted is None or len(shape) != len(slanted):
            moved = moved or shape is not slanted
        else:
            moved = moved or any(abs(a - b) >= MOVED_PX for one, two in zip(shape, slanted)
                                 for a, b in zip(one, two))
        if moved:
            self._drawn, self._drawn_shape = mark, shape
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

    def shape(self) -> QPolygonF | None:
        """The mark of a tilted view as drawn (see the module): the slanted
        area of the map the canvas shows. None for a view seen from above,
        whose mark is the rectangle (mark)."""
        corners = self._corners()
        return None if corners is None else QPolygonF([QPointF(x, y) for x, y in corners])

    def _corners(self) -> list | None:
        """shape's corners, each (x, y): the view's four on the small map,
        spread from their middle until the shape is MARK_LEAST_PX wide and
        high, then cut at the picture's edge. Where that leaves less than
        MARK_LEAST_PX either way (the reader dragged past the edge), a
        square of MARK_LEAST_PX round what it leaves, or, where it leaves
        nothing, at the picture's point nearest to the shape: the mark stays
        at the edge, towards where the canvas looks (see the module)."""
        at = self.transform()
        if at is None or self._view is None or self._quad is None:
            return None
        scale, ox, oy = at
        points = [(ox + x * scale, oy + y * scale) for x, y in self._quad]
        xs, ys = [x for x, _y in points], [y for _x, y in points]
        wide, high = max(xs) - min(xs), max(ys) - min(ys)
        if 0 < min(wide, high) < MARK_LEAST_PX:
            grow, cx, cy = MARK_LEAST_PX / min(wide, high), sum(xs) / 4, sum(ys) / 4
            points = [(cx + (x - cx) * grow, cy + (y - cy) * grow) for x, y in points]
        edge = MARK_PX / 2
        room = (edge, edge, self.width() - edge, self.height() - edge)
        cut = _cut(points, *room)
        if cut:
            xs, ys = [x for x, _y in cut], [y for _x, y in cut]
            if min(max(xs) - min(xs), max(ys) - min(ys)) >= MARK_LEAST_PX - 1e-6:
                return cut
            cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        else:
            cx, cy = _nearest(points, *room)
        left = min(max(cx - MARK_LEAST_PX / 2, room[0]), max(room[0], room[2] - MARK_LEAST_PX))
        top = min(max(cy - MARK_LEAST_PX / 2, room[1]), max(room[1], room[3] - MARK_LEAST_PX))
        right, bottom = min(left + MARK_LEAST_PX, room[2]), min(top + MARK_LEAST_PX, room[3])
        return [(left, top), (right, top), (right, bottom), (left, bottom)]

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
        shape = self._drawn_shape = self._corners()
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
        if shape is None:
            painter.drawRect(mark)
        else:
            painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in shape]))


class TableSide(QWidget):
    """The table as high as its players' and bosses' rows, the *panel* of
    the selected player's hits under it (#446), and the small map in the
    panel's corner where there is room for both (see arrange)."""

    def __init__(self, table, small_map: SmallMap, panel, parent=None):
        super().__init__(parent)
        self.table, self.small_map, self.panel = table, small_map, panel
        self._rows = 0
        self._kept = 0
        for part in (table, panel, small_map):
            part.setParent(self)
        self.setSizePolicy(table.sizePolicy())

    def set_rows(self, rows: int) -> None:
        """How many rows the players and the bosses have."""
        self._rows = rows
        self.arrange()

    def keep(self, room: int) -> None:
        """How much lower the side may get while the fight plays, which
        the table's height and the small map's size leave free (see the
        module)."""
        if room != self._kept:
            self._kept = room
            self.arrange()

    def rows_height(self) -> int:
        """The table's height for its players' and bosses' rows, SPARE_ROWS
        more, its header, frame and sideways scroll bar."""
        table = self.table
        rows = (self._rows + SPARE_ROWS) * table.verticalHeader().defaultSectionSize()
        return (rows + table.horizontalHeader().sizeHint().height() + 2 * table.frameWidth()
                + table.horizontalScrollBar().sizeHint().height())

    def arrange(self) -> None:
        """The table as high as its rows, no lower than TABLE_LEAST_ROWS
        and no higher than leaves PANEL_LEAST_LINES for the panel under
        it; the panel in the rest. The small map in the panel's bottom
        right corner, as wide as it is high, up to MOST_PX, while that
        leaves the panel the width of its columns (its sizeHint): the
        panel goes first and the small map gives way (#446). The boss
        bars' lines to come (keep) are taken from the panel, which has
        rows to spare: the table's height and the small map's size are
        worked out without them, and the small map stands at the bottom,
        so that a line more moves neither (see the module). The small map
        comes only once the table has all its rows: in the room a squeezed
        table leaves, it moved as the lines came. That once followed from
        the panel's least lines being lower than LEAST_PX, which holds for
        a 14 px font at 100% text but not for macOS's 15 px one (PR #510's
        first macOS run: 6 lines of 19 px, 114) nor at 150% text."""
        table, panel, small_map = self.table, self.panel, self.small_map
        line = panel.fontMetrics().height() + 4
        least = (table.horizontalHeader().sizeHint().height() + 2 * table.frameWidth()
                 + TABLE_LEAST_ROWS * table.verticalHeader().defaultSectionSize()
                 + table.horizontalScrollBar().sizeHint().height())
        room = self.height() - self._kept
        tall = self.rows_height() if self._rows else least
        tall = min(self.height(), max(least, min(tall, room - GAP_PX - PANEL_LEAST_LINES * line)))
        table.setGeometry(0, 0, self.width(), tall)
        top = tall + GAP_PX
        left = max(0, self.height() - top)
        side = min(room - top, MOST_PX, self.width() - panel.sizeHint().width() - GAP_PX)
        whole = bool(self._rows) and tall >= self.rows_height()
        beside = small_map.place() is not None and whole and side >= LEAST_PX
        wide = self.width() - (side + GAP_PX if beside else 0)
        panel.setGeometry(0, top, wide, left)
        panel.setVisible(left > 0)
        if beside:
            small_map.setGeometry(wide + GAP_PX, self.height() - side, side, side)
        small_map.setVisible(bool(beside))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.arrange()

    def sizeHint(self) -> QSize:
        return self.table.sizeHint()

    def minimumSizeHint(self) -> QSize:
        return self.table.minimumSizeHint()
