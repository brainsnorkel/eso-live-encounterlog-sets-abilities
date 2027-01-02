"""Scan every split log once (duplicates by the first 256 KB left out) into
data/<log name>.npz (hits) and .json (meta). Usage: run_scan.py [workers] [limit]"""
import glob
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from local_inputs import salt, splits  # noqa: E402
OUT = os.path.join(HERE, "data")


def work(path):
    from scan import scan_log
    base = os.path.splitext(os.path.basename(path))[0]
    t = time.time()
    try:
        hits, meta = scan_log(path)
    except Exception as exc:  # report and carry on
        return base, -1, repr(exc), 0.0
    np.savez_compressed(os.path.join(OUT, base + ".npz"), hits=hits)
    with open(os.path.join(OUT, base + ".json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh)
    return base, len(hits), len(meta["fights"]), time.time() - t


if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    with open(os.path.join(OUT, "_scanned.json"), encoding="utf-8") as fh:
        was = json.load(fh)
    corpus = was["logs"]          # the paper's 406 logs, not whatever the folder holds now
    salt()                        # before the pool starts: one salt for every worker
    paths = sorted(os.path.join(splits(), name) for name in corpus)
    seen, unique, dupes = {}, [], 0
    for p in paths:
        with open(p, "rb") as fh:
            digest = hashlib.sha1(fh.read(262144)).hexdigest()
        if digest in seen:
            dupes += 1
            continue
        seen[digest] = p
        unique.append(p)
    if limit:
        unique = unique[::max(1, len(unique) // limit)][:limit]
    print(len(paths), "logs,", dupes, "duplicates left out,", len(unique), "to scan", flush=True)
    unique.sort(key=os.path.getsize, reverse=True)
    for name in ("_all_hits.npy", "_all_meta.json"):      # load.py keeps the merged table: it must not outlive the scan
        if os.path.exists(os.path.join(OUT, name)):
            os.remove(os.path.join(OUT, name))
    t0 = time.time()
    total = 0
    bad = []
    with Pool(workers) as pool:
        for i, (base, n, nf, dt) in enumerate(pool.imap_unordered(work, unique)):
            if n < 0:
                bad.append((base, nf))
            else:
                total += n
            if (i + 1) % 40 == 0:
                print(i + 1, "done", total, "hits", round(time.time() - t0), "s", flush=True)
    print("finished:", len(unique) - len(bad), "logs", total, "hits", round(time.time() - t0), "s")
    for b in bad:
        print("FAILED", b)
    with open(os.path.join(OUT, "_scanned.json"), "w", encoding="utf-8") as fh:
        json.dump({"logs": [os.path.basename(p) for p in unique], "duplicates": dupes + was.get("duplicates", 0),
                   "failed": bad, "hits": total}, fh)
