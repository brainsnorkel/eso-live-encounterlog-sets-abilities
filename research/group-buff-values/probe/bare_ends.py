"""Copies that only a PLAYER_INFO names: how long after the listing they are taken to stand, and what the next word on them is.
LISTED and FADED prove that the copy stood until then. GAINED, UPDATED, a death and a listing without it do not.
Seconds in combat, by group size (players in the log at the time). Usage: bare_ends.py <corpus> <effect name> [workers]   (issue #680)"""
import collections, csv, glob, io, os, sys
from concurrent.futures import ProcessPoolExecutor
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, S)
from outlast import DEATHS, listed
def one(job):
    path, name = job
    want, copies, bare, players, fight, rows = {}, {}, {}, set(), None, []
    combat, clock = 0, 0                     # ms in combat before this fight, now
    def now(ms): return combat + (ms - fight if fight is not None else 0)
    def end(uid, aid, ms, how):
        t = bare.pop((uid, aid), None)
        if t is not None: rows.append((len(players), aid.decode(), how, (now(ms) - t[0]) / 1000, (now(ms) - t[1]) / 1000))
    for raw in open(path, "rb"):
        c1 = raw.find(b","); c2 = raw.find(b",", c1 + 1)
        typ = raw[c1 + 1:c2] if c2 > 0 else raw[c1 + 1:].rstrip()
        if typ == b"EFFECT_CHANGED":
            p = raw.split(b",", 17)
            if len(p) < 17 or p[5] not in want: continue
            uid = p[16].rstrip(); uid = p[6] if uid == b"*" else uid
            if uid not in players: continue
            end(uid, p[5], int(p[0]), p[2].decode())
            st = copies.setdefault((uid, p[5]), set())
            st.discard(p[6]) if p[2] == b"FADED" else st.add(p[6])
        elif typ == b"PLAYER_INFO":
            c3 = raw.find(b",", c2 + 1); uid = raw[c2 + 1:c3]; ms = int(raw[:c1])
            here = {x for x in listed(raw, c3 + 1) if x in want}
            for u, a in [k for k in bare if k[0] == uid]:
                if a in here:
                    t = bare[(u, a)]; rows.append((len(players), a.decode(), "LISTED", (now(ms) - t[0]) / 1000, None)); bare[(u, a)] = (now(ms), t[1])
                else: end(u, a, ms, "NOT LISTED")
            for a in here:
                if not copies.get((uid, a)) and (uid, a) not in bare: bare[(uid, a)] = (now(ms), now(ms))
        elif typ == b"COMBAT_EVENT":
            if raw[c2 + 1:raw.find(b",", c2 + 1)] in DEATHS:
                p = raw.rstrip().split(b","); dead = p[19] if len(p) > 19 and p[19] != b"*" else p[9]
                for u, a in [k for k in bare if k[0] == dead]: end(u, a, int(p[0]), "DIED")
                for k in [k for k in copies if k[0] == dead]: copies[k] = set()
        elif typ == b"BEGIN_COMBAT": fight = int(raw[:c1])
        elif typ == b"END_COMBAT":
            if fight is not None: combat += int(raw[:c1]) - fight
            fight = None
        elif typ == b"ABILITY_INFO":
            r = next(csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))
            if r[3] == name: want[r[2].encode()] = 1
        elif typ == b"UNIT_ADDED":
            p = raw.split(b",", 4)
            if p[3] == b"PLAYER": players.add(p[2])
        elif typ in (b"UNIT_REMOVED", b"BEGIN_LOG"):
            for uid in ([raw[c2 + 1:].strip()] if typ == b"UNIT_REMOVED" else list(players)):
                for u, a in [k for k in bare if k[0] == uid]: end(u, a, int(raw[:c1]) if typ == b"UNIT_REMOVED" else 0, "GONE")
                for k in [k for k in copies if k[0] == uid]: del copies[k]
                players.discard(uid)
            if typ == b"BEGIN_LOG": fight, combat = None, 0
    return rows
if __name__ == "__main__":
    paths = sorted(glob.glob(os.path.join(sys.argv[1], "*.log")))
    with ProcessPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 6) as ex:
        R = [r for x in ex.map(one, [(p, sys.argv[2]) for p in paths]) for r in x]
    import numpy as np
    for lab, w in (("5 or more players", lambda n: n >= 5), ("2 to 4 players", lambda n: 2 <= n <= 4)):
        r = [x for x in R if w(x[0]) and x[3] >= 0]; tot = sum(x[3] for x in r)
        print(f"== {sys.argv[2]}, {lab}: {tot / 3600:.1f} hours in combat on the word of a listing")
        for how in ("LISTED", "FADED", "GAINED", "UPDATED", "NOT LISTED", "DIED", "GONE"):
            y = np.array([x[3] for x in r if x[2] == how])
            if len(y): print(f"   until {how:11s} {len(y):6d} stretches  {y.sum() / tot:5.1%} of the time   seconds of combat since the last listing: median {np.median(y):.0f}, p90 {np.percentile(y, 90):.0f}, max {y.max():.0f}")
        ids = collections.Counter()
        for x in r: ids[x[1]] += x[3]
        print("   by id:", ", ".join(f"{k} {v / tot:.0%}" for k, v in ids.most_common(8)))
