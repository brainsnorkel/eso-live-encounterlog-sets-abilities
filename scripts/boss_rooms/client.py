"""
The surfaces of a trial's rooms as triangles, read from the installed game.

What the client's files hold, found by reading them (#562). eso.mnf lists every
file with two numbers. Of a world's files the first is 0x40000000 with the
world's number and a layer in its low 28 bits, and the second the cell, x in
the high half: a world is cut into cells of 100 m. Layer 21 is a cell's list
of the models that stand in it, 96 bytes each, and layer 1 its ground, a grid
of 65 by 65 heights. A model's file has 0 for the first number and the model's
own for the second.

A model is a Granny file, and nearly every file is packed with Oodle. Both are
read by the libraries that come with EsoExtractData, from its folder. They are
not ours to pass on, so nothing of them is in this repository.

Everything here is in the game's own centimetres, x east, y up, z south.
"""

import ctypes
import struct
from pathlib import Path
from typing import NamedTuple

import numpy as np

GROUND, MODELS = 1, 21      # the layers of a cell
CELL = 10_000               # its side
GRID = 65                   # heights along it
RECORD = 96                 # bytes for a model that stands in a cell
HEIGHTS_AT = 2              # where a row's heights begin among its 262 bytes


class Entry(NamedTuple):
    """Where a file lies: in depot/eso<archive>.dat."""
    archive: int
    offset: int
    packed: int
    size: int


class Placed(NamedTuple):
    """A model where it stands."""
    model: int
    turned: tuple       # radians round x, y and z
    at: tuple

    def name(self) -> tuple:
        """What tells it from the others of its model, as the notes keep it."""
        return self.model, round(self.at[0]), round(self.at[2])


def turning(x: float, y: float, z: float) -> np.ndarray:
    """The matrix of a model's three angles: z first, then x, then y."""
    (cx, cy, cz), (sx, sy, sz) = np.cos((x, y, z)), np.sin((x, y, z))
    return (np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
            @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]))


class Granny:
    """The few calls of granny2_x64.dll that give a model's triangles."""

    def __init__(self, path: Path):
        self.dll = dll = ctypes.WinDLL(str(path))
        pointer, number = ctypes.c_void_p, ctypes.c_int
        for name, takes, gives in (("ReadEntireFileFromMemory", [number, ctypes.c_char_p], pointer),
                                   ("GetFileInfo", [pointer], pointer),
                                   ("GetMeshVertexCount", [pointer], number),
                                   ("GetMeshIndexCount", [pointer], number),
                                   ("CopyMeshVertices", [pointer] * 3, number),
                                   ("CopyMeshIndices", [pointer, number, pointer], number),
                                   ("FreeFile", [pointer], number)):
            call = getattr(dll, "Granny" + name)
            call.argtypes, call.restype = takes, gives
        self.places_only = pointer.in_dll(dll, "GrannyP3VertexType")

    def triangles(self, data: bytes) -> np.ndarray | None:
        """(n, 3 corners, x y z) in the model's own metres, None without any."""
        file = self.dll.GrannyReadEntireFileFromMemory(len(data), data)
        info = self.dll.GrannyGetFileInfo(file) if file else None
        if not info:
            return None
        # In granny_file_info the meshes are a count at byte 84 and the list's address at 88
        many = ctypes.c_int.from_address(info + 84).value
        listed = ctypes.c_void_p.from_address(info + 88).value
        found = []
        for number in range(many):
            mesh = ctypes.c_void_p.from_address(listed + 8 * number).value
            corners, indices = self.dll.GrannyGetMeshVertexCount(mesh), self.dll.GrannyGetMeshIndexCount(mesh)
            if corners <= 0 or indices <= 0:
                continue
            places, order = np.empty((corners, 3), "f4"), np.empty(indices, "i4")
            self.dll.GrannyCopyMeshVertices(mesh, self.places_only, places.ctypes.data)
            self.dll.GrannyCopyMeshIndices(mesh, 4, order.ctypes.data)
            found.append(places[order[:indices // 3 * 3].reshape(-1, 3)])
        self.dll.GrannyFreeFile(file)
        return np.concatenate(found) if found else None


class Client:
    """The installed game's worlds. *table* is eso.mnf's file table as
    EsoExtractData writes it (extract_ability_icons.dump_file_table), *tools*
    the folder that program is in."""

    def __init__(self, depot: Path, tools: Path, table: Path, worlds: set):
        self.depot = depot
        self.models, self.cells = self.listed(table, worlds)
        self.granny = Granny(tools / "granny2_x64.dll")
        self.unpack = ctypes.WinDLL(str(tools / "oo2core_8_win64.dll")).OodleLZ_Decompress
        pointer, number, long = ctypes.c_void_p, ctypes.c_int, ctypes.c_longlong
        self.unpack.restype = long
        self.unpack.argtypes = [ctypes.c_char_p, long, pointer, long, number, number, number,
                                pointer, long, pointer, pointer, pointer, long, number]
        self._shapes: dict = {}

    @staticmethod
    def listed(table: Path, worlds: set) -> tuple[dict, dict]:
        """({model: Entry}, {(world, layer): [(x, y, Entry)]})."""
        models, cells = {}, {}
        wanted = {0x40000000 | world << 5 | layer: (world, layer) for world in worlds for layer in (GROUND, MODELS)}
        wanted.update({kind | 0x01000000: place for kind, place in list(wanted.items())})
        with open(table, encoding="utf-8", errors="replace") as handle:
            next(handle)
            for line in handle:
                row = line.split(",", 10)
                if len(row) < 11:
                    continue
                kind = int(row[3], 16)
                if kind and kind not in wanted:
                    continue
                number = int(row[2], 16)
                entry = Entry(int(row[9], 16), int(row[7], 16), int(row[5], 16), int(row[4], 16))
                if kind:
                    cells.setdefault(wanted[kind], []).append((number >> 16, number & 0xFFFF, entry))
                else:
                    models.setdefault(number, entry)
        return models, cells

    def read(self, entry: Entry) -> bytes:
        with open(self.depot / f"eso{entry.archive:04d}.dat", "rb") as handle:
            handle.seek(entry.offset)
            data = handle.read(entry.packed)
        out = ctypes.create_string_buffer(entry.size + 64)
        got = self.unpack(data, len(data), out, entry.size, 1, 0, 0, None, 0, None, None, None, 0, 3)
        return out.raw[:entry.size] if got == entry.size else data      # a few files are not packed

    def placed(self, world: int) -> list:
        """Every model of a world where it stands."""
        found = []
        for _x, _y, entry in self.cells.get((world, MODELS), ()):
            data = self.read(entry)
            many = struct.unpack_from("<I", data, 4)[0] if len(data) >= 8 else 0
            if not many or 8 + RECORD * many > len(data):
                continue
            real = np.frombuffer(data, "<f4", many * RECORD // 4, 8).reshape(many, -1).astype("f8")
            whole = np.frombuffer(data, "<i4", many * RECORD // 4, 8).reshape(many, -1)
            at = real[:, 7:10] * 100 + whole[:, 10:13]      # metres within a cell, and the cell's corner
            found.extend(Placed(int(row[17]), tuple(turned), tuple(place))
                         for row, turned, place in zip(whole, real[:, 4:7].tolist(), at.tolist()))
        return found

    def shape(self, model: int) -> np.ndarray | None:
        """A model's triangles in its own centimetres, None for one without."""
        if model not in self._shapes:
            entry = self.models.get(model)
            triangles = self.granny.triangles(self.read(entry)) if entry else None
            self._shapes[model] = None if triangles is None else triangles.astype("f8") * 100
        return self._shapes[model]

    def standing(self, model: Placed) -> np.ndarray | None:
        """A model's triangles where it stands."""
        shape = self.shape(model.model)
        return None if shape is None else shape @ turning(*model.turned).T + np.array(model.at)

    def ground(self, world: int, low, high) -> np.ndarray:
        """The triangles of the ground of the cells about a square (x, z)."""
        found = [np.zeros((0, 3, 3))]
        step = np.arange(GRID) * (CELL / (GRID - 1))
        across, down = np.meshgrid(step, step)
        first = (np.arange(GRID - 1)[:, None] * GRID + np.arange(GRID - 1)).ravel()
        corners = np.concatenate([np.column_stack([first, first + GRID, first + 1]),
                                  np.column_stack([first + 1, first + GRID, first + GRID + 1])])
        for x, y, entry in self.cells.get((world, GROUND), ()):
            if not (low[0] - CELL < x * CELL < high[0] and low[1] - CELL < y * CELL < high[1]):
                continue
            data = self.read(entry)
            parts = {kind: (start, size) for kind, start, size in
                     (struct.unpack_from("<BII", data, 10 + 9 * n) for n in range(data[9]))} if len(data) >= 200 else {}
            start, size = parts.get(0, (0, 0))
            if size != 20 + GRID * (2 + 4 * GRID):
                continue
            rows = np.frombuffer(data, np.uint8, GRID * (2 + 4 * GRID), start + 16).reshape(GRID, -1)
            heights = np.ascontiguousarray(rows[:, HEIGHTS_AT:HEIGHTS_AT + 4 * GRID]).view("<f4") * 100
            places = np.column_stack([x * CELL + across.ravel(), heights.ravel(), y * CELL + down.ravel()])
            found.append(places[corners])
        return np.concatenate(found)

    def surfaces(self, world: int, middle, half: float, up: float, down: float, without=()) -> tuple:
        """(triangles, which of them are ground) that reach into the box about
        *middle* (x, y, z), *half* to each side, but for the models *without*
        (Placed.name)."""
        x, y, z = middle
        found = []
        for model in self.placed(world):
            if abs(model.at[0] - x) < half * 1.8 and abs(model.at[2] - z) < half * 1.8 and model.name() not in without:
                triangles = self.standing(model)
                if triangles is not None:
                    found.append(triangles)
        found.append(self.ground(world, (x - half, z - half), (x + half, z + half)))
        triangles = np.concatenate(found)
        is_ground = np.arange(len(triangles)) >= len(triangles) - len(found[-1])
        inside = ((abs(triangles[:, :, 0] - x).min(1) < half) & (abs(triangles[:, :, 2] - z).min(1) < half)
                  & (triangles[:, :, 1].min(1) < y + up) & (triangles[:, :, 1].max(1) > y - down))
        return triangles[inside], is_ground[inside]
