"""Consecutive-hit pairs: two hits of one ability by one player on one target,
of the same kind (direct / tick, critical or not), a few seconds apart.

- A "null" pair has the same followed effects on attacker and target at both
  hits. If the followed effects were all that decided a hit, its two values
  would be equal: the spread of null pairs is the method's noise floor.
- A "transition" pair differs in exactly one followed effect. Its ratio
  (value with the effect / value without) is that effect's measured factor on
  that hit, with the player, ability, target and everything else we follow
  held equal.
"""
import numpy as np

from watch import PLACEBO_BASE, REAL_MASK

MAX_GAP_MS = 4000


def popcount(x):
    x = x.astype(np.uint64)
    c = np.zeros(x.shape, dtype=np.int64)
    for _ in range(64):
        c += (x & np.uint64(1)).astype(np.int64)
        x = x >> np.uint64(1)
        if not x.any():
            break
    return c


def lowbit_index(x):
    """Index of the single set bit of each element (x must be a power of two)."""
    idx = np.zeros(x.shape, dtype=np.int64)
    x = x.astype(np.uint64)
    for b in range(64):
        idx[(x >> np.uint64(b)) & np.uint64(1) == 1] = b
    return idx


def make_pairs(h, max_gap=MAX_GAP_MS, same_stats=True):
    """Adjacent same-(fight, src, ability, target, kind) hits within max_gap."""
    ok = (h["pet"] == 0) & (h["kind"] <= 3) & (h["over"] == 0) & (h["tshield"] == 0) & (h["val"] > 0)
    h = h[ok]
    order = np.lexsort((h["ms"], h["kind"], h["tgt"], h["aid"], h["src"], h["fight"]))
    h = h[order]
    a, b = h[:-1], h[1:]
    same = ((a["fight"] == b["fight"]) & (a["src"] == b["src"]) & (a["aid"] == b["aid"])
            & (a["tgt"] == b["tgt"]) & (a["kind"] == b["kind"])
            & (b["ms"] - a["ms"] <= max_gap) & (b["ms"] > a["ms"]))
    if same_stats:
        same &= (a["mag"] == b["mag"]) & (a["stam"] == b["stam"])
    return a[same], b[same]


def classify(a, b):
    """For each pair: (class, side, bit, ratio with/without or later/earlier)."""
    real = np.uint64(REAL_MASK)
    ds = a["smask"] ^ b["smask"]
    dt = a["tmask"] ^ b["tmask"]
    ds_real, dt_real = ds & real, dt & real
    ds_pl, dt_pl = ds & ~real, dt & ~real
    n_real = popcount(ds_real) + popcount(dt_real)
    n_pl = popcount(ds_pl) + popcount(dt_pl)
    ratio = b["val"].astype(np.float64) / a["val"].astype(np.float64)
    out = {}
    out["null"] = (n_real == 0) & (n_pl == 0)
    out["null_real"] = (n_real == 0)
    # one real effect changed (placebos may do what they like)
    one = n_real == 1
    side = np.where(ds_real != 0, 1, 2)
    bitmask = np.where(ds_real != 0, ds_real, dt_real)
    # one placebo changed and no real effect
    onep = (n_real == 0) & (n_pl == 1)
    sidep = np.where(ds_pl != 0, 1, 2)
    bitmaskp = np.where(ds_pl != 0, ds_pl, dt_pl)
    sel = one | onep
    bm = np.where(one, bitmask, bitmaskp)[sel]
    sd = np.where(one, side, sidep)[sel]
    bit = lowbit_index(bm)
    later_has = np.where(sd == 1, (b["smask"][sel] & bm) != 0, (b["tmask"][sel] & bm) != 0)
    r = np.where(later_has, ratio[sel], 1.0 / ratio[sel])
    out["trans"] = {"side": sd, "bit": bit, "ratio": r, "gained": later_has,
                    "a": a[sel], "b": b[sel]}
    out["ratio"] = ratio
    return out
