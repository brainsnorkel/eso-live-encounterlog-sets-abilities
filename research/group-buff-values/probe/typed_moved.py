"""Which numbers typed in the paper's text came from an output that has moved? Pairs changed output lines of v0.7 and v0.8, and looks for the old number, as the paper would write it, in the source."""
import difflib, glob, os, re, collections
S = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = open(os.path.join(S, "v08_run", "paper", "paper.src.v07.md"), encoding="utf-8").read().replace("\r\n", "\n")
src = src[:src.index("\n## Changes")]
lines = src.split("\n")
pairs = []
for sub in ("out",):
    for f in sorted(glob.glob(os.path.join(S, "v08_run", sub, "*.txt"))):
        o = os.path.join(S, sub, os.path.basename(f))
        if os.path.exists(o): pairs.append((o, f))
for p in "review_c/a1_statpairs review_c/c1_uplift_joint review_d/d1_corpus review_d/d2_more review_b/r4_crit_model review_b/r5_ranking review_b/r6_abilities formula/crit_by_holder formula/paper_v041_numbers formula/cap_model_aab".split():
    pairs.append((os.path.join(S, "v07_run", p + ".txt"), os.path.join(S, "v08_run", p + ".txt")))
NUM = re.compile(r"(?<![\w.])[-+]?\d+(?:,\d{3})*(?:\.\d+)?(?![\w])")
def variants(t):
    v = t.replace(",", "").lstrip("+")
    out = set()
    if "." not in v:
        if abs(int(v)) >= 1000: out.add(f"{int(v):,}")
        elif abs(int(v)) >= 100: out.add(v)
    else:
        x = float(v)
        if 0.8 < x < 1.3:
            for d in (4, 3):
                out.add(f"×{x:.{d}f}")
    return out
hits = collections.defaultdict(set)
for o, n in pairs:
    a, b = (open(p, encoding="utf-8", errors="replace").read().split("\n") for p in (o, n))
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "replace": continue
        for la, lb in zip(a[i1:i2], b[j1:j2]):
            ta, tb = NUM.findall(la), NUM.findall(lb)
            if len(ta) != len(tb): continue
            for x, y in zip(ta, tb):
                if x == y: continue
                for d, vs in (("", variants(x)),):
                    for v in vs:
                        w = [q for q in variants(y)]
                        if v in variants(y): continue
                        for k, ln in enumerate(lines, 1):
                            if re.search(r"(?<![\d.,])" + re.escape(v) + r"(?![\d]|[.,]\d)", ln):
                                hits[(k, v)].add((os.path.basename(n), y, la.strip()[:90]))
for (k, v), w in sorted(hits.items()):
    print(k, v, "<-", "; ".join(f"{f}: {y}  «{l}»" for f, y, l in sorted(w)[:3]))
