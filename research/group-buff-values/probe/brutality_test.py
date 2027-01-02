"""Is Major Brutality on where only the new scan says so? Issue #680.

rule_test.py asks for pairs in which nothing else that is followed changed, and a potion gives Major Brutality together with
Major Sorcery and the crit buffs, so it finds few for this effect. None of those others changes the size of a hit while Major
Brutality stands (sections 4.1 and 4.3), so here they may change:
  false   the old scan has Major Brutality come on between the two hits, the new one has it on at both.
          New right: x1. Old right: the effect's own factor.
  both    both scans have it come on, by the same loose rule: the factor to compare with.
Major Sorcery is absent at the first hit by the old scan in both (else neither reading expects a change).
With a third folder, the scan that has the rule for deaths but not the one for build lines, the false pairs are split by it:
  on through a death     that scan has it on at both hits too
  on since a build line  only the full rule has it on at both
Usage: brutality_test.py <old folder> <new folder> [<deaths-only folder>]"""
import os, sys
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, S)
import numpy as np
import pairs_lib
from watch import SRC_BITS, REAL_MASK
u = np.uint64
def read(f):
    pairs_lib.DATA = os.path.join(f, "data")
    return pairs_lib.load_pairs(), np.load(os.path.join(f, "data", "_pairs.npy"), mmap_mode="r")
(a, ra), (c, rc) = read(sys.argv[1]), read(sys.argv[2])
assert all(np.array_equal(ra[x], rc[x]) for x in ("ms", "gs", "aid", "tgt", "gap"))
g = lambda r, k: np.asarray(r[k]).astype(u)
MB, MS = u(1 << SRC_BITS["Major Brutality"]), u(1 << SRC_BITS["Major Sorcery"])
loose = u(0)
for n in ("Major Brutality", "Major Sorcery", "Major Savagery", "Major Prophecy", "Minor Savagery", "Minor Prophecy", "Empower"):
    loose |= u(1 << SRC_BITS[n])
strict = u(REAL_MASK) & ~loose
def quiet(r):       # nothing else that could change a hit's size changed
    return ((g(r, "as") ^ g(r, "bs")) & strict == 0) & ((g(r, "at") ^ g(r, "bt")) & u(REAL_MASK) == 0)
qa, qc = quiet(ra), quiet(rc)
clear = a.clear.to_numpy() & c.clear.to_numpy()
oa, ob, na, nb = g(ra, "as"), g(ra, "bs"), g(rc, "as"), g(rc, "bs")
came = ((oa & MB) == 0) & ((ob & MB) != 0) & ((oa & MS) == 0)
on = ((na & MB) != 0) & ((nb & MB) != 0)
newcame = ((na & MB) == 0) & ((nb & MB) != 0) & ((na & MS) == 0)
lr = np.asarray(ra["logr"]).astype(float)
log, gs = a.log.to_numpy(), a.gs.to_numpy()
ff = pairs_lib.fight_frame()
ver = ff.version.str.extract(r"(\d+\.\d+)$")[0].fillna("?").to_numpy()[a.gf.to_numpy()]

def show(name, m):
    n = int(m.sum())
    if n < 15:
        print(f"{name:52s} n={n}"); return
    lo, hi = pairs_lib.cluster_boot_median(lr[m], log[m])
    print(f"{name:52s} n={n:5d} logs={len(np.unique(log[m])):3d} players={len(np.unique(gs[m])):4d} x{np.exp(np.median(lr[m])):.4f} [{np.exp(lo):.4f}, {np.exp(hi):.4f}] equal {np.mean(lr[m] == 0):.0%}  middle half {np.exp(np.percentile(lr[m], 25)):.3f} to {np.exp(np.percentile(lr[m], 75)):.3f}")
base = qa & qc & clear
went = ((na & MB) != 0) & ((nb & MB) == 0) & ((nb & MS) == 0)
show("false: old came on, new on at both", base & came & on)
show("both: came on", base & came & newcame)
lr2, lr = lr, -lr
show("new: went (as with over without)", qc & c.clear.to_numpy() & went)
for v in sorted(set(ver.tolist())):
    show(f"  new, went, {v}", qc & c.clear.to_numpy() & went & (ver == v))
lr = lr2
show("new: came on", qc & c.clear.to_numpy() & newcame)
for v in sorted(set(ver.tolist())):
    show(f"  new, came on, {v}", qc & c.clear.to_numpy() & newcame & (ver == v))
sz = ff.sizec.to_numpy()[a.gf.to_numpy()]
for k, nm in ((2, "large"), (1, "small")):
    show(f"  false, {nm}", base & came & on & (sz == k)); show(f"  both, {nm}", base & came & newcame & (sz == k))
if ver is not None:
    for v in sorted(set(ver[base & came].tolist())):
        show(f"  false, {v}", base & came & on & (ver == v)); show(f"  both, {v}", base & came & newcame & (ver == v))
if len(sys.argv) > 3:
    d, rd = read(sys.argv[3])
    da, db = g(rd, "as"), g(rd, "bs")
    don = ((da & MB) != 0) & ((db & MB) != 0)
    for k, nm in ((None, "all"), (2, "large"), (1, "small")):
        w = np.ones(len(sz), bool) if k is None else sz == k
        show(f"  false, on through a death, {nm}", base & came & on & don & w)
        show(f"  false, on since a build line, {nm}", base & came & on & ~don & w)
    # the same with looser company for the small groups: any change but one on the target or of a damage buff on the player
    print()
    ql = lambda r: ((g(r, "as") ^ g(r, "bs")) & strict == 0)
    show("  small, build line, target may change", ql(ra) & ql(rc) & clear & came & on & ~don & (sz == 1))
    show("  small, both, target may change", ql(ra) & ql(rc) & clear & came & newcame & (sz == 1))
