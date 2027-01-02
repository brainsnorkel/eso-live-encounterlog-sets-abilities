"""Touch of Z'en (126597) deals 1% more damage per damage-over-time effect its wearer has on the target, up to 5. The main
scan knows when it stands and not how many such effects its wearer has there, so this second pass over the logs that have it
lists, per monster and caster, the spans of Z'en and the spans of that caster's damage-over-time effects on the same monster.

An effect counts as one when its ability id also ticks (DOT_TICK) anywhere in the 406 logs, which is the app's rule too
(src/effect_rules.py). Monsters are numbered as scan.py numbers them. Reads the raw logs only.
Output data/_zen_spans.pkl: rows (log index, monster, caster slot, ability id, start ms, end ms). A caster is a number, not a name.
Usage: zen_scan.py [workers]"""
import csv, io, json, os, pickle, sys
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
from local_inputs import splits  # noqa: E402
ZEN = 126597
DEATHS = {b"DIED", b"DIED_XP", b"KILLING_BLOW"}

def work(a):
    li, path, ticks = a
    units = {}; n_mon = 0; op = {}; out = []          # op: target uid -> {(aid, caster uid): start}
    owner = {}                                        # player uid -> kept as is
    sess = -1
    def close(uid, ms):
        for (aid, c), t0 in op.pop(uid, {}).items():
            out.append((li, units[uid], c + 10**6 * sess, aid, t0, ms))
    with open(path, "rb") as fh:
        last = 0
        for raw in fh:
            p = raw.split(b",", 20)
            if len(p) < 2: continue
            typ = p[1].rstrip()
            if typ == b"EFFECT_CHANGED":
                if len(p) < 17: continue
                aid = int(p[5])
                if aid != ZEN and aid not in ticks: continue
                tgt = p[16].rstrip()
                if tgt == b"*" or tgt not in units: continue
                ms = last = int(p[0]); k = (aid, int(p[6])); d = op.setdefault(tgt, {})
                if p[2] == b"FADED":
                    if k in d: out.append((li, units[tgt], k[1] + 10**6 * sess, aid, d.pop(k), ms))
                elif k not in d: d[k] = ms
            elif typ == b"COMBAT_EVENT":
                if p[2] in DEATHS:
                    q = raw.rstrip().split(b","); dead = q[19] if len(q) > 19 and q[19] != b"*" else q[9]
                    if dead in units: close(dead, int(p[0]))
            elif typ == b"UNIT_ADDED":
                row = next(csv.reader(io.StringIO(raw.decode("utf-8", "replace")))); uid = row[2].encode()
                if uid in units: close(uid, int(row[0]))
                units.pop(uid, None)
                if row[3] != "PLAYER": units[uid] = n_mon; n_mon += 1
            elif typ == b"UNIT_REMOVED":
                uid = p[2].strip()
                if uid in units: close(uid, int(p[0])); units.pop(uid)
            elif typ == b"ZONE_CHANGED":
                for uid in list(units): close(uid, int(p[0]))
                units.clear()
            elif typ == b"BEGIN_LOG":
                for uid in list(units): close(uid, last)
                units.clear(); op.clear(); sess += 1
    zen = {(m, c) for _, m, c, aid, _, _ in out if aid == ZEN}
    return [r for r in out if (r[1], r[2]) in zen]

if __name__ == "__main__":
    from load import load
    hits, fights, logs, players = load()
    ticks = frozenset(int(x) for x in np.unique(hits["aid"][(hits["kind"] == 2) | (hits["kind"] == 3)]))
    jobs, logs_folder = [], splits()
    for li, b in enumerate(logs):
        with open(os.path.join(DATA, b + ".json"), encoding="utf-8") as fh:
            if "Touch of Z'en" in json.load(fh)["effect_ids"]: jobs.append((li, f"{logs_folder}/{b}.log", ticks))
    print(len(ticks), "ticking ids;", len(jobs), "logs")
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 8) as pool: res = [r for part in pool.imap_unordered(work, jobs) for r in part]
    with open(os.path.join(DATA, "_zen_spans.pkl"), "wb") as fh: pickle.dump(res, fh)
    print(len(res), "spans;", sum(r[3] == ZEN for r in res), "of Z'en")
