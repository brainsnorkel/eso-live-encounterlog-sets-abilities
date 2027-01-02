"""What an effect returned in the fights where a group brought it.

uplift.py gives each effect's value over all of a context's boss damage, so an effect that half the
groups never ran shows half its worth. A group deciding what to bring wants the other number: in the
fights where the effect was there, how much of the damage did it stand on, and what did it add?

  brought            the effect stood on BROUGHT (5%) or more of the fight's boss damage
  fights             the share of the context's boss fights in which it was brought
  uptime             of the boss damage in those fights, the share dealt while it stood
  returned           what it added in those fights: added / (damage - added), as in uplift.py,
                     with a 95% interval from resampling logs 400 times (factors held fixed)

The per-fight sums come from uplift.py (out/uplift_fights.pkl, boss hits, fights whose boss hits
span 30 s or more), so the factors are the same ones the value table uses.

Usage: brought.py      writes out/brought.csv and out/brought.txt
"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
BROUGHT = 0.05
ALSO = (0.0, 0.01, 0.10, 0.25)      # other thresholds, to show how much the choice matters


def summary(d, level):
    reach = d.on.to_numpy() / d.total.to_numpy()
    b = d[reach > level] if level == 0.0 else d[reach >= level]
    if not len(b):
        return None
    a, t, on = b.added.sum(), b.total.sum(), b.on.sum()
    return b, {"fights_brought": len(b), "fights_share": len(b) / len(d), "damage_share": t / d.total.sum(),
               "uptime": on / t, "returned": a / (t - a)}


def main():
    f = pd.read_pickle(os.path.join(OUT, "uplift_fights.pkl"))
    f = f[f.kind != "placebo"]
    rng = np.random.default_rng(11)
    rows, lines = [], []
    for (ctx, effect), d in f.groupby(["ctx", "effect"], sort=False):
        got = summary(d, BROUGHT)
        if got is None:
            continue
        b, row = got
        r = b.on.to_numpy() / b.total.to_numpy()
        row.update({"ctx": ctx, "effect": effect, "kind": d.kind.iloc[0], "fights": len(d),
                    "uptime_p25": float(np.percentile(r, 25)), "uptime_median": float(np.median(r)), "uptime_p75": float(np.percentile(r, 75))})
        g = b.groupby("log")[["added", "total"]].sum()
        if len(g) >= 5:
            picks = rng.integers(0, len(g), size=(400, len(g)))
            a, t = g.added.to_numpy()[picks].sum(axis=1), g.total.to_numpy()[picks].sum(axis=1)
            row["lo"], row["hi"] = np.percentile(a / (t - a), [2.5, 97.5])
        row["logs"] = len(g)
        for level in ALSO:
            other = summary(d, level)
            tag = "any" if level == 0.0 else f"{int(100 * level)}"
            row[f"returned_{tag}"] = other[1]["returned"] if other else np.nan
            row[f"fights_share_{tag}"] = other[1]["fights_share"] if other else 0.0
        rows.append(row)
    res = pd.DataFrame(rows)
    first = ["ctx", "effect", "kind", "fights", "fights_brought", "fights_share", "damage_share", "logs", "uptime", "uptime_p25",
             "uptime_median", "uptime_p75", "returned", "lo", "hi"]
    res = res[first + [c for c in res.columns if c not in first]]
    res.to_csv(os.path.join(OUT, "brought.csv"), index=False)
    for ctx in ("12 vet trial", "2-4 vet", "2-4 normal"):
        t = res[res.ctx == ctx].sort_values("returned", ascending=False)
        if not len(t):
            continue
        lines.append(f"\n== {ctx}: boss fights {int(t.fights.max())}; brought = stood on {BROUGHT:.0%} or more of the fight's boss damage ==")
        lines.append(f"  {'effect':46s} fights  share  logs  uptime (p25 / median / p75 by fight)   returned [95%]        returned if brought means: any, 1%, 10%, 25%   (share of fights: any, 25%)")
        for r in t.to_dict("records"):
            ci = f"[{r['lo']:.1%}, {r['hi']:.1%}]" if not pd.isna(r.get("lo", np.nan)) else ""
            lines.append(f"  {r['effect']:46s} {r['fights_brought']:5d}  {r['fights_share']:5.1%}  {r['logs']:4d}  {r['uptime']:5.1%}  ({r['uptime_p25']:4.0%} / {r['uptime_median']:4.0%} / {r['uptime_p75']:4.0%})"
                         f"            {r['returned']:6.2%} {ci:16s}   {r['returned_any']:6.2%} {r['returned_1']:6.2%} {r['returned_10']:6.2%} {r['returned_25']:6.2%}"
                         f"      ({r['fights_share_any']:4.0%}, {r['fights_share_25']:4.0%})")
    text = "\n".join(lines)
    with open(os.path.join(OUT, "brought.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text.lstrip("\n") + "\n")
    print(text)


if __name__ == "__main__":
    main()
