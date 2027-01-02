"""Review C, part C, chain against cap model: how much of the 12 vet trial boss
damage comes from people whose own critical damage uplift.py could not
measure (it then takes DEFAULT_OWN_CD = 72), and what the measured own
critical damage looks like by damage weight."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from load import CACHE, CACHE_META  # noqa: E402
from pairs_lib import fight_frame  # noqa: E402
from reach import MIN_DUR, contexts  # noqa: E402


def main():
    with open(CACHE_META, encoding="utf-8") as fh:
        m = json.load(fh)
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    keys = np.array([p["key"] for p in m["players"]])
    uniq, person_of_gs = np.unique(keys, return_inverse=True)
    cm = pd.read_pickle(os.path.join(os.path.dirname(HERE), "out", "critmult.pkl"))
    cm["pid"] = person_of_gs[cm.gs.to_numpy()]
    under = cm[cm.cd < 122]
    g = under.assign(own=under.cd - under.group).groupby("pid").own.agg(["median", "size"])
    ok = g[g["size"] >= 30]
    known = np.zeros(len(uniq), bool)
    known[ok.index.to_numpy()] = True
    own = np.full(len(uniq), np.nan)
    own[ok.index.to_numpy()] = ok["median"].to_numpy()
    # share of all pairs that are at or over 122 per person (people near the cap)
    capshare = cm.assign(c=cm.cd >= 122).groupby("pid").c.mean()

    H = np.load(CACHE, mmap_mode="r")
    gf_all = np.asarray(H["gf"])
    sel = (ff.ctx.to_numpy()[gf_all] == "12 vet trial") & (np.asarray(H["boss"]) == 1) & (np.asarray(H["kind"]) <= 5)
    idx = np.nonzero(sel)[0]
    gf = gf_all[idx]
    ms = np.asarray(H["ms"])[idx]
    nf = len(ff)
    lo = np.full(nf, np.iinfo(np.int64).max)
    hi = np.full(nf, np.iinfo(np.int64).min)
    np.minimum.at(lo, gf, ms)
    np.maximum.at(hi, gf, ms)
    idx = idx[((hi - lo) >= MIN_DUR * 1000)[gf]]
    kind = np.asarray(H["kind"])[idx]
    val = np.asarray(H["val"])[idx].astype(float)
    pid = person_of_gs[np.asarray(H["gs"])[idx]]
    crit = (kind == 1) | (kind == 3)
    v = val * crit
    print(f"people known: {known.sum()} of {len(uniq)}; 12 vet trial boss critical damage from people at the default 72: {v[~known[pid]].sum() / v.sum():.1%}")
    w = np.bincount(pid, weights=v, minlength=len(uniq))
    kk = known & (w > 0)
    q = np.average(own[kk], weights=w[kk])
    print(f"damage-weighted mean own critical damage of the known: {q:.1f}; unweighted median {np.median(own[known]):.1f}")
    cs = capshare.reindex(np.arange(len(uniq))).to_numpy()
    print(f"damage-weighted share of each person's critical pairs at 122+ (near the cap): known {np.nansum(cs[kk] * w[kk]) / w[kk].sum():.1%}; "
          f"default people {np.nansum(np.nan_to_num(cs[~known & (w > 0)]) * w[~known & (w > 0)]) / max(w[~known & (w > 0)].sum(), 1):.1%}")


if __name__ == "__main__":
    main()
