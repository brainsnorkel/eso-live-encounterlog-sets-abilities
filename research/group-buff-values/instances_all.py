"""How much standing time does a tracker lose when it follows an effect by
(unit, ability id) and not by (unit, ability id, caster)?

The game can hold two casters' copies of one ability id on a unit. A tracker
keyed by ability id alone (the app's EffectTracker, and this survey's first
scanner) closes the effect at the first copy's FADED although the second
copy still stands. For every followed ability id this counts, in combat only:

  standing   time the id-keyed tracker has the effect open
  lost       time between an id-keyed close and the moment the effect really
             ended or the tracker opened it again, while a copy still stood
             (each stretch capped at 60 s, so a copy whose FADED the log never
             wrote cannot inflate it)

A copy on a player that a later line shows to have outlasted their death stands on through it (outlast.py, since version 0.8).
An effect that only a PLAYER_INFO names has no known caster, so this count leaves it out.

Usage: instances_all.py [workers]"""
import collections
import glob
import hashlib
import json
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from local_inputs import splits  # noqa: E402

CAP = 60000


def scan(path):
    from outlast import outlasting
    from watch import ONLY_IDS, SRC_BITS, TGT_BITS
    wanted = set(SRC_BITS) | set(TGT_BITS)
    kept = outlasting(path, lambda aid, name: name in SRC_BITS and aid in ONLY_IDS.get(name, {aid}))
    session = -1
    names = {}                       # ability id -> effect name
    state = {}                       # (unit, id) -> [copies {caster: ms}, app_open ms or None, lost_from ms or None]
    by_unit = collections.defaultdict(set)
    stand = collections.Counter()    # name -> ms the id-keyed tracker had it open, in combat
    lost = collections.Counter()
    events = collections.Counter()   # name -> FADED lines
    early = collections.Counter()    # name -> FADED lines that closed the tracker while a copy stood
    combat = []                      # [start, end]
    in_combat = False
    zone = ""
    diff = ""
    trial_vet = False
    last_ms = 0

    def overlap(a, b):
        """ms of [a, b] inside combat windows (the open one included)."""
        t = 0
        for s, e in reversed(combat):
            if e < a:
                break
            lo, hi = max(a, s), min(b, e)
            if hi > lo:
                t += hi - lo
        if in_combat and cstart is not None:
            lo, hi = max(a, cstart), b
            if hi > lo:
                t += hi - lo
        return t

    cstart = None

    def close_unit(uid, ms, stay=()):
        """Everything on the unit ends, but for the copies in *stay* (b"ability@caster")."""
        for key in by_unit.pop(uid, ()):
            st = state.get(key)
            if st is None:
                continue
            on = {c: t for c, t in st[0].items() if key[1] + b"@" + c in stay}
            if on:
                st[0] = on
                by_unit[uid].add(key)
                continue
            del state[key]
            nm = names[key[1]]
            if st[1] is not None:
                stand[nm] += overlap(st[1], ms)
            if st[2] is not None:
                lost[nm] += overlap(st[2], min(ms, st[2] + CAP))

    with open(path, "rb") as f:
        for raw in f:
            c1 = raw.find(b",")
            c2 = raw.find(b",", c1 + 1)
            typ = raw[c1 + 1:c2] if c2 > 0 else raw[c1 + 1:].rstrip()
            if typ == b"EFFECT_CHANGED":
                p = raw.split(b",", 17)
                if len(p) < 17:
                    continue
                aid = p[5]
                nm = names.get(aid)
                if nm is None:
                    continue
                ms = int(p[0])
                last_ms = ms
                tgt = p[16].rstrip()
                if tgt == b"*":
                    tgt = p[6]
                key = (tgt, aid)
                st = state.get(key)
                if st is None:
                    st = state[key] = [{}, None, None]
                    by_unit[tgt].add(key)
                caster = p[6]
                if p[2] == b"FADED":
                    events[nm] += 1
                    st[0].pop(caster, None)
                    if st[1] is not None:
                        stand[nm] += overlap(st[1], ms)
                        st[1] = None
                        if st[0]:
                            early[nm] += 1
                            st[2] = ms
                    if not st[0] and st[2] is not None:
                        lost[nm] += overlap(st[2], min(ms, st[2] + CAP))
                        st[2] = None
                else:
                    st[0].setdefault(caster, ms)
                    if st[2] is not None:
                        lost[nm] += overlap(st[2], min(ms, st[2] + CAP))
                        st[2] = None
                    if st[1] is None:
                        st[1] = ms
            elif typ == b"ABILITY_INFO":
                p = raw.split(b",", 4)
                nm = p[3].strip(b'"').decode("utf-8", "replace")
                if nm in wanted:
                    only = ONLY_IDS.get(nm)
                    if only is None or p[2] in only:
                        names[p[2]] = nm
            elif typ == b"BEGIN_COMBAT":
                in_combat = True
                cstart = int(raw[:c1])
            elif typ == b"END_COMBAT":
                if in_combat and cstart is not None:
                    combat.append((cstart, int(raw[:c1])))
                in_combat = False
                cstart = None
            elif typ == b"UNIT_REMOVED":
                close_unit(raw[c2 + 1:].rstrip(), int(raw[:c1]))
            elif typ == b"COMBAT_EVENT":
                c3 = raw.find(b",", c2 + 1)
                if raw[c2 + 1:c3] in (b"DIED", b"DIED_XP", b"KILLING_BLOW"):
                    p = raw.rstrip().split(b",")
                    dead = p[19] if len(p) > 19 and p[19] != b"*" else p[9]
                    close_unit(dead, int(p[0]), kept.get((session, dead, int(p[0])), ()))
            elif typ == b"ZONE_CHANGED":
                ms = int(raw[:c1])
                for uid in list(by_unit):
                    close_unit(uid, ms)
                p = raw.rstrip().split(b",")
                zone = p[3].strip(b'"').decode("utf-8", "replace") if len(p) > 3 else ""
                diff = p[4].decode() if len(p) > 4 else ""
            elif typ == b"BEGIN_LOG":
                for uid in list(by_unit):
                    close_unit(uid, last_ms)
                session += 1
    for uid in list(by_unit):
        close_unit(uid, last_ms)
    return {"zone": zone, "difficulty": diff, "stand": dict(stand), "lost": dict(lost),
            "faded": dict(events), "early": dict(early)}


if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    paths = sorted(glob.glob(splits() + "/*.log"))
    # the corpus of the paper: only the logs the scan read (data/_scanned.json), not splits made since
    import json as _json
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "_scanned.json"), encoding="utf-8") as _fh:
        _keep = set(_json.load(_fh)["logs"])
    paths = [p for p in paths if os.path.basename(p) in _keep]
    seen, unique = set(), []
    for p in paths:
        with open(p, "rb") as fh:
            digest = hashlib.sha1(fh.read(262144)).hexdigest()
        if digest not in seen:
            seen.add(digest)
            unique.append(p)
    unique.sort(key=os.path.getsize, reverse=True)
    tot = {k: collections.Counter() for k in ("stand", "lost", "faded", "early")}
    logs_with = collections.Counter()
    with Pool(workers) as pool:
        for res in pool.imap_unordered(scan, unique):
            for k in tot:
                tot[k].update(res[k])
            for nm, v in res["early"].items():
                if v:
                    logs_with[nm] += 1
    with open(os.path.join(HERE, "out", "instances_all.json"), "w", encoding="utf-8") as fh:
        json.dump({k: dict(v) for k, v in tot.items()}, fh)
    print(len(unique), "logs")
    print("effect                    FADED lines   closed early   share    standing h   lost h   lost share   logs with any")
    for nm, n in sorted(tot["faded"].items(), key=lambda kv: -tot["lost"].get(kv[0], 0)):
        e = tot["early"].get(nm, 0)
        s, l_ = tot["stand"].get(nm, 0) / 3.6e6, tot["lost"].get(nm, 0) / 3.6e6
        if e == 0:
            continue
        print(f"{nm:24s} {n:11d}   {e:10d}   {e / n:6.2%}   {s:9.1f}   {l_:7.2f}   {l_ / (s + l_) if s + l_ else 0:8.2%}   {logs_with[nm]:6d}")
