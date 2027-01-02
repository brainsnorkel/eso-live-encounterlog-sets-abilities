"""Which abilities repeat their value when nothing we follow changed?"""
import json
import sys
from collections import defaultdict

import numpy as np

from pairs import classify, make_pairs

h = np.load(sys.argv[1] + ".npz")["hits"]
meta = json.load(open(sys.argv[1] + ".json", encoding="utf-8"))
names = meta["abilities"]
a, b = make_pairs(h)
c = classify(a, b)
sel = c["null"]
r = np.abs(np.log(c["ratio"][sel]))
aid = a["aid"][sel]
kind = a["kind"][sel]
dmg = defaultdict(int)
for x, v in zip(h["aid"].tolist(), h["val"].tolist()):
    dmg[x] += v
total = sum(dmg.values())
rows = []
for x in set(aid.tolist()):
    m = aid == x
    if m.sum() < 15:
        continue
    rows.append((dmg[x] / total, x, names.get(str(x), "?"), int(m.sum()), float(np.mean(r[m] < 0.001)),
                 float(np.mean(r[m] < 0.01)), float(np.median(np.log(c["ratio"][sel][m]))),
                 "tick" if kind[m][0] >= 2 else "direct"))
rows.sort(reverse=True)
print("share  id      name                          n   same  <1%   median-log  kind")
for row in rows[:70]:
    print("{:5.1%} {:7d} {:28s} {:5d} {:5.2f} {:5.2f} {:+8.4f}  {}".format(*row))
