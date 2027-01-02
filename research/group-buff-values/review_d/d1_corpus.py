"""Review D: recompute the corpus figures of paper section 2.2 and a few
typed numbers that have no direct line in out/. Prints counts and totals
only; never a log, unit or character name."""
import collections
import math
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

from load import load  # noqa: E402

hits, fights, logs, players = load()
print("logs in cache:", len(logs))
print("hit rows in cache:", len(hits))
kind = np.asarray(hits["kind"])
print("hit rows with kind <= 5:", int((kind <= 5).sum()))
ff = pd.read_pickle("out/fights.pkl")
print("fights in table:", len(ff), "; with dmg > 0:", int((ff["dmg"] > 0).sum()))
print("fights by version with dmg>0:", dict(collections.Counter(ff.loc[ff.dmg > 0, "version"])))

for ctx in ("12 vet trial", "2-4 vet", "2-4 normal"):
    c = ff[ff.ctx == ctx]
    cd = c[c.dmg > 0]
    print(f"\n== {ctx}: fights {len(c)}, with dmg {len(cd)}; logs (all fights) {c.log.nunique()}, "
          f"logs (fights with dmg) {cd.log.nunique()}; zones {cd.zone.nunique()}")

r = pd.read_pickle("out/reach_fights.pkl")
b = r[(r.scope == "boss") & (r.span >= 30.0)].drop_duplicates("gf")
for ctx in ("12 vet trial", "2-4 vet", "2-4 normal"):
    c = b[b.ctx == ctx]
    print(f"boss fights used {ctx}: {len(c)}, logs {c.log.nunique()}, zones {c.zone.nunique()}, "
          f"boss dmg {c.dmg.sum() / 1e9:.2f} bn, by version {dict(collections.Counter(c.version))}")

# Minor Vulnerability in 12.1, large groups: share of pairs from the top zone
from pairs_lib import load_pairs  # noqa: E402
p = load_pairs()
p = p[(p.cls == 1) & p.clear & (p.name == "Minor Vulnerability")]
p = p.merge(ff[["gf", "size", "version", "zone"]], on="gf", how="left")
p = p[(p["size"] == "large") & (p.version.astype(str).str.contains("12.1"))]
print("\nMinor Vulnerability, large, 12.1, clear pairs:", len(p), "median", round(math.exp(p.lr.median()), 4))
z = p.groupby("zone").lr.agg(["size", "median"]).sort_values("size", ascending=False)
top = z.iloc[0]
print("  top zone share of pairs:", round(top["size"] / len(p), 3), "median", round(math.exp(top["median"]), 4),
      "; next zone share:", round(z.iloc[1]["size"] / len(p), 3) if len(z) > 1 else None)

# the Courage-family ratios of table 4.1, from effects.csv
e = pd.read_csv("out/effects.csv")
e = e[(e.group == "large")]
def f(name, hk):
    return float(e[(e.effect == name) & (e.hits == hk)]["median"].iloc[0])
for hk in ("critical", "normal"):
    mc = f("Major Courage", hk)
    for n in ("Minor Courage", "Powerful Assault", "Pearlescent Ward"):
        x = f(n, hk)
        print(f"{hk:8s} {n:17s} {x:.5f}  (x-1)/(MC-1) {(x - 1) / (mc - 1):.3f}  log ratio {math.log(x) / math.log(mc):.3f}")
