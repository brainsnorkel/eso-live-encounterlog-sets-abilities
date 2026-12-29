"""How the marker ids stand beside the shared id: same caster, same target, same start and end? Totals only."""
import glob, os, sys, collections
from multiprocessing import Pool
M = {b"263418": b"61747", b"248789": b"106754", b"227600": b"147417", b"217522": b"147417"}
WANT = set(M) | set(M.values())
def scan(p):
    out = collections.Counter(); last = {}
    with open(p, "rb") as f:
        for raw in f:
            if b",EFFECT_CHANGED," not in raw[:40]: continue
            q = raw.split(b",", 17)
            if len(q) < 17 or q[5] not in WANT: continue
            tgt = q[16].rstrip(); tgt = q[6] if tgt == b"*" else tgt
            ms = int(q[0]); typ = q[2].decode()
            last.setdefault((q[5], q[6]), []).append((ms, typ, tgt))
    for m, s in M.items():
        for (aid, src), ev in last.items():
            if aid != m: continue
            other = last.get((s, src), [])
            import bisect
            t = [e[0] for e in other]
            for ms, typ, tgt in ev:
                i = bisect.bisect_left(t, ms - 50); same = near = False
                while i < len(t) and t[i] <= ms + 50:
                    if other[i][1] == typ or typ != "FADED" and other[i][1] != "FADED":
                        near = True
                        same = same or other[i][2] == tgt
                    i += 1
                out[m.decode(), typ, "self" if tgt == src else "other", "same target" if same else "near" if near else "alone"] += 1
    return out
if __name__ == "__main__":
    fs = sorted(glob.glob("D:/esologs/splits/26*.log"), key=os.path.getsize)
    fs = [f for f in fs if os.path.getsize(f) < 120e6][::3]
    c = collections.Counter()
    with Pool(8) as pool:
        for r in pool.imap_unordered(scan, fs): c += r
    print(len(fs), "logs")
    for k, v in sorted(c.items()): print(v, k)
