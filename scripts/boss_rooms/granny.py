"""
What a model's file holds, read with the library that comes with
EsoExtractData: its triangles, and what each of them looks like (#562).

The library gives a model as granny_file_info, a tree of records in memory
whose layout is that of the Granny version the client uses. Read at these
places, found by looking at the files:

- The info has its materials as a count at byte 36 and a list of addresses at
  40, and its meshes the same way at 84 and 88.
- A material has its name at 0 and its textures as a count at 8 and records of
  16 bytes at 12: what the texture is for, and a material that holds it at 20.
  The texture's own extra record, at 84, is the number of its file in the
  client. The material's extra record, a list of names and kinds at 28 and
  the values at 36, is ZeniMax's: `Diffuse` is the path the artists' picture
  had, `alpha` how the surface is laid on, `materialType` 4 a second texture.
- A mesh has its name at 0, its corners at 8, its groups of triangles at 28
  and the materials these name at 36. The corners' own layout is a list like
  that of the extra records. A place on a texture is two whole numbers of 16
  bits, 1/1024 of the texture each, though the layout says it is Granny's
  half-size real, and the library's own conversion makes nonsense of it. A
  corner's colour is blue, green, red and alpha: read the other way round, the
  lava was green, and red aloe blue.

How a surface is laid on (`alpha`): 1 whole; 3 with holes where the texture's
own alpha has them, leaves and railings; 2, 4 and 5 laid over what is behind
as far as the alpha says, dirt on a floor, webs and glass.

What the game never shows is told by its texture or its name (UNSEEN,
_kind). The rooms are full of it: the walls that stop the camera and the
players, 4,300 of them in 71 of the 72 rooms, all with one grey grid for a
texture and named CLN_INV_; yellow boxes that mark a spot; the boxes that
effects hang on. The grey pictures the app had before had them all, as walls
and pillars round Lokkestiiz that no player has seen. They stay in what
ground.py looks for the floor in: players do stand on some.

The dark behind a doorway is a black sheet or box: some are of one texture that
is all black, others have black for their corners' own colour (_BLACK). Nobody
sees such a box from behind in the game, but a room drawn from above and
without its near walls had black slabs along its front. They are left out.

What is only mist or light is left out too (_EFFECTS): it moves in the game,
and still it would be a grey sheet over the floor.
"""

import ctypes
from pathlib import Path
from typing import NamedTuple

import numpy as np

# A corner's fourteen numbers: where it is, the way out of the surface, its
# places on the first and the second texture, and its own colour with alpha
PLACE, OUT, SKIN, SECOND, PAINT = slice(0, 3), slice(3, 6), slice(6, 8), slice(8, 10), slice(10, 14)
NUMBERS = 14

GROUND, WHOLE, HOLES, OVER = "ground", "whole", "holes", "over"     # how a surface is laid on
UNSEEN = ("\\environment\\collision\\", "\\generic\\blockout\\", "\\trees\\test\\", "\\textures\\invis_",
          "\\uni_blp_blackplane")
HELPER = "CLN_INV_"
_EFFECTS = ("\\environment\\pfx\\", "\\fx\\texture\\", "\\environment\\sky\\")
_BLACK = 0.04           # as much of the strongest colour as a painted corner has at most to be black
_LAVA = "lava_"         # an effect to the client, and the floor's edge in a few rooms

_END, _STRING, _REAL, _BYTE, _WHOLE, _SHORT = 0, 8, 10, 12, 19, 21     # Granny's kinds of a member
_SIZES = {_STRING: 8, _REAL: 4, _BYTE: 1, _WHOLE: 4, _SHORT: 2, 14: 1}
_MEMBER = 44            # bytes for one in a layout


class Material(NamedTuple):
    """How a surface looks: how it is laid on, and the client's numbers of its
    texture files, 0 for none."""
    laid: str
    colour: int = 0
    detail: int = 0     # a second one the first is multiplied by
    bumps: int = 0


def _address(at: int) -> int | None:
    return ctypes.c_void_p.from_address(at).value


def _number(at: int) -> int:
    return ctypes.c_int.from_address(at).value


def _text(at: int) -> str:
    where = _address(at)
    return ctypes.string_at(where).decode("latin1") if where else ""


def _layout(at: int | None) -> list:
    """[(name, kind, how many)] of a record."""
    found = []
    while at and _number(at) != _END:
        found.append((_text(at + 4), _number(at), max(1, _number(at + 20))))
        at += _MEMBER
    return found


def _extra(material: int) -> dict:
    """The texts and whole numbers of a material's extra record."""
    at, found = _address(material + 36), {}
    for name, kind, many in _layout(_address(material + 28)) if at else ():
        if kind not in _SIZES:
            break
        if kind in (_STRING, _WHOLE):
            found[name] = _text(at) if kind == _STRING else _number(at)
        at += _SIZES[kind] * many
    return found


def _kind(path: str, mesh: str, alpha: int) -> str | None:
    """How a surface is laid on, None for one that is not drawn."""
    path = path.lower().replace("/", "\\")
    if mesh.startswith(HELPER) or any(part in path for part in UNSEEN):
        return None
    if any(part in path for part in _EFFECTS) and _LAVA not in path:
        return None
    return {1: WHOLE, 3: HOLES}.get(alpha, OVER)


def _material(at: int, mesh: str) -> Material | None:
    extra, files = _extra(at), {}
    for number in range(_number(at + 8)):
        record = _address(at + 12) + 16 * number
        texture = _address(_address(record + 8) + 20)
        if texture and _address(texture + 84):
            files[_text(record)] = ctypes.c_uint.from_address(_address(texture + 84)).value
    laid = _kind(extra.get("Diffuse", ""), mesh, extra.get("alpha", 1))
    if not laid or not files.get("diffuse"):
        return None
    detail = files.get("diffuse2", 0) if extra.get("materialType") == 4 else 0
    return Material(laid, files["diffuse"], detail, files.get("normal", 0))


def ways_out(places, order, alike) -> np.ndarray:
    """The way out of the surface at each corner: the mean of the triangles
    about it, of the corners that are *alike*."""
    a, b, c = (places[order[:, n]] for n in range(3))
    out = np.cross(b - a, c - a)
    total = np.zeros((alike.max(initial=-1) + 1, 3))
    for n in range(3):
        np.add.at(total, alike[order[:, n]], out)
    return (total / np.maximum(np.linalg.norm(total, axis=1), 1e-9)[:, None])[alike]


class Granny:
    """The few calls of granny2_x64.dll that give a model."""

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

    def _meshes(self, data: bytes):
        """The address of each mesh with triangles, with how many corners and
        indices it has. The file is freed after the last."""
        file = self.dll.GrannyReadEntireFileFromMemory(len(data), data)
        info = self.dll.GrannyGetFileInfo(file) if file else None
        if not info:
            return
        try:
            for number in range(_number(info + 84)):
                mesh = _address(_address(info + 88) + 8 * number)
                corners, indices = self.dll.GrannyGetMeshVertexCount(mesh), self.dll.GrannyGetMeshIndexCount(mesh)
                if corners > 0 and indices > 0:
                    yield mesh, corners, indices
        finally:
            self.dll.GrannyFreeFile(file)

    def _order(self, mesh: int, indices: int) -> np.ndarray:
        order = np.empty(indices, "i4")
        self.dll.GrannyCopyMeshIndices(mesh, 4, order.ctypes.data)
        return order[:indices // 3 * 3].reshape(-1, 3)

    def triangles(self, data: bytes) -> np.ndarray | None:
        """(n, 3 corners, x y z) in the model's own metres, None without any."""
        found = []
        for mesh, corners, indices in self._meshes(data):
            places = np.empty((corners, 3), "f4")
            self.dll.GrannyCopyMeshVertices(mesh, self.places_only, places.ctypes.data)
            found.append(places[self._order(mesh, indices)])
        return np.concatenate(found) if found else None

    def dressed(self, data: bytes) -> list:
        """[(Material, (n, 3 corners, NUMBERS))] of what is drawn of a model,
        in its own metres."""
        found = []
        for mesh, many, indices in self._meshes(data):
            name, listed = _text(mesh), _address(mesh + 28)
            corners, order = self._corners(mesh, many, indices), self._order(mesh, indices)
            bound = [_address(_address(mesh + 40) + 8 * number) for number in range(_number(mesh + 36))]
            groups = [tuple(_number(_address(listed + 4) + 12 * number + 4 * n) for n in range(3))
                      for number in range(_number(listed))] if listed else [(0, 0, len(order))]
            for which, first, size in groups:
                material = _material(bound[which], name) if which < len(bound) and bound[which] else None
                if material and size > 0:
                    part = corners[order[first:first + size]]
                    part = part[part[:, :, PAINT][:, :, :3].max((1, 2)) > _BLACK]
                    if len(part):
                        found.append((material, part))
        return found

    def _corners(self, mesh: int, many: int, indices: int) -> np.ndarray:
        """The mesh's corners, NUMBERS each. The artists' own ways out are
        packed in a way not worked out here. But where two corners at one
        place have the same one, the surface is smooth there, and where they
        have not it has an edge: that much is read from them."""
        held = _address(mesh + 8)
        at, size = {}, 0
        for name, kind, wide in _layout(_address(held)):
            at[name] = size
            size += _SIZES[kind] * wide
        raw = np.frombuffer(ctypes.string_at(_address(held + 12), many * size), "u1").reshape(many, size)

        def numbers(name: str, kind: str, bytes_: int) -> np.ndarray:
            return np.ascontiguousarray(raw[:, at[name]:at[name] + bytes_]).view(kind)
        corners = np.ones((many, NUMBERS), "f4")
        corners[:, PLACE] = numbers("Position", "<f4", 12)
        for name, to in (("TextureCoord0", SKIN), ("TextureCoord1", SECOND)):
            corners[:, to] = numbers(name, "<i2", 4) / 1024 if name in at else corners[:, SKIN]
        if "DiffuseColor0" in at:
            corners[:, PAINT] = numbers("DiffuseColor0", "u1", 4)[:, [2, 1, 0, 3]] / 255
        packed = numbers("Normal", "u1", 4) if "Normal" in at else raw[:, :0]
        same = np.ascontiguousarray(np.concatenate([numbers("Position", "u1", 12), packed], 1))
        _unlike, alike = np.unique(same.view(f"V{same.shape[1]}").ravel(), return_inverse=True)
        corners[:, OUT] = ways_out(corners[:, PLACE], self._order(mesh, indices), alike)
        return corners
