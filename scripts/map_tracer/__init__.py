"""
The walls of a game map as lines, traced from its picture (issue #416).

    kind, lines = trace(img, sheet)

The client draws its maps in two ways, and each has a tracer of its own:
floor plans, inked on parchment (plan.py), and landscapes painted from above
(paint.py). kind_of() tells them apart.

What a line is. On a plan, the edge of the ground one can stand on. On a
painted map, walls, buildings and shores. Roads, steps and where one floor
meets another are left out (#386, decision 4).

How good it is (#386). Two AI judges compared methods side by side on maps
that had been kept away from all tuning. Of 40 plans they called 80 and 82%
good and would have corrected 20%; of 37 painted maps, 59 and 62% and 41 to
46%. They would rather have the outline than nothing on 89 to 95% of both.
They saw the steps, roads and inner edges too, which are no longer drawn.

The sorting rule was checked by eye on the 1,365 of the client's 2,477 maps
where it was in any doubt: about nine came out on the wrong side.
extract_map_outlines.SORTED has those known by name.

Needs numpy and OpenCV (requirements-maps.txt), which the app does not ship.
The same versions give the same lines, byte for byte; others may not.
"""

import cv2
import numpy as np

from map_tracer import paint, plan
from map_tracer.parchment import fitted, is_plan, stripes

PLAN, PAINTED = "plan", "painted"
HATCHED = 0.14      # share of the map; painted maps reach 0.13, by the grain of their paint
# Share of dark ground, asked of maps on the parchment with little hatching. Over
# the client painted ones have 8.4% at least and plans 8.0% at most, but for two of
# those in SORTED: a narrow gap
DARK = 0.08


def kind_of(img, sheet):
    """PLAN or PAINTED. A plan's rock is hatched, always along the same
    diagonal and at the same spacing, and nothing else on a map is. Where
    there is little hatching a map is painted if it has much dark ground or
    does not lie on the plans' parchment."""
    small = fitted(img)
    light = cv2.cvtColor(small.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0]
    hatched = (stripes(light)[0] > 2).mean() - (stripes(light, way=-1)[0] > 2).mean()
    if hatched > HATCHED:
        return PLAN
    whole = cv2.cvtColor(img.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0]
    soft = cv2.GaussianBlur(cv2.resize(whole, (384, 384), interpolation=cv2.INTER_AREA), (0, 0), 3)
    return PAINTED if (soft < 58).mean() > DARK or not is_plan(small, sheet) else PLAN


def trace(img, sheet, kind=None):
    """(the map's kind, its walls as [points Nx2 in pixels of the picture]),
    from the stitched BGR picture. *kind* settles what kind_of would guess."""
    kind = kind or kind_of(img, sheet)
    return kind, plan.walls(img, sheet) if kind == PLAN else paint.walls(img)
