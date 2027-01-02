"""For every pair of hits that the rule of outlast.py reads anew: by the id, and by what ended the stretch without lines, how many
of the pairs behave as if the effect had gone. The controls are pairs of the same effects and the same gaps in which no line is in
doubt: the effect on at both hits (how often such a pair reads as gone by chance), and the effect coming on (how often it reads so when it
had gone). From the three the share of stretches in which it had gone. Usage: signs.py <old folder>   (in the new scan's folder)"""
import collections, os, sys
import numpy as np
sys.argv = ["x", sys.argv[1]]
HERE = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(HERE, "by_sign.py"), encoding="utf-8").read()
src = src[:src.index("print(\"stretches by effect")] + src[src.index("lr = np.asarray"):src.index("ids = collections")]
exec(compile(src, "by_sign", "exec"))
gap = np.asarray(ra["gap"]); rows = []; ctrl = {}
npl = [np.asarray(f.n_pl == 0) for f in (a, c)]
for n in SIZED:
    b = SRC_BITS[n]; m = np.uint64(1 << b); ok = crit.copy() if n in CRIT_ONLY else np.ones(len(lr), bool)
    if n in SISTER:
        s = np.uint64(1 << SRC_BITS[SISTER[n]]); ok &= ((fc & s) == 0) & ((lc & s) == 0)
    on = lambda x: (x & m) != 0
    both = ok & (cls[0] == 1) & (cls[1] == 1) & (nm[0] == n) & (nm[1] == n) & clear[0] & clear[1]
    if both.sum() < 40: continue
    came = both & ~on(fa) & on(la); F = np.median(np.where(on(la[both]), lr[both], -lr[both]))
    if F < 0.02: continue
    null = ok & (cls[0] == 0) & (cls[1] == 0) & on(fa) & on(la) & clear[0] & npl[0]
    q = np.quantile(gap[came], [0, .33, .67, 1]) if came.sum() > 100 else np.array([0, 1e9])
    for lo, hi in zip(q[:-1], q[1:]):
        w = (gap >= lo) & (gap <= hi)
        x, y = 1 - lr[null & w] / F, 1 - lr[came & w] / F
        ctrl[(n, lo)] = (hi, np.mean(x < .5) if len(x) else np.nan, np.mean(y < .5) if len(y) else np.nan, len(x), len(y))
    false = ok & (cls[0] == 1) & (nm[0] == n) & clear[0] & ~on(fa) & on(la) & on(fc) & on(lc) & (cls[1] == 0)
    by = collections.defaultdict(list)
    for g, t0, t1, k, how, aid in D[b]: by[g].append((t0, t1, k, how, aid))
    for i in np.flatnonzero(false):
        for t0, t1, k, how, aid in by.get(int(gs[i]), ()):
            if t0 <= ms[i] < t1:
                z = [v for (nn, lo), v in ctrl.items() if nn == n and lo <= gap[i] <= v[0]] or [v for (nn, lo), v in ctrl.items() if nn == n][-1:]
                rows.append((n, aid, k, how + ("" if t1 <= mb[i] else "*"), 1 - lr[i] / F, z[0][1], z[0][2], int(log[i]), F, lr[i]))
def show(head, r):
    v = np.array([x[4] for x in r]); c0 = np.nanmean([x[5] for x in r]); c1 = np.nanmean([x[6] for x in r]); o = np.mean(v < .5)
    print(f"  {head:66s} n={len(r):4d} logs={len({x[7] for x in r}):3d} median {np.median(v):5.2f}  gone {o:4.0%}, control on {c0:4.0%}, control came {c1:4.0%} -> had gone {min(1, max(0, (o - c0) / (c1 - c0))):4.0%}")
print("* = another copy came first. By sign, all effects")
g = collections.defaultdict(list)
for r in rows: g[(r[2], r[3])].append(r)
for k, r in sorted(g.items(), key=lambda x: -len(x[1])):
    if len(r) >= 10: show(" > ".join(k), r)
print("By id of the stretch and sign")
g = collections.defaultdict(list)
for r in rows: g[(r[0], r[1], r[2], r[3].rstrip("*"))].append(r)
for k, r in sorted(g.items(), key=lambda x: (x[0][2] != "listed", x[0][0], -len(x[1]))):
    if len(r) >= 5: show(f"{k[0]} {k[1]}  {k[2]} > {k[3]}", r)
