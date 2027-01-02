"""Review C, part A: do Brutality and Sorcery cover for each other?

Tries to break statpairs.py:
  1. reproduce its counts and medians;
  2. the cross-rank prediction of the 'higher of the two' model: with equal
     weapon and spell bases, a Minor Brutality flip changes nothing when the
     spell side already leads (Major Sorcery standing without Major
     Brutality), even with Minor Sorcery absent, and gives the full factor
     when the weapon side leads (Major Brutality without Major Sorcery), even
     with Minor Sorcery standing;
  3. within people and within abilities that have pairs in both conditions;
  4. the 'no change' share of null pairs (nothing followed flipped) for
     comparison with the 'sister standing' pairs.
No names printed: people are counted only.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pairs_lib import fight_frame, load_pairs, meta  # noqa: E402
from watch import SRC_BITS  # noqa: E402

OPP = {"Minor Brutality": ("Minor Sorcery", "Major Brutality", "Major Sorcery", 0.1, "W"),
       "Minor Sorcery": ("Minor Brutality", "Major Sorcery", "Major Brutality", 0.1, "S"),
       "Major Brutality": ("Major Sorcery", "Minor Brutality", "Minor Sorcery", 0.2, "W"),
       "Major Sorcery": ("Major Brutality", "Minor Sorcery", "Minor Brutality", 0.2, "S")}


def has(x, name):
    return (x.to_numpy().astype(np.uint64) & np.uint64(1 << SRC_BITS[name])) != 0


def predicted(own_same_side_other_rank, sis, sis_other_rank, pts_self, pts_other_rank):
    """Effect of the flipped buff under max(W, S) with equal bases: True if full, False if none,
    'part' if partial."""
    mine = pts_other_rank * own_same_side_other_rank
    theirs = pts_self * sis + pts_other_rank * sis_other_rank
    before = np.maximum(mine, theirs)
    after = np.maximum(mine + pts_self, theirs)
    return (after - before) / pts_self     # 1 full, 0 none


def summ(x):
    if len(x) == 0:
        return "n=0"
    lr = x.lr.to_numpy()
    return (f"n={len(x):6d} logs={x.log.nunique():4d} median x{np.exp(np.median(lr)):.4f} "
            f"mean(5-95 winsor) x{np.exp(np.clip(lr, *np.percentile(lr, [5, 95])).mean()):.4f} "
            f"no-change {np.mean(np.abs(lr) < 0.002):.2f}")


def main():
    m = meta()
    ff = fight_frame(m)
    keys = np.array([p["key"] for p in m["players"]])
    allp = load_pairs()
    pr = allp[(allp.cls == 1) & allp.clear].merge(ff[["gf", "sizec", "version"]], on="gf", how="left")
    pr["person"] = keys[pr.gs.to_numpy()]
    null = allp[(allp.cls == 0) & allp.clear].merge(ff[["gf", "sizec"]], on="gf", how="left")
    null = null[null.sizec == 2]
    print("null pairs (nothing real flipped), large groups:", summ(null))
    print("  null, ticks:", summ(null[null.tick]), "\n  null, direct:", summ(null[~null.tick]))

    for name, (sister, same_other, sis_other, pts, side) in OPP.items():
        d = pr[(pr.name == name) & (pr.sizec == 2)].copy()
        s = has(d.s_other, sister)
        a = has(d.s_other, same_other)
        b = has(d.s_other, sis_other)
        pts_o = 0.2 if pts == 0.1 else 0.1
        pred = predicted(a.astype(float), s.astype(float), b.astype(float), pts, pts_o)
        d["sis"], d["a"], d["b"], d["pred"] = s, a, b, pred
        print(f"\n=== {name} flipped, large groups; sister {sister}; same side other rank {same_other}; sister's other rank {sis_other}")
        print(f"  sister standing: {summ(d[s])}")
        print(f"  sister absent:   {summ(d[~s])}")
        print("  by the other rank (same-side, sister-side) and the max model's prediction (1 full, 0 none):")
        for sv in (False, True):
            for av in (False, True):
                for bv in (False, True):
                    x = d[(s == sv) & (a == av) & (b == bv)]
                    if len(x) == 0:
                        continue
                    print(f"    sister {'on ' if sv else 'off'} {same_other[:9]} {'on ' if av else 'off'} {sis_other[:9]} {'on ' if bv else 'off'}"
                          f"  predicted {x.pred.iloc[0]:.1f}: {summ(x)}")
        # within people: people with >= 10 pairs in both conditions
        g = d.groupby(["person", "sis"]).lr.agg(["median", "size"]).unstack("sis")
        g = g[(g[("size", True)] >= 10) & (g[("size", False)] >= 10)]
        if len(g):
            diff = g[("median", False)] - g[("median", True)]
            print(f"  within people with 10+ pairs in both ({len(g)} people): median of their 'stands' medians x{np.exp(g[('median', True)].median()):.4f}, "
                  f"of their 'absent' medians x{np.exp(g[('median', False)].median()):.4f}; absent minus stands > 0.02 for {np.mean(diff > 0.02):.0%}; "
                  f"'stands' median within +-0.005 of 0 for {np.mean(np.abs(g[('median', True)]) < 0.005):.0%}")
        g = d.groupby(["aid", "sis"]).lr.agg(["median", "size"]).unstack("sis")
        g = g[(g[("size", True)] >= 20) & (g[("size", False)] >= 20)]
        if len(g):
            diff = g[("median", False)] - g[("median", True)]
            print(f"  within abilities with 20+ pairs in both ({len(g)} abilities): median 'stands' x{np.exp(g[('median', True)].median()):.4f}, "
                  f"median 'absent' x{np.exp(g[('median', False)].median()):.4f}; absent minus stands > 0.02 for {np.mean(diff > 0.02):.0%}")
        # people-and-ability cells with both conditions: the paired difference
        g = d.groupby(["person", "aid", "sis"]).lr.agg(["median", "size"]).unstack("sis")
        g = g[(g[("size", True)] >= 5) & (g[("size", False)] >= 5)]
        if len(g):
            w = np.minimum(g[("size", True)], g[("size", False)])
            print(f"  person x ability cells with 5+ pairs in both ({len(g)} cells): weighted mean 'stands' x{np.exp(np.average(g[('median', True)], weights=w)):.4f}, "
                  f"'absent' x{np.exp(np.average(g[('median', False)], weights=w)):.4f}")
        # by version
        for v, x in d.groupby("version"):
            print(f"  version {v}: stands {summ(x[x.sis])} | absent {summ(x[~x.sis])}")
        # gained vs faded
        for gv in (True, False):
            x = d[d.gained == gv]
            print(f"  {'gained' if gv else 'faded '} between the hits: stands {summ(x[x.sis])} | absent {summ(x[~x.sis])}")


if __name__ == "__main__":
    main()
