"""Review B, test 2: sensitivity of the per-hit factors measured from single-flip pairs.

For a set of real effects and placebos (large groups; critical hits only for
the critical-damage effects, all hits otherwise), the factor as effects.py
computes it (median over pairs) against:
  - gain-only, fade-only and the drift-cancelling mean of the two medians
  - damage-weighted median (weights: the earlier hit's value)
  - leaving out the logging player; leaving out the ten people with most damage
  - gap <= 1 s against 2-4 s
  - first 15 s of a fight against later
  - spread of per-person medians (people with 15+ pairs)
No names: people are salted-hash keys, printed only as counts.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np
import pandas as pd

from load import CACHE
from pairs_lib import fight_frame, load_pairs, meta

CRIT_EFFECTS = {"Major Force", "Minor Force", "Lucent Echoes", "Fated Fortune", "Major Brittle", "Minor Brittle"}
EFFECTS = ["Major Breach", "Minor Breach", "Crusher", "Major Vulnerability", "Minor Vulnerability",
           "Major Courage", "Minor Courage", "Powerful Assault", "Major Slayer", "Major Berserk",
           "Minor Berserk", "Pearlescent Ward", "Off Balance", "Touch of Z'en",
           "Major Force", "Minor Force", "Lucent Echoes", "Fated Fortune", "Minor Brittle", "Major Brittle",
           # placebos
           "Minor Vitality", "Major Heroism", "Minor Resolve", "Major Defile", "Minor Maim", "Taunt"]


def wmedian(x, w):
    o = np.argsort(x)
    x, w = x[o], w[o]
    c = np.cumsum(w)
    return x[np.searchsorted(c, c[-1] / 2)]


def f(x):
    return np.exp(x) if np.isfinite(x) else np.nan


def main():
    m = meta()
    ff = fight_frame(m)
    pl = pd.DataFrame(m["players"])
    keys = pl["key"].to_numpy()
    uniq, person_of_gs = np.unique(keys, return_inverse=True)
    local_gs = pl["local"].to_numpy().astype(bool)
    local_person = set(person_of_gs[local_gs])
    print("people flagged as the logger:", len(local_person))

    # damage by person (all hits), to find the top ten
    h = np.load(CACHE, mmap_mode="r")
    gs = np.asarray(h["gs"])
    val = np.asarray(h["val"]).astype(np.float64)
    dmg_p = np.bincount(person_of_gs[gs], weights=val, minlength=len(uniq))
    order = np.argsort(-dmg_p)
    top10 = set(order[:10])
    print("damage share: logger %.1f%%, top 10 people %.1f%% (logger among top 10: %s)" % (
        100 * dmg_p[list(local_person)].sum() / dmg_p.sum(), 100 * dmg_p[order[:10]].sum() / dmg_p.sum(),
        bool(local_person & top10)))
    del gs, val

    pr = load_pairs()
    p_raw = np.load(os.path.join(os.path.dirname(HERE), "data", "_pairs.npy"), mmap_mode="r")
    pr["ms"] = np.asarray(p_raw["ms"])      # the earlier hit's time, same order as the pair table
    pr = pr[(pr.cls.isin([1, 2])) & pr.clear].merge(ff[["gf", "sizec", "start", "version"]], on="gf", how="left")
    pr = pr[pr.sizec == 2]
    pr["person"] = person_of_gs[pr.gs.to_numpy()]
    pr["t"] = (pr.ms - pr.start) / 1000.0
    print("pairs used (large, one flip, clear):", len(pr), " time in fight quantiles (s):",
          np.percentile(pr.t, [1, 50, 99]).round(1))
    rows = []
    for name in EFFECTS:
        d = pr[pr.name == name]
        if name in CRIT_EFFECTS:
            d = d[d.crit == 1]
        if len(d) < 100:
            continue
        lr = d.lr.to_numpy()
        g = d.gained.to_numpy()
        w = d.val.to_numpy().astype(float)
        notlog = ~d.person.isin(local_person).to_numpy()
        nottop = ~d.person.isin(top10).to_numpy()
        gap = d.gap.to_numpy()
        per = d.groupby("person").lr.agg(["median", "size"])
        per = per[per["size"] >= 15]
        q = np.percentile(per["median"], [10, 50, 90]) if len(per) >= 5 else [np.nan] * 3
        r = {
            "effect": name, "n": len(d),
            "median": f(np.median(lr)),
            "gain": f(np.median(lr[g])), "fade": f(np.median(lr[~g])), "gain_share": g.mean(),
            "sym": f((np.median(lr[g]) + np.median(lr[~g])) / 2),
            "dmg_w": f(wmedian(lr, w)),
            "no_logger": f(np.median(lr[notlog])), "no_top10": f(np.median(lr[nottop])),
            "share_top10": 1 - nottop.mean(),
            "gap<=1s": f(np.median(lr[gap <= 1000])), "gap>2s": f(np.median(lr[gap > 2000])),
            "t<15s": f(np.median(lr[d.t.to_numpy() < 15])), "t>=15s": f(np.median(lr[d.t.to_numpy() >= 15])),
            "share<15s": float((d.t.to_numpy() < 15).mean()),
            "pp_n": len(per), "pp_p10": f(q[0]), "pp_p50": f(q[1]), "pp_p90": f(q[2]),
            "pp_below1": float((per["median"] < -0.002).mean()) if len(per) else np.nan,
        }
        rows.append(r)
    res = pd.DataFrame(rows)
    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 40)
    fmt = {c: "{:.4f}".format for c in res.columns if c not in ("effect", "n", "pp_n", "gain_share", "share_top10", "pp_below1")}
    fmt["share<15s"] = "{:.2f}".format
    for c in ("gain_share", "share_top10", "pp_below1"):
        fmt[c] = "{:.2f}".format
    print(res.to_string(index=False, formatters=fmt))
    res.to_csv(os.path.join(HERE, "r2_pairs.csv"), index=False)


if __name__ == "__main__":
    main()
