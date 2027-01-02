"""Print the raw effect lines around a few Minor Breach pairs (large groups,
8,000-11,000 of other armour debuffs standing, on a boss): what did the log
write on that target between the two hits? Unit ids only, no names.
Usage: raw_probe.py [log index] [how many of each]"""
import os
import sys

import numpy as np

from load import load
from local_inputs import splits
from pairs_lib import fight_frame, load_pairs, meta
from uplift import ARMOUR, bit
from watch import TGT_BITS

m = meta()
ff = fight_frame(m)
pr = load_pairs()
pr = pr[(pr.cls == 1) & pr.clear & (pr.name == "Minor Breach")].merge(ff[["gf", "sizec", "difficulty"]], on="gf", how="left")
tm = pr.t_other.to_numpy().astype(np.uint64)
S = np.zeros(len(pr))
for n_, v in ARMOUR.items():
    S += v * bit(tm, TGT_BITS, n_)
pr["S_o"] = S
pr = pr[(pr.sizec == 2) & (pr.S_o >= 8000) & (pr.S_o < 11000) & (pr.boss == 1) & pr.gained]
pr["nochange"] = pr.lr.abs() < 0.004
raw_pairs = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "_pairs.npy"))
by_log = pr.groupby("log").size().sort_values(ascending=False)
li = int(sys.argv[1]) if len(sys.argv) > 1 else int(by_log.index[0])
k = int(sys.argv[2]) if len(sys.argv) > 2 else 3
d = pr[pr.log == li]
print("log", li, m["logs"][li], ":", len(d), "pairs;", int(d.nochange.sum()), "no change")
pick = list(d[d.nochange].index[:: max(1, int(d.nochange.sum()) // k)][:k]) + list(d[~d.nochange].index[:: max(1, int((~d.nochange).sum()) // k)][:k])
want = []
for i in pick:
    row = pr.loc[i]
    # the pair's ms is not in the frame: find it in the pair table by its position
    want.append((i, row))
# pairs_lib keeps the pair table's order, and merge keeps the left order of the filtered rows: recover ms via a second load
full = load_pairs()
full = full[(full.cls == 1) & full.clear & (full.name == "Minor Breach")]
ms_all = raw_pairs["ms"][full.index.to_numpy()]
full = full.assign(ms=ms_all).merge(ff[["gf", "sizec"]], on="gf", how="left")
targets = []
for i, row in want:
    r = full.iloc[i] if i < len(full) else None
    targets.append((int(r.ms), int(r.gap), int(r.aid), int(r.val), bool(abs(r.lr) < 0.004), float(np.exp(r.lr))))
print("picked (ms, gap, ability, first value, no change, factor):", targets)

path = os.path.join(splits(), m["logs"][li] + ".log")
names = {}
lines = []
lo = min(t[0] for t in targets) - 12000
hi = max(t[0] + t[1] for t in targets) + 2000
with open(path, "rb") as f:
    for raw in f:
        c1 = raw.find(b",")
        c2 = raw.find(b",", c1 + 1)
        typ = raw[c1 + 1:c2] if c2 > 0 else b""
        if typ == b"ABILITY_INFO":
            p = raw.split(b",", 4)
            names[p[2]] = p[3].strip(b'"').decode("utf-8", "replace")
            continue
        if typ not in (b"EFFECT_CHANGED", b"COMBAT_EVENT"):
            continue
        ms = int(raw[:c1])
        if lo <= ms <= hi:
            lines.append((ms, typ, raw))
FOLLOW = set(ARMOUR) | {"Sundered"}
for ms0, gap, aid, val, same, factor in targets:
    src = tgt = None
    for ms, typ, raw in lines:
        if typ == b"COMBAT_EVENT" and ms == ms0:
            p = raw.rstrip().split(b",")
            if int(p[8]) == aid and int(p[5]) == val and p[19] != b"*":
                src, tgt = p[9], p[19]
                break
    print(f"\n--- pair at {ms0} (+{gap} ms), ability {aid} {names.get(str(aid).encode(), '?')}, factor {factor:.4f}, {'NO CHANGE' if same else 'changed'}; attacker unit {src}, target unit {tgt}")
    if tgt is None:
        print("    (hit not found)")
        continue
    for ms, typ, raw in lines:
        if not (ms0 - 9000 <= ms <= ms0 + gap + 300):
            continue
        p = raw.rstrip().split(b",")
        if typ == b"EFFECT_CHANGED":
            t = p[16] if p[16] != b"*" else p[6]
            nm = names.get(p[5], "")
            if t == tgt and nm in FOLLOW:
                print(f"    {ms - ms0:+7d}  {p[2].decode():8s} {nm:20s} id {p[5].decode():7s} caster {p[6].decode():6s} stacks {p[3].decode()}")
        elif p[9] == src and p[19] == tgt and int(p[8]) == aid and ms0 - 4500 <= ms:
            print(f"    {ms - ms0:+7d}  HIT {p[2].decode():18s} value {p[5].decode():7s} target health {p[20].decode() if len(p) > 20 else ''}")
