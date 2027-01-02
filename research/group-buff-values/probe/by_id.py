"""Is every id the game writes under a followed effect's name that effect? The pairs of hits in which the name came on or went,
split by the id whose line opened or closed it. A copy of the scanner notes that id. Issue #680.
Usage: by_id.py <folder with scan.py and data/> <corpus folder> [workers]; writes data/_by_id.npy there, prints the table"""
import collections, json, os, sys
from multiprocessing import Pool
import numpy as np

def make(folder):
    src = open(os.path.join(folder, "scan.py"), encoding="utf-8").read()
    for old, new in (("    flips = []  ", "    idf = []\n    flips = []  "),
                     ("                            masks[tgt] = masks.get(tgt, 0) & ~bm\n", "                            masks[tgt] = masks.get(tgt, 0) & ~bm\n                            if side == 1: idf.append((u[3], bitno, off + ms, int(p[5]), -1))\n"),
                     ("                            masks[tgt] = m | bm\n", "                            masks[tgt] = m | bm\n                            if side == 1: idf.append((u[3], bitno, off + ms, int(p[5]), 1))\n"),
                     ('    meta = {', '    meta = {"idf": idf, ')):
        assert src.count(old) == 1, (old, src.count(old)); src = src.replace(old, new)
    ns = {"__name__": "scan_ids", "__file__": os.path.join(folder, "scan.py")}; exec(compile(src, "scan_ids", "exec"), ns); return ns["scan_log"]

def one(a):
    folder, i, path = a; sys.path.insert(0, folder)
    hits, meta = make(folder)(path)
    ref = np.load(os.path.join(folder, "data", os.path.basename(path)[:-4] + ".npz"))["hits"]
    assert hits.tobytes() == ref.tobytes(), path
    x = np.array(meta["idf"], dtype=np.int64).reshape(-1, 5); return np.column_stack([np.full(len(x), i), x])

def main(folder, corpus, workers):
    sys.path.insert(0, folder); out = os.path.join(folder, "data", "_by_id.npy")
    meta = json.load(open(os.path.join(folder, "data", "_all_meta.json"), encoding="utf-8"))
    if not os.path.exists(out):
        from local_inputs import salt
        salt()            # the scanner's, before the pool starts: a worker that stops on a missing salt leaves the pool waiting for ever
        jobs = sorted(((folder, i, os.path.join(corpus, n + ".log")) for i, n in enumerate(meta["logs"])), key=lambda a: -os.path.getsize(a[2]))
        with Pool(workers) as pool: np.save(out, np.concatenate(list(pool.imap_unordered(one, jobs))))
    import pairs_lib; from watch import SRC_BITS, SRC_NAMES, SRC_PLACEBO
    pairs_lib.DATA = os.path.join(folder, "data"); a = pairs_lib.load_pairs(); raw = np.load(os.path.join(folder, "data", "_pairs.npy"), mmap_mode="r")
    x = np.load(out); x[:, 3] %= 10**10; p0 = {}          # the scanner's clock adds 10**10 for each session, the pairs' does not
    for g, p in enumerate(meta["players"]): p0.setdefault(p["log"], g)
    base = np.array([p0.get(i, 0) for i in range(len(meta["logs"]))]); key = ((base[x[:, 0]] + x[:, 1]) << 6 | x[:, 2]) << 42 | x[:, 3]
    o = np.argsort(key, kind="stable"); key, x = key[o], x[o]
    ms = np.asarray(raw["ms"]).astype(np.int64); mb = ms + np.asarray(raw["gap"]); gs = np.asarray(raw["gs"]).astype(np.int64); lr = np.asarray(raw["logr"]).astype(float)
    fa, la = np.asarray(raw["as"]).astype(np.uint64), np.asarray(raw["bs"]).astype(np.uint64); crit = a.crit.to_numpy() == 1; log = a.log.to_numpy()
    sis = {"Major Brutality": "Major Sorcery", "Major Sorcery": "Major Brutality", "Minor Brutality": "Minor Sorcery", "Minor Sorcery": "Minor Brutality"}
    for n, b in SRC_BITS.items():
        m = np.uint64(1 << b); ok = (a.cls == 1).to_numpy() & (a.name == n).to_numpy() & a.clear.to_numpy()
        if n in ("Major Force", "Minor Force", "Lucent Echoes", "Fated Fortune"): ok &= crit
        if n in sis: s = np.uint64(1 << SRC_BITS[sis[n]]); ok &= ((fa & s) == 0) & ((la & s) == 0)
        sel = np.flatnonzero(ok)
        if len(sel) < 40: continue
        came = (la[sel] & m) != 0; k = np.searchsorted(key, (gs[sel] << 6 | b) << 42 | mb[sel], side="right") - 1
        good = (k >= 0) & (x[k, 3] > ms[sel]) & (x[k, 2] == b) & (x[k, 5] == np.where(came, 1, -1)) & (base[x[k, 0]] + x[k, 1] == gs[sel])
        by = collections.Counter(x[k[good], 4].tolist())
        if len(by) < 2: continue
        print(f"{n}{' (placebo)' if n in SRC_PLACEBO else ''}: all x{np.exp(np.median(np.where(came, lr[sel], -lr[sel]))):.4f}, n={len(sel)}, no id found {np.mean(~good):.1%}")
        for i, c in by.most_common(9):
            if c < 15: continue
            t = []
            for d, w in (("came", came), ("went", ~came)):
                q = good & w & (x[k, 4] == i); v = lr[sel][q] * (1 if d == "came" else -1)
                if len(v) >= 8:
                    lo, hi = pairs_lib.cluster_boot_median(v, log[sel][q]); t.append(f"{d} n={len(v):6d} logs={len(np.unique(log[sel][q])):3d} x{np.exp(np.median(v)):.4f} [{np.exp(lo):.3f}, {np.exp(hi):.3f}]")
            print(f"   {i:7d}  " + "   ".join(t), flush=True)

if __name__ == "__main__": main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 7)
