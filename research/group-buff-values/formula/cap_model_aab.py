"""How much uplift.py's critical damage cap model moves when the holders of
Above and Beyond (formula/out_aab.json) get their own cap of 155 and their
own critical damage is measured under that cap. Light: memory-maps the hit
cache and keeps only the boss hits of the three contexts. Mirrors
uplift.py's arithmetic (own_cd from critical pairs under the cap less 3
points, the group's points from crit_parts, quiet(), the cap-share note):
the pool, each critical damage effect's 'model' column (uplift.csv),
Minor Savagery or Prophecy at the game's 6 points, at the measured points
and over the measured range (5.4 to 8.5 points, section 5.4 of the paper),
and brought.py's figure over the fights that had the effect. A hit of an
account in a log where it held 263605 is a holder's hit; a player with no
PLAYER_INFO line counts as a non-holder."""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SURVEY = os.path.dirname(HERE)
sys.path.insert(0, SURVEY)
from pairs_lib import fight_frame, meta  # noqa: E402
from reach import MIN_DUR, contexts  # noqa: E402
from uplift import CHANCE, DEFAULT_OWN_CD, OWN_CRIT, SRC_CRIT, TGT_CRIT, bit, crit_parts  # noqa: E402
from watch import SRC_BITS, TGT_BITS  # noqa: E402

m = meta()
ff = fight_frame(m)
ff["ctx"] = contexts(ff)
keys = np.array([p["key"] for p in m["players"]])
uniq, person_of_gs = np.unique(keys, return_inverse=True)
aab = json.load(open(os.path.join(HERE, "out_aab.json"), encoding="utf-8"))
hold_gs = np.array([aab.get(m["logs"][p["log"]], {}).get(p["key"], 0) == 1 for p in m["players"]])

# own critical damage, as uplift.py measures it, and the holders' under 155
cm = pd.read_pickle(os.path.join(SURVEY, "out", "critmult.pkl"))
cm["pid"] = person_of_gs[cm.gs.to_numpy()]
cm["hold"] = hold_gs[cm.gs.to_numpy()]


def own_table(d, under):
    d = d[d.cd < under]
    g = d.assign(own=d.cd - d.group).groupby("pid").own.agg(["median", "size"])
    arr = np.full(len(uniq), np.nan)
    ok = g[g["size"] >= 30]
    arr[ok.index.to_numpy()] = ok["median"].to_numpy()
    return arr


own_old = own_table(cm, 122)                       # uplift.py: everyone, every pair
own_old = np.where(np.isnan(own_old), DEFAULT_OWN_CD, own_old)
own_h = own_table(cm[cm.hold], 152)                # a person's pairs as a holder, under 155 less 3
print("people with own cd: old", np.isfinite(own_table(cm, 122)).sum(),
      " as holders (under 152)", np.isfinite(own_h).sum())
hp = np.unique(cm.pid[cm.hold])
print("holder people:", len(hp), " median own cd, old rule:", np.round(np.median(own_old[hp]), 1),
      " holder rule:", np.round(np.nanmedian(own_h[hp]), 1),
      " (non-holders' median, old rule:", np.round(np.median(own_old[np.setdiff1d(np.arange(len(uniq)), hp)]), 1), ")")

h = np.load(os.path.join(SURVEY, "data", "_all_hits.npy"), mmap_mode="r")
ctx_of = ff.ctx.to_numpy()
sel = np.flatnonzero((h["kind"] <= 5) & (h["boss"] == 1))
cols = ("gf", "gs", "kind", "val", "smask", "tmask", "pmask", "ms", "aid")
with open(os.path.join(SURVEY, "out", "critrate.json"), encoding="utf-8") as fh:
    cr = json.load(fh)
counted_ids = np.array(cr["abilities"])
chance_measured = {2: cr["pairs"]["large groups"]["minor"]["diff"], 1: cr["pairs"]["small groups"]["minor"]["diff"]}
hb = {c: np.asarray(h[c][sel]) for c in cols}
del h
for ctx in ("12 vet trial", "2-4 vet", "2-4 normal"):
    s = ctx_of[hb["gf"]] == ctx
    gf = hb["gf"][s]
    first = pd.Series(hb["ms"][s]).groupby(gf).min()
    last = pd.Series(hb["ms"][s]).groupby(gf).max()
    keep = ((last - first) / 1000.0 >= MIN_DUR)
    s[s] = np.isin(gf, keep[keep].index.to_numpy())
    val = hb["val"][s].astype(np.float64)
    total = val.sum()
    crit = (hb["kind"][s] == 1) | (hb["kind"][s] == 3)
    gs = hb["gs"][s]
    pid = person_of_gs[gs]
    hold = hold_gs[gs]
    ownx, gpts = crit_parts(hb["smask"][s], hb["tmask"][s], hb["pmask"][s])
    _, fi = np.unique(hb["gf"][s], return_inverse=True)
    nf = fi.max() + 1
    ftot = np.bincount(fi, weights=val, minlength=nf)

    def quiet(on, f, affected):
        a = np.where(on & affected, val * (1 - 1 / f), 0.0).sum()
        return a / (total - a)

    print(f"\n== {ctx}: holders' share of boss damage {val[hold].sum() / total:.1%}, "
          f"of critical boss damage {val[crit & hold].sum() / val[crit].sum():.1%}; "
          f"critical hits {val[crit].sum() / total:.1%} of the damage")
    sm, tm = hb["smask"][s], hb["tmask"][s]
    mf_self = bit(hb["pmask"][s], SRC_BITS, "Minor Force")
    size = 2 if ctx.startswith("12") else 1
    minor = bit(sm, SRC_BITS, "Minor Savagery") | bit(sm, SRC_BITS, "Minor Prophecy")
    counted = np.isin(hb["aid"][s], counted_ids)

    def rate(sel):
        n = np.bincount(pid[sel], minlength=len(uniq))
        k = np.bincount(pid[sel], weights=crit[sel].astype(float), minlength=len(uniq))
        return np.where(n >= 200, k / np.maximum(n, 1), k.sum() / max(n.sum(), 1))[pid]

    old_own = own_old[pid] + ownx
    new_base = np.where(hold, np.where(np.isnan(own_h[pid]), own_old[pid], own_h[pid]), own_old[pid])
    new_own = new_base + ownx
    cap_new = np.where(hold, 155.0, 125.0)
    on_any = gpts > 0
    for label, own, cap in (("uplift.py (cap 125, own as now)", old_own, 125.0),
                            ("holders' cap 155, own as now", old_own, cap_new),
                            ("holders' cap 155, own under 152", new_own, cap_new)):
        f = (1 + np.minimum(cap, own + gpts) / 100) / (1 + np.minimum(cap, own) / 100)
        f = np.where(on_any, f, 1.0)
        f5 = (1 + np.minimum(cap, own + 5 + gpts) / 100) / (1 + np.minimum(cap, own + 5) / 100)
        f5 = np.where(on_any, f5, 1.0)
        at_cap = val[crit & (own + gpts >= cap)].sum() / val[crit].sum()
        bonus = np.minimum(cap, own + gpts) / 100.0
        # Minor Savagery or Prophecy, as uplift.py values it (the game's 6 points)
        c_on, c_off = rate(counted & minor), rate(counted & ~minor)
        f_on = (1 + c_on * bonus) / (1 + np.maximum(c_on - CHANCE, 0.0) * bonus)
        sav = quiet(minor, f_on, counted)
        print(f"  {label:34s} pool {quiet(on_any, f, crit):6.2%} (own +5: {quiet(on_any, f5, crit):6.2%})  "
              f"at the cap {at_cap:5.1%}  mean bonus on crit dmg {np.average(bonus[crit], weights=val[crit]):.3f}  "
              f"holders' pool part {quiet(on_any & hold, f, crit):6.2%}  Minor Savagery or Prophecy {sav:6.2%}")
        # brought.py's figure: over the fights where the effect stood on 5% or more of the boss damage
        out = []
        for on, ff_, aff in ((on_any, f, crit), (minor, f_on, counted)):
            added = np.where(on & aff, val * (1 - 1 / ff_), 0.0)
            a = np.bincount(fi, weights=added, minlength=nf)
            o = np.bincount(fi, weights=val * on, minlength=nf)
            had = o / ftot >= 0.05
            out.append(a[had].sum() / (ftot[had].sum() - a[had].sum()))
        print(f"  {'':34s} in the fights that had it: pool {out[0]:7.3%}  Minor Savagery or Prophecy {out[1]:7.3%}")
        alt = []
        for delta in (chance_measured[size], 0.054, 0.085):
            f_d = (1 + c_on * bonus) / (1 + np.maximum(c_on - delta, 0.0) * bonus)
            alt.append(quiet(minor, f_d, counted))
        print(f"  {'':34s} Minor Savagery or Prophecy at the measured {100 * chance_measured[size]:.2f} points {alt[0]:7.3%}; "
              f"at 5.4 and 8.5 points {alt[1]:7.3%} and {alt[2]:7.3%}")
        base = own - ownx
        models = []
        for name, pts in list(SRC_CRIT.items()) + list(TGT_CRIT.items()) + list(OWN_CRIT.items()):
            on = bit(sm, SRC_BITS, name) if name in SRC_BITS else bit(tm, TGT_BITS, name)
            if name == "Minor Force":
                on = on & ~mf_self
            if not on.any():
                continue
            others = ownx + gpts - pts * on
            vals = []
            for shift in (0.0, 5.0):
                fm = (1 + np.minimum(cap, base + shift + others + pts) / 100) / (1 + np.minimum(cap, base + shift + others) / 100)
                vals.append(quiet(on, fm, crit))
            models.append(f"{name} {vals[0]:.3%}/{vals[1]:.3%}")
        others = ownx + gpts - 10.0 * mf_self
        fm = (1 + np.minimum(cap, base + others + 10) / 100) / (1 + np.minimum(cap, base + others) / 100)
        models.append(f"Minor Force own {quiet(mf_self, fm, crit):.3%}")
        print(f"  {'':34s} model column (as fitted / own +5): " + "; ".join(models))
