"""What does a hit's castTrackId point at? For one log: each damage hit of a
player on a monster, its castTrackId looked up among the BEGIN_CAST lines and
among the EFFECT_CHANGED GAINED / UPDATED lines, by ability. If a tick's id is
the cast that put the damage over time on the target, the state of the caster
at that cast can be read for every tick (does a tick take the weapon damage of
its cast, or of its own instant?).
Usage: cast_probe.py <log> [top n abilities]"""
import collections
import csv
import io
import sys

import numpy as np

path = sys.argv[1]
top = int(sys.argv[2]) if len(sys.argv) > 2 else 40
names = {}
kinds = {}
casts = {}          # castTrackId -> (ms, ability, caster)
effs = {}           # castTrackId -> (ms, ability, caster)   first GAINED/UPDATED with it
TICK = {b"DOT_TICK", b"DOT_TICK_CRITICAL"}
DIRECT = {b"DAMAGE", b"CRITICAL_DAMAGE"}
per = collections.defaultdict(lambda: {"n": 0, "dmg": 0, "ct0": 0, "cast": 0, "eff": 0, "same": 0,
                                       "delays": [], "ids": collections.Counter()})
with open(path, "rb") as f:
    for raw in f:
        p = raw.rstrip(b"\r\n").split(b",")
        if len(p) < 3:
            continue
        t = p[1]
        if t == b"ABILITY_INFO":
            r = next(csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))
            names[r[2].encode()] = r[3]
        elif t == b"UNIT_ADDED":
            r = next(csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))
            kinds[r[2].encode()] = (r[3], r[15] if len(r) > 15 else "0")
        elif t == b"BEGIN_CAST":
            if p[4] != b"0":
                casts[p[4]] = (int(p[0]), p[5], p[6])
        elif t == b"EFFECT_CHANGED":
            if p[2] != b"FADED" and p[4] != b"0" and p[4] not in effs:
                effs[p[4]] = (int(p[0]), p[5], p[6])
        elif t == b"COMBAT_EVENT" and (p[2] in TICK or p[2] in DIRECT) and len(p) > 19:
            su = kinds.get(p[9])
            tu = kinds.get(p[19])
            if su is None or tu is None or su[0] != "PLAYER" or tu[0] != "MONSTER":
                continue
            key = (p[8], p[2] in TICK)
            d = per[key]
            d["n"] += 1
            d["dmg"] += int(p[5])
            ct = p[7]
            if ct == b"0":
                d["ct0"] += 1
                continue
            d["ids"][ct] += 1
            c = casts.get(ct)
            e = effs.get(ct)
            ms = int(p[0])
            if c is not None and c[2] == p[9]:
                d["cast"] += 1
                d["same"] += c[1] == p[8]
                d["delays"].append(ms - c[0])
            elif e is not None:
                d["eff"] += 1
                d["delays"].append(ms - e[0])
tot = sum(d["dmg"] for d in per.values())
print(f"{'ability':30s} {'id':>7s} kind {'hits':>6s} {'dmg%':>5s} {'ct0':>5s} {'cast':>5s} {'same':>5s} {'eff':>5s} "
      f"{'hits/id':>7s} {'delay ms: p10':>13s} {'p50':>7s} {'p90':>7s}")
for (aid, tick), d in sorted(per.items(), key=lambda kv: -kv[1]["dmg"])[:top]:
    n = d["n"]
    dl = np.array(d["delays"]) if d["delays"] else np.array([0])
    per_id = np.median(list(d["ids"].values())) if d["ids"] else 0
    print(f"{names.get(aid, '?')[:30]:30s} {aid.decode():>7s} {'tick' if tick else 'hit ':4s} {n:6d} {d['dmg'] / tot:5.1%} "
          f"{d['ct0'] / n:5.2f} {d['cast'] / n:5.2f} {d['same'] / n:5.2f} {d['eff'] / n:5.2f} {per_id:7.1f} "
          f"{np.percentile(dl, 10):13.0f} {np.percentile(dl, 50):7.0f} {np.percentile(dl, 90):7.0f}")
