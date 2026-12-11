"""The calibration on the nulls and the list (issue #344, method v3). The pass rule is brule.py's.

An effect is found in a category (others: the change made by another unit; own: by the hitter) when one of
its rows (bfit.py's units in a stratum) passes at that category's S. S is the size in brule.py's size rule,
|log f| >= log(1 + S): the factor is 1 + S or more, or 1/(1 + S) or less, the same distance from 1 on the log
scale either way (the rule is not |f - 1| >= S); the halves and the sibling take S/2 the same way. For every
effect the first condition (brule.CONDS order) that its furthest row fails is kept (brule.first_fail and
brule.first_fail_label: a row whose halves were not refitted and that passes every condition before halves is
ranked at halves and labelled with the first other condition it fails followed by " (halves not fitted)", or
"halves (not fitted)" if it fails no other; such a row never passes). "No hit-size change shown" (the issue's
"not judged"): an effect with a judged row in one of the four classes of hit (brule.judged) and not found.

Calibration. S is set apart for the two categories, on three nulls (NULLS), each a bfit.py run on the real
design in which no effect can be real, each held to the real fit's thresholds (brule.py):
  decoys     decoys:<k>, k below the scan's draws (KD): decoy columns (bscan.py: a key gets a twin, a shadow
             or none) fitted beside the real ones on the real y; a decoy cannot touch a hit. A draw's false
             finds in a category, in one reading: the decoy units passing over the decoy units judged (with
             some judged row), times the real units judged in the real fit, so that the thinning does not
             lower the count by construction. With no decoy unit of the category judged the draw has no rate
             (such draws are counted per reading: "decoy draws without judged decoys"): it is left out of that
             reading's mean, unless the reading judges no real unit of the category (then the draw's false
             finds are 0: no real unit can pass)
  signflip   signflip:<k>, k < KS, the log flip: the real design fitted to each pair's residual in the real
             fit with its own log left out (bfit.py's leave-one-out base, real_resid_loo_log) times one random
             sign per log; a draw's false finds are the units passing
  signflip2  signflip2:<k>, k < KS, the player flip: the same from each pair's residual with its own player
             left out (real_resid_loo_player) times one random sign per player
The log flip keeps the dependence of the pairs within a log and loses that of one player's pairs across logs;
the player flip keeps the second and loses the first. No sign flip keeps both (players recur across logs);
the decoys, fitted on the real y, keep both. A flip's residuals are taken with the cluster it flips left
out: the real fit's own residuals lean toward each cluster's data, and a flip of them is narrower than real
sampling where a column's effective clusters are few. bfit.py says why, and what is not corrected: the exact
atom of unchanged hits, which a flip splits in two (its measure, each null fit's kernel half-width over the
real fit's, "h_over_real" in the null runs' info json, is reported here: below).

A null's figure in a category at size S: in each reading, the mean false finds per draw over its draws with a
value, summed over the readings (when every draw has one, the mean over the draws of their sums over the
readings). S is the smallest of brule.S_GRID at which every null's figure is MAX_FALSE or less. A null with
no figure (a reading with no decoy draw that has a rate, or no draws at all) never meets that. Where no grid
value meets it, the category is not calibrated: S null and calibrated false; it has no found, every or
no_change rows, its summary counts read "not calibrated", and the console says so. Its first fails at the
grid's largest S are kept as a diagnostic, never a finding: per reading, the summary's "first fail at the
largest S (not calibrated)", by category, a key written only when some category is not calibrated. The other
category is not affected.

Reported, never used to choose: the full table of false finds by draw and S (grid: summed over the readings,
null for a draw that some reading has no rate for, with each null's figure as its mean; per_reading: each
reading's); cross-fitting (S chosen on the even draws of every null, false finds counted on the odd ones, and
the other way); per reading, the decoy draws without judged decoys and the judged decoy units of each draw
("judged decoys by draw"), the real columns' eff_n in each decoy fit over the real fit's, over the rows the
real fit judges (median, one per decoy draw, null where none; no flip draw enters it), "h_over_real" and the
null coverage check.

"h_over_real", per reading, by null (decoys, signflip, signflip2; a null is listed where some draw of it gives
a ratio): each of a draw's "all" fits' kernel half-width over the real fit's in the same stratum, as bfit.py
puts it in the draw's info json (_fit/<null>_<k>_info.json); per class stratum ("class") its min, median and
max over the draws; over every (typed stratum, draw) ("typed") its quantiles 0, 0.1, 0.5, 0.9 and 1 (null where
there is none); and the draws that gave one ("draws"). For a flip it is bfit.py's measure of what the flip
leaves uncorrected, the exact atom of unchanged hits split in two; the decoys are fitted on the real y.

The null coverage check (pre-registered; a diagnostic, it sets nothing), per reading, on each flip over its
KS draws ("null coverage", the log flip; "null coverage (player flip)"): of the judged rows off an atom
(|beta| > ATOM; "rows", pooled over the draws), the share with |beta| / se over 1.959964 ("z 1.96") is to lie
in 3% to 7% (se as bfit.py writes it: the cluster sandwich's times bipm.cluster_factor). Beside it, the share
whose t interval excludes 0 ("t interval") and that share's expectation at those rows' degrees of freedom ("t
expected": the mean over the rows of 2(1 - Phi(q)), Phi the standard normal's distribution function and
q = t_0.975(df) the t quantile each row's interval was built with, read back from it as (hi - lo) / (2 se));
each share also by draw ("z 1.96 by draw", "t interval by draw"; null for a draw with no row); and, pooled
over the draws, the rows and their share over 1.96 by each row's effective logs, min(eff_logs, logs), in the
bands of LOG_BANDS, 5-8, 8-12, 12-20 and 20+, lower bound inclusive ("z 1.96 by effective logs"; the share
null for a band with no row; a judged row's eff_logs and logs are both L_MIN, 5, or more, so it falls in one):
a se narrow where a column's effective logs are few, as bipm.cluster_factor is to correct, would show there
first. Why 1.96 and not the t interval: the log flip gives all the pairs of a log one sign, so from draw to
draw a log's score changes mostly in sign, and the sandwich's meat (bipm.sandwich, by log: built from the
logs' scores, squared) hardly moves; beta / se is then close to a standard normal, and its share over 1.96
tests the standard errors' scale. The t interval, with its few degrees of freedom, is wider than 1.96
standard errors, so on such a null it must exclude 0 less than 5% of the time, by an amount the rows' degrees
of freedom set, not the calibration: hence no band for it, only its expectation. On the player flip the signs
differ within a log, and a recurring player's pairs carry one sign in every log: there the share over 1.96
also shows whether the sandwich by log is wide enough for the dependence of one player's pairs across logs.

Usage: bpass.py <folder> [<folder> ...]      (one folder per reading, each with its own name)
A reading is named by its folder's name, os.path.basename(os.path.normpath(folder)) (a trailing separator is
ignored); two folders with the same name, or a folder with no name of its own (".", ".."), are refused.
Writes <first folder>/../pass_<names>.json (sorted keys, rounded numbers, LF line ends). Prints counts and figures
over all effects (each category's S, each null's mean false finds per draw, the cross-fit S, coverage shares) and
the name of the file written; no effect is named.
"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd

import bipm
import brule
from bfit import CLASSES, SIB_PAIRS

KS = 20
MAX_FALSE = 1.0
CATS = ("others", "own")
NULLS = ("decoys", "signflip", "signflip2")
FLIPS = ("signflip", "signflip2")
ATOM = 1e-9
Z = 1.959964                    # the standard normal's 0.975 quantile, the null coverage check's
COVER_BAND = (0.03, 0.07)       # where the share of |beta| / se over Z is to lie (the null coverage check)
# the null coverage check's bands of a row's effective logs, min(eff_logs, logs): (name, lower, upper), [lower, upper)
LOG_BANDS = (("5-8", 5.0, 8.0), ("8-12", 8.0, 12.0), ("12-20", 12.0, 20.0), ("20+", 20.0, math.inf))
H_QUANTILES = (0, 0.1, 0.5, 0.9, 1)     # h_over_real's quantiles over the (typed stratum, draw)
NOT_CALIBRATED = "not calibrated"
NOT_CAL_FAILS = "first fail at the largest S (not calibrated)"
NULL_TEXT = {
    "decoys": "decoy columns (bscan.py: a twin, a shadow or none per key and draw) fitted beside the real ones on "
              "the real y; a draw's false finds: the decoy units passing / the decoy units judged x the real units "
              "judged",
    "signflip": "the log flip: each pair's residual in the real fit with its own log left out (bfit.py's "
                "real_resid_loo_log) x one random sign per log; a draw's false finds: the units passing",
    "signflip2": "the player flip: each pair's residual in the real fit with its own player left out (bfit.py's "
                 "real_resid_loo_player) x one random sign per player; a draw's false finds: the units passing"}


def table(df):
    """The fit's rows of part "all", each with its halves' beta and eff_n (NaN where not fitted)."""
    a = df[df.part == "all"].drop(columns="part").set_index(["stratum", "unit"])
    for h in ("h0", "h1"):
        x = df[df.part == h].set_index(["stratum", "unit"])[["beta", "eff_n"]]
        a = a.join(x.rename(columns={"beta": f"beta_{h}", "eff_n": f"eff_{h}"}), how="left")
    return a.reset_index()


def label(t, ncol):
    """cat: others or own; decoy: a decoy column (dtype 0 twin, 1 shadow, 2 second shadow); effect: the real
    column it is or copies."""
    OWN = 4 * ncol
    u = t.unit.to_numpy()
    base = u % OWN
    return t.assign(cat=np.where(u >= OWN, "own", "others"), decoy=base >= ncol, effect=base % ncol,
                    dtype=np.where(base >= ncol, base // ncol - 1, -1))


def load(folder, run, k, ncol):
    """A fit's table (bfit.py's _fit/<run>.csv, or _fit/<run>_<k>.csv for draw k of a null), labelled and with
    judged (brule.judged). Real or null, every table is read as it is and held to the same thresholds."""
    tag = run if k is None else f"{run}_{k}"
    p = os.path.join(folder, "_fit", f"{tag}.csv")
    if not os.path.exists(p):
        raise SystemExit(f"missing fit {tag}")
    t = label(table(pd.read_csv(p)), ncol)
    t["judged"] = brule.judged(t)
    return t


def passing_units(t, s):
    """Rows passing at size s. Only judged rows can pass or serve as siblings, so the check runs on those."""
    j = t[t.judged].reset_index(drop=True)
    if not len(j):
        return j
    c = brule.checks(j, s, SIB_PAIRS)
    return j[c[list(brule.CONDS)].all(axis=1)]


def judged_units(t, cat, decoy):
    x = t[t.judged & (t.cat == cat) & (t.decoy == decoy)]
    return int(x.unit.nunique())


def false_finds(t, s, null, real_judged, jd=None):
    """A draw's false finds by category, in one reading, at size s. real_judged: cat -> the real units judged in
    the real fit. A flip: the units passing. Decoys (jd: cat -> the decoy units judged in the draw): the decoy
    units passing over jd, times real_judged; 0 where real_judged is 0 (no real unit can pass); NaN where jd is
    0 and real_judged is not (no rate: the draw is left out of its reading's mean)."""
    p = passing_units(t, s)
    out = {}
    for cat in CATS:
        if null != "decoys":
            out[cat] = float(p[p.cat == cat].unit.nunique())
        elif not real_judged[cat]:
            out[cat] = 0.0
        elif not jd[cat]:
            out[cat] = math.nan
        else:
            out[cat] = int(p[(p.cat == cat) & p.decoy].unit.nunique()) / jd[cat] * real_judged[cat]
    return out


def figure(per_reading, readings, null, cat, s, ks):
    """A null's false finds per draw in a category at size s, over the draws ks: in each reading the mean over
    the draws with a value (NaN, a decoy draw with no rate, is left out), summed over the readings; NaN where a
    reading has no draw with a value (or ks is empty). Where the readings keep as many draws each, it is taken
    as one exact sum over one division: the mean over the draws of their sums over the readings, exact for
    counts."""
    vals = []
    for b in readings:
        v = [x for x in (per_reading[(b, null, cat, s, k)] for k in ks) if not math.isnan(x)]
        if not v:
            return math.nan
        vals.append(v)
    if len({len(v) for v in vals}) == 1:
        return math.fsum(x for v in vals for x in v) / len(vals[0])
    return math.fsum(math.fsum(v) / len(v) for v in vals)


def choose(fig, draws, cat):
    """The smallest S of brule.S_GRID at which every null's figure over its draws, fig(null, cat, S,
    draws[null]), is MAX_FALSE or less; None if there is none (a NaN figure never is)."""
    for s in brule.S_GRID:
        if all(fig(null, cat, s, draws[null]) <= MAX_FALSE for null in NULLS):
            return s
    return None


def t_quantile(x):
    """Per row of x: q = t_0.975(df), the quantile its interval was built with (bfit.py: beta -+ q se), read
    back from the interval as (hi - lo) / (2 se), within about 1e-12 of bipm.t_ppf(0.975, df); bipm.t_ppf
    itself where that is not a positive number (se 0 or missing), NaN where df is not positive either."""
    with np.errstate(divide="ignore", invalid="ignore"):
        q = np.array((x.hi - x.lo) / (2 * x.se), dtype=np.float64)       # a copy: pandas' own may be read-only
    df = x.df.to_numpy(dtype=np.float64)
    for i in np.flatnonzero(~(q > 0) | ~np.isfinite(q)):
        q[i] = bipm.t_ppf(0.975, float(df[i])) if df[i] > 0 else math.nan
    return q


def coverage(t):
    """One flip draw's part of the null coverage check: of its judged rows off an atom (|beta| > ATOM), how
    many there are, how many have |beta| / se over Z, how many have a t interval excluding 0, the sum over
    them of 2(1 - Phi(q)) (q: t_quantile()), each row's chance of excluding 0 if beta / se were standard
    normal, and, by band of LOG_BANDS (min(eff_logs, logs) in [lower, upper)), the rows and those over Z."""
    x = t[t.judged & (t.beta.abs() > ATOM)]
    with np.errstate(divide="ignore", invalid="ignore"):
        z = (x.beta.abs() / x.se).to_numpy(dtype=np.float64)
    g = np.minimum(x.eff_logs.to_numpy(dtype=np.float64), x.logs.to_numpy(dtype=np.float64))
    bands = {}
    for name, lo, hi in LOG_BANDS:
        b = (g >= lo) & (g < hi)
        bands[name] = {"rows": int(b.sum()), "z": int((b & (z > Z)).sum())}
    return {"rows": int(len(x)), "z": int((z > Z).sum()), "t": int(((x.lo > 0) | (x.hi < 0)).sum()),
            "expected": math.fsum(math.erfc(v / math.sqrt(2.0)) for v in t_quantile(x)), "bands": bands}


def coverage_report(cov):
    """One flip's null coverage check from its draws' coverage(): "rows", the judged rows off an atom pooled
    over the draws; over them, "z 1.96", the share with |beta| / se over Z (the check: COVER_BAND), "t
    interval", the share whose interval excludes 0, and "t expected", the mean of 2(1 - Phi(q)); "z 1.96 by
    draw" and "t interval by draw", each draw's shares (None for a draw with no row); "z 1.96 by effective
    logs", per band of LOG_BANDS ("5-8", "8-12", "12-20", "20+": min(eff_logs, logs), lower bound inclusive),
    the rows pooled over the draws ("rows") and their share over Z ("z 1.96"; None for a band with no row)."""
    n = sum(c["rows"] for c in cov)
    by_logs = {}
    for name, _lo, _hi in LOG_BANDS:
        r = sum(c["bands"][name]["rows"] for c in cov)
        by_logs[name] = {"rows": r, "z 1.96": sum(c["bands"][name]["z"] for c in cov) / r if r else None}
    return {"rows": n,
            "z 1.96": sum(c["z"] for c in cov) / n if n else None,
            "t interval": sum(c["t"] for c in cov) / n if n else None,
            "t expected": math.fsum(c["expected"] for c in cov) / n if n else None,
            "z 1.96 by draw": [c["z"] / c["rows"] if c["rows"] else None for c in cov],
            "t interval by draw": [c["t"] / c["rows"] if c["rows"] else None for c in cov],
            "z 1.96 by effective logs": by_logs}


def h_report(folder, null, ks):
    """A null's "h_over_real" in one reading, over its draws ks: from each draw's info json
    (_fit/<null>_<k>_info.json, bfit.py's), every "all" fit's kernel half-width over the real fit's in the same
    stratum ("jobs": "<stratum>|all": "h_over_real"; none where either fit has no half-width: a stratum it did
    not fit, for too few pairs or no column). Returns {"class": {class stratum: {"min", "median", "max"} over the
    draws}, "typed": the quantiles H_QUANTILES ("0", "0.1", "0.5", "0.9", "1") over every (typed stratum, draw)
    (None where there is none), "draws": the draws that gave a ratio}, or None where no draw gave one (no info
    json, or none with a ratio)."""
    cls, typed, n = {}, [], 0
    for k in ks:
        p = os.path.join(folder, "_fit", f"{null}_{k}_info.json")
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as fh:
            jobs = json.load(fh).get("jobs", {})
        got = False
        for key, v in sorted(jobs.items()):
            stratum, _, part = key.rpartition("|")
            r = v.get("h_over_real")
            if part != "all" or not isinstance(r, (int, float)) or not math.isfinite(r):
                continue
            got = True
            if stratum in CLASSES:
                cls.setdefault(stratum, []).append(float(r))
            else:
                typed.append(float(r))
        if got:
            n += 1
    if not n:
        return None
    return {"class": {s: {"min": min(v), "median": float(np.median(v)), "max": max(v)} for s, v in cls.items()},
            "typed": {f"{q:g}": float(np.quantile(typed, q)) for q in H_QUANTILES} if typed else None,
            "draws": n}


def coverage_text(c):
    """A flip's null coverage check on the console (shares and the row count; no effect is named)."""
    if not c["rows"]:
        return "no judged rows"
    lo, hi = COVER_BAND
    pct = lambda v: "-" if v is None or not math.isfinite(v) else "%.2f%%" % (100 * v)  # noqa: E731
    where = "in" if lo <= c["z 1.96"] <= hi else "OUTSIDE"
    return "z 1.96 %s of %d rows (%s %g%% to %g%%), t interval %s (expected %s)" % (
        pct(c["z 1.96"]), c["rows"], where, 100 * lo, 100 * hi, pct(c["t interval"]), pct(c["t expected"]))


def first_fail(t, s):
    """Per (category, effect): the furthest row (most conditions passed in order, brule.first_fail's rank;
    then most pairs) and the first condition it fails at size s, brule.first_fail_label's ("passes" if
    none)."""
    t = t.reset_index(drop=True)
    c = brule.checks(t, s, SIB_PAIRS)
    t = t.assign(_upto=brule.first_fail(c), first_fail=brule.first_fail_label(c))
    best = t.sort_values(["_upto", "n", "stratum"], ascending=[False, False, True], kind="stable")
    return best.drop_duplicates(["cat", "effect"])


def row_out(r, cols):
    """A row for the json: its effect and stratum, the factor exp(beta) and interval, the counts the rule reads
    (n, eff_n, vif, df, the distinct logs and players and their information-weighted counts, n_h) and the
    halves' factors (null where not fitted). A number not computed, or past a float's range (an unjudged row's
    exp of a huge beta or bound), is null."""
    side, key = cols[int(r.effect)]
    num = lambda v: None if pd.isna(v) else float(v)  # noqa: E731
    cnt = lambda v: None if pd.isna(v) else int(v)  # noqa: E731
    with np.errstate(over="ignore"):
        o = {"cat": r.cat, "effect": int(r.effect), "side": side, "key": key, "stratum": r.stratum,
             "unit": int(r.unit), "factor": float(np.exp(r.beta)), "lo": num(np.exp(r.lo)), "hi": num(np.exp(r.hi)),
             "n": int(r.n), "eff_n": float(r.eff_n), "vif": num(r.vif), "df": num(r.df), "logs": cnt(r.logs),
             "players": cnt(r.players), "eff_logs": num(r.eff_logs), "eff_players": num(r.eff_players),
             "n_h": num(r.n_h)}
        for h in ("h0", "h1"):
            b = getattr(r, f"beta_{h}")
            o[f"factor_{h}"] = None if pd.isna(b) else float(np.exp(b))
    return o


def fail_rows(t, s, cols):
    """first_fail(t, s) as json rows (row_out() with first_fail), by category and effect."""
    out = [dict(row_out(r, cols), first_fail=r.first_fail) for r in first_fail(t, s).itertuples()]
    return sorted(out, key=lambda r: (r["cat"], r["effect"]))


def clean(x):
    """Rounded numbers (6 significant figures) for a deterministic file."""
    if isinstance(x, float):
        return float(f"{x:.6g}") if np.isfinite(x) else None
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.floating,)):
        return clean(float(x))
    if isinstance(x, (np.integer,)):
        return int(x)
    return x


def reading_names(folders):
    """Each folder's reading name, os.path.basename(os.path.normpath(folder)) (a trailing separator ignored).
    Refused (SystemExit) when two folders have the same name or one has no name of its own ("", ".", "..")."""
    names = [os.path.basename(os.path.normpath(f)) for f in folders]
    if len(set(names)) < len(names) or any(n in ("", ".", "..") for n in names):
        raise SystemExit("bpass.py: one folder per reading, each with its own name (folders given: %d; distinct "
                         "names among them: %d)" % (len(names), len(set(names) - {"", ".", ".."})))
    return names


def main():
    folders = [os.path.normpath(f) for f in sys.argv[1:]]
    if not folders:
        raise SystemExit(__doc__)
    names = reading_names(folders)
    name = dict(zip(folders, names))
    cols, ncols, KD = {}, {}, None
    for f in folders:
        with open(os.path.join(f, "_all", "meta.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        cols[f], ncols[f] = m["columns"], len(m["columns"])
        KD = m["decoys"] if KD is None else min(KD, m["decoys"])
    readings = names
    draws = {"decoys": list(range(KD)), "signflip": list(range(KS)), "signflip2": list(range(KS))}
    real = {f: load(f, "real", None, ncols[f]) for f in folders}
    real_judged = {f: {cat: judged_units(real[f], cat, False) for cat in CATS} for f in folders}
    per_reading, jd = {}, {}
    cov = {f: {null: [] for null in FLIPS} for f in folders}
    effratio = {f: [] for f in folders}
    for f in folders:
        b = name[f]
        for null in NULLS:
            for k in draws[null]:
                t = load(f, null, k, ncols[f])
                jk = None
                if null == "decoys":        # the decoy draws alone: their judged decoys and the eff_n ratio
                    jk = {cat: judged_units(t, cat, True) for cat in CATS}
                    for cat in CATS:
                        jd[(b, cat, k)] = jk[cat]
                    r = t[~t.decoy].merge(real[f][real[f].judged][["stratum", "unit", "eff_n"]],
                                          on=["stratum", "unit"], suffixes=("", "_real"))
                    effratio[f].append(float(np.median(r.eff_n / r.eff_n_real)) if len(r) else None)
                elif null in FLIPS:         # the flip draws alone: the null coverage check
                    cov[f][null].append(coverage(t))
                for s in brule.S_GRID:
                    ff = false_finds(t, s, null, real_judged[f], jk)
                    for cat in CATS:
                        per_reading[(b, null, cat, s, k)] = ff[cat]

    def fig(null, cat, s, ks):
        return figure(per_reading, readings, null, cat, s, ks)

    chosen = {cat: choose(fig, draws, cat) for cat in CATS}
    calibrated = {cat: chosen[cat] is not None for cat in CATS}
    even = {null: [k for k in d if k % 2 == 0] for null, d in draws.items()}
    odd = {null: [k for k in d if k % 2 == 1] for null, d in draws.items()}
    cross = {}
    for cat in CATS:
        for nm, a, bb in (("even->odd", even, odd), ("odd->even", odd, even)):
            s = choose(fig, a, cat)
            cross[f"{cat} {nm}"] = {"S": s, "false finds": None if s is None else {
                null: fig(null, cat, s, bb[null]) for null in NULLS}}
    grid = [{"cat": cat, "S": s, "null": null,
             "draws": [math.fsum(per_reading[(b, null, cat, s, k)] for b in readings) for k in draws[null]],
             "mean": fig(null, cat, s, draws[null])}
            for cat in CATS for s in brule.S_GRID for null in NULLS]
    for cat in CATS:
        s = chosen[cat]
        at = s if calibrated[cat] else brule.S_GRID[-1]
        means = {null: round(fig(null, cat, at, draws[null]), 4) for null in NULLS}
        cf = {k: v["S"] for k, v in cross.items() if k.startswith(cat + " ")}
        nofig = [null for null in NULLS if math.isnan(means[null])]
        if calibrated[cat]:
            print(cat, "S", s, "| mean false finds per draw at S:", means, "| cross-fit S:", cf)
        else:
            why = (f"no figure for {', '.join(nofig)}: a reading with no draw that has a value" if nofig else
                   f"no grid value brings every null's mean false finds per draw to {MAX_FALSE} or less")
            print(cat, f"S: not calibrated ({why}) | at", at, ":", means, "| cross-fit S:", cf)
    found, every, no_change = {}, {}, {}
    summary = {}
    for f in folders:
        b = name[f]
        rl = real[f][~real[f].decoy]
        rows, fails, diag = [], [], {}
        for cat in CATS:
            t = rl[rl.cat == cat]
            s = chosen[cat]
            if s is None:       # not calibrated: no rows; its first fails at the largest S, a diagnostic
                diag[cat] = fail_rows(t, brule.S_GRID[-1], cols[f])
                continue
            rows += [row_out(r, cols[f]) for r in passing_units(t, s).itertuples()]
            fails += fail_rows(t, s, cols[f])
        rows.sort(key=lambda r: (r["cat"], r["effect"], r["stratum"]))
        fails.sort(key=lambda r: (r["cat"], r["effect"]))
        got = {(r["cat"], r["effect"]) for r in rows}
        cl = rl[rl.judged & rl.stratum.isin(list(CLASSES))]
        judged = {(cat, int(e)) for cat, e in zip(cl.cat, cl.effect)}
        found[b], every[b] = rows, fails
        no_change[b] = [x for x in fails if (x["cat"], x["effect"]) in judged and (x["cat"], x["effect"]) not in got]
        hr = {null: h_report(f, null, draws[null]) for null in NULLS}       # the null draws' info json
        summary[b] = {
            "found": {cat: len({r["effect"] for r in rows if r["cat"] == cat}) if calibrated[cat] else NOT_CALIBRATED
                      for cat in CATS},
            "no hit-size change shown": {cat: sum(1 for x in no_change[b] if x["cat"] == cat) if calibrated[cat]
                                         else NOT_CALIBRATED for cat in CATS},
            "real units judged": real_judged[f],
            "null coverage": coverage_report(cov[f]["signflip"]),
            "null coverage (player flip)": coverage_report(cov[f]["signflip2"]),
            "decoy draws without judged decoys": {cat: sum(1 for k in draws["decoys"] if not jd[(b, cat, k)])
                                                  for cat in CATS},
            "judged decoys by draw": {cat: [jd[(b, cat, k)] for k in draws["decoys"]] for cat in CATS},
            "real eff_n in decoy fits / real fit (median)": effratio[f],
            "h_over_real": {null: v for null, v in hr.items() if v is not None}}
        if diag:
            summary[b][NOT_CAL_FAILS] = diag
        print(b, "found:", summary[b]["found"], "no hit-size change shown:", summary[b]["no hit-size change shown"],
              "| null coverage, log flip:", coverage_text(summary[b]["null coverage"]),
              "| player flip:", coverage_text(summary[b]["null coverage (player flip)"]),
              "| decoy draws without judged decoys:", summary[b]["decoy draws without judged decoys"],
              *(("| first fails at the largest S (not calibrated):", {c: len(v) for c, v in diag.items()})
                if diag else ()))
    out = os.path.join(os.path.dirname(os.path.abspath(folders[0])), "pass_" + "_".join(names) + ".json")
    nulls = {null: {"draws": len(draws[null]), "what": NULL_TEXT[null], "thresholds": "as the real fit's"}
             for null in NULLS}
    doc = {"rule": {"N_MIN": brule.N_MIN, "VIF_MAX": brule.VIF_MAX, "L_MIN": brule.L_MIN, "H_MIN": brule.H_MIN,
                    "NH_MIN": brule.NH_MIN, "HALF_MIN": brule.HALF_MIN, "S_GRID": brule.S_GRID,
                    "MAX_FALSE": MAX_FALSE, "KD": KD, "KS": KS},
           "S": chosen, "calibrated": calibrated, "nulls": nulls, "cross_fit": cross, "grid": grid,
           "per_reading": [{"reading": b, "null": null, "cat": cat, "S": s, "draw": k, "false finds": v}
                           for (b, null, cat, s, k), v in sorted(per_reading.items())],
           "summary": summary, "found": found, "every": every, "no_change": no_change}
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(clean(doc), fh, indent=1, sort_keys=True)
    print("wrote", os.path.basename(out))


if __name__ == "__main__":
    main()
