"""Critical multiplier, measured: two consecutive hits of one ability by one
player on one target, one critical and one not, with the same followed
effects on both sides and the same maximum magicka and stamina. Their ratio
is 1 + critical damage as the game applied it at that moment.
Saved as data/_critpairs.npy."""
import os
import time

import numpy as np

from load import DATA, load
from watch import REAL_MASK

MAX_GAP_MS = 4000
DTYPE = np.dtype([("mult", "f4"), ("gf", "i4"), ("gs", "i4"), ("log", "i4"), ("aid", "i4"),
                  ("tick", "u1"), ("boss", "u1"), ("smask", "u8"), ("tmask", "u8"),
                  ("gap", "i4"), ("same_bar", "u1"), ("val", "i4"), ("sdt", "u2"), ("tdt", "u2"),
                  ("omask", "u8"), ("pmask", "u8"), ("ms", "i8"), ("tgt", "i4")])


def main():
    t0 = time.time()
    hits, fights, logs, players = load()
    h = np.asarray(hits)
    ok = (h["pet"] == 0) & (h["kind"] <= 3) & (h["over"] == 0) & (h["tshield"] == 0) & (h["val"] > 0)
    h = h[ok]
    tick = h["kind"] >= 2
    order = np.lexsort((h["ms"], tick, h["tgt"], h["aid"], h["gs"], h["gf"]))
    h, tick = h[order], tick[order]
    a, b = h[:-1], h[1:]
    real = np.uint64(REAL_MASK)
    crit_a, crit_b = (a["kind"] % 2) == 1, (b["kind"] % 2) == 1
    same = ((a["gf"] == b["gf"]) & (a["gs"] == b["gs"]) & (a["aid"] == b["aid"])
            & (a["tgt"] == b["tgt"]) & (tick[:-1] == tick[1:]) & (crit_a != crit_b)
            & (b["ms"] - a["ms"] <= MAX_GAP_MS) & (b["ms"] > a["ms"])
            & (a["mag"] == b["mag"]) & (a["stam"] == b["stam"])
            & (((a["smask"] ^ b["smask"]) & real) == 0) & (((a["tmask"] ^ b["tmask"]) & real) == 0)
            & (((a["pat"] | b["pat"]) & 3) == 0))
    a, b, crit_b = a[same], b[same], crit_b[same]
    out = np.zeros(len(a), dtype=DTYPE)
    ratio = b["val"].astype(np.float64) / a["val"].astype(np.float64)
    out["mult"] = np.where(crit_b, ratio, 1.0 / ratio)
    for name in ("gf", "gs", "log", "aid", "boss", "smask", "tmask", "omask", "pmask", "ms", "tgt"):
        out[name] = a[name]
    out["tick"] = tick[:-1][same]
    out["gap"] = b["ms"] - a["ms"]
    out["same_bar"] = (a["bar"] == b["bar"]) & (a["bar"] != 255)
    out["val"] = np.where(crit_b, a["val"], b["val"])
    out["sdt"] = np.minimum.reduce([a["sdt"], b["sdt"], a["sdn"], b["sdn"]])   # nearest flip, either way
    out["tdt"] = np.minimum.reduce([a["tdt"], b["tdt"], a["tdn"], b["tdn"]])
    np.save(os.path.join(DATA, "_critpairs.npy"), out)
    print("saved", len(out), "critical / normal pairs", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
