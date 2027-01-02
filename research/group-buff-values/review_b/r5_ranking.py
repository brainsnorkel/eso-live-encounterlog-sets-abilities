"""Review B, test 5: how stable is the ranking of out/uplift.txt?

Approximation: each effect keeps its damage-weighted factor F from
out/uplift.csv (column 'factor', per context and scope), so its realized
value in a subset of hits is sum(val * (1 - 1/F) over hits it stood on and
can touch) / (total - that). The approximation is checked against
uplift.csv on the whole context. Then:
  - leave out the logger; leave out the ten people with most damage
  - each game version alone
  - a bootstrap over people (attackers) against the bootstrap over logs
  - P(Major Courage ranks above X) under both bootstraps
  - the crit effects with the factor observed in pairs by the critical-damage
    points of the other effects standing, instead of uplift's model
  - the class of the attacker when Fated Fortune stands (is it a self-buff?)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SURVEY = os.path.dirname(HERE)
sys.path.insert(0, SURVEY)

import numpy as np
import pandas as pd

from load import CACHE
from pairs_lib import fight_frame, load_pairs, meta
from reach import MIN_DUR, contexts
from uplift import SRC_CRIT, TGT_CRIT, bit, TGT_BITS as _TGT_BITS, SRC_BITS as _SRC_BITS
SRC_CRIT = {**SRC_CRIT, "Fated Fortune": 12}   # in the group's points when this review ran; uplift.py now counts it as the player's own


def crit_points(smask, tmask):
    """The group's critical damage points on each hit, as uplift.py summed them when this
    review ran (uplift_v3_backup.py)."""
    s = np.zeros(len(smask), dtype=np.float64)
    for n, v in SRC_CRIT.items():
        s += v * bit(smask, _SRC_BITS, n)
    for n, v in TGT_CRIT.items():
        s += v * bit(tmask, _TGT_BITS, n)
    return s
from watch import SRC_BITS, TGT_BITS

EFFECTS = ["Major Breach", "Minor Breach", "Major Courage", "Major Vulnerability", "Minor Vulnerability",
           "Major Force", "Major Slayer", "Minor Berserk", "Lucent Echoes", "Crusher",   # Fated Fortune left out: uplift.csv no longer has it as a group effect
           "Minor Brittle", "Major Berserk", "Pearlescent Ward", "Minor Courage", "Powerful Assault"]   # Minor Force left out: uplift.csv now splits it into the player's own and someone else's
CRIT = set(SRC_CRIT) | set(TGT_CRIT)


def bit(mask, table, name):
    return ((mask >> np.uint64(table[name])) & np.uint64(1)).astype(bool)


def main():
    m = meta()
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    pl = pd.DataFrame(m["players"])
    uniq, person_of_gs = np.unique(pl["key"].to_numpy(), return_inverse=True)
    local_p = set(person_of_gs[pl["local"].to_numpy().astype(bool)])
    cls_of_gs = pl["class"].to_numpy()
    up = pd.read_csv(os.path.join(SURVEY, "out", "uplift.csv"))

    # observed crit factor by bucket of other crit points (large and small separately)
    pr = load_pairs()
    pr = pr[(pr.cls == 1) & pr.clear & (pr.crit == 1) & pr.name.isin(list(CRIT))].merge(ff[["gf", "sizec"]], on="gf")
    oth = crit_points(pr.s_other.to_numpy().astype(np.uint64), pr.t_other.to_numpy().astype(np.uint64))
    edges = np.array([-1, 10, 20, 30, 40, 50, 60, 1000])
    pr["bk"] = np.searchsorted(edges, oth, side="left") - 1
    obs = pr.groupby(["name", "sizec", "bk"]).lr.agg(["median", "size"])
    obs_all = pr.groupby(["name", "sizec"]).lr.median()
    del pr

    h = np.load(CACHE, mmap_mode="r")
    gf_all = np.asarray(h["gf"])
    ctx_of = ff.ctx.to_numpy()
    boss_all = np.asarray(h["boss"])
    kind_all = np.asarray(h["kind"])
    for ctx in ("12 vet trial", "2-4 vet"):
        size = 2 if ctx.startswith("12") else 1
        idx = np.nonzero((ctx_of[gf_all] == ctx) & (kind_all <= 5) & (boss_all == 1))[0]
        hs = {c: np.asarray(h[c][idx]) for c in ("gf", "gs", "kind", "val", "smask", "tmask", "ms", "log")}
        first = pd.Series(hs["ms"]).groupby(hs["gf"]).min()
        last = pd.Series(hs["ms"]).groupby(hs["gf"]).max()
        keep = (last - first) / 1000.0 >= MIN_DUR
        k = np.isin(hs["gf"], keep[keep].index.to_numpy())
        hs = {c: v[k] for c, v in hs.items()}
        val = hs["val"].astype(np.float64)
        crit = (hs["kind"] == 1) | (hs["kind"] == 3)
        pid = person_of_gs[hs["gs"]]
        ver = ff.version.to_numpy()[hs["gf"]]
        u = up[(up.ctx == ctx) & (up.scope == "boss")].set_index("effect")
        gpts = crit_points(hs["smask"], hs["tmask"])
        added = {}
        added_obs = {}
        for name in EFFECTS:
            on = bit(hs["smask"], SRC_BITS, name) if name in SRC_BITS else bit(hs["tmask"], TGT_BITS, name)
            F = u.loc[name, "factor"]
            touch = on & crit if name in CRIT else on
            added[name] = np.where(touch, val * (1 - 1 / F), 0.0)
            if name in CRIT:
                others = gpts - {**SRC_CRIT, **TGT_CRIT}[name] * on
                bk = np.searchsorted(edges, others, side="left") - 1
                fo = np.full(len(val), np.exp(obs_all.get((name, size), 0.0)))
                for b in range(len(edges) - 1):
                    key = (name, size, b)
                    if key in obs.index and obs.loc[key, "size"] >= 40:
                        fo[bk == b] = np.exp(obs.loc[key, "median"])
                added_obs[name] = np.where(touch, val * (1 - 1 / np.maximum(fo, 1.0)), 0.0)

        def realized(mask, name, table=added):
            a = table[name][mask].sum()
            return a / (val[mask].sum() - a)
        allm = np.ones(len(val), bool)
        top10 = np.argsort(-np.bincount(pid, weights=val, minlength=len(uniq)))[:10]
        sub = {"all": allm, "no logger": ~np.isin(pid, list(local_p)), "no top10": ~np.isin(pid, top10)}
        for v in sorted(set(ver)):
            if (ver == v).sum() > 1e5:
                sub[v.replace("eso.live.", "v")] = ver == v
        rows = []
        for name in EFFECTS:
            r = {"effect": name, "uplift.csv": u.loc[name, "realized"]}
            for s, msk in sub.items():
                r[s] = realized(msk, name)
            if name in CRIT:
                r["crit: observed factor"] = realized(allm, name, added_obs)
            rows.append(r)
        res = pd.DataFrame(rows).sort_values("all", ascending=False)
        print(f"\n== {ctx}, boss hits: realized, constant factor per effect; logger share of damage "
              f"{val[~sub['no logger']].sum() / val.sum():.1%}, top 10 {val[~sub['no top10']].sum() / val.sum():.1%} ==")
        print(res.to_string(index=False, float_format=lambda x: f"{100 * x:.2f}"))
        # rank of each effect per subset
        ranks = res.set_index("effect").drop(columns=["crit: observed factor"]).rank(ascending=False).astype(int)
        print("ranks:\n" + ranks.to_string())

        # bootstraps: logs against people
        logs_u, log_inv = np.unique(hs["log"], return_inverse=True)
        ppl_u, ppl_inv = np.unique(pid, return_inverse=True)
        rng = np.random.default_rng(3)
        for label, inv, nclu in (("logs", log_inv, len(logs_u)), ("people", ppl_inv, len(ppl_u))):
            T = np.bincount(inv, weights=val, minlength=nclu)
            A = {n: np.bincount(inv, weights=added[n], minlength=nclu) for n in EFFECTS}
            W = rng.multinomial(nclu, np.full(nclu, 1 / nclu), size=500).astype(float)
            Rb = {n: (W @ A[n]) / (W @ T - W @ A[n]) for n in EFFECTS}
            print(f"  bootstrap over {label} ({nclu} clusters): 95% intervals")
            for n in ("Major Breach", "Minor Breach", "Major Courage", "Major Vulnerability", "Minor Vulnerability",
                      "Major Force", "Major Slayer", "Minor Berserk"):
                lo, hi = np.percentile(Rb[n], [2.5, 97.5])
                print(f"    {n:20s} {100 * lo:5.2f} - {100 * hi:5.2f}")
            for x in ("Minor Breach", "Major Vulnerability", "Minor Vulnerability", "Major Force", "Major Slayer",
                      "Minor Berserk"):
                print(f"    P(Major Courage > {x}) = {(Rb['Major Courage'] > Rb[x]).mean():.2f}")
        # Fated Fortune: attacker's class
        on = bit(hs["smask"], SRC_BITS, "Fated Fortune")
        c_on = pd.Series(cls_of_gs[hs["gs"][on]]).value_counts(normalize=True).head(3)
        c_all = pd.Series(cls_of_gs[hs["gs"]]).value_counts(normalize=True).head(6)
        print("  attacker class when Fated Fortune stands (share of hits):", c_on.round(3).to_dict(),
              " all hits:", c_all.round(3).to_dict())


if __name__ == "__main__":
    main()
