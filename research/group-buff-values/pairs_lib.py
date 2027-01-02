"""Read the pair table and classify each pair by what changed between its
two hits. Everything downstream (effects.py, noise.py, ...) starts here."""
import json
import os

import numpy as np
import pandas as pd

from load import CACHE_META, DATA
from standard import TWO, own_name, own_pairs
from watch import PLACEBO_BASE, REAL_MASK, SRC_NAMES, STATUS, TGT_BITS, TGT_NAMES

NEAR_MS = 30    # near_check.py: from 10 ms off a flip a hit's recorded effects are as good as anywhere; 30 is used
STATUS_MASK = 0
for _n in STATUS:
    STATUS_MASK |= 1 << TGT_BITS[_n]
SIZES = {"solo": 0, "small": 1, "large": 2}


def popcount(x):
    x = x.copy()
    c = np.zeros(x.shape, dtype=np.uint8)
    for _ in range(64):
        if not x.any():
            break
        c += (x & np.uint64(1)).astype(np.uint8)
        x >>= np.uint64(1)
    return c


def bit_index(x):
    idx = np.zeros(x.shape, dtype=np.uint8)
    for b in range(64):
        idx[((x >> np.uint64(b)) & np.uint64(1)) == 1] = b
    return idx


def meta():
    with open(CACHE_META, encoding="utf-8") as fh:
        return json.load(fh)


def fight_frame(m=None):
    m = m or meta()
    f = pd.DataFrame(m["fights"])
    f["gf"] = np.arange(len(f))
    f["sizec"] = f["size"].map(SIZES)
    for col in ("dmg", "boss_dmg", "sources", "boss_tmax"):
        if col not in f:
            f[col] = 0
        f[col] = f[col].fillna(0)
    return f


def load_pairs(ignore_status=False):
    """DataFrame of pairs with: cls (0 null, 1 one real effect changed, 2 one
    placebo changed and no real one, 9 other), side, bit, name, gained, and
    'lr' = log(value with / value without) (for a null: later / earlier)."""
    p = np.load(os.path.join(DATA, "_pairs.npy"))
    real = np.uint64(REAL_MASK)
    treal = np.uint64(REAL_MASK & ~STATUS_MASK) if ignore_status else real
    ds, dt = p["as"] ^ p["bs"], p["at"] ^ p["bt"]
    dsr, dtr = ds & real, dt & treal
    dsp, dtp = ds & ~real, dt & ~real
    n_real = popcount(dsr) + popcount(dtr)
    n_pl = popcount(dsp) + popcount(dtp)
    cls = np.full(len(p), 9, dtype=np.uint8)
    cls[n_real == 0] = 0
    cls[n_real == 1] = 1
    cls[(n_real == 0) & (n_pl == 1)] = 2
    one, onep = cls == 1, cls == 2
    bm = np.zeros(len(p), dtype=np.uint64)
    bm[one] = np.where(dsr[one] != 0, dsr[one], dtr[one])
    bm[onep] = np.where(dsp[onep] != 0, dsp[onep], dtp[onep])
    side = np.zeros(len(p), dtype=np.uint8)
    side[one] = np.where(dsr[one] != 0, 1, 2)
    side[onep] = np.where(dsp[onep] != 0, 1, 2)
    bit = bit_index(bm)
    later = np.where(side == 1, (p["bs"] & bm) != 0, (p["bt"] & bm) != 0)
    lr = np.where((side == 0) | later, p["logr"], -p["logr"])
    # no counted flip, on the attacker or on the target, in the instant of
    # either hit: 'near' is the smallest of the eight distances
    near = np.minimum.reduce([p[c] for c in ("a_sdt", "a_tdt", "b_sdt", "b_tdt",
                                              "a_sdn", "a_tdn", "b_sdn", "b_tdn")]).astype(np.int64)
    # ... and neither hit had an effect put back on it by the scan's refresh
    # and handover rule (a real effect: bits 1 and 2 of 'pat'). A placebo pair
    # is held to the same two tests on the placebos' own flips.
    pat = p["a_pat"] | p["b_pat"]
    clear = (near >= NEAR_MS) & ((pat & 3) == 0)
    pl_ok = (np.minimum(p["a_pdt"], p["b_pdt"]) >= NEAR_MS) & ((pat & 4) == 0)
    clear = np.where(cls == 2, clear & pl_ok, clear)
    df = pd.DataFrame({
        "cls": cls, "side": side, "bit": bit, "gained": later, "lr": lr, "clear": clear, "near": near,
        "kind": p["kind"], "crit": p["kind"] % 2, "tick": p["kind"] >= 2,
        "gf": p["gf"], "gs": p["gs"], "log": p["log"], "aid": p["aid"], "boss": p["boss"],
        "gap": p["gap"], "val": p["val"], "thp": p["thp"],
        "same_bar": (p["a_bar"] == p["b_bar"]) & (p["a_bar"] != 255),
        "a_res": p["a_res"], "b_res": p["b_res"],
        "s_other": p["as"] & p["bs"], "t_other": p["at"] & p["bt"], "n_pl": n_pl,
    })
    names = np.array([""] * len(df), dtype=object)
    for s, table in ((1, SRC_NAMES), (2, TGT_NAMES)):
        for b, n in table.items():
            sel = (side == s) & (bit == b)
            if sel.any():
                names[sel] = n
    for name in TWO:      # the caster's own buff has the group's name (standard.py)
        mine = np.flatnonzero(names == name)
        names[mine[own_pairs(name, p["gs"][mine], p["gf"][mine])]] = own_name(name)
    df["name"] = names
    df["placebo"] = bit >= PLACEBO_BASE
    return df


def cluster_boot_median(values, clusters, n_boot=300, seed=7):
    """95% interval of the median, resampling whole clusters (logs)."""
    values = np.asarray(values)
    clusters = np.asarray(clusters)
    uniq, inv = np.unique(clusters, return_inverse=True)
    if len(uniq) < 5:
        return (np.nan, np.nan)
    order = np.argsort(inv, kind="stable")
    v = values[order]
    counts = np.bincount(inv)
    starts = np.concatenate(([0], np.cumsum(counts)[:-1]))
    rng = np.random.default_rng(seed)
    meds = np.empty(n_boot)
    for i in range(n_boot):
        pick = rng.integers(0, len(uniq), len(uniq))
        parts = [v[starts[k]:starts[k] + counts[k]] for k in pick]
        meds[i] = np.median(np.concatenate(parts))
    return tuple(np.percentile(meds, [2.5, 97.5]))
