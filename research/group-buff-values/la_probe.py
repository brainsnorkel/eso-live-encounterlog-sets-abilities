"""Light attacks and a weapon damage buff: pairs of consecutive light attacks
between which only the buff flipped, by person, by gap, and by whether the
later hit's cast began before or after the flip. Usage: la_probe.py [effect]"""
import sys

import numpy as np
import pandas as pd

from load import load
from pairs_lib import fight_frame, meta
from watch import REAL_MASK, SRC_BITS

eff = sys.argv[1] if len(sys.argv) > 1 else "Major Courage"
AIDS = {16499: "Light Attack (Dual Wield)", 18350: "Light Attack (Lightning)", 16037: "Light Attack (Two Handed)",
        16145: "Light Attack (Restoration)", 16277: "Light Attack (Ice)", 16688: "Light Attack (Bow)",
        15435: "Light Attack (One Handed)", 16165: "Light Attack (Inferno)", 21970: "Bash", 186370: "Pragmatic Fatecarver",
        20805: "Molten Whip", 61927: "Relentless Focus"}
hits, fights, logs, players = load()
h = np.asarray(hits)
h = h[(h["pet"] == 0) & (h["kind"] <= 1) & (h["over"] == 0) & (h["tshield"] == 0) & (h["val"] > 0) & np.isin(h["aid"], list(AIDS))]
order = np.lexsort((h["ms"], h["kind"], h["tgt"], h["aid"], h["gs"], h["gf"]))
h = h[order]
a, b = h[:-1], h[1:]
real = np.uint64(REAL_MASK)
bit = np.uint64(1 << SRC_BITS[eff])
near = np.minimum.reduce([a["sdt"], a["tdt"], b["sdt"], b["tdt"], a["sdn"], a["tdn"], b["sdn"], b["tdn"]])
same = ((a["gf"] == b["gf"]) & (a["gs"] == b["gs"]) & (a["aid"] == b["aid"]) & (a["tgt"] == b["tgt"])
        & (a["kind"] == b["kind"]) & (b["ms"] - a["ms"] <= 4000) & (b["ms"] > a["ms"])
        & (a["mag"] == b["mag"]) & (a["stam"] == b["stam"]) & (near >= 30) & (((a["pat"] | b["pat"]) & 3) == 0)
        & (((a["tmask"] ^ b["tmask"]) & real) == 0) & (((a["smask"] ^ b["smask"]) & real) == bit))
a, b = a[same], b[same]
m = meta()
ff = fight_frame(m)
keys = np.array([p["key"] for p in m["players"]])
cls = np.array([p["class"] for p in m["players"]])
gained = (b["smask"] & bit) != 0
lr = np.where(gained, 1, -1) * np.log(b["val"].astype(np.float64) / a["val"])
df = pd.DataFrame({"aid": a["aid"], "lr": lr, "gained": gained, "gap": b["ms"] - a["ms"], "person": keys[a["gs"]],
                   "same_cast": a["cast"] == b["cast"], "a_cdt": a["cdt"], "b_cdt": b["cdt"],
                   # the later hit's cast was made in the same state as the hit?
                   "b_cast_like_hit": ((b["cmask"] ^ b["smask"]) & bit) == 0,
                   "a_cast_like_hit": ((a["cmask"] ^ a["smask"]) & bit) == 0,
                   "sizec": ff.sizec.to_numpy()[a["gf"]], "val": a["val"], "crit": a["kind"] % 2,
                   "mag": a["mag"], "stam": a["stam"], "log": a["log"]})
df = df[df.sizec == 2]
same_ = np.abs(df.lr) < 0.002
print(eff, len(df), "pairs")
for aid, d in df.groupby("aid"):
    if len(d) < 40:
        continue
    s = np.abs(d.lr) < 0.002
    print(f"\n== {AIDS[aid]} ({aid}): n={len(d)}, median {np.exp(d.lr.median()):.4f}, no change {s.mean():.0%}; "
          f"of the pairs that changed: median {np.exp(d.lr[~s].median()):.4f}; people {d.person.nunique()}")
    known = d[(d.a_cdt >= 0) & (d.b_cdt >= 0)]
    print(f"   cast known for both: {len(known)}; cast-to-hit ms median {known.b_cdt.median():.0f}")
    for label, sel in (("both casts made in the state of their hit", known.a_cast_like_hit & known.b_cast_like_hit),
                       ("a cast made before the flip, its hit after", ~(known.a_cast_like_hit & known.b_cast_like_hit))):
        k = known[sel]
        if len(k) >= 10:
            print(f"     {label}: n={len(k)}, median {np.exp(k.lr.median()):.4f}, no change {np.mean(np.abs(k.lr) < 0.002):.0%}")
    per = d.groupby("person").agg(n=("lr", "size"), med=("lr", "median"), same=("lr", lambda x: np.mean(np.abs(x) < 0.002)),
                                  mag=("mag", "median"), stam=("stam", "median"))
    per = per[per.n >= 8]
    if len(per):
        flat = per[per.same > 0.8]
        resp = per[per.same < 0.2]
        print(f"   people with 8+ pairs: {len(per)}; almost never change (>80%): {len(flat)} people, {int(flat.n.sum())} pairs, max magicka/stamina medians {flat.mag.median():.0f}/{flat.stam.median():.0f};"
              f" almost always change (<20%): {len(resp)} people, {int(resp.n.sum())} pairs, {resp.mag.median():.0f}/{resp.stam.median():.0f}, median factor {np.exp(resp.med.median()):.4f}")
