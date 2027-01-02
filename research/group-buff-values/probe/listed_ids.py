"""Each followed ability id that a PLAYER_INFO ever lists: how much of the damage was dealt under it with no caster's copy, and
whether casters' lines name it too. Usage: listed_ids.py   (in the new scan's folder, after doubt_run.py)"""
import collections, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(HERE); sys.path.insert(0, R)
from watch import SRC_NAMES
meta = json.load(open(os.path.join(R, "data", "_all_meta.json"), encoding="utf-8")); p0 = {}
for g, p in enumerate(meta["players"]): p0.setdefault(p["log"], g)
h = np.load(os.path.join(R, "data", "_all_hits.npy"), mmap_mode="r")
large = np.array([f["size"] == "large" and f["difficulty"] == "VETERAN" and f["trial"] for f in meta["fights"]])
boss = (np.asarray(h["boss"]) == 1) & large[np.asarray(h["gf"])]
gs, ms, val = (np.asarray(h[c])[boss] for c in ("gs", "ms", "val")); o = np.lexsort((ms, gs)); gs, ms, val = gs[o], ms[o], val[o].astype(np.int64)
cum = np.concatenate(([0], np.cumsum(val))); key = gs.astype(np.int64) * 10**9 + ms
st = json.load(open(os.path.join(R, "data", "_doubt.json"))); d = collections.defaultdict(lambda: [0, 0, set(), 0])
idst = collections.Counter()
for n in meta["logs"]:
    for a, v in json.load(open(os.path.join(R, "data", n + ".json"), encoding="utf-8"))["idstat"].items(): idst[int(a)] += v[0]
for log, src, bit, kind, t0, t1, how, aid, ses in st:
    if src < 0 or kind == "death": continue
    g = p0[log] + src; i, j = np.searchsorted(key, (g * 10**9 + t0, g * 10**9 + t1)); x = d[(SRC_NAMES[bit], aid)]
    x[0] += int(cum[j] - cum[i]); x[1] += 1; x[2].add(meta["players"][g]["key"]); x[3] += t1 - t0
tot = int(cum[-1]); print("name | id | share of trial boss damage under it | stretches | players | copies casters opened in combat")
for (n, a), v in sorted(d.items(), key=lambda x: (x[0][0], -x[1][0])):
    if v[0] / tot >= 0.0002: print(f"{n} | {a} | {100 * v[0] / tot:.2f}% | {v[1]} | {len(v[2])} | {idst[a]}")
