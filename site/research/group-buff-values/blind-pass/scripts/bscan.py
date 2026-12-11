"""The blind scan (issue #344): one pass over an encounter log that follows
EVERY effect the log writes, with no list of effects and no knowledge of the
game, and pairs each player's hits the way the paper does.

An effect is a key taken from the log alone (bnames.py reads the set's names
first). Reading "name": every id the log writes under one name, in the game
version in force, keyed by that name; an id that variants of a skill share
(bnames.py's variant-named ids: the set names it two or more ways within one
version, or two or more ways at all and one of its ABILITY_INFO lines carries
the scribing fields) is keyed by its id alone ("#<id>"), as is an id the file
does not name under the version in force; a scribed id the set names one way
only is keyed by that name, like any other. Reading "id": one ability id
("<id>"), or for an id the game renamed between versions "<id>|<name>", so
that in both readings a rename splits the id at the version that renamed it.
Each key is followed on every unit, on two sides: on a player (the attacker
side of a hit) and on a monster (the target side).

Effect state follows the paper's scan.py: one copy per (unit, ability id,
caster); GAINED or UPDATED opens a copy, FADED closes it; a key stands on a unit
while any copy stands; a key gone and back within GRACE ms never left; a unit's
death closes everything at the first line of a later millisecond; a unit's
removal or (for monsters) a zone change closes everything.

Each unit keeps its keys' changes (ms, key, +1/-1, and the caster whose copy
made the change: the first copy opened, or the last one closed) in time order.
A hit is a DAMAGE, CRITICAL_DAMAGE, DOT_TICK or DOT_TICK_CRITICAL line, in
combat, from a player's own unit (never a pet's) on a unit that is not a
player and has no owner; it is usable when its value is above 0 and it has no
overflow and no shield on the target. A pair of hits (build_pairs.py's rule,
but by player unit) is a usable hit and the previous usable hit of the same
player unit, ability, target and kind of hit, when that one came 1 to MAX_GAP
ms earlier, in the same fight, with the player's maximum magicka and stamina
the same at both. So only consecutive usable hits pair; a hit that is not
usable is skipped and breaks no run. A player's unit removed and added again
starts afresh, where build_pairs.py, by player, would pair across it (on the
41 dev logs this changes no pair). A pair then gets:

  differences  the keys with an odd count of changes in (earlier hit, later
               hit], each with its direction (+1 gained, -1 lost) and whether
               the last of those changes was made by the hitter (on the
               attacker: an effect the attacker cast on themselves; on the
               target: one the attacker put there). A change the hitter made
               keeps time with the hitter's own skills; one another unit made
               cannot.
  uncertain    the keys with a change within NEAR ms of either hit, or a fade
               in the GRACE ms up to a hit, GRACE included (whether it comes
               back is not known at the hit; a death's closing counts too): the
               log cannot say whether the hit had them. They are not
               differences; the fit decides what to do with a pair that has
               them.

A pair whose player or target died between its hits is dropped (a dead player's
damage over time keeps ticking with none of their effects); meta "dropped"
counts them.

Each pair also carries its hitter's player number in the log ("pl"); meta
"players" gives each number's key: the first 16 hex digits of the SHA-256 of
the salt followed by "acct|" and the account, in UTF-8 (an anonymous player:
of the log, the session and the player's number in it). The account is read
from each UNIT_ADDED line of a player: its display name, or its character
name when the display name is empty. A player is anonymous when both names
are empty or the character id is "0". The salt is scan()'s salt, a required
argument: brun.py draws one per run (os.urandom(16), shared by the run's
logs), bscan.py run alone one per log; neither is ever written.

With follow (a dict: "keys": {"0": [keys on the attacker side], "1": [keys on
the target side]}) the scan also keeps, for those keys only:
  states       each pair's earlier hit: which of them stood on the attacker
               and on the target (one bit each, in the order given; a key in
               its GRACE after a fade still stands: the pair marks it uncertain)
  boss damage  per fight, the damage of every hit on a boss (by a player, or
               by a pet for its owner, as the paper's scan.py counts: DAMAGE,
               CRITICAL_DAMAGE, DOT_TICK, DOT_TICK_CRITICAL, BLOCKED_DAMAGE and
               DAMAGE_SHIELDED, in combat), by class of hit (normal or
               critical, direct or tick; blocked and shielded hits count as
               normal ticks, as uplift.py takes them) and damage type; the
               same with each key standing on the attacker (for a pet: its
               owner) or on the boss, split by whether a copy the hitter cast
               stood (on the attacker: cast on themselves; on the boss: put
               there by the attacker); the first and last boss hit; and for
               each item of follow["cond"] ([side A, key A, [[side B, key B],
               ...]]) the boss damage with A standing and none of the Bs. A
               key whose last copy faded inside GRACE before the hit counts
               as standing only if it came back within GRACE (scan.py's patch).
Follow mode changes nothing else: the pairs, differences and uncertain keys
are the same as without it.

With decoys=K each key gets, in each of K draws, decoys: columns of their own
with no effect on any hit. Which, by a hash of (qbase, the draw, the key;
brun.py's qbase is manifest.json's SHA-256): a twin (a third of the keys), a
shadow (a third; a third of those get a second, independent shadow), or none
(a third):
  twin     each span of the key (a gain to its fade) on the same unit, moved a
           random LAG_MIN..LAG_MAX ms later (one lag per span)
  shadow   the spans of some casters of the key, copied: each (log, caster) is
           copied with probability q (per key, draw and shadow, Q_MIN..Q_MAX;
           a player caster is the player across the log), all its spans or
           none, so copies gather in casters and logs as a set's proc does in
           its wearers; a copied span gains with the key and fades with it, or
           (a share SHIFT_P of spans) at that fade moved by up to SHIFT_MAX ms
           either way, never before its gain. A share ANTI_P of shadows (by
           hash) is anti-aligned: it stands in the key's gaps instead (gains
           at a copied caster's fade of the key, fades at the key's next gain)
Overlapping copies merge (a decoy stands while any of its copies does). The
fit's false-find calibration counts how many decoys its rule passes.
Hashed, as above (no random stream): the plan per (qbase, draw, key); each
shadow's q and whether it is anti-aligned per (qbase, draw, shadow, key);
whether a shadow copies a caster per (qbase, draw, shadow, key, logname,
caster: a player by the player's number in the log; any other caster by its
unit's number in the scan, -1 for one the scan holds no unit for, -2 for a
death or removal). Random: each twin span's lag, and for each copied span of
a shadow that is not anti-aligned whether its fade moves (SHIFT_P) and by how
much. Those come from ONE random stream per log, random.Random(seed) (brun.py
seeds each log from the manifest's SHA-256 and the log's file name), drawn in
the order the scan records the keys' changes as it reads the file, draws 0 to
K-1 at each change (in a draw, the twin, then the shadows). All K draws and
all keys share the stream: a draw's lags and shifts depend on the log's other
keys and draws, and another K gives every draw other numbers from the stream
(from the first change at which a draw added or dropped takes one), so the
draws are not nested (bpipe.sh fixes K: KD = 9).

Who put a key on (meta "who"): GAINED lines in combat on a player (side 0)
or on a unit some pair hit (side 1), by key, side and the caster's kind: 0
the unit itself or its own pet, 1 a player, 2 a monster (with a unit whose
owner is a non-player and not a companion: a monster's summon), 3 not
known, 4 another unit's pet (its owner a player, a companion, or a unit the
scan does not hold), 5 a companion (on its owner too). A companion is a unit
the log adds or changes with reaction COMPANION, and stays one; the log
marks only the logging player's own companion that way. Another member's
companion is added FRIENDLY with no owner and given its owner later
(UNIT_CHANGED), so it counts as that owner's pet: kind 0 on its owner, 4 on
others (2, a monster, until its owner is given).

Nothing here keeps a name of a unit or a player. A player's name is read only
to count, in memory, how many players a fight had (the paper's size classes),
and to hash with the salt; neither is ever written.

Run alone (one log, a test): bscan.py <log> <out prefix> <reading: id|name>
[K] writes <out prefix>.npz and .json, with names from the file's own
ABILITY_INFO lines, seed 0, an empty qbase and logname, and a salt of its own
(os.urandom(16), never written). The pipeline runs bscan through brun.py.
"""
import array
import bisect
import collections
import csv
import hashlib
import io
import json
import math
import os
import random
import sys

import numpy as np

KIND = {b"DAMAGE": 0, b"CRITICAL_DAMAGE": 1, b"DOT_TICK": 2, b"DOT_TICK_CRITICAL": 3}
VKIND = {b"DAMAGE": 0, b"CRITICAL_DAMAGE": 1, b"DOT_TICK": 2, b"DOT_TICK_CRITICAL": 3,
         b"BLOCKED_DAMAGE": 2, b"DAMAGE_SHIELDED": 2}       # follow mode: the class a boss hit is valued in
DEATHS = {b"DIED", b"DIED_XP", b"KILLING_BLOW"}
DMG_TYPE_LIST = [b"PHYSICAL", b"MAGIC", b"FIRE", b"COLD", b"SHOCK", b"POISON", b"DISEASE",
                 b"BLEED", b"OBLIVION", b"GENERIC", b"NONE", b"EARTH", b"DROWN"]
DMG_TYPES = {n: i for i, n in enumerate(DMG_TYPE_LIST)}
GRACE = 100          # scan.py GRACE_MS
NEAR = 30            # pairs_lib.py NEAR_MS
MAX_GAP = 4000       # build_pairs.py MAX_GAP_MS
RESUME = 1000        # scan.py RESUME_MS
LAG_MIN, LAG_MAX = 200, 1000
Q_MIN, Q_MAX = 0.05, 0.85
SHIFT_P, SHIFT_MAX = 0.3, 1000
ANTI_P = 0.1
KEY_BITS = 22        # a decoy's code: ((draw * 3 + type) << KEY_BITS) | key; type 0 twin, 1 shadow, 2 second shadow


class Unit:
    __slots__ = ("kind", "owner", "boss", "ser", "pl", "comp", "tgt", "who", "dead", "cnt", "cop", "pend", "mask",
                 "fby", "fbm", "st", "sid", "ssg", "sca", "det", "dek", "des", "dec", "dbase", "dlag", "dkeep")

    def __init__(self, kind, owner, boss, ser, pl=-1):
        self.kind = kind          # 1 player, 2 anything else
        self.owner = owner
        self.boss = boss
        self.ser = ser
        self.pl = pl              # a player's key number in this log (-1: not a player)
        self.comp = False         # the log calls it a companion (UNIT_ADDED / UNIT_CHANGED reaction)
        self.tgt = False          # the target of a pair
        self.who = {}             # (key, caster kind) -> GAINED lines in combat on this unit (non-players)
        self.dead = -10**15       # the last time this unit died
        self.cnt = {}             # key -> copies standing
        self.cop = {}             # (ability id bytes, caster unit id bytes) -> caster serial at its opening
        self.pend = {}            # key -> (ms its last copy went, that copy's caster, episode), while inside GRACE
        self.mask = 0             # follow mode: the followed keys standing (bit per key)
        self.fby = {}             # follow mode: caster serial -> {bit: copies of that followed key it cast here}
        self.fbm = {}             # follow mode: caster serial -> bits of the followed keys it has a copy of here
        self.st = array.array("q")   # the change log, in time order
        self.sid = array.array("i")
        self.ssg = array.array("b")
        self.sca = array.array("i")
        self.det = array.array("q")  # decoys' changes, in the order made
        self.dek = array.array("i")
        self.des = array.array("b")
        self.dec = array.array("i")
        self.dbase = {}           # decoy code -> its copies standing before the changes kept
        self.dlag = {}            # (key, draw) -> the lag of the twin's open span
        self.dkeep = {}           # (key, draw, shadow) -> (gain ms, fade shift) of the shadow's open copied span


def _csv(raw):
    return next(csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))


def _u(*parts):
    """A uniform [0, 1) number from a hash of the parts."""
    h = hashlib.sha256("|".join(str(x) for x in parts).encode("utf-8")).hexdigest()
    return int(h[:13], 16) / 2.0 ** 52


def _plan(key, k, base=""):
    """Draw k's decoys of a key: (twin?, [(shadow number, q, anti-aligned?)])."""
    r = _u(base, "plan", k, key)
    if r < 1 / 3:
        return True, ()
    if r >= 2 / 3:
        return False, ()
    n = 2 if _u(base, "second", k, key) < 1 / 3 else 1
    return False, tuple((i, Q_MIN + (Q_MAX - Q_MIN) * _u(base, "q", k, i, key), _u(base, "anti", k, i, key) < ANTI_P)
                        for i in range(n))


def scan(path, mode, decoys=0, seed=0, follow=None, names=None, variant=(), renamed=(), *, salt, logname="",
         qbase=""):
    """Scan one log (the module text): (arrays, meta). mode: the reading, "id" or "name"; decoys: K; seed: the
    seed of the decoys' random stream; follow: follow mode's keys (None: off); names: bnames.py's names of this
    log by game version (None: the file's own ABILITY_INFO lines); variant, renamed: bnames.py's id lists; salt
    (required, keyword only, bytes): the players' keys' salt, never written; logname: the log's file name (in an
    anonymous player's key and a shadow's copy hash); qbase: the decoys' hash base (brun.py: manifest.json's
    SHA-256)."""
    rng = random.Random(seed)
    fbit = ({k: i for i, k in enumerate(follow["keys"]["0"])}, {k: i for i, k in enumerate(follow["keys"]["1"])}) if follow else None
    gbit = ({}, {})                      # follow mode: key number -> bit, on a player / on anything else
    VT = collections.Counter()           # (fight, class, type) -> boss damage
    VO = collections.Counter()           # (fight, side, bit, own copy, class, type) -> boss damage with the key standing
    VS = {}                              # fight -> [first, last] boss hit
    VC = collections.Counter()           # (fight, item, own copy of A, class, type) -> boss damage with A standing and none of its Bs
    conds = [(sa, fbit[sa][ka], [(sb, fbit[sb][kb]) for sb, kb in bl])
             for sa, ka, bl in follow.get("cond", [])] if follow else []
    vq = collections.deque()             # follow mode: boss hits waiting for a fade inside GRACE to be settled
    eres = {}                            # follow mode: episode (a followed key's last copy gone) ->
                                         # (True, caster of the copy that came back within GRACE), False not
    neps = 0
    M0 = []
    M1 = []
    units = {}
    ulist = []
    all_names = {}
    variant = set(variant or ())
    renamed = set(renamed or ())
    gone = []                            # units forgotten since the last process(): their change logs freed after it
    gid_of = {}
    keys = []
    key_gid = {}
    qcache = {}                          # (key, draw) -> its decoys (_plan)
    ccache = {}                          # (key, draw, shadow, caster) -> whether the shadow copies that caster
    gid_ids = collections.Counter()      # (key, ability id) -> GAINED lines in combat
    gid_names = collections.Counter()    # (key, name) -> ability ids the file names so, among those followed
    who = collections.Counter()          # (key, side, caster kind) -> GAINED lines in combat
    dying = {}
    last = {}
    pp = []
    pending_units = set()
    fights = []
    members = []
    player_of = {}                       # unit id -> in-memory player identity (never written)
    plist = {}                           # player key -> number in this log (never written: only its salted hash)
    session = -1
    version = ""
    zone = ("", "", "")
    in_combat = False
    last_end = -10**12
    cur = -1
    hits_seen = 0
    dropped = 0

    P = collections.defaultdict(lambda: array.array("f"))
    I = collections.defaultdict(lambda: array.array("i"))
    B = collections.defaultdict(lambda: array.array("b"))

    def gid_for(idb):
        ids = idb.decode()
        if names is not None:
            nms = names.get(version, {}).get(ids, [])
        else:
            nms = [all_names[idb]] if all_names.get(idb) else []
        one = nms[0] if len(nms) == 1 else ""
        if ids in variant:
            key = "#" + ids if mode == "name" else ids
        elif mode == "id":
            key = f"{ids}|{one}" if (ids in renamed and one) else ids
        else:
            key = one if one else "#" + ids
        g = key_gid.get(key)
        if g is None:
            g = key_gid[key] = len(keys)
            keys.append(key)
            if fbit is not None:
                for side in (0, 1):
                    b = fbit[side].get(key)
                    if b is not None:
                        gbit[side][g] = b
        for nm in nms:
            gid_names[(g, nm)] += 1
        gid_of[idb] = g
        return g

    def plan_of(g, k):
        v = qcache.get((g, k))
        if v is None:
            v = qcache[(g, k)] = _plan(keys[g], k, qbase)
        return v

    def copied(g, k, i, q, c):
        """Whether draw k's shadow i of key g copies caster c's spans (one decision per log and caster: a
        player is the player across the log, by the player's number; a death or removal is caster -2)."""
        cid = ("p", ulist[c].pl) if c >= 0 and ulist[c].kind == 1 else ("u", c)
        v = ccache.get((g, k, i, cid))
        if v is None:
            v = ccache[(g, k, i, cid)] = _u(qbase, "copy", k, i, keys[g], logname, cid[0], cid[1]) < q
        return v

    def dlog(u, t, code, s, c):
        u.det.append(t); u.dek.append(code); u.des.append(s); u.dec.append(c)

    def log_change(u, t, g, s, c):
        pos = bisect.bisect_right(u.st, t)
        u.st.insert(pos, t); u.sid.insert(pos, g); u.ssg.insert(pos, s); u.sca.insert(pos, c)
        if fbit is not None:
            b = gbit[0 if u.kind == 1 else 1].get(g)
            if b is not None:
                if s > 0:
                    u.mask |= 1 << b
                else:
                    u.mask &= ~(1 << b)
        if decoys:
            for k in range(decoys):
                twin, shadows = plan_of(g, k)
                if twin:
                    if s > 0:
                        lag = u.dlag[(g, k)] = rng.randint(LAG_MIN, LAG_MAX)
                    else:
                        lag = u.dlag.pop((g, k))
                    dlog(u, t + lag, ((k * 3) << KEY_BITS) | g, s, c)
                for i, q, anti in shadows:
                    code = ((k * 3 + 1 + i) << KEY_BITS) | g
                    sk = (g, k, i)
                    if (s > 0) != anti:                 # a copied span opens: at the key's gain (at its fade if anti)
                        if copied(g, k, i, q, c):
                            shift = 0 if anti or rng.random() >= SHIFT_P else rng.randint(-SHIFT_MAX, SHIFT_MAX)
                            u.dkeep[sk] = (t, shift)
                            dlog(u, t, code, 1, c)
                    else:
                        op = u.dkeep.pop(sk, None)
                        if op is not None:
                            dlog(u, max(t + op[1], op[0] + 1), code, -1, c)

    def episode(u, g):
        """Follow mode: a new episode for a followed key's last copy gone (0: none kept)."""
        nonlocal neps
        if fbit is None or gbit[0 if u.kind == 1 else 1].get(g) is None:
            return 0
        neps += 1
        eres[neps] = None
        return neps

    def fown(u, g, cser, d):
        """Follow mode: count a copy of a followed key opened (d=+1) or closed (-1) by caster cser."""
        b = gbit[0 if u.kind == 1 else 1].get(g)
        if b is None:
            return
        cn = u.fby.setdefault(cser, {})
        v = cn.get(b, 0) + d
        if v > 0:
            cn[b] = v
            u.fbm[cser] = u.fbm.get(cser, 0) | (1 << b)
        else:
            cn.pop(b, None)
            u.fbm[cser] = u.fbm.get(cser, 0) & ~(1 << b)

    def close_all(u, t):
        for g, (tp, c, e) in u.pend.items():
            log_change(u, tp, g, -1, c)
            if e:
                eres[e] = False
        for g in u.cnt:
            log_change(u, t, g, -1, -2)            # a death or a removal: no caster
        u.cnt = {}
        u.cop = {}
        u.pend = {}
        u.fby = {}
        u.fbm = {}
        pending_units.discard(u)

    def settle(u, now):
        for g, (t, c, e) in list(u.pend.items()):
            if now - t > GRACE:
                del u.pend[g]
                log_change(u, t, g, -1, c)
                if e:
                    eres[e] = False
        if not u.pend:
            pending_units.discard(u)

    def state2(u, uid, now, side):
        """Follow mode: the followed keys standing on u at now (bits), and those whose last copy
        faded within GRACE before now (bit, episode): standing only if they come back in time."""
        d = dying.get(uid)
        if d is not None and d < now:
            return 0, ()
        m = u.mask
        pend = []
        if u.pend:
            gb = gbit[side]
            for g, (t, _c, e) in u.pend.items():
                b = gb.get(g)
                if b is None:
                    continue
                m &= ~(1 << b)
                if now - t <= GRACE:
                    pend.append((b, e))
        return m, pend

    def account(fg, vk, dt, val, ma, mt, oa, ot):
        for side, m, o in ((0, ma, oa), (1, mt, ot)):
            while m:
                lb = m & -m
                b = lb.bit_length() - 1
                VO[(fg, side, b, 1 if o & lb else 0, vk, dt)] += val
                m ^= lb
        for ci, (sa, ba, bl) in enumerate(conds):
            if ((ma if sa == 0 else mt) >> ba) & 1 and not any(((ma if sb == 0 else mt) >> bb) & 1 for sb, bb in bl):
                own = ((oa if sa == 0 else ot) >> ba) & 1
                VC[(fg, ci, own, vk, dt)] += val

    def drain(now, final):
        """Account the queued boss hits whose fades inside GRACE are settled: a key that came back
        stood at the hit, as the hitter's own copy if the copy that came back was the hitter's."""
        while vq:
            ms0, rec, pa, pt, hser = vq[0]
            if not final and now <= ms0 + GRACE and any(eres.get(e) is None for _b, e in pa + pt):
                break
            vq.popleft()
            fg, vk, dt, val, ma, mt, oa, ot = rec
            for b, e in pa:
                r = eres.get(e)
                if r:
                    ma |= 1 << b
                    if r[1] == hser:
                        oa |= 1 << b
            for b, e in pt:
                r = eres.get(e)
                if r:
                    mt |= 1 << b
                    if r[1] == hser:
                        ot |= 1 << b
            account(fg, vk, dt, val, ma, mt, oa, ot)
        if not vq:
            eres.clear()

    def flush(now):
        for uid, t in list(dying.items()):
            if t < now:
                del dying[uid]
                u = units.get(uid)
                if u is not None:
                    close_all(u, t)
                    u.dead = t

    def forget(uid, ms):
        u = units.pop(uid, None)
        if u is not None:
            close_all(u, ms)
            gone.append(u)
        dying.pop(uid, None)

    def diff(u, ta, tb):
        """Keys with an odd count of changes in (ta, tb] (with the caster of each one's last
        change), and the keys too near either hit to call."""
        t = u.st
        unc = set()
        for h in (ta, tb):
            i = bisect.bisect_left(t, h - GRACE)
            j = bisect.bisect_right(t, h + NEAR)
            for x in range(i, j):
                m = t[x]
                if m >= h - NEAR or (u.ssg[x] < 0 and m <= h):
                    unc.add(u.sid[x])
        a = bisect.bisect_right(t, ta)
        b = bisect.bisect_right(t, tb)
        d = {}
        who_last = {}
        for x in range(a, b):
            e = u.sid[x]
            d[e] = d.get(e, 0) + u.ssg[x]
            who_last[e] = u.sca[x]
        return d, unc, who_last

    def decoy_changes(u):
        """The decoys' state changes on u in time order: copies merged (a decoy stands while any stands)."""
        if not len(u.det):
            return None
        t = np.frombuffer(u.det, dtype=np.int64)
        code = np.frombuffer(u.dek, dtype=np.int32)
        s = np.frombuffer(u.des, dtype=np.int8).astype(np.int64)
        c = np.frombuffer(u.dec, dtype=np.int32)
        o = np.lexsort((t, code))
        t, code, s, c = t[o], code[o], s[o], c[o]
        start = np.flatnonzero(np.r_[True, code[1:] != code[:-1]])
        grp = np.repeat(np.arange(len(start)), np.diff(np.r_[start, len(code)]))
        base = np.array([u.dbase.get(int(x), 0) for x in code[start]], dtype=np.int64)
        cs = np.cumsum(s)
        after = cs - (cs[start] - s[start])[grp] + base[grp]
        before = after - s
        sel = (before > 0) != (after > 0)
        tt, kk, ss, cc = t[sel], code[sel], np.where(after[sel] > 0, 1, -1).astype(np.int8), c[sel]
        o = np.argsort(tt, kind="stable")
        return tt[o], kk[o], ss[o], cc[o]

    def prune(cut):
        """Drop changes before cut (no later pair can reach them); fold the decoys' into their counts."""
        for u in units.values():
            k = bisect.bisect_left(u.st, cut)
            if k:
                del u.st[:k]; del u.sid[:k]; del u.ssg[:k]; del u.sca[:k]
            if len(u.det):
                t = np.frombuffer(u.det, dtype=np.int64)
                old = t < cut
                if old.any():
                    code = np.frombuffer(u.dek, dtype=np.int32)
                    s = np.frombuffer(u.des, dtype=np.int8)
                    cu_, inv = np.unique(code[old], return_inverse=True)
                    net = np.bincount(inv, weights=s[old].astype(np.float64))
                    for x, v in zip(cu_.tolist(), net.astype(np.int64).tolist()):
                        if v:
                            u.dbase[x] = u.dbase.get(x, 0) + v
                    keep = ~old
                    u.det = array.array("q", t[keep].tobytes())
                    u.dek = array.array("i", code[keep].tobytes())
                    u.des = array.array("b", s[keep].tobytes())
                    u.dec = array.array("i", np.frombuffer(u.dec, dtype=np.int32)[keep].tobytes())

    def process(final, now):
        flush(10**15 if final else now)
        # in a fixed order (a set's order follows memory addresses)
        for u in sorted(pending_units, key=lambda x: x.ser):
            settle(u, 10**15 if final else now)
        if fbit is not None:
            drain(now, final)
        dch = {}
        if decoys:
            for ser in sorted({x[0] for x in pp} | {x[1] for x in pp}):
                dch[ser] = decoy_changes(ulist[ser])
        for (ss, ts, ta, tb, lr, k, boss, aid, fg, dtp, thp, m0, m1, pl) in pp:
            idx = len(P["lr"])
            if fbit is not None:
                M0.append(m0)
                M1.append(m1)
            for side, U in ((0, ulist[ss]), (1, ulist[ts])):
                d, unc, who_last = diff(U, ta, tb)
                for e, s in d.items():
                    if s and e not in unc:
                        I["z_pair"].append(idx); I["z_col"].append(e * 2 + side)
                        B["z_sg"].append(1 if s > 0 else -1); B["z_own"].append(1 if who_last[e] == ss else 0)
                for e in unc:
                    I["u_pair"].append(idx); I["u_col"].append(e * 2 + side)
                dc = dch.get(U.ser)
                if dc is not None:
                    t, kk, sg, cc = dc
                    i0 = int(np.searchsorted(t, ta - GRACE, side="left"))
                    i1 = int(np.searchsorted(t, tb + NEAR, side="right"))
                    if i1 > i0:
                        tt = t[i0:i1]
                        ee = kk[i0:i1]
                        sw = sg[i0:i1]
                        cw = cc[i0:i1]
                        near = ((np.abs(tt - ta) <= NEAR) | (np.abs(tt - tb) <= NEAR)
                                | ((sw < 0) & (((tt >= ta - GRACE) & (tt <= ta)) | ((tt >= tb - GRACE) & (tt <= tb)))))
                        uncs = set(ee[near].tolist())
                        mid = (tt > ta) & (tt <= tb)
                        dd = {}
                        wl = {}
                        for e, s, c in zip(ee[mid].tolist(), sw[mid].tolist(), cw[mid].tolist()):
                            dd[e] = dd.get(e, 0) + s
                            wl[e] = c
                        for e, s in dd.items():
                            if s and e not in uncs:
                                kd = e >> KEY_BITS
                                I["d_pair"].append(idx); I["d_col"].append((e & ((1 << KEY_BITS) - 1)) * 2 + side)
                                B["d_sg"].append(1 if s > 0 else -1); B["d_own"].append(1 if wl[e] == ss else 0)
                                B["d_draw"].append(kd // 3); B["d_type"].append(kd % 3)
            P["lr"].append(lr); P["thp"].append(thp)
            B["kind"].append(k); B["boss"].append(boss); B["dtype"].append(dtp)
            I["aid"].append(aid); I["gap"].append(tb - ta); I["fight"].append(fg)
            I["src"].append(ss); I["tgt"].append(ts); I["pl"].append(pl)
        pp.clear()
        for u in gone:                       # no later pair can reach a unit forgotten before now
            u.st = u.sid = u.ssg = u.sca = None
            u.det = u.dek = u.des = u.dec = None
            u.dbase = u.dlag = u.dkeep = None
        gone.clear()
        if not final:
            prune(now - 3 * GRACE)

    with open(path, "rb") as f:
        for raw in f:
            c1 = raw.find(b",")
            c2 = raw.find(b",", c1 + 1)
            typ = raw[c1 + 1:c2] if c2 > 0 else raw[c1 + 1:].rstrip()
            if typ == b"EFFECT_CHANGED":
                p = raw.split(b",", 17)
                if len(p) < 17:
                    continue
                tgt = p[16].rstrip()
                if tgt == b"*":
                    tgt = p[6]
                u = units.get(tgt)
                if u is None:
                    continue
                ms = int(p[0])
                if dying:
                    flush(ms)
                    u = units.get(tgt)
                    if u is None:
                        continue
                idb = p[5]
                g = gid_of.get(idb)
                if g is None:
                    g = gid_for(idb)
                caster = p[6]
                cu = units.get(caster)
                cser = cu.ser if cu is not None else -1
                key = (idb, caster)
                ch = p[2]
                if ch == b"FADED":
                    if key in u.cop:
                        cser = u.cop.pop(key)
                        if fbit is not None:
                            fown(u, g, cser, -1)
                        c = u.cnt[g] - 1
                        if c:
                            u.cnt[g] = c
                        else:
                            del u.cnt[g]
                            u.pend[g] = (ms, cser, episode(u, g))
                            pending_units.add(u)
                else:
                    if key not in u.cop:
                        u.cop[key] = cser
                        if fbit is not None:
                            fown(u, g, cser, 1)
                        c = u.cnt.get(g, 0)
                        u.cnt[g] = c + 1
                        if c == 0:
                            tp = u.pend.pop(g, None)
                            if tp is None:
                                log_change(u, ms, g, 1, cser)
                            elif ms - tp[0] > GRACE:
                                log_change(u, tp[0], g, -1, tp[1])
                                if tp[2]:
                                    eres[tp[2]] = False
                                log_change(u, ms, g, 1, cser)
                            elif tp[2]:
                                eres[tp[2]] = (True, cser)
                    if in_combat and ch == b"GAINED" and not (u.kind == 2 and u.owner is not None):
                        if caster == tgt:
                            ck = 0
                        elif cu is None:
                            ck = 3
                        elif cu.kind == 1:
                            ck = 1
                        elif cu.comp:
                            ck = 5                 # a companion, never the target's self
                        elif cu.owner is None:
                            ck = 2
                        elif cu.owner == tgt:
                            ck = 0                 # the target's own pet
                        else:
                            ow = units.get(cu.owner)
                            ck = 2 if ow is not None and ow.kind != 1 and not ow.comp else 4
                        if u.kind == 1:
                            who[(g, 0, ck)] += 1
                        else:                      # counted at the end, if the unit was ever a pair's target
                            u.who[(g, ck)] = u.who.get((g, ck), 0) + 1
                        gid_ids[(g, int(idb))] += 1
            elif typ == b"COMBAT_EVENT":
                c3 = raw.find(b",", c2 + 1)
                res = raw[c2 + 1:c3]
                k = KIND.get(res)
                if k is None:
                    if res in DEATHS:
                        p = raw.rstrip().split(b",")
                        dead = p[19] if len(p) > 19 and p[19] != b"*" else p[9]
                        if dead in units and dead not in dying:
                            dying[dead] = int(p[0])
                        continue
                    if fbit is None or res not in VKIND:
                        continue
                if not in_combat:
                    continue
                p = raw.rstrip().split(b",")
                if len(p) < 29:
                    continue
                su = units.get(p[9])
                tu = units.get(p[19])
                if fbit is not None and tu is not None and su is not None and tu.kind == 2 and tu.owner is None and tu.boss:
                    a_uid = p[9] if su.kind == 1 else su.owner
                    au = su if su.kind == 1 else (units.get(su.owner) if su.owner is not None else None)
                    if au is not None and au.kind == 1:
                        ms = int(p[0])
                        val = int(p[5])
                        vk = VKIND[res]
                        dt = DMG_TYPES.get(p[3], 255)
                        VT[(cur, vk, dt)] += val
                        if vq:
                            drain(ms, False)
                        ma, pa = state2(au, a_uid, ms, 0)
                        mt, pt = state2(tu, p[19], ms, 1)
                        oa = au.fbm.get(au.ser, 0) & ma
                        ot = tu.fbm.get(au.ser, 0) & mt
                        if pa or pt:
                            vq.append((ms, (cur, vk, dt, val, ma, mt, oa, ot), list(pa), list(pt), au.ser))
                        else:
                            account(cur, vk, dt, val, ma, mt, oa, ot)
                        sp = VS.get(cur)
                        if sp is None:
                            VS[cur] = [ms, ms]
                        else:
                            sp[1] = ms
                if k is None:
                    continue
                if su is None or tu is None or su.kind != 1 or tu.kind != 2 or tu.owner is not None:
                    continue
                ms = int(p[0])
                if dying:
                    flush(ms)
                    su = units.get(p[9])
                    tu = units.get(p[19])
                    if su is None or tu is None:
                        continue
                hits_seen += 1
                val = int(p[5])
                if val <= 0 or p[6] != b"0" or p[25] != b"0":
                    continue
                mg = p[11]
                st = p[12]
                mxm = mg[mg.find(b"/") + 1:]
                mxs = st[st.find(b"/") + 1:]
                if su in pending_units:
                    settle(su, ms)
                if tu in pending_units:
                    settle(tu, ms)
                th = p[20]
                sl = th.find(b"/")
                try:
                    thp = int(th[:sl]) / max(int(th[sl + 1:]), 1)
                except ValueError:
                    thp = -1.0
                key = (su.ser, p[8], tu.ser, k)
                prev = last.get(key)
                last[key] = (ms, val, mxm, mxs, cur, thp, su.mask, tu.mask)
                if (prev is not None and prev[4] == cur and 0 < ms - prev[0] <= MAX_GAP
                        and prev[2] == mxm and prev[3] == mxs):
                    if su.dead >= prev[0] or tu.dead >= prev[0]:
                        dropped += 1
                        continue
                    tu.tgt = True
                    pp.append((su.ser, tu.ser, prev[0], ms, math.log(val / prev[1]), k, tu.boss, int(p[8]), cur,
                               DMG_TYPES.get(p[3], 255), prev[5], prev[6], prev[7], su.pl))
            elif typ == b"ABILITY_INFO":
                if names is None:
                    row = _csv(raw)
                    all_names[row[2].encode()] = row[3]
            elif typ == b"PLAYER_INFO":
                if in_combat and cur >= 0:
                    c3 = raw.find(b",", c2 + 1)
                    pid = player_of.get(raw[c2 + 1:c3])
                    if pid is not None:
                        members[cur].add(pid)
            elif typ == b"UNIT_ADDED":
                row = _csv(raw)
                uid = row[2].encode()
                forget(uid, int(row[0]))
                if row[3] == "PLAYER":
                    ident = row[11] or row[10]
                    if not ident or row[12] == "0":
                        ident = ("anon", session, row[5])
                        pk = f"anon|{logname}|{session}|{row[5]}"
                    else:
                        pk = "acct|" + ident
                    pl = plist.get(pk)
                    if pl is None:
                        pl = plist[pk] = len(plist)
                    u = Unit(1, None, 0, len(ulist), pl)
                    player_of[uid] = ident
                else:
                    owner = row[15].encode()
                    u = Unit(2, owner if owner != b"0" else None, 1 if row[7] == "T" else 0, len(ulist))
                    u.comp = len(row) > 16 and row[16] == "COMPANION"
                units[uid] = u
                ulist.append(u)
            elif typ == b"UNIT_CHANGED":
                row = _csv(raw)
                u = units.get(row[2].encode())
                if u is not None and u.kind == 2:
                    owner = row[10].encode()
                    u.owner = owner if owner != b"0" else None
                    if len(row) > 11:
                        u.comp = u.comp or row[11] == "COMPANION"     # a companion stays one
            elif typ == b"UNIT_REMOVED":
                uid = raw[c2 + 1:].strip()
                forget(uid, int(raw[:c1]))
                player_of.pop(uid, None)
            elif typ == b"BEGIN_COMBAT":
                ms = int(raw[:c1])
                if cur >= 0 and ms - last_end <= RESUME and fights[cur]["session"] == session:
                    in_combat = True
                else:
                    process(False, ms)
                    last.clear()
                    cur = len(fights)
                    fights.append({"start": ms, "end": ms, "session": session, "version": version,
                                   "zone_id": zone[0], "zone": zone[1], "difficulty": zone[2]})
                    members.append(set())
                    in_combat = True
            elif typ == b"END_COMBAT":
                last_end = int(raw[:c1])
                if cur >= 0:
                    fights[cur]["end"] = last_end
                in_combat = False
            elif typ == b"ZONE_CHANGED":
                row = _csv(raw)
                zone = (row[2], row[3], row[4])
                zms = int(row[0])
                for uid in [x for x, v in units.items() if v.kind == 2]:
                    forget(uid, zms)
            elif typ == b"BEGIN_LOG":
                process(True, 0)
                last.clear()
                for uid in list(units):
                    forget(uid, 0)
                units.clear()
                player_of.clear()
                dying.clear()
                pending_units.clear()
                row = _csv(raw)
                session += 1
                nv = row[6] if len(row) > 6 else ""
                if nv != version:
                    gid_of.clear()              # ids are keyed by the names of the version in force
                version = nv
                in_combat = False
                last_end = -10**12
    process(True, 0)
    for u in ulist:                          # the target side counts only units some pair hit
        if u.tgt and u.who:
            for (g, ck), n in u.who.items():
                who[(g, 1, ck)] += n

    for i, fg in enumerate(fights):
        fg["members"] = len(members[i])

    def arr(store, name, dt):
        a = store.get(name)
        return np.frombuffer(a, dtype=dt).copy() if a is not None and len(a) else np.zeros(0, dt)
    out = {
        "lr": arr(P, "lr", np.float32), "thp": arr(P, "thp", np.float32),
        "kind": arr(B, "kind", np.int8), "boss": arr(B, "boss", np.int8), "dtype": arr(B, "dtype", np.uint8),
        "aid": arr(I, "aid", np.int32), "gap": arr(I, "gap", np.int32), "fight": arr(I, "fight", np.int32),
        "src": arr(I, "src", np.int32), "tgt": arr(I, "tgt", np.int32), "pl": arr(I, "pl", np.int32),
        "z_pair": arr(I, "z_pair", np.int32), "z_col": arr(I, "z_col", np.int32),
        "z_sg": arr(B, "z_sg", np.int8), "z_own": arr(B, "z_own", np.int8),
        "u_pair": arr(I, "u_pair", np.int32), "u_col": arr(I, "u_col", np.int32),
    }
    if fbit is not None:
        for name, ms_, n in (("m0", M0, len(fbit[0])), ("m1", M1, len(fbit[1]))):
            w = max(1, (n + 63) // 64)
            a = np.zeros((len(ms_), w), dtype=np.uint64)
            for i, m in enumerate(ms_):
                j = 0
                while m:
                    a[i, j] = m & 0xFFFFFFFFFFFFFFFF
                    m >>= 64
                    j += 1
            out[name] = a
        out["vt"] = np.array([[f, c, t, v] for (f, c, t), v in VT.items()], dtype=np.int64).reshape(-1, 4)
        out["vo"] = np.array([[f, s, b, o, c, t, v] for (f, s, b, o, c, t), v in VO.items()], dtype=np.int64).reshape(-1, 7)
        out["vs"] = np.array([[f, a, b] for f, (a, b) in VS.items()], dtype=np.int64).reshape(-1, 3)
        out["vc"] = np.array([[f, i, o, c, t, v] for (f, i, o, c, t), v in VC.items()], dtype=np.int64).reshape(-1, 6)
    if decoys:
        out.update({"d_pair": arr(I, "d_pair", np.int32), "d_col": arr(I, "d_col", np.int32),
                    "d_sg": arr(B, "d_sg", np.int8), "d_own": arr(B, "d_own", np.int8),
                    "d_draw": arr(B, "d_draw", np.int8), "d_type": arr(B, "d_type", np.int8)})
    players = [hashlib.sha256(salt + k.encode("utf-8")).hexdigest()[:16] for k in plist]
    meta = {
        "keys": keys,
        "who": [[g, s, c, n] for (g, s, c), n in who.items()],
        "ids": [[g, i, n] for (g, i), n in gid_ids.items()],
        "names": [[g, nm, n] for (g, nm), n in gid_names.items()],
        "players": players,
        "hits": hits_seen, "dropped": dropped, "fights": fights, "decoys": decoys,
    }
    return out, meta


if __name__ == "__main__":
    import time
    t0 = time.time()
    out, meta = scan(sys.argv[1], sys.argv[3], decoys=int(sys.argv[4]) if len(sys.argv) > 4 else 0,
                     salt=os.urandom(16))
    np.savez_compressed(sys.argv[2] + ".npz", **out)
    with open(sys.argv[2] + ".json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh)
    print(os.path.basename(sys.argv[2]), len(out["lr"]), "pairs", len(out["z_pair"]), "differences",
          len(out["u_pair"]), "uncertain", len(meta["keys"]), "keys", round(time.time() - t0, 1), "s")
