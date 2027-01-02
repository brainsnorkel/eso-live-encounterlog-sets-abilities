"""Which constant K fits the Resolve pairs on players: damage taken is
multiplied by 1 - min(R, K/2) / K for a player with R resistance. Each
player's R is fitted per K (least absolute deviation of the log factor, as
armour_model.py does for monsters); the total misfit says which K fits.
Pairs: Major or Minor Resolve flipped, the other standing or not, damage
types that resistance reads (cold left out: one trial mechanic, Frigid Cold,
ignores it)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from incoming import DTYPES, TGT_BIT  # noqa: E402

one = pd.read_pickle(os.path.join(os.path.dirname(os.path.abspath(__file__)), "inc_one.pkl"))
P = one[(one.side == "player") & one.name.isin(["Major Resolve", "Minor Resolve"])]
res = [DTYPES.index(x) for x in (b"PHYSICAL", b"MAGIC", b"FIRE", b"SHOCK", b"POISON", b"DISEASE")]
P = P[P.dt.isin(res) & (P.F > 0.5) & (P.F < 1.5)].copy()
tb = P.tb.to_numpy(np.uint32)
P["S_o"] = np.where(P.name == "Major Resolve",
                    2974 * ((tb >> TGT_BIT["Minor Resolve"]) & 1), 5948 * ((tb >> TGT_BIT["Major Resolve"]) & 1))
P["a"] = np.where(P.name == "Major Resolve", 5948, 2974)
P["lr"] = np.log(P.F)
P["person"] = P.log.astype(str) + ":" + P.tgt.astype(str)
R_GRID = np.arange(0, 40001, 100.0)


def model(R, S_o, a, K):
    r0 = np.minimum(R + S_o, K / 2)
    r1 = np.minimum(R + S_o + a, K / 2)
    return np.log((K - r1) / (K - r0))


for min_pairs in (6, 10):
    rows = []
    for K in (44000, 50000, 55000, 60000, 63000, 66000, 69000, 72000, 80000):
        total, n, people, fitted = 0.0, 0, 0, []
        for _, g in P.groupby("person"):
            if len(g) < min_pairs or g.S_o.nunique() < 1:
                continue
            pred = model(R_GRID[None, :], g.S_o.to_numpy()[:, None], g.a.to_numpy()[:, None], K)
            loss = np.abs(g.lr.to_numpy()[:, None] - pred).sum(axis=0)
            j = int(np.argmin(loss))
            total += loss[j]
            n += len(g)
            people += 1
            fitted.append(R_GRID[j])
        rows.append((K, total, n, people, np.median(fitted)))
    best = min(r[1] for r in rows)
    print(f"players with {min_pairs}+ Resolve pairs")
    for K, total, n, people, med in rows:
        print(f"  K={K:6d}  misfit {total:8.3f}  (+{total - best:6.3f})  pairs {n}  players {people}  median fitted R {med:,.0f}")
