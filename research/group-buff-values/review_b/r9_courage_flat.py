"""Review B, test 9: the abilities on which Major Courage shows no effect in pairs:
ticks or direct hits? Do the same abilities respond to Major Slayer / Major Breach?"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np, pandas as pd
from pairs_lib import fight_frame, load_pairs
ff = fight_frame()
pr = load_pairs()
pr = pr[(pr.cls == 1) & pr.clear].merge(ff[["gf", "sizec"]], on="gf")
pr = pr[pr.sizec == 2]
def per(name):
    d = pr[pr.name == name]
    g = d.groupby("aid").agg(med=("lr", "median"), n=("lr", "size"), tick=("tick", "mean"), gap=("gap", "median"))
    return g[g.n >= 20]
c, s, b, mb = per("Major Courage"), per("Major Slayer"), per("Major Breach"), per("Minor Berserk")
flat = c[np.exp(c.med) < 1.01]
resp = c[np.exp(c.med) >= 1.03]
print(f"Major Courage: {len(flat)} flat abilities (factor<1.01), {len(resp)} responsive (>=1.03)")
for lab, g in (("flat", flat), ("responsive", resp)):
    print(f"  {lab}: pairs {g.n.sum()}, tick share (pair-weighted) {np.average(g.tick, weights=g.n):.2f}, median gap {np.average(g.gap, weights=g.n):.0f} ms")
    for nm, t in (("Major Slayer", s), ("Major Breach", b), ("Minor Berserk", mb)):
        j = g.index.intersection(t.index)
        if len(j):
            print(f"     same abilities under {nm}: {len(j)} with 20+ pairs, median factor {np.exp(np.median(t.loc[j].med)):.4f}, share under 1.01 {(np.exp(t.loc[j].med) < 1.01).mean():.2f}")
mf = per("Minor Berserk"); flat_b = mf[np.exp(mf.med) < 1.01]
print(f"Minor Berserk flat abilities: {len(flat_b)}; overlap with Courage-flat: {len(flat_b.index.intersection(flat.index))}; tick share {np.average(flat_b.tick, weights=flat_b.n):.2f}")
