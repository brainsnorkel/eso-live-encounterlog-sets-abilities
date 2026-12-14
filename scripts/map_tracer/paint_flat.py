"""The painting without its texture, for paint.py."""
import cv2
import numpy as np

from map_tracer.paint_lib import ridge

# Lightness counts least: relief, hatching and cast shadows live in it, while
# stone, ground and water differ in hue.
WEIGH = np.float32([0.35, 1.0, 0.7])


def rof(x, g, rounds):
    """Total-variation flattening (Rudin, Osher, Fatemi) of the channels
    together, with a strength *g* of its own per pixel: what is left are areas
    of one colour with sharp edges. Solved on the dual with Nesterov's steps."""
    p = np.zeros((2,) + x.shape, np.float32)
    q = p.copy()
    t, tau = 1.0, 0.125

    def back(q):
        u = x.copy()
        u[:, :, :-1] += q[0, :, :, :-1]
        u[:, :, 1:] -= q[0, :, :, :-1]
        u[:, :-1] += q[1, :, :-1]
        u[:, 1:] -= q[1, :, :-1]
        return u

    for _ in range(rounds):
        u = back(q)
        q[0, :, :, :-1] += tau * (u[:, :, 1:] - u[:, :, :-1])
        q[1, :, :-1] += tau * (u[:, 1:] - u[:, :-1])
        q /= np.maximum(np.sqrt(np.einsum("ijkl,ijkl->kl", q, q)) / g, 1)
        before, t = t, (1 + np.sqrt(1 + 4 * t * t)) / 2
        p, q = q, q + np.float32((before - 1) / t) * (q - p)
    return back(p)


def flatten(lab, strength=6.0, rounds=40):
    """(the flattened picture, the strength of its dark lines). The painter's
    ink lines are first filled from both sides, so that they tint neither
    area, and the flattening is weak across them, so that it stops there. It
    runs at half size, which keeps it at a fifth of a second."""
    ink = ridge(lab[..., 0], 1.3)
    dark = np.clip(ink, 0, None)
    hold = 1 / (1 + (dark / 2.5) ** 2)
    w = 1 / (1 + (dark / 2.0) ** 4) + 0.02
    x = cv2.GaussianBlur(lab * w[..., None], (0, 0), 1.6) / cv2.GaussianBlur(w, (0, 0), 1.6)[..., None]
    half = cv2.resize(x, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA) * WEIGH
    hold = cv2.resize(cv2.erode(hold, np.ones((2, 2), np.uint8)), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    u = rof(np.ascontiguousarray(half.transpose(2, 0, 1)), hold * strength + 1e-3, rounds).transpose(1, 2, 0) / WEIGH
    return cv2.resize(np.ascontiguousarray(u), lab.shape[1::-1], interpolation=cv2.INTER_LINEAR), ink
