"""Text histograms of the measured factor for chosen effects.
Usage: hist.py "Major Breach" [large|small] [crit|normal|both]"""
import sys

import numpy as np

from pairs_lib import fight_frame, load_pairs, meta


def show(df, name, size, hits, lo=0.94, hi=1.26, step=0.01):
    sel = (df.cls.isin([1, 2])) & df.clear & (df.name == name) & (df.sizec == size)
    if hits != "both":
        sel &= df.crit == (1 if hits == "crit" else 0)
    r = np.exp(df.loc[sel, "lr"].to_numpy())
    print(f"\n{name} ({'large' if size == 2 else 'small'}, {hits}): n={len(r)}  median={np.median(r):.4f}")
    edges = np.arange(lo, hi + step / 2, step)
    counts, _ = np.histogram(r, bins=edges)
    below, above = (r < lo).sum(), (r >= hi).sum()
    peak = counts.max() or 1
    print(f"   <{lo:.2f}: {below}")
    for c, e in zip(counts, edges[:-1]):
        print(f"   {e:.3f} {c:6d} {'#' * int(60 * c / peak)}")
    print(f"  >={hi:.2f}: {above}")


if __name__ == "__main__":
    df = load_pairs()
    ff = fight_frame(meta())
    df = df.merge(ff[["gf", "sizec"]], on="gf", how="left")
    args = sys.argv[1:]
    for spec in args:
        parts = spec.split("|")
        name = parts[0]
        size = 2 if len(parts) < 2 or parts[1] == "large" else 1
        hits = parts[2] if len(parts) > 2 else "both"
        step = float(parts[3]) if len(parts) > 3 else 0.01
        lo = float(parts[4]) if len(parts) > 4 else 0.94
        hi = float(parts[5]) if len(parts) > 5 else 1.26
        show(df, name, size, hits, lo, hi, step)
