"""Critical pairs (out/critmult.pkl) by whether the attacker holds Above and
Beyond (formula/out_aab.json). Classes: 3 Nightblade. Prints shares on
the 125% wall, above 130%, on 155% and above 156.5%, overall, in large
groups, and for the two abilities the paper names (Werewolf Berserker Bleed
89147, Hemorrhaging 148801)."""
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
logs = m["logs"]
hold, cls = [], []
for p in m["players"]:
    h = aab.get(logs[p["log"]], {}).get(p["key"])
    hold.append(-1 if h is None else h)
    cls.append(p["class"])
hold, cls = np.array(hold), np.array(cls)
print("players:", len(hold), "holders", (hold == 1).sum(), "no PLAYER_INFO", (hold == -1).sum())
for c in sorted(set(cls)):
    sel = cls == c
    print(f"  class {c:>4}: {sel.sum():5d} players, holders {(hold[sel] == 1).sum():4d}, unknown {(hold[sel] == -1).sum():4d}")

c = pd.read_pickle(os.path.join(SURVEY, "out", "critmult.pkl"))
c["hold"] = hold[c["gs"].to_numpy()]
c["nb"] = cls[c["gs"].to_numpy()] == 3
c["grp"] = np.select([c.nb & (c.hold == 1), c.nb & (c.hold == 0), ~c.nb & (c.hold == 1), ~c.nb & (c.hold == 0)],
                     ["NB holder", "NB not", "other holder", "other not"], "unknown")


def shares(d):
    cd = d["cd"].to_numpy()
    n = len(cd)
    if not n:
        return "n 0"
    return (f"n {n:7d}  at125 {np.mean(np.abs(cd - 125) <= 1.5):6.1%}  >=130 {np.mean(cd >= 130):6.1%}  "
            f"at155 {np.mean(np.abs(cd - 155) <= 1.5):6.1%}  >156.5 {np.mean(cd > 156.5):6.1%}  "
            f"130-153.5 {np.mean((cd >= 130) & (cd < 153.5)):6.1%}  p99 {np.percentile(cd, 99):6.1f}")


for title, d in (("all", c), ("large", c[c.sizec == c.sizec.max()])):
    print(f"\n== {title} ({d.sizec.unique()})")
    for g in ("NB holder", "NB not", "other holder", "other not", "unknown"):
        print(f"  {g:13s} {shares(d[d.grp == g])}")
    print(f"  {'ALL':13s} {shares(d)}")

print("\nshare of pairs >=130 by group:", (c[c.cd >= 130].grp.value_counts(normalize=True)).round(3).to_dict())
print("share of pairs at 155 by group:", (c[np.abs(c.cd - 155) <= 1.5].grp.value_counts(normalize=True)).round(3).to_dict())

for aid, name in ((89147, "Werewolf Berserker Bleed"), (148801, "Hemorrhaging")):
    d = c[c.aid == aid]
    print(f"\n== {name} {aid}")
    for g in ("NB holder", "NB not", "other holder", "other not", "unknown"):
        print(f"  {g:13s} {shares(d[d.grp == g])}")
    print(f"  {'ALL':13s} {shares(d)}")
    print("  cd histogram (5-pt bins):", np.histogram(d.cd, bins=np.arange(95, 200, 5))[0].tolist())

# who are the non-holders above 130? the ten abilities with most such pairs
hi = c[(c.cd >= 130) & (c.grp != "NB holder")]
print("\nnon-holder pairs >=130:", len(hi), "of", (c.grp != "NB holder").sum())
print(hi.aid.value_counts().head(12).to_dict())
lo = c[(c.cd >= 130) & (c.grp == "NB holder")]
print("holder pairs >=130 top abilities:", lo.aid.value_counts().head(8).to_dict())
pd.to_pickle(c[["gs", "hold", "nb", "grp"]], os.path.join(HERE, "crit_hold.pkl"))
