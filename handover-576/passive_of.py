"""Which class passive do the casters of an unnamed passive's buff have that others do not? Totals only."""
import glob, os, collections, json
from multiprocessing import Pool
WANT = (b"259761", b"61799", b"62800", b"61898", b"61882", b"62320", b"62319")
P = json.load(open("data/skills/class_passives.json", encoding="utf-8"))["passives"]
def scan(p):
    has, cast, cls = {}, collections.defaultdict(set), {}
    with open(p, "rb") as f:
        for raw in f:
            h = raw[:48]
            if b",EFFECT_CHANGED," in h:
                q = raw.split(b",", 7)
                if q[5] in WANT: cast[q[5]].add(q[6])
            elif b",PLAYER_INFO," in h:
                q = raw.split(b",", 3)
                i = q[3].find(b"]")
                has.setdefault(q[2], set()).update(q[3][1:i].split(b","))
    out = collections.Counter()
    for a, us in cast.items():
        for u in us:
            if u in has:
                out[a, "n"] += 1
                for x in {(P[i.decode()]["class"], P[i.decode()]["name"]) for i in has[u] if i.decode() in P}: out[a, x] += 1
    for u, l in has.items():
        out["all", "n"] += 1
        for x in {(P[i.decode()]["class"], P[i.decode()]["name"]) for i in l if i.decode() in P}: out["all", x] += 1
    return out
if __name__ == "__main__":
    fs = [f for f in sorted(glob.glob("D:/esologs/splits/26*.log")) if os.path.getsize(f) < 150e6][::3]
    c = collections.Counter()
    with Pool(8) as pool:
        for r in pool.imap_unordered(scan, fs): c += r
    for a in WANT:
        n = c[a, "n"]
        if n: print(a.decode(), n, sorted(((round(v / n, 2), round(c["all", k[1]] / c["all", "n"], 2), k[1]) for k, v in c.items() if k[0] == a and k[1] != "n"), reverse=True)[:5])
