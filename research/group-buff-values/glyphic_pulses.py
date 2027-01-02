"""Resonating Glyphic's strength at each pulse: 1 - the health the log shows on the glyphic (its buff is written again about
every second). The logged health runs down as players damage the glyphic, and its own heal grows from almost nothing to its
most as it does. Writes data/_glyphic_pulses.pkl: log -> [(session, ms, glyphic's unit id, strength)], one per pulse; no
names. glyphic_strength.py reads it. Usage: glyphic_pulses.py [workers]"""
import json
import os
import pickle
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
from local_inputs import splits  # noqa: E402


def work(name):
    session, last, out = -1, None, []
    with open(os.path.join(splits(), name), "rb") as fh:
        for line in fh:
            if b"BEGIN_LOG" in line[:40]:
                session += 1
                continue
            if b",194207," not in line:
                continue
            p = line.split(b",", 8)
            if p[1] != b"EFFECT_CHANGED" or p[2] == b"FADED" or p[5] != b"194207":
                continue
            key = (session, int(p[0]), p[6])
            if key == last:
                continue                      # one pulse writes a line per player
            last = key
            cur, top = p[7].split(b"/")
            out.append((session, int(p[0]), int(p[6]), 1 - int(cur) / max(int(top), 1)))
    return name, out


if __name__ == "__main__":
    with open(os.path.join(DATA, "_scanned.json"), encoding="utf-8") as fh:
        logs = json.load(fh)["logs"]
    splits()              # before the pool starts: a worker that stops on a missing folder leaves the pool waiting for ever
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as pool:
        res = {k: v for k, v in pool.map(work, logs, chunksize=1) if v}
    with open(os.path.join(DATA, "_glyphic_pulses.pkl"), "wb") as fh:
        pickle.dump(res, fh)
    print(len(res), "logs,", sum(map(len, res.values())), "pulses")
