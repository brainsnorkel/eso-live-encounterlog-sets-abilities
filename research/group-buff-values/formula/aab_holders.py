"""Who holds the Nightblade Class Mastery Above and Beyond (263605): the
game's text, "Increases your maximum Critical Damage and Healing by 30%",
puts their critical cap at 155%. PLAYER_INFO's first list (long-term
effects) names it. Players are keyed exactly as scan.py keys them (salted
hash of the handle, or of the name, or an anonymous key per session), so the
result joins the survey's player table. Reads only the paper's logs
(data/_scanned.json). Output: out_aab.json, {log name: {key: 0 or 1}} for
every player seen in a PLAYER_INFO line, 1 when any of their lines lists
263605. Prints no names."""
import csv
import io
import json
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
SURVEY = os.path.dirname(HERE)
sys.path.insert(0, SURVEY)
from local_inputs import salt, splits  # noqa: E402
from scan import _anon  # noqa: E402

AAB = b"263605"


def work(name):
    path = os.path.join(splits(), name)
    session = -1
    keys = {}       # unit id -> key
    held = {}       # key -> 0/1
    with open(path, "rb") as fh:
        for raw in fh:
            head = raw[:40]
            if b",PLAYER_INFO," in head:
                parts = raw.split(b",", 3)
                k = keys.get(parts[2])
                if k is None:
                    continue
                first = raw[raw.find(b"[") + 1:raw.find(b"]")]
                has = 1 if AAB in first.split(b",") else 0
                held[k] = max(held.get(k, 0), has)
            elif b",UNIT_ADDED," in head:
                row = next(csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))
                if row[3] == "PLAYER":
                    key = row[11] or row[10]
                    if not key or row[12] == "0":
                        key = f"anon:{os.path.basename(path)}:{session}:{row[5]}"
                    keys[row[2].encode()] = _anon(key)
            elif b",BEGIN_LOG," in head:
                session += 1
    return os.path.splitext(name)[0], held


if __name__ == "__main__":
    names = json.load(open(os.path.join(SURVEY, "data", "_scanned.json"), encoding="utf-8"))["logs"]
    out = {}
    splits(), salt()      # before the pool starts: a worker that stops on a missing one leaves the pool waiting for ever
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as pool:
        for base, held in pool.imap_unordered(work, names):
            out[base] = held
    json.dump(out, open(os.path.join(HERE, "out_aab.json"), "w", encoding="utf-8"), sort_keys=True)
    n = sum(len(v) for v in out.values())
    h = sum(sum(v.values()) for v in out.values())
    print(f"{len(out)} logs, {n} player-logs, {h} holding Above and Beyond")
