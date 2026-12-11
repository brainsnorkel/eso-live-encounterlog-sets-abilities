"""Run bscan.py over a set of logs. Usage:
  brun.py <set: dev|confirm> <out dir> <reading: id|name> names=<bnames dir> [decoys=<K>] [follow=<keys json>] [workers]
  with the environment variable BLIND_SPLITS set to the logs' folder.
The logs are read from the folder BLIND_SPLITS names. splits_dir() reads it at run time, at the start of main();
there is no default. When it is unset, empty or not a directory, brun.py stops before it reads any file: a plain
message that names the variable, never its value, and exit status 2. The folder's path goes into no output file
and no console line: _logs.json and each L<i>.json name a log by its file name, and an L<i>.err has the log's
path cut to its file name (err_text()).
The sets are manifest.json's (bmanifest.py): fixed once. Before any scan each log's size is checked against the
manifest's: a log missing, of another size, or whose size cannot be read stops the run (exit 1, a message naming
no log). The logs are then scanned largest first (ties in the manifest's order) by the sizes the manifest
records, so nothing outside a scan touches a log after the check.
names:  bnames.py's folder for this set (each log's names by game version, and _keys.json: the
        variant-named and the renamed ids)
decoys: bscan.py's K draws of decoy columns. Each log's scan gets one seed, the first 8 hex digits of
        sha256("<manifest.json's SHA-256>|decoys|<the log's file name>") as a number: one random stream per log
        (random.Random), from which bscan.py draws every twin span's lag and, for each copied span of a shadow
        that is not anti-aligned, whether its fade moves and by how much, in the order the scan records the
        keys' changes, draws 0 to K-1 at each change. So the draws are reproducible for a given K (bpipe.sh:
        KD = 9) but not nested: another K gives every draw other numbers from the stream (from the first change
        at which a draw added or dropped takes one), and a draw's lags and shifts depend on the log's other keys
        and draws. The rest is hashed, with no stream: which decoys a key gets in a draw (a twin, one or two
        shadows, or none) per (manifest, draw, key); each shadow's q and whether it is anti-aligned per
        (manifest, draw, shadow, key); whether a shadow copies a caster per (manifest, draw, shadow, key, log,
        caster)
follow: bscan.py's follow mode, for the keys in the json's "keys"
A log that fails to scan (it vanished or cannot be read after the size check, a line breaks the scan, an output
cannot be written) fails the run: the other logs are still scanned, then brun.py exits 1. The console shows
counts only: for a failed log, "FAILED", its number in the set (L<i>, the manifest's order) and the exception's
type; the traceback, which can quote the log's lines or name its file, goes to L<i>.err in the out dir, never to
the console, with the log's path cut to its file name.

Each run draws one fresh random salt (os.urandom(16)) for the players' keys (bscan.py: a salted hash of the
account), the same for all the run's logs, so one account is one player across them. It is never written, so a
key can be matched to nothing outside the run (each of bpipe.sh's scans draws its own).
"""
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
NO_SPLITS = ("BLIND_SPLITS is unset, empty or not a folder: set it to the folder that holds the logs "
             "(there is no default)")
sys.path.insert(0, HERE)


def splits_dir():
    """The logs' folder: the environment variable BLIND_SPLITS, read when called (there is no default). When it is
    unset, empty or not a directory: NO_SPLITS on stderr, which names the variable and never its value, and exit
    status 2 (SystemExit, no traceback)."""
    folder = os.environ.get("BLIND_SPLITS", "")
    if not folder or not os.path.isdir(folder):
        print(NO_SPLITS, file=sys.stderr)
        raise SystemExit(2)
    return folder


def err_text(path):
    """The traceback being handled, for a .err file, with the log's path cut to its file name wherever it
    appears: quoted as an error's text quotes it (repr), then as given. So an error that names the log (one
    from opening or reading it) gives its file name only, not the logs' folder."""
    import traceback
    base = os.path.basename(path)
    return traceback.format_exc().replace(repr(path), repr(base)).replace(path, base)


def set_logs(which, folder):
    """The set's logs and their sizes as the manifest records them, in the manifest's order: (names, sizes). Each
    log's size in folder (splits_dir()) is checked against its recorded size first; a log missing, of another
    size, or whose size cannot be read stops the run (SystemExit, a message naming no log)."""
    with open(os.path.join(HERE, "manifest.json"), encoding="utf-8") as fh:
        m = json.load(fh)
    names = m["sets"][which]
    sizes = [m["files"][n]["size"] for n in names]
    for n, size in zip(names, sizes):
        try:
            same = os.path.getsize(os.path.join(folder, n)) == size
        except OSError:
            same = False
        if not same:
            raise SystemExit(f"a log of set {which} is missing or changed since the manifest")
    return names, sizes


def set_names(which, folder):
    """The set's logs, in the manifest's order, each checked against its recorded size in folder (set_logs)."""
    return set_logs(which, folder)[0]


def manifest_hash():
    with open(os.path.join(HERE, "manifest.json"), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def work(job):
    """Scan one log into <prefix>.npz and .json: (L<i>, pairs, differences, seconds); on an exception (L<i>, -1,
    the exception's type, 0.0), its traceback written to <prefix>.err."""
    path, prefix, reading, decoys, follow, names_path, keys, salt, mhash = job
    t = time.time()
    try:
        from bscan import scan
        with open(names_path, encoding="utf-8") as fh:
            names = json.load(fh)
        base = os.path.basename(path)
        seed = int(hashlib.sha256(f"{mhash}|decoys|{base}".encode()).hexdigest()[:8], 16)
        out, meta = scan(path, reading, decoys=decoys, seed=seed, follow=follow, names=names,
                         variant=keys["variant"], renamed=keys["renamed"], salt=salt, logname=base, qbase=mhash)
        np.savez_compressed(prefix + ".npz", **out)
        meta["log"] = base
        with open(prefix + ".json", "w", encoding="utf-8") as fh:
            json.dump(meta, fh)
    except Exception as e:
        try:
            with open(prefix + ".err", "w", encoding="utf-8") as fh:
                fh.write(err_text(path))
        except OSError:
            pass
        return os.path.basename(prefix), -1, type(e).__name__, 0.0
    return os.path.basename(prefix), len(out["lr"]), len(out["z_pair"]), time.time() - t


def main():
    which, outdir, reading = sys.argv[1:4]
    folder = splits_dir()
    decoys = 0
    follow = None
    ndir = None
    for a in sys.argv[4:]:
        if a.startswith("follow="):
            with open(a[7:], encoding="utf-8") as fh:
                follow = json.load(fh)
        elif a.startswith("decoys="):
            decoys = int(a[7:])
        elif a.startswith("names="):
            ndir = a[6:]
    if ndir is None:
        raise SystemExit("names=<bnames.py folder> is required")
    workers = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 16
    names, sizes = set_logs(which, folder)
    mhash = manifest_hash()
    with open(os.path.join(ndir, "_keys.json"), encoding="utf-8") as fh:
        keys = json.load(fh)
    salt = os.urandom(16)
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "_logs.json"), "w", encoding="utf-8") as fh:
        json.dump({"set": which, "reading": reading, "decoys": decoys, "follow": follow, "logs": names,
                   "manifest": mhash}, fh)
    jobs = [(os.path.join(folder, n), os.path.join(outdir, "L%04d" % i), reading, decoys, follow,
             os.path.join(ndir, "N%04d.json" % i), keys, salt, mhash) for i, n in enumerate(names)]
    # largest first, by the sizes set_logs checked: a log that vanished or cannot be read since fails in work()
    jobs = [jobs[i] for i in sorted(range(len(jobs)), key=lambda i: sizes[i], reverse=True)]
    print(len(names), "logs", which, reading, f"decoys={decoys}" if decoys else "", "follow" if follow else "", flush=True)
    t0 = time.time()
    tot = 0
    bad = 0
    with Pool(workers) as pool:
        for base, n, nz, dt in pool.imap_unordered(work, jobs):
            if n < 0:
                bad += 1
                print("FAILED", base, nz, flush=True)
            else:
                tot += n
    print("done", tot, "pairs", bad, "failed", round(time.time() - t0), "s")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
