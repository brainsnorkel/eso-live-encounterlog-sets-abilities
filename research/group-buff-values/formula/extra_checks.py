"""The smaller checks behind docs/reference/damage-and-mitigation.md that
inc_pairs.py does not print: exact-value counts, shields, monster crits,
Evasion beside Protection, cold-damage Resolve, and the critical cap by
class (from the paper's out/critmult.pkl). Output: extra_checks.txt."""
import glob
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SURVEY = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from incoming import DTYPES, SRC_BIT, TGT_BIT  # noqa: E402

one = pd.read_pickle(os.path.join(HERE, "inc_one.pkl"))
P = one[one.side == "player"]
M = one[one.side == "monster"]


def b(m, bit):
    return ((m.to_numpy(np.uint32) >> np.uint32(bit)) & np.uint32(1)).astype(bool)


def exact(g, *values):
    return {v: int((np.abs(g.F - v) < 0.0008).sum()) for v in values}


print("== exact readings, no shield on either hit ==")
for n, o, vals in (("Major Protection", "Minor Protection", (0.8947, 0.9)), ("Minor Protection", "Major Protection", (0.9444, 0.95))):
    g = P[(P.name == n) & (P.sh == 0)]
    for lab, m in (("absent", ~b(g.tb, TGT_BIT[o])), ("standing", b(g.tb, TGT_BIT[o]))):
        print(f"  {n}, {o} {lab}: n={int(m.sum())} {exact(g[m], *vals)}")
for n, o, vals in (("Major Evasion", "Minor Evasion", (0.7778, 0.8)), ("Minor Evasion", "Major Evasion", (0.875, 0.9))):
    g = P[(P.name == n)]
    for lab, m in (("absent", ~b(g.tb, TGT_BIT[o])), ("standing", b(g.tb, TGT_BIT[o]))):
        print(f"  {n}, {o} {lab} (shield or not): n={int(m.sum())} {exact(g[m], *vals)}")
for n, v in (("Major Evasion", 0.8), ("Minor Evasion", 0.9)):
    g = P[(P.name == n) & (P.sh == 0)]
    print(f"  {n}, no shield: n={len(g)} exact {v}: {exact(g, v)[v]}  exact 1.000: {exact(g, 1.0)[1.0]}")
    g = P[P.name == n]
    m = b(g.tb, TGT_BIT["Major Protection"]) | b(g.tb, TGT_BIT["Minor Protection"])
    print(f"  {n}, a Protection standing at both hits: n={int(m.sum())} exact {v}: {exact(g[m], v)[v]}")
for n, o, vals in (("Major Maim", "Minor Maim", (0.8947, 0.9)), ("Minor Maim", "Major Maim", (0.9444, 0.95))):
    g = M[M.name == n]
    m = b(g.sb, SRC_BIT[o])
    print(f"  {n}, {o} standing: n={int(m.sum())} {exact(g[m], *vals)}")

print("\n== shields: a hit a shield touched, the absorbed part added back ==")
for n in ("Major Protection", "Minor Protection"):
    g = P[P.name == n]
    for sh in (0, 1):
        gg = g[g.sh == sh]
        print(f"  {n}, {'shield involved' if sh else 'no shield'}: n={len(gg)} median {gg.F.median():.4f}")

print("\n== cold damage and Major Resolve ==")
g = P[(P.name == "Major Resolve") & (P.dt == DTYPES.index(b"COLD"))]
print(f"  n={len(g)} exactly 1.000: {(g.F == 1).mean():.0%}; top abilities {g.aid.value_counts().head(3).to_dict()}")

print("\n== Resolve on the damage types resolve_fit.py uses (no cold, bleed, oblivion or untyped) ==")
SIX = [DTYPES.index(x) for x in (b"PHYSICAL", b"MAGIC", b"FIRE", b"SHOCK", b"POISON", b"DISEASE")]
for n, o in (("Major Resolve", "Minor Resolve"), ("Minor Resolve", "Major Resolve")):
    g = P[(P.name == n) & P.dt.isin(SIX)]
    g = g[~b(g.tb, TGT_BIT[o])]
    print(f"  {n}, {o} absent: n={len(g)} takes {1 - g.F.median():.6f} off at the median")
    if n == "Major Resolve":
        pp = g.groupby(["log", "tgt"]).F.agg(["median", "size"])
        pp = pp[pp["size"] >= 10]["median"]
        low = {K: int((pp < 1 - 5948 / (K / 2 + 5948) - 0.005).sum()) for K in (50000, 66000)}
        print(f"  players with 10+ of those pairs: {len(pp)}; lower than each constant allows: {low}; at 0.98 or more: {int((pp >= 0.98).sum())}")

print("\n== monster hits on players by kind (DAMAGE, CRITICAL, DOT, DOT CRITICAL, BLOCKED) ==")
k = np.zeros(5, int)
for p in glob.glob(os.path.join(HERE, "inc_data", "*.npz")):
    k += np.bincount(np.load(p)["hits"]["kind"], minlength=5)
print(" ", k.tolist(), "total", int(k.sum()))

print("\n== critical damage by class (paper's critmult.pkl, all group sizes) ==")
sys.path.insert(0, SURVEY)
os.chdir(SURVEY)
from pairs_lib import meta  # noqa: E402
m = meta()
df = pd.read_pickle(os.path.join(SURVEY, "out", "critmult.pkl"))
cls = np.array([p["class"] for p in m["players"]])
df["cls"] = cls[df.gs.to_numpy()]
names = {1: "Dragonknight", 2: "Sorcerer", 3: "Nightblade", 4: "Warden", 5: "Necromancer", 6: "Templar", 117: "Arcanist", 0: "unknown"}
for c, g in df.groupby("cls"):
    print(f"  {names.get(c, c):12s} n={len(g):7d}  130%+ {(g.cd >= 130).mean():.1%}  at 155 +-1.5 {g.cd.between(153.5, 156.5).sum():6d}  over 156.5 {(g.cd > 156.5).mean():.1%}")
pk = df[df.cd.between(148, 157)]
print(f"  pairs at 148-157%: {len(pk)}, Nightblade share {(pk.cls == 3).mean():.1%}")
