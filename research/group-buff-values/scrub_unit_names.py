"""Take players' handles out of the per-log files the scan has already written.

    python -X utf8 scrub_unit_names.py            count what would change
    python -X utf8 scrub_unit_names.py --write    change the files

Why. scan.py kept the name of every unit that is not a player, and the game
writes the owner's handle into a companion's name. So data/*.json held handles
(1,845 names in 213 files on 2026-12-07), though the paper and the issue say
the tools write no name anywhere. Nothing published held one: every text was
checked for at signs before it was posted. scan.py now leaves such a name out
(_unit_name); this script does the same to the files written before that, so a
re-scan of the whole corpus is not needed.

What it changes. In every JSON file of data/, a string that holds an at sign is
replaced by scan.PLAYERS_UNIT. Before --write the script shows where such
strings sit, by top-level field, and refuses to write if any sits outside a
"monsters" list, since that would be something this script does not know
about. No value is ever printed. Each file is written beside itself and moved
into place, then read back and compared.
"""
import collections
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from scan import PLAYERS_UNIT  # noqa: E402


def scrub(node, counts, path):
    """A copy of `node` without strings that hold an at sign; counts by top-level field."""
    if isinstance(node, str):
        if "@" in node:
            counts[path[0] if path else "(top)"] += 1
            return PLAYERS_UNIT
        return node
    if isinstance(node, list):
        return [scrub(v, counts, path) for v in node]
    if isinstance(node, dict):
        for k in node:
            assert "@" not in str(k), "an at sign in a key: not handled"
        return {k: scrub(v, counts, path + [k]) for k, v in node.items()}
    return node


def main():
    write = "--write" in sys.argv
    files = sorted(glob.glob(os.path.join(HERE, "data", "*.json")))
    total = collections.Counter()
    plans = []
    for path in files:
        with open(path, encoding="utf-8") as fh:
            meta = json.load(fh)
        counts = collections.Counter()
        clean = scrub(meta, counts, [])
        total.update(counts)
        if counts:
            plans.append((path, clean, sum(counts.values())))
    print(f"{len(files)} files read; {len(plans)} hold a string with an at sign; by top-level field: {dict(total)}")
    outside = {k: v for k, v in total.items() if k != "monsters"}
    if outside:
        sys.exit(f"at signs outside the monsters lists: {outside}. Nothing written.")
    if not write:
        print("nothing written (run with --write)")
        return
    changed = 0
    for path, clean, n in plans:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(clean, fh)                     # as scan.py and run_scan.py write it
        with open(tmp, encoding="utf-8") as fh:
            back = json.load(fh)
        assert back == clean, path
        assert "@" not in json.dumps(back, ensure_ascii=False), path
        os.replace(tmp, path)
        changed += 1
    print(f"{changed} files written; {sum(n for _p, _c, n in plans)} names replaced by {PLAYERS_UNIT!r}")


if __name__ == "__main__":
    main()
