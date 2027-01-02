"""Who applies each ranked effect, and what carrying one costs a damage dealer.

Three counts over the veteran boss fights the value table uses (out/uplift_fights.pkl), for
12-player trials and for groups of 2 to 4:

  who applies it     the share of an effect's applications by the applier's role, and how many players
                     applied it in a fight, for every effect the paper ranks. An application is a log
                     line in combat that puts the effect on a unit or renews it there (gained or
                     updated, so a refresh counts, and a buff on twelve players is twelve lines), under
                     the player who cast it, a pet under its owner. A buff a player puts on themselves
                     counts under their own role. The same two counts over every fight of the context,
                     trash included, are written beside them (the columns ending in _all), to show
                     how much the choice of fights matters: 'providers' in checks.py counts that way.
  a player's share   what one player of each role deals: their share of the fight's boss damage. That
                     is the yardstick for a return: an effect that adds 5% to the group's boss damage
                     is worth 0.4 of a damage dealer who deals 12% of it.
  the carrier's gap  for a debuff that one damage dealer alone applied in a boss fight (CARRIED
                     applications or more, on any enemy of the fight, and nobody else that many): that
                     player's boss damage against the median of the fight's other damage dealers. It
                     is what the group appears to pay for the debuff, and it is not clean: who is given
                     the job is not random. A carrier who did HEALING_SHARE or more of the fight's
                     healing is a healer the role rule missed (it asks for under 4% of the damage too),
                     so the gap is also worked out without those fights.

A role is guessed per fight: a tank taunted twice or more; a healer did a fifth or more of the
fight's healing and under 4% of its damage; anyone else is a damage dealer. In a group of four the
healer rule seldom fires: probably a healer there deals more than 4% of the damage, or the group has none.

It reads the scan's per-log counts only (fight, effect, applier's index, applications) and each
player's key to count distinct carriers. No name or key is printed or written.

Usage: roles_all.py      writes out/roles_all.csv, out/role_damage.csv, out/carriers.csv and out/roles_all.txt
"""
import collections
import glob
import json
import os

import numpy as np
import pandas as pd

from load import DATA, load
from pairs_lib import fight_frame, meta
from reach import contexts
from standard import NAME as STANDARD, before_the_group
from watch import SRC_NAMES, TGT_BITS, TGT_NAMES

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
CTXS = ("12 vet trial", "2-4 vet")
MIN_PEERS = {"12 vet trial": 4, "2-4 vet": 1}     # other damage dealers a fight needs for the carrier's gap
CARRIED = 3                                        # applications in a fight that make a player a carrier
HEALING_SHARE = 0.20                               # of a fight's healing of others: the healer rule's own line
SINGLE = ["Major Breach", "Minor Breach", "Crusher", "Roar of Alkosh", "Crimson Oath's Rive", "Tremorscale", "Runic Sunder",
          "Crystal Weapon", "Major Vulnerability", "Minor Vulnerability", "Major Courage", "Minor Courage", "Powerful Assault",
          "Pearlescent Ward", "Major Slayer", "Major Berserk", "Minor Berserk", "Magical Banner", "Touch of Z'en", "Off Balance",
          "Major Force", "Minor Force", "Lucent Echoes", "Major Brittle", "Minor Brittle", "Aura of Pride", "Resonating Glyphic",
          "Bright Harbinger", "Calculated Defense", "Exploitation", "Standard of Might", "Shattering Banner",
          "Bloody Knife", "Chilling Knife", "Shattering Knife", "Venomous Knife", "Heat Shock", "Traumatic Burns",
          "Behemoth's Vulnerability"]
GROUPS = {**{n: [n] for n in SINGLE},
          "Major Brutality or Sorcery": ["Major Brutality", "Major Sorcery"],
          "Minor Brutality or Sorcery": ["Minor Brutality", "Minor Sorcery"],
          "Minor Savagery or Prophecy": ["Minor Savagery", "Minor Prophecy"],
          "Aggressive Horn (the larger pools)": ["Aggressive Horn"]}
ROLES = ["tank", "healer", "damage dealer", "not a player"]


def main():
    ff = fight_frame(meta())
    ctx = contexts(ff)
    row_of = {}
    for label, names in GROUPS.items():
        for n in names:
            row_of[n] = label
    known = set(SRC_NAMES.values()) | set(TGT_NAMES.values())
    print("names the scan does not follow:", sorted(n for n in row_of if n not in known))
    on_target = {label for label, names in GROUPS.items() if all(n in set(TGT_NAMES.values()) for n in names)}
    hits, fights, _logs, _players = load()
    alone = before_the_group(fights)
    h = np.asarray(hits)
    dmg_of = pd.DataFrame({"gf": h["gf"], "src": h["src"], "val": h["val"].astype(np.float64)}).groupby(["gf", "src"]).val.sum().to_dict()
    fight_dmg = pd.Series(h["val"].astype(np.float64)).groupby(h["gf"]).sum().to_dict()
    taunt_bit = TGT_BITS["Taunt"]
    counts = collections.defaultdict(collections.Counter)      # (ctx, effect) -> role -> applications, boss fights of the value table
    appliers = collections.defaultdict(list)                   # (ctx, effect) -> players applying it, per such fight with any
    counts_all = collections.defaultdict(collections.Counter)  # the same two over every fight of the context
    appliers_all = collections.defaultdict(list)
    # boss damage by player, in the boss fights of the value table
    uf = pd.read_pickle(os.path.join(OUT, "uplift_fights.pkl"))
    boss_fights = {c: set(uf[uf.ctx == c].gf.unique().tolist()) for c in CTXS}
    hb = h[(h["boss"] == 1) & (h["kind"] <= 5)]
    bd = pd.DataFrame({"gf": hb["gf"], "src": hb["src"], "val": hb["val"].astype(np.float64)}).groupby(["gf", "src"]).val.sum()
    boss_of = bd.to_dict()
    boss_total = bd.groupby(level=0).sum().to_dict()
    boss_srcs = bd.reset_index().groupby("gf").src.apply(list).to_dict()
    shares = collections.defaultdict(list)                     # (ctx, role) -> one player's share of a fight's boss damage
    per_fight = collections.defaultdict(list)                  # (ctx, role) -> (players of the role, their share together), per fight
    carried = collections.defaultdict(list)                    # (ctx, effect) -> (log, carrier's key, carrier's damage, peers' median, fight total,
    #                                                            the carrier's share of the fight's healing of others)
    f0 = 0
    for li, p in enumerate(sorted(glob.glob(os.path.join(DATA, "*.npz")))):
        with open(os.path.splitext(p)[0] + ".json", encoding="utf-8") as fh:
            mm = json.load(fh)
        nf = len(mm["fights"])
        keys = [pl["key"] for pl in mm["players"]]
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
            c = ctx[gf]
            if c not in CTXS:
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
            valued = gf in boss_fights[c] and boss_total.get(gf, 0) > 0     # a boss fight of the value table
            who = collections.defaultdict(collections.Counter)      # effect -> player -> applications
            for side, bit, src, n in apps[f]:
                label = row_of.get((SRC_NAMES if side == 1 else TGT_NAMES).get(bit))
                if label is None or (label == STANDARD and alone[gf]):
                    continue
                counts_all[(c, label)][role(src)] += n
                if valued:
                    counts[(c, label)][role(src)] += n
                if src >= 0:
                    who[label][src] += n
            for label, s in who.items():
                appliers_all[(c, label)].append(len(s))
                if valued:
                    appliers[(c, label)].append(len(s))
            if valued:
                members = set(boss_srcs.get(gf, [])) | set(heal[f]) | set(taunts[f])
                tally = collections.defaultdict(lambda: [0, 0.0])
                dealers = []
                for src in members:
                    if src < 0:
                        continue
                    share = boss_of.get((gf, src), 0.0) / boss_total[gf]
                    shares[(c, role(src))].append(share)
                    tally[role(src)][0] += 1
                    tally[role(src)][1] += share
                    if role(src) == "damage dealer":
                        dealers.append(src)
                for name in ("tank", "healer", "damage dealer"):
                    per_fight[(c, name)].append(tuple(tally[name]))
                for label, s in who.items():
                    if label not in on_target:
                        continue
                    main_appliers = [src for src, n in s.items() if n >= CARRIED]
                    if len(main_appliers) != 1 or main_appliers[0] not in dealers:
                        continue
                    car = main_appliers[0]
                    peers = [boss_of.get((gf, x), 0.0) for x in dealers if x != car]
                    if len(peers) < MIN_PEERS[c]:
                        continue
                    carried[(c, label)].append((li, keys[car], boss_of.get((gf, car), 0.0), float(np.median(peers)), boss_total[gf],
                                                heal[f].get(car, 0) / tot_heal))
        f0 += nf
    rows = []
    for c in CTXS:
        for label in GROUPS:
            n = counts.get((c, label))
            if not n:
                continue
            t = sum(n.values())
            a = np.array(appliers[(c, label)])
            n_all = counts_all[(c, label)]
            t_all = sum(n_all.values())
            a_all = np.array(appliers_all[(c, label)])
            rows.append({"ctx": c, "effect": label, "applications": t, **{r: n[r] / t for r in ROLES},
                         "supporters": (n["tank"] + n["healer"]) / t, "fights": len(a),
                         "appliers_median": float(np.median(a)) if len(a) else np.nan,
                         "appliers_p25": float(np.percentile(a, 25)) if len(a) else np.nan,
                         "appliers_p75": float(np.percentile(a, 75)) if len(a) else np.nan,
                         "applications_all": t_all, **{r + "_all": n_all[r] / t_all for r in ROLES}, "fights_all": len(a_all),
                         "appliers_median_all": float(np.median(a_all)) if len(a_all) else np.nan})
    res = pd.DataFrame(rows).sort_values(["ctx", "supporters"], ascending=[True, False])
    res.to_csv(os.path.join(OUT, "roles_all.csv"), index=False)
    lines = []
    for c in CTXS:
        lines.append(f"who applies each effect ({c}, boss fights of the value table; share of applications by the applier's role in that fight; "
                     f"players applying it per fight with any; then the same over every fight of the context, trash included)")
        lines.append(f"  {'effect':36s} {'applications':>12s}   tank  healer  dealer  other  tank+healer  fights  appliers p25/median/p75"
                     f"   |  every fight:   tank  healer  dealer  fights  appliers median")
        for r in res[res.ctx == c].to_dict("records"):
            lines.append(f"  {r['effect']:36s} {r['applications']:12d}  {r['tank']:5.1%}  {r['healer']:5.1%}  {r['damage dealer']:5.1%}  {r['not a player']:5.1%}     "
                         f"{r['supporters']:5.1%}   {r['fights']:6d}   {r['appliers_p25']:.0f} / {r['appliers_median']:.0f} / {r['appliers_p75']:.0f}"
                         f"              |                {r['tank_all']:5.1%}  {r['healer_all']:5.1%}  {r['damage dealer_all']:5.1%}  {r['fights_all']:6d}   {r['appliers_median_all']:.0f}")
        lines.append("")
    # one player's share of the fight's boss damage, by role
    drows = []
    for c in CTXS:
        lines.append(f"one player's share of the fight's boss damage, by role ({c}; {len(per_fight[(c, 'tank')])} boss fights of the value table)")
        lines.append(f"  {'role':14s} player-fights   share: p25 / median / p75 / mean    players of the role in a fight: p25 / median / p75    the role's share together: median / mean")
        for name in ("tank", "healer", "damage dealer"):
            s = np.array(shares[(c, name)])
            if not len(s):
                continue
            n = np.array([x[0] for x in per_fight[(c, name)]])
            tot = np.array([x[1] for x in per_fight[(c, name)]])
            drows.append({"ctx": c, "role": name, "player_fights": len(s), "share_p25": float(np.percentile(s, 25)), "share_median": float(np.median(s)),
                          "share_p75": float(np.percentile(s, 75)), "share_mean": float(s.mean()), "players_p25": float(np.percentile(n, 25)),
                          "players_median": float(np.median(n)), "players_p75": float(np.percentile(n, 75)),
                          "together_median": float(np.median(tot)), "together_mean": float(tot.mean())})
            d = drows[-1]
            lines.append(f"  {name:14s} {len(s):13d}   {d['share_p25']:6.2%} / {d['share_median']:6.2%} / {d['share_p75']:6.2%} / {d['share_mean']:6.2%}"
                         f"            {d['players_p25']:.0f} / {d['players_median']:.0f} / {d['players_p75']:.0f}"
                         f"                                   {d['together_median']:6.1%} / {d['together_mean']:6.1%}")
        lines.append("")
    pd.DataFrame(drows).to_csv(os.path.join(OUT, "role_damage.csv"), index=False)
    # the carrier's gap: a debuff one damage dealer alone put on the boss
    rng = np.random.default_rng(11)
    crows = []
    lines.append(f"the carrier's gap: a debuff that one damage dealer alone applied {CARRIED} times or more (boss fights of the value table)")
    lines.append(f"  second line of each: the same without the fights whose carrier did {HEALING_SHARE:.0%} or more of the fight's healing, a healer the role rule missed")
    lines.append(f"  {'ctx':13s} {'effect':22s} fights  logs  carriers   carrier / median peer: p25 / median / p75    shortfall as a share of the group's boss damage [95%]")

    rng_nh = np.random.default_rng(12)     # its own stream, so the first lines keep their intervals

    def gap_of(got, prefix="", gen=rng):
        """The gap over the fights in *got*, as columns named with *prefix*, and its line of text."""
        logs_ = np.array([g[0] for g in got])
        car = np.array([g[2] for g in got])
        peer = np.array([g[3] for g in got])
        total = np.array([g[4] for g in got])
        ratio = car / np.where(peer > 0, peer, np.nan)
        ratio = ratio[~np.isnan(ratio)]
        row = {"fights": len(got), "logs": len(set(logs_.tolist())), "carriers": len({g[1] for g in got}),
               "ratio_p25": float(np.percentile(ratio, 25)), "ratio_median": float(np.median(ratio)), "ratio_p75": float(np.percentile(ratio, 75)),
               "ratio_pooled": float(car.sum() / peer.sum()), "cost": float((peer - car).sum() / total.sum()),
               "carrier_share": float(car.sum() / total.sum()), "peer_share": float(peer.sum() / total.sum())}
        ids, inv = np.unique(logs_, return_inverse=True)
        if len(ids) >= 5:
            gap = np.bincount(inv, weights=peer - car)
            tot = np.bincount(inv, weights=total)
            picks = gen.integers(0, len(ids), size=(400, len(ids)))
            row["cost_lo"], row["cost_hi"] = np.percentile(gap[picks].sum(axis=1) / tot[picks].sum(axis=1), [2.5, 97.5])
        ci = f"[{row['cost_lo']:.2%}, {row['cost_hi']:.2%}]" if "cost_lo" in row else ""
        text = (f"{row['fights']:6d}  {row['logs']:4d}  {row['carriers']:8d}   {row['ratio_p25']:.2f} / {row['ratio_median']:.2f} / {row['ratio_p75']:.2f}"
                f"  (pooled {row['ratio_pooled']:.2f})          {row['cost']:6.2%} {ci}   carrier {row['carrier_share']:.2%} of the damage, median peer {row['peer_share']:.2%}")
        return {prefix + k: v for k, v in row.items()}, text

    for (c, label), got in sorted(carried.items()):
        row, text = gap_of(got)
        row = {"ctx": c, "effect": label, **row}
        lines.append(f"  {c:13s} {label:22s} {text}")
        healing = np.array([g[5] for g in got])
        row["heal_share_median"] = float(np.median(healing))
        row["healing_fights"] = int((healing >= HEALING_SHARE).sum())
        row["healing_carriers"] = len({g[1] for g in got if g[5] >= HEALING_SHARE})
        rest = [g for g in got if g[5] < HEALING_SHARE]
        if len(rest) >= 5:
            more, text = gap_of(rest, "nh_", rng_nh)
            row.update(more)
            lines.append(f"  {'':13s} {'  not healing':22s} {text}   ({row['healing_fights']} fights of {row['healing_carriers']} carriers left out; "
                         f"median share of the fight's healing over all its carriers' fights {row['heal_share_median']:.1%})")
        crows.append(row)
    pd.DataFrame(crows).to_csv(os.path.join(OUT, "carriers.csv"), index=False)
    text = "\n".join(lines)
    with open(os.path.join(OUT, "roles_all.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
