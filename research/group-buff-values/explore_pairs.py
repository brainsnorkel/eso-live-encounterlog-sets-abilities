import json
import sys

import numpy as np

from pairs import classify, make_pairs
from watch import SRC_NAMES, TGT_NAMES

h = np.load(sys.argv[1] + ".npz")["hits"]
meta = json.load(open(sys.argv[1] + ".json", encoding="utf-8"))
for same_stats in (False, True):
    a, b = make_pairs(h, same_stats=same_stats)
    c = classify(a, b)
    print(f"\n=== same_stats={same_stats}: {len(a)} pairs; null {c['null'].sum()}")
    for label, dots in (("direct", False), ("ticks", True)):
        sel = c["null"] & ((a["kind"] >= 2) == dots)
        r = c["ratio"][sel]
        dev = np.abs(np.log(r))
        print(f"  null {label}: n={len(r)}  exact={np.mean(r == 1):.3f}  <0.1%={np.mean(dev < 0.001):.3f}"
              f"  <0.5%={np.mean(dev < 0.005):.3f}  <1%={np.mean(dev < 0.01):.3f}  <2%={np.mean(dev < 0.02):.3f}"
              f"  <5%={np.mean(dev < 0.05):.3f}  median={np.median(r):.4f}")
    t = c["trans"]
    rows = []
    for side in (1, 2):
        names = SRC_NAMES if side == 1 else TGT_NAMES
        for bit in sorted(set(t["bit"][t["side"] == side].tolist())):
            for crit in (0, 1):
                sel = (t["side"] == side) & (t["bit"] == bit) & ((t["a"]["kind"] % 2) == crit)
                r = t["ratio"][sel]
                if len(r) < 20:
                    continue
                q = np.percentile(r, [10, 25, 50, 75, 90])
                rows.append((("S " if side == 1 else "T ") + names[bit], "crit" if crit else "norm", len(r),
                             *q, np.mean(np.abs(np.log(r)) < 0.001)))
    for row in rows:
        print("  {:30s} {:4s} n={:5d}  p10={:.4f} p25={:.4f} med={:.4f} p75={:.4f} p90={:.4f}  unchanged={:.2f}".format(*row))
