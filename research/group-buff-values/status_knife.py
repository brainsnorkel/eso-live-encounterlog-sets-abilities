"""The "status knife": the scribed Traveling Knife with the Assassin's Misery script.

The script leaves effect 217353 on the enemy hit (the client's table names it "Misery Knife";
its text on the knife: "Increases the chance to apply status effects on enemies by <<1>> for
<<2>>"). knife_scan.py reads it from the raw logs and knife_join.py lines that pass up with the
scan's hits. This tool asks, over the boss fights of the value table:

  who throws it   how many fights had it (it stood on HAD or more of the boss damage, the paper's
                  line), how much of the boss damage was dealt while it stood, who threw it
  what it does    status effects put on the boss per hit, by the same player in the same fight,
                  with the effect standing and without; the status effects standing on the boss,
                  their own damage, and the Minor debuffs three of them carry, with and without,
                  over the fight and again inside slices of BIN_S seconds; and what those
                  differences come to in boss damage, with the paper's factors for the Minor debuffs
  what it costs   a damage dealer who throws it, against the fight's other damage dealers (the
                  paper's carrier's gap, with its rules: roles_all.py)
  who gains       the Warden Class Mastery Wild Adaptation ("Gain <<1>> Weapon and Spell Damage for
                  each status effect on your target"): hits of its holders against hits of everyone
                  else when the count of status effects on the target changed between two hits

A comparison of fights with the knife against fights without compares groups (the paper's 3.1).
The comparisons here are inside a fight: the same players on the same boss, with the effect
standing and without. They are still not an experiment: the effect is down at a fight's start and
when its thrower is dead or away, so the first RAMP_S seconds of a fight are left out of every
"without", and what is left is called an association in the text.

Usage: status_knife.py      writes out/status_knife.txt and out/status_knife.json. No name or key is printed or written.
"""
import collections
import glob
import json
import os
import re

import numpy as np
import pandas as pd

from load import DATA, load
from pairs_lib import cluster_boot_median, fight_frame, meta
from watch import REAL_MASK, SRC_BITS, STATUS, TGT_BITS

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
KNIFE_DIR = os.path.join(HERE, "data_knife")
CTXS = ("12 vet trial", "2-4 vet")
HAD = 0.05                 # the share of a fight's boss damage the effect stood on, for the fight to have had it
THROWER = 1                # times a player put the effect on a boss anew in a fight, to be one of its throwers
#                            (a copy that is renewed in time is written once, so one is enough)
BIN_S = 30                 # the length of the slices of a fight that the time-local comparison is made within
BIN_MIN = 0.20             # the share of a slice's boss damage each state needs
RAMP_S = 15                # seconds from a fight's first boss hit left out of every "without"
MIN_HITS = 40              # a player's hits on the boss in each state, for the paired rate
KNIFE = re.compile(r" Knife$")
STATUS_DMG = {18084: "Burning", 21929: "Poisoned", 148801: "Hemorrhaging", 148800: "Sundered", 21481: "Chilled",
              148797: "Overcharged", 21487: "Concussion", 21925: "Diseased", 215779: "Diseased"}
MINORS = ["Minor Breach", "Minor Vulnerability", "Minor Brittle"]
# effects the knife cannot touch: debuffs on the boss, and buffs on the attacker. If these too stand more while the
# knife's debuff stands, a comparison of the two states measures the moment and not the knife (knife_gaps.py's list)
PLACEBO_T = ["Major Breach", "Crusher", "Major Vulnerability", "Major Brittle", "Roar of Alkosh", "Touch of Z'en"]
PLACEBO_S = ["Major Courage", "Minor Courage", "Major Slayer", "Major Force"]
MAX_GAP_MS = 4000
NEAR_MS = 30
MIN_PEERS = {"12 vet trial": 4, "2-4 vet": 1}     # other damage dealers a fight needs for the thrower's gap (roles_all.py)
HEALING_SHARE = 0.20                               # of a fight's healing of others: a healer the role rule missed


def bit(mask, n):
    return ((mask >> np.uint64(TGT_BITS[n])) & np.uint64(1)).astype(bool)


def sbit(mask, n):
    return ((mask >> np.uint64(SRC_BITS[n])) & np.uint64(1)).astype(bool)


def boot_diff(v, n_boot=400, seed=13):
    """95% interval of sum a / sum b - sum c / sum d over the rows of v (one row per log), resampling whole logs."""
    v = v[(v[:, 1] > 0) | (v[:, 3] > 0)]
    rng = np.random.default_rng(seed)
    out = np.empty(n_boot)
    for i in range(n_boot):
        s = v[rng.integers(0, len(v), len(v))].sum(axis=0)
        out[i] = s[0] / s[1] - s[2] / s[3] if s[1] and s[3] else np.nan
    return tuple(float(x) for x in np.nanpercentile(out, [2.5, 97.5]))


def boot_ratio(num1, den1, num0, den0, clusters, n_boot=400, seed=11):
    """95% interval of (sum num1 / sum den1) / (sum num0 / sum den0), resampling whole logs."""
    df = pd.DataFrame({"a": num1, "b": den1, "c": num0, "d": den0, "k": clusters}).groupby("k").sum()
    v = df.to_numpy(dtype=np.float64)
    if len(v) < 5:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    out = np.empty(n_boot)
    for i in range(n_boot):
        s = v[rng.integers(0, len(v), len(v))].sum(axis=0)
        out[i] = (s[0] / s[1]) / (s[2] / s[3]) if s[1] and s[2] and s[3] else np.nan
    return tuple(np.nanpercentile(out, [2.5, 97.5]))


def main():
    lines = []
    res = {}

    def say(text=""):
        print(text)
        lines.append(text)

    m = meta()
    ff = fight_frame(m)
    hits, _fights, logs, players = load()
    h = np.asarray(hits)
    k = np.load(os.path.join(KNIFE_DIR, "_all.npy"))
    holders, seen = np.load(os.path.join(KNIFE_DIR, "_holders.npy"))
    assert len(k) == len(h)
    keys = np.array([p["key"] for p in players])
    uf = pd.read_pickle(os.path.join(OUT, "uplift_fights.pkl"))
    boss_fights = {c: np.array(sorted(uf[uf.ctx == c].gf.unique().tolist())) for c in CTXS}
    dmg = h["kind"] <= 5
    boss = (h["boss"] == 1) & dmg
    val = h["val"].astype(np.float64)
    nf = len(ff)
    mis = k["mis"] > 0

    # the scan's Chilled bit and this pass's, where the scan has one (game version 12.1)
    v121 = np.array([v == "eso.live.12.1" for v in ff.version])[h["gf"]] & boss
    a_, b_ = bit(h["tmask"], "Chilled")[v121], k["chill"][v121] > 0
    say(f"Chilled, the scan's bit against this pass's count, boss hits of game version 12.1: {int(v121.sum())} hits, "
        f"agree on {np.mean(a_ == b_):.2%}; standing by the scan {a_.mean():.1%}, by this pass {b_.mean():.1%}")
    old = boss & ~v121
    say(f"  in the earlier versions the scan's bit stood on {bit(h['tmask'], 'Chilled')[old].mean():.1%} of boss hits, this pass's on {np.mean(k['chill'][old] > 0):.1%}")
    res["chilled_agree_12_1"] = float(np.mean(a_ == b_))

    # the status effects standing on the target: the scan's seven and this pass's Chilled
    cnt = np.zeros(len(h), dtype=np.int8)
    for n in STATUS:
        if n != "Chilled":
            cnt += bit(h["tmask"], n)
    cnt += (k["chill"] > 0)

    # each fight's first boss hit, and the knife's tallies per log
    first = np.full(nf, np.iinfo(np.int64).max)
    np.minimum.at(first, h["gf"][boss], h["ms"][boss])
    late = (h["ms"] - first[h["gf"]]) >= RAMP_S * 1000

    knife_ids = set()
    throws, apps, scripts = [], [], collections.defaultdict(collections.Counter)
    roles = {}
    fight_roles = {}              # fight with a thrower -> {player: (guessed role, share of the fight's healing of others)}
    bd = pd.DataFrame({"gf": h["gf"][boss], "gs": h["gs"][boss], "val": val[boss]}).groupby(["gf", "gs"]).val.sum()
    boss_of = bd.to_dict()
    boss_srcs = bd.reset_index().groupby("gf").gs.apply(list).to_dict()
    taunt_bit = TGT_BITS["Taunt"]
    dmg_of = pd.DataFrame({"gf": h["gf"], "src": h["src"], "val": val}).groupby(["gf", "src"]).val.sum().to_dict()
    fight_dmg = np.bincount(h["gf"], weights=val, minlength=nf)
    f0 = p0 = 0
    for p in sorted(glob.glob(os.path.join(DATA, "*.npz"))):
        base = os.path.splitext(os.path.basename(p))[0]
        with open(os.path.join(DATA, base + ".json"), encoding="utf-8") as fh:
            mm = json.load(fh)
        with open(os.path.join(KNIFE_DIR, base + ".json"), encoding="utf-8") as fh:
            mk = json.load(fh)
        for aid, name in mm["abilities"].items():
            if KNIFE.search(name):
                knife_ids.add(int(aid))
        for f, pl, n in mk["throws"]:
            throws.append((f0 + f, pl, p0 + pl, n))
        for row in mk["apps"]:
            apps.append([f0 + row[0], p0 + row[1], row[2], row[1]] + row[3:])
        for pl, d in mk["scripts"].items():
            scripts[p0 + int(pl)].update(d)
        heal = collections.defaultdict(dict)
        for f, pl, v in mm["heal"]:
            heal[f][pl] = v
        taunts = collections.defaultdict(collections.Counter)
        for f, side, b, src, n in mm["prov"]:
            if side == 2 and b == taunt_bit and src >= 0:
                taunts[f][src] += n
        for f in {x[0] for x in mk["throws"]}:
            gf = f0 + f
            tot_heal = sum(heal[f].values()) or 1
            members = {g - p0 for g in boss_srcs.get(gf, [])} | set(heal[f]) | set(taunts[f])
            fr_ = {}
            for pl in members | {x[1] for x in mk["throws"] if x[0] == f}:
                if pl < 0:
                    continue
                if taunts[f].get(pl, 0) >= 2:
                    r = "tank"
                elif heal[f].get(pl, 0) / tot_heal >= 0.20 and dmg_of.get((gf, pl), 0) / (fight_dmg[gf] or 1) < 0.04:
                    r = "healer"
                else:
                    r = "damage dealer"
                fr_[p0 + pl] = (r, heal[f].get(pl, 0) / tot_heal)
                roles[(gf, p0 + pl)] = r
            fight_roles[gf] = fr_
        f0 += len(mm["fights"])
        p0 += len(mm["players"])
    throws = pd.DataFrame(throws, columns=["gf", "src", "gs", "n"])
    apps = pd.DataFrame(apps, columns=["gf", "gs", "state", "src", "direct", "ticks"] + STATUS)
    apps["hits"] = apps.direct + apps.ticks
    apps["apps"] = apps[STATUS].sum(axis=1)
    ids = np.array(sorted(knife_ids))
    is_knife = np.isin(h["aid"], ids)

    for c in CTXS:
        bf = boss_fights[c]
        in_c = boss & np.isin(h["gf"], bf)
        tot = np.bincount(h["gf"][in_c], weights=val[in_c], minlength=nf)
        on = np.bincount(h["gf"][in_c & mis], weights=val[in_c & mis], minlength=nf)
        up = np.divide(on, tot, out=np.zeros(nf), where=tot > 0)
        had = np.array([g for g in bf if up[g] >= HAD])
        any_ = np.array([g for g in bf if up[g] > 0])
        say()
        say(f"== {c}: {len(bf)} boss fights of the value table")
        t = throws[throws.gf.isin(had) & (throws.n >= THROWER)]
        say(f"  the effect stood on the boss at all in {len(any_)} fights, on {HAD:.0%} or more of the boss damage in {len(had)} "
            f"({len(had) / len(bf):.1%}), in {ff.loc[had, 'log'].nunique() if len(had) else 0} logs of {ff.loc[bf, 'log'].nunique()}; "
            f"{len(set(keys[t.gs.to_numpy()]))} people threw it")
        res[c] = {"fights": int(len(bf)), "had": int(len(had)), "had_share": len(had) / len(bf)}
        if not len(had):
            continue
        allv = collections.Counter(ff.version[bf])
        hv = collections.Counter(ff.version[had])
        say("  by game version (fights that had it / all): " + ", ".join(f"{v.replace('eso.live.', '')} {hv.get(v, 0)}/{n} ({hv.get(v, 0) / n:.0%})" for v, n in sorted(allv.items())))
        res[c]["by_version"] = {v.replace("eso.live.", ""): [int(hv.get(v, 0)), int(n)] for v, n in sorted(allv.items())}
        pooled = on[had].sum() / tot[had].sum()
        say(f"  share of the boss damage dealt while it stood, in those fights: {pooled:.1%} together; per fight median {np.median(up[had]):.1%} "
            f"(p25 {np.percentile(up[had], 25):.1%}, p75 {np.percentile(up[had], 75):.1%})")
        res[c].update(uptime=float(pooled), uptime_median=float(np.median(up[had])), logs=int(ff.loc[had, "log"].nunique()),
                      logs_all=int(ff.loc[bf, "log"].nunique()), people=int(len(set(keys[t.gs.to_numpy()]))))
        per = t.groupby("gf").gs.nunique()
        say("  throwers per fight: " + ", ".join(f"{a}: {b}" for a, b in sorted(collections.Counter(per).items()))
            + f"; fights that had it with no thrower found: {len(had) - len(per)}")
        rc = collections.Counter(roles[(r.gf, r.gs)] for r in t.itertuples())
        say("  the thrower's guessed role, by fight: " + ", ".join(f"{a} {b} ({b / sum(rc.values()):.0%})" for a, b in rc.most_common()))
        res[c]["roles"] = {a: b / sum(rc.values()) for a, b in rc.items()}
        res[c]["throwers_per_fight"] = {int(a): int(b) for a, b in collections.Counter(per).items()}
        # the thrower's knife: its own damage, and how often it is thrown
        kh = in_c & is_knife & (h["pet"] == 0)
        kd = pd.DataFrame({"gf": h["gf"][kh], "gs": h["gs"][kh], "val": val[kh]}).groupby(["gf", "gs"]).val.sum().to_dict()
        share = [kd.get((r.gf, r.gs), 0.0) / tot[r.gf] for r in t.itertuples()]
        say(f"  a thrower's knife hits, of the fight's boss damage: median {np.median(share):.2%} (p75 {np.percentile(share, 75):.2%})")
        res[c].update(knife_damage_median=float(np.median(share)))
        d = k["dt"][in_c & mis & np.isin(h["gf"], had)]
        say(f"  milliseconds since the effect was last put on or renewed, at hits while it stood: median {np.median(d):.0f}, p90 {np.percentile(d, 90):.0f}, "
            f"p99 {np.percentile(d, 99):.0f}, p99.9 {np.percentile(d, 99.9):.0f}, largest {d.max()}")
        # every knife thrower, with the effect or without
        kt = pd.DataFrame({"gf": h["gf"][kh], "gs": h["gs"][kh]}).groupby(["gf", "gs"]).size()
        kt = kt[kt >= 5].reset_index()
        people = set(kt.gs.tolist())
        with_m = set(throws[throws.gf.isin(bf) & (throws.n >= THROWER)].gs.tolist())
        sc, sc_m = collections.Counter(), collections.Counter()
        for gs in people:
            for name in set(scripts.get(gs, {})):
                sc[name] += 1
                if gs in with_m:
                    sc_m[name] += 1
        say(f"  player-logs with 5+ knife hits on a boss in a fight: {len(people)}; of those with the effect: {len(people & with_m)} "
            f"({len(people & with_m) / max(len(people), 1):.0%}); the knife's other script effects seen from all of them: "
            + ", ".join(f"{a} {b}" for a, b in sc.most_common()))
        say(f"    from the {len(people & with_m)} with the effect: " + ", ".join(f"{a} {b}" for a, b in sc_m.most_common()))
        res[c].update(knife_player_logs=int(len(people)), knife_player_logs_with_effect=int(len(people & with_m)),
                      off_balance_with_effect=int(sc_m.get("Off Balance", 0)))

        # ---- what it does: inside the fights that had it
        inh = in_c & np.isin(h["gf"], had)
        on_ = inh & mis
        off_ = inh & ~mis & late
        say(f"  inside those {len(had)} fights: {int(on_.sum())} boss hits while it stood, {int(off_.sum())} without (the first {RAMP_S} s of a fight left out), "
            f"{off_.sum() and val[off_].sum() / val[inh].sum():.1%} of their boss damage")
        w1, w0 = val[on_], val[off_]
        c1, c0 = np.average(cnt[on_], weights=w1), np.average(cnt[off_], weights=w0)
        say(f"    status effects standing on the boss, by the damage dealt: {c1:.2f} of 8 while it stood, {c0:.2f} without")
        d1 = np.bincount(cnt[on_], weights=w1, minlength=9) / w1.sum()
        d0 = np.bincount(cnt[off_], weights=w0, minlength=9) / w0.sum()
        say("      share of boss damage by count 0..8, while it stood: " + " ".join(f"{x:.1%}" for x in d1))
        say("      without:                                            " + " ".join(f"{x:.1%}" for x in d0))
        res[c].update(count_on=float(c1), count_off=float(c0), off_share=float(val[off_].sum() / val[inh].sum()))
        # per fight, for fights with enough of both
        g_on = pd.DataFrame({"gf": h["gf"][on_], "w": w1, "wc": w1 * cnt[on_]}).groupby("gf").sum()
        g_off = pd.DataFrame({"gf": h["gf"][off_], "w": w0, "wc": w0 * cnt[off_]}).groupby("gf").sum()
        j = g_on.join(g_off, lsuffix="_on", rsuffix="_off", how="inner")
        j = j[(j.w_off >= 0.05 * (j.w_on + j.w_off)) & (j.w_on >= 0.05 * (j.w_on + j.w_off))]
        diff = j.wc_on / j.w_on - j.wc_off / j.w_off
        lo, hi = cluster_boot_median(diff.to_numpy(), ff.log[j.index].to_numpy())
        say(f"    per fight with 5% or more of its boss damage in each state ({len(j)} fights, {ff.log[j.index].nunique()} logs): the count is higher while it stood "
            f"by a median {diff.median():.2f} [{lo:.2f}, {hi:.2f}] (p25 {diff.quantile(.25):.2f}, p75 {diff.quantile(.75):.2f}); higher in {np.mean(diff > 0):.0%} of them")
        res[c].update(count_diff_median=float(diff.median()), count_diff_lo=float(lo), count_diff_hi=float(hi), count_diff_fights=int(len(j)))
        per_s = {}
        for n in STATUS:
            b = (k["chill"] > 0) if n == "Chilled" else bit(h["tmask"], n)
            per_s[n] = (float(val[on_ & b].sum() / w1.sum()), float(val[off_ & b].sum() / w0.sum()))
        say("    each status effect's share of boss damage (while it stood / without): " + "; ".join(f"{n} {a:.0%} / {b:.0%}" for n, (a, b) in per_s.items()))
        res[c]["status_uptime"] = per_s
        mn = {}
        for n in MINORS:
            b = bit(h["tmask"], n)
            mn[n] = (float(val[on_ & b].sum() / w1.sum()), float(val[off_ & b].sum() / w0.sum()))
        say("    the Minor debuffs that status effects carry (while it stood / without): " + "; ".join(f"{n} {a:.1%} / {b:.1%}" for n, (a, b) in mn.items()))
        res[c]["minors"] = mn
        # the placebo of this comparison: effects the knife cannot touch, in the same two states
        n_logs = int(h["log"].max()) + 1
        den1 = np.bincount(h["log"][on_], weights=w1, minlength=n_logs)
        den0 = np.bincount(h["log"][off_], weights=w0, minlength=n_logs)
        pl = {}
        say("    effects the knife cannot touch, share of boss damage under each (while it stood / without):")
        for n in PLACEBO_T + PLACEBO_S:
            b = bit(h["tmask"], n) if n in PLACEBO_T else sbit(h["smask"], n)
            m1, m0 = on_ & b, off_ & b
            a1, a0 = float(val[m1].sum() / w1.sum()), float(val[m0].sum() / w0.sum())
            lo_, hi_ = boot_diff(np.stack([np.bincount(h["log"][m1], weights=val[m1], minlength=n_logs), den1,
                                           np.bincount(h["log"][m0], weights=val[m0], minlength=n_logs), den0], axis=1))
            pl[n] = [a1, a0, a1 - a0, lo_, hi_]
            say(f"      {n:20s} {a1:.1%} / {a0:.1%}: {a1 - a0:+.1%} [{lo_:+.1%}, {hi_:+.1%}]")
        res[c]["placebo_whole"] = pl
        res[c]["placebo_whole_more"] = int(sum(1 for v_ in pl.values() if v_[3] > 0))
        res[c]["placebo_whole_range"] = [min(v_[2] for v_ in pl.values()), max(v_[2] for v_ in pl.values())]
        sd = np.isin(h["aid"], np.array(sorted(STATUS_DMG)))
        s1, s0 = val[on_ & sd].sum() / w1.sum(), val[off_ & sd].sum() / w0.sum()
        say(f"    the status effects' own damage, of the boss damage: {s1:.2%} while it stood, {s0:.2%} without")
        by_name = collections.defaultdict(lambda: [0.0, 0.0])
        for aid, n in STATUS_DMG.items():
            a = h["aid"] == aid
            by_name[n][0] += val[on_ & a].sum() / w1.sum()
            by_name[n][1] += val[off_ & a].sum() / w0.sum()
        say("      " + "; ".join(f"{n} {a:.2%} / {b:.2%}" for n, (a, b) in by_name.items()))
        res[c].update(status_damage_on=float(s1), status_damage_off=float(s0))
        allsd = val[in_c & sd].sum() / val[in_c].sum()
        nh = in_c & ~np.isin(h["gf"], any_)
        say(f"    for scale: the status effects' own damage is {allsd:.2%} of the boss damage over all {len(bf)} fights, "
            f"{val[nh & sd].sum() / val[nh].sum():.2%} in the {len(bf) - len(any_)} fights the effect never stood in, {val[inh & sd].sum() / val[inh].sum():.2%} in the {len(had)} that had it")
        res[c].update(status_damage_all=float(allsd), status_damage_never=float(val[nh & sd].sum() / val[nh].sum()), status_damage_had=float(val[inh & sd].sum() / val[inh].sum()))

        # the same three differences inside slices of a fight: both states in one slice, so a slow change of the fight is out
        sl = inh & late
        slice_id = h["gf"][sl].astype(np.int64) * 10000 + (h["ms"][sl] - first[h["gf"][sl]]) // (BIN_S * 1000)
        st_ = mis[sl]
        cols = {"w": val[sl], "sd": val[sl] * sd[sl], "wc": val[sl] * cnt[sl]}
        for n in MINORS:
            cols[n] = val[sl] * bit(h["tmask"][sl], n)
        for n in PLACEBO_T:
            cols[n] = val[sl] * bit(h["tmask"][sl], n)
        for n in PLACEBO_S:
            cols[n] = val[sl] * sbit(h["smask"][sl], n)
        fr = pd.DataFrame(cols)
        fr["slice"], fr["on"] = slice_id, st_
        g = fr.groupby(["slice", "on"]).sum().unstack("on").fillna(0.0)
        tot_s = g[("w", True)] + g[("w", False)]
        g = g[(tot_s > 0) & (g[("w", True)] >= BIN_MIN * tot_s) & (g[("w", False)] >= BIN_MIN * tot_s)]
        tot_s = (g[("w", True)] + g[("w", False)]).to_numpy()
        logs_s = ff.log[(g.index // 10000).to_numpy()].to_numpy()

        def within(col):
            """The mean over slices, weighted by the slice's damage, of the measure while it stood less without; resampling logs."""
            d_ = (g[(col, True)] / g[("w", True)] - g[(col, False)] / g[("w", False)]).to_numpy()
            est = float(np.average(d_, weights=tot_s))
            fr_ = pd.DataFrame({"x": d_ * tot_s, "w": tot_s, "k": logs_s}).groupby("k").sum().to_numpy()
            rng = np.random.default_rng(5)
            bs = []
            for _ in range(400):
                pick = fr_[rng.integers(0, len(fr_), len(fr_))].sum(axis=0)
                bs.append(pick[0] / pick[1])
            lo_, hi_ = np.percentile(bs, [2.5, 97.5])
            return est, float(lo_), float(hi_), float(np.average(g[(col, False)] / g[("w", False)], weights=tot_s))
        say(f"    inside slices of {BIN_S} s with {BIN_MIN:.0%} or more of the slice's boss damage in each state ({len(g)} slices of {len(set((g.index // 10000).tolist()))} fights, "
            f"{len(set(logs_s))} logs, {tot_s.sum() / val[inh].sum():.0%} of those fights' boss damage), while it stood less without:")
        loc = {}
        for col, label, fmt in (("wc", "status effects standing", "{:+.2f}"), ("sd", "the status effects' own damage, of the boss damage", "{:+.2%}")) + tuple((n, n, "{:+.1%}") for n in MINORS):
            est, lo_, hi_, base_ = within(col)
            loc[col] = (est, lo_, hi_, base_)
            say(f"      {label}: " + fmt.format(est) + " [" + fmt.format(lo_) + ", " + fmt.format(hi_) + "], from " + (f"{base_:.2f}" if col == "wc" else f"{base_:.1%}") + " without")
        res[c]["within_slices"] = {a: list(b) for a, b in loc.items()}
        say("      effects the knife cannot touch, share of the slice's boss damage under each, while it stood less without:")
        pls = {}
        for n in PLACEBO_T + PLACEBO_S:
            est, lo_, hi_, base_ = within(n)
            pls[n] = [est, lo_, hi_, base_]
            say(f"        {n:20s} {est:+.1%} [{lo_:+.1%}, {hi_:+.1%}], from {base_:.1%} without")
        res[c]["placebo_slices"] = pls
        res[c]["placebo_slices_more"] = int(sum(1 for v_ in pls.values() if v_[1] > 0))
        res[c]["placebo_slices_range"] = [min(v_[0] for v_ in pls.values()), max(v_[0] for v_ in pls.values())]
        res[c]["slices"] = int(len(g))

        # what the differences come to, in boss damage while the effect stands: more status damage with the rest unchanged,
        # and more of the three Minor debuffs at the value table's factors
        up_tab = pd.read_csv(os.path.join(OUT, "uplift.csv"))
        up_tab = up_tab[(up_tab.ctx == c) & (up_tab.scope == "boss")].set_index("effect")
        for label, s_on, s_off, minors in (("over the fight", s1, s0, {n: mn[n] for n in MINORS}),
                                           ("inside slices", loc["sd"][3] + loc["sd"][0], loc["sd"][3], {n: (loc[n][3] + loc[n][0], loc[n][3]) for n in MINORS})):
            g_status = (s_on - s_off) / (1 - s_on)
            parts = {}
            for n in MINORS:
                f_ = float(up_tab.loc[n, "factor"])
                u1, u0 = minors[n]
                parts[n] = (u1 - u0) * (f_ - 1) / (1 + u0 * (f_ - 1))
            g_minor = float(np.prod([1 + v for v in parts.values()]) - 1)
            total = (1 + g_status) * (1 + g_minor) - 1
            say(f"    in boss damage while it stands, {label}: status damage {g_status:+.2%}; the Minor debuffs {g_minor:+.2%} ("
                + ", ".join(f"{n} {v:+.2%}" for n, v in parts.items()) + f"); together {total:+.2%}; at the {pooled:.0%} it stood, {total * pooled:+.2%} of a fight's boss damage")
            res[c]["worth_" + label.replace(" ", "_")] = {"status": float(g_status), "minors": g_minor, "parts": {a: float(b) for a, b in parts.items()},
                                                          "standing": float(total), "kept": float(total * pooled)}

        # the count where the effect never stood, and how much boss damage is dealt under three status effects
        d_never = np.bincount(cnt[nh], weights=val[nh], minlength=9) / val[nh].sum()
        say(f"    in the {len(bf) - len(any_)} fights it never stood in: {np.average(cnt[nh], weights=val[nh]):.2f} status effects standing; share of boss damage by count 0..8: "
            + " ".join(f"{x:.1%}" for x in d_never))
        say(f"    boss damage dealt with fewer than three status effects on the boss: {d_never[:3].sum():.1%} where it never stood, {d0[:3].sum():.1%} without it in the fights that had it, {d1[:3].sum():.1%} while it stood")
        res[c].update(count_never=float(np.average(cnt[nh], weights=val[nh])), under3_never=float(d_never[:3].sum()), under3_off=float(d0[:3].sum()), under3_on=float(d1[:3].sum()))

        # status effects put on the boss per hit: the same player in the same fight, both states
        a = apps[apps.gf.isin(had)]
        thrower_keys = set(zip(t.gf.tolist(), t.gs.tolist()))
        piv = a.pivot_table(index=["gf", "gs"], columns="state", values=["hits", "apps"] + STATUS, aggfunc="sum", fill_value=0)
        for label, st, who in (("another player's copy stood (players who did not throw)", 1, False), ("the player's own copy stood (throwers)", 2, True)):
            if ("hits", st) not in piv or ("hits", 0) not in piv:
                continue
            sel = piv[(piv[("hits", 0)] >= MIN_HITS) & (piv[("hits", st)] >= MIN_HITS)]
            is_thr = np.array([(g, s) in thrower_keys for g, s in sel.index])
            sel = sel[is_thr == who]
            if not len(sel):
                continue
            r1 = sel[("apps", st)] / sel[("hits", st)]
            r0 = sel[("apps", 0)] / sel[("hits", 0)]
            ok = r0 > 0
            ratio = (r1[ok] / r0[ok])
            logs_ = ff.log[sel.index.get_level_values(0)].to_numpy()
            pooled_r = (sel[("apps", st)].sum() / sel[("hits", st)].sum()) / (sel[("apps", 0)].sum() / sel[("hits", 0)].sum())
            lo, hi = boot_ratio(sel[("apps", st)].to_numpy(), sel[("hits", st)].to_numpy(), sel[("apps", 0)].to_numpy(), sel[("hits", 0)].to_numpy(), logs_)
            say(f"    status effects put on the boss per hit, {label}: {len(sel)} player-fights with {MIN_HITS}+ hits in each state "
                f"({len(set(logs_))} logs, {len(set(keys[sel.index.get_level_values(1)]))} people): {sel[('apps', st)].sum() / sel[('hits', st)].sum():.4f} per hit with, "
                f"{sel[('apps', 0)].sum() / sel[('hits', 0)].sum():.4f} without: x{pooled_r:.2f} [{lo:.2f}, {hi:.2f}]; per player-fight the median ratio x{ratio.median():.2f}, above 1 in {np.mean(ratio > 1):.0%}")
            each = []
            for n in STATUS:
                x1 = sel[(n, st)].sum() / sel[("hits", st)].sum()
                x0 = sel[(n, 0)].sum() / sel[("hits", 0)].sum()
                each.append(f"{n} x{x1 / x0:.2f}" if x0 > 0 else f"{n} n/a")
            say("      by status effect: " + ", ".join(each))
            res[c]["rate_" + ("thrower" if who else "others")] = {"player_fights": int(len(sel)), "ratio": float(pooled_r), "lo": float(lo), "hi": float(hi),
                                                                   "median_ratio": float(ratio.median()), "with": float(sel[("apps", st)].sum() / sel[("hits", st)].sum()),
                                                                   "without": float(sel[("apps", 0)].sum() / sel[("hits", 0)].sum())}

        # ---- what it costs: a damage dealer who alone throws it, against the fight's other damage dealers
        got = []
        for gf_, grp in t.groupby("gf"):
            if grp.gs.nunique() != 1:
                continue
            car = int(grp.gs.iloc[0])
            fr_ = fight_roles.get(gf_, {})
            if fr_.get(car, ("", 0))[0] != "damage dealer":
                continue
            peers = [boss_of.get((gf_, x), 0.0) for x, (r_, _hs) in fr_.items() if r_ == "damage dealer" and x != car]
            if len(peers) < MIN_PEERS[c]:
                continue
            got.append((int(ff.log[gf_]), keys[car], boss_of.get((gf_, car), 0.0), float(np.median(peers)), tot[gf_], fr_[car][1],
                        kd.get((gf_, car), 0.0)))
        for label, rows_ in (("every such fight", got), (f"without the throwers who did {HEALING_SHARE:.0%} or more of the healing", [g_ for g_ in got if g_[5] < HEALING_SHARE])):
            if len(rows_) < 10:
                say(f"  the thrower's gap ({label}): {len(rows_)} fights, too few")
                continue
            logs_ = np.array([g_[0] for g_ in rows_])
            car_, peer_, total_ = (np.array([g_[i] for g_ in rows_]) for i in (2, 3, 4))
            knife_ = np.array([g_[6] for g_ in rows_])
            ratio = car_ / np.where(peer_ > 0, peer_, np.nan)
            ratio = ratio[~np.isnan(ratio)]
            cost = (peer_ - car_).sum() / total_.sum()
            ids_, inv = np.unique(logs_, return_inverse=True)
            ci = ""
            lo_ = hi_ = float("nan")
            if len(ids_) >= 5:
                rng = np.random.default_rng(11)
                gap_ = np.bincount(inv, weights=peer_ - car_)
                tt_ = np.bincount(inv, weights=total_)
                picks = rng.integers(0, len(ids_), size=(400, len(ids_)))
                lo_, hi_ = np.percentile(gap_[picks].sum(axis=1) / tt_[picks].sum(axis=1), [2.5, 97.5])
                ci = f" [{lo_:.2%}, {hi_:.2%}]"
            say(f"  the thrower's gap ({label}): a damage dealer alone threw it in {len(rows_)} fights, {len(ids_)} logs, {len({g_[1] for g_ in rows_})} people; "
                f"the thrower's boss damage against the median other damage dealer: {np.percentile(ratio, 25):.2f} / {np.median(ratio):.2f} / {np.percentile(ratio, 75):.2f} (p25 / median / p75), "
                f"pooled {car_.sum() / peer_.sum():.2f}; the shortfall is {cost:.2%}{ci} of the group's boss damage; the knife's own hits are {knife_.sum() / car_.sum():.1%} of those throwers' boss damage")
            res[c]["gap_all" if rows_ is got else "gap_no_healers"] = {"fights": int(len(rows_)), "logs": int(len(ids_)), "people": int(len({g_[1] for g_ in rows_})),
                                                                     "ratio_p25": float(np.percentile(ratio, 25)), "ratio_median": float(np.median(ratio)),
                                                                     "ratio_p75": float(np.percentile(ratio, 75)), "ratio_pooled": float(car_.sum() / peer_.sum()),
                                                                     "cost": float(cost), "cost_lo": float(lo_), "cost_hi": float(hi_),
                                                                     "knife_share_of_own": float(knife_.sum() / car_.sum())}

        # ---- who gains: Wild Adaptation
        hold_hit = holders[h["gs"]] & (h["pet"] == 0)
        hd = np.bincount(h["gf"][in_c & hold_hit], weights=val[in_c & hold_hit], minlength=nf)
        with_holder = np.array([g for g in bf if hd[g] > 0])
        n_hold = pd.DataFrame({"gf": h["gf"][in_c & hold_hit], "gs": h["gs"][in_c & hold_hit]}).drop_duplicates().groupby("gf").size()
        say(f"  Wild Adaptation: a holder dealt boss damage in {len(with_holder)} of the {len(bf)} fights ({len(with_holder) / len(bf):.1%}), "
            f"{len(set(keys[np.unique(h['gs'][in_c & hold_hit])]))} people; holders per such fight: median {n_hold.median() if len(n_hold) else 0:.0f}, "
            f"their share of its boss damage: median {np.median(hd[with_holder] / tot[with_holder]) if len(with_holder) else 0:.1%}, "
            f"over all fights {hd[bf].sum() / tot[bf].sum():.2%}")
        both = np.intersect1d(with_holder, had)
        say(f"    fights with a holder that also had the knife's effect: {len(both)} of {len(with_holder)}; fights that had the effect with a holder: {len(both)} of {len(had)}")
        res[c].update(holder_fights=int(len(with_holder)), holder_share_all=float(hd[bf].sum() / tot[bf].sum()),
                      holder_share_median=float(np.median(hd[with_holder] / tot[with_holder])) if len(with_holder) else 0.0,
                      holder_people=int(len(set(keys[np.unique(h["gs"][in_c & hold_hit])]))), holder_and_knife=int(len(both)))
        hv2 = collections.Counter(ff.version[with_holder])
        say("    by game version (fights with a holder / all): " + ", ".join(f"{v.replace('eso.live.', '')} {hv2.get(v, 0)}/{n}" for v, n in sorted(allv.items())))

        # pairs: two hits of one skill by one player on one target, the same kind, at most 4 s apart, the player's pools
        # and every followed effect but the status effects equal: the log ratio against the change in the count
        ok = in_c & (h["pet"] == 0) & (h["kind"] <= 3) & (h["over"] == 0) & (h["tshield"] == 0) & (h["val"] > 0) & ~sd
        hh = h[ok]
        cc = cnt[ok]
        order = np.lexsort((hh["ms"], hh["kind"], hh["tgt"], hh["aid"], hh["gs"], hh["gf"]))
        hh, cc = hh[order], cc[order]
        a2, b2 = hh[:-1], hh[1:]
        smask = np.uint64(0)
        for n in STATUS:
            smask |= np.uint64(1) << np.uint64(TGT_BITS[n])
        real = np.uint64(REAL_MASK)
        same = ((a2["gf"] == b2["gf"]) & (a2["gs"] == b2["gs"]) & (a2["aid"] == b2["aid"]) & (a2["tgt"] == b2["tgt"]) & (a2["kind"] == b2["kind"])
                & (b2["ms"] - a2["ms"] <= MAX_GAP_MS) & (b2["ms"] > a2["ms"]) & (a2["mag"] == b2["mag"]) & (a2["stam"] == b2["stam"])
                & (((a2["smask"] ^ b2["smask"]) & real) == 0) & (((a2["tmask"] ^ b2["tmask"]) & real & ~smask) == 0))
        near = np.minimum.reduce([a2[x].astype(np.int64) for x in ("sdt", "tdt", "sdn", "tdn")] + [b2[x].astype(np.int64) for x in ("sdt", "tdt", "sdn", "tdn")])
        same &= (near >= NEAR_MS) & (((a2["pat"] | b2["pat"]) & 3) == 0)
        pr = pd.DataFrame({"lr": np.log(b2["val"][same].astype(np.float64) / a2["val"][same].astype(np.float64)),
                           "d": (cc[1:][same].astype(np.int64) - cc[:-1][same].astype(np.int64)), "lo_count": np.minimum(cc[1:][same], cc[:-1][same]),
                           "gs": a2["gs"][same], "log": a2["log"][same], "tick": a2["kind"][same] >= 2})
        pr = pr[pr.lr.abs() < 0.25]
        pr["holder"] = holders[pr.gs.to_numpy()]
        pr["person"] = keys[pr.gs.to_numpy()]
        say(f"    pairs of hits with every other followed effect equal: {len(pr)} ({int(pr.holder.sum())} by holders)")
        res[c]["pairs"] = {}
        for label, sel in (("holders", pr[pr.holder]), ("everyone else", pr[~pr.holder])):
            parts = []
            for d_ in (-2, -1, 0, 1, 2):
                g = sel[sel.d == d_]
                parts.append(f"{d_:+d}: x{np.exp(g.lr.median()):.4f} ({len(g)})" if len(g) else f"{d_:+d}: none")
            say(f"      {label:14s} the later hit against the earlier, by the change in the count: " + "; ".join(parts))
            one = sel[sel.d.abs() == 1]
            if len(one) >= 200:
                s = one.lr * np.sign(one.d)
                lo, hi = cluster_boot_median(s.to_numpy(), one["log"].to_numpy())
                pp = one.assign(s=s).groupby("person").s.agg(["median", "size"])
                pp = pp[pp["size"] >= 30]
                say(f"      {label:14s} one status effect more: x{np.exp(s.median()):.4f} [{np.exp(lo):.4f}, {np.exp(hi):.4f}] over {len(one)} pairs, {one.person.nunique()} people, {one['log'].nunique()} logs; "
                    f"people with 30+ pairs: {len(pp)}, median of their medians x{np.exp(pp['median'].median()) if len(pp) else float('nan'):.4f}, above x1.002 for {np.mean(np.exp(pp['median']) > 1.002) if len(pp) else float('nan'):.0%}")
                res[c]["pairs"][label] = {"factor": float(np.exp(s.median())), "lo": float(np.exp(lo)), "hi": float(np.exp(hi)), "pairs": int(len(one)),
                                          "people": int(one.person.nunique()), "logs": int(one["log"].nunique())}
                for name, g in (("direct hits", one[~one.tick]), ("ticks", one[one.tick])):
                    if len(g) >= 200:
                        say(f"        {name}: x{np.exp((g.lr * np.sign(g.d)).median()):.4f} ({len(g)})")
                for lo_c, hi_c in ((0, 3), (4, 5), (6, 7)):
                    g = one[(one.lo_count >= lo_c) & (one.lo_count <= hi_c)]
                    if len(g) >= 200:
                        say(f"        from a count of {lo_c} to {hi_c} (the lower of the two): x{np.exp((g.lr * np.sign(g.d)).median()):.4f} ({len(g)})")
    with open(os.path.join(OUT, "status_knife.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(OUT, "status_knife.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)


if __name__ == "__main__":
    main()
