"""
A room's two pictures from its triangles: from above, and in the tilt of the
app's isometric view.

Heights. The marks of a replay lie in one plane, because the log gives no
height, and the floor of a room does not: it has steps, and dips by a metre or
two. So every surface is lowered by the height the floor has below it. The
floor becomes flat, and what a player stands on is where the player's mark is.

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

A picture is three greys, one under the other (gui/positions_room.py colours
them): how lit, what it is (0 stone, half ground, full floor) and how solid.
"""

from typing import NamedTuple

import cv2
import numpy as np

PIXELS = 0.16           # a centimetre of the ground, in the width of the tilted picture
WIDEST, LEAST = 2600, 1200
FINER = 2               # drawn this much larger, then shrunk: smooth edges
TOP, FOOT = 1500, -1500     # cm from the floor
FAR, NEAR = 1100, 550       # reach of the scenery from the floor
BRIGHTEST = 1.2             # the light that is white
Q = 2 ** -0.5
TALL = 0.866                # what a height keeps of its length in the tilted view
QUALITY = 60                # of the WebP
IN_SIGHT = 900              # cm about a player's place where nothing hides the floor
PASSED = 2500               # the same on a path and in an open room
MARGIN = 2600               # of a path's squares: cm of floor known about each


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


def cut_up(triangles, is_ground, most: float) -> tuple:
    """The same surfaces with no side longer than *most*: a wall in one piece
    has one height over the floor, which is wrong along a ramp."""
    done, theirs = [], []
    while len(triangles):
        sides = np.linalg.norm(triangles - np.roll(triangles, -1, 1), axis=2)
        long = sides.max(1) > most
        done.append(triangles[~long])
        theirs.append(is_ground[~long])
        triangles, is_ground, sides = triangles[long], is_ground[long], sides[long]
        row, first = np.arange(len(triangles)), sides.argmax(1) if len(sides) else np.zeros(0, int)
        a, b, c = (triangles[row, (first + n) % 3] for n in range(3))
        middle = (a + b) / 2
        triangles = np.concatenate([np.stack([a, middle, c], 1), np.stack([middle, b, c], 1)])
        is_ground = np.concatenate([is_ground, is_ground])
    return np.concatenate(done), np.concatenate(theirs)


class Surfaces:
    """The triangles near the floor, their heights counted from it."""

    def __init__(self, triangles, is_ground, plan: Plan):
        triangles, is_ground = cut_up(triangles.astype("f4"), is_ground, 200)
        middle = triangles.mean(1)
        self._take(triangles, is_ground, middle, None, None,
                   (abs(middle[:, [0, 2]]) < plan.shown + 150).all(1))
        normal = np.cross(self.corners[:, 1] - self.corners[:, 0], self.corners[:, 2] - self.corners[:, 0])
        size = np.linalg.norm(normal, axis=1)
        self._take(self.corners, self.is_ground, self.middle, normal / np.maximum(size, 1e-9)[:, None], None, size > 1e-3)
        flat = self.corners.reshape(-1, 3)
        # OpenCV takes no picture longer than 32,767 a side
        under = np.concatenate([plan.between(plan.level, part[:, :1], part[:, 2:], None).ravel()
                                for part in np.array_split(flat, len(flat) // 30_000 + 1)])
        self.corners = self.corners.copy()
        self.corners[:, :, 1] -= under.reshape(-1, 3)
        height = self.corners[:, :, 1]
        far = plan.at(plan.reach, self.middle[:, 0], self.middle[:, 2])
        self._take(self.corners, self.is_ground, self.middle, self.normal, far,
                   (far < FAR + 200) & (height.max(1) > FOOT - 100) & (height.min(1) < TOP + 50))
        # What may be the floor itself; the pixel decides
        self.low = ((abs(self.corners[:, :, 1]).max(1) < 60)
                    & ((abs(self.normal[:, 1]) > 0.55) | plan.at(plan.floor, self.middle[:, 0], self.middle[:, 2])))

    def _take(self, corners, is_ground, middle, normal, far, which) -> None:
        self.corners, self.is_ground, self.middle, self.normal, self.far = (
            None if part is None else part[which] for part in (corners, is_ground, middle, normal, far))


def in_front(x, y, near, height, limit, there, batch: int = 6_000_000) -> tuple:
    """(the triangle in front at each pixel's middle, -1 for none; its height
    there). The corners' *x* and *y* in pixels, their *near*ness and *height*.
    A point higher than *limit* at its pixel is not there, nor is one that
    there(pixels, heights) says is not."""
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
    nearest = near.min()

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

            def value(of, which, u, v):
                return of[which, 0] + u * (of[which, 1] - of[which, 0]) + v * (of[which, 2] - of[which, 0])
            tall = value(height, which, u, v)
            seen = tall <= limits[pixel]
            seen[seen] = there(pixel[seen], tall[seen])
            which, u, v, pixel = which[seen], u[seen], v[seen], pixel[seen]
            # In steps of a centimetre: of two surfaces in one plane the same one always wins
            steps = np.round(value(near, which, u, v) - nearest).astype(np.int64)
            np.maximum.at(best, pixel, (steps << 32) | which)
    pixel = np.nonzero(best >= 0)[0]
    which = np.full(high * wide, -1, np.int64)
    which[pixel] = i = best[pixel] & 0xFFFFFFFF
    to_x, to_y = pixel % wide + 0.5 - x[i, 0], pixel // wide + 0.5 - y[i, 0]
    u = ((y[i, 2] - y[i, 0]) * to_x - (x[i, 2] - x[i, 0]) * to_y) / twice[i]
    v = (-(y[i, 1] - y[i, 0]) * to_x + (x[i, 1] - x[i, 0]) * to_y) / twice[i]
    tall = np.zeros(high * wide, "f4")
    tall[pixel] = height[i, 0] + u * (height[i, 1] - height[i, 0]) + v * (height[i, 2] - height[i, 0])
    return which.reshape(high, wide), tall.reshape(high, wide)


class Seen(NamedTuple):
    """What is in front at each pixel: its triangle, whether there is one, its
    light (0 to 255) and how solid it is."""
    which: np.ndarray
    there: np.ndarray
    light: np.ndarray
    solid: np.ndarray


class Drawing:
    """One view of a room."""

    def __init__(self, surfaces: Surfaces, plan: Plan, look: Look):
        self.surfaces, self.plan, self.look = surfaces, plan, look
        self.x, self.y, self.near = look.on_paper(surfaces.corners, plan.shown)
        self.ground = look.ground(plan.shown)
        self.in_sight = plan.between(plan.sight[look.tilted], *self.ground) > 0.5
        # A surface seen from behind is lit as from the front: the models' walls have one side
        side = np.sign(surfaces.normal @ look.eye)
        side[side == 0] = 1
        self.lit = 0.30 + 0.70 * np.clip((surfaces.normal * side[:, None]) @ look.light, 0, 1)

    def scenery(self, most: float, top: float) -> Seen:
        """What is in front of all that lies up to *most* from the floor and
        is no higher than *top*."""
        plan, look, (x, z) = self.plan, self.look, self.ground
        some = np.nonzero(self.surfaces.far < most + 200)[0]
        # What is higher stands further off than the ground seen through its pixel
        lean = look.eye[[0, 2]] / look.eye[1]
        flat_x, flat_z = x.ravel(), z.ravel()

        def within(pixel, height):
            return plan.at(plan.reach, flat_x[pixel] + height * lean[0], flat_z[pixel] + height * lean[1]) < most
        heights = self.surfaces.corners[some][:, :, 1]
        limit = np.where(self.in_sight, look.stub, top).astype("f4")
        which, height = in_front(*(v.astype("f4") for v in (self.x[some], self.y[some], self.near[some], heights)),
                                 limit, within)
        there = which >= 0
        which = np.where(there, some[np.where(there, which, 0)], 0)
        x, z = x + height * lean[0], z + height * lean[1]
        far = plan.between(plan.reach, x, z, 2000)
        light = (self.lit[which] * np.clip(1 + np.minimum(height, 0) / -FOOT * 0.75, 0.25, 1)     # darker below
                 * np.where(height > 60, np.clip(1 + (height - 60) / 4000, 1, 1.2), 1)            # lighter above
                 * np.clip(1.25 - far / FAR * 0.55, 0.6, 1))                                      # darker further off
        solid = (there * np.clip((most - far) / 300, 0, 1) * np.clip((height - FOOT) / 600, 0, 1)
                 * np.clip((look.top - height) / look.fades, 0, 1) * plan.edge(x, z) * look.foot)
        return Seen(which, there, np.clip(light * 255 / BRIGHTEST, 0, 255), solid)

    def layers(self) -> np.ndarray:
        """The three greys under each other."""
        look = self.look
        drawn = self.drawn(look.top)
        drawn = drawn + self.drawn(look.top - look.fades) * (1 - drawn[:, :, 2:])
        drawn = cv2.resize(drawn, (look.wide // FINER, look.high // FINER), interpolation=cv2.INTER_AREA)
        solid = drawn[:, :, 2]
        greys = [drawn[:, :, n] / np.maximum(solid, 1e-3) for n in (0, 1)] + [solid * 255]
        greys = [np.clip(grey, 0, 255).astype("u1") for grey in greys]
        empty = greys[2] == 0
        return np.vstack([np.where(empty, 0, greys[0]), np.where(empty, 0, greys[1]), greys[2]])

    def drawn(self, top: float) -> np.ndarray:
        """Light, kind and solidity of what is no higher than *top*, the first
        two counted as far as the pixel is solid: so two of them can be laid
        over each other, and shrunk without a dark rim along the edges."""
        plan, look, surfaces = self.plan, self.look, self.surfaces
        front = self.scenery(FAR, top)
        light, solid = front.light, front.solid
        kind = np.where(front.there & surfaces.is_ground[front.which], 128, 0).astype("f4")
        is_floor = front.there & surfaces.low[front.which]
        if look.tilted:
            behind = self.scenery(NEAR, top)
            share = behind.solid * (1 - solid)
            both = solid + share
            whole = np.maximum(both, 1e-3)
            light = (light * solid + behind.light * share) / whole
            theirs = np.where(behind.there & surfaces.is_ground[behind.which], 128, 0)
            kind, solid = (kind * solid + theirs * share) / whole, both
        floor = plan.between(plan.soft, *self.ground)
        is_floor |= (plan.between(plan.filled, *self.ground) > 0.5) & ~front.there
        # What covers less than a tenth of a square metre of the floor is the
        # floor: a flagstone's rim, a pebble
        cover = ((floor > 0.9) & ~is_floor & front.there).astype("u1")
        _many, label, stats, _middles = cv2.connectedComponentsWithStats(cover)
        tiny = stats[:, 4] < 0.1 * (look.scale * 100) ** 2 * (0.5 if look.tilted else 1)
        tiny[0] = False
        is_floor |= tiny[label]
        towards = sum(way * part for way, part in zip(plan.slope, look.light))
        even = (0.30 + 0.70 * np.clip(plan.between(towards, *self.ground), 0, 1)) * 255 / BRIGHTEST
        even = even + np.clip(light - even, -30, 30) * 0.25 * front.there      # a hint of the flagstones
        share = np.clip((floor - 0.42) / 0.16, 0, 1) * is_floor
        solid = np.where(share > 0.5, plan.edge(*self.ground), solid)
        return np.dstack([(light * (1 - share) + even * share) * solid,
                          (kind * (1 - share) + 255 * share) * solid, solid]).astype("f4")


def floor_seen(data: bytes, places, half: float) -> float:
    """How many of the *places* (x and z from the middle) the finished picture
    from above shows as floor, within a pixel: what covers the floor there is
    a mistake, whatever ground.py says."""
    _light, kind, _solid = np.split(cv2.imdecode(np.frombuffer(data, "u1"), cv2.IMREAD_GRAYSCALE), 3)
    across, down = (np.clip((places[:, n] + half) / (2 * half) * len(kind), 0, len(kind) - 1).astype(int) for n in (0, 1))
    return float((cv2.dilate(kind, np.ones((3, 3), "u1"))[down, across] > 200).mean())


def pictures(triangles, is_ground, ground, half: float, margin: float = 0, sight: float = IN_SIGHT) -> dict:
    """{tilted: (the picture's bytes, [pad, high] as map_rooms has them)} of
    *triangles* counted from the box's middle. *ground* reaches *margin*
    further than the *half* that is drawn, and is kept in *sight* so far from
    the places."""
    plan = Plan(ground, half + margin, half, sight)
    surfaces = Surfaces(triangles, is_ground, plan)
    made = {}
    for tilted in (False, True):
        look = Look.of(tilted, half)
        good, data = cv2.imencode(".webp", Drawing(surfaces, plan, look).layers(), [cv2.IMWRITE_WEBP_QUALITY, QUALITY])
        if not good:
            raise RuntimeError("OpenCV could not write the picture")
        made[tilted] = data.tobytes(), [round(look.pad / look.wide, 5), round(look.high / look.wide, 5)]
    return made
