"""Where one can stand on a floor plan. Helper of plan.py.

The picture comes levelled (parchment.py), so a colour means the same thing on
every map: bare paper is L 81, a 2, b 32; the rock round a place is L 68, a 3,
b 26, with stripes at 45 degrees that rub_out() takes off; floors are lighter or
yellower than rock; water is green or blue, lava red.

patches() floods the flat areas between the drawn lines, name() says of each
patch what it is, ground() joins those one can stand on. All sizes are pixels of
a picture 768 wide."""
import cv2
import numpy as np

from map_tracer.parchment import TURN, N, stripes

OUT, ROCK, FLOOR, LIQUID, RING = 0, 1, 2, 3, 4
PAPER, STONE = (81.3, 2.0, 31.8), (68.0, 3.3, 26.0)     # L, a, b of bare paper and of rock
DOOR = 6                        # px: half the depth of a door
WEAK, STRONG = 7.0, 8.0         # height in L of a step that parts two patches


def disc(r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def blur(a, s):
    return cv2.GaussianBlur(a, (0, 0), s)


def far(mask):
    """How far each pixel of the mask is from the nearest one outside it."""
    return cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5)


def parts(mask, conn=4):
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=conn)
    return n, lab, st


def rub_out(lab):
    """(Lab picture without the rock's stripes, mask of where they were)."""
    light = lab[..., 0]
    tone = blur(lab, 5)
    rocky = (tone[..., 0] < 76) & (tone[..., 2] < 34) & (np.abs(tone[..., 1] - STONE[1]) < 4)
    strong, cross = stripes(light)[0], stripes(light, way=-1)[0]
    mask = (rocky & (strong > 1.8) & (strong > 1.6 * cross)).astype(np.float32)
    # the same measure once more within the mask alone, so that it holds good
    # up to the edge of the rock
    y, x = np.mgrid[:N, :N].astype(np.float32)
    c, s = np.cos(TURN * (x + y)), np.sin(TURN * (x + y))
    weight = np.maximum(blur(mask, 5), 0.02)
    fine = np.clip(light - blur(light * mask, 5) / weight, -9, 9) * mask
    a, b = blur(fine * c, 5) / weight, blur(fine * s, 5) / weight
    out = lab.copy()
    out[..., 0] -= 2 * (a * c + b * s) * mask
    return out, mask > 0


def liquid(lab):
    """Water (teal), poison (green) and lava (red, orange) by colour alone."""
    c = blur(lab, 0.9)
    a, b = c[..., 1], c[..., 2]
    m = (a < -6.5) & (b < 28) | (a < -14) | (b < 14) & (a < 4) & (c[..., 0] < 78 - b / 2) | (a > 27)
    # the paler reds only over a few pixels: crackle has red lines too
    k = 13
    a, b = (cv2.medianBlur(np.clip(v + 128, 0, 255).astype(np.uint8), k).astype(np.float32) - 128
            for v in (a, b))
    m |= (a > 14) & (a > 0.36 * b)
    m = cv2.medianBlur(m.astype(np.uint8), 5) > 0
    _, c, st = parts(m, 8)
    m &= (st[:, 4] >= 60)[c]
    _, c, st = parts(~m, 4)
    return m | (st[:, 4] < 40)[c]


def borders(lab, L, strength):
    """Every touching pair of patches: (a, b, length, share of strong border,
    L a little inside a, L a little inside b)."""
    h, w = lab.shape
    k = 3
    rows = []
    for dy, dx in ((0, 1), (1, 0)):
        a, b = lab[:h - dy, :w - dx], lab[dy:, dx:]
        ys, xs = np.nonzero(a != b)
        la, lb = a[ys, xs], b[ys, xs]
        st = np.maximum(strength[ys, xs], strength[ys + dy, xs + dx])
        pa, pb = L[ys, xs].copy(), L[ys + dy, xs + dx].copy()
        for s in range(1, k + 1):
            y1, x1 = np.clip(ys - s * dy, 0, h - 1), np.clip(xs - s * dx, 0, w - 1)
            y2, x2 = np.clip(ys + (s + 1) * dy, 0, h - 1), np.clip(xs + (s + 1) * dx, 0, w - 1)
            ok = lab[y1, x1] == la
            pa[ok] = L[y1, x1][ok]
            ok = lab[y2, x2] == lb
            pb[ok] = L[y2, x2][ok]
        sw = la > lb
        rows.append(np.stack([np.where(sw, lb, la), np.where(sw, la, lb), st,
                              np.where(sw, pb, pa), np.where(sw, pa, pb)], 1))
    r = np.concatenate(rows).astype(np.float64)
    n = int(lab.max()) + 1
    uniq, inv = np.unique(r[:, 0].astype(np.int64) * n + r[:, 1].astype(np.int64), return_inverse=True)
    cnt = np.bincount(inv)

    def mean(v):
        return np.bincount(inv, v) / cnt
    return ((uniq // n).astype(int), (uniq % n).astype(int), cnt, mean((r[:, 2] > STRONG).astype(float)),
            mean(r[:, 3]), mean(r[:, 4]))


def nearest(lab):
    """Give every pixel that has no patch (<= 0) its nearest one."""
    have = lab > 0
    if have.all():
        return lab
    _, idx = cv2.distanceTransformWithLabels(np.where(have, 0, 255).astype(np.uint8), cv2.DIST_L2, 5,
                                             labelType=cv2.DIST_LABEL_PIXEL)
    lut = np.zeros(int(idx.max()) + 1, np.int32)
    lut[idx[have]] = lab[have]
    return lut[idx]


def patches(lab3, wet, hatch):
    """Flat patches of the picture and where the dark side of its edges is."""
    L, tint = lab3[..., 0], lab3
    # the median takes the crackle out of the floors and keeps the steps
    flat = cv2.medianBlur(np.clip(L * 2.55, 0, 255).astype(np.uint8), 3).astype(np.float32) / 2.55
    soft = blur(flat, 0.7)
    hi, lo = cv2.dilate(soft, disc(3)), cv2.erode(soft, disc(3))
    # height of the step next to each pixel, told from the slope at its
    # steepest: the soft shadows round a wall rise too slowly to count
    gx, gy = cv2.Scharr(soft, -1, 1, 0, scale=1 / 32), cv2.Scharr(soft, -1, 0, 1, scale=1 / 32)
    step = cv2.dilate(np.hypot(gx, gy), disc(2)) * 2.2
    dark = (step > WEAK) & (soft < (hi + lo) / 2)
    # the dark rim of the water goes with the water
    w8 = wet.astype(np.uint8)
    for _ in range(2):
        w8 |= cv2.dilate(w8, np.ones((3, 3), np.uint8)) & dark.astype(np.uint8)
    wet = w8 > 0
    dark &= ~wet
    # seeds: what is left of the flat ground when 10, 5, 2 px are taken off all
    # round, the widest first, so that two grounds which touch through a chink
    # in a line or a cream ring start apart (patches of one ground are joined
    # again below, by what lies between them); a patch too narrow for any of
    # that is its own seed
    dry = ~dark & ~wet
    d = far(dry)
    seeds = np.zeros(L.shape, np.int32)
    for depth in (10, 5, 1.9, 0):
        n, lab, st = parts(d > depth)
        old = np.zeros(n, bool)
        old[np.unique(lab[seeds > 0])] = True
        new = ~old & (st[:, cv2.CC_STAT_AREA] >= 4)
        new[0] = False
        ids = np.where(new, np.cumsum(new) + seeds.max(), 0)
        seeds = np.where(seeds > 0, seeds, ids[lab]).astype(np.int32)
        # each ground fills its own width before the next level, so that no
        # other comes in through a chink
        here = (old | new)[lab] & (lab > 0)
        relief = np.where(here, 0, 255).astype(np.uint8)
        seeds = np.where(here, cv2.watershed(cv2.merge([relief] * 3), seeds), 0)
        seeds = np.maximum(seeds, 0).astype(np.int32)
    nd = int(seeds.max())
    # the flat ground goes to the seed that reaches it first, a dark line to
    # the patch next to it
    lab = nearest(np.where(dry, seeds, 0))
    _, wlab, _ = parts(wet, 8)
    lab = np.where(wet, wlab + nd, lab)
    isw = np.arange(int(lab.max()) + 1) > nd
    for _ in range(4):
        a, b, _, strong, _, _ = borders(lab, soft, step)
        cn = np.maximum(np.bincount(lab.ravel()), 1)
        ta, tb = (np.bincount(lab.ravel(), tint[..., i].ravel()) / cn for i in (1, 2))
        apart = (np.hypot(ta[a] - ta[b], tb[a] - tb[b]) > 7) & (np.minimum(cn[a], cn[b]) > 60)
        big = cn > 300
        free = ~isw[a] & ~isw[b]
        # hatching and plain ground never join
        hs = np.bincount(lab.ravel(), hatch.ravel().astype(float)) / cn
        free &= ~((np.abs(hs[a] - hs[b]) > 0.6) & (np.minimum(cn[a], cn[b]) > 150))
        weak = free & (strong < np.where(apart, 0.2, 0.3)) & big[a] & big[b]
        root = np.arange(len(isw))      # a seed may have lost all its pixels

        def find(i, root=root):
            while root[i] != i:
                root[i] = root[root[i]]
                i = root[i]
            return i
        for i, j in zip(a[weak].tolist(), b[weak].tolist()):
            i, j = find(i), find(j)
            if i != j:
                root[max(i, j)] = min(i, j)
        # a small patch joins one larger neighbour only, the one with the weakest
        # border between them, so that it cannot tie two grounds together
        best = {}
        cost = np.where(free & (strong < np.where(apart, 0.2, 0.5)), strong, 9)
        for i, j, st in zip(a.tolist(), b.tolist(), cost.tolist()):
            for p, q in ((i, j), (j, i)):
                if st < 9 and not big[p] and (cn[q], q) > (cn[p], p) and st < best.get(p, (9,))[0]:
                    best[p] = (st, q)
        if not weak.any() and not best:
            break
        for p in sorted(best, key=lambda k: -cn[k]):
            root[p] = best[p][1]
        root = np.array([find(i) for i in range(len(root))])
        new = np.zeros(len(root), np.int32)
        uniq = np.unique(root[1:])
        new[uniq] = np.arange(1, len(uniq) + 1)
        lab = new[root][lab]
        keep = np.zeros(len(uniq) + 1, bool)
        keep[new[root[isw]]] = True
        isw = keep
    return soft, step, dark, lab.astype(np.int32), isw


class Patches:
    """The flat patches of a picture, with what can be measured on each."""

    def __init__(self, lab3):
        lab3, hatch = rub_out(lab3)
        self.lab3 = lab3
        self.soft, self.step, self.dark, lab, wet = patches(lab3, liquid(lab3), hatch)
        self.lab = lab
        n = self.n = len(wet)
        flat = lab.ravel()
        self.area = np.maximum(np.bincount(flat, minlength=n), 1).astype(float)
        edge = np.zeros((N, N), np.uint8)
        edge[:, 1:] |= lab[:, 1:] != lab[:, :-1]
        edge[1:, :] |= lab[1:, :] != lab[:-1, :]
        deep = far(edge == 0).ravel()
        self.half = np.zeros(n)                     # half the width, at the widest
        np.maximum.at(self.half, flat, deep)

        def mean(v, where):
            k = np.bincount(flat[where], minlength=n)
            return np.where(k > 0, np.bincount(flat[where], v.ravel()[where], n) / np.maximum(k, 1), np.nan)
        inner = (~self.dark).ravel()
        self.L, self.a, self.b = (np.where(np.isnan(m), mean(lab3[..., i], deep >= 0), m)
                                  for i, m in enumerate(mean(lab3[..., i], inner) for i in range(3)))
        self.rough = np.sqrt(np.maximum(mean(lab3[..., 0] ** 2, deep >= 0)
                                        - mean(lab3[..., 0], deep >= 0) ** 2, 0))
        self.hatched = mean(hatch.astype(np.float32), deep >= 0)
        # every wall throws a wide soft shadow on the bare paper outside it and
        # none on a floor: how dark a patch is at its foot, and how it clears up
        self.foot = mean(self.soft, (deep > 2.4) & (deep < 4.6))
        self.glow = np.nan_to_num(mean(self.soft, (deep > 7) & (deep < 12)) - self.foot)
        self.pairs = borders(lab, self.soft, self.step)
        a, b, cnt = self.pairs[:3]
        self.around = np.maximum(np.bincount(a, cnt, n) + np.bincount(b, cnt, n), 1)
        self.width = 2 * self.area / self.around
        self.name(wet)

    def touch(self, kinds):
        """Share of each patch's border that lies against patches so marked."""
        a, b, cnt = self.pairs[:3]
        return (np.bincount(a, cnt * kinds[b], self.n) + np.bincount(b, cnt * kinds[a], self.n)) / self.around

    def name(self, wet):
        rim = np.zeros(self.n, bool)
        for e in (self.lab[0], self.lab[-1], self.lab[:, 0], self.lab[:, -1]):
            rim[np.unique(e)] = True
        L, a, b = self.L - PAPER[0], self.a - PAPER[1], self.b - PAPER[2]
        toned = (np.abs(a) < 2.6) & (b > -8) & (b < 4) & (L < 3.5)
        papery = toned & (self.hatched < 0.3)
        stony = ((np.abs(self.L - STONE[0]) < 6.5) & (np.abs(self.a - STONE[1]) < 2.7)
                 & (np.abs(self.b - STONE[2]) < 5))
        stripy = (self.hatched > 0.4) & ((self.L < 73.5) | (self.L < 80) & (
            (self.b < 26) | (self.hatched > 0.8) & (self.b < 30.5)))
        kind = self.kind = np.full(self.n, FLOOR)
        kind[self.half < 2.6] = RING
        streaked = (self.hatched > 0.09) & (self.L < 68) & (self.b < 36) & (self.area > 300)
        steps = (self.rough > 9) & (self.L > 71) & (self.hatched < 0.3)
        brown = (self.L < 66.5) & (self.b < 31) & (self.a > 1) & (self.a < 8) & (self.area > 80)
        kind[stripy | stony & ~steps | streaked | brown] = ROCK
        hollow = (self.foot < 70.5) & (self.glow > 2) & (b < 1.5) & ((L < -5) | (self.half > 30))
        kind[papery & (rim | hollow)] = OUT
        kind[wet | (self.b < 21) & (self.L < 72) & (self.area > 150) & (self.hatched < 0.3)] = LIQUID
        kind[int(np.argmax(self.area * rim * papery))] = OUT
        # water always has a dark rim; a sea that frays out on the sheet is only
        # painted round the place
        i, j, cnt, strong = self.pairs[:4]
        out = np.where(kind[i] == OUT, j, np.where(kind[j] == OUT, i, 0))
        frayed = np.bincount(out, cnt * strong, self.n) < 0.1 * np.bincount(out, cnt, self.n)
        kind[frayed & (kind == LIQUID)] = OUT
        # the cream line drawn round all rock has the bare sheet on one side only
        shade = (kind == ROCK) & (self.hatched < 0.35) & (self.b > 28) & (self.half > 5)
        sheet = self.touch((kind == OUT) | shade)
        line = (self.width < 7.5) & ((self.half < 5.7) | (self.area > 100 * self.half ** 2))
        kind[toned & (self.L > 72) & line & (sheet > 0.26) & (sheet < 0.8) & (kind == FLOOR)] = ROCK


def settle(P):
    """Which patches are ground. The narrow ones (the steps of a flight, a line
    of the drawing) go with what lies along them, from neighbour to neighbour."""
    ground = (P.kind == FLOOR) | (P.kind == LIQUID)
    known = (P.kind != RING) & (P.area > 60) | (P.kind == LIQUID)
    # a cream line with the bare sheet along one side runs round the place
    known |= (P.kind == RING) & (P.touch(P.kind == OUT) > 0.35)
    for _ in range(40):
        g, o = P.touch(ground & known), P.touch(~ground & known)
        new = ~known & (g + o > 0.35)
        if not new.any():
            break
        ground[new] = g[new] > 0.45 * (g + o)[new]
        known |= new
    return ground & known


def unlit(drawn, bare, light):
    """The parts of the mask that throw no shadow on the bare sheet: small maps
    in the corner, arrows, the frayed edge of an open sea. No wall is round them."""
    n, c, st = parts(drawn, 8)
    near = cv2.dilate(c.astype(np.float32), disc(5)).astype(np.int32) * bare
    near[cv2.dilate(drawn.astype(np.uint8), disc(2)) > 0] = 0
    k = np.bincount(near.ravel(), minlength=n)
    tone = np.bincount(near.ravel(), light.ravel(), n) / np.maximum(k, 1)
    none = (tone > 76) & (k > 0.3 * np.sqrt(st[:, 4]))
    none[0] = False
    return none[c]


def doors(g, full):
    """The chinks between two rooms that the dark of the door posts has closed."""
    n, c, st = parts(g, 4)
    room = (g & (st[:, 4] > 90)[c]).astype(np.uint8)
    chink = cv2.morphologyEx(room, cv2.MORPH_CLOSE, disc(DOOR)) > 0
    chink &= full & ~g
    k, d, _ = parts(chink, 4)
    near = cv2.dilate(np.where(room > 0, c, 0).astype(np.float32), np.ones((3, 3), np.uint8)).astype(np.int64)
    at = chink & (near > 0)
    meet = np.unique(d.astype(np.int64)[at] * n + near[at])
    return (np.bincount(meet // n, minlength=k) > 1)[d] & chink


def passages(slim, g, inland):
    """Those of the slim pieces left out that lead from one ground to another, or
    through the rock from one place of it to another."""
    n, c, st = parts(slim, 8)
    m, rooms, _ = parts(g, 4)
    near = cv2.dilate(rooms.astype(np.float32), np.ones((3, 3), np.uint8)).astype(np.int64)
    meet = np.unique(c.astype(np.int64)[slim & (near > 0)] * m + near[slim & (near > 0)])
    ends, at, _ = parts(cv2.dilate((slim & (near > 0)).astype(np.uint8), disc(6)) > 0)
    places = np.unique(c.astype(np.int64)[slim & (near > 0)] * ends + at[slim & (near > 0)])
    inner = np.bincount(c.ravel(), (inland & slim).ravel(), n) > 0.7 * st[:, 4]
    keep = ((np.bincount(meet // m, minlength=n) > 1)
            | inner & (np.bincount(places // ends, minlength=n) > 1) & (st[:, 4] > 80))
    return keep[c] & slim


def ground(P):
    """(mask of the ground, mask of the water and lava in it)."""
    kind = P.kind[P.lab]
    for k in (kind == LIQUID, kind != OUT):
        kind[unlit(k, kind == OUT, P.soft)] = OUT
    wet = blur((kind == LIQUID).astype(np.float32), 2) > 0.5
    g = full = settle(P)[P.lab] & (kind != OUT)
    # the dark line along a wall belongs to the wall
    can = (P.dark & ~wet & (P.lab3[..., 2] < 40)).astype(np.uint8)
    grow = (~g).astype(np.uint8)
    for _ in range(4):
        grow = cv2.dilate(grow, np.ones((3, 3), np.uint8)) & (can | grow)
    g = g & (grow == 0)
    g |= doors(g, full)
    whole = g.copy()
    # the cream line round a wall is no ground: a strip with rock on one side and
    # the bare sheet on the other
    core = far(g) > 4.2
    slim = g & (far(~core) > 4.6)
    to = [np.minimum(far(kind != k), 2 * N) for k in (OUT, ROCK)]    # far() is endless where there is none
    g &= ~(slim & (to[0] < 6) & (to[0] + to[1] < 10))
    # nor is a thread of 5 px
    core = far(g) > 2.6
    g &= (far(~core) < 4.2) | wet
    n, c, st = parts(g, 4)
    wide = np.zeros(n)
    np.maximum.at(wide, c.ravel(), far(g).ravel())
    along = np.bincount(c.ravel(), np.pad(np.zeros((N - 28, N - 28)), 14, constant_values=1).ravel())
    g &= ~((st[:, 4] < 450) | (wide < 4.5) | (along > 0.7 * st[:, 4]))[c]
    g |= passages(whole & ~g, g, to[0] > 6)
    # the last stair steps and burrs of a pixel go, and so do the holes too small
    # for a pillar and the dark lines drawn on a floor (a rail, the edge of a step)
    g = cv2.medianBlur(g.astype(np.uint8), 5) > 0
    n, c, st = parts(~g, 8)
    thick = np.zeros(n)
    np.maximum.at(thick, c.ravel(), far(~g).ravel())
    hole = (st[:, 4] < 110) | (thick < 2.8) | (thick < 5.6) & (st[:, 2:4].max(1) > 16)
    hole[0] = False
    g |= hole[c]
    g[:3] = g[-3:] = g[:, :3] = g[:, -3:] = False
    return g, wet & g
