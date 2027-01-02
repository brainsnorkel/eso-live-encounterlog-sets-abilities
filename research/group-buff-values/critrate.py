"""Critical-chance buffs: Major / Minor Savagery and Prophecy.

They change how often a hit is critical, not how big it is, so the pair
method (which compares the sizes of two hits) cannot see them. Here: the share
of a player's hits that are critical, with the buff standing against without,
inside strata in which nothing else followed that touches critical chance
differs: one player in one fight, one ability, one state of the other three
of the four buffs. The strata are pooled by the Mantel-Haenszel weights
(n_with * n_without / n), and the 95% interval resamples whole logs.

Three questions:
  1. each buff alone, by whether its sister of the same rank stands (if the
     two of one rank do not stack, a flip with the sister standing changes
     nothing);
  2. the pairs: 'either Minor' and 'either Major';
  3. the same arithmetic on effects that should not move critical chance
     (the floor).

Abilities counted: those that are critical between 10% and 97% of the time
over 2,000 or more hits (some procs never are; a few always are).

Writes out/critrate.json: the measured points of critical chance for the two
pairs by group size, and the abilities counted.

Usage: critrate.py"""
import json
import os

import numpy as np
import pandas as pd

from load import load
from pairs_lib import fight_frame, meta
from reach import contexts
from watch import SRC_BITS, TGT_BITS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
FOUR = ["Major Savagery", "Major Prophecy", "Minor Savagery", "Minor Prophecy"]
SISTER = {"Major Savagery": "Major Prophecy", "Major Prophecy": "Major Savagery",
          "Minor Savagery": "Minor Prophecy", "Minor Prophecy": "Minor Savagery"}
FLOOR_SRC = ["Major Courage", "Minor Courage", "Major Force", "Lucent Echoes", "Major Slayer", "Minor Berserk",
             "Major Resolve", "Minor Heroism", "Minor Endurance", "Major Expedition", "Minor Intellect", "Major Protection"]
FLOOR_TGT = ["Major Breach", "Minor Breach", "Major Vulnerability", "Minor Vulnerability", "Minor Brittle", "Minor Maim", "Taunt"]


def mh(df, on, strata_cols, logs_n):
    """Mantel-Haenszel difference of the critical share, with against without."""
    d = df.assign(on=on)
    g = d.groupby(strata_cols + ["on"], sort=False).agg(n=("crit", "size"), k=("crit", "sum"), log=("log", "first")).reset_index()
    a = g[g.on].drop(columns="on").rename(columns={"n": "n1", "k": "k1"})
    b = g[~g.on].drop(columns=["on", "log"]).rename(columns={"n": "n0", "k": "k0"})
    j = a.merge(b, on=strata_cols)
    if not len(j):
        return None
    w = j.n1 * j.n0 / (j.n1 + j.n0)
    diff = j.k1 / j.n1 - j.k0 / j.n0
    num = np.bincount(j.log, weights=w * diff, minlength=logs_n)
    den = np.bincount(j.log, weights=w, minlength=logs_n)
    est = num.sum() / den.sum()
    idx = np.nonzero(den > 0)[0]
    lo = hi = np.nan
    if len(idx) >= 5:
        rng = np.random.default_rng(5)
        picks = rng.integers(0, len(idx), size=(400, len(idx)))
        bs = num[idx][picks].sum(axis=1) / den[idx][picks].sum(axis=1)
        lo, hi = np.percentile(bs, [2.5, 97.5])
    return {"diff": est, "lo": lo, "hi": hi, "strata": len(j), "hits_with": int(j.n1.sum()), "hits_without": int(j.n0.sum()),
            "logs": len(idx), "rate_without": float(j.k0.sum() / j.n0.sum())}


def show(label, r):
    if r is None:
        print(f"  {label:58s} no strata")
        return
    print(f"  {label:58s} {r['diff'] * 100:+6.2f} points [{r['lo'] * 100:+6.2f}, {r['hi'] * 100:+6.2f}]  strata {r['strata']:6d}  "
          f"hits with {r['hits_with']:8d} without {r['hits_without']:8d}  logs {r['logs']:3d}  critical without: {r['rate_without']:.1%}")


def main():
    hits, fights, logs, players = load()
    m = meta()
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    h = np.asarray(hits)
    h = h[(h["pet"] == 0) & (h["kind"] <= 3) & (h["val"] > 0)]
    sizec = ff.sizec.to_numpy()[h["gf"]]
    h, sizec = h[sizec >= 1], sizec[sizec >= 1]
    crit = (h["kind"] % 2) == 1
    # abilities that can be critical and are not always
    ab = pd.DataFrame({"aid": h["aid"], "crit": crit}).groupby("aid").crit.agg(["mean", "size"])
    okab = ab[(ab["size"] >= 2000) & (ab["mean"] >= 0.10) & (ab["mean"] <= 0.97)]
    keep = np.isin(h["aid"], okab.index.to_numpy())
    print(f"{len(h)} hits by players in groups; {len(ab)} abilities, {len(okab)} counted, holding {h['val'][keep].sum() / h['val'].sum():.1%} of the damage "
          f"and {keep.mean():.1%} of the hits; critical share of the counted hits: {crit[keep].mean():.1%}")
    h, sizec, crit = h[keep], sizec[keep], crit[keep]
    sm, tm = h["smask"], h["tmask"]
    b = {n: ((sm >> np.uint64(SRC_BITS[n])) & np.uint64(1)).astype(bool) for n in FOUR}
    df = pd.DataFrame({"gs": h["gs"], "gf": h["gf"], "aid": h["aid"], "log": h["log"], "crit": crit, "size": sizec,
                       "majs": b["Major Savagery"], "majp": b["Major Prophecy"], "mins": b["Minor Savagery"], "minp": b["Minor Prophecy"]})
    df["minor"] = df.mins | df.minp
    df["major"] = df.majs | df.majp
    col = {"Major Savagery": "majs", "Major Prophecy": "majp", "Minor Savagery": "mins", "Minor Prophecy": "minp"}
    out = {"abilities": [int(a) for a in okab.index], "pairs": {}}
    for size, sl in ((2, "large groups"), (1, "small groups")):
        d = df[df["size"] == size]
        print(f"\n== {sl}: {len(d)} hits ==")
        print(" each buff alone, the other three as they stand:")
        for n in FOUR:
            others = [c for k, c in col.items() if k != n]
            sis = col[SISTER[n]]
            show(f"{n}, {SISTER[n]} absent", mh(d[~d[sis]], d[~d[sis]][col[n]].to_numpy(), ["gs", "gf", "aid"] + others, len(logs)))
            show(f"{n}, {SISTER[n]} standing", mh(d[d[sis]], d[d[sis]][col[n]].to_numpy(), ["gs", "gf", "aid"] + others, len(logs)))
        print(" the pairs:")
        r = mh(d, d.minor.to_numpy(), ["gs", "gf", "aid", "major"], len(logs))
        show("either Minor (Savagery or Prophecy), Major pair alike", r)
        r2 = mh(d, d.major.to_numpy(), ["gs", "gf", "aid", "minor"], len(logs))
        show("either Major (Savagery or Prophecy), Minor pair alike", r2)
        out["pairs"][sl] = {"minor": r, "major": r2}
        # ticks and direct hits apart, for the minor pair
        tick = (h["kind"] >= 2)[df["size"].to_numpy() == size]
        show("either Minor, ticks only", mh(d[tick], d[tick].minor.to_numpy(), ["gs", "gf", "aid", "major"], len(logs)))
        show("either Minor, direct hits only", mh(d[~tick], d[~tick].minor.to_numpy(), ["gs", "gf", "aid", "major"], len(logs)))
        print(" the floor: effects that should not move critical chance, the four buffs alike:")
        sel = (df["size"] == size).to_numpy()
        for n in FLOOR_SRC + FLOOR_TGT:
            table, mask = (SRC_BITS, sm) if n in FLOOR_SRC else (TGT_BITS, tm)
            on = (((mask >> np.uint64(table[n])) & np.uint64(1)).astype(bool))[sel]
            show(n, mh(d, on, ["gs", "gf", "aid", "majs", "majp", "mins", "minp"], len(logs)))
    with open(os.path.join(OUT, "critrate.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh)


if __name__ == "__main__":
    main()
