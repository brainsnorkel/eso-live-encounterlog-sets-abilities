"""Gather a follow-mode scan (bscan.py follow, run by brun.py into its own
folder) beside the first scan's tables, and check that its pairs are the
first scan's pairs, in the same order, with the same differences.

Mode "state" (the follow list of bfollow.py state) writes all of the below;
mode "value" (bfollow.py value) only the v_ files, and value_keys.json in place
of st_keys.json. Into <main folder>/_all/:
  st_m0.npy, st_m1.npy   per pair, the followed keys standing at the earlier hit
                         (bit i of the words = key i of keys["0"] / keys["1"])
  st_keys.json           {"keys": {"0": [...], "1": [...]}, "cols": {"0": [column or -1], "1": [...]},
                         "cond": the follow json's value items ([] where it has none),
                         "pass_sha256": ..., "job_sha256": ...: the follow json's (null where absent)}
  v_tot.npy              rows (fight, class, type, boss damage)
  v_on.npy               rows (fight, side, bit, own, class, type, boss damage with the key standing):
                         own 1 when a copy the hitter cast stood (side 0: on themselves; side 1: put on
                         the boss by the hitter), else 0; the two rows of a key add up to its damage
  v_span.npy             rows (fight, first boss hit ms, last boss hit ms)
  v_cond.npy             rows (fight, item, ownA, class, type, boss damage with A standing and none of its Bs):
                         ownA as own, for A
fight: an index into meta.json's fights.

Hash links. bfollow.py writes into the follow json "pass_sha256", the SHA-256 (hex) of the pass json's bytes
it read, and in value mode "job_sha256", the same for the job json. brun.py stores the follow json, whole, as
"follow" in the follow scan's _logs.json. gather copies the two from there into st_keys.json / value_keys.json,
null where the follow json has none (one made before bfollow.py wrote them; a state follow json has no
job_sha256). link_faults is the check bjob.py makes on st_keys.json (pass_sha256) and bvalue.py on
value_keys.json (pass_sha256 and job_sha256), before either does any work. A link fails where the keys file
has no such key (a file made before bstate.py copied the hashes), where the hash is null (its follow json was
made before bfollow.py wrote the hashes), or where it is not the SHA-256 of the json the caller read (the scan
was made from another pass or job json). A keys file that cannot be read or parsed fails too. Each fault is a
plain message naming the reading (the folder's name, as bpass.py names it).

Usage: bstate.py <state|value> <main folder> <follow folder>
"""
import glob
import json
import os
import sys

import numpy as np

SAME = ("lr", "thp", "kind", "boss", "dtype", "aid", "gap", "fight", "src", "tgt", "pl", "z_pair", "z_col", "z_sg",
        "z_own", "u_pair", "u_col")
KEYS_FILE = {"state": "st_keys.json", "value": "value_keys.json"}
HASHES = ("pass_sha256", "job_sha256")      # the follow json's hash links (bfollow.py), copied into the keys file


def link_faults(folder, mode, sha):
    """The hash links of a reading's keys file (<folder>/_all/, KEYS_FILE[mode]) that fail, each a plain message
    naming the reading (the module text's Hash links). sha: {"pass": ..., and for value mode "job": ...}, the
    SHA-256 (hex) of the bytes of each json the caller read; each must be the file's "<json>_sha256"."""
    name = os.path.basename(os.path.normpath(folder))
    fn = KEYS_FILE[mode]
    try:
        with open(os.path.join(folder, "_all", fn), encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as e:
        return [f"{name}: _all/{fn} cannot be read ({type(e).__name__})"]
    out = []
    for what, want in sha.items():
        k = f"{what}_sha256"
        if k not in doc:
            out.append(f"{name}: _all/{fn} has no {k}: it was made before bstate.py copied the follow json's hashes")
        elif doc[k] is None:
            out.append(f"{name}: _all/{fn}'s {k} is null: its follow json was made before bfollow.py wrote the hashes")
        elif doc[k] != want:
            out.append(f"{name}: _all/{fn}'s {k} ({str(doc[k])[:12]}...) is not the SHA-256 of the {what} json read "
                       f"here ({want[:12]}...)")
    return out


def gather(mode, main, fol):
    a = os.path.join(main, "_all")
    with open(os.path.join(a, "meta.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    with open(os.path.join(fol, "_logs.json"), encoding="utf-8") as fh:
        flog = json.load(fh)
    with open(os.path.join(main, "_logs.json"), encoding="utf-8") as fh:
        mlog = json.load(fh)
    if flog["logs"] != mlog["logs"] or flog["reading"] != mlog["reading"] or flog["set"] != mlog["set"]:
        raise SystemExit("the follow scan is not of the same logs and reading")
    if not flog.get("follow"):
        raise SystemExit("the second scan did not follow any keys")
    fj = flog["follow"]             # the follow json (bfollow.py), as brun.py stored it
    keys = fj["keys"]
    paths = sorted(glob.glob(os.path.join(fol, "L*.npz")))
    mpaths = sorted(glob.glob(os.path.join(main, "L*.npz")))
    if [os.path.basename(p) for p in paths] != [os.path.basename(p) for p in mpaths]:
        raise SystemExit("file lists differ")
    m0, m1, vt, vo, vs, vc = [], [], [], [], [], []
    f0 = 0
    lr_all = []
    for p, mp in zip(paths, mpaths):
        d = np.load(p)
        dm = np.load(mp)
        for k in SAME:
            if not np.array_equal(d[k], dm[k]):
                raise SystemExit(f"{os.path.basename(p)}: {k} differs from the first scan")
        with open(mp[:-4] + ".json", encoding="utf-8") as fh:
            nf = len(json.load(fh)["fights"])
        with open(p[:-4] + ".json", encoding="utf-8") as fh:
            if len(json.load(fh)["fights"]) != nf:
                raise SystemExit(f"{os.path.basename(p)}: fight count differs from the first scan")
        m0.append(d["m0"])
        m1.append(d["m1"])
        for src, dst, w in ((d["vt"], vt, 4), (d["vo"], vo, 7), (d["vs"], vs, 3), (d["vc"], vc, 6)):
            if src.shape[1] != w:
                raise SystemExit(f"{os.path.basename(p)}: a follow table of {src.shape[1]} columns, not {w}")
            x = src.copy()
            x[:, 0] += f0
            dst.append(x)
        f0 += nf
        lr_all.append(d["lr"])
    if f0 != len(meta["fights"]):
        raise SystemExit("fight count differs")
    lr = np.concatenate(lr_all)
    if not np.array_equal(lr, np.load(os.path.join(a, "lr.npy"))):
        raise SystemExit("pairs differ from _all")
    vo_all = np.concatenate(vo)
    vt_all = np.concatenate(vt)
    if len(vo_all) and ((vo_all[:, 3] < 0) | (vo_all[:, 3] > 1)).any():
        raise SystemExit("an own flag other than 0 or 1")
    if mode == "state":
        np.save(os.path.join(a, "st_m0.npy"), np.concatenate(m0))
        np.save(os.path.join(a, "st_m1.npy"), np.concatenate(m1))
    np.save(os.path.join(a, "v_tot.npy"), vt_all)
    np.save(os.path.join(a, "v_on.npy"), vo_all)
    np.save(os.path.join(a, "v_span.npy"), np.concatenate(vs))
    np.save(os.path.join(a, "v_cond.npy"), np.concatenate(vc))
    col = {tuple(c): j for j, c in enumerate(meta["columns"])}
    cols = {s: [col.get((int(s), k), -1) for k in keys[s]] for s in ("0", "1")}
    with open(os.path.join(a, "st_keys.json" if mode == "state" else "value_keys.json"), "w", encoding="utf-8") as fh:
        json.dump({"keys": keys, "cols": cols, "cond": fj.get("cond", []), **{k: fj.get(k) for k in HASHES}}, fh)
    return len(lr), {s: len(keys[s]) for s in keys}


if __name__ == "__main__":
    n, k = gather(sys.argv[1], sys.argv[2], sys.argv[3])
    print(f"{sys.argv[1]} gathered:", n, "pairs; followed keys by side", k)
