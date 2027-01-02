"""Which later line can be trusted to say that an effect stood on through a stretch without lines? The pairs of rule_test.py,
split by what began the stretch and what ended it. 1.0 in the last column: the pair behaves as if the effect had stood all along;
0.0: as if it had been gone. Usage: by_sign.py <old folder>   (run in the new scan's folder)"""
import collections, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(HERE); sys.path.insert(0, R)
import pairs_lib
from watch import SRC_BITS, SRC_NAMES, SRC_PLACEBO
CRIT_ONLY = {"Major Force", "Minor Force", "Lucent Echoes", "Fated Fortune"}
SISTER = {"Major Brutality": "Major Sorcery", "Major Sorcery": "Major Brutality", "Minor Brutality": "Minor Sorcery", "Minor Sorcery": "Minor Brutality"}
SIZED = [n for n in SRC_BITS if n not in SRC_PLACEBO and n not in ("Major Savagery", "Minor Savagery", "Major Prophecy", "Minor Prophecy", "Empower", "Exploiter", "Sul-Xan's Torment", "Seething Fury", "Bound Armaments", "Minor Slayer")]
def read(folder):
    pairs_lib.DATA = os.path.join(folder, "data"); return pairs_lib.load_pairs()
a, c = read(sys.argv[1]), read(R)
ra, rc = (np.load(os.path.join(f, "data", "_pairs.npy"), mmap_mode="r") for f in (sys.argv[1], R))
meta = json.load(open(os.path.join(R, "data", "_all_meta.json"), encoding="utf-8"))
p0 = {}
for g, p in enumerate(meta["players"]): p0.setdefault(p["log"], g)
st = json.load(open(os.path.join(R, "data", "_doubt.json")))
D = collections.defaultdict(list)
for log, src, bit, kind, t0, t1, how, aid, ses in st:
    if src >= 0: D[bit].append((p0[log] + src, t0, t1, kind, how, aid))
print("stretches by effect: what began them > what ended them: number, median seconds")
for n in ("Major Brutality", "Major Sorcery", "Minor Slayer", "Powerful Assault", "Minor Courage", "Lucent Echoes", "Minor Force", "Major Berserk", "Minor Berserk", "Major Savagery"):
    cnt = collections.defaultdict(list)
    for g, t0, t1, k, how, aid in D[SRC_BITS[n]]: cnt[(k, how)].append((t1 - t0) / 1000)
    print(" ", n + ":", "; ".join(f"{k} > {h} {len(v)}, {np.median(v):.0f}" for (k, h), v in sorted(cnt.items(), key=lambda x: -len(x[1]))[:8]))
lr = np.asarray(ra["logr"]).astype(float); ms = np.asarray(ra["ms"]); mb = ms + np.asarray(ra["gap"]); gs = np.asarray(ra["gs"])
fa, la, fc, lc = (np.asarray(x).astype(np.uint64) for x in (ra["as"], ra["bs"], rc["as"], rc["bs"]))
crit = a.crit.to_numpy() == 1; log = a.log.to_numpy(); pool = collections.defaultdict(list)
clear = a.clear.to_numpy(), c.clear.to_numpy(); cls = a.cls.to_numpy(), c.cls.to_numpy(); nm = a.name.to_numpy(), c.name.to_numpy()
ids = collections.defaultdict(collections.Counter)
print("\npairs: effect, stretch > its end, n, logs, median factor, and 1 = stood all along / 0 = had gone")
for n in SIZED:
    b = SRC_BITS[n]; m = np.uint64(1 << b); ok = crit.copy() if n in CRIT_ONLY else np.ones(len(lr), bool)
    if n in SISTER:
        s = np.uint64(1 << SRC_BITS[SISTER[n]]); ok &= ((fc & s) == 0) & ((lc & s) == 0)
    on = lambda x: (x & m) != 0
    both = ok & (cls[0] == 1) & (cls[1] == 1) & (nm[0] == n) & (nm[1] == n) & clear[0] & clear[1]
    F = np.median(np.where(on(la[both]), lr[both], -lr[both])) if both.sum() >= 40 else np.nan
    false = ok & (cls[0] == 1) & (nm[0] == n) & clear[0] & ~on(fa) & on(la) & on(fc) & on(lc) & (cls[1] == 0)
    found = ok & (cls[0] == 0) & ~on(fa) & ~on(la) & on(fc) & ~on(lc) & (cls[1] == 1) & clear[1]
    if not D[b] or not (false.any() or found.any()): continue
    by = collections.defaultdict(list)
    for g, t0, t1, k, how, aid in D[b]: by[g].append((t1, t0, k, how, aid))
    for sel, sign in ((false, 1), (found, -1)):
        got = collections.defaultdict(list)
        for i in np.flatnonzero(sel):
            cover = [(k, how, t1 <= mb[i], aid) for t1, t0, k, how, aid in by.get(int(gs[i]), ()) if t0 <= ms[i] < t1]
            hit = [x for x in cover if x[2]] or cover
            got[" + ".join(sorted({f"{k} > {h}" + ("" if e else ", another copy came") for k, h, e, _ in hit})) or "?"].append(i)
            ids[n].update(x[3] for x in hit)
        for k, v in sorted(got.items(), key=lambda x: -len(x[1])):
            v = np.array(v); x = lr[v] * sign
            stood = 1 - np.median(x) / F if sign == 1 else np.median(x) / F
            pool[(k)].append((n, x / F if sign == 1 else 1 - x / F, log[v]))
            if len(v) >= 5: print(f"  {n:20s} F x{np.exp(F):.3f}  {k:62s} n={len(v):4d} logs={len(np.unique(log[v])):3d}  x{np.exp(np.median(x)):.4f}  {stood:5.2f}")
print("\nall effects with a factor over 2%, each pair in units of its effect's factor (1 = stood, 0 = gone)")
for k, v in sorted(pool.items(), key=lambda x: -sum(len(y[1]) for y in x[1])):
    x = np.concatenate([1 - y[1] for y in v if np.isfinite(y[1]).all()] or [np.zeros(0)]); l = np.concatenate([y[2] for y in v if np.isfinite(y[1]).all()] or [np.zeros(0)])
    if len(x) >= 8:
        lo, hi = pairs_lib.cluster_boot_median(x, l); print(f"  {k:62s} n={len(x):4d} logs={len(np.unique(l)):3d}  median {np.median(x):5.2f} [{lo:.2f}, {hi:.2f}]")
print({k: dict(v.most_common(4)) for k, v in ids.items()})
