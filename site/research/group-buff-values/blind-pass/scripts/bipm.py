"""Exact least absolute deviations for the blind fit (issue #344, method v3).

The fit of one stratum is

    minimise  sum_i | y_i - alpha[grp_i] - sum_j X_ij beta_j |

over the drift intercepts alpha (one per gap bucket and kind of hit) and the
effect columns beta (X_ij in {-1, 0, +1}: lost, no change, gained). v1 solved
it coordinate by coordinate and stopped at a sweep cap short of the optimum;
where two columns overlap, where they stopped depended on the order of the
updates. Here it is solved exactly, as a linear programme, by the primal-dual
interior point method with Mehrotra's predictor-corrector (Koenker and Ng's
"Frisch-Newton" algorithm, R quantreg's rq.fit.fnb), and certified: the dual
solution d (|d_i| <= 1, X'd = 0) gives the lower bound y'd on the optimum, so
primal - dual bounds how far the answer can be from the true minimum. The
relative gap is (primal - dual) / max(primal, GAP_FLOOR x sum |y|), and the
gates read its absolute value (certificate(), fit_certified()). Where the
iterates' own duals fall short, purify() seeks the dual complementary to the
answer, alternating between X'd = 0 and the box |d_i| <= 1 from the best
certificate's d (lad() says when).

Clusters. influence() is each cluster's one-step move of the coefficients,
J^-1 S_g (S_g the cluster's score sum, J the kernel curvature). sandwich() is
the cluster-robust variance built from it (logs as clusters, CR1 at the
stratum's cluster count), and cluster_factor() takes a column's se to its own
cluster count. loo_residuals() takes the move to the pairs, with
loo_factor()'s curvature (J plus one pseudo-pair per coefficient): each
pair's residual with its own cluster left out, which bfit.py's sign-flip
nulls flip (bfit.py says why). Where a coefficient is held within ATOM of 0
by the atom of y exactly 0, the one step, which sees no kink, would move it;
a pair whose row's coefficients are all so held keeps its real residual
(loo_residuals() says why). The pseudo-pair, that held-row rule and
cluster_factor() are dev-informed (chosen on the smoke reading) and
disclosed as such.

Identifiability. A column whose pairs are also explained by other columns
(nested in another's changes, or a sum of others) has no estimate of its own,
whatever the solver returns. eff_n(j) = 1 / [(X'X)^-1]_jj (drift intercepts
in X) is the number of pairs that measure column j apart from every other
column: n for a column orthogonal to the rest, n_A - n_B and about
n_B (1 - n_B / n_A) for B nested in A, about 0 for a column that is a sum of
others. The fit judges a column only where eff_n is large enough.

Numbers. X'QX is accumulated from the products of each pair's entries (upper
triangle only), solved by a Cholesky factor of the matrix scaled to a unit
diagonal plus a ridge on that scale, always added: the first of RIDGES
(1e-12, 1e-10, 1e-8, 1e-6) at which it factors (eff_n's factor: the first
of EFF_RIDGES, from 1e-10; xtx()).
Triangular solves go block by block (numpy has no triangular solver).
"""
import contextlib
import math
import multiprocessing
import time

import numpy as np

CHUNK = 12_000_000          # pair products built per chunk
QCHUNK = 50_000_000         # products weighted per chunk in AQAt
BLOCK = 128                 # triangular solve block size
RIDGES = (1e-12, 1e-10, 1e-8, 1e-6)
EFF_RIDGE = 1e-10
STALL = 3                   # certificates in a row with no better one before lad() stops
GAP_FLOOR = 1e-6            # the relative gap's denominator is at least this times sum |y| (certificate())


class Design:
    """The stratum's design: k effect columns (CSC: rows, signs, colptr) and
    one drift intercept per drift group present."""

    def __init__(self, y, grp, ngrp, rows, sgn, colptr):
        self.y = np.asarray(y, dtype=np.float64)
        n = len(self.y)
        k = len(colptr) - 1
        self.k, self.n = k, n
        col = np.repeat(np.arange(k, dtype=np.int64), np.diff(colptr))
        grp = np.asarray(grp, dtype=np.int64)
        self.gpresent = np.unique(grp)
        gmap = np.full(ngrp, -1, dtype=np.int64)
        gmap[self.gpresent] = np.arange(len(self.gpresent))
        self.ngrp = ngrp
        self.grp = grp
        er = np.concatenate([np.asarray(rows, dtype=np.int64), np.arange(n, dtype=np.int64)])
        ec = np.concatenate([col, k + gmap[grp]])
        es = np.concatenate([np.asarray(sgn, dtype=np.float64), np.ones(n)])
        o = np.lexsort((ec, er))
        self.er, self.ec, self.es = er[o], ec[o], es[o]
        del er, ec, es, col, o                  # the unsorted copies, freed before the products are built
        self.p = p = k + len(self.gpresent)
        m = np.bincount(self.er, minlength=n).astype(np.int64)
        st = np.r_[0, np.cumsum(m)[:-1]]
        # entry t (row r, place i in the row) pairs with places i..m_r-1: m_r - i products
        place = np.arange(len(self.er), dtype=np.int64) - st[self.er]
        cnt = m[self.er] - place
        del place, st
        cum = np.cumsum(cnt)
        self.nprod = int(cum[-1]) if len(cum) else 0
        cdt = np.int32 if p * p < 2 ** 31 else np.int64
        # filled in place a chunk at a time: the arrays that joining the chunks gave, without both at once
        self.prow = np.empty(self.nprod, np.int32)
        self.pcode = np.empty(self.nprod, cdt)
        self.psg = np.empty(self.nprod, np.int8)
        a = 0
        E = len(self.er)
        while a < E:
            base = int(cum[a - 1]) if a else 0
            b = int(np.searchsorted(cum, base + CHUNK, side="right"))
            b = max(b, a + 1)
            c = cnt[a:b]
            e1 = np.repeat(np.arange(a, b, dtype=np.int64), c)
            off = np.arange(len(e1), dtype=np.int64) - np.repeat(np.cumsum(c) - c, c)
            e2 = e1 + off
            end = base + len(e1)
            self.prow[base:end] = self.er[e1].astype(np.int32)
            self.pcode[base:end] = (self.ec[e1] * p + self.ec[e2]).astype(cdt)
            self.psg[base:end] = (self.es[e1] * self.es[e2]).astype(np.int8)
            a = b

    def Av(self, v):
        """X'v (length p)."""
        return np.bincount(self.ec, weights=self.es * v[self.er], minlength=self.p)

    def Atv(self, u):
        """X u (length n)."""
        return np.bincount(self.er, weights=self.es * u[self.ec], minlength=self.n)

    def AQAt(self, q):
        """X' diag(q) X (p x p), the products' weights taken a chunk at a time."""
        U = np.zeros(self.p * self.p)
        for a in range(0, len(self.prow), QCHUNK):
            w = q[self.prow[a:a + QCHUNK]]
            w *= self.psg[a:a + QCHUNK]
            U += np.bincount(self.pcode[a:a + QCHUNK], weights=w, minlength=self.p * self.p)
        U = U.reshape(self.p, self.p)
        M = U + U.T
        M[np.diag_indices(self.p)] -= np.diag(U)
        return M

    def by_cluster(self, v, cluster, ncl):
        """S[:, g] = sum over the rows i of cluster g of x_i v_i (p x ncl)."""
        c = np.asarray(cluster, dtype=np.int64)[self.er]
        return np.bincount(self.ec * ncl + c, weights=self.es * v[self.er],
                           minlength=self.p * ncl).reshape(self.p, ncl)


def design_bytes(rows, n, k, grp):
    """A fit's peak private memory in bytes, estimated before its Design is built, for the run's memory gate
    (Gate): n pairs, the k effect columns' row indices rows, the pairs' drift groups grp. 9 bytes per product
    kept (prow and pcode int32, psg int8; a row of m entries, its drift intercept's included, has m (m + 1) / 2
    products; pcode is int64 only where p > 46,340, where 64 p^2 alone is over 128 GiB); the larger of 48 bytes
    per product of the chunk Design is building (at most CHUNK: e1, off, e2 and each statement's temporaries)
    and 16 per product of the chunk AQAt weighs (at most QCHUNK: the weights and bincount's int64 copy of
    pcode), never both at once; 80 per entry (Design's sorted copies and the counters it builds the products
    with); and 64 per cell of a p x p matrix (X'QX as it is summed, its factors, the kernel matrix). Not
    counted: what the caller built before the gate (bfit.design's arrays, bjob's split columns). Measured (round
    4's review; tracemalloc, a fit's peak above its start): over 576 fits on the two dev readings (the real
    run, draw 0 of the decoys and of both flips, halves included, and every same-job refit), the estimate was
    1.18 to 1.81 times the peak; on the two largest decoy fits of a stand-in 9 times dev's size (the process's
    peak private bytes above its own), 1.18 and 1.19 times."""
    m = np.bincount(rows, minlength=n).astype(np.int64) + 1
    p = k + len(np.unique(grp))
    nprod = int((m * (m + 1) // 2).sum())
    tmp = max(48 * min(nprod, CHUNK), 16 * min(nprod, QCHUNK))     # Design's chunk, or AQAt's
    return int(9 * nprod + tmp + 80 * int(m.sum()) + 64 * p * p)


class Gate:
    """The run's memory gate, one for a pool's workers (made before the pool, given to each worker as it
    starts). A fit holds its design_bytes() of the budget from just before its Design is built until it returns;
    it waits while the fits holding would go over the budget with it, unless none is holding (a fit over the
    budget runs alone, so nothing waits for ever: every fit holding returns). It decides when a fit runs,
    never what it computes. budget: bytes; 0 or None: no gate (hold() does nothing)."""

    def __init__(self, budget):
        self.budget = int(budget or 0)
        if self.budget > 0:
            self.cond = multiprocessing.Condition()
            self.held = multiprocessing.Value("q", 0, lock=False)     # bytes held, under cond
            self.count = multiprocessing.Value("i", 0, lock=False)    # fits holding, under cond

    @contextlib.contextmanager
    def hold(self, need):
        if self.budget <= 0:
            yield
            return
        need = int(need)
        with self.cond:
            while self.count.value and self.held.value + need > self.budget:
                self.cond.wait()
            self.held.value += need
            self.count.value += 1
        try:
            yield
        finally:
            with self.cond:
                self.held.value -= need
                self.count.value -= 1
                self.cond.notify_all()


class Chol:
    """Solves M x = r for a symmetric positive semi-definite M: Cholesky of M
    scaled to a unit diagonal plus a ridge on that scale, the first of ridges
    at which it factors; a ridge, at least the first (1e-12 for RIDGES), is
    always added."""

    def __init__(self, M, ridges=RIDGES):
        p = M.shape[0]
        d = np.diag(M).copy()
        self.sc = 1.0 / np.sqrt(np.maximum(d, max(float(d.max()) * 1e-14, 1e-300)))
        Ms = M * self.sc[:, None] * self.sc[None, :]
        I = np.eye(p)
        for ridge in ridges:
            try:
                self.L = np.linalg.cholesky(Ms + ridge * I)
                self.ridge = ridge
                break
            except np.linalg.LinAlgError:
                continue
        else:
            raise np.linalg.LinAlgError("not factorisable at any ridge")
        self.p = p
        self.blocks = [(a, min(a + BLOCK, p)) for a in range(0, p, BLOCK)]
        self.binv = [np.linalg.inv(self.L[a:b, a:b]) for a, b in self.blocks]

    def fwd(self, R):
        """L X = R."""
        L = self.L
        X = np.empty_like(R)
        for (a, b), bi in zip(self.blocks, self.binv):
            r = R[a:b]
            if a:
                r = r - L[a:b, :a] @ X[:a]
            X[a:b] = bi @ r
        return X

    def bwd(self, R):
        """L' X = R."""
        L = self.L
        X = np.empty_like(R)
        for (a, b), bi in zip(reversed(self.blocks), reversed(self.binv)):
            r = R[a:b]
            if b < self.p:
                r = r - L[b:, a:b].T @ X[b:]
            X[a:b] = bi.T @ r
        return X

    def __call__(self, R):
        sc = self.sc if R.ndim == 1 else self.sc[:, None]
        return self.bwd(self.fwd(R * sc)) * sc

    def diag_inv(self):
        """diag(M^-1) (of the ridged matrix)."""
        Li = self.fwd(np.eye(self.p))
        return (Li * Li).sum(axis=0) * self.sc ** 2


def _step(v, dv):
    neg = dv < 0
    if not neg.any():
        return 1e20
    return float(np.min(-v[neg] / dv[neg]))


def certificate(D, coef, d, CX):
    """A dual point that is exactly feasible, and the gap it proves: d projected
    onto X'd = 0 (least squares, through X'X's factor CX) and scaled into
    [-1, 1] (scaling keeps X'd = 0). Any such d gives y'd <= the optimum, so
    primal - y'd bounds the fit's distance from the true minimum. The relative
    gap divides it by max(primal, GAP_FLOOR x sum |y|). A stratum fitted
    exactly or nearly so (a small one with at least as many parameters as
    distinct rows) has a primal near 0 (2.2e-13 in a stand-in at 9 times dev's
    size) and a gap of the same tiny size, which over the primal alone reads
    1.0 however close to the optimum the fit is; the floor measures it against
    the data's own size (sum |y|, the objective at coef = 0) instead. Where the
    primal is GAP_FLOOR x sum |y| or more, as in every ordinary stratum, the
    floor changes nothing. Rounding and the projection's leftover X'd can make
    the gap a little negative; it is compared by its absolute value. Returns
    res, d, primal, dual, the relative gap (signed) and max |X'd|."""
    res = D.y - D.Atv(coef)
    primal = float(np.abs(res).sum())
    d1 = d - D.Atv(CX(D.Av(d)))
    d2 = d1 / max(1.0, float(np.abs(d1).max()))
    dual = float(D.y @ d2)
    den = max(primal, GAP_FLOOR * float(np.abs(D.y).sum()), 1e-300)
    return res, d2, primal, dual, (primal - dual) / den, float(np.abs(D.Av(d2)).max())


PURIFY_THR = (1e-11, 1e-9, 1e-7)    # zero-set thresholds tried by purify(), times max(1, max |y|)
PURIFY_ROUNDS = 30                  # purify()'s alternations between X'd = 0 and the box


def purify(D, coef, CX, d0=None):
    """The dual complementary to coef, sought where the certificate needs it: Z the pairs whose |residual| is
    at most a threshold (PURIFY_THR, each tried), d = sign(e) off Z, and on Z a d_Z in [-1, 1] with
    X_Z'd_Z = -X_N'd_N (so X'd = 0). It starts from d0 (lad() passes its best certificate's d) clipped to
    [-1, 1] on Z, 0 on Z without d0, and alternates up to PURIFY_ROUNDS times between the two sets: the
    least-change step onto X'd = 0, moving d on Z only (d + q X S(-X'd), q the indicator of Z, S the factor of
    X_Z'X_Z, ridged where Z spans too little: at the optimum the system is consistent, the objective being
    flat along any direction Z leaves free), and the clip of d_Z into [-1, 1]. It ends on a step onto X'd = 0
    (or as soon as one leaves d in the box) and calls certificate(). If coef is optimal and Z its zero set, a
    complementary dual exists and the alternation (projections between two convex sets that meet) approaches
    it, so the gap goes to 0. One least-norm step from 0 alone, as before, need not stay in the box: with many
    y-atoms at 0 off the model's values (repeated hit sizes; synthetic n 8000, p 11, 40% of y exactly 0) it
    left max |d_Z| 2.5 and a relative gap of 0.60 at the exact optimum, where the alternation from the IPM's
    dual certifies it. Returns the best of certificate()'s tuples (the smallest |relative gap|) and coef
    (unchanged)."""
    res = D.y - D.Atv(coef)
    top = max(1.0, float(np.abs(D.y).max()))
    sgn = np.sign(res)
    best = None
    for thr in PURIFY_THR:
        Z = np.abs(res) <= thr * top
        if not Z.any():
            continue
        q = Z.astype(np.float64)
        try:
            S = Chol(D.AQAt(q))
        except np.linalg.LinAlgError:
            continue
        base = np.where(Z, 0.0 if d0 is None else np.clip(d0, -1.0, 1.0), sgn)
        for r in range(PURIFY_ROUNDS + 1):
            d = base + q * D.Atv(S(-D.Av(base)))          # onto X'd = 0, d moved on Z only
            if r == PURIFY_ROUNDS or float(np.abs(d).max()) <= 1.0:
                break
            base = np.where(Z, np.clip(d, -1.0, 1.0), sgn)  # into the box
        cert = certificate(D, coef, d, CX)
        if best is None or abs(cert[4]) < abs(best[4]):
            best = cert
    if best is None:
        raise np.linalg.LinAlgError("purify: no zero set")
    return best, coef


def lad(D, eps=1e-13, maxit=400, tol=1e-8, fallback=None, CX=None):
    """Exact LAD of D's design. Once the solver's own gap is under 1e-6 of the
    scale, every iterate is certified (certificate()) and the best (smallest
    |relative gap|) kept. The solver stops when one proves a |relative gap| of
    tol or less, when its own gap is eps (1e-13) of the scale or less (below 0
    included, as rounding takes it: on dev this test alone ended 74 of 4,172
    fits, each with that gap below 0, all certified), when STALL certificates
    in a row bring no better one, at maxit (400) iterations, or on a numerical
    breakdown.
    The start is rq.fit.fnb's: x = 1/2 (s = 1 - x), the dual from least
    squares, and its residual r split into the dual slacks z = max(r, 0) and
    w = max(-r, 0). Each step weighs pair i by q_i = 1 / (z_i/x_i + w_i/s_i).
    x and s stay above 0 (every accepted step keeps them so), so q_i's
    denominator is 0 only where z_i = w_i = 0, at the start where r_i is
    exactly 0. There the pair has no curvature from either bound and x_i
    (1/2) is free, not at a bound, so q_i = 0 would be wrong; the solver used
    to stop at its first step. Both slacks are set to the mean |r| there
    (z_i - w_i = r_i holds, so the start stays dual feasible; where every r_i
    is 0 the start is the optimum, certified before any step), as quantreg's
    lpfnb raises both by its eps where |r_i| < eps; only exact zeros are
    touched, so every other start is as it was. An exact zero arises where,
    for one, a drift group's pairs all have y exactly 0 and no effect column
    (least squares then puts its intercept at exactly 0), as can happen in a
    small stratum (on the 9x stand-in a small stratum stopped at its first
    iteration, and the real fit printed a divide-by-zero RuntimeWarning at
    q). In round 3's synthetic checks such a group (1 or 3 pairs) in an
    ordinary design made every fit warn and need its jittered second attempt,
    and of 300 strata fitted exactly (3 distinct rows and such a group, each
    9 times) 167 failed the certificate; with the mean-|r| slacks every one
    was certified at its first attempt, with no warning. No stratum of the
    smoke reading's real fit has an exact zero at its start (round 3; round
    3's check found none in the flips' and the decoys' draw 0 either).
    (In a degenerate end-game, with fewer pairs on the optimal face than
    parameters, X'QX's weights come to span more than double precision holds;
    the iterates then drift off A x = b and the certificate worsens.)
    Returns, for the best iterate: beta (effect columns), alpha (per drift
    group, 0 where absent), res, d (the certifying dual: in [-1, 1], X'd = 0),
    primal and dual objectives, rel_gap, dual infeasibility (max |X'd| over
    sqrt(n)), the iteration it came from (best_it); and the iterations run,
    seconds and the ridges used. With fallback, a best certificate whose
    |relative gap| is over fallback is replaced by purify()'s (started from
    that certificate's d) when that one's is smaller. CX: X'X's factor, if
    the caller has it."""
    t0 = time.time()
    n = D.n
    y = D.y
    c = -y
    u = np.ones(n)
    x = np.full(n, 0.5)
    b = D.Av(x)
    s = u - x
    if CX is None:
        CX = Chol(D.AQAt(np.ones(n)))
    yv = CX(D.Av(c))
    r = c - D.Atv(yv)
    z = np.maximum(r, 0.0)
    w = z - r
    flat = z + w == 0.0                     # r_i exactly 0: no slack on either side, q_i infinite (the docstring)
    if flat.any():
        z[flat] = w[flat] = float(np.abs(r).mean())
    bt = 0.99995
    gap = float(c @ x - yv @ b + w @ u)
    scale = max(1.0, float(np.abs(y).sum()))
    it = 0
    ridges = set()
    best = None                             # (yv, certificate, iteration)
    stall = 0
    while it < maxit:
        if gap <= 1e-6 * scale:
            cert = certificate(D, -yv, 2 * x - 1, CX)
            if best is None or abs(cert[4]) < abs(best[1][4]):
                best = (yv.copy(), cert, it)
                stall = 0
            else:
                stall += 1
            if abs(cert[4]) <= tol or gap <= eps * scale or stall >= STALL:
                break
        it += 1
        q = 1.0 / (z / x + w / s)
        if not np.isfinite(q).all():
            break
        r = z - w
        rp = b - D.Av(x)                    # rounding moves x off A x = b: each step takes it back
        rhs = D.Av(q * r) + rp
        try:
            S = Chol(D.AQAt(q))
        except np.linalg.LinAlgError:
            break
        ridges.add(S.ridge)
        dy = S(rhs)
        dx = q * (D.Atv(dy) - r)
        ds = -dx
        dz = -z * (dx / x + 1.0)
        dw = -w * (ds / s + 1.0)
        fp = min(bt * min(_step(x, dx), _step(s, ds)), 1.0)
        fd = min(bt * min(_step(w, dw), _step(z, dz)), 1.0)
        if min(fp, fd) < 1.0:
            mu = float(z @ x + w @ s)
            g = float((z + fd * dz) @ (x + fp * dx) + (w + fd * dw) @ (s + fp * ds))
            mu = mu * (g / mu) ** 3 / (2 * n)
            dxdz = dx * dz
            dsdw = ds * dw
            xinv = 1.0 / x
            sinv = 1.0 / s
            xi = mu * (xinv - sinv)
            rhs = rhs + D.Av(q * (dxdz - dsdw - xi))
            dy = S(rhs)
            dx = q * (D.Atv(dy) + xi - r - dxdz + dsdw)
            ds = -dx
            dz = mu * xinv - z - xinv * z * dx - dxdz
            dw = mu * sinv - w - sinv * w * ds - dsdw
            fp = min(bt * min(_step(x, dx), _step(s, ds)), 1.0)
            fd = min(bt * min(_step(w, dw), _step(z, dz)), 1.0)
        nx, ns, ny, nw, nz = x + fp * dx, s + fp * ds, yv + fd * dy, w + fd * dw, z + fd * dz
        ngap = float(c @ nx - ny @ b + nw @ u)
        if not (np.isfinite(ngap) and np.isfinite(nx).all() and np.isfinite(ny).all()
                and (nx > 0).all() and (ns > 0).all() and (nz >= 0).all() and (nw >= 0).all()):
            break
        x, s, yv, w, z, gap = nx, ns, ny, nw, nz, ngap
    last = certificate(D, -yv, 2 * x - 1, CX)
    if best is None or abs(last[4]) < abs(best[1][4]):
        best = (yv.copy(), last, it)
    yv, cert, best_it = best
    coef = -yv
    purified = False
    if fallback is not None and abs(cert[4]) > fallback:
        try:
            pc, pbeta = purify(D, coef, CX, cert[1])
            if abs(pc[4]) < abs(cert[4]):
                coef, cert, purified = pbeta, pc, True
        except np.linalg.LinAlgError:
            pass
    out = _result(D, coef, cert)
    out.update({"best_it": best_it, "purified": purified, "it": it, "secs": time.time() - t0,
                "ridges": sorted(ridges)})
    return out


def _result(D, coef, cert):
    res, d, primal, dual, rel, infeas = cert
    alpha = np.zeros(D.ngrp)
    alpha[D.gpresent] = coef[D.k:]
    return {"coef": coef, "beta": coef[:D.k], "alpha": alpha, "res": res, "d": d, "primal": primal,
            "dual": dual, "rel_gap": rel, "dual_infeas": infeas / max(1.0, float(np.sqrt(D.n)))}


EFF_RIDGES = (EFF_RIDGE, 1e-8, 1e-6)


def xtx(D, M=None):
    """X'X's two factors (drift intercepts in X): (for the certificate's projection, the smallest ridge that
    factors, RIDGES; for eff_n and the information weights, the ridge EFF_RIDGE (a larger one of EFF_RIDGES
    only where it fails to factor) on the unit-diagonal scale, so that columns that (nearly) repeat others get
    eff_n near 0, not noise)."""
    M = D.AQAt(np.ones(D.n)) if M is None else M
    return Chol(M), Chol(M, ridges=EFF_RIDGES)


def fit_certified(D, CX, gap_ok, infeas_ok, seed, jitter=1e-12):
    """lad(), its certificate gated: |relative gap| <= gap_ok (certificate(): the gap over max(primal,
    GAP_FLOOR x sum |y|); a negative gap comes only from rounding or a dual that is not quite feasible, so its
    size is what counts) and max |X'd| / sqrt(n) <= infeas_ok. lad() falls back to purify() when its best
    iterate misses the gap; if the gate still fails, one refit with y jittered by jitter x max |y| (uniform,
    seeded), certified on the original y. Returns the fit (with "attempts": 1 or 2, and "certified") whichever
    passes first, else the one with the smaller |relative gap|."""
    f = lad(D, fallback=gap_ok, CX=CX)
    f["attempts"] = 1
    f["certified"] = abs(f["rel_gap"]) <= gap_ok and f["dual_infeas"] <= infeas_ok
    if f["certified"]:
        return f
    import copy
    Dj = copy.copy(D)
    rng = np.random.default_rng(seed)
    Dj.y = D.y + jitter * max(1.0, float(np.abs(D.y).max())) * rng.uniform(-1.0, 1.0, D.n)
    fj = lad(Dj, fallback=gap_ok, CX=CX)
    g = _result(D, fj["coef"], certificate(D, fj["coef"], fj["d"], CX))
    for k in ("best_it", "purified", "it", "secs", "ridges"):
        g[k] = fj[k]
    g["attempts"] = 2
    g["certified"] = abs(g["rel_gap"]) <= gap_ok and g["dual_infeas"] <= infeas_ok
    if g["certified"] or abs(g["rel_gap"]) < abs(f["rel_gap"]):
        g["secs"] += f["secs"]
        return g
    f["attempts"] = 2
    return f


def eff_n(D, CE=None):
    """1 / [(X'X)^-1]_jj for the effect columns (drift intercepts in X), on the
    unit-diagonal scale with the ridge EFF_RIDGE (a larger one of EFF_RIDGES
    only where it fails to factor; CE: xtx()'s second factor); and that
    factor."""
    CE = Chol(D.AQAt(np.ones(D.n)), ridges=EFF_RIDGES) if CE is None else CE
    return 1.0 / CE.diag_inv()[:D.k], CE


def _phi_inv(p):
    from statistics import NormalDist
    return NormalDist().inv_cdf(p)


def _betacf(a, b, x, itmax=400, eps=3e-16):
    """The continued fraction of the regularised incomplete beta (modified Lentz)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, itmax + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1.0) < eps:
            break
    return h


def betainc(a, b, x):
    """The regularised incomplete beta I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lb) * _betacf(b, a, 1 - x) / b


def t_cdf(t, df):
    p = 0.5 * betainc(df / 2, 0.5, df / (df + t * t))
    return 1 - p if t > 0 else p


def t_ppf(q, df):
    """The q quantile of Student's t with df > 0 (not necessarily whole) degrees of freedom, by bisection;
    within 1e-7 of the tables (df 1 to 1e6) where checked."""
    if q == 0.5:
        return 0.0
    if q < 0.5:
        return -t_ppf(1 - q, df)
    lo, hi = 0.0, 1.0
    while t_cdf(hi, df) < q:
        hi *= 2
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_cdf(mid, df) < q:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-12 * max(1.0, hi):
            break
    return (lo + hi) / 2


ATOM = 1e-9                 # |residual| at or under this is at an atom (LAD's basis, repeated hit sizes)
H_FLOOR = 1e-4              # the kernel half-width's floor, in log units


def hs_bandwidth(e, n, alpha=0.05):
    """The kernel half-width in residual units: Hall and Sheather's bandwidth at
    the median, times min(sd, IQR / 1.34) (quantreg's summary.rq), the spread
    taken over the residuals off the atoms: LAD puts p residuals at exactly 0
    and repeated hit sizes put many more there, which can take the IQR to 0.
    At least H_FLOOR."""
    z = _phi_inv(1 - alpha / 2)
    phi0 = 0.3989422804014327
    hp = min(n ** (-1 / 3) * z ** (2 / 3) * (1.5 * phi0 ** 2) ** (1 / 3), 0.49)
    off = e[np.abs(e) > ATOM]
    if len(off) < 4:
        return H_FLOOR
    q75, q25 = np.percentile(off, [75, 25])
    kappa = min(float(np.std(off)), float(q75 - q25) / 1.34)
    return max(kappa * (_phi_inv(0.5 + hp) - _phi_inv(0.5 - hp)), H_FLOOR)


def kernel_matrix(D, fit, h):
    """J, Powell's kernel estimate of the fit's curvature: the sum over the pairs with |e_i| <= h of
    x_i x_i' / (2h) (p x p: the effect columns and the drift intercepts). The sandwich's bread (sandwich())
    and, with one pseudo-pair per coefficient, the one-step's (loo_factor())."""
    return D.AQAt((np.abs(fit["res"]) <= h).astype(np.float64) / (2 * h))


def influence(D, fit, cluster, ncl, C):
    """Each cluster's one-step influence on all p coefficients (effect columns and drift intercepts):
    Delta[:, g] = J^-1 S_g, S_g = sum over cluster g's pairs of x_i d_i / 2 (d the certifying dual, so the
    S_g sum to X'd / 2 = 0), through C, a factor of J (kernel_matrix()). Leaving cluster g out moves the
    coefficients by about -Delta[:, g]: the other clusters' scores sum to -S_g at the fit, and one Newton step
    from there, with J for the curvature, is J^-1 (-S_g). cluster: each pair's cluster number in 0..ncl-1.
    Returns Delta (p x G, one column per cluster present, in order) and present (ncl booleans). sandwich() is
    this, scaled; loo_residuals() takes it to the pairs."""
    cluster = np.asarray(cluster, dtype=np.int64)
    present = np.bincount(cluster, minlength=ncl) > 0
    return C(D.by_cluster(fit["d"] / 2, cluster, ncl)[:, present]), present


def sandwich(D, fit, cluster, ncl, h, C=None):
    """The cluster-robust sandwich for the LAD coefficients: V = J^-1 (sum_g S_g S_g') J^-1 x G / (G - 1),
    S_g = sum over cluster g's pairs of x_i d_i / 2 (the certifying dual: sign(e) / 2 off the basis, so the
    scores sum to 0 as at the optimum), J = Powell's kernel sum over |e_i| <= h of x_i x_i' / (2h)
    (kernel_matrix(); C its factor, if the caller has it), G the clusters present. Its rows are influence()'s
    for the effect columns, times sqrt(G / (G - 1)). Returns se (effect columns), the k x G matrix whose row
    products give the covariances (cov(j, l) = R_j . R_l), J's ridge and G. The se is CR1 at the stratum's G;
    cluster_factor() takes a column's to its own cluster count, and the se the rules read is this one times
    that factor (bfit.py's for every "all" fit, bjob.py's for its refits)."""
    C = Chol(kernel_matrix(D, fit, h)) if C is None else C
    R, present = influence(D, fit, cluster, ncl, C)
    G = int(present.sum())
    R = R[:D.k]
    R *= math.sqrt(G / (G - 1)) if G > 1 else np.inf
    return np.sqrt((R * R).sum(axis=1)), R, C.ridge, G


def cluster_factor(df, G):
    """The small-cluster correction of a column's se: sqrt((G_c / (G_c - 1)) / (G / (G - 1))), G_c = df + 1
    the column's own cluster count (df = max(min(eff_logs, logs) - 1, 1), its t interval's degrees of
    freedom) and G the clusters present in its fit (sandwich()'s). sandwich()'s G / (G - 1) counts every log
    in the stratum, but a column's scores are centred over the logs that carry its information, so its meat
    runs low by about 1 - 1 / G_c; this restores it (CR1 at the column's own cluster count, read with
    t(G_c - 1)). At least 1 (G_c <= G) and at most sqrt(2) (G_c >= 2). df: a number or an array; G: an int.
    inf where G <= 1, as sandwich()'s se.
    CR1 at the column's own cluster count, read with t(G_c - 1), is the few-clusters recipe (Cameron, Gelbach
    and Miller 2008; Cameron and Miller 2015). Dev-informed (added after round 2's smoke check), disclosed as
    such: on the smoke reading's log flips (three draws, on the leave-one-out bases) the share of judged rows
    off the atom with |beta| / se > 1.96 rose as min(eff_logs, logs) fell, 7.42% of 1,482 rows in [5, 8),
    5.85% of 2,582 in [8, 12) and 5.49% of 2,057 in [12, 20) (6.09% of all 6,211), as se narrowed by about
    sqrt(1 - 1 / G_c) would make it. With the factor the same draws gave 6.21%, 5.00% and 4.76% (5.20% of
    all), and the player flips' 5.91%, 5.14% and 5.56% (5.55% of 6,199) became 4.82%, 4.41% and 5.22%
    (4.87%); over the smoke real fit's 2,177 judged rows the factor came to 1.007 to 1.104, median 1.038
    (round 3)."""
    df = np.asarray(df, dtype=np.float64)
    if G <= 1:
        return np.full(df.shape, np.inf)
    return np.sqrt((df + 1.0) / df * ((G - 1.0) / G))


LOO_PSEUDO = 1.0            # pseudo-pairs per coefficient in the one-step's kernel window (loo_factor())
LOO_BLOCK = 512             # clusters per solve in loo_residuals()


def loo_factor(D, J, h):
    """The one-step's curvature for loo_residuals(), factored: J (kernel_matrix()) plus LOO_PSEUDO / (2h) on
    the diagonal, as if each coefficient had LOO_PSEUDO more pair inside the kernel window. Why: J can be
    singular. A column whose pairs all miss the window (where the optimum is flat in it, the solver's answer
    keeps them off 0; on the smoke reading 97 of normal direct's 635 effect columns (639 coefficients with
    the 4 drift intercepts) had fewer than 5 pairs inside it, 2 none), or columns that coincide inside it,
    leave J no curvature in their direction; Chol's ridge on its unit-diagonal scale then lets the step there
    blow up. With plain J the largest residual move (max over the pairs of |e_loo - e|, by log or by player)
    came to 2.7e8 to 3e21 in 18 of the smoke reading's 36 strata, all four class strata among them; with the
    pseudo-pair, to 0.017 to 0.17 in every stratum (round 3's sweep of round 2's smoke fit). A direction J
    misses moves by at most about h per unit of score imbalance, the next kink being at least h away. Through
    J's coupling the pseudo-pair damps the other columns' steps too. Two measures compare a judged column's
    one-step moves with the pseudo-pair against plain J's, in each (stratum, clustering) case where plain J's
    step does not blow up (its coefficient moves stay under 1 in size): the moves' rms over the clusters, over
    plain J's; and the largest change in any one cluster's move, over the column's largest move under plain J.
    In round 2's check (smoke normal tick cold, 116 judged columns, and normal direct cold, 4; by log and by
    player: 4 cases) the first's median over a case's judged columns came to 0.89 to 0.97 (0.82 to 1.08 column
    by column) and the second's to 8 to 22% (at most 39%). Over the 23 (stratum, clustering) cases on the smoke
    reading, in 12 strata, where plain J's step does not blow up for that clustering and judged columns exist
    (round 3's sweep, which found round 2's 4 cases as stated), the first's medians came to 0.89 to 0.97 (0.80
    to 1.08 column by column) and the second's to 6 to 22% (at most 48%). Dev-informed (chosen on the smoke
    reading), disclosed as such. The sandwich keeps J as it is."""
    M = J.copy()
    M[np.diag_indices(D.p)] += LOO_PSEUDO / (2 * h)
    return Chol(M)


def loo_residuals(D, fit, cluster, C):
    """Each pair's residual with its own cluster left out, by the one step: e_i + x_i' Delta[:, g(i)]
    (influence(): without cluster g the coefficients are about b - Delta[:, g], so y_i - x_i'(b - Delta[:, g])
    = e_i + x_i' Delta[:, g]), x_i the pair's whole design row (its effect columns with their signs, and its
    drift intercept). cluster: any integer labels, one per pair; C: loo_factor()'s factor. Taken LOO_BLOCK
    clusters at a time, so that no more than a p x LOO_BLOCK block of Delta is held (never an n x G array).
    Why: a LAD fit centres its scores (X'd = 0), so the clusters' score sums at the fit carry about
    1 - 1/G_eff of the sampling variance of a column with no effect (G_eff its effective clusters); a cluster's
    scores taken at coefficients fitted without it are not centred, and restore it. The one step (the curvature
    with loo_factor()'s pseudo-pair, not an exact refit) agrees with exact refits in aggregate, not pair by
    pair (round 2's exact refits on smoke strata). On synthetic data with a known spread (no effect anywhere,
    dependence within clusters) the flips' spread came to 1.075 to 1.091 of the true one on bases from this
    function, where the fit's own residuals times sqrt(n / (n - p)) gave 0.847 to 0.972 (round 2: three
    settings, two log flip and one player flip, 150 data sets x 5 flips each; the columns' mean of the flip
    fits' sd over the true sd). Round 2's check measured it again, apart: 1.071 to 1.093 against 0.834 to
    0.848 (one fixed design of 14 logs, 5.4 effective by pair count, per seed, three seeds; log flips, 300
    data sets x 4 flips each; the spread pooled over its 6 columns with no effect).
    A pair whose row's coefficients (its effect columns and its drift intercept) are all within ATOM of 0 keeps
    its real residual e_i: within ATOM of 0 for a pair at the atom, off 0 for one that is not. Such
    coefficients are held there by the atom of y exactly 0 (log ratio 0, a hit the same size as the one
    before): a kink the one step does not see, and LAD's exact refit without a cluster mostly leaves them
    there. On the smoke reading's normal tick cold (round 2: 421 of its 589 coefficients within ATOM of 0,
    9,189 pairs on such rows, 7,268 of them with a residual within ATOM of 0) exact refits without each of 10
    logs left 33.1% of those logs' pairs within ATOM of 0 (6,216 pairs; a pair on a column with no pair left
    in the refit is not counted); the plain one step left none, this rule 35.5%. Round 2's check, on 10 logs
    of which 7 were the same (6,995 pairs; such a column's coefficient taken as 0), measured 31.1% (exact) and
    32.2% (this rule), and none (the plain one step). Without the rule the flips turned that atom into a cloud
    of tiny values: the flip fits' kernel half-width (hs_bandwidth() takes its spread off the atoms) came to
    0.37 of the real fit's there, and the median se over its judged rows to 0.67 of the real fit's; with it,
    0.84 and 0.87 (log flip) and 0.95 and 0.93 (player flip). Where no row has every coefficient within ATOM
    of 0 (every class stratum of the smoke reading) the rule changes nothing. Dev-informed (chosen on the
    smoke reading), disclosed as such."""
    _, cl = np.unique(np.asarray(cluster, dtype=np.int64), return_inverse=True)
    G = int(cl.max()) + 1 if len(cl) else 0
    ce = cl[D.er]                                   # each design entry's cluster
    w = D.es * (fit["d"] / 2)[D.er]                 # each entry's score, as by_cluster() weighs it
    move = np.zeros(D.n)
    for a in range(0, G, LOO_BLOCK):
        m = min(LOO_BLOCK, G - a)
        if m == G:
            ent, c = slice(None), ce
        else:
            ent = np.flatnonzero((ce >= a) & (ce < a + m))
            c = ce[ent] - a
        ec = D.ec[ent]
        code = ec * m
        code += c
        S = np.bincount(code, weights=w[ent], minlength=D.p * m).reshape(D.p, m)
        del code
        g = C(S)[ec, c]                             # each entry's coefficient move, in its cluster
        g *= D.es[ent]
        move += np.bincount(D.er[ent], weights=g, minlength=D.n)
        del g
    free = np.bincount(D.er, weights=(np.abs(fit["coef"]) > ATOM)[D.ec], minlength=D.n)
    move[free == 0] = 0.0                           # every coefficient on the row within ATOM of 0
    return fit["res"] + move


def info_cells(D, C, cols, log_of_row, pl_of_row, win_of_row, nlog, npl):
    """Information weights of the effect columns `cols`: row i's share of column j's eff_n is
    (x_i' v_j)^2 / V_jj^2, V = (X'X)^-1 (C its factor), so the shares sum to eff_n. Summed over each (log,
    player, window flag) cell through the cell's Gram matrix over its active columns (the shares are linear in
    X_g'X_g): exact, by GEMM. Rows must come in log order. Returns the sums by log (nlog x len(cols)), by
    player (npl x len(cols)) and by window flag (2 x len(cols))."""
    cols = np.asarray(cols, dtype=np.int64)
    k = len(cols)
    acc_l, acc_p, acc_w = np.zeros((nlog, k)), np.zeros((npl, k)), np.zeros((2, k))
    if not k:
        return acc_l, acc_p, acc_w
    E = np.zeros((D.p, k))
    E[cols, np.arange(k)] = 1.0
    Vc = C(E)
    Vc /= Vc[cols, np.arange(k)][None, :]
    p = D.p
    log_of_row = np.asarray(log_of_row, dtype=np.int64)
    pl_of_row = np.asarray(pl_of_row, dtype=np.int64)
    win_of_row = np.asarray(win_of_row, dtype=np.int64)
    if (np.diff(log_of_row) < 0).any():
        raise ValueError("info_cells: rows not in log order")
    rb = np.flatnonzero(np.r_[True, log_of_row[1:] != log_of_row[:-1], True])
    # each log's products, searched once in prow's own dtype (an int64 key on the int32 prow would copy it)
    qb = np.searchsorted(D.prow, rb.astype(D.prow.dtype))
    for s in range(len(rb) - 1):
        r0 = rb[s]
        q0, q1 = qb[s], qb[s + 1]
        if q0 == q1:
            continue
        pr = D.prow[q0:q1].astype(np.int64)
        key = (pl_of_row[pr] * 2 + win_of_row[pr]) * (p * p) + D.pcode[q0:q1].astype(np.int64)
        uk, inv = np.unique(key, return_inverse=True)
        m = np.bincount(inv, weights=D.psg[q0:q1].astype(np.float64))
        ucell = uk // (p * p)
        cb = np.flatnonzero(np.r_[True, ucell[1:] != ucell[:-1], True])
        L = int(log_of_row[r0])
        for t in range(len(cb) - 1):
            a0, a1 = cb[t], cb[t + 1]
            code = uk[a0:a1] % (p * p)
            a, b = code // p, code % p
            act = np.unique(np.r_[a, b])
            ia, ib = np.searchsorted(act, a), np.searchsorted(act, b)
            M = np.zeros((len(act), len(act)))
            M[ia, ib] = m[a0:a1]
            M += M.T
            M[np.diag_indices(len(act))] /= 2
            Vg = Vc[act]
            I = np.einsum("ij,ij->j", M @ Vg, Vg)
            c = int(ucell[a0])
            acc_l[L] += I
            acc_p[c // 2] += I
            acc_w[c % 2] += I
    return acc_l, acc_p, acc_w


def effective(I):
    """(sum I)^2 / sum I^2 per column (0 where I is all 0)."""
    tot = I.sum(axis=0)
    sq = (I * I).sum(axis=0)
    return np.where(sq > 0, tot * tot / np.maximum(sq, 1e-300), 0.0)
