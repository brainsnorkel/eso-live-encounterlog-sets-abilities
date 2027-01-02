"""All consecutive-hit pairs of the corpus: two hits of one ability by one
player on one target, of the same kind (direct or tick, critical or not), at
most MAX_GAP_MS apart, with the player's maximum magicka and stamina equal at
both. Saved as data/_pairs.npy; pairs_lib.py classifies them.
"""
import os
import time

import numpy as np

from load import DATA, load

MAX_GAP_MS = 4000

PAIR_DTYPE = np.dtype([
    ("logr", "f4"),                       # log(later value / earlier value)
    ("kind", "u1"), ("gf", "i4"), ("gs", "i4"), ("log", "i4"), ("aid", "i4"), ("boss", "u1"),
    ("gap", "i4"), ("val", "i4"),
    ("as", "u8"), ("at", "u8"), ("bs", "u8"), ("bt", "u8"),   # masks at the earlier and later hit
    ("a_sdt", "u2"), ("a_tdt", "u2"), ("b_sdt", "u2"), ("b_tdt", "u2"),   # ms since the nearest flip
    ("a_sdn", "u2"), ("a_tdn", "u2"), ("b_sdn", "u2"), ("b_tdn", "u2"),   # ms until the next one
    ("a_pdt", "u2"), ("b_pdt", "u2"),     # ms to the nearest placebo flip, either way, either unit
    ("a_pat", "u1"), ("b_pat", "u1"),     # the scan put an effect back on the hit (scan.py: 'pat')
    ("a_bar", "u1"), ("b_bar", "u1"),
    ("thp", "f4"),                        # target health fraction at the earlier hit
    ("a_res", "f4"), ("b_res", "f4"),     # the player's larger pool, current / maximum
    ("tgt", "i4"), ("ms", "i8"),
])


def main():
    t0 = time.time()
    hits, fights, logs, players = load()
    h = np.asarray(hits)
    ok = (h["pet"] == 0) & (h["kind"] <= 3) & (h["over"] == 0) & (h["tshield"] == 0) & (h["val"] > 0)
    h = h[ok]
    print(len(h), "usable hits", round(time.time() - t0), "s", flush=True)
    order = np.lexsort((h["ms"], h["kind"], h["tgt"], h["aid"], h["gs"], h["gf"]))
    h = h[order]
    a, b = h[:-1], h[1:]
    same = ((a["gf"] == b["gf"]) & (a["gs"] == b["gs"]) & (a["aid"] == b["aid"])
            & (a["tgt"] == b["tgt"]) & (a["kind"] == b["kind"])
            & (b["ms"] - a["ms"] <= MAX_GAP_MS) & (b["ms"] > a["ms"])
            & (a["mag"] == b["mag"]) & (a["stam"] == b["stam"]))
    a, b = a[same], b[same]
    out = np.zeros(len(a), dtype=PAIR_DTYPE)
    out["logr"] = np.log(b["val"].astype(np.float64) / a["val"].astype(np.float64))
    for name in ("kind", "gf", "gs", "log", "aid", "boss", "tgt", "ms"):
        out[name] = a[name]
    out["gap"] = b["ms"] - a["ms"]
    out["val"] = a["val"]
    out["as"], out["at"], out["bs"], out["bt"] = a["smask"], a["tmask"], b["smask"], b["tmask"]
    out["a_sdt"], out["a_tdt"], out["b_sdt"], out["b_tdt"] = a["sdt"], a["tdt"], b["sdt"], b["tdt"]
    out["a_sdn"], out["a_tdn"], out["b_sdn"], out["b_tdn"] = a["sdn"], a["tdn"], b["sdn"], b["tdn"]
    out["a_pdt"], out["b_pdt"] = a["pdt"], b["pdt"]
    out["a_pat"], out["b_pat"] = a["pat"], b["pat"]
    out["a_bar"], out["b_bar"] = a["bar"], b["bar"]
    out["thp"] = a["thp"] / np.maximum(a["tmax"], 1)

    def res(x):
        use_mag = x["mag"] >= x["stam"]
        cur = np.where(use_mag, x["magc"], x["stamc"]).astype(np.float64)
        mx = np.maximum(np.where(use_mag, x["mag"], x["stam"]), 1)
        return cur / mx
    out["a_res"], out["b_res"] = res(a), res(b)
    np.save(os.path.join(DATA, "_pairs.npy"), out)
    print("saved", len(out), "pairs", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
