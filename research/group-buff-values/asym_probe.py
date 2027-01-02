"""Direct hits and Major Courage: why does a fade read less than a gain?
One-effect pairs of direct hits by ability, gained and faded apart, with the
gap and where in the fight they fall. Usage: asym_probe.py [effect]"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

from pairs_lib import fight_frame, load_pairs, meta

eff = sys.argv[1] if len(sys.argv) > 1 else "Major Courage"
names = {}
for p in glob.glob(os.path.join("data", "*.json")):
    if os.path.basename(p).startswith("_"):
        continue
    with open(p, encoding="utf-8") as fh:
        for k, v in json.load(fh)["abilities"].items():
            if v:
                names[int(k)] = v
m = meta()
ff = fight_frame(m)
pr = load_pairs()
pr = pr[(pr.cls == 1) & pr.clear & (pr.name == eff)].merge(ff[["gf", "sizec", "start"]], on="gf")
pr = pr[pr.sizec == 2]
raw = np.load(os.path.join("data", "_pairs.npy"), mmap_mode="r")
print(eff, len(pr), "clear one-effect pairs, large groups")
for label, d in (("ticks", pr[pr.tick]), ("direct hits", pr[~pr.tick])):
    g, f = d[d.gained], d[~d.gained]
    print(f"\n== {label}: n={len(d)}; gained n={len(g)} median {np.exp(g.lr.median()):.4f} no change {np.mean(np.abs(g.lr) < .002):.0%};"
          f" faded n={len(f)} median {np.exp(f.lr.median()):.4f} no change {np.mean(np.abs(f.lr) < .002):.0%}")
    for q in ("gap",):
        for lo, hi in ((0, 600), (600, 1200), (1200, 2500), (2500, 4001)):
            s = d[(d.gap >= lo) & (d.gap < hi)]
            if len(s) >= 40:
                sg, sf = s[s.gained], s[~s.gained]
                print(f"   gap {lo:4d}-{hi:4d} ms: n={len(s):6d}  gained {np.exp(sg.lr.median()) if len(sg) else float('nan'):.4f} (n={len(sg)}, no change {np.mean(np.abs(sg.lr) < .002) if len(sg) else 0:.0%})"
                      f"  faded {np.exp(sf.lr.median()) if len(sf) else float('nan'):.4f} (n={len(sf)}, no change {np.mean(np.abs(sf.lr) < .002) if len(sf) else 0:.0%})")
    rows = []
    for aid, s in d.groupby("aid"):
        if len(s) < 60:
            continue
        sg, sf = s[s.gained], s[~s.gained]
        rows.append((len(s), names.get(int(aid), "")[:26], int(aid), np.exp(s.lr.median()), len(sg), np.exp(sg.lr.median()) if len(sg) > 5 else np.nan,
                     np.mean(np.abs(sg.lr) < .002) if len(sg) else np.nan, len(sf), np.exp(sf.lr.median()) if len(sf) > 5 else np.nan,
                     np.mean(np.abs(sf.lr) < .002) if len(sf) else np.nan, s.person.nunique() if "person" in s else 0))
    print(f"   {'ability':26s} {'id':>7s} {'n':>6s} {'median':>7s} | {'gained n':>8s} {'median':>7s} {'same':>5s} | {'faded n':>8s} {'median':>7s} {'same':>5s}")
    for r in sorted(rows, reverse=True)[:24]:
        print(f"   {r[1]:26s} {r[2]:7d} {r[0]:6d} {r[3]:7.4f} | {r[4]:8d} {r[5]:7.4f} {r[6]:5.0%} | {r[7]:8d} {r[8]:7.4f} {r[9]:5.0%}")
