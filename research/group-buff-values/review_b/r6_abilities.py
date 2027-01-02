"""Review B, test 6: which damage do the pairs speak for?

1. Coverage: share of 12-vet-trial boss damage dealt by hits that could form a
   pair at all (another hit of the same ability, player, target and kind
   within 4 s).
2. Factor per ability: for Major Courage, Major Slayer, Major Breach and
   Major Force (critical hits), the median factor per ability id (20+ pairs),
   and the damage-weighted mean gain 1 - 1/F over the damage those abilities
   dealt with the effect standing, against the single pooled factor. Also the
   share of that damage from abilities with no factor of their own.
3. Major Courage, by gap: ticks against direct hits.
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
from watch import SRC_BITS, TGT_BITS


def bit(mask, table, name):
    return ((mask >> np.uint64(table[name])) & np.uint64(1)).astype(bool)


def main():
    m = meta()
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    ctx_of = ff.ctx.to_numpy()
    h = np.load(CACHE, mmap_mode="r")
    gf_all = np.asarray(h["gf"])
    idx = np.nonzero((ctx_of[gf_all] == "12 vet trial") & (np.asarray(h["kind"]) <= 5) & (np.asarray(h["boss"]) == 1))[0]
    hs = {c: np.asarray(h[c][idx]) for c in ("gf", "gs", "aid", "tgt", "kind", "val", "smask", "tmask", "ms", "pet")}
    first = pd.Series(hs["ms"]).groupby(hs["gf"]).min()
    last = pd.Series(hs["ms"]).groupby(hs["gf"]).max()
    keep = (last - first) / 1000.0 >= MIN_DUR
    k = np.isin(hs["gf"], keep[keep].index.to_numpy())
    hs = {c: v[k] for c, v in hs.items()}
    val = hs["val"].astype(np.float64)
    total = val.sum()

    # 1. coverage
    o = np.lexsort((hs["ms"], hs["kind"], hs["tgt"], hs["aid"], hs["gs"], hs["gf"]))
    s = {c: v[o] for c, v in hs.items()}
    same = np.ones(len(o) - 1, bool)
    for c in ("gf", "gs", "aid", "tgt", "kind"):
        same &= s[c][:-1] == s[c][1:]
    dt = s["ms"][1:] - s["ms"][:-1]
    link = same & (dt <= 4000) & (dt > 0)
    pairable = np.zeros(len(o), bool)
    pairable[:-1] |= link
    pairable[1:] |= link
    v = s["val"].astype(np.float64)
    print(f"12 vet trial boss hits: {len(o)}; damage from hits that can pair: {v[pairable].sum() / v.sum():.1%};"
          f" from pet hits (never paired): {v[s['pet'] > 0].sum() / v.sum():.1%}")
    # damage share by hits per ability per fight-player-target: one-off hits
    print(f"  share of damage from hits with no same-ability hit within 4 s: {v[~pairable].sum() / v.sum():.1%}")

    # 2. per ability
    pr = load_pairs()
    pr = pr[(pr.cls == 1) & pr.clear].merge(ff[["gf", "sizec"]], on="gf")
    pr = pr[pr.sizec == 2]
    for name, critonly in (("Major Courage", False), ("Major Slayer", False), ("Major Breach", False), ("Major Force", True),
                           ("Minor Berserk", False), ("Major Vulnerability", False)):
        d = pr[pr.name == name]
        if critonly:
            d = d[d.crit == 1]
        pooled = np.exp(d.lr.median())
        per = d.groupby("aid").lr.agg(["median", "size"])
        per = per[per["size"] >= 20]
        on = bit(hs["smask"], SRC_BITS, name) if name in SRC_BITS else bit(hs["tmask"], TGT_BITS, name)
        if critonly:
            on &= (hs["kind"] == 1) | (hs["kind"] == 3)
        on &= hs["pet"] == 0
        dmg_on = pd.Series(val[on]).groupby(hs["aid"][on]).sum()
        covered = dmg_on.index.isin(per.index)
        f_ab = np.exp(per["median"].reindex(dmg_on.index[covered]).to_numpy())
        gain_ab = np.sum(dmg_on[covered].to_numpy() * (1 - 1 / f_ab)) / dmg_on[covered].sum()
        q = np.percentile(np.exp(per["median"]), [10, 50, 90])
        print(f"\n{name}{' (critical hits)' if critonly else ''}: pooled median {pooled:.4f} -> gain {1 - 1 / pooled:.4f};"
              f" abilities with 20+ pairs: {len(per)}, their factors p10 {q[0]:.4f} p50 {q[1]:.4f} p90 {q[2]:.4f}")
        print(f"   damage with it standing (player hits): from abilities with a factor {dmg_on[covered].sum() / dmg_on.sum():.1%};"
              f" damage-weighted gain over those abilities {gain_ab:.4f} (pooled {1 - 1 / pooled:.4f},"
              f" ratio {gain_ab / (1 - 1 / pooled):.2f})")
        ab_fl = per[np.exp(per["median"]) < 1.01]
        if len(ab_fl):
            print(f"   abilities with factor under 1.01: {len(ab_fl)}, holding {dmg_on.reindex(ab_fl.index).fillna(0).sum() / dmg_on.sum():.1%} of the damage it stood on")
        if name == "Major Courage":
            for lab, sel in (("gap<=1s", d.gap <= 1000), ("gap>2s", d.gap > 2000)):
                dd = d[sel]
                print(f"   {lab}: n={len(dd)} ticks share {dd.tick.mean():.2f}; tick median {np.exp(dd.lr[dd.tick].median()):.4f};"
                      f" direct median {np.exp(dd.lr[~dd.tick].median()):.4f}; abilities {dd.aid.nunique()};"
                      f" share in abilities with factor<1.01: {dd.aid.isin(ab_fl.index).mean():.2f}")


if __name__ == "__main__":
    main()
