"""Resonating Glyphic's value with its strength taken into account: the second estimate beside uplift.py's.

The buff's size follows the glyphic's health, which the log writes on every pulse of it (glyphic_pulses.py keeps the
pulses: data/_glyphic_pulses.pkl). The health in the log runs down as players damage the glyphic, and the buff grows
as it does: the glyphic's own heal goes from nothing at full logged health to its most at none (glyphic_run/probe/spawn_strength.py). So
strength = 1 - logged health. In its first second the buff stands on the group at almost no strength, and uplift.py's
one factor averages those pairs in. Here:

  factor     at full strength (0.95 or more): the mean of the gained and the faded pairs' medians, each weighted alike,
             because four fifths of the full-strength pairs are faded ones and faded pairs read low for every buff
  a hit      exp(strength at the hit x that factor's log x how the hit's ability answers Major Courage)

'as uplift' uses every pair at strength 1. It reads 0.91% where uplift.py gives 0.83% in the trial fights that had it, because
this script gives every player one factor and a skill with few pairs the full effect; uplift.py does neither. Writes out/glyphic_strength.json. Usage: glyphic_strength.py"""
import glob
import json
import os
import pickle

import numpy as np
import pandas as pd

from load import DATA, load
from pairs_lib import cluster_boot_median, fight_frame, load_pairs, meta
from reach import MIN_DUR, contexts
from watch import SRC_BITS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
NAME = "Resonating Glyphic"
BIT = np.uint64(1 << SRC_BITS[NAME])
CAST_FIXED = {40385, 182989}        # uplift.py
OFF = 10**11
STALE = 1300                        # a pulse comes every 1,016 ms


def pulses():
    """Per log index: (sorted session-and-time keys, strength)."""
    raw = pickle.load(open(os.path.join(DATA, "_glyphic_pulses.pkl"), "rb"))
    sess, tab = [], {}
    for i, p in enumerate(sorted(glob.glob(os.path.join(DATA, "*.npz")))):
        with open(p[:-4] + ".json", encoding="utf-8") as fh:
            d = json.load(fh)
        sess += [f["session"] for f in d["fights"]]
        if d["log"] in raw:
            a = np.array(raw[d["log"]], float)
            k = a[:, 0] * OFF + a[:, 1]
            o = np.argsort(k, kind="stable")
            tab[i] = (k[o], a[o, 3])
    return np.array(sess, dtype=np.int64), tab


def strength(gf, log, ms, sess, tab):
    out = np.full(len(gf), np.nan)
    for li in np.unique(log):
        if li not in tab:
            continue
        t, v = tab[li]
        s = log == li
        k = sess[gf[s]] * OFF + ms[s]
        i = np.searchsorted(t, k, side="right") - 1
        j = np.maximum(i, 0)
        out[s] = np.where((i >= 0) & (k - t[j] <= STALE), v[j], np.nan)
    return out


def casters():
    """Fight index (load.py's order) -> the hashed key of the player whose glyphic put the buff on most often there."""
    own, f0 = {}, 0
    for p in sorted(glob.glob(os.path.join(DATA, "*.npz"))):
        with open(p[:-4] + ".json", encoding="utf-8") as fh:
            d = json.load(fh)
        c = {}
        for f, side, b, src, n in d["prov"]:
            if side == 1 and b == SRC_BITS[NAME] and src >= 0:
                c.setdefault(f, {}).setdefault(d["players"][src]["key"], 0)
                c[f][d["players"][src]["key"]] += n
        for f, x in c.items():
            own[f0 + f] = max(x, key=x.get)
        f0 += len(d["fights"])
    return own


def main():
    own = casters()
    hits, _f, logs, _p = load()
    ff = fight_frame(meta())
    ctx_of = contexts(ff).to_numpy() if hasattr(contexts(ff), "to_numpy") else np.asarray(contexts(ff))
    sess, tab = pulses()
    assert len(sess) == len(ff)
    raw = np.load(os.path.join(DATA, "_pairs.npy"), mmap_mode="r")
    df = load_pairs()
    df["ms"] = np.asarray(raw["ms"])
    df["sizec"] = ff.sizec.to_numpy()[df.gf]
    df = df[df.clear & (df.sizec == 2) & (df.cls == 1)]
    mc = df[df.name == "Major Courage"]
    g = mc.groupby("aid").lr.agg(["median", "size"])
    g = g[g["size"] >= 40]["median"]
    answer = {int(a): float(np.clip(v / mc.lr.median(), 0, 1.6)) for a, v in g.items()}
    for a in CAST_FIXED:
        if a in answer:
            answer[a] = 1.0
    d = df[df.name == NAME].copy()
    d["st"] = strength(d.gf.to_numpy(), d.log.to_numpy(), d.ms.to_numpy() + np.where(d.gained, d.gap, 0), sess, tab)
    r = d.aid.map(answer)
    d = d[r.isna() | (r >= 0.5)]
    d["x"] = d.lr / np.maximum(d.aid.map(answer).fillna(1.0), 0.5)
    full = d[d.st >= 0.95]
    gn, fd = full[full.gained], full[~full.gained]
    lr_full = (gn.x.median() + fd.x.median()) / 2
    lr_all = d.x.median()
    res = {"factor_full": float(np.exp(lr_full)), "factor_all": float(np.exp(lr_all)), "full_gained": int(len(gn)), "full_faded": int(len(fd))}
    # the interval of the factor itself, by logs, gained and faded alike
    rng = np.random.default_rng(11)
    ids = full.log.unique()
    by = {i: q for i, q in full.groupby("log")}
    boots = []
    for _ in range(400):
        q = pd.concat([by[i] for i in rng.choice(ids, len(ids))])
        if q.gained.any() and (~q.gained).any():
            boots.append((q[q.gained].x.median() + q[~q.gained].x.median()) / 2)
    res["factor_full_ci"] = [float(np.exp(v)) for v in np.percentile(boots, [2.5, 97.5])]
    print(json.dumps(res))
    h = np.asarray(hits)
    h = h[(h["kind"] <= 5) & (h["boss"] == 1)]
    for ctx in ("12 vet trial", "2-4 vet", "2-4 normal"):
        hs = h[ctx_of[h["gf"]] == ctx]
        s = pd.Series(hs["ms"]).groupby(hs["gf"])
        keep = (s.max() - s.min()) / 1000.0 >= MIN_DUR
        hs = hs[np.isin(hs["gf"], keep[keep].index.to_numpy())]
        val = hs["val"].astype(float)
        on = (hs["smask"] & BIT) != 0
        if not on.any():
            continue
        st = np.zeros(len(hs))
        st[on] = strength(hs["gf"][on], hs["log"][on], hs["ms"][on], sess, tab)
        unknown = np.isnan(st)
        st[unknown] = np.nanmean(np.where(on, st, np.nan))
        ra = pd.Series(hs["aid"]).map(answer).to_numpy(dtype=float).copy()
        known, tick = ~np.isnan(ra), hs["kind"] >= 2
        for k in (True, False):
            w = on & known & (tick == k)
            ra[~known & (tick == k)] = np.average(ra[w], weights=val[w])
        out = {"unknown_strength": float(unknown.sum() / on.sum()), "mean_strength": float(np.average(st[on], weights=val[on])),
               "reach": float(val[on].sum() / val.sum())}
        fi, inv = np.unique(hs["gf"], return_inverse=True)
        flog = np.zeros(len(fi), dtype=int)
        flog[inv] = hs["log"]
        tot = np.bincount(inv, weights=val)
        onv = np.bincount(inv, weights=val * on)
        for tag, lr, strg in (("strength", lr_full, st), ("as uplift", lr_all, np.ones(len(hs)))):
            f = np.exp(strg * lr * ra)
            add = np.where(on, val * (1 - 1 / f), 0.0)
            base = val - add
            o = {"factor": float(np.average(f[on], weights=val[on])), "kept": float(add.sum() / (val.sum() - add.sum())),
                 "full": float((base * np.exp(lr * ra)).sum() / base.sum() - 1)}
            a = np.bincount(inv, weights=add)
            for nm, sel in (("", np.ones(len(fi), bool)), ("b", onv / tot >= 0.05)):
                lg, li = np.unique(flog[sel], return_inverse=True)
                A, T = np.bincount(li, weights=a[sel]), np.bincount(li, weights=tot[sel])
                pk = rng.integers(0, len(lg), size=(400, len(lg)))
                q = A[pk].sum(1) / (T[pk].sum(1) - A[pk].sum(1))
                o[nm + "ci"] = [float(v) for v in np.percentile(q, [2.5, 97.5])]
                if nm:                        # the fights of the person who cast it in most of them, and the others'
                    who = np.array([own.get(int(f), "") for f in fi[sel]])
                    names, cnt = np.unique(who[who != ""], return_counts=True)
                    top = who == names[cnt.argmax()]
                    o["by_caster"] = {k: {"fights": int(t.sum()), "logs": len(np.unique(flog[sel][t])), "people": len(np.unique(who[t])),
                                          "uptime": float(onv[sel][t].sum() / tot[sel][t].sum()),
                                          "bret": float(a[sel][t].sum() / (tot[sel][t].sum() - a[sel][t].sum()))}
                                      for k, t in (("top", top), ("others", ~top)) if t.any()}
                if nm:
                    o["bret"] = float(A.sum() / (T.sum() - A.sum()))
                    out.update({"bfights": int(sel.sum()), "fights": len(fi), "blogs": len(lg), "bup": float(onv[sel].sum() / tot[sel].sum()),
                                "bup_by_fight": [float(v) for v in np.percentile((onv / tot)[sel], [25, 50, 75])]})
            out[tag] = o
        res[ctx] = out
        print(ctx, json.dumps(out, indent=1))
    with open(os.path.join(OUT, "glyphic_strength.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)


if __name__ == "__main__":
    main()
