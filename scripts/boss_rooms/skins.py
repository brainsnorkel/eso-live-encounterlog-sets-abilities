"""
What the surfaces of a room look like: the textures of its models, and the
ground of its cells (#562).

A texture is read at the size it is drawn at, from a copy halved as often as a
pixel of the picture covers more than one of its own. Without that a wall of
bricks 60 m off is noise.

Many rocks have a second texture (granny.py), a finer grain over the first,
which the first is multiplied by. Its brightness is not known to be a share of
anything: some are light brown all over, and with 255 as "no change" the rocks
of Sunspire came out bright orange. So it is divided by its own mean colour
and gives its grain only. One that is black all over keeps something else in
its alpha and is left out: multiplied by it, the ice in Yaseyla's room was
black.

The ground of a cell has up to sixteen textures, laid over each other. The
cell's file lists what each one's number is, and four grids of 128 by 128
points say how much of each there is; a fifth tints the whole. As far as those
are textures the client's table does not have, and where there is none at all,
the ground is grey and not black: neither is in any of the 72 rooms' pictures.
The numbers are those of the client's 41st table of definitions: byte 25 has
how many metres the texture spans, bytes 33 and 37 the files of its colours
and its bumps.

What is missing: the client has a surface for water and lava somewhere, and it
was not found. Round Yolnahkriin's terrace the ground under the lava is drawn,
grey rock. Taleria's room is given its water by hand (rooms.py).
"""

import io
import struct
import zlib
from typing import NamedTuple

import cv2
import numpy as np
from PIL import Image

from boss_rooms.client import CELL, CONTENTS, GROUND, TABLES
from boss_rooms.granny import GROUND as THE_GROUND

LANDS = 41                  # the table of the ground's textures
POINTS = 128                # of a cell's grids of weights, along a side
TINT, WEIGHTS = 1, (2, 3, 4, 5)     # those grids among the parts of a cell's file
NOTHING = 90.0              # the grey of ground without a texture
SIDE = 4096                 # OpenCV takes no picture longer than 32,767 a side
DARKEST = 20.0              # what a second texture's mean is at least
NO_COLOUR = 1.0             # one with a mean under this has no grain
AS_BYTES = 512              # wider textures are kept as bytes: as numbers a room's came to 3 GB


class Spots(NamedTuple):
    """Places on surfaces of one material: on its two textures, how many
    halvings of a texture one pixel is there (of a texture one point wide), the
    corners' own colour, and where it is in the world, in cm."""
    skin: np.ndarray
    second: np.ndarray
    fine: np.ndarray
    finer: np.ndarray
    paint: np.ndarray
    x: np.ndarray
    z: np.ndarray


def _picked(grid, across, down, border) -> np.ndarray:
    """The values of a grid at places on it, between its points."""
    many = len(across)
    rows = -(-many // SIDE)
    x, y = (np.zeros(rows * SIDE, "f4") for _ in range(2))
    x[:many], y[:many] = across, down
    found = cv2.remap(grid, x.reshape(rows, SIDE), y.reshape(rows, SIDE), cv2.INTER_LINEAR, borderMode=border)
    return found.reshape(rows * SIDE, -1)[:many]


class Skins:
    """The looks of one world's surfaces, as the client has them."""

    def __init__(self, client, world: int, middle):
        self.client, self.middle = client, middle
        self.cells = {(x, y): entry for x, y, entry in client.cells.get((world, GROUND), ())}
        self._textures: dict = {}
        self._grounds: dict = {}
        self._lands: dict = {}
        self._table, self._where = self._definitions()

    # The textures

    def texture(self, file: int) -> list | None:
        """A texture in red, green, blue and alpha, whole and then halved
        until one point is left. None when it is not there."""
        if file not in self._textures:
            entry = self.client.models.get(file)
            data = self.client.read(entry) if entry else b""
            sizes = None
            if data[:4] == b"DDS ":
                whole = np.asarray(Image.open(io.BytesIO(data)).convert("RGBA")).astype("f4")
                sizes = [whole]
                while min(whole.shape[:2]) > 1:
                    whole = cv2.resize(whole, (whole.shape[1] // 2, whole.shape[0] // 2), interpolation=cv2.INTER_AREA)
                    sizes.append(whole)
                sizes = [np.round(each).astype("u1") if max(each.shape[:2]) > AS_BYTES else each for each in sizes]
            self._textures[file] = sizes
        return self._textures[file]

    def sample(self, file: int, skin, fine) -> np.ndarray:
        """The texture's colour and alpha at places on it, 0 to 255."""
        sizes = self.texture(file)
        found = np.full((len(skin), 4), 128, "f4")
        if sizes is None:
            return found
        high, wide = sizes[0].shape[:2]
        size = np.clip(np.round(fine + np.log2(wide * high) / 2), 0, len(sizes) - 1).astype(int)
        for number in np.unique(size):
            here = np.nonzero(size == number)[0]
            grid = sizes[number]
            within = skin[here] - np.floor(skin[here])
            found[here] = _picked(grid, within[:, 0] * grid.shape[1] - 0.5, within[:, 1] * grid.shape[0] - 0.5,
                                  cv2.BORDER_WRAP)
        return found

    def _grain(self, file: int, skin, fine) -> np.ndarray:
        sizes = self.texture(file)
        mean = sizes[-1].reshape(-1, 4).mean(0)[:3] if sizes else np.zeros(3)
        if mean.max() < NO_COLOUR:
            return np.ones((len(skin), 3), "f4")
        return self.sample(file, skin, fine)[:, :3] / np.maximum(mean, DARKEST)

    def alpha(self, material, spots: Spots) -> np.ndarray:
        """How much of what is behind each place it hides, from 0 to 1."""
        return self.sample(material.colour, spots.skin, spots.fine)[:, 3] / 255 * spots.paint[:, 3]

    def look(self, material, spots: Spots) -> tuple:
        """(red, green and blue from 0 to 255; how far the surface leans along
        its texture's two ways) at each place."""
        if material.laid == THE_GROUND:
            return self._ground(spots)
        colour = self.sample(material.colour, spots.skin, spots.fine)[:, :3] * spots.paint[:, :3]
        if material.detail:
            colour *= self._grain(material.detail, spots.second, spots.finer)
        if not material.bumps:
            return colour, np.zeros((len(colour), 2), "f4")
        return colour, self._leaning(material.bumps, spots.skin, spots.fine)

    def _leaning(self, file: int, skin, fine) -> np.ndarray:
        """A texture of bumps keeps one way in its alpha and one in its green."""
        return self.sample(file, skin, fine)[:, [3, 1]] / 127.5 - 1 if self.texture(file) else np.zeros((len(skin), 2), "f4")

    # The ground

    def _definitions(self) -> tuple:
        """(the table of the ground's textures, {number: where it begins})."""
        entries = [self.client.tables.get((kind, LANDS)) for kind in (TABLES, CONTENTS)]
        if None in entries:
            return b"", {}
        table, contents = (self.client.read(entry) for entry in entries)
        many = struct.unpack_from(">I", contents, 26)[0]
        return table, dict(np.frombuffer(contents, ">u4", 2 * min(many, (len(contents) - 30) // 8), 30).reshape(-1, 2).tolist())

    def _land(self, number: int) -> tuple:
        """(cm it spans, the file of its colours, that of its bumps)."""
        if number not in self._lands:
            at = self._where[number]
            packed = struct.unpack_from(">3I", self._table, at)[2]
            record = zlib.decompress(self._table[at + 12:at + 12 + packed])
            self._lands[number] = struct.unpack_from("<f", record, 25)[0] * 100, *struct.unpack_from(">II", record, 33)
        return self._lands[number]

    def _cell(self, x: int, y: int) -> tuple | None:
        """(its sixteen textures' numbers, their weights, its tint)."""
        if (x, y) not in self._grounds:
            entry = self.cells.get((x, y))
            data = self.client.read(entry) if entry else b""
            found = None
            if len(data) >= 200:
                parts = {kind: start for kind, start, _size in
                         (struct.unpack_from("<BII", data, 10 + 9 * n) for n in range(data[9]))}

                def grid(part: int) -> np.ndarray:
                    row = 2 + 4 * POINTS
                    rows = np.frombuffer(data, "u1", POINTS * row, parts[part] + 16).reshape(POINTS, row)
                    return rows[:, 2:].reshape(POINTS, POINTS, 4).astype("f4")
                if all(part in parts for part in (TINT, *WEIGHTS)):
                    numbers = struct.unpack_from("<16I", data, 10 + 9 * data[9] + 2)
                    found = numbers, [grid(part) for part in WEIGHTS], grid(TINT)
            self._grounds[x, y] = found
        return self._grounds[x, y]

    def _ground(self, spots: Spots) -> tuple:
        x, z = spots.x + self.middle[0], spots.z + self.middle[2]
        colour, leaning = np.full((len(x), 3), NOTHING, "f4"), np.zeros((len(x), 2), "f4")
        cells = (x // CELL).astype(int) * 65536 + (z // CELL).astype(int)
        for number in np.unique(cells):
            cell = self._cell(number // 65536, number % 65536)
            if cell is None:
                continue
            here = np.nonzero(cells == number)[0]
            lands, weights, tint = cell
            across, down = (value[here] % CELL / CELL * (POINTS - 1) for value in (x, z))
            much = np.concatenate([_picked(grid, across, down, cv2.BORDER_REPLICATE) for grid in weights], 1)
            whole = np.maximum(much.sum(1), 1)
            mixed, bumps = np.zeros((len(here), 3), "f4"), np.zeros((len(here), 2), "f4")
            unknown = [n for n, land in enumerate(lands) if land not in self._where]
            grey = np.where(much.sum(1) < 1, 1, much[:, unknown].sum(1) / whole)[:, None]
            for which, land in enumerate(lands):
                some = np.nonzero(much[:, which] > 1)[0] if land in self._where else ()
                if not len(some):
                    continue
                spans, colours, normals = self._land(land)
                at = here[some]
                skin, fine = np.stack([x[at], z[at]], 1) / spans, spots.fine[at] - np.log2(spans)
                share = (much[some, which] / whole[some])[:, None]
                mixed[some] += self.sample(colours, skin, fine)[:, :3] * share
                bumps[some] += self._leaning(normals, skin, fine) * share
            colour[here] = mixed * _picked(tint, across, down, cv2.BORDER_REPLICATE)[:, :3] / 255 + NOTHING * grey
            leaning[here] = bumps
        return colour, leaning
