"""Aggressive Horn: the war horn raises maximum magicka and stamina by 10%
for 30 s (and gives Major Force for the first 10 s), so the pair table, which
asks for equal maximum resources at both hits, cannot see it. Here: adjacent
hits (as in build_pairs.py, without that test) between which only the horn
flipped."""
import numpy as np
import pandas as pd

from load import load
from pairs_lib import fight_frame, meta
from watch import PLACEBO_BASE, SRC_BITS

NEAR = 30
hits, fights, logs, players = load()
h = np.asarray(hits)
h = h[(h["pet"] == 0) & (h["kind"] <= 3) & (h["over"] == 0) & (h["tshield"] == 0) & (h["val"] > 0)]
order = np.lexsort((h["ms"], h["kind"], h["tgt"], h["aid"], h["gs"], h["gf"]))
h = h[order]
a, b = h[:-1], h[1:]
real = np.uint64((1 << PLACEBO_BASE) - 1)
hb = np.uint64(1 << SRC_BITS["Aggressive Horn"])
ds = (a["smask"] ^ b["smask"]) & real
dt = (a["tmask"] ^ b["tmask"]) & real
near = np.minimum.reduce([a["sdt"], a["tdt"], b["sdt"], b["tdt"], a["sdn"], a["tdn"], b["sdn"], b["tdn"]])
same = ((a["gf"] == b["gf"]) & (a["gs"] == b["gs"]) & (a["aid"] == b["aid"]) & (a["tgt"] == b["tgt"])
        & (a["kind"] == b["kind"]) & (b["ms"] - a["ms"] <= 4000) & (b["ms"] > a["ms"])
        & (ds == hb) & (dt == 0) & (near >= NEAR))
a, b = a[same], b[same]
gained = (b["smask"] & hb) != 0
lr = np.log(b["val"].astype(np.float64) / a["val"])
lr = np.where(gained, lr, -lr)
big = np.maximum(a["mag"], a["stam"]).astype(np.float64)
big_b = np.maximum(b["mag"], b["stam"]).astype(np.float64)
res = np.where(gained, big_b / big, big / big_b)
m = meta()
ff = fight_frame(m)
df = pd.DataFrame({"lr": lr, "gained": gained, "res": res, "gf": a["gf"], "gs": a["gs"], "log": a["log"],
                   "crit": a["kind"] % 2}).merge(ff[["gf", "sizec"]], on="gf")
keys = np.array([p["key"] for p in m["players"]])
df["person"] = keys[df.gs.to_numpy()]
print(len(df), "pairs in which only the horn flipped;", df.log.nunique(), "logs;", df.person.nunique(), "people")
for label, d in (("all", df), ("large groups", df[df.sizec == 2]), ("large, horn faded", df[(df.sizec == 2) & ~df.gained]),
                 ("large, horn gained", df[(df.sizec == 2) & df.gained])):
    if len(d) < 30:
        continue
    grew = d[(d.res > 1.05) & (d.res < 1.15)]
    flat = d[(d.res > 0.995) & (d.res < 1.005)]
    print(f"  {label:20s} n={len(d):6d}  median factor {np.exp(d.lr.median()):.4f};  larger pool grew 5-15%: n={len(grew)}, factor {np.exp(grew.lr.median()) if len(grew) else float('nan'):.4f};"
          f"  larger pool unchanged: n={len(flat)}, factor {np.exp(flat.lr.median()) if len(flat) else float('nan'):.4f}")
per = df[(df.sizec == 2) & (df.res > 1.05) & (df.res < 1.15)].groupby("person").lr.agg(["median", "size"])
per = per[per["size"] >= 10]
if len(per):
    q = np.exp(np.percentile(per["median"], [10, 25, 50, 75, 90]))
    print(f"  per person with 10+ pairs ({len(per)} people): p10 {q[0]:.4f} p25 {q[1]:.4f} median {q[2]:.4f} p75 {q[3]:.4f} p90 {q[4]:.4f}")
