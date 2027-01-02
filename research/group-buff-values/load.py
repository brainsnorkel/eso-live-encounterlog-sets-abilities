"""Put every scanned log into one table of hits and one table of fights.

load() -> (hits, fights, logs)
  hits   structured array: the scan's fields plus 'log', 'gf' (index into
         fights) and 'gs' (a player within one log: index into players)
  fights list of dicts, each with its log, zone, difficulty, version, size
         class, duration, boss damage and context
  logs   list of log names
"""
import glob
import json
import os

import numpy as np
from numpy.lib import recfunctions as rfn

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CACHE = os.path.join(DATA, "_all_hits.npy")
CACHE_META = os.path.join(DATA, "_all_meta.json")

TRIALS = {"Hel Ra Citadel", "Aetherian Archive", "Sanctum Ophidia", "Maw of Lorkhaj",
          "Halls of Fabrication", "Asylum Sanctorium", "Cloudrest", "Sunspire", "Kyne's Aegis",
          "Rockgrove", "Dreadsail Reef", "Sanity's Edge", "Lucent Citadel", "Ossein Cage"}


def size_class(n):
    return "solo" if n <= 1 else "small" if n <= 4 else "large"


def scans_the_list_does_not_name(paths):
    """How many of the scans are of a log that data/_scanned.json does not name.

    build() reads every scan in the folder. run_scan.py scans the logs of the list and then writes the list again
    with the logs it scanned, so after a scan of part of the list (its limit, or a list somebody shortened) the
    folder still holds the scans of the logs left out. They would go into every table beside the new ones, though
    they may be of an earlier scan.py or under another salt, and formula/aab_holders.py, which reads the list, would
    not have looked at their players. build() stops on any. The scans behind the paper's version 0.8 and their list
    name the same 406 logs. A folder with no list is read as it is: run_scan.py never made its scans.
    """
    try:
        with open(os.path.join(DATA, "_scanned.json"), encoding="utf-8") as fh:
            named = {os.path.splitext(name)[0] for name in json.load(fh)["logs"]}
    except FileNotFoundError:
        return 0
    return sum(os.path.splitext(os.path.basename(p))[0] not in named for p in paths)


def build():
    paths = sorted(p for p in glob.glob(os.path.join(DATA, "*.npz")))
    extra = scans_the_list_does_not_name(paths)
    if extra:
        raise SystemExit(f"data/ holds {extra} scans of logs that data/_scanned.json does not name: move them out, or "
                         "name their logs in the list and scan again (README.md, Running the survey)")
    parts, fights, logs, players = [], [], [], []
    for li, p in enumerate(paths):
        base = os.path.splitext(os.path.basename(p))[0]
        with open(os.path.join(DATA, base + ".json"), encoding="utf-8") as fh:
            meta = json.load(fh)
        h = np.load(p)["hits"]
        logs.append(base)
        f0 = len(fights)
        p0 = len(players)
        heal = {}
        for f, pl, v in meta["heal"]:
            heal.setdefault(f, {})[pl] = v
        taunt = {}
        for f, side, bit, src, n in meta["prov"]:
            pass
        mon = meta["monsters"]
        for fi, f in enumerate(meta["fights"]):
            fights.append({
                "log": li, "local": fi, "start": f["start"], "end": f["end"],
                "dur": (f["end"] - f["start"]) / 1000.0, "epoch": f["epoch"],
                "version": f["version"], "zone": f["zone"], "zone_id": f["zone_id"],
                "difficulty": f["difficulty"], "members": len(f["members"]),
                "size": size_class(len(f["members"])), "deaths": f["deaths"],
                "trial": f["zone"] in TRIALS,
            })
        for pl in meta["players"]:
            players.append({"log": li, "key": pl["key"], "class": pl["class"], "local": pl["local"],
                            "anon": pl["anon"]})
        if len(h):
            h = h[h["fight"] >= 0]
            extra = np.zeros(len(h), dtype=[("log", "i4"), ("gf", "i4"), ("gs", "i4")])
            extra["log"] = li
            extra["gf"] = h["fight"] + f0
            extra["gs"] = h["src"] + p0
            parts.append(rfn.merge_arrays((h, extra), flatten=True, usemask=False))
            # boss damage and names per fight
            for fi in np.unique(h["fight"]):
                sel = h[(h["fight"] == fi)]
                fg = fights[f0 + int(fi)]
                fg["dmg"] = int(sel["val"].sum())
                bsel = sel[sel["boss"] == 1]
                fg["boss_dmg"] = int(bsel["val"].sum())
                if len(bsel):
                    t, inv = np.unique(bsel["tgt"], return_inverse=True)
                    tot = np.bincount(inv, weights=bsel["val"])
                    top = int(t[np.argmax(tot)])
                    fg["boss"] = mon[top][1]
                    fg["boss_tmax"] = int(bsel["tmax"][bsel["tgt"] == top].max())
                fg["sources"] = int(len(np.unique(sel["src"])))
    hits = np.concatenate(parts)
    np.save(CACHE, hits)
    with open(CACHE_META, "w", encoding="utf-8") as fh:
        json.dump({"fights": fights, "logs": logs, "players": players}, fh)
    return hits, fights, logs, players


def load():
    if os.path.exists(CACHE) and os.path.exists(CACHE_META):
        hits = np.load(CACHE, mmap_mode="r")
        with open(CACHE_META, encoding="utf-8") as fh:
            m = json.load(fh)
        return hits, m["fights"], m["logs"], m["players"]
    return build()


if __name__ == "__main__":
    import collections
    import time
    t = time.time()
    hits, fights, logs, players = build()
    print(len(hits), "hits", len(fights), "fights", len(logs), "logs", len(players), "player-logs",
          round(time.time() - t), "s")
    c = collections.Counter((f["size"], f["difficulty"], f["trial"]) for f in fights if f.get("dmg"))
    for k, v in sorted(c.items()):
        print(k, v)
    print(collections.Counter(f["version"] for f in fights if f.get("dmg")))
