"""
The stacks of players' icons in the Fight replay's isometric view (issue
#555), and the hover window that shows every icon of one whole.

Design: A stack is read by pointing at it, not by moving it. In the isometric
view (positions_tilt) every icon stands over its own player and is see-through,
and players on one spot are a smudge of icons: no icon leaves its player for
the sake of another's, which is decided. The badge beside them lists their
numbers and not whose icon is whose. So while the replay is paused, resting the
pointer on a stack brings up its icons side by side, solid, in number order,
each over its player's number, and who of them has no icon. Nothing on the
picture moves, and with the pointer elsewhere it is what it was, so there is no
switch for it: over 368 moments of three boss fights of one Sunspire log, both
views, icons at 1 and 4 times, not a byte differs from the pictures before.

A stack (stacks_of) is the icons whose squares overlap, from one to the next,
with everyone in a badge with one of them. One icon alone is none, in a badge
or not: the hover text there names its player as it did. Seen from above there
is none either, as a player in a badge has no icon there; and while the fight
plays there is none, since a prototype that opened then changed sides 65 times
a minute with the icons at 2 times.

It is a hover text in when it comes and goes, and a window of its own in what
it is. Qt's rest of the pointer brings it up (0.7 s; 20 ms for one soon after
another), so a pointer on its way across the picture does not. Qt's own hover
text (QToolTip) can hold pictures, and a trial put the icons in it. But it goes
where it likes: 2 px right of and the height of the mouse's cursor under the
place it is given (measured on Windows, 6.12.1), a height the app cannot ask
for, and across to the other side at the edges of the screen, by rules of its
own. It lay on the badge the reader was on the way to. It also goes of itself
after a time, and stays through a step made from the keyboard, with the icons
of the moment before.

Where it goes (spot): on the screen, off every icon, badge and mark of the
stack, and its middle as near the pointer as that leaves: over the stack or
under it, most often. By its nearest edge it went to the stack's corner in one
of six, and lay on a player who is not in the stack in 47% and on a boss in 16%
of 2,827 places tried, where it now does in 34% and 8%. Being a window, it is
never cut by the picture's edge; the prototype, painted on the picture, was, in
9 to 47% of its panels on a picture of 400 x 300.

How long it stays: while the pointer is anywhere inside the shape drawn tight
round all that is the stack's (around), so the way straight from any icon to
any number in a badge never leaves it. There the prototype closed and opened
again in 73% of tries. A click, another window in front and everything that
changes the picture, a step or a zoom, put it away (PositionsCanvas.update), and
so does the pointer on the zoom buttons, which lie in the canvas and take the
pointer without a word to it (PositionsCanvas.eventFilter). A click selects what
it did before.

A unit that is not of the stack can stand inside that shape, a boss between the
icons and the badge: the 14,258 ways measured below have 5,371 steps on one. Qt
asks for a hover text again 20 ms after a move when one was up within 2 s, so
answering it there closed the window on the way. So the pointer crosses such a
unit with the icons up, and only a rest on it of its own, as long as a first
one's (0.7 s), brings up its hover text, or the icons of its stack, instead. So
does a rest on another stack's badge, on its numbers or between them.

The words. A hover text on one of these players says who they are and how they
are, and while the icons are up that would be lost. So they are the window's
last line, for whoever is under the pointer, of the stack or not, and change as
it goes from one to the next; off all of them the last one's stay. The window is
as wide as the longest of all who stand inside the shape, so it does not change
its size under the reader's eyes.

Whose icons: the canvas's own (icon_boxes, through player_icons' gate). So with
Hide names on no other player's icon is in a stack, and one's own alone makes
none; the switch closes the window as it closes every hover text. The icons are
drawn on the canvas's own colours, on which player_icons judges whether one
needs a plate, and keep still, as on a paused picture. The keyboard has the
same in the table beside the picture: each icon before its player's name, on
the row of its number.

Measured on those fights, the replay paused every 3 s (270 moments), the
canvas 627 x 711, the pointer on every icon of every stack:

    ==========================================  ======  ======  ======
    the icons' size                             1       2       4
    ==========================================  ======  ======  ======
    moments with a stack                        193     240     268
    stacks                                      233     307     321
    with a player who has no icon               60%     60%     57%
    windows opened                              623     1,041   1,486
    every icon whole, off the stack             all     all     all
    from the stack's nearest icon, 95 of 100    33 px   36 px   42 px
    and at most (under a badge)                 47 px   64 px   76 px
    ways from an icon to a number in a badge    2,965   4,724   6,569
    closed on the way, a hover asked for at
    every step                                  none    none    none
    ==========================================  ======  ======  ======

On pictures of 400 x 300 and 1300 x 600, on screens of 1920 x 1040 and 1366 x
728, at 100% and 200% text with the icons at 4 times (5,393 windows), each is
whole and on the screen. It lies on a part of the stack on the small screen at
200% text alone, where there is no other room: in 365 of 956 windows there.

To open it takes 2.3 to 3.5 ms at the median and up to 7.9 ms in one of a
hundred, a move of the pointer with it up 0.6 to 0.8 ms and 1.9 ms. Only then does the
canvas follow the pointer at all.
"""

from __future__ import annotations

import math
from typing import NamedTuple

from PySide6.QtCore import QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QFont, QFontMetrics, QPainter, QPolygonF
from PySide6.QtWidgets import QWidget

from gui import player_icons
from gui.text_size import scaled_px

# At 100% text, in pixels
SIDE_PX = 48       # an icon's side
SPACE_PX = 8       # between two icons, and round everything in the window
LINE_GAP_PX = 6    # over the first line of words
AWAY_PX = 6        # how far the window stands from what it keeps off
PER_ROW = 6        # as a badge lists its players


class Stack(NamedTuple):
    """Players whose icons lie on one another, with everyone in a badge with
    one of them: *members*, (UnitAt, their player_icons.Face or None) in
    number order; *badges*, the boxes of the badges they are in; *boxes*, of
    all that is theirs on the picture, the icons' squares, those badges and
    the marks of the players drawn on their own."""
    members: tuple
    badges: tuple
    boxes: tuple

    def who(self) -> tuple:
        return tuple(unit.key for unit, _face in self.members)


def stacks_of(icons, piles, mark_box) -> list:
    """The Stacks of a picture. *icons*: the canvas's icon_boxes, (Placed,
    Face, square) each; *piles*: its badges; *mark_box*: gives the box of
    the mark of a player drawn on their own."""
    squares = {item.unit.key: box for item, _face, box in icons}
    faces = {item.unit.key: face for item, face, _box in icons}
    units = {item.unit.key: item.unit for item, _face, _box in icons}
    parent: dict = {key: key for key in squares}
    badge_of: dict = {}
    for pile in piles:
        for member in pile.members:
            units[member.unit.key] = member.unit
            badge_of[member.unit.key] = pile
            parent.setdefault(member.unit.key, member.unit.key)

    def root(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key
    for pile in piles:
        first = pile.members[0].unit.key
        for member in pile.members[1:]:
            parent[root(member.unit.key)] = root(first)
    keys = list(squares)
    for i, key in enumerate(keys):
        for other in keys[i + 1:]:
            if squares[key].intersects(squares[other]):
                parent[root(other)] = root(key)
    groups: dict = {}
    for key in parent:
        groups.setdefault(root(key), []).append(key)
    marks = {item.unit.key: item for item, _face, _box in icons if item.unit.key not in badge_of}
    out = []
    for group in groups.values():
        if sum(key in squares for key in group) < 2:
            continue   # one icon is no stack: the hover text there names its player
        group.sort(key=lambda key: units[key].number)
        badges = []
        for key in group:
            pile = badge_of.get(key)
            if pile is not None and pile.rect not in badges:
                badges.append(pile.rect)
        boxes = [squares[key] for key in group if key in squares]
        boxes += badges + [mark_box(marks[key]) for key in group if key in marks]
        out.append(Stack(tuple((units[key], faces.get(key)) for key in group),
                         tuple(badges), tuple(boxes)))
    return out


def around(boxes) -> QPolygonF:
    """The convex hull of *boxes*: the way straight from any place in one to
    any place in another stays in it."""
    points = sorted({(p.x(), p.y()) for box in boxes
                     for p in (box.topLeft(), box.topRight(), box.bottomLeft(), box.bottomRight())})

    def side(run):
        out: list = []
        for x, y in run:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (y - out[-2][1])
                                    - (out[-1][1] - out[-2][1]) * (x - out[-2][0])) <= 0:
                out.pop()
            out.append((x, y))
        return out[:-1]
    return QPolygonF([QPointF(x, y) for x, y in side(points) + side(reversed(points))])


def spot(size: QSize, boxes, pointer: QPoint, area: QRect, away: int) -> QPoint:
    """Where a window of *size* goes, in the coordinates of the screen, as
    everything here: inside *area*, clear of *boxes* (*away* from the one it
    stands beside), its middle as near the *pointer* as that leaves; where no
    place is clear of them, the one that covers least."""
    w, h = size.width(), size.height()
    left, top = area.left(), area.top()
    right, bottom = max(left, left + area.width() - w), max(top, top + area.height() - h)
    px, py = pointer.x(), pointer.y()
    edges = [(math.floor(box.left()), math.floor(box.top()), math.ceil(box.right()), math.ceil(box.bottom()))
             for box in boxes]
    xs = {px - w // 2} | {x for a, _b, c, _d in edges for x in (a - away - w, c + away)}
    ys = {py - h // 2} | {y for _a, b, _c, d in edges for y in (b - away - h, d + away)}
    best = None
    for x in {min(max(x, left), right) for x in xs}:
        for y in {min(max(y, top), bottom) for y in ys}:
            way = math.hypot(x + w / 2 - px, y + h / 2 - py)
            covered = sum(max(0, min(x + w, c) - max(x, a)) * max(0, min(y + h, d) - max(y, b))
                          for a, b, c, d in edges)
            key = (covered, way, y, x)
            if best is None or key < best:
                best = key
    return QPoint(best[3], best[2])


class StackTip(QWidget):
    """The window (see the module): the icons of a Stack, each over its
    player's number, a line of the players who have none, and the words the
    hover text has of the player under the pointer."""

    def __init__(self, parent=None):
        super().__init__(parent, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setFocusPolicy(Qt.NoFocus)
        self.cells: list = []          # (an icon's square, its Face, the number's box, the number)
        self.without = (QRect(), "")   # the line of who has none, and its box
        self.words = (QRect(), "")     # the words of the player pointed at, and theirs
        self._colours: dict = {}

    def fill(self, stack: Stack, words: str, every_words, font: QFont, colours: dict, widest: int) -> None:
        """Lay out *stack*, with *words* of the player pointed at.
        *every_words*: those of each of its players, so that the window is
        as wide at one of them as at another; *colours*: the canvas's;
        *widest*: as wide as the window may be."""
        self.setFont(font)
        self._colours = colours
        plain, bold = QFontMetrics(font), QFontMetrics(_bold(font))
        side, space = scaled_px(SIDE_PX), scaled_px(SPACE_PX)
        shown = [(unit, face) for unit, face in stack.members if face is not None]
        step = max([side] + [bold.horizontalAdvance(str(unit.number)) for unit, _face in shown]) + space
        columns = max(1, min(len(shown), PER_ROW, (widest - space) // step))
        self.cells = []
        for k, (unit, face) in enumerate(shown):
            x = space + (k % columns) * step
            y = space + (k // columns) * (side + bold.height() + space)
            self.cells.append((QRect(x + (step - space - side) // 2, y, side, side),
                               face._replace(side=side, moves=False),
                               QRect(x, y + side, step - space, bold.height()), str(unit.number)))
        none = ", ".join(str(unit.number) for unit, face in stack.members if face is None)
        none = f"No icon: {none}" if none else ""
        most = widest - 2 * space
        wide = min(most, max([columns * step - space] + [plain.horizontalAdvance(line) + 1 for line in every_words]))
        wide = max(wide, min(most, PER_ROW * step - space, plain.horizontalAdvance(none) + 1))
        y = self.cells[-1][2].bottom() + 1 + scaled_px(LINE_GAP_PX)
        box = plain.boundingRect(QRect(space, y, wide, 10_000), int(Qt.TextWordWrap), none) if none else QRect()
        self.without = (QRect(space, y, wide, box.height()), none)
        self.words = (QRect(space, y + box.height(), wide, plain.height()), words)
        self.resize(wide + 2 * space, self.words[0].bottom() + 1 + space)
        self.update()

    def say(self, words: str) -> None:
        """The pointer is on another player of the same stack."""
        if words != self.words[1]:
            self.words = (self.words[0], words)
            self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), self._colours["muted"])
        painter.fillRect(self.rect().adjusted(1, 1, -1, -1), self._colours["base"])
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setPen(self._colours["ink"])
        ratio = self.devicePixelRatioF()
        painter.setFont(_bold(self.font()))
        for square, face, under, number in self.cells:
            painter.drawImage(square, player_icons.image(face, ratio))
            painter.drawText(under, int(Qt.AlignCenter), number)
        painter.setFont(self.font())
        box, line = self.without
        painter.drawText(box, int(Qt.TextWordWrap), line)
        box, line = self.words
        painter.drawText(box, int(Qt.AlignLeft | Qt.AlignVCenter | Qt.TextSingleLine),
                         painter.fontMetrics().elidedText(line, Qt.ElideRight, box.width()))


def _bold(font: QFont) -> QFont:
    font = QFont(font)
    font.setBold(True)
    return font
