"""How far from a counted flip must a hit be before its recorded effects can
be trusted? One-effect pairs of effects whose factor is known and the same
for everyone (Major and Minor Vulnerability) and of Major Breach, by the
distance from either hit to the nearest flip on either side."""
import numpy as np

from pairs_lib import fight_frame, load_pairs, meta

EDGES = [0, 1, 10, 30, 60, 100, 150, 250, 500, 1000, 10**9]
m = meta()
ff = fight_frame(m)
pr = load_pairs()
one = pr[pr.cls == 1]
print("one-effect pairs:", len(one), "; clear (every hit 30 ms or more from a flip, none with an effect put back):", int(one.clear.sum()))
null = pr[pr.cls == 0]
print("null pairs:", len(null), "; clear:", int(null.clear.sum()))
for name in ("Major Vulnerability", "Minor Vulnerability", "Major Breach", "Minor Breach", "Major Courage", "Minor Brittle"):
    d = one[one.name == name]
    if name == "Minor Brittle":
        d = d[d.crit == 1]
    print(f"\n{name}: {len(d)} pairs")
    print("   nearest flip (ms)        n    median   no change   within 1% of the clear median")
    ref = np.median(d.lr[d.near >= 500]) if (d.near >= 500).sum() > 50 else np.median(d.lr)
    for lo, hi in zip(EDGES[:-1], EDGES[1:]):
        g = d[(d.near >= lo) & (d.near < hi)]
        if len(g) < 20:
            continue
        lr = g.lr.to_numpy()
        print(f"   {lo:5d} - {hi if hi < 10**8 else 0:5d}       {len(g):7d}   {np.exp(np.median(lr)):.4f}     {np.mean(np.abs(lr) < 0.004):.3f}       {np.mean(np.abs(lr - ref) < 0.01):.3f}")
print("\nnull pairs (no followed real effect differs), by the nearest flip: share equal, within 1%")
for lo, hi in zip(EDGES[:-1], EDGES[1:]):
    g = null[(null.near >= lo) & (null.near < hi)]
    if len(g) < 20:
        continue
    lr = g.lr.to_numpy()
    print(f"   {lo:5d} - {hi if hi < 10**8 else 0:5d}       {len(g):8d}   equal {np.mean(lr == 0):.3f}   within 1% {np.mean(np.abs(lr) < 0.01):.3f}   within 5% {np.mean(np.abs(lr) < 0.05):.3f}")
