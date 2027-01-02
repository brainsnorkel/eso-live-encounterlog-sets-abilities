"""Is damage done one sum? A damage-done buff's factor on a hit, with another
damage-done buff standing at both hits and without it. One sum: smaller with
the other standing ((1+D+x+y)/(1+D+y) < (1+D+x)/(1+D)). Separate
multipliers: the same. Damage taken (the Vulnerabilities) is the control
for the cross term: by the paper it is another sum, so a damage-done buff
standing should not change a Vulnerability's factor."""
import os
import sys

import numpy as np

SURVEY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SURVEY)
os.chdir(SURVEY)
from pairs_lib import cluster_boot_median, load_pairs  # noqa: E402
from watch import SRC_BITS, TGT_BITS  # noqa: E402

df = load_pairs()
df = df[(df.cls == 1) & df.clear]
print(len(df), "clear one-effect pairs")


def on(col, bitpos):
    return ((df[col].to_numpy(np.uint64) >> np.uint64(bitpos)) & np.uint64(1)).astype(bool)


TESTS = [  # (effect that flipped, side, the other effect, its side)
    ("Major Berserk", "s", "Major Slayer", "s"), ("Major Slayer", "s", "Major Berserk", "s"),
    ("Minor Berserk", "s", "Major Slayer", "s"), ("Major Slayer", "s", "Minor Berserk", "s"),
    ("Minor Berserk", "s", "Major Berserk", "s"), ("Major Berserk", "s", "Minor Berserk", "s"),
    ("Major Vulnerability", "t", "Major Slayer", "s"), ("Major Vulnerability", "t", "Minor Berserk", "s"),
    ("Major Slayer", "s", "Major Vulnerability", "t"), ("Minor Berserk", "s", "Major Vulnerability", "t"),
    ("Major Vulnerability", "t", "Minor Vulnerability", "t"),
]
for eff, es, other, os_ in TESTS:
    g_side = 1 if es == "s" else 2
    sel = (df.name == eff) & (df.side == g_side) & (df.crit == 0)
    bits = SRC_BITS if os_ == "s" else TGT_BITS
    o = on("s_other" if os_ == "s" else "t_other", bits[other])
    for label, m in (("absent", sel & ~o), ("standing", sel & o)):
        d = df[m]
        if len(d) < 30:
            print(f"  {eff:20s} {other:20s} {label:8s} n={len(d)}")
            continue
        lo, hi = cluster_boot_median(d.lr.to_numpy(), d.log.to_numpy(), n_boot=300)
        print(f"  {eff:20s} {other:20s} {label:8s} n={len(d):6d}  x{np.exp(d.lr.median()):.4f}"
              f"  [{np.exp(lo):.4f}, {np.exp(hi):.4f}]")

print("\nwithin one player in one fight: median factor with the other standing minus without (points)")
rng = np.random.default_rng(3)
for eff, es, other, os_ in TESTS:
    g_side = 1 if es == "s" else 2
    sel = (df.name == eff) & (df.side == g_side) & (df.crit == 0)
    bits = SRC_BITS if os_ == "s" else TGT_BITS
    o = on("s_other" if os_ == "s" else "t_other", bits[other])
    d = df[sel].assign(o=o[sel.to_numpy()])
    m = d.groupby(["gf", "gs", "o"]).lr.median().unstack()
    m = m.dropna()
    if len(m) < 20:
        print(f"  {eff:20s} {other:20s} strata {len(m)}")
        continue
    diff = 100 * (np.exp(m[True]) - np.exp(m[False]))
    boots = [np.median(rng.choice(diff.to_numpy(), len(diff))) for _ in range(500)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    print(f"  {eff:20s} {other:20s} player-fights {len(m):5d}  {np.median(diff):+.2f} [{lo:+.2f}, {hi:+.2f}]")
