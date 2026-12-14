"""
One map from the game's tiles to the numbers the app ships, and the pictures
to check it by. extract_map_outlines.py runs outline() in worker processes;
everything that needs numpy, OpenCV or Pillow is on this side of it.
"""

import importlib
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from map_tracer import parchment, shade

THUMB = 320         # px, one picture on a sheet
COLUMNS, ROWS = 3, 8

_sheet = None
_trace = None


def stitched(files):
    """The map's picture (BGR) from its tiles, which run row by row."""
    grid = math.isqrt(len(files))
    tiles = [Image.open(f).convert("RGB") for f in files]
    edge = max(t.width for t in tiles)
    art = Image.new("RGB", (edge * grid, edge * grid))
    for i, tile in enumerate(tiles):
        if tile.width != edge:
            tile = tile.resize((edge, edge), Image.LANCZOS)
        art.paste(tile, ((i % grid) * edge, (i // grid) * edge))
    return cv2.cvtColor(np.asarray(art), cv2.COLOR_RGB2BGR)


def sheet_from(plans):
    """The bare parchment, from the tiles of each of the plans."""
    return parchment.sheet_of([stitched(files) for files in plans])


def thinned(line):
    """The line (in shares of the map) without the points that move it by
    less than a pixel of a 768 px map. A ring stays closed: OpenCV leaves out
    its last point, which would open a gap in the wall."""
    ring = len(line) > 3 and np.allclose(line[0], line[-1])
    rest = (line[:-1] if ring else line).astype(np.float32).reshape(-1, 1, 2)
    kept = cv2.approxPolyDP(rest, 1 / 768, ring).reshape(-1, 2)
    if ring:
        return np.concatenate([kept, kept[:1]]) if len(kept) > 2 else line
    return kept if len(kept) > 1 else line


def packed(lines, size, grid):
    """The tracer's lines (points in pixels of a map *size* wide) as the
    table writes them: whole numbers from 0 to *grid*, the first point and
    then the steps. A smoothed line can poke just over the map's edge and is
    cut there; one that leaves the map is the tracer's fault, and an error. A
    closed wall of fewer than three corners, a pillar of a pixel or two, has
    no inside left and would be drawn as a speck: it is left out."""
    table = []
    for line in lines:
        share = np.asarray(line, float) / size
        if not np.isfinite(share).all() or share.min() < -0.01 or share.max() > 1.01:
            raise ValueError("a line runs outside the map")
        at = np.rint(thinned(np.clip(share, 0, 1)) * grid).astype(int)
        moved = np.ones(len(at), bool)
        moved[1:] = np.any(np.diff(at, axis=0) != 0, axis=1)
        at = at[moved]
        closed = len(share) > 2 and np.allclose(share[0], share[-1])
        if len(at) >= (4 if closed else 2):
            table.append(np.concatenate([at[:1], np.diff(at, axis=0)]).ravel().tolist())
    return table


def start(sheet, tracer):
    """Set a worker process up: the parchment, and the module whose trace()
    is asked."""
    global _sheet, _trace
    cv2.setNumThreads(1)
    _sheet, _trace = sheet, importlib.import_module(tracer).trace


def outline(job):
    """(key, kind, lines, why, thumb, grey picture) of one map, from (key, the
    kind it must be traced as or None, its tiles, the table's grid, whether it
    gets a grey picture). When the tracer fails, lines is None and why says
    how: one odd map must not cost the run."""
    key, kind, files, grid, shaded = job
    thumb = None
    try:
        img = stitched(files)
        thumb = cv2.resize(img, (THUMB, THUMB), interpolation=cv2.INTER_AREA)
        kind, lines = _trace(img, _sheet, kind)
        grey = shade.shade(img, _sheet, kind == "plan") if shaded else None
        return key, kind, packed(lines, img.shape[0], grid), "", thumb, grey
    except Exception as err:  # noqa: BLE001 - named in the report, and the old outline stays
        return key, kind, None, f"{type(err).__name__}: {err}", thumb, None


def drawing(table, grid, grey=None):
    """The walls of one map, as the table has them, on its grey picture or on white."""
    img = np.full((THUMB, THUMB, 3), 255, np.uint8)
    if grey is not None:
        img[:] = cv2.resize(shade.opened(grey), (THUMB, THUMB), interpolation=cv2.INTER_AREA)[..., None]
    for wall in table or ():
        at = np.cumsum(np.asarray(wall).reshape(-1, 2), axis=0) / grid * THUMB
        cv2.polylines(img, [np.rint(at * 8).astype(np.int32).reshape(-1, 1, 2)], False,
                      (40, 40, 40), 1, cv2.LINE_AA, shift=3)
    return img


class Sheets:
    """Pictures of the maps that changed: the art, the outline before and the
    outline now with its grey picture, COLUMNS x ROWS maps to a page."""

    def __init__(self, folder, grid):
        self.folder, self.grid, self.pages, self.rows = Path(folder), grid, [], []
        self.folder.mkdir(parents=True, exist_ok=True)

    def add(self, text, thumb, before, now, grey=None):
        row = np.concatenate([thumb, drawing(before, self.grid), drawing(now, self.grid, grey)], axis=1)
        row[:, -2:] = row[-1:] = 0
        cv2.putText(row, text, (5, 14), 0, 0.42, (0, 0, 200), 1, cv2.LINE_AA)
        self.rows.append(row)
        if len(self.rows) == COLUMNS * ROWS:
            self.close()

    def close(self):
        """Write the page under way."""
        if not self.rows:
            return
        rows = self.rows + [np.full_like(self.rows[0], 255)] * (-len(self.rows) % COLUMNS)
        page = np.concatenate([np.concatenate(rows[i::COLUMNS], axis=0) for i in range(COLUMNS)], axis=1)
        self.pages.append(self.folder / f"changes-{len(self.pages) + 1:03}.jpg")
        cv2.imencode(".jpg", page, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tofile(str(self.pages[-1]))
        self.rows = []
