"""How does the game write the copies of one effect id on one unit?

A copy is (unit, id, caster): GAINED opens it, FADED closes it. Two questions
the lines of a log can answer, per followed id:

1. An UPDATED that names a caster with no open copy, while another caster's
   copy of the id stands: is that a new copy (it will get its own FADED), or
   only a note on the standing one (it never will)? Counted: such UPDATEDs
   ('upd new'), and how many of the copies they would open are later closed
   by a FADED of that caster ('closed'), are still open when the unit goes or
   the log ends ('never'), or are open when the unit dies ('at death').
2. A GAINED by a second caster while the first caster's copy stands ('gain
   2nd'), and a FADED while another caster's copy stands ('fade, others'):
   true copies per caster.

Also: copies of the id still open at a player's death that get no FADED in the
second after it ('kept through death'), against those that do ('faded at
death').

Usage: keymodel_probe.py <log> [min lines]"""
import collections
import csv
import io
import sys

sys.path.insert(0, ".")
from watch import ALIASES, ONLY_IDS, SRC_BITS, TGT_BITS  # noqa: E402

path = sys.argv[1]
min_lines = int(sys.argv[2]) if len(sys.argv) > 2 else 200
names = {}
kinds = {}
st = collections.defaultdict(collections.Counter)
pc = {}          # (unit, id) -> {caster: opened by an 'upd new' line?}
dead = {}        # unit -> (ms, {(id, caster)}) copies open at a player's death


def settle(unit, now):
    rec = dead.get(unit)
    if rec is not None and now > rec[0] + 1000:
        for aid, c in rec[1]:
            st[aid]["kept through death"] += 1
        del dead[unit]


def end_unit(unit):
    for (u, aid) in [k for k in pc if k[0] == unit]:
        for c, by_upd in pc.pop((u, aid)).items():
            if by_upd:
                st[aid]["never"] += 1
    dead.pop(unit, None)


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
            if nm in SRC_BITS or nm in TGT_BITS:
                only = ONLY_IDS.get(nm)
                if only is None or aid in only:
                    names[aid] = nm
        elif t == b"UNIT_ADDED":
            end_unit(p[2])
            kinds[p[2]] = p[3]
        elif t == b"EFFECT_CHANGED":
            aid = p[5]
            if aid not in names:
                continue
            tgt = p[16] if p[16] != b"*" else p[6]
            ms = int(p[0])
            if dead:
                settle(tgt, ms)
            k = (tgt, aid)
            c = p[6]
            s = st[aid]
            s[p[2].decode()] += 1
            s["ct0"] += p[4] == b"0"
            cs = pc.get(k)
            if p[2] == b"FADED":
                if cs and c in cs:
                    if cs.pop(c):
                        s["closed"] += 1
                    if cs:
                        s["fade, others"] += 1
                    rec = dead.get(tgt)
                    if rec is not None and (aid, c) in rec[1]:
                        rec[1].discard((aid, c))
                        s["faded at death"] += 1
                else:
                    s["orphan"] += 1
            else:
                if cs is None:
                    cs = pc[k] = {}
                if c not in cs:
                    if cs and p[2] == b"UPDATED":
                        s["upd new"] += 1
                        cs[c] = True
                    else:
                        if cs:
                            s["gain 2nd"] += 1
                        cs[c] = False
        elif t == b"UNIT_REMOVED":
            end_unit(p[2])
        elif t == b"COMBAT_EVENT" and p[2] == b"DIED":
            unit = p[19] if len(p) > 19 and p[19] != b"*" else p[9]
            if kinds.get(unit) == b"PLAYER":
                open_ = set()
                for (u, aid), cs in pc.items():
                    if u == unit:
                        for c, by_upd in cs.items():
                            open_.add((aid, c))
                            if by_upd:
                                st[aid]["at death"] += 1
                dead[unit] = (int(p[0]), open_)
for unit in {k[0] for k in pc}:
    end_unit(unit)
cols = ["upd new", "closed", "never", "at death", "gain 2nd", "fade, others", "orphan", "faded at death", "kept through death"]
print(f"{'name':24s} {'id':>7s} {'gained':>7s} {'updated':>7s} {'faded':>7s} {'ct0':>5s} | " + " ".join(f"{c:>9s}" for c in
      ["upd new", "closed", "never", "at death", "gain 2nd", "fade,oth", "orphan", "fade@dth", "kept@dth"]))
tot = collections.Counter()
for aid, s in sorted(st.items(), key=lambda kv: (names[kv[0]], kv[0])):
    n = s["GAINED"] + s["UPDATED"] + s["FADED"]
    for c in cols:
        tot[c] += s[c]
    if n < min_lines:
        continue
    print(f"{names[aid][:24]:24s} {aid.decode():>7s} {s['GAINED']:7d} {s['UPDATED']:7d} {s['FADED']:7d} {s['ct0'] / n:5.2f} | "
          + " ".join(f"{s[c]:9d}" for c in cols))
print(f"{'all followed ids':24s} {'':>7s} {'':>7s} {'':>7s} {'':>7s} {'':>5s} | " + " ".join(f"{tot[c]:9d}" for c in cols))
