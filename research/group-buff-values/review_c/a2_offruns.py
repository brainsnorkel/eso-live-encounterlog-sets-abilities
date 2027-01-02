"""Review C, part A, second test: is the flipped buff's own state trustworthy
in the 'sister standing' pairs?

For every one-effect pair of Minor / Major Brutality and Sorcery (large
groups), find the hit at which the flipped buff was off and the run of the
player's consecutive hits (same fight) with it off. Its length: 'inner' = last
off hit - first off hit; 'outer' = next on hit - last on hit before. A
refresh glitch (the buff never really left) shows as short runs. Compared:
sister standing against sister absent, by version.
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
from watch import SRC_BITS  # noqa: E402

SH = np.int64(1 << 45)


def main():
    with open(CACHE_META, encoding="utf-8") as fh:
        m = json.load(fh)
    ff = fight_frame(m)
    H = np.load(CACHE, mmap_mode="r")
    gf = np.asarray(H["gf"])
    sel = (np.asarray(H["pet"]) == 0) & (ff.sizec.to_numpy()[gf] == 2)
    gf = gf[sel]
    gs = np.asarray(H["gs"])[sel].astype(np.int64)
    ms = np.asarray(H["ms"])[sel].astype(np.int64)
    sm = np.asarray(H["smask"])[sel]
    assert ms.max() < SH
    combo = gf.astype(np.int64) * 1_000_000 + gs
    ucombo, bid = np.unique(combo, return_inverse=True)
    key = bid.astype(np.int64) * SH + ms
    o = np.argsort(key, kind="stable")
    key, bid, ms, sm = key[o], bid[o], ms[o], sm[o]
    print(len(key), "large-group player hits")

    allp = load_pairs()
    raw = np.load(os.path.join(os.path.dirname(HERE), "data", "_pairs.npy"), mmap_mode="r")
    allp["ms"] = np.asarray(raw["ms"])
    pr = allp[(allp.cls == 1) & allp.clear].merge(ff[["gf", "sizec", "version"]], on="gf", how="left")
    pr = pr[pr.sizec == 2]
    sisters = {"Minor Brutality": "Minor Sorcery", "Minor Sorcery": "Minor Brutality",
               "Major Brutality": "Major Sorcery", "Major Sorcery": "Major Brutality"}
    for name, sister in sisters.items():
        d = pr[pr.name == name].copy()
        bitv = np.uint64(1 << SRC_BITS[name])
        on = (sm & bitv) != 0
        # run boundaries inside each player-fight block
        newrun = np.ones(len(on), bool)
        newrun[1:] = (on[1:] != on[:-1]) | (bid[1:] != bid[:-1])
        rid = np.cumsum(newrun) - 1
        starts = np.nonzero(newrun)[0]
        ends = np.append(starts[1:] - 1, len(on) - 1)
        r_first, r_last = ms[starts], ms[ends]
        r_bid = bid[starts]
        nr = len(starts)
        prev_last = np.full(nr, -1, np.int64)
        next_first = np.full(nr, -1, np.int64)
        same_prev = np.zeros(nr, bool)
        same_prev[1:] = r_bid[1:] == r_bid[:-1]
        prev_last[1:] = np.where(same_prev[1:], r_last[:-1], -1)
        same_next = np.zeros(nr, bool)
        same_next[:-1] = r_bid[:-1] == r_bid[1:]
        next_first[:-1] = np.where(same_next[:-1], r_first[1:], -1)
        # the pair's off hit
        c = d.gf.to_numpy().astype(np.int64) * 1_000_000 + d.gs.to_numpy().astype(np.int64)
        pos = np.searchsorted(ucombo, c)
        assert (ucombo[pos] == c).all()
        off_ms = np.where(d.gained.to_numpy(), d.ms.to_numpy(), d.ms.to_numpy() + d.gap.to_numpy()).astype(np.int64)
        k = pos.astype(np.int64) * SH + off_ms
        i = np.searchsorted(key, k)
        ok = (i < len(key)) & (key[np.minimum(i, len(key) - 1)] == k)
        i = np.minimum(i, len(key) - 1)
        off_ok = ok & ~on[i]
        r = rid[i]
        inner = (r_last[r] - r_first[r]) / 1000.0
        outer = np.where((prev_last[r] >= 0) & (next_first[r] >= 0), (next_first[r] - prev_last[r]) / 1000.0, np.nan)
        d["inner"], d["outer"], d["found"] = inner, outer, off_ok
        sis = (d.s_other.to_numpy().astype(np.uint64) & np.uint64(1 << SRC_BITS[sister])) != 0
        d["sis"] = sis
        print(f"\n=== {name} flipped (sister {sister}), large groups: {len(d)} pairs, off hit found and off: {off_ok.mean():.1%}")
        for v, x in [("all", d)] + list(d.groupby("version")):
            parts = []
            for lab, y in (("stands", x[x.sis & x.found]), ("absent", x[~x.sis & x.found])):
                if len(y) < 10:
                    parts.append(f"{lab} n={len(y)}")
                    continue
                q = np.nanpercentile(y.outer, [25, 50, 75])
                parts.append(f"{lab} n={len(y)}: off-run inner median {y.inner.median():.1f} s, outer p25/50/75 {q[0]:.1f}/{q[1]:.1f}/{q[2]:.1f} s, "
                             f"outer under 2 s {np.mean(y.outer < 2):.0%}")
            print(f"  {v}: " + " | ".join(parts))
        # does the factor depend on the off-run length? (stands and absent apart)
        for lab, y in (("stands", d[d.sis & d.found]), ("absent", d[~d.sis & d.found])):
            if len(y) < 50:
                continue
            for lo_, hi_ in ((0, 2), (2, 10), (10, 1e9)):
                z = y[(y.outer >= lo_) & (y.outer < hi_)]
                if len(z) >= 20:
                    print(f"    {lab}, outer off-run {lo_}-{hi_ if hi_ < 1e8 else ''} s: n={len(z)} median x{np.exp(z.lr.median()):.4f} no-change {np.mean(np.abs(z.lr) < 0.002):.2f}")


if __name__ == "__main__":
    main()
