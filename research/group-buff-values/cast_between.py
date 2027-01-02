"""Ticks that do not follow Major Courage at the hit: do they take it from
their cast, or not scale with it at all?

Two consecutive ticks (same player, ability, target, critical or not) that
come from two casts, up to 30 s apart, with the same followed effects on both
sides at the two hits and the same maximum magicka and stamina:
  C  the two casts were made in different states of the effect
  N  in the same state (the drift of such a pair, for comparison)
A tick fixed at its cast shows the effect's factor in C; one that does not
scale with it shows N's ratio.
Usage: cast_between.py"""
import glob
import json
import os

import numpy as np

from load import load
from pairs_lib import fight_frame, meta
from watch import REAL_MASK, SRC_BITS

MAX_GAP_MS = 30000
EFFECTS = ["Major Courage", "Powerful Assault", "Minor Courage", "Major Slayer", "Minor Berserk"]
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
h = h[(h["pet"] == 0) & (h["kind"] >= 2) & (h["kind"] <= 3) & (h["over"] == 0) & (h["tshield"] == 0)
      & (h["val"] > 0) & (h["cdt"] >= 0)]
order = np.lexsort((h["ms"], h["kind"], h["tgt"], h["aid"], h["gs"], h["gf"]))
h = h[order]
a, b = h[:-1], h[1:]
real = np.uint64(REAL_MASK)
near = np.minimum.reduce([a["sdt"], a["tdt"], b["sdt"], b["tdt"], a["sdn"], a["tdn"], b["sdn"], b["tdn"]])
same = ((a["gf"] == b["gf"]) & (a["gs"] == b["gs"]) & (a["aid"] == b["aid"]) & (a["tgt"] == b["tgt"])
        & (a["kind"] == b["kind"]) & (b["ms"] - a["ms"] <= MAX_GAP_MS) & (b["ms"] > a["ms"])
        & (a["mag"] == b["mag"]) & (a["stam"] == b["stam"]) & (near >= 30)
        & (((a["pat"] | b["pat"]) & 3) == 0) & (a["cast"] != b["cast"])
        & (((a["smask"] ^ b["smask"]) & real) == 0) & (((a["tmask"] ^ b["tmask"]) & real) == 0))
a, b = a[same], b[same]
ff = fight_frame(meta())
large = ff.sizec.to_numpy()[a["gf"]] == 2
a, b = a[large], b[large]
lr = np.log(b["val"].astype(np.float64) / a["val"])
dc = (a["cmask"] ^ b["cmask"]) & real
print(len(a), "pairs of ticks from two casts, alike at the hit (large groups); median gap", int(np.median(b["ms"] - a["ms"])), "ms")
for name in EFFECTS:
    bit = np.uint64(1 << SRC_BITS[name])
    c = dc == bit
    n = dc == 0
    gained = (b["cmask"] & bit) != 0
    x = np.where(gained, lr, -lr)
    print(f"\n== {name}: cast made with it / cast made without ==")
    print(f"  all ticks: C n={int(c.sum()):6d} median {np.exp(np.median(x[c])):.4f} (no change {np.mean(np.abs(x[c]) < 0.002):.0%}; in 1.03-1.09: {np.mean((x[c] > np.log(1.03)) & (x[c] < np.log(1.09))):.0%})"
          f"   N n={int(n.sum()):7d} later/earlier {np.exp(np.median(lr[n])):.4f} (no change {np.mean(np.abs(lr[n]) < 0.002):.0%}; in 1.03-1.09: {np.mean((lr[n] > np.log(1.03)) & (lr[n] < np.log(1.09))):.0%})")
    rows = []
    for aid in np.unique(a["aid"][c]):
        s = c & (a["aid"] == aid)
        if s.sum() >= 25:
            rows.append((int(s.sum()), int(aid), float(np.exp(np.median(x[s]))), float(np.mean(np.abs(x[s]) < 0.002)),
                         float(np.exp(np.median(x[s & gained]))) if (s & gained).sum() >= 8 else float("nan"),
                         float(np.exp(np.median(x[s & ~gained]))) if (s & ~gained).sum() >= 8 else float("nan")))
    for cnt, aid, med, same_, g, f in sorted(rows, reverse=True)[:22]:
        print(f"    {names.get(aid, '')[:28]:28s} {aid:7d} n={cnt:5d}  {med:.4f}  no change {same_:.0%}  cast gained {g:.4f}  cast lost {f:.4f}")
