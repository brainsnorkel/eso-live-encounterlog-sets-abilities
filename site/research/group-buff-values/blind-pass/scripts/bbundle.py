"""Bundles: effects that change together so nearly always that no pair of hits
can tell them apart. Learned from the logs alone (certain differences, all
pairs pooled), once per reading.

For two columns i and j: n_i pairs in which i differs, c_ij pairs in which both
differ, a_ij the sum of s_i * s_j over those (+c: always the same direction,
-c: always opposite). i and j are joined when

  c_ij >= MIN_CO, |a_ij| >= ALIGN * c_ij, and
  max(n_i - c_ij, n_j - c_ij) <= max(SEP_ABS, SEP_FRAC * c_ij)

that is: on both sides, too few pairs separate them. (An effect that only ever
changes inside another's changes, but not the other way round, can be told
apart: the pairs where the other changes alone measure the other, and the
pairs where both change measure the two together.) Bundles are the connected
components; each member keeps an orientation (+1, or -1 if it always changes
the opposite way to the bundle's largest member).

Usage: bbundle.py <folder>     writes <folder>/_all/bundles.json. Prints counts
only (the bundles' members are effects, by name: never on the console).
"""
import json
import os
import sys

import numpy as np

MIN_N = 30
MIN_CO = 30
ALIGN = 0.9
SEP_ABS = 30
SEP_FRAC = 0.05
CHUNK = 400_000


def co_counts(z_pair, z_col, z_sg, keep):
    """For entries of kept columns: co-difference counts and alignment sums for
    every pair of columns that differ together in at least one pair of hits."""
    sel = keep[z_col]
    p = z_pair[sel].astype(np.int64)
    c = z_col[sel].astype(np.int64)
    s = z_sg[sel].astype(np.int64)
    order = np.lexsort((c, p))
    p, c, s = p[order], c[order], s[order]
    ncol = int(keep.shape[0])
    acc_codes, acc_n, acc_a = [], [], []
    starts = np.flatnonzero(np.r_[True, p[1:] != p[:-1]])
    ends = np.r_[starts[1:], len(p)]
    # process groups of pairs in chunks of entries
    i = 0
    while i < len(starts):
        j = min(len(starts), i + CHUNK)
        a0, a1 = starts[i], ends[j - 1]
        pp, cc, ss = p[a0:a1], c[a0:a1], s[a0:a1]
        st = starts[i:j] - a0
        en = ends[i:j] - a0
        m = en - st
        # all (x, y) with x < y within each group
        tot = int((m * (m - 1) // 2).sum())
        if tot:
            grp = np.repeat(np.arange(len(m)), m * (m - 1) // 2)
            # index of the first element of each combination: build per group with a triangular enumeration
            off = np.repeat(st, m * (m - 1) // 2)
            # position k within the group's combination list
            first_of = np.repeat(np.cumsum(m * (m - 1) // 2) - m * (m - 1) // 2, m * (m - 1) // 2)
            k = np.arange(tot) - first_of
            mm = m[grp]
            # map k -> (x, y), x < y, row-major over x: count before row x = x*(2mm - x - 1)/2
            x = (2 * mm - 1 - np.sqrt((2 * mm - 1) ** 2 - 8 * k)) // 2
            x = x.astype(np.int64)
            before = x * (2 * mm - x - 1) // 2
            fix = before > k
            x[fix] -= 1
            before = x * (2 * mm - x - 1) // 2
            nxt = (x + 1) * (2 * mm - x - 2) // 2
            fix = nxt <= k
            x[fix] += 1
            before = x * (2 * mm - x - 1) // 2
            y = x + 1 + (k - before)
            ix = off + x
            iy = off + y
            code = cc[ix] * ncol + cc[iy]
            u, inv = np.unique(code, return_inverse=True)
            acc_codes.append(u)
            acc_n.append(np.bincount(inv).astype(np.int64))
            acc_a.append(np.bincount(inv, weights=(ss[ix] * ss[iy]).astype(np.float64)).astype(np.int64))
            del pp
        i = j
    if not acc_codes:
        return np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0, np.int64)
    code = np.concatenate(acc_codes)
    u, inv = np.unique(code, return_inverse=True)
    return u, np.bincount(inv, weights=np.concatenate(acc_n)).astype(np.int64), \
        np.bincount(inv, weights=np.concatenate(acc_a)).astype(np.int64)


def find(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


def bundles(folder):
    d = os.path.join(folder, "_all")
    z_pair = np.load(os.path.join(d, "z_pair.npy"))
    z_col = np.load(os.path.join(d, "z_col.npy"))
    z_sg = np.load(os.path.join(d, "z_sg.npy"))
    with open(os.path.join(d, "meta.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    ncol = len(meta["columns"])
    n = np.bincount(z_col, minlength=ncol)
    keep = n >= MIN_N
    code, cn, ca = co_counts(z_pair, z_col, z_sg, keep)
    ci, cj = code // ncol, code % ncol
    sep = np.maximum(n[ci] - cn, n[cj] - cn)
    join = (cn >= MIN_CO) & (np.abs(ca) >= ALIGN * cn) & (sep <= np.maximum(SEP_ABS, SEP_FRAC * cn))
    parent = list(range(ncol))
    for a, b in zip(ci[join].tolist(), cj[join].tolist()):
        ra, rb = find(parent, a), find(parent, b)
        if ra != rb:
            parent[rb] = ra
    root = np.array([find(parent, x) for x in range(ncol)])
    # each component's head: its member with most pairs
    comp = {}
    for x in np.flatnonzero(keep):
        comp.setdefault(int(root[x]), []).append(int(x))
    sign_of = {}
    for (a, b), al in zip(zip(ci[join].tolist(), cj[join].tolist()), ca[join].tolist()):
        sign_of[(a, b)] = 1 if al > 0 else -1
    groups = []
    for r, members in comp.items():
        if len(members) < 2:
            continue
        head = max(members, key=lambda x: n[x])
        # orientation by a walk over the joined edges from the head
        orient = {head: 1}
        frontier = [head]
        adj = {}
        for (a, b), sg in sign_of.items():
            if root[a] == r:
                adj.setdefault(a, []).append((b, sg))
                adj.setdefault(b, []).append((a, sg))
        while frontier:
            x = frontier.pop()
            for y, sg in adj.get(x, []):
                if y not in orient:
                    orient[y] = orient[x] * sg
                    frontier.append(y)
        groups.append({"head": head, "members": [[x, orient.get(x, 1)] for x in sorted(members, key=lambda x: -n[x])]})
    out = {"rule": {"MIN_N": MIN_N, "MIN_CO": MIN_CO, "ALIGN": ALIGN, "SEP_ABS": SEP_ABS, "SEP_FRAC": SEP_FRAC},
           "groups": groups}
    with open(os.path.join(d, "bundles.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    return out, n, (ci, cj, cn, ca, sep), meta


if __name__ == "__main__":
    import time
    t = time.time()
    out, n, (ci, cj, cn, ca, sep), meta = bundles(sys.argv[1])
    print(sys.argv[1], "columns with", MIN_N, "+ pairs:", int((n >= MIN_N).sum()), "| column pairs that co-differ:", len(cn),
          "| bundles:", len(out["groups"]), "of", sum(len(g["members"]) for g in out["groups"]), "columns", round(time.time() - t, 1), "s")
