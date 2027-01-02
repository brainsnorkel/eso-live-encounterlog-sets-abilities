"""Do Brutality and Sorcery cover for each other?

One-effect pairs of Minor / Major Brutality and Sorcery, split by whether the
sister buff of the same rank stood at both hits. If the two of one rank do not
stack, a flip with the sister standing changes nothing and a flip without it
gives the full factor.

What this output supports, after the third review (review_c/a1_statpairs.py):
within a rank the two do not stack (strong for the Minor pair; thin for the
Major pair, most of whose pairs are from 12.1). It does not establish why: the
idea that the game reads the higher of weapon and spell damage predicts the
cross-rank cells, and those few hundred pairs disagree with each other. Game
version 12.1 took Sorcery and Prophecy out (sister_by_version.py).

Usage: statpairs.py"""
import numpy as np

from pairs_lib import cluster_boot_median, fight_frame, load_pairs, meta
from watch import SRC_BITS

PAIRS = [("Minor Brutality", "Minor Sorcery"), ("Minor Sorcery", "Minor Brutality"),
         ("Major Brutality", "Major Sorcery"), ("Major Sorcery", "Major Brutality")]


def main():
    m = meta()
    ff = fight_frame(m)
    allp = load_pairs()
    pr = allp[(allp.cls == 1) & allp.clear].merge(ff[["gf", "sizec"]], on="gf", how="left")
    print(f"{'effect flipped':17s} {'sister':17s} {'group':6s} {'n':>6s} {'logs':>5s} {'median':>7s} {'lo':>7s} {'hi':>7s} {'no change':>9s} {'p25':>7s} {'p75':>7s}")
    for name, sister in PAIRS:
        d = pr[pr.name == name]
        sb = np.uint64(1 << SRC_BITS[sister])
        has = (d.s_other.to_numpy().astype(np.uint64) & sb) != 0
        for size, sl in ((2, "large"), (1, "small")):
            for label, sel in (("stands", has), ("absent", ~has)):
                x = d[(d.sizec.to_numpy() == size) & sel]
                if len(x) < 30:
                    print(f"{name:17s} {label:17s} {sl:6s} {len(x):6d}")
                    continue
                lo, hi = cluster_boot_median(x.lr.to_numpy(), x.log.to_numpy())
                q = np.percentile(x.lr, [25, 75])
                print(f"{name:17s} {label:17s} {sl:6s} {len(x):6d} {x.log.nunique():5d} {np.exp(x.lr.median()):7.4f} {np.exp(lo):7.4f} {np.exp(hi):7.4f} "
                      f"{np.mean(np.abs(x.lr) < 0.002):9.2f} {np.exp(q[0]):7.4f} {np.exp(q[1]):7.4f}")
    # by ability kind for the 'absent' case of the minors
    for name, sister in PAIRS[:2]:
        d = pr[(pr.name == name) & (pr.sizec == 2)]
        sb = np.uint64(1 << SRC_BITS[sister])
        d = d[(d.s_other.to_numpy().astype(np.uint64) & sb) == 0]
        for label, sel in (("ticks", d.tick), ("direct", ~d.tick)):
            x = d[sel]
            if len(x) >= 30:
                print(f"  {name}, sister absent, large, {label}: n={len(x)} median {np.exp(x.lr.median()):.4f}, no change {np.mean(np.abs(x.lr) < 0.002):.2f}")


if __name__ == "__main__":
    main()
