"""Table 1: what each followed effect does to a hit, measured from pairs of
consecutive hits that differ in that one effect. Also the noise floor (null
pairs) and the placebos. Writes out/effects.csv and prints the tables."""
import os
import sys

import numpy as np
import pandas as pd

from pairs_lib import cluster_boot_median, fight_frame, load_pairs, meta

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
SAME = 0.002          # |log ratio| under this: the hit did not change


def summarise(g, boot=True):
    lr = g["lr"].to_numpy()
    med = float(np.median(lr))
    lo, hi = cluster_boot_median(lr, g["log"].to_numpy()) if boot and len(g) >= 30 else (np.nan, np.nan)
    gn, fd = g.loc[g["gained"], "lr"], g.loc[~g["gained"], "lr"]
    return {
        "n": len(g), "logs": g["log"].nunique(), "people": g["person"].nunique(),
        "median": np.exp(med), "lo": np.exp(lo), "hi": np.exp(hi),
        "p25": np.exp(np.percentile(lr, 25)), "p75": np.exp(np.percentile(lr, 75)),
        "same": float(np.mean(np.abs(lr) < SAME)),
        "gain": np.exp(gn.median()) if len(gn) else np.nan, "n_gain": len(gn),
        "fade": np.exp(fd.median()) if len(fd) else np.nan,
    }


def main():
    ignore_status = "--ignore-status" in sys.argv
    df = load_pairs(ignore_status=ignore_status)
    m = meta()
    ff = fight_frame(m)
    df = df.merge(ff[["gf", "sizec", "difficulty", "version", "trial"]], on="gf", how="left")
    person = np.array([p["key"] for p in m["players"]])
    df["person"] = person[df["gs"].to_numpy()]
    print(len(df), "pairs;", (df.cls == 0).sum(), "null,", (df.cls == 1).sum(), "one real effect,",
          (df.cls == 2).sum(), "one placebo,", (df.cls == 9).sum(), "more than one")

    print("\n== Noise floor: pairs with no followed real effect changed (later / earlier) ==")
    null = df[(df.cls == 0) & df.clear]
    for label, sel in (("direct hits", ~null.tick), ("ticks", null.tick),
                       ("direct, same bar", ~null.tick & null.same_bar), ("ticks, same bar", null.tick & null.same_bar)):
        lr = null.loc[sel, "lr"].to_numpy()
        dev = np.abs(lr)
        print(f"  {label:18s} n={len(lr):8d}  equal={np.mean(lr == 0):.3f}  <0.2%={np.mean(dev < .002):.3f}"
              f"  <1%={np.mean(dev < .01):.3f}  <2%={np.mean(dev < .02):.3f}  <5%={np.mean(dev < .05):.3f}"
              f"  median={np.exp(np.median(lr)):.4f}  mean={np.exp(lr.mean()):.4f}")

    rows = []
    tr = df[(df.cls.isin([1, 2])) & df.clear]
    print("\npairs with one effect changed:", (df.cls.isin([1, 2])).sum(), "of which clear of the instant of change:", len(tr))
    for (name, placebo, side), g in tr.groupby(["name", "placebo", "side"]):
        for size, sl in ((2, "large"), (1, "small"), (0, "solo")):
            for crit in (0, 1):
                gg = g[(g.sizec == size) & (g.crit == crit)]
                if len(gg) < 40:
                    continue
                r = summarise(gg)
                r.update({"effect": name, "placebo": placebo, "on": "attacker" if side == 1 else "target",
                          "group": sl, "hits": "critical" if crit else "normal"})
                rows.append(r)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "effects_ignore_status.csv" if ignore_status else "effects.csv"), index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    cols = ["effect", "on", "group", "hits", "n", "logs", "people", "median", "lo", "hi", "p25", "p75", "same", "gain", "fade"]
    fmt = {c: "{:.4f}".format for c in ("median", "lo", "hi", "p25", "p75", "gain", "fade")}
    fmt["same"] = "{:.2f}".format
    print("\n== Placebos (effects the damage formula does not read) ==")
    print(res[res.placebo][cols].sort_values(["group", "effect", "hits"]).to_string(index=False, formatters=fmt))
    print("\n== Real candidates ==")
    print(res[~res.placebo][cols].sort_values(["group", "on", "effect", "hits"]).to_string(index=False, formatters=fmt))


if __name__ == "__main__":
    main()
