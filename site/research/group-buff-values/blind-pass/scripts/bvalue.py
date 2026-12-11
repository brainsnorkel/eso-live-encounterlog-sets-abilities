"""Value every effect the blind pass found (issue #344, method v3), the paper's way (uplift.py and
brought.py), with the blind factors.

Factors. For a found effect's column (others: the change made by another unit; own: by the hitter) and a hit
of class c (normal or critical, direct or tick) and damage type t, the source row is
  the typed stratum (c, t), when its row is judged (brule.judged): clear of 1 (brule.clear) or no claim;
  else the class stratum c, when its row is judged and clear of 1;
  else none (no claim).
A source row's factor for a size of fight (large: 5 or more players; small: 1 to 4, solo with small) is the
median, over the row's pairs from fights of that size, of the pooled fit's partial residuals
z = sign * residual + beta (the pair's residual in the stratum's "all" fit, bfit.py, with the column's own
term put back): the size's own factor, every other effect held where the pooled fit put it. For an effect
found to do the same job as others (bjob.py; its Bs are those of the category it is valued in, as bfollow.py's
value items take them), only the row's pairs on which none of its Bs stood at either hit enter, in every
source stratum: each B not standing at the earlier hit (its bit in the state scan, bstate.py's st_m0 /
st_m1, as bjob.py reads it) and no column of B's bundle a difference or uncertain in the pair (as bjob.py's
changed_or_uncertain). That is the damage it is valued on (below), where its factor is the one with none of
its Bs; over all its pairs the factor would be pulled toward 1 by the pairs on which a B stood. A factor
row's basis says which: "without its same-job Bs" or "all pairs". A size factor counts when those pairs
number N_MIN or more, from L_MIN or more effective logs and H_MIN or more effective players (pair counts),
and their median is on the pooled row's side; else it is NA: no claim for that size.
The class row stands in for a typed row too thin to measure at a size, as it does for one too thin to judge
pooled: where a typed source row's size factor is NA for want of pairs (fewer than N_MIN of that size, or too
few effective logs or players among them, on its basis), the class row's factor for that size on the same
basis is used, if the class row is a source for its class (judged and clear of 1) and that factor counts;
else no claim. The typed row's record stays as measured and names the stand-in ("stand_in": the class
stratum; null where none). A typed size factor with enough pairs whose median is not on its pooled row's side
(on the other side of 1, or at 1) is measured, not thin: it stays NA, no claim, as a judged typed row not clear
of 1 is no claim.

Factor intervals. A size factor's 90% and 95% intervals are percentiles of BOOT bootstrap draws of its median
of z, resampling logs (wmed_boot), calibrated. The log bootstrap holds every other coefficient and the drift
where the pooled fit put them, so its draws spread less than the estimate's own error, which the pass rule's
cluster sandwich (bfit.py) carries: the review measured the sandwich se at a median 1.54 times the bootstrap
sd of the same row's median of z even at VIF <= 1.1, where the columns barely overlap (1.60 at VIF 1.5 to 3,
3.75 above 3; the judged "others" class rows of the smoke fit, before the small-cluster factor), and put part
of the gap down to the pairs the fit leaves at residual 0 (z = beta exactly), which hold a resampled median
in place. So each source row's pooled pairs (all its pairs: every size, whatever the basis) are resampled the
same way, k = the row's se (real.csv, log scale: the pass rule's, the cluster sandwich's times
bipm.cluster_factor) / the sd of those draws, and every size's draws of the row are spread about their median
by max(1, k) (calibrate) before their percentiles are taken: widened where k > 1, never narrowed. This takes
the share of the error the bootstrap misses to be the same on a size's pairs as on all the row's pairs. k
matches the draws' sd to the se, not to the t(df) quantile the pass rule's interval is built with: where a
row's df is small or its draws are peaked, a size interval stays narrower than the pass rule's interval of the
same se. Round 2's valuation check measured this on both readings of run 1's dev fits and finds, made before
the fix rounds (so before round 2's nulls and the small-cluster factor), with round 2's calibration: over the
411 source rows with a size interval and k over 1 (262 of dev_name, 149 of dev_id), the calibrated pooled
draws' 95% width was a median 0.97 of the width of the pass rule's interval, a tenth of them under 0.84.
Where the pooled draws do not vary, or the se is not finite, k is NaN (null) and the draws stay as drawn. A
row's draws (pooled first, then large, then small) come from its own stream, row_rng("value <reading>",
stratum, unit), so a row's interval never depends on which rows were drawn before it. Each factor row carries
its k; the value json, k's quantiles (0, 0.1, 0.5, 0.9, 1) over the factor rows that have one, their count, how
many are over 1 and how many have none, over both readings and by reading.

Value. Boss hits only (players' and pets', as the paper's scan counts them: bscan.py follow mode), in fights
whose boss hits span MIN_DUR or more; a fight's size picks its factors. An "others" find counts the damage of
hits on which it stood (any copy, as the paper); an "own" find only that on which the hitter's own copy stood;
a pet's hit counts for its owner. An effect found to do the same job as others (bjob.py) counts only the
damage on which it stood and none of those did (bfollow.py's value items). The damage it added on a hit is
value * (1 - 1/F), F the factor for the hit's class, type and fight size; damage with no factor (NA) is not
claimed and adds nothing. Per context:
  realized         added / (damage - added), over all the context's boss damage
  brought          the fights where it stood on BROUGHT (5%) or more of the boss damage
  returned         added / (damage - added) over the fights where it was brought
  claimed          the share of the damage it stood on that has a factor
  claimed_brought  the same over the fights where it was brought
  partly_claimed   0 < claimed_brought < 1 (false where it was not brought)
with 95% intervals from resampling logs (BOOT times), where 5 or more logs have damage (returned: 5 or more
logs among the fights where it was brought). These intervals hold the factors fixed at their point values:
they carry how the damage spreads over logs, not the factors' own error (their intervals, above). A value
row's draws come from its own stream, row_rng("value <reading>", context, unit).
NA (null), never 0, where no factor claims the damage, with the reason in realized_na and returned_na (null
where there is a number): "no judged factor of this size" where it stood (returned: in the fights where it
was brought) and none of that damage has a factor; "not brought" (returned only) where it was brought in no
fight. An effect that never stood in a context added nothing there: realized 0, returned NA "not brought".
Unclaimed damage adds nothing, so in a partly claimed context (0 < claimed < 1 for realized, partly_claimed
for returned) realized and returned are lower bounds, in size, of what the effect added there, for an effect
that acts the same way on the unclaimed damage: nearer 0 than its whole value, by about the unclaimed share
where that damage's factors are like the claimed damage's. A same-job find is the most exposed: its pairs
without its Bs are fewer, and from fewer logs, than all its pairs, so more of its size factors are NA (the
class row's stand-in, above, fills some) and more of its damage is unclaimed. An effect found in both columns
is valued at its "others" factors.
A category whose S is null (not calibrated, bpass.py) has no finds: should the pass json list rows of it, they
are skipped, as bjob.py and bfollow.py skip them. Nothing is valued from them (an effect also found in the
other category is valued there), and the console gives their count.

Kind (issue #344's four). An "own" find whose label (below) is "own" is of kind "own", on either side: another
player's copy was measured doing nothing. Every other find's kind is by who put it on (kind_of: GAINED lines
in combat, bdata.py's "who", and the side; each row keeps it as kind_by_who):
  own                          on the hitter, mostly by the hitter (or the hitter's pet)
  from another player          on the hitter, mostly by another player, a pet of another or a companion
  put on the enemy by players  on the enemy, mostly by a player, a pet or a companion
  the enemy's own              on the enemy by itself or another monster, or on the hitter by a monster (a
                               monster's summon included)
A companion is caster kind 5 only where the log marks it so, the logging player's own; another member's counts
as its owner's pet (bscan.py), so what it puts on its owner counts as the owner's own; until its owner is given
it is caster kind 2 (a monster), so what it puts on until then counts as the enemy's own.
An "own" find's label, by its "others" column in the stratum of its strongest passing row (the most eff_n):
"own" (that column judged, its interval inside (1 / (1 + S/2), 1 + S/2) with S the "others" category's, the
category of the column judged: another's copy does nothing), "others inconclusive" (judged, and not inside, or
no "others" S was chosen) or "others not measured" (not judged).

BLAS threads: 1 unless OPENBLAS_NUM_THREADS, OMP_NUM_THREADS or MKL_NUM_THREADS is set (set before numpy loads).

Usage: bvalue.py <folder> [<folder> ...]
A reading is named by its folder's name, os.path.basename(os.path.normpath(folder)) (a trailing separator is
ignored), as bpass.py names it; its rows' streams are row_rng("value <reading>", ...).
Reads, beside the folders: pass_<names>.json (bpass.py) and job_<names>.json (bjob.py). In each folder:
  the scan's pairs, as bfit.Data reads them: _all/meta.json, _all/bundles.json and the arrays _all/lr, kind,
    dtype, log, gap, pl, fight, z_pair, z_col, z_sg, z_own, u_pair and u_col .npy (and d_pair, d_col, d_sg,
    d_own, d_draw and d_type .npy where the scan made decoys)
  the real fit (bfit.py real): _fit/real.csv, _fit/drop.npy, _fit/real_resid_class.npy, _fit/real_resid_typed.npy
  the state scan (bstate.py state): _all/st_keys.json, _all/st_m0.npy, _all/st_m1.npy (read where a find has
    same-job Bs)
  the value scan (bfollow.py value, its follow scan, bstate.py value): _all/value_keys.json, _all/v_tot.npy,
    _all/v_on.npy, _all/v_span.npy, _all/v_cond.npy
Before any work it checks that each value scan was made from these pass and job json: each reading's
_all/value_keys.json must carry as "pass_sha256" and "job_sha256" the SHA-256s of the pass and job json's bytes
read here (bfollow.py value wrote the hashes into the follow json, brun.py kept them in the follow scan's
_logs.json, bstate.py value copied them). Else it refuses: a plain message naming each reading that fails
(bstate.link_faults), exit status 1, nothing written. An absent or null hash fails too, so a value_keys.json
made before the follow scans carried the hashes is refused, and the message says so.
Writes value_<names>.json beside the folders (sorted keys, rounded numbers, LF line ends), with pass_sha256 and
job_sha256: the SHA-256 (hex) of the bytes of the pass json and of the job json as read here, the files this
one was made from (both are always read, so neither is null).
"""
import hashlib
import json
import math
import os
import sys

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import bfit  # noqa: E402
import brule  # noqa: E402
import bstate  # noqa: E402
from bpass import clean, label, table  # noqa: E402

MIN_DUR = 30.0
BROUGHT = 0.05
BOOT = 2000
CHUNK = 100
CTX = {"12 vet trial": "large", "12 normal trial": "large", "2-4 vet": "small", "2-4 normal": "small",
       "solo instance": "small"}
KINDS = ("own", "from another player", "put on the enemy by players", "the enemy's own", "unknown")
WHO = ("self", "player", "monster", "unknown", "pet of another", "companion")
ALL_PAIRS = "all pairs"
WITHOUT_BS = "without its same-job Bs"
NO_FACTOR = "no judged factor of this size"
NOT_BROUGHT = "not brought"
K_QUANTILES = (0, 0.1, 0.5, 0.9, 1)


def kind_of(side, who):
    """The kind by who put it on. who: GAINED lines by caster kind (0 self or the target's own pet, 1 player,
    2 monster (a monster's summon too), 3 unknown, 4 another unit's pet (its owner a player or a companion, or
    not held), 5 companion: the logging player's own; another member's is a pet, bscan.py). A find's kind is
    find_kind's."""
    who = list(who or []) + [0] * (6 - len(who or []))
    tot = sum(who)
    if not tot:
        return "unknown", {}
    shares = {WHO[i]: who[i] / tot for i in range(6)}
    self_, player, monster, unknown, pet, comp = who
    if side == 0:
        cand = ((self_, "own"), (player + pet + comp, "from another player"), (monster, "the enemy's own"),
                (unknown, "unknown"))
    else:
        cand = ((player + pet + comp, "put on the enemy by players"), (self_ + monster, "the enemy's own"),
                (unknown, "unknown"))
    return max(cand, key=lambda x: (x[0], -KINDS.index(x[1])))[1], shares


def find_kind(cat, side, who, own_label):
    """A find's kind: "own" for an "own" find labelled "own" (another's copy does nothing), on either side; else
    its kind by who put it on (kind_of). Returns (kind, kind by who, shares)."""
    by_who, shares = kind_of(side, who)
    return ("own" if cat == "own" and own_label == "own" else by_who), by_who, shares


def own_label_of(real, rows, e, S):
    """An "own" find's label: its "others" column (unit e) in the stratum of its strongest passing row (rows: its
    rows of the pass's list), judged against the "others" category's S."""
    best = max(rows, key=lambda r: (r["eff_n"], r["stratum"]))
    o = real[(real.stratum == best["stratum"]) & (real.unit == e)]
    if not (len(o) and bool(o.judged.iloc[0])):
        return "others not measured"
    s_o = S.get("others")
    if s_o is None:
        return "others inconclusive"
    band = math.log1p(s_o / 2)
    return "own" if (-band < o.lo.iloc[0]) and (o.hi.iloc[0] < band) else "others inconclusive"


def wmed_boot(z, lg, rng, nboot=BOOT):
    """The median of z and its bootstrap draws, resampling the logs lg (counts per log, multinomial)."""
    o = np.argsort(z, kind="stable")
    zs = z[o]
    ul, inv = np.unique(lg[o], return_inverse=True)
    L = len(ul)
    out = np.empty(nboot)
    for a in range(0, nboot, CHUNK):
        b = min(nboot, a + CHUNK)
        cnt = rng.multinomial(L, np.full(L, 1.0 / L), size=b - a).astype(np.float64)
        cs = np.cumsum(cnt[:, inv], axis=1)
        out[a:b] = zs[(cs >= cs[:, -1:] / 2.0).argmax(axis=1)]
    return float(np.median(z)), out


def row_rng(tag, stratum, unit):
    """A row's own random stream: a numpy Generator seeded from the manifest's SHA-256 (bfit.seed_of, from the
    reading bfit._DATA holds), the tag, the stratum (or context) and the unit, so that a row's draws never
    depend on which rows were drawn before it."""
    return np.random.default_rng(bfit.seed_of(tag, stratum, int(unit)))


def _k(pooled_draws, se):
    """se / sd(pooled_draws) (ddof 1); NaN where that sd is 0 or not finite, or se is not finite. Draws that are
    all equal have sd 0 (numpy's sd of equal floats can come out at about 1e-17, not 0)."""
    p = np.asarray(pooled_draws, dtype=np.float64)
    sd = (0.0 if np.ptp(p) == 0 else float(np.std(p, ddof=1))) if p.size > 1 else math.nan
    se = math.nan if se is None else float(se)
    k = se / sd if (math.isfinite(sd) and sd > 0 and math.isfinite(se)) else math.nan
    return k if math.isfinite(k) else math.nan


def calibrate(draws, pooled_draws, se):
    """A size's bootstrap draws (wmed_boot) calibrated to its row's se (real.csv's, the pass rule's: the cluster
    sandwich's times bipm.cluster_factor): k = se / sd(pooled_draws) (sd with ddof 1; pooled_draws: the same
    bootstrap of the median of z over all the row's pairs), and the draws spread about their median by
    max(1, k): median(draws) + max(1, k) * (draws - median(draws)). Returns (scaled draws, k); where that sd is
    0 (pooled draws all equal) or not finite, or se is not finite, k is NaN and the draws are returned as they
    are, as they are where k <= 1."""
    draws = np.asarray(draws, dtype=np.float64)
    k = _k(pooled_draws, se)
    if not k > 1:
        return draws, k
    m = float(np.median(draws))
    return m + k * (draws - m), k


def k_summary(ks):
    """k over factor rows: the count of rows with a k, their quantiles (K_QUANTILES; null where none), and the
    counts over 1 (their size intervals widened, where a size has one) and without a k (draws not scaled)."""
    v = np.array([x for x in ks if x is not None and math.isfinite(x)], dtype=np.float64)
    return {"count": int(v.size), "count over 1": int((v > 1).sum()), "count without k": len(ks) - int(v.size),
            "quantiles": {f"{q:g}": float(np.quantile(v, q)) for q in K_QUANTILES} if v.size else None}


def eff_count(groups):
    _, c = np.unique(groups, return_counts=True)
    return float(c.sum() ** 2 / (c.astype(np.float64) ** 2).sum()) if len(c) else 0.0


def changed_or_uncertain(data, cB):
    """Per pair: a column of B's bundle (either copy, another's or the hitter's) is a difference or uncertain in
    it (as bjob.changed_or_uncertain)."""
    members = np.flatnonzero(data.unit == cB)
    v = np.zeros(len(data.lr), bool)
    for pa, ca in ((data.z_pair, data.z_col), (data.u_pair, data.u_col)):
        ca = np.asarray(ca)
        v[np.asarray(pa)[np.isin(ca, members)]] = True
    return v


def none_of_bs(data, folder, bs_of):
    """unit -> per pair (all the reading's pairs): none of the unit's same-job Bs (bs_of: unit -> B effects)
    stood at either hit: each B not standing at the earlier hit (the state scan's bit, as bjob.job reads it)
    and not changed or uncertain in the pair."""
    if not bs_of:
        return {}
    a = os.path.join(folder, "_all")
    with open(os.path.join(a, "st_keys.json"), encoding="utf-8") as fh:
        st = json.load(fh)
    m = (np.load(os.path.join(a, "st_m0.npy"), mmap_mode="r"), np.load(os.path.join(a, "st_m1.npy"), mmap_mode="r"))
    if len(m[0]) != len(data.lr) or len(m[1]) != len(data.lr):
        raise SystemExit("the state scan's pairs are not the reading's")
    cols = data.meta["columns"]
    absent, out = {}, {}
    for u in sorted(bs_of):
        ok = np.ones(len(data.lr), bool)
        for cB in sorted(bs_of[u]):
            if cB not in absent:
                side, key = cols[cB]
                keys = st["keys"][str(side)]
                if key not in keys:
                    raise SystemExit(f"a same-job B the state scan did not follow: {cB}")
                w, b = divmod(keys.index(key), 64)
                stood = ((np.asarray(m[side][:, w]) >> np.uint64(b)) & np.uint64(1)).astype(bool)
                absent[cB] = ~stood & ~changed_or_uncertain(data, cB)
            ok &= absent[cB]
        out[u] = ok
    return out


def size_factors(data, drop, real, units, tag, keep_of=None):
    """For every source row of every unit: (stratum, unit) -> {"large": factor record, "small": factor record,
    "k": k}. keep_of: unit -> per pair (all the reading's pairs), the pairs its factors may use (none_of_bs); a
    unit not in it uses all its pairs. A row's draws come from row_rng(tag, stratum, unit): first the pooled
    draws (the median of z over all the row's pairs, every size, whatever the basis), which give k with the
    row's se (calibrate), then each size's that counts, large before small, calibrated before their
    percentiles. A typed source row's record that is NA for want of pairs names its class row in "stand_in"
    where the class row is the class's source and its factor for that size counts (the module's text); else
    "stand_in" is None."""
    keep_of = keep_of or {}
    fsize = np.array([0 if f["size"] == "large" else 1 for f in data.meta["fights"]] or [1], dtype=np.int8)
    sources = {}                    # (unit, class, type 0-7, or 8 for the types no stratum fits) -> source stratum
    for u in units:
        r = real[(real.unit == u)].set_index("stratum")
        for cname, c in bfit.CLASSES.items():
            cls = cname if (cname in r.index and bool(r.loc[cname, "judged"]) and bool(r.loc[cname, "clear"])) else None
            for tname, t in bfit.TYPES.items():
                sname = f"{cname} {tname.lower()}"
                if sname in r.index and bool(r.loc[sname, "judged"]):
                    sources[(u, c, t)] = sname if bool(r.loc[sname, "clear"]) else None
                else:
                    sources[(u, c, t)] = cls
            sources[(u, c, 8)] = cls
    need = {}
    for (u, c, t), s in sources.items():
        if s is not None:
            need.setdefault(s, set()).add(u)
    out, thin = {}, {}
    for sname in sorted(need, key=list(bfit.STRATA).index):
        D = bfit.design(data, bfit.stratum_mask(data, sname, drop))
        kind = "class" if bfit.STRATA[sname][1] is None else "typed"
        resid = np.load(os.path.join(data.fitdir, f"real_resid_{kind}.npy"), mmap_mode="r")
        r_all = np.asarray(resid[D["idx"]], dtype=np.float64)
        pos = {x: j for j, x in enumerate(D["units"].tolist())}
        sz = fsize[np.asarray(data.fight)[D["idx"]]]
        for u in sorted(need[sname]):
            j = pos[u]
            a0, a1 = D["colptr"][j], D["colptr"][j + 1]
            rows, sg = D["rows"][a0:a1], D["sgn"][a0:a1]
            prow = real[(real.stratum == sname) & (real.unit == u)]
            beta, se = float(prow.beta.iloc[0]), float(prow.se.iloc[0])
            rng = row_rng(tag, sname, u)
            _, pooled = wmed_boot(sg * r_all[rows] + beta, D["log"][rows], rng)     # all the row's pairs
            if u in keep_of:
                kp = keep_of[u][D["idx"][rows]]
                rows, sg = rows[kp], sg[kp]
            z = sg * r_all[rows] + beta
            rec = {"k": _k(pooled, se)}
            for size, code in (("large", 0), ("small", 1)):
                s = sz[rows] == code
                n = int(s.sum())
                e = {"n": n, "factor": None, "lo95": None, "hi95": None, "lo90": None, "hi90": None, "judged": False,
                     "stand_in": None}
                thin[(sname, u, size)] = True
                if n:
                    lg, pl = D["log"][rows][s], D["pl"][rows][s]
                    el, ep = eff_count(lg), eff_count(pl)
                    e.update({"eff_logs": el, "eff_players": ep})
                    if n >= brule.N_MIN and el >= brule.L_MIN and ep >= brule.H_MIN:
                        thin[(sname, u, size)] = False
                        med, draws = wmed_boot(z[s], lg, rng)
                        draws, _ = calibrate(draws, pooled, se)
                        q = np.percentile(draws, [2.5, 5, 95, 97.5])
                        e.update({"median": med, "lo95": q[0], "lo90": q[1], "hi90": q[2], "hi95": q[3]})
                        if np.sign(med) == np.sign(beta) and med != 0:
                            e.update({"factor": math.exp(med), "judged": True})
                rec[size] = e
            out[(sname, u)] = rec
    for (u, c, t), s in sources.items():
        if s is None or t == 8 or bfit.STRATA[s][1] is None:
            continue                    # not a typed source row
        cls = sources[(u, c, 8)]        # the class row when it is the class's source (judged, clear), else None
        for size in ("large", "small"):
            if thin[(s, u, size)] and cls is not None and out[(cls, u)][size]["judged"]:
                out[(s, u)][size]["stand_in"] = cls
    return sources, out


def boot_ratio(per_log_added, per_log_total, rng):
    idx = np.nonzero(per_log_total > 0)[0]
    if len(idx) < 5:
        return None, None
    picks = rng.integers(0, len(idx), size=(BOOT, len(idx)))
    a = per_log_added[idx][picks].sum(axis=1)
    t = per_log_total[idx][picks].sum(axis=1)
    return tuple(float(x) for x in np.percentile(a / (t - a), [2.5, 97.5]))


def value_folder(folder, found, same_job, S):
    data = bfit.Data(folder)
    bfit._DATA = data
    a = os.path.join(folder, "_all")
    with open(os.path.join(a, "value_keys.json"), encoding="utf-8") as fh:
        vk = json.load(fh)
    cols = data.meta["columns"]
    real = label(table(pd.read_csv(os.path.join(folder, "_fit", "real.csv"))), data.ncol)
    real["judged"] = brule.judged(real)
    real["clear"] = brule.clear(real)
    drop = np.load(os.path.join(folder, "_fit", "drop.npy"))
    # every row's stream: row_rng(tag, stratum or context, unit), tag "value <reading>"
    tag = f"value {os.path.basename(os.path.normpath(folder))}"
    others = {r["effect"] for r in found if r["cat"] == "others"}
    items = {}
    for r in found:
        if r["cat"] == "own" and r["effect"] in others:
            continue
        items.setdefault((r["cat"], r["effect"]), []).append(r)
    sj = {}
    for x in same_job:
        sj.setdefault((x["cat"], x["A_effect"]), set()).add(x["B_effect"])
    unit_of = {(cat, e): e + (data.OWN if cat == "own" else 0) for cat, e in items}
    units = sorted(unit_of.values())
    bs_of = {unit_of[ce]: sj[ce] for ce in items if ce in sj}
    sources, sf = size_factors(data, drop, real, units, tag, none_of_bs(data, folder, bs_of))
    vt = np.load(os.path.join(a, "v_tot.npy"))
    vo = np.load(os.path.join(a, "v_on.npy"))
    vs = np.load(os.path.join(a, "v_span.npy"))
    vc = np.load(os.path.join(a, "v_cond.npy"))
    fights = data.meta["fights"]
    nf = len(fights)
    span = np.zeros(nf)
    span[vs[:, 0]] = (vs[:, 2] - vs[:, 1]) / 1000.0
    ctx = np.array([f["ctx"] for f in fights], dtype=object)
    flog = np.array([f["log"] for f in fights])
    fsize = np.array([0 if f["size"] == "large" else 1 for f in fights])
    keep = span >= MIN_DUR
    total = np.bincount(vt[:, 0], weights=vt[:, 3].astype(np.float64), minlength=nf)
    bitpos = {(int(s), k): i for s in ("0", "1") for i, k in enumerate(vk["keys"][s])}
    conds = {(it[0], it[1]): ci for ci, it in enumerate(vk.get("cond", []))}
    rows, facs = [], []
    nl = int(flog.max()) + 1 if len(flog) else 1
    for (cat, e), fr in sorted(items.items()):
        side, key = cols[e]
        u = unit_of[(cat, e)]
        basis = WITHOUT_BS if u in bs_of else ALL_PAIRS
        F = np.ones((2, 4, 256))
        src = np.zeros((2, 4, 256), bool)
        for c in range(4):
            for t in range(9):
                s = sources.get((u, c, t))
                if s is None:
                    continue
                rec = sf[(s, u)]
                ts = slice(t, t + 1) if t < 8 else slice(8, 256)
                for zi, size in enumerate(("large", "small")):
                    e_ = rec[size]
                    if not e_["judged"] and e_["stand_in"] is not None:
                        e_ = sf[(e_["stand_in"], u)][size]          # the class row stands in (thin typed row)
                    if e_["judged"]:
                        F[zi, c, ts] = e_["factor"]
                        src[zi, c, ts] = True
        for (s, uu), rec in sf.items():
            if uu == u:
                facs.append({"cat": cat, "effect": e, "key": key, "side": side, "stratum": s, "basis": basis,
                             "k": rec["k"], **{f"{size}_{f}": v for size in ("large", "small")
                                               for f, v in rec[size].items()}})
        cond_key = (cat, e)
        if cond_key in sj:
            ci = conds.get((side, key))
            if ci is None:
                raise SystemExit(f"no value item for a same-job find: {cat} {e}")
            sel = (vc[:, 1] == ci) & ((vc[:, 2] == 1) if cat == "own" else True)
            f_, c_, t_, v_ = vc[sel, 0], vc[sel, 3], vc[sel, 4], vc[sel, 5].astype(np.float64)
        else:
            b = bitpos.get((side, key))
            if b is None:
                raise SystemExit(f"not followed: {cat} {e}")
            sel = (vo[:, 1] == side) & (vo[:, 2] == b) & ((vo[:, 3] == 1) if cat == "own" else True)
            f_, c_, t_, v_ = vo[sel, 0], vo[sel, 4], vo[sel, 5], vo[sel, 6].astype(np.float64)
        t_c = np.minimum(t_, 255)
        z_ = fsize[f_]
        Fh = F[z_, c_, t_c]
        on = np.bincount(f_, weights=v_, minlength=nf)
        added = np.bincount(f_, weights=v_ * (1 - 1 / Fh), minlength=nf)
        claimed = np.bincount(f_, weights=v_ * src[z_, c_, t_c], minlength=nf)
        label_own = own_label_of(real, fr, e, S) if cat == "own" else None
        kind, by_who, shares = find_kind(cat, side, data.meta["who"].get(str(e)), label_own)
        for cx, size in CTX.items():
            fsel = keep & (ctx == cx) & (total > 0)
            n = int(fsel.sum())
            if not n:
                continue
            T, A, O, C = total[fsel], added[fsel], on[fsel], claimed[fsel]
            lg = flog[fsel]
            stood = O.sum() > 0
            vrng = row_rng(tag, cx, u)
            row = {"cat": cat, "effect": e, "side": side, "key": key, "kind": kind, "kind_by_who": by_who,
                   "own_label": label_own, "same_job_with": sorted(sj.get(cond_key, [])), "ctx": cx, "size": size,
                   "fights": n, "reach": float(O.sum() / T.sum()),
                   "claimed": float(C.sum() / O.sum()) if stood else None,
                   "realized": None, "realized_lo": None, "realized_hi": None, "realized_na": None}
            if C.sum() > 0 or not stood:                # never stood: it added nothing there, realized 0
                row["realized"] = float(A.sum() / (T.sum() - A.sum()))
                row["realized_lo"], row["realized_hi"] = boot_ratio(np.bincount(lg, weights=A, minlength=nl),
                                                                    np.bincount(lg, weights=T, minlength=nl), vrng)
            else:
                row["realized_na"] = NO_FACTOR
            b = O / T >= BROUGHT
            row["fights_brought"] = int(b.sum())
            row["fights_share"] = float(b.sum() / n)
            row["returned"] = row["lo"] = row["hi"] = row["uptime"] = row["claimed_brought"] = None
            row["returned_na"], row["partly_claimed"] = NOT_BROUGHT, False
            if b.any():
                row["uptime"] = float(O[b].sum() / T[b].sum())
                cb = float(C[b].sum() / O[b].sum())
                row["claimed_brought"], row["partly_claimed"] = cb, 0 < cb < 1
                gb = lg[b]
                row["logs"] = int(len(np.unique(gb)))
                if C[b].sum() > 0:
                    row["returned_na"] = None
                    row["returned"] = float(A[b].sum() / (T[b].sum() - A[b].sum()))
                    if row["logs"] >= 5:
                        row["lo"], row["hi"] = boot_ratio(np.bincount(gb, weights=A[b], minlength=nl),
                                                          np.bincount(gb, weights=T[b], minlength=nl), vrng)
                else:
                    row["returned_na"] = NO_FACTOR
            for k, v in shares.items():
                row[f"who_{k}"] = v
            rows.append(row)
    return rows, facs


def read_json(path):
    """A json file's content and the SHA-256 (hex) of its bytes as read."""
    with open(path, "rb") as fh:
        raw = fh.read()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def main():
    folders = [os.path.normpath(f) for f in sys.argv[1:]]      # a reading's name: its folder's, as bpass.py's
    if not folders:
        raise SystemExit(__doc__)
    here = os.path.dirname(os.path.abspath(folders[0]))
    names = "_".join(os.path.basename(f) for f in folders)
    pas, pass_sha = read_json(os.path.join(here, "pass_" + names + ".json"))
    job, job_sha = read_json(os.path.join(here, "job_" + names + ".json"))
    faults = [x for f in folders for x in bstate.link_faults(f, "value", {"pass": pass_sha, "job": job_sha})]
    if faults:          # a value scan not made from these pass and job json (bstate.py's Hash links)
        raise SystemExit("bvalue.py: refused, nothing written: " + "; ".join(faults) + " (the value scans must be "
                         "made from these pass and job json: bfollow.py value, its follow scan, bstate.py value)")
    out = {"rule": {"MIN_DUR": MIN_DUR, "BROUGHT": BROUGHT, "BOOT": BOOT, "N_MIN": brule.N_MIN, "L_MIN": brule.L_MIN,
                    "H_MIN": brule.H_MIN}, "pass_sha256": pass_sha, "job_sha256": job_sha, "values": {},
           "factors": {}}
    ks = {}
    for f in folders:
        b = os.path.basename(f)
        found = [r for r in pas["found"][b] if pas["S"].get(r["cat"]) is not None]     # a category with no S: no finds
        skipped = len(pas["found"][b]) - len(found)
        rows, facs = value_folder(f, found, job["same_job"].get(b, []), pas["S"])
        out["values"][b] = rows
        out["factors"][b] = facs
        ks[b] = [x["k"] for x in facs]
        widened = sum(1 for x in facs if x["k"] is not None and x["k"] > 1
                      and any(x[f"{z}_lo95"] is not None for z in ("large", "small")))
        print(b, "valued:", len({(r["cat"], r["effect"]) for r in rows}), "effects,", len(rows), "rows;",
              sum(1 for x in facs if x["large_judged"]), "of", len(facs), "source rows with a large factor;",
              sum(1 for x in facs if x["basis"] == WITHOUT_BS), "without same-job Bs;",
              sum(1 for x in facs for z in ("large", "small") if x[f"{z}_stand_in"]),
              "size factors stood in for by the class row;", widened,
              "source rows with a size interval widened (k over 1)"
              + (f"; {skipped} found rows skipped (their category has no S)" if skipped else ""), flush=True)
    out["k"] = {**k_summary([x for b in ks for x in ks[b]]), "by reading": {b: k_summary(v) for b, v in ks.items()}}

    path = os.path.join(here, "value_" + names + ".json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(clean(out), fh, indent=1, sort_keys=True)
    print("wrote", os.path.basename(path))


if __name__ == "__main__":
    main()
