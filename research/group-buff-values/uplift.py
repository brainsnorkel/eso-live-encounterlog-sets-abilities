"""Table 2: what each effect added to the group's damage.

For every hit that an effect touched, the factor F the effect put on it is
estimated from the measurements, and the damage the effect added is
value * (1 - 1/F). Summed over a context:

  realized = added / (total - added)      what it added, at the uptime it had
  full     = damage with it on every hit / damage with it on none, - 1

How F is found depends on the effect's kind (each is checked against the
measured pairs in effects.py / critmult.py):

  taken   Major / Minor Vulnerability: (1 + sum with) / (1 + sum without),
          10 and 5 points, as measured to four digits. Touch of Z'en is in the
          same sum, with a point for each damage-over-time effect its wearer
          has on the target, 5 at most (zen_scan.py, zen_count.py).
  crit    critical damage effects, critical hits only. Two estimates. 'realized'
          is the measured one: the factor among pairs with a like sum of the
          other critical damage points on the hit (CRIT_EDGES), a 5%-winsorized
          mean. 'model' is the player's own critical damage plus the points
          that stood, capped at 125, or 155 for a holder of Above and Beyond.
          A holder's own critical damage is measured from pairs under 152 when
          at least 30 are available; otherwise the prior per-player estimate
          or default is used. Fated Fortune and a Minor Force the player cast
          on themselves are the player's own; the group's effects are valued
          on top of them.
  armour  resistance debuffs: the measured factor among pairs with a like sum of
          other armour debuffs on the target (the cap makes the factor depend on
          what else stands), a 5%-winsorized mean. Exploitation goes with them:
          it is 2,974 penetration on the attacker, not a debuff on the target,
          and draws on the same resistance.
  person  everything else: the player's own median factor when they have 15 or
          more pairs, else the median of their group size, scaled by how the
          hit's ability answers the effect (the ability's median over the
          effect's median, for an ability with 40 or more pairs; light attacks
          and some procs do not move with weapon damage at all; an ability with
          too few pairs gets the damage-weighted mean of the measured ones of
          its kind, tick or direct hit). CAST_FIXED abilities take the
          attacker's effects at their cast (cast_groups.py) and count in full.
          'pooled' is the same without the ability step.

  pair    Brutality and Sorcery of one rank do not stack (statpairs.py; why
          is not established, and 12.1 took Sorcery out), so the
          effect is 'either one stands'. Its pairs are those in which one of
          the two flipped while the other was absent; then as 'person'.
  chance  Minor Savagery or Prophecy (again either one: critrate.py): 6 points
          of critical chance. A hit's expected size is 1 + c * b for critical
          chance c and critical bonus b, so the factor on a hit under the buff
          is (1 + c*b) / (1 + (c - 0.06)*b), with c the player's own critical
          share under the buff in this context and b the hit's bonus by the
          cap model. 'at_measured' uses the points critrate.py measured.
  horn    Aggressive Horn's larger pools: the one factor horn.py measured (its
          Major Force is counted under Major Force).

The placebos go through the 'person' arithmetic too: what they "add" is the
floor under which a figure here means nothing.
"""
import json
import os

import numpy as np
import pandas as pd

from load import load
from pairs_lib import fight_frame, load_pairs, meta
from reach import MIN_DUR, contexts
from standard import clear
from watch import SRC_BITS, SRC_PLACEBO, TGT_BITS, TGT_PLACEBO

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

ARMOUR = {"Major Breach": 5948, "Minor Breach": 2974, "Crusher": 2108, "Roar of Alkosh": 6000,
          "Crimson Oath's Rive": 3541, "Tremorscale": 2640, "Runic Sunder": 2200, "Crystal Weapon": 1000}
SRC_ARMOUR = {"Exploitation": 2974}    # penetration on the attacker, from the same resistance (since 12.1)
# the group's critical damage effects, on the attacker and on the target
SRC_CRIT = {"Major Force": 20, "Minor Force": 10, "Lucent Echoes": 11}
TGT_CRIT = {"Major Brittle": 20, "Minor Brittle": 10, "Flame Weakness": 5, "Frost Weakness": 5,
            "Shock Weakness": 5, "Elemental Catalyst": 15}
OWN_CRIT = {"Fated Fortune": 12}       # the player's own, plus a self-cast Minor Force
GROUP_CRIT = {**SRC_CRIT, **TGT_CRIT}
TAKEN = {"Major Vulnerability": 10, "Minor Vulnerability": 5}
ZEN, ZEN_MAX = "Touch of Z'en", 5      # in the same sum: a point per damage-over-time effect of its wearer on the target
JOINT = {"Major Brutality or Sorcery": ("Major Brutality", "Major Sorcery"),
         "Minor Brutality or Sorcery": ("Minor Brutality", "Minor Sorcery")}
PERSON = ["Major Courage", "Minor Courage", "Powerful Assault", "Pearlescent Ward",
          "Major Slayer", "Major Berserk", "Minor Berserk", "Magical Banner",
          "Off Balance", "Aura of Pride", "Resonating Glyphic",
          "Bright Harbinger", "Calculated Defense", "Standard of Might",
          "Shattering Banner", "Bloody Knife", "Chilling Knife", "Shattering Knife",
          "Venomous Knife", "Heat Shock", "Traumatic Burns", "Behemoth's Vulnerability"] + list(JOINT)
# weapon and spell damage, flat or percent: an ability with too few pairs of
# its own answers these as it answers Major Courage
WD = {"Minor Courage", "Powerful Assault", "Pearlescent Ward", "Aura of Pride", "Resonating Glyphic"} | set(JOINT)
HORN = 1.0229                          # horn.py: large groups, 5,428 pairs in which only the horn flipped (5,552 in all)
CHANCE = 0.06                          # Minor Savagery / Prophecy: 1,314 rating, the game's own figure
CAST_FIXED = {40385, 182989}           # Barbed Trap, Fulminating Rune
ARMOUR_EDGES = np.array([0, 2000, 5000, 8000, 11000, 14000, 10**9])
CRIT_EDGES = np.array([0, 10, 25, 40, 55, 10**9])
DEFAULT_OWN_CD = 72.0
CAP = 125.0
AAB_CAP = 155.0
AAB_OWN_CD_LIMIT = 152.0
MIN_ABILITY_PAIRS = 40


def bit(mask, table, name):
    return ((mask >> np.uint64(table[name])) & np.uint64(1)).astype(bool)


def armour_sum(tmask, smask, skip=None):
    """The resistance the group's effects take from the target for this hit: the debuffs on it and the attacker's Exploitation."""
    s = np.zeros(len(tmask), dtype=np.int32)
    for n, v in ARMOUR.items():
        if n != skip:
            s += v * bit(tmask, TGT_BITS, n)
    for n, v in SRC_ARMOUR.items():
        if n != skip:
            s += v * bit(smask, SRC_BITS, n)
    return s


def crit_parts(smask, tmask, pmask):
    """(the player's own extra points, the group's points) on each hit."""
    own = np.zeros(len(smask), dtype=np.float64)
    for n, v in OWN_CRIT.items():
        own += v * bit(smask, SRC_BITS, n)
    mf_self = bit(pmask, SRC_BITS, "Minor Force")
    own += 10.0 * mf_self
    grp = np.zeros(len(smask), dtype=np.float64)
    for n, v in SRC_CRIT.items():
        on = bit(smask, SRC_BITS, n)
        if n == "Minor Force":
            on = on & ~mf_self
        grp += v * on
    for n, v in TGT_CRIT.items():
        grp += v * bit(tmask, TGT_BITS, n)
    return own, grp


def wmean(lr):
    lo, hi = np.percentile(lr, [5, 95])
    return float(np.clip(lr, lo, hi).mean())


def nearest(table, name, size, b, n_buckets):
    """The factor of the bucket, or of the nearest measured one (the higher of
    two equally near: the smaller factor)."""
    if (name, size, b) in table:
        return table[(name, size, b)]
    have = [x for x in range(n_buckets) if (name, size, x) in table]
    if not have:
        return table.get((name, size, -1), np.nan)
    return table[(name, size, min(have, key=lambda x: (abs(x - b), -x)))]


def holders(m, aab):
    """Whether each player of the scans holds Above and Beyond, by formula/out_aab.json.

    The file and the scans name a player by the same key only when both were made under the same salt
    (local_inputs.salt), and the file knows a log's players only when formula/aab_holders.py read that log. A
    player it does not know counts as no holder, with a cap of 125, so a file of another salt or of fewer logs
    would move the value tables without a word. Two checks, log by log, stop that:

    - a log of the scans that the file does not hold at all (the file is of another list of logs);
    - a log whose players the file holds, none of them among the scans' players (another salt).

    A player the file does not know is no sign by itself: it holds only those with a PLAYER_INFO line, 3,380 of the
    7,271 players of version 0.8's scans, and two of the 406 logs have no such line. In those scans every other log
    has at least one player in common. Until the salt came out of scan.py (January 2027) it was one constant.
    """
    logs = m["logs"]
    absent = sum(name not in aab for name in logs)
    if absent:
        raise SystemExit(f"formula/out_aab.json does not hold {absent} of the scans' {len(logs)} logs: it was made "
                         "from another list of logs. Run formula/aab_holders.py again (README.md, Running the survey)")
    found = [aab[logs[p["log"]]].get(p["key"]) for p in m["players"]]
    known = {logs[p["log"]] for p, f in zip(m["players"], found) if f is not None}
    strange = sum(bool(aab[name]) and name not in known for name in logs)
    if strange:
        raise SystemExit(f"formula/out_aab.json names none of the scans' players in {strange} of {len(logs)} logs: it "
                         "was made under another salt. Run formula/aab_holders.py again (README.md, Running the survey)")
    return np.array([f == 1 for f in found])


def main():
    hits, fights, logs, players = load()
    zen_count = np.load(os.path.join(HERE, "data", "_zen_count.npy"))
    assert len(zen_count) == len(hits)
    m = meta()
    ff = fight_frame(m)
    ff["ctx"] = contexts(ff)
    person_keys = np.array([p["key"] for p in m["players"]])
    uniq, person_of_gs = np.unique(person_keys, return_inverse=True)
    aab = json.load(open(os.path.join(HERE, "formula", "out_aab.json"), encoding="utf-8"))
    holder_gs = holders(m, aab)

    # ---- factors from the pairs ----
    allp = load_pairs()
    pr = allp[allp.cls.isin([1, 2]) & allp.clear].merge(ff[["gf", "sizec"]], on="gf", how="left")
    pr["person"] = person_of_gs[pr.gs.to_numpy()]
    joint_rows = []
    for label, (one, two) in JOINT.items():
        for x, y in ((one, two), (two, one)):
            d = pr[pr.name == x]
            d = d[(d.s_other.to_numpy().astype(np.uint64) & np.uint64(1 << SRC_BITS[y])) == 0].copy()
            d["name"] = label
            joint_rows.append(d)
    pr = pd.concat([pr] + joint_rows, ignore_index=True)
    armour_f = {}       # (effect, size, bucket) -> factor ; (effect, size, -1) -> overall
    for name in [*ARMOUR, *SRC_ARMOUR]:
        d = pr[pr.name == name]
        if not len(d):
            continue
        so = armour_sum(d.t_other.to_numpy().astype(np.uint64), d.s_other.to_numpy().astype(np.uint64), skip=name)
        bk = np.searchsorted(ARMOUR_EDGES, so, side="right") - 1
        for size in (1, 2):
            ds = d.sizec.to_numpy() == size
            if ds.sum() >= 40:
                armour_f[(name, size, -1)] = np.exp(wmean(d.lr.to_numpy()[ds]))
            for b in range(len(ARMOUR_EDGES) - 1):
                sel = ds & (bk == b)
                if sel.sum() >= 40:
                    armour_f[(name, size, b)] = np.exp(wmean(d.lr.to_numpy()[sel]))
    # critical damage effects by the other critical damage points on the hit.
    # A pair's own-cast Minor Force is not in the pair table: every Minor Force
    # counts as 10 other points here, whoever cast it.
    crit_f = {}
    for name, pts in list(SRC_CRIT.items()) + list(TGT_CRIT.items()) + list(OWN_CRIT.items()):
        d = pr[(pr.name == name) & (pr.crit == 1)]
        if not len(d):
            continue
        s_o, t_o = d.s_other.to_numpy().astype(np.uint64), d.t_other.to_numpy().astype(np.uint64)
        other = np.zeros(len(d))
        for n2, v2 in list(SRC_CRIT.items()) + list(OWN_CRIT.items()):
            if n2 != name:
                other += v2 * bit(s_o, SRC_BITS, n2)
        for n2, v2 in TGT_CRIT.items():
            if n2 != name:
                other += v2 * bit(t_o, TGT_BITS, n2)
        bk = np.searchsorted(CRIT_EDGES, other, side="right") - 1
        for size in (1, 2):
            ds = d.sizec.to_numpy() == size
            if ds.sum() >= 40:
                crit_f[(name, size, -1)] = np.exp(wmean(d.lr.to_numpy()[ds]))
            for b in range(len(CRIT_EDGES) - 1):
                sel = ds & (bk == b)
                if sel.sum() >= 40:
                    crit_f[(name, size, b)] = np.exp(wmean(d.lr.to_numpy()[sel]))
    # 'person' effects (and the placebos): the effect's median, each ability's answer, each person's factor
    placebos = [n for n in SRC_PLACEBO + TGT_PLACEBO]
    person_f = {}       # (effect, size) -> (lr0, {aid: r}, array of lr by person, default lr, pooled array, pooled default)
    for name in PERSON + placebos:
        for size in (1, 2):
            d = pr[(pr.name == name) & (pr.sizec == size)]
            if len(d) < 40:
                continue
            lr0 = float(d.lr.median())
            r = {}
            if name in PERSON and lr0 > 0.005:
                g = d.groupby("aid").lr.agg(["median", "size"])
                g = g[g["size"] >= MIN_ABILITY_PAIRS]
                r = {int(a): float(np.clip(v / lr0, 0.0, 1.6)) for a, v in g["median"].items()}
                for a in CAST_FIXED:
                    if a in r:
                        r[a] = 1.0
                if name in WD and ("Major Courage", size) in person_f:
                    r = {**person_f[("Major Courage", size)][1], **r}
            # the person's factor on an ability that answers like the median one
            rr = d.aid.map(r).to_numpy(dtype=float)
            keep = np.isnan(rr) | (rr >= 0.5)
            adj = d.lr.to_numpy() / np.where(np.isnan(rr), 1.0, np.maximum(rr, 0.5))
            dd = pd.DataFrame({"person": d.person.to_numpy()[keep], "x": adj[keep]})
            arr = np.full(len(uniq), np.nan)
            g = dd.groupby("person").x.agg(["median", "size"])
            g = g[g["size"] >= 15]
            arr[g.index.to_numpy()] = g["median"].to_numpy()
            pooled = np.full(len(uniq), np.nan)
            g = d.groupby("person").lr.agg(["median", "size"])
            g = g[g["size"] >= 15]
            pooled[g.index.to_numpy()] = g["median"].to_numpy()
            person_f[(name, size)] = (lr0, r, arr, float(np.median(dd.x)) if len(dd) else lr0, pooled, lr0)

    # ---- the player's own critical damage, measured ----
    cm = pd.read_pickle(os.path.join(OUT, "critmult.pkl"))
    cm["pid"] = person_of_gs[cm.gs.to_numpy()]
    cm["holder"] = holder_gs[cm.gs.to_numpy()]
    under = cm[cm.cd < 122]
    g = under.assign(own=under.cd - under.group).groupby("pid").own.agg(["median", "size"])
    own_cd = np.full(len(uniq), DEFAULT_OWN_CD)
    ok = g[g["size"] >= 30]
    own_cd[ok.index.to_numpy()] = ok["median"].to_numpy()
    holder_under = cm[cm["holder"] & (cm.cd < AAB_OWN_CD_LIMIT)]
    gh = holder_under.assign(own=holder_under.cd - holder_under.group).groupby("pid").own.agg(["median", "size"])
    holder_own_cd = np.full(len(uniq), np.nan)
    holder_ok = gh[gh["size"] >= 30]
    holder_own_cd[holder_ok.index.to_numpy()] = holder_ok["median"].to_numpy()
    print("own critical damage known for", len(ok), "people; for", len(holder_ok), "holders")
    with open(os.path.join(OUT, "critrate.json"), encoding="utf-8") as fh:
        cr = json.load(fh)
    counted_ids = np.array(cr["abilities"])
    chance_measured = {2: cr["pairs"]["large groups"]["minor"]["diff"], 1: cr["pairs"]["small groups"]["minor"]["diff"]}

    h = np.asarray(hits)
    zen_h = zen_count[h["kind"] <= 5]
    h = h[h["kind"] <= 5]
    clear(h, fights)      # Standard of Might in 11.2: its caster's alone
    ctx_of = ff.ctx.to_numpy()
    rows = []
    per_log = []
    per_fight = []      # boss hits only: what each effect added in each fight (for brought.py)
    notes = []
    for ctx in ("12 vet trial", "2-4 vet", "2-4 normal"):
        in_ctx = ctx_of[h["gf"]] == ctx
        for scope in ("boss", "all"):
            sel = in_ctx & ((h["boss"] == 1) if scope == "boss" else True)
            hs, zs = h[sel], zen_h[sel]
            if scope == "boss":
                # fights whose boss hits span MIN_DUR or more
                gf = hs["gf"]
                first = pd.Series(hs["ms"]).groupby(gf).min()
                last = pd.Series(hs["ms"]).groupby(gf).max()
                keep = ((last - first) / 1000.0 >= MIN_DUR)
                used = np.isin(gf, keep[keep].index.to_numpy())
                hs, zs = hs[used], zs[used]
            val = hs["val"].astype(np.float64)
            total = val.sum()
            nfight = len(np.unique(hs["gf"]))
            size = 2 if ctx.startswith("12") else 1
            crit = (hs["kind"] == 1) | (hs["kind"] == 3)
            tick = hs["kind"] >= 2
            sm, tm, pm = hs["smask"], hs["tmask"], hs["pmask"]
            pid = person_of_gs[hs["gs"]]
            holder = holder_gs[hs["gs"]]
            own_base = np.where(holder & np.isfinite(holder_own_cd[pid]), holder_own_cd[pid], own_cd[pid])
            cap = np.where(holder, AAB_CAP, CAP)
            logi = hs["log"]
            aid = hs["aid"]
            fight_ids, fight_of = np.unique(hs["gf"], return_inverse=True)
            fight_total = np.bincount(fight_of, weights=val, minlength=len(fight_ids))
            fight_log = np.zeros(len(fight_ids), dtype=np.int64)
            fight_log[fight_of] = logi

            def add(name, on, f_on, f_off, affected, kind, extra=None):
                """on: effect stands; f_on: factor it put on hits where it stands;
                f_off: factor it would put on hits where it does not; affected: hits it can touch."""
                added = np.where(on & affected, val * (1 - 1 / f_on), 0.0)
                base = val - added                       # damage with the effect on no hit
                full = np.where(affected, base * np.where(on, f_on, f_off), base)
                a = added.sum()
                row = {"ctx": ctx, "scope": scope, "effect": name, "kind": kind, "fights": nfight,
                       "reach": (val * on).sum() / total,
                       "factor": float(np.average(f_on[on & affected], weights=val[on & affected])) if (on & affected).any() else np.nan,
                       "realized": a / (total - a), "full": full.sum() / base.sum() - 1}
                if extra:
                    row.update(extra)
                rows.append(row)
                al = np.bincount(logi, weights=added, minlength=len(logs))
                tl = np.bincount(logi, weights=val, minlength=len(logs))
                per_log.append((ctx, scope, name, al, tl))
                if scope == "boss":
                    per_fight.append(pd.DataFrame({
                        "ctx": ctx, "effect": name, "kind": kind, "gf": fight_ids, "log": fight_log,
                        "added": np.bincount(fight_of, weights=added, minlength=len(fight_ids)),
                        "on": np.bincount(fight_of, weights=val * on, minlength=len(fight_ids)),
                        "total": fight_total}))
                return a / (total - a)

            def quiet(on, f, affected):
                a = np.where(on & affected, val * (1 - 1 / f), 0.0).sum()
                return a / (total - a)

            # taken
            zen_on = bit(tm, TGT_BITS, ZEN)
            known = zen_on & (zs >= 0)
            zen_mean = float(np.average(np.minimum(zs[known], ZEN_MAX), weights=val[known])) if known.any() else 0.0
            zen_pts = np.where(zs >= 0, np.minimum(zs, ZEN_MAX), zen_mean)     # off Z'en's hits: what it would bring there, its mean
            tsum = 10.0 * bit(tm, TGT_BITS, "Major Vulnerability") + 5.0 * bit(tm, TGT_BITS, "Minor Vulnerability") + zen_pts * zen_on
            for name, pts in TAKEN.items():
                on = bit(tm, TGT_BITS, name)
                other = tsum - pts * on
                f = (100 + other + pts) / (100 + other)
                add(name, on, f, f, np.ones(len(hs), bool), "taken")
            if zen_on.any():
                other = tsum - zen_pts * zen_on
                f = (100 + other + zen_pts) / (100 + other)
                five = (100 + other + ZEN_MAX) / (100 + other)
                add(ZEN, zen_on, f, f, np.ones(len(hs), bool), "taken", {"mean_count": zen_mean, "at_five": quiet(zen_on, five, np.ones(len(hs), bool))})
            # crit
            ownx, gpts = crit_parts(sm, tm, pm)
            own = own_base + ownx
            mf_self = bit(pm, SRC_BITS, "Minor Force")
            for name, pts in list(SRC_CRIT.items()) + list(TGT_CRIT.items()) + list(OWN_CRIT.items()):
                on = bit(sm, SRC_BITS, name) if name in SRC_BITS else bit(tm, TGT_BITS, name)
                label = name
                if name == "Minor Force":
                    on = on & ~mf_self
                    label = "Minor Force (from someone else)"
                if name in OWN_CRIT:
                    label = name + " (the player's own)"
                if not on.any():
                    continue
                others = ownx + gpts - pts * on
                model = {}
                for shift in (0.0, 5.0):
                    base_own = own_base + shift
                    fm = (1 + np.minimum(cap, base_own + others + pts) / 100) / (1 + np.minimum(cap, base_own + others) / 100)
                    model[shift] = quiet(on, fm, crit)
                if (name, size, -1) in crit_f:
                    bk = np.searchsorted(CRIT_EDGES, others, side="right") - 1
                    f = np.ones(len(hs))
                    for b in range(len(CRIT_EDGES) - 1):
                        f[bk == b] = nearest(crit_f, name, size, b, len(CRIT_EDGES) - 1)
                    f = np.maximum(f, 1.0)
                else:
                    f = (1 + np.minimum(cap, own + gpts - pts * on + pts) / 100) / (1 + np.minimum(cap, own + gpts - pts * on) / 100)
                add(label, on, f, f, crit, "crit", {"model": model[0.0], "model_own5": model[5.0]})
            if mf_self.any():
                others = ownx + gpts - 10.0 * mf_self
                fm = (1 + np.minimum(cap, own_base + others + 10) / 100) / (1 + np.minimum(cap, own_base + others) / 100)
                add("Minor Force (the player's own)", mf_self, fm, fm, crit, "crit", {"model": quiet(mf_self, fm, crit)})
            # the group's critical damage effects together, by the model, as fitted and with 5 more own points
            on_any = gpts > 0
            res_b = {}
            for shift in (0.0, 5.0):
                o = own + shift
                f_any = (1 + np.minimum(cap, o + gpts) / 100) / (1 + np.minimum(cap, o) / 100)
                f_any = np.where(on_any, f_any, 1.0)
                res_b[shift] = (f_any, quiet(on_any, f_any, crit))

            def chain(order):
                """The group's effects put on one after another, each at the factor
                measured for the points that already stand (the player's own extras,
                then the effects before it): no cap model, only the pairs."""
                acc = ownx.copy()
                lf = np.zeros(len(hs))
                nb = len(CRIT_EDGES) - 1
                for name in order:
                    pts = GROUP_CRIT[name]
                    on = bit(sm, SRC_BITS, name) if name in SRC_CRIT else bit(tm, TGT_BITS, name)
                    if name == "Minor Force":
                        on = on & ~mf_self
                    if not on.any():
                        continue
                    if (name, size, -1) in crit_f:
                        bk = np.searchsorted(CRIT_EDGES, acc, side="right") - 1
                        f = np.ones(len(hs))
                        for b in range(nb):
                            f[bk == b] = nearest(crit_f, name, size, b, nb)
                        f = np.maximum(f, 1.0)
                    else:
                        f = (1 + np.minimum(cap, own_base + acc + pts) / 100) / (1 + np.minimum(cap, own_base + acc) / 100)
                    lf += np.where(on, np.log(f), 0.0)
                    acc = acc + pts * on
                return np.exp(lf)
            order = sorted(GROUP_CRIT, key=lambda n: -GROUP_CRIT[n])
            ch = [quiet(on_any, chain(o), crit) for o in (order, order[::-1])]
            add("(the group's critical damage effects together)", on_any, res_b[0.0][0], np.ones(len(hs)), crit, "crit",
                {"model": res_b[0.0][1], "model_own5": res_b[5.0][1], "chain_big_first": ch[0], "chain_small_first": ch[1]})
            f_all = (1 + np.minimum(cap, own + gpts) / 100) / (1 + np.minimum(cap, own_base) / 100)
            notes.append(f"{ctx}, {scope}: critical hits are {val[crit].sum() / total:.1%} of the damage; the group's points on a critical hit: "
                         f"damage-weighted mean {np.average(gpts[crit], weights=val[crit]):.1f}, the player's own extra (Fated Fortune, own Minor Force) {np.average(ownx[crit], weights=val[crit]):.1f}; "
                         f"share of critical damage at the cap by the model: {val[crit & (own + gpts >= cap)].sum() / val[crit].sum():.1%} "
                         f"(with 5 more own points: {val[crit & (own + 5 + gpts >= cap)].sum() / val[crit].sum():.1%}); "
                         f"everything followed, own extras too, added {quiet(np.ones(len(hs), bool), np.maximum(f_all, 1.0), crit):.1%}")
            # critical chance: Minor Savagery or Prophecy
            minor = bit(sm, SRC_BITS, "Minor Savagery") | bit(sm, SRC_BITS, "Minor Prophecy")
            counted = np.isin(aid, counted_ids)
            bonus = np.minimum(cap, own + gpts) / 100.0     # the hit's critical bonus, were it critical

            def rate(sel):
                n = np.bincount(pid[sel], minlength=len(uniq))
                k = np.bincount(pid[sel], weights=crit[sel].astype(float), minlength=len(uniq))
                return np.where(n >= 200, k / np.maximum(n, 1), k.sum() / max(n.sum(), 1))[pid]
            if minor.any():
                c_on, c_off = rate(counted & minor), rate(counted & ~minor)
                alt = {}
                for key, delta in (("game", CHANCE), ("measured", chance_measured[size])):
                    f_on = (1 + c_on * bonus) / (1 + np.maximum(c_on - delta, 0.0) * bonus)
                    f_off = (1 + np.minimum(c_off + delta, 1.0) * bonus) / (1 + c_off * bonus)
                    alt[key] = (f_on, f_off)
                add("Minor Savagery or Prophecy", minor, alt["game"][0], alt["game"][1], counted, "chance",
                    {"at_measured": quiet(minor, alt["measured"][0], counted)})
            # the war horn's larger pools
            horn = bit(sm, SRC_BITS, "Aggressive Horn")
            if horn.any():
                add("Aggressive Horn (the larger pools)", horn, np.full(len(hs), HORN), np.full(len(hs), HORN), np.ones(len(hs), bool), "horn")
            # armour
            for name in [*ARMOUR, *SRC_ARMOUR]:
                on = bit(sm, SRC_BITS, name) if name in SRC_ARMOUR else bit(tm, TGT_BITS, name)
                if not on.any() or (name, size, -1) not in armour_f:
                    if on.any():
                        notes.append(f"{ctx}, {scope}: {name} stood on {val[on].sum() / total:.2%} of the damage and has too few pairs in groups of this size for a factor")
                    continue
                so = armour_sum(tm, sm, skip=name)
                bk = np.searchsorted(ARMOUR_EDGES, so, side="right") - 1
                f = np.ones(len(hs))
                for b in range(len(ARMOUR_EDGES) - 1):
                    f[bk == b] = nearest(armour_f, name, size, b, len(ARMOUR_EDGES) - 1)
                add(name, on, f, f, np.ones(len(hs), bool), "armour")
            # person, and the placebos through the same arithmetic
            for name in PERSON + placebos:
                if (name, size) not in person_f:
                    continue
                if name in JOINT:
                    on = bit(sm, SRC_BITS, JOINT[name][0]) | bit(sm, SRC_BITS, JOINT[name][1])
                else:
                    table = SRC_BITS if name in SRC_BITS else TGT_BITS
                    on = bit(sm if name in SRC_BITS else tm, table, name)
                if not on.any():
                    continue
                lr0, r, arr, dflt, pooled, pdflt = person_f[(name, size)]
                lp = arr[pid]
                lp = np.where(np.isnan(lp), dflt, lp)
                # how the hit's ability answers: measured, else the damage-weighted mean of its kind
                ra = pd.Series(aid).map(r).to_numpy(dtype=float).copy() if r else np.full(len(hs), 1.0)
                extra = {}
                if r:
                    known = ~np.isnan(ra)
                    for k in (True, False):
                        w = on & known & (tick == k)
                        mean_r = float(np.average(ra[w], weights=val[w])) if w.any() else 1.0
                        ra[~known & (tick == k)] = mean_r
                    w = on & known
                    extra = {"measured_share": float(val[w].sum() / val[on].sum()),
                             "flat_share": float(val[w & (ra < 0.25)].sum() / val[w].sum()) if w.any() else np.nan}
                f = np.exp(np.maximum(lp * ra, 0.0))
                lpool = pooled[pid]
                lpool = np.where(np.isnan(lpool), pdflt, lpool)
                extra["pooled"] = quiet(on, np.exp(np.maximum(lpool, 0.0)), np.ones(len(hs), bool))
                add(name, on, f, f, np.ones(len(hs), bool), "placebo" if name in placebos else "person", extra)
    res = pd.DataFrame(rows)
    # bootstrap the realized figure over logs
    rng = np.random.default_rng(11)
    lo, hi_ = [], []
    for (ctx, scope, name, al, tl) in per_log:
        idx = np.nonzero(tl > 0)[0]
        if len(idx) < 5:
            lo.append(np.nan)
            hi_.append(np.nan)
            continue
        picks = rng.integers(0, len(idx), size=(400, len(idx)))
        a = al[idx][picks].sum(axis=1)
        t = tl[idx][picks].sum(axis=1)
        q = np.percentile(a / (t - a), [2.5, 97.5])
        lo.append(q[0])
        hi_.append(q[1])
    res["lo"], res["hi"] = lo, hi_
    res.to_csv(os.path.join(OUT, "uplift.csv"), index=False)
    pd.concat(per_fight, ignore_index=True).to_pickle(os.path.join(OUT, "uplift_fights.pkl"))
    pd.set_option("display.width", 260)
    pd.set_option("display.max_rows", 400)
    pct = "{:.1%}".format

    def pc2(x):
        return "" if pd.isna(x) else f"{x:.1%}"
    for ctx in ("12 vet trial", "2-4 vet", "2-4 normal"):
        for scope in ("boss", "all"):
            t = res[(res.ctx == ctx) & (res.scope == scope) & (res.kind != "placebo")].sort_values("realized", ascending=False)
            print(f"\n== {ctx}, {scope} hits ({int(t.fights.max())} fights) ==")
            print(t[["effect", "kind", "reach", "factor", "realized", "lo", "hi", "full", "model", "model_own5", "chain_big_first", "chain_small_first",
                     "at_measured", "pooled", "measured_share", "flat_share"]].to_string(
                index=False, formatters={"reach": pct, "realized": pct, "lo": pct, "hi": pct, "full": pct, "factor": "{:.4f}".format,
                                         "model": pc2, "model_own5": pc2, "chain_big_first": pc2, "chain_small_first": pc2, "at_measured": pc2,
                                         "pooled": pc2, "measured_share": pc2, "flat_share": pc2}))
            pl = res[(res.ctx == ctx) & (res.scope == scope) & (res.kind == "placebo")].sort_values("realized", ascending=False)
            if len(pl):
                print(f"  placebos through the same arithmetic: {len(pl)} effects; 'added' from {pl.realized.min():.2%} to {pl.realized.max():.2%} "
                      f"(the largest: {', '.join(f'{r.effect} {r.realized:.2%}' for r in pl.head(3).itertuples())}); pooled, without the ability step: up to {pl.pooled.max():.2%}")
    print()
    for n in notes:
        print(n)
    print("\n== armour effects: measured factor by the resistance the others had taken (the debuffs on the target, Exploitation on the attacker) ==")
    for (name, size, b), f in sorted(armour_f.items()):
        label = "all" if b < 0 else f"{ARMOUR_EDGES[b]}-{ARMOUR_EDGES[b + 1] if ARMOUR_EDGES[b + 1] < 10**8 else ''}"
        print(f"  {name:22s} {'large' if size == 2 else 'small'} {label:14s} {f:.4f}")
    print("\n== critical damage effects: measured factor on critical hits by the other critical damage points on the hit ==")
    for (name, size, b), f in sorted(crit_f.items()):
        label = "all" if b < 0 else f"{CRIT_EDGES[b]}-{CRIT_EDGES[b + 1] if CRIT_EDGES[b + 1] < 10**8 else ''}"
        print(f"  {name:22s} {'large' if size == 2 else 'small'} {label:14s} {f:.4f}")
    print("\n== how abilities answer each effect (large groups; abilities with 40 or more pairs) ==")
    for name in PERSON:
        if (name, 2) not in person_f:
            continue
        lr0, r, arr, dflt, pooled, pdflt = person_f[(name, 2)]
        if r:
            v = np.array(list(r.values()))
            print(f"  {name:18s} median factor {np.exp(lr0):.4f}; {len(v)} abilities: answer under a quarter of it {int((v < 0.25).sum())}, a quarter to three quarters {int(((v >= 0.25) & (v < 0.75)).sum())}, "
                  f"about all {int(((v >= 0.75) & (v <= 1.25)).sum())}, more {int((v > 1.25).sum())}")


if __name__ == "__main__":
    main()
