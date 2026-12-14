"""
The walls of a painted landscape.

1. The roads, a bright glow over the painting, are found and painted over with
   their surroundings, so that they neither hide a wall nor make one.
2. The painting is flattened: hatching, texture and shading go, the areas and
   their edges stay (paint_flat).
3. The flattened colours, taken relative to the map's own paper, say where
   stone, water and lava are. Painted stone is redder and greyer than any
   ground, on every map, while its lightness says nothing: that is full of
   relief and shadow.
4. The edges of those areas that the painter drew as edges become the lines
   (paint_rings); they are cut where a road passes, so that gates are open.

Layer 0 holds walls, buildings and shores, layer 1 small objects and the
fringe where painted water runs out into the paper. Only layer 0 is given
back, but a line of layer 1 keeps others from being drawn beside it. All
sizes are for a map of 768 px; a larger one is traced at that size and scaled
back.
"""

import cv2
import numpy as np

from map_tracer.paint_flat import flatten
from map_tracer.paint_lib import (
    grown,
    inset,
    is_closed,
    length,
    opened,
    runs,
    sample,
    simplify,
    trim,
)
from map_tracer.paint_rings import Sheet, draw, rings, soften, stroke
from map_tracer.paint_road import roads

N = 768


def to_lab(img):
    """(the picture in Lab at N x N, its scale)"""
    f = img.shape[0] / N
    if f != 1:
        img = cv2.resize(img, (N, N), interpolation=cv2.INTER_AREA if f > 1 else cv2.INTER_CUBIC)
    return cv2.cvtColor(img.astype(np.float32) / 255, cv2.COLOR_BGR2LAB), f


def paper_of(lab):
    """The colour of the bare paper, from the map's outermost 24 px."""
    edge = np.ones((N, N), bool)
    edge[24:-24, 24:-24] = False
    return np.median(lab[edge], axis=0)


def painted_over(lab, road):
    """The picture with its overlays, the roads and the bright blue barriers,
    replaced by what lies beside them."""
    soft = cv2.GaussianBlur(lab, (0, 0), 1.5)
    cover = road | grown(opened((soft[..., 2] < 0) & (soft[..., 0] > 48), 2), 4)
    share = cv2.GaussianBlur((~cover).astype(np.float32), (0, 0), 4) + 1e-4
    cover = cover[..., None]
    beside = cv2.GaussianBlur(np.where(cover, 0, lab), (0, 0), 4) / share[..., None]
    return np.where(cover, beside, lab).astype(np.float32)


def fields(flat, paper):
    """(the fields that are high on stone, the lava field, the water field).

    Stone is red and grey against the paper: a up, b down. Shadow pulls grass
    and earth the same way, so each stone field adds a bound that one kind of
    ground cannot pass, and the rings choose between them. Where the ground is
    itself grey (median b under 20) redness alone tells the walls, and on snow
    (under 12) the walls are what is not white."""
    L, a, b = cv2.split(flat)
    _, pa, pb = paper
    # low on water: green or blue, not white, and not without any colour
    dry = a + 0.5 * b + np.maximum(L - 62, 0) + 1.5 * np.maximum(7 - np.hypot(a, b), 0)
    void = (b < 4) & (L < 35)
    dry = np.where(void, np.minimum(dry, 3), dry)
    stone = np.where(dry < 4, -10, (a - pa) - 0.35 * (b - pb))
    land = (dry > 4) & (np.abs(flat - paper) > (7, 4, 8)).any(axis=2)
    ground = np.median(b[land]) if land.any() else pb
    if ground < 12:
        stones = [np.minimum(np.minimum(stone, x), pb - 4 - b) for x in (0.6 * (95 - L), 0.8 * (b - 3))]
    else:
        dim = np.maximum(0, 68 - L)
        first = np.minimum(stone, b - 3 + dim)
        stones = [first, np.minimum(stone, 0.8 * (b - 9) + dim), np.minimum(first, pb + 4 - b)]
        if ground < 20:
            stones.append(1.8 * (a - pa))
    lava = np.minimum(1.2 * a, 0.8 * (b - 34))
    return [x.astype(np.float32) for x in stones], lava, -dry.astype(np.float32)


def gates(lines, ways):
    """The lines without the stretches within 5 px of a road."""
    if not ways:
        return lines
    clear = np.full((N, N), 255, np.uint8)
    stroke(clear, ways, 0)
    clear = cv2.distanceTransform(clear, cv2.DIST_L2, 5)
    out = []
    for p, layer in lines:
        ring = is_closed(p)
        q = p[:-1] if ring else p
        out += [(q[idx], layer) for idx in runs(sample(clear, q) > 5, ring) if length(q[idx]) > 20]
    return out


def whole(lines, least=90):
    """The lines without loose scraps: what hangs together must hold a closed
    ring or *least* px of line."""
    raster = np.zeros((N, N), np.uint8)
    stroke(raster, [p for p, _ in lines], 1, 5)
    n, comp = cv2.connectedComponents(raster, connectivity=8)
    of = [comp[tuple(np.clip(np.rint(p[0, ::-1]).astype(int), 0, N - 1))] for p, _ in lines]
    size = np.zeros(n)
    for k, (p, _) in zip(of, lines):
        size[k] += least if is_closed(p) else length(p)
    return [x for k, x in zip(of, lines) if size[k] >= least]


def walls(img):
    """The walls of a painted map: [points Nx2 in pixels of the picture]."""
    lab, f = to_lab(img)
    paper = paper_of(lab)
    lab[inset(lab)] = paper
    road, ways = roads(lab, paper)
    flat, ink = flatten(painted_over(lab, road))
    light = cv2.GaussianBlur(lab[..., 0], (0, 0), 1.3)
    off = np.abs(flat - paper)
    rim = grown(flat[..., 0] > paper[0] - 7, 3) & (off[..., 1] < 6) & (off[..., 2] < 9)
    rim = cv2.GaussianBlur(rim.astype(np.float32), (0, 0), 1.5)
    _, comp = cv2.connectedComponents((rim > 0.5).astype(np.uint8), connectivity=8)
    fringe = cv2.distanceTransform((comp != comp[0, 0]).astype(np.uint8), cv2.DIST_L2, 5)
    fringe = (fringe < 28).astype(np.float32)
    stones, lava, water = fields(flat, paper)

    sheet = Sheet(N)
    found = rings(stones, np.arange(2.5, 12, 1), ink, light)
    on_road = road.astype(np.float32)
    draw(sheet, [x for x in found if sample(on_road, x[1]).mean() < 0.6], 1.6)
    # faint lava needs the painter's line, for its step is that of sand
    found = rings([lava], (5, 8), ink, light, 400) + rings([lava], (10, 13, 16), ink, light, 400, rim)
    draw(sheet, found, 2.2, fringe)
    draw(sheet, rings([water], (-8, -6, -4, -2), ink, light, rim=rim), 2.2, fringe)

    lines = whole(gates(sheet.lines, [soften(p, 3) for p in ways]))
    lines = [simplify(trim(p), 0.7) for p, layer in lines if layer == 0]
    return [(p + 0.5) * f for p in lines if len(p) > 1]
