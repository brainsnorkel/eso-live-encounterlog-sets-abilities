"""Review B, test 7: how much of '(all critical damage effects)' survives
(a) moving Fated Fortune (a self-buff: Arcanist passive) out of the group's
points into the attacker's own, (b) shifting every player's own critical
damage by s points, with s chosen where the model best fits the single-flip
pairs, (c) one cap of 125 for everyone. 12 vet trial and 2-4 vet, boss hits.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SURVEY = os.path.dirname(HERE)
sys.path.insert(0, SURVEY)

import numpy as np
import pandas as pd

from load import CACHE
from pairs_lib import fight_frame, load_pairs, meta
from reach import MIN_DUR, contexts
from uplift import SRC_CRIT, TGT_CRIT, crit_points, DEFAULT_OWN_CD
from watch import SRC_BITS


def main():
    m = meta()
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    keys = np.array([p["key"] for p in m["players"]])
    uniq, person_of_gs = np.unique(keys, return_inverse=True)
    cm = pd.read_pickle(os.path.join(SURVEY, "out", "critmult.pkl"))
    cm["pid"] = person_of_gs[cm.gs.to_numpy()]
    under = cm[cm.cd < 122]
    g = under.assign(own=under.cd - under.group).groupby("pid").own.agg(["median", "size"])
    own = np.full(len(uniq), DEFAULT_OWN_CD)
    ok = g[g["size"] >= 30]
    own[ok.index.to_numpy()] = ok["median"].to_numpy()
    cap = np.full(len(uniq), 125.0)
    hi = cm.assign(over=cm.cd > 130).groupby("pid").over.agg(["mean", "size"])
    cap[hi[(hi["mean"] > 0.2) & (hi["size"] >= 30)].index.to_numpy()] = 155.0

    # calibration on pairs: which shift of own fits best
    pr = load_pairs()
    pr = pr[(pr.cls == 1) & pr.clear & (pr.crit == 1)].merge(ff[["gf", "sizec"]], on="gf")
    pr = pr[pr.name.isin(list(SRC_CRIT) + list(TGT_CRIT)) & (pr.sizec == 2)]
    pid = person_of_gs[pr.gs.to_numpy()]
    oth = crit_points(pr.s_other.to_numpy().astype(np.uint64), pr.t_other.to_numpy().astype(np.uint64))
    pts = pr.name.map({**SRC_CRIT, **TGT_CRIT}).to_numpy().astype(float)
    print("calibration: own critical damage shifted by s points; misfit of the single-flip pairs (large groups)")
    for s in (0, 5, 10, 15, 20):
        o = own[pid] + s
        c = cap[pid]
        pred = np.log((1 + np.minimum(c, o + oth + pts) / 100) / (1 + np.minimum(c, o + oth) / 100))
        err = pr.lr.to_numpy() - pred
        near = (oth > 40) & (oth <= 55)
        print(f"  s={s:+3d}: median |err| {np.median(np.abs(err)):.4f}, median err {np.median(err):+.4f},"
              f" mean err {np.mean(np.clip(err, -.1, .1)):+.4f}; near cap (others 40-55): obs {np.exp(np.median(pr.lr.to_numpy()[near])):.4f}"
              f" pred {np.exp(np.median(pred[near])):.4f}")
    del pr

    h = np.load(CACHE, mmap_mode="r")
    gf_all = np.asarray(h["gf"])
    ctx_of = ff.ctx.to_numpy()
    sel_all = (np.asarray(h["kind"]) <= 5) & (np.asarray(h["boss"]) == 1)
    for ctx in ("12 vet trial", "2-4 vet"):
        idx = np.nonzero((ctx_of[gf_all] == ctx) & sel_all)[0]
        hs = {c: np.asarray(h[c][idx]) for c in ("gf", "gs", "kind", "val", "smask", "tmask", "ms")}
        first = pd.Series(hs["ms"]).groupby(hs["gf"]).min()
        last = pd.Series(hs["ms"]).groupby(hs["gf"]).max()
        keep = (last - first) / 1000.0 >= MIN_DUR
        k = np.isin(hs["gf"], keep[keep].index.to_numpy())
        hs = {c: v[k] for c, v in hs.items()}
        val = hs["val"].astype(np.float64)
        total = val.sum()
        crit = (hs["kind"] == 1) | (hs["kind"] == 3)
        p = person_of_gs[hs["gs"]]
        gpts = crit_points(hs["smask"], hs["tmask"])
        ffp = 12.0 * ((hs["smask"] >> np.uint64(SRC_BITS["Fated Fortune"])) & np.uint64(1)).astype(float)
        print(f"\n== {ctx}, boss hits: share of damage from critical hits {val[crit].sum() / total:.1%} ==")

        def bundle(o, c, grp):
            f = (1 + np.minimum(c, o + grp) / 100) / (1 + np.minimum(c, o) / 100)
            added = np.where(crit & (grp > 0), val * (1 - 1 / f), 0.0)
            a = added.sum()
            return a / (total - a)
        print(f"  as uplift.py                                  {bundle(own[p], cap[p], gpts):.2%}")
        print(f"  Fated Fortune counted as own                  {bundle(own[p] + ffp, cap[p], gpts - ffp):.2%}")
        print(f"  ... and cap 125 for everyone                  {bundle(own[p] + ffp, np.full(len(p), 125.0), gpts - ffp):.2%}")
        for s in (5, 10):
            print(f"  ... cap 125, own +{s}                          {bundle(own[p] + ffp + s, np.full(len(p), 125.0), gpts - ffp):.2%}")
        # one crit buff: what does Major Force alone add at the state seen (others held), with these variants
        for name in ("Major Force", "Lucent Echoes", "Minor Brittle"):
            pass


if __name__ == "__main__":
    main()
