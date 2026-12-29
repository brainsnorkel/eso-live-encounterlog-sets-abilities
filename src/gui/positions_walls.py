"""
The walls of the room under the marks of the positions canvas (issue #418;
the study is #386): the rule for when they are drawn, and how.

Design: Walls only where they help. The lines are the walls of the game's
own map (map_outlines), in shares of the map as the log's places are, so a
mark stands against them where the player stood. They are coarse: a boss's
room can be 30 pixels wide on the art they were traced from. The study's
first version drew every line it had, and two judges (AI agents) found
something misleading in about half of 21 new fights' pictures. So:

1. On the bare grid the walls are drawn only where they surround the fight
   (drawn): seen from the middle of the view they lie in at least WAYS_LEAST
   of WAYS directions, and they are not a tangle, all together at most TANGLE
   times the view's width. The view is the square on the fitted box's longer
   side, not the part of the map the canvas shows, which changes with the
   window. With this rule the judges found one misleading picture in the 21.
   Half the directions is also what one long wall close by the middle takes
   up: 36 of the 1,122 views with walls have seven or eight directions in a
   row without one. Seven of those were looked at. They show a fight beside
   the wall of a wide room, and none misleads.
   On a grey map (positions_shade, #438) only a tangle is left out. What
   misled was a line with nothing to say which side of it is the room, and
   there the ground says it. Of the 3,143 views of the boss fights of 20 s or
   more in the maintainer's logs 3,133 are on one. Walls are in view and
   drawn in 63% of them, where the first rule alone drew them in 36%.
2. They move no mark, label or badge. Nothing keeps off a wall.
3. They keep GAP_PX off every mark, from its outer edge, its ring, shield
   arc and nose with it (PositionsCanvas.wall_gaps). The gap grows with the
   text size as the marks do. Only the walls are left out there: the grid
   goes on.

Decided once. The rule is asked of a view, and the view moves: the reader
zooms, and in a fight that crosses its room it follows the group. Asked at
every view, walls would blink. So it is asked once for each fight and map, of
the fitted box of the whole fight, also where the view follows. There a moment
may then have part of a wall in view, or none. These figures are the first
rule's, from before the grey maps: in 69 of the logs the view followed in 90 of
1,159 views, the walls were drawn in 53 of those, and there the rule did not
hold for 39% of the seconds. The other way tried, two thirds of the fight's own
views, drew 21 of the 90. It left out the Assembly General's hall, and Xoryn's
had walls in one pull and none in the next. The canvas's
description says that walls are drawn only when one is in view (in_view).

How they are drawn. Right after the grid, under all the marks, in one
neutral line of LINE_PX, on a scaled display too: the ink blended into the
surface, more of it in the dark theme, where the judges asked for stronger
lines. The study's line, 1.5 pixels at 45%, looked the same as a trail in the
dark theme. This one is wider than most of a trail and fainter than it. It is blended and not see-through,
so two pieces of a wall that meet do not make a darker dot. The gaps are made
by painting the ground and the grid again over the marks' places. On the
study's heaviest fights all this adds 1.3 to 1.6 ms to a frame of playback of
4 to 9 ms, and 2 to 3.5 ms to a repaint at 1407 x 1123 and device pixel ratio 2.
In the isometric view (positions_tilt) the walls lie on the tilted ground, in a
line as wide as seen from above, and the gaps are made the other way: the
walls' own stroke is cut to the canvas less the gaps, since the grid's slanted
lines painted again under the gaps took 13 ms.

Zoomed in, the art's coarse steps turn angular. Once the map is drawn over
ROUNDED_FROM pixels wide, 3 times its art's 768, the corners are cut twice
(Chaikin) and turns of over SHARP kept as they are. Where the view follows the
group its scale goes up and down past that as the fight plays, and the lines
would jump by a pixel or two each time, so there they are always rounded. A
wall is cut into pieces of PIECE points, so that those out of sight are left
out, and each piece is made into a path once and kept for the fight, rounded or
not.
"""

from __future__ import annotations

import math
from functools import cached_property
from itertools import pairwise

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QTransform

from gui import positions_tilt as tilt

WAYS, WAYS_LEAST = 16, 8
TANGLE = 8.0
STEPS = 50                 # a wall is walked in steps of the view's side over this
GAP_PX = 3
LINE_PX = 2
LINE_SHARE = {False: 0.4, True: 0.46}   # of the ink in the surface; light, dark
ROUNDED_FROM = 3 * 768
SHARP = math.radians(50)
PIECE = 48


def drawn(walls, box, shaded: bool = False) -> bool:
    """Whether *walls* are drawn for a fight whose fitted box is *box* (rule 1
    of the module), on a grey map or not; not with no box."""
    if box is None or not walls:
        return False
    side = max(box[1] - box[0], box[3] - box[2])
    if side <= 0:
        return False
    cx, cy = (box[0] + box[1]) / 2, (box[2] + box[3]) / 2
    x0, x1, y0, y1 = cx - side / 2, cx + side / 2, cy - side / 2, cy + side / 2
    step, most = side / STEPS, TANGLE * side
    ways, length = set(), 0.0
    for wall in walls:
        for (ax, ay), (bx, by) in pairwise(wall):
            if (max(ax, bx) < x0 or min(ax, bx) > x1 or max(ay, by) < y0 or min(ay, by) > y1):
                continue
            dx, dy = bx - ax, by - ay
            long = math.hypot(dx, dy)
            parts = max(1, math.ceil(long / step))
            for k in range(parts):
                share = (k + 0.5) / parts
                x, y = ax + dx * share, ay + dy * share
                if x0 < x < x1 and y0 < y < y1:
                    length += long / parts
                    ways.add(int(math.atan2(y - cy, x - cx) / math.tau * WAYS % WAYS))
        if length > most:
            return False
    return shaded or len(ways) >= WAYS_LEAST


def rounded(wall):
    """*wall* with its corners cut twice, turns of over SHARP kept."""
    for _ in range(2):
        if len(wall) < 3:
            return wall
        out = [wall[0]]
        for (ax, ay), (x, y), (bx, by) in zip(wall, wall[1:], wall[2:]):
            turn = math.atan2(by - y, bx - x) - math.atan2(y - ay, x - ax)
            if abs((turn + math.pi) % math.tau - math.pi) > SHARP:
                out.append((x, y))
            else:
                out += [(x * 0.75 + ax * 0.25, y * 0.75 + ay * 0.25),
                        (x * 0.75 + bx * 0.25, y * 0.75 + by * 0.25)]
        wall = [*out, wall[-1]]
    return wall


def _pieces(walls) -> list:
    """(the box it lies in, its path) of each piece of the walls."""
    out = []
    for wall in walls:
        for first in range(0, len(wall) - 1, PIECE):
            part = wall[first:first + PIECE + 1]
            path = QPainterPath(QPointF(*part[0]))
            for x, y in part[1:]:
                path.lineTo(x, y)
            xs, ys = [x for x, _y in part], [y for _x, y in part]
            out.append((min(xs), max(xs), min(ys), max(ys), path))
    return out


class Walls:
    """The walls of one map, as the canvas draws them; *follows* where the
    view follows the group."""

    def __init__(self, walls, follows: bool = False):
        self.walls = walls
        self.follows = follows

    @cached_property
    def plain(self) -> list:
        return _pieces(self.walls)

    @cached_property
    def rounded(self) -> list:
        return _pieces([rounded(wall) for wall in self.walls])

    def in_view(self, view, width: float, height: float) -> bool:
        """Whether any of them is in the picture of a canvas *width* by
        *height* whose projection is *view* (positions_tilt.Projection);
        not without one.

        It is asked along the screen's own axes, where the canvas is an
        upright rectangle in both views and a wall's line still a line. It
        was asked of the box of the map that the canvas shows, which in
        the isometric view is the bounds of a slanted area and holds
        places the canvas does not: of 2,179 moments of 66 boss fights of
        six real logs whose words said that the walls are drawn, fitted
        and zoomed in, 471 had none in the picture. Seen from above it is
        that box, to the last digit."""
        if view is None:
            return False
        scale = view.scale
        box = (-view.ox / scale, (width - view.ox) / scale, -view.oy / scale, (height - view.oy) / scale)
        return any(_crosses(a, b, box) for wall in self.walls
                   for a, b in pairwise([tilt.unit(x, y) for x, y in wall] if view.tilted else wall))

    def paint(self, painter: QPainter, colours: dict, dark: bool, at, size,
              sharp: float = 1.0, tilted: bool = False) -> None:
        """Drawn on a canvas of this *size* whose transform is *at*: scale,
        x origin, y origin. *sharp* is the screen's pixels in one of the
        canvas's. *tilted*: in the isometric view (positions_tilt), where
        they lie on the tilted ground, as wide a line as seen from above,
        and the pieces left out are those outside the bounds of the slanted
        area in view. They are rounded from the same scale along the
        ground, where a step of the art is 0.79 as long on the screen."""
        view = tilt.Projection(*at, tilted)
        scale = view.scale
        x0, x1, y0, y1 = view.map_bounds(size.width(), size.height())
        # A cosmetic pen is as wide as it says in the screen's own pixels
        pen = QPen(line_colour(colours, dark), LINE_PX * sharp)
        pen.setCosmetic(True)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.save()
        painter.setTransform(QTransform(*view.matrix()), True)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        for a0, a1, b0, b1, path in (self.rounded if self.follows or scale > ROUNDED_FROM
                                     else self.plain):
            if a1 >= x0 and a0 <= x1 and b1 >= y0 and b0 <= y1:
                painter.drawPath(path)
        painter.restore()


def _crosses(a, b, box) -> bool:
    """Whether the line from *a* to *b* has a part in *box*."""
    first, last = 0.0, 1.0
    for start, end, low, high in ((a[0], b[0], box[0], box[1]), (a[1], b[1], box[2], box[3])):
        step = end - start
        if step == 0:
            if not low <= start <= high:
                return False
            continue
        one, two = sorted(((low - start) / step, (high - start) / step))
        first, last = max(first, one), min(last, two)
    return first <= last


def line_colour(colours: dict, dark: bool) -> QColor:
    share = LINE_SHARE[bool(dark)]
    ink, base = colours["ink"], colours["base"]
    return QColor(*(round(i * share + b * (1 - share))
                    for i, b in zip(ink.getRgb()[:3], base.getRgb()[:3])))


def gap_path() -> QPainterPath:
    """An empty path for the marks' gaps, which overlap."""
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)
    return path


def add_gap(path: QPainterPath, x: float, y: float, reach: float) -> None:
    path.addEllipse(QRectF(x - reach, y - reach, 2 * reach, 2 * reach))
