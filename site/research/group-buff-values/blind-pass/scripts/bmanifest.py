"""The two sets of logs, fixed once (issue #344), so that every run reads the
same files and a reader can check which ones.

  dev       every 10th of the paper's 406 logs (data/_scanned.json, sorted by
            name), from the first: the 41 the method was worked out on
  confirm   the paper's other 365, and the logs recorded since that are not a
            copy of any other (a copy: the same SHA-1 of its first 256 KiB);
            then one file per session (its start time, the name's first 12
            digits): the paper's own file, or where the paper holds several
            files of one session (one session: three), the largest. Nine
            sessions have a larger copy outside the paper: the paper's file
            is kept (like for like with the paper's numbers).

"write" builds the sets that way once and records, for every file, its name,
size and SHA-256 (whole file) in manifest.json, and a "write" line in the
ledger (bledger.py) with the manifest's SHA-256. "check" reads every file of a
set again and stops (exit 1) if one is missing, cannot be read, or differs;
it prints counts only ("CHANGED OR MISSING: <k> of <n>"), never a file's name
or an error's text (both can name a log). brun.py takes its lists from
manifest.json and checks the sizes before each scan.

The manifest holds file names (each a session's start time and its zone):
kept here, never posted. Its own SHA-256 and the counts are what is posted.

The logs are read from the folder that the environment variable BLIND_SPLITS
names, read at run time by splits_dir(); there is no default. When it is
unset, empty or not a directory, "check" stops before it reads any file, and
"write" once it has found no manifest.json: a plain message that names the
variable, never its value, and exit status 2. The folder's path goes into no
output: the manifest names each log by its file name, and an OS error while
"write" builds the sets or hashes the logs stops it (exit 1) with the error's
type and, when the error names a file, that file's name only. No later step
of "write" opens a log: an OS error that stops it there gives python's usual
traceback, which can show the full path of manifest.json or ledger.jsonl,
both beside the scripts. splits_dir() is a copy of brun.splits_dir(), with
the same message: importing brun.py would load numpy, here and in every
hashing worker (multiprocessing's spawn runs this file's imports again in
each).

Usage: bmanifest.py write | bmanifest.py check <set>
       with the environment variable BLIND_SPLITS set to the logs' folder
"""
import glob
import hashlib
import json
import os
import sys
from multiprocessing import Pool

import bledger

HERE = os.path.dirname(os.path.abspath(__file__))
SURVEY = os.path.dirname(HERE)
PATH = os.path.join(HERE, "manifest.json")
NO_SPLITS = ("BLIND_SPLITS is unset, empty or not a folder: set it to the folder that holds the logs "
             "(there is no default)")


def splits_dir():
    """brun.splits_dir(), copied (the module text says why): the logs' folder from BLIND_SPLITS, read when called;
    unset, empty or not a directory: NO_SPLITS on stderr and exit status 2 (SystemExit, no traceback)."""
    folder = os.environ.get("BLIND_SPLITS", "")
    if not folder or not os.path.isdir(folder):
        print(NO_SPLITS, file=sys.stderr)
        raise SystemExit(2)
    return folder


def file_sha(job):
    """(name, size, SHA-256) of the log job = (the logs' folder, its file name)."""
    folder, name = job
    h = hashlib.sha256()
    p = os.path.join(folder, name)
    with open(p, "rb") as fh:
        while True:
            b = fh.read(1 << 22)
            if not b:
                break
            h.update(b)
    return name, os.path.getsize(p), h.hexdigest()


def file_sha_or_none(job):
    """file_sha, or (name, -1, None) when the file cannot be read (check: it counts as changed, unnamed)."""
    try:
        return file_sha(job)
    except OSError:
        return job[1], -1, None


def build_sets(folder):
    with open(os.path.join(SURVEY, "data", "_scanned.json"), encoding="utf-8") as fh:
        paper = sorted(json.load(fh)["logs"])
    dev = paper[0::10]
    dset = set(dev)
    rest = [n for n in paper if n not in dset]
    seen = set()
    for n in paper:
        with open(os.path.join(folder, n), "rb") as fh:
            seen.add(hashlib.sha1(fh.read(262144)).hexdigest())
    new = []
    for p in sorted(glob.glob(folder + "/*.log")):
        n = os.path.basename(p)
        if n in paper:
            continue
        with open(p, "rb") as fh:
            h = hashlib.sha1(fh.read(262144)).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        new.append(n)
    confirm = rest + new
    size = {n: os.path.getsize(os.path.join(folder, n)) for n in confirm}
    best = {}
    for n in confirm:
        b = best.get(n[:12])
        if b is None or (size[n], n) > (size[b], b):
            best[n[:12]] = n
    keep = set(best.values())
    confirm = [n for n in confirm if n in keep]
    return {"dev": dev, "confirm": confirm}, len(paper), [n for n in new if n in keep]


def load():
    with open(PATH, encoding="utf-8") as fh:
        return json.load(fh)


def manifest_sha():
    with open(PATH, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def check(which, folder, workers=8):
    """(the set's names, the names missing, unreadable or changed), the logs read from folder (splits_dir())."""
    m = load()
    names = m["sets"][which]
    bad = [n for n in names if not os.path.isfile(os.path.join(folder, n))]
    with Pool(workers) as pool:
        for name, size, sha in pool.imap_unordered(file_sha_or_none, [(folder, n) for n in names if n not in bad]):
            f = m["files"][name]
            if size != f["size"] or sha != f["sha256"]:
                bad.append(name)
    return names, bad


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    if sys.argv[1] == "write":
        if os.path.exists(PATH):
            raise SystemExit("manifest.json exists: the sets are fixed once")
        folder = splits_dir()
        try:
            sets, npaper, new = build_sets(folder)
            names = sorted(set(sets["dev"]) | set(sets["confirm"]))
            files = {}
            with Pool(8) as pool:
                for name, size, sha in pool.imap_unordered(file_sha, [(folder, n) for n in names]):
                    files[name] = {"size": size, "sha256": sha}
        except OSError as ex:       # its text can hold a log's whole path: its type and the file's name only
            raise SystemExit(f"cannot write the manifest: {type(ex).__name__}"
                             + (f" on {os.path.basename(ex.filename)}" if isinstance(ex.filename, str) else ""))
        out = {"rule": {"dev": "every 10th of the paper's sorted list, from the first",
                        "confirm": "the paper's other logs, then logs not in the paper whose first 256 KiB match no earlier log; one file per session start time, the largest",
                        "paper_logs": npaper, "new": len(new)},
               "sets": sets, "files": {n: files[n] for n in names}}
        with open(PATH, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(out, fh, indent=1, sort_keys=True)
        bledger.record("write", "dev+confirm", "manifest", manifest_sha())
        print("dev", len(sets["dev"]), "confirm", len(sets["confirm"]), "(new", len(new), ")",
              "bytes", sum(f["size"] for f in files.values()), "manifest", manifest_sha())
    elif sys.argv[1] == "check":
        names, bad = check(sys.argv[2], splits_dir())
        if bad:
            print("CHANGED OR MISSING:", len(bad), "of", len(names), file=sys.stderr)
            sys.exit(1)
        print(sys.argv[2], len(names), "logs match the manifest", manifest_sha())
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
