"""A second route to the status knife's wider interval, to hold knife_gaps.py's against.

knife_gaps.py widens the knife's interval by resampling: logs are redrawn, and the status-effect damage the edges would
have held without the debuff is moved by a random draw of the spread between other debuffs' gaps. This script takes
the same question by arithmetic instead. The spreads are worked out again from each debuff's ratio and interval as the
tool wrote them. The gain's sensitivity to each spread is its derivative, and the three uncertainties (the choice of
logs, the five effects' spread, the three effects' spread) are added in quadrature.

    python -X utf8 knife_gaps_check.py

Reads out/knife_gaps.json and out/knife_gaps_table_12_vet_trial.pkl. Prints, and writes out/knife_gaps_check.txt.
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
CTX = "12 vet trial"


def spread(y, se):
    """DerSimonian and Laird: the spread between readings beyond what their own intervals allow."""
    w = 1 / se ** 2
    mean = (w * y).sum() / w.sum()
    q = (w * (y - mean) ** 2).sum()
    return float(np.sqrt(max(0.0, (q - (len(y) - 1)) / (w.sum() - (w ** 2).sum() / w.sum()))))


def log_se(r):
    return (np.log(r["hi"]) - np.log(r["lo"])) / 3.92


def main():
    lines = []

    def say(text):
        print(text)
        lines.append(text)

    with open(os.path.join(OUT, "knife_gaps.json"), encoding="utf-8") as fh:
        res = json.load(fh)[CTX]
    others = [v["all"] for v in res["placebo_gaps"].values() if "all" in v]
    tau = spread(np.log([x["proc_rate"]["ratio"] for x in others]), np.array([log_se(x["proc_rate"]) for x in others]))
    known = [x for x in others if "known" in x]
    tau_dot = spread(np.log([x["dot_rate"]["ratio"] / x.get("factor", 1.0) for x in known]), np.array([log_se(x["dot_rate"]) for x in known]))
    say(f"the spread between {len(others)} other debuffs, the five effects per ordinary hit: {tau:.4f} (the tool: {res['placebo_gaps_all']['tau']:.4f})")
    say(f"the spread between {len(known)} of them, the three effects per second: {tau_dot:.4f} (the tool: {res['placebo_gaps_all']['dot']['tau']:.4f})")

    d = pd.read_pickle(os.path.join(OUT, "knife_gaps_table_" + CTX.replace(" ", "_") + ".pkl"))
    d = d.assign(x_five=d.g_procw / d.g_ord * d.e_ord, x_three=d.g_dotw / d.g_s * d.e_s)
    g = d[["e_w", "e_procw", "e_dotw", "x_five", "x_three"]].groupby(d["log"]).sum().to_numpy()

    def gain(t):
        return t[0] / (t[0] - t[1] - t[2] + t[3] + t[4]) - 1
    t = g.sum(axis=0)
    est = gain(t)
    rng = np.random.default_rng(11)
    boot = np.array([gain(g[rng.integers(0, len(g), len(g))].sum(axis=0)) for _ in range(4000)])
    se_logs = float(boot.std(ddof=1))
    den = t[0] - t[1] - t[2] + t[3] + t[4]
    d_five, d_three = -t[0] * t[3] / den ** 2, -t[0] * t[4] / den ** 2      # the gain's change per unit of each log factor
    se = float(np.sqrt(se_logs ** 2 + (d_five * tau) ** 2 + (d_three * tau_dot) ** 2))
    up = res["uptime"]
    w = res["gain_mixed_wide"]
    say(f"{len(d)} gaps in {len(g)} logs; the gain while the debuff stands {est:+.4%} (the tool: {res['gain_mixed']['standing']:+.4%})")
    say(f"its standard error from the choice of logs {se_logs:.4%}, from the five's spread {abs(d_five) * tau:.4%}, from the three's {abs(d_three) * tau_dot:.4%}; together {se:.4%}")
    say(f"the share of the variance that is the spreads': {1 - se_logs ** 2 / se ** 2:.0%}")
    say(f"while it stands: [{est - 1.96 * se:+.2%}, {est + 1.96 * se:+.2%}] (the tool: [{w['lo']:+.2%}, {w['hi']:+.2%}])")
    say(f"over a fight, at an uptime of {up:.1%}: {est * up:+.2%} [{(est - 1.96 * se) * up:+.2%}, {(est + 1.96 * se) * up:+.2%}] "
        f"(the tool: [{w['kept_lo']:+.2%}, {w['kept_hi']:+.2%}])")
    lo_, hi_ = np.percentile(boot, [2.5, 97.5])
    say(f"from the choice of logs alone: [{lo_ * up:+.2%}, {hi_ * up:+.2%}] (the tool: [{res['gain_mixed']['kept_lo']:+.2%}, {res['gain_mixed']['kept_hi']:+.2%}])")
    with open(os.path.join(OUT, "knife_gaps_check.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
