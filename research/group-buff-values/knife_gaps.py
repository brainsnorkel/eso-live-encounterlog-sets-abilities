"""The status knife's effect across short gaps: a local test of what it does.

status_knife.py compares a fight's damage with the knife's effect (217353) standing and without,
and its own placebo shows the weakness: inside 30 s slices, effects the knife cannot touch
(Crusher, Major Vulnerability, Touch of Z'en) also stand more while the knife's effect stands. A
group whose supports are alive and on the boss keeps everything up, the knife included.

A short gap is cleaner. The effect lasts 10 s and a thrower who is a second or five late leaves
the boss without it for that long, with the group as it was. For every such gap on a boss (GAP_MIN
to GAP_MAX seconds without the effect, with it standing before and after), the hits inside the gap
are set against the hits of the EDGE seconds before it and the EDGE seconds after it.

An "ordinary" hit is a boss hit that is not a status effect's own. What is compared:

  procs per hit     the five status effects that deal their damage when they are applied (Sundered,
                    Chilled, Concussion, Overcharged, Diseased): their hits per ordinary hit, which
                    is the rate they were applied at
  status damage     the status effects' own damage, per ordinary hit and as a share of the damage
  count             the status effects standing on the boss
  the moment        is a gap like its edges? Ordinary hits per second, the size of an ordinary hit
                    (everyone's, and the players' who did not throw), the share of ordinary hits
                    that are direct and that are critical, and the share of boss damage under
                    effects the knife cannot touch

  the gain          what the status effects' extra damage comes to in boss damage while the effect
                    stands, by a rule for what the status effects would have dealt without it:
                      per hit     the gaps' status damage per ordinary hit, on the edges' hits
                      per second  the gaps' status damage per second, over the edges' seconds
                      per damage  the gaps' status damage per unit of the other damage, on the
                                  edges' other damage
                      mixed       each kind by the rule that fits it, and the one the paper uses:
                                  the five that are dealt when applied per hit (a status effect
                                  comes from a hit, whatever its size), the three that tick per
                                  second (once applied they tick by the clock, and hits come faster
                                  in a gap, so per hit would count that as the knife's doing)
                    Times the share of the boss damage the effect stood on, that is the gain over a
                    fight. The three that tick also keep ticking through a short gap from what was
                    applied before it, so a short gap shows little of what the knife does for them.

Every comparison sets each gap against its own edges: gap i's rate (per hit, per second) is applied
to its own edges and the results are summed (xcol below). The first version of this tool compared
sums pooled over all gaps, where a long gap, or one in a fight with larger hits, weighs more among
the gaps than its edges do among the edges; pooled, an ordinary hit looked 3% larger in the gaps,
and gap against own edges it is the same size. The pooled figures are kept under "pooled".

The same test then runs on the gaps of every other debuff the survey follows on the target, in all the fights
that had each and in the fights the knife's effect never stood in. Left out are the status effects themselves,
the debuffs a status effect brings with it (RIDERS: a lapse of one is a lapse of its status effect) and any
debuff with fewer than MIN_GAPS gaps. None of the rest has anything to do with applying status effects, so the
five that are dealt when applied should be applied as often beside its gaps as in them. They are not, quite. The
first six tried (PLACEBO_SIX) all read x1.00; the seventh review ran the wider pass and found a third of the
debuffs outside x1.00. The spread between debuffs (tau, by DerSimonian and Laird's estimate) is what a lapse of
some debuff comes with by itself, and the knife's own intervals are given a second time with it added ("wide").

The gain's arithmetic is checked the same way. A debuff the survey holds as a placebo changes no damage, so its
gaps should "add" nothing. A debuff with a known or measured factor on a hit raises the status effects' damage
like any other damage, so its gaps should read that factor on the status effects' share of the damage.

Usage: knife_gaps.py      writes out/knife_gaps.txt and out/knife_gaps.json. No name or key is printed or written.
"""
import glob
import json
import os

import numpy as np
import pandas as pd

from load import load
from pairs_lib import fight_frame, meta
from watch import SRC_BITS, STATUS, TGT_BITS, TGT_PLACEBO

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
KNIFE_DIR = os.path.join(HERE, "data_knife")
CTXS = ("12 vet trial", "2-4 vet")
HAD = 0.05
RAMP_S = 15
GAP_MIN, GAP_MAX = 1.0, 6.0     # seconds without the effect
EDGE = 4.0                      # seconds before and after a gap that it is compared with
MIN_HITS = 20                   # boss hits a gap and each of its edges need
PROC = [148800, 21481, 21487, 148797, 21925, 215779]            # Sundered, Chilled, Concussion, Overcharged, Diseased (two ids)
DOT = [18084, 21929, 148801]                                    # Burning, Poisoned, Hemorrhaging
PLACEBO_T = ["Major Breach", "Crusher", "Major Vulnerability", "Major Brittle", "Roar of Alkosh", "Touch of Z'en"]
PLACEBO_S = ["Major Courage", "Minor Courage", "Major Slayer", "Major Force"]
CARRIED = ["Minor Breach", "Minor Vulnerability", "Minor Brittle"]
N_BOOT = 500
PLACEBO_SIX = ["Minor Lifesteal", "Major Cowardice", "Crusher", "Major Brittle", "Roar of Alkosh", "Major Vulnerability"]   # the first tried
# debuffs that a status effect brings with it: a lapse of one is a lapse of its status effect, so its gaps are no test.
# (Hemorrhaging brings Minor Mangle, which never stood on a boss in these logs and falls out for want of gaps.)
RIDERS = {"Minor Breach": "Sundered", "Minor Vulnerability": "Concussion", "Minor Maim": "Chilled", "Minor Brittle": "Chilled",
          "Minor Magickasteal": "Overcharged", "Minor Defile": "Diseased"}
MIN_GAPS = 40                  # gaps another debuff needs for its test to be read
N_WIDE = 4000                  # draws for the intervals that add the spread between other debuffs
SKIP = ("gf", "ver")           # columns of a gap table that are not sums
KNOWN_FACTOR = {"Major Vulnerability": 115 / 105}     # damage taken +10% beside Minor Vulnerability's 5%: the paper's x1.0952
FACTOR_KINDS = ("armour", "taken", "crit")            # the kinds of uplift.csv whose factor is one number on a hit


def thrower_keys(n_players):
    """fight * n_players + player for every player who put the effect on a boss in a fight (knife_scan.py's tallies)."""
    keys, f0, p0 = [], 0, 0
    for p in sorted(glob.glob(os.path.join(KNIFE_DIR, "*.json"))):
        if os.path.basename(p).startswith("_"):
            continue
        with open(p, encoding="utf-8") as fh:
            mk = json.load(fh)
        keys += [(f0 + f) * n_players + (p0 + pl) for f, pl, n in mk["throws"] if n >= 1]
        f0 += mk["fights"]
        p0 += mk["players"]
    return np.array(sorted(set(keys)), dtype=np.int64), f0, p0


def gap_rows(gf, tgt, ms, st, first, csum):
    """One row per gap of an effect: the fight, the gap's seconds, its edges' seconds, and the sums of csum's columns
    over the hits of the gap and of its two edges.

    The hits are those of the boss fights that had the effect, sorted by fight, boss and time; st says whether the
    effect stood on the hit's target, first is each fight's first boss hit, and csum the running sums of the columns."""
    # runs of one state on one boss of one fight
    new = np.ones(len(gf), dtype=bool)
    new[1:] = (gf[1:] != gf[:-1]) | (tgt[1:] != tgt[:-1]) | (st[1:] != st[:-1])
    starts = np.nonzero(new)[0]
    ends = np.append(starts[1:], len(gf))
    rows = []
    for r in range(1, len(starts) - 1):
        a, b = starts[r], ends[r]
        if st[a]:
            continue
        pa, nb = starts[r - 1], ends[r + 1]
        if gf[pa] != gf[a] or tgt[pa] != tgt[a] or gf[nb - 1] != gf[a] or tgt[nb - 1] != tgt[a]:
            continue                      # no run with the effect on both sides, on the same boss
        t0, t1 = ms[a], ms[b]             # the first hit without it, and the first hit with it again
        length = (t1 - t0) / 1000.0
        if not GAP_MIN <= length <= GAP_MAX or (t0 - first[gf[a]]) < RAMP_S * 1000:
            continue
        lo = np.searchsorted(ms[pa:a], t0 - EDGE * 1000) + pa
        hi = np.searchsorted(ms[b:nb], t1 + EDGE * 1000, side="right") + b
        if a - lo < MIN_HITS or hi - b < MIN_HITS or b - a < MIN_HITS:
            continue
        if ms[a - 1] - ms[lo] < 0.5 * EDGE * 1000 or ms[hi - 1] - ms[b] < 0.5 * EDGE * 1000:
            continue                      # an edge that the effect did not stand through
        gap = csum[b] - csum[a]
        edge = (csum[a] - csum[lo]) + (csum[hi] - csum[b])
        # the seconds each side covers: the gap from its first hit to the first hit with the effect again; an
        # edge is EDGE seconds, or less where the run with the effect is shorter than that
        edge_s = (t0 - max(ms[pa], t0 - EDGE * 1000)) / 1000.0 + (min(ms[nb - 1], t1 + EDGE * 1000) - t1) / 1000.0
        rows.append([int(gf[a]), length, edge_s] + gap.tolist() + edge.tolist())
    return rows


def estimators(d, logs_):
    """The comparisons over one table of gaps (d, a row per gap; logs_, each gap's log), every gap against its own
    edges: xcol, stat, both, gain_fn and gain. They add the columns they need to d.

    Every gap of the table must hold an ordinary hit and last some time: gain_fn takes each gap's rate per ordinary
    hit and per second, and a gap without either would hand its edges' whole status damage to the effect."""
    assert bool(((d["g_ord"] > 0) & (d["g_s"] > 0)).all()), "a gap with no ordinary hit or no second"

    def xcol(a, b):
        """What gap i's rate of a per b comes to over its own edges: g_a / g_b * e_b, a column of d.

        Summed over the gaps and set against the edges' own a, it compares every gap with the seconds beside it and
        with nothing else. Sums pooled over all gaps do not: a long gap, or one in a fight with larger hits, weighs
        more among the gaps than its edges do among the edges."""
        name = f"x_{a}__{b}"
        if name not in d:
            d[name] = np.where(d["g_" + b] > 0, d["g_" + a] / d["g_" + b].where(d["g_" + b] > 0, 1.0) * d["e_" + b], 0.0)
        return name

    def stat(fn, sub=None):
        """fn of the columns' sums over the gaps, with a 95% interval from resampling whole logs."""
        dd = d if sub is None else d[sub]
        lg = logs_ if sub is None else logs_[sub.to_numpy()]
        g = dd[[x for x in dd.columns if x not in SKIP]].groupby(lg).sum()
        arr = g.to_numpy()
        ix = {n: i for i, n in enumerate(g.columns)}

        def f(s):
            return fn(lambda name: s[ix[name]])
        rng = np.random.default_rng(3)
        bs = [f(arr[rng.integers(0, len(arr), len(arr))].sum(axis=0)) for _ in range(N_BOOT)]
        lo_, hi_ = np.percentile(bs, [2.5, 97.5])
        return float(f(arr.sum(axis=0))), float(lo_), float(hi_)

    def both(a, b, how="ratio", sub=None):
        """a per b at the edges against in the gaps, each gap against its own edges: the two rates, and their ratio or
        difference with its interval. 'pooled' is the gaps' rate from sums over all gaps, for comparison."""
        x = xcol(a, b)
        ok = (d["g_" + b] > 0) & (d["e_" + b] > 0)
        if sub is not None:
            ok = ok & sub

        def fn(s):
            e, g = s("e_" + a) / s("e_" + b), s(x) / s("e_" + b)
            return e / g if how == "ratio" else e - g
        est, lo_, hi_ = stat(fn, ok)
        t = d[ok]
        return {"with": float(t["e_" + a].sum() / t["e_" + b].sum()), "gap": float(t[x].sum() / t["e_" + b].sum()),
                "ratio" if how == "ratio" else "diff": est, "lo": lo_, "hi": hi_,
                "pooled": float(t["g_" + a].sum() / t["g_" + b].sum()), "gaps": int(ok.sum())}

    for which in ("procw", "dotw", "allw"):     # the other damage, for the rule "per unit of the other damage"
        d["g_not_" + which], d["e_not_" + which] = d["g_w"] - d["g_" + which], d["e_w"] - d["e_" + which]

    def gain_fn(which, rule, pooled=False):
        """Boss damage with the effect over boss damage without it, less one, while it stands.

        The edges' status damage is replaced by what the gaps' rate of it would give there: per ordinary hit
        ("hit"), per second ("second") or per unit of the other damage ("damage"). "mixed" takes each kind by the
        rule that fits it: the five that are dealt when they are applied per ordinary hit (a status effect comes
        from a hit), the three that tick per second (once applied they tick by the clock, and a gap is a moment
        when hits come faster: the sixth review's finding). Each gap's rate is applied to its own edges; with
        pooled=True the rate is that of all gaps together, as the first version of this tool had it."""
        def term(s, w, b):
            return s("g_" + w) / s("g_" + b) * s("e_" + b) if pooled else s(xcol(w, b))

        def fn(s):
            if rule == "mixed":
                without = s("e_w") - s("e_procw") - s("e_dotw") + term(s, "procw", "ord") + term(s, "dotw", "s")
            else:
                without = s("e_w") - s("e_" + which) + term(s, which, {"hit": "ord", "second": "s", "damage": "not_" + which}[rule])
            return s("e_w") / without - 1
        return fn

    for w_ in ("procw", "dotw", "allw"):        # the columns the rules need, made before any resampling
        for b_ in ("ord", "s", "not_" + w_):
            xcol(w_, b_)

    def gain(which, rule, sub=None, pooled=False):
        return stat(gain_fn(which, rule, pooled), sub)
    return xcol, stat, both, gain_fn, gain


def main():
    lines = []
    res = {}

    def say(text=""):
        print(text)
        lines.append(text)

    ff = fight_frame(meta())
    hits, _fights, _logs, players = load()
    h = np.asarray(hits)
    k = np.load(os.path.join(KNIFE_DIR, "_all.npy"))
    uf = pd.read_pickle(os.path.join(OUT, "uplift_fights.pkl"))
    nf = len(ff)
    thr_keys, n_f, n_p = thrower_keys(len(players))
    assert n_f == nf and n_p == len(players), (n_f, nf, n_p, len(players))
    val = h["val"].astype(np.float64)
    boss = (h["boss"] == 1) & (h["kind"] <= 5)
    mis = k["mis"] > 0
    first = np.full(nf, np.iinfo(np.int64).max)
    np.minimum.at(first, h["gf"][boss], h["ms"][boss])
    cnt = np.zeros(len(h), dtype=np.int8)
    for n in STATUS:
        if n != "Chilled":
            cnt += ((h["tmask"] >> np.uint64(TGT_BITS[n])) & np.uint64(1)).astype(np.int8)
    cnt += (k["chill"] > 0)
    for c in CTXS:
        bf = np.array(sorted(uf[uf.ctx == c].gf.unique().tolist()))
        in_c = boss & np.isin(h["gf"], bf)
        tot = np.bincount(h["gf"][in_c], weights=val[in_c], minlength=nf)
        on = np.bincount(h["gf"][in_c & mis], weights=val[in_c & mis], minlength=nf)
        up = np.divide(on, tot, out=np.zeros(nf), where=tot > 0)
        had = np.array([g for g in bf if up[g] >= HAD])
        sel = np.nonzero(in_c & np.isin(h["gf"], had))[0]
        order = np.lexsort((h["ms"][sel], h["tgt"][sel], h["gf"][sel]))
        idx = sel[order]
        gf, tgt, ms, st = h["gf"][idx], h["tgt"][idx], h["ms"][idx], mis[idx]
        v = val[idx]
        aid = h["aid"][idx]
        kind = h["kind"][idx]
        is_proc, is_dot = np.isin(aid, PROC), np.isin(aid, DOT)
        ordinary = ~(is_proc | is_dot)
        other = ~np.isin(gf.astype(np.int64) * len(players) + h["gs"][idx], thr_keys)   # not a thrower of this fight
        cols = {"n": np.ones(len(idx)), "w": v, "proc": is_proc.astype(np.float64), "procw": v * is_proc,
                "dotw": v * is_dot, "allw": v * (is_proc | is_dot), "wc": v * cnt[idx],
                "ord": ordinary.astype(np.float64), "ordw": v * ordinary,
                "ord_direct": (ordinary & (kind <= 1)).astype(np.float64), "ord_crit": (ordinary & np.isin(kind, (1, 3))).astype(np.float64),
                "o_ord": (ordinary & other).astype(np.float64), "o_ordw": v * (ordinary & other),
                "o_proc": (is_proc & other).astype(np.float64), "o_allw": v * ((is_proc | is_dot) & other),
                "t_ord": (ordinary & ~other).astype(np.float64), "t_ordw": v * (ordinary & ~other)}
        for n in PLACEBO_T + CARRIED:
            cols[n] = v * ((h["tmask"][idx] >> np.uint64(TGT_BITS[n])) & np.uint64(1)).astype(bool)
        for n in PLACEBO_S:
            cols[n] = v * ((h["smask"][idx] >> np.uint64(SRC_BITS[n])) & np.uint64(1)).astype(bool)
        names = list(cols)
        mat = np.stack([cols[n] for n in names], axis=1)
        csum = np.vstack([np.zeros((1, mat.shape[1])), np.cumsum(mat, axis=0)])
        rows = gap_rows(gf, tgt, ms, st, first, csum)
        cols_g = ["gf", "g_s", "e_s"] + ["g_" + n for n in names] + ["e_" + n for n in names]
        d = pd.DataFrame(rows, columns=cols_g)
        say(f"== {c}: {len(had)} fights that had the effect; gaps of {GAP_MIN:.0f} to {GAP_MAX:.0f} s with {MIN_HITS}+ boss hits in the gap and in each {EDGE:.0f} s edge: "
            f"{len(d)} in {d.gf.nunique()} fights, {ff.log[d.gf].nunique() if len(d) else 0} logs; median length {d.g_s.median() if len(d) else 0:.1f} s; "
            f"{int(d.g_n.sum()) if len(d) else 0} hits in the gaps, {int(d.e_n.sum()) if len(d) else 0} in the edges")
        uptime = float(on[had].sum() / tot[had].sum()) if len(had) else 0.0
        res[c] = {"fights_had": int(len(had)), "gaps": int(len(d)), "gap_fights": int(d.gf.nunique()) if len(d) else 0,
                  "gap_logs": int(ff.log[d.gf].nunique()) if len(d) else 0, "uptime": uptime}
        if len(d) < 20:
            continue
        logs_ = ff.log[d.gf].to_numpy()
        res[c].update(median_length=float(d.g_s.median()), hits_gap=int(d.g_n.sum()), hits_edge=int(d.e_n.sum()),
                      seconds_gap=float(d.g_s.sum()), seconds_edge=float(d.e_s.sum()))
        d["ver"] = ff.version[d.gf].to_numpy()
        # the gaps, one row each, for a second look (sums only: no player in it)
        d.assign(log=logs_).to_pickle(os.path.join(OUT, "knife_gaps_table_" + c.replace(" ", "_") + ".pkl"))
        _xcol, _stat, both, gain_fn, gain = estimators(d, logs_)

        # ---- what the effect does to the status effects
        r = res[c]["proc_rate"] = both("proc", "ord")
        say(f"  procs per ordinary boss hit: {r['with']:.4f} with the effect (the edges), {r['gap']:.4f} in the gaps: x{r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}] "
            f"(pooled over the gaps: {r['pooled']:.4f})")
        r = res[c]["proc_rate_others"] = both("o_proc", "o_ord")
        say(f"    from the players who did not throw: {r['with']:.4f} / {r['gap']:.4f}: x{r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}]")
        for key, label in (("procw", "the five proc status effects' damage"), ("dotw", "Burning, Poisoned and Hemorrhaging"), ("allw", "all eight status effects' own damage")):
            stem = key.replace("w", "")
            r = res[c][stem + "_per_hit"] = both(key, "ord")
            say(f"  {label}, per ordinary hit: {r['with']:.1f} with, {r['gap']:.1f} in the gaps: x{r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}]")
            r = res[c][stem + "_per_second"] = both(key, "s")
            say(f"    per second: {r['with']:.0f} with, {r['gap']:.0f} in the gaps: x{r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}]")
            r = res[c][stem + "_damage"] = both(key, "w")
            say(f"    of the boss damage: {r['with']:.2%} with, {r['gap']:.2%} in the gaps: x{r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}]")
        r = res[c]["count"] = both("wc", "w", "diff")
        say(f"  status effects standing: {r['with']:.2f} with, {r['gap']:.2f} in the gaps: {r['diff']:+.2f} [{r['lo']:+.2f}, {r['hi']:+.2f}]")

        # ---- is a gap like its edges?
        say("  the moment (the edges against the gaps, each gap against its own edges; in brackets after it, the gaps' rate pooled):")
        res[c]["moment"] = {}
        for key, a, b, label, fmt in (("hits_per_second", "ord", "s", "ordinary hits per second", ".1f"),
                                      ("hit_size", "ordw", "ord", "the size of an ordinary hit", ".0f"),
                                      ("hit_size_others", "o_ordw", "o_ord", "the same, players who did not throw", ".0f"),
                                      ("hit_size_throwers", "t_ordw", "t_ord", "the same, the throwers", ".0f"),
                                      ("damage_per_second", "ordw", "s", "ordinary damage per second", ".0f"),
                                      ("thrower_hits", "t_ord", "ord", "the throwers' share of the ordinary hits", ".3f")):
            r = res[c]["moment"][key] = both(a, b)
            say(f"    {label}: {r['with']:{fmt}} / {r['gap']:{fmt}}: x{r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}] ({r['pooled']:{fmt}})")
        for key, a, label in (("direct", "ord_direct", "ordinary hits that are direct"), ("critical", "ord_crit", "ordinary hits that are critical")):
            r = res[c]["moment"][key] = both(a, "ord", "diff")
            say(f"    {label}: {r['with']:.1%} / {r['gap']:.1%}: {r['diff']:+.1%} [{r['lo']:+.1%}, {r['hi']:+.1%}]")

        # ---- what that comes to in boss damage
        def kept(e, lo_, hi_, up_=None):
            up_ = uptime if up_ is None else up_
            return {"standing": e, "lo": lo_, "hi": hi_, "kept": e * up_, "kept_lo": lo_ * up_, "kept_hi": hi_ * up_}
        res[c]["pooled"] = {}
        for rule, word in (("hit", "per hit"), ("second", "per second"), ("damage", "per damage")):
            for which, label in (("procw", "the five that deal their damage when applied"), ("dotw", "the three that tick"), ("allw", "all eight")):
                e, lo_, hi_ = gain(which, rule)
                p_ = gain(which, rule, pooled=True)
                say(f"  the gain in boss damage while the effect stands, {word}, from {label}: {e:+.2%} [{lo_:+.2%}, {hi_:+.2%}]; "
                    f"over a fight, at the {uptime:.0%} it stood: {e * uptime:+.2%} [{lo_ * uptime:+.2%}, {hi_ * uptime:+.2%}] "
                    f"(pooled over the gaps: {p_[0] * uptime:+.2%} [{p_[1] * uptime:+.2%}, {p_[2] * uptime:+.2%}])")
                res[c][f"gain_{rule}_{which}"] = kept(e, lo_, hi_)
                res[c]["pooled"][f"gain_{rule}_{which}"] = kept(*p_)
        e, lo_, hi_ = gain("", "mixed")
        p_ = gain("", "mixed", pooled=True)
        say(f"  the gain while the effect stands, each kind by its rule (the five per hit, the three per second): {e:+.2%} [{lo_:+.2%}, {hi_:+.2%}]; "
            f"over a fight, at the {uptime:.0%} it stood: {e * uptime:+.2%} [{lo_ * uptime:+.2%}, {hi_ * uptime:+.2%}] "
            f"(pooled over the gaps: {p_[0] * uptime:+.2%} [{p_[1] * uptime:+.2%}, {p_[2] * uptime:+.2%}])")
        res[c]["gain_mixed"] = kept(e, lo_, hi_)
        res[c]["pooled"]["gain_mixed"] = kept(*p_)
        ests = [res[c][f"gain_{rule}_allw"]["kept"] for rule in ("hit", "second", "damage")] + [res[c]["gain_mixed"]["kept"]]
        ests += [res[c]["pooled"][f"gain_{rule}_allw"]["kept"] for rule in ("hit", "second", "damage")] + [res[c]["pooled"]["gain_mixed"]["kept"]]
        res[c]["gain_range"] = {"lo": float(min(ests)), "hi": float(max(ests))}
        say(f"    over a fight, by every rule and both ways of weighting the gaps: {min(ests):+.2%} to {max(ests):+.2%}")
        # with any one log left out
        per_log = d[[x for x in d.columns if x not in SKIP]].groupby(logs_).sum()
        arr_, ix_ = per_log.to_numpy(), {n: i for i, n in enumerate(per_log.columns)}
        fn_ = gain_fn("", "mixed")
        loo = [fn_(lambda name, s=arr_.sum(axis=0) - arr_[i]: s[ix_[name]]) for i in range(len(arr_))]
        say(f"    with any one of the {len(arr_)} logs left out: {min(loo):+.2%} to {max(loo):+.2%} while it stands, {min(loo) * uptime:+.2%} to {max(loo) * uptime:+.2%} over a fight")
        res[c]["gain_mixed_leave_one_log"] = {"standing_lo": float(min(loo)), "standing_hi": float(max(loo)),
                                              "kept_lo": float(min(loo) * uptime), "kept_hi": float(max(loo) * uptime)}
        # by game version: the knife spread through the year, and the last version is the one advice is for
        res[c]["by_version"] = {}
        for ver in sorted(set(d.ver.tolist())):
            sub = d.ver == ver
            had_v = np.array([g for g in had if ff.version[g] == ver])
            up_v = float(on[had_v].sum() / tot[had_v].sum()) if len(had_v) else 0.0
            short = ver.replace("eso.live.", "")
            out_ = {"gaps": int(sub.sum()), "fights": int(d.gf[sub].nunique()), "logs": int(len(set(logs_[sub.to_numpy()].tolist()))),
                    "fights_had": int(len(had_v)), "uptime": up_v}
            if sub.sum() >= 40:
                r = out_["proc_rate"] = both("proc", "ord", sub=sub)
                out_["gain_mixed"] = kept(*gain("", "mixed", sub), up_=up_v)
                out_["gain_hit_allw"] = kept(*gain("allw", "hit", sub), up_=up_v)
                m_ = out_["gain_mixed"]
                say(f"    version {short}: {out_['gaps']} gaps in {out_['fights']} fights, {out_['logs']} logs; procs per ordinary hit x{r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}]; "
                    f"each kind by its rule {m_['standing']:+.2%} [{m_['lo']:+.2%}, {m_['hi']:+.2%}] while it stands, at the {up_v:.0%} it stood there "
                    f"{m_['kept']:+.2%} [{m_['kept_lo']:+.2%}, {m_['kept_hi']:+.2%}] over a fight")
            else:
                say(f"    version {short}: {out_['gaps']} gaps, too few")
            res[c]["by_version"][short] = out_
        for lo_len, hi_len in ((GAP_MIN, 3.0), (3.0, GAP_MAX)):
            sub = (d.g_s >= lo_len) & (d.g_s <= hi_len) if hi_len == GAP_MAX else (d.g_s >= lo_len) & (d.g_s < hi_len)
            if sub.sum() >= 20:
                out_ = {"gaps": int(sub.sum())}
                for rule in ("hit", "second", "damage"):
                    for which in ("procw", "dotw", "allw"):
                        out_[f"{rule}_{which}"] = gain(which, rule, sub)[0]
                out_["mixed"] = gain("", "mixed", sub)[0]
                out_["proc_rate"] = both("proc", "ord", sub=sub)["ratio"]
                out_["hit_size"] = both("ordw", "ord", sub=sub)["ratio"]
                out_["hits_per_second"] = both("ord", "s", sub=sub)["ratio"]
                say(f"    gaps of {lo_len:.0f} to {hi_len:.0f} s ({out_['gaps']}): procs per ordinary hit x{out_['proc_rate']:.3f}; while it stands, per hit from the five {out_['hit_procw']:+.2%}, "
                    f"from the three that tick {out_['hit_dotw']:+.2%} per hit and {out_['second_dotw']:+.2%} per second; each kind by its rule {out_['mixed']:+.2%}; "
                    f"all eight per hit {out_['hit_allw']:+.2%}, per second {out_['second_allw']:+.2%}, per damage {out_['damage_allw']:+.2%}; "
                    f"the size of an ordinary hit x{out_['hit_size']:.3f}, ordinary hits per second x{out_['hits_per_second']:.3f}")
                res[c][f"gain_by_length_{lo_len:.0f}_{hi_len:.0f}"] = out_
        for group, label in ((CARRIED, "the Minor debuffs status effects carry"), (PLACEBO_T + PLACEBO_S, "placebos: effects the knife cannot touch")):
            say(f"  {label}, share of boss damage under each (with / in the gaps, and the difference):")
            for n in group:
                r = both(n, "w", "diff")
                say(f"    {n:20s} {r['with']:.1%} / {r['gap']:.1%}: {r['diff']:+.1%} [{r['lo']:+.1%}, {r['hi']:+.1%}]")
                res[c].setdefault("uptimes", {})[n] = r
        res[c]["placebo_alike"] = int(sum(1 for n in PLACEBO_T + PLACEBO_S if res[c]["uptimes"][n]["lo"] <= 0 <= res[c]["uptimes"][n]["hi"]))
        # ---- the same test on the gaps of other debuffs. A lapse of a debuff that has nothing to do with applying
        # status effects should come with no fewer of them; those that change no damage should "add" nothing by the
        # same arithmetic, and those with a factor on a hit should read it on the status effects' share
        knife_fights = set(np.nonzero(on > 0)[0].tolist())

        def other_table(flag, exclude):
            """The gap table of another effect (flag: it stands on the hit's target), in the boss fights that had it."""
            on2 = np.bincount(h["gf"][in_c & flag], weights=val[in_c & flag], minlength=nf)
            up2 = np.divide(on2, tot, out=np.zeros(nf), where=tot > 0)
            had2 = np.array([g for g in bf if up2[g] >= HAD and g not in exclude])
            sel2 = np.nonzero(in_c & np.isin(h["gf"], had2))[0]
            idx2 = sel2[np.lexsort((h["ms"][sel2], h["tgt"][sel2], h["gf"][sel2]))]
            v2 = val[idx2]
            p2, t2 = np.isin(h["aid"][idx2], PROC), np.isin(h["aid"][idx2], DOT)
            o2 = ~(p2 | t2)
            cols2 = {"n": np.ones(len(idx2)), "w": v2, "proc": p2.astype(np.float64), "procw": v2 * p2, "dotw": v2 * t2,
                     "allw": v2 * (p2 | t2), "ord": o2.astype(np.float64), "ordw": v2 * o2}
            names2 = list(cols2)
            csum2 = np.vstack([np.zeros((1, len(names2))), np.cumsum(np.stack([cols2[n] for n in names2], axis=1), axis=0)])
            rows2 = gap_rows(h["gf"][idx2], h["tgt"][idx2], h["ms"][idx2], flag[idx2], first, csum2)
            t2 = pd.DataFrame(rows2, columns=["gf", "g_s", "e_s"] + ["g_" + n for n in names2] + ["e_" + n for n in names2])
            # a gap with no ordinary hit, or an edge with none, has no rate to set against (the seventh review)
            return t2[(t2.g_ord > 0) & (t2.g_s > 0) & (t2.e_ord > 0) & (t2.e_s > 0)].reset_index(drop=True)

        def bit(n):
            return ((h["tmask"] >> np.uint64(TGT_BITS[n])) & np.uint64(1)).astype(bool)

        # the debuffs a status effect brings with it, as the logs show them: the share of the boss damage each stood
        # on while its status effect stood, and while it did not
        say("  debuffs left out of the test below because a status effect brings them (share of the boss damage under the debuff, with its status effect / without):")
        res[c]["riders"] = {}
        for n, s_name in RIDERS.items():
            s_on = (k["chill"] > 0) if s_name == "Chilled" else bit(s_name)
            f_on = bit(n)
            w_with, w_without = val[in_c & s_on].sum(), val[in_c & ~s_on].sum()
            a_ = float(val[in_c & s_on & f_on].sum() / w_with) if w_with else 0.0
            b_ = float(val[in_c & ~s_on & f_on].sum() / w_without) if w_without else 0.0
            say(f"    {n} with {s_name}: {a_:.1%} / {b_:.1%}")
            res[c]["riders"][n] = {"status": s_name, "with": a_, "without": b_}
        whole = [v_["with"] for v_ in res[c]["riders"].values() if v_["with"] >= 0.9]      # all but there whenever the status effect is
        res[c]["riders_whole"] = {"effects": len(whole), "lo": min(whole), "hi": max(whole)} if whole else {"effects": 0}

        fac = pd.read_csv(os.path.join(OUT, "uplift.csv"))
        fac = fac[(fac.ctx == c) & (fac.scope == "boss") & fac.kind.isin(FACTOR_KINDS)].set_index("effect").factor.to_dict()
        others = [n for n in TGT_BITS if n not in STATUS and n not in RIDERS]
        say("  the same test on the gaps of other debuffs (the edges, with the debuff, against its gaps; each gap against its own edges):")
        res[c]["placebo_gaps"] = {}
        for n in others:
            flag = bit(n)
            kind = "placebo" if n in TGT_PLACEBO else "real"
            factor = KNOWN_FACTOR.get(n, fac.get(n))
            for key, label, excl in (("all", "all fights that had it", set()), ("no_knife", "fights the knife's effect never stood in", knife_fights)):
                d2 = other_table(flag, excl)
                if len(d2) < MIN_GAPS:
                    say(f"    {n}, {label}: {len(d2)} gaps, too few")
                    continue
                logs2 = ff.log[d2.gf].to_numpy()
                _xcol2, _stat2, both2, _gain_fn2, gain2 = estimators(d2, logs2)
                r, hs, hps = both2("proc", "ord"), both2("ordw", "ord"), both2("ord", "s")
                dr = both2("dotw", "s")                             # the three that tick, by their own rule
                gm, gh = gain2("", "mixed"), gain2("allw", "hit")
                share = float(d2.e_allw.sum() / d2.e_w.sum())      # the status effects' own damage, of the edges' boss damage
                # what the gain's arithmetic should read. Nothing, for a debuff that changes no damage. For one with a
                # factor on a hit, that factor on the status effects' share: their damage is that much larger with it,
                # and the arithmetic holds every other hit as it was
                known = 0.0 if kind == "placebo" else (1 / (1 - share * (1 - 1 / factor)) - 1 if factor else None)
                say(f"    {n} ({kind}), {label}: {len(d2)} gaps in {d2.gf.nunique()} fights, {len(set(logs2.tolist()))} logs; procs per ordinary hit "
                    f"x{r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}]; while it stands, each kind by its rule {gm[0]:+.2%} [{gm[1]:+.2%}, {gm[2]:+.2%}], "
                    f"all eight per hit {gh[0]:+.2%} [{gh[1]:+.2%}, {gh[2]:+.2%}]; the size of an ordinary hit x{hs['ratio']:.3f}, "
                    f"ordinary hits per second x{hps['ratio']:.3f}; the three ticking effects' damage per second x{dr['ratio']:.3f} "
                    f"[{dr['lo']:.3f}, {dr['hi']:.3f}]; status damage is {share:.1%} of the edges' boss damage"
                    + (f", so its x{factor:.4f} should read {known:+.2%}" if factor and kind == "real" else ""))
                res[c]["placebo_gaps"].setdefault(n, {})[key] = {
                    "kind": kind, "gaps": int(len(d2)), "fights": int(d2.gf.nunique()), "logs": int(len(set(logs2.tolist()))), "proc_rate": r,
                    "gain_mixed": {"standing": gm[0], "lo": gm[1], "hi": gm[2]},
                    "gain_hit_allw": {"standing": gh[0], "lo": gh[1], "hi": gh[2]}, "hit_size": hs, "hits_per_second": hps,
                    "dot_rate": dr, "status_share": share}
                if known is not None:
                    res[c]["placebo_gaps"][n][key]["known"] = float(known)
                if factor and kind == "real":
                    res[c]["placebo_gaps"][n][key]["factor"] = float(factor)

        def summary(got):
            """Over a set of other debuffs: how far their ratios lie from x1.00, the spread between them beyond what
            their own intervals allow (DerSimonian and Laird's tau, of the log ratio), and the two checks of the gain."""
            names_, got = list(got), list(got.values())

            def spread(y, se):
                """The weighted mean of y, Cochran's Q and DerSimonian and Laird's tau."""
                w = 1 / se ** 2
                mean = float((w * y).sum() / w.sum())
                q_ = float((w * (y - mean) ** 2).sum())
                t2 = max(0.0, (q_ - (len(y) - 1)) / float(w.sum() - (w ** 2).sum() / w.sum())) if len(y) > 1 else 0.0
                return mean, q_, float(np.sqrt(t2))

            def log_se(x):
                return (np.log(x["hi"]) - np.log(x["lo"])) / 3.92
            y = np.log([x["proc_rate"]["ratio"] for x in got])
            ybar, q, tau_ = spread(y, np.array([log_se(x["proc_rate"]) for x in got]))
            alike = sum(1 for x in got if x["proc_rate"]["lo"] <= 1 <= x["proc_rate"]["hi"])
            by_ratio = sorted(range(len(got)), key=lambda i: got[i]["proc_rate"]["ratio"])
            out = {"effects": len(got), "gaps_lo": min(x["gaps"] for x in got), "gaps_hi": max(x["gaps"] for x in got),
                   "ratio_lo": min(x["proc_rate"]["ratio"] for x in got), "ratio_hi": max(x["proc_rate"]["ratio"] for x in got),
                   "ratio_lo_name": names_[by_ratio[0]], "ratio_hi_name": names_[by_ratio[-1]],
                   "ratio_next": got[by_ratio[-2]]["proc_rate"]["ratio"] if len(got) > 1 else None,
                   "ratio_next_name": names_[by_ratio[-2]] if len(got) > 1 else None,
                   "ratio_alike": alike, "ratio_outside": len(got) - alike, "ratio_mean": float(np.exp(ybar)), "q": q, "tau": tau_}
            zero = [x for x in got if x["kind"] == "placebo"]
            if zero:
                out["zero"] = {"effects": len(zero), "gain_lo": min(x["gain_mixed"]["standing"] for x in zero),
                               "gain_hi": max(x["gain_mixed"]["standing"] for x in zero),
                               "alike": sum(1 for x in zero if x["gain_mixed"]["lo"] <= 0 <= x["gain_mixed"]["hi"])}
            known_ = [x for x in got if x["kind"] == "real" and "known" in x]
            if known_:
                out["known"] = {"effects": len(known_), "alike": sum(1 for x in known_ if x["gain_mixed"]["lo"] <= x["known"] <= x["gain_mixed"]["hi"])}
            ans = [x for x in got if "known" in x]          # every debuff whose gain has an answer: nothing, or its factor's
            if ans:
                err = [x["gain_mixed"]["standing"] - x["known"] for x in ans]
                out["answers"] = {"effects": len(ans), "alike": sum(1 for x in ans if x["gain_mixed"]["lo"] <= x["known"] <= x["gain_mixed"]["hi"]),
                                  "error_mean": float(np.mean(err)), "error_lo": float(min(err)), "error_hi": float(max(err)),
                                  "half_width": float(np.median([(x["gain_mixed"]["hi"] - x["gain_mixed"]["lo"]) / 2 for x in ans]))}
            # the three ticking effects' damage per second beside a gap against inside it. A debuff that changes no
            # damage should read x1.00, and one with a factor on a hit that factor: the ticks are that much larger with it
            tick = [x for x in ans if x["dot_rate"]["lo"] > 0 and np.isfinite(x["dot_rate"]["hi"])]
            if len(tick) > 1:
                want = np.array([x.get("factor", 1.0) for x in tick])
                rt = np.array([x["dot_rate"]["ratio"] for x in tick]) / want
                mean_t, q_t, tau_t = spread(np.log(rt), np.array([log_se(x["dot_rate"]) for x in tick]))
                out["dot"] = {"effects": len(tick), "ratio_lo": float(rt.min()), "ratio_hi": float(rt.max()), "ratio_mean": float(np.exp(mean_t)),
                              "alike": int(sum(1 for x, f_ in zip(tick, want) if x["dot_rate"]["lo"] <= f_ <= x["dot_rate"]["hi"])),
                              "q": q_t, "tau": tau_t}
            return out

        for key, label in (("all", "all fights that had each"), ("no_knife", "fights the knife's effect never stood in")):
            got = {n: v_[key] for n, v_ in res[c]["placebo_gaps"].items() if key in v_}
            if got:
                m_ = res[c]["placebo_gaps_" + key] = summary(got)
                say(f"  over those {m_['effects']} debuffs, {label}: x{m_['ratio_lo']:.3f} ({m_['ratio_lo_name']}) to x{m_['ratio_hi']:.3f} ({m_['ratio_hi_name']}), "
                    f"the next x{m_['ratio_next']:.3f} ({m_['ratio_next_name']}); {m_['ratio_alike']} within their intervals of x1.00 and {m_['ratio_outside']} outside; "
                    f"weighted mean x{m_['ratio_mean']:.3f}; Q {m_['q']:.1f} on {m_['effects'] - 1} df; spread between debuffs (tau, of the log ratio) {m_['tau']:.4f}"
                    + (f"; the {m_['zero']['effects']} that change no damage 'add' {m_['zero']['gain_lo']:+.2%} to {m_['zero']['gain_hi']:+.2%}, {m_['zero']['alike']} within their intervals of zero" if "zero" in m_ else "")
                    + (f"; of the {m_['known']['effects']} with a factor, {m_['known']['alike']} read it within their intervals" if "known" in m_ else "")
                    + (f"; over the {m_['answers']['effects']} with an answer the gain is off by {m_['answers']['error_mean']:+.2%} on average "
                       f"({m_['answers']['error_lo']:+.2%} to {m_['answers']['error_hi']:+.2%}), and its interval is {m_['answers']['half_width']:.2%} either way at the median"
                       if "answers" in m_ else "")
                    + (f"; the three ticking effects' damage per second over what each debuff should give, {m_['dot']['effects']} debuffs: x{m_['dot']['ratio_lo']:.3f} to "
                       f"x{m_['dot']['ratio_hi']:.3f}, weighted mean x{m_['dot']['ratio_mean']:.3f}, {m_['dot']['alike']} within their intervals; "
                       f"Q {m_['dot']['q']:.1f} on {m_['dot']['effects'] - 1} df; tau {m_['dot']['tau']:.4f}" if "dot" in m_ else ""))
        six ={n: res[c]["placebo_gaps"][n]["all"] for n in PLACEBO_SIX if "all" in res[c]["placebo_gaps"].get(n, {})}
        if six:
            m_ = res[c]["placebo_gaps_six"] = summary(six)
            say(f"  the first six tried alone: x{m_['ratio_lo']:.3f} to x{m_['ratio_hi']:.3f}, {m_['ratio_alike']} within their intervals of x1.00; tau {m_['tau']:.4f}")

        # ---- the knife's own figures again, with the spread between other debuffs added. A lapse of some debuff
        # comes with its own change in how often the five are applied (tau), and in what the three that tick deal
        # per second (tau_dot); the edges' status damage without the knife is uncertain by that much more than
        # resampling the logs says
        all_ = res[c].get("placebo_gaps_all", {})
        tau, tau_dot = all_.get("tau", 0.0), all_.get("dot", {}).get("tau", 0.0)
        r = res[c]["proc_rate"]
        se_t = float(np.hypot((np.log(r["hi"]) - np.log(r["lo"])) / 3.92, tau))
        res[c]["proc_rate_wide"] = {"tau": tau, "lo": float(np.exp(np.log(r["ratio"]) - 1.96 * se_t)), "hi": float(np.exp(np.log(r["ratio"]) + 1.96 * se_t))}
        r3 = res[c]["dot_per_second"]
        se_3 = float(np.hypot((np.log(r3["hi"]) - np.log(r3["lo"])) / 3.92, tau_dot))
        res[c]["dot_per_second_wide"] = {"tau": tau_dot, "lo": float(np.exp(np.log(r3["ratio"]) - 1.96 * se_3)), "hi": float(np.exp(np.log(r3["ratio"]) + 1.96 * se_3))}

        def wide(sub=None):
            dd = d if sub is None else d[sub]
            lg = logs_ if sub is None else logs_[sub.to_numpy()]
            g = dd[["e_w", "e_procw", "e_dotw", "x_procw__ord", "x_dotw__s"]].groupby(lg).sum().to_numpy()
            rng, rng_t = np.random.default_rng(3), np.random.default_rng(4)
            draws = np.empty(N_WIDE)
            for i in range(N_WIDE):
                t_ = g[rng.integers(0, len(g), len(g))].sum(axis=0)
                five, three = np.exp(rng_t.normal(0.0, 1.0, 2) * (tau, tau_dot))
                draws[i] = t_[0] / (t_[0] - t_[1] - t_[2] + t_[3] * five + t_[4] * three) - 1
            lo_, hi_ = np.percentile(draws, [2.5, 97.5])
            return float(lo_), float(hi_)
        lo_, hi_ = wide()
        res[c]["gain_mixed_wide"] = kept(res[c]["gain_mixed"]["standing"], lo_, hi_)
        res[c]["gain_mixed_wide"]["tau_dot"] = tau_dot
        w_ = res[c]["proc_rate_wide"]
        w3 = res[c]["dot_per_second_wide"]
        say(f"  the knife again with that spread added (tau {tau:.4f} for the five, {tau_dot:.4f} for the three): procs per ordinary hit x{r['ratio']:.3f} [{w_['lo']:.3f}, {w_['hi']:.3f}]; "
            f"the three's damage per second x{r3['ratio']:.3f} [{w3['lo']:.3f}, {w3['hi']:.3f}]; "
            f"each kind by its rule {res[c]['gain_mixed']['standing']:+.2%} [{lo_:+.2%}, {hi_:+.2%}] while it stands, "
            f"{res[c]['gain_mixed']['kept']:+.2%} [{lo_ * uptime:+.2%}, {hi_ * uptime:+.2%}] over a fight")
        for short, out_ in res[c]["by_version"].items():
            if "gain_mixed" in out_:
                lo_, hi_ = wide(d.ver == "eso.live." + short)
                out_["gain_mixed_wide"] = kept(out_["gain_mixed"]["standing"], lo_, hi_, up_=out_["uptime"])
                say(f"    version {short}: {out_['gain_mixed']['kept']:+.2%} [{lo_ * out_['uptime']:+.2%}, {hi_ * out_['uptime']:+.2%}] over a fight")
    with open(os.path.join(OUT, "knife_gaps.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(OUT, "knife_gaps.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, default=float)


if __name__ == "__main__":
    main()
