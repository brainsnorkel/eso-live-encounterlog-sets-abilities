"""Review B, test 4: the critical-damage model of uplift.py against the pairs.

1. For every clear single-flip pair of a critical-damage effect on a critical
   hit (large groups), the factor uplift.py's model predicts (own critical
   damage per person from critmult.pkl, as uplift.py derives it; group points
   from the other effects standing; cap 125 or 155) against the observed one.
2. Over-cap critical multipliers: are they spread, or a few abilities / people?
3. Circularity: own = measured - group points uses only pairs under 122;
   how much does own move if the truncation is 115 or 126.5?
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SURVEY = os.path.dirname(HERE)
sys.path.insert(0, SURVEY)

import numpy as np
import pandas as pd

from pairs_lib import fight_frame, load_pairs, meta
from uplift import SRC_CRIT, TGT_CRIT, DEFAULT_OWN_CD, bit, SRC_BITS, TGT_BITS
SRC_CRIT = {**SRC_CRIT, "Fated Fortune": 12}   # in the group's points when this review ran; uplift.py now counts it as the player's own


def crit_points(smask, tmask):
    """The group's critical damage points on each hit, as uplift.py summed them when this
    review ran (uplift_v3_backup.py); uplift.py now splits the player's own Minor Force out."""
    s = np.zeros(len(smask), dtype=np.float64)
    for n, v in SRC_CRIT.items():
        s += v * bit(smask, SRC_BITS, n)
    for n, v in TGT_CRIT.items():
        s += v * bit(tmask, TGT_BITS, n)
    return s


def main():
    m = meta()
    ff = fight_frame(m)
    keys = np.array([p["key"] for p in m["players"]])
    uniq, person_of_gs = np.unique(keys, return_inverse=True)
    cm = pd.read_pickle(os.path.join(SURVEY, "out", "critmult.pkl"))
    cm["pid"] = person_of_gs[cm.gs.to_numpy()]

    def own_table(cut):
        under = cm[cm.cd < cut]
        g = under.assign(own=under.cd - under.group).groupby("pid").own.agg(["median", "size"])
        own = np.full(len(uniq), DEFAULT_OWN_CD)
        ok = g[g["size"] >= 30]
        own[ok.index.to_numpy()] = ok["median"].to_numpy()
        return own, ok.index.to_numpy()
    own, known = own_table(122)
    for cut in (115, 126.5):
        o2, k2 = own_table(cut)
        both = np.intersect1d(known, k2)
        print(f"own critical damage, truncation {cut} vs 122: median shift {np.median(o2[both] - own[both]):+.1f} pts, "
              f"p10 {np.percentile(o2[both] - own[both], 10):+.1f}, p90 {np.percentile(o2[both] - own[both], 90):+.1f}")
    cap = np.full(len(uniq), 125.0)
    hi = cm.assign(over=cm.cd > 130).groupby("pid").over.agg(["mean", "size"])
    cap[hi[(hi["mean"] > 0.2) & (hi["size"] >= 30)].index.to_numpy()] = 155.0

    # 2. over-cap pairs
    big = cm[(cm.sizec == 2) & (cm.group > 50)]
    over = big[big.cd >= 130]
    print(f"\nlarge groups, group points > 50: {len(big)} crit/normal pairs, {len(over) / len(big):.1%} at 130+")
    top_aid = over.aid.value_counts()
    print(f"  over-cap pairs: {over.aid.nunique()} abilities; top 5 abilities hold {top_aid.iloc[:5].sum() / len(over):.1%};"
          f" {over.pid.nunique()} people, top 10 people hold {over.pid.value_counts().iloc[:10].sum() / len(over):.1%}")
    # per ability share over cap, for abilities with many pairs
    a = big.groupby("aid").cd.agg(n="size", over=lambda s: (s >= 130).mean(), med="median")
    a = a[a.n >= 300].sort_values("over", ascending=False)
    print("  abilities with 300+ pairs, share at 130+: p10 %.2f median %.2f p90 %.2f; abilities with >50%% over: %d of %d" % (
        a.over.quantile(.1), a.over.median(), a.over.quantile(.9), (a.over > .5).sum(), len(a)))
    print("  pid share of 'cap 155' people:", int((cap > 125).sum()))
    by_ver = big.groupby("version").cd.agg(n="size", over=lambda s: (s >= 130).mean(), med="median")
    print("  by version:\n" + by_ver.to_string())

    # 1. model against observed single-flip pairs
    pr = load_pairs()
    pr = pr[(pr.cls == 1) & pr.clear & (pr.crit == 1)].merge(ff[["gf", "sizec", "version"]], on="gf", how="left")
    pr = pr[pr.sizec == 2]
    names = list(SRC_CRIT) + list(TGT_CRIT)
    pr = pr[pr.name.isin(names)]
    pr["pid"] = person_of_gs[pr.gs.to_numpy()]
    others = crit_points(pr.s_other.to_numpy().astype(np.uint64), pr.t_other.to_numpy().astype(np.uint64))
    pts = pr.name.map({**SRC_CRIT, **TGT_CRIT}).to_numpy().astype(float)
    o = own[pr.pid.to_numpy()]
    c = cap[pr.pid.to_numpy()]
    pred = np.log((1 + np.minimum(c, o + others + pts) / 100) / (1 + np.minimum(c, o + others) / 100))
    pr["pred"] = pred
    pr["others"] = others
    pr["known"] = np.isin(pr.pid.to_numpy(), known)
    print("\n== crit model: observed vs predicted factor, single-flip pairs on critical hits, large groups ==")
    rows = []
    for name, d in pr.groupby("name"):
        if len(d) < 200:
            continue
        err = d.lr - d.pred
        rows.append({"effect": name, "n": len(d), "obs_med": np.exp(d.lr.median()), "pred_med": np.exp(d.pred.median()),
                     "obs_mean_w": np.exp(np.clip(d.lr, *np.percentile(d.lr, [5, 95])).mean()),
                     "pred_mean": np.exp(d.pred.mean()),
                     "med_err": err.median(), "mad_err": err.abs().median(),
                     "obs_pred0": np.exp(d.lr[d.pred < 0.005].median()) if (d.pred < 0.005).sum() > 30 else np.nan,
                     "n_pred0": int((d.pred < 0.005).sum())})
    print(pd.DataFrame(rows).to_string(index=False, float_format="{:.4f}".format))
    print("\n  by other group crit points standing (all crit effects pooled): observed vs predicted median factor")
    for lo_, hi_ in ((-1, 10), (10, 25), (25, 40), (40, 55), (55, 200)):
        d = pr[(pr.others > lo_) & (pr.others <= hi_)]
        if len(d) > 100:
            print(f"   others ({lo_},{hi_}]  n={len(d):6d}  obs {np.exp(d.lr.median()):.4f}  pred {np.exp(d.pred.median()):.4f}")


if __name__ == "__main__":
    main()
