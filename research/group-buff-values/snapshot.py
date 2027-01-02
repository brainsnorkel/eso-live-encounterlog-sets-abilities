"""Does a hit take the attacker's buffs of its own instant, or of the cast it
came from?

Every hit carries the attacker's effects at its own instant ('smask') and at
the BEGIN_CAST its castTrackId names ('cmask': for a tick, the cast that put
the damage over time down). Two consecutive hits of one ability by one player
on one target can then differ in an effect E in three ways:

  H  at the hit only: E flipped between the two hits, both from casts made in
     the same state of E (mostly the same cast)
  C  at the cast only: the two hits come from two casts, one made with E and
     one without, and E stands alike at both hits
  B  both: the cast and the hit differ alike

An effect read at the hit gives its factor in H and B and 1 in C; one fixed
at the cast gives it in C and B and 1 in H; a hit that does not scale with
the effect gives 1 everywhere.

Usage: snapshot.py"""
import os

import numpy as np
import pandas as pd

from load import load
from pairs_lib import fight_frame, meta
from watch import REAL_MASK, SRC_BITS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
MAX_GAP_MS = 4000
NEAR = 30
EFFECTS = ["Major Courage", "Minor Courage", "Powerful Assault", "Pearlescent Ward", "Aggressive Horn",
           "Major Slayer", "Major Berserk", "Minor Berserk", "Major Force", "Minor Force", "Lucent Echoes",
           "Major Brutality", "Major Sorcery", "Empower", "Major Resolve", "Minor Heroism", "Minor Endurance", "Aura of Pride", "Resonating Glyphic"]
CRIT_ONLY = {"Major Force", "Minor Force", "Lucent Echoes"}


def main():
    hits, fights, logs, players = load()
    h = np.asarray(hits)
    ok = ((h["pet"] == 0) & (h["kind"] <= 3) & (h["over"] == 0) & (h["tshield"] == 0) & (h["val"] > 0)
          & (h["cdt"] >= 0))
    h = h[ok]
    order = np.lexsort((h["ms"], h["kind"], h["tgt"], h["aid"], h["gs"], h["gf"]))
    h = h[order]
    a, b = h[:-1], h[1:]
    real = np.uint64(REAL_MASK)
    near = np.minimum.reduce([a["sdt"], a["tdt"], b["sdt"], b["tdt"], a["sdn"], a["tdn"], b["sdn"], b["tdn"]])
    same = ((a["gf"] == b["gf"]) & (a["gs"] == b["gs"]) & (a["aid"] == b["aid"]) & (a["tgt"] == b["tgt"])
            & (a["kind"] == b["kind"]) & (b["ms"] - a["ms"] <= MAX_GAP_MS) & (b["ms"] > a["ms"])
            & (a["mag"] == b["mag"]) & (a["stam"] == b["stam"]) & (near >= NEAR)
            & (((a["pat"] | b["pat"]) & 3) == 0)
            & (((a["tmask"] ^ b["tmask"]) & real) == 0))
    a, b = a[same], b[same]
    m = meta()
    ff = fight_frame(m)
    sizec = ff.sizec.to_numpy()[a["gf"]]
    lr = np.log(b["val"].astype(np.float64) / a["val"])
    ds = (a["smask"] ^ b["smask"]) & real
    dc = (a["cmask"] ^ b["cmask"]) & real
    same_cast = a["cast"] == b["cast"]
    tick = a["kind"] >= 2
    crit = (a["kind"] % 2) == 1
    names = m.get("abilities") or {}
    print(len(a), "pairs with the cast of both hits known;", int(same_cast.sum()), "of one cast,", int((~same_cast).sum()), "of two")
    lines = []
    rows = []
    for name in EFFECTS:
        bit = np.uint64(1 << SRC_BITS[name])
        use = (sizec == 2) & (crit if name in CRIT_ONLY else np.ones(len(a), bool))
        hit_only = use & (ds == bit) & ((dc & bit) == 0)
        cast_only = use & (ds == 0) & (dc == bit)
        both = use & (ds == bit) & ((dc & bit) != 0) & (((a["smask"] ^ a["cmask"]) & bit) == 0) & (((b["smask"] ^ b["cmask"]) & bit) == 0)
        out = [f"{name:18s}"]
        for label, sel, mask_b in (("H hit only", hit_only, b["smask"]), ("C cast only", cast_only, b["cmask"]), ("B both", both, b["smask"])):
            for kind, ksel in (("ticks", tick), ("direct", ~tick)):
                s = sel & ksel
                n = int(s.sum())
                if n < 40:
                    out.append(f"{label[:1]} {kind}: n={n:6d}        ")
                    continue
                gained = (mask_b[s] & bit) != 0
                x = np.where(gained, lr[s], -lr[s])
                out.append(f"{label[:1]} {kind}: n={n:6d} {np.exp(np.median(x)):.4f}")
                rows.append({"effect": name, "type": label[:1], "kind": kind, "n": n, "median": float(np.exp(np.median(x))),
                             "same": float(np.mean(np.abs(x) < 0.002)), "logs": int(len(np.unique(a["log"][s]))),
                             "gain": float(np.exp(np.median(x[gained]))) if gained.any() else np.nan,
                             "fade": float(np.exp(np.median(x[~gained]))) if (~gained).any() else np.nan})
        lines.append("  ".join(out))
    print("\n== large groups: median factor by where the effect differs (H at the hit only, C at the cast only, B both) ==")
    for line in lines:
        print(line)
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "snapshot.csv"), index=False)
    pd.set_option("display.width", 220)
    print("\n" + res.to_string(index=False, float_format="{:.4f}".format))

    # per ability, ticks only: Major Courage at the hit only (H) and at the cast only (C)
    bit = np.uint64(1 << SRC_BITS["Major Courage"])
    print("\n== Major Courage on ticks, by ability (large groups; 40 or more pairs of either kind) ==")
    print(f"  {'ability':30s} {'id':>7s}  {'H: n':>6s} {'factor':>7s}   {'C: n':>6s} {'factor':>7s}   {'B: n':>6s} {'factor':>7s}   reads")
    hsel = (sizec == 2) & tick & (ds == bit) & ((dc & bit) == 0)
    csel = (sizec == 2) & tick & (ds == 0) & (dc == bit)
    bsel = (sizec == 2) & tick & (ds == bit) & ((dc & bit) != 0)
    dmg = pd.Series(h["val"].astype(np.float64)).groupby(h["aid"]).sum()
    abil = []
    for aid in np.unique(a["aid"][hsel | csel]):
        cells = []
        f = {}
        for key, sel, mask_b in (("H", hsel, b["smask"]), ("C", csel, b["cmask"]), ("B", bsel, b["smask"])):
            s = sel & (a["aid"] == aid)
            n = int(s.sum())
            if n >= 40:
                gained = (mask_b[s] & bit) != 0
                f[key] = float(np.exp(np.median(np.where(gained, lr[s], -lr[s]))))
                cells.append(f"{n:6d} {f[key]:7.4f}")
            else:
                cells.append(f"{n:6d} {'':7s}")
        if "H" not in f and "C" not in f:
            continue
        reads = ""
        if "H" in f and "C" in f:
            reads = "at the hit" if f["H"] > 1.03 and f["C"] < 1.02 else "at the cast" if f["C"] > 1.03 and f["H"] < 1.02 else \
                "neither" if f["H"] < 1.02 and f["C"] < 1.02 else "both?"
        elif "H" in f:
            reads = "at the hit" if f["H"] > 1.03 else "not at the hit"
        abil.append((float(dmg.get(aid, 0.0)), aid, cells, reads))
    for d, aid, cells, reads in sorted(abil, reverse=True)[:45]:
        print(f"  {str(names.get(str(int(aid)), ''))[:30]:30s} {int(aid):7d}  " + "   ".join(cells) + f"   {reads}")
    tot = sum(x[0] for x in abil) or 1.0
    for kind in ("at the hit", "at the cast", "neither", "both?", "not at the hit"):
        print(f"  share of these abilities' damage: {kind:15s} {sum(x[0] for x in abil if x[3] == kind) / tot:6.1%}")


if __name__ == "__main__":
    main()
