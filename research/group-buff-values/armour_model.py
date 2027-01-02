"""Resistance model fitted to the measured pairs.

A hit on a monster with R resistance, by a player with P penetration of
their own, with armour debuffs summing S on the target, is multiplied by

    g = 1 - max(0, R - P - S) / K

Every pair in which exactly one armour debuff flipped gives an observed
ratio g(with) / g(without). S holds Exploitation too, which is 2,974
penetration on the attacker since 12.1; its own pairs are left out of the fit
and tested against it. For each K on a grid, each player's P is fitted
to their pairs (least absolute deviation of the log ratio), and the total
misfit says which K the game uses. With K fixed, P per player gives the
factor of every armour debuff on every hit, alone and together.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

from load import load
from pairs_lib import cluster_boot_median, fight_frame, load_pairs, meta
from reach import MIN_DUR, contexts
from uplift import ARMOUR, SRC_ARMOUR, armour_sum, bit
from watch import SRC_BITS, TGT_BITS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
R = 18200.0
P_GRID = np.arange(0, 18201, 100.0)
MIN_PAIRS = 12


def model_logr(P, S_o, a, K):
    rem0 = np.maximum(0.0, R - P - S_o)
    rem1 = np.maximum(0.0, rem0 - a)
    return np.log((K - rem1) / (K - rem0))


def fit(d, K):
    """Per person: P minimizing the summed absolute misfit. Returns (P by person, total loss, n)."""
    out = {}
    total = 0.0
    n = 0
    for pid, g in d.groupby("person"):
        if len(g) < MIN_PAIRS:
            continue
        lr = g.lr.to_numpy()[:, None]
        pred = model_logr(P_GRID[None, :], g.S_o.to_numpy()[:, None], g.a.to_numpy()[:, None], K)
        loss = np.abs(lr - pred).sum(axis=0)
        j = int(np.argmin(loss))
        out[pid] = P_GRID[j]
        total += loss[j]
        n += len(g)
    return out, total, n


def main():
    m = meta()
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    person_keys = np.array([p["key"] for p in m["players"]])
    uniq, person_of_gs = np.unique(person_keys, return_inverse=True)
    pr = load_pairs()
    pr = pr[(pr.cls == 1) & pr.clear & pr.name.isin([*ARMOUR, *SRC_ARMOUR])].merge(ff[["gf", "sizec", "difficulty"]], on="gf", how="left")
    pr = pr[(pr.difficulty != "NONE") & (pr.lr > -0.03) & (pr.lr < 0.25)]
    pr["person"] = person_of_gs[pr.gs.to_numpy()]
    pr["a"] = pr.name.map({**ARMOUR, **SRC_ARMOUR}).astype(float)
    # the flipped effect is never in t_other or s_other
    pr["S_o"] = armour_sum(pr.t_other.to_numpy().astype(np.uint64), pr.s_other.to_numpy().astype(np.uint64)).astype(np.float64)
    pr, held_out = pr[pr.name.isin(list(ARMOUR))], pr[pr.name.isin(list(SRC_ARMOUR))]
    print(len(pr), "armour pairs,", pr.person.nunique(), "people")

    print("\n== which K fits (total absolute misfit of the log ratio, each player's P refitted) ==")
    best = None
    for K in (40000, 45000, 48000, 50000, 52000, 55000, 60000, 66000, 75000):
        P, loss, n = fit(pr, float(K))
        print(f"  K={K:6d}  mean |misfit| = {loss / n:.5f}   ({n} pairs, {len(P)} people)")
        if best is None or loss < best[1]:
            best = (K, loss, P)
    print("  best:", best[0])
    K = 50000.0
    P, loss, n = fit(pr, K)
    pp = pd.Series(P)
    sizes = pr.groupby("person").sizec.agg(lambda s: s.mode().iloc[0])
    for size, label in ((2, "large"), (1, "small")):
        v = pp[sizes.reindex(pp.index) == size]
        q = np.percentile(v, [10, 25, 50, 75, 90])
        print(f"  own penetration fitted, {label} groups ({len(v)} people): p10 {q[0]:.0f} p25 {q[1]:.0f} median {q[2]:.0f} p75 {q[3]:.0f} p90 {q[4]:.0f}")
    d = pr[pr.person.isin(pp.index)].copy()
    d["pred"] = model_logr(pp.reindex(d.person).to_numpy(), d.S_o.to_numpy(), d.a.to_numpy(), K)
    err = np.abs(d.lr - d.pred)
    print(f"  fit at K=50000: median |misfit| {err.median():.4f}; within 0.5%: {(err < 0.005).mean():.1%}; within 1%: {(err < 0.01).mean():.1%}; within 2%: {(err < 0.02).mean():.1%}")
    for name in ARMOUR:
        dd = d[d.name == name]
        if len(dd) >= 100:
            print(f"    {name:22s} n={len(dd):6d}  observed median {np.exp(dd.lr.median()):.4f}  model median {np.exp(dd.pred.median()):.4f}")
    under = d[bit(d.s_other.to_numpy().astype(np.uint64), SRC_BITS, "Exploitation")]
    print(f"    the pairs of these debuffs with Exploitation standing at both hits: n={len(under)}, median |misfit| {np.abs(under.lr - under.pred).median():.4f}, mean {np.abs(under.lr - under.pred).mean():.4f}")

    # ---- Exploitation's own pairs, which had no part in the fit ----
    e = held_out[held_out.person.isin(pp.index)].copy()
    e["pred"] = model_logr(pp.reindex(e.person).to_numpy(), e.S_o.to_numpy(), e.a.to_numpy(), K)
    e["left"] = R - pp.reindex(e.person).to_numpy() - e.S_o.to_numpy()
    test = {}
    print(f"\n== Exploitation's pairs against the model, which was not fitted to them ({len(e)} of {len(held_out)} by a player with a fitted penetration) ==")
    for size, label in ((2, "large"), (1, "small")):
        for lab, a, b in (("all", -1e9, 1e9), ("none left", -1e9, 1), ("part of 2,974 left", 1, 2974), ("2,974 or more left", 2974, 1e9)):
            for side in ("all", "gained", "faded"):
                g = e[(e.sizec == size) & (e.left >= a) & (e.left < b)]
                g = g if side == "all" else g[g.gained == (side == "gained")]
                if len(g) < 12:
                    continue
                lo, hi = cluster_boot_median(g.lr.to_numpy(), g.log.to_numpy())
                test[f"{label}/{lab}/{side}"] = {"n": int(len(g)), "logs": int(g.log.nunique()), "people": int(g.person.nunique()), "factor": float(np.exp(g.lr.median())),
                                                "lo": float(np.exp(lo)), "hi": float(np.exp(hi)), "model": float(np.exp(g.pred.median()))}
                print(f"  {label}, resistance left for it: {lab:20s} {side:7s} n={len(g):5d} logs={g.log.nunique():3d}  observed median {np.exp(g.lr.median()):.4f} [{np.exp(lo):.4f}, {np.exp(hi):.4f}]  model median {np.exp(g.pred.median()):.4f}")
    with open(os.path.join(OUT, "exploitation_test.json"), "w", encoding="utf-8") as fh:
        json.dump(test, fh, indent=1)

    # ---- every hit ----
    hits, fights, logs, players = load()
    h = np.asarray(hits)
    h = h[h["kind"] <= 5]
    ctx_of = ff.ctx.to_numpy()
    P_arr = np.full(len(uniq), np.nan)
    P_arr[pp.index.to_numpy()] = pp.to_numpy()
    rows = []
    for ctx, size in (("12 vet trial", 2), ("2-4 vet", 1), ("2-4 normal", 1)):
        default = float(np.median(pp[sizes.reindex(pp.index) == size]))
        for scope in ("boss", "all"):
            sel = (ctx_of[h["gf"]] == ctx) & ((h["boss"] == 1) if scope == "boss" else True)
            hs = h[sel]
            if scope == "boss":
                gf = hs["gf"]
                first = pd.Series(hs["ms"]).groupby(gf).min()
                last = pd.Series(hs["ms"]).groupby(gf).max()
                keep = ((last - first) / 1000.0 >= MIN_DUR)
                hs = hs[np.isin(gf, keep[keep].index.to_numpy())]
            val = hs["val"].astype(np.float64)
            pid = person_of_gs[hs["gs"]]
            Pown = P_arr[pid]
            known = ~np.isnan(Pown)
            Pown = np.where(known, Pown, default)
            S_all = armour_sum(hs["tmask"], hs["smask"]).astype(np.float64)
            S_src = sum(v * bit(hs["smask"], SRC_BITS, n) for n, v in SRC_ARMOUR.items()).astype(np.float64)
            rem = np.maximum(0.0, R - Pown - S_all)
            g_now = 1 - rem / K
            total = val.sum()
            row = {"ctx": ctx, "scope": scope, "dmg share with fitted P": float(val[known].sum() / total),
                   "at cap": float(val[rem == 0].sum() / total),
                   "mean resistance left": float((val * rem).sum() / total),
                   "damage lost to resistance left": float(1 - total / (val / g_now).sum())}
            # every armour debuff together, Exploitation left standing
            g_none = 1 - np.maximum(0.0, R - Pown - S_src) / K
            base = val * g_none / g_now
            row["all armour debuffs: realized"] = float(total / base.sum() - 1)
            for name, a in {**ARMOUR, **SRC_ARMOUR}.items():
                on = bit(hs["smask"], SRC_BITS, name) if name in SRC_ARMOUR else bit(hs["tmask"], TGT_BITS, name)
                rem_wo = np.maximum(0.0, R - Pown - (S_all - a * on))
                g_wo = 1 - rem_wo / K
                without = val * g_wo / g_now
                rem_w = np.maximum(0.0, R - Pown - (S_all + a * ~on))
                g_w = 1 - rem_w / K
                with_all = val * g_w / g_now
                row[name + ": realized"] = float(total / without.sum() - 1)
                row[name + ": full"] = float(with_all.sum() / without.sum() - 1)
            rows.append(row)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "armour_model.csv"), index=False)
    pd.set_option("display.width", 200)
    print()
    print(res.set_index(["ctx", "scope"]).T.to_string(float_format=lambda x: f"{x:.3f}" if abs(x) < 10 else f"{x:.0f}"))
    pp.to_pickle(os.path.join(OUT, "own_pen.pkl"))


if __name__ == "__main__":
    main()
