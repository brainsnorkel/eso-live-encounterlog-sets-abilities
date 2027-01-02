"""Do the hits agree with the rule for what a player keeps through a death (outlast.py)? Issue #680.

Three scans of the same logs give the same hits with three readings of the state:
  old      version 0.7: all ends at a player's death; only EFFECT_CHANGED lines count
  deaths   a copy stands on through a death when a later line shows that it did
  new      the same, and an effect that only a PLAYER_INFO names stands from that line

The pairs of hits are the same rows in all three. A reading is tested where it differs from the one before:
  'false'  the old reading has the effect come on between the two hits, the new one has it on at both. If the new one is
           right the hits do not grow: a factor of 1. If the old one is right they grow by the effect's factor.
  'both'   both readings have it come on (or go): the effect's factor.
  'found'  the old reading has it off at both hits, the new one has it go between them (or come). If the new one is right
           the hits change by the effect's factor.
Nothing else that is followed differs between the two hits, by the reading that has the fewer changes, and both hits lie 30 ms
or more from every counted change. For Brutality or Sorcery and Savagery or Prophecy the other of the two is absent at both.

Usage: rule_test.py <old folder> <deaths folder> <new folder>   (each with data/_pairs.npy); writes out/rule_test.json"""
import json
import os
import sys

import numpy as np

import pairs_lib
from watch import SRC_BITS, SRC_PLACEBO

HERE = os.path.dirname(os.path.abspath(__file__))
CRIT_ONLY = {"Major Force", "Minor Force", "Lucent Echoes", "Fated Fortune"}
SISTER = {"Major Brutality": "Major Sorcery", "Major Sorcery": "Major Brutality", "Minor Brutality": "Minor Sorcery", "Minor Sorcery": "Minor Brutality"}


def read(folder):
    pairs_lib.DATA = os.path.join(folder, "data")
    return pairs_lib.load_pairs()


def main(old, deaths, new):
    a, b, c = read(old), read(deaths), read(new)
    raw = {k: np.load(os.path.join(f, "data", "_pairs.npy"), mmap_mode="r") for k, f in (("a", old), ("b", deaths), ("c", new))}
    assert all(np.array_equal(raw["a"][x], raw[k][x]) for k in "bc" for x in ("ms", "gs", "aid", "tgt", "gap"))
    first = {k: np.asarray(raw[k]["as"]).astype(np.uint64) for k in "abc"}
    last = {k: np.asarray(raw[k]["bs"]).astype(np.uint64) for k in "abc"}
    res = {}

    def measure(sel, sign=1):
        lr = a_lr[sel] * (sign[sel] if hasattr(sign, "__len__") else sign)
        if len(lr) < 20:
            return {"n": int(len(lr))}
        lo, hi = pairs_lib.cluster_boot_median(lr, a.log.to_numpy()[sel])
        return {"n": int(len(lr)), "logs": int(len(np.unique(a.log.to_numpy()[sel]))), "people": int(len(np.unique(a.gs.to_numpy()[sel]))),
                "factor": float(np.exp(np.median(lr))), "lo": float(np.exp(lo)), "hi": float(np.exp(hi)), "exactly_one": float((lr == 0).mean())}

    a_lr = np.asarray(raw["a"]["logr"]).astype(np.float64)              # later over earlier
    crit = a.crit.to_numpy() == 1
    for name, bit in SRC_BITS.items():
        m = np.uint64(1 << bit)
        on = {k: ((first[k] & m) != 0, (last[k] & m) != 0) for k in "abc"}
        ok = crit if name in CRIT_ONLY else np.ones(len(a), bool)
        if name in SISTER:
            s = np.uint64(1 << SRC_BITS[SISTER[name]])
            ok = ok & ((first["c"] & s) == 0) & ((last["c"] & s) == 0)
        one = {k: ((f.cls == 1) | (f.cls == 2)).to_numpy() & (f.name == name).to_numpy() & f.clear.to_numpy() for k, f in (("a", a), ("b", b), ("c", c))}
        null = {k: (f.cls == 0).to_numpy() & f.clear.to_numpy() & (f.n_pl == 0).to_numpy() for k, f in (("a", a), ("b", b), ("c", c))}
        came = ~on["a"][0] & on["a"][1]
        r = {"both, came on": measure(one["a"] & one["c"] & came & ok),
             "both, went": measure(one["a"] & one["c"] & ~came & ok, -1),
             "false, on through a death": measure(one["a"] & came & on["b"][0] & on["b"][1] & null["b"] & ok),
             "false, on since a build line": measure(one["a"] & came & ~(on["b"][0] & on["b"][1]) & on["c"][0] & on["c"][1] & null["c"] & ok),
             "false, all": measure(one["a"] & came & on["c"][0] & on["c"][1] & null["c"] & ok),
             "found, went after a death": measure(null["a"] & ~on["a"][0] & on["b"][0] & ~on["b"][1] & one["b"] & ok, -1),
             "found, went after a build line": measure(null["a"] & ~on["b"][0] & on["c"][0] & ~on["c"][1] & one["c"] & ok, -1)}
        if max(v["n"] for k, v in r.items() if not k.startswith("both")) >= 20:
            res[name] = r
            print(name + (" (placebo)" if name in SRC_PLACEBO else ""))
            for k, v in r.items():
                if v["n"]:
                    print(f"   {k:32s} n={v['n']:6d}" + (f"  logs={v['logs']:3d} players={v['people']:4d}  x{v['factor']:.4f} [{v['lo']:.4f}, {v['hi']:.4f}]  equal {v['exactly_one']:.0%}" if "factor" in v else ""), flush=True)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "rule_test.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:4])
