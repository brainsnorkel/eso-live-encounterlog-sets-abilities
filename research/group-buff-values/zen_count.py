"""How many of its wearer's damage-over-time effects stood on the target, for every hit under Touch of Z'en, and what the
pairs say of it.

Output data/_zen_count.npy: one number per row of load.py's table of hits. -1: Z'en is not on the target. -2: the main scan
has it standing and the second pass (zen_scan.py) does not. With two wearers' copies up, the larger number counts, since the
debuff does not stack. Output out/zen_count.json and the printed report: the pairs in which Z'en came or went, by that
number; the pairs in which it stood at both hits and only the number changed; and how it combines with the Vulnerabilities.
Usage: zen_count.py"""
import collections
import json
import os
import pickle

import numpy as np

from load import DATA, load
from pairs_lib import cluster_boot_median, fight_frame, load_pairs, meta
from uplift import bit
from watch import TGT_BITS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
NAME, ZEN = "Touch of Z'en", 126597
JOIN = 100          # ms: a refresh is a faded and a gained line, as in scan.py
SLACK = 30          # ms: a pair's flipped hit can lie this close to the change


def read_spans():
    """(log, monster) -> {caster: {ability id: (starts, ends)}}"""
    with open(os.path.join(DATA, "_zen_spans.pkl"), "rb") as fh:
        rows = pickle.load(fh)
    raw = collections.defaultdict(list)
    for li, m, c, aid, a, b in rows:
        raw[(li, m, c, aid)].append((a, b))
    spans = {}
    for (li, m, c, aid), v in raw.items():
        v.sort()
        out = [list(v[0])]
        for a, b in v[1:]:
            if a - out[-1][1] <= JOIN:
                out[-1][1] = max(out[-1][1], b)
            else:
                out.append([a, b])
        x = np.array(out)
        spans.setdefault((li, m), {}).setdefault(c, {})[aid] = (x[:, 0], x[:, 1])
    return spans


def stands(span, t):
    """For each time in t, whether one of the spans holds it."""
    i = np.searchsorted(span[0], t, side="right") - 1
    return (i >= 0) & (t <= span[1][np.maximum(i, 0)])


def counts(spans, log, tgt, ms, slack=0):
    """The number at each (log, monster, time): the most effects of a caster whose Z'en stands then; -2 when none does."""
    key = np.asarray(log).astype(np.int64) * 10**7 + np.asarray(tgt).astype(np.int64)
    ms = np.asarray(ms).astype(np.int64)
    out = np.full(len(key), -2, dtype=np.int16)
    order = np.argsort(key, kind="stable")
    cut = np.flatnonzero(np.diff(key[order])) + 1
    for idx in np.split(order, cut):
        if not len(idx):
            continue
        k = int(key[idx[0]])
        t = ms[idx]
        best = np.full(len(idx), -2, dtype=np.int16)
        for d in spans.get((k // 10**7, k % 10**7), {}).values():
            if ZEN not in d:
                continue
            z = stands(d[ZEN], t)
            if slack:
                z = z | stands(d[ZEN], t - slack) | stands(d[ZEN], t + slack)
            n = np.zeros(len(idx), dtype=np.int16)
            for aid, span in d.items():
                if aid != ZEN:
                    n += stands(span, t)
            best = np.maximum(best, np.where(z, n, -2))
        out[idx] = best
    return out


def main():
    spans = read_spans()
    hits, fights, logs, players = load()
    tm = np.asarray(hits["tmask"]).astype(np.uint64)
    on = np.flatnonzero(bit(tm, TGT_BITS, NAME))
    n = np.full(len(tm), -1, dtype=np.int8)
    n[on] = np.minimum(counts(spans, hits["log"][on], hits["tgt"][on], hits["ms"][on]), 100)
    np.save(os.path.join(DATA, "_zen_count.npy"), n)
    missing = float((n[on] == -2).mean())
    print(f"{len(on)} hits under Touch of Z'en; the second pass has no copy standing on {missing:.2%} of them")
    res = {"hits": len(on), "missing": missing}

    ff = fight_frame(meta())
    pr = load_pairs()
    raw = np.load(os.path.join(DATA, "_pairs.npy"), mmap_mode="r")
    pr["tgt"], pr["ms"] = raw["tgt"], raw["ms"]

    def measured(g):
        lo, hi = cluster_boot_median(g.lr.to_numpy(), g.log.to_numpy())
        return {"n": int(len(g)), "logs": int(g.log.nunique()), "factor": float(np.exp(g.lr.median())), "lo": float(np.exp(lo)), "hi": float(np.exp(hi))}

    # ---- the pairs in which Z'en came or went
    one = pr[(pr.cls == 1) & pr.clear & (pr.name == NAME)].merge(ff[["gf", "sizec"]], on="gf")
    one = one[one.sizec == 2].copy()
    one["n"] = counts(spans, one.log, one.tgt, np.where(one.gained, one.ms + one.gap, one.ms), SLACK)
    t = one.t_other.to_numpy().astype(np.uint64)
    one["V"] = 10.0 * bit(t, TGT_BITS, "Major Vulnerability") + 5.0 * bit(t, TGT_BITS, "Minor Vulnerability")
    res["pairs"], res["pairs_without_a_count"] = int(len(one)), int((one.n < 0).sum())
    print(f"\n== Touch of Z'en came or went, large groups: {len(one)} pairs, {res['pairs_without_a_count']} without a number ==")
    one = one[one.n >= 0]
    one["pred"] = np.log1p(np.minimum(one.n, 5) / (100 + one.V))
    res["one"] = {}
    cuts = [("all", one), ("gained", one[one.gained]), ("faded", one[~one.gained])] + [(str(k), one[one.n == k]) for k in range(6)] + [("6 or more", one[one.n > 5])]
    cuts += [(f"{k}, {side}", one[(one.n == k) & (one.gained == (side == "gained"))]) for k in range(6) for side in ("gained", "faded")]
    for label, g in cuts:
        if len(g) < 12:
            print(f"  {label:14s} n={len(g)}")
            continue
        r = measured(g)
        r.update(by_count=float(np.exp(g.pred.median())), mean_count=float(g.n.mean()), mean_capped=float(np.minimum(g.n, 5).mean()))
        res["one"][label] = r
        print(f"  {label:14s} n={r['n']:5d} logs={r['logs']:3d}  measured {r['factor']:.4f} [{r['lo']:.4f}, {r['hi']:.4f}]  by the number {r['by_count']:.4f}  mean number {r['mean_count']:.2f}")

    # ---- Z'en at both hits: only the number differs
    nul = pr[(pr.cls == 0) & pr.clear & bit(pr.t_other.to_numpy().astype(np.uint64), TGT_BITS, NAME)].copy()
    nul["n0"], nul["n1"] = counts(spans, nul.log, nul.tgt, nul.ms), counts(spans, nul.log, nul.tgt, nul.ms + nul.gap)
    nul = nul[(nul.n0 >= 0) & (nul.n1 >= 0)]
    nul["c0"], nul["c1"] = np.minimum(nul.n0, 5), np.minimum(nul.n1, 5)
    t = nul.t_other.to_numpy().astype(np.uint64)
    nul["V"] = 10.0 * bit(t, TGT_BITS, "Major Vulnerability") + 5.0 * bit(t, TGT_BITS, "Minor Vulnerability")
    res["both"] = {"n": int(len(nul)), "by_change": {}}
    print(f"\n== Z'en at both hits, nothing followed differs: {len(nul)} pairs; later over earlier, by the change in the number (capped at 5) ==")
    for d in range(-5, 6):
        g = nul[(nul.c1 - nul.c0) == d]
        if len(g) < 12:
            print(f"  {d:+d}: n={len(g)}")
            continue
        r = measured(g)
        r["by_count"] = float(((100 + g.V + g.c1) / (100 + g.V + g.c0)).median())
        res["both"]["by_change"][str(d)] = r
        print(f"  {d:+d}: n={r['n']:6d}  measured {r['factor']:.4f} [{r['lo']:.4f}, {r['hi']:.4f}]  by the number {r['by_count']:.4f}")
    g = nul[(nul.n0 != nul.n1) & (nul.c0 == nul.c1)]
    res["both"]["above_five"] = measured(g)
    print(f"  the number changes and stays at 5 or more: n={len(g)}  measured {np.exp(g.lr.median()):.4f}")

    # ---- one sum with the Vulnerabilities, or a bracket of its own
    print("\n== a point of it, by what the Vulnerabilities add (pairs whose number changes by one or more, under 5) ==")
    res["points"] = {}
    for V in (0.0, 5.0, 10.0, 15.0):
        g = nul[(nul.c0 != nul.c1) & (nul.V == V)]
        if len(g) < 100:
            print(f"  {V:.0f} points standing: n={len(g)}")
            continue
        dc = (g.c1 - g.c0).to_numpy()
        per = float(np.median(g.lr.to_numpy() / dc))
        mid = (g.c0 + g.c1).to_numpy() / 2
        r = {"n": int(len(g)), "per_point": per, "one_sum": float(np.median(1 / (100 + V + mid))), "own_bracket": float(np.median(1 / (100 + mid)))}
        res["points"][f"{V:.0f}"] = r
        print(f"  {V:4.0f} points standing: n={r['n']:6d}  {per:.3%} a point; in one sum with them {r['one_sum']:.3%}, in a bracket of its own {r['own_bracket']:.3%}")
    with open(os.path.join(OUT, "zen_count.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)


if __name__ == "__main__":
    main()
