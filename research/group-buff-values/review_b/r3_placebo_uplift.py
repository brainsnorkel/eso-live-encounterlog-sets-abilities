"""Review B, test 3: push placebo effects (which the damage formula does not
read) through uplift.py's 'person' machinery, unchanged: per-person median
factor from that person's pairs (15+), else the group-size median, then
f = max(f, 1), added = value * (1 - 1/f), realized = added / (total - added).
Also the same without the max(f, 1) floor, and the log bootstrap interval as
uplift.py computes it. Real 'person' effects are run beside them.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np
import pandas as pd

from load import CACHE
from pairs_lib import fight_frame, load_pairs, meta
from reach import MIN_DUR, contexts
from watch import SRC_BITS, TGT_BITS

PLACEBO = ["Minor Vitality", "Major Heroism", "Minor Heroism", "Minor Resolve", "Major Resolve", "Minor Protection",
           "Major Expedition", "Major Evasion", "Major Defile", "Minor Maim", "Major Maim", "Taunt",
           "Off Balance Immunity", "Minor Lifesteal", "Minor Magickasteal", "Minor Cowardice"]
REAL = ["Major Courage", "Minor Courage", "Powerful Assault", "Pearlescent Ward", "Major Slayer",
        "Minor Berserk", "Off Balance", "Touch of Z'en"]


def bit(mask, table, name):
    return ((mask >> np.uint64(table[name])) & np.uint64(1)).astype(bool)


def main():
    m = meta()
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    keys = np.array([p["key"] for p in m["players"]])
    uniq, person_of_gs = np.unique(keys, return_inverse=True)
    nlogs = int(ff["log"].max()) + 1

    pr = load_pairs()
    pr = pr[(pr.cls.isin([1, 2])) & pr.clear].merge(ff[["gf", "sizec"]], on="gf", how="left")
    pr["person"] = person_of_gs[pr.gs.to_numpy()]
    person_f = {}
    for name in PLACEBO + REAL:
        d = pr[pr.name == name]
        arr = np.full(len(uniq), np.nan)
        g = d.groupby("person").lr.agg(["median", "size"])
        g = g[g["size"] >= 15]
        arr[g.index.to_numpy()] = np.exp(g["median"].to_numpy())
        dflt = {s: (float(np.exp(d.lr[d.sizec == s].median())) if (d.sizec == s).sum() >= 40 else np.nan) for s in (1, 2)}
        person_f[name] = (arr, dflt, len(g))
    del pr

    h = np.load(CACHE, mmap_mode="r")
    cols = ["gf", "gs", "boss", "kind", "val", "smask", "tmask", "ms", "log"]
    ctx_of = ff.ctx.to_numpy()
    gf_all = np.asarray(h["gf"])
    kind_all = np.asarray(h["kind"])
    rows = []
    rng = np.random.default_rng(11)
    for ctx in ("12 vet trial", "2-4 vet"):
        size = 2 if ctx.startswith("12") else 1
        sel = (ctx_of[gf_all] == ctx) & (kind_all <= 5) & (np.asarray(h["boss"]) == 1)
        idx = np.nonzero(sel)[0]
        hs = {c: np.asarray(h[c][idx]) for c in cols}
        first = pd.Series(hs["ms"]).groupby(hs["gf"]).min()
        last = pd.Series(hs["ms"]).groupby(hs["gf"]).max()
        keep = ((last - first) / 1000.0 >= MIN_DUR)
        k = np.isin(hs["gf"], keep[keep].index.to_numpy())
        hs = {c: v[k] for c, v in hs.items()}
        val = hs["val"].astype(np.float64)
        total = val.sum()
        pid = person_of_gs[hs["gs"]]
        for name in PLACEBO + REAL:
            table = SRC_BITS if name in SRC_BITS else TGT_BITS
            on = bit(hs["smask"] if name in SRC_BITS else hs["tmask"], table, name)
            arr, dflt, npp = person_f[name]
            if not on.any() or np.isnan(dflt.get(size, np.nan)):
                continue
            f0 = arr[pid]
            f0 = np.where(np.isnan(f0), dflt[size], f0)
            out = {"ctx": ctx, "effect": name, "placebo": name in PLACEBO, "reach": (val * on).sum() / total,
                   "people_with_own_factor": npp, "default": dflt[size]}
            for label, f in (("clip", np.maximum(f0, 1.0)), ("noclip", f0),
                             ("default_only", np.full(len(f0), max(dflt[size], 1.0)))):
                added = np.where(on, val * (1 - 1 / f), 0.0)
                a = added.sum()
                out[label] = a / (total - a)
                if label == "clip":
                    al = np.bincount(hs["log"], weights=added, minlength=nlogs)
                    tl = np.bincount(hs["log"], weights=val, minlength=nlogs)
                    ii = np.nonzero(tl > 0)[0]
                    picks = rng.integers(0, len(ii), size=(400, len(ii)))
                    A = al[ii][picks].sum(axis=1)
                    T = tl[ii][picks].sum(axis=1)
                    out["lo"], out["hi"] = np.percentile(A / (T - A), [2.5, 97.5])
                    # weighted mean factor where on
                    out["factor_w"] = float(np.average(f[on], weights=val[on]))
            rows.append(out)
    res = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    pct = "{:.2%}".format
    print(res.to_string(index=False, formatters={"reach": pct, "clip": pct, "noclip": pct, "default_only": pct,
                                                 "lo": pct, "hi": pct, "factor_w": "{:.4f}".format,
                                                 "default": "{:.4f}".format}))
    res.to_csv(os.path.join(HERE, "r3_placebo_uplift.csv"), index=False)


if __name__ == "__main__":
    main()
