"""A copy of a followed effect that stands on a player when they die and gets
no FADED in the second after: what is the next line the game writes for that
(unit, id, caster)? GAINED: the copy had gone without a line. UPDATED or
FADED: by the game's books it was still there.
Usage: death_next_probe.py <log>"""
import collections
import csv
import io
import sys

sys.path.insert(0, ".")
from watch import ALIASES, ONLY_IDS, SRC_BITS  # noqa: E402

path = sys.argv[1]
names, kinds = {}, {}
pc = {}                     # (unit, id, caster) -> open
pending = {}                # (unit, id, caster) -> death ms: open at death, no line since
nxt = collections.defaultdict(collections.Counter)      # id -> next line kind
delay = collections.defaultdict(list)
with open(path, "rb") as f:
    for raw in f:
        p = raw.rstrip(b"\r\n").split(b",")
        if len(p) < 3:
            continue
        t = p[1]
        if t == b"ABILITY_INFO":
            r = next(csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))
            aid = r[2].encode()
            nm = ALIASES.get(aid, r[3])
            if nm in SRC_BITS:
                only = ONLY_IDS.get(nm)
                if only is None or aid in only:
                    names[aid] = nm
        elif t == b"UNIT_ADDED":
            kinds[p[2]] = p[3]
            for k in [k for k in pc if k[0] == p[2]]:
                del pc[k]
            for k in [k for k in pending if k[0] == p[2]]:
                nxt[k[1]]["unit re-added"] += 1
                del pending[k]
        elif t == b"UNIT_REMOVED":
            for k in [k for k in pc if k[0] == p[2]]:
                del pc[k]
            for k in [k for k in pending if k[0] == p[2]]:
                nxt[k[1]]["unit removed"] += 1
                del pending[k]
        elif t == b"EFFECT_CHANGED":
            aid = p[5]
            if aid not in names:
                continue
            tgt = p[16] if p[16] != b"*" else p[6]
            k = (tgt, aid, p[6])
            ms = int(p[0])
            d = pending.get(k)
            if d is not None:
                if ms - d <= 1000 and p[2] == b"FADED":
                    nxt[aid]["faded at death"] += 1
                else:
                    nxt[aid][p[2].decode()] += 1
                    delay[(aid, p[2].decode())].append((ms - d) / 1000.0)
                del pending[k]
            if p[2] == b"FADED":
                pc.pop(k, None)
            else:
                pc[k] = True
        elif t == b"COMBAT_EVENT" and p[2] == b"DIED":
            unit = p[19] if len(p) > 19 and p[19] != b"*" else p[9]
            if kinds.get(unit) == b"PLAYER":
                ms = int(p[0])
                for k in pc:
                    if k[0] == unit and k not in pending:
                        pending[k] = ms
for k in pending:
    nxt[k[1]]["no line to the end"] += 1
cols = ["faded at death", "GAINED", "UPDATED", "FADED", "unit removed", "unit re-added", "no line to the end"]
print(f"{'name':22s} {'id':>7s} " + " ".join(f"{c:>18s}" for c in cols) + "   median s to the next GAINED / UPDATED / FADED")
tot = collections.Counter()
import numpy as np
for aid, c in sorted(nxt.items(), key=lambda kv: (names[kv[0]], kv[0])):
    for x in cols:
        tot[x] += c[x]
    if sum(c.values()) < 20:
        continue
    med = " / ".join(f"{np.median(delay[(aid, x)]):.0f}" if delay[(aid, x)] else "-" for x in ("GAINED", "UPDATED", "FADED"))
    print(f"{names[aid][:22]:22s} {aid.decode():>7s} " + " ".join(f"{c[x]:18d}" for x in cols) + "   " + med)
print(f"{'all':22s} {'':>7s} " + " ".join(f"{tot[x]:18d}" for x in cols))
