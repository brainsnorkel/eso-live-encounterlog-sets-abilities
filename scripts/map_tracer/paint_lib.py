"""Helpers of paint.py: sub-pixel ridges, skeleton graphs,
sub-pixel level contours and curve simplification. numpy and cv2 only."""
import cv2
import numpy as np

_K8 = np.array([[1, 2, 4], [128, 0, 8], [64, 32, 16]], np.float32)


def _thin_tables():
    """Zhang-Suen: for each of the 256 neighbourhoods, may the pixel go in
    sub-step 0 / 1."""
    out = np.zeros((2, 256), bool)
    for c in range(256):
        # bits clockwise from NW: NW N NE E SE S SW W
        nw, n, ne, e, se, s, sw, w = [(c >> i) & 1 for i in range(8)]
        ring = [n, ne, e, se, s, sw, w, nw]
        b = sum(ring)
        a = sum(ring[i] == 0 and ring[(i + 1) % 8] == 1 for i in range(8))
        if 2 <= b <= 6 and a == 1:
            out[0, c] = n * e * s == 0 and e * s * w == 0
            out[1, c] = n * e * w == 0 and n * s * w == 0
    return out


_THIN = _thin_tables()


def thin(mask: np.ndarray) -> np.ndarray:
    m = mask.astype(np.uint8).copy()
    m[0] = m[-1] = 0
    m[:, 0] = m[:, -1] = 0
    for _ in range(80):
        gone = 0
        for step in (0, 1):
            code = cv2.filter2D(m, cv2.CV_32F, _K8, borderType=cv2.BORDER_CONSTANT).astype(np.uint8)
            kill = (m > 0) & _THIN[step][code]
            gone += int(kill.sum())
            m[kill] = 0
        if not gone:
            break
    return m > 0


def sample(field: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """Bilinear values of *field* at x, y points."""
    p = np.ascontiguousarray(pts, np.float32).reshape(1, -1, 2)
    # remap takes rows of at most 32767 points
    out = [cv2.remap(field, p[:, i:i + 30000], None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[0]
           for i in range(0, p.shape[1], 30000)]
    return np.concatenate(out) if out else np.zeros(0, np.float32)


def gauss1(x: np.ndarray, sigma: float, closed: bool) -> np.ndarray:
    """Gaussian along a curve (N or Nx2). An open curve is mirrored through
    its end points, so the ends stay where they are; a closed one is given
    without its repeated point."""
    if sigma < 0.3 or len(x) < 3:
        return x
    r = max(1, round(3 * sigma))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    one = x.ndim == 1
    x = x.reshape(len(x), -1).astype(np.float64)
    n = len(x)
    i = np.arange(-r, n + r)
    if closed:
        pad = np.take(x, i, axis=0, mode="wrap")
    else:
        lo, hi = np.clip(-i, 0, n - 1), np.clip(2 * (n - 1) - i, 0, n - 1)
        pad = np.where((i < 0)[:, None], 2 * x[0] - x[lo],
                       np.where((i >= n)[:, None], 2 * x[-1] - x[hi], x[np.clip(i, 0, n - 1)]))
    out = cv2.filter2D(pad, -1, k[:, None], borderType=cv2.BORDER_REPLICATE)[r:-r]
    return out[:, 0] if one else out


def length(p: np.ndarray) -> float:
    return float(np.hypot(*np.diff(p, axis=0).T).sum()) if len(p) > 1 else 0.0


def is_closed(p: np.ndarray) -> bool:
    return len(p) > 4 and float(np.hypot(*(p[0] - p[-1]))) < 1e-3


def simplify(p: np.ndarray, eps: float) -> np.ndarray:
    """Douglas-Peucker; a closed line is cut at its two farthest points so
    that the start does not make a corner of its own."""
    p = p.astype(np.float32)
    if len(p) > 8 and is_closed(p):
        ring = p[:-1]
        a = int(np.argmax(((ring - ring.mean(axis=0)) ** 2).sum(axis=1)))
        ring = np.roll(ring, -a, axis=0)
        b = int(np.argmax(((ring - ring[0]) ** 2).sum(axis=1)))
        one = cv2.approxPolyDP(ring[:b + 1].reshape(-1, 1, 2), eps, False).reshape(-1, 2)
        two = cv2.approxPolyDP(np.concatenate([ring[b:], ring[:1]]).reshape(-1, 1, 2), eps, False).reshape(-1, 2)
        return np.concatenate([one, two[1:]])
    return cv2.approxPolyDP(p.reshape(-1, 1, 2), eps, False).reshape(-1, 2)


def ridge(lum: np.ndarray, sigma: float) -> np.ndarray:
    """Strength of dark lines: the larger eigenvalue of the Hessian of the
    blurred picture, sigma-normalised."""
    g = cv2.GaussianBlur(lum, (0, 0), sigma)
    kx = np.array([[-0.5, 0, 0.5]], np.float32)
    k2 = np.array([[1, -2, 1]], np.float32)
    xx, yy = cv2.filter2D(g, -1, k2), cv2.filter2D(g, -1, k2.T)
    xy = cv2.sepFilter2D(g, -1, kx, kx)
    return ((xx + yy) / 2 + np.sqrt(((xx - yy) / 2) ** 2 + xy ** 2)) * sigma * sigma


def graph(skel: np.ndarray):
    """The arcs of a one-pixel skeleton: [(points Nx2 as x, y, node at the
    start, node at the end)]; a junction's pixels are one node, -1 is a free
    end, and a loop without junction is a closed path with nodes (-2, -2)."""
    s = skel.astype(np.uint8).copy()
    s[0] = s[-1] = 0
    s[:, 0] = s[:, -1] = 0
    w = s.shape[1]
    ones = np.ones((3, 3), np.float32)
    deg = cv2.filter2D(s, cv2.CV_16S, ones, borderType=cv2.BORDER_CONSTANT) - 1
    junc = (s > 0) & (deg >= 3)
    nj, jlab = cv2.connectedComponents(junc.astype(np.uint8), connectivity=8)
    line = (s > 0) & ~junc
    ys, xs = np.nonzero(line)
    order = (ys * w + xs).tolist()
    todo = set(order)
    jl = jlab.ravel()
    steps = (-w, -1, 1, w, -w - 1, -w + 1, w - 1, w + 1)

    def near_junction(p, avoid=0):
        for d in steps:
            j = int(jl[p + d])
            if j and j != avoid:
                return j, p + d
        return 0, 0

    ld = cv2.filter2D(line.astype(np.uint8), cv2.CV_16S, ones, borderType=cv2.BORDER_CONSTANT).ravel() - 1
    arcs = []
    for loops in (False, True):
        for p in order:
            if p not in todo or (not loops and ld[p] > 1):
                continue
            todo.discard(p)
            path = [p]
            while True:
                for d in steps:
                    q = path[-1] + d
                    if q in todo:
                        todo.discard(q)
                        path.append(q)
                        break
                else:
                    break
            ja, qa = near_junction(path[0])
            jb, qb = near_junction(path[-1], ja if len(path) < 3 else 0)
            if ja:
                path = [qa] + path
            if jb:
                path = path + [qb]
            arr = np.array(path)
            pts = np.stack([arr % w, arr // w], axis=1).astype(np.float32)
            ends = [ja or -1, jb or -1]
            if ends == [-1, -1] and len(pts) > 6 and np.abs(pts[0] - pts[-1]).max() <= 1.5:
                pts = np.concatenate([pts, pts[:1]])
                ends = [-2, -2]
            arcs.append([pts, ends[0], ends[1]])
    centre = np.zeros((nj, 2), np.float32)
    if nj > 1:
        jy, jx = np.nonzero(junc)
        n = np.bincount(jlab[jy, jx], minlength=nj).clip(1)
        centre[:, 0] = np.bincount(jlab[jy, jx], jx, nj) / n
        centre[:, 1] = np.bincount(jlab[jy, jx], jy, nj) / n
    for arc in arcs:
        if arc[1] > 0:
            arc[0][0] = centre[arc[1]]
        if arc[2] > 0:
            arc[0][-1] = centre[arc[2]]
    return [tuple(a) for a in arcs]


def prune(arcs, short: float):
    """Arcs without the twigs: a short arc with one free end goes, the
    shortest first."""
    arcs = list(arcs)
    for _ in range(3):
        keep = [not ((a == -1) != (b == -1) and length(p) < short) for p, a, b in arcs]
        if all(keep):
            break
        arcs = [x for x, k in zip(arcs, keep) if k]
    return arcs


def join(arcs, limit: float = -0.5):
    """Lines made of arcs joined through the nodes they share, straightest
    pair first; at a node with only two arcs they always join."""
    ends = {}
    for i, (p, a, b) in enumerate(arcs):
        for node, e in ((a, 0), (b, 1)):
            if node > 0:
                ends.setdefault(node, []).append((i, e))

    def heading(i, e):
        p = arcs[i][0] if e == 0 else arcs[i][0][::-1]
        v = p[min(len(p) - 1, 7)] - p[0]
        return v / max(1e-6, float(np.hypot(*v)))

    mate = {}
    for node in sorted(ends):
        slots = ends[node]
        head = [heading(*s) for s in slots]
        pairs = sorted((float(np.dot(head[x], head[y])), x, y) for x in range(len(slots)) for y in range(x + 1, len(slots)))
        used = set()
        for c, x, y in pairs:
            if x in used or y in used or (len(slots) > 2 and c > limit):
                continue
            used |= {x, y}
            mate[slots[x]] = slots[y]
            mate[slots[y]] = slots[x]
    seen = set()
    out = []

    def walk(i, e):
        """Points from arc i entered at end e on to the line's end."""
        pts = []
        while i not in seen:
            seen.add(i)
            p = arcs[i][0] if e == 0 else arcs[i][0][::-1]
            pts.append(p if not pts else p[1:])
            nxt = mate.get((i, 1 - e))
            if nxt is None:
                return np.concatenate(pts), False
            i, e = nxt
        return np.concatenate(pts), True

    for loops in (False, True):
        for i in range(len(arcs)):
            if i in seen:
                continue
            for e in (0, 1):
                if (i, e) not in mate or loops:
                    p, ring = walk(i, e)
                    if ring and not is_closed(p):
                        p = np.concatenate([p, p[:1]])
                    out.append(p)
                    break
    return out


def contours(field: np.ndarray, mask: np.ndarray, level: float, min_len: int, seen: set):
    """The edge of *mask* as rings moved onto field == level (at most 1.5 px
    from the mask's own edge). An edge that *seen* already holds is left out;
    the others are added to it."""
    gx = cv2.Sobel(field, cv2.CV_32F, 1, 0, ksize=3) / 8
    gy = cv2.Sobel(field, cv2.CV_32F, 0, 1, ksize=3) / 8
    found, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in found:
        key = c.tobytes()
        if len(c) < min_len or key in seen:
            continue
        seen.add(key)
        base = c.reshape(-1, 2).astype(np.float32)
        p = base.copy()
        for _ in range(3):
            v, x, y = sample(field, p), sample(gx, p), sample(gy, p)
            m = np.maximum(x * x + y * y, 1e-2)
            step = np.stack([(level - v) * x / m, (level - v) * y / m], axis=1)
            d = p + step / np.maximum(1, np.hypot(step[:, 0], step[:, 1]))[:, None] - base
            p = base + d / np.maximum(1, np.hypot(d[:, 0], d[:, 1]) / 1.5)[:, None]
        out.append(p)
    return out


def runs(ok: np.ndarray, closed: bool):
    """Index arrays of the runs of True; on a ring a run may pass the start,
    and a full ring repeats its first index."""
    n = len(ok)
    if ok.all():
        return [np.arange(n + 1) % n if closed else np.arange(n)]
    if not ok.any():
        return []
    off = int(np.argmin(ok)) if closed else 0
    idx = (np.arange(n) + off) % n
    d = np.diff(np.concatenate([[0], ok[idx].astype(np.int8), [0]]))
    return [idx[a:b] for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0])]


def trim(p: np.ndarray) -> np.ndarray:
    """The line without its thorns: where it runs out and comes back to within
    3 px of itself inside 45 px of way, the detour is cut out. A ring shorter
    than two such detours is all detour and stays as it is."""
    ring = is_closed(p)
    if ring:
        if length(p) < 90:
            return p
        p = np.roll(p[:-1], len(p) // 2, axis=0)
    way = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    keep, i = [], 0
    while i < len(p):
        keep.append(i)
        j = np.arange(np.searchsorted(way, way[i] + 9), np.searchsorted(way, way[i] + 45))
        near = j[np.hypot(*(p[j] - p[i]).T) < 3] if len(j) else j
        i = int(near[-1]) if len(near) else i + 1
    q = p[keep]
    return np.concatenate([q, q[:1]]) if ring else q


def drop_small(mask: np.ndarray, area: float) -> np.ndarray:
    _, comp, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    keep = stats[:, cv2.CC_STAT_AREA] >= area
    keep[0] = False
    return keep[comp]


def disc(r: float) -> np.ndarray:
    r = max(1, round(r))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def opened(mask, r):
    return cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, disc(r)) > 0


def closed(mask, r):
    return cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, disc(r)) > 0


def grown(mask, r):
    return cv2.dilate(mask.astype(np.uint8), disc(r)) > 0


def inset(lab: np.ndarray) -> np.ndarray:
    """Where the small overview of the whole instance sits, in the top right
    corner and on a few maps the top left one. Empty on most maps."""
    out = _inset_right(lab)
    return out if out.any() else _inset_right(lab[:, ::-1])[:, ::-1]


def _inset_right(lab: np.ndarray) -> np.ndarray:
    """The overview is made of shapes in one flat khaki each (over 85% of
    their pixels lie within 2 of their median, against at most 52% of the
    khaki spots in the painting itself) and one cream shape among them."""
    out = np.zeros(lab.shape[:2], bool)
    part = np.ascontiguousarray(lab[:276, 476:])
    soft = cv2.blur(part, (5, 5))
    flat = cv2.blur(part[..., 0] ** 2, (5, 5)) - soft[..., 0] ** 2 < 1.2
    khaki = flat & (soft[..., 0] < 76) & (soft[..., 0] > 45) & (soft[..., 2] > 32) & (np.abs(soft[..., 1]) < 6)
    n, comp = cv2.connectedComponents(drop_small(khaki, 60).astype(np.uint8), connectivity=8)
    for k in range(1, n):
        own = part[comp == k]
        if (np.abs(own - np.median(own, axis=0)) < 2).all(axis=1).mean() < 0.7:
            comp[comp == k] = 0
    khaki, spots = comp > 0, khaki.sum()
    if khaki.sum() < max(1000, 0.6 * spots):
        return out
    cream = closed(flat & (soft[..., 0] > 84) & (soft[..., 2] > 28), 2)
    n, comp, stats, _ = cv2.connectedComponentsWithStats(cream.astype(np.uint8), connectivity=8)
    beside = np.zeros(n, bool)
    beside[np.unique(comp[grown(khaki, 30) & cream])] = True
    beside &= (stats[:, cv2.CC_STAT_AREA] > 60) & (stats[:, cv2.CC_STAT_AREA] < 4000)
    beside[0] = False
    out[:276, 476:] = grown(khaki | beside[comp], 9)
    return out
