"""Review C, part B: critical chance from critical-hit shares, recomputed.

An independent Mantel-Haenszel risk difference (strata numbered with numpy,
counts by bincount), then robustness:
  - by game version; without the ten people with most hits; ticks and direct
  - strata split by Major Savagery and Major Prophecy apart (critrate.py uses
    'either Major'), and the estimate inside each of the four Major states
  - strata that add a 20-second window of the fight (time confounding)
  - the floor: the same estimator on effects that should not move critical
    chance; its hit-weighted mean
  - which Minor stood: Savagery only, Prophecy only, both
Also: the share of the hits of each version that carry each Brutality /
Sorcery / Savagery / Prophecy bit (does a version lack one?).
No names printed.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from load import CACHE, CACHE_META  # noqa: E402
from watch import SRC_BITS, TGT_BITS  # noqa: E402


def b(mask, table, name):
    return ((mask >> np.uint64(table[name])) & np.uint64(1)).astype(bool)


def strata_id(*cols):
    """One integer per distinct combination of the columns."""
    key = np.zeros(len(cols[0]), dtype=np.int64)
    for c in cols:
        u, inv = np.unique(c, return_inverse=True)
        key = key * len(u) + inv
        key = np.unique(key, return_inverse=True)[1].astype(np.int64)
    return key


def mh(stratum, on, crit, log, nlogs, boot=300, seed=3):
    s1 = stratum[on]
    s0 = stratum[~on]
    ns = int(stratum.max()) + 1
    n1 = np.bincount(s1, minlength=ns).astype(float)
    k1 = np.bincount(s1, weights=crit[on], minlength=ns)
    n0 = np.bincount(s0, minlength=ns).astype(float)
    k0 = np.bincount(s0, weights=crit[~on], minlength=ns)
    ok = (n1 > 0) & (n0 > 0)
    if not ok.any():
        return None
    w = np.where(ok, n1 * n0 / np.maximum(n1 + n0, 1), 0.0)
    diff = np.where(ok, k1 / np.maximum(n1, 1) - k0 / np.maximum(n0, 1), 0.0)
    # the log of each stratum
    slog = np.zeros(ns, dtype=np.int64)
    slog[stratum] = log
    num = np.bincount(slog, weights=w * diff, minlength=nlogs)
    den = np.bincount(slog, weights=w, minlength=nlogs)
    est = num.sum() / den.sum()
    idx = np.nonzero(den > 0)[0]
    lo = hi = np.nan
    if len(idx) >= 5:
        rng = np.random.default_rng(seed)
        pk = rng.integers(0, len(idx), size=(boot, len(idx)))
        bs = num[idx][pk].sum(1) / den[idx][pk].sum(1)
        lo, hi = np.percentile(bs, [2.5, 97.5])
    return est * 100, lo * 100, hi * 100, int(ok.sum()), len(idx), float(n1[ok].sum()), float(n0[ok].sum())


def fmt(label, r):
    if r is None:
        return f"  {label:62s} no strata"
    est, lo, hi, ns, nl, n1, n0 = r
    return f"  {label:62s} {est:+6.2f} [{lo:+6.2f}, {hi:+6.2f}]  strata {ns:6d} logs {nl:3d} hits with {int(n1):8d} without {int(n0):8d}"


def main():
    with open(CACHE_META, encoding="utf-8") as fh:
        m = json.load(fh)
    fights = pd.DataFrame(m["fights"])
    keys = np.array([p["key"] for p in m["players"]])
    _, person_of_gs = np.unique(keys, return_inverse=True)
    nlogs = len(m["logs"])
    H = np.load(CACHE, mmap_mode="r")
    pet = np.asarray(H["pet"])
    kind = np.asarray(H["kind"])
    val = np.asarray(H["val"])
    gf_all = np.asarray(H["gf"])
    size_of_f = fights["size"].map({"solo": 0, "small": 1, "large": 2}).to_numpy()
    sel = (pet == 0) & (kind <= 3) & (val > 0) & (size_of_f[gf_all] >= 1)
    del pet, val
    gf = gf_all[sel]
    del gf_all
    kind = kind[sel]
    aid = np.asarray(H["aid"])[sel]
    gs = np.asarray(H["gs"])[sel]
    log = np.asarray(H["log"])[sel]
    ms = np.asarray(H["ms"])[sel]
    sm = np.asarray(H["smask"])[sel]
    tm = np.asarray(H["tmask"])[sel]
    crit = (kind % 2) == 1
    size = size_of_f[gf]
    ver = fights["version"].to_numpy()[gf]
    start = fights["start"].to_numpy()[gf]
    print(len(gf), "hits by players in groups")

    # sister bits by version (all group hits)
    print("\nshare of hits carrying each bit, by version (large groups):")
    for v in sorted(set(ver)):
        x = (ver == v) & (size == 2)
        parts = []
        for n in ("Major Brutality", "Major Sorcery", "Minor Brutality", "Minor Sorcery",
                  "Major Savagery", "Major Prophecy", "Minor Savagery", "Minor Prophecy"):
            parts.append(f"{n} {b(sm[x], SRC_BITS, n).mean():.1%}")
        print(f"  {v}: {x.sum()} hits; " + ", ".join(parts))

    # abilities counted, by critrate.py's rule
    u, inv = np.unique(aid, return_inverse=True)
    na = np.bincount(inv)
    ka = np.bincount(inv, weights=crit)
    okab = u[(na >= 2000) & (ka / na >= 0.10) & (ka / na <= 0.97)]
    with open(os.path.join(os.path.dirname(HERE), "out", "critrate.json"), encoding="utf-8") as fh:
        cr = json.load(fh)
    print(f"\nabilities counted: {len(okab)} (critrate.json: {len(cr['abilities'])}, same set: {set(map(int, okab)) == set(cr['abilities'])})")
    keep = np.isin(aid, okab)
    gf, kind, aid, gs, log, ms, sm, tm, crit, size, ver, start = (a[keep] for a in (gf, kind, aid, gs, log, ms, sm, tm, crit, size, ver, start))
    person = person_of_gs[gs]
    majs, majp = b(sm, SRC_BITS, "Major Savagery"), b(sm, SRC_BITS, "Major Prophecy")
    mins, minp = b(sm, SRC_BITS, "Minor Savagery"), b(sm, SRC_BITS, "Minor Prophecy")
    minor = mins | minp
    major = majs | majp
    tick = kind >= 2
    tbin = ((ms - start) // 20000).astype(np.int64)

    for sz, sl in ((2, "large"), (1, "small")):
        x = size == sz
        print(f"\n== {sl} groups: {x.sum()} hits ==")
        S_pub = strata_id(gs[x], gf[x], aid[x], major[x])
        r = mh(S_pub, minor[x], crit[x], log[x], nlogs)
        print(fmt("either Minor, strata as critrate.py (gs, gf, aid, either Major)", r))
        S2 = strata_id(gs[x], gf[x], aid[x], majs[x], majp[x])
        print(fmt("either Minor, Majors apart in the strata", mh(S2, minor[x], crit[x], log[x], nlogs)))
        S3 = strata_id(gs[x], gf[x], aid[x], majs[x], majp[x], tbin[x])
        print(fmt("either Minor, Majors apart + 20 s window", mh(S3, minor[x], crit[x], log[x], nlogs)))
        print("  inside each Major state (max model, equal bases: alike -> 6; one Major alone -> 6 only for the Minor on its own side):")
        for a_, p_ in ((False, False), (True, False), (False, True), (True, True)):
            y = x & (majs == a_) & (majp == p_)
            if y.sum() < 1000:
                continue
            S = strata_id(gs[y], gf[y], aid[y])
            print(fmt(f"   Major Savagery {'on ' if a_ else 'off'} Major Prophecy {'on ' if p_ else 'off'} ({y.sum()} hits)", mh(S, minor[y], crit[y], log[y], nlogs)))
            # which minor is on: Savagery only vs none, Prophecy only vs none
            for lab, on_sel in (("Savagery only vs neither", mins & ~minp), ("Prophecy only vs neither", minp & ~mins)):
                z = y & (on_sel | ~minor)
                if z.sum() < 1000:
                    continue
                S = strata_id(gs[z], gf[z], aid[z])
                print(fmt(f"      {lab}", mh(S, minor[z], crit[z], log[z], nlogs)))
        print("  by version:")
        for v in sorted(set(ver[x])):
            y = x & (ver == v)
            S = strata_id(gs[y], gf[y], aid[y], major[y])
            print(fmt(f"   {v}", mh(S, minor[y], crit[y], log[y], nlogs)))
        # without the ten people with most hits
        pu, pc = np.unique(person[x], return_counts=True)
        top = pu[np.argsort(-pc)[:10]]
        y = x & ~np.isin(person, top)
        print(f"  the ten people with most hits hold {np.isin(person[x], top).mean():.1%} of the hits")
        S = strata_id(gs[y], gf[y], aid[y], major[y])
        print(fmt("   without the ten people with most hits", mh(S, minor[y], crit[y], log[y], nlogs)))
        for t_, lab in ((True, "ticks"), (False, "direct")):
            y = x & (tick == t_)
            S = strata_id(gs[y], gf[y], aid[y], major[y])
            print(fmt(f"   {lab}", mh(S, minor[y], crit[y], log[y], nlogs)))
        # the floor
        print("  the floor (four buffs alike in the strata):")
        S_f = strata_id(gs[x], gf[x], aid[x], majs[x], majp[x], mins[x], minp[x])
        fl = []
        S_ft = strata_id(gs[x], gf[x], aid[x], majs[x], majp[x], mins[x], minp[x], tbin[x])
        for n in ["Major Courage", "Minor Courage", "Major Force", "Lucent Echoes", "Major Slayer", "Minor Berserk",
                  "Major Resolve", "Minor Heroism", "Minor Endurance", "Major Expedition", "Minor Intellect", "Major Protection",
                  "Major Breach", "Minor Breach", "Major Vulnerability", "Minor Vulnerability", "Minor Brittle", "Minor Maim", "Taunt"]:
            on = b(sm[x], SRC_BITS, n) if n in SRC_BITS else b(tm[x], TGT_BITS, n)
            r = mh(S_f, on, crit[x], log[x], nlogs, boot=100)
            rt = mh(S_ft, on, crit[x], log[x], nlogs, boot=100)
            fl.append((n, r[0], rt[0] if rt else np.nan))
            print(f"   {n:22s} {r[0]:+5.2f}   with 20 s window {rt[0] if rt else np.nan:+5.2f}")
        a = np.array([f[1] for f in fl])
        at = np.array([f[2] for f in fl])
        print(f"   floor: mean {a.mean():+.2f}, median {np.median(a):+.2f}, max {a.max():+.2f}; with the window: mean {np.nanmean(at):+.2f}, median {np.nanmedian(at):+.2f}")


if __name__ == "__main__":
    main()
