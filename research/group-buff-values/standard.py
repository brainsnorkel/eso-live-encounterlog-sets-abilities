"""Standard of Might and Bright Harbinger are two buffs of one name each: the group's and its caster's own, which is larger (found by the
reviews of version 0.8).

Standard of Might:

  32956  the caster's own. In game version 11.2 it was the only one: nobody else gained anything.
  32948  the buff for the group in the standard, since 11.3. The caster gains it too, line for line with 32956.

Both are followed (watch.ONLY_IDS), so that no pair in which either came or went passes for a pair in which nothing did. What a group
gives is 32948 alone, so
  - the group's factor comes from the pairs of players who had no copy of their own in the fight; the others' pairs carry the name
    'Standard of Might (its caster)' (pairs_lib.load_pairs);
  - in a fight of 11.2 nobody had the group's buff: clear() takes the effect off those hits (uplift.py, reach.py), and roles_all.py
    leaves those applications out.
The scan keeps effects by name, so from 11.3 on a caster's hits count as under the group's buff, which they were, at the group's factor.

Bright Harbinger: 263672 is the group's (300 by the game's text), 266179 its Templar's own (600), often beside 263672. Both came with
12.0. The same two rules, but no version had only one of them.

Usage: standard.py      after load.py, before build_pairs.py: writes data/_own_standard.npy and data/_own_bright.npy, the (player, fight)
                        pairs with a copy of their own
"""
import os
import sys

import numpy as np

from watch import SRC_BITS

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "Standard of Might"
TWO = {NAME: "_own_standard.npy", "Bright Harbinger": "_own_bright.npy"}      # effect -> the file of its casters
BIT = np.uint64(1 << SRC_BITS[NAME])
STEP = 1_000_000


def key(gs, gf):
    return np.asarray(gs).astype(np.int64) * STEP + np.asarray(gf).astype(np.int64)


def own_name(name):
    return name + " (its caster)"


def own_pairs(name, gs, gf):
    """True for each (player, fight) in which that player had a copy of *name* of their own."""
    return np.isin(key(gs, gf), np.load(os.path.join(HERE, "data", TWO[name])))


def before_the_group(fights):
    """True for each fight of a game version in which only the caster gained the buff."""
    return np.array([f["version"].endswith("11.2") for f in fights])


def clear(h, fights):
    """Take the buff off the hits of 11.2, in place (*h* must be a copy)."""
    old = before_the_group(fights)[h["gf"]] & ((h["smask"] & BIT) != 0)
    for col in ("smask", "pmask", "omask"):
        h[col][old] &= ~BIT
    return int(old.sum())


def main():
    from load import load
    hits, fights, logs, players = load()
    assert len(fights) < STEP
    for name, file in TWO.items():
        own = (hits["pmask"] & np.uint64(1 << SRC_BITS[name])) != 0
        k = np.unique(key(hits["gs"][own], hits["gf"][own]))
        np.save(os.path.join(HERE, "data", file), k)
        print(len(k), "players' fights with a", name, "of their own")
    old = before_the_group(fights)
    by_other = ((hits["omask"] & BIT) != 0) & old[hits["gf"]]
    print(int(old.sum()), "fights of 11.2, with", int(by_other.sum()), "hits under someone else's copy")


if __name__ == "__main__":
    sys.exit(main())
