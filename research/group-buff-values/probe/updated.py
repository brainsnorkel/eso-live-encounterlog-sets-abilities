"""An UPDATED line of a copy after its holder's death: did the copy stand in between? Pairs by the time from the death to it."""
import collections, json, os, sys
import numpy as np
sys.argv = ["x", sys.argv[1]]
HERE = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(HERE, "by_sign.py"), encoding="utf-8").read()
src = src[:src.index("ids = collections")]
exec(compile(src, "by_sign", "exec"))
rows = []
for n in SIZED:
    b = SRC_BITS[n]; m = np.uint64(1 << b); ok = crit_ok = np.asarray(ra["kind"]) % 2 == 1 if n in CRIT_ONLY else np.ones(len(ra), bool)
    lr = np.asarray(ra["logr"]).astype(float); ms = np.asarray(ra["ms"]); mb = ms + np.asarray(ra["gap"]); gs = np.asarray(ra["gs"]); log = a.log.to_numpy()
    fa, la, fc, lc = (np.asarray(x).astype(np.uint64) for x in (ra["as"], ra["bs"], rc["as"], rc["bs"]))
    if n in SISTER:
        s = np.uint64(1 << SRC_BITS[SISTER[n]]); ok = ok & ((fc & s) == 0) & ((lc & s) == 0)
    on = lambda x: (x & m) != 0
    one = (a.cls.to_numpy() == 1) & (a.name.to_numpy() == n) & a.clear.to_numpy()
    both = ok & one & (c.cls.to_numpy() == 1) & (c.name.to_numpy() == n)
    if both.sum() < 40: continue
    F = np.median(np.where(on(la[both]), lr[both], -lr[both]))
    if F < 0.02: continue
    false = ok & one & ~on(fa) & on(la) & on(fc) & on(lc) & (c.cls.to_numpy() == 0)
    by = collections.defaultdict(list)
    for g, t0, t1, k, how, aid in D[b]: by[g].append((t0, t1, k, how, aid))
    for i in np.flatnonzero(false):
        for t0, t1, k, how, aid in by.get(int(gs[i]), ()):
            if k == "death" and t0 <= ms[i] < t1: rows.append((n, aid, how, t1 <= mb[i], (t1 - t0) / 1000, (ms[i] - t0) / 1000, 1 - lr[i] / F, int(log[i])))
for how, ended in (("UPDATED", True), ("UPDATED", False), ("DIED", False), ("LISTED", False), ("FADED", False)):
    r = [x for x in rows if x[2] == how and x[3] == ended]
    print(f"\ndeath > {how}{'' if ended else ', another copy came first'}: {len(r)} pairs")
    for lo, hi in ((0, 10), (10, 20), (20, 40), (40, 80), (80, 1e9)):
        y = [x for x in r if lo <= x[5] < hi]
        if y: v = np.array([x[6] for x in y]); print(f"   first hit {lo}-{hi:.0f} s after the death: n={len(y):3d} logs={len({x[7] for x in y}):2d}  median {np.median(v):5.2f}; as if gone (<0.5) {np.mean(v < 0.5):.0%}", dict(collections.Counter((x[0], x[1]) for x in y).most_common(4)))
