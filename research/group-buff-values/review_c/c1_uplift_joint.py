"""Review C, part C: the three joint rows of uplift.py, 12 vet trial, boss hits,
recomputed by simpler routes of my own; plus the provided.py spot check.

Scope as uplift.py: hits of kind 0-5 (pets in), the context '12 vet trial',
boss hits, fights whose boss hits span 30 s or more.

Brutality or Sorcery (each rank):
  R1  reach x one pooled factor (median log ratio of the joint pairs, large groups)
  R2  per ability: the joint pairs' own median for abilities with 20+ pairs;
      other abilities at the pooled median of their kind (tick / direct)
  R2b as R2 but other abilities at no effect (a lower bound)
  R3  per ability as R2 with a 5-95% winsorized mean in place of the median
Also: do abilities answer Brutality as they answer Major Courage (the
fallback uplift.py takes)? For abilities with 20+ pairs of both.

Minor Savagery or Prophecy:
  R1  pooled: c = critical share of the counted abilities' hits under the
      buff, b = the critical bonus measured directly as mean critical value /
      mean normal value - 1 inside (player, ability, fight) cells
  R2  per player: c and b of each player (players with 200+ counted hits)
  both at delta 6.0 and at the measured 6.87 points.

provided.py: recount own only / other's only / both for Major Courage and
'Major Brutality or Sorcery' (players' hits only, as provided.py).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from load import CACHE, CACHE_META  # noqa: E402
from pairs_lib import fight_frame, load_pairs  # noqa: E402
from reach import MIN_DUR, contexts  # noqa: E402
from watch import SRC_BITS  # noqa: E402

PUBLISHED = {"Major Brutality or Sorcery": (0.059, 0.084, 0.724), "Minor Brutality or Sorcery": (0.041, 0.050, 0.837),
             "Minor Savagery or Prophecy": (0.037, 0.040, 0.927)}


def bit(mask, name):
    return ((mask >> np.uint64(SRC_BITS[name])) & np.uint64(1)).astype(bool)


def realized(val, factor, on):
    a = (val * on * (1 - 1 / factor)).sum()
    return a / (val.sum() - a)


def full(val, factor, on):
    """damage with the effect on every hit / on none - 1 (factor the same off as on)."""
    base = val - val * on * (1 - 1 / factor)
    return (base * factor).sum() / base.sum() - 1


def main():
    with open(CACHE_META, encoding="utf-8") as fh:
        m = json.load(fh)
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    keys = np.array([p["key"] for p in m["players"]])
    _, person_of_gs = np.unique(keys, return_inverse=True)

    H = np.load(CACHE, mmap_mode="r")
    gf_all = np.asarray(H["gf"])
    sel = (ff.ctx.to_numpy()[gf_all] == "12 vet trial") & (np.asarray(H["boss"]) == 1) & (np.asarray(H["kind"]) <= 5)
    idx = np.nonzero(sel)[0]
    gf = gf_all[idx]
    ms = np.asarray(H["ms"])[idx]
    # fights whose boss hits span MIN_DUR or more (computed here with numpy)
    nf = len(ff)
    lo = np.full(nf, np.iinfo(np.int64).max)
    hi = np.full(nf, np.iinfo(np.int64).min)
    np.minimum.at(lo, gf, ms)
    np.maximum.at(hi, gf, ms)
    okf = (hi - lo) >= MIN_DUR * 1000
    idx = idx[okf[gf]]
    gf = gf_all[idx]
    del gf_all
    val = np.asarray(H["val"])[idx].astype(np.float64)
    kind = np.asarray(H["kind"])[idx]
    aid = np.asarray(H["aid"])[idx]
    gs = np.asarray(H["gs"])[idx]
    pet = np.asarray(H["pet"])[idx]
    sm = np.asarray(H["smask"])[idx]
    pm = np.asarray(H["pmask"])[idx]
    om = np.asarray(H["omask"])[idx]
    print(f"12 vet trial boss hits, fights spanning {MIN_DUR:.0f} s+: {len(idx)} hits, {len(np.unique(gf))} fights, total {val.sum():.4g}")
    tick = kind >= 2
    crit = (kind == 1) | (kind == 3)

    # ---------------- pairs ----------------
    allp = load_pairs()
    pr = allp[(allp.cls == 1) & allp.clear].merge(ff[["gf", "sizec", "version"]], on="gf", how="left")
    pr = pr[pr.sizec == 2]
    joint_pairs = {}
    for label, one, two in (("Major Brutality or Sorcery", "Major Brutality", "Major Sorcery"),
                            ("Minor Brutality or Sorcery", "Minor Brutality", "Minor Sorcery")):
        parts = []
        for x, y in ((one, two), (two, one)):
            d = pr[pr.name == x]
            d = d[(d.s_other.to_numpy().astype(np.uint64) & np.uint64(1 << SRC_BITS[y])) == 0]
            parts.append(d)
        joint_pairs[label] = pd.concat(parts)
    courage = pr[pr.name == "Major Courage"]

    print("\n=== Brutality or Sorcery ===")
    for label, (one, two) in (("Major Brutality or Sorcery", ("Major Brutality", "Major Sorcery")),
                              ("Minor Brutality or Sorcery", ("Minor Brutality", "Minor Sorcery"))):
        jp = joint_pairs[label]
        on = bit(sm, one) | bit(sm, two)
        reach = (val * on).sum() / val.sum()
        lr0 = jp.lr.median()
        F1 = np.exp(lr0)
        r1 = realized(val, np.full(len(val), F1), on)
        f1 = full(val, np.full(len(val), F1), on)
        g = jp.groupby("aid").lr.agg(["median", "size", lambda s: np.clip(s, *np.percentile(s, [5, 95])).mean()])
        g.columns = ["median", "size", "wmean"]
        g = g[g["size"] >= 20]
        kmed = {k: jp[jp.tick == k].lr.median() for k in (True, False)}
        a_lr = pd.Series(aid).map(g["median"]).to_numpy(dtype=float)
        a_lrw = pd.Series(aid).map(g["wmean"]).to_numpy(dtype=float)
        known = ~np.isnan(a_lr)
        fill = np.where(tick, kmed[True], kmed[False])
        F2 = np.exp(np.maximum(np.where(known, a_lr, fill), 0))
        F2b = np.exp(np.maximum(np.where(known, a_lr, 0.0), 0))
        F3 = np.exp(np.maximum(np.where(known, a_lrw, fill), 0))
        print(f"\n{label}: {len(jp)} joint pairs ({jp.log.nunique()} logs), pooled median x{F1:.4f}; ticks x{np.exp(kmed[True]):.4f} direct x{np.exp(kmed[False]):.4f}")
        print("  joint pairs by version: " + ", ".join(f"{v} n={len(x)} x{np.exp(x.lr.median()):.4f}" for v, x in jp.groupby("version")))
        print(f"  reach {reach:.1%}  (published {PUBLISHED[label][2]:.1%}); players' hits only: {(val * on * (pet == 0)).sum() / (val * (pet == 0)).sum():.1%}")
        print(f"  abilities with 20+ joint pairs: {len(g)}, holding {(val * on * known).sum() / (val * on).sum():.1%} of the damage under the effect")
        print(f"  R1 reach x pooled median:              realized {r1:.2%}  full {f1:.2%}")
        print(f"  R2 per ability, others at kind median: realized {realized(val, F2, on):.2%}  full {full(val, F2, on):.2%}")
        print(f"  R2b per ability, others at none:       realized {realized(val, F2b, on):.2%}")
        print(f"  R3 per ability winsorized mean:        realized {realized(val, F3, on):.2%}")
        print(f"  published: realized {PUBLISHED[label][0]:.1%}, full {PUBLISHED[label][1]:.1%}")
        # the borrowed answers: Major Courage's per-ability ratio against the joint's own
        gc = courage.groupby("aid").lr.agg(["median", "size"])
        gc = gc[gc["size"] >= 20]
        both = g.join(gc, lsuffix="_j", rsuffix="_c", how="inner")
        if len(both) >= 3:
            rj = both.median_j / lr0
            rc = both.median_c / courage.lr.median()
            print(f"  abilities with 20+ pairs of both this and Major Courage: {len(both)}; ratio to the effect's median: correlation {np.corrcoef(rj, rc)[0, 1]:.2f}, "
                  f"median |difference| {np.median(np.abs(rj - rc)):.2f}; abilities under a quarter: joint {(rj < 0.25).sum()}, Courage {(rc < 0.25).sum()}")
        # only the players' hits
        P = pet == 0
        print(f"  R2 on players' hits only: realized {realized(val[P], F2[P], on[P]):.2%}")

    # ---------------- Minor Savagery or Prophecy ----------------
    print("\n=== Minor Savagery or Prophecy ===")
    with open(os.path.join(os.path.dirname(HERE), "out", "critrate.json"), encoding="utf-8") as fh:
        cr = json.load(fh)
    counted = np.isin(aid, np.array(cr["abilities"]))
    on = bit(sm, "Minor Savagery") | bit(sm, "Minor Prophecy")
    print(f"  reach {(val * on).sum() / val.sum():.1%}, reach on counted abilities {(val * on * counted).sum() / val.sum():.1%}; counted hold {(val * counted).sum() / val.sum():.1%} of the damage")
    nc = (kind <= 3) & (val > 0)
    # empirical critical bonus inside (player, ability, fight) cells: normal hits only of kinds 0-3
    cell = pd.DataFrame({"gs": gs, "aid": aid, "gf": gf, "crit": crit, "val": val, "ok": counted & nc & on})
    cell = cell[cell.ok]
    agg = cell.groupby(["gs", "aid", "gf", "crit"]).val.agg(["mean", "size"]).unstack("crit")
    agg = agg.dropna()
    agg = agg[(agg[("size", True)] >= 3) & (agg[("size", False)] >= 3)]
    ratio = agg[("mean", True)] / agg[("mean", False)]
    good = np.isfinite(ratio) & (ratio > 1.0) & (ratio < 3.5)
    print(f"  cells with a usable ratio: {good.mean():.1%}")
    agg, ratio = agg[good], ratio[good]
    wts = agg[("size", True)] + agg[("size", False)]
    b_emp = float(np.average(ratio - 1, weights=wts))
    agg2 = agg.copy()
    agg2["b"] = ratio - 1
    agg2["w"] = wts
    b_person = agg2.groupby(level="gs").apply(lambda x: np.average(x.b, weights=x.w))
    print(f"  measured critical bonus (critical / normal - 1, in {len(agg)} player-ability-fight cells): weighted mean {b_emp:.3f}; "
          f"median of cells {np.median(ratio - 1):.3f}")
    sel_c = counted & on & nc
    c_pool = crit[sel_c].mean()
    print(f"  critical share of counted hits under the buff: {c_pool:.3f}; without: {crit[counted & ~on & nc].mean():.3f}")
    for delta in (0.06, 0.0687):
        F = (1 + c_pool * b_emp) / (1 + (c_pool - delta) * b_emp)
        r1 = realized(val, np.full(len(val), F), on & counted)
        # per player
        n = pd.Series(crit[sel_c]).groupby(gs[sel_c]).agg(["mean", "size"])
        c_p = pd.Series(gs).map(n["mean"].where(n["size"] >= 200)).to_numpy(dtype=float)
        c_p = np.where(np.isnan(c_p), c_pool, c_p)
        b_p = pd.Series(gs).map(b_person).to_numpy(dtype=float)
        b_p = np.where(np.isnan(b_p), b_emp, b_p)
        Fp = (1 + c_p * b_p) / (1 + np.maximum(c_p - delta, 0) * b_p)
        r2 = realized(val, Fp, on & counted)
        print(f"  delta {delta * 100:.2f} points: pooled factor x{F:.4f}, R1 realized {r1:.2%}; R2 per player realized {r2:.2%}")
    print(f"  published: realized {PUBLISHED['Minor Savagery or Prophecy'][0]:.1%} (at 6.87: 4.3%), full {PUBLISHED['Minor Savagery or Prophecy'][1]:.1%}")
    # interaction with the critical-damage row: removing both at once against the two removed apart
    b_own_frac = 0.72 + 0.11    # own critical damage (uplift DEFAULT_OWN_CD 72) + own extras (11.0 weighted mean)
    d = 0.06
    inter = (val * on * counted * (1 / (1 + c_pool * b_emp)) * d * max(b_emp - b_own_frac, 0)).sum()
    print(f"  interaction: summing this row and the critical-damage row overstates the joint by about {inter / val.sum():.2%} of the damage "
          f"(delta x (b - own b) on the buffed counted hits; own b taken as 0.83)")

    # ---------------- provided.py recount ----------------
    print("\n=== provided.py recount, 12 vet trial boss hits, players' hits only ===")
    P = pet == 0
    v = val[P]
    tot = v.sum()
    for label, parts in (("Major Courage", ("Major Courage",)), ("Major Brutality or Sorcery", ("Major Brutality", "Major Sorcery")),
                         ("Minor Brutality or Sorcery", ("Minor Brutality", "Minor Sorcery")),
                         ("Minor Savagery or Prophecy", ("Minor Savagery", "Minor Prophecy"))):
        o = np.zeros(P.sum(), bool)
        own = np.zeros(P.sum(), bool)
        oth = np.zeros(P.sum(), bool)
        for p_ in parts:
            o |= bit(sm[P], p_)
            own |= bit(pm[P], p_)
            oth |= bit(om[P], p_)
        print(f"  {label:28s} reach {v[o].sum() / tot:.1%}: own only {v[o & own & ~oth].sum() / tot:.1%}, other's only {v[o & oth & ~own].sum() / tot:.1%}, "
              f"both {v[o & own & oth].sum() / tot:.1%}, neither {v[o & ~own & ~oth].sum() / tot:.1%}; own bit without the effect bit {v[~o & own].sum() / tot:.2%}, "
              f"other bit without it {v[~o & oth].sum() / tot:.2%}")
        if len(parts) == 2:
            # one buff from the player and the other from someone else: a mixed case the joint split hides
            a_own = bit(pm[P], parts[0]) & ~bit(om[P], parts[0])
            b_oth = bit(om[P], parts[1]) & ~bit(pm[P], parts[1])
            a_oth = bit(om[P], parts[0]) & ~bit(pm[P], parts[0])
            b_own = bit(pm[P], parts[1]) & ~bit(om[P], parts[1])
            print(f"      of 'both': {parts[0]} own and {parts[1]} other's {v[a_own & b_oth].sum() / tot:.1%}; the reverse {v[a_oth & b_own].sum() / tot:.1%}")


if __name__ == "__main__":
    main()
