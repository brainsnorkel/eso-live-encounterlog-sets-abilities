"""Wild Adaptation, the Warden Class Mastery: what one more status effect on the target adds to a hit.

The game's text: "Gain <<1>> Weapon and Spell Damage for each status effect on your target, up to
a maximum of <<2>>." The log has neither number. This reads the curve from hits: pairs of two hits
of one skill by one holder on one target, the same kind, at most 4 s apart, the holder's pools and
every followed effect but the status effects equal, by the count of status effects on the target
at each hit (the scan's seven and knife_scan.py's Chilled). Every fight counts, trash included:
the passive is a rule of the game, and low counts are rare on a trial boss.

Everyone who does not hold the passive is the control: their hits should not move with the count
(but for the Force of Nature star, which fon_check.py found no sign of).

Usage: wild_adaptation.py      writes out/wild_adaptation.txt and out/wild_adaptation.json. No name or key is printed or written.
"""
import json
import os

import numpy as np
import pandas as pd

from load import load
from pairs_lib import cluster_boot_median
from watch import REAL_MASK, STATUS, TGT_BITS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
KNIFE_DIR = os.path.join(HERE, "data_knife")
MAX_GAP_MS = 4000
NEAR_MS = 30
STATUS_DMG = [18084, 21929, 148801, 148800, 21481, 148797, 21487, 21925, 215779]


def bit(mask, n):
    return ((mask >> np.uint64(TGT_BITS[n])) & np.uint64(1)).astype(bool)


def main():
    lines = []
    res = {"steps": {}}

    def say(text=""):
        print(text)
        lines.append(text)

    hits, _fights, _logs, players = load()
    h = np.asarray(hits)
    k = np.load(os.path.join(KNIFE_DIR, "_all.npy"))
    holders, _seen = np.load(os.path.join(KNIFE_DIR, "_holders.npy"))
    keys = np.array([p["key"] for p in players])
    classes = np.array([p["class"] for p in players])
    cnt = np.zeros(len(h), dtype=np.int8)
    for n in STATUS:
        if n != "Chilled":
            cnt += bit(h["tmask"], n)
    cnt += (k["chill"] > 0)
    smask = np.uint64(0)
    for n in STATUS:
        smask |= np.uint64(1) << np.uint64(TGT_BITS[n])
    real = np.uint64(REAL_MASK)
    ok = ((h["pet"] == 0) & (h["kind"] <= 3) & (h["over"] == 0) & (h["tshield"] == 0) & (h["val"] > 0)
          & ~np.isin(h["aid"], np.array(STATUS_DMG)))
    hh, cc = h[ok], cnt[ok]
    order = np.lexsort((hh["ms"], hh["kind"], hh["tgt"], hh["aid"], hh["gs"], hh["gf"]))
    hh, cc = hh[order], cc[order]
    a, b = hh[:-1], hh[1:]
    same = ((a["gf"] == b["gf"]) & (a["gs"] == b["gs"]) & (a["aid"] == b["aid"]) & (a["tgt"] == b["tgt"]) & (a["kind"] == b["kind"])
            & (b["ms"] - a["ms"] <= MAX_GAP_MS) & (b["ms"] > a["ms"]) & (a["mag"] == b["mag"]) & (a["stam"] == b["stam"])
            & (((a["smask"] ^ b["smask"]) & real) == 0) & (((a["tmask"] ^ b["tmask"]) & real & ~smask) == 0))
    near = np.minimum.reduce([a[x].astype(np.int64) for x in ("sdt", "tdt", "sdn", "tdn")] + [b[x].astype(np.int64) for x in ("sdt", "tdt", "sdn", "tdn")])
    same &= (near >= NEAR_MS) & (((a["pat"] | b["pat"]) & 3) == 0)
    pr = pd.DataFrame({"lr": np.log(b["val"][same].astype(np.float64) / a["val"][same].astype(np.float64)),
                       "ca": cc[:-1][same].astype(np.int64), "cb": cc[1:][same].astype(np.int64),
                       "gs": a["gs"][same], "log": a["log"][same], "tick": a["kind"][same] >= 2, "boss": a["boss"][same] == 1})
    pr = pr[pr.lr.abs() < 0.25]
    pr["d"] = pr.cb - pr.ca
    pr["lo"] = np.minimum(pr.ca, pr.cb)
    pr["holder"] = holders[pr.gs.to_numpy()]
    pr["warden"] = classes[pr.gs.to_numpy()] == 4
    pr["person"] = keys[pr.gs.to_numpy()]
    one = pr[pr.d.abs() == 1].copy()
    one["s"] = one.lr * np.sign(one.d)
    say(f"pairs with every other followed effect equal: {len(pr)}; the count differs by one in {len(one)} ({int(one.holder.sum())} by {one[one.holder].person.nunique()} holders)")
    res.update(pairs=int(len(pr)), one=int(len(one)), holder_pairs=int(one.holder.sum()), holder_people=int(one[one.holder].person.nunique()),
               holder_logs=int(one[one.holder]["log"].nunique()), holders_all=int(len(set(keys[holders]))))
    say("one status effect more, by the count it is added to (the lower count of the pair): the later-against-earlier factor,")
    say("as the mean (the median is 1.0000 wherever half the pairs are two equal hits) and the share of pairs that rose by 0.2% or more less the share that fell by as much")
    for label, sel in (("holders", one[one.holder]), ("Wardens without it", one[~one.holder & one.warden]), ("everyone else", one[~one.holder & ~one.warden])):
        say(f"  {label}")
        for lo in range(8):
            g = sel[sel.lo == lo]
            if len(g) < 30:
                say(f"    from {lo} to {lo + 1}: {len(g)} pairs, too few")
                continue
            lo_, hi_ = cluster_boot_median(g.s.to_numpy(), g["log"].to_numpy())
            up = np.mean(g.s > 0.002) - np.mean(g.s < -0.002)
            res["steps"].setdefault(label, {})[str(lo)] = {"median": float(np.exp(g.s.median())), "lo": float(np.exp(lo_)), "hi": float(np.exp(hi_)),
                                                         "mean": float(np.exp(g.s.mean())), "pairs": int(len(g)), "people": int(g.person.nunique()),
                                                         "logs": int(g["log"].nunique()), "boss": float(g.boss.mean())}
            say(f"    from {lo} to {lo + 1}: mean x{np.exp(g.s.mean()):.4f}, median x{np.exp(g.s.median()):.4f} [{np.exp(lo_):.4f}, {np.exp(hi_):.4f}], "
                f"rose less fell {up:+.1%}; p75 x{np.exp(g.s.quantile(.75)):.4f}, p90 x{np.exp(g.s.quantile(.9)):.4f}; {len(g)} pairs, {g.person.nunique()} people, {g['log'].nunique()} logs, {g.boss.mean():.0%} on a boss")
    # pairs with the count equal: the noise floor
    for label, sel in (("holders", pr[pr.holder & (pr.d == 0)]), ("everyone else", pr[~pr.holder & (pr.d == 0)])):
        say(f"  count equal, {label}: mean x{np.exp(sel.lr.mean()):.4f}, rose less fell {np.mean(sel.lr > 0.002) - np.mean(sel.lr < -0.002):+.1%} ({len(sel)} pairs)")
    # the same for holders, direct hits and ticks apart, low counts together
    for name, sel in (("direct hits", one[one.holder & ~one.tick]), ("ticks", one[one.holder & one.tick])):
        for lo_c, hi_c in ((0, 2), (3, 4), (5, 7)):
            g = sel[(sel.lo >= lo_c) & (sel.lo <= hi_c)]
            if len(g) >= 30:
                say(f"  holders, {name}, from a count of {lo_c} to {hi_c}: mean x{np.exp(g.s.mean()):.4f}, median x{np.exp(g.s.median()):.4f}, rose less fell {np.mean(g.s > 0.002) - np.mean(g.s < -0.002):+.1%} ({len(g)} pairs, {g.person.nunique()} people)")
    # three status effects against none, for a holder: the three steps together
    h3 = res["steps"].get("holders", {})
    if all(str(i) in h3 for i in range(3)):
        res["three"] = float(np.prod([h3[str(i)]["median"] for i in range(3)]))
        say(f"  holders, the first three steps together: x{res['three']:.3f}")
    with open(os.path.join(OUT, "wild_adaptation.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(OUT, "wild_adaptation.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)


if __name__ == "__main__":
    main()
