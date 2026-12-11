"""The same-job test (issue #344, method v3).

Two effects do the same job when either one is enough: two buffs that do not stack, or two stats of which a hit
uses only the higher. Then, where B stands, flipping A changes nothing.

Each found unit A (bpass.py's list: an effect's column, others' or own, with a row passing in some stratum) is
tested once, in its tested stratum: the stratum of its passing row with the most pairs (ties: a class stratum
before a typed one, then bfit.STRATA order). Once, for two reasons. A test refits a whole stratum, so testing
every passing row plans a refit for every found B in every stratum where any A passes (552 on one dev reading,
against 118 when each unit is tested once). And one test gives each (A, B) one outcome, where tests in several
strata could disagree. In its row with the most pairs, because the test needs the pairs where B stood, and A's
largest row has the most pairs to give them.

For each tested stratum s and each found effect B (any side, followed by the state scan, bstate.py; not A's own
column), A's pairs with B are the pairs of A's column (those it changes in) where B stood at both hits: standing
at the earlier hit (the follow scan), and neither a difference nor uncertain in the pair (any column of B's
bundle). Each A tested in s with N_MIN or more pairs with B has its column x_A replaced by two:
  A with B      x_A on its pairs with B
  A without B   x_A on its other pairs (left out where there are none: B stood at all of them)
s is refitted once per B, exactly (bipm.py, certified as bfit.py's fits), on the real "all" fit's columns with
these replacements: all of one B's As at once, as the main fit takes all effects at once (one B per refit: two
substitutes of A do not add up in logs). exp(beta) of "A with B" is A's factor where B stood at both hits; of
"A without B", its factor where B did not.

Why two columns. The first build of v3 kept x_A and added an interaction, x_AB = x_A on A's pairs with B, and
read A's factor with B standing as exp(beta_A + beta_AB). The two columns span the same space as x_A and x_AB,
so the fit is the same (the same objective; "A with B"'s coefficient is beta_A + beta_AB, "A without B"'s is
beta_A), but the rules read a column's own counts, and x_AB's are not those of A's factor with B standing. x_AB
lies inside x_A: its eff_n is that of beta_AB, the difference B makes to A, and its VIF is at least
1 / (1 - n_AB / n_A), over VIF_MAX (5) once B stands on more than 80% of A's pairs, however many pairs that is;
its information weights put much of their weight on A's pairs without B, which carry little of the information
on A's factor with B standing (the v3 review's synthetic case, B with A in 4 of A's 40 logs: x_AB's effective
logs 7.26, the combination's own 3.99). "A with B" is a column of its own: its eff_n, VIF and information
weights are those of A's factor with B standing (in the interaction's terms, of the combination
beta_A + beta_AB). Dev, one reading (run 1's dev_name: its fits and finds, made before the fix rounds), the 581
(A, B) of its finds, both builds judged at VIF_MAX 5 (round 1's x_AB rows re-judged; the "A with B" rows built
by the round-2 code): x_AB judged 345; 72 failed the VIF first (62 failed it alone); "A with B" judges 465, 70
of those 72 among them. Neither found a same-job pair there. The small-cluster factor (below), put by hand on
the se of the round-2 build's 581 "A with B" rows (round 3), judges the same 465, moves 2 of the 444 "not same
job" to "not judged" and finds no same-job pair either.

"A with B" is read as a row of its own (with_B): its pairs n; eff_n and VIF (bipm.eff_n); the distinct logs and
players among its pairs (bfit.spread) and their information-weighted counts and n_h (bipm.info_cells on that
column); beta; df = max(min(eff_logs, logs) - 1, 1) (where eff_n < N_MIN the information weights are not
computed: the pair-count effective logs in eff_logs' place); its standard error, the cluster (log) sandwich's
(bipm.sandwich, every column at once) times bipm.cluster_factor(df, G), G the logs in the refit (the
small-cluster factor bfit.py puts on every "all" row's se: CR1's G / (G - 1) at the column's own df + 1 logs in
place of the stratum's G); and the 95% interval beta -+ t(0.975, df) se. It is judged by brule.judged, as every
row of the pass rule is: eff_n, VIF, effective and distinct logs, effective and distinct players,
information-weighted pairs inside the kernel window. No condition reads se, so the factor changes no row's
brule.judged. It widens the interval, though, so a judged row's outcome can still move to "not judged": where
its wider interval is neither inside the band nor wholly beyond it on A's side (Outcome, below).

Outcome (S: A's category's, from bpass.py; A's side: the side of A's found factor, that of its tested row, not
of the refit):
  same job       "A with B" judged and its interval inside (-log(1 + S/2), log(1 + S/2)): with B standing, A's
                 factor is between 1/(1 + S/2) and 1 + S/2, next to nothing
  not same job   "A with B" judged and its interval wholly beyond the band on A's side (over log(1 + S/2) for a
                 found factor over 1, under -log(1 + S/2) for one under 1): with B standing, A still works
  not judged     otherwise: "A with B" not judged, or judged with an interval that is neither
A same-job pair is valued with A standing and B not (bfollow.py value, bvalue.py).

A category whose S is null (not calibrated, bpass.py) has no finds: should the pass json list rows of it, they
are skipped (no A and no B comes from them), and the console gives their count.

Running. The jobs come stratum by stratum (bfit.STRATA order), then by B; a worker keeps the last stratum's
design (bfit.design) for its next job, so it builds each stratum's design once, not once per B. The BLAS
threads are pinned (OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS set to threads) before numpy
loads, in this process and in every worker; the output's "rule" records workers, threads and mem_gb (mem=).
Each refit holds its estimate of its peak memory (bipm.design_bytes) out of a budget of mem GiB from just
before its bipm.Design is built until it returns (bipm.Gate, as bfit.py's fits): it decides when a refit
runs, never what it computes. A worker's kept design and its building, and each refit's B masks (with_b) and
split columns, are outside the budget. The console shows counts, the worst relative duality gap of each
reading's fits and the seconds elapsed; no effect is named.

Usage: bjob.py <folder> [<folder> ...] [workers=N] [threads=T] [mem=M]
       one folder per reading, after bpass.py and bstate.py state; N worker processes (default 12), T BLAS
       threads in each (default 2), M GiB the refits' memory budget (default 8; 0: none). An argument
       name=value whose name is a plain word (letters, digits and _) is an option, any other argument a folder.
       On an unknown option, a value that is not a whole number of at least 1 (mem: of at least 0), or no
       folder, this text is printed (on stderr) and the exit status is 2. A reading is named
       by its folder's name, os.path.basename(os.path.normpath(folder)) (a trailing separator is ignored), as
       bpass.py names it.
Reads pass_<names>.json (bpass.py) beside the folders, and in each folder the state scan (bstate.py state:
_all/st_keys.json, _all/st_m0.npy, _all/st_m1.npy). Before any work it checks that each state scan was made
from this pass json: each reading's _all/st_keys.json must carry as "pass_sha256" the SHA-256 of the pass
json's bytes read here, the hash the job json carries as its own pass_sha256 (below). bfollow.py state wrote
that hash into the follow json, brun.py kept it in the follow scan's _logs.json, and bstate.py state copied it.
Else it refuses: a plain message naming each reading that fails (bstate.link_faults), exit status 1, nothing
written. An absent or null hash fails too, so a st_keys.json made before the follow scans carried the hash is
refused, and the message says so.
Writes job_<names>.json beside the folders (sorted keys, rounded numbers, LF line ends):
  rule         the thresholds, workers, threads and the memory budget (mem_gb)
  S            per category, from bpass.py
  pass_sha256  the SHA-256 (hex) of the pass json's bytes as read here: the pass json this file was made from
  tested       per reading: each found unit's tested stratum (cat, A_effect, stratum)
  pairs        per reading: each (A, B) whose "A with B" entered a refit: the stratum; A's category (cat); A
               and B (units, A_effect, and sides and keys); A's found factor (A_factor); A's pairs in the
               stratum (n_A); with_B, the "A with B" row (n, eff_n, vif, logs, players, eff_logs, eff_players,
               n_h, beta, se, df, lo, hi; se with the small-cluster factor); without_B, "A without B" (n, beta,
               se: the sandwich's, with no factor, as no df is read for it; beta and se null where it has no
               pairs); the refit's kernel half-width h and logs G; and the outcome
  same_job     per reading: the (A, B) judged the same job: cat, A_effect, B_effect, their sides and keys, the
               stratum, and with_B
  fits         per reading, by job ("<stratum>|<B>"): its "A with B" columns (0: no refit) and, for a refit,
               its certificate and seconds
"""
import os
import re
import sys

WORKERS = 12            # worker processes (workers=N)
THREADS = 2             # BLAS threads per process (threads=T)
MEM_GB = 8              # the refits' memory budget, GiB (mem=M; 0: none; bipm.Gate)
OPTION = re.compile(r"[A-Za-z0-9_]+")       # the name of an option, name=value (a folder's has a path separator)


def usage():
    """The usage (this module's text) on stderr; exit status 2."""
    sys.stderr.write(__doc__)
    raise SystemExit(2)


def options(argv):
    """The folders, and workers=N, threads=T and mem=M (defaults WORKERS, THREADS and MEM_GB), from the
    command line. An argument name=value whose name is a plain word is an option, any other a folder. An unknown
    option, a value that is not a whole number of at least 1 (mem: of at least 0), or no folder: usage()."""
    folders, opt = [], {"workers": WORKERS, "threads": THREADS, "mem": MEM_GB}
    for a in argv:
        k, eq, v = a.partition("=")
        if not (eq and OPTION.fullmatch(k)):
            folders.append(a)
            continue
        if k not in opt:
            usage()
        try:
            opt[k] = int(v)
        except ValueError:
            usage()
    if not folders or opt["workers"] < 1 or opt["threads"] < 1 or opt["mem"] < 0:
        usage()
    return folders, opt["workers"], opt["threads"], opt["mem"]


if __name__ in ("__main__", "__mp_main__"):
    # Run as the script, or in a worker (multiprocessing's spawn runs this file again there, with the same
    # command line): the BLAS threads are pinned before numpy loads. Imported as a module, nothing is set.
    _threads = str(options(sys.argv[1:])[2])
    for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[_v] = _threads

import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402
from multiprocessing import Pool  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import bfit  # noqa: E402
import bipm  # noqa: E402
import brule  # noqa: E402
import bstate  # noqa: E402
from bpass import clean  # noqa: E402

_W = {}


def _init(folder, gate=None):
    data = bfit.Data(folder)
    a = os.path.join(folder, "_all")
    with open(os.path.join(a, "st_keys.json"), encoding="utf-8") as fh:
        st = json.load(fh)
    bfit._DATA = data                       # seeds from the manifest (bfit.seed_of)
    _W.update(folder=folder, data=data, st=st, stratum=None,
              m=(np.load(os.path.join(a, "st_m0.npy"), mmap_mode="r"),
                 np.load(os.path.join(a, "st_m1.npy"), mmap_mode="r")),
              drop=np.load(os.path.join(folder, "_fit", "drop.npy")), gate=gate or bipm.Gate(0))


def stratum_design(cname):
    """The real "all" fit's design of stratum cname (bfit.design: its pairs and columns), each column's place
    in it, the number of logs in the stratum and each pair's log as a number among them. Kept, read-only, for
    the worker's next job: the jobs come stratum by stratum, so a worker builds each design once."""
    c = _W["stratum"]
    if c is None or c[0] != cname:
        data = _W["data"]
        D = bfit.design(data, bfit.stratum_mask(data, cname, _W["drop"]))
        ul, ginv = np.unique(D["log"], return_inverse=True)
        for v in list(D.values()) + [ginv]:
            if isinstance(v, np.ndarray):
                v.flags.writeable = False
        c = _W["stratum"] = (cname, D, {u: j for j, u in enumerate(D["units"].tolist())}, len(ul), ginv)
    return c[1:]


def changed_or_uncertain(cB):
    """Per pair: a column of B's bundle is a difference or uncertain in it."""
    data = _W["data"]
    members = np.flatnonzero(data.unit == cB)
    v = np.zeros(len(data.lr), bool)
    for pa, ca in ((data.z_pair, data.z_col), (data.u_pair, data.u_col)):
        v[np.asarray(pa)[np.isin(np.asarray(ca), members)]] = True
    return v


def with_b(D, pos, cB, units_A):
    """The As of units_A to split in the stratum's design D (pos: each column's place in it): those with N_MIN
    or more pairs with B (cB), B standing at both hits (its bit at the earlier hit in the state scan, and no
    column of its bundle a difference or uncertain in the pair). [(unit A, A's column, per pair of that column:
    B stood), ...]."""
    data, st = _W["data"], _W["st"]
    side, key = data.meta["columns"][cB]
    w, b = divmod(st["keys"][str(side)].index(key), 64)
    cu = changed_or_uncertain(cB)
    out = []
    for uA in units_A:
        j = pos.get(uA)
        if j is None:
            continue
        g = D["idx"][D["rows"][D["colptr"][j]:D["colptr"][j + 1]]]
        on = ((np.asarray(_W["m"][side][g, w]) >> np.uint64(b)) & np.uint64(1)).astype(bool) & ~cu[g]
        if on.sum() >= brule.N_MIN:
            out.append((uA, j, on))
    return out


def split_columns(rows, sgn, colptr, split):
    """A design's columns (CSC: rows, sgn, colptr) with each A of split ((unit A, its column j, per pair of the
    column: B stood) as with_b gives) replaced by two: "A with B", the column on its pairs with B, in A's place
    j; "A without B", the column on its other pairs, after the last column (in split's order), left out where
    there are none. The same space as x_A and x_AB (x_A on the pairs with B) side by side. Returns rows, sgn,
    colptr and, per A of split, its "A without B" column (None where left out)."""
    k = len(colptr) - 1
    keep = np.ones(len(rows), bool)
    cnt = np.diff(colptr).astype(np.int64)
    xr, xs, jo = [], [], []
    for _uA, j, on in split:
        a0, a1 = int(colptr[j]), int(colptr[j + 1])
        keep[a0:a1] = on
        cnt[j] = int(on.sum())
        if on.all():
            jo.append(None)
            continue
        xr.append(rows[a0:a1][~on])
        xs.append(sgn[a0:a1][~on])
        jo.append(k + len(xr) - 1)
    cnt = np.concatenate([cnt, np.array([len(x) for x in xr], dtype=np.int64)])
    return (np.concatenate([rows[keep]] + xr), np.concatenate([sgn[keep]] + xs),
            np.concatenate([[0], np.cumsum(cnt)]).astype(np.int64), jo)


def job(args):
    """One refit: stratum cname with each A of units_A that has N_MIN or more pairs with B (= cB) split into "A
    with B" and "A without B" (with_b, split_columns). Its rows: per such A, the "A with B" row (with_B: its se
    the sandwich's times bipm.cluster_factor(df, G), G the refit's logs, before its interval) and "A without
    B"'s beta and se (without_B: the sandwich's se, no factor)."""
    cname, cB, units_A = args
    t0 = time.time()
    data = _W["data"]
    D, pos, nlog, ginv = stratum_design(cname)
    split = with_b(D, pos, cB, units_A)
    info = {"secs": 0.0, "columns": len(split)}
    if not split:
        return cname, cB, [], info
    rows, sgn, colptr, jo = split_columns(D["rows"], D["sgn"], D["colptr"], split)
    with _W["gate"].hold(bipm.design_bytes(rows, len(D["y"]), len(colptr) - 1, D["grp"])):
        return _refit(cname, cB, t0, data, D, nlog, ginv, split, rows, sgn, colptr, jo, info)


def _refit(cname, cB, t0, data, D, nlog, ginv, split, rows, sgn, colptr, jo, info):
    """job()'s refit, inside the run's memory gate (bipm.Gate): what it builds is freed when it returns."""
    X = bipm.Design(D["y"], D["grp"], D["ngrp"], rows, sgn, colptr)
    CX, CE = bipm.xtx(X)
    f = bipm.fit_certified(X, CX, bfit.GAP_OK, bfit.INFEAS_OK, bfit.seed_of("job", cname, cB))
    info.update({"rel_gap": f["rel_gap"], "dual_infeas": f["dual_infeas"], "attempts": f["attempts"],
                 "purified": f["purified"], "it": f["it"]})
    if not f["certified"]:
        raise RuntimeError(f"job {cname} B={cB}: not certified (rel gap {f['rel_gap']:.2e})")
    eff, _ = bipm.eff_n(X, CE)
    h = bipm.hs_bandwidth(f["res"], X.n)
    se, _R, _jr, G = bipm.sandwich(X, f, ginv, nlog, h)
    jw = np.array([j for _uA, j, _on in split], dtype=np.int64)        # the "A with B" columns
    sel = jw[eff[jw] >= brule.N_MIN]
    win = (np.abs(f["res"]) <= h).astype(np.int64)
    Il, Ip, Iw = bipm.info_cells(X, CE, sel, ginv, D["pl"], win, nlog, data.nplayers)
    wt = dict(zip(sel.tolist(), zip(bipm.effective(Il).tolist(), bipm.effective(Ip).tolist(), Iw[1].tolist())))
    # "A with B"'s distinct logs and players, and its pair-count effective logs (where the information-weighted
    # ones are not computed)
    wr = np.concatenate([rows[colptr[j]:colptr[j + 1]] for j in jw])
    wp = np.concatenate([[0], np.cumsum(np.diff(colptr)[jw])]).astype(np.int64)
    logs, ceff = bfit.spread(wr, wp, D["log"], data.nlogs)
    players, _ = bfit.spread(wr, wp, D["pl"], data.nplayers)
    out = []
    for i, (uA, j, on) in enumerate(split):
        n = int(on.sum())
        el, ep, nh = wt.get(int(j), (None, None, None))
        df = max(min(el if el is not None else float(ceff[i]), float(logs[i])) - 1.0, 1.0)
        tq = bipm.t_ppf(0.975, df)
        beta, s = float(f["beta"][j]), float(se[j]) * float(bipm.cluster_factor(df, G))     # small-cluster factor
        o = jo[i]
        out.append({"stratum": cname, "A": int(uA), "B": int(cB), "n_A": len(on), "h": h, "G": G,
                    "with_B": {"n": n, "eff_n": float(eff[j]), "vif": n / max(float(eff[j]), 1e-300),
                               "logs": int(logs[i]), "players": int(players[i]), "eff_logs": el,
                               "eff_players": ep, "n_h": nh, "beta": beta, "se": s, "df": df,
                               "lo": beta - tq * s, "hi": beta + tq * s},
                    "without_B": {"n": len(on) - n, "beta": None if o is None else float(f["beta"][o]),
                                  "se": None if o is None else float(se[o])}})
    info["secs"] = time.time() - t0
    return cname, cB, out, info


JUDGED = ("eff_n", "vif", "eff_logs", "eff_players", "n_h", "logs", "players")


def judged(w):
    """An "A with B" row (with_B) judged: brule.judged on it (eff_n, VIF, effective and distinct logs, effective
    and distinct players, n_h)."""
    t = pd.DataFrame([{k: np.nan if w[k] is None else float(w[k]) for k in JUDGED}])
    return bool(brule.judged(t).iloc[0])


def outcome(w, s, side):
    """same job / not same job / not judged, for an "A with B" row (with_B) at A's category's S; side: the sign
    of A's found factor's log (its tested row's), +1 or -1."""
    if not judged(w):
        return "not judged"
    band = math.log1p(s / 2)
    if -band < w["lo"] and w["hi"] < band:
        return "same job"
    if (side > 0 and w["lo"] > band) or (side < 0 and w["hi"] < -band):
        return "not same job"
    return "not judged"


def tested_rows(found):
    """Per found unit: the row it is tested in, its passing row with the most pairs (ties: a class stratum
    before a typed one, then bfit.STRATA order)."""
    order = list(bfit.STRATA)
    best = {}
    for r in found:
        k = (-r["n"], bfit.STRATA[r["stratum"]][1] is not None, order.index(r["stratum"]))
        if r["unit"] not in best or k < best[r["unit"]][0]:
            best[r["unit"]] = (k, r)
    return {u: r for u, (_k, r) in best.items()}


def plan(found, OWN):
    """The tested row of each found unit, and the jobs: per tested stratum s (bfit.STRATA order) and found
    effect B, the units tested in s other than B's own columns (where there are any)."""
    tested = tested_rows(found)
    effects = sorted({r["effect"] for r in found})
    by = {}
    for u, r in tested.items():
        by.setdefault(r["stratum"], []).append(u)
    jobs = [(s, cB, sorted(u for u in by[s] if u % OWN != cB))
            for s in sorted(by, key=list(bfit.STRATA).index) for cB in effects]
    return tested, [j for j in jobs if j[2]]


def main():
    folders, workers, threads, mem_gb = options(sys.argv[1:])
    folders = [os.path.normpath(f) for f in folders]       # a reading's name: its folder's, as bpass.py's
    here = os.path.dirname(os.path.abspath(folders[0]))
    names = "_".join(os.path.basename(f) for f in folders)
    with open(os.path.join(here, "pass_" + names + ".json"), "rb") as fh:
        raw = fh.read()
    pas = json.loads(raw.decode("utf-8"))
    psha = hashlib.sha256(raw).hexdigest()
    faults = [x for f in folders for x in bstate.link_faults(f, "state", {"pass": psha})]
    if faults:          # a state scan not made from this pass json (bstate.py's Hash links)
        raise SystemExit("bjob.py: refused, nothing written: " + "; ".join(faults) + " (the state scans must be "
                         "made from this pass json: bfollow.py state, its follow scan, bstate.py state)")
    S = pas["S"]
    t0 = time.time()
    doc = {"rule": {"N_MIN": brule.N_MIN, "VIF_MAX": brule.VIF_MAX, "L_MIN": brule.L_MIN, "H_MIN": brule.H_MIN,
                    "NH_MIN": brule.NH_MIN, "workers": workers, "threads": threads, "mem_gb": mem_gb},
           "S": S, "pass_sha256": psha, "tested": {}, "pairs": {}, "same_job": {}, "fits": {}}
    gate = bipm.Gate(mem_gb * 2 ** 30)
    for f in folders:
        b = os.path.basename(f)
        data = bfit.Data(f)
        cols = data.meta["columns"]
        found = [r for r in pas["found"][b] if S.get(r["cat"]) is not None]     # a category with no S: no finds
        skipped = len(pas["found"][b]) - len(found)
        tested, jobs = plan(found, data.OWN)
        print(b, len(tested), "units tested in", len({r["stratum"] for r in tested.values()}), "strata;",
              len(jobs), "jobs" + (f"; {skipped} found rows skipped (their category has no S)" if skipped else ""),
              flush=True)
        rows, fits = [], {}
        if jobs:
            with Pool(min(workers, len(jobs)), initializer=_init, initargs=(f, gate)) as pool:
                for cname, cB, out, info in pool.imap_unordered(job, jobs):
                    rows += out
                    fits[f"{cname}|{cB}"] = info
        same = []
        for r in rows:
            t = tested[r["A"]]
            cat = t["cat"]
            ea = r["A"] % data.OWN
            r["cat"], r["A_effect"], r["A_factor"] = cat, int(ea), t["factor"]
            r["A_side"], r["A_key"] = cols[ea]
            r["B_side"], r["B_key"] = cols[r["B"]]
            r["outcome"] = outcome(r["with_B"], S[cat], 1 if t["factor"] > 1 else -1)
            if r["outcome"] == "same job":
                same.append({"cat": cat, "A_effect": int(ea), "A_side": cols[ea][0], "A_key": cols[ea][1],
                             "B_effect": r["B"], "B_side": cols[r["B"]][0], "B_key": cols[r["B"]][1],
                             "stratum": r["stratum"], "with_B": r["with_B"]})
        rows.sort(key=lambda r: (r["cat"], r["A"], r["stratum"], r["B"]))
        same.sort(key=lambda r: (r["cat"], r["A_effect"], r["B_effect"], r["stratum"]))
        doc["tested"][b] = sorted(({"cat": r["cat"], "A_effect": r["effect"], "stratum": r["stratum"]}
                                   for r in tested.values()), key=lambda x: (x["cat"], x["A_effect"]))
        doc["pairs"][b], doc["same_job"][b], doc["fits"][b] = rows, same, fits
        counts = {}
        for r in rows:
            counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1
        print(b, "A-B rows:", len(rows), "judged:", sum(1 for r in rows if judged(r["with_B"])), counts,
              "refits:", sum(1 for v in fits.values() if v["columns"]), "of", len(fits),
              "jobs; worst |gap| %.1e" % max([abs(v.get("rel_gap", 0)) for v in fits.values()] or [0]),
              round(time.time() - t0), "s", flush=True)
    path = os.path.join(here, "job_" + names + ".json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(clean(doc), fh, indent=1, sort_keys=True)
    print("wrote", os.path.basename(path))


if __name__ == "__main__":
    main()
