"""Pairs of monster hits on players (incoming.py's output): two hits of one
monster's ability on one player, same kind and damage type, at most 4 s
apart, the player's maximum health unchanged, both hits 100 ms or more from
any change of a followed effect on the player or the monster. A pair in
which exactly one followed effect differs gives that effect's factor: the
hit with it over the hit without."""
import glob
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from incoming import DTYPES, SRC_BIT, SRC_NAMES, SRC_REAL, TGT_BIT, TGT_NAMES, TGT_REAL  # noqa: E402

DATA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "inc_data")
CLEAR = 100
GAP = 4000
CLASS = {1: "DK", 2: "Sorcerer", 3: "Nightblade", 4: "Warden", 5: "Necromancer", 6: "Templar", 117: "Arcanist"}


def pairs_of(h, dt_t, dt_s, logi, kinds_same=True):
    order = np.lexsort((h["t"], h["dt"], h["kind"] if kinds_same else np.zeros(len(h), "u1"),
                        h["tgt"], h["aid"], h["src"]))
    h, dt_t, dt_s = h[order], dt_t[order], dt_s[order]
    a, b = slice(None, -1), slice(1, None)
    ok = ((h["src"][a] == h["src"][b]) & (h["aid"][a] == h["aid"][b]) & (h["tgt"][a] == h["tgt"][b])
          & (h["dt"][a] == h["dt"][b]) & (h["t"][b] - h["t"][a] <= GAP) & (h["t"][b] > h["t"][a])
          & (h["thmax"][a] == h["thmax"][b])
          & (dt_t[a] >= CLEAR) & (dt_t[b] >= CLEAR) & (dt_s[a] >= CLEAR) & (dt_s[b] >= CLEAR))
    if kinds_same:
        ok &= h["kind"][a] == h["kind"][b]
    i = np.nonzero(ok)[0]
    x, y = h[i], h[i + 1]
    return pd.DataFrame({"log": logi, "tgt": x["tgt"], "aid": x["aid"], "src": x["src"], "kind": x["kind"],
                         "kind2": y["kind"], "dt": x["dt"], "boss": x["boss"], "sh": x["sh"] | y["sh"],
                         "v0": x["val"], "v1": y["val"], "t0": x["tmask"], "t1": y["tmask"],
                         "s0": x["smask"], "s1": y["smask"]})


def load():
    frames, blocks, classes = [], [], {}
    for li, p in enumerate(sorted(glob.glob(os.path.join(DATA, "*.npz")))):
        z = np.load(p)
        h, dt_t, dt_s = z["hits"], z["dt_t"], z["dt_s"]
        if not len(h):
            continue
        for i, c in enumerate(z["pclass"]):
            classes[(li, i)] = int(c)
        frames.append(pairs_of(h, dt_t, dt_s, li))
        # block pairs: a blocked hit next to an unblocked one of the same ability, nothing else changed
        hb = h[(h["kind"] == 0) | (h["kind"] == 4)]
        sel = ((h["kind"] == 0) | (h["kind"] == 4))
        blocks.append(pairs_of(hb, dt_t[sel], dt_s[sel], li, kinds_same=False))
    return pd.concat(frames, ignore_index=True), pd.concat(blocks, ignore_index=True), classes


def bit(m, b):
    return ((m >> np.uint32(b)) & np.uint32(1)).astype(bool)


def one_effect(df):
    """Pairs where exactly one followed bit differs. Adds side, name, F (with / without), and the masks
    at the 'without' hit (base) for conditioning."""
    td = (df.t0 ^ df.t1).to_numpy(np.uint32)
    sd = (df.s0 ^ df.s1).to_numpy(np.uint32)
    single_t = (td != 0) & ((td & (td - 1)) == 0) & (sd == 0)
    single_s = (sd != 0) & ((sd & (sd - 1)) == 0) & (td == 0)
    out = []
    for side, single, d, names, m0, m1 in (("player", single_t, td, TGT_NAMES, "t0", "t1"),
                                         ("monster", single_s, sd, SRC_NAMES, "s0", "s1")):
        g = df[single].copy()
        dd = d[single]
        b = np.log2(dd).astype(int)
        g["side"] = side
        g["name"] = [names[k] for k in b]
        on1 = (g[m1].to_numpy(np.uint32) & dd) != 0       # effect stands at the later hit
        g["F"] = np.where(on1, g.v1 / g.v0, g.v0 / g.v1)
        g["tb"] = np.where(on1, g.t0, g.t1)                 # masks at the hit without it
        g["sb"] = np.where(on1, g.s0, g.s1)
        out.append(g)
    return pd.concat(out, ignore_index=True)


def summary(g, label):
    if len(g) < 20:
        return f"  {label:58s} n={len(g):6d}"
    q = np.percentile(g.F, [10, 25, 50, 75, 90])
    exact = (np.abs(g.F - q[2]) < 0.0015).mean()
    return (f"  {label:58s} n={len(g):6d} people={g.groupby(['log', 'tgt']).ngroups:5d}  median {q[2]:.4f}"
            f"  middle half {q[1]:.4f}-{q[3]:.4f}  p10-p90 {q[0]:.4f}-{q[4]:.4f}  within 0.15% of median {exact:.0%}")


def main():
    df, blk, classes = load()
    print(len(df), "pairs from", df.log.nunique(), "logs")
    null = df[(df.t0 == df.t1) & (df.s0 == df.s1)]
    r = null.v1 / null.v0
    print(f"null pairs (nothing followed changed): {len(null)}; median {r.median():.4f}; equal hits {(r == 1).mean():.0%};"
          f" within 1% {(np.abs(r - 1) < 0.01).mean():.0%}; shield-involved share {null.sh.mean():.0%}")
    for dt in sorted(null.dt.unique()):
        rr = r[null.dt == dt]
        if len(rr) > 200:
            print(f"   {DTYPES[dt].decode():9s} n={len(rr):7d} equal {(rr == 1).mean():.0%} within 1% {(np.abs(rr - 1) < 0.01).mean():.0%}")
    one = one_effect(df)
    one = one[one.kind <= 3]
    print("\n== one-effect pairs, all damage types ==")
    for side, names, real in (("player", TGT_NAMES, TGT_REAL), ("monster", SRC_NAMES, SRC_REAL)):
        print(f" on the {side}:")
        for n in names:
            g = one[(one.side == side) & (one.name == n)]
            print(summary(g, ("" if n in real else "(placebo) ") + n))

    P = one[one.side == "player"]
    tb = P.tb.to_numpy(np.uint32)
    sb = P.sb.to_numpy(np.uint32)
    print("\n== Protection: one sum, or one bracket each? (no shield on either hit) ==")
    for n, other in (("Major Protection", "Minor Protection"), ("Minor Protection", "Major Protection")):
        g = P[(P.name == n)]
        o = bit(g.tb.to_numpy(np.uint32), TGT_BIT[other])
        print(summary(g[~o & (g.sh == 0)], f"{n}, {other} absent"))
        print(summary(g[o & (g.sh == 0)], f"{n}, {other} standing"))
        for mn in ("Major Maim", "Minor Maim"):
            mm = bit(g.sb.to_numpy(np.uint32), SRC_BIT[mn])
            print(summary(g[~o & mm & (g.sh == 0)], f"{n}, {other} absent, {mn} on the monster"))
        vb = bit(g.tb.to_numpy(np.uint32), TGT_BIT["Major Vulnerability"]) | bit(g.tb.to_numpy(np.uint32), TGT_BIT["Minor Vulnerability"])
        print(summary(g[vb], f"{n}, a Vulnerability on the player"))
        for dt in ("PHYSICAL", "MAGIC", "FIRE", "COLD", "SHOCK", "POISON", "DISEASE", "BLEED", "OBLIVION", "GENERIC"):
            c = DTYPES.index(dt.encode())
            gg = g[~o & (g.dt == c)]
            if len(gg) >= 50:
                print(summary(gg, f"   {n}, {other} absent, {dt}"))
        # per player
        gp = g[~o].groupby(["log", "tgt"]).F.agg(["median", "size"])
        gp = gp[gp["size"] >= 10]
        if len(gp):
            q = np.percentile(gp["median"], [10, 25, 50, 75, 90])
            print(f"   per player ({len(gp)} with 10+ pairs, {other} absent): p10 {q[0]:.4f} p25 {q[1]:.4f} median {q[2]:.4f} p75 {q[3]:.4f} p90 {q[4]:.4f}")

    print("\n== Maim on the monster: does it sum with the player's Protection? ==")
    M = one[one.side == "monster"]
    for n, other in (("Major Maim", "Minor Maim"), ("Minor Maim", "Major Maim")):
        g = M[M.name == n]
        o = bit(g.sb.to_numpy(np.uint32), SRC_BIT[other])
        tpb = g.tb.to_numpy(np.uint32)
        prot = bit(tpb, TGT_BIT["Major Protection"]) | bit(tpb, TGT_BIT["Minor Protection"])
        print(summary(g[~o & ~prot], f"{n}, {other} absent, no Protection"))
        print(summary(g[~o & bit(tpb, TGT_BIT['Major Protection']) & ~bit(tpb, TGT_BIT['Minor Protection'])],
                      f"{n}, {other} absent, Major Protection standing"))
        print(summary(g[o & ~prot], f"{n}, {other} standing, no Protection"))

    print("\n== Resistance: Major and Minor Resolve (+5,948 / +2,974) ==")
    for n, other in (("Major Resolve", "Minor Resolve"), ("Minor Resolve", "Major Resolve")):
        g = P[P.name == n]
        o = bit(g.tb.to_numpy(np.uint32), TGT_BIT[other])
        print(summary(g[~o], f"{n}, {other} absent"))
        print(summary(g[o], f"{n}, {other} standing"))
        for dt in ("PHYSICAL", "MAGIC", "FIRE", "COLD", "SHOCK", "POISON", "DISEASE", "BLEED", "OBLIVION", "GENERIC"):
            c = DTYPES.index(dt.encode())
            gg = g[~o & (g.dt == c)]
            if len(gg) >= 50:
                print(summary(gg, f"   {n}, {other} absent, {dt}"))
        gp = g[~o & ~g.dt.isin([DTYPES.index(b"OBLIVION"), DTYPES.index(b"GENERIC"), DTYPES.index(b"BLEED")])]
        gp = gp.groupby(["log", "tgt"]).F.agg(["median", "size"])
        gp = gp[gp["size"] >= 10]
        if len(gp):
            hist, edges = np.histogram(gp["median"], bins=np.arange(0.78, 1.021, 0.01))
            print(f"   per player ({len(gp)} with 10+ pairs, {other} absent; resisted types): median of medians {gp['median'].median():.4f}")
            for c, e in zip(hist, edges[:-1]):
                print(f"     {e:.2f}-{e + 0.01:.2f} {c:5d} {'#' * int(c)}")
            if n == "Major Resolve":
                for K in (50000, 66000):
                    lo, hi = 1 - 5948 / (K / 2 + 5948), 1 - 5948 / K
                    inside = ((gp["median"] >= lo - 0.005) & (gp["median"] <= hi + 0.005)).mean()
                    capped = (gp["median"] > hi + 0.005).mean()
                    below = (gp["median"] < lo - 0.005).mean()
                    print(f"     K={K}: uncapped players must read {lo:.3f}-{hi:.3f}: inside {inside:.0%},"
                          f" above (only possible near the cap) {capped:.0%}, below (impossible) {below:.0%}")

    print("\n== Block: a blocked hit against an unblocked one, nothing followed changed ==")
    b = blk[(blk.kind != blk.kind2) & (blk.t0 == blk.t1) & (blk.s0 == blk.s1) & (blk.sh == 0)]
    r = np.where(b.kind == 4, b.v0 / b.v1, b.v1 / b.v0)
    if len(r):
        q = np.percentile(r, [10, 25, 50, 75, 90])
        print(f"  n={len(r)} blocked/unblocked: p10 {q[0]:.3f} p25 {q[1]:.3f} median {q[2]:.3f} p75 {q[3]:.3f} p90 {q[4]:.3f}")
        bb = b.assign(r=r).groupby(["log", "tgt"]).r.agg(["median", "size"])
        bb = bb[bb["size"] >= 5]
        hist, edges = np.histogram(bb["median"], bins=np.arange(0.0, 1.01, 0.05))
        print(f"  per player ({len(bb)} with 5+ pairs): share of damage left after blocking")
        for c, e in zip(hist, edges[:-1]):
            print(f"     {e:.2f}-{e + 0.05:.2f} {c:5d} {'#' * int(c // 2)}")
    one.to_pickle(os.path.join(os.path.dirname(os.path.abspath(__file__)), "inc_one.pkl"))


if __name__ == "__main__":
    main()
