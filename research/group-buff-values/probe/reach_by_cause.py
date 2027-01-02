"""How far each half of the new rule moves the uptime of what stands on the attacker: share of boss damage under the effect.
Usage: reach_by_cause.py <v0.7 folder> <deaths-only folder> <new folder>   (issue #680)"""
import os, re, sys, json, importlib
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, S)
import numpy as np, pandas as pd
import load as L, pairs_lib
from reach import contexts
from watch import SRC_BITS
u = np.uint64
J = {"Major Brutality or Sorcery": ("Major Brutality", "Major Sorcery"), "Major Savagery or Prophecy": ("Major Savagery", "Major Prophecy"),
     "Minor Courage": ("Minor Courage",), "Major Berserk": ("Major Berserk",), "Minor Berserk": ("Minor Berserk",), "Lucent Echoes": ("Lucent Echoes",),
     "Minor Slayer": ("Minor Slayer",), "Exploiter": ("Exploiter",)}
out = {}
for tag, f in zip(("v0.7", "deaths", "new"), sys.argv[1:4]):
    d = os.path.join(f, "data")
    meta = json.load(open(os.path.join(d, os.path.basename(L.CACHE_META)), encoding="utf-8"))
    ff = pairs_lib.fight_frame(meta)
    ctx = contexts(ff); ctx = ctx.to_numpy() if hasattr(ctx, "to_numpy") else np.asarray(ctx)
    ver = ff.version.str.extract(r"(\d+\.\d+)$")[0].fillna("?").to_numpy()
    h = np.load(os.path.join(d, os.path.basename(L.CACHE)), mmap_mode="r")
    sel = np.flatnonzero((h["boss"] == 1) & (h["kind"] <= 5))
    gf, sm, val = h["gf"][sel], h["smask"][sel].astype(u), h["val"][sel].astype(float)
    for c in ("12 vet trial", "2-4 vet"):
        for v in ("all", "11.2", "11.3", "12.0", "12.1"):
            m = (ctx[gf] == c) & ((ver[gf] == v) | (v == "all"))
            t = val[m].sum()
            for n, parts in J.items():
                if any(p not in SRC_BITS for p in parts): continue
                b = u(0)
                for p in parts: b |= u(1 << SRC_BITS[p])
                out[(c, n, v, tag)] = val[m & ((sm & b) != 0)].sum() / t
s = pd.Series(out).unstack()[["v0.7", "deaths", "new"]]
print((s * 100).round(1).to_string())
