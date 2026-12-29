"""What the bundled table has to hold: the effects with their factors, and which sources tanks and healers credit goes to."""
import collections
import json
import os
import pickle
import sys

import numpy as np

S = sys.argv[1]
sys.path.insert(0, S)
import credit as C
import labels as L
import kinds as KD

P = pickle.load(open(os.path.join(S, "params.pkl"), "rb"))
for i, (n, part, pts, parts) in enumerate(C.EFF):
    f = {s: (round(float(np.exp(P["person_f"][(n, s)]["lr0"])), 4), P["person_f"][(n, s)]["pairs"]) for s in (1, 2) if (n, s) in P["person_f"]}
    print(i, "|", n, "|", part, "|", pts, "|", parts, "|", f)
D = pickle.load(open(os.path.join(S, "credit_src.pkl"), "rb"))
own = {v: k.decode() for k, v in L.ID_LABEL.items()}
tot = collections.Counter()
eff = collections.defaultdict(collections.Counter)
T = 0
for f in D["fights"]:
    if f["ctx"] != "12 vet trial":
        continue
    T += f["T"]
    for q, l, r, ev, p, lo, e, fi in f["recs"]:
        if r in ("tank", "healer"):
            tot[l] += p
            for k, y in e.items():
                eff[l][D["names"][k]] += y[1]
s = sum(tot.values())
c = 0
print("tanks and healers together", round(100 * s / T, 1), "% |", len(tot), "labels")
for n, (l, x) in enumerate(tot.most_common(90), 1):
    c += x
    print(n, "|", l, "|", KD.kind(l), "| by", "id" if l in own else "cast/other", "| %.2f%% | cum %.1f%%" % (100 * x / s, 100 * c / s), "|", ", ".join(f"{k} {100 * v / x:.0f}" for k, v in eff[l].most_common(5)))
