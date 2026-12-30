"""
A room's two pictures from its triangles: from above, and in the tilt of the
app's isometric view.

Heights. The marks of a replay lie in one plane, because the log gives no
height, and the floor of a room does not: it has steps, and dips by a metre or
two. So every surface is lowered by the height the floor has below it. The
floor becomes flat, and what a player stands on is where the player's mark is.

The floor that counts is the ground one sees, which is not everywhere the one
that ground.py found (*seen_ground*). Vashai and S'kinrai's players walk on a
sheet nobody sees, some 60 cm over the ground, and in the tilted picture that
ground lay 1.7 times as far to the south-east of the marks.

What is in front is settled for each pixel by itself, with a depth buffer. The
first try drew whole triangles from back to front, and the walls had saw teeth
where two models meet (Chris, 2026-12-29).

What is left out, so that the fight can be seen: nothing stands higher than
STUB over the floor where the ground seen through that pixel is floor of the
room, within 9 m of a place where a player stood. A near wall ends as a level
stub along the floor's edge. What stands behind the floor is whole.

What fades: scenery, over the last 3 m of its reach from the floor, 11 m; its
foot, 9 to 15 m below the floor; its top; and all at the edge of the square.
The tilted picture ends some 8 m below the square's near corner, and over the
last 3 m of that the scenery fades too, or cliffs would end in a straight line.
What is fading would still hide what stands behind it. So in the tilted
picture the scenery within 5.5 m of the floor is drawn a second time beneath
the rest, and in both the whole a second time without its fading top: at 14.9
m over Count Ryelaz's room lies a slab that could not be seen and had left
black patches along the walls.

A path drawn as several squares (rooms.py) needs more than its squares: a wall
near the border of one would hide the floor of the next, which that square
knows nothing about. So the floor is found MARGIN further out than is drawn.
That is how far behind it the tallest wall hides the ground: TOP times 1.73.

Where a group only passed, or the fight kept to one part of a wide room, 9 m
about the places is too little: a group that cuts across the corner of a hall
was not near the rest of it, which left half the hall under its vault, and the
trees before Varlariel hid a terrace. So on a path, and in the rooms rooms.py
calls *open*, the floor is kept in sight within PASSED of the places.

The surfaces have the game's textures and the bumps of them, and what the
game never shows is not there (granny.py, skins.py). The pictures before these
were one grey for all, and had the walls that only stop the camera. Chris saw
four levels of texture in Sunspire's rooms and took the third, "Rich"
(2026-12-30): most of the game's colours, on a floor kept dark or pale enough
for the marks. How dark and how pale is the app's to say (gui/positions_room.py),
for each theme, so a picture says how bright each point is among the others of
its room and not how bright it is.

Of a picture there are four parts, one under the other: how bright, from the
median of the room's floor or of all else (*coded*); the colour without its
brightness; where it is toned as the floor; and how solid it is. The parts of
one file cost 1.3 times what the three greys did. The second has one
brightness all over, which WebP keeps apart from the colours and packs to next
to nothing.

What is toned as the floor is more than the floor. A pillar's foot or a rock on
the floor, toned as the stone beyond, lay in a pale oval of its own: the ground
round it is not the floor by a few centimetres. So the gaps in the floor up to
a twentieth of the picture's width are toned as the floor, whatever is there.
Of a gap a little larger a round spot is left, bright on a fallen block in
the Foundation Stone Atronach's room: that is toned as the floor too.

What is laid over other surfaces with an alpha of its own, as dirt, moss and
webs are, is drawn over what is behind it. Only the nearest such surface of
each pixel counts. With nothing behind it is a surface of its own, from the
alpha SOLID on: the floor of the grate at Orphic's.

Water is no surface of its own here, because the client's was not found. What
lies under the height rooms.py gives for it takes a blue, more of it down to
DEEP and no more from there on, and keeps its brightness: the marks are read
on it as on the floor. The blue is one for both themes: a stronger one was
right in the dark theme and glaring in the light one. The ground's triangles
are a metre wide, and the shore had teeth of that size, so it follows a
smoother ground.
"""

from typing import NamedTuple

import cv2
import numpy as np

from boss_rooms.granny import HOLES, OUT, OVER, PAINT, PLACE, SECOND, SKIN
from boss_rooms.ground import nearest
from boss_rooms.skins import Spots

PIXELS = 0.16           # a centimetre of the ground, in the width of the tilted picture
WIDEST, LEAST = 2600, 1200
FINER = 2               # drawn this much larger, then shrunk: smooth edges
TOP, FOOT = 1500, -1500     # cm from the floor
LOW, UNDERFOOT = 60, -200   # what is drawn between these heights over the floor walked on is the floor
OFF, OFF_LEAST = 20, 10     # the ground seen is not where players stand: more than this over or under,
OFF_WIDE = 200              # over a patch at least so wide, which goes on as far as it is the second,
OFF_STOOD = 0.01            # has this share of the players' places on it,
OFF_FULL = 0.5              # and is off itself in this share of it, or it is a grating
FAR, NEAR = 1100, 550       # reach of the scenery from the floor
THROUGH = 0.4               # a hole, where a texture's alpha is less
SOLID = 0.4                 # what lies over nothing is there from this alpha on
FAINT, MOSTLY = 0.1, 0.5    # what lies over others is not there up to the one, and as high as it from the other on
LUMA = np.array([0.299, 0.587, 0.114], "f4")
MOST = 6                    # times the median: the brightest a picture tells apart
STRONGEST = 2               # times the brightness: the most a colour has of red, green or blue
AT_ONCE = 2_000_000         # pixels whose colour is worked out together, for the memory's sake
AS_FLOOR = 0.05             # of the picture's width: gaps in the floor toned as it is
SPOT = 1.6                  # and what is left of a larger gap, up to so many times the area
Q = 2 ** -0.5
TALL = 0.866                # what a height keeps of its length in the tilted view
QUALITY = 60                # of the WebP
IN_SIGHT = 900              # cm about a player's place where nothing hides the floor
PASSED = 2500               # the same on a path and in an open room
MARGIN = 2600               # of a path's squares: cm of floor known about each
BLUE = np.array([0.5, 1.08, 1.9], "f4")     # of the water, as bright as what lies under it
WET, DEEP = 0.55, 25        # how much of it a surface takes, from so many cm under the water on


class Look(NamedTuple):
    """One of the two views, for a box of a given size: *scale* in pixels of
    the large drawing for a centimetre, *pad* the room above the square."""
    tilted: bool
    wide: int
    high: int
    pad: int
    scale: float

    @classmethod
    def of(cls, tilted: bool, half: float) -> "Look":
        wide = int(np.clip(round(4 * half * Q * PIXELS), LEAST, WIDEST))
        if not tilted:
            wide = int(wide * Q) // 2 * 2 * FINER
            return cls(False, wide, wide, 0, wide / (2 * half))
        wide = wide // 2 * 2 * FINER
        scale = wide / (4 * half * Q)
        pad = int(TOP * TALL * scale) // FINER * FINER
        high = (wide // 2 + pad + int(TOP * TALL * scale * 0.55)) // FINER * FINER
        return cls(True, wide, high, pad, scale)

    @property
    def eye(self) -> np.ndarray:
        """The way to it."""
        return np.array([0.6124, 0.5, 0.6124] if self.tilted else [0, 1.0, 0])

    @property
    def light(self) -> np.ndarray:
        way = np.array([-0.55, 0.75, 0.15] if self.tilted else [-0.5, 0.75, -0.45])
        return way / np.linalg.norm(way)

    @property
    def stub(self) -> float:
        return 60 if self.tilted else 120

    @property
    def top(self) -> float:
        return TOP if self.tilted else 700

    @property
    def fades(self) -> float:
        """Over how much of its height below the top."""
        return 400 if self.tilted else 150

    @property
    def foot(self) -> np.ndarray:
        """How much is left of the scenery in each row: none in the last."""
        above = self.high - 1 - np.arange(self.high, dtype="f4")[:, None]
        return np.clip(above / (300 * TALL * self.scale), 0, 1) if self.tilted else np.ones_like(above)

    def on_paper(self, places, half: float) -> tuple:
        """(x, y, nearness) of places in the box, x y z from its middle."""
        x, y, z = places[..., 0], places[..., 1], places[..., 2]
        if not self.tilted:
            return (x + half) * self.scale, (z + half) * self.scale, y
        return (self.wide / 2 + Q * (x - z) * self.scale,
                self.pad + Q / 2 * (x + z) * self.scale + half * Q * self.scale - TALL * y * self.scale,
                places @ self.eye.astype("f4"))

    def ground(self, half: float) -> tuple:
        """The place on the marks' plane under each pixel, as (x, z)."""
        down, across = np.mgrid[0:self.high, 0:self.wide].astype("f4") + 0.5
        if not self.tilted:
            return across / self.scale - half, down / self.scale - half
        apart = (across - self.wide / 2) / (Q * self.scale)
        along = (down - self.pad - half * Q * self.scale) / (Q / 2 * self.scale)
        return (along + apart) / 2, (along - apart) / 2


def blurred(grid, by: float) -> np.ndarray:
    return cv2.GaussianBlur(grid, (0, 0), by)


def distance(empty, cell: float) -> np.ndarray:
    """From each cell to the nearest one that is not *empty*, in cm."""
    return cv2.distanceTransform(empty.astype("u1"), cv2.DIST_L2, 5) * cell


def seen_ground(ground, dressed, half: float, skins, path: bool = False):
    """*ground* with its floor at the height of the ground that is seen. The
    same *ground* where the two are nowhere apart.

    ground.py looks for what players can stand on, seen or not. Over the
    ground may lie a sheet that is not drawn. And under paving or a low
    platform the ground goes on, and of the two the search takes the one
    nearer to the floor beside it, which is the lower. Of the 72 rooms 34 have
    such ground where players stood (#630). It is lower than the floor found
    under nearly all of the places in Vashai and S'kinrai's room (59 cm, the
    median) and in Ryelaz and Zilyesset's (51), 71% in Yaseyla's (49) and 61%
    in the square of the way that leads to Ryelaz' (46). It is higher in the
    others, by 17 to 47 cm: under nearly all of the places in the Celestial
    Mage's (25) and Lylanar and Turlassil's (23), and half in the Shaper's (32).

    What is seen is the highest surface that faces up in each cell, from
    UNDERFOOT to LOW over the floor found, where its texture is no hole. Mist
    and webs, laid OVER others, count only close to the floor and where they
    hide most of it, and only the uppermost, as in the picture. A gap, a step's rim and a rock's foot have other heights
    too: what counts is wider than those (OFF_WIDE) and was stood on
    (OFF_STOOD). Without the latter the floor would follow the rock under the
    lava round Yolnahkriin's terrace, 1.3 m down over 2,466 square metres,
    where 16 of the places are.

    A patch is taken whole, or the drawing would have a crack in level ground.
    Lylanar's deck lies 19 to 26 cm over the floor found, and its planks have
    slits between them: with one limit, and the slits left open, a third of it
    was raised and the rest not. A grating is no deck: its bars are less than
    half of it (OFF_FULL), and most of what is seen is the ground between
    them. Of 145 patches 5 are such, 21 to 43% full; the others are 52% or
    more. So that no crack comes between two pictures, one place is enough on
    a *path*, whose squares overlap: the same patch has 1% of the places in one
    square and less in the next. Where two squares show the same floor, their
    heights differed by more than 12 cm under 19% of the places on the way to
    Xoryn and 7% of Opulent Ordeal's; now 4 and 2%.

    Checked on the pictures alone: the grain of the floor in the tilted one,
    laid flat, against that in the one from above, where no height moves
    anything. In windows of 5 m Vashai's was 96 cm off, the median, and is 4."""
    count = len(ground.floor)
    cell = 2 * half / count
    places = dressed.corners[:, :, PLACE]
    normal = np.cross(places[:, 1] - places[:, 0], places[:, 2] - places[:, 0])
    level = abs(normal[:, 1]) > 0.55 * np.maximum(np.linalg.norm(normal, axis=1), 1e-3)
    corners, which = dressed.corners[level], dressed.which[level]
    x, z = ((corners[:, :, n] + half) / cell for n in (0, 2))
    height, floor = corners[:, :, 1], ground.floor.ravel()
    worn = Worn(dressed.materials, which, corners, sizes_of(corners, which), np.stack([x, z], 2), skins)

    def highest(some, clear: float) -> Front:
        """Of these triangles, where they hide more than *clear*."""
        def there(which, u, v, pixel, tall, _near) -> np.ndarray:
            here = tall > floor[pixel] + UNDERFOOT
            here[here] = worn.alpha(some[which[here]], u[here], v[here]) > clear
            return here
        found = in_front(x[some], z[some], height[some], height[some], ground.floor + LOW, there)
        return found._replace(which=np.append(some, -1)[found.which])
    found, laid = highest(np.nonzero(~worn.over)[0], THROUGH), highest(np.nonzero(worn.over)[0], FAINT)
    # As Drawing.scenery() has it: of what is laid over others the nearest alone
    at = np.nonzero((laid.which >= 0) & (laid.height < floor + 25) & ((found.which < 0) | (laid.height > found.height - 5)))[0]
    at = at[worn.alpha(laid.which[at], laid.u[at], laid.v[at]) > MOSTLY]
    found.which[at], found.height[at] = laid.which[at], laid.height[at]
    drawn = (found.which >= 0).reshape(count, count)
    under = np.where(drawn, ground.floor - found.height.reshape(count, count), 0).astype("f4")
    wide = round(OFF_WIDE / cell) | 1
    piece = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (wide, wide))

    def closed(off) -> np.ndarray:
        """With its gaps under half a metre: a deck is planks and slits."""
        return cv2.morphologyEx(off.astype("u1"), cv2.MORPH_CLOSE, np.ones((5, 5), "u1"))

    def patches(off) -> np.ndarray:
        return cv2.morphologyEx(closed(off), cv2.MORPH_OPEN, piece)
    lower, least = np.zeros_like(under), 1 if path else OFF_STOOD * len(ground.down)
    # Each way by itself: beside a platform lies the drop from its edge
    for way in (1, -1):
        by = way * under
        many, label = cv2.connectedComponents(patches(by > OFF_LEAST))
        stood = np.bincount(label[ground.down, ground.across], minlength=many)
        far = np.bincount(label[patches(by > OFF) > 0], minlength=many)
        full = np.bincount(label[by > OFF_LEAST], minlength=many) / np.maximum(np.bincount(label[drawn], minlength=many), 1)
        off = [n for n in range(1, many) if far[n] and stood[n] >= least and full[n] >= OFF_FULL]
        # To the patch's own edge, whose corners the round piece leaves out,
        # and not past it, where the two are one, nor into the next patch
        taken = np.isin(label, off)
        there = (cv2.dilate(taken.astype("u1"), piece) > 0) & (taken | (label == 0))
        known = there & (by > OFF_LEAST / 2)
        share = known.astype("f4")
        much = blurred(by * share, 3) / np.maximum(blurred(share, 3), 1e-3)     # not each flagstone
        lower = np.where(there & (closed(known) | ~drawn), way * much, lower)
    if not lower.any():
        return ground
    floor = (ground.floor - lower).astype("f4")
    return ground._replace(floor=floor, near=nearest(floor))


class Plan:
    """What the drawing asks about the floor, as grids over the box: *ground*
    is what ground.py found. *shown*: half the side of the square to draw,
    where the box is larger. *sight*: how far from a player's place the floor
    is kept in sight."""

    def __init__(self, ground, half: float, shown: float | None = None, sight: float = IN_SIGHT):
        self.half, self.count = half, len(ground.floor)
        self.shown = shown or half
        self.cell = 2 * half / self.count
        missing = np.isnan(ground.floor)
        # The floor's own height, and away from it an ever smoother one: a
        # wall 5 m off must not have the floor's every step in it
        rough = np.clip((distance(missing, self.cell) - 150) / 300, 0, 1)
        level = blurred(ground.near, 6) * (1 - rough) + blurred(ground.near, 32) * rough
        self.level = np.where(missing, level, blurred(np.where(missing, level, ground.floor), 1.5)).astype("f4")
        floor = cv2.morphologyEx((~missing).astype("u1"), cv2.MORPH_CLOSE, np.ones((3, 3), "u1"))
        self.filled = self._fill(floor, ground)
        self.soft = blurred(floor.astype("f4"), 1.6)
        self.floor = floor > 0
        self.reach = distance(~self.floor, self.cell).astype("f4")
        # The floor to keep in sight, its narrow gaps closed
        nobody = np.ones_like(floor)
        nobody[ground.down, ground.across] = 0
        away = distance(nobody, self.cell)
        fought = cv2.morphologyEx((self.floor & (away < sight)).astype("u1"), cv2.MORPH_CLOSE,
                                  cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
        beside = (self.reach < 250) & (away < sight + 300)     # from above a leaning wall hides more than its foot
        self.sight = {True: blurred(fought.astype("f4"), 4),
                      False: blurred((fought.astype(bool) | beside).astype("f4"), 4)}
        self.slope = self._slope()

    def _fill(self, floor, ground) -> np.ndarray:
        """Close the holes that are none, in *floor* itself: specks under 0.3
        square metres, and those under 12 where players stood, because a model
        that was left out took its ground with it. Where the latter were."""
        def holes():
            return cv2.connectedComponentsWithStats(1 - floor)
        _many, label, stats, _middles = holes()
        specks = np.nonzero(stats[:, 4] < 20)[0]
        floor[np.isin(label, specks[specks > 0])] = 1
        many, label, stats, _middles = holes()
        stood = np.bincount(label[ground.down, ground.across], minlength=many)
        wrong = [n for n in range(1, many) if stood[n] >= 5 and stats[n, 4] * self.cell ** 2 < 120_000]
        filled = np.isin(label, wrong) & (floor == 0)
        floor[filled] = 1
        return cv2.dilate(filled.astype("u1"), np.ones((5, 5), "u1")) > 0

    def _slope(self) -> tuple:
        """The floor's way up as (x, y, z), much smoothed: the light on it
        shows a ramp and not each flagstone."""
        share = np.maximum(blurred(self.floor.astype("f4"), 6), 1e-3)
        height = blurred(np.where(self.floor, self.level, 0).astype("f4"), 6) / share
        south, east = (np.clip(way, -1, 1) for way in np.gradient(height, self.cell))
        up = 1 / np.sqrt(1 + east * east + south * south)
        return -east * up, up, -south * up

    def at(self, grid, x, z) -> np.ndarray:
        """The cell's value at each place."""
        def index(value):
            return np.clip(((value + self.half) / self.cell).astype(int), 0, self.count - 1)
        return grid[index(z), index(x)]

    def between(self, grid, x, z, outside: float | None = 0) -> np.ndarray:
        """The value at each place, from the four cells about it; *outside*
        None: past the edge as at the edge."""
        x, z = (((value + self.half) / self.cell - 0.5).astype("f4") for value in (x, z))
        return cv2.remap(grid.astype("f4"), x, z, cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE if outside is None else cv2.BORDER_CONSTANT,
                         borderValue=outside or 0)

    def edge(self, x, z) -> np.ndarray:
        """1, and less over the last 4 m of the square."""
        return np.clip((self.shown - np.maximum(abs(x), abs(z))) / 400, 0, 1)


def cut_up(corners, which, most: float) -> tuple:
    """The same surfaces with no side longer than *most*: a wall in one piece
    has one height over the floor, which is wrong along a ramp."""
    done, theirs = [], []
    while len(corners):
        places = corners[:, :, PLACE]
        sides = np.linalg.norm(places - np.roll(places, -1, 1), axis=2)
        long = sides.max(1) > most
        done.append(corners[~long])
        theirs.append(which[~long])
        corners, which, sides = corners[long], which[long], sides[long]
        row, first = np.arange(len(corners)), sides.argmax(1) if len(sides) else np.zeros(0, int)
        a, b, c = (corners[row, (first + n) % 3] for n in range(3))
        middle = (a + b) / 2
        corners = np.concatenate([np.stack([a, middle, c], 1), np.stack([middle, b, c], 1)])
        which = np.concatenate([which, which])
    return np.concatenate(done), np.concatenate(theirs)


def size_of(corners, columns) -> np.ndarray:
    """Twice the area of each triangle in the plane of two of its columns."""
    a, b = (corners[:, n][:, columns] - corners[:, 0][:, columns] for n in (1, 2))
    return abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])


def sizes_of(corners, which) -> np.ndarray:
    """(n, 2): the size of each triangle on its two textures, or on the
    ground's."""
    return np.stack([np.where(which == 0, size_of(corners, [0, 2]), size_of(corners, SKIN)), size_of(corners, SECOND)], 1)


class Surfaces:
    """The triangles near the floor, their heights counted from it, and with
    them (n, ...): *which* of the *materials* each has; its *normal*; the ways
    *along* and *across* its texture; the *sizes* it has on its two textures
    and on the ground's; how *far* from the floor it is, and whether it lies
    *low* enough to be the floor itself."""
    PER_TRIANGLE = ("corners", "which", "middle", "normal", "along", "across", "sizes", "far")

    def __init__(self, dressed, plan: Plan):
        self.materials = dressed.materials
        # What stands past the square, which on a path seen_ground() needs, is
        # not drawn and would hide what is
        places = dressed.corners[:, :, [0, 2]]
        here = ((places.min(1) < plan.shown) & (places.max(1) > -plan.shown)).all(1)
        self.corners, self.which = cut_up(dressed.corners[here].astype("f4"), dressed.which[here], 200)
        self.middle = self.corners[:, :, PLACE].mean(1)
        self._keep((abs(self.middle[:, [0, 2]]) < plan.shown + 150).all(1))
        one, two = (self.corners[:, n, PLACE] - self.corners[:, 0, PLACE] for n in (1, 2))
        normal = np.cross(one, two)
        size = np.linalg.norm(normal, axis=1)
        self.normal = normal / np.maximum(size, 1e-9)[:, None]
        self._textured(one, two)
        self._keep(size > 1e-3)
        flat = self.corners[:, :, PLACE].reshape(-1, 3)
        # OpenCV takes no picture longer than 32,767 a side
        under = np.concatenate([plan.between(plan.level, part[:, :1], part[:, 2:], None).ravel()
                                for part in np.array_split(flat, len(flat) // 30_000 + 1)])
        self.corners[:, :, 1] -= under.reshape(-1, 3)
        height = self.corners[:, :, 1]
        self.far = plan.at(plan.reach, self.middle[:, 0], self.middle[:, 2])
        self._keep((self.far < FAR + 200) & (height.max(1) > FOOT - 100) & (height.min(1) < TOP + 50))
        # What may be the floor itself; the pixel decides. It may lie lower
        # than what players walk on, on a patch too small for seen_ground()
        height = self.corners[:, :, 1]
        self.low = ((height.max(1) < LOW) & (height.min(1) > UNDERFOOT)
                    & ((abs(self.normal[:, 1]) > 0.55) | plan.at(plan.floor, self.middle[:, 0], self.middle[:, 2])))

    def _textured(self, one, two) -> None:
        """How each triangle lies on its textures, before the floor's height is
        taken from it."""
        (a, b), (c, d) = (((self.corners[:, n] - self.corners[:, 0])[:, SKIN]).T for n in (1, 2))
        turned = np.where(a * d - b * c < 0, -1, 1)[:, None]
        ways = (one * d[:, None] - two * b[:, None]) * turned, (two * a[:, None] - one * c[:, None]) * turned
        self.along, self.across = (way / np.maximum(np.linalg.norm(way, axis=1), 1e-9)[:, None] for way in ways)
        ground = self.which == 0
        self.along[ground], self.across[ground] = (1, 0, 0), (0, 0, 1)
        self.sizes = sizes_of(self.corners, self.which)

    def _keep(self, which) -> None:
        for name in self.PER_TRIANGLE:
            if hasattr(self, name):
                setattr(self, name, getattr(self, name)[which])


def between(of, which, u, v) -> np.ndarray:
    """A value of the three corners at a place in each triangle."""
    if of.ndim == 3:
        u, v = u[:, None], v[:, None]
    first = of[which, 0]
    return first + u * (of[which, 1] - first) + v * (of[which, 2] - first)


class Front(NamedTuple):
    """The triangle in front at each pixel's middle, -1 for none, and what
    there is known of it: its height, its nearness, and where in the triangle
    the pixel is."""
    which: np.ndarray
    height: np.ndarray
    near: np.ndarray
    u: np.ndarray
    v: np.ndarray


def in_front(x, y, near, height, limit, there, batch: int = 6_000_000) -> Front:
    """What is in front, of triangles with the corners *x* and *y* in pixels,
    their *near*ness and their *height*, as flat arrays. A point higher than
    *limit* at its pixel is not there, nor is one that there(triangles, u, v,
    pixels, heights, nearness) says is not."""
    high, wide = limit.shape
    best = np.full(high * wide, -1, np.int64)
    limits = limit.ravel()
    left, up = (np.maximum(np.ceil(v.min(1) - 0.5), 0).astype(int) for v in (x, y))
    right = np.minimum(np.floor(x.max(1) - 0.5), wide - 1).astype(int)
    down = np.minimum(np.floor(y.max(1) - 0.5), high - 1).astype(int)
    twice = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    some = np.nonzero((right >= left) & (down >= up) & (abs(twice) > 1e-3))[0]
    # Those of about one size together, so that each batch is a block of pixels
    across, along = (np.ceil(np.log2((b - a + 1)[some])).astype(int) for a, b in ((left, right), (up, down)))
    nearest = near.min() if len(near) else 0

    def each(values):
        return values.astype("f4")[:, None, None]
    for size in np.unique(across * 32 + along):
        columns, rows = 1 << (size // 32), 1 << (size % 32)
        alike = some[across * 32 + along == size]
        step_x, step_y = np.arange(columns, dtype="f4")[None, None], np.arange(rows, dtype="f4")[None, :, None]
        many = max(1, batch // (columns * rows))
        for start in range(0, len(alike), many):
            i = alike[start:start + many]
            to_x, to_y = step_x + each(left[i] + 0.5 - x[i, 0]), step_y + each(up[i] + 0.5 - y[i, 0])
            u = each((y[i, 2] - y[i, 0]) / twice[i]) * to_x + each(-(x[i, 2] - x[i, 0]) / twice[i]) * to_y
            v = each(-(y[i, 1] - y[i, 0]) / twice[i]) * to_x + each((x[i, 1] - x[i, 0]) / twice[i]) * to_y
            inside = np.nonzero((u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001)
                                & (step_x + left[i][:, None, None] < wide) & (step_y + up[i][:, None, None] < high))
            which, u, v = i[inside[0]], u[inside], v[inside]
            pixel = (inside[1] + up[which]) * wide + inside[2] + left[which]
            tall = between(height, which, u, v)
            seen = np.nonzero(tall <= limits[pixel])[0]
            which, u, v, pixel, tall = (value[seen] for value in (which, u, v, pixel, tall))
            close = between(near, which, u, v)
            seen = there(which, u, v, pixel, tall, close)
            # In steps of a centimetre: of two surfaces in one plane the same one always wins
            steps = np.round(close[seen] - nearest).astype(np.int64)
            np.maximum.at(best, pixel[seen], (steps << 32) | which[seen])
    pixel = np.nonzero(best >= 0)[0]
    which = np.full(high * wide, -1, np.int64)
    which[pixel] = i = best[pixel] & 0xFFFFFFFF
    to_x, to_y = pixel % wide + 0.5 - x[i, 0], pixel // wide + 0.5 - y[i, 0]
    u = ((y[i, 2] - y[i, 0]) * to_x - (x[i, 2] - x[i, 0]) * to_y) / twice[i]
    v = (-(y[i, 1] - y[i, 0]) * to_x + (x[i, 1] - x[i, 0]) * to_y) / twice[i]
    found = Front(which, *(np.zeros(high * wide, "f4") for _ in range(4)))
    found.near[:] = -np.inf
    for values, value in ((found.height, between(height, i, u, v)), (found.near, between(near, i, u, v)),
                          (found.u, u), (found.v, v)):
        values[pixel] = value
    return found


def under_water(colour, deep) -> np.ndarray:
    """The colour of what lies so *deep* under water, in cm."""
    much = np.clip(deep / DEEP, 0, 1)[..., None] * WET
    return colour * (1 - much) + (colour @ LUMA)[..., None] * BLUE * much


class Seen(NamedTuple):
    """What is in front at each pixel: whether anything is, its colour (red,
    green and blue, 0 to 255) without light, the light on it, how solid it is,
    and whether it lies low enough to be the floor."""
    there: np.ndarray
    colour: np.ndarray
    light: np.ndarray
    solid: np.ndarray
    low: np.ndarray


class Worn:
    """Triangles with their textures: *which* of the *materials* each has, its
    *corners*, the *sizes* it has on its textures (sizes_of) and where its
    corners are in the picture, (n, 3, 2) in pixels. *skins* knows the
    materials' looks (skins.Skins)."""

    def __init__(self, materials, which, corners, sizes, drawn, skins):
        self.materials, self.which, self.corners, self.skins = materials, which, corners, skins
        # How many halvings of its texture one pixel of each triangle is
        self.fine = (np.log2(np.maximum(sizes, 1e-12) / np.maximum(size_of(drawn, [0, 1]), 1e-6)[:, None]) / 2).astype("f4")
        laid = np.array([material.laid for material in materials])
        self.over, self.holes = laid[which] == OVER, laid[which] == HOLES

    def spots(self, which, u, v) -> Spots:
        at = between(self.corners[:, :, SKIN.start:], which, u, v)
        place = between(self.corners[:, :, [0, 2]], which, u, v)
        first = SKIN.start
        return Spots(at[:, SKIN.start - first:SKIN.stop - first], at[:, SECOND.start - first:SECOND.stop - first],
                     self.fine[which, 0], self.fine[which, 1], at[:, PAINT.start - first:], place[:, 0], place[:, 1])

    def each(self, which):
        """(material, where in *which*) of each material that is there."""
        numbers = self.which[which]
        for number in np.unique(numbers):
            yield self.materials[number], np.nonzero(numbers == number)[0]

    def alpha(self, which, u, v) -> np.ndarray:
        """How much of what is behind each point hides."""
        found = np.ones(len(which), "f4")
        some = np.nonzero(self.over[which] | self.holes[which])[0]
        for material, here in self.each(which[some]):
            at = some[here]
            found[at] = self.skins.alpha(material, self.spots(which[at], u[at], v[at]))
        return found


class Drawing(Worn):
    """One view of a room, with the looks *skins* knows. *water* is how high
    it stands over the room's own height, None for none."""

    def __init__(self, surfaces: Surfaces, plan: Plan, look: Look, skins, water: float | None = None):
        self.surfaces, self.plan, self.look = surfaces, plan, look
        # How deep the water is over the floor, which is not level
        self.deep = None if water is None else water - blurred(plan.level, 60 / plan.cell)
        self.x, self.y, self.near = look.on_paper(surfaces.corners[:, :, PLACE], plan.shown)
        self.ground = look.ground(plan.shown)
        self.in_sight = plan.between(plan.sight[look.tilted], *self.ground) > 0.5
        super().__init__(surfaces.materials, surfaces.which, surfaces.corners, surfaces.sizes, np.stack([self.x, self.y], 2), skins)

    def shown(self, which, u, v) -> tuple:
        """(colour, light) of points on triangles."""
        colour, light = np.empty((len(which), 3), "f4"), np.empty(len(which), "f4")
        for start in range(0, len(which), AT_ONCE):
            part = slice(start, start + AT_ONCE)
            colour[part], light[part] = self._shown(which[part], u[part], v[part])
        return colour, light

    def _shown(self, which, u, v) -> tuple:
        """*shown* of some of them. A surface seen from behind
        is lit as from the front: the models' walls have one side. The floor is
        lit from above, also where it rises to the viewer so steeply that only
        its lower side would be seen, as the sand in Ra Kotu's corner does."""
        surfaces, look = self.surfaces, self.look
        colour, leaning = np.empty((len(which), 3), "f4"), np.empty((len(which), 2), "f4")
        for material, here in self.each(which):
            colour[here], leaning[here] = self.skins.look(material, self.spots(which[here], u[here], v[here]))
        flat = surfaces.normal[which]
        out = between(surfaces.corners[:, :, OUT], which, u, v)
        long = np.linalg.norm(out, axis=1)[:, None]
        out = np.where(long < 0.3, flat, out / np.maximum(long, 1e-9))
        behind = np.where(surfaces.low[which], flat[:, 1] < 0, flat @ look.eye < 0)
        out = np.where(behind[:, None], -out, out)
        out = (out * np.sqrt(np.clip(1 - (leaning ** 2).sum(1), 0.05, 1))[:, None]
               + surfaces.along[which] * leaning[:, :1] + surfaces.across[which] * leaning[:, 1:])
        out /= np.maximum(np.linalg.norm(out, axis=1), 1e-9)[:, None]
        return colour, 0.30 + 0.70 * np.clip(out @ look.light, 0, 1)

    def scenery(self, most: float, top: float) -> Seen:
        """What is in front of all that lies up to *most* from the floor and
        is no higher than *top*."""
        plan, look, surfaces, (x, z) = self.plan, self.look, self.surfaces, self.ground
        # What is higher stands further off than the ground seen through its pixel
        lean = look.eye[[0, 2]] / look.eye[1]
        flat_x, flat_z = x.ravel(), z.ravel()
        limit = np.where(self.in_sight, look.stub, top).astype("f4")

        def front(some, clear: float, behind=None) -> Front:
            """Of these triangles, where they hide more than *clear* and lie
            before what is *behind*."""
            def there(which, u, v, pixel, height, near) -> np.ndarray:
                here = plan.at(plan.reach, flat_x[pixel] + height * lean[0], flat_z[pixel] + height * lean[1]) < most
                if behind is not None:
                    here &= near > behind[pixel] - 5
                here[here] = self.alpha(some[which[here]], u[here], v[here]) > clear
                return here
            found = in_front(*(v[some].astype("f4") for v in (self.x, self.y, self.near, surfaces.corners[:, :, 1])),
                             limit, there)
            # The last is for the pixels with none, which may be all of them
            return found._replace(which=np.append(some, -1)[found.which])
        near = surfaces.far < most + 200
        found = front(np.nonzero(near & ~self.over)[0], THROUGH)
        there = found.which >= 0
        colour, light = np.zeros((there.size, 3), "f4"), np.zeros(there.size, "f4")
        colour[there], light[there] = self.shown(found.which[there], found.u[there], found.v[there])
        low, height = np.append(surfaces.low, False)[found.which], found.height
        some = np.nonzero(near & self.over)[0]
        if len(some):
            laid = front(some, FAINT, found.near)
            at = np.nonzero(laid.which >= 0)[0]
            share = self.alpha(laid.which[at], laid.u[at], laid.v[at])
            share = np.where(there[at], share, share > SOLID)
            at, share = at[share > 0], share[share > 0]
            theirs, lit = self.shown(laid.which[at], laid.u[at], laid.v[at])
            colour[at] += (theirs - colour[at]) * share[:, None]
            light[at] += (lit - light[at]) * share
            most_of = at[share > MOSTLY]
            low[most_of], height[most_of], there[at] = surfaces.low[laid.which[most_of]], laid.height[most_of], True
        shape = limit.shape
        there, light, low, height = (part.reshape(shape) for part in (there, light, low, height))
        x, z = x + height * lean[0], z + height * lean[1]
        colour = colour.reshape(*shape, 3)
        if self.deep is not None:
            colour = under_water(colour, plan.between(self.deep, x, z, None) - np.where(abs(height) < 10, 0, height))
        far = plan.between(plan.reach, x, z, 2000)
        light = (light * np.clip(1 + np.minimum(height, 0) / -FOOT * 0.75, 0.25, 1)             # darker below
                 * np.where(height > 60, np.clip(1 + (height - 60) / 4000, 1, 1.2), 1)          # lighter above
                 * np.clip(1.25 - far / FAR * 0.55, 0.6, 1))                                    # darker further off
        solid = (there * np.clip((most - far) / 300, 0, 1) * np.clip((height - FOOT) / 600, 0, 1)
                 * np.clip((look.top - height) / look.fades, 0, 1) * plan.edge(x, z) * look.foot)
        return Seen(there, colour, light.astype("f4"), solid.astype("f4"), low)

    def layers(self) -> np.ndarray:
        """Red, green, blue with the light on them, what share is floor, and
        how solid each point is, in the picture's own size."""
        look = self.look
        drawn = self.drawn(look.top)
        drawn += self.drawn(look.top - look.fades) * (1 - drawn[:, :, 4:])
        size = look.wide // FINER, look.high // FINER
        drawn = np.dstack([cv2.resize(part, size, interpolation=cv2.INTER_AREA)
                           for part in (drawn[:, :, :3], drawn[:, :, 3:])])
        drawn[:, :, :4] /= np.maximum(drawn[:, :, 4:], 1e-3)
        return drawn

    def drawn(self, top: float) -> np.ndarray:
        """The five layers of what is no higher than *top*, the first four
        counted as far as the pixel is solid: so two of them can be laid over
        each other, and shrunk without a dark rim along the edges."""
        plan, look = self.plan, self.look
        front = self.scenery(FAR, top)
        colour, light, solid, is_floor = front.colour, front.light, front.solid, front.low
        if look.tilted:
            behind = self.scenery(NEAR, top)
            share = behind.solid * (1 - solid)
            both = solid + share
            whole = np.maximum(both, 1e-3)
            colour = (colour * solid[..., None] + behind.colour * share[..., None]) / whole[..., None]
            light, solid = (light * solid + behind.light * share) / whole, both
        floor = plan.between(plan.soft, *self.ground)
        bare = (plan.between(plan.filled, *self.ground) > 0.5) & ~front.there
        is_floor = is_floor | bare
        # What covers less than a tenth of a square metre of the floor is the
        # floor: a flagstone's rim, a pebble
        cover = ((floor > 0.9) & ~is_floor & front.there).astype("u1")
        _many, label, stats, _middles = cv2.connectedComponentsWithStats(cover)
        tiny = stats[:, 4] < 0.1 * (look.scale * 100) ** 2 * (0.5 if look.tilted else 1)
        tiny[0] = False
        is_floor |= tiny[label]
        towards = sum(way * part for way, part in zip(plan.slope, look.light))
        even = 0.30 + 0.70 * np.clip(plan.between(towards, *self.ground), 0, 1)
        share = np.clip((floor - 0.42) / 0.16, 0, 1) * is_floor
        if bare.any():      # as the floor about it
            known = (front.there & (floor > 0.5)).astype("f4")
            about = blurred(colour * known[..., None], 25) / np.maximum(blurred(known, 25), 1e-4)[..., None]
            colour, light = np.where(bare[..., None], about, colour), np.where(bare, even, light)
        light = light + (even - light) * share * 0.3        # each flagstone a little less than all the rest
        solid = np.where(share > 0.5, plan.edge(*self.ground), solid)
        return np.dstack([colour * (light * solid)[..., None], share * solid, solid]).astype("f4")


def medians(layers) -> tuple:
    """The median brightness of the floor and of all else."""
    bright, floor, solid = layers[:, :, :3] @ LUMA, layers[:, :, 3], layers[:, :, 4]
    both = [bright[(floor > 0.9) & (solid > 0.9)], bright[(floor < 0.1) & (solid > 0.5)]]
    some = [part for part in both if len(part)] or [np.ones(1)]
    return tuple(float(max(np.median(part if len(part) else some[0]), 1)) for part in both)


def coded(layers, tone: tuple = ()) -> np.ndarray:
    """The four parts of the file, one under the other, in blue, green and red
    as OpenCV has them. *tone*: the medians to count brightness from, where
    pictures lie beside each other. The app has the other end of this
    (gui/positions_room.py)."""
    colour, floor, solid = layers[:, :, :3], layers[:, :, 3], layers[:, :, 4]
    size = int(solid.shape[1] * AS_FLOOR) | 1
    piece = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    closed = cv2.morphologyEx((floor > 0.5).astype("u1"), cv2.MORPH_CLOSE, piece)
    # A gap only just larger is left as a round spot of the piece's own size
    _many, label, stats, _middles = cv2.connectedComponentsWithStats(1 - closed, connectivity=4)
    left, top, wide, high, area = stats.T
    inside = (left > 0) & (top > 0) & (left + wide < closed.shape[1]) & (top + high < closed.shape[0])
    spot = inside & (area < SPOT * piece.sum())
    spot[0] = False
    closed[spot[label]] = 1
    floor = np.maximum(floor, blurred(closed.astype("f4"), 3))
    of_floor, of_all_else = tone or medians(layers)
    bright = colour @ LUMA
    # Half the values for what is up to 1.5 times the median
    times = np.sqrt(np.clip(bright / (of_floor ** floor * of_all_else ** (1 - floor)) / MOST, 0, 1))
    hue = np.clip(colour / np.maximum(bright, 1)[..., None] / STRONGEST, 0, 1)
    empty = solid < 1 / 510
    # Where nothing is, what costs least and leaves no rim
    times[empty], hue[empty], floor[empty] = MOST ** -0.5, 1 / STRONGEST, 0
    parts = [np.repeat(times[..., None], 3, 2), hue[:, :, ::-1], *(np.repeat(part[..., None], 3, 2) for part in (floor, solid))]
    return np.clip(np.vstack(parts) * 255 + 0.5, 0, 255).astype("u1")


def floor_seen(floor, places, half: float) -> float:
    """How many of the *places* (x and z from the middle) the picture from
    above shows as *floor*, within a pixel: what covers the floor there is a
    mistake, whatever ground.py says."""
    across, down = (np.clip((places[:, n] + half) / (2 * half) * len(floor), 0, len(floor) - 1).astype(int) for n in (0, 1))
    return float((cv2.dilate(floor, np.ones((3, 3), "u1"))[down, across] > 0.8).mean())


class Picture(NamedTuple):
    """The bytes of the file; [pad, high] as map_rooms has them; the floor in
    it, from 0 to 1; and the medians its brightness could be counted from."""
    data: bytes
    shape: list
    floor: np.ndarray
    tone: tuple


def pictures(dressed, skins, ground, half: float, margin: float = 0, sight: float = IN_SIGHT, tone: tuple = (),
             water: float | None = None) -> dict:
    """{tilted: Picture} of the surfaces *dressed* (client.Dressed), counted
    from the box's middle. They and *ground* reach *margin* further than the
    *half* that is drawn. The floor is kept in *sight* so far from the places.
    *tone*: what coded() has, for the view from above and the tilted one.
    *water*: how high it stands over the room's height."""
    ground = seen_ground(ground, dressed, half + margin, skins, margin > 0)
    plan = Plan(ground, half + margin, half, sight)
    surfaces = Surfaces(dressed, plan)
    made = {}
    for tilted in (False, True):
        look = Look.of(tilted, half)
        layers = Drawing(surfaces, plan, look, skins, water).layers()
        good, data = cv2.imencode(".webp", coded(layers, tone[tilted] if tone else ()), [cv2.IMWRITE_WEBP_QUALITY, QUALITY])
        if not good:
            raise RuntimeError("OpenCV could not write the picture")
        shape = [round(look.pad / look.wide, 5), round(look.high / look.wide, 5)]
        made[tilted] = Picture(data.tobytes(), shape, layers[:, :, 3].copy(), medians(layers))
    return made
