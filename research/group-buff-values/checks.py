"""Skeptic's checks on the measured factors and on the corpus.

  versions   the factor of each top effect by game version
  ticks      the same by direct hit / tick
  naive      what a fight-to-fight comparison would say (why it is not used)
  people     how many people, how concentrated, the logger's own share
  providers  who applies each effect (tank / healer / other), from the
             applications the scan counted

Usage: checks.py [section ...]   (all when none is given)"""
import collections
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

from load import DATA, load
from pairs_lib import fight_frame, load_pairs, meta
from reach import MIN_DUR, contexts
from standard import NAME as STANDARD, before_the_group
from watch import SRC_NAMES, TGT_BITS, TGT_NAMES

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TOP = ["Major Breach", "Minor Breach", "Crusher", "Major Vulnerability", "Minor Vulnerability",
       "Major Courage", "Minor Courage", "Powerful Assault", "Major Slayer", "Major Berserk",
       "Minor Berserk", "Major Force", "Minor Force", "Lucent Echoes", "Minor Brittle",
       "Major Brittle", "Pearlescent Ward", "Roar of Alkosh", "Touch of Z'en", "Aura of Pride", "Resonating Glyphic"]
TOP += ["Bright Harbinger", "Calculated Defense", "Exploitation", "Standard of Might", "Shattering Banner",
        "Bloody Knife", "Chilling Knife", "Shattering Knife", "Venomous Knife", "Heat Shock",
        "Traumatic Burns", "Behemoth's Vulnerability", "Major Defile (on attacker)"]
CRIT_ONLY = {"Major Force", "Minor Force", "Lucent Echoes", "Minor Brittle", "Major Brittle"}


def versions(pr, ff):
    print("\n== factor by game version (large groups; median over pairs; critical hits for the critical-damage effects, all hits otherwise) ==")
    d = pr.merge(ff[["gf", "version"]], on="gf", how="left")
    d["v"] = d.version.str.extract(r"(\d+\.\d+)$")[0]
    vs = sorted(d.v.dropna().unique())
    print("  " + "effect".ljust(22) + "".join(f"{v:>20s}" for v in vs))
    for name in TOP:
        g = d[(d.name == name) & (d.sizec == 2)]
        if name in CRIT_ONLY:
            g = g[g.crit == 1]
        cells = []
        for v in vs:
            x = g[g.v == v]
            cells.append(f"{np.exp(x.lr.median()):.4f} n={len(x):6d}" if len(x) >= 40 else "-".rjust(15))
        print("  " + name.ljust(22) + "".join(c.rjust(20) for c in cells))


def ticks(pr):
    print("\n== factor by direct hit / tick (large groups) ==")
    print("  effect                 direct: median  n        tick: median  n")
    for name in TOP:
        g = pr[(pr.name == name) & (pr.sizec == 2)]
        if name in CRIT_ONLY:
            g = g[g.crit == 1]
        a, b = g[~g.tick], g[g.tick]
        if len(a) < 40 or len(b) < 40:
            continue
        print(f"  {name:22s} {np.exp(a.lr.median()):.4f}  {len(a):7d}        {np.exp(b.lr.median()):.4f}  {len(b):7d}")


def naive(ff):
    """Boss damage per second against an effect's reach, fight to fight, within each boss."""
    print("\n== the naive comparison: fights of one boss with more of an effect against fights with less (12 vet trial, boss hits) ==")
    r = pd.read_pickle(os.path.join(OUT, "reach_fights.pkl"))
    r = r[(r.ctx == "12 vet trial") & (r.scope == "boss") & (r.span >= MIN_DUR)]
    base = r.drop_duplicates("gf")[["gf", "dmg", "span", "members", "log"]].merge(ff[["gf", "boss", "boss_tmax", "deaths", "sources"]], on="gf")
    base["dps"] = base.dmg / base.span
    base = base[base.sources >= 8]
    # a boss: its name and its maximum health (a hard mode has more health)
    base["bosskey"] = base.boss.astype(str) + "/" + base.boss_tmax.astype(str)
    cnt = base.groupby("bosskey").gf.transform("size")
    base = base[cnt >= 8].copy()
    base["ldps"] = np.log(base.dps) - np.log(base.groupby("bosskey").dps.transform("median"))
    print(f"  {len(base)} fights of {base.bosskey.nunique()} bosses with 8 or more fights each; spread of damage per second within a boss: "
          f"p10 {np.exp(base.ldps.quantile(.1)):.2f}x  p90 {np.exp(base.ldps.quantile(.9)):.2f}x of the boss's median")
    print("  effect                 fights   reach p25  p75    more-reach half vs less-reach half   slope: +10 points of reach -> damage")
    rows = []
    for name, g in r.groupby("effect"):
        if name not in TOP and name not in ("Major Resolve", "Minor Resolve", "Minor Maim", "Minor Heroism", "Major Heroism", "Taunt", "Minor Lifesteal", "Minor Magickasteal", "Major Evasion", "Minor Protection"):
            continue
        g = g[["gf", "touched"]].merge(base, on="gf", how="right").fillna({"touched": 0.0})
        g["reach"] = g.touched / g.dmg
        g["rr"] = g.reach - g.groupby("bosskey").reach.transform("median")
        hi, lo = g[g.rr > 0], g[g.rr < 0]
        if len(hi) < 30 or len(lo) < 30 or g.rr.std() < 0.02:
            continue
        slope = np.polyfit(g.rr, g.ldps, 1)[0]
        rows.append((name, len(g), g.reach.quantile(.25), g.reach.quantile(.75),
                     np.exp(hi.ldps.mean() - lo.ldps.mean()) - 1, np.exp(slope * 0.10) - 1))
    for name, n, q1, q3, d, s in sorted(rows, key=lambda x: -x[4]):
        print(f"  {name:22s} {n:6d}   {q1:6.1%}  {q3:6.1%}        {d:+7.1%}                         {s:+7.1%}")


def people(m, ff):
    print("\n== people ==")
    hits, fights, logs, players = load()
    h = np.asarray(hits)
    ctx = contexts(ff)
    keys = np.array([p["key"] for p in m["players"]])
    local = np.array([bool(p["local"]) for p in m["players"]])
    anon = np.array([bool(p["anon"]) for p in m["players"]])
    for c in ("12 vet trial", "2-4 vet", "2-4 normal"):
        sel = ctx[h["gf"]] == c
        hs = h[sel]
        val = hs["val"].astype(np.float64)
        gs = hs["gs"]
        per = pd.Series(val).groupby(keys[gs]).sum().sort_values(ascending=False)
        pf = pd.DataFrame({"k": keys[gs], "gf": hs["gf"]}).drop_duplicates()
        nfight = pf.groupby("k").gf.size().sort_values(ascending=False)
        tot = val.sum()
        print(f"  {c}: {len(per)} distinct people (by salted name hash; anonymous players get one hash per session: {int(anon[np.unique(gs)].sum())} of {len(np.unique(gs))} player-logs are anonymous)")
        print(f"      the logger's own share of the damage: {val[local[gs]].sum() / tot:.1%};  top 10 people: {per.head(10).sum() / tot:.1%};  top 30: {per.head(30).sum() / tot:.1%}")
        print(f"      people in 1 fight only: {(nfight == 1).sum()}; in 50 or more: {(nfight >= 50).sum()}; fights: {pf.gf.nunique()}; logs: {len(np.unique(hs['log']))}")


def providers(m, ff):
    print("\n== who applies each effect (12 vet trial fights; share of applications by the applier's role in that fight) ==")
    ctx = contexts(ff)
    taunt_bit = TGT_BITS["Taunt"]
    f0 = 0
    rows = collections.defaultdict(lambda: collections.Counter())
    by_people = collections.defaultdict(lambda: collections.Counter())
    paths = sorted(glob.glob(os.path.join(DATA, "*.npz")))
    hits, fights, logs, players = load()
    alone = before_the_group(fights)
    h = np.asarray(hits)
    dmg = pd.DataFrame({"gf": h["gf"], "src": h["src"], "val": h["val"].astype(np.float64)}).groupby(["gf", "src"]).val.sum()
    dmg_of = dmg.to_dict()
    fight_dmg = pd.Series(h["val"].astype(np.float64)).groupby(h["gf"]).sum().to_dict()
    for li, p in enumerate(paths):
        base = os.path.splitext(os.path.basename(p))[0]
        with open(os.path.join(DATA, base + ".json"), encoding="utf-8") as fh:
            mm = json.load(fh)
        nf = len(mm["fights"])
        heal = collections.defaultdict(dict)
        for f, pl, v in mm["heal"]:
            heal[f][pl] = v
        taunts = collections.defaultdict(collections.Counter)
        apps = collections.defaultdict(list)
        for f, side, bit, src, n in mm["prov"]:
            if side == 2 and bit == taunt_bit and src >= 0:
                taunts[f][src] += n
            apps[f].append((side, bit, src, n))
        for f in range(nf):
            gf = f0 + f
            if ctx[gf] != "12 vet trial":
                continue
            tot_heal = sum(heal[f].values()) or 1
            fd = fight_dmg.get(gf, 0) or 1

            def role(src):
                if src < 0:
                    return "not a player"
                if taunts[f].get(src, 0) >= 2:
                    return "tank"
                if heal[f].get(src, 0) / tot_heal >= 0.20 and dmg_of.get((gf, src), 0) / fd < 0.04:
                    return "healer"
                return "damage dealer"
            for side, bit, src, n in apps[f]:
                name = (SRC_NAMES if side == 1 else TGT_NAMES).get(bit)
                if name in TOP and not (name == STANDARD and alone[gf]):
                    rows[name][role(src)] += n
        f0 += nf
    print("  effect                 applications   tank   healer   damage dealer   not a player")
    for name in TOP:
        c = rows.get(name)
        if not c:
            continue
        t = sum(c.values())
        print(f"  {name:22s} {t:10d}     {c['tank'] / t:5.1%}   {c['healer'] / t:5.1%}      {c['damage dealer'] / t:5.1%}          {c['not a player'] / t:5.1%}")


def main():
    want = sys.argv[1:] or ["versions", "ticks", "naive", "people", "providers"]
    m = meta()
    ff = fight_frame(m)
    pr = None
    if "versions" in want or "ticks" in want:
        pr = load_pairs()
        pr = pr[(pr.cls == 1) & pr.clear].merge(ff[["gf", "sizec", "difficulty"]], on="gf", how="left")
        pr = pr[pr.difficulty != "NONE"]
    if "versions" in want:
        versions(pr, ff)
    if "ticks" in want:
        ticks(pr)
    if "naive" in want:
        naive(ff)
    if "people" in want:
        people(m, ff)
    if "providers" in want:
        providers(m, ff)


if __name__ == "__main__":
    main()
