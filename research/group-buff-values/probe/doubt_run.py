"""Every stretch that rests on the rule of outlast.py, from all logs: data/_doubt.npy. Usage: doubt_run.py <corpus folder> [workers]"""
import json, os, sys
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(HERE); sys.path[:0] = [HERE, R]
def one(a):
    i, path = a
    import doubt_scan
    hits, meta = doubt_scan.scan_log(path)
    ref = np.load(os.path.join(R, "data", os.path.basename(path)[:-4] + ".npz"))["hits"]
    assert hits.tobytes() == ref.tobytes(), path
    n = 1 + max((f["session"] for f in meta["fights"]), default=0)
    return i, n, meta["doubt"]
if __name__ == "__main__":
    from local_inputs import salt
    salt()                # before the pool starts: a worker that stops on a missing salt leaves the pool waiting for ever
    logs = json.load(open(os.path.join(R, "data", "_all_meta.json"), encoding="utf-8"))["logs"]
    jobs = sorted(((i, os.path.join(sys.argv[1], n + ".log")) for i, n in enumerate(logs)), key=lambda a: -os.path.getsize(a[1]))
    out, many = [], 0
    with Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 6) as pool:
        for i, n, d in pool.imap_unordered(one, jobs):
            many += n > 1
            out += [(i, *x) for x in d]
    json.dump(out, open(os.path.join(R, "data", "_doubt.json"), "w")); print(len(out), "stretches;", many, "logs with more than one session")
