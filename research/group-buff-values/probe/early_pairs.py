"""The 64 joint pairs of Major Brutality or Sorcery that version 0.7 had from 11.2 and 11.3 and could not explain (x1.00): what does the
new scan say of the same two hits? Joint: one of the two buffs changed while the other was absent at both hits.  Issue #680.
Usage: early_pairs.py <old folder> <new folder>"""
import os, sys
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, S)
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
MB, MS = u(1 << SRC_BITS["Major Brutality"]), u(1 << SRC_BITS["Major Sorcery"]); two = MB | MS
ff = pairs_lib.fight_frame()
ver = ff.version.str.extract(r"(\d+\.\d+)$")[0].fillna("?").to_numpy()[a.gf.to_numpy()]
size = ff.sizec.to_numpy()[a.gf.to_numpy()]
lr = np.asarray(ra["logr"]).astype(float)
def joint(p, r):
    A, B = g(r, "as"), g(r, "bs"); s = p.s_other.to_numpy().astype(u); n = p.name.astype(str).to_numpy()
    return (p.cls.to_numpy() == 1) & p.clear.to_numpy() & (((n == "Major Brutality") & (s & MS == 0)) | ((n == "Major Sorcery") & (s & MB == 0))), A, B
ja, A, B = joint(a, ra); jc, C, D = joint(c, rc)
big = size == 2
for v in sorted(set(ver[(ja | jc) & big].tolist())):
    m = ja & big & (ver == v); n = jc & big & (ver == v)
    sign = lambda A, B: np.where((B & two) != 0, 1, -1)
    med = lambda m, A, B: f"x{np.exp(np.median((lr * sign(A, B))[m])):.4f}" if m.any() else "-"
    both = m & ((C & two) != 0) & ((D & two) != 0)
    print(f"{v}: old {m.sum()} {med(m, A, B)} | new {n.sum()} {med(n, C, D)} | of the old ones: still a joint pair {(m & jc).sum()} {med(m & jc, C, D)}, "
          f"the new scan has one of the two on at both hits {both.sum()} {med(both, A, B)}, other {(m & ~jc & ~both).sum()} {med(m & ~jc & ~both, A, B)}, logs {len(np.unique(a.log.to_numpy()[m]))}")

early = big & np.isin(ver, ["11.2", "11.3"]); m = ja & early & jc
print(f"11.2 and 11.3, still a joint pair: {m.sum()} {med(m, C, D)}")
