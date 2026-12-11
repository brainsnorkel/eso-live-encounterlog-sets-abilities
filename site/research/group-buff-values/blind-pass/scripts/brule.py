"""The pass rule (issue #344, method v3), shared by bfit.py (which strata need their halves refitted) and
bpass.py (the calibration and the list).

A row is one column (bfit.py's units: an effect's changes made by another unit, "others", or by the hitter,
"own"; or a decoy) in one stratum, from the fit of all the logs. It is judged when
  eff_n        1 / [(X'X)^-1]_jj >= N_MIN: that many pairs measure it apart from every other column;
  vif          n / eff_n <= VIF_MAX: eff_n >= n / VIF_MAX, so at least a fifth of its pairs measure it apart
               from every other column and other columns explain at most four fifths of it (split ids of one
               effect that does not stack are not judged however many pairs they reach);
  eff_logs     its information-weighted effective number of logs >= L_MIN, and the distinct logs among its n
               pairs (the pairs it changes in; bfit.py's logs) >= L_MIN as well. The weighted count alone can
               exceed the logs that carry the column: a pair where the column does not change still carries
               some of its information, through the drift intercepts and the columns it overlaps;
  eff_players  the same for players: weighted >= H_MIN and distinct among its n pairs (players) >= H_MIN;
  n_h          its information-weighted pairs inside the interval's kernel window >= NH_MIN.
It passes at size S when, besides,
  size         |log f| >= log(1 + S): the factor is 1 + S or more, or 1/(1 + S) or less. The rule is the same
               distance from 1 on the log scale either way, the scale the fit adds effects on. It is not
               |f - 1| >= S: under 1 it is a little looser (1/(1 + S) is above 1 - S);
  interval     its 95% interval (the cluster sandwich by log times the small-cluster factor
               bipm.cluster_factor, t with min(eff_logs, logs) - 1 degrees of freedom, bfit.py) is clear of 1
               on f's side;
  halves       in each half of the logs (bdata.py's balanced split, each refitted exactly on the full fit's
               columns) it is on the same side by log(1 + S/2) or more (1 + S/2 or more, or 1/(1 + S/2) or
               less), with eff_n >= HALF_MIN there;
  sibling      in a sibling stratum (the same damage type, one of critical or not, direct or tick, the other
               way) the same column is judged, clear of 1 and on the same side by log(1 + S/2) or more.
Every condition is monotone in S: a row failing one at some S fails it at every larger S.

VIF_MAX is 5, set on dev by a rule fixed before the check: keep 10 unless, at 10, a dev null pass or a dev
found row has VIF in (5, 10]; then 5. It fired: 9 dev found rows had VIF in (5, 10] (2 in the name reading,
of one effect; 7 in the id reading, of two effects). Dev-informed, and disclosed as such.

The rule is the same on every fit, real or null: the nulls (bfit.py's decoy, log flip and player flip runs)
are held to the real fit's thresholds. The sign flips are fitted to leave-one-out residuals (bfit.py says
why), so that the real fit's centring of its scores does not make the flips narrower than real sampling; the
split zero atom is not corrected (bfit.py says how it is measured: h_over_real, 0.89 to 0.96 in the class
strata on the smoke reading's flips, draws 0 to 2 of each, round 3).

First failure (first_fail, first_fail_label): the first condition, in CONDS order, that a row fails, as an
index into CONDS (len(CONDS) for a row that passes) and as a label. Halves are refitted only in the strata
where some row passes every other condition at the grid's smallest S (bfit.halves_needed), so a row in a
stratum that was not refitted has no halves to test. If it fails a condition before halves it is ranked and
labelled by that condition as any row. If it passes every condition before halves it is ranked at halves
(index 7), so that it never outranks a row whose halves were refitted and failed, and labelled with the first
other condition it fails followed by " (halves not fitted)": in the real run, by monotonicity, that is
"sibling (halves not fitted)". It never passes; if it failed no other condition, its label would be
"halves (not fitted)".
"""
import math

import numpy as np
import pandas as pd

N_MIN = 200
VIF_MAX = 5.0
L_MIN = 5.0
H_MIN = 5.0
NH_MIN = 30.0
HALF_MIN = 50.0
S_GRID = [0.005, 0.0075, 0.01, 0.0125, 0.015, 0.0175, 0.02, 0.025, 0.03, 0.04, 0.05, 0.06, 0.075, 0.1, 0.15]
JUDGE = ("eff_n", "vif", "eff_logs", "eff_players", "n_h")
CONDS = JUDGE + ("size", "interval", "halves", "sibling")
OTHER_THAN_HALVES = tuple(c for c in CONDS if c != "halves")
FITTED = "halves_fitted"        # checks()'s column beside CONDS: the row's halves were refitted


def judged(t):
    """The five conditions of JUDGE (eff_logs and eff_players with their distinct counts, t.logs and t.players)."""
    return ((t.eff_n >= N_MIN) & (t.vif <= VIF_MAX) & (t.eff_logs >= L_MIN) & (t.logs >= L_MIN)
            & (t.eff_players >= H_MIN) & (t.players >= H_MIN) & (t.n_h >= NH_MIN)).fillna(False).astype(bool)


def clear(t):
    return (((t.lo > 0) & (t.beta > 0)) | ((t.hi < 0) & (t.beta < 0))).fillna(False).astype(bool)


def checks(t, s, sib_pairs):
    """Each condition for each row of t (columns: stratum, unit, beta, lo, hi, eff_n, vif, logs, players, eff_logs,
    eff_players, n_h; beta_h0, beta_h1, eff_h0, eff_h1 for the halves, NaN where not fitted) at size s. sib_pairs:
    a frame (stratum, sib) of sibling strata. Returns a frame of booleans indexed like t: the conditions in CONDS
    order, then FITTED (the row's halves were refitted: beta_h0 and beta_h1 not both NaN), which first_fail and
    first_fail_label read. A row passes when every CONDS column is true (a row whose halves were not fitted fails
    halves)."""
    size = math.log1p(s)
    half = math.log1p(s / 2)
    sign = np.sign(t.beta)
    c = pd.DataFrame(index=t.index)
    c["eff_n"] = (t.eff_n >= N_MIN).fillna(False)
    c["vif"] = (t.vif <= VIF_MAX).fillna(False)
    c["eff_logs"] = ((t.eff_logs >= L_MIN) & (t.logs >= L_MIN)).fillna(False)
    c["eff_players"] = ((t.eff_players >= H_MIN) & (t.players >= H_MIN)).fillna(False)
    c["n_h"] = (t.n_h >= NH_MIN).fillna(False)
    c["size"] = (t.beta.abs() >= size).fillna(False)
    cl = clear(t)
    c["interval"] = cl
    if "beta_h0" in t:
        fitted = ~(t.beta_h0.isna() & t.beta_h1.isna())
        c["halves"] = ((t.eff_h0 >= HALF_MIN) & (t.eff_h1 >= HALF_MIN)
                       & (np.sign(t.beta_h0) == sign) & (np.sign(t.beta_h1) == sign)
                       & (t.beta_h0.abs() >= half) & (t.beta_h1.abs() >= half)).fillna(False).astype(bool)
    else:
        fitted = pd.Series(False, index=t.index)
        c["halves"] = False
    ok = judged(t) & cl & (t.beta.abs() >= half)        # rows that can be a sibling
    sib = t.loc[ok, ["stratum", "unit", "beta"]].rename(columns={"stratum": "sib", "beta": "sbeta"})
    m = t[["stratum", "unit", "beta"]].reset_index().merge(sib_pairs, on="stratum").merge(sib, on=["sib", "unit"])
    m = m[np.sign(m.beta) == np.sign(m.sbeta)]
    c["sibling"] = False
    c.loc[np.unique(m["index"].to_numpy()), "sibling"] = True
    out = c[list(CONDS)].astype(bool)
    out[FITTED] = fitted.to_numpy(dtype=bool)
    return out


HALVES = CONDS.index("halves")
NOT_FITTED = " (halves not fitted)"


def _first(c):
    """The CONDS booleans, the first failure as checks() states it (halves failing where not fitted), and which
    rows were not fitted and pass every condition before halves (the module's text)."""
    arr = c[list(CONDS)].to_numpy(dtype=bool)
    rank = np.where(arr.all(axis=1), len(CONDS), np.argmin(arr, axis=1))
    unfit = ~c[FITTED].to_numpy(dtype=bool) if FITTED in c else np.zeros(len(arr), bool)
    return arr, rank, unfit & (rank == HALVES)


def first_fail(c):
    """Per row of checks()'s frame: the index into CONDS of the first condition failed (len(CONDS) if none), the
    rank of the row's furthest progress. checks() fails halves where they were not fitted, so a row whose
    halves were not fitted and that passes every condition before halves is ranked at halves (it never
    passes). The rank reads the CONDS columns only: FITTED changes first_fail_label's label, not the rank."""
    return _first(c)[1]


def first_fail_label(c):
    """Per row of checks()'s frame: the first condition failed as a label: CONDS's name, or "passes"; for a row
    ranked at halves whose halves were not fitted, the first other condition it fails followed by
    NOT_FITTED (in the real run "sibling (halves not fitted)"), or "halves (not fitted)" if it fails no other."""
    arr, rank, unfit = _first(c)
    lab = np.array([CONDS[i] if i < len(CONDS) else "passes" for i in rank], dtype=object)
    for r in np.flatnonzero(unfit):
        other = [i for i in range(HALVES + 1, len(CONDS)) if not arr[r, i]]
        lab[r] = CONDS[other[0]] + NOT_FITTED if other else "halves (not fitted)"
    return lab


def needs_halves(t, s_min, sib_pairs):
    """Rows passing every condition but the halves at the smallest S: only their strata need halves refitted."""
    c = checks(t.assign(beta_h0=np.nan, beta_h1=np.nan, eff_h0=np.nan, eff_h1=np.nan), s_min, sib_pairs)
    return c[list(OTHER_THAN_HALVES)].all(axis=1)
