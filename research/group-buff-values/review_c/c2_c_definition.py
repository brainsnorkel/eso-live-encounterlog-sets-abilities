"""Review C, part C, small check: uplift.py's critical share 'c' counts every
hit of kind 0-5 of a counted ability (blocked and shielded hits, pets and
zero-value hits too), critrate.py's counts players' hits of kind 0-3 with a
value. How far apart are the two in the 12 vet trial boss scope?"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np  # noqa: E402

from load import CACHE, CACHE_META  # noqa: E402
from pairs_lib import fight_frame  # noqa: E402
from reach import MIN_DUR, contexts  # noqa: E402
from watch import SRC_BITS  # noqa: E402


def main():
    with open(CACHE_META, encoding="utf-8") as fh:
        m = json.load(fh)
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    H = np.load(CACHE, mmap_mode="r")
    gf_all = np.asarray(H["gf"])
    sel = (ff.ctx.to_numpy()[gf_all] == "12 vet trial") & (np.asarray(H["boss"]) == 1) & (np.asarray(H["kind"]) <= 5)
    idx = np.nonzero(sel)[0]
    gf = gf_all[idx]
    ms = np.asarray(H["ms"])[idx]
    nf = len(ff)
    lo = np.full(nf, np.iinfo(np.int64).max)
    hi = np.full(nf, np.iinfo(np.int64).min)
    np.minimum.at(lo, gf, ms)
    np.maximum.at(hi, gf, ms)
    idx = idx[((hi - lo) >= MIN_DUR * 1000)[gf]]
    kind = np.asarray(H["kind"])[idx]
    val = np.asarray(H["val"])[idx]
    pet = np.asarray(H["pet"])[idx]
    aid = np.asarray(H["aid"])[idx]
    sm = np.asarray(H["smask"])[idx]
    with open(os.path.join(os.path.dirname(HERE), "out", "critrate.json"), encoding="utf-8") as fh:
        cr = json.load(fh)
    counted = np.isin(aid, np.array(cr["abilities"]))
    on = (((sm >> np.uint64(SRC_BITS["Minor Savagery"])) | (sm >> np.uint64(SRC_BITS["Minor Prophecy"]))) & np.uint64(1)).astype(bool)
    crit = (kind == 1) | (kind == 3)
    a = counted & on
    strict = a & (kind <= 3) & (val > 0) & (pet == 0)
    print(f"counted hits under the buff: {a.sum()}; of them kind 4-5 {np.mean(kind[a] >= 4):.2%}, value 0 {np.mean(val[a] == 0):.2%}, pets {np.mean(pet[a] == 1):.2%}")
    print(f"critical share, uplift.py's way {crit[a].mean():.4f}; critrate.py's way {crit[strict].mean():.4f}")
    print(f"damage of the counted hits under the buff on kind 4-5: {val[a & (kind >= 4)].sum() / val[a].sum():.2%}")


if __name__ == "__main__":
    main()
