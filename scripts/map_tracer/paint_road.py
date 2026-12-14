"""The roads of a painted map, for paint.py. They are drawn over the
painting in one of two ways: as a bright glow along the way the player takes,
or as a flat path in the colour of the paper. Both are narrow and much lighter
than what lies beside them."""
import cv2
import numpy as np

from map_tracer.paint_lib import (
    closed,
    disc,
    drop_small,
    graph,
    grown,
    is_closed,
    join,
    length,
    prune,
    thin,
)


def strokes(mask, *fields):
    """Per connected piece of the mask: (the labels, the length of its middle
    line, its mean width, the mean of each field along the middle line)."""
    n, comp, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    line = thin(mask)
    ids = comp[line]
    reach = np.bincount(ids, minlength=n)
    reach[0] = 0
    per = reach.clip(1)
    return comp, reach, stats[:, cv2.CC_STAT_AREA] / per, [np.bincount(ids, v[line], n) / per for v in fields]


def pieces_with(core, mask):
    """The pieces of the mask that hold a pixel of *core*."""
    n, comp = cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)
    hit = np.zeros(n, bool)
    hit[np.unique(comp[core])] = True
    hit[0] = False
    return hit[comp]


def lengthen(lines, by=9):
    """A road runs out in a glow that thinning eats away: its free ends go on
    straight for a few pixels, which is also what opens a gate it ends in."""
    out = []
    for i, p in enumerate(lines):
        others = np.concatenate([q for j, q in enumerate(lines) if j != i] or [np.full((1, 2), -99.0)])
        for _ in range(2):
            p = p[::-1]
            if is_closed(p) or np.hypot(*(others - p[-1]).T).min() < 6:
                continue
            way = p[-1] - p[-min(len(p), 10)]
            way = way / max(1e-3, float(np.hypot(*way)))
            p = np.concatenate([p, p[-1] + np.arange(1, by + 1)[:, None] * way])
        out.append(p)
    return out


def roads(lab, paper):
    """(mask of the roads with their halo, their middle lines)"""
    L, a, b = cv2.split(cv2.GaussianBlur(lab, (0, 0), 1.0) - paper)
    rise = L - cv2.morphologyEx(L, cv2.MORPH_OPEN, disc(9))
    hue = (np.abs(a) < 5) & (b > -9) & (b < 11)

    glow = drop_small(closed(hue & (L > 1.5) & (rise > 10), 2), 60)
    comp, reach, wide, (light, up) = strokes(glow, L, rise)
    good = (reach > 16) & (light > 3) & (up > 16) & (wide < 15)
    glow, n_glow = good[comp], reach[good].sum()
    bright = np.average(light[good], weights=reach[good]) if n_glow else 0

    # a flat path must show one long clear piece before shorter ones count
    flat = drop_small(closed(hue & (L > -11.5) & (rise > 8), 1), 60)
    comp, reach, wide, (light, up) = strokes(flat, L, rise)
    good = (light > -9.5) & (wide < 9) & (reach > 25)
    sure = good & (reach > 90) & ((up > 17) | (up > 13) & (wide < 3))
    good &= sure | (up > 20) & sure.any()
    flat, n_flat = good[comp], reach[good].sum()

    if n_glow and (n_glow > 0.2 * n_flat or n_glow > 150 and bright > 5):
        # where the glow is dimmer or yellower it is a road only as its continuation
        dim = (np.abs(a) < 5) & (b > -9) & (b < 17) & (L > -6) & (rise > 11) & grown(glow, 90)
        road, halo = glow | pieces_with(glow, dim | hue & (L > -1) & (rise > 9) & grown(glow, 12)), 5
    else:
        road, halo = flat, 3
    lines = [p for p in join(prune(graph(thin(closed(road, 2))), 12)) if length(p) > 20]
    return grown(road, halo), lengthen(lines)
