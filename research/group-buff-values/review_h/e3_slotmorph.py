"""183049 against 'a morph of Tome-Bearer's Inspiration is slotted on either bar', and 267554 against werewolf; what changes between two build lines."""
import glob,pickle,collections,sys,re
from concurrent.futures import ProcessPoolExecutor
def one(p):
    ev,ids,names=pickle.load(open(p,"rb"))
    T={a for a,n in names.items() if n in ("Inspired Scholarship","Recuperative Treatise","Tome-Bearer's Inspiration")}
    c=collections.Counter(); morph=collections.Counter(); last={}; state={}; tr=collections.Counter(); E=collections.Counter(); sets=collections.Counter(); setn=collections.Counter(); lastI={}
    combat=False; exid=[]
    for e in ev:
        k=e[1]
        if k=="L": last={}; combat=False
        elif k=="C": combat=True
        elif k=="X": combat=False
        elif k in "AR": last.pop(e[2],None)
        elif k=="I":
            bar=set(e[4])|set(e[5]); s=bool(bar&T); l=b"183049" in e[3]
            c[(s,l)]+=1
            for b in bar&T: morph[(names[b],b.decode(),l)]+=1
            lw=b"267554" in e[3]
            for w in (b"267420",b"267570",b"267555"): c[("ww",lw,w.decode(),w in e[3])]+=1
            for x in e[6]: setn[x]+=1; sets[x]+=lw
            q=last.get(e[2])
            if q is not None:
                for w in (b"183049",b"267554"):
                    tr[(w.decode(),q[0][w],w in e[3],"+".join(sorted(q[1][w])) )]+=1
            last[e[2]]=({w:w in e[3] for w in (b"183049",b"267554")},{b"183049":set(),b"267554":set()})
        elif k=="E" and e[4] in (b"183049",b"267554"):
            E[(e[4].decode(),e[3],"combat" if combat else "out",e[5]==e[2])]+=1
            q=last.get(e[2])
            if q: q[1][e[4]].add(e[3])
        elif k=="D":
            q=last.get(e[2])
            if q:
                for w in q[1]: q[1][w].add("d")
    return c,morph,tr,E,sets,setn
if __name__=="__main__":
    R=[collections.Counter() for _ in range(6)]
    with ProcessPoolExecutor(8) as ex:
        for r in ex.map(one,sorted(glob.glob("ev/*.pkl"))):
            for a,b in zip(R,r): a.update(b)
    print("(slotted, listed)",{k:v for k,v in R[0].items() if k[0]!="ww"}); print({k:v for k,v in R[0].items() if k[0]=="ww"})
    print(R[1])
    print("between two build lines of one unit: id, listed before, listed after, lines between (G U F, d=death)")
    for k,v in sorted(R[2].items(),key=lambda x:(x[0][0],-x[1])): print("  ",k,v)
    print(sorted(R[3].items()))
    print("sets with 267554",sorted(((v/R[5][k],v,k.decode()) for k,v in R[4].items() if v>100),reverse=True)[:8])
