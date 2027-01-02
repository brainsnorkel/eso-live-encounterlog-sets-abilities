"""Brutality, Sorcery, Savagery and Prophecy by game version: the share of
players' hits dealt with each standing on the attacker, and the first and last
day each was seen (out/sister_by_version.txt).

Review C found Sorcery and Prophecy missing from the 12.1 logs; this is the
count behind that sentence.

Run: python -X utf8 sister_by_version.py
"""
import datetime
import os
import re

import numpy as np

from load import load
from watch import SRC_BITS

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = ["Major Brutality", "Major Sorcery", "Minor Brutality", "Minor Sorcery",
         "Major Savagery", "Major Prophecy", "Minor Savagery", "Minor Prophecy"]


def main():
    hits, fights, logs, players = load()
    ver = np.array([re.search(r"(\d+\.\d+)$", f["version"]).group(1) if re.search(r"(\d+\.\d+)$", f["version"]) else "?"
                    for f in fights])
    size = np.array([f["size"] for f in fights])
    epoch = np.array([f["epoch"] for f in fights], dtype=float)
    if np.nanmedian(epoch) > 1e11:      # milliseconds
        epoch = epoch / 1000.0
    gf = hits["gf"]
    own = hits["pet"] == 0
    lines = []
    for sz in ("large", "small"):
        lines.append(f"\n== {sz} groups: share of players' hits with the effect standing on the attacker ==")
        versions = sorted(v for v in set(ver) if v != "?")
        lines.append("  effect            " + "".join(f"{v:>10}" for v in versions))
        sel_size = own & (size[gf] == sz)
        n_by = {v: int((sel_size & (ver[gf] == v)).sum()) for v in versions}
        lines.append("  hits              " + "".join(f"{n_by[v]:>10,}" for v in versions))
        for name in NAMES:
            on = (hits["smask"] >> np.uint64(SRC_BITS[name])) & np.uint64(1) == 1
            row = ""
            for v in versions:
                sel = sel_size & (ver[gf] == v)
                row += f"{100 * (on & sel).sum() / max(sel.sum(), 1):>9.1f}%"
            lines.append(f"  {name:<18}" + row)
    lines.append("\n== first and last day a hit was dealt with each standing (any group size), and the days of each version ==")
    day = lambda e: datetime.datetime.fromtimestamp(e, datetime.timezone.utc).strftime("%Y-%m-%d")  # noqa: E731
    for v in sorted(set(ver)):
        e = epoch[ver == v]
        lines.append(f"  version {v}: fights from {day(e.min())} to {day(e.max())} ({(ver == v).sum():,} fights)")
    for name in NAMES:
        on = own & ((hits["smask"] >> np.uint64(SRC_BITS[name])) & np.uint64(1) == 1)
        e = epoch[gf[on]]
        lines.append(f"  {name:<18} {day(e.min())} to {day(e.max())}   ({int(on.sum()):,} hits)")
    text = "\n".join(lines) + "\n"
    with open(os.path.join(HERE, "out", "sister_by_version.txt"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print(text)


if __name__ == "__main__":
    main()
