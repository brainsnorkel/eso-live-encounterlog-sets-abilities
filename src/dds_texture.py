"""
A reader for the game's .dds textures: the few kinds an addon's icons use.

Design: Reading .dds textures. An addon ships its pictures as DirectDraw
surfaces, and nothing the app ships can open one: Qt as it is bundled
(6.12.1) has no dds among its image formats, and Pillow, which the icon
scripts convert the game's own art with, is a build-time package. Shipping Pillow for this would put a package that closed 41
advisories in one release (13.0.0, 2026-10-16) between the app and files
other people wrote, so the app reads them itself: four kinds cover all
5,668 pictures LibCustomIcons 2026-11-30 refers to (DXT5 88%, DXT1 11%,
DXT3 and 32-bit uncompressed the rest).

A DXT texture is a grid of 4x4 pixel blocks, each decodable alone, so
decode() takes a rectangle and reads the blocks under it and no others.
That is what makes plain Python fast enough. An icon is 64 blocks, under a
millisecond; an animation is one sheet of up to 222 such frames, 852 KB at
the largest, which took over a second whole, and is decoded a frame at a
time as it plays.

The files are other people's, so every size is checked before it is used:
the header's own sizes, a side of MAX_SIDE at most, and data enough for the
picture the header promises. Anything else is a DdsError, which the caller
draws as no picture.
"""

from __future__ import annotations

import struct
from typing import NamedTuple

MAGIC = b"DDS "
HEADER_BYTES = 128  # the magic and the 124-byte header: the first picture starts here
# The longest side read. The widest sheet of LibCustomIcons 2026-11-30 is
# 4,096 px; the game's own limit for a texture is higher
MAX_SIDE = 8192

_FOURCC = 0x4         # the pixel format names a compression
_RGB = 0x40           # uncompressed, the channels where the masks say
_BLOCK_BYTES = {b"DXT1": 8, b"DXT3": 16, b"DXT5": 16}


class DdsError(ValueError):
    """Not a texture this module reads, or a damaged one."""


class Texture(NamedTuple):
    """A texture's header, read and checked (parse)."""
    width: int
    height: int
    kind: bytes                    # b"DXT1", b"DXT3", b"DXT5" or b"RGBA"
    shifts: tuple = ()             # b"RGBA": the byte of the pixel each channel is in;
    #                                the alpha's is None in a picture without one


def parse(data: bytes) -> Texture:
    """The header of *data*, a whole .dds file, checked against its length."""
    if len(data) < HEADER_BYTES or data[:4] != MAGIC:
        raise DdsError("not a DDS file")
    size, _flags, height, width = struct.unpack_from("<4I", data, 4)
    pf_size, pf_flags = struct.unpack_from("<2I", data, 76)
    if size != 124 or pf_size != 32:
        raise DdsError("a damaged header")
    if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
        raise DdsError(f"{width} x {height} pixels")
    room = len(data) - HEADER_BYTES
    if pf_flags & _FOURCC:
        kind = data[84:88]
        if kind not in _BLOCK_BYTES:
            raise DdsError(f"compression {kind!r}")
        needed = ((width + 3) // 4) * ((height + 3) // 4) * _BLOCK_BYTES[kind]
        texture = Texture(width, height, kind)
    elif pf_flags & _RGB:
        bits, *masks = struct.unpack_from("<5I", data, 88)
        shifts = tuple(_byte_of(mask) for mask in masks)
        if bits != 32 or None in shifts[:3] or (masks[3] and shifts[3] is None):
            raise DdsError(f"{bits}-bit pixels")
        needed = width * height * 4
        texture = Texture(width, height, b"RGBA", shifts)
    else:
        raise DdsError("an unknown pixel format")
    if room < needed:
        raise DdsError("the picture is cut short")
    return texture


def _byte_of(mask: int) -> int | None:
    """Which byte of a little-endian 32-bit pixel *mask* covers; None when
    it covers no one byte."""
    for byte in range(4):
        if mask == 0xFF << (8 * byte):
            return byte
    return None


def decode(data: bytes, texture: Texture, x: int, y: int, width: int, height: int) -> bytes:
    """The pixels of one rectangle of the texture, 4 bytes each, red, green,
    blue, alpha, the rows top down with nothing between them."""
    if not (0 <= x and 0 <= y and 0 < width and 0 < height
            and x + width <= texture.width and y + height <= texture.height):
        raise DdsError("outside the picture")
    if texture.kind == b"RGBA":
        return _uncompressed(data, texture, x, y, width, height)
    return _blocks(data, texture, x, y, width, height)


def _uncompressed(data, texture, x, y, width, height) -> bytes:
    out = bytearray(b"\xff") * (width * height * 4)
    for row in range(height):
        start = HEADER_BYTES + ((y + row) * texture.width + x) * 4
        line = data[start:start + width * 4]
        at = row * width * 4
        for channel, byte in enumerate(texture.shifts):
            if byte is not None:  # no alpha: opaque
                out[at + channel:at + width * 4:4] = line[byte::4]
    return bytes(out)


def _blocks(data, texture, x, y, width, height) -> bytes:
    """The blocks under the rectangle decoded into whole rows of blocks,
    then the rectangle cut from those."""
    block_bytes = _BLOCK_BYTES[texture.kind]
    across = (texture.width + 3) // 4
    first_col, last_col = x // 4, (x + width - 1) // 4
    first_row, last_row = y // 4, (y + height - 1) // 4
    stride = (last_col - first_col + 1) * 16  # bytes in a row of the decoded blocks
    out = bytearray()
    for row in range(first_row, last_row + 1):
        lines = (bytearray(stride), bytearray(stride), bytearray(stride), bytearray(stride))
        at = HEADER_BYTES + (row * across + first_col) * block_bytes
        for left in range(0, stride, 16):
            pixels = _block(data, at, texture.kind)
            for n, line in enumerate(lines):
                line[left:left + 16] = pixels[n * 16:n * 16 + 16]
            at += block_bytes
        for line in lines:
            out += line
    skip_x, skip_y = (x - first_col * 4) * 4, y - first_row * 4
    if not skip_x and stride == width * 4:
        return bytes(out[skip_y * stride:(skip_y + height) * stride])
    return b"".join(bytes(out[n * stride + skip_x:n * stride + skip_x + width * 4])
                    for n in range(skip_y, skip_y + height))


def _block(data, at: int, kind: bytes) -> bytearray:
    """One 4x4 block as 64 bytes. The colours: two in 5-6-5 bits, the two
    between them, and 2 bits a pixel to pick one. DXT1 with its colours in
    rising order has one colour between and a clear pixel instead."""
    alphas = None
    if kind == b"DXT5":
        alphas = _smooth_alpha(data, at)
        at += 8
    elif kind == b"DXT3":
        bits = int.from_bytes(data[at:at + 8], "little")
        alphas = [(bits >> shift & 15) * 17 for shift in range(0, 64, 4)]
        at += 8
    first, second, picks = struct.unpack_from("<HHI", data, at)
    r0, g0, b0 = _rgb(first)
    r1, g1, b1 = _rgb(second)
    if kind != b"DXT1" or first > second:
        colours = (bytes((r0, g0, b0, 255)), bytes((r1, g1, b1, 255)),
                   bytes(((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3, 255)),
                   bytes(((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3, 255)))
    else:
        colours = (bytes((r0, g0, b0, 255)), bytes((r1, g1, b1, 255)),
                   bytes(((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2, 255)), bytes(4))
    out = bytearray()
    for shift in range(0, 32, 2):
        out += colours[picks >> shift & 3]
    if alphas is not None:
        out[3::4] = bytes(alphas)
    return out


def _rgb(colour: int) -> tuple[int, int, int]:
    """A 5-6-5 colour in 8 bits a channel, its top bits repeated below so
    that full is 255."""
    r, g, b = colour >> 11, colour >> 5 & 63, colour & 31
    return r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2


def _smooth_alpha(data, at: int) -> list[int]:
    """DXT5's 16 alphas: two values, those between them, and 3 bits a pixel."""
    first, second = data[at], data[at + 1]
    if first > second:
        steps = [first, second] + [((7 - n) * first + n * second) // 7 for n in range(1, 7)]
    else:
        steps = [first, second] + [((5 - n) * first + n * second) // 5 for n in range(1, 5)]
        steps += [0, 255]
    picks = int.from_bytes(data[at + 2:at + 8], "little")
    return [steps[picks >> shift & 7] for shift in range(0, 48, 3)]
