"""
A map's picture as a flat grey one, which the app lays under the walls.

Design: flat grey maps (issue #438). The walls alone left out what a player
knows a room by: its platforms, steps, paths and water, and the rock round
it. So the maps where groups fight also have a picture, the game's own with
its colour, its paper and its fine detail taken away:

1. The paper gets one tone, PAPER, whatever its stains. On a floor plan the
   parchment is divided out (parchment.level) and the rock's hatching rubbed
   off (plan_ground.rub_out). A painted map's paper is the middle tone of its
   rim. What is within EVEN of the paper is paper.
2. The ground is smoothed within its edges (a bilateral filter), and what is
   darker or lighter than the paper is brought into the room left on that
   side of it: rock is dark grey, a floor is light.
3. What the smoothing took of the size of a step or a ring, 1 to 7 pixels of
   the art, is added back (DETAIL). Without it the stage of Opulent Ordeal
   had no ring and Exarchanic Yaseyla's room no steps. Grain finer than that
   stays out.
4. The rim fades into the paper, so that a view past the map's edge shows no
   frame.

It is kept at SIZE and as WebP at QUALITY, 6 KB a map. A boss's room can be 30
pixels wide in the art itself, so a larger picture shows little more there.
The app gives the greys their colours (gui/positions_shade.py), so one file
serves both themes.
"""

import io

import cv2
import numpy as np
from PIL import Image

from map_outlines import SHADE_PAPER
from map_tracer.parchment import N, fitted, level
from map_tracer.plan_ground import PAPER as SHEET
from map_tracer.plan_ground import rub_out

SIZE, QUALITY = 448, 5
PAPER = SHADE_PAPER / 255
EVEN = 2.5              # of 100 of lightness: as good as paper
ROCK = 17.0             # below the paper, the darkest grey of a plan
DEPTH = 17.0            # and the least range below it on a painted map
LIGHT = 9.0             # above the paper, the lightest grey
FLAT = 0.8              # of the room below the paper; the rest is left for the detail
DETAIL = 1 / 26
FADE = 14               # px of the rim


def _lab(bgr):
    return cv2.cvtColor(bgr.astype(np.float32), cv2.COLOR_BGR2LAB)


def _tones(img, sheet, plan):
    """(lightness at N x N, the paper's, the range below it)"""
    small = fitted(img)
    if plan:
        return rub_out(_lab(level(small, sheet).clip(0, 1.2)))[0][..., 0], SHEET[0], ROCK
    light = _lab(small.astype(np.float32) / 255)[..., 0]
    rim = np.concatenate([light[8:40], light[-40:-8], light[:, 8:40].T, light[:, -40:-8].T])
    paper = float(np.median(rim))
    return light, paper, max(paper - float(np.percentile(light, 2)), DEPTH)


def grey(img, sheet, plan):
    """The N x N picture, 0 (darkest) to 1, the paper at PAPER."""
    light, paper, below = _tones(img, sheet, plan)
    ground = light
    for _ in range(2):
        ground = cv2.bilateralFilter(ground, 9, 9, 4)
    off = ground - paper
    off = np.sign(off) * np.maximum(np.abs(off) - EVEN, 0)
    tone = np.clip(np.where(off < 0, PAPER + FLAT * off * PAPER / below, PAPER + off * (1 - PAPER) / LIGHT), 0, 1)
    near = cv2.GaussianBlur(light, (0, 0), 1.1)
    fine = near - cv2.GaussianBlur(near, (0, 0), 7)
    tone = tone + DETAIL * np.sign(fine) * (np.abs(fine) - 1).clip(0, 12)
    y, x = np.mgrid[:N, :N]
    rim = np.minimum(np.minimum(x, N - 1 - x), np.minimum(y, N - 1 - y))
    return PAPER + (np.clip(tone, 0, 1) - PAPER) * np.clip(rim / FADE, 0, 1)


def shade(img, sheet, plan) -> bytes:
    """The file the app ships for the stitched BGR picture."""
    small = cv2.resize(grey(img, sheet, plan).astype(np.float32), (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    out = io.BytesIO()
    Image.fromarray(np.rint(small * 255).astype(np.uint8)).save(out, "WEBP", quality=QUALITY, method=6)
    return out.getvalue()


def opened(data: bytes):
    """The file's greys again, for the sheets of pictures."""
    return np.asarray(Image.open(io.BytesIO(data)).convert("L"))
