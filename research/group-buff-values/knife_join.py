"""Line the knife pass up with the scan's hits, and prove it: data_knife/_all.npy.

knife_scan.py writes one row per row of the scan's hits. Here every log's rows are compared with
the scan's own (time, ability and value of every hit must be equal, and the count), then put in
the order of data/_all_hits.npy (load.py), so that row i of data_knife/_all.npy is hit i there.

Usage: knife_join.py
"""
import glob
import json
import os

import numpy as np

from load import DATA, load

HERE = os.path.dirname(os.path.abspath(__file__))
KNIFE = os.path.join(HERE, "data_knife")


def main():
    hits, _fights, logs, players = load()
    parts = []
    holders = np.zeros(len(players), dtype=bool)
    seen = np.zeros(len(players), dtype=bool)
    p0 = 0
    bad = 0
    for p in sorted(glob.glob(os.path.join(DATA, "*.npz"))):
        base = os.path.splitext(os.path.basename(p))[0]
        h = np.load(p)["hits"]
        k = np.load(os.path.join(KNIFE, base + ".npz"))["hits"]
        with open(os.path.join(KNIFE, base + ".json"), encoding="utf-8") as fh:
            mk = json.load(fh)
        with open(os.path.join(DATA, base + ".json"), encoding="utf-8") as fh:
            mm = json.load(fh)
        same = (len(h) == len(k) and np.array_equal(h["ms"], k["ms"]) and np.array_equal(h["aid"], k["aid"])
                and np.array_equal(h["val"], k["val"]) and mk["fights"] == len(mm["fights"]) and mk["players"] == len(mm["players"]))
        if not same:
            bad += 1
            print("NOT EQUAL:", logs.index(base) if base in logs else "?", len(h), len(k), mk["fights"], len(mm["fights"]), mk["players"], len(mm["players"]))
            continue
        if len(h):
            parts.append(k[h["fight"] >= 0])
        holders[[p0 + i for i in mk["holders"]]] = True
        seen[[p0 + i for i in mk["seen_info"]]] = True
        p0 += len(mm["players"])
    allk = np.concatenate(parts)
    h = np.asarray(hits)
    assert bad == 0, f"{bad} logs do not line up"
    assert len(allk) == len(h) and np.array_equal(allk["ms"], h["ms"]) and np.array_equal(allk["val"], h["val"])
    assert p0 == len(players)
    np.save(os.path.join(KNIFE, "_all.npy"), allk[["mis", "own", "dt", "chill"]])
    np.save(os.path.join(KNIFE, "_holders.npy"), np.stack([holders, seen]))
    print(f"{len(allk)} hits line up with the scan's, log by log, in time, ability and value; "
          f"{int(holders.sum())} of {int(seen.sum())} players with a build line hold Wild Adaptation "
          f"({len(players)} players in all)")


if __name__ == "__main__":
    main()
