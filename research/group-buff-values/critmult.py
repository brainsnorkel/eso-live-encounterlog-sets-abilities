"""The critical multiplier as the game applied it: ratio of a critical hit to
a normal hit of the same ability by the same player on the same target with
the same followed effects (data/_critpairs.npy), against the sum of the
critical-damage effects that stood at that moment."""
import os

import numpy as np
import pandas as pd

from load import DATA
from pairs_lib import fight_frame, meta
from watch import SRC_BITS, TGT_BITS

# percentage points of critical damage each followed effect gives (the game's texts)
SRC_CRIT = {"Major Force": 20, "Minor Force": 10, "Lucent Echoes": 11, "Fated Fortune": 12}
TGT_CRIT = {"Major Brittle": 20, "Minor Brittle": 10, "Flame Weakness": 5, "Frost Weakness": 5,
            "Shock Weakness": 5, "Elemental Catalyst": 15}


def crit_sum(smask, tmask):
    s = np.zeros(len(smask), dtype=np.int32)
    for n, v in SRC_CRIT.items():
        s += v * ((smask >> np.uint64(SRC_BITS[n])) & np.uint64(1)).astype(np.int32)
    for n, v in TGT_CRIT.items():
        s += v * ((tmask >> np.uint64(TGT_BITS[n])) & np.uint64(1)).astype(np.int32)
    return s


def main():
    c = np.load(os.path.join(DATA, "_critpairs.npy"))
    m = meta()
    ff = fight_frame(m)
    person = np.array([p["key"] for p in m["players"]])
    df = pd.DataFrame({"mult": c["mult"], "gf": c["gf"], "gs": c["gs"], "log": c["log"], "tick": c["tick"],
                       "boss": c["boss"], "group": crit_sum(c["smask"], c["tmask"]), "val": c["val"],
                       "near": (c["sdt"] < 30) | (c["tdt"] < 30), "aid": c["aid"]})
    df["person"] = person[df.gs.to_numpy()]
    df = df.merge(ff[["gf", "sizec", "difficulty", "trial", "version"]], on="gf", how="left")
    df = df[~df.near & (df.mult > 1.2) & (df.mult < 3.2)]
    df["cd"] = (df.mult - 1) * 100          # critical damage, percentage points over a normal hit
    print(len(df), "pairs after dropping those in the instant of a change and outliers")
    pd.set_option("display.width", 220)
    for size, label in ((2, "large groups"), (1, "small groups")):
        d = df[df.sizec == size]
        print(f"\n== {label}: measured critical damage by the group-provided critical damage standing ==")
        rows = []
        for g, dd in d.groupby(pd.cut(d.group, [-1, 0, 10, 20, 30, 40, 50, 100])):
            if len(dd) < 50:
                continue
            q = np.percentile(dd.cd, [10, 25, 50, 75, 90])
            rows.append({"group crit pts": str(g), "n": len(dd), "people": dd.person.nunique(),
                         "p10": q[0], "p25": q[1], "median": q[2], "p75": q[3], "p90": q[4],
                         "at 125 cap": float(((dd.cd > 123.5) & (dd.cd < 126.5)).mean()),
                         "over 126.5": float((dd.cd >= 126.5).mean())})
        print(pd.DataFrame(rows).to_string(index=False, float_format="{:.1f}".format,
                                           formatters={"at 125 cap": "{:.1%}".format, "over 126.5": "{:.1%}".format}))
        # histogram of all
        print("  histogram of measured critical damage (all states), 5-point bins:")
        counts, edges = np.histogram(d.cd, bins=np.arange(40, 165, 5))
        for cnt, e in zip(counts, edges[:-1]):
            print(f"   {e:5.0f} {cnt:7d} {'#' * int(60 * cnt / counts.max())}")
        # per person: own crit damage = measured minus group points, when under the cap
        under = d[d.cd < 122]
        own = (under.cd - under.group)
        per = under.assign(own=own).groupby("person").agg(own=("own", "median"), n=("own", "size"))
        per = per[per.n >= 30]
        q = np.percentile(per.own, [10, 25, 50, 75, 90])
        print(f"  own critical damage (measured minus group points, pairs under the cap), {len(per)} people with 30+ pairs:"
              f" p10 {q[0]:.0f}  p25 {q[1]:.0f}  median {q[2]:.0f}  p75 {q[3]:.0f}  p90 {q[4]:.0f}")
    df.to_pickle(os.path.join(os.path.dirname(DATA), "out", "critmult.pkl"))


if __name__ == "__main__":
    main()
