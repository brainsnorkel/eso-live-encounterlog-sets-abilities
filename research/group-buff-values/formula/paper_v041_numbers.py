"""Every number version 0.4.1 of the paper types about Above and Beyond, from
out/critmult.pkl and formula/out_aab.json (run aab_holders.py and
crit_by_holder.py first; the cap model's figures are cap_model_aab.py's).
Holders: hold == 1. Non-holders: hold == 0 (a PLAYER_INFO line without
263605). Unknown (no PLAYER_INFO line): hold == -1, counted with neither."""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SURVEY = os.path.dirname(HERE)
sys.path.insert(0, SURVEY)
import pairs_lib as pl  # noqa: E402

m = pl.meta()
aab = json.load(open(os.path.join(HERE, "out_aab.json"), encoding="utf-8"))
c = pd.read_pickle(os.path.join(SURVEY, "out", "critmult.pkl"))
x = pd.read_pickle(os.path.join(HERE, "crit_hold.pkl"))
c["hold"] = x["hold"].to_numpy()
c["nb"] = x["nb"].to_numpy()
H, N, U = c[c.hold == 1], c[c.hold == 0], c[c.hold == -1]
L = c[c.sizec == 2]


def pct(v):
    return f"{100 * v:.1f}%"


print("player-logs with a PLAYER_INFO line:", sum(len(v) for v in aab.values()),
      " holding 263605:", sum(sum(v.values()) for v in aab.values()))
print("holders among Nightblade player-logs (class 3):",
      sum(1 for p in m["players"] if p["class"] == 3 and aab.get(m["logs"][p["log"]], {}).get(p["key"]) == 1),
      "; among class 0 (class not written):",
      sum(1 for p in m["players"] if p["class"] == 0 and aab.get(m["logs"][p["log"]], {}).get(p["key"]) == 1),
      "; among other classes:",
      sum(1 for p in m["players"] if p["class"] not in (0, 3) and aab.get(m["logs"][p["log"]], {}).get(p["key"]) == 1))
print("critical pairs:", len(c), " holders':", len(H), " non-holders':", len(N), " unknown:", len(U))
print("people (salted keys) with holder pairs:", H.person.nunique())
print("distinct holders (salted keys) over all logs:", len({k for v in aab.values() for k, h in v.items() if h == 1}))
print("game versions with holder pairs:", sorted(H.version.unique()))
print("holders' share of pairs by version:", {v: pct((d.hold == 1).mean()) for v, d in c.groupby("version")})

print("\n-- reading 130% or more")
print("all pairs:", pct((c.cd >= 130).mean()), " of those, holders':", pct((c[c.cd >= 130].hold == 1).mean()))
print("holders:", pct((H.cd >= 130).mean()), " non-holders:", pct((N.cd >= 130).mean()),
      " Nightblade non-holders:", pct((N[N.nb].cd >= 130).mean()), f"({(N.nb).sum()} pairs)",
      " other classes, non-holders:", pct((N[~N.nb].cd >= 130).mean()))
at155 = c[np.abs(c.cd - 155) <= 1.5]
print("pairs within 1.5 of 155:", len(at155), " holders':", pct((at155.hold == 1).mean()))
print("holders within 1.5 of 155:", pct((np.abs(H.cd - 155) <= 1.5).mean()), " above 156.5:", pct((H.cd > 156.5).mean()),
      " within 1.5 of 125:", pct((np.abs(H.cd - 125) <= 1.5).mean()))
print("non-holders within 1.5 of 125:", pct((np.abs(N.cd - 125) <= 1.5).mean()), " within 1.5 of 155:", pct((np.abs(N.cd - 155) <= 1.5).mean()))
b = np.arange(120, 200, 2)
hh = np.histogram(H.cd, bins=b)[0]
print("holders' fullest 2-point bin from", b[np.argmax(hh)], "to", b[np.argmax(hh)] + 2, ":", hh.max())
hc = np.histogram(c.cd, bins=np.arange(130, 200, 2))[0]
print("all pairs' fullest 2-point bin above 130 from", 130 + 2 * np.argmax(hc), ":", hc.max())

print("\n-- large groups")
print("pairs:", len(L), " within 1.5 of 125:", pct((np.abs(L.cd - 125) <= 1.5).mean()),
      " above 126.5:", pct((L.cd > 126.5).mean()), " of those, holders':", pct((L[L.cd > 126.5].hold == 1).mean()))
Lh, Ln = L[L.hold == 1], L[L.hold == 0]
print("holders above 156.5:", pct((Lh.cd > 156.5).mean()), " non-holders above 126.5:", pct((Ln.cd > 126.5).mean()),
      " non-holders 130 or more:", pct((Ln.cd >= 130).mean()))
print("holders above 156.5 that are ticks:", pct(H[H.cd > 156.5].tick.mean()), " all holder pairs that are ticks:", pct(H.tick.mean()))
top = H[H.cd > 156.5].aid.value_counts()
print("holders above 156.5: abilities", top.size, " the most common one's share:", pct(top.iloc[0] / top.sum()))

print("\n-- two abilities")
for aid, name in ((89147, "Werewolf Berserker Bleed"), (148801, "Hemorrhaging")):
    d = c[c.aid == aid]
    print(f"{name} ({aid}): pairs {len(d)}, 130% or more {pct((d.cd >= 130).mean())}, holders' pairs {pct((d.hold == 1).mean())}, "
          f"of its 130%+ holders' {pct((d[d.cd >= 130].hold == 1).mean())}, holders 130%+ {pct((d[d.hold == 1].cd >= 130).mean())}, "
          f"non-holders 130%+ {pct((d[d.hold == 0].cd >= 130).mean())} of {(d.hold == 0).sum()}")

print("\n-- what the 155 cap accounts for")
hi = c[c.cd >= 130]
print("pairs at 130% or more:", len(hi), " holders' between 130 and 156.5:", pct(((hi.hold == 1) & (hi.cd <= 156.5)).mean()),
      " holders' above 156.5:", pct(((hi.hold == 1) & (hi.cd > 156.5)).mean()), " non-holders':", pct((hi.hold == 0).mean()),
      " unknown:", pct((hi.hold == -1).mean()))
print("non-holders at 130% or more by version:", {v: pct((d.cd >= 130).mean()) for v, d in N.groupby("version")})

print("\n-- own critical damage (cd minus the group's points), per person, 30 or more pairs")
own = c.cd - c.group
for label, under in (("as uplift.py: every pair under 122", c.cd < 122),
                     ("holders' pairs under 152, others' under 122", np.where(c.hold == 1, c.cd < 152, c.cd < 122))):
    for size_label, sz in (("all sizes", None), ("large groups", 2)):
        sel = under & ((c.sizec == sz) if sz else True)
        g = pd.DataFrame({"person": c.person[sel], "own": own[sel]}).groupby("person").own.agg(["median", "size"])
        g = g[g["size"] >= 30]
        q = np.percentile(g["median"], [10, 50, 90])
        print(f"  {label}, {size_label}: {len(g)} people, p10 {q[0]:.1f} median {q[1]:.1f} p90 {q[2]:.1f}")
hp = set(H.person)
u = c[(c.cd < 122) & c.person.isin(hp)]
g = (u.cd - u.group).groupby(u.person).agg(["median", "size"])
ok = g[g["size"] >= 30]
print(f"holder accounts measured by uplift.py's rule (every pair under 122, 30 or more): {len(ok)} of {len(hp)}, median {ok['median'].median():.1f};"
      f" the other {len(hp) - len(ok)} take the default 72")

print("\n-- the two abilities' pairs at 130% or more, by where they sit")
for aid, name in ((89147, "Werewolf Berserker Bleed"), (148801, "Hemorrhaging")):
    d = c[(c.aid == aid) & (c.cd >= 130)]
    print(f"{name}: {len(d)} pairs at 130% or more; holders' up to 156.5: {pct(((d.hold == 1) & (d.cd <= 156.5)).mean())}, "
          f"holders' above 156.5: {pct(((d.hold == 1) & (d.cd > 156.5)).mean())}, others': {pct((d.hold != 1).mean())}")
