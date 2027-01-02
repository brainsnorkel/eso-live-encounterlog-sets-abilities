"""How much of a hit's base comes from the larger resource pool, and what
that says about the b/a ratio of Damage = a*MaxResource + b*Power.

Horn pairs (only Aggressive Horn flipped, larger pool grew 5-15%):
    F = (a*M1 + b*W) / (a*M0 + b*W)  ->  X = b*W/a = (M1 - F*M0) / (F - 1)
X is the power term in resource units. With b/a = r, W = X / r.

Major Courage pairs (only Major Courage flipped, pools unchanged), same person:
    F_C - 1 = 430*k*b / (a*M + b*W) = 430*k*r / (M + X)
    -> r = (F_C - 1) * (M + X) / (430*k), k = the percent multiplier on flat power.
"""
import os
import sys

import numpy as np
import pandas as pd

SURVEY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SURVEY)
os.chdir(SURVEY)
from load import load  # noqa: E402
from pairs_lib import fight_frame, meta  # noqa: E402
from watch import PLACEBO_BASE, SRC_BITS  # noqa: E402

NEAR = 30
hits, fights, logs, players = load()
h = np.asarray(hits)
h = h[(h["pet"] == 0) & (h["kind"] <= 3) & (h["over"] == 0) & (h["tshield"] == 0) & (h["val"] > 0)]
order = np.lexsort((h["ms"], h["kind"], h["tgt"], h["aid"], h["gs"], h["gf"]))
h = h[order]
a, b = h[:-1], h[1:]
real = np.uint64((1 << PLACEBO_BASE) - 1)
ds = (a["smask"] ^ b["smask"]) & real
dt = (a["tmask"] ^ b["tmask"]) & real
near = np.minimum.reduce([a["sdt"], a["tdt"], b["sdt"], b["tdt"], a["sdn"], a["tdn"], b["sdn"], b["tdn"]])
base = ((a["gf"] == b["gf"]) & (a["gs"] == b["gs"]) & (a["aid"] == b["aid"]) & (a["tgt"] == b["tgt"])
        & (a["kind"] == b["kind"]) & (b["ms"] - a["ms"] <= 4000) & (b["ms"] > a["ms"]) & (dt == 0) & (near >= NEAR))
m = meta()
ff = fight_frame(m)
keys = np.array([p["key"] for p in m["players"]])


def frame(bitname, need_same_pool):
    hb = np.uint64(1 << SRC_BITS[bitname])
    sel = base & (ds == hb)
    if need_same_pool:
        sel &= (a["mag"] == b["mag"]) & (a["stam"] == b["stam"])
    x, y = a[sel], b[sel]
    gained = (y["smask"] & hb) != 0
    w_on = np.where(gained, y["val"], x["val"]).astype(np.float64)
    w_off = np.where(gained, x["val"], y["val"]).astype(np.float64)
    big_on = np.where(gained, np.maximum(y["mag"], y["stam"]), np.maximum(x["mag"], x["stam"])).astype(np.float64)
    big_off = np.where(gained, np.maximum(x["mag"], x["stam"]), np.maximum(y["mag"], y["stam"])).astype(np.float64)
    df = pd.DataFrame({"F": w_on / w_off, "M1": big_on, "M0": big_off, "gf": x["gf"], "aid": x["aid"]})
    df["person"] = keys[x["gs"]]
    return df.merge(ff[["gf", "sizec"]], on="gf")


horn = frame("Aggressive Horn", False)
horn = horn[(horn.M1 / horn.M0 > 1.05) & (horn.M1 / horn.M0 < 1.15) & (horn.F > 1.0005)]
horn["X"] = (horn.M1 - horn.F * horn.M0) / (horn.F - 1)
horn["sM"] = (horn.F - 1) / (horn.M1 / horn.M0 - 1)   # share of the base from the resource term
print(f"horn pairs: {len(horn)}, people {horn.person.nunique()}")
print("  larger pool without the horn, median:", round(horn.M0.median()), " p10/p90:",
      np.percentile(horn.M0, [10, 90]).round())
print("  resource share of the base, median:", round(horn.sM.median(), 3), " p25/p75:",
      np.percentile(horn.sM, [25, 75]).round(3))
print("  power term in resource units X = bW/a, median:", round(horn.X.median()))
for r in (10.5, 15, 20, 25):
    print(f"   if b/a = {r}: implied weapon/spell damage W = {horn.X.median() / r:,.0f}")

cour = frame("Major Courage", True)
cour = cour[(cour.F > 0.9) & (cour.F < 1.3)]
print(f"Major Courage pairs (pools unchanged): {len(cour)}, median factor {cour.F.median():.4f}")
ph = horn.groupby("person").agg(X=("X", "median"), M=("M0", "median"), nh=("X", "size"))
pc = cour.groupby("person").agg(FC=("F", "median"), nc=("F", "size"))
j = ph.join(pc, how="inner")
j = j[(j.nh >= 8) & (j.nc >= 15)]
print(f"people with 8+ horn pairs and 15+ Courage pairs: {len(j)}")
for k in (1.0, 1.2, 1.4):
    r = (j.FC - 1) * (j.M + j.X) / (430 * k)
    q = np.percentile(r, [25, 50, 75])
    print(f"  k = {k}: b/a per person p25 {q[0]:.1f}  median {q[1]:.1f}  p75 {q[2]:.1f}")
