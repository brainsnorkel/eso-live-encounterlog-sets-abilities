"""Does the game keep one effect per (target, ability id), or one per caster?
Replays the EFFECT_CHANGED lines of chosen ability ids in one log and counts
how often a second caster's GAINED arrives while another caster's stands, and
whether FADED lines name the caster whose instance ended.
Usage: instances.py <log> <ability id> [...]"""
import collections
import sys

path = sys.argv[1]
want = {a.encode() for a in sys.argv[2:]}
open_ = {a: {} for a in want}       # aid -> {(target): {source: ms}}
stats = {a: collections.Counter() for a in want}
with open(path, "rb") as f:
    for raw in f:
        c1 = raw.find(b",")
        if raw[c1 + 1:c1 + 15] != b"EFFECT_CHANGED":
            continue
        p = raw.split(b",", 17)
        aid = p[5]
        if aid not in want:
            continue
        tgt = p[16].rstrip()
        if tgt == b"*":
            tgt = p[6]
        src = p[6]
        st = stats[aid]
        d = open_[aid].setdefault(tgt, {})
        kind = p[2]
        st[kind.decode()] += 1
        if kind == b"GAINED":
            if d and src not in d:
                st["GAINED while another caster's stands"] += 1
            elif src in d:
                st["GAINED again by the same caster, no FADED between"] += 1
            d[src] = int(p[0])
        elif kind == b"UPDATED":
            if src not in d:
                st["UPDATED by a caster with none open" + (" (others open)" if d else " (none open)")] += 1
                d[src] = int(p[0])
        elif kind == b"FADED":
            if src in d:
                del d[src]
                if d:
                    st["FADED of one caster's while another's stands"] += 1
            elif d:
                st["FADED names a caster with none open (others open)"] += 1
            else:
                st["FADED with none open"] += 1
for a in want:
    print(a.decode(), dict(stats[a]))
