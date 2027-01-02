"""Hits monsters land on players, with the effects standing on the player hit
and on the monster at that instant. For checking the mitigation formula with
pairs of hits, the method of the buff paper (#335) turned round.

scan(path) -> (hits array, meta dict). Nothing personal is kept: a player is
a per-log index with a class id; names and handles are never read into the
output.

Effect state follows the paper's scanner (scan.py): one copy per (unit,
ability id, caster), GAINED/UPDATED opens, FADED closes the caster's copy, a
unit's death or removal and a new BEGIN_LOG close everything. When the
caster's own unit has gone first, its FADED names caster 0 and closes the
copies of that ability whose caster is no longer there (scan.py's rule since
version 0.6 of the paper; before it those copies were left standing). A followed
name stands while any copy of any id with that name stands. Each standing
change of a followed name on a unit is a flip; the time of every flip is kept
so pairs can stay clear of the instant of a change (refreshes are written as
FADED then GAINED a millisecond or two later).
"""
import csv
import io
import os
import sys

import numpy as np

# On the player hit. Real: the mitigation formula could read them.
TGT_REAL = ["Major Protection", "Minor Protection", "Major Resolve", "Minor Resolve",
            "Major Evasion", "Minor Evasion", "Major Vulnerability", "Minor Vulnerability",
            "Major Brittle", "Minor Brittle", "Major Breach", "Minor Breach"]
# On the player hit. Placebos: they change the player's own damage or speed, not what they take.
TGT_PLACEBO = ["Major Courage", "Major Brutality", "Major Sorcery", "Minor Berserk",
               "Major Expedition", "Minor Expedition", "Major Heroism", "Minor Heroism",
               "Major Force", "Minor Force", "Minor Savagery", "Minor Prophecy"]
# On the attacking monster.
SRC_REAL = ["Major Maim", "Minor Maim", "Major Cowardice", "Minor Cowardice"]
SRC_PLACEBO = ["Major Breach", "Minor Breach", "Crusher", "Major Vulnerability", "Minor Vulnerability",
               "Minor Brittle", "Off Balance", "Touch of Z'en", "Minor Magickasteal", "Minor Lifesteal"]

TGT_NAMES = TGT_REAL + TGT_PLACEBO
SRC_NAMES = SRC_REAL + SRC_PLACEBO
TGT_BIT = {n: i for i, n in enumerate(TGT_NAMES)}
SRC_BIT = {n: i for i, n in enumerate(SRC_NAMES)}

KIND = {b"DAMAGE": 0, b"CRITICAL_DAMAGE": 1, b"DOT_TICK": 2, b"DOT_TICK_CRITICAL": 3, b"BLOCKED_DAMAGE": 4}
DTYPES = [b"PHYSICAL", b"MAGIC", b"FIRE", b"COLD", b"SHOCK", b"POISON", b"DISEASE", b"BLEED",
          b"OBLIVION", b"GENERIC", b"DROWN", b"EARTH", b"NONE"]
DCODE = {d: i for i, d in enumerate(DTYPES)}
DEATHS = {b"DIED", b"DIED_XP", b"KILLING_BLOW"}

HIT_DTYPE = np.dtype([("t", "i8"), ("src", "i4"), ("aid", "i4"), ("tgt", "i4"), ("kind", "u1"),
                      ("dt", "u1"), ("val", "i4"), ("tmask", "u4"), ("smask", "u4"),
                      ("thmax", "i4"), ("boss", "u1"), ("cast", "i8"), ("sh", "u1")])
SESSION = 10 ** 10   # added to the time per BEGIN_LOG, so times never repeat within a file


def _quoted(line):
    return next(csv.reader(io.StringIO(line.decode("utf-8", "replace"))))


def scan(path):
    names = {}            # ability id -> name
    tgt_bit_of = {}       # ability id -> bit on a player (or None)
    src_bit_of = {}       # ability id -> bit on a monster
    units = {}            # unit key -> (kind, class, boss, hostile)
    copies = {}           # unit key -> {bit name side: set of (aid, caster)}
    live = set()          # unit keys added and not yet removed
    mask = {}             # unit key -> current standing mask (players: tgt bits, monsters: src bits)
    flips = {}            # unit key -> list of flip times
    hits = []
    session = -1
    players = {}          # unit key -> per-log index
    pclass = []
    pending = {}          # (castTrackId, source, target, ms) -> damage a shield absorbed

    def key(uid):
        return session * 100000 + int(uid)

    def recompute(k, side_bits):
        m = 0
        for b, s in copies.get(k, {}).items():
            if s:
                m |= 1 << b
        old = mask.get(k, 0)
        if m != old:
            mask[k] = m
            flips.setdefault(k, []).append(now)

    def close_all(k):
        if copies.get(k):
            copies[k] = {}
            if mask.get(k, 0):
                mask[k] = 0
                flips.setdefault(k, []).append(now)

    now = 0
    with open(path, "rb") as fh:
        for line in fh:
            head = line[:40]
            if b",COMBAT_EVENT," in head:
                f = line.rstrip(b"\r\n").split(b",")
                res = f[2]
                ms = int(f[0])
                now = session * SESSION + ms
                if res == b"DAMAGE_SHIELDED":
                    if len(f) >= 29 and f[19] != b"*":
                        kk = (f[7], f[9], f[19], ms)
                        pending[kk] = pending.get(kk, 0) + int(f[5])
                    continue
                if res in DEATHS:
                    tid = f[9] if len(f) <= 19 or f[19] == b"*" else f[19]
                    close_all(key(tid))
                    continue
                kind = KIND.get(res)
                if kind is None:
                    continue
                if len(f) < 29 or f[19] == b"*":
                    continue
                sk, tk = key(f[9]), key(f[19])
                su, tu = units.get(sk), units.get(tk)
                if su is None or tu is None or su[0] != "M" or not su[3] or tu[0] != "P":
                    continue
                if int(f[6]) != 0:      # overflow: the killing hit
                    continue
                absorbed = pending.pop((f[7], f[9], f[19], ms), 0) if pending else 0
                val = int(f[5]) + absorbed     # a shield takes its part after mitigation
                if val <= 0:
                    continue
                hp = f[20].split(b"/")
                if tk not in players:
                    players[tk] = len(pclass)
                    pclass.append(tu[1])
                hits.append((now, sk % 100000 + 100000 * max(session, 0), int(f[8]), players[tk], kind,
                             DCODE.get(f[3], 12), val, mask.get(tk, 0), mask.get(sk, 0),
                             int(hp[1]) if len(hp) == 2 else 0, 1 if su[2] else 0, int(f[7]),
                             1 if absorbed else 0))
                if len(pending) > 64:
                    pending.clear()
            elif b",EFFECT_CHANGED," in head:
                f = line.rstrip(b"\r\n").split(b",")
                aid = int(f[5])
                ms = int(f[0])
                now = session * SESSION + ms
                tb = tgt_bit_of.get(aid)
                sb = src_bit_of.get(aid)
                if tb is None and sb is None:
                    continue
                caster = int(f[6])
                tid = f[6] if len(f) <= 16 or f[16] == b"*" else f[16]
                k = key(tid)
                u = units.get(k)
                if u is None:
                    continue
                if u[0] == "P":
                    b = tb
                elif u[0] == "M":
                    b = sb
                else:
                    continue
                if b is None:
                    continue
                c = copies.setdefault(k, {}).setdefault(b, set())
                if f[2] in (b"GAINED", b"UPDATED"):
                    c.add((aid, caster))
                elif f[2] == b"FADED":
                    if (aid, caster) in c:
                        c.discard((aid, caster))
                    elif caster == 0:      # the caster's unit has already gone
                        c.difference_update([x for x in c if x[0] == aid and key(x[1]) not in live])
                recompute(k, None)
            elif b",ABILITY_INFO," in head:
                q = _quoted(line)
                aid, nm = int(q[2]), q[3]
                names[aid] = nm
                tgt_bit_of[aid] = TGT_BIT.get(nm)
                src_bit_of[aid] = SRC_BIT.get(nm)
            elif b",UNIT_ADDED," in head:
                q = _quoted(line)
                k = key(q[2])
                if q[3] == "PLAYER":
                    units[k] = ("P", int(q[8]), False, False)
                elif q[3] == "MONSTER":
                    hostile = q[16] == "HOSTILE" and q[15] == "0"
                    units[k] = ("M", 0, q[7] == "T", hostile)
                else:
                    units[k] = ("O", 0, False, False)
                live.add(k)
                copies.pop(k, None)
                mask.pop(k, None)
            elif b",UNIT_REMOVED," in head:
                f = line.rstrip(b"\r\n").split(b",")
                k = key(f[2])
                now = session * SESSION + int(f[0])
                live.discard(k)
                close_all(k)
            elif b",BEGIN_LOG," in head:
                session += 1
                units.clear(); copies.clear(); mask.clear(); live.clear()
    h = np.array(hits, dtype=HIT_DTYPE)
    # nearest flip, either way, of a followed effect on the player hit and on the monster
    fl_keys = {}
    return h, flips, players, pclass


def nearest_flip(h, flips, players):
    """Milliseconds from each hit to the nearest flip on its player and on its monster."""
    inv = {}
    for k, idx in players.items():
        inv[idx] = k
    dt_t = np.full(len(h), 10 ** 9, dtype=np.int64)
    dt_s = np.full(len(h), 10 ** 9, dtype=np.int64)
    by_t = {}
    for i, p in enumerate(h["tgt"]):
        by_t.setdefault(int(p), []).append(i)
    for p, idx in by_t.items():
        fl = np.array(sorted(flips.get(inv[p], [])), dtype=np.int64)
        if not len(fl):
            continue
        idx = np.array(idx)
        t = h["t"][idx]
        j = np.searchsorted(fl, t)
        before = np.where(j > 0, t - fl[np.maximum(j - 1, 0)], 10 ** 9)
        after = np.where(j < len(fl), fl[np.minimum(j, len(fl) - 1)] - t, 10 ** 9)
        dt_t[idx] = np.minimum(before, after)
    by_s = {}
    for i, s in enumerate(h["src"]):
        by_s.setdefault(int(s), []).append(i)
    for s, idx in by_s.items():
        sess, uid = divmod(s, 100000)
        fl = np.array(sorted(flips.get(sess * 100000 + uid, [])), dtype=np.int64)
        if not len(fl):
            continue
        idx = np.array(idx)
        t = h["t"][idx]
        j = np.searchsorted(fl, t)
        before = np.where(j > 0, t - fl[np.maximum(j - 1, 0)], 10 ** 9)
        after = np.where(j < len(fl), fl[np.minimum(j, len(fl) - 1)] - t, 10 ** 9)
        dt_s[idx] = np.minimum(before, after)
    return dt_t, dt_s


def work(args):
    path, out = args
    base = os.path.splitext(os.path.basename(path))[0]
    try:
        h, flips, players, pclass = scan(path)
        dt_t, dt_s = nearest_flip(h, flips, players)
    except Exception as exc:
        return base, -1, repr(exc)
    np.savez_compressed(os.path.join(out, base + ".npz"), hits=h, dt_t=dt_t, dt_s=dt_s,
                        pclass=np.array(pclass, dtype=np.int32))
    return base, len(h), ""


if __name__ == "__main__":
    import glob
    import hashlib
    import time
    from multiprocessing import Pool
    out = sys.argv[1]
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 16
    os.makedirs(out, exist_ok=True)
    # the guide's own 409 logs, whatever has been added to the folder since
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "inc_logs.txt"), encoding="utf-8") as fh:
        keep = set(fh.read().splitlines())
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from local_inputs import splits
    paths = sorted(p for p in glob.glob(splits() + "/*.log")
                   if os.path.splitext(os.path.basename(p))[0] in keep)
    seen, unique = set(), []
    for p in paths:
        with open(p, "rb") as fh:
            d = hashlib.sha1(fh.read(262144)).hexdigest()
        if d not in seen:
            seen.add(d)
            unique.append(p)
    unique.sort(key=os.path.getsize, reverse=True)
    print(len(paths), "logs,", len(unique), "unique", flush=True)
    t0 = time.time()
    n = 0
    with Pool(workers) as pool:
        for i, (base, k, err) in enumerate(pool.imap_unordered(work, [(p, out) for p in unique])):
            if k < 0:
                print("FAILED", i, err[:200], flush=True)
            else:
                n += k
            if (i + 1) % 50 == 0:
                print(i + 1, "done", n, "hits", round(time.time() - t0), "s", flush=True)
    print("finished", n, "hits", round(time.time() - t0), "s")
