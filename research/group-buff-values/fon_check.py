"""Do status effects on the target move hits (the Force of Nature star: 660
penetration per status effect)? Per person: the median factor over pairs in
which one status effect flipped, split by how much armour debuff stood."""
import numpy as np
import pandas as pd

from pairs_lib import STATUS, fight_frame, load_pairs, meta
from uplift import ARMOUR, bit
from watch import TGT_BITS

m = meta()
ff = fight_frame(m)
person_keys = np.array([p["key"] for p in m["players"]])
uniq, person_of_gs = np.unique(person_keys, return_inverse=True)
pr = load_pairs()
pr = pr[(pr.cls == 1) & pr.clear & pr.name.isin(STATUS)].merge(ff[["gf", "sizec", "difficulty"]], on="gf", how="left")
pr = pr[(pr.difficulty != "NONE") & (pr.lr > -0.05) & (pr.lr < 0.08)]
pr["person"] = person_of_gs[pr.gs.to_numpy()]
tm = pr.t_other.to_numpy().astype(np.uint64)
S = np.zeros(len(pr))
for n_, v in ARMOUR.items():
    S += v * bit(tm, TGT_BITS, n_)
pr["S"] = S
print(len(pr), "status pairs")
for lo, hi in ((0, 3000), (3000, 9000), (9000, 99999)):
    d = pr[(pr.S >= lo) & (pr.S < hi) & (pr.sizec == 2)]
    g = d.groupby("person").lr.agg(["median", "size"])
    g = g[g["size"] >= 20]
    f = np.exp(g["median"])
    print(f"armour debuffs standing {lo}-{hi}: {len(d)} pairs; pooled median {np.exp(d.lr.median()):.4f}, mean {np.exp(d.lr.mean()):.4f};"
          f" {len(g)} people with 20+ pairs: share with median factor >= 1.008: {(f >= 1.008).mean():.1%};"
          f" p50 {f.median():.4f} p75 {f.quantile(.75):.4f} p90 {f.quantile(.9):.4f}")
    counts, edges = np.histogram(np.exp(d.lr), bins=np.arange(0.985, 1.03, 0.0025))
    print("   ", " ".join(f"{e:.4f}:{c}" for c, e in zip(counts, edges[:-1])))
