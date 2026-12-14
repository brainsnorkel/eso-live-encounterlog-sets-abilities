"""
The sheet of parchment the game draws its floor plans on, and how to take it
off a picture.

Every floor plan of the game lies on the same sheet, with the same stains,
folds and dark frame, only brighter or redder from one map to the next. The
sheet is the middle value of many plans (sheet_of), made from the client when
maps are traced: it is the game's art, so it is not kept in the repository.
Divided by it a picture loses the stains: bare paper gets one tone wherever it
is, and what is left was drawn. Should the game ever draw its plans on another
sheet, level() finds too little bare paper and gives the picture back as it
is, and sheet_plans.txt wants plans of the new kind.
"""

import warnings

import cv2
import numpy as np

N = 768                             # every picture is worked on at this size
TONE = np.array([0.56, 0.78, 0.89], np.float32)     # blue, green, red of bare paper after level()
TURN = 2 * np.pi * 0.0757           # of the rock's hatching, per pixel along x and along y


def fitted(img):
    """The picture at N x N."""
    size = img.shape[0]
    if size == N:
        return img
    return cv2.resize(img, (N, N), interpolation=cv2.INTER_AREA if size > N else cv2.INTER_CUBIC)


def sheet_of(plans):
    """The bare sheet, from many plans.

    It starts as the middle value of the plans at each place. That still shows
    what many of them have drawn in their middle, so four times over each plan
    is set against the sheet: what differs from it by more than a slow change
    of light was drawn, and the rest moves the sheet to its own middle value.
    The outer 10 px differ too much from plan to plan and repeat the row beside
    them. It is kept at a sixth of the size, where no drawn line shows.

    The turn through JPEG is the study's (#386), which kept its sheet so. It
    moves a tone by 1.6 of 255 on average, and without it 26 of the 2,477
    outlines moved by a tenth of their length or more. With it the sheet, and
    so every outline, is the study's."""
    plans = np.stack([fitted(p) for p in plans])
    sheet = np.median(plans, axis=0).astype(np.uint8).astype(np.float32)
    y, x = np.mgrid[-1:1:N * 1j, -1:1:N * 1j].astype(np.float32)
    slow = np.stack([np.ones_like(x), x, y, x * x, y * y, x * y], -1)
    some = (slice(None, None, 4),) * 2
    edge = np.ones((N // 4, N // 4), bool)
    edge[2:-2, 2:-2] = False
    for _ in range(4):
        moves = np.empty(plans.shape, np.float16)
        for i, plan in enumerate(plans):
            ratio = np.log((plan.astype(np.float32) + 2) / (sheet + 2))
            seen, base = ratio[some], slow[some]
            bare = ~edge & (np.abs(seen - np.median(ratio[:8].reshape(-1, 3), 0)).max(-1) < 0.1)
            for near in (0.06, 0.04, 0.03, 0.025):
                fit = np.linalg.lstsq(base[bare], seen[bare], rcond=None)[0]
                bare = np.abs(seen - base @ fit).max(-1) < near
                bare[:2] = bare[-2:] = False
            move = ratio - slow @ fit
            moves[i] = np.where((np.abs(move).max(-1) < 0.05)[..., None], move, np.nan)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)     # a place no plan leaves bare stays as it is
            for top in range(0, N, 32):
                rows = slice(top, top + 32)
                step = np.nan_to_num(np.nanmedian(moves[:, rows].astype(np.float32), 0))
                sheet[rows] = (sheet[rows] + 2) * np.exp(step) - 2
    inner = np.clip(np.arange(N), 10, N - 11)
    small = cv2.resize(sheet[inner][:, inner], (128, 128), interpolation=cv2.INTER_AREA).clip(0, 255).round()
    small = cv2.imencode(".jpg", small.astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 90])[1]
    small = cv2.imdecode(small, cv2.IMREAD_COLOR).astype(np.float32)
    return cv2.resize(small, (N, N), interpolation=cv2.INTER_CUBIC)


def stripes(light, reach=5.0, way=1):
    """(strength, the stripes themselves) of the game's hatching in a lightness
    picture: lines at 45 degrees, 13.2 px apart along x and along y. With way
    -1 the same for the other diagonal, where the game draws none."""
    y, x = np.mgrid[:N, :N].astype(np.float32)
    turn = TURN * (x + way * y)
    c, s = np.cos(turn), np.sin(turn)
    fine = np.clip(light - cv2.GaussianBlur(light, (0, 0), 5), -9, 9)
    a, b = cv2.GaussianBlur(fine * c, (0, 0), reach), cv2.GaussianBlur(fine * s, (0, 0), reach)
    return 2 * np.hypot(a, b), 2 * (a * c + b * s)


def is_plan(img, sheet):
    """Does the N x N picture lie on the sheet: its rim darkens outwards, or has
    the sheet's stains. A painted landscape lies on another paper: over 167 maps
    the likeness of the two rims in red is 0.08 at most there, 0.35 at least here."""
    L = cv2.cvtColor(img.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0]
    inner, outer = (np.median(np.concatenate([L[d], L[-1 - d], L[:, d], L[:, -1 - d]])) for d in (24, 1))
    rim = np.ones((N, N), bool)
    rim[20:-20, 20:-20] = False
    red = cv2.GaussianBlur(img[..., 2].astype(np.float32), (0, 0), 2)
    return inner - outer > 4 or np.corrcoef(red[rim], sheet[..., 2][rim])[0, 1] > 0.2


def level(img, sheet):
    """The N x N picture as float BGR with the sheet's stains taken out."""
    ratio = np.log((img.astype(np.float32) + 2) / (sheet + 2))
    # how this picture's paper differs from the sheet: a slow change over the
    # picture and another depth of the dark frame, fitted to what looks like
    # bare paper, the choice made ever finer. Hatched rock is as even as paper
    # and often larger, so it is kept out.
    y, x = np.mgrid[-1:1:N * 1j, -1:1:N * 1j].astype(np.float32)
    rim = (1 - np.maximum(np.abs(x), np.abs(y))) * N / 2
    slow = np.stack([np.ones_like(x), x, y, x * x, y * y, x * y, np.exp(-rim / 8), np.exp(-rim / 25)], -1)
    some = (slice(8, -8, 4),) * 2
    seen, base = cv2.GaussianBlur(ratio, (0, 0), 2)[some], slow[some]
    light = 100 * ratio[..., 1]
    plain = (cv2.dilate(stripes(light)[0], np.ones((9, 9), np.uint8)) < 3)[some]
    bare = plain & (np.abs(seen - np.median(seen[plain & (rim[some] < 70)], 0)).max(-1) < 0.15)
    for near in (0.08, 0.05, 0.03, 0.03, 0.03):
        fit = np.linalg.lstsq(base[bare], seen[bare], rcond=None)[0]
        bare = plain & (np.abs(seen - base @ fit).max(-1) < near)
        if bare.mean() < 0.04:
            return img.astype(np.float32) / 255
    return np.exp(ratio - slow @ fit) * TONE
