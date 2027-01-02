"""How far the gained and the faded pairs' medians stand from their middle, as a share of the effect's size: large groups, clear pairs."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from pairs_lib import fight_frame, load_pairs, meta
ff = fight_frame(meta()); df = load_pairs(); df["sizec"] = ff.sizec.to_numpy()[df.gf]
d = df[df.clear & (df.sizec == 2) & (df.cls == 1)]
r = []
for n, g in d.groupby("name"):
    a, b = g[g.gained].lr, g[~g.gained].lr
    if len(a) < 200 or len(b) < 200: continue
    x, y = a.median(), b.median(); mid = (x + y) / 2
    if mid < .008: continue
    r.append((mid, n, len(a), len(b), x, y, (x - y) / 2 / mid))
for mid, n, la, lb, x, y, s in sorted(r, reverse=True): print(f"{n:34s} gained {la:6d} x{np.exp(x):.4f}  faded {lb:6d} x{np.exp(y):.4f}  +/-{100*s:5.1f}%  share gained {la/(la+lb):.2f}")
for lo, hi in ((.04, 9), (.02, .04), (0, .02)):
    s = [abs(q[6]) for q in r if lo <= q[0] < hi]; print(f"size {lo}-{hi}: {len(s)} effects, median +/-{100*np.median(s):.0f}%, largest +/-{100*max(s):.0f}%")
