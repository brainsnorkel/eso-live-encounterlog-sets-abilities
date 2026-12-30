"""
A room's floor: where a player can stand, found from where players stood.

The log has no heights, and the game's files do not say what is floor. So the
places of the fights are set on the surfaces near a height given for each room
(rooms.py), and the floor grows from there, cell by cell of 12.5 cm: to every
neighbour with a surface that faces up, at most 55 cm higher or lower, and
with nothing in the way between 60 cm and 1.7 m over it. In nearly every room
96 to 100% of the places lie on the floor that comes out.

Some models are not there for the game. Players run through banners, light and
the wreck of a gate that has long fallen, and the file has nothing that tells
those apart from a wall. The places do: a model that players were *seen
inside* is left out (WALKED_THROUGH). One rule for every room, and no list by
hand. A model that carries the floor itself goes back: when the places in it
are no more on the floor without it, or when more than 50 square metres of
floor go with it (MOST_GROUND). Players walk through a part of one model on
Kazpian's southern island, and the rest of it is 232 square metres of the
island. In the other rooms no model that is left out takes more than 27.

What the game never shows is in the search too: players do stand on unseen
floors. Round Varlariel it is sheets of mist instead, in layers up to 2.3 m over
the ground, and the floor came out on those. There it is looked for only in what
is seen (Room.seen).
"""

from collections import Counter, deque
from typing import NamedTuple

import cv2
import numpy as np

CELL = 12.5                 # cm
STEP = 55                   # up or down to the next cell
BODY = (60, 170)            # over the floor, where nothing may be
LAYER = 5.0                 # heights are kept in steps of this
REACH = 3000                # cm over and under the room's height that are looked at
SEEDS = 150                 # a place is set on a surface this near the room's height

# A model is left out when players were inside it, by at least 25 cm: this
# many places, of this many fights (or of all, where the room has fewer), as
# many for its size as this share of the mean of all ground that was used
WALKED_THROUGH = (20, 3, 0.25)
MOST_GROUND = 50            # square metres of floor that may go with it
KNEE, HEAD = 40, 250        # over the floor: what of a model stands in a player's way


class Ground(NamedTuple):
    floor: np.ndarray       # its height over the room's in each cell, no number where there is none
    near: np.ndarray        # the height of the nearest floor
    across: np.ndarray      # the cells of the places
    down: np.ndarray
    levels: list            # the heights of further floors that were found

    def share(self, which=None) -> float:
        """How many of the places lie on the floor."""
        stands = ~np.isnan(self.floor[self.down, self.across])
        return float((stands if which is None else stands[which]).mean())


def nearest(floor) -> np.ndarray:
    """In each cell the height of the *floor* nearest to it."""
    missing = np.isnan(floor).astype("u1")
    _far, label = cv2.distanceTransformWithLabels(missing, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    of_label = np.zeros(label.max() + 1)
    of_label[label[missing == 0]] = floor[missing == 0]
    return of_label[label].astype("f4")


class Columns:
    """The heights over each cell of the box at which there is a surface."""

    def __init__(self, triangles, half: float):
        self.half, self.count = half, int(2 * half / CELL)
        many = int(2 * REACH / LAYER)
        normal = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        size = np.linalg.norm(normal, axis=1)
        height = triangles[:, :, 1]
        some = (size > 1e-6) & (height.min(1) < REACH) & (height.max(1) > -REACH)
        triangles, up, area = triangles[some], abs(normal[some, 1]) / size[some] > 0.6, size[some] / 2
        # Each triangle as points thrown on it, five a cell
        points = np.clip(area / CELL ** 2 * 5, 3, 4e6).astype(int)
        total, chance, found, start = np.cumsum(points), np.random.default_rng(1), [], 0
        while start < len(triangles):
            end = max(start + 1, int(np.searchsorted(total, (total[start - 1] if start else 0) + 8_000_000)))
            which = np.repeat(np.arange(start, end), points[start:end])
            start = end
            share = chance.random((len(which), 2), "f4")
            over = share.sum(1) > 1
            share[over] = 1 - share[over]
            corner = triangles[which]
            place = (corner[:, 0] + share[:, :1] * (corner[:, 1] - corner[:, 0])
                     + share[:, 1:] * (corner[:, 2] - corner[:, 0]))
            x, z = (np.floor((place[:, n] + half) / CELL).astype(np.int64) for n in (0, 2))
            layer = np.floor((place[:, 1] + REACH) / LAYER).astype(np.int64)
            inside = (x >= 0) & (x < self.count) & (z >= 0) & (z < self.count) & (layer >= 0) & (layer < many)
            found.append(np.unique((((z[inside] * self.count + x[inside]) * many + layer[inside]) << 1) | up[which[inside]]))
        found = np.unique(np.concatenate(found))
        self.cell, self.layer = (found >> 1) // many, (found >> 1) % many
        # As plain lists: the flood asks for them one at a time
        self.start = np.searchsorted(self.cell, np.arange(self.count ** 2 + 1)).tolist()
        self.layers, self.up = self.layer.tolist(), (found & 1).astype(bool).tolist()

    def stand(self, cell: int, near: int, reach: int) -> int:
        """The layer a player stands on in a cell, the nearest to *near* and
        closer than *reach* + 1, -1 for none."""
        layers, up = self.layers, self.up
        here = range(self.start[cell], self.start[cell + 1])
        best, gap = -1, reach + 1
        for n in here:
            if up[n] and abs(layers[n] - near) < gap:
                best, gap = layers[n], abs(layers[n] - near)
        low, high = best + int(BODY[0] / LAYER), best + int(BODY[1] / LAYER)
        if best < 0 or any(low <= layers[n] <= high for n in here):
            return -1
        return best


def find(triangles, across, down, half: float, further: bool = False, heights=()) -> Ground:
    """The floor under the places (cells *across* and *down*) of a box of
    *triangles* counted from its middle. *further*: other levels may be floor
    too, where many places are left off it. *heights*: those of the last
    places, which are given by hand (rooms.py) and not at the box's."""
    columns = Columns(triangles, half)
    count, zero = columns.count, int(REACH / LAYER)
    floor, edge, cells = [-1] * count ** 2, deque(), down * count + across

    def seed(cell: int, near: int, reach: int) -> None:
        layer = columns.stand(cell, near, reach)
        if layer >= 0:
            floor[cell] = layer
            edge.append(cell)

    def flood() -> None:
        step = int(STEP / LAYER)
        while edge:
            cell = edge.popleft()
            y, x = divmod(cell, count)
            for beside, there in ((cell - 1, x > 0), (cell + 1, x < count - 1),
                                  (cell - count, y > 0), (cell + count, y < count - 1)):
                if there and floor[beside] < 0:
                    seed(beside, floor[cell], step)
    # What is given by hand first: under a disc in the air lies another surface
    for cell, height in zip(cells[len(cells) - len(heights):].tolist(), heights):
        seed(cell, zero + int(height / LAYER), int(SEEDS / LAYER))
    flood()
    for cell in np.unique(cells).tolist():
        if floor[cell] < 0:
            seed(cell, zero, int(SEEDS / LAYER))
    flood()
    levels = []
    # Where 3 places in 100 or more are left off the floor, and one height
    # within 15 m has a surface under a third of those, it is floor too
    while further and len(levels) < 4:
        off = Counter(cell for cell in cells.tolist() if floor[cell] < 0)
        if off.total() < 0.03 * len(cells):
            break
        votes = Counter()
        for cell, places in off.items():
            for height in {columns.layers[n] // 10 for n in range(columns.start[cell], columns.start[cell + 1])
                           if columns.up[n] and abs(columns.layers[n] - zero) <= int(1500 / LAYER)}:
                votes[height] += places
        if not votes:
            break
        best = max(sorted(votes), key=lambda height: sum(votes[height + n] for n in (-1, 0, 1)))
        for cell in sorted(off):
            seed(cell, best * 10 + 5, int(75 / LAYER))
        got = sum(places for cell, places in off.items() if floor[cell] >= 0)
        if got < off.total() / 3 and got < 0.03 * len(cells):
            for cell in edge:
                floor[cell] = -1
            break
        levels.append(round((best * 10 + 5) * LAYER - REACH))
        flood()
    floor = np.array(floor).reshape(count, count)
    if (floor < 0).all():
        raise ValueError("no place lies on a surface near the room's height")
    height = np.where(floor >= 0, floor * LAYER - REACH, np.nan)
    return Ground(height.astype("f4"), nearest(height), across, down, levels)


class Entered(NamedTuple):
    """A model that players were seen inside."""
    name: tuple             # client.Placed.name
    places: int
    fights: int
    density: float          # of the places in it, the mean of all ground that was used being 1
    cells: np.ndarray       # that it covers
    own: np.ndarray         # where it has ground of its own at the floor's height

    def left_out(self, fights: int) -> bool:
        places, most, density = WALKED_THROUGH
        return self.places >= places and self.fights >= min(most, max(1, fights)) and self.density >= density


def footprint(triangles, half: float, count: int, hollow: int = 120_000) -> tuple | None:
    """What a model covers, as (the first cell across and down, the cells);
    the inside of a hollow post, up to 12 square metres, with it."""
    flat = (triangles[:, :, [0, 2]] + half) / CELL
    low = np.maximum(np.floor(flat.min((0, 1))).astype(int) - 2, 0)
    high = np.minimum(np.ceil(flat.max((0, 1))).astype(int) + 3, count)
    if (high - low < 3).any():
        return None
    covered = np.zeros((high[1] - low[1], high[0] - low[0]), "u1")
    fine = np.round((flat - low) * 16).astype("i4")
    for corners in fine[abs(fine).max((1, 2)) < 30_000]:
        cv2.fillConvexPoly(covered, corners, 1, cv2.LINE_8, 4)
    many, label, stats, _middles = cv2.connectedComponentsWithStats(1 - covered)
    for n in range(1, many):
        x, y, wide, tall, cells = stats[n]
        if (cells * CELL ** 2 < hollow and x > 0 and y > 0
                and x + wide < covered.shape[1] and y + tall < covered.shape[0]):
            covered[label == n] = 1
    return low, covered


def cells_of(foot: tuple | None, count: int) -> np.ndarray:
    if foot is None:
        return np.zeros(0, int)
    (left, up), covered = foot
    rows, columns = np.nonzero(covered)
    return (rows + up) * count + columns + left


def level_ones(triangles) -> np.ndarray:
    """Which of them one could stand on."""
    normal = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    return abs(normal[:, 1]) > 0.6 * np.maximum(np.linalg.norm(normal, axis=1), 1e-9)


def entered(models, ground: Ground, fights, half: float) -> list:
    """The models players were seen inside. *models*: (name, triangles counted
    from the box's middle); *fights*: the number of each place's fight."""
    count = len(ground.near)
    stood = np.zeros((count, count))
    np.add.at(stood, (ground.down, ground.across), 1)
    used = cv2.dilate((stood > 0).astype("u1"), np.ones((9, 9), "u1")).sum()
    mean, base = len(ground.down) / used, float(np.median(ground.near[ground.down, ground.across]))
    round_five = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    found = []
    for name, triangles in models:
        low, high = triangles.min((0, 1)), triangles.max((0, 1))
        if low[1] > base + 400 or high[1] < base - 400 or (high[[0, 2]] < -half).any() or (low[[0, 2]] > half).any():
            continue
        middle = np.clip(((triangles.mean(1)[:, [0, 2]] + half) / CELL).astype(int), 0, count - 1)
        level = ground.near[middle[:, 1], middle[:, 0]]
        in_the_way = (triangles[:, :, 1].max(1) > level + KNEE) & (triangles[:, :, 1].min(1) < level + HEAD)
        foot = footprint(triangles[in_the_way], half, count) if in_the_way.sum() >= 2 else None
        if foot is None:
            continue
        (left, up), covered = foot
        deep = cv2.erode(covered, round_five, borderValue=0)        # 25 cm inside
        size = int(deep.sum())
        places = int(stood[up:up + deep.shape[0], left:left + deep.shape[1]][deep > 0].sum())
        if size < 4 or places < WALKED_THROUGH[0]:
            continue
        x, y = ground.across - left, ground.down - up
        inside = (x >= 0) & (x < deep.shape[1]) & (y >= 0) & (y < deep.shape[0])
        inside[inside] = deep[y[inside], x[inside]] > 0
        at_floor = level_ones(triangles) & (abs(triangles[:, :, 1].mean(1) - level) < 60)
        own = footprint(triangles[at_floor], half, count, 0) if at_floor.any() else None
        found.append(Entered(name, places, len(np.unique(fights[inside])), places / size / mean,
                             cells_of(foot, count), cells_of(own, count)))
    return found


def settle(client, room, places) -> tuple[Ground, set]:
    """(the room's floor, the names of the models left out), from its *places*
    as rows of (x, z, the fight's number) and those the room has by hand, which
    come after them, of the fight -1."""
    middle = np.array(room.middle, "f8")
    also = [spot for spot in room.also if (abs(np.array(spot) - middle)[[0, 2]] < room.half).all()]
    places = np.vstack([places, *([x, z, -1.0] for x, _y, z in also)])
    heights = [y - middle[1] for _x, y, _z in also]
    across, down = (((places[:, n] - middle[axis] + room.half) / CELL).astype(int) for n, axis in ((0, 0), (1, 2)))
    fights = places[:, 2]

    near = [model for model in client.placed(room.world)
            if (abs(np.array(model.at) - middle)[[0, 2]] < room.half * 1.8).all()]
    unseen = {model.name() for model in near if not client.look(model.model)} if room.seen else set()

    def floor(out, further=False) -> Ground:
        without = unseen | {e.name for e in out}
        triangles, _is_ground = client.surfaces(room.world, middle, room.half, REACH, REACH, without)
        return find(triangles - middle, across, down, room.half, further, heights)
    first = ground = floor(())
    near = [model for model in near if model.name() not in unseen
            and (abs(np.array(model.at) - middle)[[0, 2]] < room.half * 1.4).all()]
    models = ((model.name(), standing - middle) for model in near
              if (standing := client.standing(model)) is not None)
    out = [model for model in entered(models, first, fights, room.half) if model.left_out(len(np.unique(fights)))]
    if out:
        ground = floor(out)
    cells = down * len(ground.floor) + across
    while out:
        # One that carries the floor: its own places are no more on the floor
        # without it, or too much of the floor is gone where it had ground
        gone = (np.isnan(ground.floor) & ~np.isnan(first.floor)).ravel()

        def carries(model: Entered, ground=ground, gone=gone) -> bool:
            its = np.isin(cells, model.cells)
            return (ground.share(its) <= first.share(its)
                    or gone[model.own].sum() * CELL ** 2 > MOST_GROUND * 10_000)
        left = [model for model in out if not carries(model)]
        if len(left) == len(out):
            if ground.share() >= first.share():
                break
            left = []
        out = left
        ground = floor(out)
    if ground.share() < 0.97:
        more = floor(out, True)
        if more.levels:
            ground = more
    return ground, {model.name for model in out}
