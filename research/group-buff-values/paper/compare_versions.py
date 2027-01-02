"""Is every figure of the paper's last version still in the new one, unchanged?

Usage: compare_versions.py <old paper.md> <new paper.md>

1. Table rows: every data row of the old paper must be in the new one, cell for cell (heading rows
   are compared apart, since a revision of the wording renames them).
2. Prose: every sentence of the old paper is matched to its nearest sentence of the new one, and the
   numbers in the two are compared; a sentence whose numbers differ is printed.
"""
import difflib
import re
import sys

old, new = (open(p, encoding="utf-8").read() for p in sys.argv[1:3])
NUM = re.compile(r"[+−×-]?\d[\d,]*(?:\.\d+)?%?")


def rows(text):
    out, lines = [], text.split("\n")
    for i, ln in enumerate(lines):
        if not ln.startswith("|") or re.match(r"\|[\s:|-]+\|\s*$", ln):
            continue
        head = i + 1 < len(lines) and re.match(r"\|[\s:|-]+\|\s*$", lines[i + 1])
        out.append((bool(head), ln))
    return out


ro, rn = rows(old), rows(new)
data_o = [r for h, r in ro if not h]
data_n = [r for h, r in rn if not h]
set_n = set(data_n)
gone = [r for r in data_o if r not in set_n]
print(f"table data rows: {len(data_o)} old, {len(data_n)} new; old rows not in the new paper cell for cell: {len(gone)}")
for r in gone:
    near = difflib.get_close_matches(r, data_n, n=1, cutoff=0.5)
    print("  OLD", r[:260])
    print("  NEW", (near[0][:260] if near else "(nothing like it)"))
added = [r for r in data_n if r not in set(data_o)]
print(f"new data rows not in the old paper: {len(added)}")
heads_o, heads_n = [r for h, r in ro if h], [r for h, r in rn if h]
print(f"heading rows: {len(heads_o)} old, {len(heads_n)} new; changed or new:")
for r in heads_n:
    if r not in heads_o:
        print("  ", r[:300])


def sentences(text):
    body = "\n".join(ln for ln in text.split("\n") if not ln.startswith("|"))
    parts = re.split(r"(?<=[.:;?!])\s+|\n+", body)
    return [p.strip() for p in parts if len(p.strip()) > 20]


so, sn = sentences(old), sentences(new)
set_sn = set(sn)
changed = [x for x in so if x not in set_sn]
print(f"\nsentences: {len(so)} old, {len(sn)} new; old sentences not found word for word: {len(changed)}")
bad = 0
for x in changed:
    near = difflib.get_close_matches(x, sn, n=1, cutoff=0.45)
    if not near:
        print("  NO NEAR MATCH:", x[:230])
        bad += 1
        continue
    a, b = NUM.findall(x), NUM.findall(near[0])
    if a != b:
        bad += 1
        print("  NUMBERS DIFFER")
        print("    OLD", x[:330])
        print("    NEW", near[0][:330])
print(f"old sentences whose numbers differ in their nearest new sentence, or with no near match: {bad}")
