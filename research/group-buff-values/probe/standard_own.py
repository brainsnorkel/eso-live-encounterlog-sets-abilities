"""Standard of Might by whose copy: its caster gets 32956 (the only one in 11.2; from 11.3 beside 32948), the group 32948 from 11.3 on.
The factor on a hit, clear pairs only, by game version, group size and whose copy stood; and the share of boss damage under each."""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from load import load
from pairs_lib import cluster_boot_median, fight_frame, load_pairs, meta
from reach import contexts
from watch import SRC_BITS
hits, fights, logs, players = load()
m = meta(); ff = fight_frame(m); ff["ctx"] = contexts(ff); ver = np.array([f["version"][-4:] for f in fights])
B = np.uint64(1 << SRC_BITS["Standard of Might"])
d = load_pairs(); p = np.load("data/_pairs.npy", mmap_mode="r"); print(p.dtype.names)
d["ver"] = ver[d.gf]; d["sizec"] = ff.sizec.to_numpy()[d.gf]
d = d[(d.name == "Standard of Might") & (d.cls == 1) & d.clear]
h = np.asarray(hits); on = (h["smask"] & B) != 0
# whose copy: per player and fight, does an own copy ever stand / another's
k = h["gs"].astype(np.int64) * 100000 + h["gf"]
own = set(np.unique(k[on & ((h["pmask"] & B) != 0)]).tolist()); oth = set(np.unique(k[on & ((h["omask"] & B) != 0)]).tolist())
kk = d.gs.to_numpy().astype(np.int64) * 100000 + d.gf.to_numpy()
d["who"] = ["own" if (x in own and x not in oth) else "other" if (x in oth and x not in own) else "mixed" for x in kk.tolist()]
for (s, w, v), g in d.groupby(["sizec", "who", "ver"]):
    if len(g) < 20: continue
    lo, hi = cluster_boot_median(g.lr.to_numpy(), g.log.to_numpy())
    print(f"size {s} {w:6s} {v}: x{np.exp(g.lr.median()):.4f} [{np.exp(lo):.4f}, {np.exp(hi):.4f}] n={len(g)} logs={g.log.nunique()} players={g.gs.nunique()}")
ctx = ff.ctx.to_numpy()[h["gf"]]; vv = ver[h["gf"]]; val = h["val"].astype(float); boss = h["boss"] == 1
for c in ("12 vet trial", "2-4 vet"):
    a = boss & (ctx == c)
    for v in sorted(set(ver)):
        q = a & (vv == v); t = val[q].sum()
        if t: print(c, v, f"{t/val[a].sum():.1%} of the damage; under it {val[q & on].sum()/t:.1%}, own copy {val[q & ((h['pmask'] & B) != 0)].sum()/t:.1%}, another's {val[q & ((h['omask'] & B) != 0)].sum()/t:.1%}")
