"""The keys a follow-mode scan follows (bscan.py follow; issue #344, method v3).

  state   the material effects (bfit.py's material.json) and the effects the pass found (bpass.py), each on its
          side: for the same-job test (bjob.py)
  value   the same keys, in the same order; and one value item per found effect that does the same job as
          others (bjob.py): [side A, key A, [[side B, key B], ...]], the damage with A standing and none of its
          Bs (the Bs of the category the effect is valued in: "others" if it was found there, else "own")

A's Bs come from A's tested stratum: bjob.py tests each found unit once, in its passing row with the most
pairs, so each (A, B) has one outcome, and no stratum's "not same job" can stand against another stratum's
"same job" (the v3 review's finding valuation:8, a B kept from one stratum while another said otherwise, is
moot). A job file in which one A's same-job pairs come from more than one stratum (made before that rule) is
refused.

A category whose S is null (not calibrated, bpass.py) has no finds: should the pass json list rows of it, they
are skipped, as bjob.py skips them: no key and no value item comes from them (their effect is still followed
if it is material or found in the other category).

Keys are the columns' own (bundle heads), in column order.

Hash links. The follow json carries, as "pass_sha256", the SHA-256 (hex) of the bytes of the pass json it was
made from, in both modes. In value mode it also carries, as "job_sha256", that of the job json. The bytes of
each are read once; the same bytes are parsed and hashed. The follow json carries no hash of _all/meta.json or
_fit/material.json, the other files it is made from. brun.py stores the follow json, whole, as "follow" in the
follow scan's _logs.json. bstate.py copies the hashes from there into _all/st_keys.json (state) or
_all/value_keys.json (value). bjob.py refuses unless st_keys.json's pass_sha256 is the SHA-256 of the pass json
it reads; bvalue.py refuses unless value_keys.json's pass_sha256 and job_sha256 are those of the pass and job
json it reads. So a state scan made from another pass json never reaches bjob.py, and a value scan made from
another pass or job json never reaches bvalue.py.

Usage: bfollow.py <state|value> <folder> <pass json> [<job json>]    writes <folder>/_follow_<mode>.json
The reading is named by the folder's name, os.path.basename(os.path.normpath(folder)) (a trailing separator is
ignored), as bpass.py names it.
"""
import hashlib
import json
import os
import sys


def read_json(path):
    """A json file's content and the SHA-256 (hex) of its bytes: read once; the same bytes are parsed and hashed."""
    with open(path, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def build(mode, folder, pass_path, job_path=None):
    with open(os.path.join(folder, "_all", "meta.json"), encoding="utf-8") as fh:
        cols = json.load(fh)["columns"]
    with open(os.path.join(folder, "_fit", "material.json"), encoding="utf-8") as fh:
        material = json.load(fh)["material"]
    b = os.path.basename(os.path.normpath(folder))
    pas, pass_sha = read_json(pass_path)
    found = [r for r in pas["found"][b] if pas["S"].get(r["cat"]) is not None]     # a category with no S: no finds
    keys = {"0": [], "1": []}
    for c in sorted(set(material) | {r["effect"] for r in found}):
        side, key = cols[c]
        keys[str(side)].append(key)
    out = {"mode": mode, "keys": keys, "pass_sha256": pass_sha}
    if mode == "value":
        job, out["job_sha256"] = read_json(job_path)
        same = job["same_job"].get(b, [])
        strata = {}
        for x in same:
            strata.setdefault((x["cat"], x["A_effect"]), set()).add(x["stratum"])
        if any(len(v) > 1 for v in strata.values()):
            raise SystemExit("same-job pairs of one effect from more than one stratum: a job file made before "
                             "bjob.py tested each found unit once")
        others = {r["effect"] for r in found if r["cat"] == "others"}
        bs = {}
        for x in same:
            cat = "others" if x["A_effect"] in others else "own"
            if x["cat"] == cat:
                bs.setdefault(x["A_effect"], set()).add(x["B_effect"])
        out["cond"] = [[cols[a][0], cols[a][1], [[cols[x][0], cols[x][1]] for x in sorted(bs[a])]] for a in sorted(bs)]
    path = os.path.join(folder, f"_follow_{mode}.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, sort_keys=True)
    return path, {s: len(v) for s, v in keys.items()}, len(out.get("cond", []))


if __name__ == "__main__":
    print(*build(*sys.argv[1:]))
