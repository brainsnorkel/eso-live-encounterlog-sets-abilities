"""Armour debuff pairs by the sum of the other armour debuffs standing:
how many show no change (the player was over the cap without it), and what
the model with the player's fitted penetration predicts for the same pairs.
Usage: armour_buckets.py "Minor Breach" ["Major Breach" ...]"""
import os
import sys

import numpy as np
import pandas as pd

from armour_model import R, model_logr
from pairs_lib import fight_frame, load_pairs, meta
from uplift import ARMOUR, ARMOUR_EDGES, SRC_ARMOUR, armour_sum

HERE = os.path.dirname(os.path.abspath(__file__))
K = 50000.0

m = meta()
ff = fight_frame(m)
person_keys = np.array([p["key"] for p in m["players"]])
uniq, person_of_gs = np.unique(person_keys, return_inverse=True)
pp = pd.read_pickle(os.path.join(HERE, "out", "own_pen.pkl"))
pr = load_pairs()
pr = pr[(pr.cls == 1) & pr.clear & pr.name.isin([*ARMOUR, *SRC_ARMOUR])].merge(ff[["gf", "sizec", "difficulty", "start"]], on="gf", how="left")
pr = pr[pr.difficulty != "NONE"]
pr["person"] = person_of_gs[pr.gs.to_numpy()]
pr["S_o"] = armour_sum(pr.t_other.to_numpy().astype(np.uint64), pr.s_other.to_numpy().astype(np.uint64))
pr["a"] = pr.name.map({**ARMOUR, **SRC_ARMOUR}).astype(float)
pr["P"] = pp.reindex(pr.person).to_numpy()
pr["pred"] = model_logr(pr.P.to_numpy(), pr.S_o.to_numpy(), pr.a.to_numpy(), K)
for name in sys.argv[1:]:
    for size, label in ((2, "large"), (1, "small")):
        d = pr[(pr.name == name) & (pr.sizec == size)]
        print(f"\n{name}, {label} groups: {len(d)} pairs")
        print("  others standing     n   boss  gained  no-change  median   mean(w)  model-median  model-mean  people")
        for b in range(len(ARMOUR_EDGES) - 1):
            g = d[(d.S_o >= ARMOUR_EDGES[b]) & (d.S_o < ARMOUR_EDGES[b + 1])]
            if len(g) < 30:
                continue
            lr = g.lr.to_numpy()
            lo, hi = np.percentile(lr, [5, 95])
            gm = g[g.P.notna()]
            print(f"  {int(ARMOUR_EDGES[b]):6d}+        {len(g):6d}  {g.boss.mean():.2f}   {g.gained.mean():.2f}    {np.mean(np.abs(lr) < 0.004):.2f}     "
                  f"{np.exp(np.median(lr)):.4f}  {np.exp(np.clip(lr, lo, hi).mean()):.4f}   "
                  f"{np.exp(gm.pred.median()):.4f}       {np.exp(gm.pred.mean()):.4f}     {g.person.nunique()}")
