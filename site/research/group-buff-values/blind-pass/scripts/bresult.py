"""The blind pass's result (issue #344, method v3): one file with everything the pass found, ranked, and the
pre-registered reports of its calibration, before any comparison with the paper is made. Its SHA-256 is posted
before bcompare.py runs; bcompare.py is given that hash and refuses any other file.

  set             the set's name
  provenance      manifest.json's SHA-256 and the seeds' base (its first 8 hex digits); scan_manifest: per
                  reading, the manifest hash its _all/meta.json carries (bfit.seed_of takes the seeds from it;
                  it must be manifest.json's SHA-256: Checks, below); sha256: bledger.hashes() (the SHA-256 of
                  every script, b*.py and bpipe.sh, of manifest.json and of the frozen copies of the paper's
                  files, frozen/watch.py and frozen/effects.csv, null before the freeze; "unreadable:<the
                  error's type>" for a file that exists and could not be read; not the paper's own watch.py and
                  out/effects.csv, which nothing blind reads), which bcompare.py checks key by key, all keys,
                  before it compares; numpy's version;
                  inputs: the SHA-256 of each of the pass, job and value json (content_sha), taken over its
                  parsed content in one canonical form (keys sorted, no spaces, UTF-8) with two things left
                  out: every "secs" key, at any depth (bjob.py's clock times, one per job), and the top-level
                  links "pass_sha256" and "job_sha256" (each the SHA-256 of a file's bytes, and the job file's
                  bytes hold its clock times; Checks tests the links on the bytes). Every other key and value
                  counts, bjob.py's workers, threads and mem_gb among them (bpipe.sh's FW, TH and MEM: a rerun
                  at other settings gives other result bytes); line ends and spacing do not. So a rerun that
                  gives the same numbers gives the same result bytes, as long as numpy and the files under
                  sha256 and compare_inputs are unchanged (round 3b, on run 1's dev readings: bpass.py run twice
                  gave byte-identical pass json; bjob.py run twice on it and bvalue.py after each, both as round
                  3b began, gave two job json that differed only in "secs" and two value json that differed only
                  in "job_sha256", and bresult.py gave the two chains byte-identical results); any other change
                  in the three json changes the result;
                  compare_inputs: the SHA-256 of every file bcompare.py reads from a reading's folder
                  (COMPARE_READS: what bfit.Data opens there, the pairs' arrays, the scan's certain and uncertain
                  entries and, where the scan made decoys, the decoys' arrays, with _all/meta.json and
                  _all/bundles.json; _all/names.json; the real fit's _fit/real.csv, drop.npy and the two
                  residual files), null where missing; bcompare.py checks them before it compares: the posted
                  hash commits to them
  calibration     from bpass.py: S per category (null where no grid value calibrates it) and calibrated (true
                  or false) per category; the nulls; the rule's constants; the grid (each null's false finds per
                  draw at every S of the grid, summed over the readings, and their mean per draw); per_reading
                  (the same in each reading, draw by draw: bpass.py's per_reading); the cross-fit; "mean false
                  finds at S": each null's mean per draw at the category's S ("<cat> <null>"; "signflip2 mean at
                  S" repeats the player flip's, per category); and per reading: the null coverage check on the
                  log flip ("null coverage") and on the player flip ("null coverage (player flip)"), bpass.py's:
                  of the judged sign-flip rows off an atom ("rows", over the draws), the share with |beta| / se
                  over 1.959964 ("z 1.96", 3% to 7% expected: a check of the standard errors' scale) and the
                  share whose t interval excludes 0 ("t interval") beside its expectation at those rows'
                  degrees of freedom ("t expected"), each share also by draw ("z 1.96 by draw", "t interval by
                  draw"), and "z 1.96 by effective logs": the rows and their "z 1.96" share in each bin of
                  min(eff_logs, logs), "5-8", "8-12", "12-20" and "20+" (lower bound inclusive); the decoy draws
                  without judged decoys, and the judged decoy units of each draw ("judged decoys by draw"); the
                  real columns' eff_n in each decoy fit over the real fit's (median); the real units judged
                  (they scale the decoy false finds); "h_over_real", bpass.py's, for each null (decoys,
                  signflip, signflip2) where some draw gives the ratio: each of a draw's "all" fits' kernel
                  half-width over the real fit's in the same stratum (the halves carry none; for a flip,
                  bfit.py's measure of the atom of unchanged hits, which the flip splits in two; the decoys are
                  fitted on the real y), per class stratum its min, median and max over the draws ("class"), its
                  quantiles 0, 0.1, 0.5, 0.9 and 1 over (typed stratum, draw) ("typed"; null where no typed
                  stratum gives a ratio), and how many draws gave one ("draws"); and for a category with no S,
                  bpass.py's first fails at the grid's largest S ("first fail at the largest S (not
                  calibrated)", a diagnostic; only where bpass.py gives it)
  valuation       from bvalue.py: k over its factor rows (k = the row's sandwich se, bfit.py's real.csv:
                  bipm.sandwich's times bipm.cluster_factor, over the sd of its pooled bootstrap draws; its
                  intervals were widened by max(1, k), never narrowed): k's quantiles 0, 0.1, 0.5, 0.9 and 1,
                  the count of rows with a k, of those over 1 and of those without one, over both readings and
                  "by reading"; and its rule's constants
  not calibrated  the categories with no S. They have no finds, no first_fail_<rd> rows (only the diagnostic
                  under calibration) and no "no hit-size change shown" list, and their counts read "not
                  calibrated", never 0
  found_<rd>      per reading (name, id): the effects found in each calibrated category, grouped by kind in
                  KIND_ORDER (own, from another player, put on the enemy by players, the enemy's own, unknown);
                  within a kind, ranked by what they returned where brought in 12-player veteran trials
                  (bvalue.py's "returned" in "12 vet trial"; the contexts are bdata.py's, set through its
                  TRIALS, the one disclosed piece of game knowledge in the blind stages), largest first, NA
                  (null) last; ties, NA among them, by the same in 2-4 player veteran groups (NA last), then
                  "others" before "own", then column number. Each with its kind and kind_by_who, its own label,
                  its same-job partners, its passing rows (factor, interval, n, eff_n, vif, df, the distinct
                  logs and players where bpass.py gives them, eff logs and players, n_h, the halves' factors),
                  its size factors (bvalue.py's, each with its basis and k) and its value in each context (every
                  field of bvalue.py's row but the effect's own, VALUE_KEYS null where absent: claimed,
                  realized, returned and their intervals; claimed_brought and partly_claimed; realized_na and
                  returned_na, why a value is NA)
  first_fail_<rd> per reading: every effect with a row in a calibrated category, the first condition
                  (brule.CONDS order) that its furthest row fails at the category's S ("passes" if none), with
                  that row's stratum and pairs (bpass.py's "every")
  same_job_<rd>   the (A, B) pairs bjob.py judged the same job (each with with_B, the "A with B" row), the count
                  of each outcome over the A-B rows fitted, and the found rows tested (cat, A_effect, stratum)
  no_change_<rd>  the effects with a judged row and no hit-size change shown: counts by category and kind (by
                  who put it on), and per kind the 40 with the most pairs
  counts          per reading: found per category and per kind, same job, no hit-size change shown, and the
                  first fails per category and condition

Kind (issue #344's four; design section 8), bvalue.find_kind's rule, the one bvalue.py's rows carry. An "own"
find whose own label (bvalue.py: its "others" column judged and inside the band, another's copy measured doing
nothing) is "own" is of kind "own", on either side. Any other find's kind is by who put it on: its side and who
put it on most often, GAINED lines in combat (bvalue.kind_of), kept for every find as kind_by_who. An "own" find
also found as "others" is valued as "others" (valued_as), has no own label, and takes its kind by who put it on;
its entry shows no same-job partners (same_job_with []), even where bjob.py judged it the same job as a B: that
pair is listed only under same_job_<rd>, and its "others" entry carries the Bs it is valued without.

Checks. Each input json (pass, job, value) is read once, and its SHA-256 taken over the bytes parsed. bresult.py
refuses, with a plain message and exit status 1, and writes nothing (no result, no ledger line; under bpipe.sh
the run's end line names the stage "result", "failed rc=1"), when
  - on the confirm set, result_confirm.json already exists: the confirm result is written once and never
    replaced (on any other set an existing result is replaced, and the console says so with the old file's
    SHA-256); on any set, a folder or other non-file stands in the result's place;
  - the three json are not one chain: the job json's "pass_sha256" (bjob.py's: the SHA-256 of the pass json
    file it read) or the value json's "pass_sha256" is not the SHA-256 of the pass json read here, or the value
    json's "job_sha256" is not that of the job json read here (an absent or null hash fails too);
  - the pass, job or value json lacks a key this script reads with no fallback (NEEDS lists every one, a
    list's rows' keys among them, each looked for in every row): a file made by older code, such as a pass
    json whose readings' summaries have no "h_over_real", or a value json without "k" or "rule". A key read
    only where present is not required, such as a found row's df, logs and players, a value row's VALUE_KEYS
    (null where absent) or a reading in the job json's pairs, same_job or tested (a missing one reads as
    none). The message names the file and each key it lacks (not those under a missing key), and says the
    file was made by older code;
  - a reading's _all/meta.json "manifest" (scan_manifest) is not manifest.json's SHA-256 now: the scan was made
    from another manifest, and its seeds (bfit.seed_of) with it;
  - the pass json's S and calibrated disagree, or it lists finds in a category with no S.
Ledger: after writing the result, one line through bledger.record (bledger.py's module text gives every line's
fields): event "write", stage "result", the set, outcome result_<set>.json's SHA-256 (also as "result_sha256"),
and "replaced", the SHA-256 of the result_<set>.json it replaced (null when there was none); its run id is
bpipe.sh's (BLIND_RUN_ID), null when bresult.py is run by hand.

Usage: bresult.py <set> [<dir>]      (reads <dir>/<set>_name, <dir>/<set>_id and the json beside them; dir:
the scripts' own by default)
Writes result_<set>.json (sorted keys, rounded numbers, LF line ends) and its ledger line. Prints the counts and
its SHA-256 only, and, when it replaces a result, the old one's SHA-256 (on a refusal, the message alone).
"""
import hashlib
import json
import os
import sys

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np  # noqa: E402

import bledger  # noqa: E402
from bpass import clean  # noqa: E402
from bvalue import find_kind, kind_of  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CATS = ("others", "own")
RANK_CTX = ("12 vet trial", "2-4 vet")
KIND_ORDER = ("own", "from another player", "put on the enemy by players", "the enemy's own", "unknown")
NOT_CALIBRATED = "not calibrated"
TOP = 40
ROW_KEYS = ("stratum", "factor", "lo", "hi", "n", "eff_n", "vif", "eff_logs", "eff_players", "n_h", "factor_h0",
            "factor_h1")
ROW_EXTRA = ("df", "logs", "players")
VALUE_KEYS = ("size", "fights", "reach", "claimed", "realized", "realized_lo", "realized_hi", "realized_na",
              "fights_brought", "fights_share", "uptime", "claimed_brought", "partly_claimed", "returned", "lo",
              "hi", "returned_na", "logs")
VALUE_OWN = ("cat", "effect", "key", "side", "ctx", "kind", "kind_by_who", "own_label", "same_job_with")
READING_REPORTS = ("null coverage", "null coverage (player flip)", "decoy draws without judged decoys",
                   "judged decoys by draw", "real eff_n in decoy fits / real fit (median)", "real units judged",
                   "h_over_real")
# The chain (Checks): (the json, the json whose SHA-256 it carries as "<that>_sha256").
CHAIN = (("job", "pass"), ("value", "pass"), ("value", "job"))
# The chain's links, top-level keys left out of "inputs" (content_sha).
LINKS = ("pass_sha256", "job_sha256")
NOT_CAL_FAILS = "first fail at the largest S (not calibrated)"
FAIL_KEYS = ("cat", "effect", "side", "key", "stratum", "n", "first_fail")
# What bfit.Data opens in a reading's _all (bcompare.py reads a reading through it): the pairs' arrays, the scan's
# certain (z_*) and uncertain (u_*) entries, and the decoys' arrays where the scan made decoys.
DATA_ARRAYS = ("lr", "kind", "dtype", "log", "gap", "pl", "fight", "z_pair", "z_col", "z_sg", "z_own", "u_pair",
               "u_col")
DECOY_ARRAYS = ("d_pair", "d_col", "d_sg", "d_own", "d_draw", "d_type")
COMPARE_READS = tuple(f"_all/{k}.npy" for k in DATA_ARRAYS + DECOY_ARRAYS) + (
    "_all/meta.json", "_all/bundles.json", "_all/names.json", "_fit/real.csv", "_fit/drop.npy",
    "_fit/real_resid_class.npy", "_fit/real_resid_typed.npy")
# Every key main() reads from the three json with no fallback (Checks), as paths of keys: "*" every row of a
# list (a row key is looked for in each row), "<rd>" each reading's folder name, "<rd>?" the same where the
# reading is there (main reads a missing one as none). A key main() reads only where present is not here.
NEEDS = {
    "pass": (("S",), ("calibrated", "others"), ("calibrated", "own"), ("nulls",), ("rule",), ("per_reading",),
             ("cross_fit",), *(("grid", "*", k) for k in ("cat", "S", "null", "mean")),
             *(("summary", "<rd>", k) for k in READING_REPORTS),
             *(("found", "<rd>", "*", k) for k in ("cat", "effect", "side", "key") + ROW_KEYS),
             *(("every", "<rd>", "*", k) for k in FAIL_KEYS),
             *(("no_change", "<rd>", "*", k) for k in ("cat", "effect", "side", "n"))),
    "job": (("pairs",), ("same_job",), ("tested",), ("pairs", "<rd>?", "*", "outcome")),
    "value": (("k",), ("rule",), *(("values", "<rd>", "*", k) for k in ("cat", "effect", "ctx", "own_label",
                                                                         "same_job_with")),
              *(("factors", "<rd>", "*", k) for k in ("cat", "effect")))}


def sha(path):
    """A file's SHA-256 (read in pieces)."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def refuse(why):
    """Stop, with nothing written (the module text's Checks)."""
    raise SystemExit(f"bresult.py: refused, nothing written: {why}")


def read_json(path):
    """(the parsed json, the SHA-256 of the bytes parsed): the file is read once."""
    with open(path, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def chain_faults(docs, fsha, names):
    """The links of CHAIN that fail, each a message: a json's "<that>_sha256" absent, null or not fsha[that]
    (the module text's Checks)."""
    out = []
    for doc, of in CHAIN:
        got = docs[doc].get(f"{of}_sha256")
        if got is None:
            out.append(f"{doc}_{names}.json has no {of}_sha256")
        elif got != fsha[of]:
            out.append(f"{doc}_{names}.json's {of}_sha256 ({str(got)[:12]}...) is not the SHA-256 of "
                       f"{of}_{names}.json ({fsha[of][:12]}...)")
    return out


def canonical_sha(doc):
    """The SHA-256 of a parsed json document in one canonical form: keys sorted, no spaces, UTF-8."""
    text = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def without_secs(x):
    """x with every "secs" key (a clock time) left out, at any depth."""
    if isinstance(x, dict):
        return {k: without_secs(v) for k, v in x.items() if k != "secs"}
    if isinstance(x, list):
        return [without_secs(v) for v in x]
    return x


def content_sha(doc):
    """A pass, job or value json's hash in "inputs" (the module text): canonical_sha of its content with every
    "secs" key left out at any depth and the top-level links (LINKS) left out."""
    return canonical_sha(without_secs({k: v for k, v in doc.items() if k not in LINKS}))


def lacking(doc, paths, readings):
    """The keys of paths (NEEDS) that doc lacks, each named by its place, as subscripts ("[*]" for a row of a
    list), in the order found. A key under a missing one is not looked for."""
    out = {}
    for path in paths:
        places = [("", doc)]
        for key in path:
            nxt = []
            for where, d in places:
                if key == "*":
                    nxt += [(where + "[*]", x) for x in (d if isinstance(d, list) else [])]
                    continue
                for k in (readings if key in ("<rd>", "<rd>?") else (key,)):
                    at = where + f"[{json.dumps(k)}]"
                    if isinstance(d, dict) and k in d:
                        nxt.append((at, d[k]))
                    elif key != "<rd>?":
                        out[at] = None
            places = nxt
    return list(out)


def compare_inputs(base, s):
    """The SHA-256 of every file bcompare.py reads from each reading's folder, COMPARE_READS
    ("<set>_<reading>/<path>": hash, None where missing: the decoys' arrays where the scan made none)."""
    out = {}
    for rd in ("name", "id"):
        for rel in COMPARE_READS:
            p = os.path.join(base, f"{s}_{rd}", *rel.split("/"))
            out[f"{s}_{rd}/{rel}"] = sha(p) if os.path.exists(p) else None
    return out


def rank_key(e):
    """Kind in KIND_ORDER; returned in each of RANK_CTX, largest first, NA last; "others" before "own"; column."""
    k = [KIND_ORDER.index(e["kind"]) if e["kind"] in KIND_ORDER else len(KIND_ORDER)]
    for c in RANK_CTX:
        r = e["value"].get(c, {}).get("returned")
        k += [r is None, -(r if r is not None else 0.0)]
    return tuple(k) + (e["cat"] != "others", e["effect"])


def value_of(x):
    """A value row's fields for one context: VALUE_KEYS (null where absent) and every other field bvalue.py
    wrote, less the effect's own (VALUE_OWN) and its who shares (the find carries them once)."""
    v = {k: x.get(k) for k in VALUE_KEYS}
    v.update({k: w for k, w in x.items() if k not in VALUE_OWN and not k.startswith("who_")})
    return v


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    s = sys.argv[1]
    base = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else HERE
    path = os.path.join(base, f"result_{s}.json")
    once = s == "confirm"                           # the confirm result is written once (Checks)
    old = None
    if os.path.exists(path):
        if once:
            refuse(f"result_{s}.json already exists (the confirm result is written once, never replaced)")
        if not os.path.isfile(path):
            refuse(f"result_{s}.json exists and is not a file")
        old = sha(path)
    names = f"{s}_name_{s}_id"
    docs, fsha = {}, {}
    for k in ("pass", "job", "value"):
        docs[k], fsha[k] = read_json(os.path.join(base, f"{k}_{names}.json"))
    faults = chain_faults(docs, fsha, names)
    if faults:
        refuse("the pass, job and value json are not one chain: " + "; ".join(faults))
    readings = {rd: f"{s}_{rd}" for rd in ("name", "id")}
    stale = []
    for k in ("pass", "job", "value"):
        m = lacking(docs[k], NEEDS[k], list(readings.values()))
        if m:
            stale.append(f"{k}_{names}.json was made by older code: it has no {', '.join(m)}")
    if stale:
        refuse("; ".join(stale))
    ps, jb, vl = docs["pass"], docs["job"], docs["value"]
    mhash = sha(os.path.join(HERE, "manifest.json"))
    metas = {}
    for rd, b in readings.items():
        with open(os.path.join(base, b, "_all", "meta.json"), encoding="utf-8") as fh:
            metas[rd] = json.load(fh)
    other = [b for rd, b in readings.items() if metas[rd].get("manifest") != mhash]
    if other:
        refuse(f"the scan of {', '.join(other)} was made from another manifest: its _all/meta.json's manifest "
               "hash is not manifest.json's SHA-256")
    S = ps["S"]
    calibrated = {c: bool(ps["calibrated"][c]) for c in CATS}
    for c in CATS:
        if calibrated[c] != (S.get(c) is not None):
            refuse(f"the pass json's S and calibrated disagree for {c}")
    mean_at = {}
    for g in ps["grid"]:
        if calibrated.get(g["cat"]) and g["S"] == S[g["cat"]]:
            mean_at[f"{g['cat']} {g['null']}"] = g["mean"]
    calib = {"S": S, "calibrated": calibrated, "nulls": ps["nulls"], "rule": ps["rule"], "grid": ps["grid"],
             "per_reading": ps["per_reading"], "cross_fit": ps["cross_fit"], "mean false finds at S": mean_at,
             "signflip2 mean at S": {c: mean_at[f"{c} signflip2"] for c in CATS if f"{c} signflip2" in mean_at}}
    for k in READING_REPORTS:
        calib[k] = {b: ps["summary"][b][k] for b in readings.values()}
    nc = {b: ps["summary"][b][NOT_CAL_FAILS] for b in readings.values() if NOT_CAL_FAILS in ps["summary"][b]}
    if nc:
        calib[NOT_CAL_FAILS] = nc
    out = {"set": s,
           "provenance": {"manifest": mhash, "seed_base": mhash[:8], "sha256": bledger.hashes(),
                          "numpy": np.__version__,
                          "scan_manifest": {b: metas[rd].get("manifest") for rd, b in readings.items()},
                          "inputs": {k: content_sha(docs[k]) for k in ("pass", "job", "value")},
                          "compare_inputs": compare_inputs(base, s)},
           "calibration": calib, "valuation": {"k": vl["k"], "rule": vl["rule"]},
           "not calibrated": [c for c in CATS if not calibrated[c]]}
    counts = {}
    for rd, b in readings.items():
        meta = metas[rd]
        found = ps["found"][b]
        if any(not calibrated.get(r["cat"]) for r in found):
            refuse("the pass json lists finds in a category with no S")
        vals = vl["values"][b]
        facs = vl["factors"][b]
        eff = {}
        for r in found:
            e = eff.setdefault((r["cat"], r["effect"]), {"cat": r["cat"], "effect": r["effect"], "side": r["side"],
                                                        "key": r["key"], "rows": []})
            e["rows"].append({k: r[k] for k in ROW_KEYS} | {k: r[k] for k in ROW_EXTRA if k in r})
        rows = []
        for (cat, e_), e in sorted(eff.items()):
            v = [x for x in vals if x["cat"] == cat and x["effect"] == e_]
            e["valued"] = bool(v)
            e["own_label"] = v[0]["own_label"] if v else None
            e["kind"], e["kind_by_who"], e["who"] = find_kind(cat, e["side"], meta["who"].get(str(e_)), e["own_label"])
            e["same_job_with"] = v[0]["same_job_with"] if v else []
            e["value"] = {x["ctx"]: value_of(x) for x in v}
            e["size_factors"] = [{k: x[k] for k in x if k not in ("cat", "effect", "key", "side")}
                                 for x in facs if x["cat"] == cat and x["effect"] == e_]
            if cat == "own" and not v:
                e["valued_as"] = "others"         # found in both columns: valued at its "others" factors
            rows.append(e)
        rows.sort(key=rank_key)
        for i, e in enumerate(rows, 1):
            e["rank"] = i
        out[f"found_{rd}"] = rows
        fails = sorted(({k: x[k] for k in FAIL_KEYS} for x in ps["every"][b] if calibrated.get(x["cat"])),
                       key=lambda x: (x["cat"], x["effect"]))
        out[f"first_fail_{rd}"] = fails
        pairs = jb["pairs"].get(b, [])
        oc = {}
        for x in pairs:
            oc[x["outcome"]] = oc.get(x["outcome"], 0) + 1
        out[f"same_job_{rd}"] = {"pairs": jb["same_job"].get(b, []), "outcomes": oc,
                                 "tested": jb["tested"].get(b, [])}
        by = {}
        for x in ps["no_change"][b]:
            if not calibrated.get(x["cat"]):
                continue
            k = kind_of(x["side"], meta["who"].get(str(x["effect"])))[0]
            by.setdefault(x["cat"], {}).setdefault(k, []).append(x)
        out[f"no_change_{rd}"] = {"counts": {c: {k: len(v) for k, v in d.items()} for c, d in by.items()},
                                  "top": {c: {k: sorted(v, key=lambda x: (-x["n"], x["effect"]))[:TOP]
                                              for k, v in d.items()} for c, d in by.items()}}
        ff = {}
        for x in fails:
            d = ff.setdefault(x["cat"], {})
            d[x["first_fail"]] = d.get(x["first_fail"], 0) + 1
        kinds = {}
        for e in rows:
            kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
        counts[rd] = {
            "found": {c: sum(1 for e in rows if e["cat"] == c) if calibrated[c] else NOT_CALIBRATED for c in CATS},
            "found by kind": kinds,
            "same job": len(jb["same_job"].get(b, [])),
            "no hit-size change shown": {c: sum(len(v) for v in by.get(c, {}).values()) if calibrated[c]
                                         else NOT_CALIBRATED for c in CATS},
            "first fail": {c: ff.get(c, {}) if calibrated[c] else NOT_CALIBRATED for c in CATS}}
    out["counts"] = counts
    text = json.dumps(clean(out), indent=1, sort_keys=True)     # first: a failure here leaves no file behind
    try:
        fh = open(path, "x" if once else "w", encoding="utf-8", newline="\n")
    except FileExistsError:                         # made since the check above
        refuse(f"result_{s}.json already exists (the confirm result is written once, never replaced)")
    with fh:
        fh.write(text)
    h = sha(path)
    bledger.record("write", s, "result", h, None, path, {"replaced": old})
    print("counts:", json.dumps(counts, sort_keys=True))
    if old is not None:
        print(f"result_{s}.json replaced (the old file's SHA-256 {old})")
    print("result_%s.json SHA-256 %s" % (s, h))


if __name__ == "__main__":
    main()
