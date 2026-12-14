"""Closed outlines of the painting's areas, for paint.py.

An area (stone, water, lava) is where a *field* made of the flattened colours
is high. No one threshold fits a map, so the edge of {field > t} is taken for
many t, each ring is moved onto the painter's dark line beside it, and the
rings are then drawn best first. What tells a wall from a shade on a hill is
measured point by point: the colour must step across the line, and the line
itself must be darker than both its sides. Over chunks of outlines marked good
and bad by hand the medians were 7.7 against 2.4 for the step and 6.1 against
2.2 for the dark line; their geometric mean separates them best, and is the
*evidence* here, scaled so that 0.9 is enough."""
import cv2
import numpy as np

from map_tracer.paint_lib import (
    closed,
    contours,
    drop_small,
    gauss1,
    is_closed,
    length,
    opened,
    runs,
    sample,
)

NEED = 0.9
SMALL = 600             # square px: under this an area is an object, drawn lightly


def soften(p, sigma):
    """A line smoothed along its way; a closed one stays closed."""
    if is_closed(p):
        q = gauss1(p[:-1], sigma, True)
        return np.concatenate([q, q[:1]])
    return gauss1(p, sigma, False)


def stroke(picture, lines, value, width=1):
    cv2.polylines(picture, [np.rint(p).astype(np.int32).reshape(-1, 1, 2) for p in lines], False, value, width)


def normals(p, r, sigma):
    """Unit normals of a ring, from the chord over *r* points each way."""
    t = gauss1(np.roll(p, -r, axis=0) - np.roll(p, r, axis=0), sigma, True)
    t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-3)[:, None]
    return np.stack([-t[:, 1], t[:, 0]], axis=1).astype(np.float32)


def snap(p, ink, reach=3.0):
    """A ring moved sideways onto the darkest line within *reach*."""
    nrm = normals(p, 2, 1.5)
    offs = np.arange(-reach, reach + 0.01, 0.5)
    dark = sample(ink, (p[:, None] + offs[None, :, None] * nrm[:, None]).reshape(-1, 2)).reshape(len(p), -1)
    dark = gauss1(dark, 2, True)
    best = (np.clip(dark, 0, None) * (1 - 0.35 * (offs / reach) ** 2)).argmax(axis=1)
    move = np.where(dark[np.arange(len(p)), best] > 1.5, offs[best], 0.0)
    return p + gauss1(move, 2.5, True)[:, None] * nrm


class Sheet:
    """The lines drawn so far, as [(points, layer)]."""

    def __init__(self, size):
        self.lines = []
        self.raster = np.full((size, size), 255, np.uint8)
        self.far = None

    def add(self, p, layer=0):
        self.lines.append((p, layer))
        stroke(self.raster, [p], 0)
        self.far = None

    def nearest(self, at):
        """The drawn pixel nearest to a point that has one within 12 px."""
        x, y = np.clip(np.rint(at).astype(int) - 12, 0, len(self.raster) - 25)
        ys, xs = np.nonzero(self.raster[y:y + 25, x:x + 25] == 0)
        spots = np.stack([xs + x, ys + y], axis=1).astype(np.float32)
        return spots[((spots - at) ** 2).sum(axis=1).argmin()]

    def free(self, p, near, least):
        """The stretches of a line that keep more than *near* away from what
        is drawn, each led up to the line it stops at."""
        if not self.lines:
            return [p]
        if self.far is None:
            self.far = cv2.distanceTransform(self.raster, cv2.DIST_L2, 5)
        ring = is_closed(p)
        q = p[:-1] if ring else p
        out = []
        for idx in runs(sample(self.far, q) > near, ring):
            part = q[idx]
            if length(part) < least:
                continue
            if not is_closed(part):
                head, tail = sample(self.far, part[[0, -1]]) < near + 2.5
                part = np.concatenate(([self.nearest(part[0])[None]] if head else []) + [part]
                                      + ([self.nearest(part[-1])[None]] if tail else []))
            out.append(part)
        return out


def rings(fields, levels, ink, light, least=80, rim=None):
    """[(score, ring, its evidence, share of it with enough)] of {field > t}
    for every field and level t. *ink* is the strength of dark lines, *light* the
    picture's lightness. With *rim*, the map of bare paper, a strong step
    alone is enough, as water and lava often meet the ground without a line;
    but not where the other side is paper, for there the painting fades out."""
    found, seen = [], set()
    for field, t in [(field, t) for field in fields for t in levels]:
        mask = drop_small(opened(closed(field > t, 2), 2), least)
        mask = ~drop_small(~mask, 60)
        if not mask.any() or mask.mean() > 0.75:
            continue
        for p in contours(field, mask, t, 40, seen):
            q = snap(p, ink)
            nrm = normals(q, 3, 1.5)
            step = sample(field, q + 4 * nrm) - sample(field, q - 4 * nrm)
            step = step if step.mean() > 0 else -step
            notch = (sample(light, q + 2.5 * nrm) + sample(light, q - 2.5 * nrm)) / 2 - sample(light, q)
            step, notch = (np.clip(gauss1(v, min(4, len(q) / 8), True), 0, 9) for v in (step, notch))
            e = np.sqrt(step * notch) / 4.5
            if rim is not None:
                paper = np.maximum(sample(rim, q + 4 * nrm), sample(rim, q - 4 * nrm))
                e = np.maximum(e, np.clip(step / 5, 0, 1.3)) * (paper < 0.5)
            share = float((e > NEED).mean())
            good = float(np.where(e > NEED, np.minimum(e, 1.6), -0.5).sum())
            if share > 0.35 and good > 0:
                found.append((good * share, q, e, share))
    return found


def bridge(ok, gap):
    """The points of a ring that hold, with short gaps between them closed."""
    ok = ok.copy()
    if ok.any():
        for idx in runs(~ok, True):
            if len(idx) < min(gap, len(ok) / 3):
                ok[idx] = True
    return ok


def draw(sheet, found, smooth, fringe=None):
    """Put the rings on the sheet, best first. The many rings of one area lie
    close together, so a ring that mostly follows one already chosen is left
    out; of the others the stretches with evidence are drawn. Along the
    painting's *fringe*, where it runs out into the paper, the edge of water
    is no shore: it is smoothed more and goes to layer 1."""
    own = Sheet(len(sheet.raster))
    for _, q, e, share in sorted(found, key=lambda x: -x[0]):
        ring = np.concatenate([q, q[:1]])
        if sum(length(p) for p in own.free(ring, 6, 15)) < 0.6 * length(ring):
            continue
        area = abs(float(cv2.contourArea(ring.astype(np.float32).reshape(-1, 1, 2))))
        if area < 150 or area < SMALL and share < 0.8:
            continue
        good = np.zeros(len(q), bool)
        for idx in runs(bridge(e > NEED, 45 if share > 0.6 else 25), True):
            if length(q[idx]) >= min(60, 0.5 * len(q)) and (e[idx] > NEED).mean() >= 0.6:
                good[idx] = True
                for p in own.free(q[idx], 5, 28):
                    own.add(p)
        out = np.zeros(len(q), bool)
        if fringe is not None:
            out = ~bridge(~bridge(sample(fringe, q) > 0.5, 40), 40)
        # the fringe takes one point more, so that it joins the shore
        for layer, where in ((0, good & ~out), (1, good & (out | np.roll(out, 1)))):
            for idx in runs(where, True):
                if length(q[idx]) >= 28:
                    for p in sheet.free(soften(q[idx], 6 if layer else smooth), 5, 28):
                        sheet.add(p, 1 if area < SMALL else layer)
