"""Is a hit that falls inside a same-instant refresh or handover dealt with
the effect, as the scan records it?

The game often writes a refresh as FADED at t and the applying hit and GAINED
a millisecond or two later. The scan bridges such a gap (GRACE_MS) and puts
the effect back on the hits inside it ('pat': 1 an effect on the attacker,
2 one on the target, 8 a status effect on the target, 4 a placebo). Those hits
are kept out of every measurement. Here they are tested: pairs whose two hits
carry the same real effects, of which exactly one hit is a put-back one. If
the put-back hit was truly dealt with the effect, such a pair is a null pair
and its ratio (put-back hit / clear hit) sits on 1 like any other; if it was
dealt without, the ratio sits under 1 by the effect's factor.

Usage: patched_check.py"""
import os

import numpy as np

from load import DATA
from pairs_lib import popcount
from watch import REAL_MASK


def describe(label, x):
    if len(x) < 30:
        print(f"  {label:44s} n={len(x):7d}")
        return
    ax = np.abs(x)
    q = np.percentile(x, [25, 50, 75])
    print(f"  {label:44s} n={len(x):7d}  median {np.exp(q[1]):.4f}  p25 {np.exp(q[0]):.4f}  p75 {np.exp(q[2]):.4f}  "
          f"equal {np.mean(x == 0):.3f}  within 1% {np.mean(ax < 0.01):.3f}  within 5% {np.mean(ax < 0.05):.3f}  "
          f"under 0.97: {np.mean(x < np.log(0.97)):.3f}  over 1.03: {np.mean(x > np.log(1.03)):.3f}")


def main():
    p = np.load(os.path.join(DATA, "_pairs.npy"))
    real = np.uint64(REAL_MASK)
    same = (((p["as"] ^ p["bs"]) & real) == 0) & (((p["at"] ^ p["bt"]) & real) == 0)
    p = p[same]
    ap, bp = p["a_pat"], p["b_pat"]
    print(len(p), "pairs whose two hits carry the same real effects")
    for label, flag in (("an effect on the attacker put back", 1), ("an effect on the target put back", 2),
                        ("a status effect on the target put back", 8)):
        a_has, b_has = (ap & flag) != 0, (bp & flag) != 0
        other = ~np.uint8(flag) & np.uint8(11)
        clean_other = ((ap & other) == 0) & ((bp & other) == 0)
        one = (a_has ^ b_has) & clean_other
        x = np.where(b_has[one], p["logr"][one], -p["logr"][one])       # put-back hit / clear hit
        print(f"\n{label}:")
        describe("put-back hit / clear hit, all", x)
        tick = p["kind"][one] >= 2
        describe("  ticks", x[tick])
        describe("  direct hits", x[~tick])
        describe("  the put-back hit is the later one", x[b_has[one]])
        describe("  the put-back hit is the earlier one", x[~b_has[one]])
    none = ((ap & 11) == 0) & ((bp & 11) == 0)
    x = p["logr"][none]
    print("\nfor comparison, pairs with no put-back hit (later / earlier):")
    describe("all", x)
    describe("  ticks", x[p["kind"][none] >= 2])
    describe("  direct hits", x[p["kind"][none] < 2])


if __name__ == "__main__":
    main()
