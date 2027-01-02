"""Do the app's default rules list every id their effect is written under?

For each default rule (src/effect_rules.py: UPTIME_LINE_RULES and the boss
debuffs) this counts, in combat only, per unit: the time any copy of any
ability id of the effect's name stood on the unit ('by name'), and the time a
copy of one of the rule's own ids stood ('by the rule'). A buff is counted on
players, a debuff on monsters. Copies are per (unit, id, caster), closed by
their own FADED, the unit's death or removal, or a zone change. Since version 0.8 a copy on a player that a later line shows to
have outlasted their death stands on through it (outlast.py), and a name that is also a wearer's passive counts by the buff's
own ids (watch.ONLY_IDS).

Usage: rule_cover.py [workers]"""
import collections
import glob
import hashlib
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from local_inputs import splits  # noqa: E402
from outlast import outlasting  # noqa: E402
from watch import ONLY_IDS  # noqa: E402

RULES = {   # effect name -> (the rule's ids, on players?)
    "Major Courage": ({b"109966"}, True),
    "Major Force": ({b"61747"}, True),
    "Major Slayer": ({b"93109"}, True),
    "Powerful Assault": ({b"61771"}, True),
    "Lucent Echoes": ({b"220015"}, True),
    "Pearlescent Ward": ({b"172621"}, True),
    "Major Breach": ({b"61743", b"117818", b"62775", b"40254", b"48946", b"62485", b"36980", b"53881", b"62787", b"120010"}, False),
    "Minor Brittle": ({b"145975"}, False),
    "Major Brittle": ({b"263825"}, False),
    "Roar of Alkosh": ({b"76667"}, False),
    "Touch of Z'en": ({b"126597"}, False),
}
# not in the defaults today; what one generic id would see
CANDIDATES = {
    "Minor Breach": ({b"61742"}, False),
    "Major Vulnerability": ({b"106754"}, False),
    "Minor Vulnerability": ({b"79717"}, False),
    "Minor Courage": ({b"147417"}, True),
    "Major Berserk": ({b"61745"}, True),
    "Minor Berserk": ({b"61744"}, True),
    "Major Brutality": ({b"61665"}, True),
    "Major Sorcery": ({b"61687"}, True),
    "Minor Brutality": ({b"61662"}, True),
    "Minor Sorcery": ({b"61685"}, True),
    "Minor Savagery": ({b"61666"}, True),
    "Minor Prophecy": ({b"61691"}, True),
}
ALL = {**RULES, **CANDIDATES}
ALIASES = {b"120015", b"120008", b"177885", b"120013", b"177886"}      # the caster-less family: not the effect its name says


def counts(aid, name):
    return name in ALL and aid not in ALIASES and aid in ONLY_IDS.get(name, {aid})


def scan(path):
    kept = outlasting(path, lambda aid, name: counts(aid, name) and ALL[name][1])
    session = -1
    names = {}                       # ability id -> effect name
    kinds = {}                       # unit -> b"PLAYER" / b"MONSTER"
    copies = collections.defaultdict(set)     # (unit, name) -> {(id, caster)}
    rcopies = collections.defaultdict(set)    # the same, the rule's ids only
    open_any, open_rule = {}, {}     # (unit, name) -> ms opened
    by_unit = collections.defaultdict(set)
    t_any, t_rule = collections.Counter(), collections.Counter()
    by_id = collections.Counter()    # (name, id) -> GAINED lines on a unit of the right kind
    combat = []
    cstart = None
    last_ms = 0

    def overlap(a, b):
        t = 0
        for s, e in reversed(combat):
            if e < a:
                break
            lo, hi = max(a, s), min(b, e)
            if hi > lo:
                t += hi - lo
        if cstart is not None:
            lo = max(a, cstart)
            if b > lo:
                t += b - lo
        return t

    def close_unit(uid, ms, stay=()):
        """Everything on the unit ends, but for the copies in *stay* (b"ability@caster")."""
        for key in by_unit.pop(uid, ()):
            for held, opened, total in ((copies, open_any, t_any), (rcopies, open_rule, t_rule)):
                on = {c for c in held.pop(key, ()) if b"@".join(c) in stay}
                if on:
                    held[key] = on
                    by_unit[uid].add(key)
                elif key in opened:
                    total[key[1]] += overlap(opened.pop(key), ms)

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
                ids, on_players = ALL[nm]
                if (kinds.get(tgt) == b"PLAYER") != on_players:
                    continue
                key = (tgt, nm)
                c = (aid, p[6])
                if p[2] == b"FADED":
                    s = copies.get(key)
                    if s and c in s:
                        s.discard(c)
                        if not s and key in open_any:
                            t_any[nm] += overlap(open_any.pop(key), ms)
                    s = rcopies.get(key)
                    if s and c in s:
                        s.discard(c)
                        if not s and key in open_rule:
                            t_rule[nm] += overlap(open_rule.pop(key), ms)
                else:
                    if p[2] == b"GAINED":
                        by_id[(nm, aid)] += 1
                    by_unit[tgt].add(key)
                    copies[key].add(c)
                    open_any.setdefault(key, ms)
                    if aid in ids:
                        rcopies[key].add(c)
                        open_rule.setdefault(key, ms)
            elif typ == b"ABILITY_INFO":
                p = raw.split(b",", 4)
                nm = p[3].strip(b'"').decode("utf-8", "replace")
                if counts(p[2], nm):
                    names[p[2]] = nm
            elif typ == b"UNIT_ADDED":
                p = raw.split(b",", 5)
                close_unit(p[2], int(p[0]))
                kinds[p[2]] = p[3]
            elif typ == b"BEGIN_COMBAT":
                cstart = int(raw[:c1])
            elif typ == b"END_COMBAT":
                if cstart is not None:
                    combat.append((cstart, int(raw[:c1])))
                cstart = None
            elif typ == b"UNIT_REMOVED":
                close_unit(raw[c2 + 1:].rstrip(), int(raw[:c1]))
            elif typ == b"COMBAT_EVENT":
                c3 = raw.find(b",", c2 + 1)
                if raw[c2 + 1:c3] in (b"DIED", b"DIED_XP", b"KILLING_BLOW"):
                    p = raw.rstrip().split(b",")
                    dead = p[19] if len(p) > 19 and p[19] != b"*" else p[9]
                    close_unit(dead, int(p[0]), kept.get((session, dead, int(p[0])), ()))
            elif typ in (b"ZONE_CHANGED", b"BEGIN_LOG"):
                for uid in list(by_unit):
                    close_unit(uid, last_ms)
                session += typ == b"BEGIN_LOG"
    for uid in list(by_unit):
        close_unit(uid, last_ms)
    return dict(t_any), dict(t_rule), {f"{k[0]}|{k[1].decode()}": v for k, v in by_id.items()}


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
    ta, tr, ids = collections.Counter(), collections.Counter(), collections.Counter()
    worst = collections.defaultdict(list)
    with Pool(workers) as pool:
        for a, r, i in pool.imap_unordered(scan, unique):
            ta.update(a)
            tr.update(r)
            ids.update(i)
            for nm, v in a.items():
                if v > 600000:
                    worst[nm].append(r.get(nm, 0) / v)
    print(len(unique), "logs; in combat only; a buff on players, a debuff on monsters\n")
    for title, table in (("the default rules", RULES), ("one generic id for effects with no default rule", CANDIDATES)):
        print(f"== {title} ==")
        print(f"{'effect':20s} {'hours by name':>13s} {'by the rule':>11s} {'seen':>7s}   {'logs with 10 min+':>17s} {'rule sees under 90%':>19s}   ids of the name not in the rule (GAINED lines)")
        for nm, (rule_ids, _) in table.items():
            a, r = ta.get(nm, 0) / 3.6e6, tr.get(nm, 0) / 3.6e6
            w = worst.get(nm, [])
            other = sorted(((v, k.split("|")[1]) for k, v in ids.items() if k.split("|")[0] == nm and k.split("|")[1].encode() not in rule_ids), reverse=True)[:5]
            print(f"{nm:20s} {a:13.1f} {r:11.1f} {r / a if a else 0:7.1%}   {len(w):17d} {sum(1 for x in w if x < 0.9):19d}   "
                  + ", ".join(f"{i} ({v:,})" for v, i in other))
        print()
