"""A second, light pass over the raw logs for the status knife (status_knife.py reads the result).

The status knife is the scribed Traveling Knife with the Assassin's Misery signature script. The
game's text for that script on the knife is "Increases the chance to apply status effects on
enemies by <<1>> for <<2>>", and the effect it leaves on the enemy hit is ability 217353, which
the client's own table names "Misery Knife". A log writes it under the thrower's name for the
skill (Sundering Knife, Shattering Knife, ...), so it is followed here by id, not by name.

What the pass adds to the scan, per log (data_knife/<log>.npz and .json):

  per hit    one row for every row of the scan's hits, in the same order ('ms', 'aid' and 'val'
             are kept so that knife_join.py can prove the two line up): 'mis' the copies of
             217353 standing on the target at the hit, 'own' whether the attacker's own copy is
             one of them, 'dt' the milliseconds since 217353 was last put on the target or renewed,
             'chill' whether the Chilled status effect stood on the target (see below)
  holders    the players whose PLAYER_INFO lists the Warden Class Mastery Wild Adaptation (263520:
             "Gain <<1>> Weapon and Spell Damage for each status effect on your target")
  throws     (fight, player) -> times the player put 217353 on a boss
  scripts    (player) -> the knife's other effect ids seen from them (which scripts they run)
  apps       (fight, player, state) -> status effects the player put on a boss or renewed there,
             one count per status, and the player's direct hits and ticks on bosses, where state
             is 0 no copy of 217353 on the target, 1 someone else's, 2 the player's own

Chilled. The scan follows an effect by the name the log gives it, and the game named this status
effect "Chill" up to game version 12.0 and "Chilled" from 12.1 (ids 95136 the effect, 21481 its
damage), so the scan's Chilled bit is empty in three logs of four. This pass follows the two ids
under either name, with its own count of copies: a copy per caster, open from GAINED or UPDATED
to FADED, and still counted for CHILL_GRACE_MS after the last one closes (a renewal is written as
FADED, the hit, then GAINED a millisecond or two later). In the 12.1 logs, where both exist,
status_knife.py compares it with the scan's bit.

A player is the scan's index (the order of first appearance), found the same way without the
hash. Nothing here reads a name into the output: no unit name is kept, and a player's key is
used in memory only to number the players.

Usage: knife_scan.py [workers]
"""
import csv
import io
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from local_inputs import splits  # noqa: E402
from watch import STATUS  # noqa: E402

OUT = os.path.join(HERE, "data_knife")
MISERY = b"217353"
WILD = b"263520"
# the knife's other effects, by the client's names: signature and affix scripts
SCRIPT_IDS = {b"217358": "Opportunistic Knife", b"219719": "Lingering Knife", b"219720": "Lingering Knife",
              b"217357": "Leeching Knife", b"217355": "Defensive Knife", b"217356": "Parrying Knife",
              b"217478": "Snaring Knife", b"217354": "Ruffian", b"217341": "Major Prophecy", b"217360": "Major Savagery",
              b"217363": "Minor Expedition", b"218988": "Minor Berserk", b"218989": "Minor Vulnerability",
              b"218990": "Minor Maim", b"218991": "Minor Lifesteal", b"218992": "Minor Uncertainty",
              b"218993": "Increased Damage Taken", b"45902": "Off Balance",
              b"217479": "class", b"217480": "class", b"217482": "class", b"217483": "class", b"217500": "class",
              b"217501": "class", b"217502": "class", b"217503": "class", b"217504": "class", b"217505": "class",
              b"217506": "class", b"217507": "class", b"217508": "class", b"217509": "class",
              b"221460": "class", b"221461": "class", b"221462": "class"}
KIND = {b"DAMAGE": 0, b"CRITICAL_DAMAGE": 1, b"DOT_TICK": 2, b"DOT_TICK_CRITICAL": 3,
        b"BLOCKED_DAMAGE": 4, b"DAMAGE_SHIELDED": 5}
RESUME_MS = 1000
ROW = np.dtype([("ms", "i8"), ("aid", "i4"), ("val", "i4"), ("mis", "u1"), ("own", "u1"), ("dt", "i4"), ("chill", "u1")])
STATUS_INDEX = {n: i for i, n in enumerate(STATUS)}
CHILLED = STATUS_INDEX["Chilled"]
CHILL_IDS = {b"95136", b"21481"}      # the Chilled status effect and its damage, under either name
CHILL_GRACE_MS = 100


def _csv(raw):
    return next(csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))


def scan_log(path):
    units = {}                    # unit id -> [1 player / 2 other, owner, boss, index]
    player_index = {}             # a player's key -> index (memory only)
    n_players = 0
    n_monsters = 0
    status_ids = {}               # ability id -> index into STATUS
    misery = {}                   # monster unit id -> {caster unit id: ms last put on or renewed}
    chill = {}                    # monster unit id -> {caster unit id} with a copy of Chilled standing
    chill_closed = {}             # monster unit id -> ms the last copy closed
    rows = []
    holders = set()
    seen_info = set()
    throws = {}                   # (fight, player) -> count
    scripts = {}                  # player -> {script name: count}
    apps = {}                     # (fight, player, state) -> [direct hits, ticks, 8 status counts]
    last_app = {}                 # (caster uid, target uid, status) -> ms of the last counted application
    knife_cast = {}               # castTrackId -> caster uid, for the knife's own casts
    session = -1
    in_combat = False
    last_end = -10**12
    cur = -1
    n_fights = 0
    fight_session = {}
    base = os.path.basename(path)

    def owner_player(uid):
        u = units.get(uid)
        if u is not None and u[0] == 2 and u[1] is not None:
            u = units.get(u[1])
        return u[3] if u is not None and u[0] == 1 else -1

    def state_of(tgt, src_uid):
        d = misery.get(tgt)
        if not d:
            return 0
        return 2 if src_uid in d else 1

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
                si = status_ids.get(aid)
                if aid != MISERY and si is None and aid not in SCRIPT_IDS:
                    continue
                tgt = p[16].rstrip()
                if tgt == b"*":
                    tgt = p[6]
                if aid == MISERY:
                    u = units.get(tgt)
                    if u is None or u[0] != 2:
                        continue
                    d = misery.get(tgt)
                    if p[2] == b"FADED":
                        if d is not None:
                            d.pop(p[6], None)
                    else:
                        if d is None:
                            d = misery[tgt] = {}
                        d[p[6]] = int(p[0])
                        if p[2] == b"GAINED" and in_combat and u[2]:
                            who = owner_player(p[6])
                            if who >= 0:
                                throws[(cur, who)] = throws.get((cur, who), 0) + 1
                    continue
                if si == CHILLED:
                    u = units.get(tgt)
                    if u is not None and u[0] == 2:
                        d = chill.get(tgt)
                        if p[2] == b"FADED":
                            if d:
                                d.discard(p[6])
                                if not d:
                                    chill_closed[tgt] = int(p[0])
                        else:
                            if d is None:
                                d = chill[tgt] = set()
                            d.add(p[6])
                if p[2] == b"FADED" or not in_combat:
                    continue
                if si is not None:
                    u = units.get(tgt)
                    if u is None or u[0] != 2 or not u[2]:
                        continue
                    ms = int(p[0])
                    k = (p[6], tgt, si)
                    if last_app.get(k) == ms:
                        continue                      # GAINED and UPDATED of one application
                    last_app[k] = ms
                    who = owner_player(p[6])
                    if who < 0:
                        continue
                    su = units.get(p[6])
                    src_uid = su[1] if su is not None and su[0] == 2 and su[1] is not None else p[6]
                    key = (cur, who, state_of(tgt, src_uid))
                    a = apps.get(key)
                    if a is None:
                        a = apps[key] = [0] * 10
                    a[2 + si] += 1
                elif p[2] == b"GAINED":
                    # one of the knife's own script effects: only under a knife's cast, or by its id alone
                    name = SCRIPT_IDS[aid]
                    if name == "Off Balance" and p[4] not in knife_cast:
                        continue
                    who = owner_player(p[6])
                    if who >= 0:
                        d = scripts.setdefault(who, {})
                        d[name] = d.get(name, 0) + 1
            elif typ == b"COMBAT_EVENT":
                c3 = raw.find(b",", c2 + 1)
                k = KIND.get(raw[c2 + 1:c3])
                if k is None or not in_combat:
                    continue
                p = raw.rstrip().split(b",")
                if len(p) < 29:
                    continue
                su = units.get(p[9])
                tu = units.get(p[19])
                if su is None or tu is None or tu[0] != 2 or tu[1] is not None:
                    continue
                src_uid = p[9]
                if su[0] == 2:
                    if su[1] is None:
                        continue
                    src_uid = su[1]
                    su = units.get(src_uid)
                    if su is None or su[0] != 1:
                        continue
                ms = int(p[0])
                tgt = p[19]
                d = misery.get(tgt)
                if d:
                    mis = min(len(d), 255)
                    own = 1 if src_uid in d else 0
                    dt = ms - max(d.values())
                else:
                    mis, own, dt = 0, 0, -1
                ch = 1 if chill.get(tgt) or ms - chill_closed.get(tgt, -10**9) <= CHILL_GRACE_MS else 0
                rows.append((ms, int(p[8]), int(p[5]), mis, own, dt, ch))
                if tu[2]:
                    key = (cur, su[3], 2 if own else 1 if mis else 0)
                    a = apps.get(key)
                    if a is None:
                        a = apps[key] = [0] * 10
                    a[0 if k in (0, 1, 4, 5) else 1] += 1
            elif typ == b"BEGIN_CAST":
                p = raw.split(b",", 7)
                if len(p) > 6 and p[4] != b"0" and p[5] in KNIFE_CASTS:
                    knife_cast[p[4]] = p[6]
            elif typ == b"ABILITY_INFO":
                row = _csv(raw)
                aid = row[2].encode()
                if aid in CHILL_IDS:
                    status_ids[aid] = CHILLED
                elif row[3] != "Chilled":             # another effect of that name is not the status effect
                    si = STATUS_INDEX.get(row[3])
                    if si is not None:
                        status_ids[aid] = si
            elif typ == b"PLAYER_INFO":
                c3 = raw.find(b",", c2 + 1)
                u = units.get(raw[c2 + 1:c3])
                if u is None or u[0] != 1:
                    continue
                i = raw.find(b"[", c3)
                j = raw.find(b"]", i)
                if 0 < i < j:
                    seen_info.add(u[3])
                    if WILD in raw[i + 1:j].split(b","):
                        holders.add(u[3])
            elif typ == b"UNIT_ADDED":
                row = _csv(raw)
                uid = row[2].encode()
                misery.pop(uid, None)
                chill.pop(uid, None)
                chill_closed.pop(uid, None)
                if row[3] == "PLAYER":
                    key = row[11] or row[10]
                    if not key or row[12] == "0":
                        key = f"anon:{base}:{session}:{row[5]}"
                    idx = player_index.get(key)
                    if idx is None:
                        idx = player_index[key] = n_players
                        n_players += 1
                    units[uid] = [1, None, 0, idx]
                else:
                    owner = row[15].encode()
                    units[uid] = [2, owner if owner != b"0" else None, 1 if row[7] == "T" else 0, n_monsters]
                    n_monsters += 1
            elif typ == b"UNIT_CHANGED":
                row = _csv(raw)
                u = units.get(row[2].encode())
                if u is not None and u[0] == 2:
                    owner = row[10].encode()
                    u[1] = owner if owner != b"0" else None
            elif typ == b"UNIT_REMOVED":
                uid = raw[c2 + 1:].strip()
                misery.pop(uid, None)
                chill.pop(uid, None)
                chill_closed.pop(uid, None)
                units.pop(uid, None)
            elif typ == b"BEGIN_COMBAT":
                ms = int(raw[:c1])
                if cur >= 0 and ms - last_end <= RESUME_MS and fight_session[cur] == session:
                    in_combat = True
                else:
                    cur = n_fights
                    fight_session[cur] = session
                    n_fights += 1
                    in_combat = True
            elif typ == b"END_COMBAT":
                last_end = int(raw[:c1])
                in_combat = False
            elif typ == b"ZONE_CHANGED":
                for uid in [u for u, v in units.items() if v[0] == 2]:
                    misery.pop(uid, None)
                    chill.pop(uid, None)
                    chill_closed.pop(uid, None)
                    units.pop(uid, None)
            elif typ == b"BEGIN_LOG":
                session += 1
                units.clear()
                misery.clear()
                chill.clear()
                chill_closed.clear()
                last_app.clear()
                knife_cast.clear()
                in_combat = False
                last_end = -10**12
    hits = np.array(rows, dtype=ROW) if rows else np.zeros(0, dtype=ROW)
    meta = {"log": base, "fights": n_fights, "players": n_players,
            "holders": sorted(holders), "seen_info": sorted(seen_info),
            "throws": [[k[0], k[1], v] for k, v in throws.items()],
            "scripts": {str(k): v for k, v in scripts.items()},
            "apps": [[k[0], k[1], k[2]] + v for k, v in apps.items()]}
    return hits, meta


# the knife's castable ids (the client's table: every "... Knife" a player can slot)
KNIFE_CASTS = {b"217340", b"217473", b"217872", b"232112", b"217346", b"217347", b"217359", b"217348", b"219705"}


def work(path):
    base = os.path.splitext(os.path.basename(path))[0]
    t = time.time()
    try:
        hits, meta = scan_log(path)
    except Exception as exc:  # report and carry on
        return base, -1, repr(exc), 0.0
    np.savez_compressed(os.path.join(OUT, base + ".npz"), hits=hits)
    with open(os.path.join(OUT, base + ".json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh)
    return base, len(hits), meta["fights"], time.time() - t


if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(HERE, "data", "_scanned.json"), encoding="utf-8") as fh:
        names = json.load(fh)["logs"]
    paths = [os.path.join(splits(), n) for n in names]
    paths.sort(key=os.path.getsize, reverse=True)
    print(len(paths), "logs to scan", flush=True)
    t0 = time.time()
    total, bad = 0, []
    with Pool(workers) as pool:
        for i, (base, n, nf, dt) in enumerate(pool.imap_unordered(work, paths)):
            if n < 0:
                bad.append((base, nf))
            else:
                total += n
            if (i + 1) % 80 == 0:
                print(i + 1, "done", total, "hits", round(time.time() - t0), "s", flush=True)
    print("finished:", len(paths) - len(bad), "logs", total, "hits", round(time.time() - t0), "s")
    for b in bad:
        print("FAILED", b)
