"""PROBE: scan.py with a list of the stretches that rest on the rule of outlast.py (meta["doubt"]).
One pass over an encounter log: every damage hit a player (or a player's
pet) lands on a monster, with the damage-relevant effects that stood on the
attacker and on the target at that instant (watch.py), the attacker's
magicka and stamina, the bar they last cast from, and the target's health.

scan_log(path) -> (hits, meta)
  hits: numpy structured array, one row per hit (HIT_DTYPE)
  meta: dict (fights, players, monsters, ability names, effect ids per name,
        healing per fight and player, who applied each followed effect,
        copies per followed id)

Effect state. The game writes one effect per (unit, ability id, caster):
GAINED or UPDATED opens a copy, FADED closes it and names the caster whose
copy ended; a unit's death, removal or (for monsters) a zone change closes
everything. When the caster's own unit has gone first (a summoned glyphic
that runs out, a monster that died), the FADED comes up to a few seconds later
and names caster 0: it closes the copies of that ability whose caster is no
longer there (glyphic_run/probe/fade0_rule.py). Two casters' copies of one ability id can stand on a unit at
once (instances_all.py counts them), so a followed effect, which is a name
(Minor Breach has a dozen ids), stands while any copy of any of its ids
stands.

Refreshes and handovers. A named effect that never leaves the unit is
written as leaving and coming back in the same instant: the same caster
refreshing it (FADED, GAINED of one copy), or another caster or another
source taking it over (FADED of one caster's copies, then, a millisecond or
two later, the hit that carries the next application and the GAINED of the
next caster's copies). On a trial boss Minor Breach is handed over like this
every few hundred milliseconds. So a name that goes and comes back within
GRACE_MS never left: the hits written in between get it back, and no flip is
counted. Those hits are marked ('pat': 1 a real effect on the attacker, 2 a
real one on the target, 4 a placebo, 8 a status effect), so an analysis can
keep them out of its pairs (patched_check.py tests the patch on them;
raw_probe.py prints the lines). keymodel_probe.py checks the copies: an
UPDATED that names a caster with no copy opens one, and nine in ten of those
get their own FADED later.

A death. The game writes the DIED line before the killing hit of the same
millisecond, so a unit's effects are closed at the first line of a later
millisecond, not at the death line. For a player the game writes a FADED at
death for a source's own effect but for few of the generic Major / Minor
copies, and the next line of nearly all of those is a GAINED
(death_next_probe.py): they went without a line, so everything is closed.
The few that outlast a death (a set's permanent Minor Slayer, a potion's
buffs) read as off until their next line.

Whose copy. For an effect on a player, 'pmask' has the bit when a copy the
player cast on themselves stands, 'omask' when a copy from anyone else does
(both can).

The cast. A hit's castTrackId names the BEGIN_CAST of the cast it came from
(cast_probe.py: for a tick, the cast that put the damage over time down).
'cmask' is the attacker's effects at that BEGIN_CAST and 'cdt' the
milliseconds since it (-1: no cast of that player found), so an analysis can
ask whether a tick takes the state of its cast or of its own instant.

Each hit carries the milliseconds since ('sdt', 'tdt') and until ('sdn',
'tdn') the nearest counted flip of a followed real effect on the attacker
and on the target (status effects left out: they flip all the time and
change a hit for few people), and 'pdt', the milliseconds to the nearest
flip, either way, of a placebo on either, so an analysis can leave out hits
that land in the instant of a change.

Nothing here reads a player's name into the output: a player is an index into
meta["players"], which holds a salted hash, the class id, flags and set ids.
A unit that is not a player keeps its name (a boss is known by it), unless the
name holds an at sign: the game writes the owner's handle into a companion's
name, so such a name is replaced by PLAYERS_UNIT (see _unit_name).
"""
import csv
import hashlib
import io
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from local_inputs import salt  # noqa: E402
from outlast import BARE, DEATHS, listed, outlasting  # noqa: E402
from watch import ALIASES, ONLY_IDS, PLACEBO_BASE, REAL_MASK, SRC_BITS, STATUS, TGT_BITS  # noqa: E402

KIND = {b"DAMAGE": 0, b"CRITICAL_DAMAGE": 1, b"DOT_TICK": 2, b"DOT_TICK_CRITICAL": 3,
        b"BLOCKED_DAMAGE": 4, b"DAMAGE_SHIELDED": 5}
HEALS = {b"HEAL", b"CRITICAL_HEAL", b"HOT_TICK", b"HOT_TICK_CRITICAL"}
RESUME_MS = 1000          # END_COMBAT then BEGIN_COMBAT this close: one fight
GRACE_MS = 100            # a name gone and back this fast never left
FAR = 60000
CAST_FAR = 120000         # a cast this long before its hit is not that hit's cast
SESSION_GAP = 10**10      # ms put between the sessions of one file
BIG = 1 << 43
_STATUS_MASK = 0
for _n in STATUS:
    _STATUS_MASK |= 1 << TGT_BITS[_n]
# the bits whose flips count for a hit's distance to the nearest change, by side
PROX_MASK = {1: (1 << PLACEBO_BASE) - 1, 2: ((1 << PLACEBO_BASE) - 1) & ~_STATUS_MASK}
PLACEBO_MASK = ((1 << 64) - 1) & ~REAL_MASK

HIT_DTYPE = np.dtype([
    ("fight", "i4"), ("ms", "i8"), ("src", "i4"), ("pet", "u1"), ("aid", "i4"),
    ("tgt", "i4"), ("boss", "u1"), ("kind", "u1"), ("val", "i4"), ("over", "i4"),
    ("smask", "u8"), ("tmask", "u8"), ("mag", "i4"), ("stam", "i4"),
    ("magc", "i4"), ("stamc", "i4"),
    ("thp", "i8"), ("tmax", "i8"), ("tshield", "i4"), ("dmgtype", "u1"), ("cast", "i8"),
    ("sdt", "u2"), ("tdt", "u2"), ("bar", "u1"), ("sdn", "u2"), ("tdn", "u2"),
    ("pdt", "u2"), ("omask", "u8"), ("pmask", "u8"), ("cmask", "u8"), ("cdt", "i4"), ("pat", "u1"),
])
# row columns the patch writes to
C_SRC, C_TGT, C_SMASK, C_TMASK, C_OMASK, C_PMASK, C_PAT = 2, 5, 10, 11, 27, 28, 31
DMG_TYPE_LIST = [b"PHYSICAL", b"MAGIC", b"FIRE", b"COLD", b"SHOCK", b"POISON", b"DISEASE",
                 b"BLEED", b"OBLIVION", b"GENERIC", b"NONE", b"EARTH", b"DROWN"]
DMG_TYPES = {n: i for i, n in enumerate(DMG_TYPE_LIST)}


def _csv(raw):
    return next(csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))


def _anon(text):
    return hashlib.sha1(salt() + text.encode("utf-8")).hexdigest()[:12]


PLAYERS_UNIT = "(a player's unit)"


def _unit_name(name):
    """The name of a unit that is not a player, unless a handle is written into it.

    A companion is a friendly monster owned by a player, and the game names it
    with its owner's handle. Until 2026-12-07 the scan kept that name: 1,845
    of them in 213 of the per-log files, found by a count of at signs before
    the paper's sentence "the tools write no name anywhere" was relied on.
    Nothing built from the files used those names (load.py reads a fight's
    boss by name, and a companion is never one), and scrub_unit_names.py took
    them out of the files already written.
    """
    return PLAYERS_UNIT if "@" in name else name


def followed(aid, name):
    """(side, bit) of an ability the scan follows, or None."""
    name = ALIASES.get(aid, name)
    only = ONLY_IDS.get(name)
    if only is not None and aid not in only:
        return None
    return (1, SRC_BITS[name]) if name in SRC_BITS else (2, TGT_BITS[name]) if name in TGT_BITS else None


def _on_players(aid, name):
    w = followed(aid, name)
    return w is not None and w[0] == 1


def scan_log(path):
    kept = outlasting(path, _on_players)
    watch = {}                    # ability id (bytes) -> (side, bit)
    name_ids = {}                 # effect name -> {ids}
    ability_names = {}            # ability id (int) -> name, for abilities that hit
    all_names = {}                # ability id (bytes) -> name
    units = {}                    # unit id (bytes) -> [kind, owner, boss, index]
    aids = {}                     # unit id -> {ability id @ caster: bit}
    masks = {}                    # unit id -> int
    om = {}                       # player unit id -> bits with a copy cast by anyone else
    pm = {}                       # player unit id -> bits with a copy the player cast on themselves
    held = {}                     # unit id -> {bit: (ms it went, rows then, its flip)}
    flips = []                    # (side, unit index, clock ms, 0 real / 1 placebo); None once undone
    doubt, stretches = {}, []     # (unit, copy) -> [kind, start ms]; [player, bit, kind, start, end, what ended it, ability, session]

    def settle(uid, key, ms, how):
        d = doubt.pop((uid, key), None)
        if d is not None:
            u = units.get(uid)
            stretches.append([u[3] if u else -1, d[2], d[0], d[1], ms, how, int(key.split(b'@')[0]), session])

    dying = {}                    # unit id -> ms of its death line, until a later millisecond
    casts = {}                    # castTrackId -> (caster unit id, its mask, ms)
    idstat = {}                   # followed ability id -> [copies opened in combat, self-cast, castTrackId 0]
    row_t = []                    # clock ms of each row
    off = 0                       # clock offset of the session
    bars = {}                     # unit id -> (front ids, back ids)
    bar = {}                      # unit id -> 0 front / 1 back
    players = []                  # index -> dict
    player_index = {}             # anon key -> index
    monsters = []                 # index -> [monster id, name, boss]
    fights = []
    rows = []
    heal = {}                     # (fight, player index) -> healing done to other players
    prov = {}                     # (fight, side, bit, source player index or -1) -> applications
    deaths = {}                   # fight -> player deaths
    session = -1
    version = ""
    epoch = 0
    zone = ("", "", "")
    in_combat = False
    last_end = -10**12
    cur = -1

    def close_all(uid, clock, stay=0):
        """Every effect on the unit ends but those of the mask *stay*: one flip per kind that went."""
        u = units.get(uid)
        m = masks.get(uid, 0) & ~stay
        if u is not None and m:
            if m & PROX_MASK[u[0]]:
                flips.append((u[0], u[3], clock, 0))
            if m & PLACEBO_MASK:
                flips.append((u[0], u[3], clock, 1))

    def forget(uid, ms):
        close_all(uid, off + ms)
        aids.pop(uid, None)
        masks.pop(uid, None)
        om.pop(uid, None)
        pm.pop(uid, None)
        held.pop(uid, None)
        dying.pop(uid, None)

    def flush(now):
        """Close the effects of the units whose death line is of an earlier millisecond, but for the copies of a player
        that a later line shows to have stood on (outlast.py)."""
        for uid, t in list(dying.items()):
            if t < now:
                del dying[uid]
                if uid in aids:
                    on = kept.get((session, uid, t), ())
                    for k in aids[uid]:
                        settle(uid, k, t, 'DIED')
                    aids[uid] = {k: b for k, b in aids[uid].items() if k in on}
                    for k, b in aids[uid].items():
                        doubt[(uid, k)] = ['bare after death' if k.endswith(BARE) else 'death', t, b]
                    own = others = stay = 0
                    for k, b in aids[uid].items():
                        by = k[k.index(b"@"):]
                        stay |= 1 << b
                        if by == b"@" + uid:
                            own |= 1 << b
                        elif by != BARE:
                            others |= 1 << b
                    close_all(uid, off + t, stay)
                    masks[uid], pm[uid], om[uid] = stay, own, others
                    held.pop(uid, None)

    def listing(uid, u, ms, ids):
        """A PLAYER_INFO's list: an effect with no caster's copy stands from it, and one it named before and leaves out has gone."""
        if dying:
            flush(ms)
        d = aids.setdefault(uid, {})
        here = {x for x in ids if watch.get(x, (0,))[0] == 1}
        was = masks.get(uid, 0)
        for k in [k for k in d if k.endswith(BARE) and k[:-len(BARE)] not in here]:
            del d[k]
            settle(uid, k, ms, 'NOT LISTED')
        for k in list(d):
            if (uid, k) in doubt and k[:k.index(b'@')] in here:
                b = d[k]; settle(uid, k, ms, 'LISTED'); doubt[(uid, k)] = ['listed', ms, b]
        have = {k[:k.index(b"@")] for k in d}
        for aid in here - have:
            d[aid + BARE] = watch[aid][1]
            doubt[(uid, aid + BARE)] = ['listed', ms, watch[aid][1]]
        now = 0
        for b in d.values():
            now |= 1 << b
        masks[uid] = now
        for mask, kind in ((PROX_MASK[1], 0), (PLACEBO_MASK, 1)):
            if (was ^ now) & mask:
                flips.append((1, u[3], off + ms, kind))

    with open(path, "rb") as f:
        for raw in f:
            c1 = raw.find(b",")
            c2 = raw.find(b",", c1 + 1)
            typ = raw[c1 + 1:c2] if c2 > 0 else raw[c1 + 1:].rstrip()
            if typ == b"EFFECT_CHANGED":
                p = raw.split(b",", 17)
                if len(p) < 17:
                    continue
                w = watch.get(p[5])
                if w is None:
                    continue
                tgt = p[16].rstrip()
                if tgt == b"*":
                    tgt = p[6]
                u = units.get(tgt)
                if u is None or u[0] != w[0]:
                    continue
                ms = int(p[0])
                if dying:
                    flush(ms)
                d = aids.get(tgt)
                if d is None:
                    d = aids[tgt] = {}
                key = p[5] + b"@" + p[6]          # one copy per caster
                bitno = w[1]
                bm = 1 << bitno
                side = w[0]
                own = p[6] == tgt
                bare = p[5] + BARE
                if side == 1:
                    settle(tgt, key, ms, p[2].decode())
                    settle(tgt, bare, ms, p[2].decode())
                if p[2] != b"FADED":
                    if bare in d:                 # the caster's own copy takes over: the name never left
                        del d[bare]
                else:
                    ended = [key] if key in d else [bare] if bare in d else []
                    if not ended and p[6] == b"0":
                        # the caster's unit has already gone: the line cannot name it
                        pre = p[5] + b"@"
                        ended = [k2 for k2 in d if k2.startswith(pre) and k2 != key
                                 and k2[len(pre):] not in units]
                    if ended:
                        for k2 in ended:
                            del d[k2]
                        s_any = o_any = False
                        suffix = b"@" + tgt
                        any_left = False
                        for k2, b2 in d.items():
                            if b2 == bitno:
                                any_left = True
                                if k2.endswith(suffix):
                                    s_any = True
                                elif not k2.endswith(BARE):
                                    o_any = True
                        if side == 1:
                            pm[tgt] = (pm.get(tgt, 0) | bm) if s_any else (pm.get(tgt, 0) & ~bm)
                            om[tgt] = (om.get(tgt, 0) | bm) if o_any else (om.get(tgt, 0) & ~bm)
                        if not any_left:
                            # the last copy of the name: it is gone, unless it comes back at once
                            masks[tgt] = masks.get(tgt, 0) & ~bm
                            fi = -1
                            if bm & PROX_MASK[side]:
                                fi = len(flips)
                                flips.append((side, u[3], off + ms, 0))
                            elif bm & PLACEBO_MASK:
                                fi = len(flips)
                                flips.append((side, u[3], off + ms, 1))
                            hd = held.get(tgt)
                            if hd is None:
                                hd = held[tgt] = {}
                            hd[bitno] = (ms, len(rows), fi)
                if p[2] != b"FADED":
                    if key not in d:
                        d[key] = bitno
                        if side == 1:
                            if own:
                                pm[tgt] = pm.get(tgt, 0) | bm
                            else:
                                om[tgt] = om.get(tgt, 0) | bm
                        m = masks.get(tgt, 0)
                        if not m & bm:
                            masks[tgt] = m | bm
                            hd = held.get(tgt)
                            rec = hd.pop(bitno, None) if hd else None
                            if rec is not None and ms - rec[0] <= GRACE_MS:
                                # a refresh or a handover: the name never left
                                if rec[2] >= 0:
                                    flips[rec[2]] = None
                                idx = u[3]
                                # which kind of effect was put back on the hit: 1 a real one
                                # on the attacker, 2 a real one on the target, 4 a placebo,
                                # 8 a status effect
                                flag = 4 if bm & PLACEBO_MASK else 1 if side == 1 else 2 if bm & PROX_MASK[2] else 8
                                if side == 1:
                                    col_w = C_PMASK if own else C_OMASK
                                    for r in rows[rec[1]:]:
                                        if r[C_SRC] == idx:
                                            r[C_SMASK] |= bm
                                            r[col_w] |= bm
                                            r[C_PAT] |= flag
                                else:
                                    for r in rows[rec[1]:]:
                                        if r[C_TGT] == idx:
                                            r[C_TMASK] |= bm
                                            r[C_PAT] |= flag
                            elif bm & PROX_MASK[side]:
                                flips.append((side, u[3], off + ms, 0))
                            elif bm & PLACEBO_MASK:
                                flips.append((side, u[3], off + ms, 1))
                    if in_combat:
                        sv = units.get(p[6])
                        if sv is not None and sv[0] == 2 and sv[1] is not None:
                            sv = units.get(sv[1])
                        key = (cur, side, bitno, sv[3] if sv is not None and sv[0] == 1 else -1)
                        prov[key] = prov.get(key, 0) + 1
                        if p[2] == b"GAINED":
                            st = idstat.get(p[5])
                            if st is None:
                                st = idstat[p[5]] = [0, 0, 0]
                            st[0] += 1
                            st[1] += own
                            st[2] += p[4] == b"0"
            elif typ == b"COMBAT_EVENT":
                c3 = raw.find(b",", c2 + 1)
                res = raw[c2 + 1:c3]
                k = KIND.get(res)
                if k is None:
                    if res in HEALS:
                        if in_combat:
                            p = raw.split(b",", 20)
                            if len(p) > 19:
                                su = units.get(p[9])
                                if su is not None and su[0] == 1:
                                    t19 = p[19].rstrip()
                                    tu = units.get(t19)
                                    if t19 != b"*" and t19 != p[9] and tu is not None and tu[0] == 1:
                                        key = (cur, su[3])
                                        heal[key] = heal.get(key, 0) + int(p[5])
                    elif res in DEATHS:
                        p = raw.rstrip().split(b",")
                        dead = p[19] if len(p) > 19 and p[19] != b"*" else p[9]
                        du = units.get(dead)
                        if dead in aids and dead not in dying:
                            # closed at the first line of a later millisecond: the
                            # killing hit is written after this line
                            dying[dead] = int(p[0])
                        if res == b"DIED" and in_combat and du is not None and du[0] == 1:
                            deaths[cur] = deaths.get(cur, 0) + 1
                    continue
                if not in_combat:
                    continue
                p = raw.rstrip().split(b",")
                if len(p) < 29:
                    continue
                su = units.get(p[9])
                tu = units.get(p[19])
                if su is None or tu is None or tu[0] != 2 or tu[1] is not None:
                    continue
                pet = 0
                src_uid = p[9]
                if su[0] == 2:
                    if su[1] is None:
                        continue          # a monster hitting a monster
                    src_uid = su[1]
                    su = units.get(src_uid)
                    if su is None or su[0] != 1:
                        continue
                    pet = 1
                ms = int(p[0])
                if dying:
                    flush(ms)
                tgt_uid = p[19]
                mg = p[11]
                st = p[12]
                th = p[20]
                slash = th.find(b"/")
                ms_ = mg.find(b"/")
                ss_ = st.find(b"/")
                aid = int(p[8])
                if aid not in ability_names:
                    ability_names[aid] = all_names.get(p[8], "")
                cmask, cdt = 0, -1
                if not pet:
                    cm = casts.get(p[7])
                    if cm is not None and cm[0] == src_uid and 0 <= ms - cm[2] <= CAST_FAR:
                        cmask, cdt = cm[1], ms - cm[2]
                rows.append([cur, ms, su[3], pet, aid, tu[3], tu[2], k,
                             int(p[5]), int(p[6]),
                             masks.get(src_uid, 0), masks.get(tgt_uid, 0),
                             0 if pet else int(mg[ms_ + 1:]), 0 if pet else int(st[ss_ + 1:]),
                             0 if pet else int(mg[:ms_]), 0 if pet else int(st[:ss_]),
                             int(th[:slash]), int(th[slash + 1:]), int(p[25]),
                             DMG_TYPES.get(p[3], 255), int(p[7]),
                             0, 0, bar.get(src_uid, 255), 0, 0,
                             0, om.get(src_uid, 0), pm.get(src_uid, 0), cmask, cdt, 0])
                row_t.append(off + ms)
            elif typ == b"BEGIN_CAST":
                p = raw.split(b",", 7)
                if len(p) > 6:
                    bb = bars.get(p[6])
                    if bb is not None:
                        a = p[5]
                        if a in bb[0]:
                            if a not in bb[1]:
                                bar[p[6]] = 0
                        elif a in bb[1]:
                            bar[p[6]] = 1
                    if p[4] != b"0":
                        cu = units.get(p[6])
                        if cu is not None and cu[0] == 1:
                            ms = int(p[0])
                            if dying:
                                flush(ms)
                            casts[p[4]] = (p[6], masks.get(p[6], 0), ms)
            elif typ == b"ABILITY_INFO":
                row = _csv(raw)
                aid = row[2].encode()
                name = row[3]
                all_names[aid] = name
                w = followed(aid, name)
                if w is not None:
                    watch[aid] = w
                    name_ids.setdefault(ALIASES.get(aid, name), set()).add(int(aid))
            elif typ == b"PLAYER_INFO":
                c3 = raw.find(b",", c2 + 1)
                uid = raw[c2 + 1:c3]
                u = units.get(uid)
                if u is None or u[0] != 1:
                    continue
                if cur >= 0 and in_combat:
                    fights[cur]["members"].add(u[3])
                listing(uid, u, int(raw[:c1]), listed(raw, c3 + 1))
                line = raw.rstrip()
                j = line.rfind(b"],[")
                if j > 0:
                    back = frozenset(x for x in line[j + 3:-1].split(b",") if x)
                    i = line.rfind(b"],[", 0, j)
                    front = frozenset(x for x in line[i + 3:j].split(b",") if x) if i > 0 else frozenset()
                    bars[uid] = (front, back)
                    g0 = line.find(b"[[")
                    if 0 < g0 < (i if i > 0 else j):
                        sets = {}
                        for item in line[g0 + 2:i].split(b"],["):
                            q = item.split(b",")
                            if len(q) > 6 and q[6] != b"0":
                                sid = q[6].decode()
                                sets[sid] = sets.get(sid, 0) + 1
                        if sets:
                            players[u[3]]["sets"] = sets
            elif typ == b"UNIT_ADDED":
                row = _csv(raw)
                uid = row[2].encode()
                forget(uid, int(row[0]))
                if row[3] == "PLAYER":
                    key = row[11] or row[10]
                    if not key or row[12] == "0":
                        key = f"anon:{os.path.basename(path)}:{session}:{row[5]}"
                    h = _anon(key)
                    idx = player_index.get(h)
                    if idx is None:
                        idx = player_index[h] = len(players)
                        players.append({"key": h, "class": int(row[8]), "local": row[4] == "T",
                                        "grouped": row[17] == "T", "anon": not row[11]})
                    else:
                        players[idx]["grouped"] = players[idx]["grouped"] or row[17] == "T"
                    units[uid] = [1, None, 0, idx]
                else:
                    owner = row[15].encode()
                    owner = owner if owner != b"0" else None
                    monsters.append([int(row[6]), _unit_name(row[10]), row[7] == "T"])
                    units[uid] = [2, owner, 1 if row[7] == "T" else 0, len(monsters) - 1]
            elif typ == b"UNIT_CHANGED":
                row = _csv(raw)
                u = units.get(row[2].encode())
                if u is not None and u[0] == 2:
                    owner = row[10].encode()
                    u[1] = owner if owner != b"0" else None
            elif typ == b"UNIT_REMOVED":
                uid = raw[c2 + 1:].strip()
                forget(uid, int(raw[:c1]))
                units.pop(uid, None)
                bars.pop(uid, None)
                bar.pop(uid, None)
            elif typ == b"BEGIN_COMBAT":
                ms = int(raw[:c1])
                if cur >= 0 and ms - last_end <= RESUME_MS and fights[cur]["session"] == session:
                    in_combat = True
                else:
                    cur = len(fights)
                    fights.append({"start": ms, "end": ms, "session": session, "epoch": epoch,
                                   "version": version, "zone_id": zone[0], "zone": zone[1],
                                   "difficulty": zone[2], "members": set()})
                    in_combat = True
            elif typ == b"END_COMBAT":
                ms = int(raw[:c1])
                if cur >= 0:
                    fights[cur]["end"] = ms
                last_end = ms
                in_combat = False
            elif typ == b"ZONE_CHANGED":
                row = _csv(raw)
                zone = (row[2], row[3], row[4])
                zms = int(row[0])
                for uid in [u for u, v in units.items() if v[0] == 2]:
                    forget(uid, zms)
                    units.pop(uid, None)
            elif typ == b"BEGIN_LOG":
                row = _csv(raw)
                session += 1
                epoch = int(row[2])
                version = row[6] if len(row) > 6 else ""
                units.clear()
                aids.clear()
                masks.clear()
                om.clear()
                pm.clear()
                held.clear()
                dying.clear()
                casts.clear()
                off += SESSION_GAP
                bars.clear()
                bar.clear()
                in_combat = False
                last_end = -10**12

    hits = np.array([tuple(r) for r in rows], dtype=HIT_DTYPE) if rows else np.zeros(0, dtype=HIT_DTYPE)
    if len(hits):
        # each hit's distance to the nearest counted flip on its attacker and on its target
        t = np.array(row_t, dtype=np.int64)
        fl = np.array([f for f in flips if f is not None], dtype=np.int64).reshape(-1, 4)
        pdt = np.full(len(hits), FAR, dtype=np.int64)
        for side, col, back, fwd in ((1, "src", "sdt", "sdn"), (2, "tgt", "tdt", "tdn")):
            unit = hits[col].astype(np.int64)
            kh = unit * BIG + t
            for cls in (0, 1):
                f = fl[(fl[:, 0] == side) & (fl[:, 3] == cls)]
                if not len(f):
                    if cls == 0:
                        hits[back] = FAR
                        hits[fwd] = FAR
                    continue
                kf = np.sort(f[:, 1] * BIG + f[:, 2])
                i = np.searchsorted(kf, kh, side="right")            # flips at or before the hit
                prev = kf[np.maximum(i - 1, 0)]
                ok = (i > 0) & (prev // BIG == unit)
                before = np.where(ok, np.minimum(kh - prev, FAR), FAR)
                j = np.searchsorted(kf, kh, side="left")             # the first flip at or after it
                nxt = kf[np.minimum(j, len(kf) - 1)]
                ok = (j < len(kf)) & (nxt // BIG == unit)
                after = np.where(ok, np.minimum(nxt - kh, FAR), FAR)
                if cls == 0:
                    hits[back] = before
                    hits[fwd] = after
                else:
                    pdt = np.minimum(pdt, np.minimum(before, after))
        hits["pdt"] = pdt
    for i, fgt in enumerate(fights):
        fgt["members"] = sorted(fgt["members"])
        fgt["deaths"] = deaths.get(i, 0)
    meta = {
        "log": os.path.basename(path), "fights": fights, "players": players,
        "monsters": monsters, "abilities": {str(k): v for k, v in ability_names.items()},
        "effect_ids": {k: sorted(v) for k, v in name_ids.items()},
        "heal": [[k[0], k[1], v] for k, v in heal.items()],
        "doubt": stretches,
        "prov": [[k[0], k[1], k[2], k[3], v] for k, v in prov.items()],
        "idstat": {k.decode(): [int(x) for x in v] for k, v in idstat.items()},
    }
    return hits, meta


if __name__ == "__main__":
    import json
    import time
    t = time.time()
    hits, meta = scan_log(sys.argv[1])
    print(len(hits), "hits", len(meta["fights"]), "fights", len(meta["players"]), "players",
          len(meta["monsters"]), "monsters", round(time.time() - t, 1), "s")
    if len(sys.argv) > 2:
        np.savez_compressed(sys.argv[2] + ".npz", hits=hits)
        with open(sys.argv[2] + ".json", "w", encoding="utf-8") as fh:
            json.dump(meta, fh)
