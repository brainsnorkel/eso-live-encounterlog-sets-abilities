"""From a mask of the ground to smooth thin lines. Helper of plan.py."""
from collections import defaultdict

import cv2
import numpy as np


def borders_of(labels, wanted):
    """The borders between the areas of a label picture as paths along the pixel
    corners: [(points, closed)]. wanted is the pair of labels, lower first."""
    link = defaultdict(list)
    lo, hi = wanted
    for dy, dx in ((1, 0), (0, 1)):
        a, b = labels[:labels.shape[0] - dy, :labels.shape[1] - dx], labels[dy:, dx:]
        ys, xs = np.nonzero((np.minimum(a, b) == lo) & (np.maximum(a, b) == hi))
        for y, x in zip(ys.tolist(), xs.tolist()):
            p, q = ((x, y + 1), (x + 1, y + 1)) if dy else ((x + 1, y), (x + 1, y + 1))
            link[p].append(q)
            link[q].append(p)
    out = []

    def walk(p):
        path = [p]
        while link[p]:
            q = link[p].pop()
            link[q].remove(p)
            path.append(q)
            p = q
        return path
    for p in [p for p in link if len(link[p]) % 2] + list(link):
        while link[p]:
            path = walk(p)
            out.append((np.array(path, np.float64), path[0] == path[-1]))
    return out


def blur_line(v, closed, sigma):
    r = max(1, int(3 * sigma))
    k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sigma ** 2))
    k /= k.sum()
    if closed:
        ring = v[:-1]
        pad = np.take(ring, np.arange(-r, len(ring) + r), axis=0, mode="wrap")
    else:     # mirrored through the end point, so that the ends stay
        m = len(v) - 1
        lo = 2 * v[0] - v[np.minimum(np.arange(r, 0, -1), m)]
        hi = 2 * v[-1] - v[np.maximum(m - np.arange(1, r + 1), 0)]
        pad = np.concatenate([lo, v, hi])
    out = np.stack([np.convolve(pad[:, i], k, "valid") for i in range(v.shape[1])], 1)
    return np.concatenate([out, out[:1]]) if closed else out


def snap(pts, closed, soft, reach=2.0):
    """Move a path onto the steepest step of the picture, to a part of a pixel:
    the stair steps go and straight walls come out straight."""
    p = blur_line(pts, closed, 1.6)
    t = np.gradient(p, axis=0)
    if closed:
        t[0] = t[-1] = p[1] - p[-2]
    t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-6)[:, None]
    nrm = np.stack([-t[:, 1], t[:, 0]], 1)
    o = np.arange(-reach - 0.5, reach + 0.51, 0.25)
    xy = (p[:, None, :] + o[None, :, None] * nrm[:, None, :] - 0.5).astype(np.float32)
    v = cv2.remap(soft, xy[..., 0], xy[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    mid = o[2:-2]
    w = (np.abs(v[:, 4:] - v[:, :-4]) * np.exp(-mid ** 2 / 2.88)) ** 4
    off = (w * mid).sum(1) / np.maximum(w.sum(1), 1e-6)
    return p + blur_line(off[:, None], closed, 1.5) * nrm


def thin(p, closed, eps=0.7):
    """As few points as keep the line within eps pixels of where it was."""
    def cut(q):
        return cv2.approxPolyDP(q.astype(np.float32).reshape(-1, 1, 2), eps, False).reshape(-1, 2)
    if not closed:
        return cut(p)
    i = int(np.argmax(((p - p.mean(0)) ** 2).sum(1)))
    q = np.concatenate([p[i:-1], p[:i + 1]])
    j = int(np.argmax(((q - q[0]) ** 2).sum(1)))
    return np.concatenate([cut(q[:j + 1]), cut(q[j:])[1:]])
