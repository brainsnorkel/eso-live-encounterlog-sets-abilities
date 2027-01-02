"""Who a buff on the attacker came from: the player's own cast, or someone
else's. The scan keeps, per hit, 'pmask' (a copy the player cast on themselves
stands) and 'omask' (a copy from anyone else stands). Here: each buff's reach
(share of the context's damage dealt with it standing) split three ways.

A buff that mostly stands as the player's own copy is part of that player's
build, not something the group brought them; one that stands as both is one
the group need not bring for that player.

Usage: provided.py"""
import os

import numpy as np
import pandas as pd

from load import load
from pairs_lib import fight_frame, meta
from reach import MIN_DUR, contexts
from watch import SRC_BITS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
EFFECTS = ["Major Courage", "Minor Courage", "Powerful Assault", "Pearlescent Ward", "Aggressive Horn",
           "Major Slayer", "Minor Slayer", "Major Berserk", "Minor Berserk", "Major Force", "Minor Force",
           "Lucent Echoes", "Magical Banner", "Major Brutality", "Major Sorcery", "Minor Brutality", "Minor Sorcery",
           "Major Savagery", "Major Prophecy", "Minor Savagery", "Minor Prophecy", "Empower", "Aura of Pride", "Resonating Glyphic"]
# a pair of which either one will do (statpairs.py, critrate.py)
JOINT = {"Major Brutality or Sorcery": ("Major Brutality", "Major Sorcery"),
         "Minor Brutality or Sorcery": ("Minor Brutality", "Minor Sorcery"),
         "Major Savagery or Prophecy": ("Major Savagery", "Major Prophecy"),
         "Minor Savagery or Prophecy": ("Minor Savagery", "Minor Prophecy")}


def main():
    hits, fights, logs, players = load()
    m = meta()
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    h = np.asarray(hits)
    h = h[(h["kind"] <= 5) & (h["pet"] == 0)]
    ctx_of = ff.ctx.to_numpy()
    rows = []
    for ctx in ("12 vet trial", "2-4 vet"):
        hs = h[(ctx_of[h["gf"]] == ctx) & (h["boss"] == 1)]
        gf = hs["gf"]
        first = pd.Series(hs["ms"]).groupby(gf).min()
        last = pd.Series(hs["ms"]).groupby(gf).max()
        keep = ((last - first) / 1000.0 >= MIN_DUR)
        hs = hs[np.isin(gf, keep[keep].index.to_numpy())]
        val = hs["val"].astype(np.float64)
        total = val.sum()
        for name in EFFECTS + list(JOINT):
            b = np.uint64(0)
            for part in JOINT.get(name, (name,)):
                b |= np.uint64(1 << SRC_BITS[part])
            on = (hs["smask"] & b) != 0
            own = (hs["pmask"] & b) != 0
            oth = (hs["omask"] & b) != 0
            rows.append({"ctx": ctx, "effect": name, "reach": val[on].sum() / total,
                         "own only": val[on & own & ~oth].sum() / total,
                         "other's only": val[on & oth & ~own].sum() / total,
                         "both": val[on & own & oth].sum() / total,
                         "neither known": val[on & ~own & ~oth].sum() / total})
    res = pd.DataFrame(rows)
    res["from others, of the reach"] = (res["other's only"] + res["both"]) / res["reach"]
    res["own copy would do, of the reach"] = (res["own only"] + res["both"]) / res["reach"]
    res.to_csv(os.path.join(OUT, "provided.csv"), index=False)
    pd.set_option("display.width", 240)
    pct = "{:.1%}".format
    for ctx in ("12 vet trial", "2-4 vet"):
        t = res[res.ctx == ctx].drop(columns="ctx")
        print(f"\n== {ctx}, boss hits by players: share of the damage dealt with the buff standing, by whose copy ==")
        print(t.to_string(index=False, formatters={c: pct for c in t.columns if c != "effect"}))


if __name__ == "__main__":
    main()
