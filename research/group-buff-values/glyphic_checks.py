"""Checks behind section 4.10's text, after the draft's review: what makes the second estimate higher than the first, whether
the pairs whose strength alone changed read high because some skills climb by themselves, and who cast it. Writes
out/glyphic_checks.json (no names). Run after glyphic_strength.py. Usage: glyphic_checks.py"""
import collections
import glob
import json
import os

import numpy as np
import pandas as pd

from glyphic_strength import BIT, CAST_FIXED, NAME, casters, pulses, strength
from load import DATA, load
from pairs_lib import cluster_boot_median, fight_frame, load_pairs, meta
from reach import MIN_DUR, contexts

HERE = os.path.dirname(os.path.abspath(__file__))


def fac(x, log):
    lo, hi = cluster_boot_median(x.to_numpy(), log.to_numpy())
    return {"n": int(len(x)), "factor": float(np.exp(x.median())), "lo": float(np.exp(lo)), "hi": float(np.exp(hi))}


def main():
    m = meta()
    ff = fight_frame(m)
    sess, tab = pulses()
    raw = np.load(os.path.join(DATA, "_pairs.npy"), mmap_mode="r")
    df = load_pairs()
    df["ms"] = np.asarray(raw["ms"])
    df["sizec"] = ff.sizec.to_numpy()[df.gf]
    both = (np.asarray(raw["as"]) & np.asarray(raw["bs"]) & BIT) != 0
    d = df[df.clear & (df.sizec == 2)]
    res = {}
    # 1. the pooled medians, with the filter and the scaling of glyphic_strength.py
    mc = d[(d.cls == 1) & (d.name == "Major Courage")]
    g = mc.groupby("aid").lr.agg(["median", "size"])
    ans = (g[g["size"] >= 40]["median"] / mc.lr.median()).clip(0, 1.6)
    ans[ans.index.isin(list(CAST_FIXED))] = 1.0
    q = d[(d.cls == 1) & (d.name == NAME)].copy()
    q["st"] = strength(q.gf.to_numpy(), q.log.to_numpy(), q.ms.to_numpy() + np.where(q.gained, q.gap, 0), sess, tab)
    r = q.aid.map(ans)
    q = q[r.isna() | (r >= 0.5)]
    q["x"] = q.lr / np.maximum(q.aid.map(ans).fillna(1.0), 0.5)
    f = q[q.st >= 0.95]
    res["full_pooled"] = fac(f.x, f.log)
    res["full_mean"] = float(np.exp((f[f.gained].x.median() + f[~f.gained].x.median()) / 2))
    # 2. strength alone changed, and the skills that climb by themselves
    null = d[(d.cls == 0) & ~both[d.index]]
    drift = null.groupby("aid").lr.agg(["median", "size"])
    b = d[(d.cls == 0) & both[d.index]].copy()
    b["s0"] = strength(b.gf.to_numpy(), b.log.to_numpy(), b.ms.to_numpy(), sess, tab)
    b["s1"] = strength(b.gf.to_numpy(), b.log.to_numpy(), b.ms.to_numpy() + b.gap.to_numpy(), sess, tab)
    up = b[(b.s0 < 0.05) & (b.s1 >= 0.95)]
    res["grew"] = fac(up.lr, up.log)
    dr = up.aid.map(drift["median"][drift["size"] >= 100])
    res["grew_drifting_share"] = float((dr.abs() > 0.003).mean())
    still = up[dr.abs() <= 0.003]
    res["grew_no_drift"] = fac(still.lr, still.log)
    key = ["gf", "gs", "aid", "crit", "tick"]
    own = d[(d.cls == 0) & ~d.index.isin(up.index)].groupby(key).lr.agg(["median", "size"])
    own = own[own["size"] >= 5]["median"].rename("own").reset_index()
    j = up[key + ["lr", "log"]].merge(own, on=key)
    res["grew_against_own"] = fac(j.lr - j.own, j.log)
    top = up.aid.value_counts().head(3)
    print("most common skills of the 'grew' pairs:", [(int(a), int(n), round(float(np.exp(drift["median"].get(a, np.nan))), 4)) for a, n in top.items()])
    # 3. the estimates and the casters, over the trial boss fights that had it
    hits, _f, _l, _p = load()
    cx = np.asarray(contexts(ff))
    h = np.asarray(hits)
    h = h[(h["kind"] <= 5) & (h["boss"] == 1)]
    h = h[cx[h["gf"]] == "12 vet trial"]
    s = pd.Series(h["ms"]).groupby(h["gf"])
    keep = (s.max() - s.min()) / 1000.0 >= MIN_DUR
    h = h[np.isin(h["gf"], keep[keep].index.to_numpy())]
    val = h["val"].astype(float)
    on = (h["smask"] & BIT) != 0
    n = len(ff)
    T, O = np.bincount(h["gf"], weights=val, minlength=n), np.bincount(h["gf"], weights=val * on, minlength=n)
    had = np.flatnonzero((T > 0) & (O >= 0.05 * T))
    st = np.zeros(len(h))
    st[on] = strength(h["gf"][on], h["log"][on], h["ms"][on], sess, tab)
    st = np.where(np.isnan(st), np.nanmean(np.where(on, st, np.nan)), st)
    ra = pd.Series(h["aid"]).map(ans).to_numpy(dtype=float).copy()
    known, tick = ~np.isnan(ra), h["kind"] >= 2
    for k in (True, False):
        w = on & known & (tick == k)
        ra[~known & (tick == k)] = np.average(ra[w], weights=val[w])
    who = casters()
    cls, f0 = {}, 0
    for p in sorted(glob.glob(os.path.join(DATA, "*.npz"))):
        with open(p[:-4] + ".json", encoding="utf-8") as fh:
            e = json.load(fh)
        c = {x["key"]: x["class"] for x in e["players"]}
        for i in range(len(e["fights"])):
            if f0 + i in who:
                cls[f0 + i] = c.get(who[f0 + i], 0)
        f0 += len(e["fights"])

    def gain(lr, strg, fights):
        add = np.where(on, val * (1 - np.exp(-strg * lr * ra)), 0.0)
        a = np.bincount(h["gf"], weights=add, minlength=n)
        return float(a[fights].sum() / (T[fights].sum() - a[fights].sum()))
    one = np.ones(len(h))
    lall, lpool, lmean = float(q.x.median()), float(np.log(res["full_pooled"]["factor"])), float(np.log(res["full_mean"]))
    res["gain"] = {"pooled, no strength": gain(lall, one, had), "pooled at full, by strength": gain(lpool, st, had),
                   "mean of gained and faded, no strength": gain(lmean, one, had), "mean of gained and faded, by strength": gain(lmean, st, had)}
    names = collections.Counter(who.get(int(i), "") for i in had).most_common()
    logof = ff.log.to_numpy()
    res["casters"] = []
    for label, sel in (("first", [names[0][0]]), ("second", [names[1][0]]), ("rest", [k for k, _ in names[2:]])):
        fi = np.array([i for i in had if who.get(int(i), "") in sel])
        res["casters"].append({"who": label, "people": len(sel), "fights": len(fi), "logs": int(len(np.unique(logof[fi]))),
                               "uptime": float(O[fi].sum() / T[fi].sum()), "gain": gain(lmean, st, fi)})
    res["caster_class"] = {str(k): v for k, v in collections.Counter(cls.get(int(i), -1) for i in had).most_common()}
    with open(os.path.join(HERE, "out", "glyphic_checks.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
