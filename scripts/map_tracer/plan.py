"""
The walls of a floor plan: the edge of the ground one can stand on.

Every floor plan lies on the same sheet of parchment. parchment.py takes that
sheet out of the picture, plan_ground.py finds the ground, plan_lines.py makes
smooth lines of its edge. All work is done on a picture 768 px wide; a larger
map is traced at that size and scaled back.
"""

import cv2
import numpy as np

from map_tracer.parchment import N, fitted, level
from map_tracer.plan_ground import Patches, ground
from map_tracer.plan_lines import borders_of, snap, thin


def walls(img, sheet):
    """The edge of the ground: [points Nx2 in pixels of the picture]."""
    patches = Patches(cv2.cvtColor(level(fitted(img), sheet), cv2.COLOR_BGR2LAB))
    stand, _ = ground(patches)
    return [thin(snap(p, closed, patches.soft), closed) * (img.shape[0] / N)
            for p, closed in borders_of(stand.astype(np.int32), (0, 1))]
