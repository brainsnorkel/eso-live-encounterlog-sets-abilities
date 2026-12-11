"""The log's own names for its ability ids, read before the scan (issue #344).

The game writes an ABILITY_INFO line naming an id, under the game version that
the file's last BEGIN_LOG gives. An id gets more than one name in two ways:
  variants  several variants of a skill share an id. A scribed skill's own line
            carries its focus, signature and affix scripts; the ids of its
            effects do not. Within one version such an id is described once
            per variant, under that variant's name, or once only, under
            whichever variant was described first, so that files of one
            version name it differently. The name in force at an effect line
            belongs to some player's variant, not to the caster's.
  renames   the game renamed the id between versions: each version names it
            one way.
An id is "variant-named" when the set names it two or more ways within one
version (in one file, or across the files of that version), or names it two or
more ways at all and one of its lines carries the scribing fields. Any other id
the set names two or more ways was renamed between versions.

For each log of a set this pass reads only the BEGIN_LOG and ABILITY_INFO lines
and writes:
  N<i>.json    {version: {id: [names]}}: the names the file gives each id under
               each version
  _keys.json   {"variant": [ids], "renamed": [ids]}
bscan.py keys a variant-named id by the id alone (reading name "#<id>", reading
id "<id>") in every log of the set. Any other id is keyed, in reading name, by
the one name its version gives it in the file ("#<id>" if none); in reading id,
by "<id>", or for a renamed id "<id>|<name>", so that a rename splits the id at
the version that renamed it, in both readings.

Usage: bnames.py <set> <out dir> [workers]
       with the environment variable BLIND_SPLITS set to the logs' folder.
The logs are read from the folder BLIND_SPLITS names, read at run time by brun.splits_dir() (bnames.py imports
brun.py for the manifest's size check too); there is no default. When it is unset, empty or not a directory,
bnames.py stops before it reads any file: a plain message that names the variable, never its value, and exit
status 2. The folder's path goes into no output file and no console line.
Prints counts only. A log that cannot be read stops the run (exit 1): the console shows "FAILED", its number in
the set (N<i>, the manifest's order) and the exception's type; the traceback, which can name the log's file, goes
to N<i>.err in the out dir, never to the console, with the log's path cut to its file name (brun.err_text()).
"""
import csv
import io
import json
import os
import sys
from multiprocessing import Pool

import brun


def _row(raw):
    return next(csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))      # as bscan.py reads a line


def names_of(job):
    """One log's names into <out>: (names by version, scribed ids); on an exception (None, the exception's type),
    its traceback written to <out> with .err for .json."""
    path, out = job
    try:
        ver = ""
        seen = {}                       # version -> id -> names
        scribed = set()
        with open(path, "rb") as f:
            for raw in f:
                c1 = raw.find(b",")
                if raw[c1 + 1:c1 + 14] == b"ABILITY_INFO,":
                    row = _row(raw)
                    if len(row) < 4:
                        continue
                    if len(row) >= 10:
                        scribed.add(row[2])
                    if row[3]:
                        seen.setdefault(ver, {}).setdefault(row[2], set()).add(row[3])
                elif raw[c1 + 1:c1 + 11] == b"BEGIN_LOG,":
                    row = _row(raw)
                    ver = row[6] if len(row) > 6 else ""                       # as bscan.py takes the version
        js = {v: {i: sorted(ns) for i, ns in sorted(d.items())} for v, d in sorted(seen.items())}
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(js, fh, sort_keys=True)
    except Exception as e:
        try:
            with open(out[:-5] + ".err", "w", encoding="utf-8") as fh:
                fh.write(brun.err_text(path))
        except OSError:
            pass
        return None, type(e).__name__
    return js, scribed


def classify(per_file):
    """(variant ids, renamed ids, names by id and version, scribed ids) from each file's names and scribed ids."""
    byver = {}
    scribed = set()
    for js, sc in per_file:
        scribed |= sc
        for v, d in js.items():
            for i, ns in d.items():
                byver.setdefault(i, {}).setdefault(v, set()).update(ns)
    variant, renamed = [], []
    for i, d in byver.items():
        if len(set().union(*d.values())) < 2:
            continue
        if any(len(ns) > 1 for ns in d.values()) or i in scribed:
            variant.append(i)
        else:
            renamed.append(i)
    return sorted(variant, key=int), sorted(renamed, key=int), byver, scribed


def main():
    which, outdir = sys.argv[1], sys.argv[2]
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 16
    folder = brun.splits_dir()
    names = brun.set_names(which, folder)
    os.makedirs(outdir, exist_ok=True)
    jobs = [(os.path.join(folder, n), os.path.join(outdir, "N%04d.json" % i)) for i, n in enumerate(names)]
    with Pool(workers) as pool:
        per_file = pool.map(names_of, jobs)
    bad = [(os.path.basename(out)[:-5], err) for (_, out), (js, err) in zip(jobs, per_file) if js is None]
    for base, err in bad:
        print("FAILED", base, err, flush=True)
    if bad:
        raise SystemExit(f"{len(bad)} of {len(jobs)} logs failed")
    variant, renamed, byver, scribed = classify(per_file)
    with open(os.path.join(outdir, "_keys.json"), "w", encoding="utf-8") as fh:
        json.dump({"variant": variant, "renamed": renamed}, fh, sort_keys=True)
    versions = sorted({v for d in byver.values() for v in d})
    print(which, len(names), "logs,", len(versions), "game versions:", len(variant), "variant-named ids (",
          sum(1 for i in variant if i in scribed), "with scribing lines),", len(renamed), "renamed between versions")


if __name__ == "__main__":
    main()
