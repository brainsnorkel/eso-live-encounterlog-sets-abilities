"""267554 by version: which slotted ability or form goes with it."""
import glob,pickle,collections
T=collections.Counter(); B=collections.Counter(); names={}; n=0; amb=collections.Counter()
WW={"Werewolf Transformation","Werewolf Berserker","Pack Leader"}
c=collections.Counter()
for p in glob.glob("ev/*.pkl"):
    ev,ids,nm=pickle.load(open(p,"rb")); names.update(nm); v=""
    for e in ev:
        if e[1]=="L": v=e[2][-4:]
        elif e[1]=="I" and v in("12.0","12.1"):
            bar=set(e[4])|set(e[5]); l=b"267554" in e[3]
            u=any(nm.get(b) in WW for b in bar); c[(v,"ultimate slotted" if u else "not slotted",l)]+=1
            for b in bar: T[b]+=1; B[b]+=l
            n+=l
            if l and not u: amb.update(nm.get(b) for b in bar)
print(sorted(c.items()))
print([(names.get(b),b.decode(),B[b],T[b]) for b in sorted(B,key=lambda b:-B[b]*B[b]/max(T[b],1))[:14]])
print(amb.most_common(14))
