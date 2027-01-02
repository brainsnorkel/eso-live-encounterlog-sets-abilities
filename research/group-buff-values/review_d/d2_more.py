"""Review D: fight count of section 2.2 and the over-cap shares of
section 5.4. Counts only; no names of people."""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

from load import load  # noqa: E402

hits, fights, logs, players = load()
print("fights in meta:", len(fights))
print("fights with a 'dmg' key:", sum(1 for f in fights if "dmg" in f))
print("fights with dmg > 0:", sum(1 for f in fights if f.get("dmg")))
gf = np.asarray(hits["gf"])
print("fights with any hit row:", len(np.unique(gf)))
pet = np.asarray(hits["pet"]) if "pet" in hits.dtype.names else None
if pet is not None:
    print("fights with a non-pet hit:", len(np.unique(gf[pet == 0])))

c = pd.read_pickle("out/critmult.pkl")
names = json.load(open("out/ability_names_probe.json", encoding="utf-8"))
print("\ncritmult rows:", len(c), "columns cd/mult present:", "cd" in c, "mult" in c)
lg = c[c.group == 2] if c.group.dtype != object else c[c.group == "large"]
print("large-group rows:", len(lg), "; group values:", sorted(c.group.unique().tolist())[:10])
col = "cd"
print("share of all rows with cd >= 130:", round(float((c[col] >= 130).mean()), 3))
print("share of large rows with cd >= 130:", round(float((lg[col] >= 130).mean()), 3) if len(lg) else None)
for aid in (148801,):
    s = c[c.aid == aid]
    print(f"aid {aid}: rows {len(s)}, share cd >= 130: {float((s[col] >= 130).mean()):.3f}")
for k, v in names.items():
    if "were" in v.lower() or "hemorr" in v.lower():
        s = c[c.aid == int(k)]
        print(f"aid {k} ({v}): rows {len(s)}, share cd >= 130: {float((s[col] >= 130).mean()) if len(s) else float('nan'):.3f}")
