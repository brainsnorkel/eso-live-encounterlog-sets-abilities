"""Table 2a: reach. For each followed effect, the share of the group's damage
that was dealt while the effect stood (on the attacker, or on the target hit),
per fight and summed over each context. Writes out/reach_fights.parquet-like
csv (one row per fight and effect) and out/reach.csv (per context)."""
import os

import numpy as np
import pandas as pd

from load import load
from pairs_lib import fight_frame, meta
from standard import clear
from watch import PLACEBO_BASE, SRC_NAMES, TGT_NAMES

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
MIN_DUR = 30.0


def contexts(ff):
    c = np.full(len(ff), "", dtype=object)
    c[(ff["size"] == "large") & (ff.difficulty == "VETERAN") & ff.trial] = "12 vet trial"
    c[(ff["size"] == "large") & (ff.difficulty == "NORMAL") & ff.trial] = "12 normal trial"
    c[(ff["size"] == "small") & (ff.difficulty == "VETERAN") & ~ff.trial] = "2-4 vet"
    c[(ff["size"] == "small") & (ff.difficulty == "NORMAL") & ~ff.trial] = "2-4 normal"
    c[(ff["size"] == "solo") & (ff.difficulty != "NONE")] = "solo instance"
    return c


def main():
    hits, fights, logs, players = load()
    h = np.asarray(hits)
    m = meta()
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    nf = len(ff)
    dmg_ok = h["kind"] <= 5
    out_rows = []
    for scope, sel in (("boss", h["boss"] == 1), ("all", np.ones(len(h), bool))):
        hs = h[sel & dmg_ok]
        clear(hs, fights)      # Standard of Might in 11.2: its caster's alone
        gf = hs["gf"]
        val = hs["val"].astype(np.float64)
        crit = (hs["kind"] == 1) | (hs["kind"] == 3)
        tot = np.bincount(gf, weights=val, minlength=nf)
        tot_crit = np.bincount(gf, weights=val * crit, minlength=nf)
        first = np.full(nf, np.iinfo(np.int64).max)
        last = np.zeros(nf, dtype=np.int64)
        np.minimum.at(first, gf, hs["ms"])
        np.maximum.at(last, gf, hs["ms"])
        span = np.where(tot > 0, (last - first) / 1000.0, 0.0)
        base = pd.DataFrame({"gf": np.arange(nf), "scope": scope, "dmg": tot, "dmg_crit": tot_crit, "span": span})
        for side, table, col in ((1, SRC_NAMES, "smask"), (2, TGT_NAMES, "tmask")):
            mask = hs[col]
            for bit, name in table.items():
                on = ((mask >> np.uint64(bit)) & np.uint64(1)).astype(bool)
                if not on.any():
                    continue
                t = np.bincount(gf, weights=val * on, minlength=nf)
                tc = np.bincount(gf, weights=val * (on & crit), minlength=nf)
                d = base.copy()
                d["effect"] = name
                d["on"] = "attacker" if side == 1 else "target"
                d["placebo"] = bit >= PLACEBO_BASE
                d["touched"] = t
                d["touched_crit"] = tc
                out_rows.append(d[d.dmg > 0])
    r = pd.concat(out_rows, ignore_index=True)
    r = r.merge(ff[["gf", "ctx", "dur", "version", "zone", "log", "members", "boss_dmg", "dmg"]].rename(columns={"dmg": "fight_dmg"}), on="gf")
    r.to_pickle(os.path.join(OUT, "reach_fights.pkl"))
    ff.to_pickle(os.path.join(OUT, "fights.pkl"))

    # per context: fights of 30 s or more with damage in scope
    rows = []
    for (ctx, scope, effect, on, placebo), g in r[(r.ctx != "") & (r.span >= MIN_DUR)].groupby(["ctx", "scope", "effect", "on", "placebo"]):
        allf = ff[(ff.ctx == ctx)]
        share = g.touched / g.dmg
        rows.append({"ctx": ctx, "scope": scope, "effect": effect, "on": on, "placebo": placebo,
                     "fights_with": int((share >= 0.10).sum()),
                     "reach": g.touched.sum() / g.dmg.sum(),
                     "reach_crit": g.touched_crit.sum() / g.dmg.sum(),
                     "median_reach": float(share.median())})
    res = pd.DataFrame(rows)
    nfights = r[(r.ctx != "") & (r.span >= MIN_DUR)].groupby(["ctx", "scope"]).gf.nunique().rename("fights").reset_index()
    # fights with damage in scope: count from the base totals instead (an effect row exists only if seen)
    res = res.merge(nfights, on=["ctx", "scope"])
    res.to_csv(os.path.join(OUT, "reach.csv"), index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 600)
    for ctx in ("12 vet trial", "2-4 vet", "2-4 normal"):
        for scope in ("boss",):
            t = res[(res.ctx == ctx) & (res.scope == scope) & ~res.placebo].sort_values("reach", ascending=False)
            print(f"\n== {ctx}, {scope} hits, fights of {MIN_DUR:.0f} s or more: {int(t.fights.max()) if len(t) else 0} fights ==")
            print(t[["effect", "on", "fights_with", "reach", "reach_crit", "median_reach"]].to_string(index=False, formatters={
                "reach": "{:.1%}".format, "reach_crit": "{:.1%}".format, "median_reach": "{:.1%}".format}))


if __name__ == "__main__":
    main()
