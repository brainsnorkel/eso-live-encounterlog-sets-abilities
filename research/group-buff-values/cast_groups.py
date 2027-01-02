"""Ticks of one ability by one player on one target, with the same followed
effects on both sides at the hit and the same maximum resources: within such
a group, the ticks that come from a cast made with Major Courage against
those from a cast made without. Fixed at the cast: about +5%. Not scaling
with it, or read at the hit (where the two sets are alike here): 0.
Usage: cast_groups.py"""
import glob
import json
import os

import numpy as np
import pandas as pd

from load import load
from pairs_lib import fight_frame, meta
from watch import REAL_MASK, SRC_BITS

AIDS = [40385, 182989, 44369, 18084, 20326, 41838, 31103, 217621, 31898, 130140, 58880, 89147,
        126474, 118766, 62912, 38747, 62951]
names = {}
for p in glob.glob(os.path.join("data", "*.json")):
    if os.path.basename(p).startswith("_"):
        continue
    with open(p, encoding="utf-8") as fh:
        for k, v in json.load(fh)["abilities"].items():
            if v:
                names[int(k)] = v
hits, fights, logs, players = load()
h = np.asarray(hits)
ff = fight_frame(meta())
h = h[(h["pet"] == 0) & (h["kind"] == 2) & (h["over"] == 0) & (h["tshield"] == 0) & (h["val"] > 0)
      & (h["cdt"] >= 0) & np.isin(h["aid"], AIDS) & ((h["pat"] & 3) == 0)]
h = h[ff.sizec.to_numpy()[h["gf"]] == 2]
near = np.minimum.reduce([h["sdt"], h["tdt"], h["sdn"], h["tdn"]])
h = h[near >= 30]
real = np.uint64(REAL_MASK)
for eff in ("Major Courage", "Major Slayer"):
    bit = np.uint64(1 << SRC_BITS[eff])
    df = pd.DataFrame({"gf": h["gf"], "gs": h["gs"], "aid": h["aid"], "tgt": h["tgt"], "s": h["smask"] & real, "t": h["tmask"] & real,
                       "mag": h["mag"], "stam": h["stam"], "lv": np.log(h["val"].astype(np.float64)),
                       "c": (h["cmask"] & bit) != 0, "hit": (h["smask"] & bit) != 0})
    g = df.groupby(["gf", "gs", "aid", "tgt", "s", "t", "mag", "stam", "c"]).lv.agg(["mean", "size"]).reset_index()
    on = g[g.c].drop(columns="c")
    off = g[~g.c].drop(columns="c")
    mrg = on.merge(off, on=["gf", "gs", "aid", "tgt", "s", "t", "mag", "stam"], suffixes=("_on", "_off"))
    mrg["d"] = mrg.mean_on - mrg.mean_off
    mrg["w"] = 1.0 / (1.0 / mrg.size_on + 1.0 / mrg.size_off)
    print(f"\n== cast made with {eff} against cast made without, ticks alike at the hit ==")
    print(f"  {'ability':28s} {'id':>7s} {'groups':>7s} {'ticks':>7s}  weighted mean ratio   median ratio   (+- 2 s.e.)")
    for aid in AIDS:
        m = mrg[mrg.aid == aid]
        if len(m) < 15:
            continue
        wm = np.average(m.d, weights=m.w)
        se = np.sqrt(np.average((m.d - wm) ** 2, weights=m.w) / len(m))
        print(f"  {names.get(aid, '')[:28]:28s} {aid:7d} {len(m):7d} {int(m.size_on.sum() + m.size_off.sum()):7d}       {np.exp(wm):.4f}           {np.exp(m.d.median()):.4f}       +-{2 * se:.4f}")
