"""Review C, part B, second test: is the critical-chance estimate pushed up by
moments in which the player lacks the Minor buff and also lacks unfollowed
critical chance (the start of a fight, the return from a death)?

Large groups, critrate.py's hits and abilities and strata (player-in-log,
fight, ability, either Major). Leave out hits less than T seconds after the
player's first hit of the fight, or after a gap of 5 s or more in the
player's hits (a death or a run-out), for T = 10, 20, 40. Also the Minor's
share of hits in those moments.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from load import CACHE, CACHE_META  # noqa: E402
from watch import SRC_BITS, TGT_BITS  # noqa: E402
from b1_critrate import b, fmt, mh, strata_id  # noqa: E402


def main():
    with open(CACHE_META, encoding="utf-8") as fh:
        m = json.load(fh)
    fights = pd.DataFrame(m["fights"])
    nlogs = len(m["logs"])
    H = np.load(CACHE, mmap_mode="r")
    gf = np.asarray(H["gf"])
    size_of_f = fights["size"].map({"solo": 0, "small": 1, "large": 2}).to_numpy()
    sel = (np.asarray(H["pet"]) == 0) & (np.asarray(H["kind"]) <= 3) & (np.asarray(H["val"]) > 0) & (size_of_f[gf] == 2)
    gf = gf[sel]
    gs = np.asarray(H["gs"])[sel].astype(np.int64)
    ms = np.asarray(H["ms"])[sel].astype(np.int64)
    kind = np.asarray(H["kind"])[sel]
    aid = np.asarray(H["aid"])[sel]
    log = np.asarray(H["log"])[sel]
    sm = np.asarray(H["smask"])[sel]
    tm = np.asarray(H["tmask"])[sel]
    # time since the player's first hit and since the last gap of 5 s+ (all the player's hits)
    o = np.lexsort((ms, gs, gf))
    gf, gs, ms, kind, aid, log, sm, tm = (a[o] for a in (gf, gs, ms, kind, aid, log, sm, tm))
    newblk = np.ones(len(gf), bool)
    newblk[1:] = (gf[1:] != gf[:-1]) | (gs[1:] != gs[:-1])
    gap = np.zeros(len(gf), np.int64)
    gap[1:] = ms[1:] - ms[:-1]
    restart = newblk | (gap >= 5000)
    seg_start = np.maximum.accumulate(np.where(restart, np.arange(len(gf)), 0))
    since = (ms - ms[seg_start]) / 1000.0
    with open(os.path.join(os.path.dirname(HERE), "out", "critrate.json"), encoding="utf-8") as fh:
        cr = json.load(fh)
    keep = np.isin(aid, np.array(cr["abilities"]))
    gf, gs, ms, kind, aid, log, sm, tm, since = (a[keep] for a in (gf, gs, ms, kind, aid, log, sm, tm, since))
    crit = (kind % 2) == 1
    minor = b(sm, SRC_BITS, "Minor Savagery") | b(sm, SRC_BITS, "Minor Prophecy")
    major = b(sm, SRC_BITS, "Major Savagery") | b(sm, SRC_BITS, "Major Prophecy")
    print(len(gf), "counted large-group hits")
    for lo_, hi_ in ((0, 10), (10, 20), (20, 40), (40, 1e9)):
        x = (since >= lo_) & (since < hi_)
        print(f"  {lo_}-{hi_ if hi_ < 1e8 else ''} s after the start or a 5 s gap: {x.mean():.1%} of hits; Minor standing on {minor[x].mean():.1%}; "
              f"critical share with Minor {crit[x & minor].mean():.1%}, without {crit[x & ~minor].mean():.1%}")
    S = strata_id(gs, gf, aid, major)
    print(fmt("all hits (critrate.py's figure)", mh(S, minor, crit, log, nlogs)))
    for T in (10, 20, 40):
        x = since >= T
        S = strata_id(gs[x], gf[x], aid[x], major[x])
        print(fmt(f"leaving out the first {T} s after the start or a gap", mh(S, minor[x], crit[x], log[x], nlogs)))
        fl = []
        S_f = strata_id(gs[x], gf[x], aid[x], b(sm[x], SRC_BITS, "Major Savagery"), b(sm[x], SRC_BITS, "Major Prophecy"),
                        b(sm[x], SRC_BITS, "Minor Savagery"), b(sm[x], SRC_BITS, "Minor Prophecy"))
        for n in ("Major Courage", "Minor Berserk", "Major Breach", "Minor Breach", "Minor Vulnerability", "Minor Maim", "Taunt", "Major Resolve"):
            on = b(sm[x], SRC_BITS, n) if n in SRC_BITS else b(tm[x], TGT_BITS, n)
            fl.append(mh(S_f, on, crit[x], log[x], nlogs, boot=50)[0])
        print(f"      floor (8 effects) with the same cut: mean {np.mean(fl):+.2f}, max {np.max(fl):+.2f}")


if __name__ == "__main__":
    main()
