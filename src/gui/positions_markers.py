"""
The raid addons' markers on the positions canvas (issue #532): which of a
fight's markers lie on the map of the moment, how large each is there, and
how the canvas paints them, flat and in the isometric view (positions_tilt).

    layer = Layer({source: its markers}, the fight's zone, the AddOns folder)
    canvas.set_markers(layer.on_map(the moment's map id))

Design: An addon's markers, under the fight. Elms Markers, M0R Markers,
Breadcrumbs and Crutch Alerts put signs on the ground of a boss's room: where
each player stands, where the group stacks, a line not to cross. The replay
draws those the user has (addon_markers reads them) under the units, so that a
pull can be read against the plan. They are off until Show's Markers switches
a source on. With none on no Layer is made and the canvas is handed nothing:
it paints what it painted before, to the pixel, and no file of the game's
folders is opened until Show itself is, whose Markers then says which addons
have markers for the fight (PositionsWindow._ask_markers has when the files
are read). Nothing of an addon is shipped: the shapes are the app's own, and
a picture is read from the user's own AddOns folder.

Where. A marker is a place in the world, and a moment is on one map
(MapFrame.map_id). map_world turns the one into shares of the other: an icon
is drawn where map_world.on_map puts it, inside the map's edges and on its
floor, and not at all otherwise. A line is drawn when both its ends are on the
map's floor and some part of it is inside the edges; the rest of it is cut one
map side past them (REACH), so that a line ten rooms long is no ten-room line
on the screen. A map the log did not name, or one map_world has no row for,
has no markers. All of that is worked out once for a map (Layer.on_map keeps
the Shown) and is plain numbers after: a moment converts nothing.

How large. To the world's scale: map_world.metres_across says how many metres
the map is, so a marker of 2 m is as wide as 2 m of the room, and a line as
wide as it is in the game. What would be too small to read is not drawn
smaller: an icon that stands, or has a text or a picture, is LEAST_PX wide at
least, the width of a player's body, and its text TEXT_LEAST_PX at least (the
number on a body is 9.4); an icon that lies and says nothing is a dot of
DOT_PX; a line and a ring's stroke are HAIR_PX. A coloured picture with its
marker's sign in it, a blue diamond with a 2, is SIGNED_PX at least: the
sign is a part of the picture and is no text the app can keep at
TEXT_LEAST_PX (signed has how high it is). All of these grow with the app's
text size. A size that is no number is the least, and the widest is MOST_CM.

Flat and tilted. From above every marker has its middle on its place. In the
isometric view a marker that lies on the ground (Marker.flat, a ring, a line)
goes through the projection: a circle is an ellipse twice as wide as it is
high, a line is half as wide where it runs across the screen. One that stands
is upright, as large as from above, with its foot on its place, and they are
painted far to near, as the icons are. The arrow and the chevron point down,
at that place.

A marker that lies keeps the way its addon turned it (Marker.turn, which M0R
Markers alone gives), in both views, its picture with it. Its text stays
upright, to be read. In the isometric view the turn comes first and the ground
tilts it after. It says something where a shape has a direction: of the 35
sets of markers M0R Markers comes with, five have chevrons on the ground, 39 of
them, which show a lane or a way to go, and 37 of those are turned. The six
shapes of its own textures stand in them as the app's outlines do, so 0 is the
same way up in both (compared 2026-12-29). A turned circle is the same circle,
and one look of it is kept (_spot).

Under everything that moves. The canvas paints the ground, the walls, the blue
of a Deluge, then the markers, the rim of that Deluge, then the players' icons
and the trails (tilted, the trails and then the icons), the notes and the units. A marker is a part of the room: it
is never over a unit, a badge or a name, and it takes no part in the fit, the
click, the piles, the trails or the small map. Among themselves: the shapes
that lie and are wider than SPRITE_MOST of the screen's pixels, the lines, the
other icons that lie, those that stand.

The look. Each shape (addon_markers.SHAPES) in the marker's colour with its
own see-through, the text on it; for NONE the text alone, which is what Elms
Markers' digits are. A text on a shape is not see-through with it: a faint
shape's label is still read. A marker must be read on the paper, the grey map
and the floors of the bosses' rooms of both themes, whatever its colour, and
white digits are the commonest of them, so each has an edge outside its shape,
1 px wide, and 0.8 to 1.25 px round a letter by its size: DARK round a colour
whose luminance is the theme's EDGE_AT or more, LIGHT round a darker one. So
each colour reads 3:1 or better by itself or by its edge (the light grounds
are 0.564 and more, the dark ones 0.067 and less: positions_room.TONES' floors
are the nearest to the middle, with a Deluge's blue on them). The game's own
colours move points of a floor past that, so a colour close to a line has less
than 2.85:1 on under 1% of all the floors, and on a seventh of the worst,
Bahsei's; pure red, mid blue and white have it on stray points alone. The
stone round a floor has no such bounds, for a marker as for a player's mark
(positions_room). A see-through
marker's edge is as see-through as it is, and none of it lies under the fill,
where it would show (_made, _rim, _round). Measured on what is painted, a
digit of the least size: a
white one on the light map's lightest tone, which is the paper, #ffffff, has
its edge at 17.4:1 to the ground and 17.1:1 to its own ink; on the dark map's
lightest tone, #363636, its ink is 12.1:1 to the ground. The worst colour on
the bounds is a mid grey, 149, in the dark theme: 3.0:1 on the lightest floor, #494949.
The edge was chosen by the marker alone at first, at a luminance of 0.213, so
that a marker looked the same in both themes. That did for the grey maps. On
the rooms' textured floors, which come nearer the middle, a pure red had 2.3:1
in the light theme and a mid blue 2.4:1 in the dark one, and no one line does
for both. So the colours between the two lines, 0.15 to 0.3, pure red among
them, have the dark edge in the light theme and the light one in the dark.
Those are the app's own letters; an addon's picture has its edge by the
colour it is read by, which for a plain one is its ink (_stamp, with what
Elms Markers' own digits measure).

An addon's own picture. Where Marker.picture names a .dds file under the
user's AddOns folder it is drawn in place of the shape. The path is as the
addon writes it, which need not be as the disk spells it (picture_file), and
goes through player_icon_book.inside, which refuses one that leaves the folder
or passes a link. The file is read and decoded once and kept until the file
changes; never while the canvas paints. The thread that reads the addons'
saved files reads the pictures of what it found as well (fetch) and the UI
thread keeps them (keep); one that was not read there is read when its map is
first worked out. A file that is there and cannot be opened just now is not
kept as no picture: its marker has its shape, and the thread asks for the file
again at its next reading (picture). The
game's own art is not on the disk, and that, a file over PICTURE_MOST_BYTES, a
picture over PICTURE_MOST_SIDE a side, one that is no texture dds_texture
reads and one with nothing to see all leave the shape. On the maintainer's
installed addons, read and not kept: Elms Markers has 39 pictures, all DXT5,
of 64 to 128 px a side and 5 to 22 KB, decoded in 1.0 ms (64 px) to 4.2 ms
(128 px); Crutch Alerts has 33, thirty of them 64 px, one of 256 px (16.6 ms)
and one of 512 px (65.3 ms), which the cap leaves out with Breadcrumbs' four
of 512 px (65.8 ms each). M0R Markers was not installed. A picture with no
colour of its own (38 of Elms Markers' 39, white digits and letters; 6 of
Crutch Alerts' 32, plain shapes) is tinted with the marker's colour, as the
game tints a texture; one with colours is drawn as it is. Each has the edge.
A marker's text is written on a plain picture of a shape, and not on a
coloured one or on the picture of a marker that is a text alone: those show
their sign themselves (writes).

Hide names. A marker's text is the user's own label and is drawn as it is.
With Hide names on (gui/name_mask) a text that holds the name or the handle of
a player of the fight, or a longer word of one, is left out, and its shape
stays. It is the whole text that is asked about, not the part of it that is
drawn (names_a_player, with what it does not know).

The cost. A repaint may cost about 1 ms more with a hundred markers than with
none. Measured offscreen on a made-up room 70 m wide with twelve players, a
boss, six adds, the grey map and the walls, and a hundred markers (30 white
digits, 30 shapes with and without a text, 20 shapes of 2 m on the ground, two
rings of 8 m, 18 lines), the median of 80 to 200 repaints, six rounds:

    canvas               view    without          a hundred more, the view kept
    1000 x 760           flat    2.9 to 3.5 ms    0.19 to 0.32 ms
    1000 x 760           tilted  3.7 to 4.3 ms    0.15 to 0.26 ms
    1407 x 1123, ratio 2 flat    11.5 to 14.4 ms  0.79 to 1.26 ms
    1407 x 1123, ratio 2 tilted  10.8 to 12.3 ms  0.47 to 0.81 ms

It goes by how many of the screen's pixels the markers cover, so by the ratio
and by how near the view is, and a nearer view at ratio 2 is over the 1 ms.
The same hundred, 2026-12-28, in rooms of 70 and of 40 m with twelve players
and no map or walls, the canvas told its ratio, the median of 40 repaints,
the middle five of seven rounds and their median:

    canvas               room  view    px a metre  a hundred more, the view kept
    1000 x 760           70 m  flat    10.3        0.23 to 0.27 ms (0.27)
    1000 x 760           70 m  tilted   9.7        0.08 to 0.27 ms (0.14)
    1000 x 760           40 m  flat    18.0        0.09 to 1.00 ms (0.25)
    1000 x 760           40 m  tilted  17.0        0.21 to 0.43 ms (0.28)
    1407 x 1123, ratio 2 70 m  flat    15.5        0.67 to 1.32 ms (0.77)
    1407 x 1123, ratio 2 70 m  tilted  13.8        0.23 to 1.19 ms (0.39)
    1407 x 1123, ratio 2 40 m  flat    27.1        1.27 to 1.63 ms (1.57)
    1407 x 1123, ratio 2 40 m  tilted  24.2        0.50 to 1.88 ms (0.82)

A repaint without markers took 1.1 to 1.9 ms there at 1000 x 760 and 3.6 to
7.4 ms at ratio 2. Run three times more while the machine was busy with other
work, the last two rows were 1.4 to 1.9 and 0.8 to 1.1 ms over a repaint of
6.8 to 9.2 ms. Kinds of marker by themselves in the room of 40 m at ratio 2,
from above: eighteen lines 0.83 ms and sixty 2.0 ms, eighty digits 0.23 ms,
the two rings 0.33 ms, twenty shapes of 2 m on the ground 0.24 ms.

Three things keep it there. Each marker's look is drawn once and kept as a
small picture (sprite), by what it shows and how many of the screen's pixels
it is wide: 80 of them are painted in 0.05 ms, and in 0.10 to 0.14 ms at
ratio 2. A marker that is off the canvas has no picture made, and the
pictures a view shows are kept whatever they hold together (_trim). What is
painted for a view, and where, is a list kept until the view changes
(Shown.listed, made in 0.2 ms). And nothing that Qt paints slowly is painted
at each repaint, which were two things, both measured at 1407 x 1123 and
ratio 2. Lines with round ends: eighteen of them took 2.5 to 5.1 ms by every
way tried, a path, a pen on the ground or on the screen, and 0.17 ms as plain
lines with flat or square ends, so a line has square ends, and its edge is a
wider line under it, or four thin lines round one that is see-through. And
the path of a large shape: a ring 400 px wide took 1.0 ms with its edge, and
0.06 ms as a picture painted by itself. So a shape
that lies and is wider than SPRITE_MOST of the screen's pixels is a path only
at the first repaint of a view; when the same view is painted again each such
shape is a picture of what it covers (_flat, with what one picture round them
all cost; the hundred's two rings, 322 px wide in the first table's room: 0.8
ms as paths, and all the hundred 0.6 to 0.7 ms flat and 0.4 ms tilted with
them as pictures, which took 1.1 to 1.3 ms to make). A drag is another view at
each repaint and pays for the paths and the list: in the second table's rooms
0.5 to 0.7 ms more at 1000 x 760, and from above at ratio 2 1.2 ms in the
room of 70 m and 3.1 ms in the one of 40 m, where the rings are 433 px wide.
A zoom makes the markers' pictures anew as well, 0.5 to 0.8 ms and 4.4 to 7.5
ms in the first table's room.

The lines stay lines, and the layer is not kept as one picture. The lines
are half of the cost in the room of 40 m, about 0.04 ms each at ratio 2, and
they lie all over the room, so one kept picture of them is a picture of the
canvas nearly. A picture is not free: Qt goes over every pixel of it, the
empty ones too. One of the canvas at ratio 2 is 25 MB and took 0.9 to 1.2 ms
of the processor's time to paint when it was empty and 2.2 to 2.7 ms with
eighteen lines in it; with the smooth hint that paint() sets Qt spreads the
work over threads, 1.0 to 1.3 ms by the clock for more of the processor's.
Tried 2026-12-28 on the hundred in the room of 40 m at ratio 2, the three
ways in turn, by the processor's time over 200 repaints, seven rounds: 2.0 ms
more than no markers as it is built, 3.1 ms with the lines as one picture of
23 MB, 4.2 ms with the whole layer as one picture of the canvas; tilted 1.3,
1.8 and 3.5 ms. By the clock the whole layer as one picture was 2.0 and 2.3
ms against 1.7 and 1.9 ms as built in two runs, tilted 2.0 and 2.4 against
1.0 and 1.2, and 0.8 against 2.0 ms in a third while the machine was busy
with other work; at 1000 x 760 0.4 ms as one picture of 3 MB and 0.1 to 0.4
ms as built. That is no gain to count on, for 25 MB held.

Nothing in the paint path can raise. What a marker holds is checked when its
map is worked out (a size that is no number, a colour that is none, a text of
any length, a shape the app does not know), a view of numbers that are none
paints nothing, and paint() catches what is left, keeps it (Shown.fault) and
paints nothing: an error under an open painter ends the app. It is kept
without its traceback, which holds the painter: kept with it, the painter
outlived its repaint and the tests' run ended at the next collection.
"""

from __future__ import annotations

import math
import os
import re
import stat
import struct
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPolygonF,
    QTransform,
)

import dds_texture
import map_world
import player_icon_book
from addon_markers import (
    ARROW,
    CHEVRON,
    CIRCLE,
    DIAMOND,
    HEXAGON,
    ICON,
    LINE,
    NONE,
    OCTAGON,
    PICTURE,
    RING,
    SHAPES,
    SOURCES,
    SQUARE,
    WHITE,
    Marker,
)
from gui import positions_tilt as tilt
from gui.name_mask import NO_MASK
from gui.text_size import scale as text_scale

# The settings' key of Show's Markers: {source: whether it is shown}
CONFIG_KEY = "positions.markers"

# ---- a marker on a map ----
MOST_CM = 10_000.0     # the widest a marker is drawn: 100 m
REACH = 1.0            # a line is drawn at most this many map sides past the map's edge
LINES_MOST = 3         # lines of a marker's text that are drawn
LETTERS_MOST = 24      # letters of one line; a longer one ends in an ellipsis
TEXT_READ = 4096       # letters of a text that are looked at
PATH_MOST = 200        # letters of a picture's path (addon_markers.picture_path)
NAME_LEAST = 5         # letters of a word of a hidden name that a text may not hold (names_a_player)

# ---- how large, in the canvas's pixels at 100% text ----
LEAST_PX = 16          # an icon that stands, has a text or is a picture: as wide as a player's body
SIGNED_PX = 20         # a coloured picture with its marker's sign in it (signed, and the module)
DOT_PX = 5             # an icon that lies and says nothing
HAIR_PX = 1.25         # a line, and a ring's stroke
EDGE_PX = 1.0          # the edge round a shape, a line and a picture
RIM_PX = 1.25          # the edge round a letter, on each side
TEXT_LEAST_PX = 9.5    # a text's font: the number on a player's body has 9.4
RIM_SHARE = 0.085      # that edge is no wider than this share of the font, 0.75 px at least
RING_SHARE = 0.09      # a ring's stroke, of its width
# A text's font, of its marker's width: alone, and on a shape
ALONE = 1.0
ON_SHAPE = {DIAMOND: 0.5}
ON_OTHER = 0.62
# The widest a text on a shape is before its font is made smaller, of the shape's width
ROOM = {SQUARE: 0.74, PICTURE: 0.74, CIRCLE: 0.66, HEXAGON: 0.66, OCTAGON: 0.7, DIAMOND: 0.5}
ROOM_OTHER = 0.6

# ---- the colours ----
DARK, LIGHT = (26, 26, 26), (255, 255, 255)   # the two edges
# {dark theme}: a colour at least this light has the dark edge (see the module)
EDGE_AT = {False: 0.15, True: 0.3}
INK_AT = 0.3           # a shape at least this light has its text in the dark ink

# ---- what is kept ----
SPRITE_MOST = 256      # px a side, the screen's own, of a marker kept as a picture
LAYER_BYTES = 32 * 1024 * 1024     # the most the pictures of a view's larger shapes hold together
LABEL_MOST = 96        # and of the font of a text kept apart from its shape; larger ones are stretched
SPRITES_BYTES = 8 * 1024 * 1024
PICTURE_MOST_SIDE = 256            # px a side of an addon's picture that is decoded
PICTURE_MOST_BYTES = 1024 * 1024
PICTURES_KEPT = 128
REF_PX = 64            # the font size a text's outline is made at, then scaled
LEADING = 1.12

_LABEL = "label"       # a text alone at a font size given: that of a shape wider than SPRITE_MOST
_NO_PEN, _NO_BRUSH = QPen(Qt.NoPen), QBrush(Qt.NoBrush)
_IMAGE, _SHAPE, _LINES = 0, 1, 2   # what the canvas is given to paint (Shown.listed)
# What the isometric view's ground keeps of an area seen from above: a half
SQUEEZE = tilt.LINEAR[0][0] * tilt.LINEAR[1][1] - tilt.LINEAR[0][1] * tilt.LINEAR[1][0]


# ------------------------------------------------ a fight's markers on a map --

class Spot(NamedTuple):
    """One marker on one map, as the canvas draws it. *x*, *y*: its place in
    shares of the map, a line's first end; *x2*, *y2*: a line's other end (an
    icon's place again). *wide*, *high*: its width in the world (a line's
    width) as a share of the map's width and of its height. *lies*: on the
    ground (Marker.flat, a line, a ring), else it stands. The rest is the
    Marker's, checked: a shape of addon_markers.SHAPES, four whole numbers of
    0 to 255, a text of at most LINES_MOST short lines. *label* is the
    marker's text before it was cut to those lines, on one line: what the
    Hide names mask is asked about (names_a_player). *turn* is how far one
    that lies is turned on the ground, 0 to 360 degrees against the clock
    as seen from above, and 0 where no turn shows."""
    source: str
    kind: str
    x: float
    y: float
    x2: float
    y2: float
    wide: float
    high: float
    lies: bool
    shape: str
    rgba: tuple
    text: str
    picture: str
    label: str = ""
    turn: float = 0.0

    @property
    def size(self) -> float:
        """Its width as a share of a map drawn square: the mean of the two."""
        return math.sqrt(self.wide * self.high)


def spots(markers, zone_id, map_id, source: str | None = None) -> tuple:
    """The Spots of *markers* (addon_markers.Marker) on the map *map_id* of
    the zone *zone_id*, in their order; none on a map or in a zone that
    map_world does not know, which a moment on a map the log did not name
    is. *source* names them all, where the caller knows better than they.

    An icon is on the map when map_world.on_map places it: inside the map's
    edges and on its floor. A line when both its ends are on the map's floor
    and some part of it is inside the edges; it is cut REACH map sides past
    them. A marker of another zone, one that cannot be seen at all (its
    colour's see-through at nought) and one whose numbers are no numbers are
    left out."""
    zone = _whole(zone_id)
    across = map_world.metres_across(zone, map_id) if zone is not None else None
    if across is None or not (across[0] > 0 and across[1] > 0):
        return ()
    found = (_spot(marker, zone, map_id, across, source) for marker in markers)
    return tuple(spot for spot in found if spot is not None)


def _spot(marker, zone: int, map_id, across, source) -> Spot | None:
    if not isinstance(marker, Marker) or _whole(marker.zone_id) != zone:
        return None
    rgba = _rgba(marker.rgba)
    if rgba[3] == 0:
        return None
    size = _size(marker.size_cm)
    wide, high = size / 100.0 / across[0], size / 100.0 / across[1]
    source = str(marker.source) if source is None else source
    if marker.kind == LINE:
        end = marker.end
        if not isinstance(end, tuple) or len(end) != 3:
            return None
        first = map_world.place(zone, map_id, marker.x, marker.y, marker.z)
        last = map_world.place(zone, map_id, *end)
        if (first is None or last is None or not map_world.on_floor(map_id, marker.y)
                or not map_world.on_floor(map_id, end[1]) or clipped(first, last, 0.0, 1.0) is None):
            return None
        (x, y), (x2, y2) = clipped(first, last, -REACH, 1.0 + REACH)
        return Spot(source, LINE, x, y, x2, y2, wide, high, True, NONE, rgba, "", "")
    if marker.kind != ICON:
        return None
    place = map_world.on_map(zone, map_id, marker.x, marker.y, marker.z)
    if place is None:
        return None
    shape = marker.shape if isinstance(marker.shape, str) and marker.shape in SHAPES else CIRCLE
    picture = marker.picture
    picture = picture if isinstance(picture, str) and 0 < len(picture) <= PATH_MOST else ""
    # Without a picture a circle looks the same however it is turned, and a text alone is not turned
    shows = bool(marker.flat) and (bool(picture) or shape not in (CIRCLE, RING, NONE))
    return Spot(source, ICON, *place, *place, wide, high, bool(marker.flat) or shape == RING,
                shape, rgba, said(marker.text), picture, one_line(marker.text),
                _turned(marker.turn) if shows else 0.0)


def clipped(first, last, low: float, high: float):
    """The part of the line from *first* to *last* that lies in the square
    from *low* to *high* both ways, as its two ends; None when no part
    does."""
    (ax, ay), (bx, by) = first, last
    start, stop = 0.0, 1.0
    for a, step in ((ax, bx - ax), (ay, by - ay)):
        if step == 0:
            if not low <= a <= high:
                return None
            continue
        one, two = sorted(((low - a) / step, (high - a) / step))
        start, stop = max(start, one), min(stop, two)
    if start > stop:
        return None
    # An end that is not cut is the end as given, to the last digit
    return ((ax, ay) if start == 0.0 else (ax + (bx - ax) * start, ay + (by - ay) * start),
            (bx, by) if stop == 1.0 else (ax + (bx - ax) * stop, ay + (by - ay) * stop))


def said(text) -> str:
    """A marker's text as it is drawn: its first LINES_MOST lines that hold
    anything, each without the blanks round it and at most LETTERS_MOST
    letters long, a longer one ending in an ellipsis. '' for what is no
    text."""
    if not isinstance(text, str):
        return ""
    lines = []
    for line in text[:TEXT_READ].splitlines():
        line = " ".join("".join(ch if ch.isprintable() else " " for ch in line).split())
        if not line:
            continue
        lines.append(line if len(line) <= LETTERS_MOST else line[:LETTERS_MOST - 1].rstrip() + "…")
        if len(lines) == LINES_MOST:
            break
    return "\n".join(lines)


def one_line(text) -> str:
    """A marker's text on one line, a blank where a line ends, as far as it
    is looked at (TEXT_READ); '' for what is no text."""
    if not isinstance(text, str):
        return ""
    return " ".join("".join(ch if ch.isprintable() else " " for ch in text[:TEXT_READ]).split())


def names_a_player(label: str, names) -> bool:
    """Whether a marker's text, *label* (one_line), holds a name that the Hide
    names mask *names* hides: a handle, or the character's name of a player
    of the fight other than the logging one.

    Design: A marker's text under Hide names. A text is the user's own
    label ('Stack', 'MT') and is drawn as it is. One that names a player of
    the fight is left out whole when Hide names is on, with its shape left:
    blocks in the place of the name would be longer than the shape, and a
    picture taken to show a pull should name nobody. The mask is asked
    about the whole text on one line, before it is cut for drawing
    (said): asked about what is drawn, a name that the 24th letter or the
    end of a line cut in two was no name to it and was drawn, 'Off tank:
    Marisande of…' for a made-up player called Marisande of the Vale.
    Then the text is looked through again the way a person types a label
    and the log does not write a name, against the names and handles the
    mask hides and without regard to capitals: for each of them whole, a
    handle without its @, and for each word of theirs of NAME_LEAST letters
    or more, all of it wherever it stands, inside another word too. So
    'marisande of the vale', 'Madeuphandle MT', 'Marisande' alone,
    'MTMarisande2' and, for a made-up Ayla, 'MTAyla' are left out.

    What it does not know stays in the picture: a shorter part of a name
    ('Bram' for a made-up Bram of the Vale), a nickname, and a player who
    is not in this fight. The guide says so, and that M0R Markers, the
    one addon of the four with a text of the user's own, can be unticked
    for such a picture.

    The cost is a label that is a part of a player's name by chance: with
    a player called Healer Jo in the fight, 'Healer 2' is left out while
    Hide names is on. Measured 2026-12-29 with the 169 different texts of
    the 35 sets M0R Markers comes with, against the players of 111 of the
    maintainer's logs (2,097 names and handles): of the 18,759 pairs of a
    text and a log the whole names left out none, wherever they stood,
    words of five letters or more 18, in 10 logs, and words of four or
    more 85, in 33. Shorter words as whole words besides left out 568, in
    55 logs. A whole name was looked for as words of its own alone at
    first, which kept the 193 of them that have no word of five letters
    in the picture once a letter or a number touched them.

    Those names and handles are the mask's own list of them
    (NameMask.hidden), which is all this asks of a mask besides active and
    text_in. A mask of another kind that has no such list is asked through
    text_in alone."""
    if not label or not names.active:
        return False
    if names.text_in(label) != label:
        return True
    words = _hidden_words(frozenset(getattr(names, "hidden", None) or ()))
    return words is not None and words.search(label) is not None


@lru_cache(maxsize=8)
def _hidden_words(hidden: frozenset):
    """What finds a name of *hidden* in a text, whatever its capitals and
    wherever it stands: a word of it of NAME_LEAST letters or more, or,
    where it has none, all of it, a handle without its @; None with no
    name to find."""
    ways: set = set()
    for body in {str(name).removeprefix("@").strip() for name in hidden} - {""}:
        ways.update([word for word in re.findall(r"[^\W\d_]+", body) if len(word) >= NAME_LEAST] or [body])
    return re.compile("|".join(map(re.escape, sorted(ways))), re.IGNORECASE) if ways else None


def _whole(value) -> int | None:
    """A zone's id as a number, None for what is none: the log gives it as
    text."""
    if type(value) is str and value.isascii() and value.isdigit() and len(value) <= 9:
        return int(value)
    return value if type(value) is int else None


def _turned(value) -> float:
    """How far a marker is turned, from 0 to under 360 degrees; 0 for what
    is no number."""
    return float(value) % 360.0 if type(value) in (int, float) and math.isfinite(value) else 0.0


def _size(value) -> float:
    """A marker's width in centimetres: 0 for what is no size, MOST_CM at
    most."""
    if type(value) not in (int, float) or not value > 0:   # not-a-number is not above nought
        return 0.0
    return float(min(value, MOST_CM))


def _rgba(value) -> tuple:
    """A colour as four whole numbers of 0 to 255; white for what is none."""
    try:
        parts = tuple(value)
    except TypeError:
        return WHITE
    if len(parts) != 4 or any(type(part) not in (int, float) or math.isnan(part) for part in parts):
        return WHITE
    return tuple(int(min(255, max(0, part))) for part in parts)


def _counted(sources) -> dict:
    """{source: how many}, addon_markers.SOURCES first and in their order."""
    counts: dict = {}
    for source in sources:
        counts[source] = counts.get(source, 0) + 1
    return {source: counts[source] for source in (*SOURCES, *counts) if source in counts}


class Layer:
    """A fight's markers, and what the canvas draws of them on each map.

    *markers* is {source: the source's markers for the fight's zone}, as
    addon_markers.read finds them (a Found will do in the place of its
    markers), with only the sources that are shown; *zone_id* the fight's
    zone and *addons* the game's AddOns folder, for the pictures (None: no
    picture is opened).

    on_map(map id) is what lies on one map, a Shown, worked out the first
    time it is asked for and kept: a moment asks again and is given the
    same one. A Layer is for as long as its markers are: holds() says
    whether a later reading of the files is still this one."""

    def __init__(self, markers, zone_id, addons=None):
        zone = _whole(zone_id)
        self.zone_id = zone_id
        self.addons = Path(addons) if addons else None
        given = {str(source): getattr(found, "markers", found)
                 for source, found in dict(markers or {}).items()}
        self.markers = {
            source: tuple(marker for marker in given[source]
                          if isinstance(marker, Marker) and _whole(marker.zone_id) == zone)
            for source in (*SOURCES, *given) if source in given}
        self._maps: dict = {}

    @property
    def totals(self) -> dict:
        """{source: how many markers it has in the zone}, on any map; a
        source with none is left out."""
        return {source: len(found) for source, found in self.markers.items() if found}

    def holds(self, markers, zone_id, addons=None) -> bool:
        """Whether a Layer made of these would be this one. Not when a
        picture of one of its maps could not be opened (Shown.unread): a
        Layer made anew asks for that file again, so a later reading of
        the addons' files has the picture once it can be opened."""
        other = Layer(markers, zone_id, addons)
        return (other.markers, _whole(other.zone_id), other.addons) == (
            self.markers, _whole(self.zone_id), self.addons) and not any(
                shown.unread for shown in self._maps.values())

    def on_map(self, map_id) -> Shown:
        """What lies on the map *map_id* (the id of the moment's MapFrame):
        the same Shown each time. Its pictures are looked for here, the
        first time, and never while the canvas paints: those the reading
        thread read are kept by then (fetch, keep), and only one that is
        not kept is opened here."""
        key = str(map_id)
        shown = self._maps.get(key)
        if shown is None:
            found = [spot for source, markers in self.markers.items()
                     for spot in spots(markers, self.zone_id, map_id, source)]
            shown = self._maps[key] = Shown(found, self.addons)
        return shown


# ------------------------------------------------------------ the colours --

def luminance(rgb) -> float:
    """A colour's relative luminance, 0 to 1 (WCAG 2)."""
    parts = [c / 255 for c in rgb[:3]]
    parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(one, two) -> float:
    """The contrast of two colours, 1 to 21 (WCAG 2)."""
    a, b = luminance(one), luminance(two)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def edge_of(rgb, dark: bool = False) -> tuple:
    """The edge of a marker of this colour in the *dark* theme or the light
    one: DARK round a light colour, LIGHT round a dark one (see the module)."""
    return DARK if luminance(rgb) >= EDGE_AT[bool(dark)] else LIGHT


def ink_on(rgb) -> tuple:
    """The colour of a text on a shape of this colour."""
    return DARK if luminance(rgb) >= INK_AT else LIGHT


# ------------------------------------------------- an addon's own picture --

class Art(NamedTuple):
    """An addon's picture as read from the user's disk: the *image*; whether
    it is *plain*, with no colour of its own, so that the addon tints it; its
    mean colour, *rgb*; a *serial* number of this reading; and its *ink*, the
    mean colour of the lighter half of what it shows, which is what a plain
    picture is read by (_inked)."""
    image: QImage
    plain: bool
    rgb: tuple
    serial: int
    ink: tuple = LIGHT


class Raw(NamedTuple):
    """A picture's file as read, with nothing of Qt in it, so that a thread
    that is not the UI's can read it (fetch): *wide* by *high*, and its
    *pixels*, four bytes each of red, green, blue and see-through."""
    wide: int
    high: int
    pixels: bytes


_arts: OrderedDict = OrderedDict()   # the file -> (its time and size, Art or None)
# What a file that is no picture raises on the way. A file that cannot be
# opened raises OSError, which is another matter: it may open the next time
_NO_PICTURE = (ValueError, struct.error, IndexError, OverflowError, MemoryError)
UNOPENED = "unopened"                # what fetch() has of a file it could not open
_refused: dict = {}                  # the file -> its time and size as fetch() could not open it
_serial = 0
_unopened = 0    # how many times a picture's file could not be opened (picture)


def picture_file(addons, path: str) -> Path | None:
    """The .dds file a marker's picture path names in the AddOns folder,
    None when it names none there. The path is spelled as its addon spells
    it ('elmsmarkers/icons/1.dds' for the folder ElmsMarkers), which the
    game does not mind and a disk may: where the path as written is no file
    the folders are listed and each part is taken as the disk spells it.
    Either way the name goes through player_icon_book.inside, which refuses
    a path that leaves the folder or goes through a link."""
    if addons is None or not isinstance(path, str) or not path.lower().endswith(".dds"):
        return None
    addons = Path(addons)
    found = player_icon_book.inside(addons, path)
    if found is None:
        return None
    if _is_file(found):
        return found
    spelled = _spelled(addons, path)
    found = player_icon_book.inside(addons, spelled) if spelled else None
    return found if found is not None and _is_file(found) else None


def _is_file(path: Path) -> bool:
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except (OSError, ValueError):
        return False


def _spelled(folder: Path, name: str) -> str:
    """*name* with each part as the disk spells it, '' when a part is not
    there, is there twice in spellings that differ by case alone, or is
    reached through a link."""
    real: list = []
    for part in (part for part in name.replace("\\", "/").split("/") if part not in ("", ".")):
        at = player_icon_book.inside(folder, "/".join(real)) if real else folder
        try:
            names = os.listdir(at) if at is not None else []
        except (OSError, ValueError):
            return ""
        same = [part] if part in names else [n for n in names if n.casefold() == part.casefold()]
        if len(same) != 1:
            return ""
        real.append(same[0])
    return "/".join(real)


def picture(addons, path: str) -> Art | None:
    """The picture a marker names, read from the user's AddOns folder and
    kept until its file changes; None for the game's own art, which is not
    on the disk, for a file that is too large, is no .dds texture the app
    reads (dds_texture) or shows nothing, and for any other failure: the
    marker is then drawn as its shape.

    A file that is there and cannot be opened just now is another matter:
    another program holds it for a moment, as a sync of the folder does.
    That is not kept as 'no picture', by which the marker stayed a plain
    shape until the app was started again. It is counted (_unopened), so
    that a map knows one of its pictures is still to come (Shown.unread),
    and the file is asked for again. By whom hangs on who met it. One that
    the thread reading the addons' files could not open (fetch) is not
    tried here, on the UI thread, while the file is the same: it is tried
    there at the next reading. It was tried here as well at first, once
    for each map of the fight and again at each opening of Show, and a
    disk that takes its time to say no would have held the window up each
    time. (Files another program held were refused at once, 7 ms for
    twenty; one made to take 0.3 s stood the window still for 6 s.)"""
    global _unopened
    try:
        found = _file_state(addons, path)
        if found is None:
            return None
        file, key, state = found
        kept = _arts.get(key)
        if kept is None or kept[0] != state:
            if _refused.get(key) == state:
                _unopened += 1
                return None
            try:
                art = _read(file, _next_serial())
            except _NO_PICTURE:
                art = None      # kept as well: a file that is no picture is read once
            kept = _kept(key, state, art)
        _arts.move_to_end(key)
        return kept[1]
    except OSError:
        _unopened += 1
        return None
    except _NO_PICTURE:
        return None


def _file_state(addons, path: str) -> tuple | None:
    """(the file a picture's path names, the key it is kept under, its time
    and size); None for a path that names no file, or one too large. The
    key is the file's name as the system tells names apart, so that a file
    two markers spell in two ways is read once where the disk does not
    mind the spelling."""
    file = picture_file(addons, path)
    if file is None:
        return None
    at = os.stat(file)
    if at.st_size > PICTURE_MOST_BYTES:
        return None
    return file, os.path.normcase(str(file)), (at.st_mtime_ns, at.st_size)


def _next_serial() -> int:
    global _serial
    _serial += 1
    return _serial


def _kept(key: str, state: tuple, art: Art | None) -> tuple:
    kept = _arts[key] = (state, art)
    while len(_arts) > PICTURES_KEPT:
        _arts.popitem(last=False)
    return kept


def _load(file: Path) -> Raw | None:
    """The file's picture with nothing of Qt in it; None for one over
    PICTURE_MOST_SIDE a side. A file that cannot be opened raises OSError,
    one that is no texture one of _NO_PICTURE."""
    data = file.read_bytes()
    texture = dds_texture.parse(data)
    if max(texture.width, texture.height) > PICTURE_MOST_SIDE:
        return None
    return Raw(texture.width, texture.height,
               dds_texture.decode(data, texture, 0, 0, texture.width, texture.height))


def _read(file: Path, serial: int) -> Art | None:
    return _inked(_load(file), serial)


def _inked(raw: Raw | None, serial: int) -> Art | None:
    """A picture as read, as the canvas draws it; None for one with nothing
    to see. *plain* is one with no colour of its own. Its *ink* is the mean
    of the lighter half of what it shows, the pixels at least as light as
    midway between its darkest and its lightest: Elms Markers' digits are
    white with a dark line of their own round them, and the mean of all a
    digit shows is a grey that says nothing of how it is read (_stamp has
    what that did)."""
    if raw is None or raw.wide < 1 or raw.high < 1 or len(raw.pixels) != 4 * raw.wide * raw.high:
        return None   # Qt reads as many bytes as the size says, whatever it was given
    image = QImage(raw.pixels, raw.wide, raw.high, 4 * raw.wide,
                   QImage.Format_RGBA8888).convertToFormat(QImage.Format_ARGB32_Premultiplied)
    small = image.scaled(16, 16, Qt.IgnoreAspectRatio,
                         Qt.SmoothTransformation).convertToFormat(QImage.Format_RGBA8888)
    data = bytes(small.constBits())   # of an image that is held: a view does not hold it
    seen = [data[at:at + 3] for at in range(0, len(data), 4) if data[at + 3] >= 32]
    if not seen:
        return None   # nothing to see: the shape says more
    coloured = sum(max(pixel) - min(pixel) > 24 for pixel in seen)
    light = [max(pixel) for pixel in seen]
    middle = (min(light) + max(light)) / 2
    return Art(image, coloured < 0.05 * len(seen), _mean(seen), serial,
               _mean([pixel for pixel in seen if max(pixel) >= middle]))


def _mean(pixels: list) -> tuple:
    return tuple(round(sum(pixel[n] for pixel in pixels) / len(pixels)) for n in range(3))


def fetch(addons, paths) -> dict:
    """The pictures that the paths *paths* name in the AddOns folder and
    that are not kept yet, read from the disk: {the file: (its time and
    size, a Raw, None for what is no picture, or UNOPENED for a file that
    could not be opened just now)}. This is for the thread that reads the
    addons' saved files: it opens and decodes, the slow part, and makes
    nothing of Qt. keep() takes what it read on the UI thread. A file it
    could not open is asked for again at the next call (picture has why
    not before).

    Measured 2026-12-28 on the maintainer's installed addons, nine rounds
    with nothing kept: 20 of Elms Markers' pictures took 35 ms at the median
    here and 52 at most, and keep() then 2.4 ms on the UI thread, where
    picture() had taken 42 ms, and 53 at most, to read them itself. What is
    left to the UI thread besides is picture() asking the disk for each
    file's time and size as a map is worked out: 9.5 ms for the twenty,
    under OneDrive."""
    out: dict = {}
    for path in list(dict.fromkeys(paths))[:PICTURES_KEPT]:
        try:
            found = _file_state(addons, path)
            if found is None:
                continue
            file, key, state = found
            kept = _arts.get(key)
            if key in out or (kept is not None and kept[0] == state):
                continue
            try:
                out[key] = (state, _load(file))
            except _NO_PICTURE:
                out[key] = (state, None)
            except OSError:
                out[key] = (state, UNOPENED)
        except (OSError, *_NO_PICTURE):
            continue
    return out


def keep(fetched) -> None:
    """What fetch() read, kept as picture() keeps what it reads itself, so
    that picture() finds it and opens no file; and which files it could not
    open. On the UI thread."""
    if not isinstance(fetched, dict):
        return
    for key, read in fetched.items():
        try:
            state, raw = read
            if raw == UNOPENED:
                _refused[key] = state
                continue
            _refused.pop(key, None)
            kept = _arts.get(key)
            if kept is None or kept[0] != state:
                _kept(key, state, _inked(raw, _next_serial()))
        except (*_NO_PICTURE, TypeError, AttributeError):
            continue    # what is no reading of fetch's is passed over


def _tinted(image: QImage, rgb) -> QImage:
    """*image* with each colour multiplied by *rgb*, as the game tints a
    texture; its see-through as it was."""
    straight = image.convertToFormat(QImage.Format_ARGB32)
    colour = straight.convertToFormat(QImage.Format_RGB32)
    painter = QPainter(colour)
    painter.setCompositionMode(QPainter.CompositionMode_Multiply)
    painter.fillRect(colour.rect(), QColor(*rgb))
    painter.end()
    out = colour.convertToFormat(QImage.Format_ARGB32)
    out.setAlphaChannel(straight.convertToFormat(QImage.Format_Alpha8))
    return out.convertToFormat(QImage.Format_ARGB32_Premultiplied)


def _stamp(art: Art, rgb, wide: int, high: int, edge: int, dark: bool = False) -> QImage:
    """The picture as large as fits *wide* by *high* of the screen's pixels,
    tinted if it is plain, with an edge of *edge* pixels round what it
    shows, in the middle of a picture that much larger on every side.

    The edge is chosen by the colour the picture is read by (edge_of): a
    coloured picture's mean, and a plain one's ink in its tint (Art.ink).
    By its mean a plain picture was a coin's toss: Elms Markers' white
    digits have a dark line of their own round them, the mean of all a digit
    shows had a luminance of 0.203 to 0.275 across 1 to 12 and i, on both
    sides of the one line there was then, 0.213, and so 2, 3, 7 and i had the light edge and their
    neighbours the dark one. A white digit with a white edge is not read on
    the light map, and on the dark map it had a white line round its own
    dark one. By their ink, 0.55 to 0.97, all 39 plain signs have the dark
    edge.

    Measured 2026-12-28 on the addon's pictures as drawn 16 px wide, the
    best contrast of any pixel to the ground and the pixels at 3:1 or
    better. On the paper, #ffffff, the four were 2.0 to 7.3:1 with 0 to 15
    px and are 18.3 to 19.4:1 with 53 to 99 px, as all 39 are (17.8 to
    19.8:1, 47 to 156 px); on the light map's #f2f2f2 they were 1.8 to
    6.6:1 and are 16.3 to 17.4:1. On the dark map's #363636 every sign is
    12.0 to 12.1:1 either way; the four had 84 to 141 px at 3:1 with their
    white line and have 22 to 45, as the others have (22 to 70)."""
    scaled = art.image.scaled(max(1, wide), max(1, high), Qt.KeepAspectRatio, Qt.SmoothTransformation)
    shown = art.rgb
    if art.plain:
        shown = art.ink
        if tuple(rgb) != LIGHT:
            scaled = _tinted(scaled, rgb)
            shown = tuple(a * b // 255 for a, b in zip(art.ink, rgb))
    rim = QImage(scaled.size(), QImage.Format_ARGB32_Premultiplied)
    rim.fill(QColor(*edge_of(shown, dark)))
    painter = QPainter(rim)
    painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    painter.drawImage(0, 0, scaled)
    painter.end()
    out = QImage(wide + 2 * edge, high + 2 * edge, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    x, y = edge + (wide - scaled.width()) // 2, edge + (high - scaled.height()) // 2
    painter = QPainter(out)
    ways = 8 if edge <= 2 else 16
    for way in range(ways):
        turn = way * math.tau / ways
        painter.drawImage(QPointF(x + edge * math.cos(turn), y + edge * math.sin(turn)), rim)
    painter.drawImage(x, y, scaled)
    painter.end()
    return out


# ------------------------------------------------------------- the shapes --

@lru_cache(maxsize=256)
def outline(shape: str, stroke: float = RING_SHARE) -> QPainterPath:
    """A shape of addon_markers.SHAPES in a square one wide round (0, 0),
    y down; *stroke*: how wide a ring's stroke is. The arrow and the
    chevron point down, at the place under a marker that stands. A
    hexagon has a flat top, where a boss's mark has a point. NONE has no
    outline; PICTURE, for a picture the app cannot open, is a square with
    round corners; a shape that is none of them is the circle."""
    path = QPainterPath()
    if shape == NONE:
        return path
    if shape == RING:
        path.addEllipse(QPointF(0.0, 0.0), 0.5, 0.5)
        inner = 0.5 - min(0.5, max(0.0, stroke))
        if inner > 0:   # the fill leaves out what both outlines hold
            path.addEllipse(QPointF(0.0, 0.0), inner, inner)
    elif shape == SQUARE:
        path.addRect(QRectF(-0.46, -0.46, 0.92, 0.92))
    elif shape == PICTURE:
        path.addRoundedRect(QRectF(-0.46, -0.46, 0.92, 0.92), 0.2, 0.2)
    elif shape == DIAMOND:
        path.addPolygon(_closed([(0.0, -0.5), (0.5, 0.0), (0.0, 0.5), (-0.5, 0.0)]))
    elif shape in (HEXAGON, OCTAGON):
        sides = 6 if shape == HEXAGON else 8
        first = 0.0 if shape == HEXAGON else math.pi / 8
        path.addPolygon(_closed([(0.5 * math.cos(first + n * math.tau / sides),
                                  0.5 * math.sin(first + n * math.tau / sides)) for n in range(sides)]))
    elif shape == CHEVRON:
        path.addPolygon(_closed([(-0.5, -0.45), (0.0, 0.05), (0.5, -0.45), (0.5, -0.05),
                                 (0.0, 0.5), (-0.5, -0.05)]))
    elif shape == ARROW:
        path.addPolygon(_closed([(-0.14, -0.5), (0.14, -0.5), (0.14, 0.02), (0.4, 0.02), (0.0, 0.5),
                                 (-0.4, 0.02), (-0.14, 0.02)]))
    else:
        path.addEllipse(QPointF(0.0, 0.0), 0.5, 0.5)
    return path


def _closed(points) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in (*points, points[0])])


@lru_cache(maxsize=512)
def _words(text: str, family: str) -> QPainterPath:
    """The outline of a text's letters in the bold font of *family* at
    REF_PX, its lines under one another, each with its middle at x = 0,
    the whole with its middle at y = 0."""
    font = QFont(family)
    font.setBold(True)
    font.setPixelSize(REF_PX)
    whole = QPainterPath()
    whole.setFillRule(Qt.WindingFill)
    for n, line in enumerate(text.split("\n")):
        one = QPainterPath()
        one.addText(0.0, 0.0, font, line)
        one.translate(-one.boundingRect().center().x(), n * REF_PX * LEADING)
        whole.addPath(one)
    whole.translate(0.0, -whole.boundingRect().center().y())
    return whole


def text_px(shape: str, text: str, side: float, k: float, family: str) -> float:
    """The font size of a marker's *text*, on a shape *side* px wide or, for
    NONE, alone: a share of the side, smaller for a text wider than its
    shape has room for, and never under TEXT_LEAST_PX at 100% text (*k* is
    the text size's factor). A text too long for its shape at that size is
    over the shape's sides: one too small to read would say nothing."""
    lines = text.split("\n")
    longest = max(map(len, lines))
    if shape == NONE:
        size = side * ALONE * (1.0 if longest <= 2 else max(0.55, 2.4 / longest)) / (
            1 + 0.5 * (len(lines) - 1))
    else:
        size = side * ON_SHAPE.get(shape, ON_OTHER) / (1 + 0.5 * (len(lines) - 1))
        widest = _words(text, family).boundingRect().width() * size / REF_PX
        room = side * ROOM.get(shape, ROOM_OTHER)
        if widest > room > 0:
            size *= room / widest
    return max(TEXT_LEAST_PX * k, size)


# ---------------------------------------------- a marker kept as a picture --

class Sprite(NamedTuple):
    """A marker drawn once and kept: the *image*, how far its shape's
    middle is from its left and top edge (*ox*, *oy*), and its *wide* and
    *high*, all four in the canvas's pixels."""
    image: QImage
    ox: float
    oy: float
    wide: float
    high: float


_sprites: OrderedDict = OrderedDict()   # what it shows and how large -> Sprite or None
_sprite_bytes = 0
_held: set | None = None    # the keys of the pictures that the view being worked out shows


def forget() -> None:
    """Drop the pictures read and the markers drawn: each is made again
    when it is next asked for."""
    global _sprite_bytes
    _arts.clear()
    _refused.clear()
    _sprites.clear()
    _sprite_bytes = 0
    _words.cache_clear()
    _extent.cache_clear()


def sprite(shape: str, rgba: tuple, text: str, art: Art | None, wide: int, high: int,
           slanted: bool, ratio: float, k: float, family: str, turned: float = 0.0,
           dark: bool = False) -> Sprite | None:
    """A marker's look *wide* by *high* of the screen's pixels (*ratio* of
    them to one of the canvas's), kept: its shape or its picture, *turned*
    that far (Spot.turn), with its text, upright or, *slanted*, lying on
    the tilted ground, its edge that of the *dark* theme or the light one.
    None for a marker with nothing to show.

    The kept ones hold SPRITES_BYTES at most, the longest unused let go
    first, with one exception: while a view is worked out (Shown.listed)
    none is let go, and after it none that the view shows (_trim)."""
    global _sprite_bytes
    key = (shape, rgba, text, art.serial if art is not None else 0, wide, high, slanted, ratio, k,
           family, turned, dark)
    if _held is not None:
        _held.add(key)
    if key in _sprites:
        _sprites.move_to_end(key)
        return _sprites[key]
    made = _sprites[key] = _made(shape, rgba, text, art, wide, high, slanted, ratio, k, family, turned,
                                  dark)
    _sprite_bytes += made.image.sizeInBytes() if made is not None else 0
    if _held is None:
        _trim((key,))
    return made


def _trim(shown=()) -> None:
    """The kept pictures brought back under SPRITES_BYTES, the longest
    unused first, and never one of *shown*, the keys of those a view shows.

    Design: A view keeps the pictures it shows. Zoomed in, each marker's
    picture is as large as SPRITE_MOST allows, a quarter of a megabyte, and
    a map's different looks together hold more than SPRITES_BYTES: 52 looks
    are 11.8 MB at two of the screen's pixels to one. With the cap alone a
    picture was made for every marker of the map, on the canvas or off it,
    and each one made let go of one that the same repaint or the next
    needed. Measured 2026-12-28 with 120 made-up markers of 52 looks, two
    of them on the canvas, at 1407 x 1123 and two of the screen's pixels to
    one, zoomed in 11.6 times: every step of a drag made 104 pictures anew
    and took 75 to 84 ms, where the canvas without markers took 12 to 13
    (in the isometric view 66 pictures, and 47 to 49 ms against 9 to 10).

    So a picture is made only for a marker that is on the canvas (extent
    says where it would be, and draws nothing), and the cap takes nothing
    that the view just worked out shows. What a view shows may so hold more
    than the cap for as long as it is the view. The list a view keeps
    (Shown.listed) holds those pictures in any case, so the cap never freed
    them: it had them made again. The same steps now make none anew and
    take 9.1 to 10.4 ms against 8.7 to 10.0 without markers (6.1 to 6.8
    against 5.5 to 5.7 in the isometric view)."""
    global _sprite_bytes
    while _sprite_bytes > SPRITES_BYTES and _sprites:
        key = next(iter(_sprites))
        if key in shown:
            break       # all that follow were used after it: they are the view's too
        old = _sprites.pop(key)
        _sprite_bytes -= old.image.sizeInBytes() if old is not None else 0


def writes(shape: str, text: str, art: Art | None) -> bool:
    """Whether a marker's text is drawn. On its shape, always. With its
    picture, only on a plain one, a white shape that the addon tints and
    writes on: a picture with colours of its own, and the picture of a
    marker that is a text alone, show their sign themselves (see the
    module)."""
    return bool(text) and (art is None or (art.plain and shape != NONE))


def signed(text: str, art: Art | None) -> bool:
    """Whether a marker's picture has the marker's sign as a part of it: a
    coloured picture of a marker that has a text, as a blue diamond with a
    2 on it. Such a one is SIGNED_PX wide at least.

    Measured 2026-12-28 on the maintainer's installed addons: the sign is
    0.34 to 0.36 of the height of Elms Markers' eighteen such pictures and
    0.41 to 0.42 of Crutch Alerts' fourteen. At LEAST_PX, 16, that is a
    digit 5.5 to 6.8 px high; at 20 it is 6.9 to 8.4 px."""
    return bool(text) and art is not None and not art.plain


class _Laid(NamedTuple):
    """Where the parts of a marker's look are, before any is drawn: what
    turns the unit shape into it (*turn*), the shape's outline (*body*) or
    the square its picture is drawn into (*room*, with a *halo* of that
    many screen pixels for its edge), the letters' outline (*words*) with
    the width of their edge (*rim*), and the picture all of it needs, in
    the screen's pixels from the shape's middle."""
    turn: QTransform
    body: QPainterPath | None
    room: QRectF | None
    halo: int
    words: QPainterPath | None
    rim: float
    left: int
    top: int
    across: int
    down: int


def _laid(shape, text, pictured, wide, high, slanted, ratio, k, family, turned) -> _Laid | None:
    """The parts of a marker's look *wide* by *high* of the screen's
    pixels; *text* is the text written on it, '' for none, and *pictured*
    whether an addon's picture stands for its shape. *turned* turns the
    shape or the picture and not the text. None for a marker with nothing
    to show."""
    w, h = wide / ratio, high / ratio
    side = math.sqrt(w * h)
    turn = _turn(w, h, slanted, turned)
    edge = EDGE_PX * k
    body = room = words = None
    halo, rim = 0, 0.0
    box = QRectF()
    if pictured:
        halo = max(1, round(edge * ratio))
        room = QRectF(-0.5 - halo / wide, -0.5 - halo / high, 1 + 2 * halo / wide, 1 + 2 * halo / high)
        box = turn.mapRect(room)
    elif shape not in (NONE, _LABEL):
        body = turn.map(outline(shape, ring_stroke(side, k, slanted)))
        box = body.boundingRect().adjusted(-edge - 0.5, -edge - 0.5, edge + 0.5, edge + 0.5)
    if text:
        size = w if shape == _LABEL else text_px(shape, text, side, k, family)
        words = QTransform.fromScale(size / REF_PX, size / REF_PX).map(_words(text, family))
        rim = min(RIM_PX * k, max(0.75, RIM_SHARE * size))
        if not words.isEmpty():
            box = box.united(words.boundingRect().adjusted(-rim - 0.5, -rim - 0.5, rim + 0.5, rim + 0.5))
        else:
            words = None
    if box.isEmpty():
        return None
    left, top = math.floor(box.left() * ratio), math.floor(box.top() * ratio)
    return _Laid(turn, body, room, halo, words, rim, left, top,
                 math.ceil(box.right() * ratio) - left, math.ceil(box.bottom() * ratio) - top)


@lru_cache(maxsize=4096)
def _extent(shape, text, pictured, wide, high, slanted, ratio, k, family, turned) -> tuple | None:
    laid = _laid(shape, text, pictured, wide, high, slanted, ratio, k, family, turned)
    if laid is None:
        return None
    return -laid.left / ratio, -laid.top / ratio, laid.across / ratio, laid.down / ratio


def extent(shape: str, text: str, art: Art | None, wide: int, high: int, slanted: bool,
           ratio: float, k: float, family: str, turned: float = 0.0) -> tuple | None:
    """Where sprite() has the same marker's picture, with nothing drawn:
    (ox, oy, wide, high) as a Sprite has them, None for a marker with
    nothing to show. Kept, as numbers alone: what a view asks for each
    marker before it has a picture made, so that a marker off the canvas
    costs a look-up."""
    art = None if shape == _LABEL else art
    return _extent(shape, text if writes(shape, text, art) else "", art is not None, wide, high,
                   slanted, ratio, k, family, turned)


def _made(shape, rgba, text, art, wide, high, slanted, ratio, k, family, turned, dark) -> Sprite | None:
    art = None if shape == _LABEL else art
    laid = _laid(shape, text if writes(shape, text, art) else "", art is not None, wide, high,
                 slanted, ratio, k, family, turned)
    if laid is None:
        return None
    turn, body, room, halo, words, rim, left, top, across, down = laid
    edge = EDGE_PX * k
    stamp = _stamp(art, rgba[:3], wide, high, halo, dark) if art is not None else None
    image = QImage(across, down, QImage.Format_ARGB32_Premultiplied)
    if image.isNull():
        return None
    image.fill(Qt.transparent)
    image.setDevicePixelRatio(ratio)
    solid = QColor(*rgba[:3])
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.translate(-left / ratio, -top / ratio)
    if body is not None:
        # The edge under the fill, so that all of it is outside the shape:
        # drawn on a hairline ring's two sides it left nothing of the ring
        painter.setPen(_edge_pen(QColor(*edge_of(rgba, dark)), 2 * edge))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(body)
        painter.setPen(Qt.NoPen)
        painter.setBrush(solid)
        painter.drawPath(body)
    if stamp is not None:
        painter.save()
        painter.setTransform(turn, True)
        painter.drawImage(room, stamp)
        painter.restore()
    # See-through as a whole, not its edge over its fill. A text on a shape
    # stays whole, so that a faint shape's label can be read; a text alone
    # is all there is of its marker and has the marker's see-through
    alone = body is None and stamp is None
    if not alone:
        _fade(painter, rgba[3])
    if words is not None:
        ink = rgba[:3] if alone else ink_on(rgba)
        painter.setPen(_edge_pen(QColor(*edge_of(ink, dark)), 2 * rim))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(words)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(*ink))
        painter.drawPath(words)
    if alone:
        _fade(painter, rgba[3])
    painter.end()
    return Sprite(image, -left / ratio, -top / ratio, across / ratio, down / ratio)


def _fade(painter: QPainter, alpha: int) -> None:
    """What the painter's picture holds so far, as see-through as *alpha*
    of 255."""
    if alpha >= 255:
        return
    painter.save()
    painter.resetTransform()
    painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    device = painter.device()
    painter.fillRect(QRectF(0, 0, device.width(), device.height()), QColor(0, 0, 0, alpha))
    painter.restore()


def ring_stroke(side: float, k: float, slanted: bool = False) -> float:
    """How wide a ring's stroke is, as a share of a ring *side* px wide:
    RING_SHARE, and HAIR_PX at least, also where the isometric view's
    ground squeezes it to half."""
    return max(RING_SHARE, HAIR_PX * k * (2 if slanted else 1) / max(side, 1e-6))


def _turn(w: float, h: float, slanted: bool, turned: float = 0.0) -> QTransform:
    """What makes a shape one wide *w* by *h* px: seen from above, or lying
    on the isometric view's ground (positions_tilt.LINEAR). *turned*
    degrees against the clock, it is turned first, on the ground."""
    c = tilt.C
    ground = (QTransform(c * w, c / 2 * w, -c * h, c / 2 * h, 0.0, 0.0) if slanted
              else QTransform(w, 0.0, 0.0, h, 0.0, 0.0))
    # y is down here, so what turns with the clock on the screen is Qt's plus
    return QTransform().rotate(-turned) * ground if turned else ground


def _edge_pen(colour: QColor, width: float) -> QPen:
    pen = QPen(colour, width)
    pen.setJoinStyle(Qt.RoundJoin)
    pen.setCapStyle(Qt.RoundCap)
    return pen


def _line_pen(colour: QColor, width: float) -> QPen:
    pen = QPen(colour, width)
    pen.setCapStyle(Qt.SquareCap)
    return pen


@lru_cache(maxsize=64)
def _rim(shape: str, w: float, h: float, slanted: bool, stroke: float, edge: float,
         turned: float = 0.0) -> QPainterPath:
    """The edge of a large see-through shape *w* by *h* px, its middle at
    (0, 0), as an area *edge* wide that is all outside the shape. An opaque
    shape's edge is a line twice as wide under its fill (_made); a
    see-through fill showed that line's inner half, so the edge of a ring
    260 px wide was 2 px thick and that of one 254 px wide, which is a
    kept picture, 1 px. Kept, since a drag asks for the same one at each
    repaint: a ring's took 0.6 to 0.9 ms to work out and any other
    shape's 0.01 to 0.5 (2026-12-29, 260 and 900 px wide, on a busy
    machine)."""
    body = _turn(w, h, slanted, turned).map(outline(shape, stroke))
    return QPainterPathStroker(_edge_pen(QColor(*DARK), 2 * edge)).createStroke(body).subtracted(body)


def _round(ax: float, ay: float, bx: float, by: float, wide: float, edge: float) -> list:
    """The four lines, each *edge* wide and drawn with square ends, that
    edge a line *wide* wide from (ax, ay) to (bx, by) whose own ends are
    square: one along each side and one across each end, none over
    another."""
    long = math.hypot(bx - ax, by - ay)
    dx, dy = ((bx - ax) / long, (by - ay) / long) if long > 0 else (1.0, 0.0)
    half, out, cap = wide / 2, (wide + edge) / 2, edge / 2
    ax, ay, bx, by = ax - dx * half, ay - dy * half, bx + dx * half, by + dy * half
    sides = [QLineF(ax + dx * cap - dy * side, ay + dy * cap + dx * side,
                    bx - dx * cap - dy * side, by - dy * cap + dx * side) for side in (out, -out)]
    ends = [QLineF(x + dx * way - dy * out, y + dy * way + dx * out,
                   x + dx * way + dy * out, y + dy * way - dx * out)
            for x, y, way in ((ax, ay, -cap), (bx, by, cap))]
    return sides + ends


def _flat(items: tuple, width: float, height: float, ratio: float) -> tuple:
    """*items* with their paths, which come first, as pictures of what
    they cover of a canvas *width* by *height*; as they are when the
    pictures would hold more than LAYER_BYTES.

    A picture costs by what it covers, the part with no ink too, so the
    paths are not one picture with one box round them all. Measured
    2026-12-28 at 1407 x 1123 and two of the screen's pixels to one, in a
    room of 40 m (27 px a metre), a repaint of a view kept, the median of
    seven rounds: two rings of 8 m in opposite corners of the room were one
    picture of 15.3 MB and cost 0.73 ms more than no markers; as a picture
    each, of 0.8 MB, 0.33 ms (0.74 and 0.18 ms in the isometric view). Two
    of 16 m: 1.03 ms as one picture of 15.3 MB, 0.87 ms as two of 3.1 MB.
    A shape as wide as the room costs what it covers either way: one ring
    of 40 m is 18.9 MB and 1.9 ms.

    Paths that follow one another share a picture when the box round both
    is no larger than their own two boxes together, as a shape's edge and
    its fill are, and shapes that lie over one another: painted in their
    order, as they were. Pictures that would hold more than LAYER_BYTES
    together are one picture after all, which holds no more than the
    canvas has pixels."""
    paths = [item for item in items if item[0] == _SHAPE]
    rest = tuple(item for item in items if item[0] != _SHAPE)
    canvas = QRectF(0.0, 0.0, width, height)
    groups: list = []       # [the box of paths that follow one another, those paths]
    for item in paths:
        reach = item[2].widthF() / 2 + 1.0
        box = item[1].boundingRect().adjusted(-reach, -reach, reach, reach).intersected(canvas)
        if box.isEmpty():
            continue
        last = groups[-1] if groups else None
        if last is not None and _area(last[0].united(box)) <= _area(last[0]) + _area(box):
            last[0] = last[0].united(box)
            last[1].append(item)
        else:
            groups.append([box, [item]])
    if not groups:
        return rest
    if sum(_bytes(box, ratio) for box, _some in groups) > LAYER_BYTES:
        around = groups[0][0]
        for box, _some in groups[1:]:
            around = around.united(box)
        groups = [[around, [item for _box, some in groups for item in some]]]
        if _bytes(around, ratio) > LAYER_BYTES:
            return items
    pictures = [_pictured(box, some, ratio) for box, some in groups]
    return items if None in pictures else (*pictures, *rest)


def _area(box: QRectF) -> float:
    return box.width() * box.height()


def _frame(box: QRectF, ratio: float) -> tuple:
    """(left, top, across, down) of the picture that covers *box*, in the
    screen's pixels."""
    left, top = math.floor(box.left() * ratio), math.floor(box.top() * ratio)
    return left, top, math.ceil(box.right() * ratio) - left, math.ceil(box.bottom() * ratio) - top


def _bytes(box: QRectF, ratio: float) -> int:
    _left, _top, across, down = _frame(box, ratio)
    return max(0, across) * max(0, down) * 4


def _pictured(box: QRectF, paths: list, ratio: float):
    """The paths *paths* as one picture of *box*, as paint() draws it; None
    when no such picture can be made."""
    left, top, across, down = _frame(box, ratio)
    if across <= 0 or down <= 0:
        return None
    image = QImage(across, down, QImage.Format_ARGB32_Premultiplied)
    if image.isNull():
        return None
    image.fill(Qt.transparent)
    image.setDevicePixelRatio(ratio)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.translate(-left / ratio, -top / ratio)
    for _kind, path, pen, brush in paths:
        painter.setPen(pen)
        painter.setBrush(brush)
        painter.drawPath(path)
    painter.end()
    return _IMAGE, QPointF(left / ratio, top / ratio), image, None


# ----------------------------------------------- what the canvas is given --

def _sound(view) -> bool:
    """Whether a projection's numbers can be drawn with."""
    return all(map(math.isfinite, (view.scale, view.ox, view.oy))) and view.scale > 0


class Shown:
    """The markers on one map, as the canvas paints them (see the module).
    *spots* is each of them and *counts* how many each source has here,
    {source: number}, in a view or not (in_view). An empty one is false.

    paint() is the one thing the canvas calls. What it draws is worked out
    by listed() for a view and kept for as long as the view is the same;
    *fault* is the last error that kept it from being worked out, None when
    there was none: with a painter open nothing may be raised. *unread*
    says that a picture of one of its markers is on the disk and could not
    be opened when this was made, so that the marker has its shape for now
    (Layer.holds)."""

    def __init__(self, spots=(), addons=None):
        self.spots = tuple(spots)
        self.counts = _counted(spot.source for spot in self.spots)
        self.fault = None
        self._arts: dict = {}     # a picture's path -> Art or None
        lines: dict = {}
        lying, standing = [], []
        unopened = _unopened
        for spot in self.spots:
            if spot.kind == LINE:
                lines.setdefault((spot.rgba, spot.size), []).append((spot.x, spot.y, spot.x2, spot.y2))
                continue
            if spot.picture and spot.picture not in self._arts:
                self._arts[spot.picture] = picture(addons, spot.picture)
            (lying if spot.lies else standing).append(spot)
        self.unread = _unopened != unopened
        # The lines as (a colour, a width in shares of the map, the ends of each line of both)
        self._lines = tuple((rgba, size, tuple(ends)) for (rgba, size), ends in lines.items())
        self._lying = tuple(lying)
        self._standing = tuple(standing)
        # Far to near in the isometric view: down the screen is x + y there
        self._far_to_near = tuple(sorted(standing, key=lambda spot: spot.x + spot.y))
        # (the view it is for, the mask, what is painted, whether its paths are still paths)
        self._listed = (None, None, (), False)
        self._texts = (None, {})          # (the mask, a whole text -> whether it names a player)

    def __bool__(self) -> bool:
        return bool(self.spots)

    def in_view(self, view, width: float, height: float, names=NO_MASK) -> dict:
        """How many of each source's markers are in the picture of a canvas
        *width* by *height* whose projection is *view*, under the Hide names
        mask *names*, {source: number}: an icon or a line any part of which
        is there, and a text alone whose middle is.

        For the window's words, which gave *counts* at first. A map covers
        a whole trial's rooms, or a floor of them, and a fight is in one:
        of 14 boss fights of three real logs the words had 24 or 48
        markers in 13, where none was painted in six and at most 22 in
        the rest.

        An icon is asked for by its shape, as large and as far turned as it
        is drawn. By its middle alone, as it was next, one of three circles
        of 43 to 48 m of M0R Markers' own covered 15% of the picture of a
        real fight and the words had no marker."""
        if view is None or not (width > 0 and height > 0) or not _sound(view):
            return {}
        k, canvas = text_scale(), QRectF(0.0, 0.0, width, height)

        def seen(spot: Spot) -> bool:
            ax, ay = view.point(spot.x, spot.y)
            if spot.kind == LINE:
                bx, by = view.point(spot.x2, spot.y2)
                return clipped((ax / width, ay / height), (bx / width, by / height), 0.0, 1.0) is not None
            art, text, w, h = self._drawn(spot, view.scale, k, names)
            slanted = bool(view.tilted and spot.lies)
            if view.tilted and not spot.lies:
                ay -= h / 2
            if art is None and spot.shape == NONE:
                return bool(text) and 0 <= ax <= width and 0 <= ay <= height
            reach = math.hypot(w, h) / 2
            if ax + reach < 0 or ax - reach > width or ay + reach < 0 or ay - reach > height:
                return False
            if reach <= ax <= width - reach and reach <= ay <= height - reach:
                return True
            body = QPainterPath()
            if art is not None:
                body.addRect(QRectF(-0.5, -0.5, 1.0, 1.0))
            else:
                body = outline(spot.shape, ring_stroke(math.sqrt(w * h), k, slanted))
            return _turn(w, h, slanted, spot.turn).map(body).translated(ax, ay).intersects(canvas)
        return _counted(spot.source for spot in self.spots if seen(spot))

    def art(self, spot: Spot) -> Art | None:
        """The picture drawn for *spot*, None when it is drawn as its shape."""
        return self._arts.get(spot.picture) if spot.picture else None

    def text(self, spot: Spot, names=NO_MASK) -> str:
        """The text drawn for *spot* under the Hide names mask *names*: its
        own, the user's label, or none where the mask is on and the
        marker's whole text holds a name it hides (names_a_player)."""
        if not spot.text or not names.active:
            return spot.text
        if self._texts[0] is not names:
            self._texts = (names, {})
        kept = self._texts[1]
        label = spot.label or spot.text
        if label not in kept:
            kept[label] = names_a_player(label, names)
        return "" if kept[label] else spot.text

    def _drawn(self, spot: Spot, scale: float, k: float, names) -> tuple:
        """(its picture, its text, how wide, how high) an icon is drawn on
        a map *scale* px a side: its size in the world, and at least what
        the module says for one of its kind."""
        art, text = self.art(spot), self.text(spot, names)
        least = (SIGNED_PX if signed(spot.text, art) else LEAST_PX) * k
        if not spot.lies:
            side = max(least, spot.size * scale)
            return art, text, side, side
        if not text and art is None:
            least = DOT_PX * k
        w, h = spot.wide * scale, spot.high * scale
        mean = math.sqrt(w * h)
        if mean < least:
            w, h = (w * least / mean, h * least / mean) if mean > 0 else (least, least)
        return art, text, w, h

    def paint(self, painter: QPainter, view, size, ratio: float, font: QFont, names=NO_MASK,
              dark: bool = False) -> None:
        """Drawn on a canvas of this *size* whose projection is *view*
        (positions_tilt.Projection), *ratio* of the screen's pixels to one
        of the canvas's, in *font*'s family, under the Hide names mask
        *names*, for the *dark* theme or the light one. The painter is left
        as it was."""
        try:
            items = self.listed(view, size.width(), size.height(), ratio, font, names, dark)
        except Exception as error:   # noqa: BLE001  whatever it is: raised here, it would end the app
            # Without its traceback: that holds this call, and so the painter, past the repaint
            error.__context__ = error.__cause__ = None
            self.fault, items = error.with_traceback(None), ()
        if not items:
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        for kind, what, pen, brush in items:
            if kind == _IMAGE:
                painter.drawImage(what, pen)
            elif kind == _SHAPE:
                painter.setPen(pen)
                painter.setBrush(brush)
                painter.drawPath(what)
            else:
                painter.setPen(pen)
                painter.drawLines(what)
        painter.restore()

    def listed(self, view, width: float, height: float, ratio: float, font: QFont,
               names=NO_MASK, dark: bool = False) -> tuple:
        """What paint() draws for a view, in order: the shapes that lie and
        are wider than SPRITE_MOST of the screen's pixels, the lines' edges
        and the lines, the other icons that lie, then those that stand, in
        the isometric view far to near. Each is (_IMAGE, where, the
        picture, None), (_SHAPE, a path on the canvas, its pen, its brush)
        or (_LINES, a list of lines on the canvas, their pen, None). Kept
        until the view, the size, the text size, the font, the theme or the
        mask is another.

        A path is what costs at a repaint (see the module), so a view that
        is asked for again as it was has its paths as pictures from then
        on (_flat): a moment after a moment pays for them once, and a drag
        or a zoom, each repaint another view, makes no picture it would
        throw away."""
        k, family = text_scale(), font.family()
        ratio = max(1.0, float(ratio))
        key = (tuple(view), width, height, ratio, k, family, bool(dark))
        at, mask, items, paths = self._listed
        if at == key and mask is names:
            if paths:
                items = _flat(items, width, height, ratio)
                self._listed = (key, names, items, False)
            return items
        items = tuple(self._list(view, width, height, ratio, k, family, names, bool(dark)))
        self._listed = (key, names, items, any(item[0] == _SHAPE for item in items))
        return items

    def _list(self, view, width, height, ratio, k, family, names, dark) -> list:
        """What listed() keeps. The markers' kept pictures that it shows
        are held while it works and after it (_trim)."""
        global _held
        if not _sound(view):
            return []
        _held = shown = set()
        try:
            return self._list_icons(view, width, height, ratio, k, family, names, dark)
        finally:
            _held = None
            _trim(shown)

    def _list_icons(self, view, width, height, ratio, k, family, names, dark) -> list:
        scale, tilted = view.scale, bool(view.tilted)
        large: list = []
        items = self._list_lines(view, width, height, k, dark)
        most = SPRITE_MOST

        def snapped(value: float) -> float:
            return round(value * ratio) / ratio

        def put(shape, rgba, text, art, wide, high, slanted, cx, cy, grown: float = 1.0,
                turned: float = 0.0) -> None:
            """The marker's kept picture (sprite) with its shape's middle
            at (cx, cy), *grown* times as large as it is kept. One that is
            outside the canvas is not painted, and no picture is made of
            it: where it would be is asked first (extent)."""
            box = extent(shape, text, art, wide, high, slanted, ratio, k, family, turned)
            if box is None:
                return
            left, top = cx - box[0] * grown, cy - box[1] * grown
            if left > width or top > height or left + box[2] * grown < 0 or top + box[3] * grown < 0:
                return
            made = sprite(shape, rgba, text, art, wide, high, slanted, ratio, k, family, turned, dark)
            if made is None:
                return
            if grown == 1.0:
                items.append((_IMAGE, QPointF(snapped(left), snapped(top)), made.image, None))
            else:
                items.append((_IMAGE, QRectF(left, top, made.wide * grown, made.high * grown),
                              made.image, None))

        for spot in self._lying:
            px, py = view.point(spot.x, spot.y)
            art, text, w, h = self._drawn(spot, scale, k, names)
            wide, high = max(1, round(w * ratio)), max(1, round(h * ratio))
            if max(wide, high) <= most:
                put(spot.shape, spot.rgba, text, art, wide, high, tilted, px, py, turned=spot.turn)
                continue
            if art is not None:   # the picture, kept small and stretched over its place
                grown = max(wide, high) / most
                put(spot.shape, spot.rgba, "", art, max(1, round(wide / grown)),
                    max(1, round(high / grown)), tilted, px, py, grown, spot.turn)
            elif spot.shape != NONE:
                reach = max(w, h)
                if not (px - reach > width or py - reach > height or px + reach < 0 or py + reach < 0):
                    stroke, thick = ring_stroke(math.sqrt(w * h), k, tilted), EDGE_PX * k
                    body = _turn(w, h, tilted, spot.turn).map(outline(spot.shape, stroke))
                    body.translate(px, py)
                    edge = QColor(*edge_of(spot.rgba, dark), spot.rgba[3])
                    if spot.rgba[3] >= 255:
                        large.append((_SHAPE, body, _edge_pen(edge, 2 * thick), _NO_BRUSH))
                    else:   # what of that line is outside the shape: the rest would show through it
                        rim = _rim(spot.shape, w, h, tilted, stroke, thick, spot.turn).translated(px, py)
                        large.append((_SHAPE, rim, _NO_PEN, QBrush(edge)))
                    large.append((_SHAPE, body, _NO_PEN, QBrush(QColor(*spot.rgba))))
            if writes(spot.shape, text, art):
                # Its text upright over it, as large as on a small one, and whole
                size = max(1, round(text_px(spot.shape, text, math.sqrt(w * h), k, family) * ratio))
                grown = max(1.0, size / LABEL_MOST)
                ink = spot.rgba if spot.shape == NONE else (*ink_on(spot.rgba), 255)
                put(_LABEL, ink, text, None, round(size / grown), 1, False, px, py, grown)
        for spot in (self._far_to_near if tilted else self._standing):
            px, py = view.point(spot.x, spot.y)
            art, text, side, _high = self._drawn(spot, scale, k, names)
            wide = max(1, round(side * ratio))
            grown = 1.0
            if wide > most:
                grown, wide = wide / most, most
            # Upright on its place in the isometric view, its middle on it from above
            put(spot.shape, spot.rgba, text, art, wide, wide, False,
                px, py - (wide * grown / ratio / 2 if tilted else 0.0), grown)
        return large + items

    def _list_lines(self, view, width: float, height: float, k: float, dark: bool) -> list:
        """The lines: first every edge, then every line over them, so that
        where two meet neither's edge cuts the other. A line is as wide as
        it is in the world, in the isometric view squeezed with the ground
        (half as wide where it runs across the screen, as wide where it
        runs down it), and HAIR_PX at least. Its ends are square, half its
        width past each end, which closes the corner where two lines meet.

        Each is a plain line between two points of the canvas, and those of
        one colour and width are painted in one call: Qt paints such a line
        with a square or flat end far faster than one with a round end, or
        than a path (see the module)."""
        scale, tilted = view.scale, bool(view.tilted)
        hair, edge = HAIR_PX * k, EDGE_PX * k
        under: dict = {}
        over: dict = {}
        for rgba, size, ends in self._lines:
            rim = (*edge_of(rgba, dark), rgba[3])
            for x, y, x2, y2 in ends:
                (ax, ay), (bx, by) = view.point(x, y), view.point(x2, y2)
                wide, long = size * scale, math.hypot(bx - ax, by - ay)
                if tilted and long > 0:
                    # The ground's areas are SQUEEZE of what they are from above: a
                    # band is as much thinner as its line is not shorter
                    wide *= SQUEEZE * math.hypot(x2 - x, y2 - y) * scale / long
                wide = round(max(hair, wide) * 4) / 4
                reach = wide + edge + 1.0
                cut = clipped((ax, ay), (bx, by), -reach, max(width, height) + reach)
                if cut is None:
                    continue
                (ax, ay), (bx, by) = cut
                over.setdefault((rgba, wide), []).append(QLineF(ax, ay, bx, by))
                if rgba[3] >= 255:
                    # Its edge is a wider line under it
                    under.setdefault((rim, wide + 2 * edge), []).append(QLineF(ax, ay, bx, by))
                else:
                    # Under a see-through line that would darken all of it: four lines round it
                    under.setdefault((rim, edge), []).extend(_round(ax, ay, bx, by, wide, edge))
        return [(_LINES, some, _line_pen(QColor(*colour), wide), None)
                for group in (under, over) for (colour, wide), some in group.items()]
