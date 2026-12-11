"""The blind fit, method v3 (issue #344): every effect's factor on the size of a
hit, all effects at once, from the pairs bscan.py made, with no list of effects.

For a pair of hits (later over earlier), in one stratum of hits:

    log(later / earlier) = drift(gap bucket, kind of hit)
                           + sum over the effects that differ of (+1 gained, -1 lost) * log(factor)

fitted by least absolute deviations, solved exactly and certified (bipm.py:
interior point; the relative duality gap, over max(primal, bipm.GAP_FLOOR x
sum |y|), at most GAP_OK in absolute value and the dual's infeasibility at
most INFEAS_OK, through the purified dual or one jittered refit if need be,
or the run stops). Where nothing else differs a factor is the median of the
pair ratios net of the drift, each oriented (+1 gained, -1 lost). The
paper's own estimate is the same median with no drift: the two nearly agree
where a column's gains and losses balance, and differ by up to the drift
where they do not.

Columns are bundles (bbundle.py) or single effects with N_FIT or more certain
differences in the stratum, each split in two by who made the change between
the hits: another unit ("others"), or the hitter ("own": a buff the hitter
cast on themselves, a debuff the hitter put on the target). Column numbers
(units): unit + OWN * own, OWN = 4 * ncol; unit < ncol is an effect (a
bundle's head), (1 + t) * ncol + j a decoy of type t (0 twin, 1 shadow, 2
second shadow) of column j.

A sign-flip fit whose y is flat, every |y| at most bipm.ATOM, is not fitted:
no rows, and "flat" in its info. Its y is the real fit's leave-one-out
residuals turned by signs, and where the real fit fits a stratum exactly (as
it can where the stratum has no more distinct rows than parameters) every one
of them is round-off. A fit of round-off is not certified (its gap, over a
sum |y| that is itself round-off, stays far above GAP_OK: 1.0 in the case
below), and its factors would all be round-off too, so the stratum could pass
nothing. Met in a stand-in at 9 times dev's size, made by copying the dev
logs, so each distinct row came nine times (the log flip, one typed stratum:
1,269 pairs, 141 distinct, 269 parameters); the run stopped there before this
rule. The real and decoy runs are not checked: their y, the log ratios, is
flat only where every pair's two hits are the same size, and such a y (exact
zeros) is fitted and certified at once, every factor 1, as before round 4;
its leave-one-out residuals are then exactly 0, so the flips skip that
stratum as flat. On dev no stratum or half is flat in any run (round 4's
check: 59% or more of every real y, 65% or more of every flip base, above
ATOM).

Memory. Each fit holds its estimate of its own peak memory
(bipm.design_bytes) out of the run's budget, MEM GiB (the fifth argument, a
whole number, MEM_GB by default; 0: no budget), from just before its
bipm.Design is built until it returns (bipm.Gate, one for the run's
workers): a fit that would take the fits holding over the budget waits,
unless none is holding (a fit over the budget runs alone). Outside the
budget: each process's own data, and each job's pairs and columns
(stratum_mask, design()), built before the hold; at the start of a pass the
run's workers build them at once. In a decoy run design() reads every draw's
decoy entries, so that building does not shrink with the stratum: on dev's
id reading, decoy draw 0, it peaked at 0.34 GiB for critical tick and at
0.09 to 0.10 GiB for each of eight small typed strata. The gate decides when
each fit runs, never what it computes: the rows and each job's info are the
same at any budget and any number of workers (their seconds aside, which
count any wait at the gate). The budget is recorded in the info json
("mem_gb").

Each column's result in each stratum, part "all" (the fit of all the logs):
  n, n_gain       its pairs (certain differences), those it was gained in
  eff_n           1 / [(X'X)^-1]_jj: the pairs that measure it apart from
                  every other column (bipm.eff_n); a column nested in another,
                  or covered by others, gets few
  vif             n / eff_n
  beta, se, df, lo, hi  log factor; its standard error: the cluster (log)
                  sandwich's (bipm.sandwich: every column at once, so a split
                  between overlapping columns carries its own uncertainty)
                  times the small-cluster factor bipm.cluster_factor(df, G),
                  G the logs in the stratum's fit (1 to sqrt 2; inf where
                  the stratum has one log; in every run's "all" fits, before
                  anything reads se); the 95% interval beta -+ t(0.975, df) se
  logs, players   distinct logs and players among its pairs (players: the
                  scan's salted account hashes, one account one player)
  eff_logs, eff_players, n_h  information-weighted (bipm.info_cells: each
                  pair's share of eff_n, summed by log and by player, as
                  (sum)^2 / sum of squares; n_h the shares of the pairs inside
                  the interval's kernel window |residual| <= h). Computed
                  where eff_n >= N_MIN, the least any rule reads them at.
                  A pair where the column does not change still carries
                  some of its information (through the drift intercepts
                  and the columns it overlaps), so eff_logs and
                  eff_players can exceed logs and players: the rules read
                  both (brule.judged)
  df              min(eff_logs, logs) - 1, at least 1; where eff_logs is
                  not computed, the pair-count effective logs
                  (sum n_l)^2 / sum n_l^2 in its place (also at most logs);
                  the t quantile and the small-cluster factor both read it
Parts "h0", "h1": each half of the logs (bdata.py's balanced split) refitted
exactly on the "all" fit's columns (a column with no pairs in the half drops):
n, eff_n, beta. Only in the strata where some row passes every other
condition at the grid's smallest S (brule.needs_halves, at the same
thresholds on every run, real or null; for a decoy run, a decoy row): every
condition is monotone in S, so no row that could pass goes without its
halves.

A pair is left out when an effect found material is uncertain at either of its
hits, as the paper leaves out a pair when a followed effect flips within 30 ms
of either hit. Material: in one of the four classes of hit (normal or
critical, direct or tick), eff_n >= MAT_N, vif <= VIF_MAX (brule.py's),
min(information-weighted effective logs, distinct logs) >= MAT_LOGS,
|log factor| >= log 1.01 (the factor 1.01 or more, or 1/1.01 or less),
interval (the column table's, with the small-cluster factor) clear of 1.
Found from the data in stages, each keeping the last one's and adding to
it, until it stops growing (at most MAX_STAGES).

Runs:
  real          stages, then every stratum; saves, for each pair, three
                residuals in the "all" fit of its class stratum and of its
                typed stratum (_fit/<base>_class.npy, <base>_typed.npy; NaN
                for a pair in no such fit), the bases (BASES): real_resid, its
                residual; real_resid_loo_log, its residual with its own log
                left out; real_resid_loo_player, with its own player left out
                (both by bipm.loo_residuals; see below)
  decoys:<k>    the real design plus draw k's decoys (bscan.py). A decoy has
                no effect on any hit. Only decoys that could pass enter: N_MIN
                or more certain differences in "all". Fitted on the real y,
                this null keeps every dependence the data have: within a log,
                and of one player's pairs across logs
  signflip:<k>  the real design fitted to each pair's residual with its log
                left out (real_resid_loo_log, its stratum's) times one random
                sign per log, the same in every stratum, part and reading: the
                pairs' own noise and their dependence within a log, with no
                effect anywhere. It loses the dependence of one player's pairs
                across logs
  signflip2:<k> the same from each pair's residual with its player left out
                (real_resid_loo_player) times one random sign per player, the
                same in every log (no sign per log; seeded under its own
                name): it keeps the dependence of one player's pairs across
                logs and loses that between different players' pairs in one
                log. An anonymous player is one player per log and session
                (bdata.py), so their pairs are flipped by log and session
Each flip keeps one kind of dependence; none keeps both: a block of pairs that
kept both whole would hold whole logs and whole players, and players recur
across logs (on dev one player has pairs in 39 of the 41 logs), so such a
block holds nearly every pair. The decoys keep both. All three nulls set S
(bpass.py), each held to the same thresholds as the real run.

Why residuals with the cluster left out. A LAD fit centres its scores
(X'd = 0): its residuals lean toward each cluster's own data, so the clusters'
score sums at the fit carry only about 1 - 1/G_eff of the sampling variance
of a column with no effect (G_eff its effective clusters: with few effective
logs, a large loss), and a flip of those residuals is that much too narrow. A
residual from a fit without the pair's own cluster does not lean toward it,
and restores that variance. The flip's clusters are the ones left out: the
log flip's base leaves out logs, the player flip's players. bipm's one step
stands in for a refit per cluster: one Newton step from the fit, with the
kernel curvature plus one pseudo-pair per coefficient (bipm.loo_factor; the
pseudo-pair damps a judged column's step by about 3 to 11%, the median over
the judged columns of each of the 23 (stratum, clustering) cases of the smoke
reading where plain J's step does not blow up, round 3's sweep); a pair whose
row's coefficients are all held within ATOM of 0 keeps its real residual
(bipm.loo_residuals). Both are dev-informed (bipm.py says how they were
chosen). The one step agrees with exact refits in aggregate, not pair by
pair, and how wide the flips come out was measured, not derived: on
synthetic data with a known spread (no effect anywhere, dependence within
clusters) the flip's spread (the columns' mean of the flip fits' sd over the
true sd) came to 1.075 to 1.091 (round 2: three settings, two log flip and
one player flip, 150 data sets x 5 flips each), where the fit's own
residuals times sqrt(n / (n - p)) gave 0.847 to 0.972. Round 2's check
measured it again, apart: 1.071 to 1.093 against 0.834 to 0.848 (one fixed
design of 14 logs, 5.4 effective by pair count, per seed, three seeds; log
flips, 300 data sets x 4 flips each; the spread pooled over its 6 columns
with no effect). On the smoke reading (round 2, draw 0 of each flip) the
median over the judged rows of the flip fit's se over the real fit's came to
1.06 (log flip; 0.91 from the fit's own residuals) and 0.99 (player flip;
0.88); the small-cluster factor multiplies both fits' se alike (the same G,
and df equal up to rounding) and leaves these ratios as they were (round 3).

Not corrected: the exact atom of unchanged hits (log ratio exactly 0, about
16% of the class strata's pairs on dev). Where the fit's value for such a pair
is not 0, the atom sits at a residual off 0 and the flip splits it in two, one
at each sign. Its measure: each null "all" fit's kernel half-width over the
real fit's in the same stratum ("h_over_real" in the null run's info json,
for each stratum both runs fitted; the halves have no kernel half-width and
get none; the class strata's range on the console), on the smoke reading
0.89 to 0.96 in the class strata for both flips (round 3, draws 0 to 2 of
each). A pair whose row's coefficients are all held within ATOM of 0 by the
atom keeps its real residual in both bases (bipm.loo_residuals says why),
and the flip turns it by its cluster's sign like any other pair. On the
smoke reading (round 3's real fit, whose residuals and bases are
bit-identical to round 2's) such pairs are 9,470, all typed: 7,433 with a
residual within ATOM of 0 (median 1.6e-11 in size, none exactly 0; the flip
keeps them within ATOM of 0) and 2,037 off it (up to 1.44 in size; the log
flip's draw 0 turned 980 of them).

Usage: bfit.py <folder> <run> [workers] [blas threads per worker] [memory budget MEM, whole GiB; 0: none]
"""
import json
import math
import os
import sys
import time
import zlib
from multiprocessing import Pool

import numpy as np
import pandas as pd

import brule

N_FIT = 30
N_MIN = brule.N_MIN
HALF_MIN = brule.HALF_MIN
LR_MAX = 1.5
GAP_EDGES = np.array([0, 1000, 2000, 3000, 4001])
MAT_N = 300
MAT_B = math.log(1.01)
MAT_LOGS = 3.0
MAX_STAGES = 5
SEED = 344
MEM_GB = 8              # the fits' memory budget, GiB, when the command line gives none (bipm.Gate)
GAP_OK = 1e-6
INFEAS_OK = 1e-6
TYPES = {"PHYSICAL": 0, "MAGIC": 1, "FIRE": 2, "COLD": 3, "SHOCK": 4, "POISON": 5, "DISEASE": 6, "BLEED": 7}
CLASSES = {"normal direct": 0, "critical direct": 1, "normal tick": 2, "critical tick": 3}
STRATA = {name: ((k,), None) for name, k in CLASSES.items()}
for _t, _v in TYPES.items():
    for _name, _k in CLASSES.items():
        STRATA[f"{_name} {_t.lower()}"] = ((_k,), _v)
RUNS = ("real", "decoys", "signflip", "signflip2")


def siblings(name):
    """The strata that differ from this one in exactly one of: critical or not,
    direct or tick (the damage type, if any, the same)."""
    (k,), t = STRATA[name]
    return [o for o, ((k2,), t2) in STRATA.items() if t2 == t and k2 in (k ^ 1, k ^ 2)]


SIB_PAIRS = pd.DataFrame([(s, o) for s in STRATA for o in siblings(s)], columns=["stratum", "sib"])

_DATA = None
_GATE = None


def seed_of(*parts):
    """A draw's seed: the manifest's SHA-256 (fixed before any run) when the data carry it, else SEED, and the
    draw's own names."""
    base = int(_DATA.meta["manifest"][:8], 16) if (_DATA is not None and _DATA.meta.get("manifest")) else SEED
    return [base] + [zlib.crc32(str(p).encode()) for p in parts]


def unit_map(meta, bundles):
    """real column -> (unit, orientation): a bundle's members map to its head."""
    ncol = len(meta["columns"])
    unit = np.arange(ncol, dtype=np.int64)
    ori = np.ones(ncol, dtype=np.int8)
    for g in bundles["groups"]:
        for x, o in g["members"]:
            unit[x] = g["head"]
            ori[x] = o
    return unit, ori


class Data:
    def __init__(self, folder):
        d = os.path.join(folder, "_all")
        ld = lambda k: np.load(os.path.join(d, k + ".npy"), mmap_mode="r")  # noqa: E731
        for k in ("lr", "kind", "dtype", "log", "gap", "pl", "fight", "z_pair", "z_col", "z_sg", "z_own",
                  "u_pair", "u_col"):
            setattr(self, k, ld(k))
        with open(os.path.join(d, "meta.json"), encoding="utf-8") as fh:
            self.meta = json.load(fh)
        with open(os.path.join(d, "bundles.json"), encoding="utf-8") as fh:
            self.bundles = json.load(fh)
        self.ncol = len(self.meta["columns"])
        self.OWN = 4 * self.ncol
        self.unit, self.ori = unit_map(self.meta, self.bundles)
        self.decoys = self.meta.get("decoys", 0)
        if self.decoys:
            for k in ("d_pair", "d_col", "d_sg", "d_own", "d_draw", "d_type"):
                setattr(self, k, ld(k))
        if (np.diff(np.asarray(self.log)) < 0).any():
            raise SystemExit("the pairs are not in log order")
        self.phalf = np.asarray(self.meta["half"], dtype=np.int8)[np.asarray(self.log)]
        self.nlogs = self.meta["logs"]
        self.nplayers = max(self.meta["players"], 1)
        self.fitdir = os.path.join(folder, "_fit")


def drop_mask(data, material):
    """Pairs in which a material unit is uncertain at either hit."""
    npairs = len(data.lr)
    drop = np.zeros(npairs, bool)
    if material:
        m = np.zeros(data.ncol, bool)
        m[list(material)] = True
        hit = m[data.unit[np.asarray(data.u_col)]]
        drop[np.asarray(data.u_pair)[hit]] = True
    return drop


def stratum_mask(data, name, drop):
    kinds, t = STRATA[name]
    m = np.isin(np.asarray(data.kind), kinds) & (np.abs(np.asarray(data.lr)) < LR_MAX) & ~drop
    if t is not None:
        m &= np.asarray(data.dtype) == t
    return m


def design(data, pmask, draw=None, keep_units=None):
    """The pairs in pmask as y, drift groups and a column table (CSC). Columns: the units with N_FIT or more
    certain differences (a decoy: N_MIN or more, the least that could pass), or, with keep_units, those of
    keep_units that have any."""
    npairs = len(data.lr)
    idx = np.flatnonzero(pmask)
    loc = np.full(npairs, -1, dtype=np.int64)
    loc[idx] = np.arange(len(idx))
    zp = np.asarray(data.z_pair)
    sel = pmask[zp]
    p = loc[zp[sel]]
    c = np.asarray(data.z_col)[sel]
    u = data.unit[c] + data.OWN * np.asarray(data.z_own)[sel].astype(np.int64)
    s = np.asarray(data.z_sg)[sel].astype(np.int64) * data.ori[c]
    if draw is not None:
        dp = np.asarray(data.d_pair)
        dsel = pmask[dp] & (np.asarray(data.d_draw) == draw)
        du = ((1 + np.asarray(data.d_type)[dsel].astype(np.int64)) * data.ncol + np.asarray(data.d_col)[dsel]
              + data.OWN * np.asarray(data.d_own)[dsel].astype(np.int64))
        p = np.concatenate([p, loc[dp[dsel]]])
        u = np.concatenate([u, du])
        s = np.concatenate([s, np.asarray(data.d_sg)[dsel].astype(np.int64)])
    # one entry per (pair, unit): the members' oriented signs added up
    m = max(len(idx), 1)
    code = u * m + p
    uc, inv = np.unique(code, return_inverse=True)
    ss = np.bincount(inv, weights=s).astype(np.int64)
    keep = ss != 0
    uc, ss = uc[keep], np.sign(ss[keep])
    uu, pp = uc // m, uc % m
    if keep_units is None:
        cnt = np.bincount(uu, minlength=2 * data.OWN)
        need = np.where((uu % data.OWN) >= data.ncol, max(N_FIT, N_MIN), N_FIT)
        ok = cnt[uu] >= need
    else:
        ok = np.isin(uu, keep_units)
    uu, pp, ss = uu[ok], pp[ok], ss[ok]
    units, colid = np.unique(uu, return_inverse=True)
    colptr = np.r_[0, np.cumsum(np.bincount(colid, minlength=len(units)))]
    kinds = np.asarray(data.kind)[idx].astype(np.int64)
    gb = np.clip(np.searchsorted(GAP_EDGES, np.asarray(data.gap)[idx], side="right") - 1, 0, len(GAP_EDGES) - 2)
    kk = np.unique(kinds)
    grp = gb * max(len(kk), 1) + np.searchsorted(kk, kinds)
    ngrp = (len(GAP_EDGES) - 1) * max(len(kk), 1)
    return {"idx": idx, "y": np.asarray(data.lr)[idx].astype(np.float64), "grp": grp, "ngrp": ngrp,
            "units": units, "rows": pp.astype(np.int64), "sgn": ss.astype(np.float64), "colptr": colptr,
            "log": np.asarray(data.log)[idx].astype(np.int64), "pl": np.asarray(data.pl)[idx].astype(np.int64)}


def spread(rows, colptr, groups, ngroups):
    """Per column: distinct groups among its pairs, and their pair-count effective number."""
    k = len(colptr) - 1
    col = np.repeat(np.arange(k, dtype=np.int64), np.diff(colptr))
    code, cnt = np.unique(col * ngroups + groups[rows], return_counts=True)
    cc = code // ngroups
    distinct = np.bincount(cc, minlength=k)
    tot = np.bincount(cc, weights=cnt, minlength=k)
    sq = np.bincount(cc, weights=cnt.astype(np.float64) ** 2, minlength=k)
    eff = np.where(sq > 0, tot ** 2 / np.maximum(sq, 1), 0.0)
    return distinct, eff


def _init(folder, gate=None):
    """A process's data and the run's memory gate (bipm.Gate; None: no gate, as in main()'s own process, which
    runs no fit, or a caller that runs job() itself)."""
    global _DATA, _GATE
    _DATA = Data(folder)
    _GATE = gate


def signs_for(run, draw, n):
    """Sign-flip draw `draw`'s n random signs: one per log (run signflip) or one per player (run signflip2),
    seeded from the manifest, the run's name, what is flipped and the draw: the same in every stratum, part and
    reading."""
    what = "player" if run == "signflip2" else "log"
    return np.random.default_rng(seed_of(run, what, draw)).choice(np.array([-1.0, 1.0]), size=n)


def flip_base(run):
    """The null base a sign-flip run flips: what its clusters are ("log" for signflip, "player" for signflip2)."""
    return "player" if run == "signflip2" else "log"


def null_y(data, D, run, draw):
    """A sign-flip run's y: each pair's leave-one-out residual from the real "all" fit of its stratum, with its
    log left out (signflip, the log base _fit/real_resid_loo_log_<class|typed>.npy) or its player left out
    (signflip2, the player base real_resid_loo_player_*), times its log's or its player's sign. No other
    factor: a residual from a fit without the pair's own cluster does not lean toward that cluster's data,
    so it needs no scaling up (the module's notes say why)."""
    kind = "class" if STRATA[D["name"]][1] is None else "typed"
    what = flip_base(run)
    base = np.asarray(np.load(os.path.join(data.fitdir, f"real_resid_loo_{what}_{kind}.npy"),
                              mmap_mode="r")[D["idx"]], dtype=np.float64)
    if np.isnan(base).any():
        raise RuntimeError(f"{run} {D['name']}: a pair with no leave-one-out residual in the real fit")
    by, n = (D["pl"], data.nplayers) if what == "player" else (D["log"], data.nlogs)
    return base * signs_for(run, draw, n)[by]


def job(args):
    """One fit: (stratum, part, run, draw, drop mask path, keep). keep (the real run's last pass, part "all"):
    also return each pair's residual and its two leave-one-out residuals (by log, by player) for BASES."""
    name, part, run, draw, drop_path, keep = args
    import bipm
    data = _DATA
    t0 = time.time()
    drop = np.load(drop_path) if drop_path else np.zeros(len(data.lr), bool)
    m_all = stratum_mask(data, name, drop)
    dd = draw if run == "decoys" else None
    D = Dall = design(data, m_all, dd)
    if part != "all":
        D = design(data, m_all & (data.phalf == int(part[1])), dd, keep_units=Dall["units"])
    D["name"] = name
    n = np.diff(D["colptr"])
    info = {"pairs": len(D["y"]), "columns": len(n)}
    if len(D["y"]) < N_FIT or not len(n):
        return name, part, None, info, None
    y = D["y"]
    if run in ("signflip", "signflip2"):
        y = null_y(data, D, run, draw)
        if not (np.abs(y) > bipm.ATOM).any():
            info["flat"] = True                         # a flip's y: only round-off (the module's text)
            return name, part, None, info, None
    gate = _GATE if _GATE is not None else bipm.Gate(0)
    with gate.hold(bipm.design_bytes(D["rows"], len(y), len(n), D["grp"])):
        return _fit(name, part, run, draw, keep, data, D, n, y, info, t0)


def _fit(name, part, run, draw, keep, data, D, n, y, info, t0):
    """job()'s fit, inside the run's memory gate (bipm.Gate): what it builds is freed when it returns."""
    import bipm
    B = bipm.Design(y, D["grp"], D["ngrp"], D["rows"], D["sgn"], D["colptr"])
    CX, CE = bipm.xtx(B)
    f = bipm.fit_certified(B, CX, GAP_OK, INFEAS_OK, seed_of("jitter", run, draw, name, part))
    info.update({"it": f["it"], "best_it": f["best_it"], "attempts": f["attempts"], "purified": f["purified"],
                 "rel_gap": f["rel_gap"], "dual_infeas": f["dual_infeas"], "ridges": f["ridges"],
                 "cert_ridge": CX.ridge, "eff_ridge": CE.ridge, "products": B.nprod, "p": B.p})
    if not f["certified"]:
        raise RuntimeError(f"{run} {draw} {name} {part}: not certified (rel gap {f['rel_gap']:.2e}, "
                           f"dual infeasibility {f['dual_infeas']:.2e}, {f['it']} iterations, "
                           f"{f['attempts']} attempts)")
    eff, _ = bipm.eff_n(B, CE)
    gain = np.bincount(np.repeat(np.arange(len(n)), n), weights=(D["sgn"] > 0), minlength=len(n)).astype(np.int64)
    res = pd.DataFrame({"unit": D["units"], "n": n, "n_gain": gain, "eff_n": eff, "vif": n / np.maximum(eff, 1e-300),
                        "beta": f["beta"]})
    if part == "all":
        logs, ceff_logs = spread(D["rows"], D["colptr"], D["log"], data.nlogs)
        players, _ = spread(D["rows"], D["colptr"], D["pl"], data.nplayers)
        h = bipm.hs_bandwidth(f["res"], B.n)
        ul, ginv = np.unique(D["log"], return_inverse=True)
        J = bipm.kernel_matrix(B, f, h)
        se, _R, jridge, G = bipm.sandwich(B, f, ginv, len(ul), h, C=bipm.Chol(J))
        sel = np.flatnonzero(eff >= N_MIN)
        win = (np.abs(f["res"]) <= h).astype(np.int64)
        Il, Ip, Iw = bipm.info_cells(B, CE, sel, ginv, D["pl"], win, len(ul), data.nplayers)
        el = np.full(len(n), np.nan)
        ep = np.full(len(n), np.nan)
        nh = np.full(len(n), np.nan)
        el[sel], ep[sel], nh[sel] = bipm.effective(Il), bipm.effective(Ip), Iw[1]
        df = np.maximum(np.minimum(np.where(np.isnan(el), ceff_logs, el), logs) - 1.0, 1.0)
        se = se * bipm.cluster_factor(df, G)            # the small-cluster factor, before every use of se
        tq = np.array([bipm.t_ppf(0.975, x) for x in df])
        res["se"], res["df"] = se, df
        res["lo"], res["hi"] = f["beta"] - tq * se, f["beta"] + tq * se
        res["logs"], res["players"] = logs, players
        res["eff_logs"], res["eff_players"], res["n_h"] = el, ep, nh
        info.update({"h": h, "G": G, "j_ridge": jridge, "in_window": int(win.sum())})
    rr = None
    if keep and part == "all":
        C1 = bipm.loo_factor(B, J, h)
        rr = (D["idx"], f["res"].astype(np.float32), bipm.loo_residuals(B, f, ginv, C1).astype(np.float32),
              bipm.loo_residuals(B, f, D["pl"], C1).astype(np.float32))
    info.update({"secs": time.time() - t0, "drift": {str(g): float(a) for g, a in enumerate(f["alpha"])}})
    return name, part, res, info, rr


BASES = ("real_resid", "real_resid_loo_log", "real_resid_loo_player")     # the real run's saved residuals


def fit_all(pool, jobs, npairs):
    """Run the jobs (largest strata first); rows, infos and, from the jobs that keep them, each pair's
    residual and leave-one-out residuals in the "all" fit of its class stratum and of its typed stratum:
    "<base>_<class|typed>" (BASES) -> npairs float32, NaN for a pair in no such fit."""
    out = []
    infos = {}
    kept = {}
    for name, part, res, info, rr in pool.imap_unordered(job, jobs):
        infos[f"{name}|{part}"] = info
        if res is not None:
            res.insert(0, "part", part)
            res.insert(0, "stratum", name)
            out.append(res)
        if rr is not None:
            kind = "class" if STRATA[name][1] is None else "typed"
            for b, v in zip(BASES, rr[1:]):
                kept.setdefault(f"{b}_{kind}", np.full(npairs, np.nan, dtype=np.float32))[rr[0]] = v
    return sort_rows(pd.concat(out, ignore_index=True) if out else pd.DataFrame()), infos, kept


def sort_rows(df):
    if not len(df):
        return df
    order = {s: i for i, s in enumerate(STRATA)}
    porder = {"all": 0, "h0": 1, "h1": 2}
    df = df.assign(_o=df.stratum.map(order) * 10 + df.part.map(porder))
    return df.sort_values(["_o", "unit"], kind="stable").drop(columns="_o").reset_index(drop=True)


def material_of(res, ncol, OWN):
    """Effects (real units) material in either column, others' or own: a class row with eff_n >= MAT_N,
    vif <= brule.VIF_MAX, min(eff_logs, logs) >= MAT_LOGS, |beta| >= MAT_B = log 1.01 and an interval clear of
    1."""
    m = res[res.stratum.isin(list(CLASSES)) & (res.part == "all") & (res.eff_n >= MAT_N)
            & (res.vif <= brule.VIF_MAX) & (np.minimum(res.eff_logs, res.logs) >= MAT_LOGS)
            & (res.beta.abs() >= MAT_B) & brule.clear(res)]
    base = m.unit.to_numpy() % OWN
    return set(int(u) for u in np.unique(base[base < ncol]))


def halves_needed(res, run, ncol, OWN):
    """The strata with a row (for a decoy run, a decoy row) passing every condition but the halves at the
    grid's smallest S (the same thresholds on every run, real or null)."""
    t = res[res.part == "all"].reset_index(drop=True)
    if not len(t):
        return []
    need = brule.needs_halves(t, brule.S_GRID[0], SIB_PAIRS)
    if run == "decoys":
        need &= (t.unit % OWN) >= ncol
    return sorted(set(t.stratum[need]), key=list(STRATA).index)


def order_jobs(jobs):
    """Class strata first, then typed; "all" before its parts: big jobs start first."""
    return sorted(jobs, key=lambda j: (STRATA[j[0]][1] is not None, j[1] != "all", j[0], j[1]))


def h_over_real(outdir, infos):
    """A null run's measure of how much narrower its y is than the real data: each "all" fit's kernel
    half-width over the real fit's in the same stratum, put in its info as "h_over_real" (only an "all" fit's
    info has a kernel half-width, "h", so the halves get none). Returns the class strata's ratios."""
    p = os.path.join(outdir, "real_info.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as fh:
        real = json.load(fh)["jobs"]
    out = {}
    for key, v in infos.items():
        r = real.get(key, {})
        if v.get("h") and r.get("h"):
            v["h_over_real"] = v["h"] / r["h"]
            if key.endswith("|all") and key[:-4] in CLASSES:
                out[key[:-4]] = v["h_over_real"]
    return out


def main():
    folder, runspec = sys.argv[1], sys.argv[2]
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    threads = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    mem_gb = int(sys.argv[5]) if len(sys.argv) > 5 else MEM_GB
    if mem_gb < 0:
        raise SystemExit(__doc__)
    for v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[v] = str(threads)
    run, _, d = runspec.partition(":")
    draw = int(d) if d else None
    if run not in RUNS or (run != "real") != (draw is not None):
        raise SystemExit(__doc__)
    outdir = os.path.join(folder, "_fit")
    os.makedirs(outdir, exist_ok=True)
    t0 = time.time()
    _init(folder)
    data = _DATA
    if run == "decoys" and not (0 <= draw < data.decoys):
        raise SystemExit(f"the scan holds {data.decoys} decoy draws")
    bases = [os.path.join(outdir, f"real_resid_loo_{flip_base(run)}_{k}.npy") for k in ("class", "typed")]
    if run in ("signflip", "signflip2") and not all(os.path.exists(b) for b in bases):
        raise SystemExit("run 'real' first: the sign flips use its leave-one-out residuals")
    npairs = len(data.lr)
    stages = []
    import bipm
    with Pool(workers, initializer=_init, initargs=(folder, bipm.Gate(mem_gb * 2 ** 30))) as pool:
        if run == "real":
            material = set()
            drop_path = ""
            for stage in range(1, MAX_STAGES + 1):
                res, infos, _ = fit_all(pool, order_jobs([(s, "all", "real", None, drop_path, False)
                                                          for s in CLASSES]), npairs)
                res.to_csv(os.path.join(outdir, f"stage{stage}.csv"), index=False)
                new = material | material_of(res, data.ncol, data.OWN)
                stages.append({"stage": stage, "material": len(new), "secs": round(time.time() - t0),
                               "dropped": int(drop_mask(data, material).sum())})
                print("stage", stage, "material", len(new), "was", len(material), round(time.time() - t0), "s",
                      flush=True)
                if new == material:
                    break
                material = new
                drop_path = os.path.join(outdir, f"drop_stage{stage}.npy")
                np.save(drop_path, drop_mask(data, material))
            np.save(os.path.join(outdir, "drop.npy"), drop_mask(data, material))
            with open(os.path.join(outdir, "material.json"), "w", encoding="utf-8") as fh:
                json.dump({"material": sorted(material), "stages": stages}, fh)
        drop_path = os.path.join(outdir, "drop.npy")
        if not os.path.exists(drop_path):
            raise SystemExit("run 'real' first: the nulls use its material set and residuals")
        res, infos, kept = fit_all(pool, order_jobs([(s, "all", run, draw, drop_path, run == "real")
                                                     for s in STRATA]), npairs)
        need = halves_needed(res, run, data.ncol, data.OWN)
        if need:
            res2, infos2, _ = fit_all(pool, order_jobs([(s, p, run, draw, drop_path, False) for s in need
                                                        for p in ("h0", "h1")]), npairs)
            res = sort_rows(pd.concat([res, res2], ignore_index=True))
            infos.update(infos2)
    tag = run if draw is None else f"{run}_{draw}"
    res.to_csv(os.path.join(outdir, f"{tag}.csv"), index=False)
    if run == "real":
        for b in BASES:
            for kind in ("class", "typed"):
                np.save(os.path.join(outdir, f"{b}_{kind}.npy"),
                        kept.get(f"{b}_{kind}", np.full(npairs, np.nan, dtype=np.float32)))
    hr = {} if run == "real" else h_over_real(outdir, infos)
    with open(os.path.join(outdir, f"{tag}_info.json"), "w", encoding="utf-8") as fh:
        json.dump({"jobs": infos, "secs": time.time() - t0, "stages": stages, "threads": threads,
                   "workers": workers, "mem_gb": mem_gb, "halves": need}, fh, sort_keys=True)
    worst = max((abs(v.get("rel_gap", 0)) for v in infos.values()), default=0)
    hw = ("; kernel half-width / the real fit's, class strata: %.3f to %.3f" % (min(hr.values()), max(hr.values()))
          if hr else "")
    print(tag, "done:", len(res), "rows,", len(need), "strata with halves,", round(time.time() - t0),
          "s; worst gap %.1e" % worst + hw, flush=True)


if __name__ == "__main__":
    main()
