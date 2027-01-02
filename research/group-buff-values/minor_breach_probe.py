"""Why do a third of Minor Breach flips on trial bosses change nothing?
Splits the Minor Breach pairs (large groups, 8,000-11,000 of other armour
debuffs standing) by what else stood on the target, and looks at pairs in
which only a status effect flipped, by whether Minor Breach stood."""
import numpy as np
import pandas as pd

from pairs_lib import STATUS, fight_frame, load_pairs, meta
from uplift import ARMOUR, bit
from watch import TGT_BITS, TGT_NAMES

m = meta()
ff = fight_frame(m)
pr = load_pairs()
pr = pr[(pr.cls == 1) & pr.clear].merge(ff[["gf", "sizec", "difficulty", "zone"]], on="gf", how="left")
pr = pr[pr.difficulty != "NONE"]
tm = pr.t_other.to_numpy().astype(np.uint64)
S = np.zeros(len(pr))
for n_, v in ARMOUR.items():
    S += v * bit(tm, TGT_BITS, n_)
pr["S_o"] = S
for n_ in STATUS + list(ARMOUR):
    pr["has_" + n_] = bit(tm, TGT_BITS, n_)
pr["nstatus"] = sum(pr["has_" + n_].astype(int) for n_ in STATUS)
pr["nochange"] = pr.lr.abs() < 0.004


def show(d, by, label):
    g = d.groupby(by).agg(n=("lr", "size"), nochange=("nochange", "mean"), median=("lr", lambda s: float(np.exp(s.median()))),
                          gained=("gained", "mean"), boss=("boss", "mean"), logs=("log", "nunique"))
    print(f"\n-- {label} --")
    print(g.to_string(float_format=lambda x: f"{x:.3f}"))


d = pr[(pr.name == "Minor Breach") & (pr.sizec == 2) & (pr.S_o >= 8000) & (pr.S_o < 11000)]
print(len(d), "Minor Breach pairs, large groups, 8,000-11,000 of other armour debuffs standing")
show(d, "has_Sundered", "by Sundered standing in both hits")
show(d, "nstatus", "by number of status effects standing")
show(d, "gained", "by gained / faded")
show(d, "boss", "by boss")
show(d, "tick", "by tick")
for n_ in ARMOUR:
    if n_ != "Minor Breach" and d["has_" + n_].any():
        show(d, "has_" + n_, "by " + n_ + " standing")
z = d.groupby("zone").agg(n=("lr", "size"), nochange=("nochange", "mean"), logs=("log", "nunique")).sort_values("n", ascending=False)
print("\n-- by zone --")
print(z.head(15).to_string(float_format=lambda x: f"{x:.3f}"))
lg = d.groupby("log").agg(n=("lr", "size"), nochange=("nochange", "mean")).sort_values("n", ascending=False)
print("\n-- logs: ", len(lg), "; top 10 hold", int(lg.n.head(10).sum()), "of", len(d), "pairs --")
print(lg.head(10).to_string(float_format=lambda x: f"{x:.3f}"))

print("\n\n== pairs in which only one status effect flipped (large groups) ==")
s = pr[pr.name.isin(STATUS) & (pr.sizec == 2)]
for n_ in STATUS:
    dd = s[s.name == n_]
    if len(dd) < 50:
        continue
    for mb in (False, True):
        g = dd[dd["has_Minor Breach"] == mb]
        if len(g) < 30:
            continue
        lo = g[g.S_o < 9000]
        print(f"  {n_:13s} Minor Breach standing={mb!s:5s} n={len(g):6d} median {np.exp(g.lr.median()):.4f} mean {np.exp(g.lr.mean()):.4f} "
              f"share>=1.02: {(g.lr > 0.02).mean():.3f}   (other armour < 9000: n={len(lo)}, median {np.exp(lo.lr.median()) if len(lo) else float('nan'):.4f}, share>=1.02 {(lo.lr > 0.02).mean() if len(lo) else float('nan'):.3f})")
