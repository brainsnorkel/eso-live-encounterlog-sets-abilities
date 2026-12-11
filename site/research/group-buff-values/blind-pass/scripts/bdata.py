"""Gather a folder of bscan.py outputs into one set of tables (saved as .npy
under <folder>/_all/, read back memory-mapped by the fit's workers).

columns  one per (side, key): side 0 on the attacker, 1 on the target; the key
         is the scan's (bscan.py, bnames.py): reading "id" "<id>", or
         "<id>|<name>" for an id renamed between game versions; reading
         "name" "<name>", or "#<id>" for an id variants of a skill share or
         that the file never names
pairs    lr, kind, dtype, boss, gap, thp, log, fight (global), src (global
         hitter unit: log * 2**20 + unit serial), pl (global player number:
         one per distinct salted key of the scan, numbered by first
         appearance over the logs in manifest order, within a log by the
         scan's player number (bscan.py's meta "players"); one salt per
         brun.py run, so one account is one player across the folder's
         logs; an anonymous player is one player per log and session), aid
entries  z_*: certain differences (pair, column, sign, made by the hitter)
         u_*: uncertain keys (pair, column)
         d_*: the decoys' certain differences (pair, the real column the decoy
              copies, sign, made by the hitter, draw, type 0 twin / 1 shadow /
              2 second shadow)
fights   one row per fight: log, members, size (size_class), zone, zone_id,
         difficulty, version, trial (its zone is in TRIALS), ctx (context()),
         start, end
half     per log, its half (0 or 1): the logs ranked by pair count (most first,
         ties by log number) and dealt A B B A A B B A ..., so the halves have
         about the same number of pairs and of big logs
who      per column: GAINED lines in combat by caster kind
         (0 self or the target's own pet, 1 a player, 2 a monster (a
         monster's summon too), 3 unknown, 4 another unit's pet (its owner a
         player or a companion, or not held), 5 a companion, as the log's
         reaction field calls it; bscan.py); on the target side, only on
         units some pair hit
names    names.json, per key in both readings (a key's two columns share
         it): the names its logs give the key's ids, each with how many
         times the scan met an id so named (once per log, and again after a
         change of game version); for the comparison after the list is fixed
         (bcompare.py names each key by them, a "#<id>" key and every key of
         reading "id" by them alone): nothing in the fit reads them

TRIALS is game knowledge, the one disclosed exception to the blind stages'
rule of none: the names of the trial zones, the paper's own list (load.py's
TRIALS, which its contexts in reach.py use; the same 14 names). It sets only
each fight's "trial" and, through it, "ctx": the contexts bvalue.py values
each find in, and with them bresult.py's ranking (by what a find returned in
"12 vet trial", then in "2-4 vet"). Nothing that decides which effects are
found reads either.
"""
import glob
import json
import os
import sys

import numpy as np

TRIALS = {"Hel Ra Citadel", "Aetherian Archive", "Sanctum Ophidia", "Maw of Lorkhaj",
          "Halls of Fabrication", "Asylum Sanctorium", "Cloudrest", "Sunspire", "Kyne's Aegis",
          "Rockgrove", "Dreadsail Reef", "Sanity's Edge", "Lucent Citadel", "Ossein Cage"}
PAIR_COLS = ("lr", "kind", "dtype", "boss", "gap", "thp", "aid")
DECOY_COLS = ("d_pair", "d_col", "d_sg", "d_own", "d_draw", "d_type")


def size_class(n):
    return "solo" if n <= 1 else "small" if n <= 4 else "large"


def context(size, difficulty, trial):
    """load.py / reach.py contexts."""
    if size == "large" and difficulty == "VETERAN" and trial:
        return "12 vet trial"
    if size == "large" and difficulty == "NORMAL" and trial:
        return "12 normal trial"
    if size == "small" and difficulty == "VETERAN" and not trial:
        return "2-4 vet"
    if size == "small" and difficulty == "NORMAL" and not trial:
        return "2-4 normal"
    if size == "solo" and difficulty != "NONE":
        return "solo instance"
    return ""


def halves(npairs):
    """Each log's half: ranked by pair count (most first, ties by log number), dealt A B B A A B B A ..."""
    rank = sorted(range(len(npairs)), key=lambda i: (-npairs[i], i))
    half = [0] * len(npairs)
    for r, i in enumerate(rank):
        half[i] = (0, 1, 1, 0)[r % 4]
    return half


def gather(folder):
    with open(os.path.join(folder, "_logs.json"), encoding="utf-8") as fh:
        run = json.load(fh)
    paths = [os.path.join(folder, "L%04d.npz" % i) for i in range(len(run["logs"]))]
    found = sorted(glob.glob(os.path.join(folder, "L*.npz")))
    if sorted(os.path.normcase(p) for p in paths) != [os.path.normcase(p) for p in found]:
        raise SystemExit("the scan folder does not hold exactly the run's logs")
    cols = {}
    names = []
    parts = {k: [] for k in PAIR_COLS + ("log", "fight", "src", "pl", "z_pair", "z_col", "z_sg", "z_own",
                                         "u_pair", "u_col") + DECOY_COLS}
    fights = []
    who = {}
    ids = {}
    id_names = {}
    players = {}
    base = 0
    hits = dropped = 0
    npairs = []
    decoys = run.get("decoys", 0)
    for li, p in enumerate(paths):
        d = np.load(p)
        with open(p[:-4] + ".json", encoding="utf-8") as fh:
            m = json.load(fh)
        if m.get("decoys", 0) != decoys:
            raise SystemExit("log %d was scanned with %s decoy draws, the run with %s" % (li, m.get("decoys"), decoys))
        n = len(d["lr"])
        npairs.append(n)
        hits += m["hits"]
        dropped += m["dropped"]
        loc = np.zeros(2 * max(len(m["keys"]), 1), dtype=np.int64)
        for g, key in enumerate(m["keys"]):
            for side in (0, 1):
                ck = (side, key)
                j = cols.get(ck)
                if j is None:
                    j = cols[ck] = len(names)
                    names.append(ck)
                loc[2 * g + side] = j
        pmap = np.array([players.setdefault(h, len(players)) for h in m["players"]] or [0], dtype=np.int64)
        f0 = len(fights)
        for f in m["fights"]:
            size = size_class(f["members"])
            trial = f["zone"] in TRIALS
            fights.append({"log": li, "members": f["members"], "size": size, "zone": f["zone"],
                           "zone_id": f["zone_id"], "difficulty": f["difficulty"], "version": f["version"],
                           "trial": trial, "ctx": context(size, f["difficulty"], trial),
                           "start": f["start"], "end": f["end"]})
        for g, side, ck, c in m["who"]:
            j = int(loc[2 * g + side])
            who.setdefault(j, [0] * 6)[ck] += c
        for g, aid, c in m["ids"]:
            ids.setdefault(m["keys"][g], {}).setdefault(aid, 0)
            ids[m["keys"][g]][aid] += c
        for g, nm, c in m["names"]:
            id_names.setdefault(m["keys"][g], {}).setdefault(nm, 0)
            id_names[m["keys"][g]][nm] += c
        for k in PAIR_COLS:
            parts[k].append(d[k])
        parts["log"].append(np.full(n, li, dtype=np.int32))
        parts["fight"].append(d["fight"].astype(np.int32) + f0)
        parts["src"].append(d["src"].astype(np.int64) + (li << 20))
        if n and d["pl"].min() < 0:
            raise SystemExit("log %d has a pair with no player" % li)
        parts["pl"].append(pmap[d["pl"]] if n else np.zeros(0, dtype=np.int64))
        parts["z_pair"].append(d["z_pair"].astype(np.int64) + base)
        parts["z_col"].append(loc[d["z_col"]])
        parts["z_sg"].append(d["z_sg"])
        parts["z_own"].append(d["z_own"])
        parts["u_pair"].append(d["u_pair"].astype(np.int64) + base)
        parts["u_col"].append(loc[d["u_col"]])
        if decoys:
            parts["d_pair"].append(d["d_pair"].astype(np.int64) + base)
            parts["d_col"].append(loc[d["d_col"]])
            for k in ("d_sg", "d_own", "d_draw", "d_type"):
                parts[k].append(d[k])
        base += n
    out = os.path.join(folder, "_all")
    os.makedirs(out, exist_ok=True)
    small = {"z_pair": np.int32, "z_col": np.int32, "u_pair": np.int32, "u_col": np.int32, "pl": np.int32,
             "d_pair": np.int32, "d_col": np.int32}
    for k, v in parts.items():
        if k in DECOY_COLS and not decoys:
            continue
        a = np.concatenate(v) if v else np.zeros(0)
        if k in small:
            a = a.astype(small[k])
        np.save(os.path.join(out, k + ".npy"), a)
    meta = {"columns": [[s, k] for s, k in names], "fights": fights, "logs": len(paths), "set": run["set"],
            "reading": run["reading"], "who": {str(j): v for j, v in who.items()}, "ids": ids,
            "pairs": base, "hits": hits, "dropped": dropped, "players": len(players), "decoys": decoys,
            "manifest": run.get("manifest", ""), "half": halves(npairs), "log_pairs": npairs}
    with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh)
    with open(os.path.join(out, "names.json"), "w", encoding="utf-8") as fh:
        json.dump(id_names, fh)
    return meta


if __name__ == "__main__":
    m = gather(sys.argv[1])
    print(sys.argv[1], m["logs"], "logs", m["pairs"], "pairs", len(m["columns"]), "columns", len(m["fights"]), "fights",
          m["players"], "players", m["dropped"], "pairs dropped across a death", "decoy draws", m["decoys"])
