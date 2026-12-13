"""Textures and an installed addon made for the tests. The addon's own
pictures are other people's and stay out of the repository."""

import struct
from pathlib import Path

RED, GREEN, BLUE, CLEAR = (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255), (0, 0, 0, 0)


def header(width, height, fourcc=b"\0\0\0\0", bits=0, masks=(0, 0, 0, 0), flags=0x4):
    """A .dds header: the magic and 124 bytes."""
    out = b"DDS " + struct.pack("<7I", 124, 0x1007, height, width, 0, 0, 0) + bytes(44)
    out += struct.pack("<2I4s5I", 32, flags, fourcc, bits, *masks)
    out += struct.pack("<5I", 0x1000, 0, 0, 0, 0)
    assert len(out) == 128
    return out


def plain(width, height, pixel):
    """An uncompressed 32-bit texture, blue in its lowest byte as the
    game's are; *pixel*(x, y) gives (red, green, blue, alpha)."""
    body = bytearray()
    for y in range(height):
        for x in range(width):
            r, g, b, a = pixel(x, y)
            body += bytes((b, g, r, a))
    return header(width, height, bits=32, flags=0x41,
                  masks=(0xFF0000, 0xFF00, 0xFF, 0xFF000000)) + bytes(body)


def sheet(colours, columns, side=4):
    """A sheet of frames of one colour each, *side* px square, *columns* to
    a row."""
    rows = (len(colours) + columns - 1) // columns

    def pixel(x, y):
        n = y // side * columns + x // side
        return colours[n] if n < len(colours) else CLEAR
    return plain(columns * side, rows * side, pixel)


def install(addons, still=None, moving=None, lines=(), version="2026-11-30", manifest=".addon"):
    """An installed LibCustomIcons under *addons*. *still*: handle -> a
    texture's bytes; *moving*: handle -> (bytes, columns, rows, fps);
    *lines*: more lines of the Lua file. Returns the addon's folder."""
    folder = Path(addons) / "LibCustomIcons"
    (folder / "icons" / "misc").mkdir(parents=True, exist_ok=True)
    out = ['local lib = _G["LibCustomIcons"]', "local s = lib.GetStaticTable()",
           "local a = lib.GetAnimatedTable()", ""]
    for n, (handle, data) in enumerate((still or {}).items()):
        (folder / "icons" / "misc" / f"s{n}.dds").write_bytes(data)
        out.append(f's["{handle}"] = "LibCustomIcons/icons/misc/s{n}.dds"')
    for n, (handle, (data, columns, rows, fps)) in enumerate((moving or {}).items()):
        (folder / "icons" / "misc" / f"a{n}.dds").write_bytes(data)
        out.append(f'a["{handle}"] = {{"LibCustomIcons/icons/misc/a{n}.dds", {columns}, {rows}, {fps}}}')
    out += lines
    (folder / "icons" / "misc.lua").write_text("\n".join(out), encoding="utf-8")
    (folder / ("LibCustomIcons" + manifest)).write_text(
        f"; a comment\n## Title: LibCustomIcons\n## Version: {version}\n\n"
        "lang/en.lua\nlang/$(language).lua\nicons/misc.lua\n", encoding="utf-8")
    return folder
